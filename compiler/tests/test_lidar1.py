"""LIDAR-1 tests: sloped roof planes and the building-point rule for clouds without a building class
(compiler/adapters/beamng/lidar_shapes.py, DESIGN_LIDAR1.md). Synthetic fixtures only (DEMO-10 street release).

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_lidar1.py
"""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters")]

from beamng import check as CK  # noqa: E402
from beamng import lidar_shapes as LS  # noqa: E402
from beamng.release import Release  # noqa: E402
from compiler.tests import test_demo10 as T10  # noqa: E402
from compiler.tests import test_demo14 as T14  # noqa: E402

Z0 = T10.Z0
TALL = T14.TALL                       # released flat at Z0 + 18 over x 30..50, y 12..26


def true_gable(x, y):
    """The 'real' roof of TALL: a gable, ridge along x at y = 19, eaves Z0 + 18.4, ridge Z0 + 24 (slope 0.8)."""
    return Z0 + 24.0 - 0.8 * np.abs(y - 19.0)


def unclassified_cloud(rel, density=10.0, seed=11, noise=0.03, trees=True):
    """Like a 3DEP tile without class 6: roof points class 1 (single returns), ground class 2, and leaf-off tree
    points over TALL as first-of-two returns (class 1) whose last returns hit the roof."""
    rng = np.random.default_rng(seed)
    blds = LS.released_buildings(rel)
    pts, cls, rn, nr = [], [], [], []
    for fid, b in blds.items():
        x0, y0, x1, y1 = b.footprint.bounds
        n = int(density * (x1 - x0) * (y1 - y0))
        xy = np.stack([rng.uniform(x0, x1, n), rng.uniform(y0, y1, n)], 1)
        z = b.surface(xy)
        if fid == TALL:
            z = np.where(np.isfinite(z), true_gable(xy[:, 0], xy[:, 1]), np.nan)
        m = np.isfinite(z)
        k = int(m.sum())
        pts.append(np.c_[xy[m], z[m] + rng.normal(0, noise, k)])
        cls.append(np.full(k, 1))
        rn.append(np.ones(k))
        nr.append(np.ones(k))
    if trees:                                             # a tree crown over the TALL roof: first returns at +8 m
        xy = np.stack([rng.uniform(32, 38, 400), rng.uniform(13, 18, 400)], 1)
        pts.append(np.c_[xy, true_gable(xy[:, 0], xy[:, 1]) + 8.0])
        cls.append(np.full(400, 1))
        rn.append(np.ones(400))
        nr.append(np.full(400, 2))
    V, T, phys, fid = rel.collision_soup()
    keep = ~np.isin(fid, list(blds)) & (phys != "water_surface")
    tris = V[T[keep]]
    nz = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])[:, 2]
    g = CK.Ground(tris[nz > 0])
    xy = np.stack([rng.uniform(-40, 120, 40000), rng.uniform(-30, 60, 40000)], 1)
    zg, _, _ = g.floor(xy, np.full(len(xy), Z0))
    m = np.isfinite(zg)
    pts.append(np.c_[xy[m], zg[m]])
    cls.append(np.full(m.sum(), 2))
    rn.append(np.ones(m.sum()))
    nr.append(np.ones(m.sum()))
    xyz = np.concatenate(pts)
    src = (np.arange(len(xyz)) % 2 + 3).astype(np.uint16)
    t = np.full(len(xyz), T14.CAPTURE_T) + np.arange(len(xyz)) * 1e-3
    c = LS.Cloud(xyz, np.concatenate(cls).astype(np.uint8), src, t)
    c.extra = {"rn": np.concatenate(rn).astype(np.uint8), "nr": np.concatenate(nr).astype(np.uint8)}
    return c


