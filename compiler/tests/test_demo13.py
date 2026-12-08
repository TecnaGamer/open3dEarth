"""DEMO-13 tests: street furniture, fences and painted crossings from OSM / BGT (compiler/adapters/beamng/DESIGN.md 16).
Synthetic fixtures only (the DEMO-2 street release, a fake Overpass file and fake BGT files); the georeference is
replaced by a fixed shift (the real one is furniture.georef, the release's own coordinate record).

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_demo13.py
"""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters")]

from beamng import build as B  # noqa: E402
from beamng import check as CK  # noqa: E402
from beamng import dae as D  # noqa: E402
from beamng import furniture as FU  # noqa: E402
from compiler.tests import test_demo2 as T2  # noqa: E402
from compiler.tests import test_demo7 as T7  # noqa: E402

RD0 = np.array([1000.0, 2000.0])
# synthetic street (test_demo2): road y -5..5 at z 1.0 (asphalt), footways 5..9 / -9..-5 at z 1.12, building
# x 10..30 y 12..30; the route lane runs at y = -1.6 towards +x.


def fake_georef(rel):
    region = lambda x, y: np.stack([np.asarray(x, float) - RD0[0], np.asarray(y, float) - RD0[1]], axis=1)
    wgs = lambda lon, lat: np.stack([np.asarray(lon, float), np.asarray(lat, float)], axis=1)
    return region, wgs, 28992, "test shift"


def _node(i, x, y, **tags):
    return {"type": "node", "id": i, "lon": x, "lat": y, "tags": tags}


def _way(i, pts, **tags):
    return {"type": "way", "id": i, "geometry": [{"lon": x, "lat": y} for x, y in pts], "tags": tags}


def _bgt(lid, geom, **props):
    p = {"lokaal_id": lid, "eind_registratie": None, "status": "bestaand"}
    p.update(props)
    return {"type": "Feature", "geometry": geom, "properties": p}


def _pt(x, y):
    return {"type": "Point", "coordinates": [RD0[0] + x, RD0[1] + y]}


def make_spec(d: Path, bad_sha=False, extra_osm=()):
    d.mkdir(parents=True, exist_ok=True)
    osm = {"elements": [
        _node(1, 20.0, -7.0, amenity="waste_basket"),                       # duplicate of the BGT bin -> dropped
        _node(2, 30.0, -3.0, barrier="bollard"),                            # 1.4 m from the lane -> not built
        _node(3, 40.0, 7.0, amenity="post_box", direction="180"),
        _node(4, 60.0, 0.0, highway="crossing", **{"crossing:markings": "zebra"}),
        _node(5, 20.0, 20.0, amenity="charging_station"),                   # inside the building block
        _node(6, 45.0, 7.0, amenity="bench"),                               # not in the table (release has benches)
        _node(7, 70.0, 7.5, amenity="bicycle_parking", bicycle_parking="wall_loops"),   # design not guessed
        _way(10, [(-150.0, 0.0), (0.0, 0.0), (60.0, 0.0), (150.0, 0.0)], highway="residential"),
        _way(11, [(-50.0, -8.0), (50.0, -8.0)], barrier="fence"),
        _way(12, [(100.0, -8.5), (100.0, -3.0)], barrier="wall", height="1.5"),     # ends 1.4 m from the lane
    ] + list(extra_osm)}
    bak = {"features": [_bgt("b1", _pt(20.0, -7.5), plus_type="afvalbak"),
                        _bgt("b-old", _pt(25.0, -7.5), plus_type="afvalbak", eind_registratie="2020-01-01")]}
    kast = {"features": [_bgt("k1", _pt(70.0, -7.0), type="niet-bgt"),
                         _bgt("k2", _pt(120.0, 3.5), type="niet-bgt")]}                # on the asphalt road
    put = {"features": [_bgt("p1", _pt(50.0, -1.6), plus_type="inspectie- / rioolput")]}  # in the lane: paint
    sm = {"features": [_bgt("s1", _pt(90.0, 7.5), plus_type="fietsenkluis"),
                       _bgt("s2", _pt(95.0, 7.5), plus_type="lichtpunt")]}               # not in the table
    sl = {"features": [_bgt("h1", {"type": "LineString", "coordinates": [list(RD0 + p) for p in
                                                                           ((-40.0, 8.5), (40.0, 8.5))]},
                            type="hek")]}
    files = {"osm": ("osm.json", osm, "osm-overpass-json", None), "bgt_bak": ("bak.json", bak, "bgt-geojson", "bak"),
             "bgt_kast": ("kast.json", kast, "bgt-geojson", "kast"), "bgt_put": ("put.json", put, "bgt-geojson", "put"),
             "bgt_sm": ("sm.json", sm, "bgt-geojson", "straatmeubilair"),
             "bgt_sl": ("sl.json", sl, "bgt-geojson", "scheiding_lijn")}
    src = {}
    for name, (fn, doc, fmt, coll) in files.items():
        (d / fn).write_text(json.dumps(doc))
        src[name] = {"path": fn, "format": fmt, "sha256": hashlib.sha256((d / fn).read_bytes()).hexdigest()}
        if coll:
            src[name]["collection"] = coll
    if bad_sha:
        src["bgt_put"]["sha256"] = "0" * 64
    (d / "furniture.json").write_text(json.dumps({"kind": FU.SPEC_KIND, "corridor_m": 60, "sources": src}))
    return d / "furniture.json"


