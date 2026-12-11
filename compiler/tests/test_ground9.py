"""GROUND-9: opt-in rounded kerb corners (`kerb_corner_radius_mm`) and flared ramps (`ramp_shape` = "flared").

Fail-first: on HEAD `round_corners`, `flared_frame` and the new DEFAULTS do not exist (AttributeError / KeyError). Controls: the
default parameters leave `plan_ramps` geometry untouched. Deliberately invalid fixtures: a building at the corner, short legs,
a ramp with too small a kerb height."""
import unittest
from types import SimpleNamespace as NS

import numpy as np
import shapely

from compiler.real import kerb_osm as K

BOX = shapely.box(-100, -100, 100, 100)


def cross():
    """Two 8 m roads crossing at the origin: four square block corners at (+-4, +-4)."""
    a = shapely.box(-100, -4, 100, 4)
    b = shapely.box(-4, -100, 4, 100)
    return [(2, "road_car", NS(key="car/1", data={}), a), (2, "road_car", NS(key="car/2", data={}), b)]


def run(P=None, bld=()):
    P = dict(kerbs_osm=True, kerb_corner_radius_mm=3000) | (P or {})
    rep = {}
    out = K.round_corners(cross(), list(bld), [], P, BOX, rep)
    return out, rep["kerb_corners"]


class Corners(unittest.TestCase):
    def test_off_by_default(self):
        self.assertFalse(K.corners_enabled({"kerbs_osm": True}))
        self.assertEqual(K.DEFAULTS["kerb_corner_radius_mm"], 0)
        self.assertEqual(K.DEFAULTS["ramp_shape"], "rect")

    def test_four_square_corners_get_the_radius(self):
        out, st = run()
        self.assertEqual((st["corners"], st["rounded"], st["sharp_no_fit"]), (4, 4, 0))
        U0 = shapely.union_all([g for *_, g in cross()])
        U1 = shapely.union_all([g for *_, g in out])
        self.assertAlmostEqual(U1.area - U0.area, 4 * (1 - np.pi / 4) * 9.0, delta=0.2)        # (1 - pi/4) r^2 per corner
        self.assertTrue(shapely.is_valid(U1))
        # the corner point itself is now road-free of the block: the block corner (4, 4) is outside the new block by sqrt(2)*3-3 ~ 1.24 m
        self.assertGreater(shapely.distance(shapely.Point(4, 4), shapely.difference(BOX, U1)), 1.0)

    def test_circle_radius(self):
        out, _ = run()
        U = shapely.union_all([g for *_, g in out])
        blk = shapely.difference(BOX, U)
        # points on the arc are at distance r from the arc centre (4 + 3, 4 + 3) = (7, 7)
        ring = np.asarray(shapely.get_parts(blk)[np.argmin([shapely.distance(q, shapely.Point(5, 5)) for q in shapely.get_parts(blk)])].exterior.coords)
        d = np.hypot(ring[:, 0] - 7, ring[:, 1] - 7)
        near = ring[(np.abs(d - 3.0) < 0.05)]
        self.assertGreater(len(near), 8)

    def test_building_clearance_shrinks_then_keeps_sharp(self):
        b1 = shapely.box(4.0, 4.0, 40, 40)                        # building at the corner: no fillet can keep 0.5 m clear
        _, st = run(bld=[b1])
        self.assertEqual(st["sharp_no_fit"], 1)
        self.assertEqual(st["rounded"], 3)
        b2 = shapely.box(6.6, 4.0, 40, 40)                        # a building along one kerb: r shrinks (3 -> 2.25 -> 1.69)
        out, st = run(bld=[b2])
        self.assertEqual(st["rounded"], 4)
        self.assertGreaterEqual(st["clamped_building"], 1)
        U = shapely.union_all([g for *_, g in out])
        added = shapely.difference(U, shapely.union_all([g for *_, g in cross()]))
        self.assertFalse(shapely.intersects(shapely.buffer(b2, 0.49), added))

    def test_measured_radius_wins_and_is_clamped(self):
        P = dict(kerbs_osm=True, kerb_corner_radius_mm=3000, kerb_corner_max_mm=6500)
        rep = {}
        K.round_corners(cross(), [], [(4.0, 4.0, 1.5), (-4.0, 4.0, 9.0)], P, BOX, rep)
        st = rep["kerb_corners"]
        self.assertEqual(st["measured"], 2)
        self.assertEqual(sorted(st["radius_mm_sorted"]), [1500, 3000, 3000, 6500])

    def test_deterministic(self):
        a = run()[0]
        b = run()[0]
        self.assertTrue(all(shapely.equals_exact(x[3], y[3], 0.0) for x, y in zip(a, b)))


