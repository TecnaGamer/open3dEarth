"""TERR-3-S1a-1: earthwork envelope (cut/fill cones, 1:10 batter, clearance cap) as an order-independent function of the
contributor set.  Pure functions on synthetic data.  Fail-first (module absent -> red).

S1a-2 conversion (exact verification): B is a PL field (callables -> plgeom.PLField/ConstField); caps take an underside plane;
fixtures whose single open edge encoded the half-plane seam defect (R-TERR3c) are closed platforms now; the three
sampling-API tests (reach_boundary_samples, ds, lipschitz) are replaced by exact equivalents (marked REPLACED)."""
import itertools
import math
import random
import unittest

import numpy as np

from compiler.real.corridor import envelope as E, plgeom as G, xsec
from compiler.real.corridor.platform import Platform


def flat_B(z=0.0):
    return G.ConstField(z)


def seg(i, a, za, b, zb, side=+1, **kw):
    return E.Segment(i, tuple(a), za, tuple(b), zb, side, **kw)


def rect(prefix, x0, y0, x1, y1, z):
    """closed rectangular platform: CCW ring, outward to the right of each edge (side -1).  S1a-3: returns the explicit
    incidence record (Face) and every edge names it."""
    P = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return [seg(f"{prefix}{k}", P[k], float(z), P[(k + 1) % 4], float(z), side=-1, face=prefix) for k in range(4)], E.Face(prefix, P)


