"""FELLS-5 tests: waterfront and ground details from a data file (compiler/adapters/beamng/DESIGN_FELLS5.md).

Synthetic fixtures only (the FELLS-2 US release, a fake Overpass file); the georeference is replaced by the identity
(lon = x, lat = y; the real one is furniture.georef, the release's own coordinate record).
  * paving overrides go through road.RoadLook (one owner): a walk by OSM key, ground by polygon, labelled as the file
    says; released triangles are swapped, not copied; collision and the route floor are unchanged;
  * rails from OSM railway ways only where the released carriageway is, gauge from the tag (never guessed);
  * lamp posts, bollards (OSM bollard rows by spacing), benches get closed collision proxies; an object in the lane
    envelope is not built, and the gate refuses one that slips past the pre-filter (fail-first);
  * fail closed on the file; without the flag nothing runs (default path untouched);
  * coping along a bank wall top on the land side; the water look texture.

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_fells5.py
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
from beamng import furniture as FU  # noqa: E402
from beamng import waterfront as WF  # noqa: E402
from compiler.tests import test_fells2 as F2  # noqa: E402


def fake_georef(rel):
    region = lambda x, y: np.stack([np.asarray(x, float), np.asarray(y, float)], axis=1)
    return region, region, 6347, "test identity"


def _node(i, x, y, **tags):
    return {"type": "node", "id": i, "lon": x, "lat": y, "tags": tags}


def _way(i, pts, **tags):
    return {"type": "way", "id": i, "tags": tags, "geometry": [{"lon": x, "lat": y} for x, y in pts]}


def make_spec(d: Path, **over):
    osm = {"elements": [
        _node(1, 20.0, 6.5, highway="street_lamp"),
        _node(2, 20.0, -1.0, highway="street_lamp"),                    # in the lane envelope: not built
        _node(3, 40.0, 6.5, amenity="bench", backrest="yes"),
        _node(4, 200.0, 6.5, highway="street_lamp"),                    # outside the scope
        _way(10, [(60.03, 6.05), (70.03, 6.05)], barrier="bollard"),
        _way(11, [(-100.0, 0.5), (100.0, 0.5), (120.0, 20.0)], railway="disused", gauge="1435"),
        _way(12, [(-100.0, -3.0), (100.0, -3.0)], railway="abandoned"),  # no gauge: never guessed
    ]}
    d.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(osm).encode()
    (d / "osm.json").write_bytes(raw)
    spec = {"kind": WF.SPEC_KIND, "licence_class": "PRIVATE", "attribution": ["test credit"],
            "sources": {"osm": {"format": "osm-overpass-json", "path": "osm.json",
                                "sha256": hashlib.sha256(raw).hexdigest()}},
            "scope_lonlat": [[-150, -40], [150, -40], [150, 40], [-150, 40]],
            "surfaces": [{"osm": "way/f-walk-n", "look": "brick", "label": "OBSERVED test brick"},
                         {"polygon_lonlat": [[-20, 7.9], [20, 7.9], [20, 10.1], [-20, 10.1]], "look": "sett",
                          "label": "OBSERVED test sett; INFERRED extent"}],
            "rails": {"osm_rules": [{"railway": "disused"}, {"railway": "abandoned"}], "label": "PUBLISHED test"},
            "points": [{"osm_rule": {"highway": "street_lamp"}, "kind": "lantern_lamp", "label": "PUBLISHED test"},
                       {"osm_rule": {"amenity": "bench"}, "kind": "bench", "label": "PUBLISHED test"},
                       {"lonlat": [-40.0, 6.5], "kind": "lantern_lamp", "label": "INFERRED test photo"}],
            "lines": [{"osm_rule": {"barrier": "bollard"}, "kind": "bollard", "spacing_m": 2.0,
                       "label": "PUBLISHED test"}],
            "surface_colours": {"sett": {"lin_rgb": [0.20, 0.19, 0.18], "label": "LOCAL-MEASURED test"},
                                "kerb": {"lin_rgb": [0.25, 0.24, 0.22], "label": "LOCAL-MEASURED test"}},
            "coping": {"label": "OBSERVED test"}, "water": {"look": "harbour", "label": "INFERRED test"}}
    spec.update(over)
    p = d / "waterfront.json"
    p.write_text(json.dumps(spec))
    return p


class Fells5(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="fells5_", dir=base))
        (cls.tmp / "route.json").write_text(json.dumps(F2.ROUTE))
        cls.tex = F2.make_textures(cls.tmp / "tex", 2.0)
        cls.rel = F2.make_release(cls.tmp / "rel", F2.FRAME_US)
        cls.spec = make_spec(cls.tmp / "spec")
        cls.kw = dict(log=lambda *a: None, write_zip=False, level="o3e_test_fells5", road_look="granite_curb")
        cls.rep, cls.errors = {}, {}
        with mock.patch.object(FU, "georef", fake_georef):
            for name, wf in (("on", cls.spec), ("off", None)):
                try:
                    cls.rep[name] = B.build(cls.rel, cls.tmp / name, cls.tmp / "route.json", cls.tex, waterfront=wf,
                                            **cls.kw)
                except Exception as e:                   # noqa: BLE001 - reported by the test that needs it
                    cls.errors[name] = repr(e)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def _built(self, name):
        if name in self.errors:
            self.fail(f"build {name} failed: {self.errors[name]}")
        return self.rep[name], F2._tris_by_material(self.tmp / name)

    # ---- surfaces ---------------------------------------------------------------------------------------------------
    def test_paving_overrides_through_road_look(self):
        rep, mats = self._built("on")
        off, m_off = self._built("off")
        brick, sett = mats["o3e_v_road_surface_brick"], mats["o3e_v_road_surface_sett"]
        self.assertTrue(F2._at(brick, -140, 140, 5.2, 7.8).sum() > 0)          # the untagged north walk: brick
        self.assertEqual(F2._at(mats["o3e_v_road_surface_sidewalk"], -140, 140, 5.2, 7.8).sum(), 0)
        self.assertTrue(F2._at(sett, -19, 19, 8.1, 9.9).sum() > 0)             # the ground polygon: sett
        self.assertEqual(F2._at(sett, 30, 140, 8.1, 9.9).sum(), 0)             # outside it: the old rules
        labels = {(d["surface"], d["label"]) for d in rep["road_look"]["surfaces"]["decisions"]}
        self.assertIn(("brick", "OBSERVED test brick"), labels)
        self.assertIn(("sett", "OBSERVED test sett; INFERRED extent"), labels)
        # swapped, not copied: the released visual surface (without option-added materials) keeps its area. FELLS-7
        # cuts the triangles a ground polygon's outline crosses, so the triangle COUNT may grow; area and plan
        # footprint may not (a copy would add area)
        added = ("o3e_v_road_edge_", "o3e_v_road_kerb_step_", "o3e_v_marking_", "o3e_v_wf_", "o3e_v_furn_")

        def area(m):
            return sum(float(0.5 * np.linalg.norm(np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]), axis=1).sum())
                       for k, v in m.items() if not k.startswith(added))
        self.assertAlmostEqual(area(mats), area(m_off), delta=1e-6 * area(m_off))
        n_on = sum(len(v) for k, v in mats.items() if not k.startswith(added))
        n_off = sum(len(v) for k, v in m_off.items() if not k.startswith(added))
        self.assertGreaterEqual(n_on, n_off)
        for a, b in zip(off["check"]["route"]["lines"], rep["check"]["route"]["lines"]):
            self.assertEqual(a, b)                                            # route floor unchanged

    def test_surfaces_need_road_look_and_walk_keys(self):
        with mock.patch.object(FU, "georef", fake_georef):
            with self.assertRaises(ValueError):
                B.build(self.rel, self.tmp / "nolook", self.tmp / "route.json", self.tex, waterfront=self.spec,
                        **dict(self.kw, road_look=None))
            bad = make_spec(self.tmp / "spec_car", surfaces=[{"osm": "way/1", "look": "brick", "label": "OBSERVED x"}])
            with self.assertRaises(WF.WaterfrontError):                         # a carriageway is not a walk
                B.build(self.rel, self.tmp / "car", self.tmp / "route.json", self.tex, waterfront=bad, **self.kw)

    # ---- rails ------------------------------------------------------------------------------------------------------
    def test_rails_only_on_the_carriageway_and_gauge_from_the_tag(self):
        rep, mats = self._built("on")
        r = rep["waterfront"]["rails"]
        self.assertEqual(r["no_gauge"], 1)
        self.assertGreater(r["rail_m"], 190.0)
        self.assertGreater(r["samples_off_carriageway"], 0)                  # the piece leaving the street
        rail = mats["o3e_v_wf_rail"]
        self.assertTrue(np.all(np.abs(rail[:, :, 1]) <= 5.0 + 1e-6))
        ys = rail[F2._at(rail, -90, 90, -5, 5)][:, :, 1]
        want = np.array([0.5 + s * a for s in (1, -1) for a in (0.7175, 0.7775)])   # gauge/2, + head width
        self.assertTrue(np.all(np.abs(ys.ravel()[:, None] - want[None, :]).min(axis=1) < 2e-3))
        self.assertLess(float(np.ptp(rail[:, :, 2])), 0.05)                  # flush on the flat carriageway

    # ---- objects -----------------------------------------------------------------------------------------------------
    def test_objects_collision_and_lane_gate(self):
        rep, mats = self._built("on")
        off, _ = self._built("off")
        c = rep["waterfront"]["counts"]
        self.assertEqual(c["points:lantern_lamp"], {"built": 2, "lane_envelope": 1})   # node 4 is outside the scope
        self.assertEqual(c["points:bench"], {"built": 1})
        self.assertEqual(c["lines:bollard"], {"built": 6})                   # 10 m at 2 m spacing
        self.assertGreater(rep["waterfront"]["collision_tris"], 0)
        self.assertEqual(rep["tiles"]["collision_tris"] - off["tiles"]["collision_tris"],
                         rep["waterfront"]["collision_tris"])
        self.assertTrue(rep["waterfront"]["lane_clearance"]["pass"])
        self.assertTrue(rep["check"]["route"]["obstruction"]["pass"])
        labels = {o["label"] for o in rep["waterfront"]["objects"]}
        self.assertIn("INFERRED test photo", labels)
        iron = mats["o3e_v_wf_iron"]
        self.assertTrue(F2._at(iron, 19, 21, 6, 7).any() and not F2._at(iron, 19, 21, -2, 0).any())

    def test_gate_refuses_an_object_past_the_prefilter(self):        # fail-first: the gate itself must fire
        with mock.patch.object(FU, "georef", fake_georef), \
                mock.patch.dict(WF.KINDS["lantern_lamp"], {"r": -100.0}):
            with self.assertRaises(WF.WaterfrontError):
                B.build(self.rel, self.tmp / "gate", self.tmp / "route.json", self.tex, waterfront=self.spec,
                        **self.kw)

    def test_default_path_untouched(self):
        with mock.patch.object(WF, "Waterfront", side_effect=AssertionError("constructed")):
            B.build(self.rel, self.tmp / "off2", self.tmp / "route.json", self.tex, **self.kw)
        a = {p.relative_to(self.tmp / "off").as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in sorted((self.tmp / "off" / "package").rglob("*")) if p.is_file()}
        b = {p.relative_to(self.tmp / "off2").as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in sorted((self.tmp / "off2" / "package").rglob("*")) if p.is_file()}
        self.assertEqual(a, b)

    def test_deterministic(self):
        self._built("on")
        with mock.patch.object(FU, "georef", fake_georef):
            B.build(self.rel, self.tmp / "on2", self.tmp / "route.json", self.tex, waterfront=self.spec, **self.kw)
        h = lambda d: {p.relative_to(d).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                       for p in sorted((d / "package").rglob("*")) if p.is_file()}
        self.assertEqual(h(self.tmp / "on"), h(self.tmp / "on2"))

    # ---- fail closed ------------------------------------------------------------------------------------------------
    def test_spec_fails_closed(self):
        d = self.tmp / "bad"
        cases = {"kind": dict(kind="x"), "licence": dict(licence_class="maybe"),
                 "label": dict(points=[{"lonlat": [0, 6], "kind": "lantern_lamp"}]),
                 "kind_item": dict(points=[{"lonlat": [0, 6], "kind": "statue", "label": "OBSERVED"}]),
                 "look": dict(surfaces=[{"osm": "way/1", "look": "marble", "label": "OBSERVED"}]),
                 "poly": dict(surfaces=[{"polygon_lonlat": [[0, 0], [1, 1]], "look": "brick", "label": "OBSERVED"}]),
                 "water": dict(water={"look": "lake", "label": "OBSERVED"}),
                 "colour_range": dict(surface_colours={"sett": {"lin_rgb": [1.5, 0.2, 0.2], "label": "LOCAL-MEASURED"}}),
                 "colour_look": dict(surface_colours={"boards": {"lin_rgb": [0.2, 0.2, 0.2], "label": "LOCAL-MEASURED"}})}
        for name, over in cases.items():
            with self.assertRaises(ValueError, msg=name):
                WF.load_spec(make_spec(d / name, **over))
        p = make_spec(d / "sha")
        doc = json.loads(p.read_text())
        doc["sources"]["osm"]["sha256"] = "0" * 64
        p.write_text(json.dumps(doc))
        with self.assertRaises(WF.WaterfrontError):
            WF.load_spec(p)

    # ---- measured colours, variation, relief -------------------------------------------------------------------------
    def test_measured_colours_drive_the_textures(self):
        from PIL import Image
        from beamng import road as RL
        rep, mats = self._built("on")
        off, _ = self._built("off")
        lvl = next((self.tmp / "on" / "package" / "levels").iterdir())
        mj = json.loads((lvl / "art/o3e/main.materials.json").read_text())
        img = lambda n, f: np.asarray(Image.open(self.tmp / "on" / "package" / mj[n]["Stages"][0][f].lstrip("/")),
                                      np.float64) / 255.0
        c = RL._lin(img("o3e_v_road_surface_sett", "baseColorMap")).reshape(-1, 3).mean(axis=0)
        self.assertTrue(np.allclose(c, [0.20, 0.19, 0.18], atol=0.01), c)        # mean = the measured albedo
        self.assertEqual(img("o3e_v_road_surface_sett", "baseColorMap").shape[:2], (2048, 2048))
        # relief: a real share of the surface is tilted in the normal map, not only the joints
        n = img("o3e_v_road_surface_sett", "normalMap") * 2 - 1
        tilt = np.degrees(np.arccos(np.clip(n[..., 2] / np.linalg.norm(n, axis=2), -1, 1)))
        self.assertGreater(float((tilt > 5).mean()), 0.5)
        # variation: large-scale patches (block means over 1/8 of the tile differ) and no flat single tone
        lum = img("o3e_v_road_surface_sett", "baseColorMap").mean(axis=2)
        blocks = lum.reshape(8, 256, 8, 256).mean(axis=(1, 3))
        self.assertGreater(float(blocks.std()), 0.005)
        self.assertEqual(rep["road_look"]["textures"]["o3e_v_road_surface_sett"]["px"], [2048, 2048])
        # the kerb atlas takes the measured kerb colour (rows of the kerb band, v 0 .. 0.25)
        edge = [k for k in mj if k.startswith("o3e_v_road_edge_")][0]
        e = RL._lin(img(edge, "baseColorMap"))
        kb = e[-e.shape[0] // 4:].reshape(-1, 3).mean(axis=0)                  # image rows are flipped (v up)
        self.assertGreater(kb[0] / kb[2], 1.02)                                 # warm granite as measured
        self.assertEqual(off["road_look"].get("textures", {}).get("o3e_v_road_surface_sett", {}).get("px"),
                         [1024, 1024])                                          # without the file: as before

    def test_ground_declared_as_the_carriageway_surface_gets_no_kerb(self):    # the s 435 patch (FELLS-5)
        from beamng import road as RL

        def grid(x0, x1, y0, y1, z):
            xs, ys = np.arange(x0, x1, 1.0), np.arange(y0, y1, 1.0)
            out = []
            for x in xs:
                for y in ys:
                    a, b, c, d = [x, y, z], [x + 1, y, z], [x + 1, y + 1, z], [x, y + 1, z]
                    out += [[a, b, c], [a, c, d]]
            return np.array(out, float)
        car, oth = grid(0, 10, 0, 5, 0.0), grid(0, 10, 5, 8, 0.0)

        def classify(overrides):
            rl = RL.RoadLook.__new__(RL.RoadLook)
            rl.overrides, rl.report = overrides, {}
            rl.car, rl.car_set = car, np.array(["sett"] * len(car), dtype=object)
            rl.g_car, rl.g_oth = CK.Ground(car), CK.Ground(oth)
            rl.other_lab = np.array(["terrain|o3e.mat.soil"] * len(oth), dtype=object)
            rl.other_fid = np.array(["t"] * len(oth), dtype=object)
            rl._classify()
            mids = (rl.edges["P0"] + rl.edges["P1"]) / 2
            return mids[np.abs(mids[:, 1] - 5.0) < 1e-6][:, 0]
        self.assertEqual(len(classify(None)), 10)                          # soil beside the setts: a kerb
        sett_ground = ("look", "sett", "OBSERVED t", "r")
        brick_ground = ("look", "brick", "OBSERVED t", "r")
        poly = np.array([[-1, 4.9], [5, 4.9], [5, 9], [-1, 9]], float)
        kept = classify({"features": {}, "ground": [(poly, sett_ground)], "colours": {}})
        self.assertTrue(np.all(kept > 5.0) and len(kept) == 5, kept)       # no kerb where the ground is setts too
        self.assertEqual(len(classify({"features": {}, "ground": [(poly, brick_ground)], "colours": {}})), 10)

    def test_asphalt_set_tint(self):
        from PIL import Image
        from beamng import road as RL
        d = self.tmp / "tint"
        (d / "levels/x/t").mkdir(parents=True, exist_ok=True)
        rng = np.random.default_rng(1)
        Image.fromarray((rng.uniform(0.5, 0.8, (64, 64, 3)) * 255).astype(np.uint8), "RGB").save(d / "levels/x/t/a.png")
        wf = WF.Waterfront.__new__(WF.Waterfront)
        wf.spec, wf.report = {"surface_colours": {"asphalt": {"lin_rgb": [0.12, 0.13, 0.135]}}}, {}
        wf.tint_set("asphalt", {"baseColorMap": "/levels/x/t/a.png"}, d)
        m = RL._lin(np.asarray(Image.open(d / "levels/x/t/a.png"), float) / 255).reshape(-1, 3).mean(axis=0)
        self.assertTrue(np.allclose(m, [0.12, 0.13, 0.135], atol=0.006), m)
        before = (d / "levels/x/t/a.png").read_bytes()
        wf.tint_set("concrete", {"baseColorMap": "/levels/x/t/a.png"}, d)        # no measured colour: untouched
        self.assertEqual(before, (d / "levels/x/t/a.png").read_bytes())

    # ---- coping, water ----------------------------------------------------------------------------------------------
    def test_coping_on_the_land_side_of_a_bank_wall(self):
        wf = WF.Waterfront.__new__(WF.Waterfront)
        wf.scope, wf.spec, wf.report = None, {"coping": {"label": "OBSERVED t"}}, {}
        # wall along x = 0..10 at y = 0, from z 0 (water) to z 1 (ground); water y < 0, land y > 0
        B3 = np.array([[[0, 0, 0], [10, 0, 0], [10, 0, 1]], [[0, 0, 0], [10, 0, 1], [0, 0, 1]]], float)
        water = CK.Ground(np.array([[[-5, -10, 0], [15, -10, 0], [15, -0.01, 0]], [[-5, -10, 0], [15, -0.01, 0],
                                                                                [-5, -0.01, 0]]], float))
        land = CK.Ground(np.array([[[-5, 0, 1], [15, 0, 1], [15, 10, 1]], [[-5, 0, 1], [15, 10, 1], [-5, 10, 1]]],
                                  float))
        vis = {}
        wf._coping(B3, water, land, vis)
        self.assertEqual(wf.report["coping"]["segments"], 1)
        P = np.concatenate([p[0] for p in vis["o3e_v_wf_coping"]])
        self.assertGreaterEqual(P[:, 1].min(), -WF.COPING["out_m"] - 1e-9)    # nothing out over the water but the lip
        self.assertAlmostEqual(P[:, 1].max(), WF.COPING["width_m"])
        self.assertAlmostEqual(P[:, 2].max(), 1.0 + WF.COPING["lift_m"])
        self.assertAlmostEqual(P[:, 2].min(), 1.0 - WF.COPING["face_m"])

    def test_water_look(self):
        m = WF.water_maps(WF.WATER_MAT)
        self.assertEqual(m["normalMap"][0].shape[:2], m["baseColorMap"][0].shape[:2])
        self.assertLess(float(m["roughnessMap"][0].mean()) / 255.0, 0.2)
        rgb = m["baseColorMap"][0].reshape(-1, 3).mean(axis=0)
        self.assertLess(rgb[2], rgb[1] + 10)                               # not the saturated blue of before


if __name__ == "__main__":
    unittest.main()
