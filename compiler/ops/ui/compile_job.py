"""EDIT-10: the ONE compile job of an edit-UI session. An ORDINARY compile of the saved (edited) source, in a child process
(`python -m compiler compile-region`), one at a time. This module is the only file of the UI package that writes files, and only
under `<out>/_ui_compile/` (a pinned snapshot of the layer, its sidecar and the pinned region) besides what the ordinary compile
writes into `<out>` itself. "done" means the compile succeeded for the layer bytes of that hash: it is NOT a certificate that
nothing else changed (footprint certification is shelved)."""
from __future__ import annotations

import json
import os
import secrets
import subprocess
import sys
import threading
import time
from pathlib import Path

from .. import api
from .. import schema as S

COMPILE_DIR = "_ui_compile"


class CompileJobs:
    def __init__(self, out_dir, data_root, region, layer, deny, write_lock):
        self.out_dir, self.data_root = Path(out_dir).resolve(), Path(data_root)
        self.region, self.layer, self.deny, self.write_lock = region, Path(layer), deny, write_lock
        self.lock = threading.Lock()
        self.job = None
        self.glb = None
        try:                                           # the pinned snapshot must live under the data root (the compiler reads inputs there)
            self.out_dir.relative_to(self.data_root.resolve())
            self.enabled = True
        except ValueError:
            self.enabled = False

    def compiled_sha(self):
        with self.lock:
            return self.job["layer_sha"] if self.job and self.job["status"] == "done" else None

    def json(self) -> dict | None:
        with self.lock:
            j = self.job
            if not j:
                return None
            r = {k: j.get(k) for k in ("id", "status", "layer_sha", "release", "wall_s", "message", "started")}
            if j["status"] == "running":
                r["elapsed_s"] = round(time.monotonic() - j["t0"], 1)
            return r

    def compiled_glb(self):
        with self.lock:
            return self.glb[1] if self.glb else None

    def start(self) -> dict:
        if not self.enabled:
            raise S.OpsError("OPS_NOT_ENABLED", "compile needs --out inside --data-root")
        with self.lock:
            if self.job and self.job["status"] == "running":
                raise S.OpsError("OPS_STALE", "a compile is already running; wait for it")      # 409
            with self.write_lock:                    # snapshot: the layer bytes this compile is for (hash == compiled bytes)
                raw = S.read_file(self.layer)
            self.job = {"id": secrets.token_hex(4), "status": "running", "layer_sha": api.sha256_hex(raw), "t0": time.monotonic(),
                        "started": time.strftime("%H:%M:%S"), "raw": raw}
            job = self.job
        threading.Thread(target=self._run, args=(job,), daemon=True).start()
        return self.json()

    def _run(self, job: dict):
        from ... import build as B
        from .. import cli as ops_cli
        try:
            d = self.out_dir / COMPILE_DIR / job["layer_sha"][:16]
            d.mkdir(parents=True, exist_ok=True)
            lay = d / "snapshot.ops.jsonl"
            lay.write_bytes(job["raw"])
            region, side, _ = ops_cli.pin_region(self.region, lay, self.data_root)
            Path(str(lay) + ".provenance.json").write_text(json.dumps(side, sort_keys=True))
            region = json.loads(json.dumps(region))
            region["visual"] = dict(region.get("visual") or {}, paint_materials=True)       # opt-in painting of the edited materials
            rp = d / "compile.region.json"
            rp.write_text(json.dumps(region, sort_keys=True))
            cmd = [sys.executable, "-B", "-m", "compiler", "compile-region", "--region", str(rp), "--out", str(self.out_dir),
                   "--data-root", str(self.data_root)]
            repo = Path(__file__).resolve().parents[3]
            proc = subprocess.run(cmd, cwd=str(repo), capture_output=True, text=True, timeout=3600,
                                  preexec_fn=lambda: os.nice(10), env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
            lines = [ln for ln in proc.stdout.splitlines() if ln.startswith("{")]
            res = json.loads(lines[-1]) if lines else {}
            if proc.returncode != 0 or res.get("status") != "OK":
                tail = (proc.stdout + proc.stderr).strip().splitlines()[-3:]
                raise RuntimeError("compile failed: " + " | ".join(tail)[:600])
            rel = Path(res["release_dir"])
            if B.verify_release(rel)["status"] != "OK":
                raise RuntimeError("compiled release failed verify")
            feats = api.list_features(rel, self.region, self.data_root)          # same privacy gate as the served release
            if any(self.deny.key_denied(f["key"]) or self.deny.key_denied(f.get("veg_key", "")) for f in feats["features"]):
                raise RuntimeError("compiled release contains a denied feature; not served")
            glb = (rel / "visual.glb").read_bytes()
            with self.lock:
                self.glb = (job["id"], glb)
                job.update(status="done", release=rel.name, wall_s=round(time.monotonic() - job["t0"], 1))
        except Exception as e:                       # message only; never a traceback to the browser
            with self.lock:
                job.update(status="failed", message=(f"{type(e).__name__}: {e}")[:700], wall_s=round(time.monotonic() - job["t0"], 1))
        finally:
            job.pop("raw", None)
