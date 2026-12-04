"""M3-B3 tests: ramp heights as ONE Lipschitz field (no chained raises), sliver-free ramp triangulation
(DESIGN_M3B2.md, section M3-B3).

Oracles read only the emitted mesh and the evidence model (independent of the mesher's internals: the evidence
ramp target is computed here by dense sampling, not with the module's cone formula):
  * flood_mm: max over roof vertices (beyond the M3-B ring-clear zone) of (z - Z*), Z* = the SLOPE_MAX-Lipschitz upper envelope of the evidence faces
    (each face's plane inside it, cones of its densely sampled boundary outside). With no neighbour and the ground
    far below, no construction rule applies, so every roof vertex must lie on or below Z* (+ rounding).
  * spike_area: plan area of up-facing roof triangles whose centroid departs from Z* by more than 1 m.
  * lipschitz_mm: max over roof vertex pairs of |dz| - SLOPE_MAX x plan distance.
Fail-first (greenfield oracle check): a deliberately spiky roof (one roof vertex raised 4 m into a fin, the M3-B2
defect's shape) must be rejected by the same oracles that the delivered meshes pass.
Run: <venv python> -I -B -m unittest discover -s compiler/tests -t . -p "test_m3b3.py"
"""
import unittest

import numpy as np
import shapely

from compiler.real import buildings_detail as bd
from compiler.tests.test_m3b import zero_ground
from compiler.tests.test_m3b2 import FIXTURES, faces_model, single_valued, tilted_self_overlap, FLOOR

S = bd.SLOPE_MAX
SIN1 = 0.0174524


def _up(V, T):
    n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    return T[n[:, 2] > SIN1 * np.linalg.norm(n, axis=1)]


def evidence_target(model, P, step=0.01):
    """Z* at plan points P (m): brute force over face interiors (plane) and boundary samples every `step` m."""
    out = np.full(len(P), -np.inf)
    for f in model.faces:
        a, b, c = f.plane
        inside = shapely.contains_xy(f.poly.buffer(1e-9), P[:, 0], P[:, 1])
        out = np.where(inside, np.maximum(out, a * P[:, 0] + b * P[:, 1] + c), out)
        ring = f.poly.exterior
        Q = np.asarray([ring.interpolate(s).coords[0] for s in np.arange(0.0, ring.length, step)])
        zq = a * Q[:, 0] + b * Q[:, 1] + c
        d = np.hypot(P[:, None, 0] - Q[None, :, 0], P[:, None, 1] - Q[None, :, 1])
        out = np.maximum(out, (zq[None, :] - S * d).max(1))
    return out


def roof_vertices(bm):
    U = _up(bm.verts, bm.tris)
    return bm.verts[np.unique(U.ravel())]


def flood_mm(bm, model, geom):
    """Vertices within 2 x RING_CLEAR_M of the ring are excluded: there the M3-B ring-clear connectors move roof
    lines by construction (not a ramp raise)."""
    V = roof_vertices(bm)
    V = V[shapely.distance(shapely.boundary(geom), shapely.points(V[:, :2])) > 2 * bd.RING_CLEAR_M + 1e-6]
    return float(((V[:, 2] - evidence_target(model, V[:, :2])) * 1000.0).max())


def spike_area(bm, model, geom, dev=1.0):
    """Centroids within 2 x RING_CLEAR_M of the ring are excluded, as in flood_mm (ring-clear connectors and the
    sliver rule's mm-cm raises there are constructions, measured on real data by tools/eval/m3b3_spike.py)."""
    U = _up(bm.verts, bm.tris)
    a, b, c = bm.verts[U[:, 0]], bm.verts[U[:, 1]], bm.verts[U[:, 2]]
    area = 0.5 * np.cross(b - a, c - a)[:, 2]
    cen = (a + b + c) / 3.0
    far = shapely.distance(shapely.boundary(geom), shapely.points(cen[:, :2])) > 2 * bd.RING_CLEAR_M + 1e-6
    return float(area[far & (np.abs(cen[:, 2] - evidence_target(model, cen[:, :2])) > dev)].sum())


def near_vertical(bm):
    """Non-wall triangles within 1 deg of vertical (the validators' vertical class: a plan gap in the roof)."""
    n = np.cross(bm.verts[bm.tris[:, 1]] - bm.verts[bm.tris[:, 0]], bm.verts[bm.tris[:, 2]] - bm.verts[bm.tris[:, 0]])
    L = np.linalg.norm(n, axis=1)
    return int(((np.abs(n[:, 2]) > 1e-12 * L) & (np.abs(n[:, 2]) <= SIN1 * L)).sum())


def lipschitz_mm(bm):
    V = roof_vertices(bm)
    d = np.hypot(V[:, None, 0] - V[None, :, 0], V[:, None, 1] - V[None, :, 1])
    return float(((np.abs(V[:, None, 2] - V[None, :, 2]) - S * d) * 1000.0).max())


