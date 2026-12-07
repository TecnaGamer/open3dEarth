"""TERR-3-V1 (compiler/real/DESIGN_TERR3_V1.md): corridor vertical slice. Synthetic, fail-first tests of the ONE height
function (platform + side ring + taper), the platform fit, ring choice, width eligibility and core trimming."""
import unittest

import numpy as np
import shapely

from compiler.real import corridor_v1 as C

P = dict(C.DEFAULTS)


def ground_hill(x, y):
    """Road along +x at y = 0, hw = 3.5: 3 % crossfall carriageway, 1:1 bank beyond |y| = 3.5, gentle 4 % grade."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    z = 10.0 + 0.04 * x + 0.03 * y
    over = np.maximum(np.abs(y) - 3.5, 0.0)
    return z + np.where(y > 0, 1.0, -0.5) * over * 0.6


def ground_noisy(x, y):
    """Carriageway plane + 0.4 m high micro-relief ridges at the edges (inside |t| <= hw but outside the fit band)."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    z = 5.0 + 0.02 * x - 0.025 * y
    return z + np.where(np.abs(y) > 3.0, 0.4, 0.0)


def make(ground=ground_hill, length=60.0, hw=3.5):
    core = shapely.LineString([(0.0, 0.0), (length, 0.0)])
    st = C.fit_stretch(core, hw, ground, P)
    rw, slope = C.choose_ring(core, hw, st, ground, P)
    s = C.Stretch("k", core, hw, rw if rw is not None else 2.0, st)
    return s, C.CorridorField([s], ground)


class HeightFunction(unittest.TestCase):
    def test_outside_zone_is_ground_exactly(self):
        s, f = make()
        x = np.array([-5.0, 30.0, 30.0, 65.0, 30.0])
        y = np.array([0.0, 20.0, -20.0, 0.0, s.hw + s.rw + 0.01])
        g = ground_hill(x, y)
        self.assertTrue(np.array_equal(f.apply(x, y, g), g))

    def test_continuous_across_every_zone_boundary(self):
        s, f = make()
        R = s.hw + s.rw
        e = 1e-6
        # ring outer edge (both sides), end caps (s = 0, s = L) across the full width, platform edge
        pts = [(30.0, R), (30.0, -R), (0.0, 1.0), (0.0, -5.0), (60.0, 2.0), (60.0, R - 0.1), (30.0, s.hw), (30.0, -s.hw)]
        for px, py in pts:
            d = np.array([[e, 0], [-e, 0], [0, e], [0, -e]])
            x, y = px + d[:, 0], py + d[:, 1]
            z = f.apply(x, y, ground_hill(x, y))
            self.assertLess(float(np.ptp(z)), 1e-4, (px, py, z))

    def test_taper_zero_at_core_ends_full_in_middle(self):
        s, f = make()
        y = np.linspace(-s.hw, s.hw, 7)
        for x0, full in ((0.0, False), (60.0, False), (30.0, True)):
            x = np.full(y.shape, x0)
            g = ground_hill(x, y)
            z = f.apply(x, y, g)
            if not full:
                self.assertLess(float(np.abs(z - g).max()), 1e-9)
            else:      # mid-stretch: the measured plane, crossfall 0.03 recovered
                b = np.polyfit(y, z, 1)[0]
                self.assertAlmostEqual(b, 0.03, places=3)

    def test_platform_ignores_edge_relief(self):
        """Fail-first against draping: the draped surface carries the 0.4 m edge ridges, the platform does not."""
        s, f = make(ground_noisy)
        y = np.linspace(-s.hw, s.hw, 29)
        x = np.full(y.shape, 30.0)
        z = f.apply(x, y, ground_noisy(x, y))
        resid = z - (5.0 + 0.02 * 30.0 - 0.025 * y)
        self.assertLess(float(np.abs(resid).max()), 0.02)
        self.assertGreater(float(np.abs(ground_noisy(x, y) - (5.0 + 0.6 - 0.025 * y)).max()), 0.39)

    def test_ring_is_linear_between_platform_edge_and_ground(self):
        s, f = make()
        t = s.hw + np.linspace(0.0, s.rw, 5)
        x = np.full(t.shape, 30.0)
        z = f.apply(x, t, ground_hill(x, t))
        ze, zg = z[0], ground_hill(30.0, s.hw + s.rw)
        u = np.linspace(0.0, 1.0, 5)
        expect = ground_hill(x, t) + (1 - u) * (ze - ground_hill(30.0, s.hw))     # edge displacement decays linearly
        self.assertLess(float(np.abs(z - expect).max()), 1e-9)
        self.assertAlmostEqual(float(z[-1]), float(zg), places=9)

    def test_shared_vertices_identical_for_two_owners(self):
        """Two owners draped by the same function agree on every shared vertex (one ground/road boundary)."""
        s, f = make()
        a = shapely.box(10, -10, 30, 10)
        b = shapely.box(30, -10, 50, 10)
        shared = np.array([(30.0, yy) for yy in np.linspace(-10, 10, 41)])
        za = f.apply(shared[:, 0], shared[:, 1], ground_hill(shared[:, 0], shared[:, 1]))
        zb = f.apply(shared[:, 0].copy(), shared[:, 1].copy(), ground_hill(shared[:, 0], shared[:, 1]))
        self.assertTrue(np.array_equal(za, zb))
        self.assertTrue(a.touches(b))

    def test_lines_include_zone_outline(self):
        s, f = make()
        L = f.lines()
        self.assertTrue(any(abs(l.length - s.zone.boundary.length) < 1e-6 for l in L))


