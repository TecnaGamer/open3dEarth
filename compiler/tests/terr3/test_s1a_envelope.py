"""TERR-3-S1a-1: earthwork envelope (cut/fill cones, 1:10 batter, clearance cap) as an order-independent function of the
contributor set.  Pure functions on synthetic data.  Fail-first (module absent -> red)."""
import itertools
import math
import random
import unittest

import numpy as np

from compiler.real.corridor import envelope as E, xsec


def flat_B(z=0.0):
    return lambda P: np.full(len(P), float(z))


def seg(i, a, za, b, zb, side=+1, **kw):
    return E.Segment(i, tuple(a), za, tuple(b), zb, side, **kw)


class TestEnvelopeBasics(unittest.TestCase):
    def test_reviewer_counterexample_closes_after_escalation(self):
        """R-TERR3 s1: lower edge z=0 at x=0, upper edge z=4 at x=2, ground between; unit slopes conflict, 1:10 walls close it."""
        A = seg("A", (0, -5), 0, (0, 5), 0, side=-1)    # outward = away from upper
        Bs = seg("B", (2, -5), 4, (2, 5), 4, side=+1)
        # make both faces point at each other (between the edges is the shared side zone)
        A = seg("A", (0, -5), 0, (0, 5), 0, side=-1)
        Bs = seg("B", (2, 5), 4, (2, -5), 4, side=-1)
        sol = E.solve([A, Bs], [], flat_B(2.0), d_max=8.0)
        self.assertEqual(sol.no_closure, [])
        sl = {s.id: s for s in sol.segments}
        self.assertEqual(sl["B"].mf, E.M_W)          # upper edge fill slope escalated
        self.assertEqual(sl["A"].mc, E.M_W)          # lower edge cut slope escalated
        P = np.array([[x, y] for x in np.linspace(0, 2, 41) for y in np.linspace(-4, 4, 9)])
        F, Cc = E.bounds(sol, P)
        self.assertTrue(np.all(F <= Cc + 1e-9))

    def test_no_closure_names_component_and_fallback(self):
        """Two edges 0.3 m apart with 4 m height difference: 4 > 10 x 0.3: no closure even with 1:10."""
        A = seg("A", (0, -5), 0, (0, 5), 0, side=-1, route="r1")
        B = seg("B", (0.3, 5), 4, (0.3, -5), 4, side=-1, route="r2")
        far = seg("Z", (100, 0), 0, (110, 0), 0, side=+1, route="r9")
        sol = E.solve([A, B, far], [], flat_B(2.0), d_max=8.0)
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
        e = seg("E", (0, 0), 1.0, (10, 0), 1.0, side=+1)
        sol = E.solve([e], [], flat_B(1.0), d_max=8.0)
        P = np.array([[5.0, 0.0], [5.0, 4.0], [5.0, 7.9]])
        H, _ = E.evaluate(sol, P, flat_B(1.0))
        self.assertTrue(np.allclose(H, 1.0))

    def test_fill_and_cut_cones(self):
        e = seg("E", (0, 0), 5.0, (10, 0), 5.0, side=+1)            # edge at 5, ground at 0: fill cone 1:1.5 rises to 5 - 0.67 d
        sol = E.solve([e], [], flat_B(0.0), d_max=8.0)
        H, _ = E.evaluate(sol, np.array([[5.0, 1.0], [5.0, 3.0]]), flat_B(0.0))
        self.assertEqual(sol.segments[0].mf, E.M_DEFAULT)
        self.assertAlmostEqual(float(H[0]), 5.0 - E.M_DEFAULT * 1.0, places=9)
        self.assertAlmostEqual(float(H[1]), 5.0 - E.M_DEFAULT * 3.0, places=9)

    def test_daylight_escalates_failing_cone_then_closes(self):
        """Edge 100 m above the ground: not even 1:10 daylights inside d_max = 8 (80 m) -> ENVELOPE_NO_CLOSURE."""
        e = seg("E", (0, 0), 100.0, (10, 0), 100.0, side=+1)
        sol = E.solve([e], [], flat_B(0.0), d_max=8.0)
        self.assertEqual(len(sol.no_closure), 1)
        self.assertIn("daylight", sol.no_closure[0].reason)
        e2 = seg("E", (0, 0), 4.0, (10, 0), 4.0, side=+1)           # needs escalation (0.67*8 = 5.4 > 4: daylights at 6 m: ok)
        e3 = seg("E", (0, 0), 7.0, (10, 0), 7.0, side=+1)           # 0.67*8 = 5.4 < 7 -> escalate to 1:10 -> ok
        sol3 = E.solve([e3], [], flat_B(0.0), d_max=8.0)
        self.assertEqual(sol3.no_closure, [])
        self.assertEqual(sol3.segments[0].mf, E.M_W)
        self.assertEqual(E.solve([e2], [], flat_B(0.0), d_max=8.0).segments[0].mf, E.M_DEFAULT)


