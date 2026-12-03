"""M0-S2: the ONE exact ownership gate (ADR-reassessment 1a). Permanent review counterexamples (fail-first: the
deleted approximate validators accepted R2-B, R2-C, R2-D; see handoffs/M0-S2-2.md), property tests with GEOS only as an
independent oracle, mutation tests for the exact fallback, and static guards against measure-based constants."""
import ast
import random
import unittest
from pathlib import Path

import numpy as np
import shapely

from compiler import ownership_exact as OX
from compiler.ownership_exact import Claim, Crossing, exact_projected_overlap_area, validate
from compiler.tests import fixtures_rca as F

REPO = Path(__file__).resolve().parents[2]


def codes(rep):
    return sorted({e["code"] for e in rep["errors"]})


def verdict(rep, rename=None):
    """Permutation-invariant summary: error (code, owner set) and stacked (upper, lower) pairs."""
    m = rename or (lambda x: x)
    errs = sorted((e["code"], tuple(sorted(m(o) for o in e.get("owners", [])))) for e in rep["errors"])
    st = sorted((m(s["upper"]), m(s["lower"])) for s in rep["stacked"])
    return errs, st


class Fixtures(unittest.TestCase):
    def test_review_counterexamples_fail(self):
        for name, required in F.MUST_FAIL.items():
            claims, xs = getattr(F, name)()
            rep = validate(claims, xs, F.FRAME)
            self.assertTrue(required <= set(codes(rep)), (name, rep["errors"]))

    def test_contact_party_walls_declared_deck_pass(self):
        for name in F.MUST_PASS:
            claims, xs = getattr(F, name)()
            rep = validate(claims, xs, F.FRAME)
            self.assertEqual(rep["status"], "OK", (name, rep["errors"]))
        rep = validate(*F.party_walls(), F.FRAME)
        self.assertEqual(rep["stats"]["back_to_back_pairs"], 1)
        rep = validate(*F.declared_deck(), F.FRAME)
        self.assertEqual([(s["upper"], s["order"]) for s in rep["stacked"]], [("f-deck", "DECLARED_CERTIFIED")])
        self.assertEqual(rep["coverage"], "NOT_CHECKED")

    def test_back_to_back_policy_is_declared(self):
        rep = validate(*F.party_walls(), F.FRAME, OX.Policy(back_to_back="ERROR"))
        self.assertIn("BACK_TO_BACK_CONTACT", codes(rep))

    def test_steep_flat_straddle_goes_through_steep_path(self):
        rep = validate(*F.steep_flat_straddle(), F.FRAME)
        self.assertEqual([e.get("geometry") for e in rep["errors"]], ["steep"])


def _rect_q(x0, y0, x1, y1, z, slope=(0, 0)):
    """Rectangle in integer quanta on a plane z + a*x + b*y (integer gradients: every integer point lies on it)."""
    h = lambda x, y: z + slope[0] * x + slope[1] * y      # noqa: E731
    p = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    P = [(x, y, h(x, y)) for x, y in p]
    return [[P[0], P[1], P[2]], [P[0], P[2], P[3]]]