class RingAndFit(unittest.TestCase):
    def test_ring_needs_wall_rejected(self):
        def step(x, y):         # 4 m step inside the carriageway edge: platform edge 4 m below ground -> wall needed
            y = np.asarray(y, float)
            return 10.0 + np.where(np.abs(y) > 3.0, 4.0, 0.0) + 0.0 * np.asarray(x, float)
        core = shapely.LineString([(0.0, 0.0), (60.0, 0.0)])
        st = C.fit_stretch(core, 3.5, step, P)
        rw, h = C.choose_ring(core, 3.5, st, step, P)
        self.assertIsNone(rw)
        self.assertAlmostEqual(h, 4.0, places=6)

    def test_ring_grows_with_earthwork_height(self):
        def step(x, y):
            y = np.asarray(y, float)
            return 10.0 + np.where(np.abs(y) > 3.0, 1.2, 0.0) + 0.0 * np.asarray(x, float)
        core = shapely.LineString([(0.0, 0.0), (60.0, 0.0)])
        st = C.fit_stretch(core, 3.5, step, P)
        rw, h = C.choose_ring(core, 3.5, st, step, P)
        self.assertEqual(rw, 2.0)           # 1.2 / 0.667 = 1.8 -> 2.0 on the 0.5 m lattice

    def test_ring_smallest_admissible(self):
        core = shapely.LineString([(0.0, 0.0), (60.0, 0.0)])
        st = C.fit_stretch(core, 3.5, ground_hill, P)
        rw, slope = C.choose_ring(core, 3.5, st, ground_hill, P)
        self.assertEqual(rw, P["ring_min_mm"] / 1000.0)
        self.assertLessEqual(slope, P["side_slope_permille"] / 1000.0)


class Eligibility(unittest.TestCase):
    def rec(self, oid, a0, a1, total, src="nvdb_583_kjorebane"):
        return dict(id=oid, vlsid=7, a0=a0, a1=a1, total=total, source=src, accuracy=None)

    def test_observed_full_cover(self):
        w, src, why = C.segment_width(((7, 0.0, 0.5),), 100.0, 2, {7: [self.rec(1, 0.0, 1.0, 7.4)]})
        self.assertEqual((w, src, why), (7.4, "nvdb_583_kjorebane", None))

    def test_partial_and_missing(self):
        self.assertEqual(C.segment_width(((7, 0.0, 0.5),), 100.0, 2, {})[2], "no_observed_width")
        self.assertEqual(C.segment_width(((7, 0.0, 0.5),), 100.0, 2, {7: [self.rec(1, 0.0, 0.25, 7.4)]})[2],
                         "width_partial")

    def test_varies_and_disagreement(self):
        r = [self.rec(1, 0.0, 0.25, 7.0), self.rec(2, 0.25, 1.0, 8.0)]
        self.assertEqual(C.segment_width(((7, 0.0, 0.5),), 100.0, 2, {7: r})[2], "width_varies")
        r = [self.rec(1, 0.0, 1.0, 7.0, "nvdb_838_kjorebane"), self.rec(2, 0.0, 1.0, 8.0)]
        self.assertEqual(C.segment_width(((7, 0.0, 0.5),), 100.0, 2, {7: r})[2], "width_disagreement")

    def test_trim_core_junction_and_bend(self):
        part = shapely.LineString([(0.0, 0.0), (200.0, 0.0)])
        other = shapely.LineString([(100.0, -50.0), (100.0, 0.0)]).buffer(3.0)
        cores, rej = C.trim_core(part, [(other, 10.0)], 3.5, 4.0, P)
        self.assertEqual(len(cores), 2)
        self.assertTrue(all(not c.buffer(3.5 + 4.0, cap_style="flat").intersects(other) for c in cores))
        self.assertGreater(rej.get("junction_or_structure", 0.0), 20.0)
        hair = shapely.LineString([(0, 0), (100, 0), (100, 4), (0, 4)])
        cores, rej = C.trim_core(hair, [], 3.5, 4.0, P)
        self.assertGreater(rej.get("tight_bend", 0.0), 0.0)

    def test_report_values_are_canonical(self):
        """Regression (first real compile: CanonicalError, float in report.corridor_v1)."""
        from compiler import canon
        canon.canonical_bytes({"q": C._q(np.array([0.1, 0.25, -0.3]), 1e4, signed=True), "mm": C._mm(1.2345)})

    def test_join_continuations_only_at_degree_two_nodes(self):
        class Cd:
            def __init__(self, key, parts):
                self.key, self.data = key, {"parts": parts}
        a = shapely.LineString([(0, 0), (50, 0)])
        b = shapely.LineString([(50, 0), (100, 0)])
        c = shapely.LineString([(100, 0), (150, 0)])
        side = shapely.LineString([(100, 0), (100, 50)])            # third car road at x = 100: a real junction
        cands = [(2, "road_car", Cd("a", [a]), None), (2, "road_car", Cd("b", [b]), None),
                 (2, "road_car", Cd("c", [c]), None), (2, "road_car", Cd("s", [side]), None)]
        widths = {0: (7.0, "x"), 1: (7.0, "x"), 2: (7.0, "x")}
        rep = {}
        units = C._units(cands, [0, 1, 2, 3], widths, dict(P, join_continuations=True), rep)
        self.assertEqual(sorted(len(m) for m, _ in units), [1, 2])
        self.assertEqual(rep["joined_continuations"], 1)
        self.assertEqual(len(C._units(cands, [0, 1, 2, 3], widths, P, {})), 3)       # default: no joining
        widths[1] = (7.5, "x")                                                       # different width: never joined
        self.assertEqual(len(C._units(cands, [0, 1, 2, 3], widths, dict(P, join_continuations=True), {})), 3)

    def test_disabled_by_default(self):
        self.assertFalse(C.enabled({"params": {}}))
        self.assertTrue(C.enabled({"params": {"corridor_v1": {}}}))