class TestOrderIndependence(unittest.TestCase):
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
        B = lambda Q: 0.1 * Q[:, 0] - 0.05 * Q[:, 1] + 0.7 * np.sin(0.4 * Q[:, 0])
        n_closed = n_nc = 0
        for segs in self.sets(n=5, k=4):
            ref = None
            for perm in itertools.permutations(segs):
                sol = E.solve(list(perm), [], B, d_max=8.0)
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
        caps = [E.Cap("c1", sq, lambda p: 3.0, gap=0.5), E.Cap("c2", [(20, 0), (26, 0), (26, 6), (20, 6)], lambda p: 4.0, gap=0.5)]
        segs = [seg("a", (-3, -1), 0.0, (-3, 7), 0.0, side=+1), seg("b", (30, -1), 1.0, (30, 7), 1.0, side=-1)]
        P = np.array([[x, y] for x in np.linspace(-6, 34, 41) for y in np.linspace(-6, 12, 19)])
        B = flat_B(2.9)
        ref = None
        for sp in itertools.permutations(segs):
            for cp in itertools.permutations(caps):
                sol = E.solve(list(sp), list(cp), B, d_max=8.0)
                H, leg = E.evaluate(sol, P, B)
                key = (H.tobytes(), leg.tobytes())
                ref = ref or key
                self.assertEqual(key, ref)


class TestRandomClosure(unittest.TestCase):
    def test_forty_random_sets_closed_implies_F_le_C_else_declared(self):
        gen = TestOrderIndependence().sets(n=40, k=5, seed=2)
        P = np.array([[x, y] for x in np.linspace(-16, 16, 17) for y in np.linspace(-16, 16, 17)])
        B = flat_B(0.0)
        closed = declared = 0
        for segs in gen:
            sol = E.solve(segs, [], B, d_max=8.0)
            gone = sol.removed_ids()
            if not sol.no_closure:
                closed += 1
            else:
                declared += 1
            # components NOT declared must still satisfy F <= C (the declared ones are excluded from the law)
            F, Cc = E.bounds(sol, P)
            self.assertTrue(np.all(F <= Cc + 1e-9), [n.component for n in sol.no_closure])
        self.assertEqual(closed + declared, 40)


class TestCapTransition(unittest.TestCase):
    """R-TERR3b finding 1: U must not jump from finite to infinity at the deck outline."""
    SQ = [(0, 0), (10, 0), (10, 10), (0, 10)]

    def test_no_h_jump_across_deck_outline(self):
        cap = E.Cap("c", self.SQ, lambda p: 2.0, gap=0.5)             # underside 2.0 -> U = 1.5 under the deck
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
        cap = E.Cap("c", self.SQ, lambda p: 2.0, gap=0.5)
        sol = E.solve([], [cap], flat_B(100.0), d_max=8.0)            # ground 98.5 m above the cap: even 1:10 (80 m in 8 m) cannot rise
        self.assertEqual(len(sol.no_closure), 1)
        self.assertEqual(sol.no_closure[0].component, ("c",))
        self.assertEqual(sol.no_closure[0].fallback, "legacy_path")

    def test_cap_convex_corner_arc_checked_densely(self):
        """A ground bump sits only on the rounded corner of the cap reach (10 m diagonal from the outline corner): edge-midpoint
        checks pass, the dense outline-offset sampling must escalate the cap slope."""
        def B(P):
            return 3.0 + 12.0 * np.exp(-(((P[:, 0] - 15.66) ** 2 + (P[:, 1] - 15.66) ** 2) / 2.0))
        cap = E.Cap("c", self.SQ, lambda p: 2.0, gap=0.5)
        sol = E.solve([], [cap], B, d_max=8.0)
        self.assertEqual(sol.caps[0].m_u, E.M_W)
        self.assertEqual(sol.no_closure, [])
        flat = E.solve([], [cap], flat_B(3.0), d_max=8.0)
        self.assertEqual(flat.caps[0].m_u, E.M_DEFAULT if 1.5 + E.M_DEFAULT * 8 >= 3.0 else E.M_W)

    def test_cap_contact_reported(self):
        e = seg("E", (-2, 0), 1.0, (-2, 10), 1.0, side=-1)            # platform edge below U
        cap = E.Cap("c", self.SQ, lambda p: 2.0, gap=0.5)
        sol = E.solve([e], [cap], flat_B(1.0), d_max=8.0)
        self.assertEqual(sol.cap_contacts, [])
        e2 = seg("E", (-0.1, 0), 2.0, (-0.1, 10), 2.0, side=-1)      # 0.1 m outside the outline, above U = 1.5 + 0.067
        self.assertEqual(E.solve([e2], [cap], flat_B(2.0), d_max=8.0).cap_contacts[0][:2], ("E", "c"))


