"""M1-fix: permanent regression tests from reviews/M1-review.md (fail-first: each LOCAL-MEASURED reproduction failed
on HEAD 5247a0d; see handoffs/M1-fix-1.md)."""
import random
import unittest
import warnings
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import box

from compiler import ownership_exact as OX
from compiler.ownership_exact import Claim, Crossing, validate
from compiler.tests import fixtures_rca as F


def codes(rep):
    return sorted({e["code"] for e in rep["errors"]})


def _normal_int(t):
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = t
    u, v = (bx - ax, by - ay, bz - az), (cx - ax, cy - ay, cz - az)
    return (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])


class R01MixedBroadPhase(unittest.TestCase):
    def test_cancellation_fixture_is_double_ownership_in_both_modes(self):
        claims, xs = F.m1r01_cancellation_flat_steep()
        for brute in (False, True):
            rep = validate(claims, xs, F.FRAME, _brute=brute)
            self.assertEqual([(e["code"], e.get("geometry")) for e in rep["errors"]], [("DOUBLE_OWNERSHIP", "steep")])
            self.assertGreaterEqual(rep["stats"]["steep_candidates"], 1)

    def test_prefilter_keeps_every_flat_triangle_near_parallel_to_some_steep(self):
        """Independent reference (plain Python ints, all pairs, written here, not shared with the gate): every flat
        triangle that lies within alpha of ANY steep triangle must be a mixed-phase candidate. Random triangles near
        theta_F, including near-cancelling long skinny ones."""
        rng = random.Random(20261203)
        P = OX.DEFAULT_POLICY
        (nf, df), (na, da) = P.theta_f_cos2, P.alpha_sin2
        tris = []
        for _ in range(400):
            s = rng.choice([1, 10 ** 3, 10 ** 6, 10 ** 8])
            k = rng.choice([(7, 12), (4, 7), (5, 8), (3, 5), (10, 17), (1, 2), (11, 19)])
            x0, y0, z0 = (rng.randint(-10 ** 6, 10 ** 6) for _ in range(3))
            d1 = (k[0] * s, rng.randint(-3, 3), k[1] * s)
            d2 = (k[0] * s + rng.randint(-3, 3), rng.randint(1, s), k[1] * s + rng.randint(-3, 3))
            tris.append([(x0, y0, z0), (x0 + d1[0], y0 + d1[1], z0 + d1[2]), (x0 + d2[0], y0 + d2[1], z0 + d2[2])])
        claim = F.claim_q("f-x", "road", tris)
        T = OX._to_v(claim, np.asarray(F.FRAME.origin_q, np.int64), OX.frame_matrix(F.FRAME))
        Ti = [[tuple(int(c) for c in p) for p in t] for t in T]
        N = [_normal_int(t) for t in Ti]
        N = [n for n in N if n != (0, 0, 0)]
        flat = [df * n[2] ** 2 - nf * (n[0] ** 2 + n[1] ** 2 + n[2] ** 2) >= 0 for n in N]
        steep = [n for n, f in zip(N, flat) if not f]

        def par(a, b):
            cx, cy, cz = a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]
            na2, nb2 = sum(x * x for x in a), sum(x * x for x in b)
            return na * na2 * nb2 - da * (cx * cx + cy * cy + cz * cz) >= 0
        need = np.array([f and any(par(n, s) for s in steep) for n, f in zip(N, flat)])
        self.assertTrue(need.any() and (~need).any())
        Tn = np.array([t for t, n in zip(T, [_normal_int(t) for t in Ti]) if n != (0, 0, 0)])
        mixed = OX.mixed_phase_mask(Tn, np.array(flat), P, {})
        self.assertTrue(np.all(mixed[need]), np.flatnonzero(need & ~mixed))
        self.assertTrue(np.all(mixed[~np.array(flat)]))

    def test_exclusion_mutation_is_detected(self):
        """Mutation: a float tilt prefilter (the old rule) must lose the R01 conflict."""
        claims, xs = F.m1r01_cancellation_flat_steep()
        orig = OX.mixed_phase_mask

        def float_prefilter(T, flat, policy, stats):
            nn = OX._normal(OX.F_NS, T)
            mag = np.sqrt(nn[0].v ** 2 + nn[1].v ** 2 + nn[2].v ** 2)
            with np.errstate(divide="ignore", invalid="ignore"):
                cos_t = np.abs(nn[2].v) / mag
            return ~flat | (cos_t <= np.cos(np.arccos(0.5) - 2 * np.arcsin(1 / 32)))
        OX.mixed_phase_mask = float_prefilter
        try:
            rep = validate(claims, xs, F.FRAME)
        finally:
            OX.mixed_phase_mask = orig
        self.assertEqual(rep["status"], "OK")


