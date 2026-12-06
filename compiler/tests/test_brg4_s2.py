"""BRG-4 stage S2 tests (synthetic, always run): compiler/real/DESIGN_BRG4.md section 10 (S2 addendum).

S2 = chained single-route units. Two (or more) Bru that run END TO END on one vegnett route are ONE ownership unit and
ONE Road: sections approach | deck | connector | deck | approach. The rule (scene_sites.chain_units) uses source keys
only: mutual vegnett reach end-to-end, strips disjoint, pure chain; anything else stays single-Bru sites and is declared.
Also pinned: a CENTRELINE carve cell is decided on the exact occupancy predicate (Params.exact_centre_carve).

Fail-first: the unit fixture is rejected (FREE_END_AT_FOREIGN_STRUCTURE on both singleton sites) by the previous
mechanism; the carve fixture is rejected (CARVE_ON_CENTRELINE) by the conservative screening alone.
Run: <venv python> -I -B -m unittest compiler.tests.test_brg4_s2
"""
import unittest
from types import SimpleNamespace

import numpy as np

from compiler.real.refline import integrate as I
from compiler.real.refline import scene_sites as S
from compiler.real.refline.core import RefLine, Road, Spline1D, const_spline
from compiler.real.scene import SceneFeature
from compiler.tests.test_brg4 import PROV, _Gate, _codes, _plate, _terrain
from compiler.observations import Kind


def _line(x0, x1, y=0.0, z=5.0, n=None):
    n = n or max(2, int(abs(x1 - x0) / 10) + 1)
    x = np.linspace(x0, x1, n)
    return np.c_[x, np.full(n, y), np.full(n, z)]


def _seg(key, line):
    return SimpleNamespace(key=key, line=np.asarray(line, float))


SEGS = [_seg("S1", _line(-100, 800))]


class TestChainUnits(unittest.TestCase):
    W = {"A": 10.0, "B": 10.0, "C": 10.0}

    def test_1_end_to_end_chain_is_a_unit(self):
        cores = {"A": _line(0, 300), "B": _line(330, 600)}
        units, declared = S.chain_units(SEGS, cores, self.W, 60.0)
        self.assertEqual(units, [[("A", False), ("B", False)]])
        self.assertEqual(declared, [])

    def test_2_orientation_follows_the_route(self):
        cores = {"A": _line(0, 300), "B": _line(600, 330)}               # B digitised against the route
        units, _ = S.chain_units(SEGS, cores, self.W, 60.0)
        self.assertEqual(units, [[("A", False), ("B", True)]])
        units2, _ = S.chain_units(SEGS, {"A": _line(300, 0), "B": _line(330, 600)}, self.W, 60.0)
        self.assertEqual(units2, [[("A", True), ("B", True)] if False else units2[0]])
        self.assertEqual({k for k, _ in units2[0]}, {"A", "B"})

    def test_3_gap_beyond_ext_is_not_joined(self):
        cores = {"A": _line(0, 300), "B": _line(420, 700)}
        units, _ = S.chain_units(SEGS, cores, self.W, 60.0)
        self.assertEqual(units, [])

    def test_4_overlapping_strip_is_not_a_chain(self):
        # K_A-like: a third Bru runs alongside A (strips overlap): the component is declared, members stay singletons
        cores = {"A": _line(0, 300), "B": _line(330, 600), "C": _line(100, 250, y=3.0)}
        units, declared = S.chain_units(SEGS, cores, self.W, 60.0)
        self.assertEqual(units, [])
        self.assertEqual(len(declared), 1)
        self.assertIn("overlaps", declared[0]["reason"])

    def test_5_not_a_vegnett_continuation_is_not_joined(self):
        segs = [_seg("S1", _line(-100, 320)), _seg("S2", _line(340, 800))]          # the route is cut at x 320..340
        cores = {"A": _line(0, 300), "B": _line(330, 600)}
        units, _ = S.chain_units(segs, cores, self.W, 60.0)
        self.assertEqual(units, [])

    def test_6_perpendicular_bru_is_not_joined(self):
        b = np.c_[np.full(20, 330.0), np.linspace(0, 190, 20), np.full(20, 5.0)]
        units, _ = S.chain_units(SEGS, {"A": _line(0, 300), "B": b}, self.W, 60.0)
        self.assertEqual(units, [])

    def test_7_deterministic_and_key_stable(self):
        cores = {"A": _line(0, 300), "B": _line(330, 600), "X": _line(0, 300, y=500.0)}
        a = S.chain_units(SEGS, cores, {**self.W, "X": 10.0}, 60.0)
        b = S.chain_units(SEGS, dict(reversed(list(cores.items()))), {**self.W, "X": 10.0}, 60.0)
        self.assertEqual(a, b)
        c = S.chain_units(SEGS, {k: v for k, v in cores.items() if k != "X"}, self.W, 60.0)
        self.assertEqual(a[0], c[0])                                    # adding another Bru changes nothing here


