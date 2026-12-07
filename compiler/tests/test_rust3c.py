"""RUST-3c: root invariants from reviews/R-RUST3b.md (second review round; tested as invariants, not per finding).

I1 one immutable engine snapshot is the ONLY source of mode / check level / library / threads / log destination, for
   both the cache identity (Engine.variant) and execution (Engine.validate): no configuration is read after the snapshot.
I2 any native/Python disagreement observed in ANY mode (RUST-2 observation, accel incl. its reporting-fallback rows,
   shadow) fails closed (NativeDisagreement) and therefore never produces a cache entry.
I3 every FFI buffer of the gate kernels has ONE size source on the Python side (the array that is passed; shapes from one
   table), its element count is passed explicitly, and Rust re-derives and checks every count (ABI v2).
I4 CI builds the native library + vector runner and runs the native suites with O3E_REQUIRE_NATIVE=1 (static check of
   .github/workflows/tests.yml; the workflow itself is NOT run here).
R5 reporting bound: reported lo/hi are validated against EXACT rational candidate heights (Fractions), including rows on
   both sides of the _REPORT_ERR_V fallback threshold.
Native-dependent classes skip without a library unless O3E_REQUIRE_NATIVE=1 (then import fails)."""
import ctypes as C
import inspect
import os
import re
import subprocess
import sys
import tempfile
import types
import unittest
from fractions import Fraction
from pathlib import Path
from unittest import mock

import numpy as np

from compiler import canon, native_bridge as NB, ownership_exact as OX
from compiler.build import Builder
from compiler.tests import fixtures_rca as F

LIB, WHY = NB.load_library()
if LIB is None and os.environ.get("O3E_REQUIRE_NATIVE") == "1":
    raise RuntimeError(f"O3E_REQUIRE_NATIVE=1 but the native library is unavailable: {WHY}")
REPO = Path(__file__).resolve().parents[2]
T_V = OX.DEFAULT_POLICY.t_v
TMP = os.environ.get("O3E_TEST_TMP")
_FIXTURES = sorted(set(list(F.MUST_FAIL) + list(F.MUST_PASS) + ["steep_flat_straddle"]))
_MODES = (("accel", "off"), ("shadow", "off"), ("off", "decision"), ("off", "full"))


class _Env:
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


class _GuardEnviron(dict):
    """os.environ stand-in for the bridge module: any read of an O3E_ variable is a test failure."""

    def _chk(self, k):
        if str(k).startswith("O3E_"):
            raise AssertionError(f"configuration read after the engine snapshot: {k}")

    def get(self, k, d=None):
        self._chk(k)
        return super().get(k, d)

    def __getitem__(self, k):
        self._chk(k)
        return super().__getitem__(k)

    def __contains__(self, k):
        self._chk(k)
        return super().__contains__(k)


def _guarded_os():
    ns = {k: getattr(os, k) for k in dir(os) if not k.startswith("__")}
    ns["environ"] = _GuardEnviron(os.environ)
    return types.SimpleNamespace(**ns)


class _Rec:
    """Library wrapper recording the thread count of every native kernel call."""

    def __init__(self, lib):
        self._lib, self.threads = lib, []
        self.path, self.identity, self.caps = lib.path, lib.identity, lib.caps

    def classify_full(self, A, B, t_v, threads=1):
        self.threads.append(threads)
        return self._lib.classify_full(A, B, t_v, threads)

    def classify(self, A, B, t_v, threads=1):
        self.threads.append(threads)
        return self._lib.classify(A, B, t_v, threads)

    def steep(self, A, B, num, den, threads=1):
        self.threads.append(threads)
        return self._lib.steep(A, B, num, den, threads)

    def __getattr__(self, k):
        return getattr(self._lib, k)