class R08ReportedSeparation(unittest.TestCase):
    def test_skinny_stack_separation_is_reported_correctly_without_warnings(self):
        claims, xs = F.m1r08_skinny_stack()
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            rep = validate(claims, xs, F.FRAME)
        self.assertEqual(rep["status"], "OK")
        (s,) = rep["stacked"]
        self.assertEqual(s["upper"], "f-b")
        self.assertEqual(s["min_separation_mm_approx"], round(100000 * 1000 / 2 ** 17))     # 763 mm

    def test_declared_clearance_on_skinny_stack_is_exact(self):
        claims, _ = F.m1r08_skinny_stack()
        ok = validate(claims, [Crossing("f-b", "f-a", 762, "rel-1")], F.FRAME)
        bad = validate(claims, [Crossing("f-b", "f-a", 763, "rel-1")], F.FRAME)
        self.assertEqual((ok["status"], codes(bad)), ("OK", ["CLEARANCE_VIOLATION"]))
        self.assertEqual(bad["errors"][0]["min_separation_mm_approx"], 763)


class R09Domain(unittest.TestCase):
    def test_int64_minimum_and_wrapping_positions_are_rejected(self):
        o = np.asarray(F.FRAME.origin_q, np.int64)
        for bad in (int(o[0]) - 2 ** 63, np.iinfo(np.int64).min, np.iinfo(np.int64).max):   # first: p - o == INT64_MIN
            p = np.array([o, o + [0, 1000, 0], [bad, int(o[1]), int(o[2]) + 1000]], np.int64)
            c = Claim("f-a", "road", p, np.array([[0, 1, 2]]))
            rep = validate([c], [], F.FRAME)
            self.assertEqual(codes(rep), ["INVALID_CLAIM"], bad)

    def test_policy_and_clearance_domain(self):
        for kw in ({"coincide_mm": 10 ** 7}, {"theta_f_cos2": (1, 2 ** 40)}, {"alpha_sin2": (2 ** 40, 2 ** 41)},
                   {"coincide_mm": True}):
            with self.assertRaises(ValueError, msg=kw):
                OX.Policy(**kw)
        claims, xs = F.declared_deck()
        for c in (-1, 10 ** 7, 1.5):
            rep = validate(claims, [Crossing("f-deck", "f-road", c, "rel-1")], F.FRAME)
            self.assertIn("INVALID_CROSSING", codes(rep), c)


