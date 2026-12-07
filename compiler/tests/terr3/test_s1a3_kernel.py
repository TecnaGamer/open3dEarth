"""TERR-3-S1a-3: ONE shared exact kernel (2^-17 m lattice, exact rational / surd predicates) for platform, envelope and the
displacement gate.  Every R-TERR3d LOCAL-MEASURED counterexample is a test here (d1-d18, numbering as in
handoffs/TERR-3-S1a-3-final.md), plus the four mutation survivors R-TERR3d listed (m1-m4).  Written before the kernel was
wired in; the numeric reds on 3120e3b are recorded in the handoff (harness red_3120e3b.py).  Synthetic data only.
"""
import math
import random
import unittest
from fractions import Fraction as Fr

import numpy as np

from compiler.real.corridor import envelope as E, plgeom as G, xsec, width as W, displacement as D, kernel as K
from compiler.real.corridor.platform import Platform
from compiler.tests.terr3 import common as C


def seg(i, a, za, b, zb, side=+1, **kw):
    return E.Segment(i, (float(a[0]), float(a[1])), float(za), (float(b[0]), float(b[1])), float(zb), side, **kw)


def rect(prefix, x0, y0, x1, y1, z):
    zf = z if callable(z) else (lambda x, y, zz=float(z): zz)
    P = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    segs = [seg(f"{prefix}{k}", P[k], zf(*P[k]), P[(k + 1) % 4], zf(*P[(k + 1) % 4]), side=-1, face=prefix) for k in range(4)]
    return segs, E.Face(prefix, P)


def jump(sol, B, p, n, eps=1e-7):
    p = np.asarray(p, float); n = np.asarray(n, float) / np.linalg.norm(n)
    H, _ = E.evaluate(sol, np.array([p + eps * n, p - eps * n]), B)
    return abs(float(H[0] - H[1]))


def inferred(s0, s1, wl, wr):
    return W.WidthRun(s0, s1, wl, wr, "default_lanes", "INFERRED", True, ("-",), [])


# ----------------------------------------------------------------------------------------------- kernel primitives
class TestKernelPrimitives(unittest.TestCase):
    def test_snap_is_half_even_translation_exact_and_never_negative_zero(self):
        self.assertEqual(K.snap(2.0 ** -18), 0)
        self.assertEqual(K.snap(3 * 2.0 ** -18), 2)
        self.assertEqual(math.copysign(1.0, K.to_m(K.snap(-2.0 ** -18))), 1.0)
        for x in (0.1, 2.3, -7.25, 123.456):
            q = K.to_m(K.snap(x))
            self.assertEqual(K.snap(q + 500000.0) - K.snap(500000.0), K.snap(q))
            self.assertLessEqual(abs(q - x), 2.0 ** -18)

    def test_surd_signs_exact_including_zero(self):
        self.assertEqual(K.sign2(3, -1, 9), 0)
        self.assertEqual(K.sign2(Fr(1, 3), -Fr(1, 3), 1), 0)
        self.assertEqual(K.sign4(0, 1, -1, 0, 2, 2), 0)                     # sqrt2 - sqrt2
        self.assertEqual(K.sign4(5, 0, 0, -1, 2, 12), 1)                    # 5 - sqrt24 > 0
        self.assertEqual(K.sign4(4, 0, 0, -1, 2, 12), -1)
        rng = random.Random(3)
        for _ in range(3000):
            a, b, c, d = (Fr(rng.randint(-50, 50), rng.randint(1, 9)) for _ in range(4))
            s, t = Fr(rng.randint(0, 40), rng.randint(1, 5)), Fr(rng.randint(0, 40), rng.randint(1, 5))
            v = float(a) + float(b) * math.sqrt(s) + float(c) * math.sqrt(t) + float(d) * math.sqrt(s * t)
            if abs(v) > 1e-9:
                self.assertEqual(K.sign4(a, b, c, d, s, t), 1 if v > 0 else -1)

    def test_exists_pos_matches_dense_maximum(self):
        rng = random.Random(5)
        for _ in range(400):
            al, be = Fr(rng.randint(-40, 40), 7), Fr(rng.randint(-40, 40), 5)
            P = (Fr(rng.randint(-30, 30), 3), Fr(rng.randint(-30, 30), 3)); V = (rng.randint(-9, 9), rng.randint(-9, 9))
            m = Fr(rng.choice((67, 1000, 20)), 100)
            x = np.linspace(0, 1, 20001)
            f = float(al) + float(be) * x - float(m) * np.hypot(float(P[0]) + x * V[0], float(P[1]) + x * V[1])
            ex = K.exists_pos_1d(al, be, P, V, m, 0, 1)
            if f.max() > 1e-6:
                self.assertTrue(ex)
            if ex:
                self.assertGreater(G.max1d(float(al), float(be), np.array([[float(P[0]), float(P[1])]]),
                                           np.array(V, float), float(m))[0], -1e-9)


