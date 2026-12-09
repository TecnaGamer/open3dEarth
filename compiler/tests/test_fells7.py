"""FELLS-7 tests: released curb walls (KERB-1 class `kerb`) are drawn with the stepped-kerb look (face shading, light
arris, dark strip at the foot); ground polygons of a data file cut the ground triangles along their outline (no
stair-stepped edge); the README says the step is real when it is (docs/ROAD_LOOK.md 12). Synthetic fixtures only.

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_fells7.py
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters")]

from beamng import build as B  # noqa: E402
from beamng import check as CK  # noqa: E402
from beamng import furniture as FU  # noqa: E402
from beamng import level as LV  # noqa: E402
from beamng import road as RL  # noqa: E402
from beamng import route as RT  # noqa: E402
from beamng.release import Release  # noqa: E402
from compiler.tests import test_demo2 as T2  # noqa: E402
from compiler.tests import test_fells2 as F2  # noqa: E402
from compiler.tests import test_fells5 as F5  # noqa: E402


def _tmp(prefix):
    base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
    base.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix=prefix, dir=base))


def _area2(C):
    """Signed plan area of triangles C (m,3,3)."""
    e1, e2 = C[:, 1, :2] - C[:, 0, :2], C[:, 2, :2] - C[:, 0, :2]
    return 0.5 * (e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0])


def _lum(a):
    return (RL._lin(np.asarray(a, np.float64) / 255.0) @ np.array([0.2126, 0.7152, 0.0722]))


class StepLook(unittest.TestCase):
    """Curb walls: the face material, the foot strip, the arris, the README."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = _tmp("fells7k_")
        (cls.tmp / "route.json").write_text(json.dumps(T2.ROUTE))
        cls.tex = T2.make_textures(cls.tmp / "tex")
        cls.rel = T2.make_release(cls.tmp / "rel")
        rl, g = cls._rl()
        parts = rl.strips(g)                         # no class kerb in this release: road.py draws its own face
        name = next(k for k in parts if k.startswith("o3e_v_road_edge_"))
        C = parts[name][0][parts[name][1]]
        n = np.cross(C[:, 1] - C[:, 0], C[:, 2] - C[:, 0])
        cls.walls = C[np.abs(n[:, 2]) < 0.1 * np.linalg.norm(n, axis=1)]   # stand-in released curb walls
        cls.walls[:, :, 2] -= RL.LIFT_KERB_M * (cls.walls[:, :, 2] > cls.walls[:, :, 2].min(axis=1)[:, None] + 1e-6)
        cls.plain = (rl, rl.report["strips"])

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    @classmethod
    def _rl(cls, walls=None):
        r = Release(cls.rel)
        rt = RT.resolve(RT.load_spec(cls.tmp / "route.json"), RT.centerlines(r.features()["features"], r.frame))
        rl = RL.RoadLook(r, LV.TextureSets(cls.tex), rt["lane"], r.instance_feature_ids(), "granite_curb", False,
                         log=lambda *a: None)
        if walls is not None:                        # as if the release had class `kerb` walls there
            rl.kerb_cells = RL._wall_cells(walls)
            rl.kerb_wall_z = RL._wall_z(walls)
        V, T, _, _ = r.collision_soup()
        return rl, CK.Ground(V[T])

    def _walls_drawn(self):
        rl, g = self._rl(self.walls)
        P = self.walls.reshape(-1, 3)
        T = np.arange(len(P)).reshape(-1, 3)
        return rl, g, rl.wall_parts("f-kerb", "kerb", P, T, None)

    def test_wall_swapped_to_the_step_material(self):              # fail-first: released walls kept "concrete"
        rl, _, parts = self._walls_drawn()
        self.assertEqual(len(parts), 1)
        d, P, T, N, UV = parts[0]
        self.assertEqual(d[1], "kerb_step")
        self.assertAlmostEqual(float(np.abs(P[T] - self.walls).max()), 0.0)          # the same triangles, moved nowhere
        v = UV[:, 1]
        lo, hi = RL.ATLAS_STEP["face"]
        self.assertTrue(np.all((v > lo) & (v < hi)))
        foot = P[:, 2] <= np.array([rl.kerb_wall_z[(int(a), int(b))][0]
                                    for a, b in np.round(P[:, :2] * 1000).astype(np.int64)]) + 1e-9
        self.assertTrue(np.all(v[foot] < lo + 0.02) and np.all(v[~foot] > hi - 0.02))
        # u follows the kerb line (the top band's u): most wall triangles take it, so stone joints line up
        st = rl._wall_stats
        self.assertGreater(st["tris_u_from_kerb_line"], 0.9 * st["tris"])
        # along a wall triangle, u changes by its length / kerb period (no stretch)
        Lk = float(sum(RL.STYLES["granite_curb"]["kerb"]["stones_m"]))
        C, U = P[T], UV[T][:, :, 0]
        ext = np.max([np.hypot(*(C[:, i, :2] - C[:, j, :2]).T) for i, j in ((0, 1), (1, 2), (2, 0))], axis=0)
        self.assertLess(float(np.abs((U.max(axis=1) - U.min(axis=1)) * Lk - ext).max()), 0.02 + 0.05 * ext.max())

    def test_wall_u_on_chains_of_different_lengths(self):           # the real build had 72 chains of mixed sizes
        rl = RL.RoadLook.__new__(RL.RoadLook)
        X1 = np.column_stack([np.linspace(0, 10, 21), np.zeros(21), np.zeros(21)])
        X2 = np.column_stack([np.zeros(7), np.linspace(20, 23, 7), np.zeros(7)])
        rl._lines = [([0], X1, None, np.linspace(0, 10, 21), 10.0), ([1], X2, None, np.linspace(0, 3, 7), 3.0)]
        rl._wall_stats = {"tris_u_from_kerb_line": 0, "tris_u_along_wall": 0}
        Cv = np.array([[(2.0, 0.0, 0.0), (4.0, 0.0, 0.0), (4.0, 0.0, 0.15)],
                       [(0.0, 21.0, 0.0), (0.0, 22.0, 0.0), (0.0, 22.0, 0.15)]])
        u = rl._wall_u(Cv).reshape(2, 3)
        self.assertTrue(np.allclose(u[0], [2.0, 4.0, 4.0]) and np.allclose(u[1], [1.0, 2.0, 2.0]))
        self.assertEqual(rl._wall_stats["tris_u_from_kerb_line"], 2)

    def test_build_hook_draws_kerb_walls_with_the_step_material(self):
        rl, _, _ = self._walls_drawn()
        r = Release(self.rel)
        col = B.Collector(500.0)
        P = self.walls.reshape(-1, 3)
        T = np.arange(len(P)).reshape(-1, 3)
        mat = sorted(r.material_defs)[0]
        B._add_feature_visual(col, r, LV.TextureSets(self.tex), mat, P, T, None, rl, "f-kerb", "kerb")
        mats = {k[2] for k in col.visual}
        self.assertEqual(mats, {"o3e_v_road_kerb_step_granite_curb"})
        col2 = B.Collector(500.0)                    # without the road look: as released
        B._add_feature_visual(col2, r, LV.TextureSets(self.tex), mat, P, T, None)
        self.assertNotIn("o3e_v_road_kerb_step_granite_curb", {k[2] for k in col2.visual})

    def test_foot_strip_and_gutter_do_not_overlap(self):            # fail-first: no strip before
        rl, g = self._rl(self.walls)
        parts = rl.strips(g)
        st = rl.report["strips"]
        step = "o3e_v_road_kerb_step_granite_curb"
        self.assertIn(step, parts)
        self.assertGreater(st["shadow_m"], 0.9 * self.plain[1]["face_m"])
        P, T, _, UV = parts[step]
        v = UV[:, 1]
        self.assertTrue(np.all((v >= RL.ATLAS_STEP["shadow"][0] - 1e-9) & (v <= RL.ATLAS_STEP["shadow"][1] + 1e-9)))
        # the strip lies on the carriageway side of the curb line, SHADOW_W_M wide, on the floor + the gutter lift
        C = P[T]
        z, _, _ = g.floor(C.mean(axis=1)[:, :2], C.mean(axis=1)[:, 2])
        self.assertLess(float(np.nanmax(np.abs(C.mean(axis=1)[:, 2] - z - RL.LIFT_GUTTER_M))), 0.01)
        # the gutter band of the stepped chains starts at the strip's outer edge: total band width unchanged
        self.assertEqual(st["kerb_m"], self.plain[1]["kerb_m"])
        self.assertEqual(st.get("gutter_m"), self.plain[1].get("gutter_m"))

    def test_atlas_reads_as_a_step(self):
        rl, _ = self._rl(self.walls)
        name = rl.look_material("kerb_step")
        maps = RL.kerb_step_maps(LV.TextureSets(self.tex), rl.mats[name]["kerb"], name)
        img = maps["baseColorMap"][0]
        q = RL.KERB_FACE["rows"]
        self.assertEqual(img.shape[0], 4 * q)
        face = _lum(img[3 * q:])[::-1].mean(axis=1)                 # rows v 0 (foot) -> 0.25 (top)
        strip = _lum(img[q:2 * q])[::-1].mean(axis=1)               # v 0.5 (at the wall) -> 0.75
        self.assertLess(face[: q // 8].mean(), face[q // 2])        # grimy foot
        self.assertGreater(face[-2:].mean(), 1.3 * face[q // 2])    # light arris at the top
        edge = rl._edge_material("asphalt", float(sum(rl.style["kerb"]["stones_m"])))
        self.assertEqual(rl.mats[edge]["kerb"].get("arris"), "light")
        top = _lum(RL.kerb_maps(LV.TextureSets(self.tex), rl.mats[edge]["kerb"], edge + "_k")["baseColorMap"][0])
        self.assertLess(face[q // 2], top.mean())                   # the face is darker than the top stone
        self.assertLess(strip.max(), 0.08)                          # dark strip
        self.assertLess(strip[0], strip[-1])                        # darkest against the wall
        plain_rl = self.plain[0]                                    # no curb walls: the arris stays as before
        e2 = plain_rl._edge_material("asphalt", float(sum(plain_rl.style["kerb"]["stones_m"])))
        self.assertNotIn("arris", plain_rl.mats[e2]["kerb"])

    def test_readme_says_whether_the_step_is_real(self):
        base = {"style_name": "granite_curb", "style_chosen_by": "flag", "corridor_m": 120.0,
                "strips": {"kerb_m": 10.0, "face_m": 1.0, "gutter_m": 9.0, "shadow_m": 8.0}}
        old = "\n".join(RL.readme_lines(base))
        self.assertIn("no kerb step here", old)                      # a flush release keeps the old text
        new = "\n".join(RL.readme_lines(dict(base, kerb_walls={"tris": 12})))
        self.assertNotIn("no kerb step", new)
        self.assertIn("REAL", new)


class PolygonEdges(unittest.TestCase):
    """Ground polygons of a data file: the drawn edge follows the polygon, not whole triangles by centroid."""

    def _rl(self, polys):
        rl = RL.RoadLook.__new__(RL.RoadLook)
        rl.overrides = {"features": {}, "ground": [(np.asarray(p, np.float64), ("look", "sett", "T", "t"))
                                                   for p in polys]}
        rl.report = {}
        return rl

    def _grid(self, n=10, h=2.0):
        xs = np.arange(n + 1) * h
        X, Y = np.meshgrid(xs, xs, indexing="ij")
        P = np.column_stack([X.ravel(), Y.ravel(), 0.1 * X.ravel() + 0.2 * Y.ravel() + 1.0])
        idx = np.arange((n + 1) ** 2).reshape(n + 1, n + 1)
        a, b, c, d = idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel()
        T = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
        N = np.tile([0.0, 0.0, 1.0], (len(P), 1))
        return P, T, N

    def test_cut_along_a_concave_polygon(self):                     # fail-first: whole triangles by centroid
        L = [(3.3, 3.1), (15.7, 3.1), (15.7, 8.9), (9.1, 8.9), (9.1, 16.3), (3.3, 16.3)]   # an L, off the grid
        rl = self._rl([L])
        P, T, N = self._grid()
        P2, T2, N2 = rl._split_at_polygons(P, T, N)
        C = P2[T2]
        ar = _area2(C)
        self.assertTrue(np.all(ar > 0))                               # up-facing, as the input
        self.assertAlmostEqual(float(ar.sum()), 400.0, places=6)      # nothing lost, nothing doubled
        self.assertLess(float(np.abs(C[:, :, 2] - (0.1 * C[:, :, 0] + 0.2 * C[:, :, 1] + 1.0)).max()), 1e-9)
        self.assertLess(float(np.abs(N2 - [0, 0, 1]).max()), 1e-12)
        ins = RL._in_poly(np.array(L), C.mean(axis=1)[:, :2])
        self.assertAlmostEqual(float(ar[ins].sum()), 12.4 * 5.8 + 5.8 * 7.4, places=6)   # exactly the polygon
        # every piece is wholly on one side: points just inside each corner agree with the centroid
        for k in range(3):
            pt = C[:, k, :2] + 0.01 * (C.mean(axis=1)[:, :2] - C[:, k, :2])
            self.assertTrue(np.array_equal(RL._in_poly(np.array(L), pt), ins))
        self.assertGreater(rl.report["ground_polygon_cut"]["triangles_cut"], 0)

    def test_first_polygon_wins_and_untouched_triangles_stay(self):
        A = [(1.0, 1.0), (9.0, 1.0), (9.0, 9.0), (1.0, 9.0)]
        Bp = [(5.0, 5.0), (13.0, 5.0), (13.0, 13.0), (5.0, 13.0)]
        rl = self._rl([A, Bp])
        P, T, N = self._grid()
        P2, T2, _ = rl._split_at_polygons(P, T, N)
        C = P2[T2]
        ar = _area2(C)
        cen = C.mean(axis=1)[:, :2]
        inA, inB = RL._in_poly(np.array(A), cen), RL._in_poly(np.array(Bp), cen)
        self.assertAlmostEqual(float(ar[inA].sum()), 64.0, places=6)
        self.assertAlmostEqual(float(ar[inB & ~inA].sum()), 64.0 - 16.0, places=6)
        far = np.all(P[T][:, :, 0] >= 14.0, axis=1)                  # triangles no outline touches: kept as they were
        kept = {tuple(t) for t in T2.tolist()}
        self.assertTrue(all(tuple(t) in kept for t in T[far].tolist()))


class PolygonEdgesInABuild(unittest.TestCase):
    """The FELLS-5 fixture with a sett polygon whose outline crosses the ground strip (y 8..10) obliquely and off the
    triangle corners: the sett ground is exactly the polygon's part of the strip."""
    POLY = [(-20.3, 7.9), (20.7, 7.9), (5.3, 10.1), (-20.3, 10.1)]

    @classmethod
    def setUpClass(cls):
        cls.tmp = _tmp("fells7p_")
        (cls.tmp / "route.json").write_text(json.dumps(F2.ROUTE))
        cls.tex = F2.make_textures(cls.tmp / "tex", 2.0)
        cls.rel = F2.make_release(cls.tmp / "rel", F2.FRAME_US)
        cls.spec = F5.make_spec(cls.tmp / "spec", surfaces=[
            {"osm": "way/f-walk-n", "look": "brick", "label": "OBSERVED test brick"},
            {"polygon_lonlat": [list(p) for p in cls.POLY], "look": "sett", "label": "OBSERVED test sett"}])
        with mock.patch.object(FU, "georef", F5.fake_georef):
            cls.rep = B.build(cls.rel, cls.tmp / "on", cls.tmp / "route.json", cls.tex, waterfront=cls.spec,
                              log=lambda *a: None, write_zip=False, level="o3e_test_fells7", road_look="granite_curb")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_sett_ground_is_the_polygon_part_of_the_strip(self):     # fail-first: saw-tooth edges
        import shapely
        mats = F2._tris_by_material(self.tmp / "on")
        sett = mats["o3e_v_road_surface_sett"]
        ground = sett[np.all((sett[:, :, 1] > 7.0) & (sett[:, :, 1] < 11.0), axis=1)]   # the polygon's ground part
        self.assertGreater(len(ground), 0)
        poly = shapely.Polygon(self.POLY)
        near = shapely.buffer(poly, 1e-4)
        self.assertTrue(all(shapely.contains_xy(near, *ground[:, :, :2].reshape(-1, 2).T)))   # nothing sticks out
        want = shapely.intersection(poly, shapely.box(-150.0, 8.0, 150.0, 10.0)).area
        self.assertAlmostEqual(float(np.abs(_area2(ground)).sum()), want, delta=1e-3 * want)  # and none is missing
        self.assertGreater(self.rep["road_look"]["ground_polygon_cut"]["triangles_cut"], 0)


if __name__ == "__main__":
    unittest.main()
