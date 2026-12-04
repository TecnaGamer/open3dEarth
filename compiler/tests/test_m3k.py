"""M3-K: kerbs through the exact ownership gate (DESIGN_M3T3.md section M3-K; kerbs@2 face-affine kerb band).

Gate fixtures are written in metres, then tilted by THETA about the chain axis before quantisation. That models the
real case: at a vertex the RD/NAP vertical is not the frame's up axis, so two flat surfaces that share an edge overlap
by micrometres in the gate's projection.
- Fail-first: the kerbs@1 field (per-vertex lowering blend) makes a near-collinear chain sliver near-vertical and
  same-facing with the kerb face. The gate rejects it (the smoke5 road|kerb mechanism).
- The kerbs@2 band (rest = G_C + h within B, carriageway = G_C) on the SAME triangulation passes.
- A deliberately invalid kerb (a sub-T 30 mm step) is rejected."""
import unittest

import numpy as np
import shapely

from compiler.ownership_exact import validate
from compiler.real import kerbs
from compiler.tests.fixtures_rca import FRAME, claim_m

THETA = 1e-3                       # rad: tilt of the local vertical against the frame up axis (realistic order)


class Plane:
    """Stand-in TIN: z = c0 + cx x + cy y (sample(x, y) like TinField)."""

    def __init__(self, c0, cx, cy):
        self.c = (c0, cx, cy)

    def sample(self, x, y):
        x, y = np.asarray(x, np.float64), np.asarray(y, np.float64)
        return self.c[0] + self.c[1] * x + self.c[2] * y


def tilt(tris):
    """Rotate about the y axis (the chain direction) by -THETA: x' = x - THETA z, z' = z + THETA x."""
    t = np.asarray(tris, np.float64)
    out = t.copy()
    out[..., 0] = t[..., 0] - THETA * t[..., 2]
    out[..., 2] = t[..., 2] + THETA * t[..., 0]
    return out


# chain a -> p -> m -> c along x = 0 (carriageway on the LEFT = -x), as in the smoke5 road|kerb errors (e.g. road
# triangle 2779-3219-4109 with chain vertex 3659 between 3219 and 4109): p pokes 1 mm into the rest side, so the
# carriageway CDT has the ear (a, p, c), a 1 mm sliver of chain vertices whose chord p-c skips the chain vertex m
# (m lies 0.5 mm right of p-c; the tiny road face (p, m, c) fills the gap). The kerb wall stands on a-p, p-m, m-c.
A, Pv, M, C = np.array([0.0, 0.0]), np.array([0.001, 1.0]), np.array([0.001, 1.5]), np.array([0.0, 2.0])
D = np.array([-2.0, 1.0])          # carriageway interior vertex
E = np.array([0.2, 1.0])           # rest vertex (within the pure band B = 0.25 m)
GC = Plane(1.0, 0.0, 0.01)         # carriageway TIN
GR = Plane(1.09, 0.0, 0.012)       # rest TIN (observed step ~ 0.09 m, not parallel)


def chain_xy():
    return np.array([A, Pv, M]), np.array([Pv, M, C])


def road_tris(zfn):
    pts = np.array([A, Pv, M, C, D])
    z = zfn(pts[:, 0], pts[:, 1])
    P = np.column_stack([pts, z])
    return [[P[0], P[1], P[3]], [P[1], P[2], P[3]], [P[0], P[3], P[4]]]     # ear (a,p,c), gap (p,m,c), fat (a,c,d)


def rest_tris(zfn):
    pts = np.array([A, E, Pv, M, C])
    z = zfn(pts[:, 0], pts[:, 1])
    P = np.column_stack([pts, z])
    return [[P[0], P[1], P[2]], [P[2], P[1], P[3]], [P[3], P[1], P[4]]]     # (a,e,p), (p,e,m), (m,e,c), CCW


