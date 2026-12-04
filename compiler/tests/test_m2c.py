"""M2-c tests: continuity by construction at landing-run ends (bounded-rate taper) and observed buildings never
silently dropped. Synthetic tests always run; the delivered-release tests run the compiler/validate checks on a
release given by O3E_M2C_RELEASE_{ROTTERDAM,BERGEN} (skipped when absent). Design: compiler/real/DESIGN_M2c.md.
Run: <venv python> -I -B -m unittest compiler.tests.test_m2c
"""
import os
import unittest

import numpy as np
import shapely

TOL_MM = 50


def _diverging_side(step=0.5, n=41):
    """Stations along one straight outline (ring 0). The road stays at 1.0 m up to s = 5 m and then falls at 0.4 m per
    metre (a road diving beside a ramp). The free (observed) deck is flat at 1.5 m. The PC-1 rule |road - z_free|
    <= 1 m makes stations s <= 6.0 m landings: a contiguous contact split by a threshold."""
    s = np.arange(n) * step
    pts = np.column_stack([s, np.zeros(n)])
    road = np.where(s <= 5.0, 1.0, 1.0 - 0.4 * (s - 5.0))
    zf = np.full(n, 1.5)
    gi = np.flatnonzero(np.abs(road - zf) <= 1.0)
    return s, pts, road, zf, gi


def _deck_road_steps(s, pts, road, zf, runs, L_corr, dense=0.05):
    """Deck = z_free + run_correction, both meshes linear between the shared stations (as delivered)."""
    from compiler.real.scene import run_correction
    deck_st = zf + run_correction(runs, L_corr, pts[:, 0], pts[:, 1])
    q = np.arange(0.0, s[-1] + 1e-9, dense)
    return q, np.interp(q, s, deck_st) - np.interp(q, s, road)


class TestLandingTaper(unittest.TestCase):
    def test_hard_switch_fails_first(self):
        """Fail-first: the M2-b run end (hard landing/elevated switch) leaves > 50 mm within 0.6 m of the last landing
        station on a diverging contact (the delivered Rotterdam defect, 107 mm)."""
        from compiler.real.scene import landing_runs
        s, pts, road, zf, gi = _diverging_side()
        runs = landing_runs(gi, np.zeros(len(s), np.int64), pts[gi], road[gi] - zf[gi])
        q, st = _deck_road_steps(s, pts, road, zf, runs, 20.0)
        near = np.abs(q - s[gi[-1]]) <= 0.6
        self.assertGreater(np.abs(st[near]).max() * 1000, TOL_MM)

    def test_taper_bounds_step_growth(self):
        from compiler.real.scene import build_runs, landing_run_indices, landing_runs, run_correction, taper_groups
        s, pts, road, zf, gi = _diverging_side()
        ring = np.zeros(len(s), np.int64)
        dz = road[gi] - zf[gi]
        runs0 = landing_runs(gi, ring, pts[gi], dz)
        z0 = zf + run_correction(runs0, 20.0, pts[:, 0], pts[:, 1])
        groups = [[int(gi[k]) for k in r] for r in landing_run_indices(gi, ring)]
        r = 0.06
        groups, dz_ext, n_ext = taper_groups(groups, ring, s, np.array([1e9]), road, zf, z0, np.ones(len(s), bool), r, 5.0)
        self.assertGreater(n_ext, 0)
        dz_of = {int(i): float(d) for i, d in zip(gi.tolist(), dz.tolist())}
        dz_of.update(dz_ext)
        runs = build_runs(groups, {int(i): pts[i] for g in groups for i in g}, dz_of)
        q, st = _deck_road_steps(s, pts, road, zf, runs, 20.0)
        last = s[gi[-1]]
        on_run = q <= last + 1e-9
        self.assertLess(np.abs(st[on_run]).max() * 1000, 1e-6)                # 0 on the landing run (shared nodes)
        u = q - last
        ext = (u > 0) & (u <= 5.0)
        self.assertTrue(np.all(np.abs(st[ext]) <= r * u[ext] + 1e-9))          # bounded growth on the taper
        near = np.abs(q - last) <= 0.6
        self.assertLessEqual(np.abs(st[near]).max() * 1000, 0.6 * r * 1000 + 1e-6)
        # the landing stations themselves are unchanged (population and heights)
        self.assertLess(np.abs(run_correction(runs, 20.0, pts[gi, 0], pts[gi, 1]) - dz).max(), 1e-9)

    def test_taper_stops_at_other_run_and_without_contact(self):
        from compiler.real.scene import taper_groups
        n = 20
        s = np.arange(n) * 0.5
        ring = np.zeros(n, np.int64)
        road = np.zeros(n)
        zf = np.full(n, 2.0)
        z0 = zf.copy()
        contact = np.ones(n, bool)
        contact[15] = False
        groups, dz_ext, n_ext = taper_groups([[0, 1, 2], [8, 9]], ring, s, np.array([10.0]), road, zf, z0, contact,
                                             0.06, 5.0)
        stations = [i for g in groups for i in g]
        self.assertEqual(len(stations), len(set(stations)))                   # no station claimed twice
        self.assertNotIn(15, stations)                                         # no transport contact: stop
        for i, d in dz_ext.items():
            self.assertLessEqual(abs(road[i] + 0 - (zf[i] + d)), 2.0)


