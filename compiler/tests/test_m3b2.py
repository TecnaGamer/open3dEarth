"""M3-B2 tests: one height per (building, vertex), steps as ONE steep ramp on shared nodes (DESIGN_M3B2.md).

Oracles read only the emitted meshes (independent of mesher internals):
  * tilted_self_overlap: the up-facing triangles of ONE building, sheared by the validation-up tilt (x' = x + tau z,
    tau = +-3.5e-4 rad in x and y, the M3-B measured bound), must not overlap in plan beyond the validator floor
    (1e-6 m2). This is the root invariant behind validate.geometry self_overlap_2p5d on the shipped quanta.
  * single_valued: no plan vertex of a building's roof carries two heights.
  * pair_violations (test_m3b): owner pairs identical or > T apart with one sign at every shared vertex.
Fail-first: the vertical-step policy (steps='walls', what a one-owner shell with vertical steps is) must be detected
by tilted_self_overlap on the same fixtures the default mesher passes.
Run: <venv python> -I -B -m unittest compiler.tests.test_m3b2
"""
import unittest

import numpy as np
import shapely

from compiler.real import buildings_detail as bd
from compiler.tests.test_m3b import pair_violations, top_at, zero_ground

TAU = 3.5e-4
FLOOR = 1e-6
VSIN = 0.0174524


def _up(V, T):
    n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    return T[n[:, 2] > VSIN * np.linalg.norm(n, axis=1)]


def tilted_self_overlap(bm) -> float:
    """Max over 4 tilt directions of (sum of plan areas - union area) of the up-facing triangles (m2)."""
    worst = 0.0
    U = _up(bm.verts, bm.tris)
    for dx, dy in ((TAU, 0), (-TAU, 0), (0, TAU), (0, -TAU)):
        V = bm.verts.copy()
        V[:, 0] += dx * V[:, 2]
        V[:, 1] += dy * V[:, 2]
        polys = [shapely.Polygon(V[t, :2]) for t in U]
        s = sum(p.area for p in polys)
        worst = max(worst, s - shapely.union_all(polys).area)
    return worst


def single_valued(bm) -> bool:
    tops = {}
    for t in _up(bm.verts, bm.tris):
        for k in t:
            tops.setdefault((bm.verts[k, 0], bm.verts[k, 1]), set()).add(bm.verts[k, 2])
    return all(len(z) == 1 for z in tops.values())


def faces_model(spec, lines):
    """spec: [(polygon, z, fid)] flat evidence faces; lines: interior roof lines."""
    return bd.RoofModel([bd.RoofFace(p, (0.0, 0.0, z), f) for p, z, f in spec],
                        [shapely.LineString(l) for l in lines], "3dbag_lod22", None, {})


A = shapely.box(0, 0, 10, 8)
FIXTURES = {
    # oblique step from ring to ring (M3-B: flat band caps left the lower face touching the step end on the ring)
    "oblique": faces_model([(shapely.Polygon([(-1, -1), (4, -1), (6, 9), (-1, 9)]), 9.0, "p:0"),
                            (shapely.Polygon([(4, -1), (11, -1), (11, 9), (6, 9)]), 6.0, "p:1")],
                           [[(4, -1), (6, 9)]]),
    # tower corner: the step turns at an interior vertex (L-shaped lower face)
    "corner": faces_model([(shapely.box(-1, -1, 5, 4), 12.0, "p:0"),
                           (shapely.Polygon([(5, -1), (11, -1), (11, 9), (-1, 9), (-1, 4), (5, 4)]), 6.0, "p:1")],
                          [[(5, -1), (5, 4), (-1, 4)]]),
    # lower-face switch at a T junction (6 m and 7 m below a 9 m part; 1 m step between the two low parts)
    "tee": faces_model([(shapely.box(-1, -1, 5, 9), 9.0, "p:0"), (shapely.box(5, -1, 11, 4), 6.0, "p:1"),
                        (shapely.box(5, 4, 11, 9), 7.0, "p:2")],
                       [[(5, -1), (5, 9)], [(5, 4), (11, 4)]]),
}


