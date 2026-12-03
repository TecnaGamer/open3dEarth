"""PC-1 tests: observed deck heights from point clouds (compiler/real/pointcloud.py).

Synthetic fixtures with a known deck (4 % ramps, parabolic vertical curve, 2.5 % crossfall) plus contamination: cars on
the deck, lamp posts, water returns mislabelled as deck below it, and point noise. Fail-first: the same fixtures make the
naive estimators (bin mean, the scene's flat plateau rule) fail the accuracy criteria, so the criteria discriminate.
Run: <venv python> -I -B -m unittest compiler.tests.test_pointcloud
"""
import json
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import LineString

from compiler.real import pointcloud as pc

R = 400.0          # axis radius (curved deck)
LEN = 200.0
WIDTH = 12.0


def axis_xy(s, t=0.0):
    """Circular arc of radius R; s station, t left offset."""
    th = np.asarray(s, np.float64) / R
    x = 1000.0 + R * np.sin(th)
    y = 2000.0 + R * (1 - np.cos(th))
    nx, ny = -np.sin(th), np.cos(th)          # left normal
    return x + t * nx, y + t * ny


def true_a(s):
    s = np.asarray(s, np.float64)
    z = np.where(s < 60, 2.0 + 0.04 * s, 0.0)
    v = 4.4 + 0.04 * (s - 60) - (0.08 / 160.0) * (s - 60) ** 2
    z = np.where((s >= 60) & (s <= 140), v, z)
    z = np.where(s > 140, 4.4 - 0.04 * (s - 140), z)
    return z


def true_z(s, t):
    return true_a(s) + 0.025 * np.asarray(t)


def deck_polygon():
    s = np.linspace(0, LEN, 201)
    xl, yl = axis_xy(s, WIDTH / 2)
    xr, yr = axis_xy(s, -WIDTH / 2)
    return shapely.Polygon(np.vstack([np.column_stack([xl, yl]), np.column_stack([xr, yr])[::-1]]))


def make_cloud(seed=1, density=8.0, cars=12, car_share=None, posts=10, water_share=0.03, gap=None, keep_below=None,
               end_offset=0.0):
    rng = np.random.default_rng(seed)
    n = int(LEN * WIDTH * density)
    s = rng.uniform(0, LEN, n)
    t = rng.uniform(-WIDTH / 2, WIDTH / 2, n)
    z = true_z(s, t) + rng.normal(0, 0.03, n)
    cls = np.full(n, 26)
    # cars: 4.5 x 1.8 m boxes, roof 1.5 m above deck
    boxes = []
    if car_share is not None:
        cars = int(car_share * LEN * 10 / (4.5 * 1.8) / 1.0)
    for _ in range(cars):
        boxes.append((rng.uniform(5, LEN - 5), rng.uniform(-5, 5)))
    for cs, ct in boxes:
        m = (np.abs(s - cs) < 2.25) & (np.abs(t - ct) < 0.9)
        z[m] = true_z(s[m], t[m]) + 1.5 + rng.normal(0, 0.05, m.sum())
    # water returns mislabelled as deck, far below
    w = rng.random(n) < water_share
    z[w] = -0.1 + rng.normal(0, 0.02, w.sum())
    # lamp posts: vertical point columns
    ps, pt_, pz = [], [], []
    for k in range(posts):
        sp = 10 + k * (LEN - 20) / max(posts - 1, 1)
        for h in np.linspace(0, 8, 30):
            ps.append(sp)
            pt_.append(WIDTH / 2 - 0.4)
            pz.append(true_z(sp, WIDTH / 2 - 0.4) + h)
    s = np.concatenate([s, ps])
    t = np.concatenate([t, pt_])
    z = np.concatenate([z, pz])
    cls = np.concatenate([cls, np.full(len(ps), 26)])
    if gap is not None:
        m = ~((s >= gap[0]) & (s <= gap[1]))
        s, t, z, cls = s[m], t[m], z[m], cls[m]
    if keep_below is not None:
        m = s < keep_below
        s, t, z, cls = s[m], t[m], z[m], cls[m]
    # ground (class 2) beyond both ends, continuing the 4 % grades; optional offset at the far end
    gs = np.concatenate([rng.uniform(-20, 0, 1500), rng.uniform(LEN, LEN + 20, 1500)])
    gt = rng.uniform(-WIDTH / 2, WIDTH / 2, 3000)
    gz = np.where(gs < 0, 2.0 + 0.04 * gs, 2.0 - 0.04 * (gs - LEN)) + 0.025 * gt + rng.normal(0, 0.03, 3000)
    gz = np.where(gs > LEN, gz + end_offset, gz)
    # true water (class 9) under the middle
    ws = rng.uniform(80, 120, 800)
    wt = rng.uniform(-WIDTH / 2, WIDTH / 2, 800)
    wz = rng.normal(0.0, 0.02, 800)
    S = np.concatenate([s, gs, ws])
    T = np.concatenate([t, gt, wt])
    Z = np.concatenate([z, gz, wz])
    C = np.concatenate([cls, np.full(3000, 2), np.full(800, 9)])
    x, y = axis_xy(S, T)
    return pc.Points.from_mm(np.rint(x * 1000), np.rint(y * 1000), np.rint(Z * 1000), C)