def files(out):
    return {p.relative_to(out).as_posix(): p.read_bytes() for p in sorted(out.rglob("*")) if p.is_file()}


def mat_tris(out, prefix):
    return np.concatenate([nd["tris"] + pos for pos, nd in T7.nodes(out) if nd["name"].startswith(prefix)] or
                          [np.zeros((0, 3, 3))])


def col_tris(out):
    return np.concatenate([nd["tris"] + pos for pos, nd in T7.nodes(out) if nd["name"] == D.COLLISION_NODE])


class Demo13(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="demo13_", dir=base))
        (cls.tmp / "route.json").write_text(json.dumps(T2.ROUTE))
        cls.rel = T2.make_release(cls.tmp / "rel")
        cls.spec = make_spec(cls.tmp / "spec")
        q = lambda *a: None
        cls.off = B.build(cls.rel, cls.tmp / "off", cls.tmp / "route.json", None, log=q, write_zip=False)
        with mock.patch.object(FU, "georef", fake_georef):
            cls.on = B.build(cls.rel, cls.tmp / "on", cls.tmp / "route.json", None, log=q, write_zip=False,
                             furniture=cls.spec)
            cls.on2 = B.build(cls.rel, cls.tmp / "on2", cls.tmp / "route.json", None, log=q, write_zip=False,
                              furniture=cls.spec)
        cls.fu = cls.on["furniture"]

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_default_path_byte_identical_and_untouched(self):
        with mock.patch.object(FU, "Furniture", side_effect=AssertionError("called")), \
                mock.patch.object(CK, "route_obstruction", side_effect=AssertionError("called")):
            B.build(self.rel, self.tmp / "off2", self.tmp / "route.json", None, log=lambda *a: None, write_zip=False)
        self.assertEqual(files(self.tmp / "off"), files(self.tmp / "off2"))
        self.assertNotIn("furniture", self.off)

    def test_package_passes_with_clearance_check(self):
        ck = self.on["check"]
        self.assertEqual(ck["errors"], [])
        self.assertTrue(ck["route"]["pass"])
        self.assertTrue(ck["route"]["obstruction"]["pass"])
        self.assertTrue(self.fu["lane_clearance"]["pass"])
        self.assertGreater(self.fu["lane_clearance"]["candidates"], 0)    # the gate saw the near-lane wall piece

    def test_route_floor_unchanged_paint_cannot_bump(self):
        self.assertEqual(self.off["check"]["route"]["lines"], self.on["check"]["route"]["lines"])
        new = col_tris(self.tmp / "on")
        old = col_tris(self.tmp / "off")
        key = lambda A: {t.tobytes() for t in A.round(4)}
        self.assertTrue(key(old) <= key(new))                             # released collision kept as it was
        self.assertEqual(len(new) - len(old), self.fu["collision_tris"])
        c = new.mean(axis=1)
        zebra = (np.abs(c[:, 0] - 60) < 2) & (np.abs(c[:, 1]) < 5)
        manhole = np.linalg.norm(c[:, :2] - [50.0, -1.6], axis=1) < 0.5
        self.assertEqual(int(zebra.sum()), int(((np.abs(old.mean(axis=1)[:, 0] - 60) < 2) &
                                                (np.abs(old.mean(axis=1)[:, 1]) < 5)).sum()))
        self.assertEqual(int(manhole.sum()), int((np.linalg.norm(old.mean(axis=1)[:, :2] - [50.0, -1.6], axis=1)
                                                  < 0.5).sum()))

    def test_deterministic(self):
        self.assertEqual(files(self.tmp / "on"), files(self.tmp / "on2"))

    def test_table_counts_and_rungs(self):
        c = self.fu["counts"]
        self.assertEqual(c["bin"], {"built": 1, "duplicate_of_better_rung": 1})
        self.assertEqual([o["rung"] for o in self.fu["objects"] if o["kind"] == "bin"], ["bgt"])
        self.assertEqual(c["bollard"], {"lane_envelope": 1})
        self.assertEqual(c["post_box"], {"built": 1})
        self.assertEqual(c["cabinet"], {"built": 1, "on_asphalt_carriageway": 1})
        self.assertEqual(c["bike_locker"], {"built": 1})
        self.assertEqual(c["manhole"], {"built": 1})
        self.assertIn(c["ev_charger"], ({"no_floor": 1}, {"under_building": 1}))
        self.assertEqual(c["zebra"], {"built": 1})
        self.assertEqual(c["fence"]["built"], 2)
        self.assertEqual(c["wall"]["built"], 1)
        rh = self.fu["rules_hit"]
        self.assertNotIn("bench", json.dumps(rh))
        self.assertIn("osm:amenity=bicycle_parking,bicycle_parking=*->not drawn", rh)
        self.assertIn("bgt:straatmeubilair/lichtpunt->not in table", rh)
        self.assertNotIn("b-old", json.dumps(self.fu["objects"]))

    def test_zebra_spans_carriageway_flat_on_floor(self):
        P = mat_tris(self.tmp / "on", "o3e_v_furn_paint")
        self.assertEqual(len(P), self.fu["zebra_stripes"] * 2 * 6)       # 7 samples along 3 m -> 6 quads a stripe
        np.testing.assert_allclose(P[:, :, 2], 1.0 + FU.PAINT_LIFT_M, atol=1e-6)
        self.assertGreaterEqual(P[:, :, 1].min(), -5.0)
        self.assertLessEqual(P[:, :, 1].max(), 5.0)
        self.assertGreater(P[:, :, 1].max() - P[:, :, 1].min(), 8.4)    # across the whole 10 m road
        np.testing.assert_allclose([P[:, :, 0].min(), P[:, :, 0].max()], [58.5, 61.5], atol=1e-6)
        n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
        self.assertTrue((n[:, 2] > 0).all())
        self.assertIn(self.fu["zebra_stripes"], (9, 10))               # 9.5 m between insets, pitch 1 m

    def test_objects_stand_on_floor_and_face_rules(self):
        ob = {o["kind"]: o for o in self.fu["objects"]}
        self.assertAlmostEqual(ob["bin"]["z"], 1.12, places=3)
        self.assertAlmostEqual(ob["post_box"]["z"], 1.12, places=3)
        for o in self.fu["objects"]:
            self.assertGreaterEqual(o["lane_dist_m"], CK.CLEAR_HALF_W_M + FU.LANE_MARGIN_M)
        # manhole: visual disc at floor + COVER_LIFT under the lane, never collision
        M = mat_tris(self.tmp / "on", "o3e_v_furn_iron")
        np.testing.assert_allclose(M[:, :, 2], 1.0 + FU.COVER_LIFT_M, atol=1e-6)

    def test_readme_and_labels(self):
        txt = (self.tmp / "on" / "README.md").read_text()
        self.assertIn("DEMO-13", txt)
        self.assertIn("INVENTED", txt)
        self.assertIn("OpenStreetMap contributors", txt)
        self.assertIn("INVENTED", self.fu["labels"]["shapes"])