# ---- I1: one snapshot --------------------------------------------------------------------------------------------------
@unittest.skipIf(LIB is None, f"native library not built: {WHY}")
class SnapshotIsTheOnlySource(unittest.TestCase):
    def test_execution_uses_the_snapshot_threads_in_every_mode(self):
        claims, xs = F.steep_flat_straddle()
        for mode, check in _MODES:
            for snap, later in (("1", "2"), ("2", "1")):
                rec = _Rec(LIB)
                with _Env(O3E_NATIVE_THREADS=snap):
                    e = NB.engine(mode=mode, check=check, lib=rec)
                with _Env(O3E_NATIVE_THREADS=later):
                    e.validate(claims, xs, F.FRAME)
                    v = e.variant()
                self.assertTrue(rec.threads, (mode, check))
                self.assertEqual(set(rec.threads), {int(snap)}, (mode, check, snap))
                self.assertEqual(v["threads"], int(snap), (mode, check))

    def test_no_configuration_is_read_after_the_snapshot(self):
        claims, xs = F.r03_coplanar_2cm()
        with tempfile.TemporaryDirectory(prefix="o3e-r3c-", dir=TMP) as td:
            log = str(Path(td) / "gate.jsonl")
            for mode, check in _MODES + (("off", "off"),):
                with _Env(O3E_NATIVE_GATE_LOG=log):
                    e = NB.engine(mode=mode, check=check, lib=LIB if (mode, check) != ("off", "off") else None)
                with mock.patch.object(NB, "os", _guarded_os()):
                    v1 = e.variant()
                    rep = e.validate(claims, xs, F.FRAME)
                    self.assertEqual(e.variant(), v1)
                self.assertEqual(canon.canonical_bytes(rep), canon.canonical_bytes(OX.validate(claims, xs, F.FRAME)))
            # the log destination is part of the snapshot: every non-default engine logged one record to that path
            self.assertEqual(len(Path(log).read_text().splitlines()), 4)

    def test_engine_is_immutable(self):
        e = NB.engine(mode="accel", lib=LIB)
        for k in ("mode", "check", "lib", "threads", "reason", "log", "bridge"):
            with self.assertRaises(AttributeError, msg=k):
                setattr(e, k, None)

    def test_threads_value_is_validated(self):
        for bad in ("x", "0", "3", "-1"):
            with _Env(O3E_NATIVE_THREADS=bad), self.assertRaises(ValueError, msg=bad):
                NB.engine(mode="accel", lib=LIB)
        with self.assertRaises(ValueError):
            NB.engine(mode="accel", lib=LIB, threads=3)

    def test_pipeline_takes_exactly_one_snapshot_for_key_and_execution(self):
        src = (REPO / "compiler" / "real" / "pipeline_real.py").read_text()
        self.assertEqual(src.count("native_bridge.engine()"), 1)
        self.assertEqual(len(re.findall(r"native_bridge\.(validate|validate_accelerated|validate_crosschecked)\(", src)),
                         0)
        self.assertIn("variant=gate_engine.variant()", src)
        self.assertIn("gate_engine.validate(", src)


# ---- I2: fail closed in every mode, never cached ------------------------------------------------------------------------
class _FlaggedClassMut:
    """Native library whose class disagrees with Python ONLY on rows it sends to the Python reporting path (flag bit 0):
    the case R-RUST3b found returning OK in accel mode."""

    def __init__(self, lib):
        self._lib, self.applied = lib, 0
        self.path, self.identity, self.caps = lib.path, lib.identity, lib.caps

    def classify_full(self, A, B, t_v, threads=1):
        c, lo, hi, fl, st = (x.copy() for x in self._lib.classify_full(A, B, t_v, threads))
        nz = np.flatnonzero(c != 0)
        if len(nz):
            fl[nz[0]] |= 1
            c[nz[0]] = 1 + c[nz[0]] % 3
            self.applied += 1
        return c, lo, hi, fl, st

    def __getattr__(self, k):
        return getattr(self._lib, k)


