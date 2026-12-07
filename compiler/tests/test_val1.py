"""VAL-1 measurement fixes (docs/VALIDATOR_TRIAGE.md A1, A2). (a) Plan coverage is measured along plumb lines, so the
d/R lean of plumb walls in the tangent frame is not a hole; (b) road_vs_source masks NVDB's z = -999999 placeholder.
Neither may loosen detection: every real gap or offset below must still FAIL, at its true size."""
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import shapely

from compiler.coordinates import Q, frame_from_geodetic
from compiler.tests.test_validate import F, subs
from compiler.validate import coverage, fidelity
from compiler.validate import sources as S
from compiler.validate.artifacts import scene_from_features
from compiler.validate.policy import DEFAULT_POLICY as POL

FRAME = frame_from_geodetic(60.3913, 5.3221, 50.0).to_record()
TO = S.ToFrame(FRAME, None)
R_EARTH = 6.39e6
X0, H, W = 400.0, 30.0, 10.0              # building 400 m east of the origin, 30 m high, 10 m x 10 m
LEAN = H * X0 / R_EARTH                    # ~1.9 mm plan shift of the roof edge in frame x,y


def delivered(uvh):
    """(u, v, height) in the geodetic plan -> quantised frame ENU, exactly plumb: the foot point's lon/lat, raised along
    the ellipsoid normal (what the compiler does with source plan coordinates)."""
    uvh = np.asarray(uvh, float).reshape(-1, 3)
    foot = TO.origin + np.column_stack([uvh[:, :2], np.zeros(len(uvh))]) @ TO.basis
    p = np.hypot(foot[:, 0], foot[:, 1])
    e2 = S.GRS80_F * (2 - S.GRS80_F)
    lat = np.arctan2(foot[:, 2], p * (1 - e2))
    for _ in range(8):
        N = S.GRS80_A / np.sqrt(1 - e2 * np.sin(lat) ** 2)
        lat = np.arctan2(foot[:, 2] + e2 * N * np.sin(lat), p)
    lon = np.arctan2(foot[:, 1], foot[:, 0])
    ecef = S.geodetic_to_ecef(np.degrees(lon), np.degrees(lat), TO.h0 + uvh[:, 2])
    return (np.round(ecef / Q) * Q - TO.origin) @ TO.basis.T


def surface(poly, z=0.0):
    tris = shapely.get_parts(shapely.constrained_delaunay_triangles(poly))
    V = np.array([np.c_[np.asarray(t.exterior.coords)[:3], np.full(3, z)] for t in tris]).reshape(-1, 3)
    T = np.arange(len(V)).reshape(-1, 3)
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    flip = np.cross(b - a, c - a)[:, 2] < 0
    T[flip] = T[flip][:, [0, 2, 1]]
    return V, T


def building(x0=X0, y0=0.0, top=H, roof_shift=0.0):
    fp = [(x0, y0), (x0 + W, y0), (x0 + W, y0 + W), (x0, y0 + W)]
    V = [(x, y, 0.0) for x, y in fp] + [(x + roof_shift, y, top) for x, y in fp]
    T = []
    for i in range(4):
        j = (i + 1) % 4
        T += [(i, j, 4 + j), (i, 4 + j, 4 + i)]
    return np.array(V, float), np.array(T + [(4, 5, 6), (4, 6, 7)])


def scene(features, framed=True):
    out = [dict(f, V=delivered(f["V"])) for f in features]
    return scene_from_features(out, meta={"frame_record": FRAME} if framed else {})


def ground(gap_w=0.0, gap_e=0.0, cls="terrain"):
    """Ground around the building footprint; gap_w / gap_e: real crack between ground and the west / east wall."""
    outer = shapely.box(X0 - 15, -10, X0 + 25, 20)
    return F("g", cls, surface(outer.difference(shapely.box(X0 - gap_w, 0, X0 + W + gap_e, W))))


def holes(features, **kw):
    return subs(coverage.run(scene(features, **kw), POL))["ground_holes"]