class TestValidatorOnSyntheticRelease(unittest.TestCase):
    """compiler/validate (the authority) on synthetic delivered features: a level-0 road and a level-1 deck meeting
    along y = 0 (5 mm joint). The hard switch fails the deck/road joint near the last landing station; the taper
    passes it. Both meshes have nodes at the same stations (shared node set)."""

    @staticmethod
    def _strip(fid, level, xs, y0, y1, z):
        v, t = [], []
        for k, x in enumerate(xs):
            v += [(x, y0, z[k]), (x, y1, z[k])]
            if k:
                a, b, c, d = 2 * k - 2, 2 * k - 1, 2 * k, 2 * k + 1
                t += [(a, c, d), (a, d, b)]
        return {"feature_id": fid, "class": "road", "attrs": {"bgt_level": level}, "V": np.array(v),
                "T": np.array(t, np.int64)}

    def _max_step_near(self, deck_runs):
        from compiler.real.scene import run_correction
        from compiler.validate import landing
        from compiler.validate.artifacts import scene_from_features
        from compiler.validate.policy import DEFAULT_POLICY
        s, pts, road, zf, gi = _diverging_side()
        deck = zf + run_correction(deck_runs, 20.0, pts[:, 0], pts[:, 1])
        sc = scene_from_features([self._strip("road", 0, s, -6.0, 0.0, road),
                                  self._strip("deck", 1, s, 0.005, 6.0, deck)])
        self.assertEqual(int(sc.level[1]), 1)
        P, dz = landing.deck_road_samples(sc, DEFAULT_POLICY)[:2]
        near = np.abs(P[:, 0] - s[gi[-1]]) <= DEFAULT_POLICY.landing_station_r_m
        return float(np.abs(dz[near]).max() * 1000)

    def test_validator_sees_hard_switch_and_passes_taper(self):
        from compiler.real.scene import build_runs, landing_run_indices, landing_runs, run_correction, taper_groups
        s, pts, road, zf, gi = _diverging_side()
        ring = np.zeros(len(s), np.int64)
        dz = road[gi] - zf[gi]
        runs0 = landing_runs(gi, ring, pts[gi], dz)
        self.assertGreater(self._max_step_near(runs0), TOL_MM)
        z0 = zf + run_correction(runs0, 20.0, pts[:, 0], pts[:, 1])
        groups = [[int(gi[k]) for k in r] for r in landing_run_indices(gi, ring)]
        groups, dz_ext, _ = taper_groups(groups, ring, s, np.array([1e9]), road, zf, z0, np.ones(len(s), bool), 0.06, 5.0)
        dz_of = {int(i): float(d) for i, d in zip(gi.tolist(), dz.tolist())}
        dz_of.update(dz_ext)
        runs = build_runs(groups, {int(i): pts[i] for g in groups for i in g}, dz_of)
        self.assertLessEqual(self._max_step_near(runs), TOL_MM)


