"""M3-T3: validator joint adjacency (continuity@2), walkable-only class semantics and kerb joints.

Fail-first: each defect fixture is shown FLAGGED and each clean control PASSES; the occlusion fix is shown necessary
by the mutation (occlusion disabled = continuity@1 behaviour) reproducing the M3-T2 artefact."""
import unittest

import numpy as np
import shapely

from compiler.validate import closure, continuity
from compiler.validate.artifacts import scene_from_features
from compiler.validate.policy import DEFAULT_POLICY as POL
from compiler.validate.policy import Policy


def strip(x0, x1, y0, y1, z, ny=4):
    """Up-facing strip, one cell across x, ny cells along y; z = f(x, y)."""
    ys = np.linspace(y0, y1, ny + 1)
    V = np.array([(x, y, z(x, y)) for y in ys for x in (x0, x1)], float)
    T = []
    for j in range(ny):
        a, b, c, d = 2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2
        T += [[a, b, c], [a, c, d]]
    return V, np.array(T, np.int64)


def F(fid, cls, VT, **attrs):
    return {"feature_id": fid, "class": cls, "V": VT[0], "T": VT[1], "attrs": attrs}


def subs(results):
    return {s["id"]: s for s in results}


STEEP = (lambda x, y: 5.0 * x)                   # slope 5 across the seams (quay / rock-cut DTM step)


class JointAdjacency(unittest.TestCase):
    def sliver_scene(self, mid_cls="terrain", gap=0.015):
        a = F("a", "road", strip(0.0, 4.0, 0, 4, STEEP), level=0)
        s = F("s", mid_cls, strip(4.0, 4.0 + gap, 0, 4, STEEP), level=0)
        b = F("b", "road", strip(4.0 + gap, 8.0, 0, 4, STEEP), level=0)
        return scene_from_features([a, s, b])

    def test_sliver_pairing_artefact_removed(self):
        # continuous surface (every seam has dz = 0): no step may be reported
        r = subs(continuity.run(self.sliver_scene(), POL))
        self.assertEqual(r["road_road_steps"]["status"], "NOT_CHECKED")   # a and b do not touch: no road_road joint
        self.assertLessEqual(r["kerb_steps"]["measured"]["max_step_m"], 1e-9)       # road | terrain seams: kerb kind
        self.assertGreater(r["joint_census"]["measured"]["excluded_matches"]["occluded_same_level"], 0)

    def test_mutation_without_occlusion_reproduces_artefact(self):
        # continuity@1 behaviour: a and b paired across the 15 mm sliver, dz = 5 x 0.015 = 0.075 m > 0.05 road limit
        r = subs(continuity.run(self.sliver_scene(), Policy(joint_occlusion_m=1e9)))
        self.assertEqual(r["road_road_steps"]["status"], "FAIL")
        self.assertAlmostEqual(r["road_road_steps"]["measured"]["max_step_m"], 0.075, places=6)

    def test_real_step_across_open_gap_still_flagged(self):
        # no occluding surface in the 15 mm gap: a real 0.2 m step is still a road_road joint step
        a = F("a", "road", strip(0.0, 4.0, 0, 4, lambda x, y: 0.0), level=0)
        b = F("b", "road", strip(4.015, 8.0, 0, 4, lambda x, y: 0.2), level=0)
        r = subs(continuity.run(scene_from_features([a, b]), POL))
        self.assertEqual(r["road_road_steps"]["status"], "FAIL")
        self.assertAlmostEqual(r["road_road_steps"]["measured"]["max_step_m"], 0.2, places=9)

    def test_real_step_beside_a_sliver_still_flagged(self):
        # the sliver is continuous with a but b is 0.2 m higher: the sliver|b joint carries the step
        a = F("a", "road", strip(0.0, 4.0, 0, 4, lambda x, y: 0.0), level=0)
        s = F("s", "terrain", strip(4.0, 4.015, 0, 4, lambda x, y: 0.0), level=0)
        b = F("b", "road", strip(4.015, 8.0, 0, 4, lambda x, y: 0.2), level=0)
        r = subs(continuity.run(scene_from_features([a, s, b]), POL))
        self.assertAlmostEqual(r["kerb_steps"]["measured"]["max_step_m"], 0.2, places=9)

    def test_other_level_is_never_occluded(self):
        # a deck (level 1) 3 mm off a road whose boundary is shared with level-0 terrain: the bridge end joint stays
        a = F("a", "road", strip(0.0, 4.0, 0, 4, lambda x, y: 0.0), level=0)
        t = F("t", "terrain", strip(4.0, 8.0, 0, 4, lambda x, y: 0.0), level=0)
        d = F("d", "road", strip(4.003, 12.0, 0, 4, lambda x, y: 0.5), level=1)
        r = subs(continuity.run(scene_from_features([a, t, d]), POL))
        self.assertEqual(r["bridge_end_steps"]["status"], "FAIL")
        self.assertAlmostEqual(r["bridge_end_steps"]["measured"]["max_step_m"], 0.5, places=9)