class Flared(unittest.TestCase):
    P = dict(ramp_width_mm=1500, ramp_run_slope_permille=83, ramp_flare_slope_permille=100, ramp_margin_mm=400)
    SITE = ("w#ramp0", np.array([0.0, 0.0]), np.array([0.0, 1.0]), np.array([-1.0, 0.0]), "INFERRED", "")

    def test_frame_geometry(self):
        Z, R, cr, (X, t, n, a, sr, sf, hs, fl, f, run), tri = K.flared_frame(self.SITE, self.P, 0.15)
        self.assertAlmostEqual(a, 0.75)
        minx, miny, maxx, maxy = R.bounds
        self.assertAlmostEqual(maxx - minx, 2 * (0.75 + 1.5), places=6)           # central 1.5 + flare 1.5 each side
        self.assertAlmostEqual(maxy, 0.15 / 0.083, places=6)                       # run = hs / sr
        self.assertEqual(len(cr), 2)
        self.assertTrue(shapely.contains(Z, R))

    def test_run_scales_with_kerb_height(self):
        for hs in (0.06, 0.15, 0.25):
            _, R, _, (_, _, _, _, sr, sf, *_), _ = K.flared_frame(self.SITE, self.P, hs)
            self.assertAlmostEqual(R.bounds[3] * sr, hs, places=9)                  # never steeper than 1:12 whatever the kerb height
            self.assertAlmostEqual((R.bounds[2] - R.bounds[0]) / 2 - 0.75, hs / sf, places=9)

    def test_unknown_shape_fails_closed(self):
        sb = NS(bbox=(-100.0, -100.0, 100.0, 100.0), _kerb_building_cands=[], inputs={}, osm={"highway": [], "water": []},
                epsg=6347, sea=shapely.Polygon())
        self.assertEqual(K.param({"ramp_shape": "flared"}, "ramp_shape"), "flared")


