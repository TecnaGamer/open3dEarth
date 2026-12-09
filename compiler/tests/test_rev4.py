"""REV4-FIX: fail-first tests of the DEMO-REV4 findings 1, 2, 3, 5, 6, 7, 8 (reviews/DEMO-REV4-codex.md). Each class
tests the rule behind the finding, not only the example. Synthetic fixtures and made-up token values only.

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_rev4.py
"""
import hashlib
import importlib.util
import json
import os
import shutil
import signal
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import shapely

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters"), str(ROOT / "tools" / "acquire")]

from compiler.adapters import AdapterError  # noqa: E402
from compiler.observations import Kind, Provenance, ProvenanceError, _assertions  # noqa: E402

BOX = [362330000, 4349100000, 362350000, 4349120000]          # 20 m x 20 m, NAD83(2011) / UTM 18N
SURVEY = "TEST_SURVEY_A"


def _tmp(prefix):
    base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
    base.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix=prefix, dir=base))


def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _tif(path, epsg, res=1.0):
    import rasterio
    from rasterio.transform import from_origin
    n = int(20 / res)
    with rasterio.open(path, "w", driver="GTiff", height=n, width=n, count=1, dtype="float32", crs=f"EPSG:{epsg}",
                       transform=from_origin(BOX[0] / 1000.0, BOX[3] / 1000.0, res, res), nodata=-9999.0) as ds:
        ds.write(np.full((n, n), 2.0, np.float32), 1)


def _compound_wkt(h=6347, v=5703, geoid="Geoid18"):
    import pyproj
    a, b = pyproj.CRS.from_epsg(h).to_wkt("WKT1_GDAL"), pyproj.CRS.from_epsg(v).to_wkt("WKT1_GDAL")
    return f'COMPD_CS["test {h} + {v} - {geoid}",{a},{b}]'


def _las(path, wkt):
    import laspy
    h = laspy.LasHeader(version="1.4", point_format=6)
    if wkt is not None:
        h.vlrs.append(laspy.vlrs.known.WktCoordinateSystemVlr(wkt))
        h.global_encoding.wkt = True
    las = laspy.LasData(h)
    las.write(str(path))


def _decl(path, **over):
    d = {"sha256": _sha(path), "survey": SURVEY, "crs_epsg": 6347, "vertical_epsg": 5703, "geoid": "GEOID18",
         "basis": "test fixture"}
    d.update(over)
    return {k: v for k, v in d.items() if v is not None}