def kerb_tris(zc, zr):
    a, b = chain_xy()
    V, T = kerbs.wall_mesh(a, b, zc(a[:, 0], a[:, 1]), zc(b[:, 0], b[:, 1]), zr(a[:, 0], a[:, 1]), zr(b[:, 0], b[:, 1]))
    return V[T]


def gate(road, rest, kerb):
    claims = [claim_m("f-road", "road", tilt(road)), claim_m("f-rest", "footway", tilt(rest))]
    if len(kerb):
        claims.append(claim_m("f-kerb", "kerb", tilt(kerb)))
    return validate(claims, [], FRAME)


def pairs(rep):
    return sorted((e["code"], tuple(sorted(e["classes"]))) for e in rep["errors"])


def band(h, B=0.25, L=0.75):
    a, b = chain_xy()
    return kerbs.BandField(GC, GR, a, b, np.zeros(len(a), np.int64), np.array([h]), B, L)


class GateFixtures(unittest.TestCase):
    def test_v1_nonaffine_sliver_is_rejected(self):
        """FAIL-FIRST (kerbs@1): the per-vertex lowering lowers a, m and c but not p (an observed vertex), so the chain
        z is not affine. The ear (a, p, c) is then ~89 deg steep and faces the road. Above m it reaches over the wall's
        lowered bottom edge, so it coincides with the kerb face (the smoke5 mechanism)."""
        a, b = chain_xy()
        uk = np.array([0, 1, 2, 3]); ka, kb = np.array([0, 1, 2]), np.array([1, 2, 3])
        lower = kerbs._Blend(a, b, uk, ka, kb, np.array([-0.06, 0.0, -0.045, -0.06]), 1.0)
        zc = lambda x, y: GC.sample(x, y) + lower(x, y)                 # noqa: E731
        zr = lambda x, y: GC.sample(x, y) + 0.09                        # noqa: E731
        rep = gate(road_tris(zc), rest_tris(zr), kerb_tris(zc, zr))
        self.assertEqual(rep["status"], "ERROR")
        self.assertIn(("DOUBLE_OWNERSHIP", ("kerb", "road")), pairs(rep))

    def test_v2_affine_band_passes_on_the_same_triangulation(self):
        f = band(0.083)
        rep = gate(road_tris(GC.sample), rest_tris(f), kerb_tris(GC.sample, f))
        self.assertEqual(rep["status"], "OK", rep["errors"])
        a, b = chain_xy()
        np.testing.assert_array_equal(f(a[:, 0], a[:, 1]), GC.sample(a[:, 0], a[:, 1]) + 0.083)
        self.assertEqual(len(kerb_tris(GC.sample, f)), 6)

    def test_v2_flush_passes_with_no_wall(self):
        f = band(0.0)
        kerb = kerb_tris(GC.sample, f)
        self.assertEqual(len(kerb), 0)
        rep = gate(road_tris(GC.sample), rest_tris(f), kerb)
        self.assertEqual(rep["status"], "OK", rep["errors"])

    def test_invalid_sub_T_kerb_is_rejected(self):
        """Deliberately invalid: a 30 mm kerb (< T = 50 mm) is one surface with the road to the gate. This is why
        kerb_gate_min = 51 mm and h_g is raised to it."""
        f = band(0.030)
        rep = gate(road_tris(GC.sample), rest_tris(f), kerb_tris(GC.sample, f))
        self.assertEqual(rep["status"], "ERROR")
        self.assertIn(("DOUBLE_OWNERSHIP", ("footway", "road")), pairs(rep))

    def test_invalid_taper_is_rejected(self):
        """Deliberately invalid: a kerb that tapers along the shared edge (0.083 m at a, 0 at c) has a stretch with
        0 < step <= T. The decision per group (one h_g) exists to prevent exactly this."""
        taper = lambda x, y: GC.sample(x, y) + 0.083 * np.clip(1.0 - np.asarray(y) / 2.0, 0, 1)   # noqa: E731
        rep = gate(road_tris(GC.sample), rest_tris(taper), kerb_tris(GC.sample, taper))
        self.assertEqual(rep["status"], "ERROR")


