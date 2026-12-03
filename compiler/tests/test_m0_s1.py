"""TASK M0-S1: fail-first regression tests for reviews/M0-review-2.md findings A, F, G, H, I (state/identity commit and
coordinate boundary), following compiler/ADR-reassessment.md sections 2 and 3.

The CLI-level tests (A, F, I-legacy, H, G) exercise stable public behaviour and were run against the pre-S1 code; the
recorded failures are in handoffs/M0-S1-1.md. Tests that inspect the new commit-object format necessarily fail on the
old code by absence of that format.
"""
import json
import random
import shutil
import signal
import subprocess
import unittest
from pathlib import Path

import numpy as np

from compiler import canon, fixtures
from compiler import coordinates as C

from .helpers import PY, REPO, TmpCase, load_spec, run_cli, write_spec

ROAD = "syn-roads"
POOL = ["b", "c", "d", "e", "f", "g"]          # extra keys; each has a fixed, non-overlapping place


def spec_with(extra):
    d = load_spec("stacked_crossing")
    for k in extra:
        slot = POOL.index(k)
        d["features"].append(fixtures._strip(k, "road", "OBSERVED", "x", 200000, 230000, c=200000 + 20000 * slot))
    return d


def ids_by_key(release_dir):
    feats = json.loads((Path(release_dir) / "features.json").read_bytes())["features"]
    return {tuple(f["external_keys"][0]): f["feature_id"] for f in feats}


def serial(fid):
    return int(fid.rsplit("-", 1)[1])


def compile_ok(spec_path, out):
    code, r = run_cli("compile", "--fixture-file", spec_path, "--out", out)
    if code != 0:
        raise AssertionError(f"compile failed: {r}")
    return r


def driver(out, spec, point):
    from .test_crash import DRIVER
    return subprocess.run([PY, "-I", "-B", "-c", DRIVER, str(REPO), str(out), str(spec), point],
                          capture_output=True, text=True)


def ref_commit_digest(out):
    return json.loads((Path(out) / "CURRENT").read_bytes())["commit"]


def cas_path(out, digest):
    h = canon.hex_of(digest)
    return Path(out) / "cas" / canon.DIGEST_ALGO / h[:2] / h


def put_commit(out, rec):
    """Store a (forged) commit object the way the writer does: CAS blob + commits/ index entry."""
    from compiler.store import CAS, atomic_write_bytes
    b = canon.canonical_bytes(rec)
    d = CAS(Path(out)).put(b)
    atomic_write_bytes(Path(out) / "commits" / canon.hex_of(d), b)
    return d


def write_ref(out, digest):
    from compiler.store import atomic_write_bytes
    atomic_write_bytes(Path(out) / "CURRENT", canon.canonical_bytes(
        {"schema": "o3e.ref", "schema_version": 1, "commit": digest}))


# ---- A: recovery to an older generation must never reissue IDs ---------------------------------------------------
class A_RecoveryHWM(TmpCase):
    def _run(self, lose_pointer):
        p = self.tmp / "s.json"
        out = self.tmp / "out"
        ra = compile_ok(write_spec(spec_with([]), p), out)
        rb = compile_ok(write_spec(spec_with(["b"]), p), out)
        idb = ids_by_key(rb["release_dir"])[(ROAD, "b")]
        if lose_pointer:
            (out / "CURRENT").unlink()
        code, r = run_cli("recover", "--out", out, "--release", Path(ra["release_dir"]).name)
        self.assertEqual(code, 0, r)
        rc = compile_ok(write_spec(spec_with(["c"]), p), out)
        ids = ids_by_key(rc["release_dir"])
        idc = ids[(ROAD, "c")]
        self.assertNotEqual(idc, idb, "serial issued to b on the abandoned branch was reissued")
        self.assertGreater(serial(idc), serial(idb))
        for k, v in ids_by_key(ra["release_dir"]).items():
            self.assertEqual(ids[k], v, k)
        from compiler import workspace
        led = workspace.ledger_of(out, workspace.read_current(out), "o3e-default")
        self.assertEqual(led.entries[idb]["status"], "abandoned")          # tombstoned, lineage kept
        self.assertEqual(led.resolve(idb), [])
        self.assertEqual(run_cli("verify", "--fixture-file", p, "--out", out)[0], 0)

    def test_recover_older_release_with_intact_pointer(self):
        self._run(lose_pointer=False)

    def test_recover_older_release_after_pointer_loss(self):
        self._run(lose_pointer=True)


