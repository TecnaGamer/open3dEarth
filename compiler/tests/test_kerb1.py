"""KERB-1: lidar curb measurement, lidar width rung, generic-profile kerbs (DESIGN_KERB1.md).

Fail-first: on the pre-KERB-1 code the measurement module, the kerb_osm module, the LIDAR_KERB width step and the
kerb_obs input kind do not exist (import / lookup errors). Gate fixtures (exact gate unchanged) check invariant K2:
a curb taper between two owners is rejected, the same taper inside one owner (the ramp feature) passes, a constant
step above T passes."""
import unittest

import numpy as np
import shapely

from compiler.ownership_exact import validate
from compiler.tests.fixtures_rca import FRAME, claim_m

THETA = 1e-3


def tilt(tris):
    t = np.asarray(tris, np.float64)
    out = t.copy()
    out[..., 0] = t[..., 0] - THETA * t[..., 2]
    out[..., 2] = t[..., 2] + THETA * t[..., 0]
    return out


def strip(x0, x1, y0, y1, z00, z01, z10, z11, n=4):
    """Flat-ish quad strip split along y (shared edge x = x0 or x1) into 2n triangles; z bilinear in corners."""
    ys = np.linspace(y0, y1, n + 1)
    out = []
    for a, b in zip(ys[:-1], ys[1:]):
        fa, fb = (a - y0) / (y1 - y0), (b - y0) / (y1 - y0)
        za0, zb0 = z00 + (z01 - z00) * fa, z00 + (z01 - z00) * fb
        za1, zb1 = z10 + (z11 - z10) * fa, z10 + (z11 - z10) * fb
        p = [[x0, a, za0], [x1, a, za1], [x1, b, zb1], [x0, b, zb0]]
        out += [[p[0], p[1], p[2]], [p[0], p[2], p[3]]]
    return out


class GateK2(unittest.TestCase):
    """Road on x in [-3, 0] at z = 0; walk on x in [0, 2]; shared edge x = 0, y in [0, 2]."""

    def road(self):
        return strip(-3.0, 0.0, 0.0, 2.0, 0.0, 0.0, 0.0, 0.0)

    def test_constant_step_above_T_passes(self):
        walk = strip(0.0, 2.0, 0.0, 2.0, 0.06, 0.06, 0.06, 0.06)
        wall = [[[0, 0, 0], [0, 2, 0], [0, 2, 0.06]], [[0, 0, 0], [0, 2, 0.06], [0, 0, 0.06]]]
        rep = validate([claim_m("r", "road", tilt(self.road())), claim_m("w", "terrain", tilt(walk)),
                        claim_m("k", "kerb", tilt(wall))], [], FRAME)
        self.assertEqual(rep["status"], "OK", rep["errors"])

    def test_taper_between_owners_rejected(self):
        # deliberately invalid fixture: the walk falls from 60 mm to 0 along the shared edge (a dropped kerb drawn as
        # a taper between road and walk owners) -> DOUBLE_OWNERSHIP where 0 < dz <= T
        walk = strip(0.0, 2.0, 0.0, 2.0, 0.06, 0.0, 0.06, 0.0)
        rep = validate([claim_m("r", "road", tilt(self.road())), claim_m("w", "terrain", tilt(walk))], [], FRAME)
        self.assertEqual(rep["status"], "ERROR")
        self.assertIn("DOUBLE_OWNERSHIP", {e["code"] for e in rep["errors"]})

    def test_taper_inside_one_owner_passes(self):
        # ramp (flush at the road, rising to 60 mm at x = 1.2) and margin (60 mm) in ONE owner; the returned face
        # between them (x in [0, 1.2] at y = 1) is a separate kerb owner; the road meets the ramp flush (dz = 0)
        # for y < 1 and the margin at +60 mm for y > 1
        ramp = strip(0.0, 1.2, 0.0, 1.0, 0.0, 0.0, 0.06, 0.06)
        ramp += strip(1.2, 2.0, 0.0, 1.0, 0.06, 0.06, 0.06, 0.06)
        margin = strip(0.0, 2.0, 1.0, 2.0, 0.06, 0.06, 0.06, 0.06)
        ret = [[[0, 1, 0], [1.2, 1, 0.06], [0, 1, 0.06]]]
        wall = [[[0, 1, 0], [0, 2, 0], [0, 2, 0.06]], [[0, 1, 0], [0, 2, 0.06], [0, 1, 0.06]]]
        rep = validate([claim_m("r", "road", tilt(self.road())), claim_m("z", "footway", tilt(ramp + margin)),
                        claim_m("k", "kerb", tilt(wall)), claim_m("q", "kerb", tilt(ret))], [], FRAME)
        self.assertEqual(rep["status"], "OK", rep["errors"])


