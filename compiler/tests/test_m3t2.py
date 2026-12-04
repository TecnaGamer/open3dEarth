"""M3-T2 tests: greedy error-bounded TIN ground surface (compiler/real/DESIGN_M3T2.md).
Synthetic only; delivered releases are measured by tools/terrain_eval/m3t_measure.py (independent raw DTM read).
Run: <venv python> -I -B -m unittest compiler.tests.test_m3t2
"""
import unittest

import numpy as np
import shapely

from compiler.real import meshing, terrain_adaptive, terrain_tin
from compiler.tests.test_m3t import BBOX, CELL, EPS, RES, ROAD, _ditch, _dtm, _plane


def _params(eps_mm=100, step_mm=8000):
    return {"drape_cell_mm": 2000, "terrain_fine_cell_mm": 500, "terrain_max_error_mm": eps_mm, "terrain_mode": "adaptive",
            "terrain_mesh": "tin", "terrain_tin_step_mm": step_mm}


def _node_xy(f):
    ny, nx = f.zf.shape
    J, I = np.mgrid[0:ny, 0:nx]
    return f.x0 + (I.ravel() + 0.5) * f.fcell, f.y0 + (J.ravel() + 0.5) * f.fcell, f.zf.ravel()


def _locate_mesh(v, t, x, y):
    """Independent point location (shapely STRtree + barycentric) of points in a triangle mesh -> z (nan if outside)."""
    tri = shapely.polygons(v[t][:, :, :2])
    pi, ti = shapely.STRtree(tri).query(shapely.points(np.column_stack([x, y])), predicate="intersects")
    _, first = np.unique(pi, return_index=True)
    pi, ti = pi[first], ti[first]
    a, b, c = v[t[ti, 0]], v[t[ti, 1]], v[t[ti, 2]]
    px, py = x[pi], y[pi]
    d = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    l1 = ((px - a[:, 0]) * (c[:, 1] - a[:, 1]) - (py - a[:, 1]) * (c[:, 0] - a[:, 0])) / d
    l2 = ((b[:, 0] - a[:, 0]) * (py - a[:, 1]) - (b[:, 1] - a[:, 1]) * (px - a[:, 0])) / d
    z = np.full(len(x), np.nan)
    z[pi] = (1 - l1 - l2) * a[:, 2] + l1 * b[:, 2] + l2 * c[:, 2]
    return z


def _mesh(f, lines, cell=0.0):
    owner, faces = meshing.conform_partition(np.array([ROAD], dtype=object), BBOX, cell, extra_lines=lines)
    v, t = meshing.drape_faces(faces, f.sample)
    return owner, faces, v, t