class TestEnvelopeBasics(unittest.TestCase):
    def test_reviewer_counterexample_closes_after_escalation(self):
        """R-TERR3 s1: lower edge z=0 at x=0, upper edge z=4 at x=2, ground between; unit slopes conflict, 1:10 walls close it.
        S1a-2: both edges belong to CLOSED platforms (A: x in [-6,0] at 0, B: x in [2,8] at 4); open edge ends are seams."""
        sa, pa = rect("A", -6, -5, 0, 5, 0.0)
        sb, pb = rect("B", 2, -5, 8, 5, 4.0)
        sol = E.solve(sa + sb, [], flat_B(2.0), d_max=8.0, faces=[pa, pb])
        self.assertEqual(sol.no_closure, [])
        self.assertEqual(E.verify(sol, flat_B(2.0)), [])
        sl = {s.id: s for s in sol.segments}
        self.assertEqual(sl["B3"].mf, E.M_W)         # upper edge (B's west edge, x = 2) fill slope escalated
        self.assertEqual(sl["A1"].mc, E.M_W)         # lower edge (A's east edge, x = 0) cut slope escalated
        P = np.array([[x, y] for x in np.linspace(0, 2, 41) for y in np.linspace(-4, 4, 9)])
        F, Cc = E.bounds(sol, P)
        self.assertTrue(np.all(F <= Cc + 1e-9))

    def test_no_closure_names_component_and_fallback(self):
        """Two edges 0.3 m apart with 4 m height difference: 4 > 10 x 0.3: no closure even with 1:10."""
        # S1a-3: A and B bound their own platforms (the other platform edges are not contributors: declared end faces)
        fa, fb = E.Face("PA", [(-6, -5), (0, -5), (0, 5), (-6, 5)]), E.Face("PB", [(0.3, -5), (6.3, -5), (6.3, 5), (0.3, 5)])
        A = seg("A", (0, -5), 0, (0, 5), 0, side=-1, route="r1", face="PA", end_a="PA", end_b="PA")
        B = seg("B", (0.3, 5), 4, (0.3, -5), 4, side=-1, route="r2", face="PB", end_a="PB", end_b="PB")
        far, pf = rect("Z", 100, 0, 110, 6, 2.0)                    # S1a-2: closed platform at ground level
        sol = E.solve([A, B] + far, [], flat_B(2.0), d_max=8.0, faces=[pf, fa, fb])
        self.assertEqual(len(sol.no_closure), 1)
        nc = sol.no_closure[0]
        self.assertEqual(nc.code, "ENVELOPE_NO_CLOSURE")
        self.assertEqual(nc.component, ("A", "B"))
        self.assertEqual(nc.fallback, "legacy_path")
        self.assertIn("conflict", nc.reason)
        # unaffected component keeps its envelope; the failed component is excluded and flagged on evaluation
        H, legacy = E.evaluate(sol, np.array([[0.15, 0.0], [105.0, 3.0]]), flat_B(2.0))
        self.assertTrue(legacy[0])
        self.assertFalse(legacy[1])
        self.assertEqual(float(H[0]), 2.0)           # legacy path reads the baseline

    def test_edge_height_exact_and_clamp_inactive_on_matching_ground(self):
        es, pe = rect("E", 0, -6, 10, 0, 1.0)                       # S1a-3: closed platform (a lone edge is a free end)
        sol = E.solve(es, [], flat_B(1.0), d_max=8.0, faces=[pe])
        self.assertEqual(sol.no_closure, [])
        P = np.array([[5.0, 0.0], [5.0, 4.0], [5.0, 7.9]])
        H, _ = E.evaluate(sol, P, flat_B(1.0))
        self.assertTrue(np.allclose(H, 1.0))

    def test_fill_and_cut_cones(self):
        es, pe = rect("E", 0, -6, 10, 0, 5.0)                       # top edge y = 0 at 5, ground at 0: fill cone 1:1.5
        sol = E.solve(es, [], flat_B(0.0), d_max=8.0, faces=[pe])
        self.assertEqual(sol.no_closure, [])
        H, _ = E.evaluate(sol, np.array([[5.0, 1.0], [5.0, 3.0]]), flat_B(0.0))
        self.assertTrue(all(s.mf == E.M_DEFAULT for s in sol.segments))
        self.assertAlmostEqual(float(H[0]), 5.0 - E.M_DEFAULT * 1.0, places=9)
        self.assertAlmostEqual(float(H[1]), 5.0 - E.M_DEFAULT * 3.0, places=9)

    def test_daylight_escalates_failing_cone_then_closes(self):
        """Edge 100 m above the ground: not even 1:10 daylights inside d_max = 8 (80 m) -> ENVELOPE_NO_CLOSURE."""
        e, pe = rect("E", 0, -6, 10, 0, 100.0)
        sol = E.solve(e, [], flat_B(0.0), d_max=8.0, faces=[pe])
        self.assertEqual(len(sol.no_closure), 1)
        self.assertIn("daylight", sol.no_closure[0].reason)
        e2, p2 = rect("E", 0, -6, 10, 0, 4.0)                       # no escalation (0.67*8 = 5.4 > 4: daylights at 6 m: ok)
        e3, p3 = rect("E", 0, -6, 10, 0, 7.0)                       # 0.67*8 = 5.4 < 7 -> escalate to 1:10 -> ok
        sol3 = E.solve(e3, [], flat_B(0.0), d_max=8.0, faces=[p3])
        self.assertEqual(sol3.no_closure, [])
        self.assertTrue(all(s.mf == E.M_W for s in sol3.segments))
        self.assertTrue(all(s.mf == E.M_DEFAULT for s in E.solve(e2, [], flat_B(0.0), d_max=8.0, faces=[p2]).segments))