class TestCurvedReachBoundary(unittest.TestCase):
    """R-TERR3b: sampling only at field-cell crossings misses extrema on a curved reach boundary."""

    def field(self):
        # 6 m cells; one raised node produces a bilinear ridge between boundary crossings
        xs = np.arange(-18.0, 19.0, 6.0)
        ys = np.arange(-18.0, 19.0, 6.0)
        Z = np.zeros((len(ys), len(xs)))
        Z[np.searchsorted(ys, 6.0), np.searchsorted(xs, 6.0)] = 1000.0
        def B(P):
            i = np.clip(((P[:, 0] - xs[0]) // 6.0).astype(int), 0, len(xs) - 2)
            j = np.clip(((P[:, 1] - ys[0]) // 6.0).astype(int), 0, len(ys) - 2)
            u = (P[:, 0] - xs[i]) / 6.0
            v = (P[:, 1] - ys[j]) / 6.0
            return (Z[j, i] * (1 - u) * (1 - v) + Z[j, i + 1] * u * (1 - v) + Z[j + 1, i] * (1 - u) * v + Z[j + 1, i + 1] * u * v)
        return B, xs, ys

    def test_dense_sampling_detects_what_crossing_only_misses(self):
        """Arc cuts the corner of the cell whose far node is raised: B = h x y / 36 is 0 at BOTH cell-line crossings and peaks
        between them (interior extremum on the curved boundary)."""
        B, xs, ys = self.field()
        e = seg("E", (-5.0, -5.0), 0.0, (-4.0, -5.0), 0.0, side=+1)
        d_max = 8.4
        cone = E.M_DEFAULT * d_max
        dense = E.reach_boundary_samples(e, d_max, ds=0.02)
        cross = E.crossing_samples(e, d_max, xs, ys)
        self.assertGreater(float(np.max(B(dense))), cone)       # cone does not daylight: ridge above the cut cone
        self.assertLess(float(np.max(B(cross))), cone)          # crossing-only sampling declares it fine (the rev-2 text)
        sol = E.solve([e], [], B, d_max=d_max, ds=0.02)
        self.assertEqual(sol.segments[0].mc, E.M_W)             # dense daylight check escalated the failing cut slope
        self.assertEqual(sol.no_closure, [])

    def test_reach_boundary_samples_lie_on_boundary(self):
        e = seg("E", (0, 0), 0.0, (10, 0), 0.0, side=+1)
        P = E.reach_boundary_samples(e, 5.0, ds=0.05)
        d = E.dist_to_segment(P, e)
        self.assertTrue(np.allclose(d, 5.0, atol=1e-6))
        self.assertTrue(np.all(P[:, 1] >= -1e-9))                   # outward half-plane only
        self.assertGreater(len(P), 300)

    def test_lipschitz_margin_option_is_conservative(self):
        B, xs, ys = self.field()
        e = seg("E", (-0.5, 0.0), 0.0, (0.5, 0.0), 0.0, side=+1)
        s0 = E.solve([e], [], B, d_max=8.4, ds=0.5)
        s1 = E.solve([e], [], B, d_max=8.4, ds=0.5, lipschitz=1.0)
        self.assertGreaterEqual(s1.segments[0].mc, s0.segments[0].mc)


class TestContinuity(unittest.TestCase):
    def test_h_continuous_around_curved_polyline(self):
        th = np.linspace(0, math.pi / 2, 9)
        ref = xsec.RefLine(np.stack([40 * np.cos(th), 40 * np.sin(th)], 1), z=np.linspace(0, 3, 9))
        segs = ref.edge_segments(+1, lambda s: 3.0, prefix="L") + ref.edge_segments(-1, lambda s: 3.0, prefix="R")
        B = lambda P: 0.3 * np.sin(0.2 * P[:, 0]) + 0.2 * np.cos(0.25 * P[:, 1])
        sol = E.solve(segs, [], B, d_max=8.0)
        rng = np.random.default_rng(5)
        P = rng.uniform(-50, 50, (4000, 2))
        d = rng.normal(size=(4000, 2))
        d /= np.linalg.norm(d, axis=1)[:, None]
        eps = 1e-4
        H0, _ = E.evaluate(sol, P, B)
        H1, _ = E.evaluate(sol, P + eps * d, B)
        bound = (E.M_W + 1.0) * eps + 1e-9
        self.assertLessEqual(float(np.abs(H1 - H0).max()), bound)


if __name__ == "__main__":
    unittest.main()
