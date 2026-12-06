"""BRG-4 stage S1 tests (synthetic, always run): compiler/real/DESIGN_BRG4.md section 1 INV-6 and INV-7, test plans of
handoffs/BRG-4-S0.md section 4 (8 + 7 fixtures).

INV-6 (conformance is ownership-aware, for every bridge group): a level-0 surface vertex that is conformed onto the
bridge edge must not be pushed onto (or through) ANOTHER surface. The edit is a declared conflict
(CONFORM_INTO_FOREIGN / CONFORM_COLLAPSES_STACK) that rejects the group BEFORE the exact gate, never an anonymous gate
failure later. The coincidence distance T is the gate policy's (ownership_exact.Policy), not a new constant.
INV-7 (supports follow their own placement rule): an INFERRED pier whose exact top polygon overlaps the contact region
C (deck parts that touch ground) with positive area loses its premise: withdrawn and declared (pier_under_contact); the
bearing is the minimum underside over the exact footprint (not 5 samples).

Fail-first: the fixtures that the new rules reject/withdraw are accepted/kept by the previous code; pin fixtures compare
against the switches Params(conform_ownership=False) / Params(pier_support_rule=False) (= the previous behaviour).
Run: <venv python> -I -B -m unittest compiler.tests.test_brg4
"""
import unittest

import numpy as np
import shapely

from compiler.observations import Kind, Provenance
from compiler.ownership_exact import Policy
from compiler.real.refline import integrate as I
from compiler.real.refline.core import RefLine, Road, Spline1D, const_spline
from compiler.real.scene import SceneFeature

PROV = Provenance("test.src", "v1", "2026", "2026-12-06", "CC0-1.0", "test", ("test-fixture@1",), ())
T_POLICY = Policy().coincide_mm / 1000.0


def _road(L=200.0, deck=(60.0, 140.0), base=1.0, crest=6.0, w=4.0):
    ref = RefLine(np.c_[np.linspace(0, L, 50), np.zeros(50)], tol_m=0.05)
    L = ref.length
    s = np.linspace(0, L, 120)
    el = Spline1D.fit(s, base + crest * np.exp(-((s - L / 2) / 30.0) ** 2), np.ones(len(s)), 0, L, 5.0, 1.0)
    return Road(ref, el, const_spline(0, L, 0.0), const_spline(0, L, 0.0), const_spline(0, L, w), const_spline(0, L, w),
                sections=[(0.0, deck[0], "road", 0, "a"), (deck[0], deck[1], "deck", 1, "deck"),
                          (deck[1], L, "road", 0, "b")])


def _terrain(z=1.0, box=(-20.0, -30.0, 230.0, 30.0), cell=5.0, key="terrain-1"):
    xs = np.arange(box[0], box[2] + 1e-9, cell)
    ys = np.arange(box[1], box[3] + 1e-9, cell)
    X, Y = np.meshgrid(xs, ys)
    V = np.c_[X.ravel(), Y.ravel(), np.full(X.size, z)]
    n = len(xs)
    T = [[j * n + i, j * n + i + 1, j * n + i + n + 1] for j in range(len(ys) - 1) for i in range(n - 1)] + \
        [[j * n + i, j * n + i + n + 1, j * n + i + n] for j in range(len(ys) - 1) for i in range(n - 1)]
    return SceneFeature("test.terrain", key, "terrain", Kind.INFERRED, V, np.array(T, np.int64),
                        {"bgt_level": 0, "material": "ground"}, PROV)


def _plate(key, x0, x1, y0, y1, z, cls="bridge_structure", level=1, road=None, dz=0.0, source="test.other"):
    """Up-facing quad strip over [x0,x1] x [y0,y1]. z: constant, or with road: the road height at x plus dz."""
    xs = np.linspace(x0, x1, 12)
    zz = np.full(len(xs), float(z)) if road is None else \
        road.z(xs, np.zeros(len(xs))) + dz
    n = len(xs)
    V = np.r_[np.c_[xs, np.full(n, y0), zz], np.c_[xs, np.full(n, y1), zz]]
    T = np.array([[i, i + 1, n + i + 1] for i in range(n - 1)] + [[i, n + i + 1, n + i] for i in range(n - 1)])
    return SceneFeature(source, key, cls, Kind.INFERRED, V, T, {"bgt_level": level, "level": level}, PROV)


