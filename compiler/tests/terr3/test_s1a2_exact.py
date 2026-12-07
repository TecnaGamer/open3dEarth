"""TERR-3-S1a-2: exact / conservative corridor verification (root-cause redesign after R-TERR3c, CHANGES-REQUIRED on fe325ba).

Every R-TERR3c LOCAL-MEASURED counterexample is a test here, plus the five mutation survivors it listed.  Written BEFORE the
redesign; red against fe325ba (this file does not import there, and the defects themselves are reproduced numerically on the
fe325ba code by the red harness recorded in handoffs/TERR-3-S1a-2-final.md).  Synthetic data only, pure functions.

Contract under test (compiler/real/corridor/DESIGN_VERIFY.md): the baseline B is a piecewise-linear field (PLField: node grid,
fixed SW-NE diagonal); every check is evaluated by enumerating candidate extrema (vertices, edge crossings, closed-form
stationary points, triangle-overlap polygons); there is no sampling-density parameter anywhere.
"""
import itertools
import math
import random
import unittest

import numpy as np

from compiler.real.corridor import envelope as E, plgeom as G, xsec, width as W, displacement as D
from compiler.tests.terr3 import common as C


# --------------------------------------------------------------------------------------------------- helpers
def seg(i, a, za, b, zb, side=+1, **kw):
    return E.Segment(i, (float(a[0]), float(a[1])), float(za), (float(b[0]), float(b[1])), float(zb), side, **kw)


def rect(prefix, x0, y0, x1, y1, z):
    """Closed rectangular platform (CCW ring, outward = right of each edge => side -1); z scalar or z(x, y).
    S1a-3: returns the explicit incidence record (Face) instead of a bare ring; every edge names it."""
    zf = z if callable(z) else (lambda x, y, zz=float(z): zz)
    P = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    segs = [seg(f"{prefix}{k}", P[k], zf(*P[k]), P[(k + 1) % 4], zf(*P[(k + 1) % 4]), side=-1, face=prefix) for k in range(4)]
    return segs, E.Face(prefix, P)


def node_field(x0, y0, nx, ny, nodes=None, base=0.0, h=1.0):
    Z = np.full((ny, nx), float(base))
    for (x, y), v in (nodes or {}).items():
        Z[int(round((y - y0) / h)), int(round((x - x0) / h))] = v
    return G.PLField(x0, y0, h, Z)


def jump(sol, B, p, n, eps=1e-7):
    p = np.asarray(p, float); n = np.asarray(n, float) / np.linalg.norm(n)
    H, _ = E.evaluate(sol, np.array([p + eps * n, p - eps * n]), B)
    return abs(float(H[0] - H[1]))


def run_inferred(s0, s1, wl, wr):
    return W.WidthRun(s0, s1, wl, wr, "default_lanes", "INFERRED", True, ("-",), [])