class R02OwnerPreservation(unittest.TestCase):
    def test_collapsed_hole_does_not_transfer_the_face(self):
        from compiler.real.meshing import conform_partition
        outer = box(0, 0, 100, 100)
        hole = box(49.9999, 49.9999, 50.0001, 50.0001)
        for cell in (0.0, 25.0):
            owner, faces = conform_partition([outer.difference(hole), outer], outer.bounds, cell)
            area = {int(o): float(shapely.area(faces[owner == o]).sum()) for o in np.unique(owner)}
            self.assertEqual(sorted(area), [0], (cell, area))
            self.assertAlmostEqual(area[0], 10000.0, places=6)

    def test_layer_membership_uses_the_same_rule(self):
        from compiler.real.meshing import conform_partition
        outer = box(0, 0, 100, 100)
        hole = box(49.9999, 49.9999, 50.0001, 50.0001)
        owner, faces, (lo,) = conform_partition([outer], outer.bounds, 0.0,
                                                layers=[[outer.difference(hole), outer]])
        self.assertEqual(sorted(set(lo.tolist())), [0])

    def test_owner_preservation_check_rejects_a_transfer(self):
        """The fail-closed check judges an assignment against the precedence-resolved source: the old
        representative-point assignment (owner 1 for the whole box) is rejected; the correct one passes."""
        from compiler.real.meshing import OwnershipTransfer, check_owner_preservation
        outer = box(0, 0, 100, 100)
        geoms = np.array([outer.difference(box(49.9999, 49.9999, 50.0001, 50.0001)), outer], dtype=object)
        faces = np.array([outer], dtype=object)
        check_owner_preservation(geoms, np.array([0]), faces, outer.bounds)
        with self.assertRaises(OwnershipTransfer):
            check_owner_preservation(geoms, np.array([1]), faces, outer.bounds)
        with self.assertRaises(OwnershipTransfer):
            check_owner_preservation(geoms, np.array([-1]), faces, outer.bounds)
        with self.assertRaises(OwnershipTransfer):               # a face missing from the partition (coverage)
            check_owner_preservation(geoms, np.array([0]), np.array([box(0, 0, 50, 100)], dtype=object), outer.bounds)
        # a 3 mm sliver of owner 0 assigned to owner 1 is a transfer beyond the 2 mm bound
        g = np.array([box(0, 0, 50, 100), box(0, 0, 100, 100)], dtype=object)
        f = np.array([box(0, 0, 49.997, 100), box(49.997, 0, 100, 100)], dtype=object)
        with self.assertRaises(OwnershipTransfer):
            check_owner_preservation(g, np.array([0, 1]), f, outer.bounds)
        f = np.array([box(0, 0, 49.999, 100), box(49.999, 0, 100, 100)], dtype=object)
        check_owner_preservation(g, np.array([0, 1]), f, outer.bounds)          # 1 mm: within the rounding bound

    def test_random_partitions_preserve_owners(self):
        """Property: random rectangles with sub-mm holes/slivers and precedence; every conformed partition passes
        the owner-preservation check (run inside conform_partition) and no owner gains a face far from its
        precedence-resolved source (checked independently here with GEOS on sample points)."""
        from compiler.real.meshing import conform_partition
        rng = random.Random(4)
        for _ in range(30):                   # discriminating part: R02 with random sizes (old rule fails all)
            x0, y0 = rng.uniform(-50, 50), rng.uniform(-50, 50)
            w, h = rng.uniform(0.05, 200), rng.uniform(0.05, 200)
            outer = box(x0, y0, x0 + w, y0 + h)
            c = outer.point_on_surface()
            r = rng.uniform(0.00002, 0.0002)
            hole = box(c.x - r, c.y - r, c.x + r, c.y + r)
            owner, faces = conform_partition([outer.difference(hole), outer], outer.bounds)
            self.assertEqual(set(owner.tolist()), {0})
        for _ in range(30):                   # sanity part: overlapping rectangles with sub-mm holes and slivers
            gs = []
            for _ in range(rng.randint(2, 5)):
                x0, y0 = rng.uniform(0, 80), rng.uniform(0, 80)
                g = box(x0, y0, x0 + rng.uniform(0.0005, 30), y0 + rng.uniform(0.0005, 30))
                if rng.random() < 0.5:
                    cx, cy = (g.bounds[0] + g.bounds[2]) / 2, (g.bounds[1] + g.bounds[3]) / 2
                    h = rng.uniform(0.00005, 0.002)
                    g = g.difference(box(cx - h, cy - h, cx + h, cy + h))
                gs.append(g)
            owner, faces = conform_partition(gs, (0, 0, 100, 100), rng.choice([0.0, 10.0]))
            reps = shapely.point_on_surface(faces)
            for o, r in zip(owner, reps):
                hit = [i for i, g in enumerate(gs) if g.buffer(0.002).contains(r)]
                if o < 0:
                    self.assertTrue(all(g.buffer(-0.002).disjoint(r) for g in gs))
                else:
                    self.assertIn(int(o), hit)
                    self.assertTrue(all(gs[j].buffer(-0.002).disjoint(r) for j in range(int(o))))