# ---- R-TERR3V1 blockers (reviews/R-TERR3V1.md), fail-first --------------------------------------------------------------
def _fake_builder(tmp, bbox, objs838=()):
    import json
    from pathlib import Path
    from types import SimpleNamespace
    tmp = Path(tmp)
    (tmp / "838.json").write_text(json.dumps({"vegobjekttype": {"id": 838}, "objekter": list(objs838)}))
    (tmp / "583.json").write_text(json.dumps({"vegobjekttype": {"id": 583}, "objekter": []}))
    return SimpleNamespace(P={"corridor_v1": {}}, bbox=bbox, comps=[], tun=[],
                           inputs={"nvdb_width_838": SimpleNamespace(path=tmp / "838.json"),
                                   "nvdb_width_583": SimpleNamespace(path=tmp / "583.json")})


def _obj838(oid, vlsid, width):
    return {"id": oid, "metadata": {}, "egenskaper": [{"id": 9800, "verdi": width}],
            "lokasjon": {"stedfestinger": [{"veglenkesekvensid": vlsid, "startposisjon": 0.0, "sluttposisjon": 1.0}]}}


def _car(key, vlsid, xy, lanes, z0=10.0):
    from types import SimpleNamespace
    from compiler.real.scene_no import Cand
    xy = np.asarray(xy, float)
    line = np.column_stack([xy, np.full(len(xy), z0)])
    sg = SimpleNamespace(key=key, line=line, refs=[(vlsid, 0.0, 1.0)],
                         props={"lanes": lanes, "z_sentinel": False, "adresse": key, "vegsystemreferanse": "FV1"})
    part = shapely.LineString(xy)
    w = lanes * 3.25
    return (5, "road_car", Cand(key, {"seg": sg, "w": w, "wrule": "lanes(%d)x3250mm" % lanes, "mat": "asphalt",
                                      "removed": [], "parts": [part]}), shapely.buffer(part, w / 2.0))


def _boundary_residual(s, ground, eps=1e-4):
    """max |Z - G| just inside the zone outline (Z must equal ground on and at the zone boundary)."""
    f = C.CorridorField([s], ground)
    inner = shapely.buffer(s.zone, -eps, join_style="mitre")
    pts = shapely.get_coordinates(shapely.segmentize(shapely.boundary(inner), 0.25))
    x, y = pts[:, 0], pts[:, 1]
    return float(np.abs(f.apply(x, y, ground(x, y)) - ground(x, y)).max())


