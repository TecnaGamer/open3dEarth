"""VAL-2: fail-first fixtures + clean controls for the VAL-2 validators (decision O ground holes, wall closure,
independent source reader / source fidelity, landing cross-check, pier evidence). Every defect fixture must be FLAGGED
and its clean control must PASS."""
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np
import shapely

from compiler.tests.test_validate import F, grid, slab, subs
from compiler.validate import closure, coverage, fidelity, ground, landing
from compiler.validate import sources as S
from compiler.validate.artifacts import scene_from_features
from compiler.validate.policy import DEFAULT_POLICY as POL

TMP = os.environ.get("O3E_TEST_TMP")


def wall(x0, y0, x1, y1, z0, z1):
    V = np.array([[x0, y0, z0], [x1, y1, z0], [x1, y1, z1], [x0, y0, z1]], float)
    return V, np.array([[0, 1, 2], [0, 2, 3]], np.int64)


def down(VT):
    V, T = VT
    return V, T[:, [0, 2, 1]]


# ---------------------------------------------------------------- COVERAGE (decision O)
class GroundHolesDecisionO(unittest.TestCase):
    def test_at_grade_deck_fills_hole_no_surface_fails(self):
        holed = grid(0, 10, 0, 10, skip=lambda x, y: 4 < x < 6 and 4 < y < 6)
        deck = grid(3, 7, 3, 7, z=0.2)
        r = subs(coverage.run(scene_from_features([F("t", "terrain", holed),
                                                   F("d", "deck_surface", deck, bgt_level=1)]), POL))
        self.assertEqual(r["ground_holes"]["status"], "PASS")
        self.assertEqual(r["ground_under_elevated"]["status"], "PASS")
        self.assertAlmostEqual(r["ground_holes"]["measured"]["covered_at_grade_m2"], 4.0, places=6)
        bare = subs(coverage.run(scene_from_features([F("t", "terrain", holed)]), POL))
        self.assertEqual(bare["ground_holes"]["status"], "FAIL")
        self.assertAlmostEqual(bare["ground_holes"]["measured"]["holes_no_surface_m2"], 4.0, places=6)

    def test_partial_cover_counts_only_uncovered_area(self):
        holed = grid(0, 10, 0, 10, skip=lambda x, y: 4 < x < 6 and 4 < y < 6)
        deck = grid(3, 5, 3, 7, z=0.2)                          # covers half of the 2 x 2 hole
        r = subs(coverage.run(scene_from_features([F("t", "terrain", holed),
                                                   F("d", "deck_surface", deck, bgt_level=1)]), POL))
        self.assertEqual(r["ground_holes"]["status"], "FAIL")
        self.assertAlmostEqual(r["ground_holes"]["measured"]["holes_no_surface_m2"], 2.0, places=6)


# ---------------------------------------------------------------- WALL CLOSURE
def run_closure(features):
    return subs(closure.run(scene_from_features(features), POL))