class R07CacheKeys(unittest.TestCase):
    def test_gate_code_change_reruns_ownership_and_matches_clean(self):
        """A validator implementation change at the same VALIDATOR_VERSION must not reuse a cached verdict: warm
        compile re-executes the ownership action, and its release equals a clean compile with the same code."""
        import tempfile
        from pathlib import Path
        from unittest import mock
        from compiler import pipeline
        from compiler.tests.helpers import load_spec, write_spec
        with tempfile.TemporaryDirectory(prefix="o3e-m1fix-") as td:
            td = Path(td)
            p = write_spec(load_spec("stacked_crossing"), td / "spec.json")
            r1 = pipeline.compile_fixture(p, td / "warm")
            self.assertIn("ownership", r1["executed"])
            self.assertEqual(pipeline.compile_fixture(p, td / "warm")["executed"], [])
            with mock.patch.object(OX, "validator_digest", lambda: "sha256:" + "1" * 64):
                r3 = pipeline.compile_fixture(p, td / "warm")
                clean = pipeline.compile_fixture(p, td / "clean")
            self.assertEqual(r3["executed"], ["ownership"])
            self.assertEqual(r3["release"], clean["release"])

    def test_scene_key_covers_runtime_libraries_and_ownership_key_covers_claim_rule(self):
        from compiler.real import pipeline_real as PR
        lib = PR.runtime_libraries()
        self.assertTrue({"shapely", "geos", "numpy"} <= set(lib))
        self.assertIn("libraries", PR._versions())
        src = (Path(PR.__file__)).read_text()
        self.assertIn('"implementation": ownership_exact.implementation_identity()', src)
        self.assertIn('"claim_rule"', src)
        ident = OX.implementation_identity()
        self.assertEqual(ident["code"], OX.validator_digest())
        self.assertTrue(ident["geos"])


def check_displacement_records(tc, features):
    """M1-R03 on a real release: every recorded elevation edit sums to the emitted displacement; an edit labelled as
    lattice rounding is within the declared bound T; anything larger is named by its rule (ground lift, cap, clamp,
    raise) and the height assertion is INFERRED; shore-raised ground is INFERRED. Returns {rule: max |edit| mm}."""
    T = OX.DEFAULT_POLICY.coincide_mm
    worst = {}
    n = 0
    for f in features:
        a = dict((k, v) for k, v in f["attributes"])
        asr = dict(f["assertions"])
        if "z_source_mm" in a:
            n += 1
            edits = [] if a["z_edits"] == "none" else [(e.split(":")[0], int(e.split(":")[1]))
                                                         for e in a["z_edits"].split(";")]
            tc.assertEqual(sum(d for _, d in edits), a["z_displacement_mm"], f["feature_id"])
            top = a.get("roof_mm", a.get("top_mm"))
            tc.assertLessEqual(abs(top - a["z_source_mm"] - a["z_displacement_mm"]), 1, f["feature_id"])
            for r, d in edits:
                worst[r] = max(worst.get(r, 0), abs(d))
                if r == "step_lattice_round":
                    tc.assertLessEqual(abs(d), T + 1, f["feature_id"])
                else:
                    tc.assertIn(r, ("step_ground_lift", "step_cap", "min_height_clamp", "deck_clamp", "slope_raise"))
            if edits:
                tc.assertEqual(asr.get("height", f["kind"]), "INFERRED", f["feature_id"])
        if a.get("z_shore_lift_max_mm", 0) > 0:
            tc.assertEqual(asr["height"], "INFERRED", f["feature_id"])
            worst["shore_lift"] = max(worst.get("shore_lift", 0), a["z_shore_lift_max_mm"])
    tc.assertGreater(n, 100)
    return worst