class EdgeScan(unittest.TestCase):
    def profile(self, h, e=4.0, seed=0, n=600, noise=0.015, smear=0.15):
        rng = np.random.default_rng(seed)
        s = rng.uniform(0.3, 9.0, n)
        z = -0.02 * s + np.where(s + rng.normal(0, smear, n) > e, h + 0.02 * (s - e), 0.0)
        return s, z + rng.normal(0, noise, n)

    def test_step_found(self):
        from compiler.real.places import kerb_measure as KM
        s, z = self.profile(0.13)
        r = KM.edge_scan(s, z)
        self.assertIsNotNone(r)
        self.assertLess(abs(r["e"] - 4.0), 0.2)
        self.assertLess(abs(r["h"] - 0.13), 0.03)

    def test_no_step_none(self):
        from compiler.real.places import kerb_measure as KM
        s, z = self.profile(0.0)
        self.assertIsNone(KM.edge_scan(s, z))

    def test_wall_is_not_a_curb(self):
        from compiler.real.places import kerb_measure as KM
        s, z = self.profile(0.8)
        self.assertIsNone(KM.edge_scan(s, z))


class WidthRung(unittest.TestCase):
    P = {}

    def test_lidar_width_plausibility(self):
        from compiler.real import kerb_osm as K
        m = {"left_m": 4.0, "right_m": 5.0, "left_mad_m": 0.1, "right_mad_m": 0.1, "width_mad_m": 0.2}
        self.assertEqual(K.lidar_width(m, self.P)[:2], (4.0, 5.0))
        self.assertIsNone(K.lidar_width(dict(m, left_m=0.5), self.P))        # one side under 1 m
        self.assertIsNone(K.lidar_width(dict(m, right_m=30.0), self.P))      # wider than 25 m
        self.assertIsNone(K.lidar_width(None, self.P))

    def test_asymmetric_buffer(self):
        from compiler.real import kerb_osm as K
        g = K.lidar_buffer([shapely.LineString([(0, 0), (20, 0)])], 3.0, 5.0, shapely.box(-50, -50, 50, 50))
        x0, y0, x1, y1 = g.bounds
        self.assertAlmostEqual(y1, 3.0, 6)            # left of the way direction (+y)
        self.assertAlmostEqual(y0, -5.0, 6)

    def test_width_step_registered(self):
        from compiler.real import scene_osm
        self.assertEqual(scene_osm._width_step("lidar_kerb(l=1mm,r=1mm,unc=1mm)"), "lidar-kerb-width@1")
        self.assertIn("lidar-kerb-width", scene_osm.STEP_EVIDENCE)
        from compiler.real import sources
        self.assertIn("kerb_obs", sources.PINNED_KINDS)

    def test_kerb_height_floor_and_default(self):
        from compiler.real import kerb_osm as K
        self.assertEqual(K.kerb_height({"h_median_m": 0.03}, {})[:2], (0.06, "lidar_median+floor"))
        self.assertEqual(K.kerb_height(None, {})[:2], (0.15, "default"))
        self.assertEqual(K.kerb_height({"h_median_m": 0.12}, {})[:2], (0.12, "lidar_median"))


