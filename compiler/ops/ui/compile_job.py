"""EDIT-10 / EDIT-15: the ONE compile job of an edit-UI session. An ORDINARY compile of the saved (edited) source, in a child process
(`python -m compiler compile-region`), one at a time. This module is the only file of the UI package that writes files, and only
under `<out>/_ui_compile/<job id>/`: a directory created EXCLUSIVELY (mkdir relative to a verified, no-follow directory descriptor,
a random id, never reused) that holds the pinned snapshot of the layer, its sidecar, the pinned region and the job's OWN output
store (`out/`, a hard-link clone of the live store, so identities continue). The live `<out>` and its CURRENT are never written: a
compiled release is served only after the SAME sealed-window check as the startup release (privacy.Seal.check_release) accepted it.
EDIT-19 3: after the job directory exists, nothing is resolved by pathname through `<out>` again: the child is started INSIDE the job
directory (fchdir on the opened descriptor, relative arguments), the release is opened below the same descriptor without following links
and read through /proc/self/fd, the clone links the inodes it inspected, and a refused or failed job's directory is deleted.
EDIT-25: the denied-key scope file (and the layer snapshot and sidecar the child reads) lives in a private 0700 directory under the
data root, OUTSIDE `<out>`, removed (and its absence verified) before any terminal status; the output tree never holds a denied key.
"done" means the compile succeeded for the layer bytes of that hash: it is NOT a certificate that nothing else changed."""
from __future__ import annotations

