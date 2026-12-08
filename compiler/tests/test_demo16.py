"""DEMO-16 tests: panorama pose registration and photo wall facts (compiler/adapters/beamng/photo_poses.py).
Synthetic fixtures only (no photos, no city data). Each validation is also shown to reject a deliberately bad input.

Run: nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_demo16.py
"""
import math
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters")]

from beamng import facade as FA  # noqa: E402
from beamng import photo_poses as PP  # noqa: E402


def street_cloud(rng):
    """Two facades along a 120 m street (x), ground, and a cross wall: a plane-rich synthetic 'lidar' cloud."""
    n = 60000
    pts = []
    x = rng.uniform(-10, 110, n)
    pts.append(np.stack([x, np.full(n, 8.0), rng.uniform(0, 20, n)], 1))            # north facade
    pts.append(np.stack([x, np.full(n, -8.0), rng.uniform(0, 15, n)], 1))           # south facade
    pts.append(np.stack([x, rng.uniform(-8, 8, n), 0.05 * x], 1))                    # sloped ground
    pts.append(np.stack([np.full(n, 50.0), rng.uniform(8, 30, n), rng.uniform(0, 12, n)], 1))   # cross wall
    pts.append(np.stack([rng.uniform(20, 30, n), rng.uniform(-8, -2, n), 3 + 0.0 * x], 1))      # canopy
    return np.concatenate(pts) + rng.normal(0, 0.02, (5 * n, 3))


class Geometry(unittest.TestCase):
    def test_equirect_round_trip_and_rig(self):
        rng = np.random.default_rng(1)
        d = rng.normal(size=(200, 3))
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        x, y = PP.ray_to_equi(d)
        back = PP.equi_to_ray(x, y)
        self.assertLess(np.abs(back - d).max(), 1e-9)
        # view turned 90 deg right looks along pano +x; pitched up looks at pano -y
        self.assertTrue(np.allclose(PP.rot_yaw_pitch(90, 0) @ [0, 0, 1], [1, 0, 0], atol=1e-12))
        self.assertLess((PP.rot_yaw_pitch(0, 30) @ [0, 0, 1])[1], 0)

    def test_angle_px_unit(self):
        a = PP.equi_to_ray(1000.0, 400.0)
        b = PP.equi_to_ray(1006.0, 400.0)       # 6 px along the horizon-ish row
        self.assertAlmostEqual(float(PP.angle_px(a, b)), 6 * math.cos(math.radians((512 - 400.5) / 1024 * 180)), 1)

    def test_gnss_pose_baseline(self):
        R, C = PP.gnss_pose((10, 20), 1.0, 90.0, eye=2.0)     # heading east
        x, y = PP.project(R, C, np.array([20.0, 20.0, 3.0]))
        self.assertAlmostEqual(float(x), 1023.5, 6)           # straight ahead = centre column
        self.assertAlmostEqual(float(y), 511.5, 6)