# ---- F: lost first CURRENT after a crash must never restart genesis ----------------------------------------------
class F_LostFirstPointer(TmpCase):
    def test_kill_after_ref_switch_then_lose_pointer(self):
        p = write_spec(spec_with(["b"]), self.tmp / "s.json")
        out = self.tmp / "out"
        r = driver(out, p, "after_current")
        self.assertEqual(r.returncode, -signal.SIGKILL, r.stderr)
        first = max(serial(f) for f in ids_by_key(next((out / "releases").iterdir())).values())
        (out / "CURRENT").unlink()
        code, res = run_cli("compile", "--fixture-file", write_spec(spec_with(["c"]), p), "--out", out)
        self.assertEqual(code, 2, res)
        self.assertIn("LEDGER_LOST", res.get("detail", ""))
        code, res = run_cli("recover", "--out", out)                        # default: roll forward
        self.assertEqual(code, 0, res)
        rc = compile_ok(p, out)
        self.assertGreater(serial(ids_by_key(rc["release_dir"])[(ROAD, "c")]), first)

    def test_kill_after_commit_object_before_ref(self):
        p = write_spec(spec_with([]), self.tmp / "s.json")
        clean = compile_ok(p, self.tmp / "clean")
        out = self.tmp / "out"
        r = driver(out, p, "commit")
        self.assertEqual(r.returncode, -signal.SIGKILL, r.stderr)
        self.assertFalse((out / "CURRENT").exists())
        code, res = run_cli("compile", "--fixture-file", p, "--out", out)
        self.assertEqual(code, 2, res)                                       # indistinguishable from F: refuse
        self.assertEqual(run_cli("recover", "--out", out)[0], 0)
        self.assertEqual(compile_ok(p, out)["release"], clean["release"])   # roll forward == clean

    def test_kill_after_publish_before_commit_object(self):
        p = write_spec(spec_with([]), self.tmp / "s.json")
        out = self.tmp / "out"
        r = driver(out, p, "published")
        self.assertEqual(r.returncode, -signal.SIGKILL, r.stderr)
        orphan = next((out / "releases").iterdir())
        self.assertEqual(run_cli("compile", "--fixture-file", p, "--out", out)[0], 2)
        self.assertEqual(run_cli("recover", "--out", out)[0], 2)            # no commit object to roll forward to
        self.assertEqual(run_cli("recover", "--out", out, "--release", orphan.name)[0], 0)
        r2 = compile_ok(p, out)
        self.assertEqual(ids_by_key(r2["release_dir"]), ids_by_key(orphan))
        self.assertEqual(run_cli("verify", "--fixture-file", p, "--out", out)[0], 0)