def _site(road, piers=()):
    return I.Site(site_id="s1", road=road, deck_level=1, replace=set(), piers=set(piers), prov=PROV)


class _Gate:
    """Records calls; the exact gate is not needed for the preflight rules (it is the thing they must precede)."""
    def __init__(self):
        self.calls = 0

    def __call__(self, win):
        self.calls += 1
        return {"status": "OK", "errors": []}


def _run(extra, P=None, road=None, terrain=None, piers=(), gate=None):
    P = P if P is not None else I.Params()
    return I.integrate([terrain or _terrain()] + list(extra), [], {}, [_site(road or _road(), piers)], SceneFeature, P,
                       gate=gate)


def _codes(rep):
    return sorted({c["code"] for r in rep["refline"]["rejected"] for c in r.get("conflicts", [])})


def _old_inv6():
    return I.Params(conform_ownership=False)


def _same_features(a, b, test):
    test.assertEqual([f.key for f in a], [f.key for f in b])
    for fa, fb in zip(a, b):
        test.assertTrue(np.array_equal(fa.verts, fb.verts) and np.array_equal(fa.tris, fb.tris), fa.key)


# ---------------------------------------------------------------------------------------------------------------------
# INV-6
# ---------------------------------------------------------------------------------------------------------------------
class TestConformOwnership(unittest.TestCase):
    road = _road()
    # a foreign surface hugging the approach outer edge (t = +4) at the edge height, 0.05 m outside it
    deck = _plate("deck-2", 46.0, 58.0, 4.05, 10.0, 0.0, road=road)
    portal = _plate("portal-1#floor", 46.0, 58.0, 4.05, 10.0, 0.0, cls="tunnel_portal", level=0, road=road)

    def test_1_conform_into_foreign_deck(self):
        g = _Gate()
        feats, _, rep = _run([self.deck], gate=g)
        self.assertEqual(len(rep["refline"]["groups"]), 0, "terrain was conformed onto a foreign deck and accepted")
        self.assertEqual(_codes(rep), ["CONFORM_INTO_FOREIGN"])
        c = rep["refline"]["rejected"][0]["conflicts"][0]
        self.assertEqual((c["feature"], c["with"]), ("test.terrain:terrain-1", "test.other:deck-2"))
        self.assertEqual(g.calls, 0, "the declared rule must precede the exact gate")
        self.assertTrue(any(f.key == "terrain-1" and "refline_cut_mm2" not in f.attrs for f in feats))   # M2-c kept
        # previous behaviour (fail-first comparator): accepted and the gate is reached
        g2 = _Gate()
        _, _, ro = _run([self.deck], _old_inv6(), gate=g2)
        self.assertEqual(len(ro["refline"]["groups"]), 1)
        self.assertEqual(g2.calls, 1)

    def test_2_conform_into_portal_floor(self):
        _, _, rep = _run([self.portal])
        self.assertEqual(len(rep["refline"]["groups"]), 0)
        self.assertEqual(_codes(rep), ["CONFORM_INTO_FOREIGN"])
        self.assertEqual(rep["refline"]["rejected"][0]["conflicts"][0]["with"], "test.other:portal-1#floor")
        _, _, ro = _run([self.portal], _old_inv6())
        self.assertEqual(len(ro["refline"]["groups"]), 1)

    def test_3_conform_collapses_stack(self):
        # two level-0 surfaces stacked 0.3 m apart in plan (different roads of one carriageway pair), both conformed
        # onto the same edge: after the edit they coincide
        b = _plate("road-b", 40.0, 60.0, 3.0, 10.0, 1.3, cls="road", level=0)
        _, _, rep = _run([b])
        self.assertEqual(len(rep["refline"]["groups"]), 0)
        self.assertEqual(_codes(rep), ["CONFORM_COLLAPSES_STACK"])
        owners = {(c["feature"], c["with"]) for c in rep["refline"]["rejected"][0]["conflicts"]}
        self.assertEqual(owners, {("test.terrain:terrain-1", "test.other:road-b"),
                                  ("test.other:road-b", "test.terrain:terrain-1")})
        _, _, ro = _run([b], _old_inv6())
        self.assertEqual(len(ro["refline"]["groups"]), 1)

    def test_4_unique_owner_conformed_as_before(self):
        a, _, ra = _run([])
        b, _, rb = _run([], _old_inv6())
        self.assertEqual(len(ra["refline"]["groups"]), 1, ra["refline"]["rejected"])
        self.assertGreater(ra["refline"]["groups"][0]["conformed_vertices"], 0)
        self.assertEqual(ra["refline"]["groups"], rb["refline"]["groups"])
        _same_features(a, b, self)

    def test_5_adjacent_corner_not_competing(self):
        # two level-0 features that only SHARE a canonical corner (their border crosses the strip edge): adjacent
        t1 = _terrain(box=(-20.0, -30.0, 50.0, 30.0), key="terrain-1")
        t2 = _terrain(box=(50.0, -30.0, 230.0, 30.0), key="terrain-2")
        a, _, ra = I.integrate([t1, t2], [], {}, [_site(_road())], SceneFeature, I.Params())
        b, _, rb = I.integrate([t1, t2], [], {}, [_site(_road())], SceneFeature, _old_inv6())
        self.assertEqual(len(ra["refline"]["groups"]), 1, ra["refline"]["rejected"])
        self.assertEqual(ra["refline"]["groups"], rb["refline"]["groups"])
        _same_features(a, b, self)

    def test_6_band_limits_use_the_gate_policy_T(self):
        self.assertAlmostEqual(I.Params().coincide_m, T_POLICY)                 # read from the policy, not a new constant
        flat = _road(crest=0.0)
        low = _terrain(z=0.0)
        delta = lambda d: _plate("deck-d", 10.0, 50.0, 4.0002, 10.0, 1.0 + d)   # flat approach z = 1.0

        def run(d, P=None):
            return _run([delta(d)], P, road=flat, terrain=low)
        _, _, inside = run(T_POLICY - 0.001)
        self.assertEqual(len(inside["refline"]["groups"]), 0)
        self.assertEqual(_codes(inside), ["CONFORM_INTO_FOREIGN"])
        _, _, outside = run(T_POLICY + 0.001)
        self.assertEqual(len(outside["refline"]["groups"]), 1, outside["refline"]["rejected"])
        # the boundary moves with the policy value (no private constant)
        _, _, moved = run(T_POLICY - 0.001, I.Params(coincide_m=0.02))
        self.assertEqual(len(moved["refline"]["groups"]), 1)

    def test_7_invalid_pushed_through_is_never_accepted(self):
        # terrain at 0, bridge edge at 1.0, a foreign deck at 0.5 in between: the edit crosses it (stack flips)
        flat = _road(crest=0.0)
        mid = _plate("deck-mid", 10.0, 50.0, 4.0002, 10.0, 0.5)
        _, _, rep = _run([mid], road=flat, terrain=_terrain(z=0.0))
        self.assertEqual(len(rep["refline"]["groups"]), 0)
        self.assertIn("CONFORM_INTO_FOREIGN", _codes(rep))

    def test_8_deterministic_and_stable_order(self):
        for extra in ([self.deck], [self.deck, self.portal], [_plate("road-b", 40.0, 60.0, 3.0, 10.0, 1.3, cls="road",
                                                                      level=0)]):
            a = _run(extra)
            b = _run(extra[::-1])
            self.assertEqual(a[2]["refline"], b[2]["refline"])
        r = _run([self.deck, self.portal])[2]["refline"]["rejected"][0]
        self.assertEqual(r["conflicts"], I._sorted_register(r["conflicts"]))
        self.assertEqual(r["conflict_codes"], {"CONFORM_INTO_FOREIGN": len(r["conflicts"])})
        self.assertIn("CONFORM_INTO_FOREIGN", r["rules"]["evaluated"])
        self.assertIn("GATE_WINDOW", r["rules"]["skipped"])