def group():
    g = deck_polygon()
    part = pc.DeckPart("test.bgt.overbruggingsdeel", "deck-1", 1, g, {})
    return pc.group_parts([part])[0]


def nwb_line():
    s = np.linspace(-5, LEN + 5, 60)
    x, y = axis_xy(s)
    return [("wvk-1", LineString(np.column_stack([x, y])))]


def eval_grid(fit, s_lo=2.0, s_hi=LEN - 2.0, tmax=WIDTH / 2 - 0.8):
    s, t = np.meshgrid(np.arange(s_lo, s_hi, 1.0), np.linspace(-tmax, tmax, 9))
    s, t = s.ravel(), t.ravel()
    x, y = axis_xy(s, t)
    z, code = fit.z_at(x, y)
    return s, t, z, code, true_z(s, t)


P = pc.FitParams()


class TestFit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cloud = make_cloud()
        cls.fit = pc.fit_group(group(), cls.cloud, P, nwb_line())

    def test_accuracy_under_contamination(self):
        s, t, z, code, zt = eval_grid(self.fit)
        self.assertTrue((code == pc.OBSERVED).all())
        err = z - zt
        self.assertLess(float(np.sqrt(np.mean(err ** 2))), 0.03)
        self.assertLess(float(np.abs(err).max()), 0.10)
        st = self.fit.stats
        self.assertEqual(self.fit.status, "fitted")
        self.assertTrue(self.fit.axis_source.startswith("nwb:"))
        self.assertLess(st["rmse_inlier_mm"], 60)
        self.assertGreater(st["outliers_above_permille"], 5)        # cars and posts rejected
        self.assertGreater(st["outliers_below_permille"], 10)       # water returns rejected
        self.assertGreaterEqual(st["observed_length_m"], LEN - 10)

    def test_fixture_defeats_naive_estimators(self):
        """Fail-first: bin means and the flat plateau rule do NOT meet the criteria on the same data."""
        d = self.cloud.of_classes([26])
        x, y = d.xy_m()
        ax = LineString(np.column_stack(axis_xy(np.linspace(-60, LEN + 60, 400))))
        s, t = pc.station_offset(ax, x, y)
        s = s - 60.0
        z = d.z / 1000.0
        bins = np.floor(s / 5).astype(int)
        errs = []
        for b in np.unique(bins):
            m = bins == b
            sc = (b + 0.5) * 5
            if 2 < sc < LEN - 2:
                errs.append(np.mean(z[m]) - true_a(sc))
        self.assertGreater(float(np.max(np.abs(errs))), 0.10)
        plateau = 3.321 + 4.0 * 1                       # scene rule: g_ref + 4 m x level (Rotterdam g_ref)
        flat_err = np.abs(plateau - true_a(np.arange(2, LEN - 2)))
        self.assertGreater(float(flat_err.max()), 1.0)

    def test_point_order_and_rerun_determinism(self):
        c = self.cloud
        perm = np.random.default_rng(7).permutation(len(c))
        c2 = pc.Points.from_mm(c.x[perm], c.y[perm], c.z[perm], c.cls[perm])
        f2 = pc.fit_group(group(), c2, P, nwb_line())
        f3 = pc.fit_group(group(), c, P, nwb_line())
        b1 = pc._canon(self.fit.to_record())
        self.assertEqual(b1, pc._canon(f2.to_record()))
        self.assertEqual(b1, pc._canon(f3.to_record()))

    def test_round_trip(self):
        f = pc.DeckFit.from_record(json.loads(pc._canon(self.fit.to_record())))
        s, t, z, code, _ = eval_grid(self.fit)
        x, y = axis_xy(s, t)
        z2, c2 = f.z_at(x, y)
        np.testing.assert_array_equal(z, z2)
        np.testing.assert_array_equal(code, c2)

    def test_continuous_landings(self):
        ends = {r["end"]: r for r in self.fit.ramps}
        self.assertEqual(set(ends), {"start", "end"})
        for r in ends.values():
            self.assertEqual(r["class"], "continuous", r)
            self.assertLessEqual(abs(r["step_mm"]), 250)