# ---- finding 1: CRS, vertical datum and survey identity are verified, never assumed ---------------------------------
class CompiledInputs(unittest.TestCase):
    """pipeline_real.declared_inputs is what every compile and verify-region runs."""

    def setUp(self):
        self.d = _tmp("rev4c_")
        self.addCleanup(shutil.rmtree, self.d, True)

    def region(self, epsg=26918, decl="good", **top):
        p = self.d / "dem.tif"
        _tif(p, epsg)
        (self.d / "dem.tif.provenance.json").write_text(json.dumps(
            {"licence_id": "ODbL-1.0", "attribution": "t", "sha256": _sha(p)}))
        # org.osm.* has no product restriction, so only the CRS rule is under test
        spec = {"path": "dem.tif", "source_id": "org.osm.testdem", "kind": "dem"}
        if decl == "good":
            decl = _decl(p, file_crs_epsg=26918)
        elif callable(decl):
            decl = decl(p)
        if decl is not None:
            spec["declaration"] = decl
        r = {"name": "t", "profile": "generic", "crs_epsg": 6347, "vertical_epsg": 5703, "survey": SURVEY,
             "bbox_mm": BOX, "inputs": {"dtm": spec}}
        r.update(top)
        return r

    def run_(self, region):
        from compiler.real import pipeline_real as PR
        return PR.declared_inputs(region, self.d)

    def refused(self, region, why=""):
        with self.assertRaisesRegex(AdapterError, why):
            self.run_(region)

    def test_verified_declaration_is_accepted(self):
        self.assertEqual(len(self.run_(self.region())), 1)

    def test_a_note_cannot_turn_zone_17_into_zone_18(self):
        self.refused(self.region(26917, None, dtm_crs_epsg=26917, dtm_crs_note="same thing, trust me"))
        self.refused(self.region(26917, lambda p: _decl(p, file_crs_epsg=26917)), "horizontal")

    def test_no_declaration_is_refused(self):
        self.refused(self.region(26918, None), "declaration")
        self.refused(self.region(6347, None), "declaration")

    def test_declaration_is_bound_to_the_checksum(self):
        self.refused(self.region(26918, lambda p: _decl(p, file_crs_epsg=26918, sha256="0" * 64)), "sha256")

    def test_survey_and_vertical_must_be_stated_and_agree(self):
        for bad in ({"survey": None}, {"survey": "OTHER"}, {"vertical_epsg": None}, {"vertical_epsg": 5941},
                    {"geoid": None}, {"geoid": "GEOID12B"}, {"basis": None}):
            with self.subTest(bad=bad):
                self.refused(self.region(26918, lambda p: _decl(p, file_crs_epsg=26918, **bad)))

    def test_relabel_must_name_what_the_file_says(self):
        self.refused(self.region(26918, lambda p: _decl(p)), "horizontal")

    def test_declarations_are_part_of_the_action_key(self):
        from compiler.real import pipeline_real as PR
        r = self.region()
        a = json.dumps(PR._bbox_config(r), sort_keys=True)
        r["inputs"]["dtm"]["declaration"]["survey"] = "OTHER"
        self.assertNotEqual(a, json.dumps(PR._bbox_config(r), sort_keys=True))


class DerivationInputs(unittest.TestCase):
    def setUp(self):
        self.d = _tmp("rev4d_")
        self.addCleanup(shutil.rmtree, self.d, True)

    def derive(self, wkt=None, dem_epsg=26918, dem_decl=None, laz_decl=None):
        from compiler.real.places import derive as D
        from compiler.real.pointcloud import Points
        dem, laz, osm = self.d / "dem.tif", self.d / "tile.las", self.d / "osm.json"
        _tif(dem, dem_epsg)
        _las(laz, wkt)
        osm.write_text(json.dumps({"elements": []}))
        region = {"name": "t", "profile": "generic", "crs_epsg": 6347, "vertical_epsg": 5703, "survey": SURVEY,
                  "bbox_mm": BOX, "source_declarations": {
                      "dem": _decl(dem, file_crs_epsg=26918, product="dem", **(dem_decl or {})),
                      "laz": _decl(laz, product="laz", acquisition="x", **(laz_decl or {}))}}
        (self.d / "region.json").write_text(json.dumps(region))
        x = np.arange(BOX[0] + 100, BOX[2], 1000)
        pts = Points.from_mm(x, np.full(len(x), BOX[1] + 500), np.full(len(x), 2000), np.ones(len(x), int))
        out = self.d / "out"
        with mock.patch.object(D, "read_points", lambda *a: (pts, "none")), \
                mock.patch.object(D, "vegetation_doc", lambda *a: (b"{}", {})), \
                mock.patch.object(D, "osm_alignment", lambda *a: {}), mock.patch.object(D, "dem_vs_ground", lambda *a: {}), \
                mock.patch("builtins.print"):
            D.main(["--region", str(self.d / "region.json"), "--dem", str(dem), "--laz", str(laz), "--osm", str(osm),
                    "--out", str(out), "--workdir", str(self.d / "work")])
        return out

    def refused(self, why, **kw):
        with self.assertRaisesRegex(Exception, why):
            self.derive(**kw)
        self.assertFalse((self.d / "out").exists() and any((self.d / "out").iterdir()), "no output after a refusal")

    def test_verified_tile_is_accepted(self):
        out = self.derive(_compound_wkt())
        self.assertTrue((out / "lidar_surface.tif").is_file())

    def test_ellipsoidal_heights_refused(self):
        import pyproj
        wkt = pyproj.CRS.from_epsg(6347).to_3d().to_wkt("WKT2_2019")
        self.refused("ellipsoidal", wkt=wkt)

    def test_other_vertical_datum_or_geoid_or_zone_refused(self):
        self.refused("vertical", wkt=_compound_wkt(6347, 6360))          # NAVD88 height in US survey feet
        self.refused("geoid", wkt=_compound_wkt(geoid="Geoid12B"))
        self.refused("horizontal", wkt=_compound_wkt(6346))

    def test_wkt_whose_code_disagrees_with_its_parameters_refused(self):
        wkt = _compound_wkt().replace('"central_meridian",-75', '"central_meridian",-81')
        self.assertIn("-81", wkt)
        self.refused("horizontal", wkt=wkt)

    def test_tile_without_crs_needs_the_declaration_only(self):
        self.assertTrue((self.derive(None) / "lidar_surface.tif").is_file())
        shutil.rmtree(self.d / "out")
        self.refused("vertical", wkt=None, laz_decl={"vertical_epsg": None})

    def test_wrong_survey_or_checksum_refused(self):
        self.refused("survey", wkt=_compound_wkt(), laz_decl={"survey": "OTHER"})
        self.refused("sha256", wkt=_compound_wkt(), laz_decl={"sha256": "1" * 64})
        self.refused("sha256", wkt=_compound_wkt(), dem_decl={"sha256": "1" * 64})

    def test_zone_17_dem_refused(self):
        self.refused("horizontal", wkt=_compound_wkt(), dem_epsg=26917)