@unittest.skipUnless(os.environ.get("O3E_M2C_RELEASE_ROTTERDAM"), "set O3E_M2C_RELEASE_ROTTERDAM to a release dir")
class TestRotterdamRelease(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from compiler.validate.artifacts import artifact_digests, load_scene, resolve_release
        rel = resolve_release(os.environ["O3E_M2C_RELEASE_ROTTERDAM"])
        cls.scene = load_scene(rel, artifact_digests(rel))

    def test_every_landing_end_within_step(self):
        # EDGE-1 landing@2: every declared end has matched contact geometry and its whole contact interval (no
        # nearest-station exclusion) is within the interim tolerance
        from compiler.validate import landing
        from compiler.validate.policy import DEFAULT_POLICY
        sub = landing.run(self.scene, DEFAULT_POLICY)[0]
        m = sub["measured"]
        ends = [f for f in sub["findings"] if str(f.get("kind", "")).startswith("declared_")]
        self.assertGreater(len(ends), 0)
        self.assertEqual(m["unresolved_ends"], 0)
        for e in ends:
            self.assertLessEqual(e["collision"]["max_mm"], TOL_MM, e)

    def test_no_observed_building_missing(self):
        from compiler.validate import fidelity
        from compiler.validate.policy import DEFAULT_POLICY
        subs = {s["id"]: s for s in fidelity.run(self.scene, DEFAULT_POLICY)}
        b = [s for k, s in subs.items() if "building" in k][0]
        missing = [f for f in b["findings"] if f.get("source_key") and "area_m2" in f and "problem" not in f
                   and "outside_m2" not in f and "covered_by_other_delivered_share" in f]
        # a pand at relatieveHoogteligging != 0 is declared out of the modelled scope by the release (counted in
        # scene.report.dropped.underground_or_unsupported_level['bgt_pand(level!=0)']); every level-0 pand is delivered
        declared = self.scene.meta["scene_report"]["dropped"]["underground_or_unsupported_level"].get("bgt_pand(level!=0)", 0)
        self.assertEqual([f for f in missing if (f.get("level") or 0) == 0], [])
        self.assertLessEqual(len(missing), declared)
        self.assertNotIn("building_no_admissible_top", self.scene.meta["scene_report"]["dropped"])


@unittest.skipUnless(os.environ.get("O3E_M2C_RELEASE_BERGEN"), "set O3E_M2C_RELEASE_BERGEN to a release dir")
class TestBergenRelease(unittest.TestCase):
    def _sub(self):
        from compiler.validate import landing
        from compiler.validate.artifacts import artifact_digests, load_scene, resolve_release
        from compiler.validate.policy import DEFAULT_POLICY
        rel = resolve_release(os.environ["O3E_M2C_RELEASE_BERGEN"])
        return landing.run(load_scene(rel, artifact_digests(rel)), DEFAULT_POLICY)[0]

    def test_full_landing_caps_within_step(self):
        full = [f for f in self._sub()["findings"] if f.get("kind") == "declared_landing"]
        self.assertGreaterEqual(len(full), 3)
        for f in full:
            self.assertLessEqual(f["collision"]["max_mm"], TOL_MM, f)

    @unittest.expectedFailure
    def test_partial_landing_caps_within_step(self):
        """EDGE-1 / M2-R2-03: partial caps are judged cap-wide like full caps. KNOWN DEFECT on M2-c/EDGE-1 releases
        (cap steps 0.13-1.5 m below passage clearance; one partial end with no matched contact): construction fix is
        open (M2-R2-01/02, REF-1). Kept as an expected failure so the defect stays visible."""
        part = [f for f in self._sub()["findings"] if f.get("kind") == "declared_partial_landing"]
        self.assertTrue(part)
        for f in part:
            self.assertEqual(f["status"], "PASS", f)


if __name__ == "__main__":
    unittest.main()