class BandFieldRule(unittest.TestCase):
    def test_exact_branches_and_continuity(self):
        f = band(0.083, B=0.25, L=0.75)
        y = np.full(6, 1.5)
        x = np.array([0.0, 0.1, 0.25, 0.625, 1.1, 1.4])
        z = f(x, y)
        zc, zr = GC.sample(x, y), GR.sample(x, y)
        np.testing.assert_array_equal(z[:3], zc[:3] + 0.083)          # pure band: exactly G_C + h
        a, b = chain_xy()
        dist = shapely.distance(shapely.multilinestrings(kerbs._segments(a, b)), shapely.points(x[3], y[3]))
        w = 1.0 - (dist - 0.25) / 0.75
        self.assertAlmostEqual(z[3], zr[3] + w * (zc[3] + 0.083 - zr[3]), places=12)
        np.testing.assert_array_equal(z[4:], zr[4:])                  # beyond B + L: G_R
        eps = 1e-7                                                     # continuous at B
        self.assertAlmostEqual(float(f(np.array([0.25 + eps]), np.array([1.5]))[0]), float(z[2]), places=6)

    def test_flush_is_bit_identical_to_the_carriageway(self):
        f = band(0.0)
        rng = np.random.default_rng(1)
        y = rng.uniform(0, 2, 200)
        x = rng.uniform(0, 0.25, 200) * (rng.uniform(size=200) < 0.5)
        np.testing.assert_array_equal(f(x, y), GC.sample(x, y))

    def test_band_is_affine_where_gc_is(self):
        """Within B the band equals G_C + const, so on every face lying in one G_C triangle it is affine. Any
        triangle of such a face (slivers included) is coplanar with G_C: the steep-sliver mechanism is impossible."""
        f = band(0.12)
        rng = np.random.default_rng(2)
        x, y = rng.uniform(0, 0.25, 500), rng.uniform(0, 2, 500)
        M = np.column_stack([np.ones(500), x, y])
        res = f(x, y) - M @ np.linalg.lstsq(M, f(x, y), rcond=None)[0]
        self.assertLess(np.abs(res).max(), 1e-12)


    def test_prefilter_mask_changes_no_value(self):
        """The raster prefilter is performance only: identical to querying every point (mask disabled)."""
        f = band(0.09)
        rng = np.random.default_rng(4)
        x, y = rng.uniform(-3, 3, 20000), rng.uniform(-3, 5, 20000)
        z = f(x, y)
        f.mask = np.ones((1, 1), bool); f.mx0, f.my0 = -1e6, -1e6; f.MASK_CELL = 4e6     # every point a candidate
        np.testing.assert_array_equal(z, f(x, y))
        self.assertTrue(np.any(z != GR.sample(x, y)))


class Groups(unittest.TestCase):
    def test_merge_pairs(self):
        g = kerbs._merge_pairs(5, [(3, 1), (1, 4)])
        self.assertEqual(len(set(g.tolist())), 3)
        self.assertEqual(g[1], g[3]); self.assertEqual(g[3], g[4])
        self.assertNotEqual(g[0], g[2]); self.assertNotEqual(g[0], g[1])