# ---- finding 2: terms cover only the checksummed products that have evidence ----------------------------------------
class Terms(unittest.TestCase):
    def test_unrelated_tile_with_a_matching_label_is_refused(self):
        from compiler.real import sources
        d = _tmp("rev4t_")
        self.addCleanup(shutil.rmtree, d, True)
        (d / "x.tif").write_bytes(b"another tile")
        for sid in ("us.usgs.3dep.dem1m", "us.usgs.3dep.lpc_surface", "us.usgs.3dep.canopy", "us.usgs.3dep.other"):
            (d / "x.tif.provenance.json").write_text(json.dumps(
                {"licence_id": "LicenseRef-USGS-3DEP-Terms", "attribution": "t", "sha256": _sha(d / "x.tif")}))
            with self.subTest(sid=sid), self.assertRaisesRegex((AdapterError, ProvenanceError), "UNKNOWN_TERMS"):
                sources.open_input("dtm", {"path": "x.tif", "source_id": sid, "kind": "dem"}, d).provenance()

    def test_gate_checks_the_primary_and_every_contribution(self):
        from compiler import terms as T
        from compiler.real.scene import combine_prov
        reg = T.TermsRegistry.load()
        steps = {"a": "PRESERVES", "contrib:*": "PRESERVES"}
        recs = [r for r in reg.records.values() if r["terms_id"] == "us.usgs.3dep"]
        products = {p["source_id"]: p["sha256"] for p in recs[0]["products"]}
        self.assertEqual(recs[0]["source_prefixes"], [])
        for p in recs[0]["products"]:
            self.assertIn(p["label"], ("PUBLISHED", "DEDUCED"))
            self.assertTrue(p["basis"])

        def prov(sid, sha):
            return Provenance(sid, f"v; sha256:{sha}", "v", "t", reg.licence_for_source(sid), "x", ("a@1",),
                              reg.terms_for_source(sid))
        good = prov("us.usgs.3dep.dem1m", products["us.usgs.3dep.dem1m"])
        bad = prov("us.usgs.3dep.dem1m", "2" * 64)
        T.check_provenance(good, Kind.INFERRED, reg, steps, "t")
        with self.assertRaisesRegex(ProvenanceError, "UNKNOWN_TERMS"):
            T.check_provenance(bad, Kind.INFERRED, reg, steps, "t")
        osm = prov("org.osm.overpass", "3" * 64)
        T.check_provenance(combine_prov(osm, [good], ()), Kind.INFERRED, reg, steps, "t")
        with self.assertRaisesRegex(ProvenanceError, "UNKNOWN_TERMS"):
            T.check_provenance(combine_prov(osm, [good, bad], ()), Kind.INFERRED, reg, steps, "t")