class TestTin(unittest.TestCase):
    def test_planar_fixture_not_refined(self):
        f = terrain_adaptive.prepare_field(_dtm(_plane), BBOX, _params())
        self.assertEqual(f.tin_stats["iterations"], 1)
        x, y, z = _node_xy(f)
        self.assertLess(np.abs(f.sample(x, y) - z).max(), 1e-9)

    def test_bound_at_every_node_and_mesh_is_tin(self):
        f = terrain_adaptive.prepare_field(_dtm(_ditch), BBOX, _params())
        x, y, z = _node_xy(f)
        self.assertLessEqual(np.abs(f.sample(x, y) - z).max(), EPS + 1e-9)
        lines, rep = terrain_adaptive.refine_lines(f, _params())
        owner, faces, v, t = _mesh(f, lines)
        zm = _locate_mesh(v, t, x, y)
        self.assertFalse(np.isnan(zm).any())
        self.assertLessEqual(np.abs(zm - z).max(), EPS + 0.002)          # + 1 mm snap rounding x slope
        # coarser than the 2 m cell somewhere, node-scale somewhere else (adaptive both ways)
        P = f.tin.world_edges()
        L = np.hypot(*(P[:, 1] - P[:, 0]).T)
        self.assertGreater(L.max(), 2 * CELL)
        self.assertLess(L.min(), 2 * RES)

    def test_dropping_tin_edges_is_detected(self):
        """Fail-first: without the TIN edges in the arrangement faces span several TIN triangles and the bound breaks."""
        f = terrain_adaptive.prepare_field(_dtm(_ditch), BBOX, _params())
        x, y, z = _node_xy(f)
        owner, faces, v, t = _mesh(f, [], cell=CELL)                       # M2-style 2 m grid instead of TIN edges
        self.assertGreater(np.nanmax(np.abs(_locate_mesh(v, t, x, y) - z)), EPS)

    def test_cell_extrema_exact(self):
        f = terrain_adaptive.prepare_field(_dtm(_ditch), BBOX, _params())
        n = 81
        g = np.linspace(0, 1, n)
        for (jc, ic) in ((0, 0), (3, 7), (15, 15), (8, 2)):
            X, Y = np.meshgrid(BBOX[0] + (ic + g) * CELL, BBOX[1] + (jc + g) * CELL)
            zs = f.sample(X, Y)
            self.assertGreaterEqual(f.cell_max(ic, jc) + 1e-9, zs.max())
            self.assertLessEqual(f.cell_max(ic, jc), zs.max() + 0.05)
            self.assertLessEqual(f._tmin[jc, ic] - 1e-9, zs.min())
        X, Y = np.meshgrid(np.linspace(BBOX[0], BBOX[2], 200), np.linspace(BBOX[1], BBOX[3], 200))
        self.assertTrue(np.all(f.upper(X, Y) + 1e-9 >= f.sample(X, Y)))
        self.assertTrue(np.all(f.lower(X, Y) - 1e-9 <= f.sample(X, Y)))

    def test_deterministic(self):
        a = terrain_adaptive.prepare_field(_dtm(_ditch), BBOX, _params())
        b = terrain_adaptive.prepare_field(_dtm(_ditch), BBOX, _params())
        self.assertTrue(np.array_equal(a.tin.T, b.tin.T))

    def test_guard_cells_keep_grid(self):
        f = terrain_adaptive.prepare_field(_dtm(_ditch), BBOX, _params())
        deck = shapely.box(1012.3, 2012.1, 1016.9, 2015.2)
        water = shapely.box(1000.0, 2026.5, 1032.0, 2032.0)
        lines, rep = terrain_adaptive.refine_lines(f, _params(), [water], [shapely.boundary(deck)])
        self.assertGreater(rep["guard_cells"], 0)
        owner, faces, v, t = _mesh(f, lines)
        g = f.guard_cells([water], [shapely.boundary(deck)], 0.0)      # TIN default margin 0
        c = shapely.get_coordinates(shapely.point_on_surface(faces))
        ci = np.floor((c[:, 0] - BBOX[0]) / CELL).astype(int)
        cj = np.floor((c[:, 1] - BBOX[1]) / CELL).astype(int)
        inguard = g[cj, ci]
        boxes = shapely.box(BBOX[0] + ci * CELL, BBOX[1] + cj * CELL, BBOX[0] + (ci + 1) * CELL, BBOX[1] + (cj + 1) * CELL)
        inside = shapely.covers(shapely.buffer(boxes, 1e-3), faces)
        self.assertTrue(inside[inguard].all())                             # guard faces never leave their cell
        self.assertFalse(inside[~inguard].all())                           # elsewhere faces span cells

    def test_seam_vertex_mismatch_removed(self):
        """Joint-step root cause (DESIGN_M3T2.md): a vertex V present on one side of a seam and absent on the other
        reads a curved (bilinear) field off the other side's chord -> step; with the PL TIN and its edges noded, every
        chord lies on the surface -> no step, whichever vertices each side has. Fail-first on the M3-T field."""
        a, b = (1003.13, 2005.37), (1029.71, 2027.93)                     # long shared seam across the ditch
        V = (a[0] + 0.437 * (b[0] - a[0]), a[1] + 0.437 * (b[1] - a[1]))
        A = shapely.Polygon([a, V, b, (1003.1, 2027.9)])                  # side A has V on the seam
        B = shapely.Polygon([a, (1029.7, 2005.4), b])                     # side B: straight chord a-b
        tin = terrain_adaptive.prepare_field(_dtm(_ditch), BBOX, _params())
        quad = terrain_adaptive.prepare_field(_dtm(_ditch), BBOX, dict(_params(), terrain_mesh="quadtree"))
        steps = {}
        for name, f, lines in (("bilinear", quad, []), ("tin", tin, terrain_adaptive.refine_lines(tin, _params())[0])):
            zA = f.sample(np.array([V[0]]), np.array([V[1]]))[0]
            _, faces = meshing.conform_partition(np.array([B], dtype=object), BBOX, 0.0, extra_lines=lines)
            faces = faces[shapely.covers(shapely.buffer(B, 1e-3), faces)]
            v, t = meshing.drape_faces(faces, f.sample)
            q = (V[0] - 3e-4 * (a[1] - b[1]) / 35.0, V[1] - 3e-4 * (b[0] - a[0]) / 35.0)   # just inside B
            zB = _locate_mesh(v, t, np.array([q[0]]), np.array([q[1]]))[0]
            steps[name] = abs(zA - zB)
        self.assertGreater(steps["bilinear"], 0.005)
        self.assertLess(steps["tin"], 0.002)

    def test_unsplittable_tile_rejected(self):
        with self.assertRaises(ValueError):
            terrain_tin.build_tin(np.zeros((8200, 3)), np.ones((8200, 3), bool), 0.1, 4)


if __name__ == "__main__":
    unittest.main()