class RealTins(unittest.TestCase):
    """KerbTinField (two real greedy TINs, test_m3t3 kerb DTM): G_C edges are noded inside the rest-side band, and the
    per-cell bounds stay exact majorants/minorants after the band is installed."""
    P = {"drape_cell_mm": 2000, "terrain_fine_cell_mm": 500, "terrain_max_error_mm": 10, "terrain_mode": "adaptive",
         "terrain_mesh": "tin", "terrain_tin_step_mm": 8000, "road_grading_window_cells": 3, "kerbs": "dtm"}
    CAR = shapely.box(1010.1, 2000.0, 1018.1, 2032.0)
    WALK = shapely.box(1007.1, 2000.0, 1021.1, 2032.0).difference(CAR)

    def field(self, P=None):
        from compiler.real import terrain_adaptive
        from compiler.tests.test_m3t import BBOX
        from compiler.tests.test_m3t3 import _kerb_dtm
        return terrain_adaptive.prepare_field(_kerb_dtm(), BBOX, P or self.P, [self.CAR, self.WALK], [self.CAR])

    def chain(self):
        r = np.asarray(self.CAR.exterior.coords)
        return r[:-1], r[1:]

    def test_band_raster_is_conservative(self):
        """Every rest point within D = B + L of the chain lies in a marked raster cell (groups and bounds rely on it),
        and cells deep inside the carriageway are not marked."""
        a, b = self.chain()
        ras = kerbs.BandRaster(a, b, np.zeros(len(a), np.int64), 1, 1000.0, 2000.0, 1.0, self.CAR)
        (_, j0, i0, m), = list(ras.windows())
        rng = np.random.default_rng(5)
        x, y = rng.uniform(1005.0, 1024.0, 50000), rng.uniform(1998.0, 2034.0, 50000)
        d = shapely.distance(shapely.boundary(self.CAR), shapely.points(x, y))
        sel = (d <= 1.0) & ~shapely.contains_xy(self.CAR, x, y)
        i = np.floor((x[sel] - ras.x0) / ras.g).astype(int) - i0
        j = np.floor((y[sel] - ras.y0) / ras.g).astype(int) - j0
        self.assertTrue(m[j, i].all())
        jc = int((2016.0 - ras.y0) / ras.g) - j0
        ic = int((1014.1 - ras.x0) / ras.g) - i0
        self.assertFalse(m[jc, ic])

    def test_overlap_pairs(self):
        a = np.array([[0.0, 0.0], [0.0, 1.5], [10.0, 0.0]])
        b = np.array([[5.0, 0.0], [5.0, 1.5], [15.0, 0.0]])
        ras = kerbs.BandRaster(a, b, np.array([0, 1, 2]), 3, 0.0, 0.0, 1.0, shapely.Polygon())
        self.assertEqual(ras.overlap_pairs(list(ras.windows())), [(0, 1)])

    def test_gc_edges_noded_in_band(self):
        f = self.field()
        n_band = len(f.lines(self.P)[0])
        n_none = len(f.lines(dict(self.P, kerb_band_mm=0, kerb_blend_mm=0))[0])
        self.assertGreater(n_band, n_none)

    def test_bounds_stay_rigorous(self):
        f = self.field()
        a, b = self.chain()
        k = kerbs.Kerbs.__new__(kerbs.Kerbs)
        k.h = np.array([0.15])
        ras = kerbs.BandRaster(a, b, np.zeros(len(a), np.int64), 1, f.x0, f.y0, 1.0, self.CAR)
        k._bounds(f, list(ras.windows()), ras.g, ras.x0, ras.y0, np.array([0]))
        f.r_fn = kerbs.BandField(f.tin_c, f.tin_r, a, b, np.zeros(len(a), np.int64), k.h, 0.25, 0.75)
        rng = np.random.default_rng(3)
        x, y = rng.uniform(1007.2, 1021.0, 4000), rng.uniform(2001.0, 2031.0, 4000)
        z = f.sample(x, y)
        ci = np.floor((x - f.x0) / f.cell).astype(int)
        cj = np.floor((y - f.y0) / f.cell).astype(int)
        self.assertTrue(np.all(z <= f._tmax[cj, ci] + 1e-9))
        self.assertTrue(np.all(z >= f._tmin[cj, ci] - 1e-9))
        # and the band lifts the rest above the carriageway at the kerb line by exactly h
        yy = np.linspace(2004.0, 2028.0, 25)
        xx = np.full(len(yy), 1010.1)
        np.testing.assert_array_equal(f.sample_r(xx, yy), f.sample_c(xx, yy) + 0.15)


if __name__ == "__main__":
    unittest.main()