class TestOrderIndependence(unittest.TestCase):
    def closed_sets(self, n, seed):
        """S1a-2: random CLOSED platforms (two rectangles) -- isolated random segments have open-end seams and are declared."""
        rng = random.Random(seed)
        for _ in range(n):
            segs, plats = [], []
            for r in range(2):
                x0, y0 = rng.uniform(-12, 4), rng.uniform(-12, 4)
                s, p = rect(f"q{r}_", x0, y0, x0 + rng.uniform(3, 8), y0 + rng.uniform(3, 8), rng.uniform(-1.5, 1.5))
                segs += s; plats.append(p)
            yield segs, plats

    def sets(self, n=12, k=5, seed=11):
        rng = random.Random(seed)
        for _ in range(n):
            segs = []
            for i in range(k):
                a = (rng.uniform(-10, 10), rng.uniform(-10, 10))
                b = (a[0] + rng.uniform(-8, 8), a[1] + rng.uniform(-8, 8))
                if math.dist(a, b) < 1.0:
                    b = (a[0] + 2.0, a[1])
                segs.append(seg(f"s{i}", a, rng.uniform(-3, 3), b, rng.uniform(-3, 3), side=rng.choice((-1, 1))))
            yield segs

    def test_all_permutations_bit_identical_H_and_outcome(self):
        P = np.array([[x, y] for x in np.linspace(-14, 14, 15) for y in np.linspace(-14, 14, 15)])
        B = G.PLField.from_function(lambda Q: 0.1 * Q[:, 0] - 0.05 * Q[:, 1] + 0.7 * np.sin(0.4 * Q[:, 0]), -40, -40, 1.0, 81, 81)
        n_closed = n_nc = 0
        rng = random.Random(1)
        for segs, plats in self.closed_sets(6, 11):
            ref = None
            perms = [segs[:4] + list(p) for p in itertools.permutations(segs[4:])] + [rng.sample(segs, len(segs)) for _ in range(8)]
            for perm in perms:
                sol = E.solve(list(perm), [], B, d_max=8.0, faces=plats)
                H, leg = E.evaluate(sol, P, B)
                key = (H.tobytes(), leg.tobytes(), tuple((n.component, n.reason) for n in sol.no_closure),
                       tuple((s.id, s.mf, s.mc) for s in sol.segments))
                ref = ref or key
                self.assertEqual(key, ref)
            if sol.no_closure:
                n_nc += 1
            else:
                n_closed += 1
                F, Cc = E.bounds(sol, P)
                self.assertTrue(np.all(F <= Cc + 1e-9))
        self.assertGreater(n_closed, 0)

    def test_permutation_through_caps(self):
        sq = [(0, 0), (6, 0), (6, 6), (0, 6)]
        caps = [E.Cap("c1", sq, 3.0, gap=0.5), E.Cap("c2", [(20, 0), (26, 0), (26, 6), (20, 6)], 4.0, gap=0.5)]
        sa, fa = rect("a", -5, -1, -3, 7, 0.0)                       # S1a-3: closed platforms instead of lone edges
        sb, fb = rect("b", 30, -1, 32, 7, 1.0)
        segs = sa + sb
        P = np.array([[x, y] for x in np.linspace(-6, 34, 41) for y in np.linspace(-6, 12, 19)])
        B = flat_B(2.9)
        ref = None
        rng = random.Random(4)
        for sp in [segs] + [rng.sample(segs, len(segs)) for _ in range(5)]:
            for cp in itertools.permutations(caps):
                sol = E.solve(list(sp), list(cp), B, d_max=8.0, faces=[fb, fa])
                H, leg = E.evaluate(sol, P, B)
                key = (H.tobytes(), leg.tobytes())
                ref = ref or key
                self.assertEqual(key, ref)


class TestRandomClosure(unittest.TestCase):
    def test_forty_random_sets_closed_implies_F_le_C_else_declared(self):
        """S1a-3: random CLOSED platform pairs (isolated random segments are free ends under explicit incidence)."""
        gen = TestOrderIndependence().closed_sets(40, 2)
        P = np.array([[x, y] for x in np.linspace(-16, 16, 17) for y in np.linspace(-16, 16, 17)])
        B = flat_B(0.0)
        closed = declared = 0
        for segs, plats in gen:
            sol = E.solve(segs, [], B, d_max=8.0, faces=plats)
            gone = sol.removed_ids()
            if not sol.no_closure:
                closed += 1
            else:
                declared += 1
            # components NOT declared must still satisfy F <= C (the declared ones are excluded from the law)
            F, Cc = E.bounds(sol, P)
            self.assertTrue(np.all(F <= Cc + 1e-9), [n.component for n in sol.no_closure])
        self.assertEqual(closed + declared, 40)
        self.assertGreater(closed, 0)


