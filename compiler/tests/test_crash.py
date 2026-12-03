"""Kill the compiler with SIGKILL at chosen points; nothing corrupt may survive and a rerun must equal a clean run."""
import json
import signal
import subprocess
import unittest

from compiler import canon, fixtures
from compiler.build import verify_release

from .helpers import PY, REPO, TmpCase, load_spec, run_cli, write_spec

DRIVER = r"""
import os, signal, sys
sys.path.insert(0, sys.argv[1])
out, spec, point = sys.argv[2], sys.argv[3], sys.argv[4]
import compiler.store as st, compiler.build as bd
orig_write, orig_publish = st._write_tmp, st.publish_dir
calls = {"n": 0}
def die():
    os.kill(os.getpid(), signal.SIGKILL)
def write_tmp(tmp, data):
    name = os.path.basename(str(tmp))
    is_blob = name.startswith("blob-") or os.sep + "cas" + os.sep in str(tmp)   # any CAS write, atomic or not
    calls["n"] += is_blob
    hit = (point == "blob" and is_blob and calls["n"] == 3) or \
          (point == "current" and name.startswith(".CURRENT")) or \
          (point == "registry" and name.startswith(".registry.json"))
    if hit:
        with open(tmp, "xb") as f:          # half-written temp file, then hard kill
            f.write(data[: len(data) // 2]); f.flush(); os.fsync(f.fileno())
        die()
    return orig_write(tmp, data)
def publish(staging, final):
    if point == "release":
        die()                               # staging complete, rename never happens
    r = orig_publish(staging, final)
    if point == "published":
        die()                               # release directory durable, no commit object yet
    return r
orig_replace = os.replace
def replace(src, dst, *a, **k):
    r = orig_replace(src, dst, *a, **k)
    d = str(dst)
    if (point == "commit" and os.path.basename(os.path.dirname(d)) == "commits") or \
            (point == "after_current" and os.path.basename(d) == "CURRENT"):
        die()                               # commit object durable / ref switched, nothing after it ran
    return r
st._write_tmp = write_tmp
bd.publish_dir = publish
os.replace = replace
from compiler.cli import main
sys.exit(main(["compile", "--fixture-file", spec, "--out", out]))
"""


def assert_no_corruption(tc, out):
    for blob in (out / "cas").rglob("*"):
        if blob.is_file():
            tc.assertEqual(canon.hex_of(canon.digest_bytes(blob.read_bytes())), blob.name, f"corrupt blob {blob}")
    rels = out / "releases"
    if rels.exists():
        for d in rels.iterdir():
            tc.assertEqual(verify_release(d)["status"], "OK", f"corrupt release {d}")
    if (out / "CURRENT").exists():                       # M0-fix: CURRENT is a validated commit record
        from compiler.build import current_release
        cur = current_release(out)
        tc.assertTrue(cur is not None and cur.is_dir(), "CURRENT points to a missing release")
    for entry in (out / "cache" / "actions").glob("*.json") if (out / "cache" / "actions").exists() else []:
        json.loads(entry.read_bytes())       # action entries are whole or absent


class Crash(TmpCase):
    def _kill(self, out, spec, point):
        p = subprocess.run([PY, "-I", "-B", "-c", DRIVER, str(REPO), str(out), str(spec), point],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, -signal.SIGKILL, f"{point}: driver did not die ({p.returncode}) {p.stdout} {p.stderr}")

    def test_kill_points_leave_no_corrupt_output_and_restart_matches_clean(self):
        spec = write_spec(load_spec("stacked_crossing"), self.tmp / "spec.json")
        _, clean = run_cli("compile", "--fixture-file", spec, "--out", self.tmp / "clean", check=0)
        # M0-fix: no separate registry write exists any more (ledger commits with the release); the former
        # "registry" kill point is covered by test_m0_fix.R05Transaction.test_no_window_where_...
        for point in ("blob", "release", "current"):
            out = self.tmp / f"k-{point}"
            self._kill(out, spec, point)
            assert_no_corruption(self, out)
            if True:
                self.assertFalse((out / "CURRENT").exists(), point)
            if point == "current":
                # M0-S1 (ADR-reassessment section 2): the commit object is durable but the reference is not. That
                # state is indistinguishable from a lost reference (review-2 F), so compile must refuse and an
                # explicit roll-forward recovery completes the interrupted commit. Invariant kept: nothing corrupt
                # survives, and the restarted state equals a clean run.
                code, r = run_cli("compile", "--fixture-file", spec, "--out", out)
                self.assertEqual(code, 2, r)
                run_cli("recover", "--out", out, check=0)
            _, r = run_cli("compile", "--fixture-file", spec, "--out", out, check=0)
            self.assertEqual(r["release"], clean["release"], point)
            self.assertEqual(run_cli("verify", "--fixture-file", spec, "--out", out)[0], 0, point)
            self.assertEqual(list((out / "tmp").glob("*")) if (out / "tmp").exists() else [], [])

    def test_kill_during_update_keeps_previous_release(self):
        spec_d = load_spec("stacked_crossing")
        spec = write_spec(spec_d, self.tmp / "spec.json")
        out = self.tmp / "out"
        _, old = run_cli("compile", "--fixture-file", spec, "--out", out, check=0)
        spec_d["features"][3]["shape"]["profile"] = [[-15000, 7200]]
        write_spec(spec_d, spec)
        self._kill(out, spec, "current")
        assert_no_corruption(self, out)
        from compiler.build import current_release
        self.assertEqual(current_release(out).name, old["release"])                # old complete state
        _, new = run_cli("compile", "--fixture-file", spec, "--out", out, check=0)
        self.assertNotEqual(new["release"], old["release"])
        self.assertEqual(run_cli("verify", "--fixture-file", spec, "--out", out)[0], 0)

    def test_concurrent_compile_refused_while_locked(self):
        from compiler.store import OutputLock
        out = self.tmp / "locked"
        with OutputLock(out):
            code, r = run_cli("compile", "--fixture", "flat_terrain", "--out", out)
        self.assertEqual((code, r.get("error")), (2, "StoreError"))
        self.assertFalse((out / "CURRENT").exists())
        run_cli("compile", "--fixture", "flat_terrain", "--out", out, check=0)      # lock released with holder


if __name__ == "__main__":
    unittest.main()