# ----------------------------------------------------------------------------- incidence and seams (R-TERR3d s1)
class TestIncidence(unittest.TestCase):
    def ground(self):
        return G.PLField.from_function(lambda Q: np.where(Q[:, 0] <= 5, 0.0, -(np.minimum(Q[:, 0], 10) - 5) / 5.0),
                                       -30, -30, 1.0, 61, 61)

    def test_d1_overlapping_collinear_edges_rejected_no_jump(self):
        """R-TERR3d: two north-facing edges on y = 0 (0-10 and 0-5, height 1 - 0.2x) each certified the other at the shared
        extension ray: verify() == [] and a 0.665 m jump at x = -0.5.  Collinear same-facing overlap is now rejected."""
        B = self.ground()
        fa = E.Face("fa", [(0, -3), (10, -3), (10, 0), (0, 0)]); fb = E.Face("fb", [(0, -2), (5, -2), (5, 0), (0, 0)])
        for decl in ({"end_a": "fa", "end_b": "fa"}, {}):
            a = seg("a", (0, 0), 1.0, (10, 0), -1.0, +1, face="fa", **decl)
            b = seg("b", (0, 0), 1.0, (5, 0), 0.0, +1, face="fb", **{k: "fb" for k in decl})
            sol = E.solve([a, b], [], B, d_max=8.0, faces=[fa, fb])
            self.assertEqual(sol.removed_ids(), {"a", "b"})
            self.assertIn("boundary_overlap", sol.no_closure[0].reason)
            self.assertEqual(E.verify(sol, B), [])
            self.assertLessEqual(jump(sol, B, (-0.5, 0.0), (0, 1)), 1e-12)

    def test_collinear_chain_neighbour_does_not_cover_its_own_ray(self):
        """The cover rule needs the neighbour active on BOTH sides of the ray (strictly outward): a neighbour whose line
        contains the ray drops out on the same side.  Unit check of the exact cover predicate."""
        i = E._X(seg("i", (0, 0), 1.0, (5, 0), 1.0, +1, face="f"))
        j = E._X(seg("j", (0, 0), 1.0, (-5, 0), 1.0, -1, face="f"))           # collinear, same outward (+y)
        self.assertIsNone(E._cover(i, i.a, i.za, (-i.d[0], -i.d[1]), j, "f"))
        k = E._X(seg("k", (0, 0), 1.0, (0, 5), 1.0, +1, face="f"))             # outward -x: strictly active on the ray
        self.assertIsNotNone(E._cover(i, i.a, i.za, (-i.d[0], -i.d[1]), k, "f"))

    def test_free_end_needs_declared_end_face(self):
        f = E.Face("F", [(0, -3), (10, -3), (10, 0), (0, 0)])
        e = seg("E", (0, 0), 0.0, (10, 0), 0.0, +1, face="F")
        sol = E.solve([e], [], G.ConstField(0.0), d_max=8.0, faces=[f])
        self.assertEqual([n.reason.split()[0] for n in sol.no_closure], ["free_end"])
        e2 = seg("E", (0, 0), 0.0, (10, 0), 0.0, +1, face="F", end_a="F", end_b="F")
        self.assertEqual(E.solve([e2], [], G.ConstField(0.0), d_max=8.0, faces=[f]).no_closure, [])

    def test_malformed_incidence_is_an_input_error(self):
        f = E.Face("F", [(0, -3), (10, -3), (10, 0), (0, 0)])
        B = G.ConstField(0.0)
        for bad in (seg("E", (0, 0), 0, (10, 0), 0, +1),                                   # no face
                    seg("E", (0, 0), 0, (10, 0), 0, +1, face="G"),                         # unknown face
                    seg("E", (0, 1), 0, (10, 1), 0, +1, face="F"),                         # not on the ring
                    seg("E", (0, 0), 0, (10, 0), 0, -1, face="F"),                         # outward into the face
                    seg("E", (0, 0), 0, (10, 0), 0, +1, face="F", end_a="F", end_b="H")):  # unknown end face
            with self.assertRaises(ValueError):
                E.solve([bad], [], B, d_max=8.0, faces=[f])

    def test_d2_crossing_one_lattice_unit_from_the_piece_end_is_kept(self):
        """R-TERR3d: crossings within 1e-12 of a piece end were dropped, hiding an uncovered interval with a 1 m violation.
        Exact: a barrier edge crossing 2^-40 (relative) before the end splits the piece; the tail is not exempt."""
        L = 2 ** 40
        ring = [(-5, -5), (L - 1, -5), (L - 1, 5), (-5, 5)]
        self.assertEqual(K.polygon_breaks((0, 0), (L, 0), ring, 0, 1), [Fr(L - 1, L)])
        pieces = E._walk(K.ExactField(G.ConstField(0.0)), (0, 0), (L, 0), 0, 1, [(ring, ())])
        self.assertEqual([(p[0], p[1], p[3]) for p in pieces], [(0, Fr(L - 1, L), True), (Fr(L - 1, L), 1, False)])

    def test_straight_multi_row_platform_closes(self):
        """Collinear consecutive edges (a straight route with an interior vertex) close: the ray of one edge runs along the
        next one, on the face boundary with the face on the ray's inactive side -- not a seam."""
        ref = xsec.RefLine([(0, 0), (20, 0), (40, 0)], z=[1.0, 1.0, 1.0])
        pf = Platform(ref, [(0.0, 40.0, 3.0, 3.0)])
        B = G.ConstField(0.5)                                                 # 0.5 m embankment: fill cones active
        sol = E.solve(pf.edge_segments(), [], B, d_max=8.0, faces=[pf.face_record()])
        self.assertEqual(sol.no_closure, [])
        self.assertTrue(all(s.mf == E.M_DEFAULT for s in sol.segments))
        self.assertEqual(E.verify(sol, B), [])