class R03Displacement(unittest.TestCase):
    def _b(self):
        from compiler.real.scene import SceneBuilder
        b = object.__new__(SceneBuilder)
        b.report = {"dropped": {}, "notes": []}
        return b

    def test_lattice_rounding_is_bounded_and_larger_edits_are_named(self):
        """Declared bound: an edit labelled step_lattice_round is <= T; ground lift / cap are named, not hidden."""
        T = OX.DEFAULT_POLICY.coincide_mm
        b = self._b()
        rng = random.Random(9)
        seen = set()
        for _ in range(3000):
            z, g = rng.uniform(-5, 40), rng.uniform(-5, 40)
            cap = rng.choice([None, rng.uniform(-5, 45)])
            res = b.step_level_rule(z, g, cap)
            if res is None:
                continue
            top, rule = res
            seen.add(rule)
            self.assertEqual(top, b.step_level(z, g, cap))
            self.assertGreater(round(top * 1000), g * 1000 + T)                  # > T above ring ground
            if rule == "step_lattice_round":
                self.assertLessEqual(abs(round(top * 1000) - z * 1000), T + 1e-6)
            else:
                self.assertIn(rule, ("step_ground_lift", "step_cap"))
        self.assertEqual(seen, {"step_lattice_round", "step_ground_lift", "step_cap"})

    def test_edits_are_recorded_and_sum_to_the_displacement(self):
        b = self._b()
        ed = {"z": 10.0, "edits": []}
        b.record_edit(ed, "min_height_clamp", 13.0)
        b.record_edit(ed, "step_lattice_round", 13.1)
        b.record_edit(ed, "step_cap", 13.1)                         # zero edits are not recorded
        a = b.edit_attrs(10.0, ed)
        self.assertEqual(a, {"z_source_mm": 10000, "z_edits": "min_height_clamp:+3000;step_lattice_round:+100",
                             "z_displacement_mm": 3100})
        self.assertEqual(b.report["displacement"]["min_height_clamp"], {"count": 1, "max_abs_mm": 3000})

    def test_shore_upper_bounds_shore_raised_ground(self):
        """The advertised level-0 upper bound includes the emitted shore height in every cell a shore vertex
        touches (reviewer example: water 0 m, shoreline DTM -1 m raised to 0.051 m)."""
        from compiler.real.scene import Piece, SceneBuilder

        class Field:
            x0, y0, cell = 0.0, 0.0, 1.0

            def sample(self, x, y):
                return np.full(np.shape(x), -1.0)

            def upper(self, x, y):
                return np.full(np.shape(x), -1.0)
        b = self._b()
        b.field, b.wl = Field(), 0.0
        water = Piece("w", None, 0, box(0, 0, 2, 4), faces=np.array([box(0, 0, 2, 4)], dtype=object))
        land = Piece("l", None, 0, box(2, 0, 4, 4), faces=np.array([box(2, 0, 4, 4)], dtype=object))
        b._unowned = np.zeros(0, dtype=object)
        b.set_shore([water], [land], 0.0)
        x = np.array([2.0, 2.5, 1.5, 3.5])                          # shore vertex (2, 0); cells (2,0), (1,0); (3,2)
        y = np.array([0.0, 0.5, 0.5, 2.5])
        gz = b.ground_z(x, y)
        self.assertAlmostEqual(float(gz[0]), 0.051)
        up = np.maximum(np.maximum(b.field.upper(x, y), b.wl), b.shore_upper(x, y))
        self.assertTrue(np.all(up[:3] >= 0.051))                     # shore cells on both sides of the vertex
        self.assertEqual(float(up[3]), 0.0)                          # a cell no shore vertex touches
        v = np.column_stack([x, y, gz])
        self.assertEqual(b.shore_lift_mm(v), 1051)