# ------------------------------------------------------------------------------------------- pair conflict
class TestPairConflictExact(unittest.TestCase):
    def test_collinear_1km_join_conflict_is_found(self):
        """R-TERR3c: collinear 1 km segments meeting at one endpoint, 0.1 mm height step at the join: F > C there.  fe325ba's
        ternary search evaluates an interior point and returned 'no conflict'.  S1a-3: the two edges are the top edges of
        two adjacent closed platforms (explicit incidence); the step is snapped to the lattice (9.92e-5 m) and still found."""
        s1 = seg("s1", (0, 0), 0.0, (1000, 0), 0.0001)
        s2 = seg("s2", (1000, 0), 0.0, (2000, 0), 0.0)
        self.assertAlmostEqual(E.pair_margin(s1, s2), 1e-4, places=12)
        self.assertAlmostEqual(E.pair_margin(s1, s2, E.M_W), 1e-4, places=12)     # fe325ba at 1:10: -1.9e-5, missed
        self.assertTrue(E.pair_conflicts(s1, s2))
        self.assertTrue(E.pair_conflicts(s1, s2, mf_i=E.M_W, mc_j=E.M_W))
        a, fa = rect("A", 0, -6, 1000, 0, lambda x, y: 1e-4 * x / 1000.0)
        b, fb = rect("B", 1000, -6, 2000, 0, 0.0)
        sol = E.solve(a + b, [], G.ConstField(0.0), d_max=8.0, faces=[fa, fb])
        comp = [n for n in sol.no_closure if "A2" in n.component]
        self.assertTrue(comp and "B2" in comp[0].component and "conflict" in comp[0].reason)

    def test_short_segments_corner_maximum(self):
        """2 m segments, maximum at a box corner (shared vertex, 0.1 mm step)."""
        s1 = seg("s1", (0, 0), 1.0, (2, 0), 1.0001)
        s2 = seg("s2", (2, 0), 1.0, (2, 2), 1.0)
        self.assertAlmostEqual(E.pair_margin(s1, s2), 1e-4, places=12)
        self.assertTrue(E.pair_conflicts(s1, s2))

    def test_exact_margin_dominates_dense_grid(self):
        rng = random.Random(4)
        for _ in range(150):
            a = (rng.uniform(-5, 5), rng.uniform(-5, 5)); b = (a[0] + rng.uniform(-4, 4) + 0.3, a[1] + rng.uniform(-4, 4))
            c = (rng.uniform(-5, 5), rng.uniform(-5, 5)); d = (c[0] + rng.uniform(-4, 4), c[1] + rng.uniform(-4, 4) + 0.3)
            si = seg("i", a, rng.uniform(-3, 3), b, rng.uniform(-3, 3)); sj = seg("j", c, rng.uniform(-3, 3), d, rng.uniform(-3, 3))
            m = rng.choice((0.67, 10.0, 0.2))
            ex = E.pair_margin(si, sj, m)
            u = np.linspace(0, 1, 101)[:, None]; v = np.linspace(0, 1, 101)[None, :]
            qi = np.array(si.a) + u[..., None] * (np.array(si.b) - np.array(si.a))
            qj = np.array(sj.a) + v[..., None] * (np.array(sj.b) - np.array(sj.a))
            g = (si.za + u * (si.zb - si.za)) - (sj.za + v * (sj.zb - sj.za)) - m * np.linalg.norm(qi - qj, axis=-1)
            self.assertGreaterEqual(ex, float(g.max()) - 1e-12)
            lip = abs(si.zb - si.za) + abs(sj.zb - sj.za) + m * (math.dist(si.a, si.b) + math.dist(sj.a, sj.b))
            self.assertLessEqual(ex - float(g.max()), lip / 100.0 + 1e-12)

    def test_facing_away_disjoint_domains_do_not_conflict(self):
        """R-TERR3c: two edges 0.30 m apart facing AWAY from each other (disjoint active half-planes) were both sent to
        fallback by fe325ba.  The pair test is restricted to points active for both contributors."""
        P = E.Face("P", [(0, -5), (0.3, -5), (0.3, 5), (0, 5)])
        A = seg("A", (0, 5), 0.0, (0, -5), 0.0, side=-1, face="P", end_a="P", end_b="P")       # outward -x
        B = seg("B", (0.3, -5), 4.0, (0.3, 5), 4.0, side=-1, face="P", end_a="P", end_b="P")    # outward +x
        self.assertFalse(E.pair_conflicts(A, B, d_max=8.0))
        self.assertFalse(E.pair_conflicts(B, A, d_max=8.0))
        sol = E.solve([A, B], [], G.ConstField(2.0), d_max=8.0, faces=[P])
        self.assertFalse(any("conflict" in n.reason for n in sol.no_closure))

    def test_spatial_prefilter_equals_bruteforce(self):
        rng = random.Random(9)
        segs = []
        for k in range(60):
            a = (rng.uniform(-200, 200), rng.uniform(-200, 200))
            b = (a[0] + rng.uniform(-6, 6) + 0.5, a[1] + rng.uniform(-6, 6))
            segs.append(seg(f"s{k:02d}", a, rng.uniform(-6, 6), b, rng.uniform(-6, 6), side=rng.choice((-1, 1))))
        segs = [E._q(s) for s in segs]
        cand = E.pair_candidates(segs, 8.0)
        self.assertLess(len(cand), len(segs) * (len(segs) + 1) // 2)
        brute = {(i, j) for i in range(len(segs)) for j in range(len(segs))
                 if E.pair_conflicts(segs[i], segs[j], d_max=8.0)}
        fast = {(i, j) for (p, q) in cand for (i, j) in ((p, q), (q, p)) if E.pair_conflicts(segs[i], segs[j], d_max=8.0)}
        self.assertEqual(fast, brute)


# --------------------------------------------------------------------------------------------- seams/daylight
class TestSeamsExact(unittest.TestCase):
    def test_single_edge_extension_seam_not_accepted(self):
        """R-TERR3c: a single level 1 m edge over flat 0 m ground left a 0.665 m jump across the extension of its edge line,
        0.5 m past the endpoint, with no closure failure.  Now the seam is verified: no jump survives (it is declared)."""
        f = E.Face("F", [(0, -3), (10, -3), (10, 0), (0, 0)])
        B = G.ConstField(0.0)
        for kw, why in (({}, "free_end"), ({"end_a": "F", "end_b": "F"}, "daylight")):     # S1a-3: free end / declared end
            e = seg("E", (0, 0), 1.0, (10, 0), 1.0, side=+1, face="F", **kw)
            sol = E.solve([e], [], B, d_max=8.0, faces=[f])
            self.assertLessEqual(jump(sol, B, (10.5, 0.0), (0, 1)), 1e-5)
            self.assertLessEqual(jump(sol, B, (-0.5, 0.0), (0, 1)), 1e-5)
            self.assertIn("E", sol.removed_ids())
            self.assertIn(why, sol.no_closure[0].reason)

    def test_closed_rectangle_closes_and_is_continuous(self):
        segs, P = rect("r", 0, -6, 10, 0, 1.0)
        B = G.ConstField(0.0)
        sol = E.solve(segs, [], B, d_max=8.0, faces=[P])
        self.assertEqual(sol.no_closure, [])
        self.assertEqual(E.verify(sol, B), [])
        for p, n in (((10.5, 0.0), (0, 1)), ((-0.5, 0.0), (0, 1)), ((10.0, 0.5), (1, 0)), ((10.0, -6.5), (1, 0)),
                     ((5.0, 8.0), (0, 1)), ((18.0, -3.0), (1, 0)), ((10 + 8 / math.sqrt(2), 8 / math.sqrt(2)), (1, 1))):
            self.assertLessEqual(jump(sol, B, p, n), 1e-5, p)
        H, _ = E.evaluate(sol, np.array([[5.0, 1.0]]), B)
        self.assertAlmostEqual(float(H[0]), 1.0 - E.M_DEFAULT, places=12)

    def test_offset_line_ridge_between_samples(self):
        """R-TERR3c: node ridge between 5 cm samples on the reach line (fe325ba saw 5.31375 m < 5.36 m cone, accepted, 0.09 m
        jump at reach).  Exact PL maximum = 5.45 > 5.36: the cut slope escalates and the reach is continuous."""
        B = node_field(-20, -20, 51, 41, {(5.0, 8.0): 5.45})                 # S1a-3: field covers the closed platform's reach
        segs, f = rect("r", 0.025, -6.0, 10.025, 0.0, 0.0)                 # S1a-3: the edge is the top of a closed platform
        sol = E.solve(segs, [], B, d_max=8.0, faces=[f])
        self.assertEqual(sol.no_closure, [])
        self.assertEqual({s.id: s.mc for s in sol.segments}["r2"], E.M_W)
        self.assertLessEqual(jump(sol, B, (5.0, 8.0), (0, 1)), 1e-5)

    def test_daylight_is_exact_no_margin_either_way(self):
        """Mutation survivor (daylight margin): strict and exact. 1 mm above the cut cone at reach escalates; 1 mm below does
        not (no hidden margin)."""
        cone = E.M_DEFAULT * 8.0
        for dz, expect in ((+0.001, E.M_W), (-0.001, E.M_DEFAULT)):
            B = node_field(-20, -20, 51, 41, {(5.0, 8.0): cone + dz})
            segs, f = rect("r", 0.0, -6.0, 10.0, 0.0, 0.0)
            sol = E.solve(segs, [], B, d_max=8.0, faces=[f])
            self.assertEqual({s.id: s.mc for s in sol.segments}["r2"], expect, dz)

    def test_end_arc_ridge_exact(self):
        """Curved reach boundary (end arc) through a raised TIN cell: cell-line crossings see 0, the exact arc maximum sees
        the ridge at the diagonal crossing; the cut slope escalates."""
        h = 6.0
        Z = np.zeros((7, 7)); Z[4, 4] = 200.0                      # node (6, 6) on a 6 m grid from -18
        B = G.PLField(-18.0, -18.0, h, Z)
        segs, f = rect("r", -5.0, -6.0, -4.0, -5.0, 0.0)                    # S1a-3: top edge r2 of a closed platform
        d_max = 8.4
        lo, hi = G.arc_minmax(B, (-4.0, -5.0), d_max, 0.0, math.pi / 2)
        self.assertGreater(hi, E.M_DEFAULT * d_max)
        dense = np.linspace(0, math.pi / 2, 20001)
        P = np.stack([-4.0 + d_max * np.cos(dense), -5.0 + d_max * np.sin(dense)], 1)
        self.assertGreaterEqual(hi, float(B(P).max()) - 1e-12)
        sol = E.solve(segs, [], B, d_max=d_max, faces=[f])
        self.assertEqual({s.id: s.mc for s in sol.segments}["r2"], E.M_W)
        self.assertEqual(sol.no_closure, [])

    def test_no_sampling_parameters(self):
        import inspect
        for fn in (E.solve, D.decide):
            ps = set(inspect.signature(fn).parameters)
            self.assertFalse(ps & {"ds", "s_step", "t_step", "lipschitz", "reg_step"}, fn.__name__)


# --------------------------------------------------------------------------------------------------- caps
class TestCapExact(unittest.TestCase):
    SQ = [(0, 0), (10, 0), (10, 10), (0, 10)]

    def test_reach_residual_1mm_is_not_accepted(self):
        """R-TERR3c: fe325ba accepted a 1 mm residual under TOL_Z at the cap reach boundary -> 1 mm jump when the cap drops.
        Now strict: the cap escalates (or is declared) and H is continuous across every reach-polygon edge."""
        cap = E.Cap("c", self.SQ, 2.0, gap=0.5)
        B = G.ConstField(0.5 + 2.0 - 0.5 - 0.5 + E.M_DEFAULT * 8.0 + 0.001)       # U(d=8) + 1 mm
        sol = E.solve([], [cap], B, d_max=8.0)
        self.assertEqual(sol.no_closure, [])
        self.assertEqual(sol.caps[0].m_u, E.M_W)
        K = E.cap_reach_polygon(sol.caps[0], 8.0)
        for k in range(len(K)):
            a, b = np.array(K[k]), np.array(K[(k + 1) % len(K)])
            t = b - a
            self.assertLessEqual(jump(sol, B, 0.5 * (a + b), (t[1], -t[0])), 1e-6)

    def test_L_outline_sloped_underside_continuous_and_orientation_free(self):
        """R-TERR3c: nearest-outline-point U switched across the notch bisector of an L outline (0.50 m jump) and reversing the
        ring changed the value at the tie.  U is now the inf-convolution min_q (z_u(q) - gap + m_u |p - q|): m_u-Lipschitz."""
        L = [(0, 0), (20, 0), (20, 10), (10, 10), (10, 20), (0, 20)]
        cap = E.Cap("c", L, (5.0, 0.1, 0.05), gap=0.5)
        rng = np.random.default_rng(1)
        P = rng.uniform(-10, 30, (3000, 2))
        dP = rng.normal(size=P.shape); dP *= 1e-3 / np.linalg.norm(dP, axis=1)[:, None]
        U0 = E.cap_U(cap, P); U1 = E.cap_U(cap, P + dP)
        self.assertLessEqual(float(np.max(np.abs(U1 - U0))), cap.m_u * 1e-3 + 1e-9)
        a = np.linspace(0.01, 8, 400)
        for sgn in (1, -1):
            p = np.stack([10 + a + 1e-7, 10 + a - 1e-7], 1); q = np.stack([10 + a - 1e-7, 10 + a + 1e-7], 1)
            self.assertLessEqual(float(np.max(np.abs(E.cap_U(cap, p) - E.cap_U(cap, q)))), 1e-6)
        for ring in (L[::-1], L[3:] + L[:3], (L[2:] + L[:2])[::-1]):
            self.assertTrue(np.array_equal(E.cap_U(E.Cap("c", ring, (5.0, 0.1, 0.05), gap=0.5), P), U0))

    def test_long_edge_crossing_low_cap_reports_contact(self):
        """R-TERR3c: a long platform edge crossing a low cap returned no contact (endpoint-only check) while H at its midpoint
        dropped from 4.0 to 1.5.  The contact depth is now the exact maximum of z_edge - U along the edge."""
        cap = E.Cap("c", self.SQ, 2.0, gap=0.5)
        segs, f = rect("E", -20, 4, 30, 5, 4.0)                               # S1a-3: top edge E2 of a closed strip
        sol = E.solve(segs, [cap], G.ConstField(4.0), d_max=8.0, faces=[f])
        con = [c for c in sol.cap_contacts if c[:2] == ("E2", "c")]
        self.assertEqual(len(con), 1)
        self.assertAlmostEqual(con[0][2], 2.5, places=9)

    def test_cap_reach_ridge_between_samples(self):
        """R-TERR3c: the same ridge construction on the cap reach left a 0.09 m cap jump.  Exact: escalate."""
        sq = [(0.025, 0), (10.025, 0), (10.025, 10), (0.025, 10)]
        cap = E.Cap("c", sq, 2.0, gap=0.5)
        u_reach = 1.5 + E.M_DEFAULT * 8.0
        B = node_field(-20, -20, 51, 51, {(5.0, 18.0): u_reach + 0.09})
        sol = E.solve([], [cap], B, d_max=8.0)
        self.assertEqual(sol.caps[0].m_u, E.M_W)

    def test_sloped_underside_reach_exact(self):
        """R-TERR3c: fe325ba's optional cap margin omitted underside variation along the outline.  With a sloped underside
        and flat ground between min and max of U on the reach boundary, the exact check escalates."""
        cap = E.Cap("c", self.SQ, (2.0, 0.3, 0.0), gap=0.5)
        Ks = np.array(E.cap_reach_polygon(cap, 8.0))
        Ub = E.cap_U(cap, Ks)
        B = G.ConstField(float(Ub.min()) + 0.01)
        self.assertLess(float(Ub.min()) + 0.01, float(Ub.max()))
        self.assertEqual(E.solve([], [cap], B, d_max=8.0).caps[0].m_u, E.M_W)

    def test_V_underside_minimum_between_samples(self):
        """R-TERR3c cap-margin finding, reproduced: a V-shaped PL underside (min at x = 5.025, between fe325ba's 5 cm reach
        samples) under flat ground 6.88: fe325ba accepted it (margin on or off) and left a 0.02 m jump.  A PL underside is
        delivered as one planar cap per face; the exact check escalates both."""
        caps = [E.Cap("c1", [(0, 0), (5.025, 0), (5.025, 10), (0, 10)], (12.05, -2.0, 0.0), gap=0.5),
                E.Cap("c2", [(5.025, 0), (10, 0), (10, 10), (5.025, 10)], (-8.05, 2.0, 0.0), gap=0.5)]
        B = G.ConstField(6.88)
        sol = E.solve([], caps, B, d_max=8.0)
        self.assertEqual([c.m_u for c in sol.caps], [E.M_W, E.M_W])
        self.assertLessEqual(jump(sol, B, (5.025, 18.0), (0, 1)), 1e-6)


# ------------------------------------------------------------------------------------------ fallback ownership
class TestFallbackOwnership(unittest.TestCase):
    SQ = [(0, 0), (10, 0), (10, 10), (0, 10)]

    def test_failed_cap_takes_overlapping_segments_no_edited_height_in_fallback(self):
        """R-TERR3c: a failed cap overlapping a surviving segment returned legacy=True with H = 101 m over B = 100 m."""
        cap = E.Cap("c", self.SQ, 2.0, gap=0.5)
        segs, P = rect("p", -10, 0, -2, 10, 101.0)
        B = G.ConstField(100.0)
        sol = E.solve(segs, [cap], B, d_max=8.0, faces=[P])
        self.assertIn("c", sol.removed_ids())
        probe = np.array([[-1.0, 5.0], [-1.0, -1.0], [-5.0, 11.0], [-11.0, 5.0], [4.0, 4.0]])
        H, leg = E.evaluate(sol, probe, B)
        self.assertTrue(np.all(H[leg] == 100.0))
        self.assertTrue(leg[0])
        nc = [n for n in sol.no_closure if "c" in n.component][0]
        self.assertTrue(nc.owner)
        self.assertEqual(nc.fallback, "legacy_path")

    def test_two_failing_segments_sharing_vertex_are_one_component(self):
        f = E.Face("F", [(0, 0), (10, 0), (10, 10), (0, 10)])
        a = seg("a", (0, 0), 100.0, (10, 0), 100.0, side=-1, face="F", end_a="F")
        b = seg("b", (10, 0), 100.0, (10, 10), 100.0, side=-1, face="F", end_b="F")
        sol = E.solve([a, b], [], G.ConstField(0.0), d_max=8.0, faces=[f])
        self.assertEqual([n.component for n in sol.no_closure], [("a", "b")])

    def test_fallback_area_reads_baseline_everywhere(self):
        rng = np.random.default_rng(3)
        B = G.PLField.from_function(lambda Q: 0.3 * np.sin(0.3 * Q[:, 0]) + 0.2 * np.cos(0.2 * Q[:, 1]), -60, -60, 1.0, 121, 121)
        segs = rect("a", -10, -3, 10, 3, 1.0)[0] + rect("b", -10, 3.5, 10, 9, 8.0)[0]
        plats = [rect("a", -10, -3, 10, 3, 1.0)[1], rect("b", -10, 3.5, 10, 9, 8.0)[1]]
        sol = E.solve(segs, [], B, d_max=8.0, faces=plats)
        self.assertTrue(sol.no_closure)
        P = rng.uniform(-25, 25, (5000, 2))
        H, leg = E.evaluate(sol, P, B)
        self.assertTrue(leg.any())
        self.assertTrue(np.array_equal(H[leg], B(P[leg])))
        self.assertEqual(E.verify(sol, B), [])
        gone = [x for x in sol.segments if x.id in sol.removed_ids()]          # a platform with a fallback edge is legacy:
        self.assertLess(len(sol.live_faces), 2)                                  # it no longer exempts seams (S1a-3: by
        for fid in sol.live_faces:                                               # explicit incidence, not ring tolerance)
            self.assertFalse(any(x.face == fid for x in gone))


# ------------------------------------------------------------------------------- random closed configurations
class TestRandomClosedSets(unittest.TestCase):
    """Mutation survivor (forced fallback): a solver that declares everything must fail here (closed sets exist and are
    certified), and every declared set must read the baseline in its fallback area."""

    def gen(self, n, seed):
        rng = random.Random(seed)
        Bf = lambda Q: 0.6 * np.sin(0.21 * Q[:, 0]) + 0.5 * np.cos(0.17 * Q[:, 1]) + 0.02 * Q[:, 0]
        B = G.PLField.from_function(Bf, -70, -70, 1.0, 141, 141)
        for _ in range(n):
            segs, plats = [], []
            for k in range(rng.choice((1, 2, 3))):
                x0, y0 = rng.uniform(-25, 15), rng.uniform(-25, 15)
                x1, y1 = x0 + rng.uniform(3, 10), y0 + rng.uniform(3, 10)
                zc = float(Bf(np.array([[0.5 * (x0 + x1), 0.5 * (y0 + y1)]]))[0]) + rng.uniform(-1.5, 1.5)
                gx, gy = rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05)
                s, p = rect(f"r{k}_", x0, y0, x1, y1, lambda x, y: zc + gx * (x - x0) + gy * (y - y0))
                segs += s; plats.append(p)
            yield segs, plats, B

    def test_closed_certified_declared_read_baseline_and_permutation_free(self):
        closed = 0
        rng = random.Random(7)
        Pr = np.random.default_rng(2).uniform(-40, 35, (3000, 2))
        dP = np.random.default_rng(3).normal(size=Pr.shape); dP *= 1e-5 / np.linalg.norm(dP, axis=1)[:, None]
        for segs, plats, B in self.gen(14, 5):
            sol = E.solve(segs, [], B, d_max=8.0, faces=plats)
            closed += not sol.no_closure
            self.assertEqual(E.verify(sol, B), [])
            H, leg = E.evaluate(sol, Pr, B)
            self.assertTrue(np.array_equal(H[leg], B(Pr[leg])))
            F, Cc = E.bounds(sol, Pr)
            self.assertTrue(np.all(F <= Cc + 1e-9))
            outside = ~np.any([G.point_in_poly(Pr, p.ring) | G.point_in_poly(Pr + dP, p.ring) for p in plats], axis=0)
            H1, _ = E.evaluate(sol, Pr + dP, B)
            self.assertLessEqual(float(np.max(np.abs(H1 - H)[outside])), (E.M_W + 1.0) * 1e-5 + 1e-9)
            key = None
            for _ in range(4):
                perm = segs[:]; rng.shuffle(perm)
                s2 = E.solve(perm, [], B, d_max=8.0, faces=plats[::-1])
                H2, l2 = E.evaluate(s2, Pr, B)
                k2 = (H2.tobytes(), l2.tobytes(), tuple((n.component, n.reason) for n in s2.no_closure),
                      tuple((s.id, s.mf, s.mc) for s in s2.segments))
                key = key or k2
                self.assertEqual(k2, key)
        self.assertGreaterEqual(closed, 4)