class TestLocalisedBarrierLiveness(unittest.TestCase):
    def test_one_removed_edge_does_not_unbarrier_the_whole_face(self):
        """A removed edge makes its face legacy only inside the removed edge's footprint (dead zone): a ray piece inside the
        face but far from the removed edge stays exempt; inside the dead zone it is not."""
        ring = [(0, 0), (100, 0), (100, 10), (0, 10)]
        zone = [(-8, -8), (10, -8), (10, 0), (-8, 0)]
        F = K.ExactField(G.ConstField(0.0))
        far = E._walk(F, (50, 5), (1, 0), 0, 10, [(ring, (zone,))])
        near = E._walk(F, (2, 0), (1, 0), 0, 5, [(ring, (zone,))])
        self.assertTrue(all(p[3] for p in far))
        self.assertFalse(any(p[3] for p in near))


# --------------------------------------------------------------------------------- exactness (R-TERR3d s1, s2)
class TestExactDisplacement(unittest.TestCase):
    def strip(self, X0, Y0, node):
        Z = np.zeros((48, 21)); Z[20, 11] = node
        B = G.PLField(X0 - 10.0, Y0 - 2.0, 1.0, Z)
        ref = xsec.RefLine([(X0, Y0 + 0.5), (X0, Y0 + 40.5)], z=[0.0, 0.0])
        return D.decide(ref, [inferred(0.0, 40.0, 3.25, 3.25)], B)[0]

    def test_d3_d4_D_g_exact_and_translation_invariant(self):
        """R-TERR3d: at a 10 km offset the kernel reported 0.2999999999992724 for a true 0.3000000000005 (fe325ba/3120e3b
        float clipping).  Exact: D_g is the Fraction of the node height, at every offset, and decides against 30/100."""
        for X0, Y0 in ((0.0, 0.0), (10000.0, 10000.0), (500000.0, 6700000.0)):
            r = self.strip(X0, Y0, 0.3000000000005)
            self.assertEqual(r.d_g_exact, Fr(0.3000000000005), (X0, Y0))
            self.assertEqual(r.outcome, "WIDTH_UNSUPPORTED")
            r = self.strip(X0, Y0, 0.2999999999995)
            self.assertEqual(r.d_g_exact, Fr(0.2999999999995))
            self.assertEqual(r.outcome, "SUPPORTED")

    def test_d11_support_fraction_exact_at_projected_coordinates(self):
        """R-TERR3d: a true side support of 0.4999999975 passed >= 0.5 at a 10 km offset.  Exact rational support."""
        X0, Y0 = 500000.0, 6700000.0
        Z = np.zeros((45, 21)); Z[:, :9] = np.nan                # nodes x <= X0 - 2 void -> supported band [X0 - 1, X0]
        B = G.PLField(X0 - 10.0, Y0 - 2.0, 1.0, Z)
        ref = xsec.RefLine([(X0, Y0), (X0, Y0 + 40.0)], z=[0.0, 0.0])
        for wl, frac, outcome in ((2.0, Fr(1, 2), "SUPPORTED"), (2.0 + 2.0 ** -17, Fr(2 ** 17, 2 ** 18 + 1), "WIDTH_UNSUPPORTED")):
            r = D.decide(ref, [inferred(0.0, 40.0, wl, 1.0)], B)[0]
            self.assertEqual(r.support_exact["left"], frac)
            self.assertEqual(r.outcome, outcome)

    def test_d12_platform_and_envelope_read_the_same_snapped_vertices(self):
        """R-TERR3d: platform 0.123449 m vs envelope 0.123400 m for the same edge (separate 0.1 mm quantisation)."""
        ref = xsec.RefLine([(0, 0), (10, 0)], z=[0.0, 0.0], cross_l=[0.0379843, 0.0379843])
        pf = Platform(ref, [(0.0, 10.0, 3.25, 3.25)])
        segs = pf.edge_segments()
        sol = E.solve(segs, [], G.ConstField(0.0), d_max=8.0, faces=[pf.face_record()])
        zmap = {K.snap_pt((x, y)): z for (x, y), z in zip([(K.to_m(a), K.to_m(b)) for a, b in pf.ring], pf.ring_z)}
        tri_z = {v: z for sg in (+1, -1) for t in pf.tris[sg] for v, z in zip(t["xy"], t["z"])}
        for s in sol.segments:
            for p, z in ((s.a, s.za), (s.b, s.zb)):
                self.assertEqual(K.snap(z), zmap[K.snap_pt(p)])
                self.assertEqual(K.snap(z), tri_z[K.snap_pt(p)])