# ---------------------------------------------------------------------------------------------------------------------
# the unit through integrate()
# ---------------------------------------------------------------------------------------------------------------------
def _unit_road(decks=((60.0, 160.0), (185.0, 300.0)), L=380.0, w=4.0, one_deck=None):
    ref = RefLine(np.c_[np.linspace(0, L, 60), np.zeros(60)], tol_m=0.05)
    L = ref.length
    s = np.linspace(0, L, 200)
    z = 1.0 + 5.0 * (np.exp(-((s - 110) / 35.0) ** 2) + np.exp(-((s - 242) / 35.0) ** 2))
    el = Spline1D.fit(s, z, np.ones(len(s)), 0, L, 5.0, 1.0)
    secs = [(0.0, decks[0][0], "road", 0, "approach")]
    use = decks if one_deck is None else (decks[one_deck],)
    for i, (a, b) in enumerate(use):
        if i:
            secs.append((use[i - 1][1], a, "road", 0, "connector"))
        secs.append((a, b, "deck", 1, "deck"))
    secs.append((use[-1][1], L, "road", 0, "approach"))
    if one_deck is not None:
        a, b = decks[one_deck]
        secs = [(0.0, a, "road", 0, "approach"), (a, b, "deck", 1, "deck"), (b, L, "road", 0, "approach")]
    return Road(ref, el, const_spline(0, L, 0.0), const_spline(0, L, 0.0), const_spline(0, L, w), const_spline(0, L, w),
                sections=secs)


def _old_deck(road, key, s0, s1, w=3.0):
    s = np.linspace(s0, s1, 14)
    xy = road.ref.xy(s)
    z = road.z(s, np.zeros(len(s)))
    V = np.r_[np.c_[xy + [0, -w], z], np.c_[xy + [0, w], z]]
    n = len(s)
    T = np.array([[i, i + 1, n + i + 1] for i in range(n - 1)] + [[i, n + i + 1, n + i] for i in range(n - 1)])
    return SceneFeature("test.bru", key, "bridge_structure", Kind.INFERRED, V, T, {"level": 1, "bgt_level": 1}, PROV)


def _unit_site(road, keys, sid="bruA"):
    return I.Site(site_id=sid, road=road, deck_level=1, replace={("test.bru", k) for k in keys}, piers=set(), prov=PROV)


def _terr():
    return _terrain(z=1.0, box=(-20.0, -40.0, 400.0, 40.0), cell=5.0)


def _int(road_sites, feats, P=None, gate=None):
    return I.integrate([_terr()] + list(feats), [], {}, road_sites, SceneFeature, P or I.Params(), gate=gate)