# ---------------------------------------------------------------------------------------------------------------------
# INV-7
# ---------------------------------------------------------------------------------------------------------------------
def _ring_pier(key, ring, z0, z1, kind=Kind.INFERRED):
    """Convex prism over a ccw ring of (x, y) points: top fan up, bottom fan down, side walls."""
    n = len(ring)
    ring = np.asarray(ring, float)
    V = np.r_[np.c_[ring, np.full(n, z0)], np.c_[ring, np.full(n, z1)]]
    T = [[n, n + i, n + i + 1] for i in range(1, n - 1)] + [[0, i + 1, i] for i in range(1, n - 1)]
    for i in range(n):
        j = (i + 1) % n
        T += [[i, j, n + j], [i, n + j, n + i]]
    return SceneFeature("test.pier", key, "bridge_pier", kind, V, np.array(T, np.int64), {"bgt_level": 0}, PROV)


def _box_pier(key, x0, x1, y0, y1, z0, z1, kind=Kind.INFERRED):
    return _ring_pier(key, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1, kind)


def _mound(road, x0=98.4, x1=99.6):
    """A ground patch 0.1 m under the deck: no slab fits there, so the deck touches ground (contact region C inside the
    deck section, flanked by slab on both sides)."""
    zc = float(road.z(np.array([0.5 * (x0 + x1)]), np.array([0.0]))[0]) - 0.1
    return _plate("mound-1", x0, x1, -3.0, 3.0, zc, cls="terrain", level=0, source="test.mound")