class PlumbWalls(unittest.TestCase):
    def test_plumb_building_is_not_a_hole(self):
        feats = [ground(), F("b", "building", building())]
        old = holes(feats, framed=False)                      # the artefact: same bytes measured in frame x,y
        self.assertEqual(old["status"], "FAIL")
        self.assertAlmostEqual(old["measured"]["holes_no_surface_m2"], LEAN * W, delta=0.002)
        new = holes(feats)
        self.assertEqual(new["status"], "PASS", new["findings"])
        self.assertLess(new["measured"]["below_floor_no_surface_m2"], POL.hole_floor_m2)

    def test_crack_next_to_wall_is_caught_at_its_true_width(self):
        # both narrower and wider than the lean, on the side facing the origin and on the far side
        for g in (5e-5, 5e-4, LEAN, 5e-3, 0.2):
            for side in ("gap_w", "gap_e"):
                with self.subTest(gap_m=g, side=side):
                    r = holes([ground(**{side: g}), F("b", "building", building())])
                    self.assertEqual(r["status"], "FAIL")
                    self.assertAlmostEqual(r["measured"]["holes_no_surface_m2"], g * W,
                                           delta=max(2 * Q * W, 0.01 * g * W))    # Q: product quantum

    def test_leaning_wall_is_not_excused(self):
        """A wall that classifies as vertical (< 1 deg) but is not plumb leaves its strip uncovered."""
        for shift in (0.02, 0.2):
            r = holes([ground(), F("b", "building", building(roof_shift=shift))])
            self.assertEqual(r["status"], "FAIL")
            self.assertAlmostEqual(r["measured"]["holes_no_surface_m2"], shift * W, delta=0.001)

    def test_plumb_wall_standing_in_a_ground_crack_does_not_cover_it(self):
        outer = shapely.box(X0 - 15, -10, X0 + 25, 20)
        slot = shapely.box(X0, 0, X0 + 0.001, W)
        V = np.array([(X0, 0, 0), (X0, W, 0), (X0, W, H), (X0, 0, H)], float)
        wall = (V, np.array([[0, 1, 2], [0, 2, 3]]))
        r = holes([F("g", "terrain", surface(outer.difference(slot))), F("w", "bank_wall", wall)])
        self.assertEqual(r["status"], "FAIL")
        self.assertAlmostEqual(r["measured"]["holes_no_surface_m2"], 0.001 * W, delta=2e-4)

    def test_road_surface_holes(self):
        run = lambda gap: subs(coverage.run(scene([ground(gap_w=gap, cls="road"),          # noqa: E731
                                                   F("b", "building", building())]), POL))["road_surface_holes"]
        self.assertEqual(run(0.0)["status"], "PASS")
        bad = run(5e-4)
        self.assertEqual(bad["status"], "FAIL")
        self.assertAlmostEqual(bad["measured"]["uncovered_total_m2"], 5e-4 * W, delta=2e-4)

    def test_domain_coverage(self):
        box = shapely.box(X0 - 5, -10, X0 + 20, 20)           # the building straddles the south edge of the box
        def run(gap, framed=True):
            outer = shapely.box(X0 - 15, -20, X0 + 25, 25)
            g = F("g", "terrain", surface(outer.difference(shapely.box(X0 - gap, -15, X0 + W, -5))))
            return fidelity._domain(scene([g, F("b", "building", building(y0=-15))], framed), POL, box)
        self.assertEqual(run(0.0, framed=False)["status"], "FAIL")
        self.assertEqual(run(0.0)["status"], "PASS")
        bad = run(5e-4)
        self.assertEqual(bad["status"], "FAIL")
        self.assertAlmostEqual(bad["measured"]["border_uncovered_m2"], 5e-4 * 5, delta=3e-4)


