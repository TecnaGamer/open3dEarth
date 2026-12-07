"""RUST-2 batch kernels (o3e_gate_classify / _steep) vs the Python reference, per pair. Skipped when the native library is
not built. RUST-4 removed the RUST-2 per-batch OBSERVATION of the Python gate (O3E_NATIVE_GATE_CHECK, a hook on the
reference); the whole-report comparison is O3E_NATIVE_GATE=shadow (compiler/tests/test_rust4.py). These kernels remain
for tools and vector tests."""
import os
import unittest

import numpy as np

from compiler import native_bridge as NB, ownership_exact as OX

LIB, WHY = NB.load_library()
if LIB is None and os.environ.get("O3E_REQUIRE_NATIVE") == "1":                 # CI: native checks must run
    raise RuntimeError(f"O3E_REQUIRE_NATIVE=1 but the native library is unavailable: {WHY}")


@unittest.skipIf(LIB is None, f"native library not built: {WHY}")
class Kernels(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