# ------------------------------------------------------------------------------------------- footprint and width
class TestFootprint(unittest.TestCase):
    def test_d10_folded_bend_is_invalid(self):
        """R-TERR3d: a 1 m right-angle bend with 3.25 m half widths folded its inner triangles and returned SUPPORTED."""
        B = G.PLField(-20, -20, 1.0, np.zeros((41, 41)))
        r = D.decide(xsec.RefLine([(0, 0), (1, 0), (1, 1)], z=[0.0] * 3), [inferred(0.0, 2.0, 3.25, 3.25)], B)[0]
        self.assertEqual(r.outcome, "FOOTPRINT_INVALID")
        self.assertEqual(r.reason, "FOOTPRINT_FOLD")
        ok = D.decide(xsec.RefLine([(0, 0), (20, 0), (20, 20)], z=[0.0] * 3), [inferred(0.0, 40.0, 3.25, 3.25)],
                      G.PLField(-20, -20, 1.0, np.zeros((61, 61))))[0]
        self.assertEqual(ok.problems, [])

    def test_overlap_without_fold_is_invalid(self):
        """Two non-adjacent parts of a hairpin cover the same ground: every triangle CCW but interiors overlap."""
        ref = xsec.RefLine([(0, 0), (30, 0), (30, 4), (0, 4)], z=[0.0] * 4)
        probs = Platform(ref, [(0.0, ref.length, 3.0, 3.0)]).problems()
        self.assertTrue(probs and probs[0].split()[0] in ("FOOTPRINT_OVERLAP", "FOOTPRINT_FOLD"))

    def test_width_transition_row_is_conforming_and_an_envelope_edge(self):
        ref = xsec.RefLine([(0, 0), (0, 10)], z=[0.0, 0.0])
        pf = Platform(ref, [(0.0, 5.0, 3.0, 3.0), (5.0, 10.0, 4.0, 3.0)])
        self.assertEqual(pf.problems(), [])
        area2 = sum(K.cross(*t["xy"]) for t in pf.tris[+1])
        self.assertEqual(area2, 2 * (5 * 3 + 5 * 4) * K.SCALE ** 2)            # exact
        verts = {v for t in pf.tris[+1] for v in t["xy"]}
        for t in pf.tris[+1]:                                                   # no T-junction on any triangle edge
            for k in range(3):
                a, b = t["xy"][k], t["xy"][(k + 1) % 3]
                self.assertFalse(any(v not in (a, b) and K.on_segment(v, a, b) for v in verts))
        jog = [s for s in pf.edge_segments() if K.snap(s.a[1]) == K.snap(s.b[1]) == K.snap(5.0)
               and {K.snap(s.a[0]), K.snap(s.b[0])} == {K.snap(-3.0), K.snap(-4.0)}]
        self.assertEqual(len(jog), 1)

    def test_d16_width_neutral_split_keeps_TIN_and_D_g(self):
        """R-TERR3d: a width-neutral Dekkebredde split changed a nonplanar strip's TIN and moved D_g (0 -> 0.325)."""
        ref = xsec.RefLine([(0, 0), (0, 10)], z=[0.0, 0.0], cross_l=[0.0, -0.2], cross_r=[0.0, -0.2])
        B = G.PLField.from_function(lambda Q: 0.03 * Q[:, 0] * Q[:, 1], -10, -2, 1.0, 21, 15)
        keys = []
        for recs in ([], [W.Record("d", "nvdb_838_dekke_upper_bound", 0, 5, total=8.0)]):
            runs = W.resolve_width(recs, lanes=2, length=10.0)
            pf = Platform(ref, [(r.s0, r.s1, r.wl, r.wr) for r in runs])
            tin = sorted((t["xy"], t["z"]) for sg in (+1, -1) for t in pf.tris[sg])
            dec = D.decide(ref, runs, B)
            keys.append((tin, {(d.d_g_exact, d.outcome) for d in dec}))
        self.assertEqual(len(W.resolve_width([W.Record("d", "nvdb_838_dekke_upper_bound", 0, 5, total=8.0)], 2, 10.0)), 2)
        self.assertEqual(keys[0], keys[1])

    def test_d17_support_decided_over_the_unsplit_unit(self):
        """R-TERR3d: on a planar strip a split separated a 60 %-supported run into a supported and an unsupported interval."""
        Z = np.zeros((15, 21)); Z[9:, :] = np.nan                # nodes y >= 7 void -> supported y in [0, 6] of [0, 10]
        B = G.PLField(-10.0, -2.0, 1.0, Z)
        ref = xsec.RefLine([(0, 0), (0, 10)], z=[0.0, 0.0])
        for recs in ([], [W.Record("d", "nvdb_838_dekke_upper_bound", 0, 5, total=8.0)]):
            dec = D.decide(ref, W.resolve_width(recs, lanes=2, length=10.0), B)
            self.assertEqual({d.outcome for d in dec}, {"SUPPORTED"})
            self.assertEqual({d.support_exact["left"] for d in dec}, {Fr(3, 5)})