# ------------------------------------------------------------------------------------------ displacement D_g
class TestDisplacementExact(unittest.TestCase):
    def test_ridge_between_longitudinal_samples(self):
        """R-TERR3c: 0.310 m node between longitudinal samples: fe325ba reported 0.2945 m and SUPPORTED."""
        B = node_field(-10, -2, 21, 48, {(1.0, 20.0): 0.31})
        ref = xsec.RefLine([(0, 0.05), (0, 40.05)], z=[0.0, 0.0])
        r = D.decide(ref, [run_inferred(0.0, 40.0, 3.25, 3.25)], B)[0]
        self.assertAlmostEqual(r.d_g, 0.31, places=9)
        self.assertEqual(r.outcome, "WIDTH_UNSUPPORTED")

    def test_bump_inside_outer_mitre(self):
        """R-TERR3c: right-angle strip, 0.310 m bump inside the outer mitre: fe325ba's normal rows omit it (D_g = 0)."""
        B = node_field(-10, -10, 41, 41, {(22.0, -2.0): 0.31})
        ref = xsec.RefLine([(0, 0), (20, 0), (20, 20)], z=[0.0, 0.0, 0.0])
        r = D.decide(ref, [run_inferred(0.0, 40.0, 3.25, 3.25)], B)[0]
        self.assertAlmostEqual(r.d_g, 0.31, places=9)
        self.assertEqual(r.outcome, "WIDTH_UNSUPPORTED")
        self.assertEqual(r.worst_side, "right")

    def test_support_is_per_side(self):
        """R-TERR3c: observed ground on one side plus the centreline passed the run-wide support fraction."""
        Z = np.zeros((41, 21)); Z[:, :10] = np.nan                     # nodes x <= -1 void
        B = G.PLField(-10.0, 0.0, 1.0, Z)
        ref = xsec.RefLine([(0, 0), (0, 40)], z=[0.0, 0.0])
        r = D.decide(ref, [run_inferred(0.0, 40.0, 3.25, 3.25)], B)[0]
        self.assertEqual(r.outcome, "WIDTH_UNSUPPORTED")
        self.assertEqual(r.reason, "NO_OBSERVED_SUPPORT")
        self.assertEqual(r.support["left"], 0.0)
        self.assertAlmostEqual(r.support["right"], 1.0, places=12)

    def test_interval_partition_cannot_change_promotion(self):
        """R-TERR3c: an 8 m Dekkebredde record over the first 0.05 m kept the geometry but shifted the sample grid; both runs
        then passed (0.29605 m).  Exact: the maximum over the union is partition-invariant."""
        B = node_field(-10, -2, 21, 15, {(1.0, 1.0): 0.31})
        ref = xsec.RefLine([(0, 0), (0, 10)], z=[0.0, 0.0])
        for recs in ([], [W.Record("d", "nvdb_838_dekke_upper_bound", 0.0, 0.05, total=8.0)]):
            runs = W.resolve_width(recs, lanes=2, length=10.0)
            dec = D.decide(ref, runs, B)
            self.assertAlmostEqual(max(d.d_g for d in dec), 0.31, places=9)
            self.assertTrue(any(d.outcome == "WIDTH_UNSUPPORTED" for d in dec))

    def test_crossfall_counts_in_D_g(self):
        """Mutation survivor (crossfall ignored in D_g): flat ground, crossfall -0.1 outward at 3.25 m -> exactly 0.325."""
        ref = xsec.RefLine([(0, 0), (0, 40)], z=[0.0, 0.0], cross_l=[-0.1, -0.1], cross_r=[-0.1, -0.1])
        r = D.decide(ref, [run_inferred(0.0, 40.0, 3.25, 3.25)], node_field(-10, -2, 21, 45))[0]
        self.assertAlmostEqual(r.d_g, 0.325, delta=2.0 ** -18)     # S1a-3: the edge height -0.325 is snapped (<= 2^-18 m)
        self.assertEqual(r.outcome, "WIDTH_UNSUPPORTED")

    def test_strip_edge_value_exact(self):
        """Mutation survivor (edge samples dropped): the S0 4.6 m strip fails ONLY at its edge: D_g = 0.475 exactly, at |t| = 2.3."""
        xs, ys, Z = C.make_dtm(w_true=4.0, slope=1.0)
        B = G.PLField(xs[0], ys[0], 1.0, Z)
        ref = xsec.RefLine([(0, 0), (0, 40)], z=[0.0, 0.0])
        r = D.decide(ref, [run_inferred(0.0, 40.0, 2.3, 2.3)], B)[0]
        # S1a-3: 2.3 m is not dyadic; the half width is snapped once (+3.05e-6 m), slope 1 -> D_g moves by the same amount
        self.assertAlmostEqual(r.d_g, 0.475, delta=2.0 ** -17)
        self.assertAlmostEqual(abs(r.worst_t), 2.3, delta=2.0 ** -17)
        self.assertEqual(r.outcome, "WIDTH_UNSUPPORTED")