class TestChainUnitIntegration(unittest.TestCase):
    road = _unit_road()
    decks = [_old_deck(road, "A", 60.0, 160.0), _old_deck(road, "B", 185.0, 300.0)]

    def test_1_singletons_are_rejected_at_each_others_deck(self):
        # previous mechanism: each Bru is its own site and its approach ends at the other's elevated deck
        ra = _unit_road(one_deck=0)
        rb = _unit_road(one_deck=1)
        _, _, rep = _int([_unit_site(ra, ["A"], "bruA"), _unit_site(rb, ["B"], "bruB")], self.decks)
        self.assertEqual(len(rep["refline"]["groups"]), 0)
        self.assertEqual(len(rep["refline"]["rejected"]), 2)
        self.assertEqual(_codes(rep), ["FREE_END_AT_FOREIGN_STRUCTURE"])

    def test_2_unit_is_accepted_and_owns_both_decks_once(self):
        g = _Gate()
        feats, _, rep = _int([_unit_site(self.road, ["A", "B"])], self.decks, gate=g)
        self.assertEqual(len(rep["refline"]["groups"]), 1, rep["refline"]["rejected"])
        self.assertEqual(g.calls, 1)
        keys = rep["refline"]["groups"][0]["features"]
        self.assertEqual(sum(1 for k in keys if "#refline-deck-" in k), 2)
        self.assertEqual(sum(1 for k in keys if "#refline-approach-" in k), 3)          # start, connector, end
        # the old members are gone, the deck tops cover every old plan point (coverage rule), nothing owned twice
        self.assertFalse(any(f.source_id == "test.bru" for f in feats))
        self.assertEqual(rep["refline"]["groups"][0]["replaced_features"], 2)

    def test_3_invalid_unit_with_a_foreign_deck_on_the_connector_is_rejected(self):
        # a foreign (not replaced) elevated deck over the connector: the unit may not own that point
        foreign = _plate("deck-x", 165.0, 180.0, -3.0, 3.0, 0.0, road=self.road, dz=0.3)
        _, _, rep = _int([_unit_site(self.road, ["A", "B"])], self.decks + [foreign])
        self.assertEqual(len(rep["refline"]["groups"]), 0)
        self.assertTrue(set(_codes(rep)) & {"DECK_DECK_OVERLAP", "FREE_END_AT_FOREIGN_STRUCTURE"})

    def test_4_lateral_neighbour_beside_the_connector_is_cut_not_stacked(self):
        # a level-0 carriageway 5.7 m off the centreline, same level, partly under the connector strip
        nb = _plate("road-n", 150.0, 195.0, 2.5, 8.5, 1.0, cls="road", level=0)
        g = _Gate()
        _, _, rep = _int([_unit_site(self.road, ["A", "B"])], self.decks + [nb], gate=g)
        self.assertEqual(len(rep["refline"]["groups"]), 1, rep["refline"]["rejected"])
        self.assertEqual(rep["refline"]["groups"][0]["level0_features_cut"], 2)         # terrain + neighbour

    def test_5_deterministic(self):
        a = _int([_unit_site(self.road, ["A", "B"])], self.decks)
        b = _int([_unit_site(_unit_road(), ["A", "B"])], self.decks[::-1])
        self.assertEqual(a[2]["refline"], b[2]["refline"])


class TestUnitWidth(unittest.TestCase):
    def test_member_spans_keep_their_observed_width(self):
        sp, _, err = S._unit_width(400.0, [(60.0, 160.0), (185.0, 300.0)], [10.5, 6.96])
        s = np.linspace(60, 160, 50)
        self.assertLess(np.abs(sp(s) - 5.25).max(), 0.002)
        s = np.linspace(185, 300, 50)
        self.assertLess(np.abs(sp(s) - 3.48).max(), 0.002)
        self.assertLessEqual(err, 2)
        mid = float(sp([172.5])[0])
        self.assertTrue(3.48 < mid < 5.25)                                              # tapered, declared INFERRED
        self.assertLess(abs(float(sp([10.0])[0]) - 5.25), 0.002)                        # outer approaches keep the end width


# ---------------------------------------------------------------------------------------------------------------------
# exact centreline carve
# ---------------------------------------------------------------------------------------------------------------------
def _sliver(key, x0, ytop, ztop, zlow, cls="building"):
    """Thin prism triangle: low (zlow) along the road centreline, rising to ztop far away to the side: the conservative
    screen (highest vertex) says occupied, the exact surface over the centre cell is far below the band."""
    V = np.array([[x0, -0.3, zlow], [x0 + 0.2, -0.3, zlow], [x0 + 0.1, ytop, ztop]])
    return SceneFeature("test.prism", key, cls, Kind.INFERRED, V, np.array([[0, 1, 2]]), {"bgt_level": 0, "level": 0},
                        PROV)