class Demo13Gate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="demo13g_", dir=base))
        (cls.tmp / "route.json").write_text(json.dumps(T2.ROUTE))
        cls.rel = T2.make_release(cls.tmp / "rel")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def _build(self, spec, name):
        with mock.patch.object(FU, "georef", fake_georef):
            return B.build(self.rel, self.tmp / name, self.tmp / "route.json", None, log=lambda *a: None,
                           write_zip=False, furniture=spec)

    def test_sha_mismatch_refused(self):
        with self.assertRaises(FU.FurnitureError):
            self._build(make_spec(self.tmp / "bad", bad_sha=True), "bad")

    def test_unknown_kind_or_format_refused(self):
        d = self.tmp / "fmt"
        s = make_spec(d)
        doc = json.loads(s.read_text())
        doc["sources"]["osm"]["format"] = "shapefile"
        s.write_text(json.dumps(doc))
        with self.assertRaises(FU.FurnitureError):
            self._build(s, "fmt")
        doc["sources"]["osm"]["format"] = "osm-overpass-json"
        doc["kind"] = "o3e-street-details@1"
        s.write_text(json.dumps(doc))
        with self.assertRaises(FU.FurnitureError):
            self._build(s, "fmt2")

    def test_gate_refuses_object_in_lane(self):        # fail-first: with the pre-filter disabled the gate must fire
        s = make_spec(self.tmp / "gate", extra_osm=[_way(99, [(35.0, -8.0), (35.0, 8.0)], barrier="fence")])
        with mock.patch.object(FU, "LANE_MARGIN_M", -5.0), self.assertRaises(FU.FurnitureError) as cm:
            self._build(s, "gate")
        self.assertIn("lane envelope", str(cm.exception))