class Registration(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(16)
        self.rng = rng
        self.L = street_cloud(rng)
        # true Sim3 frame <- sfm
        self.T = PP.Sim3(0.37, PP.rotvec([0.3, -0.2, 1.1]), np.array([5.0, -3.0, 40.0]))
        Ti = PP.Sim3(1 / self.T.s, self.T.R.T, -self.T.R.T @ self.T.t / self.T.s)
        # cameras along the street, 2 m above ground, levelled, heading +x
        Cf = np.stack([np.arange(0, 100, 4.0), np.zeros(25), 0.05 * np.arange(0, 100, 4.0) + 2.0], 1)
        Rf = np.stack([PP.gnss_pose((0, 0), 0, 90.0)[0]] * 25)
        self.Cf, self.Rf = Cf, Rf
        self.Cs = Ti(Cf)
        self.Rs = np.stack([R @ self.T.R for R in Rf])                 # pano <- sfm = pano <- frame . frame <- sfm
        # SfM points: lidar samples (with noise) + 10% clutter, in SfM coordinates
        P = self.L[rng.choice(len(self.L), 6000, replace=False)] + rng.normal(0, 0.03, (6000, 3))
        P = np.concatenate([P, rng.uniform([-10, -8, 0], [110, 8, 10], (600, 3))])
        self.Xs = Ti(P)
        self.gz = 0.05 * Cf[:, 0]

    def test_init_icp_recovers_sim3_and_rejects_gnss_outliers(self):
        G = self.Cf[:, :2] + self.rng.normal(0, 2.0, (25, 2))
        G[3] += [40, 0]
        G[17] += [0, -30]                                               # two wild GNSS fixes
        T0, res, inl = PP.gravity_gnss_init(self.Rs, self.Cs, G, self.gz)
        self.assertFalse(inl[3] or inl[17])
        pmap = PP.PlaneMap(self.L, voxel=0.5)
        T, log = PP.icp_sim3(self.Xs, pmap, T0)
        err_c = np.linalg.norm(T(self.Cs) - self.Cf, axis=1)
        self.assertLess(err_c.max(), 0.10, log)                       # metre-level GNSS -> cm-level after ICP
        self.assertLess(abs(T.s / self.T.s - 1), 0.002)
        # the initial guess alone is not good enough (the reason the ICP exists)
        self.assertGreater(np.linalg.norm(T0(self.Cs) - self.Cf, axis=1).max(), 0.5)

    def test_icp_from_bad_init_does_not_claim_success(self):
        pmap = PP.PlaneMap(self.L, voxel=0.5)
        bad = PP.Sim3(self.T.s * 1.4, PP.rotvec([0, 0, 0.6]) @ self.T.R, self.T.t + [30, 10, 0])
        T, log = PP.icp_sim3(self.Xs, pmap, bad)
        err = np.linalg.norm(T(self.Cs) - self.Cf, axis=1)
        self.assertGreater(err.max(), 1.0)                              # stays wrong ...
        # ... and the check-point gate (independent of the fit) rejects it
        Xc = np.array([[50.0, 8.0, 12.0], [10.0, -8.0, 15.0], [80.0, 8.0, 20.0], [50.0, 30.0, 12.0]] * 3)
        e = []
        for i, X in enumerate(Xc):
            Rf, Cf = T.pano(self.Rs[i], self.Cs[i])
            e.append(PP.angle_px((X - self.Cf[i]) @ self.Rf[i].T, (X - Cf) @ Rf.T))
        ok, st = PP.pose_gate(e, [0, 1, 2, 3] * 3)
        self.assertFalse(ok, st)

    def test_degenerate_street_needs_the_gnss_prior(self):
        """Only street-parallel facades + ground: lidar cannot fix the along-street position. Without the prior the
        fit keeps (or drifts from) a wrong init; with it the GNSS mean holds that direction."""
        rng = np.random.default_rng(5)
        L = street_cloud(rng)
        L = L[(np.abs(L[:, 0] - 50) > 0.5) & (L[:, 2] != 3.0)]
        keep = ~((np.abs(L[:, 0] - 50.0) < 0.2) | (L[:, 1] > 8.5))          # drop the cross wall
        L = L[keep & ~((L[:, 0] > 20) & (L[:, 0] < 30) & (np.abs(L[:, 2] - 3) < 0.1))]
        L = L[np.abs(L[:, 1]) <= 8.2]
        L[:, 2] = np.where(np.abs(L[:, 1]) < 7.9, 0.0, L[:, 2])              # flat ground
        pmap = PP.PlaneMap(L, voxel=0.5)
        Ti = PP.Sim3(1 / self.T.s, self.T.R.T, -self.T.R.T @ self.T.t / self.T.s)
        P = L[rng.choice(len(L), 5000, replace=False)]
        Xs = Ti(P)
        Cf = self.Cf.copy()
        Cf[:, 2] = 2.0
        Cs = Ti(Cf)
        bad = PP.Sim3(self.T.s, self.T.R, self.T.t + [6.0, 0, 0])            # 6 m along the street
        T1, _ = PP.icp_sim3(Xs, pmap, bad)
        self.assertGreater(np.abs(T1(Cs)[:, 0] - Cf[:, 0]).mean(), 3.0)
        G = Cf[:, :2] + rng.normal(0, 2.0, (25, 2))
        T2, _ = PP.icp_sim3(Xs, pmap, bad, prior=(Cs, G, 3.0))
        self.assertLess(np.abs(T2(Cs)[:, 0] - Cf[:, 0]).mean(), 1.2)
        self.assertLess(np.abs(T2(Cs)[:, 1:] - Cf[:, 1:]).max(), 0.15)     # cross-street and height from lidar

    def test_segment_planes_exact_walls(self):
        seg = {"o": [0.0, 8.0], "r": [1.0, 0.0], "n": [0.0, -1.0], "u0": 0.0, "u1": 100.0, "v0": 0.0, "v1": 20.0}
        sp = PP.SegmentPlanes([seg], margin=0.5)
        r, n, q, ok = sp.query(np.array([[10.0, 7.7, 5.0], [10.0, 7.7, 25.0], [150.0, 7.7, 5.0]]))
        self.assertTrue(ok[0] and not ok[1] and not ok[2])          # outside the wall rectangle: no answer
        self.assertAlmostEqual(float(r[0]), 0.3, 9)
        self.assertTrue(np.allclose(q[0], [10.0, 8.0, 5.0]))
        # ICP against exact walls + ground recovers a cross-street and height offset
        rng = np.random.default_rng(9)
        walls = [seg, {"o": [0.0, -8.0], "r": [-1.0, 0.0], "n": [0.0, 1.0], "u0": -100.0, "u1": 0.0, "v0": 0.0,
                       "v1": 15.0}]
        ground = np.c_[rng.uniform(0, 100, 20000), rng.uniform(-8, 8, 20000), rng.normal(0, 0.02, 20000)]
        pm = PP.CombinedPlanes(PP.PlaneMap(ground, voxel=0.5), PP.SegmentPlanes(walls))
        P = np.concatenate([np.c_[rng.uniform(0, 100, 3000), np.full(3000, 8.0), rng.uniform(0, 20, 3000)],
                            np.c_[rng.uniform(0, 100, 3000), np.full(3000, -8.0), rng.uniform(0, 15, 3000)],
                            ground[:3000]])
        T, _ = PP.icp_sim3(P - [0, 0.8, 0.5], pm, PP.Sim3())
        self.assertLess(np.abs(T(np.array([[50.0, -0.8, -0.5]])) - [50.0, 0.0, 0.0])[0, 1:].max(), 0.05)

    def test_refine_pano_recovers_perturbed_pose(self):
        Rk = [PP.rot_yaw_pitch(y, 10) for y in range(0, 360, 45)]
        R0, C0 = self.Rf[5], self.Cf[5]
        Xw = self.L[self.rng.choice(len(self.L), 4000, replace=False)]
        ks, uv, Xo = [], [], []
        for X in Xw:
            dp = R0 @ (X - C0)
            for k, R in enumerate(Rk):
                v = R.T @ dp
                if v[2] > 0.3:
                    u_ = 320 * v[0] / v[2] + 320
                    w_ = 320 * v[1] / v[2] + 320
                    if 0 <= u_ < 640 and 0 <= w_ < 640:
                        ks.append(k)
                        uv.append([u_, w_])
                        Xo.append(X)
                        break
        uv = np.array(uv) + self.rng.normal(0, 0.7, (len(uv), 2))
        uv[::15] += 40                                                   # 7% gross outliers
        Rp, Cp = PP.rotvec([0.02, -0.01, 0.03]) @ R0, C0 + [0.6, -0.4, 0.3]
        R1, C1, e0, e1 = PP.refine_pano(Rp, Cp, ks, uv, np.array(Xo), Rk, 320, 320, 320)
        self.assertLess(np.linalg.norm(C1 - C0), 0.05)
        self.assertLess(np.degrees(np.arccos(np.clip((np.trace(R1 @ R0.T) - 1) / 2, -1, 1))), 0.1)
        self.assertLess(e1, e0)

    def test_pose_gate_bar(self):
        self.assertTrue(PP.pose_gate([2, 3, 4, 5, 5, 6, 7, 8], ["a", "b", "c", "a", "b", "c", "a", "b"])[0])
        self.assertFalse(PP.pose_gate([2, 3, 4, 5, 5, 6, 7, 30], list("abcabcab"))[0])     # p90 too high
        self.assertFalse(PP.pose_gate([1] * 8, ["a", "b"] * 4)[0])                       # too few buildings
        self.assertFalse(PP.pose_gate([1] * 7, list("abcabca"))[0])                      # too few points
        self.assertFalse(PP.pose_gate([], [])[0])


class WallFacts(unittest.TestCase):
    def wall(self, rgb=(150, 62, 42)):
        """Synthetic rectified wall at 0.1 m/px, 12 m high, 10 m wide: brick colour with dark windows, a tree, sky
        at the top-right (wall outline overlapping sky) and a car band at the bottom."""
        rng = np.random.default_rng(3)
        img = np.clip(np.array(rgb, float) + rng.normal(0, 6, (120, 100, 3)), 0, 255)
        for r in range(15, 90, 25):
            for c in range(10, 90, 20):
                img[r:r + 12, c:c + 8] = (25, 28, 32)                      # windows
        img[40:100, 0:35] = (60, 120, 45)                                  # tree (green)
        img[0:20, 70:100] = (140, 180, 235)                                # sky
        img[95:120] = (200, 200, 210)                                      # vehicles / ground-floor band
        return img.astype(np.uint8)

    def test_dominant_colour_rejects_occluders(self):
        img = self.wall()
        m = PP.wall_pixel_mask(img, 0.1)
        rgb, share, n = PP.dominant_colour(img, m)
        self.assertLess(np.abs(rgb - [150, 62, 42]).max(), 12)
        self.assertGreater(share, 0.6)
        self.assertEqual(PP.colour_family(rgb), "red_brick")
        # a plain average over the wall outline is pulled away by the tree/sky/windows/vehicle band
        self.assertGreater(np.abs(img.reshape(-1, 3).mean(0) - [150, 62, 42]).max(), 20)
        self.assertNotEqual(PP.colour_family(img.reshape(-1, 3).mean(0)), "red_brick")

    def test_colour_families(self):
        self.assertEqual(PP.colour_family((226, 222, 212)), "white")
        self.assertEqual(PP.colour_family((120, 120, 118)), "grey")
        self.assertEqual(PP.colour_family((66, 46, 40)), "dark_brick")
        self.assertEqual(PP.colour_family((216, 198, 160)), "cream")

    def test_empty_or_tiny_wall_gives_no_answer(self):
        img = np.zeros((20, 20, 3), np.uint8)
        m = PP.wall_pixel_mask(img, 0.1)
        self.assertFalse(m.any())
        self.assertIsNone(PP.dominant_colour(img, m)[0])

    def test_observation_doc_loads_and_fails_closed(self):
        frame = "sha256:" + "ab" * 32
        facts = {"f-1": {"wall": {"value": {"rgb": [150.0, 62.0, 42.0], "material": "brick"},
                                  "image_ids": ["111", "222"], "creators": ["someone"], "wall": "f-1_3"}}}
        doc = PP.observation_doc(frame, facts, "2026-12-08T00:00:00+00:00", "DEMO-16", "test")
        obs, rep = FA.load_observations(doc, frame)
        f = obs["f-1"]["wall"]
        self.assertEqual(f["licence_class"], "OPEN")
        self.assertIn("mapillary:111", f["ids"])
        self.assertIn("CC BY-SA", f["licence"])
        self.assertTrue(f["source"].startswith("mapillary"))
        self.assertEqual(rep["facts_kept"], {"OPEN": 1})
        with self.assertRaises(ValueError):
            FA.load_observations(doc, "sha256:" + "cd" * 32)          # other release frame
        self.assertEqual(FA.nearest_wall(f["value"]["rgb"], "brick"), "brick_red")


if __name__ == "__main__":
    unittest.main()