class _FlagOnly(_FlaggedClassMut):
    """Negative control: forcing rows onto the Python reporting path (correct class) is not a disagreement."""

    def classify_full(self, A, B, t_v, threads=1):
        c, lo, hi, fl, st = (x.copy() for x in self._lib.classify_full(A, B, t_v, threads))
        nz = np.flatnonzero(c != 0)
        if len(nz):
            fl[nz] |= 1
            lo[nz] += 1e9
            self.applied += 1
        return c, lo, hi, fl, st


class _BadRust2:
    def __init__(self, lib):
        self._lib, self.applied = lib, 0
        self.path, self.identity, self.caps = lib.path, lib.identity, lib.caps

    def classify(self, A, B, t_v, threads=1):
        out, st = self._lib.classify(A, B, t_v, threads)
        if len(out):
            out = out.copy()
            out[0] = (out[0] + 1) % 4
            self.applied += 1
        return out, st

    def __getattr__(self, k):
        return getattr(self._lib, k)


@unittest.skipIf(LIB is None, f"native library not built: {WHY}")
class DisagreementFailsClosedInEveryMode(unittest.TestCase):
    def test_accel_reporting_fallback_class_disagreement_fails_closed(self):
        reached = 0
        for name in _FIXTURES:
            claims, xs = getattr(F, name)()
            mut = _FlaggedClassMut(LIB)
            e = NB.engine(mode="accel", lib=mut)
            try:
                e.validate(claims, xs, F.FRAME)
                raised = False
            except NB.NativeDisagreement as ex:
                raised = True
                self.assertIn("classify_report_rows", [d["kind"] for d in ex.record["first_diffs"]])
            if mut.applied:
                reached += 1
                self.assertTrue(raised, name)
        self.assertGreater(reached, 0)

    def test_reporting_path_without_disagreement_is_not_a_failure(self):
        # accel: rows forced onto the Python reporting path with the right class give the reference report (no false
        # positive); shadow additionally compares the flag mask itself, so the same library is a disagreement there
        reached = 0
        for name in _FIXTURES:
            claims, xs = getattr(F, name)()
            mut = _FlagOnly(LIB)
            rep = NB.engine(mode="accel", lib=mut).validate(claims, xs, F.FRAME)
            self.assertEqual(canon.canonical_bytes(rep), canon.canonical_bytes(OX.validate(claims, xs, F.FRAME)), name)
            if mut.applied:
                reached += 1
                with self.assertRaises(NB.NativeDisagreement, msg=name) as cm:
                    NB.engine(mode="shadow", lib=_FlagOnly(LIB)).validate(claims, xs, F.FRAME)
                self.assertIn("classify_report_mask", [d["kind"] for d in cm.exception.record["first_diffs"]])
        self.assertGreater(reached, 0)

    def test_a_disagreeing_engine_never_produces_a_cache_entry(self):
        claims, xs = F.r03_coplanar_2cm()
        cases = (("accel", "off", _FlaggedClassMut), ("shadow", "off", _FlaggedClassMut),
                 ("off", "decision", _BadRust2), ("off", "full", _BadRust2))
        for mode, check, Bad in cases:
            with tempfile.TemporaryDirectory(prefix="o3e-r3c-", dir=TMP) as td:
                b = Builder(Path(td))
                bad = NB.engine(mode=mode, check=check, lib=Bad(LIB))
                good = NB.engine(mode=mode, check=check, lib=LIB)
                self.assertEqual(bad.variant(), good.variant())     # same identity: only the result differs
                with self.assertRaises(NB.NativeDisagreement, msg=(mode, check)):
                    b.run("ownership", "v", {"x": 1}, lambda: canon.canonical_bytes(bad.validate(claims, xs, F.FRAME)),
                          variant=bad.variant())
                self.assertFalse(b.actions_dir.exists() and any(b.actions_dir.iterdir()), (mode, check))
                calls = []

                def fn():
                    calls.append(1)
                    return canon.canonical_bytes(good.validate(claims, xs, F.FRAME))
                b.run("ownership", "v", {"x": 1}, fn, variant=good.variant())
                self.assertEqual(calls, [1], (mode, check))                # the good engine executed (no stale hit)

    def test_every_record_with_a_mismatch_raises(self):
        # the central rule: Engine.run raises for ANY record whose mismatch count is non-zero, whatever produced it
        e = NB.engine(mode="accel", lib=LIB)
        with self.assertRaises(NB.NativeDisagreement):
            NB._fail_closed({"mismatches": 1, "first_diffs": [{"kind": "x"}]})
        NB._fail_closed({"mismatches": 0, "first_diffs": []})
        rep, rec = e.run(*F.party_walls(), F.FRAME)
        self.assertEqual(rec["mismatches"], 0)