class Units(unittest.TestCase):
    def test_osm_table(self):
        self.assertEqual(FU.osm_kind({"amenity": "bicycle_parking"})[0], "bike_stands")
        self.assertEqual(FU.osm_kind({"amenity": "bicycle_parking", "bicycle_parking": "stands"})[0], "bike_stands")
        self.assertIsNone(FU.osm_kind({"amenity": "bicycle_parking", "bicycle_parking": "wall_loops"})[0])
        self.assertEqual(FU.osm_kind({"emergency": "fire_hydrant", "fire_hydrant:type": "pillar"})[0], "hydrant")
        self.assertIsNone(FU.osm_kind({"emergency": "fire_hydrant", "fire_hydrant:type": "underground"})[0])
        self.assertIsNone(FU.osm_kind({"amenity": "bench"})[0])
        self.assertEqual(FU.osm_kind({"barrier": "fence"}, FU.OSM_LINE_RULES)[0], "fence")
        for kind in [k for _, k in FU.OSM_POINT_RULES + FU.OSM_LINE_RULES if k] + \
                list(FU.BGT_POINT_RULES.values()) + list(FU.BGT_LINE_RULES.values()):
            self.assertIn(kind, FU.KINDS)
            self.assertIn(FU.KINDS[kind]["mat"], FU.MATS)

    def test_proxies_closed_and_outward(self):
        u = np.array([0.6, 0.8])
        for kind, K in FU.KINDS.items():
            if K["shape"] in ("disc", "fence", "wall"):
                continue
            c = np.array([3.0, 4.0])
            vis, col = FU.point_object(kind, c, u, 1.0, {"count": 3})
            self.assertTrue(len(col) > 0 if K["collide"] else len(col) == 0, kind)
            n = np.cross(col[:, 1] - col[:, 0], col[:, 2] - col[:, 0])
            m = col.mean(axis=1)
            side = np.abs(n[:, 2]) < 1e-9
            self.assertTrue((n[~side, 2] > 0).all(), kind)              # tops face up, no bottoms
            if K["shape"] != "shelter":                                  # shelter = three panels, each its own box
                out = ((m[side, :2] - c) * n[side, :2]).sum(axis=1)
                self.assertTrue((out > 0).all(), kind)
            for m_, parts in vis.items():
                self.assertIn(m_, FU.MATS)
            self.assertGreaterEqual(col[:, :, 2].min(), 1.0 - 1e-9, kind)

    def test_box_and_cylinder_normals_match_winding(self):
        for P, T, N in (FU.box(np.array([0.0, 0.0]), np.array([1.0, 0.0]), np.array([0.0, 1.0]), 2, 1, 0, 1),
                        FU.cylinder(np.array([1.0, 1.0]), 0.5, 0, 2)):
            n = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
            self.assertTrue(((n * N[T[:, 0]]).sum(axis=1) > 0).all())


if __name__ == "__main__":
    unittest.main()