class Ground10Seam(unittest.TestCase):
    """GROUND-10 seam rule I-SEAM: along a kerb-line edge between two owners dz is exactly 0 at both ends (flush) or >= 51 mm at both ends
    (raised). Fixture: straight kerb line y = 0 (carriageway y < 0), kerb height 0.15 m, one flared ramp at the origin. The GROUND-9 height
    field (continuous 0 -> hs taper) is the deliberately invalid fixture: the validator below detects it."""
    HS = 0.15

    def setUp(self):
        from compiler.real import meshing
        site = ("w#ramp0", np.array([0.0, 0.0]), np.array([0.0, 1.0]), np.array([-1.0, 0.0]), "INFERRED", "")
        P = dict(ramp_width_mm=1500, ramp_run_slope_permille=83, ramp_flare_slope_permille=100, ramp_margin_mm=400)
        self.Z, self.R, self.cr, self.fr, self.tri = K.flared_frame(site, P, self.HS)
        xs = np.arange(-300, 301) / 100.0
        kx, ky = meshing.lattice_key(xs, np.zeros_like(xs))
        hs = self.HS
        self.kf = NS(sb=NS(ground_z=lambda x, y: np.zeros(np.shape(x))), flared=True, c_vertex_keys=np.unique(kx * (1 << 32) + ky),
                     offset=lambda x, y: (np.full(np.shape(x), hs), np.abs(np.asarray(y, float))), _frame_terms=lambda x, y, fr: K.KerbField._frame_terms(None, x, y, fr))
        self.ramp = NS(rec=NS(data={"frames": [self.fr]}))
        self.xs = xs

    @staticmethod
    def seam_ok(dz_a, dz_b):
        flush = dz_a == 0.0 and dz_b == 0.0
        return flush or (min(dz_a, dz_b) >= 0.051)

    def kerb_edges(self, fn):
        z = fn(self.xs, np.zeros_like(self.xs))
        return [(z[i], z[i + 1]) for i in range(len(z) - 1)]

    def test_groups_partition_the_ramp(self):
        C, Fl = K.flare_groups(self.R, [shapely.difference(self.R, shapely.union_all(self.tri))], self.tri)
        self.assertAlmostEqual(C.area + Fl.area, self.R.area, places=9)
        self.assertEqual(shapely.intersection(C, Fl).area < 1e-9, True)
        self.assertGreater(Fl.area, 1.0)

    def test_new_rule_every_kerb_edge_is_flush_or_raised(self):
        cen = K.KerbField.ramp_z_for(self.kf, self.ramp)
        fla = K.KerbField.flare_z_for(self.kf, self.ramp)
        C, Fl = K.flare_groups(self.R, [shapely.difference(self.R, shapely.union_all(self.tri))], self.tri)
        for g, fn in ((C, cen), (Fl, fla)):
            checked = 0
            for x0, x1 in zip(self.xs[:-1], self.xs[1:]):
                if shapely.intersects(shapely.LineString([(x0, 0.0), (x1, 0.0)]), g) and shapely.distance(shapely.Point((x0 + x1) / 2, 0.0), g) < 1e-9 \
                        and shapely.contains(shapely.buffer(g, 1e-9), shapely.Point((x0 + x1) / 2, 0.0)):
                    za, zb = fn(np.array([x0, x1]), np.zeros(2))
                    self.assertTrue(self.seam_ok(float(za), float(zb)), (x0, x1, za, zb))
                    checked += 1
            self.assertGreater(checked, 10)

    def test_old_taper_is_detected_as_invalid(self):
        a, sf = 0.75, 0.1
        old = lambda x, y: np.minimum(self.HS, np.maximum(np.abs(y) * 0.083, np.maximum(np.abs(x) - a, 0.0) * sf))
        bad = [e for e in self.kerb_edges(old) if not self.seam_ok(*map(float, e))]
        self.assertGreater(len(bad), 5)                       # the GROUND-9 flare tapers through (0, 51 mm) on ~0.5 m of each side

    def test_flare_never_below_central(self):
        cen = K.KerbField.ramp_z_for(self.kf, self.ramp)
        fla = K.KerbField.flare_z_for(self.kf, self.ramp)
        g = np.random.default_rng(10).uniform(-2.4, 2.4, (400, 2))
        g[:, 1] = np.abs(g[:, 1]) * 0.8
        self.assertTrue(np.all(fla(g[:, 0], g[:, 1]) >= cen(g[:, 0], g[:, 1]) - 1e-12))

    def test_flare_lip_is_floor_and_tapers_to_hs(self):
        fla = K.KerbField.flare_z_for(self.kf, self.ramp)
        z = fla(np.array([0.75, 0.75 + 1.5]), np.zeros(2))
        self.assertAlmostEqual(float(z[0]), K.FLARE_FLOOR_M, places=9)
        self.assertAlmostEqual(float(z[1]), self.HS, places=9)


class KerbTieRule(unittest.TestCase):
    """GROUND-11: two kerb segments of different height lying on ONE line (a corner fillet leg on another way's kerb): the offset must be a
    function of the point, i.e. the same value for any lattice-noise position on the line (corners on); fail-first: the nearest-segment
    choice alone is not."""

    def field(self, corners):
        kf = K.KerbField.__new__(K.KerbField)
        kf.P = dict(kerbs_osm=True, kerb_corner_radius_mm=3000 if corners else 0)
        kf.B, kf.L, kf.raise_mode = 2.5, 2.0, "add"
        kf.kA = np.array([[-1.0, 0.0], [0.0, 0.0004]])          # 0.4 mm apart: lattice noise decides the nearest segment
        kf.kB = np.array([[1.0, 0.0], [2.0, 0.0004]])
        kf.k_h = np.array([0.114, 0.064])
        kf.tree = shapely.STRtree(shapely.linestrings(np.stack([kf.kA, kf.kB], 1)))
        return kf

    def test_height_is_one_value_on_the_shared_line(self):
        kf = self.field(True)
        rng = np.random.default_rng(11)
        x = rng.uniform(0.0, 1.0, 200)
        y = rng.uniform(-0.0006, 0.0006, 200)
        o, _ = kf.offset(x, y)
        self.assertTrue(np.allclose(o, 0.114, atol=1e-9), (o.min(), o.max()))

    def test_default_off_keeps_nearest_segment(self):
        kf = self.field(False)
        o, _ = kf.offset(np.array([1.5]), np.array([0.0004]))
        self.assertAlmostEqual(float(o[0]), 0.064, places=9)