# ---- I3: FFI sizes, one source, checked on both sides --------------------------------------------------------------------
class _MockDll:
    """Records every call's arguments; answers the ABI version of this bridge."""

    def __init__(self):
        self.calls = []
        self.o3e_abi_version = lambda: NB.ABI_VERSION
        for name in NB._SIGS:
            setattr(self, name, self._fn(name))

    def _fn(self, name):
        dll = self

        class Fn:
            argtypes = restype = None

            def __call__(self, *args):
                dll.calls.append((name, args))
                return 0
        return Fn()


@unittest.skipIf(LIB is None, f"native library not built: {WHY}")
class FfiSizes(unittest.TestCase):
    def test_python_passes_the_allocated_element_count_of_every_buffer(self):
        m = _MockDll()
        lib = NB._Lib(LIB.path, dll=m)
        A = np.arange(2 * 9, dtype=np.int64).reshape(2, 3, 3)
        lib.classify_full(A, A + 1, T_V)
        lib.classify(A, A, T_V)
        lib.steep(A, A, 1, 2)
        lib.classify_idx(A, np.array([[0, 1]]), T_V)
        lib.box_pairs(np.zeros((3, 2)), np.ones((3, 2)), np.arange(3))
        for kind, rows in NB._PRED_ROWS.items():
            prm = {1: [1, 2], 2: [1, 2], 4: [0], 5: [1, 1, 1, 1]}.get(kind, [])
            lib.pred(kind, A, A if kind in (2, 3, 4) else None, prm)
        want = {"o3e_gate_classify_full": [18, 18, 2, 2, 2, 2, 7], "o3e_gate_classify": [18, 18, 2, 4],
                "o3e_gate_steep": [18, 18, 6, 4], "o3e_gate_classify_idx": [18, 2, 1, 4],
                "o3e_box_pairs": [6, 6, 3, 2 * max(16, 24), 1]}
        seen_pred = {}
        for name, args in m.calls:
            lens = NB._buffer_lengths(name, args)
            if name == "o3e_pred_signs":
                seen_pred[int(args[0])] = lens
            else:
                self.assertEqual(lens, want[name], name)
        for kind, rows in NB._PRED_ROWS.items():          # out = rows(kind) * n, from the ONE table
            self.assertEqual(seen_pred[kind][-1], rows * 2, kind)
        self.assertNotIn("rows", inspect.signature(NB._Lib.pred).parameters)   # the caller cannot choose a size

    def test_rust_rejects_every_misstated_buffer_length(self):
        # child process: run the raw ABI with each stated length off by one (and pred with another kind's row count)
        code = r"""
import ctypes as C, sys
import numpy as np
sys.path.insert(0, sys.argv[2])
from compiler import native_bridge as NB
lib = C.CDLL(sys.argv[1]); P, S = C.c_void_p, C.c_size_t
lib.o3e_abi_version.restype = C.c_uint32
for n, a in NB._SIGS.items():
    f = getattr(lib, n); f.argtypes, f.restype = a, C.c_int32
A = np.zeros((2, 3, 3), np.int64); A[:, 1, 0] = 1; A[:, 2, 1] = 1
p = lambda x: x.ctypes.data
res = {"abi": lib.o3e_abi_version()}
def bufs(*arrs):
    out = []
    for x in arrs:
        out += [p(x), x.size]
    return out
def full(d):
    c, fl = np.zeros(2 + d[2], np.int8), np.zeros(2 + d[5], np.uint8)
    lo, hi, st = np.zeros(2 + d[3]), np.zeros(2 + d[4]), np.zeros(7 + d[6], np.uint64)
    a, b = np.zeros(18 + d[0], np.int64), np.zeros(18 + d[1], np.int64)
    k = min(18, a.size, b.size); a[:k] = A.ravel()[:k]; b[:k] = A.ravel()[:k]
    return lib.o3e_gate_classify_full(p(a), a.size, p(b), b.size, 2, 3, 1, *bufs(c, lo, hi, fl, st))
zero = [0] * 7
res["full_ok"] = full(zero)
for i in range(7):
    for d in (-1, 1):
        dd = list(zero); dd[i] = d
        res[f"full_{i}_{d}"] = full(dd)
def cls(d):
    o, st = np.zeros(2 + d[0], np.int8), np.zeros(4 + d[1], np.uint64)
    return lib.o3e_gate_classify(*bufs(A, A), 2, 3, 1, *bufs(o, st))
res["cls_ok"] = cls([0, 0]); res["cls_out"] = cls([1, 0]); res["cls_st"] = cls([0, -1])
def steep(d):
    o, st = np.zeros(6 + d, np.int8), np.zeros(4, np.uint64)
    return lib.o3e_gate_steep(*bufs(A, A), 2, 1, 2, 1, *bufs(o, st))
res["steep_ok"] = steep(0); res["steep_out"] = steep(-1)
pairs = np.array([[0, 1]], np.int64)
def idx(d):
    o, st = np.zeros(1 + d, np.int8), np.zeros(4, np.uint64)
    return lib.o3e_gate_classify_idx(p(A), A.size, 2, p(pairs), pairs.size, 1, 3, 1, *bufs(o, st))
res["idx_ok"] = idx(0); res["idx_out"] = idx(1)
E = np.zeros(0, np.int64)
def pred(kind, out_len, prm, b):
    o = np.zeros(out_len, np.int8); q = np.array(prm, np.int64)
    return lib.o3e_pred_signs(kind, *bufs(A, b), 2, *bufs(q, o))
res["pred_ok"] = pred(3, 36, [], A)
res["pred_rows_of_other_kind"] = pred(3, 4, [], A)          # 2 rows (the FLAT count) for ORIENTS (18 rows)
res["pred_nob_ok"] = pred(0, 6, [], E)
res["pred_out_short"] = pred(0, 5, [], E)
res["pred_b_unexpected"] = pred(0, 6, [], A)
res["pred_b_short"] = pred(3, 36, [], A.ravel()[:17].copy())
hi = np.ones(6); ow = np.arange(3, dtype=np.int64)
def box(dlo, dout, dcnt):
    l2 = np.zeros(6 + dlo)
    out = np.zeros(32 + dout, np.int64); c = np.zeros(1 + dcnt, np.uint64)
    return lib.o3e_box_pairs(*bufs(l2, hi), 3, 2, *bufs(ow, out, c))
res["box_ok"] = box(0, 0, 0); res["box_lo"] = box(-1, 0, 0); res["box_odd_out"] = box(0, 1, 0)
res["box_cnt"] = box(0, 0, 1)
print(res)
"""
        r = subprocess.run([sys.executable, "-I", "-B", "-c", code, LIB.path, str(REPO)], capture_output=True,
                           text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr[-3000:])
        res = eval(r.stdout.strip().splitlines()[-1])                                   # noqa: S307 (own output)
        self.assertEqual(res.pop("abi"), NB.ABI_VERSION)
        BAD_SHAPE = NB._STATUS.index("BAD_SHAPE")
        for k, v in res.items():
            self.assertEqual(v, 0 if k.endswith("_ok") else BAD_SHAPE, k)

    def test_every_predicate_kind_runs_with_the_python_size_table(self):
        A = np.zeros((3, 3, 3), np.int64)
        A[:, 1, 0] = 5
        A[:, 2, 1] = 7
        A[:, :, 2] = np.arange(3)[:, None]
        for kind, rows in NB._PRED_ROWS.items():
            prm = {1: [1, 2], 2: [1, 2], 4: [0], 5: [1, 1, 1, 1]}.get(kind, [])
            out = LIB.pred(kind, A, A + 1 if kind in (2, 3, 4) else None, prm)
            self.assertEqual(out.shape, (rows, 3), kind)