class Lidar1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="lidar1_", dir=base))
        cls.rel = Release(T10.make_release(cls.tmp / "rel"))
        cls.lane, _ = T14.lane_of(cls.rel)
        cls.cloud = unclassified_cloud(cls.rel)
        cls.sel = cls.cloud.select_building(LS.P_PLANES)
        cls.recs, cls.meshes, cls.meta, cls.sha = LS.produce(cls.rel, cls.cloud, cls.lane, cls.tmp / "out",
                                                             log=lambda *a: None, prm=LS.P_PLANES)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_selection_drops_ground_and_first_returns(self):
        m = self.cloud.bmask
        self.assertFalse(m[self.cloud.cls == 2].any())                           # ground is never a building point
        tree = (self.cloud.extra["rn"] != self.cloud.extra["nr"])
        self.assertEqual(int(tree.sum()), 400)
        self.assertFalse(m[tree].any())                                          # first of several returns: out
        self.assertEqual(self.meta["building_points"]["building_classes"], [1])

    def test_gable_rebuilt_as_two_planes(self):
        r = self.recs[TALL]
        self.assertEqual(r["status"], "corrected", r.get("reasons"))
        self.assertEqual(r["roof_choice"]["model"], "planes", r["roof_choice"])
        sloped = [lv for lv in r["levels"] if lv["slope_deg"] > 30]
        self.assertEqual(len(sloped), 2, r["levels"])
        for lv in sloped:
            self.assertAlmostEqual(lv["slope_deg"], 38.66, delta=1.5)            # atan(0.8)
        self.assertLess(r["error_after"]["mae_m"], 0.15)
        self.assertGreater(r["error_before"]["mae_m"], 1.5)
        V, T = self.meshes[TALL]
        self.assertTrue(LS.mesh_closed(V, T)[0])
        self.assertLessEqual(V[:, 2].max(), Z0 + 24.0 + 0.2)                    # the tree did not lift the ridge
        self.assertLess(r["footprint_change_m2"], 0.05)

    def test_flat_roof_stays_flat(self):
        r = self.recs["f-bld-low"]
        self.assertEqual(r["status"], "kept")                                    # released roof is already right
        ch = r.get("roof_choice", {})
        if ch.get("model") == "planes":
            self.assertTrue(all(lv["slope_deg"] == 0 for lv in r["levels"]), r["levels"])

    def test_roof_detail_measured_not_built(self):
        d = self.recs[TALL]["roof_detail"]
        self.assertIn("objects", d)
        self.assertTrue(d["small_objects_detectable"])                           # 10 pts/m2 x 0.6 m2 >= 4

    def test_crossing_planes_split_and_closed(self):
        import shapely
        fp = shapely.box(0, 0, 10, 10)
        gx, gy, _ = LS.cell_grid(fp, 1.0)
        lab = (gx >= 5).astype(np.int64)
        planes = np.array([[0.0, 0.2, 10.0], [0.0, -0.2, 12.0]])               # equal at y = 5 on the x = 5 edge
        V, T, lv = LS.terrace_mesh(fp, gx, gy, lab, planes, 0.0, dict(LS.P_PLANES, regularise=False, thin_m=0.0))
        ok, probs = LS.mesh_closed(V, T)
        self.assertTrue(ok, probs)
        tri = V[T]
        vol = float(np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum() / 6)
        self.assertAlmostEqual(vol, 1100.0, delta=0.5)
        self.assertTrue(np.any(np.all(np.abs(V - [5.0, 5.0, 11.0]) < 2e-3, axis=1)))   # the crossing vertex

    def test_flat_levels_unchanged_by_plane_path(self):
        """A flat level given as heights and as (0, 0, h) planes gives the same shell (L3)."""
        import shapely
        fp = shapely.Polygon([(0, 0), (30, 0), (30, 10), (12, 10), (12, 25), (0, 25)])
        gx, gy, _ = LS.cell_grid(fp, 1.0)
        cx, cy = gx + 0.5, gy + 0.5
        h = np.where(cx > 20, 30.0, np.where(cy > 12, 12.0, 20.0))
        lab, hz = LS.segment_levels(gx, gy, h)
        V1, T1, _ = LS.terrace_mesh(fp, gx, gy, lab, hz, 0.0)
        V2, T2, _ = LS.terrace_mesh(fp, gx, gy, lab, np.c_[np.zeros(len(hz)), np.zeros(len(hz)), hz], 0.0)
        self.assertEqual(V1.shape, V2.shape)
        self.assertTrue(np.array_equal(T1, T2))
        self.assertTrue(np.allclose(V1, V2, atol=1e-9))

    def test_a1_a2_compare_like_with_like(self):
        """A plane shell is compared with the same plane model without outline regularisation, not with the flat
        staircase (which scores ~1.2 m on this gable and would make A2 meaningless)."""
        r = self.recs[TALL]
        self.assertLess(r["staircase_mae_m"], 0.3, r)
        self.assertIsNotNone(r["wall_planes"]["staircase"])

    def test_no_plane_steeper_than_limit(self):
        """Edge cells catching wall points must not leave a near-vertical roof plane."""
        import shapely
        rng = np.random.default_rng(3)
        fp = shapely.box(0, 0, 12, 8)
        gx, gy, _ = LS.cell_grid(fp, 1.0)
        n = 1200
        xy = np.stack([rng.uniform(0, 12, n), rng.uniform(0, 8, n)], 1)
        z = 10.0 + 0.2 * xy[:, 1] + rng.normal(0, 0.03, n)                    # an 11 deg shed roof
        wall = xy[:, 0] > 11.6                                                  # last strip: points down a wall
        z[wall] = 10.0 + 0.2 * xy[wall, 1] - 25.0 * (xy[wall, 0] - 11.6)
        lab, pl = LS.segment_planes(gx, gy, np.c_[xy, z], LS.P_PLANES)
        slopes = np.degrees(np.arctan(np.hypot(pl[:, 0], pl[:, 1])))
        self.assertTrue((slopes <= LS.P_PLANES["max_slope_deg"]).all(), slopes)

    def test_last_return_rule_needs_return_numbers(self):
        c = LS.Cloud(self.cloud.xyz, self.cloud.cls)
        with self.assertRaises(LS.ShapeError):
            c.select_building(LS.P_PLANES)


if __name__ == "__main__":
    unittest.main()