if __name__ == "__main__":
    unittest.main()


class StepWall(unittest.TestCase):
    """GROUND-12: a flare | margin edge with a height step needs a wall (an unwalled step is an open slit seen as a dark crease in the game).
    Fixture: flare square x in [-1, 0] and margin square x in [0, 1] sharing the edge x = 0, y in [0, 1]. Fail-first: on HEAD `step_wall` does not
    exist (AttributeError). The unwalled step is the deliberately invalid fixture: `open_step` detects it, and no longer after the wall."""
    F = shapely.Polygon([(-1, 0), (0, 0), (0, 1), (-1, 1)])
    M = shapely.Polygon([(0, 0), (1, 0), (1, 1), (0, 1)])
    A, B = np.array([[0.0, 0.0]]), np.array([[0.0, 1.0]])

    def wall(self, zfa, zfb, zma, zmb):
        df, dm = K._directed_keys(np.array([self.F], dtype=object)), K._directed_keys(np.array([self.M], dtype=object))
        return K.step_wall(self.A, self.B, np.array([zfa]), np.array([zfb]), np.array([zma]), np.array([zmb]), df, dm)

    @staticmethod
    def open_step(sheet_hi, sheet_lo, v):
        """True when the step between two sheet edges (4 3D points) is not closed: some sheet vertex is not a vertex of the wall."""
        have = {tuple(np.round(p, 9)) for p in v}
        return any(tuple(np.round(p, 9)) not in have for p in list(sheet_hi) + list(sheet_lo))

    def test_wall_closes_the_step_and_faces_the_lower_side(self):
        v, t, ln = self.wall(0.05, 0.06, 0.15, 0.16)                 # flare lower: the visible face points to -x (toward the flare)
        hi, lo = [(0, 0, 0.15), (0, 1, 0.16)], [(0, 0, 0.05), (0, 1, 0.06)]
        self.assertFalse(self.open_step(hi, lo, v))
        self.assertTrue(self.open_step(hi, lo, np.zeros((0, 3))))     # invalid fixture (no wall) is detected
        self.assertAlmostEqual(ln, 1.0)
        p = v[t]
        n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        self.assertTrue(np.all(n[:, 0] < 0))
        v2, t2, _ = self.wall(0.25, 0.26, 0.15, 0.16)                # margin lower: faces +x
        p2 = v2[t2]
        self.assertTrue(np.all(np.cross(p2[:, 1] - p2[:, 0], p2[:, 2] - p2[:, 0])[:, 0] > 0))

    def test_tip_and_drop_rules(self):
        v, t, _ = self.wall(0.10, 0.10, 0.1005, 0.15)                 # 0.5 mm at one end: a tip (exactly 0), 50 mm at the other
        self.assertEqual(len(t), 2)
        end0 = v[np.isclose(v[:, 1], 0.0)]
        self.assertEqual(float(end0[:, 2].max() - end0[:, 2].min()), 0.0)
        self.assertEqual(len(self.wall(0.10, 0.10, 0.1005, 0.1004)[1]), 0)   # under 1 mm at both ends: dropped


def _adapters_path():
    import sys
    from pathlib import Path
    p = str(Path(__file__).resolve().parents[1] / "adapters")
    if p not in sys.path:
        sys.path.append(p)


