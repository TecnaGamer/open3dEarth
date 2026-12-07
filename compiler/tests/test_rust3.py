"""RUST-3: native candidate sweep + native classification (accelerated gate) vs the Python reference. Skipped when the
native library is not built. Real-data run (minutes): O3E_RUST3_REAL=1 (releases under out/int1)."""
import os
import unittest
from pathlib import Path

import numpy as np

from compiler import canon, native_bridge as NB, ownership_exact as OX
from compiler.ownership_exact import Claim
from compiler.tests import fixtures_rca as F

LIB, WHY = NB.load_library()
if LIB is None and os.environ.get("O3E_REQUIRE_NATIVE") == "1":                 # CI: native checks must run
    raise RuntimeError(f"O3E_REQUIRE_NATIVE=1 but the native library is unavailable: {WHY}")
OUT1 = Path("/home/tecnagamer/open3dearth-data/out/int1")
VL = 2 ** 45
T_V = OX.DEFAULT_POLICY.t_v


def _brute(lo, hi, owner):
    return OX._box_pairs(lo, hi, owner, brute=True)


def _tris(rng, k, span, off):
    o = rng.integers(-off, off + 1, size=(k, 1, 3))
    return np.clip(o + rng.integers(-span, span + 1, size=(k, 3, 3)), -VL + 1, VL - 1).astype(np.int64)


