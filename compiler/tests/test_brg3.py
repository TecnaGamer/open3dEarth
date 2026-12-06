"""BRG-3 tests (synthetic, always run): per-cell ownership of reference-line groups (compiler/real/DESIGN_BRG3.md).

ONE prism predicate (integrate.occupies: a level <= 0 prism matters only where it reaches the refline band), approach
cells occupied off-centre are CARVED (owned by the prism, declared), only centreline occupation ends an approach, an
end at a foreign ELEVATED surface is still a rejected free end (junction model missing), and every rule is evaluated
into ONE conflict register. Fail-first: each fixture that the new mechanism accepts is first shown to be rejected by
the REF-2 whole-group rule (Params(cell_ownership=False)); fixtures that must stay rejected are rejected by both.
Run: <venv python> -B -m unittest compiler.tests.test_brg3
"""
import unittest

import numpy as np
import shapely

from compiler.observations import Kind, Provenance
from compiler.real.refline import integrate as I
from compiler.real.refline.core import RefLine, Road, Spline1D, const_spline
from compiler.real.scene import SceneFeature

PROV = Provenance("test.src", "v1", "2026", "2026-12-04", "CC0-1.0", "test", ("test-fixture@1",), ())
NEW, OLD = I.Params(), I.Params(cell_ownership=False)


def _road(L=200.0, deck=(60.0, 140.0), crest=6.0, w=4.0):
    ref = RefLine(np.c_[np.linspace(0, L, 50), np.zeros(50)], tol_m=0.05)
    L = ref.length
    s = np.linspace(0, L, 120)
    el = Spline1D.fit(s, 1.0 + crest * np.exp(-((s - L / 2) / 30.0) ** 2), np.ones(len(s)), 0, L, 5.0, 1.0)
    return Road(ref, el, const_spline(0, L, 0.0), const_spline(0, L, 0.0), const_spline(0, L, w), const_spline(0, L, w),
                sections=[(0.0, deck[0], "road", 0, "a"), (deck[0], deck[1], "deck", 1, "deck"), (deck[1], L, "road", 0, "b")])


def _terrain(z=1.0, box=(-20.0, -30.0, 230.0, 30.0), cell=5.0):
    xs = np.arange(box[0], box[2] + 1e-9, cell)
    ys = np.arange(box[1], box[3] + 1e-9, cell)
    X, Y = np.meshgrid(xs, ys)
    V = np.c_[X.ravel(), Y.ravel(), np.full(X.size, z)]
    n = len(xs)
    T = [[j * n + i, j * n + i + 1, j * n + i + n + 1] for j in range(len(ys) - 1) for i in range(n - 1)] + \
        [[j * n + i, j * n + i + n + 1, j * n + i + n] for j in range(len(ys) - 1) for i in range(n - 1)]
    return SceneFeature("test.terrain", "terrain-1", "terrain", Kind.INFERRED, V, np.array(T, np.int64),
                        {"bgt_level": 0, "material": "ground"}, PROV)


def _box(key, cls, x0, y0, x1, y1, z0, z1, level=0):
    """Closed prism (roof up, floor down, 4 walls)."""
    V = np.array([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
                  [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]], float)
    T = np.array([[4, 5, 6], [4, 6, 7], [0, 2, 1], [0, 3, 2], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5],
                  [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]], np.int64)
    return SceneFeature("test.prism", key, cls, Kind.INFERRED, V, T, {"bgt_level": level}, PROV)


def _deck_plate(road, s0, s1, key="deck-2"):
    s = np.linspace(s0, s1, 12)
    xy = road.ref.xy(s)
    z = road.z(s, np.zeros(len(s)))
    w = 4.0
    V = np.r_[np.c_[xy + [0, -w], z], np.c_[xy + [0, w], z]]
    n = len(s)
    T = np.array([[i, i + 1, n + i + 1] for i in range(n - 1)] + [[i, n + i + 1, n + i] for i in range(n - 1)])
    return SceneFeature("test.deck", key, "bridge_structure", Kind.INFERRED, V, T, {"level": 1}, PROV)


