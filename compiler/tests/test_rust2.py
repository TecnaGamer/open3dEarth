"""RUST-2: opt-in native cross-check of the exact ownership gate. Skipped when the native library is not built.
Python is the authority: the cross-check returns the Python report unchanged and fails closed on any disagreement.
Real-data run (minutes): O3E_RUST2_REAL=1 (releases under out/int1)."""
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


def _fixtures():
    names = list(F.MUST_FAIL) + list(F.MUST_PASS) + ["steep_flat_straddle"]
    return sorted(set(names))


@unittest.skipIf(LIB is None, f"native library not built: {WHY}")
class CrossCheck(unittest.TestCase):
    def test_fixtures_report_identical_and_no_disagreement(self):
        for name in _fixtures():
            claims, xs = getattr(F, name)()
            ref = OX.validate(claims, xs, F.FRAME)
            for level in ("decision", "full"):
                rep, rec = NB.validate_crosschecked(claims, xs, F.FRAME, level=level)
                self.assertEqual(canon.canonical_bytes(rep), canon.canonical_bytes(ref), (name, level))
                self.assertTrue(rec["native"] and rec["mismatches"] == 0, (name, level, rec))
            self.assertGreater(sum(rec["compared"].values()), 0, name)

    def test_hooks_are_restored(self):
        c, f = OX._classify, OX._filtered
        NB.validate_crosschecked(*F.party_walls(), F.FRAME, level="full")
        self.assertIs(OX._classify, c)
        self.assertIs(OX._filtered, f)

    def test_random_scenes_all_classes(self):
        rng = np.random.default_rng(5)
        seen = set()
        for k in range(30):
            claims = []
            for o in range(4):
                n = int(rng.integers(3, 10))
                pos = rng.integers(0, 3_000_000, size=(n * 3, 3)).astype(np.int64) * 1
                pos[:, 2] = rng.integers(0, 400_000, size=n * 3) if k % 2 else 0
                claims.append(Claim(f"f-{o}", "bldg", pos + np.array([F.A_Q, 0, 0]),
                                    np.arange(n * 3).reshape(n, 3)))
            try:
                rep, rec = NB.validate_crosschecked(claims, [], F.FRAME, level="full")
            except OX.OwnershipError:
                continue
            self.assertEqual(rec["mismatches"], 0)
            seen |= {e["code"] for e in rep["errors"]}

    def test_pair_level_vs_python_on_degenerate_and_extreme_pairs(self):
        """Direct per-pair comparison incl. pairs whose float filter cannot decide (exact fallback) and +-T ties."""
        rng = np.random.default_rng(11)
        VL = 2 ** 45
        n = 4000
        off = rng.integers(-2 ** 40, 2 ** 40, size=(n, 1, 3))
        A = np.clip(off + rng.integers(-2 ** 12, 2 ** 12, size=(n, 3, 3)), -VL + 1, VL - 1)
        t_v = OX.DEFAULT_POLICY.t_v
        Bs = [A + np.array([0, 0, t_v]), A - np.array([0, 0, t_v]), A + np.array([0, 0, t_v + 1]), A.copy(),
              A[:, [1, 2, 0]] + np.array([0, 0, 7])]
        for B in Bs:
            B = np.clip(B, -VL + 1, VL - 1).astype(np.int64)
            A2, okA = OX._ccw(A.astype(np.int64), {}, "x")
            B2, okB = OX._ccw(B, {}, "x")
            keep = okA & okB
            got, st = LIB.classify(A2[keep], B2[keep], t_v)
            want = OX._classify(A2[keep], B2[keep], t_v, {})[0]
            self.assertTrue(np.array_equal(got, want))
            self.assertGreater(int(st[2]), -1)

    def test_mutation_detected_fail_closed(self):
        """A native result that is wrong in one pair must be reported (deliberately invalid fixture)."""
        class Bad:
            path = LIB.path

            def classify(self, A, B, t_v, threads=1):
                out, st = LIB.classify(A, B, t_v, threads)
                if len(out):
                    out = out.copy()
                    out[0] = (out[0] + 1) % 4
                return out, st

            def __getattr__(self, k):
                return getattr(LIB, k)
        claims, xs = F.r03_coplanar_2cm()
        with self.assertRaises(NB.NativeDisagreement) as cm:
            NB.validate_crosschecked(claims, xs, F.FRAME, level="decision", lib=Bad())
        self.assertGreaterEqual(cm.exception.record["mismatches"], 1)
        # steep route and full-predicate mutations
        class BadSteep(Bad):
            def steep(self, A, B, num, den, threads=1):
                out, st = LIB.steep(A, B, num, den, threads)
                out = out.copy()
                if len(out):
                    out[0, 1] = -out[0, 1] if out[0, 1] else 1
                return out, st
        with self.assertRaises(NB.NativeDisagreement):
            NB.validate_crosschecked(*F.steep_flat_straddle(), F.FRAME, level="decision", lib=BadSteep())

        class BadPred(Bad):
            def pred(self, kind, rows, A, B, params):
                out = LIB.pred(kind, rows, A, B, params).copy()
                if out.size:
                    out[0, 0] = -2
                return out
        with self.assertRaises(NB.NativeDisagreement):
            NB.validate_crosschecked(*F.party_walls(), F.FRAME, level="full", lib=BadPred())

    def test_threads_do_not_change_results(self):
        rng = np.random.default_rng(3)
        A = rng.integers(-2 ** 20, 2 ** 20, size=(5001, 3, 3)).astype(np.int64)
        B = rng.integers(-2 ** 20, 2 ** 20, size=(5001, 3, 3)).astype(np.int64)
        A, ok = OX._ccw(A, {}, "x")
        B, ok2 = OX._ccw(B, {}, "x")
        m = ok & ok2
        r1 = LIB.classify(A[m], B[m], 3, 1)[0]
        r2 = LIB.classify(A[m], B[m], 3, 2)[0]
        self.assertTrue(np.array_equal(r1, r2))

    def test_out_of_domain_is_an_error_not_a_wrong_answer(self):
        A = np.zeros((1, 3, 3), np.int64)
        A[0, 0, 0] = 2 ** 45
        with self.assertRaises(RuntimeError):
            LIB.classify(A, A, 1)


