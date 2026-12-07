"""RUST-3b: regression tests for the findings of reviews/R-RUST3.md (one class per finding).

F1 ownership cache keyed by the gate engine (warm cache never bypasses shadow / rollback); F2 required native execution
(missing/incompatible library is a hard failure in accel/shadow, symbol capabilities checked per mode); F3 no global hook
patching (concurrent calls isolated); F4 FFI boundary contract (shapes, lengths, alignment, non-null, initialized outputs,
non-aliasing, checked lengths); F5 independent fallback-mask comparison + vector runner exit status; F6 mutations through
the public shadow entry. Native-dependent classes skip when the library is not built, unless O3E_REQUIRE_NATIVE=1 (CI),
which turns a missing library into an import-time failure. Integration (Rotterdam slice compile, ~2 min):
O3E_RUST3B_PIPELINE=1."""
import ctypes as C
import json
import os
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

import numpy as np

from compiler import canon, native_bridge as NB, ownership_exact as OX
from compiler.build import Builder
from compiler.tests import fixtures_rca as F

LIB, WHY = NB.load_library()
if LIB is None and os.environ.get("O3E_REQUIRE_NATIVE") == "1":
    raise RuntimeError(f"O3E_REQUIRE_NATIVE=1 but the native library is unavailable: {WHY}")
REPO = Path(__file__).resolve().parents[2]
T_V = OX.DEFAULT_POLICY.t_v
VL = 2 ** 45
RUNNER = Path(os.environ.get("O3E_RUST3VEC", "/home/tecnagamer/open3dearth-data/build/rust-target/release/examples/rust3vec"))
TMP = os.environ.get("O3E_TEST_TMP")
_FIXTURES = sorted(set(list(F.MUST_FAIL) + list(F.MUST_PASS) + ["steep_flat_straddle"]))


class _Env:
    """Temporarily set/unset environment variables (restored on exit)."""

    def __init__(self, **kv):
        self.kv, self.old = kv, {}

    def __enter__(self):
        for k, v in self.kv.items():
            self.old[k] = os.environ.get(k)
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        return self

    def __exit__(self, *a):
        for k, v in self.old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


