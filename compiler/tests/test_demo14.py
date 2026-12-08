"""DEMO-14 tests: lidar-checked building shapes (compiler/adapters/beamng/lidar_shapes.py).

Fixtures are synthetic only: the DEMO-10 street release (a gabled house, a tall flat block, a low neighbour, a stepped
building) and a synthetic classified point cloud sampled from known "true" surfaces.

Cases where a wrong correction must be REJECTED:
  - the gabled house: a terrace model cannot beat its correct released roof (G3);
  - an unchanged flat block (G3, no gain);
  - stale lidar (G2);
  - sparse lidar (G1);
  - a shifted cloud (D2, fail closed for the whole file);
  - a lane hit (G7).

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_demo14.py
"""
import hashlib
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

from beamng import check as CK  # noqa: E402
from beamng import facade as FA  # noqa: E402
from beamng import level as LV  # noqa: E402
from beamng import lidar_shapes as LS  # noqa: E402
from beamng import route as RT  # noqa: E402
from beamng.release import Release  # noqa: E402
from compiler.tests import test_demo2 as T2  # noqa: E402
from compiler.tests import test_demo10 as T10  # noqa: E402

Z0 = T10.Z0
TALL = "f-bld-tall"          # released flat at Z0 + 18 over x 30..50, y 12..26
TRUE_HI = Z0 + 26.0          # true roof: x >= 40 is a tower part 8 m higher (the released block is a demoted flat top)
CAPTURE_T = 1.36e9 - 1e9     # adjusted standard GPS time, early 2023


def true_tall(x, y):
    return np.where(x >= 40.0, TRUE_HI, Z0 + 18.0)


def synth_cloud(rel, density=10.0, seed=7, shift=(0.0, 0.0), drop_tall_frac=0.0, noise=0.03):
    """Building points on the true roofs (the released roof for every building except TALL), wall points just inside
    the outline, a crane spike on TALL, and ground points on the released ground. Two flight strips."""
    rng = np.random.default_rng(seed)
    blds = LS.released_buildings(rel)
    pts, cls = [], []
    for fid, b in blds.items():
        x0, y0, x1, y1 = b.footprint.bounds
        n = int(density * (x1 - x0) * (y1 - y0))
        xy = np.stack([rng.uniform(x0, x1, n), rng.uniform(y0, y1, n)], 1)
        z = b.surface(xy)
        if fid == TALL:
            z = np.where(np.isfinite(z), true_tall(xy[:, 0], xy[:, 1]), np.nan)
            if drop_tall_frac:
                z[(xy[:, 0] - x0) / (x1 - x0) < drop_tall_frac] = np.nan
        m = np.isfinite(z)
        pts.append(np.c_[xy[m], z[m] + rng.normal(0, noise, m.sum())])
        cls.append(np.full(m.sum(), 6))
    pts.append(np.array([[35.0 + 0.01 * k, 20.0, Z0 + 60.0] for k in range(5)]))      # crane tip (outlier)
    cls.append(np.full(5, 6))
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
    xyz = np.concatenate(pts)
    xyz[:, :2] += shift
    src = (np.arange(len(xyz)) % 2 + 3).astype(np.uint16)
    t = np.full(len(xyz), CAPTURE_T) + np.arange(len(xyz)) * 1e-3
    return LS.Cloud(xyz, np.concatenate(cls).astype(np.uint8), src, t)


def lane_of(rel):
    rt = RT.resolve(T2.ROUTE, RT.centerlines(rel.features()["features"], rel.frame))
    return np.asarray(rt["lane"], np.float64), np.asarray(rt["s"], np.float64)