def _site(road):
    return I.Site(site_id="s1", road=road, deck_level=1, replace=set(), piers=set(), prov=PROV)


def _run(extra, P):
    return I.integrate([_terrain()] + list(extra), [], {}, [_site(_road())], SceneFeature, P)


def _codes(rep):
    return sorted({c["code"] for r in rep["refline"]["rejected"] for c in r.get("conflicts", [])})


def _tops(feats):
    return [f for f in feats if f.attrs.get("refline_kind") in ("deck", "approach")]


def _overlap(feats, poly):
    a = 0.0
    for f in _tops(feats):
        P = f.verts[f.tris]
        a += float(shapely.area(shapely.intersection(shapely.polygons(P[:, :, :2]), poly)).sum())
    return a


class TestOccupancyPredicate(unittest.TestCase):
    def test_band(self):
        P = I.Params(gap_m=0.2)
        self.assertTrue(bool(I.occupies(9.0, 5.0, P)))
        self.assertTrue(bool(I.occupies(4.8, 5.0, P)))         # reaches the clearance band
        self.assertFalse(bool(I.occupies(4.79, 5.0, P)))
        self.assertFalse(bool(I.occupies(-5.0, 1.0, P)))       # a tunnel 6 m below


class TestTunnelBelow(unittest.TestCase):
    """A tunnel road 6 m below the approach is a stack, not a contact conflict (Floyfjell sor, Viad V)."""
    tunnel = _box("tun-1#road", "tunnel_road", 5.0, -2.0, 50.0, 2.0, -6.0, -5.0, level=-1)

    def test_old_rule_rejects(self):                          # fail-first: REF-2 2D prism test
        _, _, rep = _run([self.tunnel], OLD)
        self.assertEqual(len(rep["refline"]["groups"]), 0)
        self.assertIn("CONTACT_OVER_LEVEL0_PRISM", _codes(rep))

    def test_new_rule_accepts_and_keeps_tunnel(self):
        feats, _, rep = _run([self.tunnel], NEW)
        self.assertEqual(len(rep["refline"]["groups"]), 1, rep["refline"]["rejected"])
        t = [f for f in feats if f.key == "tun-1#road"][0]
        self.assertTrue(np.array_equal(t.verts, self.tunnel.verts))
        self.assertNotIn("carve", rep["refline"]["groups"][0])