# ---- finding 3: a defaulted value is INFERRED, per attribute --------------------------------------------------------
class Defaults(unittest.TestCase):
    def _stub(self):
        from compiler.real import scene_osm as SO
        from compiler.real import sources
        reg = sources.terms_registry()
        base = Provenance("org.osm.overpass", "v; sha256:" + "4" * 64, "v", "t", "ODbL-1.0", "x", ("osm-overpass@1",),
                          reg.terms_for_source("org.osm.overpass"))
        got = []
        def add(source, key, cls, kind, v, t, attrs, prov, lines=False, fp=None, assertions=()):
            _assertions(assertions, kind, ("footprint", "height", "surface"), key, ("width",))   # the record contract
            got.append((kind, dict(assertions), prov.processing, attrs))
        s = types.SimpleNamespace(
            ground_z=lambda x, y: np.full(np.shape(x), 2.0), z_kind=lambda v, shore=False: (Kind.OBSERVED, 0),
            shore_lift_mm=lambda v: 0, osm_prov=lambda: base, dtm_prov=base, P={}, report={},
            field=types.SimpleNamespace(cell=2.0), _add=add)
        return SO, s, got

    def _tags(self, **t):
        return {"highway": "residential", **t}

    def test_road_surface_and_width(self):
        SO, s, got = self._stub()
        face = shapely.box(0, 0, 4, 4)
        for tags, want in ((self._tags(), Kind.INFERRED), (self._tags(surface="gravel"), Kind.INFERRED),
                           (self._tags(surface="asphalt"), Kind.OBSERVED),
                           ({"highway": "footway"}, Kind.INFERRED)):
            (role, mat, mstep, mrule), _ = SO.OsmSceneBuilder.classify(tags)
            w, wrule, wev = SO.road_width(tags, {"highway_widths_mm": {"*": 5000}})
            h = types.SimpleNamespace(tags=tags, key="way/1")
            p = types.SimpleNamespace(faces=np.array([face], dtype=object), geom=face, inp=role,
                                      rec=types.SimpleNamespace(data={"osm": h, "w": w, "wrule": wrule, "wev": wev,
                                                                      "mat": mat, "mstep": mstep, "mrule": mrule}))
            SO.OsmSceneBuilder._road(s, p, {}, "cell@1")
            with self.subTest(tags=tags):
                self.assertEqual(got[-1][1]["surface"], want)

    def test_centreline_with_a_default_width_is_not_observed(self):
        SO, s, got = self._stub()
        line = shapely.linestrings([(0.0, 2.0), (4.0, 2.0)])
        for tags, want in ((self._tags(), Kind.INFERRED), (self._tags(lanes="2"), Kind.INFERRED),
                           (self._tags(width="6"), Kind.OBSERVED)):
            w, wrule, wev = SO.road_width(tags, {"highway_widths_mm": {"*": 5000}, "lane_width_mm": 3000})
            c = types.SimpleNamespace(key="way/1", data={"osm": types.SimpleNamespace(tags=tags, key="way/1"),
                                                         "parts": [line], "w": w, "wrule": wrule, "wev": wev})
            s.L0 = [types.SimpleNamespace(inp="road_car", rec=types.SimpleNamespace(key="way/1"),
                                          geom=shapely.box(0, 0, 4, 4))]
            s.road_cands = [(0, "road_car", c, None)]
            SO.OsmSceneBuilder._osm_centrelines(s)
            kind, asr, proc, _ = got[-1]
            with self.subTest(tags=tags):
                self.assertEqual((kind, asr["width"]), (want, want))

    def test_gate_refuses_an_observed_attribute_with_a_default_step(self):
        from compiler import terms as T
        reg = T.TermsRegistry.load()
        base = reg.terms_for_source("org.osm.overpass")
        for step, name in (("default-material", "surface"), ("osm-class-width", "width"), ("osm-lanes-width", "width"),
                           ("default-height", "height"), ("osm-levels-height", "height")):
            prov = Provenance("org.osm.overpass", "v", "v", "t", "ODbL-1.0", "x", (step + "@1",), base)
            def obs(k):
                return types.SimpleNamespace(provenance=prov, kind=Kind.INFERRED, source_key="k",
                                             assertions=((name, k), ("footprint", Kind.INFERRED)))
            steps = {step: "INFERS"}
            with self.subTest(step=step):
                T.gate([obs(Kind.INFERRED)], [], reg, steps)
                with self.assertRaisesRegex(ProvenanceError, "MISLABELED_EVIDENCE"):
                    T.gate([obs(Kind.OBSERVED)], [], reg, steps)