class TestFailureCases(unittest.TestCase):
    def test_heavy_traffic(self):
        f = pc.fit_group(group(), make_cloud(seed=3, car_share=0.35), P, nwb_line())
        s, t, z, code, zt = eval_grid(f)
        self.assertLess(float(np.sqrt(np.mean((z - zt) ** 2))), 0.05)

    def test_short_gap_interpolated_long_gap_absent(self):
        f = pc.fit_group(group(), make_cloud(seed=4, gap=(90, 104)), P, nwb_line())
        x, y = axis_xy(np.array([97.0]), np.array([0.0]))
        z, code = f.z_at(x, y)
        self.assertEqual(int(code[0]), pc.INFERRED_INTERP)
        self.assertLess(abs(z[0] - true_z(97.0, 0.0)), 0.15)
        f = pc.fit_group(group(), make_cloud(seed=4, gap=(75, 135)), P, nwb_line())
        z, code = f.z_at(*axis_xy(np.array([105.0]), np.array([0.0])))
        self.assertEqual(int(code[0]), pc.NO_DATA)
        self.assertTrue(np.isnan(z[0]))
        s, t, z, code, zt = eval_grid(f)
        ok = code == pc.OBSERVED
        self.assertLess(float(np.abs(z[ok] - zt[ok]).max()), 0.10)

    def test_partial_coverage(self):
        f = pc.fit_group(group(), make_cloud(seed=5, keep_below=100.0), P, nwb_line())
        ends = {r["end"]: r for r in f.ramps}
        self.assertEqual(ends["end"]["class"], "no_data_at_end")
        z, code = f.z_at(*axis_xy(np.array([150.0]), np.array([0.0])))
        self.assertEqual(int(code[0]), pc.NO_DATA)
        z, code = f.z_at(*axis_xy(np.array([50.0]), np.array([0.0])))
        self.assertEqual(int(code[0]), pc.OBSERVED)

    def test_step_at_landing_gives_inferred_ramp(self):
        f = pc.fit_group(group(), make_cloud(seed=6, end_offset=0.6), P, nwb_line())
        ends = {r["end"]: r for r in f.ramps}
        r = ends["end"]
        self.assertEqual(r["class"], "ramp_inferred", r)
        self.assertAlmostEqual(r["step_mm"], 600, delta=80)
        self.assertAlmostEqual(r["ramp_len_mm"], abs(r["step_mm"]) / 0.05, delta=25)   # step_mm is rounded
        se = r["s_mm"] / 1000.0
        # at the deck end the surface meets the adjoining ground; inside the ramp the code is INFERRED_RAMP
        x, y = pc._xy_at(f.axis(), se - 0.01, 0.0)
        z, code = f.z_at(x, y)
        self.assertEqual(int(code[0]), pc.INFERRED_RAMP)
        self.assertAlmostEqual(z[0], r["ground_z_mm"] / 1000.0, delta=0.02)
        x, y = pc._xy_at(f.axis(), se - r["ramp_len_mm"] / 1000.0 - 1.0, 0.0)
        self.assertEqual(int(f.z_at(x, y)[1][0]), pc.OBSERVED)
        self.assertEqual(ends["start"]["class"], "continuous")

    def test_no_points_is_insufficient_evidence(self):
        empty = pc.Points.from_mm([], [], [], [])
        f = pc.fit_group(group(), empty, P, nwb_line())
        self.assertEqual(f.status, "insufficient_evidence")
        z, code = f.z_at(*axis_xy(np.array([50.0]), np.array([0.0])))
        self.assertTrue(np.isnan(z[0]))
        self.assertEqual(int(code[0]), pc.NO_DATA)
        # only ground points in the polygon (deck class absent): still insufficient, never fitted on ground
        c = make_cloud(seed=8)
        f = pc.fit_group(group(), c.of_classes([2, 9]), P, nwb_line())
        self.assertEqual(f.status, "insufficient_evidence")

    def test_solid_ramp_classed_ground_is_top_surface(self):
        """AHN classes solid approach ramps as ground: inside the deck polygon, intervals with no deck-class points use
        the ground-classed top surface (code OBSERVED_TOP); intervals with deck points never use ground points."""
        c = make_cloud(seed=12)
        x, y = c.xy_m()
        ax = LineString(np.column_stack(axis_xy(np.linspace(-60, LEN + 60, 400))))
        s, _ = pc.station_offset(ax, x, y)
        s = s - 60.0
        cls = np.where((c.cls == 26) & (s < 40.0), 2, c.cls)
        # ground visible under the deck edge in the observed part (2 m lower) must not pull the deck down
        f = pc.fit_group(group(), pc.Points.from_mm(c.x, c.y, c.z, cls), P, nwb_line())
        self.assertGreaterEqual(f.stats["top_surface_length_m"], 30)
        z, code = f.z_at(*axis_xy(np.array([20.0, 100.0]), np.array([0.0, 0.0])))
        self.assertEqual(int(code[0]), pc.OBSERVED_TOP)
        self.assertEqual(int(code[1]), pc.OBSERVED)
        self.assertLess(abs(z[0] - true_z(20.0, 0.0)), 0.06)
        under = make_cloud(seed=13)
        sx, sy = axis_xy(np.full(400, 100.0) + np.linspace(-10, 10, 400), np.full(400, WIDTH / 2 - 0.5))
        extra = pc.Points.from_mm(np.rint(sx * 1000), np.rint(sy * 1000), np.full(400, 2000), np.full(400, 2))
        f2 = pc.fit_group(group(), pc.Points.concat([under, extra]), P, nwb_line())
        z2, c2 = f2.z_at(*axis_xy(np.array([100.0]), np.array([WIDTH / 2 - 0.5])))
        self.assertEqual(int(c2[0]), pc.OBSERVED)
        self.assertLess(abs(z2[0] - true_z(100.0, WIDTH / 2 - 0.5)), 0.06)

    def test_incoherent_points_fail_quality_gate(self):
        """Deck-class points that do not form a surface (e.g. stairs, walls, structure) give no height observation."""
        c = make_cloud(seed=10)
        rng = np.random.default_rng(10)
        z = np.where(c.cls == 26, c.z + rng.integers(-3000, 3000, len(c)), c.z)
        f = pc.fit_group(group(), pc.Points.from_mm(c.x, c.y, z, c.cls), P, nwb_line())
        self.assertEqual(f.status, "poor_fit", f.stats)
        z, code = f.z_at(*axis_xy(np.array([50.0]), np.array([0.0])))
        self.assertTrue(np.isnan(z[0]))

    def test_axis_fallback_without_nwb(self):
        f = pc.fit_group(group(), make_cloud(seed=9), P, ())
        self.assertEqual(f.axis_source, "bgt:min_rotated_rectangle")
        s, t, z, code, zt = eval_grid(f, tmax=WIDTH / 2 - 1.5)
        ok = code == pc.OBSERVED
        self.assertGreater(ok.mean(), 0.95)
        self.assertLess(float(np.sqrt(np.mean((z[ok] - zt[ok]) ** 2))), 0.06)

    def test_stacking_order_check(self):
        g1 = pc.DeckPart("t", "low", 1, shapely.box(0, 0, 100, 10), {})
        g2 = pc.DeckPart("t", "high", 2, shapely.box(40, -20, 50, 30), {})
        groups = pc.group_parts([g1, g2])
        rng = np.random.default_rng(2)

        def pts_for(box, z0, n=6000):
            x = rng.uniform(box[0], box[2], n)
            y = rng.uniform(box[1], box[3], n)
            return x, y, z0 + rng.normal(0, 0.02, n)
        for zl, zh, expect in ((3.0, 9.0, True), (9.0, 3.0, False)):
            xl, yl, zlv = pts_for((0, 0, 100, 10), zl)
            xh, yh, zhv = pts_for((40, -20, 50, 30), zh)
            # what lidar sees: the upper deck occludes the lower one; for the swapped (wrong) heights the "lower" BGT
            # level is physically on top, so its points occlude the other deck instead
            keep_l = ~((xl > 40) & (xl < 50)) if zh > zl else np.ones(len(xl), bool)
            keep_h = ~((yh > 0) & (yh < 10)) if zl > zh else np.ones(len(xh), bool)
            pts = pc.Points.from_mm(np.rint(np.concatenate([xl[keep_l], xh[keep_h]]) * 1000),
                                    np.rint(np.concatenate([yl[keep_l], yh[keep_h]]) * 1000),
                                    np.rint(np.concatenate([zlv[keep_l], zhv[keep_h]]) * 1000),
                                    np.full(int(keep_l.sum() + keep_h.sum()), 26))
            fits = [pc.fit_group(g, pts, P, (), occluder=pc.occluders_for(g, groups)) for g in groups]
            chk = [c for c in pc.stacking_checks(fits, groups, pts, P) if "upper" in c]
            self.assertEqual(len(chk), 1)
            self.assertEqual(chk[0]["order_consistent"], expect, chk)


