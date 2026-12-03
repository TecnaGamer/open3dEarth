import unittest

import numpy as np

from compiler import coordinates as C
from compiler import fixtures
from compiler.observations import Kind, Observation, Provenance

FRAME = C.LocalFrame.from_record(fixtures.FRAME)


class Float32Ban(unittest.TestCase):
    def test_absolute_float32_rejected_at_quantization(self):
        ecef32 = C.dequantize_ecef(np.array([list(FRAME.origin_q)])).astype(np.float32)
        with self.assertRaises(C.PrecisionError):
            C.quantize_ecef(ecef32)

    def test_float32_rejected_in_local_conversion_and_observations(self):
        with self.assertRaises(C.PrecisionError):
            FRAME.local_to_ecef_q(np.zeros((2, 3), dtype=np.float32))
        prov = Provenance("s", "1", "2026", "synthetic", "CC0-1.0", "x", ("p@1",))
        for bad in (np.zeros((3, 3), np.float32), np.zeros((3, 3), np.float64)):
            with self.assertRaises(C.PrecisionError):
                Observation("k", "road", Kind.OBSERVED, FRAME.digest, bad, np.zeros((1, 3), np.int64), prov)

    def test_float32_absolute_would_actually_be_wrong(self):
        # justification check: absolute float32 at ECEF magnitude loses ~0.1-0.5 m
        x = C.dequantize_ecef(FRAME.local_to_ecef_q(np.array([[1.234, 5.678, 0.9]])))
        err = np.max(np.abs(x.astype(np.float32).astype(np.float64) - x))
        self.assertGreater(err, 0.01)


class Bounds(unittest.TestCase):
    def test_local_round_trip_error_bound(self):
        rng = np.random.default_rng(1)
        loc = rng.uniform(-8000, 8000, size=(20000, 3))
        k = FRAME.local_to_ecef_q(loc)
        back = FRAME.ecef_q_to_local(k)
        self.assertLessEqual(float(np.max(np.abs(back - loc))), C.Q / 2 * np.sqrt(3) + 1e-9)   # <= 6.6 um

    def test_quantize_dequantize_exact_and_half_quantum(self):
        rng = np.random.default_rng(2)
        k = rng.integers(-(2 ** 39), 2 ** 39, size=(1000, 3))
        self.assertTrue(np.array_equal(C.quantize_ecef(C.dequantize_ecef(k)), k))   # bijection on the grid
        x = rng.uniform(-6.4e6, 6.4e6, size=(1000, 3))
        self.assertLessEqual(float(np.max(np.abs(C.dequantize_ecef(C.quantize_ecef(x)) - x))), C.Q / 2)

    def test_domain_and_extent_enforced(self):
        with self.assertRaises(C.PrecisionError):
            C.quantize_ecef(np.array([[2.0 ** 23, 0, 0]]))
        with self.assertRaises(C.FrameError):
            FRAME.local_to_ecef_q(np.array([[8192.5, 0, 0]]))
        with self.assertRaises(C.PrecisionError):
            C.quantize_ecef(np.array([[np.nan, 0, 0]]))

    def test_geodetic_round_trip_including_poles(self):
        lat = np.array([90.0, -90.0, 0.0, 52.0, 89.9999, -33.9, 60.4])
        lon = np.array([0.0, 123.0, -180.0, 4.5, 10.0, 151.2, 5.3])
        h = np.array([0.0, 100.0, -400.0, 9000.0, 10.0, 50.0, -9999.0])
        x = C.geodetic_to_ecef(lat, lon, h)
        x2 = C.geodetic_to_ecef(*C.ecef_to_geodetic(x).T)
        self.assertLessEqual(float(np.max(np.abs(x2 - x))), 1e-6)

    def test_frame_record_explicit_and_pinned(self):
        r = FRAME.to_record()
        for k in ("crs_id", "horizontal_datum", "realization", "vertical_reference", "unit", "epoch", "quantum_exp"):
            self.assertIn(k, r["crs"])
        self.assertEqual(C.LocalFrame.from_record(r), FRAME)
        # informational on this platform: pinned basis equals freshly computed libm basis
        self.assertEqual(C.frame_from_geodetic(52.0, 4.5, 0.0).to_record(), r)

    def test_non_orthonormal_basis_rejected(self):
        bad = list(FRAME.basis_hex)
        bad[0] = (float.fromhex(bad[0]) * 1.001).hex()
        with self.assertRaises(C.FrameError):
            C.LocalFrame(FRAME.origin_q, tuple(bad))


if __name__ == "__main__":
    unittest.main()