import hashlib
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
    def __init__(self, out_dir, data_root, region, layer, seal, write_lock, gate=None, deny_paths=None):
        self.out_dir, self.data_root = Path(out_dir).resolve(), Path(data_root)
        # EDIT-27 6: the files that must never be cloned (hard-linked) into a job store: the denylist and its sha256 pin. Default: the
        # data-root location the editor loads them from; the server passes its --denylist path when it is not the default (DEFERRED: server.py
        # is not touched in this task, so a custom --denylist outside <data-root>/private is covered only by the output-tree check below).
        dp = Path(deny_paths[0]) if deny_paths else self.data_root / "private" / "denylist.json"
        self.private_files = (dp, Path(str(dp) + ".sha256"))
        self.region, self.layer, self.seal, self.write_lock = region, Path(layer), seal, write_lock
        self.gate = gate
        self.lock = threading.Lock()
        self.job = None
        self.glb = None                                # (job id, glb bytes, layer sha) of the last DONE job
        self.last_dir = None
        try:                                           # the pinned snapshot must live under the data root (the compiler reads inputs there)
            self.out_dir.relative_to(self.data_root.resolve())
            # EDIT-25 (EDIT-23 finding 2): the private scratch directory (denied-key scope file) is created in the data root, so it must
            # be OUTSIDE the output tree: --out equal to the data root itself would put it inside the shareable tree
            self.enabled = self.out_dir != self.data_root.resolve()
        except ValueError:
            self.enabled = False
        if self.enabled and self._tree_holds_private():
            self.enabled = False                           # EDIT-27 6: an output tree that CONTAINS the denylist or its pin is never cloned

    def _tree_holds_private(self) -> bool:
        """True if the resolved denylist or pin lies inside the output tree (a clone would hard-link them into the job store)"""
        for p in self.private_files:
            try:
                rp = Path(os.path.realpath(p))
            except OSError:
                continue
            if rp == self.out_dir or self.out_dir in rp.parents:
                return True
        return False

    def _private_inodes(self) -> frozenset:
        out = set()
        for p in self.private_files:
            try:
                st = os.stat(p)
            except OSError:
                continue
            out.add((st.st_dev, st.st_ino))                # always (EDIT-29 7): an alias that appears mid-traversal is still the same inode, and the clone checks every entry's fstat
        return frozenset(out)

    def compiled_sha(self):
        with self.lock:
            return self.job["layer_sha"] if self.job and self.job["status"] == "done" else None

    def json(self) -> dict | None:
        with self.lock:
            j = self.job
            if not j:
                return None
            r = {k: j.get(k) for k in ("id", "status", "layer_sha", "release", "wall_s", "message", "started", "code", "verification")}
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
        if not api.valid_sha(base_sha):
            raise S.OpsError("OPS_BAD_VALUE", "base_sha must be the 64 lower-case hex digits of the layer the page last read")
        with self.lock:
            if self.job and self.job["status"] == "running":
                raise S.OpsError("OPS_STALE", "a compile is already running; wait for it")      # 409
            with self.write_lock:                    # snapshot: the layer bytes this compile is for (hash == compiled bytes)
                raw = S.read_file(self.layer)
            if api.sha256_hex(raw) != base_sha:
                raise S.OpsError("OPS_STALE", "the layer changed since the page read it (reload and retry)")
            doc = S.parse(raw)
            if self.gate:
                self.gate(doc.header, doc.ops)                      # the op log is gated before a compiler ever reads it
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
            self.last_dir = prev                           # not confirmed removed: remember it
            return
        try:
            self._drop_job_dir(cfd, prev)
        finally:
            os.close(cfd)

    @staticmethod
    def _drop_scratch(ddfd, name):
        """remove the private scratch directory (relative to the verified data-root descriptor) and VERIFY it is gone"""
        if ddfd is None or not name:
            return
        shutil.rmtree(name, dir_fd=ddfd, ignore_errors=True)
        try:
            os.stat(name, dir_fd=ddfd, follow_symlinks=False)
        except FileNotFoundError:
            return
        except OSError:                                    # EDIT-29 7: an unverifiable absence is a failure, never an escaping OSError
            pass
        raise RuntimeError("compile scratch could not be removed")

    def _drop_job_dir(self, cfd, jid):
        """delete a job directory (ours) relative to the verified descriptor of <out>/_ui_compile; True only when its ABSENCE was confirmed
        (EDIT-29 7). On failure last_dir keeps the name so the next job retries."""
        if not jid:
            return True
        if cfd is not None:
            shutil.rmtree(jid, dir_fd=cfd, ignore_errors=True)
            try:
                os.stat(jid, dir_fd=cfd, follow_symlinks=False)
                gone = False
            except FileNotFoundError:
                gone = True
            except OSError:
                gone = False
        else:
            gone = False
        if gone and self.last_dir == jid:
            self.last_dir = None
        elif not gone:
            self.last_dir = jid
        return gone

    def _run(self, job: dict):
        from .. import cli as ops_cli
        cfd = jfd = rfd = None
        sfd = sname = ddfd = None                    # EDIT-25: the private scratch directory (outside the output tree)
        jid = None
        outcome = None                               # ("done", fields, glb) | ("failed", message): published ONLY after the cleanup below
        try:
            self._drop_previous()
            for _ in range(5):                       # a random id; an existing name (a planted one included) is never reused
                try:
                    jid = secrets.token_hex(8)
                    cfd, jfd = self._make_job_dir(jid)
                    break
                except FileExistsError:
                    jid = None
                    continue
            else:
                raise RuntimeError("job directory")
            self.last_dir = jid
            jp = safeio.fd_path(jfd)                 # names the OPEN job directory; no ancestor is walked again (the layer files live elsewhere, below)
            # EDIT-25 (EDIT-23 finding 2): the denied-key scope file may never exist inside the output tree (an archive of the tree, a
            # crash, a 0644 file in a 0755 directory). The layer snapshot, its sidecar and the scope file live in ONE private directory
            # (mode 0700, random name, created exclusively) directly under the data root and OUTSIDE <out>; it is removed, and its absence
            # verified, as soon as the child has exited, i.e. before any terminal status is recorded.
            ddfd = safeio.open_dir(self.data_root)
            for _ in range(5):
                sname = ".o3e-scope-" + secrets.token_hex(8)
                try:
                    sfd = safeio.mkdir_private(ddfd, sname)
                    break
                except FileExistsError:
                    sname = None
            else:
                raise RuntimeError("compile scratch directory")
            sp = safeio.fd_path(sfd)
            safeio.write_in_dir(sfd, "snapshot.ops.jsonl", job["raw"])
            region, side, _ = ops_cli.pin_region(self.region, Path(sp) / "snapshot.ops.jsonl", self.data_root)
            # EDIT-21 1: the SOURCE WINDOW of this job. The child binds only against records inside the region bbox whose key is not
            # denied (merge._Scope). The key list lives in a file next to the snapshot; its sha256 and the bbox are in the layer's
            # acquisition sidecar, whose digest is part of the scene key and of the manifest (the seal compares it on the way back).
            scope_raw = json.dumps({"keys": sorted(self.seal.deny.keys)}, sort_keys=True).encode()
            safeio.write_in_dir(sfd, "snapshot.ops.jsonl.scope.json", scope_raw)
            side = dict(side, window_scope={"bbox_mm": list(self.region["bbox_mm"]), "keys_sha256": hashlib.sha256(scope_raw).hexdigest()})
            side_raw = json.dumps(side, sort_keys=True).encode()
            safeio.write_in_dir(sfd, "snapshot.ops.jsonl.provenance.json", side_raw)
            side_digest = "sha256:" + hashlib.sha256(side_raw).hexdigest()
            region = json.loads(json.dumps(region))
            region["visual"] = dict(region.get("visual") or {}, paint_materials=True)       # opt-in painting of the edited materials
            safeio.write_in_dir(jfd, "compile.region.json", json.dumps(region, sort_keys=True).encode())
            ofd = safeio.mkdir_excl(jfd, "out")      # the job's own store: a hard-link clone of the live one (same ledger, same ids)
            try:
                lfd = safeio.open_dir(self.out_dir)
                try:
                    priv = self._private_inodes()
                    safeio.clone_tree_links(lfd, ofd, skip=CLONE_SKIP, **({"skip_inodes": priv} if priv else {}))
                finally:
                    os.close(lfd)
            finally:
                os.close(ofd)
            repo = Path(__file__).resolve().parents[3]
            cmd = [sys.executable, "-B", "-m", "compiler", "compile-region", "--region", "compile.region.json", "--out", "out",
                   "--data-root", str(self.data_root)]

            def child_setup():                       # runs in the child before exec: its working directory IS the opened job directory
                os.fchdir(jfd)
                os.nice(10)
            try:
                proc = subprocess.run(cmd, cwd=None, capture_output=True, text=True, timeout=3600, preexec_fn=child_setup,
                                      env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=str(repo)))
            finally:
                self._drop_scratch(ddfd, sname)      # the scope file is gone (verified) before the result is examined or any status set
                sname = None
            lines = [ln for ln in proc.stdout.splitlines() if ln.startswith("{")]
            try:
                res = json.loads(lines[-1]) if lines else {}
            except ValueError:
                res = {}
            if proc.returncode != 0 or res.get("status") != "OK":
                code = res.get("code")                # only a vetted code is shown; the child's text (paths, keys, traces) never is
                err = RuntimeError(f"compile failed ({code if code in privacy.SAFE_COMPILE_CODES else 'exit ' + str(proc.returncode)})")
                err.code = code if code in privacy.SAFE_COMPILE_CODES else None      # EDIT-32: the page chooses its refusal card by this vetted code
                raise err
            from ...workspace import RELEASE_NAME_RE
            name = Path(str(res.get("release_dir", ""))).name
            if not RELEASE_NAME_RE.fullmatch(name):
                raise RuntimeError("compile result outside the job store")
            try:                                     # the release, opened below the job descriptor without following any link
                rfd = safeio.open_below(jfd, ("out", "releases", name))
            except OSError:
                raise RuntimeError("compile result outside the job store") from None
            rel = Path(safeio.fd_path(rfd))
            ver = self.seal.check_job(rel, name, job["layer_sha"], side_digest)     # THE gate (own identity; the startup seal is not touched)
            # EDIT-21 1/2: only the verified package bytes are retained (in memory); the job directory (store, ops report with `generated`,
            # companions) is deleted below. EDIT-27 6: the status is published AFTER the scratch and job directories are gone.
            outcome = ("done", {"release": name, "identity": ver.digest, "verification": _verification(rel)}, (job["id"], ver.glb, job["layer_sha"]))
        except Exception as e:                       # a fixed message by kind; never a traceback, path or key to the browser
            if isinstance(e, privacy.PrivacyError):
                msg = "compile refused: " + str(e)
            elif isinstance(e, S.OpsError):
                msg = f"compile failed ({e.code})"
            elif isinstance(e, RuntimeError):
                msg = str(e)
            else:
                msg = f"compile failed ({type(e).__name__})"
            c = getattr(e, "code", None)
            outcome = ("failed", msg, c if isinstance(c, str) and c in privacy.SAFE_COMPILE_CODES else None)
        except BaseException:
            outcome = ("failed", "compile failed (interrupted)")
            raise
        finally:
            if sname is not None:                    # a failure before the child ran (or after): the scratch directory must not outlive the job
                try:
                    self._drop_scratch(ddfd, sname)
                except (RuntimeError, OSError):
                    outcome = ("failed", "compile scratch could not be removed")
            try:
                try:
                    gone = self._drop_job_dir(cfd, jid)   # EDIT-19 3 / EDIT-21 1: a job (refused, failed OR accepted) leaves nothing behind
                except Exception:
                    gone = False
                if not gone and jid:
                    outcome = ("failed", "compile job directory could not be removed")
            finally:
                for fd in (sfd, ddfd, rfd, jfd, cfd):
                    if fd is not None:
                        os.close(fd)
                job.pop("raw", None)
                wall = round(time.monotonic() - job["t0"], 1)
                with self.lock:                      # THE ONLY place a terminal status is set
                    if outcome and outcome[0] == "done":
                        self.glb = outcome[2]
                        job.update(status="done", wall_s=wall, **outcome[1])
                    else:
                        job.update(status="failed", message=(outcome[1] if outcome else "compile failed")[:300], wall_s=wall,
                                   code=outcome[2] if outcome and len(outcome) > 2 else None)


def _verification(rel):
    """EDIT-32: the manifest's verification block (written by the compile gate of a terrain.sculpt layer; compiler/verify/record.py) reduced to what the
    page shows: the verdict word and its three counters, typed. None when the release has no block (a layer without strokes) or it is not that shape."""
    try:
        b = json.loads((Path(rel) / "manifest.json").read_bytes()).get("verification")
        st = b["stats"]
        if b.get("status") != "ACCEPT" or not all(type(st[k]) is int and st[k] >= 0 for k in ("records", "changed", "covered_changed")):
            return None
        return {"status": "ACCEPT", "records": st["records"], "changed": st["changed"], "covered_changed": st["covered_changed"]}
    except Exception:
        return None