def wall_x(x, y0, y1, z0, z1):
    """Vertical quad in the plane x = const, facing +x."""
    V = np.array([(x, y0, z0), (x, y1, z0), (x, y1, z1), (x, y0, z1)], float)
    return V, np.array([[0, 1, 2], [0, 2, 3]], np.int64)


class ClosureAdjacency(unittest.TestCase):
    """wall_closure@3: an edge joined to a coincident neighbour narrower than the 5 cm probe is not a high edge; the
    neighbour's far edge is judged instead (Bergen TIN tunnel-mouth artefact, 2.3 cm road wedge)."""
    def scene(self, with_wall=True):
        # extent 8 x 20 m: the seams at x = 4 are 4 m from the region edge (boundary_m = 2 m declares open boundaries)
        t = F("t", "terrain", strip(0.0, 4.0, -10, 10, lambda x, y: 1.0, ny=20), level=0)
        s = F("s", "road", strip(4.0, 4.03, -10, 10, lambda x, y: 1.0, ny=20), level=0)
        lo = F("lo", "road", strip(4.03, 8.0, -10, 10, lambda x, y: 0.0, ny=20), level=0)
        feats = [t, s, lo] + ([F("w", "tunnel_portal", wall_x(4.03, -10, 10, 0.0, 1.0), level=0)] if with_wall else [])
        return scene_from_features(feats)

    def step(self, scene):
        return subs(closure.run(scene, POL))["step_edge_closure"]

    def test_sliver_neighbour_joins_and_far_edge_is_closed(self):
        r = self.step(self.scene())
        self.assertLessEqual(r["measured"].get("unclosed_m", 0.0), 1e-9)

    def test_far_edge_without_wall_still_fails(self):
        r = self.step(self.scene(with_wall=False))
        self.assertEqual(r["status"], "FAIL")
        self.assertGreater(r["measured"]["unclosed_m"], 15.9)            # the sliver's far edge (16 m off the boundary)

    def test_mutation_probe_only_reproduces_artefact(self):
        orig = closure._adjacent_joined
        closure._adjacent_joined = lambda es, policy: np.zeros(len(es["P"]), bool)
        try:
            r = self.step(self.scene())
        finally:
            closure._adjacent_joined = orig
        self.assertEqual(r["status"], "FAIL")          # the terrain edge at x = 4 read as an uncovered 1 m step


class KerbJointSemantics(unittest.TestCase):
    """Decision P: road_road_steps applies to drivable pairs only; drivable | footway is a kerb joint."""
    def scene(self, side_cls):
        a = F("a", "road", strip(0.0, 4.0, 0, 4, lambda x, y: 0.0), level=0)
        b = F("b", side_cls, strip(4.0, 8.0, 0, 4, lambda x, y: 0.10), level=0)
        return subs(continuity.run(scene_from_features([a, b]), POL))

    def test_footway_kerb_is_a_kerb_joint(self):
        r = self.scene("footway")
        self.assertEqual(r["road_road_steps"]["status"], "NOT_CHECKED")
        self.assertEqual(r["kerb_steps"]["status"], "PASS")
        self.assertAlmostEqual(r["kerb_steps"]["measured"]["max_step_m"], 0.10, places=9)

    def test_same_step_between_two_drivable_roads_fails(self):
        r = self.scene("road")
        self.assertEqual(r["road_road_steps"]["status"], "FAIL")

    def test_kerb_over_walk_limit_fails(self):
        a = F("a", "road", strip(0.0, 4.0, 0, 4, lambda x, y: 0.0), level=0)
        b = F("b", "footway", strip(4.0, 8.0, 0, 4, lambda x, y: 0.40), level=0)
        r = subs(continuity.run(scene_from_features([a, b]), POL))
        self.assertEqual(r["kerb_steps"]["status"], "FAIL")