class TestContinuousRoofs(unittest.TestCase):
    def test_vertical_steps_detected_ramps_pass(self):
        """Fail-first per fixture: steps='walls' (vertical step walls in one owner) is caught by the tilt oracle; the
        default mesher is single-valued, passes the oracle, keeps the top height and a closed shell."""
        for name, m in FIXTURES.items():
            with self.subTest(name):
                items = [bd.Item("A", A, 0.0, m, zero_ground)]
                walls = bd.mesh_block(items, steps="walls")[0]
                self.assertFalse(single_valued(walls))
                self.assertGreater(tilted_self_overlap(walls), FLOOR, "invalid fixture not detected")
                res = bd.mesh_block(items)[0]
                self.assertTrue(single_valued(res), "a roof vertex has two heights")
                self.assertLessEqual(tilted_self_overlap(res), FLOOR)
                self.assertEqual(res.stats["roof_mm"], int(max(f.plane[2] for f in m.faces) * 1000))
                self.assertGreater(res.stats["roof_band_mm2"], 0)
                bd._check_shell(res.verts, res.tris, 0.0, name)

    def test_ramp_is_local(self):
        """The band keeps the ramp narrow: away from the step (> 3 band widths) the lower part keeps its height."""
        items = [bd.Item("A", A, 0.0, FIXTURES["tee"], zero_ground)]
        res = bd.mesh_block(items)[0]
        V = res.verts[_up(res.verts, res.tris).ravel()]
        far = V[(V[:, 0] > 7.0) & (V[:, 1] < 3.0)]
        self.assertTrue(len(far) and np.all(np.abs(far[:, 2] - 6.0) < 1e-9))
        band = res.stats["roof_band_mm2"] / 1e6
        self.assertLess(band, 0.15 * A.area)

    def test_party_neighbour_and_lineage(self):
        """A stepped pand next to a flat neighbour: gate rule on the shared vertices, tilt oracle per building, part
        ids are the evidence face ids, independent of item order (identity = pand key)."""
        B = shapely.box(10, 0, 16, 8)
        def run(order):
            its = [bd.Item("A", A, 0.0, FIXTURES["corner"], zero_ground),
                   bd.Item("B", B, 0.0, bd.flat_model(6.5), zero_ground)]
            its = [its[k] for k in order]
            r = bd.mesh_block(its)
            return {its[k].key: r[k] for k in range(2)}
        r1, r2 = run([0, 1]), run([1, 0])
        self.assertFalse(pair_violations({k: top_at(v.verts) for k, v in r1.items()}))
        for k in r1:
            self.assertLessEqual(tilted_self_overlap(r1[k]), FLOOR)
            self.assertTrue(np.array_equal(r1[k].verts, r2[k].verts) and np.array_equal(r1[k].tris, r2[k].tris))
            self.assertEqual(r1[k].stats["roof_part_ids"], r2[k].stats["roof_part_ids"])
        self.assertEqual(r1["A"].stats["roof_part_ids"], "p:0;p:1")

    def test_merge_close_keeps_rings(self):
        """Needle removal: curve-made vertices within MERGE_M merge; ring vertices never move and the ring stays the
        same point set on the same lines (a crossing on the ring may only slide onto a ring vertex)."""
        ring = shapely.box(0, 0, 10, 8).boundary
        base = shapely.union_all([ring, shapely.LineString([(5, 0), (5, 8)])])
        curves = [shapely.LineString([(0.0007, -1), (0.0007, 9)]),            # crosses the ring 0.7 mm from corners
                  shapely.LineString([(4.9995, 2), (6, 2.0004)])]            # ends 0.5 mm from the roof line
        noded = shapely.union_all([base] + curves)
        out = bd._merge_close(noded, shapely.get_coordinates(base), ring)
        P = shapely.get_coordinates(out)
        u = np.unique(np.round(P, 12), axis=0)
        d = np.hypot(u[:, None, 0] - u[None, :, 0], u[:, None, 1] - u[None, :, 1])
        np.fill_diagonal(d, np.inf)
        self.assertGreater(d.min(), bd.MERGE_M, "two vertices closer than MERGE_M remain")
        for x, y in shapely.get_coordinates(ring):
            self.assertTrue(np.any(np.all(np.abs(u - (x, y)) < 1e-12, axis=1)), "a ring vertex moved")
        on_ring = shapely.dwithin(ring, shapely.points(u), 1e-9)
        self.assertTrue(np.all(shapely.dwithin(shapely.box(0, 0, 10, 8).boundary, shapely.points(u[on_ring]), 1e-12)))
        polys = shapely.get_parts(shapely.polygonize(shapely.get_parts(out)))
        self.assertAlmostEqual(float(shapely.area(polys).sum()), 80.0, places=6)

    def test_semantics_provenance(self):
        """Property-level provenance and content classes take only the declared values."""
        items = [bd.Item("A", A, 0.0, FIXTURES["oblique"], zero_ground)]
        st = bd.mesh_block(items)[0].stats
        s = bd.semantics_nl(FIXTURES["oblique"], 0.0, st["roof_mm"], st, "INFERRED")
        self.assertEqual((s["roof_content_class"], s["wall_content_class"], s["facade_content_class"]),
                         ("PHYSICAL", "PHYSICAL", "VISUAL-ONLY"))
        allowed = {"observed", "inferred", "procedural", "unknown"}
        for k in ("roof_shape_prov", "height_prov", "material_prov"):
            self.assertIn(s[k], allowed)
        self.assertEqual(s["roof_shape_prov"], "inferred")             # a ramp band replaced part of the evidence
        self.assertIn("step_or_raise_ramp_band", s["part_lineage"])
        d = bd.semantics_nl(None, 0.0, 6000, {}, "INFERRED", replaced="ramp triangle too steep")
        self.assertEqual(d["roof_shape_prov"], "inferred")
        self.assertIn("replaced:flat_lod1_top", d["part_lineage"])
        self.assertEqual(bd.semantics_nl(None, 0.0, 6000)["roof_shape_prov"], "unknown")


if __name__ == "__main__":
    unittest.main()