class TestWidthRules(unittest.TestCase):
    R = W.Record

    def test_d13_disjoint_id_conflicts_scoped_to_their_stations(self):
        out = W.resolve_width([self.R("x", "nvdb_838_kjorebane", 0, 1, total=6.0),
                               self.R("x", "nvdb_838_kjorebane", 9, 10, total=7.0)], lanes=2, length=10.0)
        ent = sorted((e["s0"], e["s1"]) for r in out for e in r.register if e["code"] == "WIDTH_RECORD_ID_CONFLICT")
        self.assertEqual(ent, [(0.0, 1.0), (9.0, 10.0)])

    def test_d14_derived_side_never_negative(self):
        with self.assertRaises(ValueError):
            self.R("x", "nvdb_838_kjorebane", 0, 10, total=4.0, left=4.0005)
        o = W.resolve_width([self.R("x", "nvdb_838_kjorebane", 0, 10, total=4.0, left=4.0)], 2, 10.0)[0]
        self.assertEqual((o.wl, math.copysign(1.0, o.wr)), (4.0, 1.0))

    def test_d15_signed_zero_duplicates_serialise_identically(self):
        a = self.R("x", "nvdb_838_kjorebane", 0, 10, left=0.0, right=3.0)
        b = self.R("x", "nvdb_838_kjorebane", 0, 10, left=-0.0, right=3.0)
        r1, r2 = W.resolve_width([a, b], 2, 10.0)[0], W.resolve_width([b, a], 2, 10.0)[0]
        self.assertEqual((repr(r1.wl), repr(r1.wr)), (repr(r2.wl), repr(r2.wr)))
        self.assertEqual(repr(r1.wl), "0.0")

    def test_d18_symmetric_split_of_a_measured_total_is_inferred(self):
        """R-TERR3d: a measured 4 m total split symmetrically was labelled OBSERVED per side and a 0.50 m displacement passed."""
        o = W.resolve_width([self.R("m", "nvdb_838_kjorebane", 0, 40, total=4.0)], 2, 40.0)[0]
        self.assertEqual(o.side_evidence, ("INFERRED", "INFERRED"))
        self.assertEqual(o.side_needs, (True, True))
        B = G.PLField.from_function(lambda Q: np.where(np.abs(Q[:, 0]) >= 2.0, 0.5, 0.25 * np.abs(Q[:, 0])), -10, -2, 1.0, 21, 48)
        r = D.decide(xsec.RefLine([(0, 0), (0, 40)], z=[0.0, 0.0]), [o], B)[0]
        self.assertEqual((r.outcome, r.d_g), ("WIDTH_UNSUPPORTED", 0.5))
        p = W.resolve_width([self.R("m", "nvdb_838_kjorebane", 0, 40, total=4.0, left=2.0)], 2, 40.0)[0]
        self.assertEqual(p.side_evidence, ("OBSERVED", "OBSERVED"))           # placed: explicit + total - other

    def test_m3_derived_sources_are_gated_in_the_displacement_consumer(self):
        """Mutation survivor (rank-5 / Bru bypass in displacement.decide): DERIVED widths reach the gate and fail it."""
        xs, ys, Z = C.make_dtm(w_true=4.0, slope=1.0)
        B = G.PLField(xs[0], ys[0], 1.0, Z)
        ref = xsec.RefLine([(0, 0), (0, 40)], z=[0.0, 0.0])
        for src in ("osm_width", "nvdb_bredde_bru"):
            runs = W.resolve_width([self.R("a", src, 0, 40, left=3.25, right=3.25)], 2, 40.0)
            r = D.decide(ref, runs, B)[0]
            self.assertEqual((r.outcome, r.reason), ("WIDTH_UNSUPPORTED", "D_G_EXCEEDED"), src)