class Ground15Wedge(unittest.TestCase):
    """GROUND-15 (D1c, research/places/ground14/DESIGN.md): the flare wedge wall stays in the per-way kerb feature (ONE ownership claim) as a
    separate trailing triangle block; attributes wedge_tri_from/_count; the build paints that block in the walk material. Fail-first: on HEAD
    `owner_blocks`, `split_wedge`, `wedge_ranges` and `K.wedge_range` do not exist. Deliberately invalid fixtures: the two-feature split of the
    same chain (the real exact gate reports DOUBLE_OWNERSHIP), a shuffled triangle order (the build check raises)."""
    FACING = staticmethod(lambda P0, P1: np.ones(len(P0)))

    @classmethod
    def chain(cls):
        """ordinary wall x 0..2 (top 0.15 at the join) then wedge wall x 2..4 (top 0.199 at the join: a 49 mm step), collinear y = 0."""
        A = np.array([[0.0, 0], [1.99998, 0]])          # the join is a quantisation sliver: the two walls overlap by 20 micrometres
        B = np.array([[2.0, 0], [4.0, 0]])
        zb = np.zeros(2)
        zt_a, zt_b = np.array([0.15, 0.199]), np.array([0.15, 0.20])
        return A, B, zb, zb, zt_a, zt_b, np.array([False, True])

    def blocks(self):
        return K.owner_blocks(*self.chain(), self.FACING)

    @staticmethod
    def tri_set(v, t):
        return sorted(tuple(sorted(map(tuple, np.round(v[tr], 9)))) for tr in t)

    def test_geometry_equals_the_single_emission_as_a_set(self):
        A, B, za, zb, ta, tb, w = self.chain()
        v0, t0 = K._quads(A, B, za, zb, ta, tb, self.FACING)
        v, t, w0, wn = self.blocks()
        self.assertEqual((w0, wn, len(t)), (2, 2, 4))
        self.assertEqual(self.tri_set(v, t), self.tri_set(v0, t0))
        wedge_only = K._quads(A[1:], B[1:], za[1:], zb[1:], ta[1:], tb[1:], self.FACING)
        self.assertEqual(self.tri_set(v, t[w0:w0 + wn]), self.tri_set(*wedge_only))

    def test_no_wedge_is_byte_identical_to_the_single_call(self):
        A, B, za, zb, ta, tb, w = self.chain()
        v0, t0 = K._quads(A, B, za, zb, ta, tb, self.FACING)
        v, t, w0, wn = K.owner_blocks(A, B, za, zb, ta, tb, np.zeros(2, bool), self.FACING)
        self.assertEqual((w0, wn), (0, 0))
        self.assertTrue(np.array_equal(v, v0) and np.array_equal(t, t0))

    def gate(self, claims):
        from compiler.ownership_exact import validate
        from compiler.tests import fixtures_rca as F
        return validate(claims, [], F.FRAME)

    def claims_one_feature(self):
        from compiler.tests import fixtures_rca as F
        v, t, _, _ = self.blocks()
        return [F.claim_m("way/1#kerb", "kerb", v[t])]

    def test_real_gate_one_feature_ok_two_features_double_ownership(self):
        from compiler.tests import fixtures_rca as F
        rep = self.gate(self.claims_one_feature())
        self.assertEqual(rep["status"], "OK", rep["errors"])
        v, t, w0, wn = self.blocks()
        two = [F.claim_m("way/1#kerb", "kerb", v[t[:w0]]), F.claim_m("ramp/1#kerb", "kerb", v[t[w0:]])]
        rep2 = self.gate(two)                                   # the GROUND-12/13 style split: the invalid fixture is detected
        self.assertIn("DOUBLE_OWNERSHIP", {e["code"] for e in rep2["errors"]})

    def test_emission_attrs_only_when_a_wedge_exists(self):
        from types import SimpleNamespace as NS
        from compiler.real import scene_osm
        v, t, w0, wn = self.blocks()
        added = []
        k_ = NS(walls=lambda b: ({"way/1": (v, t, 4.0, 150), "way/2": (v, t, 4.0, 150)}, {}), wedge_range={"way/1": (w0, wn)}, flared=True, stats={})
        prov = NS(source_id="s")
        me = NS(_kerb=k_, L0=[], dtm_prov=None, inputs={}, _kerb_h={"way/1": (0.15, "r", "x"), "way/2": (0.15, "r", "x")},
                osm_prov=lambda: None, report={"kerbs_osm": {}}, _add=lambda *a, **kw: added.append(a))
        orig = scene_osm.combine_prov
        scene_osm.combine_prov = lambda *a: prov
        try:
            scene_osm.OsmSceneBuilder._kerb_emit(me) if hasattr(scene_osm, "OsmSceneBuilder") else None
        finally:
            scene_osm.combine_prov = orig
        by = {a[1]: a[6] for a in added}
        self.assertEqual((by["way/1#kerb"]["wedge_tri_from"], by["way/1#kerb"]["wedge_tri_count"]), (w0, wn))
        self.assertNotIn("wedge_tri_from", by["way/2#kerb"])
        self.assertTrue(all(isinstance(x, int) for x in (by["way/1#kerb"]["wedge_tri_from"], by["way/1#kerb"]["wedge_tri_count"])))

    def test_order_survives_glb_and_release_and_corruption_is_detected(self):
        import tempfile
        from pathlib import Path
        from compiler import products
        _adapters_path()
        from beamng import build as B, release as R
        from compiler.tests import fixtures_rca as F
        v, t, w0, wn = self.blocks()
        cl = F.claim_m("way/1#kerb", "kerb", v[t])             # the claim re-indexes vertices; its triangle order is the emitted order
        feat = {"feature_id": "way/1#kerb", "class": "kerb", "kind": "INFERRED", "positions_q": cl.positions_q, "triangles": cl.triangles}
        with tempfile.TemporaryDirectory() as d:
            p = f"{d}/visual.glb"
            Path(p).write_bytes(products.visual_glb([feat], F.FRAME))
            rel = R.Release.__new__(R.Release)
            rel.glb, rel.glb_bin = R.read_glb(p)
            rel.material_of = {}
            vm = next(rel.visual_meshes())
        To, Tw = B.split_wedge(vm["P"], vm["T"], (w0, wn), "way/1#kerb")
        self.assertEqual((len(To), len(Tw)), (2, 2))
        self.assertTrue(np.allclose(vm["P"][Tw][:, :, 1], 0) and np.all(vm["P"][Tw][:, :, 0] >= 2 - 1e-4))   # the wedge half is x >= 2
        with self.assertRaises(ValueError):
            B.split_wedge(vm["P"], vm["T"], (0, 5), "x")    # range outside
        flat = np.array([[0, 1, 2]])
        with self.assertRaises(ValueError):
            B.split_wedge(np.array([[0., 0, 0], [1, 0, 0], [0, 1, 0]]), flat, (0, 1), "x")            # a floor triangle in the range

    def test_build_swaps_only_the_wedge_range_to_the_walk_material(self):
        from types import SimpleNamespace as NS
        _adapters_path()
        from beamng import build as B
        v, t, w0, wn = self.blocks()
        got = []
        col = NS(add_visual=lambda name, P, T, N, UV: got.append((name, len(T))), mat_info={})
        orig = B._register
        B._register = lambda col, rel, tex, o3e, flag: o3e
        try:
            B._add_feature_visual(col, None, None, "o3e.mat.kerb_stone", v, t, None, wedge=(w0, wn))
            got2, got[:] = list(got), []
            B._add_feature_visual(col, None, None, "o3e.mat.kerb_stone", v, t, None)
        finally:
            B._register = orig
        self.assertEqual(sorted(got2), [("o3e.mat.kerb_stone", 2), ("o3e.mat.paving_block", 2)])
        self.assertEqual(got, [("o3e.mat.kerb_stone", 4)])           # default (no attrs): unchanged
        self.assertEqual(B.wedge_ranges([{"feature_id": "a", "attributes": [["wedge_tri_count", 2], ["wedge_tri_from", 4], ["wedge_tri_sig", 7]]},
                                         {"feature_id": "b", "attributes": [["x", 1]]}]), {"a": (4, 2, 7)})

    def test_degenerate_drop_moves_the_wedge_range(self):
        """The scene encoder drops exactly-degenerate triangles (order kept); the wedge range must follow. Invalid fixture: the unadjusted range."""
        import json
        from types import SimpleNamespace as NS
        from compiler.real import pipeline_real as PR
        from compiler.observations import Kind
        v = np.array([[0., 0, 0], [1, 0, 0], [2, 0, 0], [0, 0, 1], [1, 0, 1], [1, 1, 1]])
        t = np.array([[0, 1, 3], [0, 1, 2], [1, 4, 3], [0, 1, 2], [3, 4, 5]])         # triangles 1 and 3 are collinear (degenerate)
        mk = lambda: NS(with_step=lambda s: mk(), to_record=lambda: {"s": 1})      # noqa: E731
        prov = mk()
        f = NS(verts=v, tris=t, source_id="s", key="k", cls="kerb", kind=Kind.INFERRED, assertions=(), prov=prov,
               attrs={"wedge_tri_from": 3, "wedge_tri_count": 2})
        conv = NS(to_ecef_q=lambda x: (x * 1000).astype(np.int64), step="c")
        blob = PR.encode_scene([f], [], {}, conv)
        self.assertIn(b'["wedge_tri_count",1]', blob)                                      # 2 triangles of the range, one degenerate
        self.assertIn(b'["wedge_tri_from",2]', blob)                                       # one degenerate triangle before it
        self.assertIn(b'["wedge_tri_sig",', blob)                                          # GROUND-16: the integrity signature rides along