# ---- I4: CI runs the native suites ----------------------------------------------------------------------------------------
class CiRunsNative(unittest.TestCase):
    def test_workflow_builds_native_and_requires_it(self):
        wf = (REPO / ".github" / "workflows" / "tests.yml").read_text()
        jobs = wf.split("\njobs:\n", 1)[1]
        native = [j for j in re.split(r"\n  (?=[A-Za-z_-]+:\n)", "\n" + jobs) if "cargo build" in j]
        self.assertEqual(len(native), 1, "exactly one job builds the native library")
        j = native[0]
        self.assertRegex(j, r"cargo build --release --locked [^\n]*--examples")
        self.assertRegex(j, r"cargo test --release --locked")
        self.assertRegex(j, r'O3E_REQUIRE_NATIVE: "1"')
        self.assertIn("O3E_NATIVE_LIB:", j)
        self.assertIn("O3E_RUST3VEC:", j)
        for suite in ("test_rust2", "test_rust3", "test_rust3b", "test_rust3c"):
            self.assertRegex(j, rf"\b{suite}\b", suite)
        self.assertIn('"native/**"', wf)                     # a native-only change triggers the workflow


# ---- R5: reporting bound against exact rationals -----------------------------------------------------------------------------
def _sliver_pairs(seed, n, L, shrink):
    rng = np.random.default_rng(seed)
    p0 = rng.integers(-2 ** 30, 2 ** 30, size=(n, 1, 3))
    d = rng.integers(-L, L, size=(n, 1, 3))
    d[:, :, 2] //= 64
    A = np.concatenate([p0, p0 + d, p0 + 2 * d + rng.integers(-shrink, shrink + 1, size=(n, 1, 3))], 1).astype(np.int64)
    B = A + rng.integers(-3, 4, size=A.shape)
    B[:, :, 2] += rng.integers(-2 ** 12, 2 ** 12, size=(n, 1))
    A, okA = OX._ccw(A, {}, "x")
    B, okB = OX._ccw(B, {}, "x")
    return A[okA & okB], B[okA & okB]