class R05InterruptedRun(unittest.TestCase):
    def _builder(self, lower):
        from compiler.real.scene_no import NorwaySceneBuilder
        b = object.__new__(NorwaySceneBuilder)
        b.report = {"dropped": {}, "notes": []}
        b.P = {"min_gap_mm": 500}
        b.features = []
        faces = np.array([box(x, 0, x + 1, 8) for x in range(100)], dtype=object)
        line = shapely.LineString([(0, 4), (100, 4)])

        class Rec:
            key, props = "tun-1", {"name": "T"}
        e = {"r": {"rec": Rec(), "zfn": lambda x, y: np.zeros(np.shape(x)), "H": 6.0, "w": 8.0, "offset": 0.0,
                   "width_rule": "w", "height_rule": "h"}, "line": line}
        b.tun = [e]
        b._bore_runs = [(0, 0, 0.0, 100.0, line, box(0, 0, 100, 8))]
        b._bore_faces = [faces]
        b._tun_levels = {}
        b.level0_lower = lower
        b.dtm_prov = None
        b.prov = lambda *a, **k: None
        b._bore_sides = lambda idx: [np.array([[0.0, 0.0], [100.0, 0.0]]), np.array([[100.0, 8.0], [0.0, 8.0]])]
        added = []
        b._add = lambda source, key, cls, kind, v, t, attrs, prov, fp=None, **kw: added.append((key, cls, fp))
        return b, e, added

    def test_covered_run_is_emitted_with_its_emitted_footprint(self):
        import compiler.real.scene_no as SN
        b, e, added = self._builder(lambda x, y: np.full(np.shape(x), 20.0))
        orig = SN.combine_prov
        SN.combine_prov = lambda *a, **k: None
        try:
            b._bore(e)
        finally:
            SN.combine_prov = orig
        self.assertEqual(sorted(c for _, c, _ in added), ["tunnel_bore", "tunnel_road"])
        for _, _, fp in added:
            self.assertAlmostEqual(fp.area, 800.0)

    def test_run_with_uncovered_interior_strip_is_rejected_whole(self):
        """Old rule: cull the uncovered triangles, keep side walls and fp of the uncut run (detached lining)."""
        import compiler.real.scene_no as SN
        b, e, added = self._builder(lambda x, y: np.where((np.asarray(x) > 40) & (np.asarray(x) < 46), 3.0, 20.0))
        orig = SN.combine_prov
        SN.combine_prov = lambda *a, **k: None
        try:
            b._bore(e)
        finally:
            SN.combine_prov = orig
        self.assertEqual(added, [])
        self.assertEqual(b.report["dropped"], {"tunnel_runs_without_cover": 1})
        self.assertIn("tun-1 run 0-100 m rejected", b.report["notes"][0])


class R06Assertions(unittest.TestCase):
    def test_partial_assertion_vector_is_rejected_legacy_empty_normalized(self):
        from compiler.observations import Kind, Observation, ProvenanceError
        from compiler.tests.test_evidence import obs
        with self.assertRaises(ProvenanceError):
            obs(kind=Kind.OBSERVED, assertions=(("height", Kind.OBSERVED),))
        self.assertEqual(len(obs().assertions), 3)
        self.assertIsInstance(obs(), Observation)

    def test_trimmed_footprint_is_not_observed(self):
        from compiler.observations import Kind
        from compiler.real.scene import Piece, SceneBuilder
        src = box(0, 0, 10, 10)
        whole = Piece("bgt_pand", None, 0, box(0, 0, 10, 10.0005), src=src)       # snap-rounding only
        trimmed = Piece("bgt_pand", None, 0, box(0, 0, 10, 9.9), src=src)           # 10 cm cut by precedence
        self.assertEqual(SceneBuilder.footprint_kind(whole), Kind.OBSERVED)
        self.assertEqual(SceneBuilder.footprint_kind(trimmed), Kind.INFERRED)
        self.assertEqual(SceneBuilder.footprint_kind(Piece("x", None, 0, src)), Kind.INFERRED)   # no source

    def test_nvdb_relation_order_is_inferred(self):
        src = (Path(__file__).resolve().parents[1] / "real" / "scene_no.py").read_text()
        self.assertNotIn('("order", Kind.OBSERVED)', src)


if __name__ == "__main__":
    unittest.main()