def spiky(bm, geom, dz=4.0):
    """The invalid fixture: the roof vertex farthest from the ring raised by dz (a fin)."""
    V = bm.verts.copy()
    U = np.unique(_up(V, bm.tris).ravel())
    k = U[np.argmax(shapely.distance(shapely.boundary(geom), shapely.points(V[U, :2])))]
    V[k, 2] += dz
    return bd.BuildingMesh(V, bm.tris, dict(bm.stats))


A = shapely.box(0, 0, 10, 8)
# tower beside a low wing whose ring has near-collinear vertices (plan-CDT slivers next to the step: the M3-B2
# slope rule chained raises through such slivers; LOCAL-MEASURED in handoffs/M3-B3-*.md)
ZIG = shapely.Polygon([(0, 0)] + [(x, 0.004 * (k % 2)) for k, x in enumerate(np.arange(0.7, 20, 0.7))] +
                      [(20, 0), (20, 12), (0, 12)])
TOWER = faces_model([(shapely.box(6, 3, 11, 9), 40.0, "t:0"),
                     (shapely.difference(shapely.box(-1, -1, 21, 13), shapely.box(6, 3, 11, 9)), 6.0, "t:1")],
                    [[(6, 3), (11, 3), (11, 9), (6, 9), (6, 3)]])


class TestRampField(unittest.TestCase):
    def cases(self):
        out = [(name, A, m) for name, m in FIXTURES.items()]
        out.append(("tower_zigzag", ZIG, TOWER))
        return out

    def test_no_flood_no_spike_lipschitz(self):
        """Every delivered roof vertex lies on / below the evidence ramp target, no triangle departs from it by
        > 1 m, roof heights are SLOPE_MAX-Lipschitz, tilt oracle and single-valued roofs as in M3-B2."""
        for name, geom, m in self.cases():
            with self.subTest(name):
                res = bd.mesh_block([bd.Item("A", geom, 0.0, m, zero_ground)])[0]
                self.assertLessEqual(flood_mm(res, m, geom), 2.0)
                self.assertLessEqual(spike_area(res, m, geom), 1e-6)
                self.assertLessEqual(lipschitz_mm(res), 2.0)
                self.assertEqual(near_vertical(res), 0)
                self.assertTrue(single_valued(res))
                self.assertLessEqual(tilted_self_overlap(res), FLOOR)
                bd._check_shell(res.verts, res.tris, 0.0, name)
                self.assertEqual(res.stats["roof_mm"], int(max(f.plane[2] for f in m.faces) * 1000))

    def test_spiky_fixture_rejected(self):
        """Fail-first: the same oracles reject a spiky roof (a 4 m fin on one roof vertex)."""
        for name, geom, m in self.cases():
            with self.subTest(name):
                res = bd.mesh_block([bd.Item("A", geom, 0.0, m, zero_ground)])[0]
                bad = spiky(res, geom)
                self.assertGreater(flood_mm(bad, m, geom), 1000.0, "invalid fixture not detected (flood)")
                self.assertGreater(spike_area(bad, m, geom), 0.0, "invalid fixture not detected (spike)")

    def test_seg_cone_matches_dense_sampling(self):
        """The module's closed-form segment cone equals brute-force sampling (independent check of the formula)."""
        rng = np.random.default_rng(7)
        A_, B_ = rng.uniform(-5, 5, (50, 2)), rng.uniform(-5, 5, (50, 2))
        zA, zB = rng.uniform(0, 30, 50), rng.uniform(0, 30, 50)
        P = rng.uniform(-8, 8, (50, 2))
        got = bd.seg_cone(P, A_, B_, zA, zB)
        t = np.linspace(0, 1, 20001)
        Q = A_[:, None, :] + t[None, :, None] * (B_ - A_)[:, None, :]
        zq = zA[:, None] + t[None, :] * (zB - zA)[:, None]
        ref = (zq - S * np.hypot(Q[:, :, 0] - P[:, None, 0], Q[:, :, 1] - P[:, None, 1])).max(1)
        self.assertTrue(np.all(got >= ref - 1e-9) and np.all(got - ref < 2e-3))

    def test_deterministic_ring_unchanged(self):
        """Double run byte-identical; no roof vertex near the footprint ring lacks a wall column down to the base,
        i.e. Steiner points never land on / next to the ring (they stay REFINE_DMIN_M inside faces)."""
        items = [bd.Item("A", ZIG, 0.0, TOWER, zero_ground)]
        r1, r2 = bd.mesh_block(items)[0], bd.mesh_block(items)[0]
        self.assertTrue(np.array_equal(r1.verts, r2.verts) and np.array_equal(r1.tris, r2.tris))
        ring = shapely.boundary(ZIG)
        V = roof_vertices(r1)
        near = V[shapely.distance(ring, shapely.points(V[:, :2])) < 0.5 * bd.REFINE_DMIN_M]
        base = {(round(x, 9), round(y, 9)) for x, y, z in r1.verts if abs(z) < 1e-9}
        self.assertFalse([p for p in near if (round(p[0], 9), round(p[1], 9)) not in base])
        self.assertGreater(len(r1.verts), 0)


if __name__ == "__main__":
    unittest.main()
