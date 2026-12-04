"""M3-T tests: error-bounded adaptive terrain (compiler/real/DESIGN_M3T.md) and visual crease normals.
Synthetic only (delivered releases are measured by tools/terrain_eval/m3t_measure.py and compiler/validate).
Run: <venv python> -I -B -m unittest compiler.tests.test_m3t
"""
import unittest

import numpy as np
import shapely

from compiler.real import meshing, terrain_adaptive
from compiler.real.sources import DTM
from compiler.real.terrain import build_field

BBOX = (1000.0, 2000.0, 1032.0, 2032.0)      # 32 m square, 0.5 m DTM -> 64 x 64 pixels
RES = 0.5
CELL = 2.0
EPS = 0.10


def _dtm(fn):
    xs = BBOX[0] + (np.arange(64) + 0.5) * RES
    ys = BBOX[3] - (np.arange(64) + 0.5) * RES                 # row 0 = north
    X, Y = np.meshgrid(xs, ys)
    return DTM(fn(X, Y), BBOX[0], BBOX[3], RES, 0)


def _ditch(X, Y):
    """Sloping ground with a sharp 1.2 m deep V ditch along a diagonal and a 2 m retaining step (breaklines)."""
    d = np.abs((X - 1000.0) - 0.6 * (Y - 2000.0) - 8.0) / np.hypot(1, 0.6)
    z = 5.0 + 0.03 * (X - 1000.0) - np.maximum(0.0, 1.2 - 0.8 * d)
    return z + np.where(Y > 2024.0, 2.0, 0.0)


def _plane(X, Y):
    return 3.0 + 0.05 * (X - 1000.0) - 0.02 * (Y - 2000.0)


ROAD = shapely.Polygon([(1003.3, 2001.1), (1029.7, 2013.9), (1027.9, 2017.6), (1001.5, 2004.8)])   # cuts many cells


def _mesh(field, lines, feature=ROAD, use_cell=True):
    owner, faces = meshing.conform_partition(np.array([feature], dtype=object), BBOX, CELL if use_cell else 0.0,
                                             extra_lines=lines)
    v, t = meshing.drape_faces(faces, field.sample)
    return owner, faces, v, t