def _bound_terms(A, B):
    """Per candidate (15, n): float quotient q and its FE bound err, exactly as ownership_exact._approx_heights."""
    F_ = OX.F_NS
    nA, nB = OX._normal(F_, A), OX._normal(F_, B)
    H = OX._expr_heights(F_, A, B, np.zeros(len(A), np.int64))
    dens = [nB[2]] * 3 + [nA[2]] * 3
    for i in range(3):
        for k in range(3):
            p1 = OX._orient(F_, B[:, k], B[:, (k + 1) % 3], A[:, i])
            p2 = OX._orient(F_, B[:, k], B[:, (k + 1) % 3], A[:, (i + 1) % 3])
            dens.append((p1 - p2) * nB[2])
    q, err = np.zeros((15, len(A))), np.zeros((15, len(A)))
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        for r in range(15):
            nu, de = H[r], dens[r]
            ok = np.abs(de.v) > 2 * de.e
            q[r] = np.where(ok, nu.v / np.where(de.v != 0, de.v, 1), 0)
            err[r] = np.where(ok, (nu.e + np.abs(q[r]) * de.e) / np.where(ok, np.abs(de.v) - de.e, 1), np.inf)
    return q, err


def _exact_heights(A, B):
    """(15, n) exact rational candidate heights (None where the exact denominator is 0)."""
    X = OX.X_NS
    nA, nB = OX._normal(X, A), OX._normal(X, B)
    H = OX._expr_heights(X, A, B, np.zeros(len(A), np.int64))
    dens = [nB[2]] * 3 + [nA[2]] * 3
    for i in range(3):
        for k in range(3):
            p1 = OX._orient(X, B[:, k], B[:, (k + 1) % 3], A[:, i])
            p2 = OX._orient(X, B[:, k], B[:, (k + 1) % 3], A[:, (i + 1) % 3])
            dens.append((p1 - p2) * nB[2])
    return [[Fraction(int(H[r][m]), int(dens[r][m])) if int(dens[r][m]) else None for m in range(len(A))]
            for r in range(15)]