class ReviewResiduals(unittest.TestCase):
    """R-VAL1."""
    def test_edges_too_long_to_reproject_are_refused(self):
        far = surface(shapely.box(6000, 0, 7500, 10))
        with self.assertRaisesRegex(ValueError, "geodetic_plan"):
            coverage.run(scene([F("g", "terrain", far)]), POL)

    def test_up_facing_cutoff_is_measured_from_plumb_everywhere(self):
        """A wall just over / just under the 1 degree cutoff is classified the same at the origin and 6 km out."""
        for shift, expected in ((0.54, "PASS"), (0.50, "FAIL")):          # 1.03 / 0.95 degrees over 30 m
            for x0 in (0.0, -6000.0):
                with self.subTest(shift=shift, x0=x0):
                    outer = shapely.box(x0 - 15, -10, x0 + 15, 20)
                    slot = shapely.box(x0, 0, x0 + 0.02, W)
                    V = np.array([(x0, 0, 0), (x0, W, 0), (x0 + shift, W, H), (x0 + shift, 0, H)], float)
                    T = np.array([[0, 1, 2], [0, 2, 3]])
                    if np.cross(V[1] - V[0], V[2] - V[0])[2] < 0:
                        T = T[:, [0, 2, 1]]
                    r = holes([F("g", "terrain", surface(outer.difference(slot))), F("w", "bank_wall", (V, T))])
                    self.assertEqual(r["status"], expected, r["measured"])


class NvdbHeightSentinel(unittest.TestCase):
    X, Y = -31393.3, 6733369.119             # EPSG:25833, Bergen

    def run_roads(self, z, road_offset_m=0.0):
        """One 100 m NVDB centreline with vertex heights z; a delivered road 6 m wide along its true position, moved
        sideways by road_offset_m."""
        frame = frame_from_geodetic(60.3913, 5.3221, 50.0).to_record()
        to = S.ToFrame(frame, "EPSG:25833")
        lon, lat = to.lonlat([self.X], [self.Y])
        to = S.ToFrame(frame_from_geodetic(float(lat[0]) - 0.002, float(lon[0]) - 0.004, 50.0).to_record(),
                       "EPSG:25833")
        xs = self.X + np.linspace(0, 100, len(z))
        wkt = "LINESTRING Z (" + ", ".join(f"{x} {self.Y} {h}" for x, h in zip(xs, z)) + ")"
        line = shapely.LineString(to.enu(xs, np.full(len(xs), self.Y), 2.0)[:, :2])
        road = surface(shapely.affinity.translate(line.buffer(3.0, cap_style="square"), yoff=road_offset_m))
        sc = scene_from_features([dict(F("r", "road", road), ext=[("no.nvdb.vegnett", "seg-1")])])
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "v.json"
            p.write_text(json.dumps({"objekter": [{"referanse": "seg-1", "typeVeg": "Enkel bilveg",
                                                   "geometri": {"wkt": wkt}}]}))
            return fidelity._bergen_roads(sc, POL, {"nvdb_vegnett": p}, to, shapely.box(-2000, -2000, 2000, 2000))

    def test_sentinel_heights_do_not_move_the_source_line(self):
        for z in ([2, 2, 2], [-999999] * 3, [2, -999999, 2]):
            with self.subTest(z=z):
                r = self.run_roads(z)
                self.assertEqual(r["status"], "PASS", r["measured"])
                self.assertEqual(r["measured"]["road_area_beyond_reach_m2"], 0.0)

    def test_real_road_offsets_still_caught(self):
        for z in ([2, 2, 2], [-999999] * 3):
            for off in (4.0, 45.0):                      # off the centreline; beyond src_road_reach_m
                with self.subTest(z=z, offset_m=off):
                    r = self.run_roads(z, off)
                    self.assertEqual(r["status"], "FAIL")
                    self.assertAlmostEqual(r["measured"]["covered_share_total"], 0.0, places=6)
                    self.assertEqual(r["measured"]["road_area_beyond_reach_m2"] > 0, off > 12)

    def test_only_the_exact_placeholder_is_masked(self):
        self.assertEqual(self.run_roads([-900000] * 3)["status"], "FAIL")


if __name__ == "__main__":
    unittest.main()