def _mesh_error(field, v, t, n=40000, seed=7):
    """Max |mesh - field| at random points located in the mesh (barycentric, exact point location by brute force
    per triangle bounding box)."""
    rng = np.random.default_rng(seed)
    P = np.column_stack([rng.uniform(BBOX[0], BBOX[2], n), rng.uniform(BBOX[1], BBOX[3], n)])
    tri = shapely.polygons(v[t][:, :, :2])
    tree = shapely.STRtree(tri)
    pi, ti = tree.query(shapely.points(P), predicate="intersects")
    _, first = np.unique(pi, return_index=True)
    pi, ti = pi[first], ti[first]
    a, b, c = v[t[ti, 0]], v[t[ti, 1]], v[t[ti, 2]]
    p = P[pi]
    d = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    w1 = ((p[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (p[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])) / d
    w2 = ((b[:, 0] - a[:, 0]) * (p[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (p[:, 0] - a[:, 0])) / d
    z = (1 - w1 - w2) * a[:, 2] + w1 * b[:, 2] + w2 * c[:, 2]
    return float(np.max(np.abs(z - field.sample(p[:, 0], p[:, 1])))), p, z


def _params(eps_mm=100):
    return {"drape_cell_mm": 2000, "terrain_fine_cell_mm": 500, "terrain_max_error_mm": eps_mm, "terrain_mode": "adaptive"}


class TestRefinement(unittest.TestCase):
    def test_planar_fixture_not_refined(self):
        f, lines, rep = terrain_adaptive.prepare(_dtm(_plane), BBOX, _params())
        self.assertEqual(lines, [])
        self.assertEqual(rep["levels"][0]["split"], 0)

    def test_uniform_grid_fails_first_adaptive_bounded(self):
        """Fail-first: the M2 mesh (2 m uniform cells on the same fine field) misses the ditch/step by > eps; the
        adaptive refinement keeps |mesh - field| <= eps everywhere, including cells cut by a road polygon."""
        dtm = _dtm(_ditch)
        f, lines, rep = terrain_adaptive.prepare(dtm, BBOX, _params())
        self.assertGreater(len(lines), 0)
        _, _, v0, t0 = _mesh(f, [])
        e0, _, _ = _mesh_error(f, v0, t0)
        self.assertGreater(e0, EPS, "the uniform 2 m mesh must violate the bound on this fixture (fail-first)")
        _, _, v1, t1 = _mesh(f, lines)
        e1, _, _ = _mesh_error(f, v1, t1)
        self.assertLessEqual(e1, EPS + 1e-6)
        self.assertGreater(len(t1), len(t0))
        # the M2 field itself (2 m box mean) is also further from the raw source than the fine field
        old = build_field(dtm, BBOX, CELL)
        xs = BBOX[0] + (np.arange(64) + 0.5) * RES
        ys = BBOX[3] - (np.arange(64) + 0.5) * RES
        X, Y = np.meshgrid(xs, ys)
        e_old = np.abs(old.sample(X, Y) - dtm.z).max()
        e_new = np.abs(f.sample(X, Y) - dtm.z).max()
        self.assertLess(e_new, e_old)

    def test_dropping_lines_is_detected(self):
        """Deliberately invalid: removing every second refinement line breaks the bound and the check sees it."""
        f, lines, _ = terrain_adaptive.prepare(_dtm(_ditch), BBOX, _params())
        _, _, v, t = _mesh(f, lines[::2])
        e, _, _ = _mesh_error(f, v, t)
        self.assertGreater(e, EPS)

    def test_ownership_unchanged_and_conforming(self):
        f, lines, _ = terrain_adaptive.prepare(_dtm(_ditch), BBOX, _params())
        o0, fa0, _, _ = _mesh(f, [])
        o1, fa1, v, t = _mesh(f, lines)
        band = ROAD.length * meshing.OWNER_EPS_MM / 1000.0        # snap rounding moves a boundary <= OWNER_EPS
        for o in (-1, 0):
            self.assertAlmostEqual(float(shapely.area(fa0[o0 == o]).sum()), float(shapely.area(fa1[o1 == o]).sum()),
                                   delta=band)
        # watertight planar mesh: every edge used once lies on the region boundary (no T-junction, no hole)
        e = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), axis=1)
        u, cnt = np.unique(e, axis=0, return_counts=True)
        self.assertEqual(int((cnt > 2).sum()), 0)
        b = u[cnt == 1]
        on_edge = lambda p: np.isclose(p[:, 0], BBOX[0]) | np.isclose(p[:, 0], BBOX[2]) | \
            np.isclose(p[:, 1], BBOX[1]) | np.isclose(p[:, 1], BBOX[3])          # noqa: E731
        self.assertTrue(np.all(on_edge(v[b[:, 0]]) & on_edge(v[b[:, 1]])))

    def test_cell_bounds_rigorous(self):
        """upper/lower/cell_max bound every delivered draped point (clearance rule), with fine interior vertices."""
        f, lines, _ = terrain_adaptive.prepare(_dtm(_ditch), BBOX, _params())
        _, _, v, t = _mesh(f, lines)
        _, p, z = _mesh_error(f, v, t)
        self.assertTrue(np.all(z <= f.upper(p[:, 0], p[:, 1]) + 1e-9))
        self.assertTrue(np.all(z >= f.lower(p[:, 0], p[:, 1]) - 1e-9))
        ii = np.floor((p[:, 0] - f.x0) / f.cell).astype(np.int64)
        jj = np.floor((p[:, 1] - f.y0) / f.cell).astype(np.int64)
        self.assertTrue(np.all(z <= f.cell_max(ii, jj) + 1e-9))
        # the coarse-node max (the M2 rule) is NOT a bound once fine vertices exist: the override is needed
        zc = f.z
        corner = np.maximum(np.maximum(zc[jj, ii], zc[jj + 1, ii]), np.maximum(zc[jj, ii + 1], zc[jj + 1, ii + 1]))
        self.assertTrue(np.any(z > corner + 1e-6))

    def test_base_field_cell_max_matches_m2_rule(self):
        old = build_field(_dtm(_ditch), BBOX, CELL)
        ii, jj = np.meshgrid(np.arange(15), np.arange(15))
        zc = old.z
        ref = np.maximum(np.maximum(zc[jj, ii], zc[jj + 1, ii]), np.maximum(zc[jj, ii + 1], zc[jj + 1, ii + 1]))
        self.assertTrue(np.array_equal(old.cell_max(ii, jj), ref))

    def test_deterministic_and_on_lattice(self):
        a = terrain_adaptive.prepare(_dtm(_ditch), BBOX, _params())[1]
        b = terrain_adaptive.prepare(_dtm(_ditch), BBOX, _params())[1]
        self.assertEqual([g.wkb for g in a], [g.wkb for g in b])
        c = shapely.get_coordinates(np.array(a, dtype=object)) * 1000.0
        self.assertTrue(np.all(c == np.rint(c)))

    def test_fine_cell_must_divide(self):
        p = _params()
        p["terrain_fine_cell_mm"] = 750
        with self.assertRaises(ValueError):
            terrain_adaptive.prepare(_dtm(_plane), BBOX, p)

    def test_water_cells_skipped(self):
        water = shapely.box(1000.0, 2000.0, 1032.0, 2032.0)
        f, lines, rep = terrain_adaptive.prepare(_dtm(_ditch), BBOX, _params(), (), [water])
        self.assertEqual(lines, [])
        self.assertEqual(rep["cells_skipped_water"], 256)

    def test_deck_margin_excluded(self):
        """Cells within terrain_deck_margin_mm of an elevated outline keep the 2 m tessellation (declared exception)."""
        deck = shapely.box(1010.0, 2010.0, 1020.0, 2020.0).boundary
        f, lines, rep = terrain_adaptive.prepare(_dtm(_ditch), BBOX, _params(), (), (), [deck])
        self.assertGreater(rep["cells_excluded_near_decks"], 0)
        near = shapely.buffer(deck, 4.0)
        self.assertFalse(any(shapely.intersects(near, g) and shapely.length(shapely.intersection(near, g)) > 1e-9
                             and shapely.within(g, near) for g in lines))
        free = terrain_adaptive.prepare(_dtm(_ditch), BBOX, _params())[1]
        self.assertGreater(len(free), len(lines))

    def test_switch_off_marks_nothing(self):
        class F:
            lines, cls, tris, attrs = False, "terrain", np.zeros((1, 3)), {}
        self.assertEqual(terrain_adaptive.mark_shading([F()], {}), 0)
        f = F()
        self.assertEqual(terrain_adaptive.mark_shading([f], {"terrain_mode": "adaptive"}), 1)
        self.assertEqual(f.attrs["shading"], "crease35")


class TestCreaseNormals(unittest.TestCase):
    def _two_planes(self, angle_deg):
        """Two features meeting along x = 0 (shared vertices), hinge angle between their normals = angle_deg."""
        s = np.tan(np.radians(angle_deg))
        A = np.array([[-1, 0, -s], [0, 0, 0], [0, 1, 0], [-1, 1, -s]], float)      # left feature, slope down to -x
        B = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], float)         # right feature, flat
        t = np.array([[0, 1, 2], [0, 2, 3]])
        q = lambda p: np.rint(p * 1000).astype(np.int64)                         # noqa: E731
        return [(q(A), A, t), (q(B), B, t)]

    def test_smooth_across_features_and_crease_kept(self):
        from compiler.real.normals import crease_normals
        soft = crease_normals(self._two_planes(10), 35)
        n_left = soft[0][1][1]
        n_right = soft[1][1][0]
        self.assertTrue(np.allclose(n_left, n_right))                  # shared vertex: one normal across features
        hard = crease_normals(self._two_planes(60), 35)
        self.assertTrue(np.allclose(hard[1][1][0], [0, 0, 1]))          # sharp: the flat side stays flat
        self.assertFalse(np.allclose(hard[0][1][1], hard[1][1][0]))
        for (p, n, t), (_, p0, t0) in zip(hard, self._two_planes(60)):  # topology unchanged (visual contract)
            self.assertTrue(np.array_equal(t, t0) and np.array_equal(p, p0))
            self.assertTrue(np.allclose(np.linalg.norm(n, axis=1), 1))

    def test_split_mode_exact_crease(self):
        from compiler.real.normals import crease_normals
        m = self._two_planes(60)
        A = np.vstack([m[0][1], m[1][1][[1, 2]]])
        t = np.array([[0, 1, 2], [0, 2, 3], [1, 4, 5], [1, 5, 2]])
        q = np.rint(A * 1000).astype(np.int64)
        (p, n, tt), = crease_normals([(q, A, t)], 35, split=True)
        self.assertGreater(len(p), len(A))                              # hinge vertices split
        self.assertTrue(np.allclose(n[tt[2:]].reshape(-1, 3), [0, 0, 1]))


if __name__ == "__main__":
    unittest.main()