class WallClosure(unittest.TestCase):
    def setUp(self):
        self.ground = F("g", "terrain", grid(0, 40, 0, 40, cell=2.0))

    def test_thin_elevated_surface_unclosed_slab_closed(self):
        thin = F("d", "road", grid(15, 25, 15, 25, z=6.0), bgt_level=1)
        r = run_closure([self.ground, thin])
        self.assertEqual(r["elevated_edge_closure"]["status"], "FAIL")
        self.assertAlmostEqual(r["elevated_edge_closure"]["measured"]["unclosed_m"], 40.0, places=6)
        self.assertAlmostEqual(r["elevated_edge_closure"]["findings"][0]["max_uncovered_m"], 6.0, places=6)
        ok = run_closure([self.ground, F("d", "bridge_structure", slab(15, 25, 15, 25, 6.0, 5.2), level=1)])
        self.assertEqual(ok["elevated_edge_closure"]["status"], "PASS")
        self.assertAlmostEqual(ok["elevated_edge_closure"]["measured"]["needs_closure_m"], 40.0, places=6)

    def test_cut_without_walls_fails_with_walls_passes(self):
        road = F("r", "road", grid(0, 40, 18, 22))
        t1 = F("t1", "terrain", grid(0, 40, 0, 18, z=3.0))
        t2 = F("t2", "terrain", grid(0, 40, 22, 40, z=3.0))
        r = run_closure([road, t1, t2])
        self.assertEqual(r["step_edge_closure"]["status"], "FAIL")
        self.assertAlmostEqual(r["step_edge_closure"]["measured"]["unclosed_m"], 72.0, delta=1.0)   # 2 x (40 - 2 x 2 m open)
        w1 = F("w1", "bank_wall", wall(0, 18, 40, 18, 0.0, 3.0))
        w2 = F("w2", "bank_wall", wall(0, 22, 40, 22, 0.0, 3.0))
        ok = run_closure([road, t1, t2, w1, w2])
        self.assertEqual(ok["step_edge_closure"]["status"], "PASS")
        half = run_closure([road, t1, t2, F("w1", "bank_wall", wall(0, 18, 40, 18, 0.0, 1.5)), w2])
        self.assertEqual(half["step_edge_closure"]["status"], "FAIL")              # wall too low by 1.5 m
        self.assertAlmostEqual(half["step_edge_closure"]["findings"][0]["max_uncovered_m"], 1.5, places=6)

    def test_steep_slope_joint_is_not_a_step(self):
        # two terrain features on a 200 % slope meeting at x = 20: a probe 5 cm outward reads 10 cm of slope, which
        # must not be read as a step (neighbour plane evaluated at the edge point)
        a = F("a", "terrain", grid(0, 20, 0, 40, z=lambda x, y: 2.0 * x))
        b = F("b", "terrain", grid(20, 40, 0, 40, z=lambda x, y: 2.0 * x))
        r = run_closure([a, b])
        self.assertEqual(r["edge_census"]["measured"]["needs_closure_m"], 0.0)
        self.assertEqual(r["step_edge_closure"]["status"], "NOT_CHECKED")

    def test_bank_wall(self):
        water = F("w", "water", grid(0, 40, 0, 20))
        land = F("t", "terrain", grid(0, 40, 20, 40, z=1.0))
        self.assertEqual(run_closure([water, land])["bank_closure"]["status"], "FAIL")
        ok = run_closure([water, land, F("b", "bank_wall", wall(0, 20, 40, 20, 0.0, 1.0))])
        self.assertEqual(ok["bank_closure"]["status"], "PASS")

    def test_void_edges(self):
        holed = F("g", "terrain", grid(0, 40, 0, 40, skip=lambda x, y: 18 < x < 22 and 18 < y < 22))
        r = run_closure([holed])
        self.assertEqual(r["void_edges"]["status"], "FAIL")
        self.assertAlmostEqual(r["void_edges"]["measured"]["void_m"], 16.0, places=6)
        self.assertEqual(run_closure([self.ground])["void_edges"]["status"], "PASS")

    def test_region_edge_is_declared_open(self):
        thin = F("d", "road", grid(0, 10, 15, 25, z=6.0), bgt_level=1)     # touches the delivered extent at x=0
        r = run_closure([self.ground, thin])
        # x = 0 edge (10 m) borders void at the extent; the two side edges are open for their first 2 m
        self.assertAlmostEqual(r["elevated_edge_closure"]["measured"]["open_boundary_m"], 4.0, places=6)
        self.assertEqual(r["void_edges"]["status"], "PASS")
        self.assertGreaterEqual(r["edge_census"]["measured"]["open_boundary_m"], 14.0 - 1e-6)
        self.assertAlmostEqual(r["elevated_edge_closure"]["measured"]["unclosed_m"], 26.0, places=6)

    def test_open_surface_semantics(self):
        """EDGE-1: a declared thin top-only jetty over water has physical free edges (reported, not failed); the same
        declaration cannot hide a step (low edge over ground), a travel surface, or a solid with its own underside."""
        water = F("w", "water", grid(0, 40, 0, 40, cell=2.0))
        jetty = lambda cls="structure", z=3.0, VT=None, **a: F("j", cls, VT or grid(15, 25, 15, 25, z=z),  # noqa: E731
                                                                 bgt_level=1, **a)
        ok = run_closure([water, jetty(surface_model="open_surface")])["elevated_edge_closure"]
        self.assertEqual(ok["status"], "PASS")
        self.assertAlmostEqual(ok["measured"]["semantic_classes_m"]["declared_open_over_water"], 40.0, places=6)
        self.assertAlmostEqual(ok["measured"]["declared_open_m"], 40.0, places=6)
        self.assertAlmostEqual(ok["measured"]["unclosed_m"], 0.0, places=6)
        undeclared = run_closure([water, jetty()])["elevated_edge_closure"]
        self.assertEqual(undeclared["status"], "FAIL")
        self.assertAlmostEqual(undeclared["measured"]["semantic_classes_m"]["undeclared_open_edge"], 40.0, places=6)
        # 1 m above terrain: nothing can pass under, a step, not a free deck edge
        low = run_closure([self.ground, jetty(z=1.0, surface_model="open_surface")])["elevated_edge_closure"]
        self.assertEqual(low["status"], "FAIL")
        self.assertAlmostEqual(low["measured"]["semantic_classes_m"]["open_surface_low_edge"], 40.0, places=6)
        high = run_closure([self.ground, jetty(z=6.0, surface_model="open_surface")])["elevated_edge_closure"]
        self.assertEqual(high["status"], "PASS")
        self.assertAlmostEqual(high["measured"]["semantic_classes_m"]["declared_open_high_clearance"], 40.0, places=6)
        road = run_closure([water, jetty("road", surface_model="open_surface")])["elevated_edge_closure"]
        self.assertEqual(road["status"], "FAIL")                        # travel classes may not declare open edges
        self.assertAlmostEqual(road["measured"]["semantic_classes_m"]["invalid_open_declaration"], 40.0, places=6)
        uncarried = run_closure([water, jetty("road")])["elevated_edge_closure"]
        self.assertAlmostEqual(uncarried["measured"]["semantic_classes_m"]["uncarried_travel_surface"], 40.0, places=6)
        V, T = slab(15, 25, 15, 25, 3.0, 2.5)
        keep = np.array([t for t in T if not (np.ptp(V[t][:, 2]) > 0)])           # top + underside, no side walls
        solid = run_closure([water, F("j", "structure", (V, keep), bgt_level=1, surface_model="open_surface")])
        self.assertEqual(solid["elevated_edge_closure"]["status"], "FAIL")       # declared open but has an underside
        self.assertGreater(solid["elevated_edge_closure"]["measured"]["semantic_classes_m"]["invalid_open_declaration"], 0)

    def test_tunnel_road_enclosed_by_bore_walls(self):
        terr = F("t", "terrain", grid(0, 40, 0, 40, z=20.0, cell=2.0))
        road = F("r", "tunnel_road", grid(10, 30, 18, 22), level=-1)
        ceil = F("c", "tunnel_bore", down(grid(10, 30, 18, 22, z=5.0)), level=-1)
        walls = [F("b1", "tunnel_bore", wall(10, 18, 30, 18, 0.0, 5.0), level=-1),
                 F("b2", "tunnel_bore", wall(10, 22, 30, 22, 0.0, 5.0), level=-1),
                 F("b3", "tunnel_bore", wall(10, 18, 10, 22, 0.0, 5.0), level=-1),
                 F("b4", "tunnel_bore", wall(30, 18, 30, 22, 0.0, 5.0), level=-1)]
        ok = run_closure([terr, road, ceil, *walls])
        self.assertEqual(ok["overhang_edge_closure"]["status"], "PASS")
        bad = run_closure([terr, road, ceil, *walls[:1]])
        self.assertEqual(bad["overhang_edge_closure"]["status"], "FAIL")
        self.assertAlmostEqual(bad["overhang_edge_closure"]["measured"]["unclosed_m"], 28.0, places=6)