# ---- F1: cache key ----------------------------------------------------------------------------------------------------
class CacheVariant(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory(prefix="o3e-r3b-", dir=TMP)
        self.b = Builder(Path(self._td.name))

    def tearDown(self):
        self._td.cleanup()

    def _run(self, variant, payload):
        calls = []

        def fn():
            calls.append(1)
            return payload
        d, k = self.b.run("ownership", "v1", {"x": 1}, fn, variant=variant)
        return d, k, len(calls)

    def test_default_variant_entry_is_byte_identical_to_the_legacy_format(self):
        d, k, n = self._run(None, b"off-report")
        self.assertEqual(n, 1)
        entry = self.b.actions_dir / f"{canon.hex_of(k)}.json"
        self.assertEqual(entry.read_bytes(), canon.canonical_bytes({"key": k, "name": "ownership", "digest": d,
                                                                    "size": len(b"off-report")}))
        self.assertEqual(sorted(p.name for p in self.b.actions_dir.iterdir()), [entry.name])

    def test_engines_never_share_cached_verdicts_and_rollback_reuses_the_off_entry(self):
        shadow = {"gate": "shadow", "native": {"sha256": "a" * 64}}
        accel = {"gate": "accel", "native": {"sha256": "a" * 64}}
        accel2 = {"gate": "accel", "native": {"sha256": "b" * 64}}
        d0, k0, n0 = self._run(None, b"R")
        d1, k1, n1 = self._run(shadow, b"R")          # warm off entry must NOT satisfy a shadow run
        d2, k2, n2 = self._run(accel, b"R")
        d3, k3, n3 = self._run(accel2, b"R")          # a different native implementation re-runs
        d4, k4, n4 = self._run(None, b"R")            # rollback to off: the off entry, no execution
        d5, k5, n5 = self._run(shadow, b"R")          # a completed shadow comparison of the same inputs is reusable
        self.assertEqual((n0, n1, n2, n3, n4, n5), (1, 1, 1, 1, 0, 0))
        self.assertEqual(len({k0, k1, k2, k3, k4, k5}), 1, "the recorded action key (manifest bytes) must not change")

    def test_variant_entry_with_foreign_variant_is_a_miss(self):
        v = {"gate": "shadow", "native": {"sha256": "a" * 64}}
        d, k, _ = self._run(v, b"R")
        entries = list(self.b.actions_dir.iterdir())
        self.assertEqual(len(entries), 1)
        rec = json.loads(entries[0].read_bytes())
        rec["variant"] = {"gate": "accel", "native": {"sha256": "a" * 64}}
        entries[0].write_bytes(canon.canonical_bytes(rec))
        self.assertEqual(self._run(v, b"R")[2], 1)


@unittest.skipIf(LIB is None, f"native library not built: {WHY}")
class EngineIdentity(unittest.TestCase):
    def test_variant_distinguishes_mode_check_level_and_library_digest(self):
        off = NB.engine(mode="off", check="off")
        self.assertIsNone(off.variant())
        vs = [NB.engine(mode=m, check=c, lib=LIB).variant() for m, c in (("accel", "off"), ("shadow", "off"),
                                                                      ("off", "decision"), ("off", "full"))]
        self.assertEqual(len({canon.digest_obj(v) for v in vs}), 4)
        for v in vs:
            self.assertEqual(v["native"]["sha256"], LIB.identity["sha256"])
            self.assertTrue(v["bridge"].startswith("sha256:"))

    def test_env_snapshot_and_strict_mode_values(self):
        with _Env(O3E_NATIVE_GATE="shadow", O3E_NATIVE_GATE_CHECK=None):
            e = NB.engine()
        self.assertEqual(e.mode, "shadow")
        for bad in ("shadwo", "1", "on"):
            with _Env(O3E_NATIVE_GATE=bad), self.assertRaises(ValueError):
                NB.engine()


# ---- F2: required native execution ------------------------------------------------------------------------------------
class RequiredNative(unittest.TestCase):
    def test_shadow_and_accel_with_missing_library_fail_hard(self):
        claims, xs = F.party_walls()
        with _Env(O3E_NATIVE_LIB="/nonexistent/libo3e_core.so"):
            for mode in ("shadow", "accel"):
                with _Env(O3E_NATIVE_GATE=mode):
                    with self.assertRaises(NB.NativeUnavailable, msg=mode):
                        NB.validate(claims, xs, F.FRAME)
                    with self.assertRaises(NB.NativeUnavailable, msg=mode):
                        NB.engine()
                with self.assertRaises(NB.NativeUnavailable, msg=mode):
                    NB.validate_accelerated(claims, xs, F.FRAME, mode=mode)

    @unittest.skipIf(LIB is None, f"native library not built: {WHY}")
    def test_symbol_capabilities_are_checked_per_mode(self):
        class Rust2Only:                                 # an ABI v1 RUST-2 library: no RUST-3 symbols
            def __init__(self, dll):
                self._dll = dll

            def __getattr__(self, k):
                if k in ("o3e_box_pairs", "o3e_gate_classify_full"):
                    raise AttributeError(k)
                return getattr(self._dll, k)
        lib2 = NB._Lib(LIB.path, dll=Rust2Only(C.CDLL(LIB.path)))
        self.assertEqual(sorted(lib2.caps), ["rust2"])
        rep, rec = NB.validate_crosschecked(*F.party_walls(), F.FRAME, level="decision", lib=lib2)
        self.assertTrue(rec["native"])                   # RUST-2 cross-check still works with a RUST-2 library
        self.assertEqual(rec["mismatches"], 0)
        with self.assertRaises(NB.NativeUnavailable):
            NB.validate_accelerated(*F.party_walls(), F.FRAME, mode="shadow", lib=lib2)
        with self.assertRaises(NB.NativeUnavailable):
            NB.engine(mode="accel", lib=lib2)


# ---- F3: isolation ----------------------------------------------------------------------------------------------------
class _Counting:
    """Library wrapper counting classify_full/box_pairs calls; optionally blocks the first classify_full call."""

    def __init__(self, lib, gate=None):
        self._lib, self.calls, self.gate, self.entered = lib, 0, gate, threading.Event()
        self.path, self.identity, self.caps = lib.path, lib.identity, lib.caps

    def classify_full(self, *a, **k):
        self.calls += 1
        if self.gate is not None:
            self.entered.set()
            if not self.gate.wait(60):
                raise RuntimeError("test gate timeout")
        return self._lib.classify_full(*a, **k)

    def box_pairs(self, *a, **k):
        self.calls += 1
        return self._lib.box_pairs(*a, **k)

    def __getattr__(self, k):
        return getattr(self._lib, k)


@unittest.skipIf(LIB is None, f"native library not built: {WHY}")
class Isolation(unittest.TestCase):
    def test_off_call_during_a_paused_shadow_call_is_pure_python_and_not_credited(self):
        claims, xs = F.r03_coplanar_2cm()
        solo = _Counting(LIB)
        _, rec_solo = NB.validate_accelerated(claims, xs, F.FRAME, mode="shadow", lib=solo)
        self.assertGreater(solo.calls, 0)
        gate = threading.Event()
        lib = _Counting(LIB, gate)
        box = {}

        def shadow():
            try:
                box["r"] = NB.validate_accelerated(claims, xs, F.FRAME, mode="shadow", lib=lib)
            except Exception as e:                       # noqa: BLE001 (re-raised in the main thread)
                box["e"] = e
        t = threading.Thread(target=shadow)
        t.start()
        try:
            self.assertTrue(lib.entered.wait(60))
            self.assertIs(OX._classify.__globals__, vars(OX))
            self.assertEqual(OX._classify.__code__.co_filename, OX.__file__)   # module never patched
            n0 = lib.calls
            with _Env(O3E_NATIVE_GATE=None, O3E_NATIVE_GATE_CHECK=None):
                off = NB.validate(claims, xs, F.FRAME)
            self.assertEqual(lib.calls, n0, "an off call reached the shadow call's native kernels")
            self.assertEqual(canon.canonical_bytes(off), canon.canonical_bytes(OX.validate(claims, xs, F.FRAME)))
        finally:
            gate.set()
            t.join(120)
        self.assertNotIn("e", box, box.get("e"))
        rec = box["r"][1]
        for k in ("box_calls", "box_pairs", "classify_calls", "classify_pairs"):
            self.assertEqual(rec["accel"][k], rec_solo["accel"][k], k)

    def test_concurrent_shadow_calls_keep_their_own_kernels(self):
        claims, xs = F.r03_coplanar_2cm()
        good, bad = _Counting(LIB), _Mut(LIB, "cls")
        out = {}

        def run(name, lib):
            try:
                out[name] = NB.validate_accelerated(claims, xs, F.FRAME, mode="shadow", lib=lib)
            except NB.NativeDisagreement as e:
                out[name] = e
        ts = [threading.Thread(target=run, args=(n, l)) for n, l in (("good", good), ("bad", bad)) for _ in range(1)]
        for t in ts:
            t.start()
        for t in ts:
            t.join(120)
        self.assertIsInstance(out["bad"], NB.NativeDisagreement)
        self.assertIsInstance(out["good"], tuple)
        self.assertEqual(out["good"][1]["mismatches"], 0)


# ---- F4: FFI contract -------------------------------------------------------------------------------------------------
class _MockDll:
    """Stands in for the CDLL: records every call's pointer arguments; checks outputs are zero on entry."""
    o3e_abi_version = staticmethod(lambda: NB.ABI_VERSION)

    def __init__(self):
        self.calls = []
        for name in ("o3e_gate_classify", "o3e_gate_classify_idx", "o3e_gate_steep", "o3e_pred_signs",
                     "o3e_box_pairs", "o3e_gate_classify_full"):
            setattr(self, name, self._fn(name))

    def _fn(self, name):
        dll = self

        class Fn:
            argtypes = restype = None

            def __call__(self, *args):
                snap = None
                if name == "o3e_gate_classify_full":       # outputs as seen on entry (buffers are freed afterwards)
                    n = args[4]                              # ABI v2: (a, a_len, b, b_len, n, t_v, thr, cls, ...)
                    snap = [list((ct * n).from_address(p.value)) for p, ct in
                            zip(args[7:14:2], (C.c_int8, C.c_double, C.c_double, C.c_uint8))]
                dll.calls.append((name, args, snap))
                return 0
        return Fn()


def _addr(p):
    return p.value if isinstance(p, C.c_void_p) else p


@unittest.skipIf(LIB is None, f"native library not built: {WHY}")
class FfiContract(unittest.TestCase):
    def _mock(self):
        m = _MockDll()
        return NB._Lib(LIB.path, dll=m), m

    def _misaligned(self, a):
        raw = np.zeros(a.nbytes + 8, np.uint8)
        v = raw[1:1 + a.nbytes].view(a.dtype).reshape(a.shape)
        v[...] = a
        self.assertNotEqual(v.ctypes.data % a.dtype.alignment, 0)
        return v

    def test_pointers_reaching_the_boundary_are_non_null_aligned_and_outputs_zeroed(self):
        lib, m = self._mock()
        A = np.arange(2 * 9, dtype=np.int64).reshape(2, 3, 3)
        lib.classify_full(self._misaligned(A), self._misaligned(A + 1), T_V)
        lib.classify_full(np.zeros((0, 3, 3), np.int64), np.zeros((0, 3, 3), np.int64), T_V)
        lib.box_pairs(self._misaligned(np.zeros((3, 2))), np.ones((3, 2)), np.arange(3))
        lib.box_pairs(np.zeros((0, 2)), np.zeros((0, 2)), np.zeros(0, np.int64))        # empty sweep: count non-null
        lib.classify(A, A, T_V); lib.steep(A, A, 1, 2); lib.pred(0, A, None, [])
        lib.classify_idx(A, np.array([[0, 1]]), T_V)
        self.assertEqual(len(m.calls), 8)
        for name, args, _ in m.calls:
            for a in args:
                if isinstance(a, C.c_void_p):
                    self.assertIsNotNone(a.value, name)
                    self.assertEqual(a.value % 8, 0, name)
        name, args, snap = m.calls[0]                    # classify_full outputs initialized (zero) on entry
        self.assertEqual(snap, [[0] * args[4]] * 4)

    def test_shapes_lengths_and_dtypes_are_rejected_before_the_call(self):
        lib, m = self._mock()
        A = np.zeros((4, 3, 3), np.int64)
        for a, b in ((A, A[:3]), (A[:, :, :2], A[:, :, :2]), (A.reshape(4, 9), A.reshape(4, 9)),
                     (A.astype(float), A.astype(float))):
            with self.assertRaises((ValueError, TypeError)):
                lib.classify_full(a, b, T_V)
            with self.assertRaises((ValueError, TypeError)):
                lib.classify(a, b, T_V)
        with self.assertRaises(ValueError):
            lib.box_pairs(np.zeros((3, 2)), np.zeros((2, 2)), np.arange(3))
        with self.assertRaises(ValueError):
            lib.box_pairs(np.zeros((3, 2)), np.zeros((3, 2)), np.arange(2))
        with self.assertRaises(ValueError):
            lib.box_pairs(np.zeros((3, 4)), np.zeros((3, 4)), np.arange(3))
        with self.assertRaises(ValueError):
            lib.classify_idx(A, np.array([[0, 4]]), T_V)                               # index out of range
        self.assertEqual(m.calls, [])

    def test_raw_abi_rejects_null_misaligned_aliased_and_overflowing_buffers(self):
        # run in a child: an unhardened library may crash on these calls
        code = r"""
import ctypes as C, sys
import numpy as np
sys.path.insert(0, sys.argv[2])
from compiler import native_bridge as NB
lib = C.CDLL(sys.argv[1])
for nm in ("o3e_gate_classify_full", "o3e_box_pairs"):
    fn = getattr(lib, nm); fn.argtypes, fn.restype = NB._SIGS[nm], C.c_int32
f, g = lib.o3e_gate_classify_full, lib.o3e_box_pairs
A = np.zeros((2, 3, 3), np.int64); A[:, 1, 0] = 1; A[:, 2, 1] = 1
c, fl = np.zeros(2, np.int8), np.zeros(2, np.uint8); lo, hi = np.zeros(2), np.zeros(2); st = np.zeros(7, np.uint64)
p = lambda a: a.ctypes.data
raw = np.zeros(200, np.uint8)
mis = raw[1:1 + A.nbytes].view(np.int64); mis[:] = A.ravel()
def F(a, b, n, t, outs, la=18, lb=18, lo_=2):
    o = []
    for x, k in zip(outs, (lo_, lo_, lo_, lo_, 7)):
        o += [x, k]
    return f(a, la, b, lb, n, t, 1, *o)
OUT = [p(c), p(lo), p(hi), p(fl), p(st)]
res = {}
res["ok"] = F(p(A), p(A), 2, 3, OUT)
res["null_in"] = F(None, p(A), 2, 3, OUT)
res["null_out"] = F(p(A), p(A), 2, 3, [None] + OUT[1:])
res["misaligned"] = F(mis.ctypes.data, p(A), 2, 3, OUT)
res["alias_out_in"] = F(p(A), p(A), 2, 3, [p(c), A.ctypes.data, p(hi), p(fl), p(st)])
res["alias_out_out"] = F(p(A), p(A), 2, 3, [p(c), p(lo), p(lo), p(fl), p(st)])
big = (1 << 64) // 9 + 1
res["overflow_n"] = F(p(A), p(A), big, 3, OUT, la=big * 9 % (1 << 64), lb=big * 9 % (1 << 64), lo_=big)
res["t_max_ok"] = F(p(A), p(A), 2, (1 << 45) - 1, OUT)
res["t_limit"] = F(p(A), p(A), 2, 1 << 45, OUT)
res["empty_null_ok"] = F(None, None, 0, 3, [None, None, None, None, p(st)], la=0, lb=0, lo_=0)
res["null_stats"] = F(p(A), p(A), 2, 3, OUT[:4] + [None])
cnt = np.zeros(1, np.uint64); out = np.zeros((4, 2), np.int64); b = np.zeros((0, 2))
res["box_null_count"] = g(p(b), 0, p(b), 0, 0, 2, p(np.zeros(0, np.int64)), 0, p(out), 8, None, 1)
res["box_empty_ok"] = g(None, 0, None, 0, 0, 2, None, 0, p(out), 8, p(cnt), 1)
print(res)
"""
        r = subprocess.run([sys.executable, "-I", "-B", "-c", code, LIB.path, str(REPO)], capture_output=True, text=True,
                           timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        res = eval(r.stdout.strip().splitlines()[-1])                                   # noqa: S307 (own output)
        BAD_SHAPE, BAD_ARG = NB._STATUS.index("BAD_SHAPE"), NB._STATUS.index("BAD_ARGUMENT")
        self.assertEqual(res["ok"], 0)
        self.assertEqual(res["t_max_ok"], 0)
        self.assertEqual(res["empty_null_ok"], 0)
        self.assertEqual(res["box_empty_ok"], 0)
        for k in ("null_in", "null_out", "misaligned", "alias_out_in", "alias_out_out", "t_limit", "box_null_count",
                  "null_stats"):
            self.assertEqual(res[k], BAD_ARG, k)
        self.assertEqual(res["overflow_n"], BAD_SHAPE)

    def test_thread_count_does_not_change_classify_full(self):
        # the safe chunk split (RUST-3b, no unsafe in gate.rs) must give the same bytes for 1 and 2 threads, incl. odd n
        rng = np.random.default_rng(4)
        A = rng.integers(-2 ** 20, 2 ** 20, size=(4001, 3, 3)).astype(np.int64)
        B = A + rng.integers(-2 ** 10, 2 ** 10, size=A.shape)
        A, okA = OX._ccw(A, {}, "x"); B, okB = OX._ccw(B, {}, "x")
        A, B = A[okA & okB], B[okA & okB]
        for n in (0, 1, 2, 3, len(A)):
            r1 = LIB.classify_full(A[:n], B[:n], T_V, 1)
            r2 = LIB.classify_full(A[:n], B[:n], T_V, 2)
            for x, y in zip(r1, r2):
                self.assertEqual(x.tobytes(), y.tobytes(), n)

    def test_policy_limit_and_candidate_ordering_boundaries(self):
        rng = np.random.default_rng(2)
        A = rng.integers(-2 ** 20, 2 ** 20, size=(500, 3, 3)).astype(np.int64)
        B = A + rng.integers(-5, 6, size=A.shape)
        A, okA = OX._ccw(A, {}, "x"); B, okB = OX._ccw(B, {}, "x")
        A, B = A[okA & okB], B[okA & okB]
        for t in (0, 1, T_V, OX.mm_to_v(OX.MAX_POLICY_MM), VL - 1):
            acc = NB._Accel(LIB, 1, True)
            acc.classify(A, B, t, {})
            self.assertEqual(acc.rec["mismatches"], 0, (t, acc.rec["first_diffs"]))
        with self.assertRaises(RuntimeError):
            LIB.classify_full(A, B, VL)
        lo = rng.integers(0, 40, size=(400, 2)).astype(float); hi = lo + 5; ow = rng.integers(0, 7, size=400)
        perm = rng.permutation(400)
        got = LIB.box_pairs(lo[perm], hi[perm], ow[perm])
        self.assertTrue(np.array_equal(got, OX._box_pairs(lo[perm], hi[perm], ow[perm])))
        op = ow[perm]
        self.assertTrue(np.all(op[got[:, 0]] < op[got[:, 1]]))                  # oriented by owner (reference rule)
        self.assertTrue(np.array_equal(np.lexsort((got[:, 1], got[:, 0])), np.arange(len(got))))


# ---- F5 / F6: mutations through the public shadow entry ----------------------------------------------------------------
class _Mut:
    """A wrong native library: one deliberate defect of kind `kind` per affected call."""

    def __init__(self, lib, kind):
        self._lib, self.kind, self.applied = lib, kind, 0
        self.path, self.identity, self.caps = lib.path, lib.identity, lib.caps

    def classify_full(self, A, B, t_v, threads=1):
        c, lo, hi, fl, st = (x.copy() for x in self._lib.classify_full(A, B, t_v, threads))
        nz = np.flatnonzero(c != 0)
        k = self.kind
        if k in ("cls", "lo", "hi", "flag_over") and not len(nz):
            return c, lo, hi, fl, st
        if k == "cls":
            c[nz[0]] = 1 + c[nz[0]] % 3
        elif k == "lo":
            lo[nz[0]] = np.nextafter(lo[nz[0]], np.inf)
        elif k == "hi":
            hi[nz[0]] = np.nextafter(hi[nz[0]], -np.inf)
        elif k == "stats_orient":
            st[4] += 1
        elif k == "stats_height":
            if not len(nz):
                return c, lo, hi, fl, st
            st[5] += 1
        elif k == "flag_over":                           # push every overlapping row onto the Python reporting path
            fl[nz] |= 1                                  # and corrupt the (now unused) native extrema
            lo[nz] += 1e9
            hi[nz] -= 1e9
        elif k == "flag_under":
            r = np.flatnonzero(fl & 1)
            if not len(r):
                return c, lo, hi, fl, st
            fl[r] = 0
        else:
            return c, lo, hi, fl, st
        self.applied += 1
        return c, lo, hi, fl, st

    def box_pairs(self, lo, hi, owner):
        p = self._lib.box_pairs(lo, hi, owner)
        if self.kind == "drop_pair" and len(p):
            self.applied += 1
            return p[1:]
        if self.kind == "reorder" and len(p) > 1:
            self.applied += 1
            return p[[1, 0] + list(range(2, len(p)))]
        return p

    def __getattr__(self, k):
        return getattr(self._lib, k)


@unittest.skipIf(LIB is None, f"native library not built: {WHY}")
class PublicShadowMutations(unittest.TestCase):
    def _scenes(self):
        for name in _FIXTURES:
            yield name, getattr(F, name)()

    def test_every_mutation_kind_fails_closed_through_the_engine(self):
        for kind in ("cls", "lo", "hi", "stats_orient", "stats_height", "flag_over", "drop_pair", "reorder"):
            reached = 0
            for name, (claims, xs) in self._scenes():
                mut = _Mut(LIB, kind)
                eng = NB.engine(mode="shadow", lib=mut)
                try:
                    eng.validate(claims, xs, F.FRAME)
                    raised = False
                except NB.NativeDisagreement:
                    raised = True
                if mut.applied:
                    reached += 1
                    self.assertTrue(raised, (kind, name))
                else:
                    self.assertFalse(raised, (kind, name))
            self.assertGreater(reached, 0, f"no fixture reached mutation {kind}")

    def test_under_flagged_rows_are_detected(self):
        rng = np.random.default_rng(3)                  # sliver vectors reach the reporting-exact path
        n, L = 3000, 2 ** 38
        p0 = rng.integers(-2 ** 30, 2 ** 30, size=(n, 1, 3))
        d = rng.integers(-L, L, size=(n, 1, 3)); d[:, :, 2] //= 64
        A = np.concatenate([p0, p0 + d, p0 + 2 * d + rng.integers(-2, 3, size=(n, 1, 3))], 1).astype(np.int64)
        B = A + rng.integers(-3, 4, size=A.shape); B[:, :, 2] += rng.integers(-2 ** 12, 2 ** 12, size=(n, 1))
        A, okA = OX._ccw(A, {}, "x"); B, okB = OX._ccw(B, {}, "x")
        A, B = A[okA & okB], B[okA & okB]
        ok = NB._Accel(LIB, 1, True)
        ok.classify(A, B, T_V, {})
        self.assertEqual(ok.rec["mismatches"], 0, ok.rec["first_diffs"])
        self.assertGreater(ok.rec["report_exact_rows"], 0)
        for kind in ("flag_under", "flag_over"):
            acc = NB._Accel(_Mut(LIB, kind), 1, True)
            acc.classify(A, B, T_V, {})
            self.assertGreater(acc.rec["mismatches"], 0, kind)
            self.assertIn("classify_report_mask", [d["kind"] for d in acc.rec["first_diffs"]], kind)


@unittest.skipIf(LIB is None, f"native library not built: {WHY}")
class VectorRunner(unittest.TestCase):
    def setUp(self):
        if not RUNNER.exists():
            if os.environ.get("O3E_REQUIRE_NATIVE") == "1":
                self.fail(f"vector runner not built: {RUNNER}")
            self.skipTest(f"vector runner not built: {RUNNER}")
        sys.path.insert(0, str(REPO / "tools" / "native"))
        import make_rust3vec
        self.M = make_rust3vec
        self._td = tempfile.TemporaryDirectory(prefix="o3e-r3v-", dir=TMP)
        self.d = Path(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def _vectors(self):
        rng = np.random.default_rng(9)
        n, L = 1500, 2 ** 38
        p0 = rng.integers(-2 ** 30, 2 ** 30, size=(n, 1, 3))
        d = rng.integers(-L, L, size=(n, 1, 3)); d[:, :, 2] //= 64
        A = np.concatenate([p0, p0 + d, p0 + 2 * d + rng.integers(-2, 3, size=(n, 1, 3))], 1).astype(np.int64)
        B = A + rng.integers(-3, 4, size=A.shape); B[:, :, 2] += rng.integers(-2 ** 12, 2 ** 12, size=(n, 1))
        lo = rng.integers(0, 50, size=(200, 2)).astype(float)
        return A, B, [(lo, lo + 4, rng.integers(0, 5, size=200).astype(np.int64))]

    def _run(self, path):
        return subprocess.run([str(RUNNER), str(path)], capture_output=True, text=True, timeout=300)

    def test_pass_and_every_kind_of_discrepancy_exits_nonzero(self):
        A, B, boxes = self._vectors()
        good = self.d / "good.bin"
        info = self.M.write_vectors(good, A, B, boxes, T_V)
        self.assertGreater(info["report_exact"], 0)
        r = self._run(good)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS", r.stdout)
        for tamper in ("cls", "mask", "lo", "stats", "box"):
            bad = self.d / f"bad_{tamper}.bin"
            self.M.write_vectors(bad, A, B, boxes, T_V, _tamper=tamper)
            r = self._run(bad)
            self.assertNotEqual(r.returncode, 0, (tamper, r.stdout))
            self.assertIn("FAIL", r.stdout, tamper)
        old = self.d / "v1.bin"
        old.write_bytes(b"R3V1" + good.read_bytes()[4:])
        self.assertNotEqual(self._run(old).returncode, 0)


# ---- F1 integration: warm-cache rollback on a real compile -------------------------------------------------------------
DATA_ROOT = Path(os.environ.get("O3E_DATA_ROOT", "/home/tecnagamer/open3dearth-data"))
REGION = REPO / "compiler" / "real" / "regions" / "rotterdam_slice1.json"


@unittest.skipUnless(LIB is not None and os.environ.get("O3E_RUST3B_PIPELINE") == "1" and
                     (DATA_ROOT / "raw" / "bgt" / "rotterdam_slice1" / "wegdeel.geojson").exists(),
                     "set O3E_RUST3B_PIPELINE=1 (Rotterdam slice compile, minutes)")
class WarmCacheRollback(unittest.TestCase):
    def test_mode_switches_on_a_warm_output_directory(self):
        from compiler.real import pipeline_real as PR
        with tempfile.TemporaryDirectory(prefix="o3e-r3b-pipe-", dir=TMP) as td:
            out = Path(td) / "o"
            runs = {}
            for step, mode in enumerate(("off", "shadow", "accel", "off", "shadow")):
                with _Env(O3E_NATIVE_GATE=None if mode == "off" else mode, O3E_NATIVE_GATE_CHECK=None):
                    runs[step] = PR.compile_region(REGION, out, DATA_ROOT)
            self.assertIn("ownership", runs[0]["executed_names"])
            self.assertEqual(runs[1]["executed_names"], ["ownership"], "warm off cache bypassed the shadow run")
            self.assertEqual(runs[2]["executed_names"], ["ownership"], "warm cache served accel from another engine")
            self.assertEqual(runs[3]["executed"], 0, "rollback to off did not reuse the off verdict")
            self.assertEqual(runs[4]["executed"], 0, "completed shadow verdict not reused for identical inputs")
            self.assertEqual(len({r["release"] for r in runs.values()}), 1, "release bytes depend on the engine")


if __name__ == "__main__":
    unittest.main()