# ------------------------------------------------------------------------------------------------------ caps
class TestCaps(unittest.TestCase):
    SQ = [(0, 0), (10, 0), (10, 10), (0, 10)]

    def test_d5_translated_2cm_L_ring_canonical_and_orientation_free(self):
        o = (500000.123, 6700000.456)
        L = [(o[0] + x, o[1] + y) for x, y in [(0, 0), (0.02, 0), (0.02, 0.01), (0.01, 0.01), (0.01, 0.02), (0, 0.02)]]
        c1, c2 = E.Cap("c", L, 5.0), E.Cap("c", L[::-1], 5.0)
        self.assertEqual(c1.outline, c2.outline)
        self.assertGreater(K.ring_area2([K.snap_pt(p) for p in c1.outline]), 0)
        P = np.array([[o[0] + 0.015, o[1] + 0.015], [o[0] + 0.03, o[1] + 0.005], [o[0] + 0.005, o[1] + 0.005]])
        self.assertTrue(np.array_equal(E.cap_U(c1, P), E.cap_U(c2, P)))
        self.assertTrue(np.array_equal(E.cap_U(E.Cap("c", L[2:] + L[:2], 5.0), P), E.cap_U(c1, P)))

    def ramp(self, top):
        """Closed strip y in [4, 5], x in [-40, -5], heights top * (-5 - x) / 35 on ground that follows it."""
        zf = lambda x, y: top * (-5.0 - x) / 35.0
        B = G.PLField.from_function(lambda Q: np.where(Q[:, 0] <= -5, top * (-5.0 - Q[:, 0]) / 35.0, 0.0), -60, -30, 1.0, 91, 61)
        segs, f = rect("R", -40, 4, -5, 5, zf)
        return segs, f, B

    def test_d7_contact_only_on_the_active_reach(self):
        """R-TERR3d: a ramp with >= 2.74 m clearance inside the cap reach reported a 4.39 m contact because the maximiser
        lay outside the reach.  Contact is decided on the part of the edge inside K only."""
        cap = E.Cap("c", self.SQ, 10.0, gap=0.5)
        segs, f, B = self.ramp(60.0)
        sol = E.solve(segs, [cap], B, d_max=8.0, faces=[f])
        self.assertEqual(sol.no_closure, [])
        self.assertEqual([c for c in sol.cap_contacts if c[1] == "c"], [])
        s2, f2 = rect("R", -40, 4, -2, 5, 3.0)                               # control: level strip 2 m from a low deck
        sol2 = E.solve(s2, [E.Cap("c", self.SQ, 2.0, gap=0.5)], G.ConstField(3.0), d_max=8.0, faces=[f2])
        con = {c[0]: c[2] for c in sol2.cap_contacts}
        self.assertAlmostEqual(con["R1"], 3.0 - (1.5 + E.M_DEFAULT * 2.0), places=9)     # max at the edge nearest the deck

    def test_d8_nonconvex_outline_needs_an_explicit_reach_decision(self):
        """R-TERR3d: the convex-hull reach of a deep notch cut ground from 100 m to 20.1 m 30 m from the deck."""
        U = [(0, 0), (100, 0), (100, 100), (80, 100), (80, 20), (20, 20), (20, 100), (0, 100)]
        Zn = np.zeros((141, 141))
        Zn[41:120, 41:100] = 100.0                                            # nodes x in [21, 79], y in [21, 99]
        B = G.PLField(-20.0, -20.0, 1.0, Zn)
        with self.assertRaises(ValueError):
            E.solve([], [E.Cap("n", U, 0.5, gap=0.5)], B, d_max=8.0)
        pieces = [E.Cap("n1", [(0, 0), (100, 0), (100, 20), (0, 20)], 0.5, gap=0.5),
                  E.Cap("n2", [(0, 20), (20, 20), (20, 100), (0, 100)], 0.5, gap=0.5),
                  E.Cap("n3", [(80, 20), (100, 20), (100, 100), (80, 100)], 0.5, gap=0.5)]
        sol = E.solve([], pieces, B, d_max=8.0)
        H, _ = E.evaluate(sol, np.array([[50.0, 60.0]]), B)
        self.assertEqual(float(H[0]), 100.0)                                 # 30 m from every deck piece: untouched
        sol_h = E.solve([], [E.Cap("n", U, 0.5, gap=0.5, reach="hull")], B, d_max=8.0)   # declared: the hull is a decision
        Hh, _ = E.evaluate(sol_h, np.array([[50.0, 60.0]]), B)
        self.assertLess(float(Hh[0]), 100.0)

    def test_d9_overlapping_failed_caps_have_one_owner(self):
        ca = E.Cap("a", self.SQ, 2.0); cb = E.Cap("b", [(5, 0), (15, 0), (15, 10), (5, 10)], 2.0)
        sol = E.solve([], [ca, cb], G.ConstField(200.0), d_max=8.0)
        self.assertEqual([(n.component, n.owner) for n in sol.no_closure], [(("a", "b"), "NC:a")])
        P = np.array([[7.0, 5.0], [1.0, 1.0], [14.0, 9.0], [-5.0, 5.0]])
        self.assertEqual(E.fallback_owner(sol, P), ["NC:a"] * 4)

    def true_reach_min(self, cap):
        Kp = np.array(E.cap_reach_polygon(cap, 8.0))
        best = math.inf
        for k in range(len(Kp)):
            t = np.linspace(0, 1, 200001)[:, None]
            P = Kp[k] + t * (Kp[(k + 1) % len(Kp)] - Kp[k])
            best = min(best, float(E.cap_U(cap, P).min()))
        return best

    def test_m4_cap_reach_has_no_hidden_tolerance(self):
        """Mutation survivor (cap-only 2 mm tolerance): the old 1 mm fixture sat 0.409 m above the octagonal reach minimum.
        Ground 1 mm above the TRUE minimum of U on the reach boundary escalates; 1 mm below does not."""
        cap = E.Cap("c", self.SQ, 2.0, gap=0.5)
        umin = self.true_reach_min(cap)
        self.assertAlmostEqual(umin, 1.5 + E.M_DEFAULT * 8.0 * math.cos(math.pi / 8), delta=1e-4)
        for dz, expect in ((+0.001, E.M_W), (-0.001, E.M_DEFAULT)):
            sol = E.solve([], [cap], G.ConstField(umin + dz), d_max=8.0)
            self.assertEqual((sol.caps[0].m_u, sol.no_closure), (expect, []), dz)