# ---- finding 5: ground-level parts of a door go through one placement guard -----------------------------------------
class DoorSteps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from compiler.tests import test_facfp as F
        cls.F = F
        cls.tmp = _tmp("rev4f_")
        cls.rel = F.make_release(cls.tmp / "rel")
        cls.plain = F.run(cls.rel, "temperate_brick")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def lane(self, y):
        z = self.F.Z0
        return np.array([[0.0, y, z], [60.0, y, z]]), np.array([0.0, 60.0])

    def deepest(self, fac):
        """Largest outward reach of anything emitted for a door (record extents: ..., w0, w1, ...)."""
        return max(e[7] for e in fac.elements if e[1] == "doors")

    def supplied(self, out, h=0.03):
        rec = json.loads(json.dumps(self.plain.layouts))
        n = 0
        for r in rec.values():
            for w in r["walls"]:
                for e in w["elements"]:
                    if e["type"] == "door":
                        e["step"] = {"material": "solid_stone_light", "h": h, "over": 0.05, "out": out}
                        e["head"] = None
                        n += 1
        self.assertGreater(n, 0)
        return rec

    def test_supplied_step_off_the_lane_is_kept(self):
        fac = self.F.run(self.rel, "temperate_brick", layouts=self.supplied(0.8), lane=self.lane(0.0)[0],
                         s=self.lane(0.0)[1])
        self.assertAlmostEqual(self.deepest(fac), 0.8, places=3)

    def test_supplied_step_into_the_lane_is_left_out(self):
        lane, s = self.lane(10.0)                                  # 2 m in front of the walls on y = 12
        fac = self.F.run(self.rel, "temperate_brick", layouts=self.supplied(1.0), lane=lane, s=s)
        self.assertLess(self.deepest(fac), 0.3)
        self.assertGreater(sum(v for k, v in fac.report["skipped"].items() if k.startswith("door_step_")), 0)

    def test_generated_plain_door_step_takes_the_same_decision(self):
        lane, s = self.lane(11.0)
        fac = self.F.run(self.rel, "temperate_brick", lane=lane, s=s)
        steps = [e["step"] for r in fac.layouts.values() for w in r["walls"] for e in w["elements"]
                 if e["type"] == "door"]
        self.assertTrue(steps)
        self.assertEqual([x for x in steps if x], [])