def _contact_bounds(road, extra):
    P = I.Params()
    ground = I.SurfaceIndex([(f.verts, f.tris) for f in [_terrain()] + extra], (-30, -40, 240, 40))
    M = I.mesh_group(_site(road), ground, I.SurfaceIndex([], (0, 0, 1, 1)), P, None)
    parts = [q for q in shapely.get_parts(M["C"]) if q.bounds[0] > 60.0 and q.bounds[2] < 140.0]   # inside the deck
    return M, parts[0].bounds if parts else None


def _piers_run(piers, road=None, extra=(), P=None, terrain=None):
    road = road or _road()
    feats, _, rep = _run(list(extra) + list(piers), P, road=road, terrain=terrain,
                         piers=[(p.source_id, p.key) for p in piers])
    return feats, rep


def _pier_top(feats, key):
    f = [x for x in feats if x.key == key]
    return float(f[0].verts[:, 2].max()) if f else None


class TestPierSupportRule(unittest.TestCase):
    @property
    def OLD(self):
        return I.Params(pier_support_rule=False)

    def test_1_pier_half_under_contact_withdrawn(self):
        road = _road()
        m = _mound(road)
        M, b = _contact_bounds(road, [m])
        self.assertGreater(M["C"].area, 0)
        self.assertTrue(b is not None and len(M["slab_runs"]) == 2)                  # contact flanked by slab
        # top vertices cluster on the slab side: the previous 5 samples (vertices + their mean) all bear on slab
        ring = [(92, -1), (93, -1), (94, -1), (95, -1), (105, -1), (105, 1), (95, 1), (94, 1), (93, 1), (92, 1)]
        p = _ring_pier("p1", ring, 1.0, 5.0)
        self.assertGreater(float(shapely.area(shapely.intersection(shapely.Polygon(ring), M["C"]))), 1.0)
        feats, rep = _piers_run([p], road, [m])
        g = rep["refline"]["groups"]
        self.assertEqual(len(g), 1, rep["refline"]["rejected"])
        self.assertEqual(g[0]["piers"], {"replanned": 0, "dropped": {"pier_under_contact": 1}})
        self.assertIsNone(_pier_top(feats, "p1"))                                   # removed from the output
        # previous behaviour: kept (5-sample bearing)
        fo, ro = _piers_run([p], road, [m], self.OLD)
        self.assertEqual(ro["refline"]["groups"][0]["piers"]["replanned"], 1)
        self.assertIsNotNone(_pier_top(fo, "p1"))

    def test_2_pier_fully_under_slab_unchanged(self):
        p = _box_pier("p1", 98.0, 102.0, -1.0, 1.0, 1.0, 5.0)
        fa, ra = _piers_run([p])
        fb, rb = _piers_run([p], P=self.OLD)
        self.assertEqual(ra["refline"]["groups"][0]["piers"], {"replanned": 1, "dropped": {}})
        self.assertEqual(ra["refline"]["groups"], rb["refline"]["groups"])
        self.assertEqual(_pier_top(fa, "p1"), _pier_top(fb, "p1"))
        self.assertEqual(_pier_top(fa, "p1"), 5.921)               # pinned: floor_mm(underside) - pier_gap (measured)
        _same_features(fa, fb, self)

    def test_3_exact_min_underside_bears_the_lowest_point(self):
        # sag road: the lowest underside is a mesh vertex of the slab (s = 100) between the pier's sample points
        road = _road(base=7.0, crest=-6.0)
        ter = _terrain(z=-5.0)
        p = _box_pier("p1", 96.0, 110.0, -1.0, 1.0, -5.0, -1.0)
        feats, rep = _piers_run([p], road, terrain=ter)
        g = rep["refline"]["groups"]
        self.assertEqual(len(g), 1, rep["refline"]["rejected"])
        self.assertEqual(g[0]["piers"]["replanned"], 1)
        und = I.SurfaceIndex([(f.verts, f.tris) for f in feats if f.cls == "bridge_structure"], (-30, -40, 240, 40),
                             facing=-1)
        # exact minimum underside over the pier footprint: polygon vertices, mesh vertices inside, edge crossings
        fp = shapely.box(96.0, -1.0, 110.0, 1.0)
        pts = [np.array(c) for c in fp.exterior.coords[:-1]]
        for q in und.P.reshape(-1, 3):
            if fp.contains(shapely.Point(q[0], q[1])):
                pts.append(q[:2])
        pts += [np.array([100.0, 0.0]), np.array([100.0, 1.0]), np.array([100.0, -1.0])]
        zmin = float(np.nanmin(und.bottom(np.array(pts))))
        top = _pier_top(feats, "p1")
        self.assertLessEqual(top, np.floor(zmin * 1000.0) / 1000.0 - 0.051 + 1e-9, "pier pokes through the slab")
        old, ro = _piers_run([p], road, terrain=ter, P=self.OLD)
        self.assertGreater(_pier_top(old, "p1"), top + 0.02)                          # fail-first: 5 samples miss the dip

    def test_4_touching_only_along_an_edge_is_not_withdrawn(self):
        road = _road()
        m = _mound(road)
        M, b = _contact_bounds(road, [m])
        x_edge = float(b[0])                                                         # exact start of C
        p = _box_pier("p1", x_edge - 4.0, x_edge, -1.0, 1.0, 1.0, 5.0)
        self.assertLess(float(shapely.area(shapely.intersection(shapely.box(x_edge - 4.0, -1.0, x_edge, 1.0), M["C"]))),
                        1e-9)
        feats, rep = _piers_run([p], road, [m])
        g = rep["refline"]["groups"]
        self.assertEqual(len(g), 1, rep["refline"]["rejected"])
        self.assertEqual(g[0]["piers"], {"replanned": 1, "dropped": {}})

    def test_5_existing_drop_codes_unchanged(self):
        none = _box_pier("p-none", 98.0, 102.0, 10.0, 12.0, 1.0, 5.0)                 # beside the deck: no underside
        short = _box_pier("p-short", 98.0, 102.0, -1.0, 1.0, 5.6, 6.4)                # head - base < 0.5
        for P in (I.Params(), self.OLD):
            _, rep = _piers_run([none, short], P=P)
            self.assertEqual(rep["refline"]["groups"][0]["piers"]["dropped"],
                             {"pier_no_refline_underside": 1, "pier_too_short_under_refline": 1})

    def test_6_invalid_foreign_or_observed_pier_is_left_alone(self):
        road = _road()
        m = _mound(road)
        ring = [(92, -1), (93, -1), (94, -1), (95, -1), (105, -1), (105, 1), (95, 1), (94, 1), (93, 1), (92, 1)]
        foreign = _ring_pier("p-foreign", ring, 1.0, 5.0)
        feats, _, rep = _run([m, foreign], road=road)                              # NOT in site.piers
        f = [x for x in feats if x.key == "p-foreign"][0]
        self.assertTrue(np.array_equal(f.verts, foreign.verts))
        for r in rep["refline"]["groups"]:
            self.assertNotIn("pier_under_contact", r["piers"]["dropped"])
        obs = _ring_pier("p-obs", ring, 1.0, 5.0, kind=Kind.OBSERVED)                # premise only holds for INFERRED
        _, rep2 = _piers_run([obs], road, [m])
        for r in rep2["refline"]["groups"]:
            self.assertNotIn("pier_under_contact", r["piers"]["dropped"])

    def test_7_regression_no_contact_identical_to_previous(self):
        ps = [_box_pier(f"p{i}", 70.0 + 10 * i - 1, 70.0 + 10 * i + 1, -1.0, 1.0, 1.0, 3.0 + 0.1 * i) for i in range(5)]
        fa, ra = _piers_run(ps)
        fb, rb = _piers_run(ps, P=self.OLD)
        self.assertEqual(ra["refline"]["groups"], rb["refline"]["groups"])
        self.assertEqual(ra["refline"]["groups"][0]["piers"]["replanned"] + sum(
            ra["refline"]["groups"][0]["piers"]["dropped"].values()), 5)
        _same_features(fa, fb, self)


if __name__ == "__main__":
    unittest.main()