# ---- I: a valid-looking pointer naming a different ledger must be refused ----------------------------------------
class I_PointerBinding(TmpCase):
    def _two(self):
        p = self.tmp / "s.json"
        out = self.tmp / "out"
        ra = compile_ok(write_spec(spec_with([]), p), out)
        rb = compile_ok(write_spec(spec_with(["b"]), p), out)
        return p, out, ra, rb

    def _refused(self, p, out):
        self.assertEqual(run_cli("compile", "--fixture-file", p, "--out", out)[0], 2)
        self.assertNotEqual(run_cli("verify", "--fixture-file", p, "--out", out)[0], 0)

    def test_legacy_three_field_pointer_with_foreign_ledger(self):
        p, out, ra, rb = self._two()
        ma = json.loads((Path(ra["release_dir"]) / "manifest.json").read_bytes())
        mb = json.loads((Path(rb["release_dir"]) / "manifest.json").read_bytes())
        self.assertNotEqual(ma["identity"]["ledger"]["digest"], mb["identity"]["ledger"]["digest"])
        name = Path(ra["release_dir"]).name
        (out / "CURRENT").write_bytes(canon.canonical_bytes({
            "schema": "o3e.current", "schema_version": 1, "release": name, "manifest": "sha256:" + name,
            "ledger": mb["identity"]["ledger"]["digest"]}))
        self._refused(p, out)

    def test_forged_commit_with_foreign_ledger(self):
        p, out, ra, rb = self._two()
        cb = json.loads(cas_path(out, ref_commit_digest(out)).read_bytes())
        forged = dict(cb, release=Path(ra["release_dir"]).name, manifest="sha256:" + Path(ra["release_dir"]).name,
                      generation=cb["generation"] + 1)
        write_ref(out, put_commit(out, forged))
        self._refused(p, out)

    def test_fork_two_commits_same_generation(self):
        p, out, ra, rb = self._two()
        cb = json.loads(cas_path(out, ref_commit_digest(out)).read_bytes())
        ma = json.loads((Path(ra["release_dir"]) / "manifest.json").read_bytes())["identity"]["ledger"]
        name = Path(ra["release_dir"]).name
        put_commit(out, dict(cb, release=name, manifest="sha256:" + name, ledger=ma["digest"],
                             ledger_head=ma["head"], next_serial=ma["next_serial"]))     # same generation as B
        code, r = run_cli("compile", "--fixture-file", p, "--out", out)
        self.assertEqual(code, 2, r)
        self.assertIn("FORK_DETECTED", r.get("detail", ""))

    def test_legacy_pointer_dir_migrates_only_by_explicit_recover(self):
        p, out, ra, rb = self._two()
        ids_b = ids_by_key(rb["release_dir"])
        shutil.rmtree(out / "commits")
        for blob in (out / "cas").rglob("*"):
            if blob.is_file() and blob.read_bytes().endswith(b'"schema":"o3e.commit","schema_version":1}'):
                blob.unlink()
        mb = json.loads((Path(rb["release_dir"]) / "manifest.json").read_bytes())
        name = Path(rb["release_dir"]).name
        (out / "CURRENT").write_bytes(canon.canonical_bytes({                 # an M0-fix (o3e.current/1) workspace
            "schema": "o3e.current", "schema_version": 1, "release": name, "manifest": "sha256:" + name,
            "ledger": mb["identity"]["ledger"]["digest"]}))
        code, r = run_cli("compile", "--fixture-file", p, "--out", out)
        self.assertEqual(code, 2, r)
        self.assertIn("LEGACY_POINTER", r.get("detail", ""))
        self.assertEqual(run_cli("recover", "--out", out, "--release", name)[0], 0)
        rc = compile_ok(p, out)
        self.assertEqual(ids_by_key(rc["release_dir"]), ids_b)
        self.assertEqual(run_cli("verify", "--fixture-file", p, "--out", out)[0], 0)

    def test_all_commit_objects_deleted_manifests_kept(self):
        p, out, ra, rb = self._two()
        idb = ids_by_key(rb["release_dir"])[(ROAD, "b")]
        shutil.rmtree(out / "commits")
        for blob in (out / "cas").rglob("*"):
            if blob.is_file() and blob.read_bytes().endswith(b'"schema":"o3e.commit","schema_version":1}'):
                blob.unlink()
        self.assertEqual(run_cli("compile", "--fixture-file", p, "--out", out)[0], 2)
        self.assertEqual(run_cli("recover", "--out", out)[0], 2)            # nothing to roll forward to
        self.assertEqual(run_cli("recover", "--out", out, "--release", Path(ra["release_dir"]).name)[0], 0)
        rc = compile_ok(write_spec(spec_with(["c"]), p), out)
        self.assertGreater(serial(ids_by_key(rc["release_dir"])[(ROAD, "c")]), serial(idb))


# ---- model-based randomized test of the state machine (ADR-reassessment section 2 acceptance) ---------------------
class _Crash(BaseException):
    """Simulated process death at a commit write boundary (BaseException: no `except Exception` swallows it)."""