class Demo14(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="demo14_", dir=base))
        cls.reldir = T10.make_release(cls.tmp / "rel")
        cls.rel = Release(cls.reldir)
        cls.lane, cls.s = lane_of(cls.rel)
        cls.cloud = synth_cloud(cls.rel)
        cls.recs, cls.meshes, cls.meta, cls.sha = LS.produce(cls.rel, cls.cloud, cls.lane, cls.tmp / "out",
                                                             log=lambda *a: None)
        cls.path = cls.tmp / "out" / "building_shapes.json"

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # ---- correction where the lidar supports it --------------------------------------------------------------------
    def test_demoted_block_corrected_with_true_levels(self):
        r = self.recs[TALL]
        self.assertEqual(r["status"], "corrected", r.get("reasons"))
        zs = sorted(lv["z"] for lv in r["levels"])
        self.assertEqual(len(zs), 2)
        self.assertAlmostEqual(zs[0], Z0 + 18.0, delta=0.1)
        self.assertAlmostEqual(zs[1], TRUE_HI, delta=0.1)                  # the crane spike does not lift it
        self.assertLess(r["error_after"]["mae_m"], 0.2)
        self.assertGreater(r["error_before"]["mae_m"], 3.0)
        self.assertLess(r["footprint_change_m2"], 0.05)
        V, T = self.meshes[TALL]
        self.assertTrue(LS.mesh_closed(V, T)[0])
        self.assertLessEqual(V[:, 2].max(), TRUE_HI + 0.06)
        self.assertAlmostEqual(V[:, 2].min(), Z0, delta=1e-5)               # base kept (GLB float32)

    def test_measurement_flags_missing_mass(self):
        m = self.recs[TALL]["measure"]
        self.assertGreater(m["missing_m2"], 100.0)                          # half of 20 x 14 m is 8 m too low
        self.assertEqual(m["spike_m2"], 0.0)
        self.assertEqual(len(m["lidar_levels"]), 2)
        self.assertEqual(len(m["released_levels"]), 1)
        self.assertEqual(m["capture"][0][:4], "2023")

    # ---- wrong corrections are rejected --------------------------------------------------------------------------
    def test_gable_roof_not_flattened(self):
        r = self.recs["f-bld-gable"]
        self.assertEqual(r["status"], "kept")
        self.assertTrue(any(x.startswith("G3") for x in r["reasons"]), r["reasons"])
        # the released roof is right; 1 m cell medians on a 45 deg slope scatter ~0.2 m (same metric for both)
        self.assertLess(r["error_before"]["mae_m"], 0.35)
        self.assertGreater(r["error_after"]["mae_m"], r["error_before"]["mae_m"])

    def test_correct_buildings_kept(self):
        for fid in ("f-bld-low", "f-bld-step"):
            self.assertEqual(self.recs[fid]["status"], "kept", fid)
            self.assertNotIn(fid, self.meshes if self.recs[fid]["status"] == "corrected" else {})

    def test_stale_lidar_rejected(self):
        b = LS.released_buildings(self.rel)[TALL]
        rec, _ = LS.assess(b, self.cloud, None, built_year=2025, capture=("2023-01-02", "2023-02-01"))
        self.assertEqual(rec["status"], "kept")
        self.assertTrue(any(x.startswith("G2") for x in rec["reasons"]))

    def test_sparse_lidar_rejected(self):
        cloud = synth_cloud(self.rel, drop_tall_frac=0.5)
        b = LS.released_buildings(self.rel)[TALL]
        rec, _ = LS.assess(b, cloud, None)
        self.assertEqual(rec["status"], "kept")
        self.assertTrue(any(x.startswith("G1") for x in rec["reasons"]), rec["reasons"])

    def test_shifted_cloud_fails_closed(self):
        cloud = synth_cloud(self.rel, shift=(1.5, 0.0))
        with self.assertRaises(LS.ShapeError):
            LS.produce(self.rel, cloud, self.lane, self.tmp / "out_shift", log=lambda *a: None)

    def test_lane_hit_rejects(self):
        hit = {"pass": False, "hits": [{"x": 0}], "candidates": 1}
        with mock.patch.object(CK, "route_obstruction", return_value=hit):
            recs, _, _, _ = LS.produce(self.rel, self.cloud, self.lane, self.tmp / "out_lane", log=lambda *a: None)
        self.assertEqual(recs[TALL]["status"], "kept")
        self.assertTrue(any(x.startswith("G7") for x in recs[TALL]["reasons"]))

    def test_lane_clear_for_real(self):
        self.assertEqual(self.recs[TALL]["lane_clearance"]["hits"], 0)

    # ---- the mesh is closed for any terrace partition --------------------------------------------------------------
    def test_terrace_mesh_closed_courtyard_three_levels(self):
        import shapely
        fp = shapely.Polygon([(0, 0), (30, 0), (30, 10), (12, 10), (12, 25), (0, 25)],
                             [[(3, 3), (8, 3), (8, 7), (3, 7)]])
        gx, gy, _ = LS.cell_grid(fp, 1.0)
        cx, cy = gx + 0.5, gy + 0.5
        h = np.where(cx > 20, 30.0, np.where(cy > 12, 12.0, 20.0))         # three levels meeting at one corner
        lab, hz = LS.segment_levels(gx, gy, h)
        self.assertEqual(sorted(hz.tolist()), [12.0, 20.0, 30.0])
        V, T, lv = LS.terrace_mesh(fp, gx, gy, lab, hz, 0.0)
        ok, probs = LS.mesh_closed(V, T)
        self.assertTrue(ok, probs)
        tri = V[T]
        vol = float(np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum() / 6)
        expect = sum(g.area * z for g, z in zip(lv, hz))
        self.assertAlmostEqual(vol, expect, delta=1e-3 * expect)
        n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        n /= np.linalg.norm(n, axis=1)[:, None]
        self.assertTrue(np.all((np.abs(n[:, 2]) < 1e-9) | (np.abs(np.abs(n[:, 2]) - 1) < 1e-9)))  # walls exactly vertical

    def test_terrace_mesh_closed_parts_touching_at_a_point(self):
        import shapely
        fp = shapely.union_all([shapely.box(0, 0, 10, 10), shapely.box(10, 10, 20, 20)])   # pinch at (10, 10)
        gx, gy, _ = LS.cell_grid(fp, 1.0)
        h = np.where(gx < 10, 15.0, 25.0)
        lab, hz = LS.segment_levels(gx, gy, h)
        V, T, lv = LS.terrace_mesh(fp, gx, gy, lab, hz, 0.0)
        ok, probs = LS.mesh_closed(V, T)
        self.assertTrue(ok, probs)
        tri = V[T]
        up = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])[:, 2] > 0
        plan = LS._poly_of_tris(tri[up][:, :, :2])
        self.assertLess(plan.symmetric_difference(fp).area, 0.05)

    def test_regularised_rotated_tower_has_straight_walls(self):
        """DEMO-14b: a square tower turned 30 deg against its podium footprint. The staircase fit gives many short
        walls; the regularised fit gives the tower's 4 walls plus the podium's 4 (A1), stays closed, and its height
        error is no worse than the staircase one (A2)."""
        import shapely
        from beamng import release as _r  # noqa: F401  (package import path check)
        fp = shapely.box(0, 0, 40, 30)
        tower = shapely.affinity.rotate(shapely.box(12, 8, 26, 22), 30, origin="centroid")
        rng = np.random.default_rng(3)
        xy = np.stack([rng.uniform(0, 40, 24000), rng.uniform(0, 30, 24000)], 1)
        z = np.where(shapely.contains_xy(tower, xy[:, 0], xy[:, 1]), 60.0, 12.0) + rng.normal(0, 0.03, len(xy))
        cloud = LS.Cloud(np.c_[xy, z], np.full(len(xy), 6, np.uint8), None, np.full(len(xy), CAPTURE_T))
        P = np.array([(0, 0, 0), (40, 0, 0), (40, 30, 0), (0, 30, 0), (0, 0, 5), (40, 0, 5), (40, 30, 5), (0, 30, 5)], float)
        T = np.array([(4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6),
                      (3, 0, 4), (3, 4, 7)])
        b = LS.Building("f-rot", P, T, {})
        rec_s, mesh_s = LS.assess(b, cloud, None, LS.P_STAIRCASE)
        rec_r, mesh_r = LS.assess(b, cloud, None, LS.P)
        self.assertEqual(rec_r["status"], "corrected", rec_r["reasons"])
        self.assertTrue(LS.mesh_closed(*mesh_r)[0])
        self.assertEqual(LS.shape_gates(rec_r, mesh_r, rec_s, mesh_s, expected=8), [])
        self.assertLessEqual(rec_r["wall_planes"]["regularised"], 10)
        self.assertGreater(rec_r["wall_planes"]["staircase"], 2 * rec_r["wall_planes"]["regularised"])

    def test_shape_gates_reject_worse_or_busier(self):
        V, T = self.meshes[TALL]
        rs = {"error_after": {"mae_m": 0.2}}
        bad = LS.shape_gates({"error_after": {"mae_m": 0.5}}, (V, T), rs, (V, T))
        self.assertTrue(any(x.startswith("A2") for x in bad))                 # 0.5 > max(0.24, 0.35)
        bad = LS.shape_gates({"error_after": {"mae_m": 0.2}}, (V, T), rs, (V, T), expected=40)
        self.assertTrue(any(x.startswith("A1") for x in bad))                 # far fewer planes than hand-counted
        self.assertEqual(LS.shape_gates({"error_after": {"mae_m": 0.3}}, (V, T), rs, (V, T)), [])

    def test_closed_check_detects_invalid_fixtures(self):
        V, T = self.meshes[TALL]
        self.assertFalse(LS.mesh_closed(V, T[1:])[0])                       # a hole
        self.assertFalse(LS.mesh_closed(V, T[:, ::-1])[0])                  # inverted
        T2_ = T.copy()
        T2_[0] = T2_[0][[0, 2, 1]]
        self.assertFalse(LS.mesh_closed(V, T2_)[0])                         # one flipped triangle

    # ---- file, loader and the adapter wrapper ----------------------------------------------------------------------
    def test_loader_fails_closed(self):
        good = self.path.read_bytes()
        LS.load_shapes(self.path, self.rel, hashlib.sha256(good).hexdigest())
        with self.assertRaises(LS.ShapeError):
            LS.load_shapes(self.path, self.rel, "0" * 64)
        bad = self.tmp / "bad.json"
        for mut in (lambda d: d.update(kind="other"), lambda d: d.update(frame="sha256:" + "0" * 64),
                    lambda d: d["buildings"].update({"f-not-a-building": d["buildings"][TALL]}),
                    lambda d: d["buildings"][TALL]["mesh"].update(T=d["buildings"][TALL]["mesh"]["T"][1:])):
            d = json.loads(good)
            mut(d)
            bad.write_text(json.dumps(d))
            with self.assertRaises(LS.ShapeError):
                LS.load_shapes(bad, self.rel)

    def test_shaped_release_replaces_visual_and_collision(self):
        sr = LS.apply(self.rel, self.path)
        self.assertIs(LS.apply(self.rel, None), self.rel)
        V0, T0, p0, f0 = self.rel.collision_soup()
        V1, T1, p1, f1 = sr.collision_soup()
        Vs, Ts = self.meshes[TALL]
        self.assertEqual(int((f1 == TALL).sum()), len(Ts))
        other0 = V0[T0[f0 != TALL]]
        other1 = V1[T1[f1 != TALL]]
        self.assertTrue(np.array_equal(other0, other1))                     # everything else untouched
        self.assertEqual(set(p1[f1 == TALL]), set(p0[f0 == TALL]))
        got = [vm for vm in sr.visual_meshes() if vm["feature_id"] == TALL]
        self.assertEqual(len(got), 1)
        self.assertEqual(len(got[0]["T"]), len(Ts))
        n_other = sum(1 for vm in self.rel.visual_meshes() if vm["feature_id"] != TALL)
        self.assertEqual(sum(1 for vm in sr.visual_meshes() if vm["feature_id"] != TALL), n_other)

    def test_facade_generator_consumes_corrected_shape(self):
        sr = LS.apply(self.rel, self.path)
        fac = FA.Facades(sr, sr.features()["features"], LV.TextureSets(None), self.lane, self.s, log=lambda *a: None)
        for vm in sr.visual_meshes():
            if vm["class"] == "building":
                fac.take(vm, vm["T"])
        rep = fac.generate()
        info = rep["buildings"][TALL]
        self.assertGreater(info["tris"], 0)
        # the tower part's walls reach the corrected height: the generator saw walls above the released 18 m
        walls = np.concatenate(fac.walls[TALL])
        self.assertAlmostEqual(float(walls[:, :, 2].max()), TRUE_HI, delta=0.06)

    def test_build_with_flag(self):
        """DESIGN.md 17: build.py with --building-shapes. The shell replaces the building (visual and collision), the
        package check passes, the report names the file, and a building both replaced and corrected is refused."""
        from beamng import build as B
        route = self.tmp / "route.json"
        route.write_text(json.dumps(T2.ROUTE))
        sha = hashlib.sha256(self.path.read_bytes()).hexdigest()
        rep = B.build(self.reldir, self.tmp / "b_on", route, None, log=lambda *a: None, write_zip=False,
                      facades="temperate_brick", building_shapes=self.path, building_shapes_sha256=sha)
        self.assertTrue(rep["check"]["references_ok"])
        self.assertEqual(rep["building_shapes"]["corrected"], [TALL])
        self.assertGreater(rep["facades"]["buildings"][TALL]["windows"], 0)
        off = B.build(self.reldir, self.tmp / "b_off", route, None, log=lambda *a: None, write_zip=False,
                      facades="temperate_brick")
        self.assertNotIn("building_shapes", off)
        idx = self.tmp / "repl"
        idx.mkdir(exist_ok=True)
        P, T = T2._box(30, 50, 12, 26, Z0, Z0 + 18.0)
        (idx / "a.glb").write_bytes(T2._glb([("a", [(P, T, 0)])], [{"name": "brick"}]))
        (idx / "index.json").write_text(json.dumps({"frame_digest": T2.FD, "groups": [
            {"file": "a.glb", "sha256": hashlib.sha256((idx / "a.glb").read_bytes()).hexdigest(), "usable": True,
             "feature_ids": [TALL]}]}))
        with self.assertRaises(Exception):
            B.build(self.reldir, self.tmp / "b_both", route, None, idx / "index.json", log=lambda *a: None,
                    write_zip=False, building_shapes=self.path)

    def test_deterministic(self):
        recs, meshes, _, sha = LS.produce(self.rel, self.cloud, self.lane, self.tmp / "out_again", log=lambda *a: None)
        self.assertEqual(sha, self.sha)

    # ---- visibility and dates --------------------------------------------------------------------------------------
    def test_visibility_occlusion(self):
        class B:
            def __init__(self, x, h):
                self.wall_tris = np.array([[[x, -5, 0], [x, 5, 0], [x, 5, h]], [[x, -5, 0], [x, 5, h], [x, -5, h]]], float)
        lane = np.array([[0.0, 0.0, 0.0], [0.1, 0.0, 0.0]])
        v = LS.visibility({"near": B(10, 20), "far_low": B(30, 10), "far_high": B(30, 80)}, lane, step_m=1.0)
        self.assertGreater(v["near"], 0)
        self.assertEqual(v["far_low"], 0.0)                                 # hidden behind the near wall
        self.assertGreater(v["far_high"], 0)                                # sticks out above it

    def test_capture_dates(self):
        self.assertEqual(LS.capture_dates([CAPTURE_T]), ("2023-02-09", "2023-02-09"))
        self.assertEqual(LS.capture_dates([1000.0]), (None, None))          # GPS week time has no date


if __name__ == "__main__":
    unittest.main()