# ------------------------------------------------------------------------------------------------ fallback owner
class TestFallbackOwner(unittest.TestCase):
    def test_m1_owner_and_seam_with_follow_the_rule(self):
        """Mutation survivor (constant owner, empty seam_with): owner = 'NC:' + smallest id; seam_with = the retained
        contributors whose footprints meet the component (here: the near edges of the neighbouring platform)."""
        sa, fa = rect("a", 0, 0, 10, 10, 100.0)                               # 100 m above ground: cannot close
        sb, fb = rect("b", 25, 0, 33, 10, 0.0)                                # at ground level, 15 m away: closes
        sol = E.solve(sa + sb, [], G.ConstField(0.0), d_max=8.0, faces=[fa, fb])
        self.assertEqual(len(sol.no_closure), 1)
        nc = sol.no_closure[0]
        self.assertEqual((nc.component, nc.owner), (("a0", "a1", "a2", "a3"), "NC:a0"))
        self.assertEqual(nc.seam_with, ("b0", "b2", "b3"))
        P = np.random.default_rng(1).uniform(-10, 30, (2000, 2))
        own = E.fallback_owner(sol, P)
        _, leg = E.evaluate(sol, P, G.ConstField(0.0))
        self.assertEqual({o for o, l in zip(own, leg) if l}, {"NC:a0"})
        self.assertEqual({o for o, l in zip(own, leg) if not l}, {""})


# ------------------------------------------------------------------------------------------------ support mask (m2)
class TestSupportMask(unittest.TestCase):
    def test_m2_single_void_node_removes_exactly_six_half_cells(self):
        """Mutation survivor (copied upper-triangle support mask): one NaN node makes exactly the triangles touching it
        unsupported.  On the strip edge x = -4 the strip keeps cell (-4, 18) (both halves) and the UPPER half of cell (-4, 17):
        1.5 m^2 of 160 m^2, exact.  (Interior nodes lose 3 m^2 under either mask; the edge node separates them.)"""
        Z = np.zeros((45, 21)); Z[20, 6] = np.nan                            # node (-4, 18)
        B = G.PLField(-10.0, -2.0, 1.0, Z)
        r = D.decide(xsec.RefLine([(0, 0), (0, 40)], z=[0.0, 0.0]), [inferred(0.0, 40.0, 4.0, 4.0)], B)[0]
        self.assertEqual(r.support_exact["left"], Fr(160 * 2 - 3, 160 * 2))
        self.assertEqual(r.support_exact["right"], Fr(1))


if __name__ == "__main__":
    unittest.main()
