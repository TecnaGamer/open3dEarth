"""PLN-1: regression fixtures for planetary-compat behaviour of EXISTING contracts (no production code touched).

Labels: LOCAL-MEASURED numbers are printed by test_report_* and recorded in handoffs/PLN-1-1.md. Tests marked
expectedFailure expose real gaps (each states the gap); they must flip to passing when the gap is closed.
"""
import json
import math
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from compiler import canon, coordinates as C, fixtures, pipeline, workspace, product_formats
from compiler.identity import IdentityLedger
from compiler.observations import Kind, Observation, Provenance

FX = Path(__file__).resolve().parent / "fixtures_planetary"
EXT = json.loads((FX / "extremes.json").read_text())["points"]
AM = json.loads((FX / "antimeridian_feature.json").read_text())
PROV = Provenance("pln-src", "1", "2026", "synthetic", "CC0-1.0", "PLN-1 synthetic", ("gen@1",))
FLOAT_SLACK = 1e-8       # float64 libm noise on geodetic_to_ecef at ~1.6e7 m magnitude (ulp ~ 4e-9 m)


def ecef(name):
    lat, lon, h = EXT[name]
    return C.geodetic_to_ecef(np.array(lat), np.array(lon), np.array(h)).reshape(1, 3)


class QuantisationRange(unittest.TestCase):
    def test_domain_is_2p23_metres_and_int64_has_margin(self):
        self.assertEqual(C.Q, 2.0 ** -17)
        self.assertEqual(C.K_LIMIT * C.Q, 2.0 ** 23)            # 8388.608 km
        self.assertGreater(2 ** 63 // (2 ** 41), 2 ** 21)       # differences (< 2^41) have >= 2^22 int64 headroom
        self.assertLess(C.WGS84_A, 2.0 ** 23)                   # whole Earth surface fits with 2.0e6 m to spare

    def test_surface_points_round_trip_within_half_quantum(self):
        for name in ("equator_surface", "equator_antimeridian", "north_pole", "south_pole",
                     "antipode_of_bergen_surface"):
            x = ecef(name)
            err = float(np.max(np.abs(C.dequantize_ecef(C.quantize_ecef(x)) - x)))
            self.assertLessEqual(err, C.Q / 2, name)

    def test_antipode_is_exact_negation_of_quantisation(self):
        # round-half-even is symmetric: q(-x) == -q(x), so antipodal points stay exact antipodes on the grid
        rng = np.random.default_rng(7)
        x = rng.uniform(-6.378e6, 6.378e6, size=(5000, 3))
        self.assertTrue(np.array_equal(C.quantize_ecef(-x), -C.quantize_ecef(x)))
        lat, lon, h = 52.0, 4.5, 123.456
        a = C.geodetic_to_ecef(np.array(lat), np.array(lon), np.array(h))
        b = C.geodetic_to_ecef(np.array(-lat), np.array(lon - 180.0), np.array(h))   # geodetic antipode, same h
        self.assertLessEqual(float(np.max(np.abs(a + b))), FLOAT_SLACK + 1e-6)       # ellipsoid centrally symmetric

    def test_ecef_float64_spacing_is_below_quantum_everywhere_in_domain(self):
        # at |x| < 2^23 the float64 ulp is 2^-30 < q = 2^-17, so quantisation is limited by q, not float64
        self.assertLess(np.spacing(2.0 ** 23 - 1), C.Q / 1000)

    def test_leo_altitude_representable(self):
        x = ecef("leo_400km")
        self.assertLessEqual(float(np.max(np.abs(C.dequantize_ecef(C.quantize_ecef(x)) - x))), C.Q / 2)

    def test_out_of_domain_fails_closed_not_wraps(self):
        for name in ("alt_10000km_equator", "alt_10000km_pole"):
            with self.assertRaises(C.PrecisionError, msg=name):
                C.quantize_ecef(ecef(name))

    @unittest.expectedFailure
    def test_GAP_10000km_altitude_representable(self):
        """GAP: strict domain |x| < 2^23 m = 8388.6 km => ~2010 km altitude max at the equator (and ~2032 km at the
        poles). Orbit-scale positions (10,000 km, GEO 35,786 km) cannot be authoritative quanta. Policy options
        (not decided here): keep quantum and widen K_LIMIT (int64 allows 2^62), or declare 'space' a separate tier."""
        x = ecef("alt_10000km_equator")
        C.dequantize_ecef(C.quantize_ecef(x))

    def test_max_equatorial_altitude_is_about_2010_km(self):
        h_max = C.K_LIMIT * C.Q - C.WGS84_A
        self.assertAlmostEqual(h_max / 1000.0, 2010.471, places=2)


class Antimeridian(unittest.TestCase):
    def test_opposite_sides_of_180_are_adjacent_in_ecef(self):
        e, w = 179.9999999, -179.9999999
        pe = C.geodetic_to_ecef(np.array(0.0), np.array(e), np.array(0.0))
        pw = C.geodetic_to_ecef(np.array(0.0), np.array(w), np.array(0.0))
        expected = C.WGS84_A * math.radians(2e-7)                  # 2e-7 deg of equator ~ 0.0223 m
        self.assertAlmostEqual(float(np.linalg.norm(pe - pw)), expected, delta=1e-6)
        self.assertAlmostEqual(expected, 0.02229, places=4)
        self.assertLess(float(np.linalg.norm(pe - pw)), 0.03)

    def test_lon_plus_minus_180_same_point_and_geodetic_round_trip_keeps_continuity(self):
        a = C.geodetic_to_ecef(np.array(10.0), np.array(180.0), np.array(5.0))
        b = C.geodetic_to_ecef(np.array(10.0), np.array(-180.0), np.array(5.0))
        self.assertLessEqual(float(np.max(np.abs(a - b))), 1e-6)
        # the round trip may return -180 or +180 but must land on the same ECEF point
        back = C.geodetic_to_ecef(*C.ecef_to_geodetic(b).T)
        self.assertLessEqual(float(np.max(np.abs(back - a))), 1e-6)

    def _strip(self, n_centre):
        """Triangle strip from the fixture: left/right vertices per centreline point (lon, lat +- half width)."""
        pts = []
        for lon, lat in AM["centreline_lonlat"][:n_centre]:
            for s in (-1.0, 1.0):
                pts.append((lat + s * AM["half_width_lat_deg"], lon))
        lat, lon = np.array([p[0] for p in pts]), np.array([p[1] for p in pts])
        xyz = C.geodetic_to_ecef(lat, lon, np.zeros(len(pts)))
        tris = []
        for i in range(n_centre - 1):
            a, b, c, d = 2 * i, 2 * i + 1, 2 * i + 2, 2 * i + 3
            tris += [[a, b, c], [b, d, c]]
        return xyz, np.array(tris, dtype=np.int64)

    def _frame(self):
        return C.frame_from_geodetic(*AM["frame_lat_lon_h"], max_extent_mm=1_000_000)

    def test_feature_crossing_antimeridian_has_no_wraparound_jump(self):
        frame = self._frame()
        xyz, tris = self._strip(4)
        k = C.quantize_ecef(xyz)
        enu = frame.ecef_q_to_local(k)
        # every triangle edge is short (<= ~125 m); a longitude wrap would produce a ~360 deg / ~40,000 km edge
        edges = [np.linalg.norm(enu[t[i]] - enu[t[(i + 1) % 3]]) for t in tris for i in range(3)]
        self.assertLess(max(edges), 130.0)
        self.assertGreater(max(edges), 100.0)
        # east coordinate is monotone along the centreline across the 180 meridian (+-0 jump)
        east_left = enu[0::2, 0]
        self.assertTrue(np.all(np.diff(east_left) > 0), east_left)
        # triangles keep a consistent winding (all normals point the same way in the local frame)
        nz = [np.cross(enu[t[1]] - enu[t[0]], enu[t[2]] - enu[t[0]])[2] for t in tris]
        self.assertTrue(all(v > 0 for v in nz) or all(v < 0 for v in nz), nz)

    def test_antimeridian_feature_through_observation_and_identity_path(self):
        frame = self._frame()
        xyz, tris = self._strip(4)
        o = Observation("way/am-1", "road", Kind.OBSERVED, frame.digest, C.quantize_ecef(xyz), tris, PROV)
        o.verify_id()
        led = IdentityLedger()
        rec = led.reconcile([o])
        (fid,) = rec.geometry
        self.assertTrue(fid.startswith("f-"))
        # positions survive the observation path bit-exactly and stay inside the frame extent
        self.assertTrue(np.array_equal(rec.geometry[fid].positions_q, C.quantize_ecef(xyz)))
        frame.ecef_q_to_local(rec.geometry[fid].positions_q)       # raises FrameError if out of extent

    def test_frame_origin_on_antimeridian_is_valid_and_round_trips(self):
        frame = self._frame()
        loc = np.array([[-50.0, 3.0, 1.0], [50.0, -3.0, 1.0], [0.0, 0.0, 0.0]])
        back = frame.ecef_q_to_local(frame.local_to_ecef_q(loc))
        self.assertLessEqual(float(np.max(np.abs(back - loc))), C.Q / 2 * math.sqrt(3) + 1e-9)
        # +-50 m east of the origin is on opposite sides of the meridian, yet continuous in ECEF
        ll = C.ecef_to_geodetic(C.dequantize_ecef(frame.local_to_ecef_q(loc[:2])))
        self.assertGreater(abs(ll[0, 1]) , 179.0)
        self.assertGreater(abs(ll[1, 1]), 179.0)


class Poles(unittest.TestCase):
    def test_exact_pole_frame_refused(self):
        for lat in (90.0, -90.0):
            with self.assertRaises(C.FrameError, msg=lat):
                C.frame_from_geodetic(lat, 0.0, 0.0)

    def test_near_pole_inside_100km_of_axis_refused(self):
        for lat in (89.9999, -89.9999, 89.5, 89.2):
            with self.assertRaises(C.FrameError, msg=lat):
                C.frame_from_geodetic(lat, 33.0, 0.0)

    def test_policy_boundary_is_100km_from_axis(self):
        self.assertEqual(C.ENU_MIN_AXIS_DIST_M, 100_000.0)
        # 89.0 deg is ~111 km from the axis => accepted; 89.2 deg is ~89 km => refused
        C.frame_from_geodetic(89.0, 33.0, 0.0)
        C.frame_from_geodetic(-89.0, -150.0, 0.0)

    def test_near_polar_supported_frame_error_bound(self):
        """At 89.0 deg the supported frame still obeys the same round-trip bound (E/N are ill-conditioned in
        longitude but the frame is pinned, so the bound is unchanged)."""
        for lat, lon in ((89.0, 33.0), (-89.0, -150.0), (89.0, 179.99999)):
            f = C.frame_from_geodetic(lat, lon, 0.0)
            rng = np.random.default_rng(3)
            loc = rng.uniform(-8000, 8000, size=(5000, 3))
            back = f.ecef_q_to_local(f.local_to_ecef_q(loc))
            self.assertLessEqual(float(np.max(np.abs(back - loc))), C.Q / 2 * math.sqrt(3) + 1e-9)

    def test_ecef_positions_at_pole_are_fine_only_frames_are_refused(self):
        x = ecef("north_pole")
        self.assertLessEqual(abs(float(x[0, 0])) + abs(float(x[0, 1])), 1e-6)
        k = C.quantize_ecef(x)
        self.assertEqual(int(k[0, 2]), round(C.WGS84_B / C.Q))

    @unittest.expectedFailure
    def test_GAP_polar_frame_available(self):
        """GAP: no local frame exists within 100 km of either pole (ENU east/north undefined at lat=+-90). Polar
        regions therefore cannot be compiled/delivered in the local-frame pipeline. A polar tangent-plane frame
        (e.g. polar-stereographic grid, or ENU with a declared reference meridian) is a future policy decision."""
        C.frame_from_geodetic(89.9999, 0.0, 0.0)


class LocalFrameErrorVsDistance(unittest.TestCase):
    def _frame(self):
        return C.frame_from_geodetic(52.0, 4.5, 0.0)

    def test_round_trip_error_bound_at_0m_1km_8km(self):
        f = self._frame()
        bound = C.Q / 2 * math.sqrt(3) + 1e-9
        rng = np.random.default_rng(11)
        for d in (0.0, 1000.0, 8000.0):
            d_dir = rng.normal(size=(2000, 3))
            d_dir /= np.linalg.norm(d_dir, axis=1, keepdims=True)
            loc = d_dir * d
            err = float(np.max(np.abs(f.ecef_q_to_local(f.local_to_ecef_q(loc)) - loc)))
            self.assertLessEqual(err, bound, d)

    def test_beyond_declared_extent_is_refused_not_degraded(self):
        f = self._frame()
        for d in (10_000.0, 100_000.0):
            with self.assertRaises(C.FrameError, msg=d):
                f.local_to_ecef_q(np.array([[d, 0.0, 0.0]]))
        with self.assertRaises(C.FrameError):
            C.frame_from_geodetic(52.0, 4.5, 0.0, max_extent_mm=10_000_000)

    def test_flat_tangent_plane_departure_from_ellipsoid_is_not_negligible(self):
        """Why the 8.192 km extent exists (DEDUCED + LOCAL-MEASURED): a point d metres east in the tangent plane is
        NOT on the ellipsoid surface; it sits ~d^2/(2R) above it (0.08 m at 1 km, 5 m at 8 km, 7.8 m at 10 km, 784 m at 100 km).
        The frame is a straight ECEF affine map, so there is no error, but 'local z = 0' is not 'h = 0' at range."""
        f = self._frame()
        got = {}
        for d in (0.0, 1000.0, 8000.0, 10_000.0, 100_000.0):
            ecef_m = C.dequantize_ecef(C.quantize_ecef(  # bypass the extent check: raw affine map in float64
                C.dequantize_ecef(np.array([f.origin_q])) + np.array([[d, 0, 0]]) @ f.basis))
            h = float(C.ecef_to_geodetic(ecef_m)[0, 2])
            got[d] = h
            self.assertAlmostEqual(h, d * d / (2 * 6.39e6), delta=0.03 * (d * d / (2 * 6.39e6)) + 1e-3, msg=d)
        self.assertLess(got[1000.0], 0.2)
        self.assertGreater(got[8000.0], 4.0)
        self.assertGreater(got[100_000.0], 700.0)

    def test_float32_visual_spacing_at_extent_meets_1mm(self):
        # R-015: float32 relative to the origin at the 8.192 km extent has spacing 2^-10 m ~ 0.98 mm
        self.assertLessEqual(float(np.spacing(np.float32(8191.999))), 1e-3)


class IdentityIndependence(unittest.TestCase):
    def _obs(self, key, clip_n, bounds_label):
        """Same feature, different delivery clip: more/fewer vertices and a 'bounds' attribute."""
        base = 10 ** 6
        pos = np.array([[base + 10 * i, base + (i % 2) * 10, base] for i in range(clip_n)], dtype=np.int64)
        tris = np.array([[i, i + 1, i + 2] for i in range(clip_n - 2)], dtype=np.int64)
        return Observation(key, "road", Kind.OBSERVED, "sha256:" + "0" * 64, pos, tris, PROV,
                           attributes=(("bounds", bounds_label),))

    def test_different_delivery_bounds_do_not_change_fid(self):
        led = IdentityLedger()
        a = self._obs("way/1", 6, "region-A")
        fid_a = next(iter(led.reconcile([a]).geometry))
        b = self._obs("way/1", 8, "region-B")
        self.assertNotEqual(a.observation_id, b.observation_id)         # observation body differs (content)
        self.assertNotEqual(a.geometry_digest, b.geometry_digest)
        rec = led.reconcile([b])
        self.assertEqual(list(rec.geometry), [fid_a])
        self.assertEqual(rec.created, [])                                # no new feature created
        self.assertEqual(led.fid_of(("pln-src", "way/1")), fid_a)

    def test_region_order_and_extra_features_do_not_move_existing_ids_in_a_shared_ledger(self):
        led = IdentityLedger()
        r1 = led.reconcile([self._obs("way/1", 6, "A"), self._obs("way/2", 6, "A")]).geometry
        ids1 = {o.external_key: f for f, o in r1.items()}
        r2 = led.reconcile([self._obs("way/0", 7, "B"), self._obs("way/2", 9, "B"), self._obs("way/1", 8, "B")]).geometry
        ids2 = {o.external_key: f for f, o in r2.items()}
        self.assertEqual(ids1["way/1"], ids2["way/1"])
        self.assertEqual(ids1["way/2"], ids2["way/2"])
        self.assertNotIn(ids2["way/0"], ids1.values())

    def test_id_carries_no_geometry_or_bounds_content(self):
        led = IdentityLedger()
        fids = {next(iter(led.reconcile([self._obs(f"k{n}", 6 + n, f"b{n}")]).geometry)) for n in range(5)}
        self.assertEqual(fids, {f"f-o3e-default-{i:010d}" for i in range(1, 6)})   # serial only
        self.assertEqual(len(fids), 5)

    def test_independent_ledgers_agree_only_by_accident_documented(self):
        """DEDUCED design consequence (not a defect): serials are allocated by a ledger, so two regions compiled
        with SEPARATE ledgers can give the same feature different IDs unless they share the ledger or use distinct
        authorities. Asserted so the behaviour is explicit."""
        k = self._obs("way/9", 6, "A")
        l1, l2 = IdentityLedger("auth-a"), IdentityLedger("auth-b")
        l2.reconcile([self._obs("way/0", 6, "B")])
        f1 = next(iter(l1.reconcile([k]).geometry))
        f2 = next(iter(l2.reconcile([k]).geometry))
        self.assertNotEqual(f1, f2)
        self.assertTrue(f1.startswith("f-auth-a-") and f2.startswith("f-auth-b-"))


class ManifestPlanetaryFields(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory(prefix="o3e-pln1-", dir=os.environ.get("O3E_TEST_TMP"))
        out = Path(cls._td.name) / "out"
        pipeline.compile_fixture(fixtures.path("flat_terrain"), out)
        cur = workspace.read_current(out)
        cls.manifest = json.loads((workspace.release_dir(out, cur) / "manifest.json").read_bytes())
        cls.features = {"features": product_formats.read_feature_records(workspace.release_dir(out, cur))}

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def test_manifest_is_canonical_and_versioned(self):
        self.assertEqual(self.manifest["schema"], "o3e.manifest")
        self.assertIn("frame", self.manifest)
        self.assertIn("record", self.manifest["frame"])        # origin + basis => positioning is explicit

    @unittest.expectedFailure
    def test_GAP_manifest_has_bounds(self):
        """GAP: manifests carry no spatial bounds (a region/tile cannot be culled or placed without reading
        products). Proposal in handoffs/PLN-1-1.md: additive 'bounds' (null allowed)."""
        self.assertIn("bounds", self.manifest)

    @unittest.expectedFailure
    def test_GAP_manifest_has_geometric_error(self):
        """GAP: no 'geometric_error' field (null allowed) for LOD selection by consumers."""
        self.assertIn("geometric_error", self.manifest)

    @unittest.expectedFailure
    def test_GAP_manifest_has_lod_hierarchy_slot(self):
        """GAP: no 'hierarchy'/'lod' slot (may be null; no semantics yet)."""
        self.assertTrue("hierarchy" in self.manifest or "lod" in self.manifest)

    def test_current_manifest_has_no_engine_or_lod_dependent_identity(self):
        """Guard for the rule 'LOD/tile choices never change feature IDs': feature IDs are ledger serials only."""
        for rec in self.features["features"]:
            self.assertRegex(rec["feature_id"], r"^f-[A-Za-z0-9_.-]+-[0-9]+$")


if __name__ == "__main__":
    unittest.main()
