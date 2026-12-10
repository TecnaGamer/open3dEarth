"""GROUND-4 (design GROUND-3 P2, invariant H1): the kerb raise must not stack on a DEM that already holds the walk level.

Fail-first: on HEAD `KerbField.offset` ignores `raise_mode` (always the additive o = h*w), so the plateau, the
negative-control and the validation tests fail. Fixtures follow test_kerb1.OffsetField (kerb line x = 0, carriageway x < 0)."""
import unittest

import numpy as np
import shapely

from compiler.adapters import AdapterError
from compiler.real import kerb_osm as K
from compiler.real import meshing

H = 0.12


def ground(x, y=None):
    """Road level 1.0 (x <= 0), a smeared kerb face over 0 < x < 0.6 (linear), the walk plateau at 1.0 + H beyond."""
    x = np.asarray(x, float)
    return 1.0 + H * np.clip(x / 0.6, 0.0, 1.0)


def field(mode, gz=ground):
    f = object.__new__(K.KerbField)
    f.B, f.L, f.run = 2.5, 2.0, 1.8
    if mode is not None:
        f.raise_mode = mode
    f.kA, f.kB = np.array([[0.0, 0.0], [0.0, 5.0]]), np.array([[0.0, 5.0], [0.0, 10.0]])
    f.k_h = np.array([H, H])
    f.tree = shapely.STRtree(shapely.linestrings(np.stack([f.kA, f.kB], 1)))
    kx, ky = meshing.lattice_key(np.array([0.0, 0.0]), np.array([3.0, 4.0]))
    f.c_vertex_keys = np.sort(kx * (1 << 32) + ky)
    f.sb = type("SB", (), {"ground_z": staticmethod(gz)})()
    return f


class StationRule(unittest.TestCase):
    """Escalation (design alternative c): the per-station measured walk-minus-road step replaces the way median."""

    def field(self):
        f = field("station")
        f.k_owner = np.array(["way/1", "way/1"], dtype=object)
        f.stations = {"way/1": (np.array([[0.0, 1.0], [0.0, 8.0]]), np.array([0.09, 0.2]))}
        f.station_reach, f.hmin, f.hmax = 15.0, 0.06, 0.25
        flat = lambda x, y: np.full(np.shape(x), 1.0)
        f.sb = type("SB", (), {"ground_z": staticmethod(flat)})()
        return f

    def test_nearest_station_step(self):
        f = self.field()
        o, _ = f.offset(np.array([0.5, 0.5]), np.array([1.5, 8.5]))
        np.testing.assert_allclose(o, [0.09, 0.2], atol=1e-12)

    def test_no_station_in_reach_falls_back_to_way_h(self):
        f = self.field(); f.station_reach = 0.1
        o, _ = f.offset(np.array([0.5]), np.array([4.0]))
        np.testing.assert_allclose(o, [H], atol=1e-12)

    def test_unknown_way_uses_way_h_and_needs_stations(self):
        f = self.field(); f.stations = {}
        o, _ = f.offset(np.array([0.5]), np.array([1.5]))
        np.testing.assert_allclose(o, [H], atol=1e-12)
        sb = type("SB", (), {"L0": [], "_unowned": [], "_kerb_h": {}, "_kerb_stations": None})()
        with self.assertRaises(AdapterError):
            K.KerbField(sb, {"kerb_raise_mode": "station"})


class DeficitRule(unittest.TestCase):
    def test_walk_plateau_is_not_raised_again(self):            # fails on HEAD: additive rule gives plateau + 0.12
        f = field("deficit")
        x = np.array([0.7, 1.0, 2.0, 2.4]); y = np.full(4, 1.0)
        np.testing.assert_allclose(f.rest_z(x, y), 1.0 + H, atol=1e-12)

    def test_kerb_vertex_keeps_full_height(self):                # K2: o >= 60 mm on a raised C|R edge vertex
        f = field("deficit")
        o, d = f.offset(np.array([0.0, 0.0, 0.0]), np.array([0.0, 2.5, 5.0]))
        np.testing.assert_allclose(o, H, atol=1e-9)
        self.assertTrue((o >= 0.06).all())

    def test_never_below_ground(self):                           # shore rule: z_R >= ground_z everywhere
        f = field("deficit")
        x = np.linspace(-1.0, 6.0, 141); y = np.full_like(x, 3.3)
        o, _ = f.offset(x, y)
        self.assertTrue((o >= 0.0).all())

    def test_flat_dem_without_smear_matches_add_at_kerb(self):   # a DEM at road level near the kerb still gets the full raise
        flat = lambda x, y: np.full(np.shape(x), 1.0)
        a, b = field("add", flat), field("deficit", flat)
        x = np.array([0.0, 1.0, 2.5]); y = np.full(3, 1.0)
        np.testing.assert_allclose(a.rest_z(x, y), b.rest_z(x, y), atol=1e-12)

    def test_slope_along_kerb_uses_projected_z_ref(self):        # z_ref follows the road level along the kerb, not a midpoint
        slope = lambda x, y: 1.0 + 0.05 * np.asarray(y, float) + 0.0 * np.asarray(x, float)
        f = field("deficit", slope)
        o, _ = f.offset(np.array([0.0, 1.0]), np.array([4.0, 4.0]))
        np.testing.assert_allclose(o, H, atol=1e-9)

    def test_ramp_z_exact_zero_on_carriageway_vertices(self):     # ramp_z reads the same offset(); K2 flush vertices exact 0
        f = field("deficit")
        z = f.ramp_z(np.array([0.0, 0.0]), np.array([3.0, 4.0]))
        self.assertEqual(z[0], ground(0.0)); self.assertEqual(z[1], ground(0.0))
        z2 = f.ramp_z(np.array([2.0]), np.array([3.5]))          # beyond the run: the rest height
        self.assertAlmostEqual(float(z2[0]), 1.0 + H, 12)

    def test_default_is_add_and_identical(self):                  # no attribute = the KERB-1 rule; explicit add equals it
        for f in (field(None), field("add")):
            z = f.rest_z(np.array([0.0, 1.0, 3.5, 5.0]), np.full(4, 1.0))
            g = ground(np.array([0.0, 1.0, 3.5, 5.0]))
            np.testing.assert_allclose(z - g, [H, H, H / 2, 0.0], atol=1e-12)

    def test_param_validated(self):                               # invalid fixture: an unknown mode is refused
        self.assertEqual(K.param({}, "kerb_raise_mode"), "add")
        sb = type("SB", (), {"L0": [], "_unowned": [], "_kerb_h": {}})()
        with self.assertRaises(AdapterError):
            K.KerbField(sb, {"kerb_raise_mode": "wrong"})


if __name__ == "__main__":
    unittest.main()