class ExtendProv(unittest.TestCase):
    def test_already_combined_licence_not_nested(self):
        # LOCAL-MEASURED on the first kerb compile: combine_prov on a combined provenance gave
        # 'USGS AND USGS AND ODbL', rejected by the terms gate (TERMS_LICENCE_MISMATCH)
        from compiler.observations import Provenance
        from compiler.real import kerb_osm as K
        from compiler.real.scene import combine_prov
        osm = Provenance("org.osm", "v; sha256:aa", "2026", "2026", "ODbL-1.0", "OSM", ("a@1",), ("org.osm@1",))
        usgs = Provenance("us.usgs.x", "v; sha256:bb", "2024", "2026", "LicenseRef-USGS-3DEP-Terms", "USGS", ("b@1",),
                          ("us.usgs.3dep@3",))
        kerb = Provenance("us.usgs.3dep.kerb_obs", "v; sha256:cc", "2024", "2026", "LicenseRef-USGS-3DEP-Terms", "USGS",
                          ("c@1",), ("us.usgs.3dep-kerb@1",))
        base = combine_prov(usgs, [osm], ("t@1",))
        out = K.extend_prov(base, [kerb], ("kerb-raise@1",))
        self.assertEqual(out.licence_id, "LicenseRef-USGS-3DEP-Terms AND ODbL-1.0")
        self.assertEqual(out.terms, ("org.osm@1", "us.usgs.3dep-kerb@1", "us.usgs.3dep@3"))
        self.assertIn("kerb-raise@1", out.processing)


class WallFacing(unittest.TestCase):
    def test_wall_faces_the_carriageway_exactly(self):
        # LOCAL-MEASURED on the first kerb compile: a 5 mm containment probe flipped one segment of a corner wall
        # (VAL orientation_consistency: 2 inconsistent edges); facing now comes from the oriented carriageway face
        from compiler.real import kerb_osm as K
        car = shapely.Polygon([(0, 0), (-3, 0), (-3, 4), (0, 4), (0, 2)])    # clockwise on purpose; shared vertex (0, 2)
        dk = K._directed_keys(np.array([car], dtype=object))
        A, B = np.array([[0.0, 0.0], [0.0, 2.0]]), np.array([[0.0, 2.0], [0.0, 4.0]])
        f = K._left_of(A, B, dk)                     # carriageway (x < 0) is LEFT of the upward edges
        self.assertEqual(f.tolist(), [1, 1])
        v, t = K._quads(A, B, np.zeros(2), np.zeros(2), np.full(2, 0.15), np.full(2, 0.15),
                        lambda P0, P1: K._left_of(P0, P1, dk))
        n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
        self.assertTrue(np.all(n[:, 0] < 0))         # every wall triangle faces -x (into the carriageway)


class OffsetField(unittest.TestCase):
    """K1/K3 on a hand-built field: carriageway x < 0, kerb line x = 0 (h 0.12), ramp run 1.8 m."""

    def field(self):
        from compiler.real import kerb_osm as K
        from compiler.real import meshing
        f = object.__new__(K.KerbField)
        f.B, f.L, f.run = 2.5, 2.0, 1.8
        f.kA, f.kB = np.array([[0.0, 0.0], [0.0, 5.0]]), np.array([[0.0, 5.0], [0.0, 10.0]])
        f.k_h = np.array([0.12, 0.12])
        f.tree = shapely.STRtree(shapely.linestrings(np.stack([f.kA, f.kB], 1)))
        kx, ky = meshing.lattice_key(np.array([0.0, 0.0]), np.array([3.0, 4.0]))
        f.c_vertex_keys = np.sort(kx * (1 << 32) + ky)
        f.sb = type("SB", (), {"ground_z": staticmethod(lambda x, y: 1.0 + 0.01 * np.asarray(x, float))})()
        return f

    def test_rest_band_and_blend(self):
        f = self.field()
        z = f.rest_z(np.array([0.0, 1.0, 3.5, 5.0]), np.array([1.0, 1.0, 1.0, 1.0]))
        g = 1.0 + 0.01 * np.array([0.0, 1.0, 3.5, 5.0])
        np.testing.assert_allclose(z - g, [0.12, 0.12, 0.06, 0.0], atol=1e-12)

    def test_ramp_exact_zero_on_carriageway_vertices(self):
        f = self.field()
        z = f.ramp_z(np.array([0.0, 0.0, 0.9, 2.0]), np.array([3.0, 4.0, 3.5, 3.5]))
        self.assertEqual(z[0], 1.0)                    # exactly ground_z: no sub-T step on a flush edge
        self.assertEqual(z[1], 1.0)
        self.assertAlmostEqual(z[2] - (1.0 + 0.009), 0.06, 12)
        self.assertAlmostEqual(z[3] - (1.0 + 0.02), 0.12, 12)     # beyond the run: the walk height


if __name__ == "__main__":
    unittest.main()