# ------------------------------------------------------------------------------------------------ width resolver
class TestWidthResolverContract(unittest.TestCase):
    R = W.Record

    def test_same_id_conflict_is_order_independent_and_registered(self):
        a = self.R("x", "nvdb_838_kjorebane", 0, 100, total=6.0, accuracy=0.1)
        b = self.R("x", "nvdb_838_kjorebane", 0, 100, total=7.0, accuracy=0.1)
        o1 = W.resolve_width([a, b], lanes=2, length=100.0)
        o2 = W.resolve_width([b, a], lanes=2, length=100.0)
        k = lambda out: [(r.s0, r.s1, r.wl, r.wr, r.source, r.record_ids) for r in out]
        self.assertEqual(k(o1), k(o2))
        self.assertTrue(any(e["code"] == "WIDTH_RECORD_ID_CONFLICT" for r in o1 for e in r.register))
        self.assertEqual(o1[0].evidence, "INFERRED")

    def test_identical_duplicates_collapse(self):
        a = self.R("x", "nvdb_838_kjorebane", 0, 100, total=6.0)
        out = W.resolve_width([a, a], lanes=2, length=100.0)
        self.assertEqual((out[0].wl, out[0].wr, out[0].register), (3.0, 3.0, []))

    def test_side_swap_with_equal_totals_is_a_disagreement(self):
        recs = [self.R("a", "nvdb_838_kjorebane", 0, 100, left=1.0, right=5.0, accuracy=0.1),
                self.R("b", "nvdb_838_kjorebane", 0, 100, left=5.0, right=1.0, accuracy=0.2)]
        out = W.resolve_width(recs, lanes=2, length=100.0)
        sides = sorted(e["side"] for e in out[0].register if e["code"] == "OBSERVED_WIDTH_DISAGREEMENT")
        self.assertEqual(sides, ["left", "right"])

    def test_disagreement_is_station_scoped(self):
        recs = [self.R("a", "nvdb_838_kjorebane", 0, 100, total=6.0, accuracy=0.1),
                self.R("b", "nvdb_583_kjorebane", 40, 60, total=8.0)]
        out = W.resolve_width(recs, lanes=2, length=100.0)
        self.assertEqual([(r.s0, r.s1) for r in out], [(0.0, 100.0)])
        ent = [e for e in out[0].register if e["code"] == "OBSERVED_WIDTH_DISAGREEMENT"]
        self.assertTrue(ent)
        self.assertEqual({(e["s0"], e["s1"]) for e in ent}, {(40.0, 60.0)})

    def test_partial_side_records(self):
        o = W.resolve_width([self.R("a", "nvdb_838_kjorebane", 0, 10, total=8.0, left=3.0)], lanes=2, length=10.0)[0]
        self.assertEqual((o.wl, o.wr), (3.0, 5.0))
        o = W.resolve_width([self.R("a", "nvdb_838_kjorebane", 0, 10, total=8.0, right=5.0)], lanes=2, length=10.0)[0]
        self.assertEqual((o.wl, o.wr), (3.0, 5.0))
        o = W.resolve_width([self.R("a", "nvdb_838_kjorebane", 0, 10, left=2.0)], lanes=2, length=10.0)[0]
        self.assertEqual((o.wl, o.wr), (2.0, 3.25))
        self.assertEqual(o.side_evidence, ("OBSERVED", "INFERRED"))
        self.assertTrue(o.needs_displacement_check)
        self.assertEqual(o.side_needs, (False, True))
        with self.assertRaises(ValueError):
            self.R("a", "nvdb_838_kjorebane", 0, 10, total=8.0, left=3.0, right=3.0)

    def test_route_direction_normalisation(self):
        o = W.resolve_width([self.R("a", "nvdb_838_kjorebane", 0, 10, left=2.0, right=4.0, reversed=True)], lanes=2, length=10.0)[0]
        self.assertEqual((o.wl, o.wr), (4.0, 2.0))

    def test_derived_and_rank5_need_displacement(self):
        """Mutation survivor (rank-5 exemption) and rank-3 evidence labelling: only OBSERVED widths are exempt."""
        for src, ev, need in (("osm_width", "DERIVED", True), ("nvdb_bredde_bru", "DERIVED", True),
                              ("bgt_outline", "OBSERVED", False), ("nvdb_583_kjorebane", "OBSERVED", False)):
            # S1a-3: explicit sides (a total-only record is a symmetric split, INFERRED placement: see test_s1a3_kernel)
            o = W.resolve_width([self.R("a", src, 0, 10, left=3.5, right=3.5)], lanes=2, length=10.0)[0]
            self.assertEqual((o.evidence, o.needs_displacement_check), (ev, need), src)

    def test_asymmetric_upper_bounds_per_side(self):
        recs = [self.R("a", "nvdb_838_dekke_upper_bound", 0, 10, left=2.0, right=6.0),
                self.R("b", "nvdb_838_dekke_upper_bound", 0, 10, left=6.0, right=3.0)]
        o = W.resolve_width(recs, lanes=2, length=10.0)[0]
        self.assertEqual((o.wl, o.wr), (2.0, 3.0))

    def test_permutation_invariance_full(self):
        recs = [self.R("a", "nvdb_838_kjorebane", 0, 60, total=6.0, accuracy=0.2),
                self.R("b", "nvdb_838_kjorebane", 40, 100, left=3.0, right=4.0, accuracy=0.1),
                self.R("c", "nvdb_583_kjorebane", 0, 100, total=5.0),
                self.R("d", "nvdb_838_dekke_upper_bound", 0, 100, total=9.0),
                self.R("e", "osm_width", 30, 70, left=2.0)]
        ref = None
        for perm in itertools.permutations(recs):
            out = W.resolve_width(list(perm), lanes=2, length=100.0)
            key = [(o.s0, o.s1, o.wl, o.wr, o.source, o.record_ids, tuple(map(lambda e: tuple(sorted(e.items())), o.register)))
                   for o in out]
            ref = ref or key
            self.assertEqual(key, ref)


if __name__ == "__main__":
    unittest.main()