@unittest.skipIf(LIB is None, f"native library not built: {WHY}")
class BoxSweep(unittest.TestCase):
    def test_equals_strtree_and_brute_random_and_degenerate(self):
        rng = np.random.default_rng(7)
        for dim in (2, 3):
            for span, wmax, n in ((60, 8, 700), (2000, 900, 600), (10, 10, 400), (1 << 40, 1 << 38, 500)):
                lo = rng.integers(0, span, size=(n, dim)).astype(np.float64)
                w = rng.integers(0, wmax + 1, size=(n, dim)).astype(np.float64)
                w[rng.random(n) < 0.3] = 0                         # points / segments / degenerate boxes
                w[rng.random(n) < 0.02] *= 50                      # a few huge boxes
                hi = lo + w
                ow = rng.integers(0, 12, size=n)
                got = LIB.box_pairs(lo, hi, ow)
                self.assertTrue(np.array_equal(got, _brute(lo, hi, ow)), (dim, span))
                self.assertTrue(np.array_equal(got, OX._box_pairs(lo, hi, ow)), ("strtree", dim, span))

    def test_closed_touching_and_extreme_coordinates(self):
        lo = np.array([[0, 0], [1, 0], [1, 1], [-VL, -VL], [VL - 1, VL - 1]], float)
        hi = np.array([[1, 1], [2, 1], [2, 2], [-VL, -VL], [VL, VL]], float)
        ow = np.arange(5)
        self.assertTrue(np.array_equal(LIB.box_pairs(lo, hi, ow), _brute(lo, hi, ow)))
        self.assertEqual(len(LIB.box_pairs(lo, hi, np.zeros(5, np.int64))), 0)    # same owner never pairs

    def test_invalid_input_is_an_error_not_a_guess(self):
        for bad in (np.nan, np.inf):
            lo = np.zeros((2, 2)); hi = np.ones((2, 2)); hi[1, 1] = bad
            with self.assertRaises(RuntimeError):
                LIB.box_pairs(lo, hi, np.array([0, 1]))
        with self.assertRaises(RuntimeError):
            LIB.box_pairs(np.ones((2, 2)), np.zeros((2, 2)), np.array([0, 1]))     # lo > hi

    def test_undersized_capacity_guess_is_retried(self):
        n = 40
        lo = np.zeros((n, 2)); hi = np.ones((n, 2)); ow = np.arange(n)            # all pairs: n(n-1)/2 > 8n
        self.assertEqual(len(LIB.box_pairs(lo, hi, ow)), n * (n - 1) // 2)


def _classify_vectors(rng):
    out = []
    for span, off in ((2 ** 8, 2 ** 30), (2 ** 20, 2 ** 30), (2 ** 30, 2 ** 20), (2 ** 13, 2 ** 42), (3, 2 ** 44)):
        A = _tris(rng, 3000, span, off)
        for B in (_tris(rng, 3000, span, off), A.copy(), A + [0, 0, T_V], A - [0, 0, T_V], A + [0, 0, T_V + 1],
                  A[:, [1, 2, 0]] + [0, 0, 3], np.stack([A[:, 0], A[:, 1], 2 * A[:, 0] - A[:, 2]], 1),
                  A + [1, 0, 0], A + [0, 0, 2 ** 20]):
            out.append((A, np.clip(B, -VL + 1, VL - 1).astype(np.int64)))
    A = np.concatenate([a for a, _ in out]); B = np.concatenate([b for _, b in out])
    A, okA = OX._ccw(A, {}, "x")
    B, okB = OX._ccw(B, {}, "x")
    k = okA & okB
    return A[k], B[k]


@unittest.skipIf(LIB is None, f"native library not built: {WHY}")
class ClassifyFull(unittest.TestCase):
    def test_equals_python_classify_values_stats_and_flags(self):
        A, B = _classify_vectors(np.random.default_rng(11))
        s_py = {}
        pc, pl, ph, pidx, _ = OX._classify(A, B, T_V, s_py)
        acc = NB._Accel(LIB, 1, True, OX._box_pairs, OX._classify)             # check=True: per-call Python re-evaluation
        s_nat = {}
        nc, nl, nh, nidx, _ = acc.classify(A, B, T_V, s_nat)
        self.assertEqual(acc.rec["mismatches"], 0, acc.rec["first_diffs"])
        self.assertTrue(np.array_equal(pc, nc) and np.array_equal(pidx, nidx))
        self.assertTrue(np.array_equal(pl, nl) and np.array_equal(ph, nh))      # values (+0.0 == -0.0)
        self.assertEqual({k: s_py[k] for k in s_py}, s_nat)                     # orient_fallbacks / height_fallbacks parity
        self.assertEqual(sorted(np.unique(pc).tolist()), [0, 1, 2, 3])
        self.assertGreater(s_py.get("height_fallbacks", 0), 0)                  # exact fallback path exercised

    def test_report_exact_flag_path_is_exercised_and_correct(self):
        # near-parallel, huge, nearly coplanar triangles make the reported bound exceed _REPORT_ERR_V
        rng = np.random.default_rng(3)
        n, L = 6000, 2 ** 38                                    # long slivers: tiny normal-h denominators
        p0 = rng.integers(-2 ** 30, 2 ** 30, size=(n, 1, 3))
        d = rng.integers(-L, L, size=(n, 1, 3)); d[:, :, 2] //= 64
        A = np.concatenate([p0, p0 + d, p0 + 2 * d + rng.integers(-2, 3, size=(n, 1, 3))], 1).astype(np.int64)
        B = A + rng.integers(-3, 4, size=A.shape); B[:, :, 2] += rng.integers(-2 ** 12, 2 ** 12, size=(n, 1))
        A, okA = OX._ccw(A, {}, "x"); B, okB = OX._ccw(B, {}, "x")
        A, B = A[okA & okB], B[okA & okB]
        c, lo, hi, fl, st = LIB.classify_full(A, B, T_V)
        self.assertGreater(int(st[6]), 0, "vector set did not reach the ill-conditioned reporting path")
        acc = NB._Accel(LIB, 1, True, OX._box_pairs, OX._classify)
        acc.classify(A, B, T_V, {})
        self.assertEqual(acc.rec["mismatches"], 0, acc.rec["first_diffs"])
        self.assertGreater(acc.rec["report_exact_rows"], 0)

    def test_mutated_native_results_are_detected(self):
        A, B = _classify_vectors(np.random.default_rng(13))
        real = LIB.classify_full

        def mutated(kind):
            def f(A_, B_, t, th=1):
                c, lo, hi, fl, st = real(A_, B_, t, th)
                if kind == "cls":
                    c = c.copy(); i = np.flatnonzero(c != 0)[0]; c[i] = 1 + c[i] % 3
                elif kind == "lo":
                    lo = lo.copy(); i = np.flatnonzero(c != 0)[0]; lo[i] = np.nextafter(lo[i], np.inf)
                elif kind == "stats":
                    st = st.copy(); st[4] += 1
                return c, lo, hi, fl, st
            return f
        for kind in ("cls", "lo", "stats"):
            acc = NB._Accel(LIB, 1, True, OX._box_pairs, OX._classify)
            acc.lib = type("L", (), {"classify_full": staticmethod(mutated(kind)), "box_pairs": LIB.box_pairs})()
            acc.classify(A, B, T_V, {})
            self.assertGreater(acc.rec["mismatches"], 0, kind)

    def test_mutated_box_pairs_detected(self):
        rng = np.random.default_rng(1)
        lo = rng.integers(0, 50, size=(300, 2)).astype(float); hi = lo + 6; ow = rng.integers(0, 9, size=300)
        acc = NB._Accel(LIB, 1, True, OX._box_pairs, OX._classify)
        acc.lib = type("L", (), {"box_pairs": staticmethod(lambda l, h, o: LIB.box_pairs(l, h, o)[1:])})()
        acc.box_pairs(lo, hi, ow)
        self.assertEqual(acc.rec["mismatches"], 1)


@unittest.skipIf(LIB is None, f"native library not built: {WHY}")
class AcceleratedGate(unittest.TestCase):
    def test_fixtures_report_identical_in_accel_and_shadow(self):
        names = sorted(set(list(F.MUST_FAIL) + list(F.MUST_PASS) + ["steep_flat_straddle"]))
        for name in names:
            claims, xs = getattr(F, name)()
            ref = canon.canonical_bytes(OX.validate(claims, xs, F.FRAME))
            for mode in ("accel", "shadow"):
                rep, rec = NB.validate_accelerated(claims, xs, F.FRAME, mode=mode)
                self.assertEqual(canon.canonical_bytes(rep), ref, (name, mode))
                self.assertTrue(rec["native"])

    def test_module_never_patched_and_missing_library_is_a_hard_error(self):
        # RUST-3b (reviews/R-RUST3.md): kernels are bound per call; accel/shadow never fall back to Python silently
        b, c = OX._box_pairs, OX._classify
        NB.validate_accelerated(*F.party_walls(), F.FRAME, mode="shadow")
        self.assertIs(OX._box_pairs, b); self.assertIs(OX._classify, c)
        NB._LIB = None
        old = os.environ.get("O3E_NATIVE_LIB")
        os.environ["O3E_NATIVE_LIB"] = "/nonexistent/libo3e_core.so"
        try:
            claims, xs = F.party_walls()
            for mode in ("accel", "shadow"):
                with self.assertRaises(NB.NativeUnavailable):
                    NB.validate_accelerated(claims, xs, F.FRAME, mode=mode)
        finally:
            NB._LIB = None
            if old is None:
                os.environ.pop("O3E_NATIVE_LIB")
            else:
                os.environ["O3E_NATIVE_LIB"] = old

    def test_shadow_fails_closed_on_a_wrong_native_candidate_set(self):
        claims, xs = F.party_walls()
        real = LIB.box_pairs
        LIB.box_pairs = lambda l, h, o: real(l, h, o)[:-1] if len(real(l, h, o)) else real(l, h, o)
        try:
            with self.assertRaises(NB.NativeDisagreement):
                NB.validate_accelerated(claims, xs, F.FRAME, mode="shadow", lib=LIB)
        finally:
            LIB.box_pairs = real

    def test_random_scenes_shadow(self):
        rng = np.random.default_rng(5)
        for k in range(25):
            claims = []
            for o in range(4):
                n = int(rng.integers(3, 12))
                pos = rng.integers(0, 3_000_000, size=(n * 3, 3)).astype(np.int64)
                pos[:, 2] = rng.integers(0, 400_000, size=n * 3) if k % 2 else 0
                claims.append(Claim(f"f-{o}", "bldg", pos + np.array([F.A_Q, 0, 0]), np.arange(n * 3).reshape(n, 3)))
            try:
                ref = canon.canonical_bytes(OX.validate(claims, [], F.FRAME))
            except OX.OwnershipError:
                continue
            rep, rec = NB.validate_accelerated(claims, [], F.FRAME, mode="shadow")
            self.assertEqual(canon.canonical_bytes(rep), ref)

    @unittest.skipUnless(os.environ.get("O3E_RUST3_REAL") == "1", "set O3E_RUST3_REAL=1 (minutes)")
    def test_real_releases_shadow(self):
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "native"))
        import rust2_gate as G
        for n in ("ber_int",):
            rel = sorted((OUT1 / n / "releases").iterdir())[0]
            claims, xs, frame = G.load(rel)
            rep, rec = NB.validate_accelerated(claims, xs, frame, mode="shadow")
            self.assertEqual(canon.canonical_bytes(rep), (rel / "ownership.json").read_bytes())
            self.assertEqual(rec["mismatches"], 0)


if __name__ == "__main__":
    unittest.main()