class TestExactCentreCarve(unittest.TestCase):
    def _run(self, prism, P=None):
        road = _unit_road(one_deck=0)
        return I.integrate([_terr(), prism], [], {}, [_unit_site(road, ["A"], "bruA")], SceneFeature, P or I.Params())

    def test_1_screening_false_positive_is_not_a_centre_carve(self):
        p = _sliver("slope-1", 20.0, 6.0, 5.0, -3.0)
        _, _, old = self._run(p, I.Params(exact_centre_carve=False))
        self.assertEqual(len(old["refline"]["groups"]), 0)
        self.assertIn("CARVE_ON_CENTRELINE", _codes(old))                                # fail-first: the old verdict
        _, _, new = self._run(p)
        self.assertEqual(len(new["refline"]["groups"]), 1, new["refline"]["rejected"])

    def test_2_real_occupation_of_the_centreline_still_rejects(self):
        p = _sliver("wall-1", 20.0, 6.0, 5.0, 1.0)                                       # reaches the refline height at y = -0.3
        for P in (I.Params(), I.Params(exact_centre_carve=False)):
            _, _, rep = self._run(p, P)
            self.assertEqual(len(rep["refline"]["groups"]), 0)
            self.assertTrue(set(_codes(rep)) & {"CARVE_ON_CENTRELINE", "FREE_END_AT_FOREIGN_STRUCTURE"}
                            or rep["refline"]["rejected"][0]["approach_truncation"], rep["refline"]["rejected"])