class TestTiles(unittest.TestCase):
    def test_upper_deck_points_never_fit_lower_deck(self):
        """Fail-first: an upper deck covering the END of a lower deck. Without the occluder the lower deck either absorbs
        the upper height (small separation) or loses all evidence to the quality gate (upper points outnumber it);
        with the occluder the covered part is simply not observed and the rest is exact."""
        g1 = pc.DeckPart("t", "low", 1, shapely.box(0, 0, 100, 10), {})
        g2 = pc.DeckPart("t", "high", 2, shapely.box(60, -20, 110, 30), {})
        groups = pc.group_parts([g1, g2])
        low = next(g for g in groups if g.level == 1)
        for zu in (4.0, 9.0):
            rng = np.random.default_rng(3)
            xl, yl = rng.uniform(0, 100, 8000), rng.uniform(0, 10, 8000)
            keep = xl < 60
            xh, yh = rng.uniform(60, 110, 8000), rng.uniform(-20, 30, 8000)
            n = int(keep.sum()) + 8000
            zz = np.concatenate([np.full(keep.sum(), 3.0), np.full(8000, zu)]) + rng.normal(0, 0.03, n)
            pts = pc.Points.from_mm(np.rint(np.concatenate([xl[keep], xh]) * 1000),
                                    np.rint(np.concatenate([yl[keep], yh]) * 1000), np.rint(zz * 1000), np.full(n, 26))
            good = pc.fit_group(low, pts, P, (), occluder=pc.occluders_for(low, groups))
            z, code = good.z_at(np.array([85.0, 10.0]), np.array([5.0, 5.0]))
            self.assertEqual(good.status, "fitted")
            self.assertEqual(int(code[0]), pc.NO_DATA)
            self.assertTrue(np.isnan(z[0]))
            self.assertLess(abs(z[1] - 3.0), 0.05)
            bad = pc.fit_group(low, pts, P, ())
            zb, cb = bad.z_at(np.array([85.0]), np.array([5.0]))
            if zu == 4.0:
                self.assertEqual(int(cb[0]), pc.OBSERVED)
                self.assertGreater(abs(zb[0] - 3.0), 0.8)
            else:
                self.assertEqual(bad.status, "poor_fit")

    def test_geotiles_core(self):
        self.assertEqual(pc.geotiles_core_mm((91980.0, 434980.0), (93019.999, 436269.999)),
                         (92000000, 435000000, 93000000, 436250000))

    @unittest.skipUnless(pc.DEFAULT_PDAL.exists() or os.environ.get(pc.PDAL_ENV), "PDAL not installed")
    def test_pdal_extract_deterministic_and_core_trim(self):
        import laspy
        base = os.environ.get("O3E_TEST_TMP")
        with tempfile.TemporaryDirectory(dir=base) as tmp:
            tmp = Path(tmp)
            rng = np.random.default_rng(11)
            n = 5000
            x = rng.uniform(980, 2020, n)
            y = rng.uniform(980, 2020, n)
            z = rng.uniform(0, 20, n)
            c = rng.choice([1, 2, 6, 9, 26], n)
            hdr = laspy.LasHeader(point_format=0, version="1.2")
            hdr.scales = np.array([0.001, 0.001, 0.001])
            hdr.offsets = np.array([0.0, 0.0, 0.0])
            las = laspy.LasData(hdr)
            las.x, las.y, las.z = x, y, z
            las.classification = c
            src = tmp / "tile.las"
            las.write(str(src))
            outs = []
            for k in range(2):
                out = tmp / f"o{k}.las"
                pl = pc.extract_pipeline(src, out, (900, 900, 2100, 2100), (2, 9, 26))
                pc.run_pdal(pl, tmp / "work")
                outs.append(out.read_bytes())
            self.assertEqual(outs[0], outs[1])
            core = pc.geotiles_core_mm((980.0, 980.0), (2019.999, 2019.999))
            p = pc.read_las_mm(tmp / "o0.las", core)
            self.assertEqual(set(np.unique(p.cls).tolist()) - {2, 9, 26}, set())
            xm = np.rint(x * 1000).astype(np.int64)
            ym = np.rint(y * 1000).astype(np.int64)
            exp = np.isin(c, [2, 9, 26]) & (xm >= 1000000) & (xm < 2000000) & (ym >= 1000000) & (ym < 2000000)
            self.assertEqual(len(p), int(exp.sum()))
            # a pipeline that produces nothing must fail loudly (PDAL may exit 0 on an empty output)
            with self.assertRaises(pc.PointCloudError):
                pc.run_pdal(pc.extract_pipeline(tmp / "missing.las", tmp / "o9.las", (0, 0, 1, 1), (26,)), tmp / "work")


if __name__ == "__main__":
    unittest.main()