class TestEdgeSliverCarved(unittest.TestCase):
    """A building clipping the approach edge (Erasmus pand 1.3 m2, Floyfjell OSM buildings): the occupied edge cells
    are carved, the group is owned elsewhere, level-0 surfaces in the carved cells are conformed on the carve edge."""
    bld = _box("bld-1", "building", 20.0, 3.4, 26.0, 9.0, 1.0, 10.0)

    @classmethod
    def setUpClass(cls):
        cls.feats, _, cls.rep = _run([cls.bld], NEW)

    def test_old_rule_rejects(self):                          # fail-first: truncation at any prism -> free end
        _, _, rep = _run([self.bld], OLD)
        self.assertEqual(len(rep["refline"]["groups"]), 0)
        self.assertIn("FREE_END_AT_FOREIGN_STRUCTURE", _codes(rep))

    def test_accepted_with_declared_carve(self):
        g = self.rep["refline"]["groups"]
        self.assertEqual(len(g), 1, self.rep["refline"]["rejected"])
        c = g[0]["carve"]
        self.assertGreater(c["cells"], 0)
        self.assertEqual(c["owners"], ["test.prism:bld-1"])
        self.assertEqual(g[0]["approach_truncation"], {})      # off-centre: no truncation

    def test_no_top_over_building_and_building_untouched(self):
        poly = shapely.box(20.0, 3.4, 26.0, 9.0)
        self.assertLess(_overlap(self.feats, poly), 1e-6)        # float slivers on the shared row only
        b = [f for f in self.feats if f.key == "bld-1"][0]
        self.assertTrue(np.array_equal(b.verts, self.bld.verts))

    def test_carved_cells_only_off_centre_and_strip_connected(self):
        a = [f for f in self.feats if f.attrs.get("refline_kind") == "approach" and f.attrs.get("refline_carved_cells")]
        self.assertEqual(len(a), 1)
        P = a[0].verts[a[0].tris]
        U = shapely.union_all(shapely.polygons(P[:, :, :2]))
        self.assertEqual(U.geom_type, "Polygon")              # one connected owned strip
        self.assertTrue(U.contains(shapely.LineString([(0.5, 0.0), (59.0, 0.0)])))

    def test_terrain_cut_and_conformed_on_carve_edge(self):
        ter = [f for f in self.feats if f.key == "terrain-1"][0]
        orig = float(shapely.area(shapely.polygons(_terrain().verts[_terrain().tris][:, :, :2])).sum())
        kept = float(shapely.area(shapely.polygons(ter.verts[ter.tris][:, :, :2])).sum())
        self.assertAlmostEqual(kept + self.rep["refline"]["groups"][0]["level0_cut_mm2"] / 1e6, orig, places=2)
        road = _road()
        # terrain vertices on the carve edge t = +2 (x in the carved span) take the refline height there
        on = (np.abs(ter.verts[:, 1] - 2.0) < 1e-6) & (ter.verts[:, 0] > 21.0) & (ter.verts[:, 0] < 25.0)
        self.assertTrue(on.any())
        s, t = road.ref.st(ter.verts[on, :2])
        self.assertLess(float(np.abs(road.z(s, t) - ter.verts[on, 2]).max()), 1e-3)
        # no terrain triangle interior inside an owned approach (contact) cell
        tops = shapely.union_all([shapely.union_all(shapely.polygons(f.verts[f.tris][:, :, :2])) for f in self.feats
                                  if f.attrs.get("refline_kind") == "approach"])
        P = ter.verts[ter.tris]
        self.assertLess(float(shapely.area(shapely.intersection(shapely.polygons(P[:, :, :2]), tops)).sum()), 1e-6)

    def test_deterministic(self):
        a, _, _ = _run([self.bld], NEW)
        for fa, fb in zip(a, self.feats):
            self.assertEqual(fa.key, fb.key)
            self.assertTrue(np.array_equal(fa.verts, fb.verts) and np.array_equal(fa.tris, fb.tris))


class TestCentrelineOccupied(unittest.TestCase):
    """A building ON the approach centreline ends the approach (conformed end row, not a rejected free end)."""
    bld = _box("bld-2", "building", 20.0, -1.0, 26.0, 1.0, 1.0, 10.0)

    def test_old_rule_rejects(self):
        _, _, rep = _run([self.bld], OLD)
        self.assertEqual(len(rep["refline"]["groups"]), 0)

    def test_new_rule_truncates_and_accepts(self):
        feats, _, rep = _run([self.bld], NEW)
        g = rep["refline"]["groups"]
        self.assertEqual(len(g), 1, rep["refline"]["rejected"])
        tr = g[0]["approach_truncation"]
        self.assertEqual(tr["start"]["reason"], "level0_prism")
        self.assertGreaterEqual(tr["start"]["s_mm"], 26000)
        self.assertLess(_overlap(feats, shapely.box(20.0, -1.0, 26.0, 1.0)), 1e-6)