@unittest.skipIf(LIB is None, f"native library not built: {WHY}")
class ReportingBoundExact(unittest.TestCase):
    def test_reported_extrema_against_exact_rational_heights(self):
        U = Fraction(1, 2 ** 53)
        TH = OX._REPORT_ERR_V
        near_below = near_above = flagged_rows = 0
        for seed, L, shrink in ((3, 2 ** 38, 2), (5, 2 ** 40, 1), (7, 2 ** 36, 8), (11, 2 ** 41, 1), (13, 2 ** 34, 64)):
            A, B = _sliver_pairs(seed, 1500, L, shrink)
            cls, lo, hi, fl, _ = LIB.classify_full(A, B, T_V)
            pc, plo, phi, idx, o = OX._classify(A, B, T_V, {})
            self.assertEqual(cls.tobytes(), pc.tobytes())
            A2, B2 = A[idx], B[idx]
            valid = OX._validity(o[:, idx])
            q, err = _bound_terms(A2, B2)
            ex = _exact_heights(A2, B2)
            mask = NB.expected_report_mask(A, B, idx, o)
            self.assertTrue(np.array_equal(mask, (fl & 1).astype(bool)))
            for m, row in enumerate(idx):
                vr = [r for r in range(15) if valid[r, m]]
                if not vr:
                    continue
                e_max = max(err[r, m] for r in vr)
                flagged = bool(mask[row])
                self.assertEqual(flagged, not (e_max <= TH), row)          # the threshold rule itself
                if flagged:
                    flagged_rows += 1
                    near_above += TH < e_max <= 4 * TH
                else:
                    near_below += TH / 4 <= e_max <= TH
                    for r in vr:                                          # the FE bound is sound (+ division roundoff)
                        self.assertIsNotNone(ex[r][m])
                        actual = abs(Fraction(float(q[r, m])) - ex[r][m])
                        self.assertLessEqual(actual, Fraction(float(err[r, m])) + abs(Fraction(float(q[r, m]))) * 2 * U,
                                             (row, r))
                exact_lo = min(ex[r][m] for r in vr)
                exact_hi = max(ex[r][m] for r in vr)
                if flagged:                                                # exact path: correctly rounded extrema
                    self.assertEqual(plo[row], float(exact_lo))
                    self.assertEqual(phi[row], float(exact_hi))
                else:                                                      # FE path: within the reporting bound
                    self.assertLessEqual(abs(Fraction(float(plo[row])) - exact_lo), TH + 1)
                    self.assertLessEqual(abs(Fraction(float(phi[row])) - exact_hi), TH + 1)
                if not flagged:                                            # native == Python (+-0.0 accepted)
                    for got, want in ((lo, plo), (hi, phi)):
                        self.assertTrue(got[row] == want[row], row)
        self.assertGreater(flagged_rows, 0)
        self.assertGreater(near_below, 0, "no unflagged row within a factor 4 below the threshold")
        self.assertGreater(near_above, 0, "no flagged row within a factor 4 above the threshold")


if __name__ == "__main__":
    unittest.main()