class Fallback(unittest.TestCase):
    def test_missing_library_is_recorded_not_fatal(self):
        lib, why = NB.load_library("/nonexistent/libo3e_core.so")
        self.assertIsNone(lib)
        self.assertIn("unavailable", why)
        os.environ["O3E_NATIVE_LIB"] = "/nonexistent/libo3e_core.so"
        try:
            NB._LIB = None
            claims, xs = F.party_walls()
            rep, rec = NB.validate_crosschecked(claims, xs, F.FRAME, level="decision")
        finally:
            del os.environ["O3E_NATIVE_LIB"]
            NB._LIB = None
        self.assertFalse(rec["native"])
        self.assertIn("unavailable", rec["reason"])
        self.assertEqual(rep["status"], OX.validate(claims, xs, F.FRAME)["status"])

    def test_off_by_default(self):
        self.assertEqual(NB.level_from_env() if "O3E_NATIVE_GATE_CHECK" not in os.environ else "off", "off")
        rep, rec = NB.validate_crosschecked(*F.party_walls(), F.FRAME, level="off")
        self.assertFalse(rec["native"])


@unittest.skipUnless(LIB is not None and os.environ.get("O3E_RUST2_REAL") == "1" and OUT1.is_dir(),
                     "set O3E_RUST2_REAL=1 (real int1 releases, minutes)")
class RealData(unittest.TestCase):
    def test_real_releases(self):
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "native"))
        import rust2_gate as G
        for name in ("ber_int", "rot_int", "rot_kerbs"):
            rel = next((OUT1 / name / "releases").iterdir())
            claims, xs, frame = G.load(rel)
            rep, rec = NB.validate_crosschecked(claims, xs, frame, level="decision", lib=LIB)
            self.assertEqual(canon.canonical_bytes(rep), (rel / "ownership.json").read_bytes(), name)
            self.assertEqual(rec["mismatches"], 0, name)


if __name__ == "__main__":
    unittest.main()