class TestMustStayRejected(unittest.TestCase):
    def test_junction_end_rejected_by_both(self):
        # a foreign deck continuing the approach at the same height (Nygardstangen V -> IV): the free end step is not
        # zero by construction -> rejected (junction / road-link model missing), never carved
        road = _road()
        plate = _deck_plate(road, 150.0, 170.0)
        for P in (OLD, NEW):
            feats, _, rep = _run([plate], P)
            self.assertEqual(len(rep["refline"]["groups"]), 0)
            fe = [c for r in rep["refline"]["rejected"] for c in r["conflicts"] if c["code"] == "FREE_END_AT_FOREIGN_STRUCTURE"]
            self.assertTrue(fe and fe[0]["reason"] == "non_group_elevated")
            self.assertTrue(any(f.key == "deck-2" for f in feats))
            self.assertTrue(any(f.key == "terrain-1" and "refline_cut_mm2" not in f.attrs for f in feats))

    def test_building_through_deck_rejected(self):
        bld = _box("bld-3", "building", 64.0, -3.0, 70.0, 3.0, 1.0, 9.0)
        for P in (OLD, NEW):
            _, _, rep = _run([bld], P)
            self.assertEqual(len(rep["refline"]["groups"]), 0)
            self.assertIn("CONTACT_OVER_LEVEL0_PRISM", _codes(rep))

    def test_replaced_deck_not_reowned_rejected(self):
        # Rotterdam dcd5: a 27 m wide deck group replaced by a 6 m strip on an offset NWB axis lost 81 % of its deck;
        # REF-2 accepted that silently (old_not_covered only reported). The removed footprint must be re-owned.
        road = _road()
        s = np.linspace(60.0, 140.0, 20)
        xy = road.ref.xy(s)
        z = road.z(s, np.zeros(len(s)))
        V = np.r_[np.c_[xy + [0, -12.0], z], np.c_[xy + [0, 12.0], z]]
        n = len(s)
        T = np.array([[i, i + 1, n + i + 1] for i in range(n - 1)] + [[i, n + i + 1, n + i] for i in range(n - 1)])
        wide = SceneFeature("test.deck", "wide-1", "bridge_structure", Kind.INFERRED, V, T, {"level": 1}, PROV)
        site = I.Site(site_id="s1", road=road, deck_level=1, replace={("test.deck", "wide-1")}, piers=set(), prov=PROV)
        _, _, ro = I.integrate([_terrain(), wide], [], {}, [site], SceneFeature, OLD)
        self.assertEqual(len(ro["refline"]["groups"]), 1)                          # fail-first: silent loss
        self.assertGreater(ro["refline"]["groups"][0]["old_not_covered_mm2"], 1e9)
        site = I.Site(site_id="s1", road=_road(), deck_level=1, replace={("test.deck", "wide-1")}, piers=set(), prov=PROV)
        feats, _, rn = I.integrate([_terrain(), wide], [], {}, [site], SceneFeature, NEW)
        self.assertEqual(len(rn["refline"]["groups"]), 0)
        self.assertIn("DECK_FOOTPRINT_NOT_OWNED", _codes(rn))
        self.assertTrue(any(f.key == "wide-1" for f in feats))                     # keeps its M2-c deck

    def test_register_lists_every_rule(self):
        # REF-2 stopped at the first rule (every Bergen rejection read FREE_END); the register lists all of them
        road = _road()
        _, _, rep = _run([_deck_plate(road, 150.0, 170.0), _box("bld-3", "building", 64.0, -3.0, 70.0, 3.0, 1.0, 9.0)], NEW)
        r = rep["refline"]["rejected"][0]
        self.assertEqual(set(r["conflict_codes"]), {"FREE_END_AT_FOREIGN_STRUCTURE", "CONTACT_OVER_LEVEL0_PRISM"})

    def test_no_prism_case_identical_to_ref2(self):
        # the per-cell mechanism changes nothing where no prism is involved (Nonnekloppen-like)
        a, _, ra = _run([], NEW)
        b, _, rb = _run([], OLD)
        self.assertEqual(len(ra["refline"]["groups"]), 1)
        self.assertEqual([f.key for f in a], [f.key for f in b])
        for fa, fb in zip(a, b):
            self.assertTrue(np.array_equal(fa.verts, fb.verts) and np.array_equal(fa.tris, fb.tris))