class StateModel(TmpCase):
    """Random sequences of {compile(random key set), crash at each write boundary, delete a random subset of CURRENT /
    releases / CAS ledger blobs / commit objects, recover (roll forward or explicit)}. After every step:
    (a) no fid is ever bound to a different CREATE alias set (against every ledger that ever survived on disk);
    (b) the surviving HWM never decreases except by a deletion step, a started ledger starts at >= HWM, and every
        successful compile / explicit recovery commits next_serial >= the HWM it started from;
    (c) startup either fails closed or yields a state equal to some commit object (genesis only with no evidence).
    Information-theoretic limit (documented): serials that no surviving file claims are unknowable; after a deletion
    the model forgets history at serials >= the surviving HWM, and total loss of all evidence is a new workspace."""
    POINTS = ("staged", "published", "committed", "switched")

    def _ledgers(self, out):
        from compiler import workspace
        from compiler.identity import IdentityError, IdentityLedger
        for p in workspace.scan(out, "o3e-default").ledgers:
            try:
                yield IdentityLedger.from_bytes(p.read_bytes())
            except (OSError, IdentityError):
                continue

    def _harvest(self, out, history, ctx):
        for led in self._ledgers(out):
            for e in led.events:
                if e["type"] == "CREATE":
                    al = frozenset(map(tuple, e["aliases"]))
                    old = history.setdefault(e["fid"], al)
                    self.assertEqual(old, al, f"{ctx}: {e['fid']} rebound from {sorted(old)} to {sorted(al)}")

    def _startup(self, out, ctx):
        from compiler import workspace
        from compiler.identity import IdentityError
        from compiler.store import OutputLock, StoreError
        ev = workspace.scan(out, "o3e-default")
        with OutputLock(out):
            try:
                led, c = workspace.load_ledger(out, "o3e-default")
            except (IdentityError, StoreError):
                return None                                          # fails closed
        if c is None:
            self.assertFalse(ev.any, f"{ctx}: genesis although evidence exists")
        else:
            self.assertIn(c.digest, ev.commits, f"{ctx}: started from something that is not a commit object")
        self.assertGreaterEqual(led.next_serial, ev.hwm, f"{ctx}: allocation would start below the HWM")
        return led

    def _delete(self, out, rng):
        cands = [out / "CURRENT"]
        for parent in (out / "releases", out / "commits"):
            if parent.is_dir():
                cands += sorted(parent.iterdir())
        if (out / "cas").is_dir():
            for b in sorted((out / "cas").rglob("*")):
                if b.is_file():
                    data = b.read_bytes()
                    if data.endswith(b'"schema":"o3e.commit","schema_version":1}') or \
                            data.endswith(b'"schema":"o3e.identity_ledger","schema_version":1}'):
                        cands.append(b)
        for p in cands:
            if p.exists() and rng.random() < 0.3:
                shutil.rmtree(p) if p.is_dir() else p.unlink()

    def _run(self, seed, steps):
        from compiler import build, pipeline, workspace
        from compiler.identity import IdentityError
        from compiler.store import StoreError
        rng = random.Random(seed)
        out = self.tmp / f"m{seed}"
        spec = self.tmp / f"s{seed}.json"
        history, hwm_prev, log = {}, 1, []
        for step in range(steps):
            op = rng.choice(["compile"] * 4 + ["crash"] * 3 + ["delete"] * 2 + ["recover", "recover_explicit"])
            ctx = f"seed {seed} step {step} {op} after {log[-6:]}"
            hwm_before = workspace.scan(out, "o3e-default").hwm
            n_log = len(log)
            if op in ("compile", "crash"):
                write_spec(spec_with(sorted(rng.sample(POOL, rng.randint(0, len(POOL))))), spec)
                point = rng.choice(self.POINTS) if op == "crash" else None

                def hook(name, point=point):
                    if name == point:
                        raise _Crash(name)
                build._CRASH_HOOK = hook if point else None
                try:
                    pipeline.compile_fixture(spec, out)
                    log.append(op)
                except _Crash:
                    log.append(f"crash@{point}")
                except (IdentityError, StoreError) as e:
                    log.append(f"{op}:refused:{str(e)[:20]}")
                finally:
                    build._CRASH_HOOK = None
            elif op == "delete":
                self._delete(out, rng)
                log.append(op)
            else:
                try:
                    if op == "recover":
                        workspace.recover(out)
                    else:
                        rels = sorted((out / "releases").iterdir()) if (out / "releases").is_dir() else []
                        if not rels:
                            log.append(op + ":none")
                            continue
                        workspace.recover(out, rng.choice(rels).name)
                    log.append(op)
                except (IdentityError, StoreError) as e:
                    log.append(f"{op}:refused:{str(e)[:20]}")
            if op in ("compile", "recover_explicit") and len(log) > n_log and log[-1] == op:
                # (b) a successful compile or explicit recovery commits next_serial >= the HWM it started from
                # (RESERVE / RECOVER), so the claim survives loss of the evidence that raised it
                self.assertGreaterEqual(workspace.read_current(out).next_serial, hwm_before, ctx)
            ev = workspace.scan(out, "o3e-default")
            self._harvest(out, history, ctx)                                           # (a)
            if op == "delete":
                if not ev.any:
                    history.clear()                                                    # new workspace
                history = {f: a for f, a in history.items() if serial(f) < ev.hwm}
            else:
                self.assertGreaterEqual(ev.hwm, hwm_prev, f"{ctx}: HWM decreased")    # (b)
            hwm_prev = ev.hwm
            self._startup(out, ctx)                                                    # (c)
        return log

    def test_random_sequences(self):
        logs = [self._run(seed, 24) for seed in (11, 12, 13)]
        flat = [x.split(":")[0] for lg in logs for x in lg]
        for kind in ("compile", "delete", "recover", "recover_explicit"):            # the model was exercised
            self.assertIn(kind, flat)
        self.assertTrue(any(x.startswith("crash@") for x in flat))