class WalkableClass(unittest.TestCase):
    def test_bgt_functie_mapping(self):
        from compiler.real import kerbs
        P = {"walkable_class": True}
        for f in ("voetpad", "voetpad op trap", "fietspad", "voetgangersgebied", "ruiterpad"):
            self.assertEqual(kerbs.surface_class(P, "bgt_wegdeel", {"functie": f}, "road"), "footway", f)
        for f in ("rijbaan lokale weg", "parkeervlak", "OV-baan", "woonerf", "inrit"):
            self.assertEqual(kerbs.surface_class(P, "bgt_wegdeel", {"functie": f}, "road"), "road", f)
        self.assertEqual(kerbs.surface_class({}, "bgt_wegdeel", {"functie": "voetpad"}, "road"), "road")   # switch off


def _kerb_dtm():
    from compiler.tests.test_m3t import _dtm
    return _dtm(lambda X, Y: 2.0 + 0.01 * (X - 1000.0) + np.where((X > 1010.1) & (X < 1018.1), 0.0, 0.10))


class KerbDomains(unittest.TestCase):
    """KerbTinField: a 0.10 m kerb in the DTM survives as a height difference at the carriageway boundary (two
    domain TINs); the single M3-T2 TIN with M2 grading smears it (fail-first)."""
    P = {"drape_cell_mm": 2000, "terrain_fine_cell_mm": 500, "terrain_max_error_mm": 10, "terrain_mode": "adaptive",
         "terrain_mesh": "tin", "terrain_tin_step_mm": 8000, "road_grading_window_cells": 3, "kerbs": "dtm"}
    CAR = shapely.box(1010.1, 2000.0, 1018.1, 2032.0)
    WALK = shapely.box(1007.1, 2000.0, 1021.1, 2032.0).difference(CAR)
    Y = np.linspace(2004.0, 2028.0, 25)

    def test_kerb_survives_two_domains(self):
        from compiler.real import terrain_adaptive
        from compiler.tests.test_m3t import BBOX
        f = terrain_adaptive.prepare_field(_kerb_dtm(), BBOX, self.P, [self.CAR, self.WALK], [self.CAR])
        self.assertIsInstance(f, terrain_adaptive.KerbTinField)
        x = np.full(len(self.Y), 1010.1)
        d = f.sample_r(x, self.Y) - f.sample_c(x, self.Y)
        self.assertLess(np.abs(d - 0.10).max(), 0.025)
        self.assertTrue(f.observed_both(x, self.Y).all())
        # per-domain bound at observed nodes (eps = 10 mm)
        ny, nx = f.zf.shape
        J, I = np.mgrid[0:ny, 0:nx]
        X, Yn = f.x0 + (I.ravel() + 0.5) * f.fcell, f.y0 + (J.ravel() + 0.5) * f.fcell
        z = _kerb_dtm().z[::-1, :].ravel()
        inc = shapely.contains_xy(self.CAR, X, Yn)
        walk = shapely.contains_xy(self.WALK, X, Yn)
        # graded domains: compare with the raw kerb plane (grading of a plane over its own domain is exact inside)
        far_c = inc & (np.abs(X - 1014.1) < 1.5)
        far_r = ~inc & ~walk
        self.assertLess(np.abs(f.sample_c(X[far_c], Yn[far_c]) - z[far_c]).max(), 0.010 + 1e-9)
        self.assertLess(np.abs(f.sample_r(X[far_r], Yn[far_r]) - z[far_r]).max(), 0.010 + 1e-9)

    def test_single_tin_smears_the_kerb(self):
        from compiler.real import terrain_adaptive
        from compiler.tests.test_m3t import BBOX
        P = dict(self.P, kerbs=None)
        f = terrain_adaptive.prepare_field(_kerb_dtm(), BBOX, P, [self.CAR, self.WALK])
        self.assertNotIsInstance(f, terrain_adaptive.KerbTinField)
        x = np.full(len(self.Y), 1010.1)
        d = f.sample(x + 0.25, self.Y) - f.sample(x - 0.25, self.Y)        # across the edge, half a pixel each side
        self.assertLess(np.abs(d).max(), 0.06)                             # graded single surface: no 0.10 m step