def _plate_box(key, x0, y0, x1, y1, z, level=1):
    V = np.array([[x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]], float)
    return SceneFeature("test.deck", key, "bridge_structure", Kind.INFERRED, V, np.array([[0, 1, 2], [0, 2, 3]]),
                        {"level": level}, PROV)


def _site_replacing(road, *keys):
    return I.Site(site_id="s1", road=road, deck_level=1, replace={("test.deck", k) for k in keys}, piers=set(), prov=PROV)


class TestBRG3bReview(unittest.TestCase):
    """Fail-first fixtures of R-BRG3 (Codex): findings 1, 2, 3, 4 (connectivity), 5."""

    # --- finding 1: every carved cell needs a surviving owner AFTER replanning
    def test_f1_banded_building_dropped_by_replan_rejects(self):
        b = _box("bld-b", "building", 20.0, 3.4, 26.0, 9.0, 1.0, 10.0)
        b.attrs["building_split_parts"] = 2
        feats, _, rep = _run([b], NEW)
        self.assertEqual(len(rep["refline"]["groups"]), 0, "carved cells lost their owner")
        self.assertIn("CARVED_CELL_OWNER_LOST", _codes(rep))
        self.assertTrue(any(f.key == "bld-b" for f in feats))

    def test_f1_21_prisms_all_listed(self):
        bs = [_box(f"bld-{i:02d}", "building", 8.0 + 2.4 * i, 3.4, 9.5 + 2.4 * i, 9.0, 1.0, 10.0) for i in range(21)]
        _, _, rep = _run(bs, NEW)
        g = rep["refline"]["groups"]
        self.assertEqual(len(g), 1, rep["refline"]["rejected"])
        self.assertEqual(len(g[0]["carve"]["owners"]), 21)           # no cap: declared owners are complete

    # --- finding 2: coverage from emitted deck tops, per member and per group
    def test_f2_small_member_lost_in_big_group(self):
        road = _road()
        big = _plate_box("big", 60.0, -4.0, 140.0, 4.0, 5.0)
        small = _plate_box("small", 100.0, 10.0, 102.0, 14.0, 5.0)           # 8 m2 outside the strip
        site = _site_replacing(road, "big", "small")
        _, _, rep = I.integrate([_terrain(), big, small], [], {}, [site], SceneFeature, NEW)
        self.assertEqual(len(rep["refline"]["groups"]), 0)
        self.assertIn("DECK_FOOTPRINT_NOT_OWNED", _codes(rep))

    def test_f2_old_deck_covered_only_by_approach(self):
        road = _road()
        old = _plate_box("old", 20.0, -2.0, 30.0, 2.0, 3.0)                   # over the approach, not over the deck
        site = _site_replacing(road, "old")
        _, _, rep = I.integrate([_terrain(), old], [], {}, [site], SceneFeature, NEW)
        self.assertEqual(len(rep["refline"]["groups"]), 0)
        self.assertIn("DECK_FOOTPRINT_NOT_OWNED", _codes(rep))

    def test_f2_gap_between_deck_sections(self):
        road = _road()
        L = road.ref.length
        road.sections = [(0.0, 60.0, "road", 0, "a"), (60.0, 99.75, "deck", 1, "d1"), (99.75, 100.25, "road", 0, "m"),
                         (100.25, 140.0, "deck", 1, "d2"), (140.0, L, "road", 0, "b")]
        old = _plate_box("old", 60.0, -4.0, 140.0, 4.0, 5.0)
        site = _site_replacing(road, "old")
        _, _, rep = I.integrate([_terrain(), old], [], {}, [site], SceneFeature, NEW)
        self.assertEqual(len(rep["refline"]["groups"]), 0, "4 m2 of old deck have no emitted replacement")
        self.assertIn("DECK_FOOTPRINT_NOT_OWNED", _codes(rep))

    # --- finding 3: a rejected attempt must not change the next attempt's inputs
    def test_f3_retry_gives_same_verdict(self):
        road = _road()
        site = _site(road)
        secs = list(road.sections)
        feats = [_terrain(), _deck_plate(road, 150.0, 170.0)]
        _, _, r1 = I.integrate(feats, [], {}, [site], SceneFeature, NEW)
        self.assertEqual(road.sections, secs)
        _, _, r2 = I.integrate(feats, [], {}, [site], SceneFeature, NEW)
        self.assertEqual(len(r1["refline"]["groups"]), 0)
        self.assertEqual(r1["refline"], r2["refline"])

    # --- finding 4 (connectivity only): the emitted approach must stay one connected strip
    def test_f4_disconnected_approach_rejected(self):
        # a wall of buildings across the inner lateral cells plus two end walls cut the outer cells off the strip
        wall = [_box("w1", "building", 26.0, 4.3, 44.0, 5.7, 1.0, 10.0), _box("w2", "building", 26.0, 4.3, 27.4, 11.7, 1.0, 10.0),
                _box("w3", "building", 42.6, 4.3, 44.0, 11.7, 1.0, 10.0)]
        _, _, rep = I.integrate([_terrain(box=(-20.0, -30.0, 230.0, 30.0))] + wall, [], {}, [_site(_road(w=12.0))],
                                SceneFeature, NEW)
        self.assertEqual(len(rep["refline"]["groups"]), 0, rep["refline"].get("groups"))
        self.assertIn("APPROACH_DISCONNECTED", _codes(rep))

    # --- finding 5: stable detail order before the cap; evaluated vs skipped rules
    def test_f5_details_independent_of_feature_order(self):
        road = _road()
        plates = [_plate_box(f"p{i:02d}", 70.0 + 3 * i, -1.0, 71.5 + 3 * i, 1.0,
                             float(road.z(np.array([70.75 + 3 * i]), np.array([0.0]))[0]) + 0.3) for i in range(21)]
        outs = []
        for order in (plates, plates[::-1]):
            _, _, rep = I.integrate([_terrain()] + order, [], {}, [_site(_road())], SceneFeature, NEW)
            r = rep["refline"]["rejected"][0]
            outs.append((r["n_conflicts"], r["conflicts"]))
        self.assertEqual(outs[0][0], 21)
        self.assertEqual(outs[0], outs[1])

    def test_f5_rules_evaluated_and_skipped_declared(self):
        road = _road()
        _, _, rep = _run([_deck_plate(road, 150.0, 170.0)], NEW)
        r = rep["refline"]["rejected"][0]
        self.assertIn("rules", r)
        self.assertIn("GATE_WINDOW", r["rules"]["skipped"])
        self.assertIn("CONTACT_OVER_LEVEL0_PRISM", r["rules"]["evaluated"])

    def test_f5_folded_strip_declares_skips_and_codes(self):
        ref = RefLine(np.c_[10.0 * np.cos(np.linspace(0, 3, 60)), 10.0 * np.sin(np.linspace(0, 3, 60))], tol_m=0.05)
        L = ref.length
        s = np.linspace(0, L, 60)
        el = Spline1D.fit(s, np.full(len(s), 1.0), np.ones(len(s)), 0, L, 5.0, 1.0)
        road = Road(ref, el, const_spline(0, L, 0.0), const_spline(0, L, 0.0), const_spline(0, L, 14.0),
                    const_spline(0, L, 14.0), sections=[(0.0, 5.0, "road", 0, "a"), (5.0, 15.0, "deck", 1, "d"),
                                                        (15.0, L, "road", 0, "b")])
        _, _, rep = I.integrate([_terrain(box=(-40, -40, 40, 40))], [], {}, [_site(road)], SceneFeature, NEW)
        r = rep["refline"]["rejected"][0]
        self.assertIn("STRIP_FOLDS_IN_PLAN", r["conflict_codes"])
        self.assertIn("GATE_WINDOW", r["rules"]["skipped"])
        self.assertIn("DECK_FOOTPRINT_NOT_OWNED", r["rules"]["skipped"])


if __name__ == "__main__":
    unittest.main()