class TestCapTransition(unittest.TestCase):
    """R-TERR3b finding 1: U must not jump from finite to infinity at the deck outline."""
    SQ = [(0, 0), (10, 0), (10, 10), (0, 10)]

    def test_no_h_jump_across_deck_outline(self):
        cap = E.Cap("c", self.SQ, 2.0, gap=0.5)             # underside 2.0 -> U = 1.5 under the deck
        B = flat_B(3.0)                                               # ground well above the cap
        sol = E.solve([], [cap], B, d_max=8.0)
        self.assertEqual(sol.no_closure, [])
        xs = np.linspace(-9.0, 1.0, 4001)
        P = np.stack([xs, np.full_like(xs, 5.0)], 1)
        H, _ = E.evaluate(sol, P, B)
        step = xs[1] - xs[0]
        self.assertLessEqual(float(np.abs(np.diff(H)).max()), (E.M_W + 1e-9) * step)   # Lipschitz <= wall batter
        self.assertAlmostEqual(float(H[-1]), 1.5, places=9)           # under the deck
        self.assertAlmostEqual(float(H[0]), 3.0, places=9)            # outside reach: baseline untouched

    def test_hard_cap_would_jump_control(self):
        """Control: the rev-2 form (U = +inf outside the outline) jumps by |B - U| = 1.5 m: detector must see it."""
        U = lambda x: 1.5 if 0 <= x <= 10 else np.inf
        h = [min(3.0, U(x)) for x in (-1e-9, 1e-9)]
        self.assertGreater(abs(h[0] - h[1]), 1.4)

    def test_cap_reach_fail_escalates_then_no_closure(self):
        cap = E.Cap("c", self.SQ, 2.0, gap=0.5)
        sol = E.solve([], [cap], flat_B(100.0), d_max=8.0)            # ground 98.5 m above the cap: even 1:10 (80 m in 8 m) cannot rise
        self.assertEqual(len(sol.no_closure), 1)
        self.assertEqual(sol.no_closure[0].component, ("c",))
        self.assertEqual(sol.no_closure[0].fallback, "legacy_path")

    def test_cap_convex_corner_arc_checked_densely(self):
        """A ground bump sits only on the rounded corner of the cap reach (10 m diagonal from the outline corner): edge-midpoint
        checks pass, the dense outline-offset sampling must escalate the cap slope."""
        B = G.PLField.from_function(lambda P: 3.0 + 12.0 * np.exp(-(((P[:, 0] - 15.66) ** 2 + (P[:, 1] - 15.66) ** 2) / 2.0)),
                                    -20, -20, 0.5, 121, 121)
        cap = E.Cap("c", self.SQ, 2.0, gap=0.5)
        sol = E.solve([], [cap], B, d_max=8.0)
        self.assertEqual(sol.caps[0].m_u, E.M_W)
        self.assertEqual(sol.no_closure, [])
        flat = E.solve([], [cap], flat_B(3.0), d_max=8.0)
        self.assertEqual(flat.caps[0].m_u, E.M_DEFAULT if 1.5 + E.M_DEFAULT * 8 >= 3.0 else E.M_W)

    def test_cap_contact_reported(self):
        es, fe = rect("E", -8, 0, -2, 10, 1.0)                        # platform (east edge E1 at x = -2) below U
        cap = E.Cap("c", self.SQ, 2.0, gap=0.5)
        sol = E.solve(es, [cap], flat_B(1.0), d_max=8.0, faces=[fe])
        self.assertEqual(sol.cap_contacts, [])
        e2, f2 = rect("E", -6, 0, -0.1, 10, 2.0)                      # east edge 0.1 m outside the outline, above U = 1.567
        sol2 = E.solve(e2, [cap], flat_B(2.0), d_max=8.0, faces=[f2])
        self.assertIn(("E1", "c"), [c[:2] for c in sol2.cap_contacts])