class KerbComponents(unittest.TestCase):
    def test_components_of_shared_edges(self):
        from compiler.real.kerbs import _components
        uk = np.array([1, 2, 3, 7, 8, 9], np.int64)
        c = _components(uk, np.array([1, 2, 7, 8]), np.array([2, 3, 8, 9]))
        self.assertEqual(c[0], c[1]); self.assertEqual(c[1], c[2])
        self.assertEqual(c[3], c[4]); self.assertEqual(c[4], c[5])
        self.assertNotEqual(c[0], c[3])


class KerbBlend(unittest.TestCase):
    def test_blend_exact_at_vertices_zero_beyond_reach(self):
        from compiler.real.kerbs import _Blend
        ea, eb = np.array([[0.0, 0.0], [1.0, 0.0]]), np.array([[1.0, 0.0], [2.0, 0.0]])
        uk = np.array([10, 11, 12]); ka, kb = np.array([10, 11]), np.array([11, 12])
        b = _Blend(ea, eb, uk, ka, kb, np.array([-0.2, -0.1, 0.0]), 1.0)
        v = b(np.array([0.0, 1.0, 2.0, 0.5, 0.0, 0.0]), np.array([0.0, 0.0, 0.0, 0.0, 0.5, 1.5]))
        np.testing.assert_allclose(v, [-0.2, -0.1, 0.0, -0.15, -0.1, 0.0], atol=1e-12)


def octa_proxy(cx, cy, z0, z1, r=0.2):
    """M3-V2-style PHYSICAL instance proxy: open 8-sided prism + top cap (walls outward, cap up)."""
    a = np.arange(8) * np.pi / 4
    ring = np.column_stack([cx + r * np.cos(a), cy + r * np.sin(a)])
    V = np.vstack([np.column_stack([ring, np.full(8, z1)]), np.column_stack([ring, np.full(8, z0)]),
                   [[cx, cy, z1]]])
    T = [[16, k, (k + 1) % 8] for k in range(8)]
    for k in range(8):
        b = (k + 1) % 8
        T += [[k + 8, b + 8, b], [k + 8, b, k]]
    return V, np.array(T, np.int64)


class CentrelinesByClass(unittest.TestCase):
    """continuity@3: the centreline population is selected by class (LINE_CLASSES), not by 'no triangles'."""
    def scene(self, with_centreline):
        road = F("r", "road", strip(0.0, 10.0, 0, 4, lambda x, y: 0.0), level=0)
        bench = F("b", "bench", (np.zeros((0, 3)), np.zeros((0, 3), np.int64)), level=0)
        feats = [road, bench]
        lines = {"b": np.array([[2.0, 5.0, 0.5], [3.5, 5.0, 0.5]])}         # off any surface: would fail as a centreline
        if with_centreline:
            feats.append(F("c", "road_centerline", (np.zeros((0, 3)), np.zeros((0, 3), np.int64)), level=0))
            lines["c"] = np.array([[0.5, 2.0, 0.0], [9.5, 2.0, 0.0]])
        return scene_from_features(feats, lines=lines)

    def test_bench_line_is_not_a_centreline(self):
        r = subs(continuity.run(self.scene(False), POL))["centreline_profile"]
        self.assertEqual(r["status"], "NOT_CHECKED")
        r = subs(continuity.run(self.scene(True), POL))["centreline_profile"]
        self.assertEqual(r["status"], "PASS")
        self.assertEqual(r["measured"]["centrelines"], 1)
        self.assertEqual(r["measured"]["line_features_other_classes"], 1)

    def test_mutation_shape_rule_counts_the_bench(self):
        from compiler.validate import continuity as C
        orig = C.LINE_CLASSES
        C.LINE_CLASSES = ("road_centerline", "bench")                # = "every zero-triangle feature" here
        try:
            r = subs(C.run(self.scene(False), POL))["centreline_profile"]
        finally:
            C.LINE_CLASSES = orig
        self.assertEqual(r["status"], "FAIL")