# ---- G: ledger records are immutable to callers; replay type-checks decisions ------------------------------------
def _obs(key):
    from compiler.observations import Kind, Observation, Provenance
    pv = Provenance("src-a", "1", "2026", "synthetic", "CC0-1.0", "t", ("gen@1",))
    pos = np.array([[0, 0, 0], [10, 0, 0], [0, 10, 0]], dtype=np.int64) + 10 ** 6
    return Observation(key, "road", Kind.OBSERVED, "sha256:" + "0" * 64, pos, np.array([[0, 1, 2]], np.int64), pv)


class G_LedgerImmutability(unittest.TestCase):
    def _led(self):
        from compiler.identity import IdentityLedger
        led = IdentityLedger("t")
        led.reconcile([_obs("a"), _obs("b")])
        return led

    def test_exported_record_cannot_alter_committed_events(self):
        from compiler.identity import IdentityLedger
        led = self._led()
        before = led.canonical_bytes()
        rec = led.to_record()
        rec["events"][0]["reason"] = "tampered"
        rec["events"][0]["aliases"][0][1] = "zz"
        self.assertEqual(led.canonical_bytes(), before)
        IdentityLedger.from_bytes(led.canonical_bytes())                    # still replays

    def test_input_record_aliasing_after_load(self):
        from compiler.identity import IdentityLedger
        led = self._led()
        rec = json.loads(led.canonical_bytes())
        led2 = IdentityLedger.from_record(rec)
        before = led2.canonical_bytes()
        rec["events"][0]["reason"] = "tampered"
        rec["events"][0]["aliases"][0][1] = "zz"
        self.assertEqual(led2.canonical_bytes(), before)
        self.assertEqual(led2.events[0]["aliases"][0][1], "a")

    def _replay_with(self, mutate):
        from compiler.identity import IdentityError, IdentityLedger
        led = self._led()
        fa = led.fid_of(("src-a", "a"))
        led.add_alias(fa, ("src-z", "z"), reason="r")
        led.move_alias(("src-z", "z"), led.fid_of(("src-a", "b")), reason="r")
        rec = json.loads(led.canonical_bytes())
        mutate(rec, led)
        with self.assertRaises(IdentityError):
            IdentityLedger.from_record(rec)

    def _rechain(self, rec):
        head = canon.digest_obj(["o3e.identity_ledger.genesis", rec["authority"]])
        for ev in rec["events"]:
            ev["prev"] = head
            head = canon.digest_obj(ev)
        rec["head"] = head

    def test_truthy_non_bool_reuse_flag_rejected_on_replay(self):
        def m(rec, led):
            ev = next(e for e in rec["events"] if e["type"] == "ALIAS")
            ev["reuse_released"] = 1
            self._rechain(rec)
        self._replay_with(m)

    def test_bool_serial_rejected_on_replay(self):
        def m(rec, led):
            rec["events"][0]["serial"] = True
            self._rechain(rec)
        self._replay_with(m)

    def test_move_of_unbound_alias_is_identity_error(self):
        from compiler.identity import IdentityError
        led = self._led()
        with self.assertRaises(IdentityError):
            led.move_alias(("src-q", "never-bound"), led.fid_of(("src-a", "a")), reason="r")