class TestCurvedReachBoundary(unittest.TestCase):
    """R-TERR3b: sampling only at field-cell crossings misses extrema on a curved reach boundary.
    REPLACED (S1a-2): the dense-sampling tests became exact ones (no sampling API remains); the crossing-only control (the
    rev-2 rule text) moved into this file."""

    def field(self, h=200.0):
        Z = np.zeros((7, 7)); Z[4, 4] = h                           # 6 m TIN cells from -18; node (6, 6) raised
        return G.PLField(-18.0, -18.0, 6.0, Z), np.arange(-18.0, 19.0, 6.0), np.arange(-18.0, 19.0, 6.0)

    @staticmethod
    def crossing_samples(c, r, th0, th1, xs, ys):
        """rev-2 rule text: reach boundary sampled only where it crosses field cell lines (control)."""
        out = []
        for xv in xs:
            if abs(xv - c[0]) <= r:
                a = math.acos((xv - c[0]) / r); out += [a, -a]
        for yv in ys:
            if abs(yv - c[1]) <= r:
                a = math.asin((yv - c[1]) / r); out += [a, math.pi - a]
        th = np.mod(np.array(out), 2 * math.pi)
        th = th[(th >= th0) & (th <= th1)]
        return np.stack([c[0] + r * np.cos(th), c[1] + r * np.sin(th)], 1)

    def test_exact_arc_detects_what_crossing_only_misses(self):
        B, xs, ys = self.field()
        es, fe = rect("r", -5.0, -6.0, -4.0, -5.0, 0.0)               # S1a-3: top edge r2 of a closed platform
        d_max = 8.4
        cone = E.M_DEFAULT * d_max
        lo, hi = G.arc_minmax(B, (-4.0, -5.0), d_max, 0.0, math.pi / 2)
        cross = self.crossing_samples((-4.0, -5.0), d_max, 0.0, math.pi / 2, xs, ys)
        self.assertGreater(hi, cone)                                # exact: ridge above the cut cone
        self.assertLess(float(np.max(B(cross))), cone)              # crossing-only sampling declares it fine (rev-2 text)
        sol = E.solve(es, [], B, d_max=d_max, faces=[fe])
        self.assertEqual({s.id: s.mc for s in sol.segments}["r2"], E.M_W)
        self.assertEqual(sol.no_closure, [])

    def test_arc_minmax_is_exact_on_random_fields(self):
        rng = np.random.default_rng(8)
        for _ in range(20):
            B = G.PLField(-20.0, -20.0, 1.0, rng.normal(size=(41, 41)))
            c = rng.uniform(-5, 5, 2); r = rng.uniform(1, 9); th0 = rng.uniform(0, 6); th1 = th0 + rng.uniform(0.1, 6.2)
            lo, hi = G.arc_minmax(B, c, r, th0, th1)
            th = np.linspace(th0, th1, 200001)
            v = B(c + r * np.stack([np.cos(th), np.sin(th)], 1))
            self.assertLessEqual(lo, float(v.min()) + 1e-12); self.assertGreaterEqual(hi, float(v.max()) - 1e-12)
            self.assertLess(float(v.min()) - lo, 1e-3); self.assertLess(hi - float(v.max()), 1e-3)


class TestContinuity(unittest.TestCase):
    def test_h_continuous_around_curved_polyline(self):
        th = np.linspace(0, math.pi / 2, 9)
        ref = xsec.RefLine(np.stack([40 * np.cos(th), 40 * np.sin(th)], 1), z=np.linspace(0, 3, 9))
        pf = Platform(ref, [(0.0, ref.length, 3.0, 3.0)])           # S1a-3: the ONE snapped platform (edges + face)
        self.assertEqual(pf.problems(), [])
        segs = pf.edge_segments()
        B = G.PLField.from_function(lambda P: 0.3 * np.sin(0.2 * P[:, 0]) + 0.2 * np.cos(0.25 * P[:, 1]), -60, -60, 1.0, 121, 121)
        plats = [pf.face_record().ring]
        sol = E.solve(segs, [], B, d_max=8.0, faces=[pf.face_record()])
        self.assertEqual(E.verify(sol, B), [])
        rng = np.random.default_rng(5)
        P = rng.uniform(-50, 50, (4000, 2))
        d = rng.normal(size=(4000, 2))
        d /= np.linalg.norm(d, axis=1)[:, None]
        eps = 1e-4
        out = ~np.any([G.point_in_poly(P, q) | G.point_in_poly(P + eps * d, q) for q in plats], axis=0)
        H0, _ = E.evaluate(sol, P, B)
        H1, _ = E.evaluate(sol, P + eps * d, B)
        bound = (E.M_W + 1.0) * eps + 1e-9
        self.assertLessEqual(float(np.abs(H1 - H0)[out].max()), bound)
        self.assertEqual(sol.no_closure, [])


if __name__ == "__main__":
    unittest.main()