def _refine(tris):
    """Split every triangle at its centroid (integer because all coordinates are multiples of 3)."""
    out = []
    for a, b, c in tris:
        m = tuple((a[i] + b[i] + c[i]) // 3 for i in range(3))
        out += [[a, b, m], [b, c, m], [c, a, m]]
    return out


def _scene(rng, n_owners=3, grid=3 * 4096, max_rects=3):
    claims = []
    for k in range(n_owners):
        tris = []
        for _ in range(rng.randint(1, max_rects)):
            x0, y0 = rng.randint(0, 6) * grid, rng.randint(0, 6) * grid
            w, h = rng.randint(1, 4) * grid, rng.randint(1, 4) * grid
            z = rng.choice([0, 0, 3 * 2 ** 17, -3 * 2 ** 17])
            tris += _rect_q(x0, y0, x0 + w, y0 + h, z)
        claims.append((f"f-{k}", tris))
    return claims


def _claims(spec, refine=()):
    return [F.claim_q(o, "road", _refine(t) if o in refine else t) for o, t in spec]


class Properties(unittest.TestCase):
    def test_retriangulation_invariance_verdict_and_exact_area(self):
        rng = random.Random(20261203)
        for _ in range(25):
            spec = _scene(rng)
            base = validate(_claims(spec), [], F.FRAME)
            for refined in ({"f-0"}, {"f-1", "f-2"}):
                rep = validate(_claims(spec, refined), [], F.FRAME)
                self.assertEqual(verdict(base), verdict(rep))
            a0 = exact_projected_overlap_area(*_claims(spec)[:2], F.FRAME)
            a1 = exact_projected_overlap_area(*_claims(spec, {"f-0"})[:2], F.FRAME)
            self.assertEqual(a0, a1)

    def test_owner_permutation_and_integer_translation_invariance(self):
        rng = random.Random(7)
        for _ in range(20):
            spec = _scene(rng, 4)
            claims = _claims(spec)
            base = validate(claims, [], F.FRAME)
            names = [o for o, _ in spec]
            perm = names[:]
            rng.shuffle(perm)
            ren = dict(zip(names, perm))
            back = {v: k for k, v in ren.items()}
            renamed = [Claim(ren[c.owner], c.feature_class, c.positions_q, c.triangles) for c in claims]
            rng.shuffle(renamed)
            self.assertEqual(verdict(base), verdict(validate(renamed, [], F.FRAME), back.get))
            t = np.array([rng.randint(-10 ** 6, 10 ** 6) for _ in range(3)], np.int64)
            moved = [Claim(c.owner, c.feature_class, c.positions_q + t, c.triangles) for c in claims]
            self.assertEqual(verdict(base), verdict(validate(moved, [], F.FRAME)))

    def test_one_quantum_overlap_detected_contact_and_gap_pass(self):
        L = 3 * 2 ** 17
        for k, expect in ((1, "ERROR"), (0, "OK"), (-1, "OK")):
            a = F.claim_q("f-a", "road", _rect_q(0, 0, L, L, 0))
            b = F.claim_q("f-b", "road", _rect_q(L - k, 0, 2 * L, L, 0))
            self.assertEqual(validate([a, b], [], F.FRAME)["status"], expect, k)

    def test_candidate_index_equals_brute_force(self):
        rng = random.Random(11)
        for _ in range(15):
            claims = _claims(_scene(rng, 4))
            a, b = validate(claims, [], F.FRAME), validate(claims, [], F.FRAME, _brute=True)
            self.assertEqual((a["errors"], a["stacked"]), (b["errors"], b["stacked"]))
        for name in list(F.MUST_FAIL) + list(F.MUST_PASS):
            claims, xs = getattr(F, name)()
            a, b = validate(claims, xs, F.FRAME), validate(claims, xs, F.FRAME, _brute=True)
            self.assertEqual((a["errors"], a["stacked"]), (b["errors"], b["stacked"]), name)

    def test_projected_overlap_area_matches_geos_oracle(self):
        """GEOS (a different implementation family) on the same integer inputs: union of each claim's projected
        triangles, intersection area. V = 4096 * (e, n, u) on the fixture frame, so V-area = 4096^2 * GEOS area."""
        rng = random.Random(3)
        for _ in range(25):
            spec = _scene(rng, 2, max_rects=1)          # each claim a non-overlapping triangulation
            ca, cb = _claims(spec)
            exact = exact_projected_overlap_area(ca, cb, F.FRAME)

            def poly(tris):
                t = np.array(tris, np.float64)
                return shapely.union_all(shapely.polygons(np.concatenate([t[:, :, :2], t[:, :1, :2]], axis=1)))
            geos = shapely.intersection(poly(spec[0][1]), poly(spec[1][1])).area * 4096 ** 2
            self.assertLessEqual(abs(float(exact) - geos), 1e-9 * max(1.0, geos))


def _egcd(a, b):
    if b == 0:
        return a, 1, 0
    g, x, y = _egcd(b, a % b)
    return g, y, x - (a // b) * y


class ExactFallback(unittest.TestCase):
    def _pair(self, sign):
        X, Y = 536870909, 402653179                   # ~2^29 quanta: V products ~2^82, exact orientation 2^24
        g, u, v = _egcd(X, Y)
        self.assertEqual(g, 1)
        # base solution of X*ry - Y*rx = 1: rx = -v, ry = u (since X*u + Y*v = 1)
        rx, ry = -v * sign, u * sign
        m = ((X - rx) * X + (Y - ry) * Y) // (X * X + Y * Y)
        rx, ry = rx + m * X, ry + m * Y               # same orientation, slid onto the open edge (0 < t <= 1)
        self.assertTrue(0 < rx * X + ry * Y < X * X + Y * Y)
        self.assertEqual(X * ry - Y * rx, sign)
        A = [[(0, 0, 0), (X, Y, 0), (-Y, X, 0)]]
        a, b = X >> 10, Y >> 10                       # small B (~4 m) on the right of the edge, apex R
        B = [[(rx, ry, 0), (rx + b, ry - a, 0), (rx + a + 2 * b, ry + b - 2 * a, 0)]]
        return F.claim_q("f-a", "road", A), F.claim_q("f-b", "road", B)

    def test_only_exact_fallback_decides(self):
        inside = validate(list(self._pair(+1)), [], F.FRAME)
        outside = validate(list(self._pair(-1)), [], F.FRAME)
        self.assertEqual((inside["status"], outside["status"]), ("ERROR", "OK"))
        self.assertGreater(inside["stats"]["orient_fallbacks"], 0)
        self.assertGreater(outside["stats"]["orient_fallbacks"], 0)

    def test_removing_the_fallback_is_detected(self):
        """Mutation: trusting the float sign where it is not certified must change a verdict here."""
        OX._EXACT_FALLBACK = False
        try:
            got = (validate(list(self._pair(+1)), [], F.FRAME)["status"],
                   validate(list(self._pair(-1)), [], F.FRAME)["status"])
        finally:
            OX._EXACT_FALLBACK = True
        self.assertNotEqual(got, ("ERROR", "OK"))


class StaticGuards(unittest.TestCase):
    FORBIDDEN = ("AREA_TOL", "REL_AREA_TOL", "AREA_FLOOR", "CONTACT_WIDTH", "DEGENERATE_AREA", "EDGE_SHRINK",
                 "COINCIDE_TOL", "STEEP_NZ", "PARALLEL_COS", "XY_EPS", "significant", "is_contact", "_samples")

    def test_no_measure_based_constant_in_the_gate(self):
        src = (REPO / "compiler" / "ownership_exact.py").read_text()
        tree = ast.parse(src)
        floats = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, float)]
        self.assertEqual(floats, [])
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | \
            {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
        self.assertFalse(names & set(self.FORBIDDEN))

    def test_exactly_one_validator(self):
        self.assertFalse((REPO / "compiler" / "ownership.py").exists())
        self.assertFalse((REPO / "compiler" / "real" / "ownership_scaled.py").exists())
        for p in ("compiler/pipeline.py", "compiler/real/pipeline_real.py"):
            s = (REPO / p).read_text()
            self.assertIn("ownership_exact", s, p)
        s = (REPO / "compiler" / "real" / "pipeline_real.py").read_text()
        self.assertNotIn("DEGENERATE_AREA", s)

    def test_scene_drop_is_exact_zero_only(self):
        from compiler.real.pipeline_real import exactly_degenerate
        q = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [2, 0, 0], [2 ** 40 - 1, 1, 0], [0, 2 ** 33, 7]], np.int64)
        t = np.array([[0, 1, 2], [0, 1, 3], [0, 4, 5], [0, 3, 1]], np.int64)
        self.assertEqual(exactly_degenerate(q, t).tolist(), [False, True, False, True])
        # the R2-D triangle (1.28e-6 m^2) is kept: only exact zeros are dropped
        s = int(round(0.0016 * 2 ** 17))
        tiny = np.array([[0, 0, 0], [s, 0, 0], [0, s, 0]], np.int64)
        self.assertFalse(exactly_degenerate(tiny, np.array([[0, 1, 2]]))[0])


if __name__ == "__main__":
    unittest.main()