def _parabola(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    return 10.0 + 0.06 * x + 0.08 * y * y


class ReviewBlockers(unittest.TestCase):
    def bend(self, deg=5.7):
        a = np.radians(deg)
        core = shapely.LineString([(0.0, 0.0), (30.0, 0.0), (30.0 + 30.0 * np.cos(a), 30.0 * np.sin(a))])
        st = C.fit_stretch(core, 3.5, ground_hill, P)
        rw, _ = C.choose_ring(core, 3.5, st, ground_hill, P)
        return C.Stretch("b", core, 3.5, rw, st)

    def test_height_continuous_across_bend(self):
        """R-TERR3V1 blocker 1: nearest-point projection jumps 20 mm (platform) / 16 mm (ring) at a 5.7 deg bend."""
        s = self.bend()
        f = C.CorridorField([s], ground_hill)
        worst = 0.0
        for t in np.linspace(-(s.hw + s.rw) + 0.01, s.hw + s.rw - 0.01, 41):
            xs = np.linspace(25.0, 35.0, 10001)                      # 1 mm steps across the bend bisector region
            a = np.radians(5.7) / 2.0
            x = xs - t * np.sin(a)
            y = np.full(xs.shape, t * np.cos(a)) + (xs - 30.0).clip(0) * np.tan(a)
            z = f.apply(x, y, ground_hill(x, y))
            step = np.hypot(np.diff(x), np.diff(y))
            worst = max(worst, float((np.abs(np.diff(z)) / step).max()))
        self.assertLess(worst, 2.0, worst)                           # a slope, not a jump (20 mm / 1 mm = 20)

    def test_zone_boundary_equals_ground_on_bend(self):
        s = self.bend()
        self.assertLess(_boundary_residual(s, ground_hill), 2e-3)

    def test_zone_never_clipped_by_region_box(self):
        """R-TERR3V1 blocker 1b: a zone cut by the region box left a 0.70 m step at the cut; cores now stay clear."""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            b = _fake_builder(tmp, (-50.0, -60.0, 200.0, 3.0), [_obj838(1, 1, 5.0)])
            cands = [_car("A", 1, [(0.0, 0.0), (150.0, 0.0)], 2)]
            _, cf, rep = C.plan(b, cands, _parabola)
            box = shapely.box(*b.bbox)
            n_checked = 0
            for s in cf.stretches:
                n_checked += 1
                self.assertTrue(shapely.within(s.zone, box))
                self.assertLess(_boundary_residual(s, _parabola), 2e-3)
            self.assertTrue(n_checked or rep["rejected_mm"].get("region_edge", 0) > 0, rep["rejected_mm"])

    def test_recheck_sees_restored_legacy_road(self):
        """R-TERR3V1 blocker 2: B (observed 3 m) is restored to its 26 m legacy footprint after its core is trimmed
        by a building; A's zone must be re-checked against that FINAL footprint, not the provisional 3 m polygon."""
        import tempfile
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as tmp:
            b = _fake_builder(tmp, (-50.0, -60.0, 200.0, 60.0), [_obj838(1, 1, 4.0), _obj838(2, 2, 3.0)])
            cands = [_car("A", 1, [(0.0, 0.0), (150.0, 0.0)], 2), _car("B", 2, [(0.0, 14.0), (150.0, 14.0)], 8)]
            bld = shapely.box(0.0, 13.0, 150.0, 15.0)
            from compiler.real.scene_no import Cand
            cands.append((1, "building", Cand("bld", {}), bld))
            out, cf, rep = C.plan(b, cands, lambda x, y: 10.0 + 0.0 * np.asarray(x) + 0.02 * np.asarray(y))
            final = {c[2].key: c[3] for c in out}
            for s in cf.stretches:
                own = set(s.info["segments"])
                for k, g in final.items():
                    if k not in own and k != "bld":
                        self.assertFalse(shapely.intersects(s.zone, g), (s.key, k, shapely.intersection(s.zone, g).area))

    def test_width_record_ids_reported(self):
        ids = []
        r = [dict(id="838:5#0", vlsid=7, a0=0.0, a1=1.0, total=7.4, source="nvdb_838_kjorebane", accuracy=None)]
        C.segment_width(((7, 0.0, 0.5),), 100.0, 2, {7: r}, ids_out=ids)
        self.assertEqual(ids, ["838:5#0"])

    def test_receiving_surfaces_reported(self):
        """R-TERR3V1 blocker 3: surfaces whose vertices the corridor law moves must be identifiable (provenance)."""
        s, f = make()
        x = np.array([30.0, 30.0, -20.0])
        y = np.array([s.hw + 0.5, 0.0, 0.0])
        self.assertEqual(f.touching(x, y), ["k"])
        self.assertEqual(f.touching(np.array([-20.0]), np.array([0.0])), [])


if __name__ == "__main__":
    unittest.main()