class InstanceProxiesAreSolids(unittest.TestCase):
    """wall_closure@4 / coverage@4: a PHYSICAL instance proxy cap is an obstacle top, not a floor needing closure, and
    adds no level-0 ground ring; real unclosed edges next to it still fail."""
    def scene(self, tree=True, step=False):
        t = F("t", "terrain", strip(0.0, 8.0, -10, 10, lambda x, y: 0.0, ny=20), level=0)
        feats = [t]
        if step:   # an unclosed 0.5 m step: a higher terrain strip with no wall
            feats.append(F("u", "terrain", strip(8.0, 16.0, -10, 10, lambda x, y: 0.5, ny=20), level=0))
        if tree:
            feats.append(F("tree1", "tree", octa_proxy(4.0, 0.0, -0.5, 3.0), level=0))
        return scene_from_features(feats)

    def need(self, sc):
        return subs(closure.run(sc, POL))["step_edge_closure"]["measured"]["needs_closure_m"]

    def test_cap_needs_no_closure_and_adds_no_ring(self):
        from compiler.validate import coverage
        self.assertAlmostEqual(self.need(self.scene(True)), self.need(self.scene(False)), places=9)
        a = subs(coverage.run(self.scene(True), POL))["ground_holes"]["measured"]
        b = subs(coverage.run(self.scene(False), POL))["ground_holes"]["measured"]
        self.assertEqual(a.get("level0_interior_rings"), b.get("level0_interior_rings"))

    def test_mutation_cap_as_floor(self):
        orig = closure.SOLIDS
        closure.SOLIDS = tuple(closure.PRISMS)
        try:
            n = self.need(self.scene(True))
        finally:
            closure.SOLIDS = orig
        self.assertGreater(n, self.need(self.scene(False)) + 1.0)     # the cap rim read as a 3.0 m high edge

    def test_real_step_beside_tree_still_fails(self):
        r = subs(closure.run(self.scene(True, step=True), POL))["step_edge_closure"]
        self.assertEqual(r["status"], "FAIL")


class ContinuousClamp(unittest.TestCase):
    """M3-T3: the TIN-mode deck clamp reference is >= the cell bound everywhere in the cell and continuous."""
    def test_majorant_and_continuity(self):
        from types import SimpleNamespace
        from compiler.real.scene import SceneBuilder
        rng = np.random.default_rng(3)
        cm = rng.uniform(0.0, 3.0, (6, 7))
        fld = SimpleNamespace(x0=0.0, y0=0.0, cell=2.0, z=np.zeros((7, 8)))
        sb = SimpleNamespace(field=fld, level0_cell_max=lambda ii, jj: cm[np.asarray(jj), np.asarray(ii)])
        fn = lambda x, y, ci, cj: SceneBuilder.level0_cell_bound_bilinear(sb, x, y, ci, cj)   # noqa: E731
        ci, cj = rng.integers(0, 7, 2000), rng.integers(0, 6, 2000)
        x, y = (ci + rng.uniform(0, 1, 2000)) * 2.0, (cj + rng.uniform(0, 1, 2000)) * 2.0
        self.assertTrue((fn(x, y, ci, cj) >= cm[cj, ci] - 1e-12).all())
        # shared vertical edge x = 2 (ci + 1): both cells give the same value
        yy = rng.uniform(0, 12, 200)
        cjj = np.floor(yy / 2.0).astype(int)
        a = fn(np.full(200, 6.0), yy, np.full(200, 2), cjj)
        b = fn(np.full(200, 6.0), yy, np.full(200, 3), cjj)
        self.assertLess(np.abs(a - b).max(), 1e-12)
        # the per-cell constant (M2 rule) jumps across the same edge
        self.assertGreater(np.abs(cm[cjj, 2] - cm[cjj, 3]).max(), 0.5)


if __name__ == "__main__":
    unittest.main()