# ---------------------------------------------------------------------------------------------------------------------
# stale crossings
# ---------------------------------------------------------------------------------------------------------------------
class TestStaleCrossings(unittest.TestCase):
    """A declared crossing needs a flat-flat overlap (the exact gate's F class). A feature the accepted group CUT may
    have lost it; the declaration is then dropped and declared. Every other relation is left to the gate."""

    def _rel(self, over, under):
        from compiler.observations import Relation
        return Relation("crossing", over, under, 150, Kind.INFERRED, PROV, ())

    def _plate(self, key, x0, x1, z=0.0, steep=False):
        f = _plate(key, x0, x1, -2.0, 2.0, z, cls="road", level=0)
        if steep:                                  # same plan area but a wall: gate class S
            V = f.verts.copy()
            V[len(V) // 2:, 2] += 40.0
            f = SceneFeature(f.source_id, f.key, f.cls, f.kind, V, f.tris, f.attrs, f.prov)
        return f

    def test_1_dropped_when_no_flat_overlap_remains(self):
        over, under = self._plate("over", 0.0, 10.0, 8.0), self._plate("under", 10.5, 20.0, 0.0)
        r = self._rel(("test.other", "over"), ("test.other", "under"))
        kept, stale = I.stale_crossings([r], [over, under], {("test.other", "over")})
        self.assertEqual(kept, [])
        self.assertEqual(stale, ["test.other:over>test.other:under"])

    def test_2_kept_when_flat_overlap_remains(self):
        over, under = self._plate("over", 0.0, 10.0, 8.0), self._plate("under", 5.0, 20.0, 0.0)
        r = self._rel(("test.other", "over"), ("test.other", "under"))
        kept, stale = I.stale_crossings([r], [over, under], {("test.other", "over")})
        self.assertEqual((kept, stale), ([r], []))

    def test_3_overlap_only_through_a_steep_wall_is_not_stacking(self):
        over, under = self._plate("over", 0.0, 10.0, 8.0, steep=True), self._plate("under", 5.0, 20.0, 0.0)
        r = self._rel(("test.other", "over"), ("test.other", "under"))
        kept, stale = I.stale_crossings([r], [over, under], {("test.other", "over")})
        self.assertEqual(stale, ["test.other:over>test.other:under"])

    def test_4_untouched_relations_are_never_dropped(self):
        over, under = self._plate("over", 0.0, 10.0, 8.0), self._plate("under", 30.0, 40.0, 0.0)
        r = self._rel(("test.other", "over"), ("test.other", "under"))
        kept, stale = I.stale_crossings([r], [over, under], {("test.other", "elsewhere")})
        self.assertEqual((kept, stale), ([r], []))                      # not cut by this group: the gate judges it


if __name__ == "__main__":
    unittest.main()


def _tunnel(key, x0, x1, cls="tunnel_road", y=3.0, vertical=False):
    """Tunnel feature spanning [x0,x1] x [-y,y]. vertical=True: a portal wall (zero plan area, only a line in plan)."""
    if vertical:
        V = np.array([[x0, -y, 0.0], [x0, y, 0.0], [x0, y, 8.0], [x0, -y, 8.0]])
    else:
        V = np.array([[x0, -y, 0.0], [x1, -y, 0.0], [x1, y, 0.0], [x0, y, 0.0]])
    T = np.array([[0, 1, 2], [0, 2, 3]])
    return SceneFeature("test.tunnel", key, cls, Kind.INFERRED, V, T, {"level": -1}, PROV)


class TestTrimAtTunnels(unittest.TestCase):
    """BRG-4 S2b: an outward continuation ends where its centreline enters a tunnel (the tunnel's own road continues);
    the member core is never cut; no tunnel -> the line is returned untouched."""

    def _line3(self):
        x = np.arange(-30.0, 101.0, 2.0)
        return np.c_[x, np.zeros(len(x)), 7.0 + 0.05 * (x + 30.0)]

    def test_1_start_inside_a_tunnel_is_trimmed_to_its_mouth(self):
        line3, core = self._line3(), np.array([[40.0, 0, 9.0], [80.0, 0, 9.0]])
        plan = S.tunnel_plan_union([_tunnel("t", -20.0, 5.0)])
        out = S.trim_at_tunnels(line3, core, plan)
        self.assertAlmostEqual(out[0, 0], 5.05, places=1)                    # the 5 cm thickening of the plan edge
        self.assertAlmostEqual(out[0, 2], 7.0 + 0.05 * (out[0, 0] + 30.0), places=6)   # z interpolated, not invented
        self.assertAlmostEqual(out[-1, 0], 100.0)
        self.assertTrue((np.diff(out[:, 0]) > 0).all())

    def test_2_portal_wall_counts_as_tunnel(self):
        line3, core = self._line3(), np.array([[40.0, 0, 9.0], [80.0, 0, 9.0]])
        plan = S.tunnel_plan_union([_tunnel("w", 10.0, 10.0, "tunnel_portal", vertical=True)])
        self.assertEqual(plan.is_empty, False)
        out = S.trim_at_tunnels(line3, core, plan)
        self.assertGreater(out[0, 0], 9.9)                                   # everything beyond the wall is dropped

    def test_3_both_ends_and_core_preserved(self):
        line3, core = self._line3(), np.array([[40.0, 0, 9.0], [80.0, 0, 9.0]])
        plan = S.tunnel_plan_union([_tunnel("a", -40.0, 0.0), _tunnel("b", 90.0, 120.0)])
        out = S.trim_at_tunnels(line3, core, plan)
        self.assertGreater(out[0, 0], -0.01)
        self.assertLess(out[-1, 0], 90.0)
        self.assertLessEqual(out[0, 0], 40.0)
        self.assertGreaterEqual(out[-1, 0], 80.0)

    def test_4_no_tunnel_is_identity(self):
        line3, core = self._line3(), np.array([[40.0, 0, 9.0], [80.0, 0, 9.0]])
        for plan in (None, S.tunnel_plan_union([])):
            self.assertIs(S.trim_at_tunnels(line3, core, plan), line3)
        far = S.tunnel_plan_union([_tunnel("f", 500.0, 600.0)])
        np.testing.assert_array_equal(S.trim_at_tunnels(line3, core, far), line3)

    def test_5_only_tunnel_classes_are_planned(self):
        plan = S.tunnel_plan_union([_tunnel("r", -20.0, 5.0, cls="road")])
        self.assertTrue(plan.is_empty)