# ---- H: coordinate ingress is ndarray float64/int64 only; frames are oriented ENU --------------------------------
FRAME = C.LocalFrame.from_record(fixtures.FRAME)


class H_CoordinateBoundary(unittest.TestCase):
    def test_float32_ndarray_row_nested_in_list_rejected(self):
        x = C.dequantize_ecef(np.array([list(FRAME.origin_q)], np.int64))[0]
        with self.assertRaises(C.PrecisionError):
            C.quantize_ecef([x.astype(np.float32), [float(v) for v in x]])
        with self.assertRaises(C.PrecisionError):
            C.quantize_ecef([[float(v) for v in x]])                       # plain sequences are not an ingress
        with self.assertRaises(C.PrecisionError):
            C.quantize_ecef(np.array([x.astype(np.float32), x], dtype=object))
        with self.assertRaises(C.PrecisionError):
            FRAME.local_to_ecef_q([np.zeros(3, np.float32)])

    def test_structured_longdouble_and_subclass_dtypes_rejected(self):
        st = np.zeros((1,), dtype=[("x", "f4"), ("y", "f4"), ("z", "f4")])
        for bad in (st, np.zeros((1, 3), np.longdouble) if np.dtype(np.longdouble).itemsize > 8 else st,
                    np.ma.masked_array(np.zeros((1, 3)), mask=False)):
            with self.assertRaises(C.PrecisionError, msg=repr(bad)):
                C.quantize_ecef(bad)
        with self.assertRaises(C.PrecisionError):
            C.validate_quanta([[1, 2, 3]], "q")
        with self.assertRaises(C.PrecisionError):
            C.validate_quanta(np.array([[1, 2, 3]], dtype=object), "q")

    def test_reflected_swapped_and_rotated_bases_rejected(self):
        b = FRAME.basis
        bad = {"reflected E": np.array([-b[0], b[1], b[2]]), "swapped E/N": np.array([b[1], b[0], b[2]]),
               "swapped E/U": np.array([b[2], b[1], b[0]]),
               "rotated 1 deg about U": np.array([np.cos(0.01745) * b[0] + np.sin(0.01745) * b[1],
                                                  -np.sin(0.01745) * b[0] + np.cos(0.01745) * b[1], b[2]])}
        for name, m in bad.items():
            # re-orthonormalize exactly enough to pass the orthonormality check, so only orientation is wrong
            q, r = np.linalg.qr(m.T)
            m2 = (q * np.sign(np.diag(r))).T
            with self.assertRaises(C.FrameError, msg=name):
                C.LocalFrame(FRAME.origin_q, tuple(float(v).hex() for v in m2.ravel()))
        C.LocalFrame(FRAME.origin_q, FRAME.basis_hex)                        # the true ENU still passes

    def test_frame_from_geodetic_passes_orientation_check_worldwide(self):
        rng = random.Random(3)
        for _ in range(40):
            lat, lon, h = rng.uniform(-89.0, 89.0), rng.uniform(-180.0, 180.0), rng.uniform(-400.0, 9000.0)
            C.frame_from_geodetic(lat, lon, h)


if __name__ == "__main__":
    unittest.main()