# ---- finding 6: conflicting duplicate register units never depend on input order ------------------------------------
class BagUnits(unittest.TestCase):
    PANDS = [{"id": "p1", "properties": {"identificatie": "0599100000000001"}}]

    def unit(self, doel, area=50, ref="p1", status="Verblijfsobject in gebruik"):
        return {"id": "u1", "properties": {"identificatie": "0599010000000001", "status": status,
                                           "gebruiksdoel": doel, "oppervlakte": area, "pand.href": ["x/" + ref]}}

    def test_conflicts_fail_closed_in_both_orders(self):
        import bag_use
        a = self.unit("woonfunctie")
        for b in (self.unit("winkelfunctie"), self.unit("woonfunctie", 60), self.unit(None),
                  self.unit("woonfunctie", 50, "p2")):
            for pair in ([a, b], [b, a]):
                with self.subTest(pair=[p["properties"] for p in pair]), self.assertRaisesRegex(ValueError, "conflict"):
                    bag_use.pand_uses(self.PANDS, pair)

    def test_identical_repeats_count_once(self):
        import bag_use
        a = self.unit("woonfunctie,winkelfunctie")
        b = self.unit("winkelfunctie,woonfunctie")
        out, stats = bag_use.pand_uses(self.PANDS, [a, b])
        self.assertEqual(stats["unit_repeated"], 1)
        self.assertEqual(sum(out["0599100000000001"].values()), 50)

    def test_conflicting_pand_items_fail_closed(self):
        import bag_use
        other = {"id": "p1", "properties": {"identificatie": "0599100000000002"}}
        with self.assertRaisesRegex(ValueError, "conflict"):
            bag_use.pand_uses(self.PANDS + [other], [])


# ---- finding 7: the token file is a regular file, no symlink, checked on the open descriptor ------------------------
class TokenFile(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location("mapillary_fetch_rev4",
                                                      ROOT / "tools" / "acquire" / "mapillary_fetch.py")
        self.MF = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.MF)
        self.d = _tmp("rev4k_")
        self.addCleanup(shutil.rmtree, self.d, True)

    def refused(self, p):
        def hang(*a):
            raise AssertionError("read blocked")
        old = signal.signal(signal.SIGALRM, hang)
        signal.alarm(5)
        try:
            with self.assertRaises(SystemExit):
                self.MF.read_token(p)
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, old)

    def test_symlink_refused(self):
        real = self.d / "real"
        real.write_text("made-up-value")
        os.chmod(real, 0o600)
        (self.d / "link").symlink_to(real)
        self.refused(self.d / "link")
        (self.d / "dangling").symlink_to(self.d / "nothing")
        self.refused(self.d / "dangling")

    def test_fifo_and_directory_refused_without_blocking(self):
        os.mkfifo(self.d / "fifo", 0o600)
        self.refused(self.d / "fifo")
        (self.d / "dir").mkdir(mode=0o700)
        self.refused(self.d / "dir")

    def test_mode_is_taken_from_the_descriptor_that_is_read(self):
        p = self.d / "t"
        p.write_text("made-up-value")
        os.chmod(p, 0o600)
        with mock.patch.object(Path, "stat", side_effect=AssertionError("checked by name")), \
                mock.patch.object(Path, "read_text", side_effect=AssertionError("read by name")):
            self.assertEqual(self.MF.read_token(p), "made-up-value")


# ---- finding 8: a test of a missing grid runs when the grid is missing ----------------------------------------------
class MissingGridTestRuns(unittest.TestCase):
    def test_runs_without_the_grid(self):
        from compiler.real import geodesy as G
        d = _tmp("rev4g_")
        self.addCleanup(shutil.rmtree, d, True)
        real = G.grid_path
        with mock.patch.object(G, "grid_path", lambda name, root=None: d / name):
            spec = importlib.util.spec_from_file_location("place2_without_grid",
                                                          ROOT / "compiler" / "tests" / "test_place2.py")
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)                        # the skip decision is taken at import
        self.assertIs(G.grid_path, real)
        tests = []

        def walk(s):
            for t in s:
                walk(t) if isinstance(t, unittest.TestSuite) else tests.append(t)
        walk(unittest.defaultTestLoader.loadTestsFromModule(mod))
        t = [x for x in tests if x.id().endswith(".test_missing_grid_fails")]
        self.assertEqual(len(t), 1)
        res = unittest.TestResult()
        t[0].run(res)
        self.assertEqual((res.skipped, res.errors, res.failures), ([], [], []))


if __name__ == "__main__":
    unittest.main()