# ---------------------------------------------------------------- SOURCE READER / FIDELITY
class SourceFidelity(unittest.TestCase):
    def test_compare_class_missing_spurious_outside(self):
        sq = lambda x, y: shapely.box(x, y, x + 10, y + 10)           # noqa: E731
        src = {"a": (sq(0, 0), {}), "b": (sq(20, 0), {})}
        box = shapely.box(-100, -100, 100, 100)
        clean = fidelity.compare_class("x", src, set(), set(), {"a": sq(0, 0), "b": sq(20, 0)}, {}, {"a": ["fa"], "b": ["fb"]},
                                       box, POL)
        self.assertEqual(clean["status"], "PASS")
        self.assertAlmostEqual(clean["measured"]["class_iou"], 1.0, places=9)
        bad = fidelity.compare_class("x", src, {"c"}, set(), {"a": sq(2, 0), "c": sq(50, 50)}, {},
                                     {"a": ["fa"], "c": ["fc"]}, box, POL)
        self.assertEqual(bad["status"], "FAIL")
        m = bad["measured"]
        self.assertEqual(m["missing"], 1)
        self.assertEqual(m["spurious_by_problem"]["superseded_source_version"], 1)
        self.assertEqual(m["features_outside_source"], 1)
        out = [f for f in bad["findings"] if "outside_m2" in f][0]
        self.assertAlmostEqual(out["outside_max_dist_m"], 2.0, places=6)
        # a missing key whose area another delivered feature covers is reported but does not fail
        inner = fidelity.compare_class("x", {"a": (sq(0, 0), {}), "b": (shapely.box(2, 2, 4, 4), {})}, set(), set(),
                                       {"a": sq(0, 0)}, {}, {"a": ["fa"]}, box, POL)
        self.assertEqual(inner["measured"]["missing"], 1)
        self.assertEqual(inner["measured"]["missing_not_covered_by_other_delivered"], 0)
        self.assertEqual(inner["status"], "PASS")
        # a deficit explained by the declared trimmed area is not a finding; an unexplained one is
        part = fidelity.compare_class("x", {"a": (sq(0, 0), {})}, set(), set(), {"a": shapely.box(0, 0, 5, 10)},
                                      {"a": 50.0}, {"a": ["fa"]}, box, POL)
        self.assertEqual(part["measured"]["features_unexplained_deficit"], 0)
        part = fidelity.compare_class("x", {"a": (sq(0, 0), {})}, set(), set(), {"a": shapely.box(0, 0, 5, 10)},
                                      {"a": 0.0}, {"a": ["fa"]}, box, POL)
        self.assertEqual(part["measured"]["features_unexplained_deficit"], 1)

    def test_sea_side_from_coastline_direction(self):
        # OSM coastline: land on the left. Coast running east along y = 50: water is south (y < 50)
        els = [{"type": "way", "id": 1, "tags": {"natural": "coastline"},
                "geometry": [{"lat": 50.0, "lon": -10.0}, {"lat": 50.0, "lon": 110.0}]}]
        box = shapely.box(0, 0, 100, 100)
        conv = lambda a, h: a                                          # noqa: E731
        good = scene_from_features([F("w", "water", grid(0, 100, 0, 50, cell=10.0))])
        r = fidelity._bergen_water(good, POL, els, conv, box)
        self.assertEqual(r["status"], "PASS")
        self.assertAlmostEqual(r["measured"]["class_iou"], 1.0, places=6)
        wrong = scene_from_features([F("w", "water", grid(0, 100, 50, 100, cell=10.0))])
        self.assertEqual(fidelity._bergen_water(wrong, POL, els, conv, box)["status"], "FAIL")

    def test_independent_crs_matches_frame_module(self):
        import pyproj
        from compiler.coordinates import Q, frame_from_geodetic
        frame = frame_from_geodetic(60.39, 5.33, 0.0)
        to = S.ToFrame(frame.to_record(), None)
        lon, lat, h = np.array([5.33, 5.335, 5.325]), np.array([60.39, 60.392, 60.387]), np.array([40.0, 90.0, 10.0])
        mine = to.enu_from_lonlat(lon, lat, h - to.h0)
        ecef = np.column_stack(pyproj.Transformer.from_crs("EPSG:4937", "EPSG:4936", always_xy=True).transform(lon, lat, h))
        ref = frame.ecef_q_to_local(np.round(ecef / Q).astype(np.int64))
        self.assertLess(float(np.abs(mine - ref).max()), 1e-5)

    def test_raw_inputs_bound_by_release_digest(self):
        with tempfile.TemporaryDirectory(prefix="o3e-val2-", dir=TMP) as td:
            root = Path(td)
            inputs = []
            for name, rel in S.REGIONS["bergen_slice1"]["files"].items():
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(json.dumps({"name": name}).encode())
                inputs.append({"name": name, "digest": "sha256:" + hashlib.sha256(p.read_bytes()).hexdigest()})
            self.assertEqual(len(S.bind_inputs("bergen_slice1", inputs, root)), 4)
            (root / S.REGIONS["bergen_slice1"]["files"]["osm"]).write_bytes(b"{}")      # raw changed after the build
            with self.assertRaises(S.SourceUnavailable):
                S.bind_inputs("bergen_slice1", inputs, root)
            with self.assertRaises(S.SourceUnavailable):
                S.bind_inputs("synthetic", inputs, root)

    def test_bgt_reader_excludes_superseded_records(self):
        with tempfile.TemporaryDirectory(prefix="o3e-val2-", dir=TMP) as td:
            p = Path(td) / "w.geojson"
            ring = [[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]
            p.write_text(json.dumps({"features": [
                {"properties": {"lokaal_id": "A", "eind_registratie": None, "termination_date": None},
                 "geometry": {"type": "Polygon", "coordinates": [ring]}},
                {"properties": {"lokaal_id": "B", "eind_registratie": "2017-01-01", "termination_date": None},
                 "geometry": {"type": "Polygon", "coordinates": [ring]}}]}))
            recs = S.read_bgt(p)
            self.assertEqual([r["key"] for r in recs if r["current"]], ["A"])


# ---------------------------------------------------------------- LANDING CROSS-CHECK
class _Identity:
    def enu(self, x, y, h=0.0):
        x, y = np.atleast_1d(x), np.atleast_1d(y)
        return np.column_stack([x, y, np.zeros(len(x))])


class LandingCrossCheck(unittest.TestCase):
    """EDGE-1 landing@2: verdict from the INTERIM policy tolerance on matched contact geometry; historical claims are
    diagnostics; unresolved expected contacts fail; declared discontinuities are bounded and reported, never hidden."""
    STATIONS = {"landing_points_mm": [[10000, y, 1] for y in (500, 1500, 2500, 3500)]}

    def scene(self, bump, decl=None, deck_z=0.0):
        road = F("a", "road", grid(0, 10, 0, 4), bgt_level=0)
        zf = lambda x, y: deck_z + np.where((np.abs(x - 10) < 1e-9) & (np.abs(y - 2) < 1e-9), bump, 0.0)   # noqa: E731
        attrs = {"bgt_level": 1}
        if decl is not None:
            attrs["declared_discontinuities"] = json.dumps(decl)
        deck = F("b", "road", grid(10, 20, 0, 4, z=zf), **attrs)
        return scene_from_features([road, deck])

    def run_(self, bump, rep=None, **kw):
        return landing.evaluate(self.scene(bump, **kw), POL, _Identity(), rep or self.STATIONS, "rotterdam_slice1")[0]

    def test_vertex_between_stations_is_found(self):
        ok = self.run_(0.0)
        self.assertEqual(ok["status"], "PASS")
        bad = self.run_(0.08)                     # 80 mm at a deck vertex 0.5 m from two stations
        self.assertEqual(bad["status"], "FAIL")
        self.assertAlmostEqual(bad["measured"]["max_abs_step_mm"], 80.0, places=6)
        end = bad["findings"][0]
        self.assertEqual(end["status"], "FAIL")
        for k in ("min_mm", "median_mm", "p90_mm", "max_mm", "n"):     # full distribution, not only pass/fail
            self.assertIn(k, end["collision"])

    def test_verdict_from_interim_policy_not_historical_claim(self):
        r = self.run_(0.040)                      # 40 mm: above M2-b's claimed 37 mm, below the interim 50 mm
        self.assertEqual(r["status"], "PASS")
        self.assertEqual(r["measured"]["tolerance_m"], POL.landing_step_interim_m)
        self.assertIn("INTERIM", r["measured"]["tolerance_status"])
        self.assertFalse(r["measured"]["historical_claims"]["applies_to_this_manifest"])
        self.assertIn("landing_step_interim_m", POL.to_record()["interim"])

    def test_expected_contact_without_geometry_is_unresolved(self):
        rep = {"landing_points_mm": self.STATIONS["landing_points_mm"] + [[30000, 2000, 1]]}   # no joint at x = 30
        r = self.run_(0.0, rep)
        self.assertEqual(r["status"], "FAIL")
        self.assertEqual(r["measured"]["unresolved_ends"], 1)
        self.assertIn("UNRESOLVED", [f["status"] for f in r["findings"]])

    def test_passage_edge_is_not_a_contact(self):
        r = self.run_(0.0, deck_z=3.0)            # deck 3 m above the road at the shared plan boundary: overpass edge
        self.assertEqual(r["measured"]["contact_samples"], 0)
        self.assertEqual(r["measured"]["unresolved_ends"], 1)        # ... so the declared landing has no contact

    def test_declared_discontinuity_bounded_and_reported(self):
        d = {"a": [10000, 0], "b": [10000, 4000], "kind": "expansion_joint", "max_step_mm": 100,
             "evidence": "synthetic test record"}
        ok = self.run_(0.08, decl=[d])
        self.assertEqual(ok["status"], "PASS")
        dd = ok["measured"]["declared_discontinuities"]
        self.assertEqual(dd["valid"], 1)
        self.assertGreater(dd["samples"], 0)
        self.assertAlmostEqual(dd["steps"]["max_mm"], 80.0, places=6)          # reported, not hidden
        over = self.run_(0.08, decl=[dict(d, max_step_mm=50)])
        self.assertEqual(over["status"], "FAIL")
        self.assertGreaterEqual(over["measured"]["declared_discontinuities"]["over_declared_bound"], 1)
        for bad in (dict(d, evidence=""), dict(d, kind="seam"), dict(d, max_step_mm=5000)):
            r = self.run_(0.0, decl=[bad])
            self.assertEqual(r["status"], "FAIL", bad)
            self.assertEqual(r["measured"]["declared_discontinuities"]["invalid"], 1)


# ---------------------------------------------------------------- PIER EVIDENCE
class PierEvidence(unittest.TestCase):
    def scene(self, footprint):
        V, T = slab(0, 1, 0, 1, 5.0, 0.0)
        p = {"feature_id": "p", "class": "bridge_pier", "V": V, "T": T[:10],
             "attrs": {"support_rule": "nvdb_lengste_spenn_min_supports_equal_spacing", "nvdb_bridge": "7"},
             "ext": [["no.nvdb.bru", "7#pier1"]], "assertions": {"footprint": footprint, "height": "INFERRED"}}
        return scene_from_features([p])

    def test_observed_claim_without_pier_source_fails(self):
        self.assertEqual(subs(ground.run(self.scene("INFERRED"), POL))["pier_evidence"]["status"], "PASS")
        bad = subs(ground.run(self.scene("OBSERVED"), POL))["pier_evidence"]
        self.assertEqual(bad["status"], "FAIL")
        self.assertEqual(bad["measured"]["by_basis"], {"nvdb_span_rule": 1})


class PierBearing(unittest.TestCase):
    """EDGE-1 / M2-R2-07: a pier supports a span only if it bears on the deck (gap at the bearing point <= policy);
    a non-bearing delivered pier is a measured structural defect, a span gap with no source positions is reported
    as an observation gap, and the count bound is labelled DERIVED."""
    def scene(self, gap, pier_assert="INFERRED"):
        from compiler.tests.test_validate import prism
        g = F("g", "terrain", grid(-2, 42, -4, 8, cell=2.0))
        deck = F("d", "bridge_structure", slab(0, 40, -2, 6, 6.0, 5.0), level=1)
        V, T = prism(19, 21, 1, 3, 0.0, 5.0 - gap)
        p = {"feature_id": "p", "class": "bridge_pier", "V": V, "T": T,
             "attrs": {"support_rule": "nvdb_lengste_spenn_min_supports_equal_spacing", "nvdb_bridge": "7"},
             "ext": [["no.nvdb.bru", "7#pier1"]], "assertions": {"footprint": pier_assert, "height": "INFERRED"}}
        deck["attrs"].update(nvdb_lengste_spenn_mm=25000, nvdb_lengde_mm=40000)
        deck["ext"] = [["no.nvdb.bru", "7"]]
        return scene_from_features([g, deck, p])

    def test_bearing_vs_void(self):
        from compiler.validate import clearance
        ok = subs(ground.run(self.scene(0.0), POL))["pier_tops"]
        self.assertEqual(ok["status"], "PASS")
        self.assertEqual(ok["measured"]["bearing"], 1)
        bad = subs(ground.run(self.scene(0.20), POL))["pier_tops"]          # the old 200 mm construction gap
        self.assertEqual(bad["status"], "FAIL")
        self.assertAlmostEqual(bad["findings"][0]["gap_to_deck_m"], 0.20, places=9)
        sup = subs(clearance.run(self.scene(0.20), POL))
        self.assertEqual(sup["bridge_support"]["status"], "FAIL")            # a delivered pier that does not bear
        self.assertEqual(sup["bridge_support"]["findings"][0]["cause"], "measured_structural_defect")
        sup_ok = subs(clearance.run(self.scene(0.0), POL))
        self.assertEqual(sup_ok["bridge_support"]["findings"][0]["piers_bearing"], 1)

    def test_observation_gap_is_separate(self):
        from compiler.validate import clearance
        sc = self.scene(0.0)
        sc.meta["scene_report"] = {"piers": [
            {"bridge": "7", "k": 1, "status": "placed"}, {"bridge": "7", "k": 2, "status": "no_room_below_deck"},
            {"bridge": "7", "status": "count_basis", "count_basis": "DERIVED", "candidates": 2,
             "centreline_length_mm": 40000, "lengste_spenn_mm": 12000}]}
        # span 20 m > observed 12 m limit, the missing candidate was not placed (no positions in the source)
        sc2 = self.scene(0.0)
        sc2.attrs[1]["nvdb_lengste_spenn_mm"] = 12000
        sc2.meta["scene_report"] = sc.meta["scene_report"]
        r = subs(clearance.run(sc2, POL))
        self.assertEqual(r["bridge_support"]["status"], "PASS")
        self.assertEqual(r["bridge_support_observation_gap"]["status"], "FAIL")
        self.assertEqual(r["bridge_support_observation_gap"]["findings"][0]["cause"], "observation_unavailable")
        ev = subs(ground.run(sc2, POL))["pier_evidence"]
        b = ev["measured"]["nvdb_bridges"][0]
        self.assertIn("DERIVED", b["count_label"])
        self.assertEqual(b["derived_min_supports_centreline"], 3)
        self.assertEqual(b["candidates"], b["reported"])


if __name__ == "__main__":
    unittest.main()
