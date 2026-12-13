"""EDIT-10 / EDIT-15: the ONE compile job of an edit-UI session. An ORDINARY compile of the saved (edited) source, in a child process
(`python -m compiler compile-region`), one at a time. This module is the only file of the UI package that writes files, and only
under `<out>/_ui_compile/<job id>/`: a directory created EXCLUSIVELY (mkdir relative to a verified, no-follow directory descriptor,
a random id, never reused) that holds the pinned snapshot of the layer, its sidecar, the pinned region and the job's OWN output
store (`out/`, a hard-link clone of the live store, so identities continue). The live `<out>` and its CURRENT are never written: a
compiled release is served only after the same privacy gate as the startup release (privacy.check_release) accepted it.
"done" means the compile succeeded for the layer bytes of that hash: it is NOT a certificate that nothing else changed."""
from __future__ import annotations

import json
import os
import secrets
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

from .. import api
from .. import safeio
from .. import schema as S
from . import privacy

COMPILE_DIR = "_ui_compile"
CLONE_SKIP = (COMPILE_DIR, ".lock", "tmp")


class CompileJobs:
    def __init__(self, out_dir, data_root, region, layer, deny, write_lock, session_gate=None):
        self.out_dir, self.data_root = Path(out_dir).resolve(), Path(data_root)
        self.region, self.layer, self.deny, self.write_lock = region, Path(layer), deny, write_lock
        self.session_gate = session_gate
        self.lock = threading.Lock()
        self.job = None
        self.glb = None                                # (job id, glb bytes, layer sha) of the last DONE job
        self.last_dir = None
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

    def compiled_glb(self, job_id=None):
        """(job id, glb, layer sha) of the last done job, and only for the job the caller names (a page never gets another job's GLB)"""
        with self.lock:
            if not self.glb or job_id != self.glb[0]:
                return None
            return self.glb

    def start(self, base_sha: str) -> dict:
        if not self.enabled:
            raise S.OpsError("OPS_NOT_ENABLED", "compile needs --out inside --data-root")
        with self.lock:
            if self.job and self.job["status"] == "running":
                raise S.OpsError("OPS_STALE", "a compile is already running; wait for it")      # 409
            with self.write_lock:                    # snapshot: the layer bytes this compile is for (hash == compiled bytes)
                raw = S.read_file(self.layer)
            if api.sha256_hex(raw) != base_sha:
                raise S.OpsError("OPS_STALE", "the layer changed since the page read it (reload and retry)")
            doc = S.parse(raw)
            if self.session_gate:
                self.session_gate(doc.header, doc.ops)              # the op log is gated before a compiler ever reads it
            self.job = {"id": secrets.token_hex(8), "status": "running", "layer_sha": api.sha256_hex(raw), "t0": time.monotonic(),
                        "started": time.strftime("%H:%M:%S"), "raw": raw}
            job = self.job
        threading.Thread(target=self._run, args=(job,), daemon=True).start()
        return self.json()

    def _make_job_dir(self, job_id: str):
        """-> (fd of <out>/_ui_compile, fd of the new job directory). Every level is opened without following links; the job
        directory is created with mkdir relative to its parent descriptor and fails if the name exists."""
        cfd = safeio.open_dir(self.out_dir, (COMPILE_DIR,), create=True)
        try:
            return cfd, safeio.mkdir_excl(cfd, job_id)
        except BaseException:
            os.close(cfd)
            raise

    def _drop_previous(self):
        """remove the previous job's directory (ours, created by this session), relative to a verified descriptor"""
        prev, self.last_dir = self.last_dir, None
        if not prev:
            return
        try:
            cfd = safeio.open_dir(self.out_dir, (COMPILE_DIR,))
        except OSError:
            return
        try:
            shutil.rmtree(prev, dir_fd=cfd, ignore_errors=True)
        finally:
            os.close(cfd)

    def _run(self, job: dict):
        from ... import build as B
        from .. import cli as ops_cli
        cfd = jfd = None
        try:
            self._drop_previous()
            for _ in range(5):                       # a random id; an existing name (a planted one included) is never reused
                try:
                    jid = secrets.token_hex(8)
                    cfd, jfd = self._make_job_dir(jid)
                    break
                except FileExistsError:
                    continue
            else:
                raise RuntimeError("job directory")
            self.last_dir = jid
            d = self.out_dir / COMPILE_DIR / jid
            safeio.write_in_dir(jfd, "snapshot.ops.jsonl", job["raw"])
            lay = d / "snapshot.ops.jsonl"
            region, side, _ = ops_cli.pin_region(self.region, lay, self.data_root)
            safeio.write_in_dir(jfd, "snapshot.ops.jsonl.provenance.json", json.dumps(side, sort_keys=True).encode())
            region = json.loads(json.dumps(region))
            region["visual"] = dict(region.get("visual") or {}, paint_materials=True)       # opt-in painting of the edited materials
            safeio.write_in_dir(jfd, "compile.region.json", json.dumps(region, sort_keys=True).encode())
            ofd = safeio.mkdir_excl(jfd, "out")      # the job's own store: a hard-link clone of the live one (same ledger, same ids)
            try:
                lfd = safeio.open_dir(self.out_dir)
                try:
                    safeio.clone_tree_links(lfd, ofd, skip=CLONE_SKIP)
                finally:
                    os.close(lfd)
            finally:
                os.close(ofd)
            jout = d / "out"
            cmd = [sys.executable, "-B", "-m", "compiler", "compile-region", "--region", str(d / "compile.region.json"), "--out", str(jout),
                   "--data-root", str(self.data_root)]
            repo = Path(__file__).resolve().parents[3]
            proc = subprocess.run(cmd, cwd=str(repo), capture_output=True, text=True, timeout=3600,
                                  preexec_fn=lambda: os.nice(10), env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
            lines = [ln for ln in proc.stdout.splitlines() if ln.startswith("{")]
            try:
                res = json.loads(lines[-1]) if lines else {}
            except ValueError:
                res = {}
            if proc.returncode != 0 or res.get("status") != "OK":
                code = res.get("code")                # only a vetted code is shown; the child's text (paths, keys, traces) never is
                raise RuntimeError(f"compile failed ({code if code in privacy.SAFE_COMPILE_CODES else 'exit ' + str(proc.returncode)})")
            rel = Path(res["release_dir"])
            if rel.resolve().parent.parent != jout.resolve():
                raise RuntimeError("compile result outside the job store")
            if B.verify_release(rel)["status"] != "OK":
                raise RuntimeError("compiled release failed verify")
            _feats, glb, _arrow = privacy.check_release(rel, self.region, self.data_root, self.deny)     # THE gate; the live store is untouched
            with self.lock:
                self.glb = (job["id"], glb, job["layer_sha"])
                job.update(status="done", release=rel.name, wall_s=round(time.monotonic() - job["t0"], 1))
        except Exception as e:                       # a fixed message by kind; never a traceback, path or key to the browser
            if isinstance(e, privacy.PrivacyError):
                msg = "compile refused: " + str(e)
            elif isinstance(e, S.OpsError):
                msg = f"compile failed ({e.code})"
            elif isinstance(e, RuntimeError):
                msg = str(e)
            else:
                msg = f"compile failed ({type(e).__name__})"
            with self.lock:
                job.update(status="failed", message=msg[:300], wall_s=round(time.monotonic() - job["t0"], 1))
        finally:
            for fd in (jfd, cfd):
                if fd is not None:
                    os.close(fd)
            job.pop("raw", None)
