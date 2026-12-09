"""FELLS-2 tests: ground, road and level look, place-independent (DESIGN_FELLS2.md). Synthetic fixtures only.

  * granite_curb on a road set whose repeat does not divide the kerb period (was a crash);
  * walk/cycle surfaces and unclassified ground drawn from release attributes and the country (frame datum or lane
    tables): US concrete sidewalk, brick or sett where tagged, red cycle asphalt only in NL, grass only where mapped;
  * a sett street is drawn once (material swap, no overlay copy); collision unchanged;
  * the midatlantic_rowhouse style never guesses balconies.

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_fells2.py
"""
import dataclasses
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters")]

from beamng import build as B  # noqa: E402
from beamng import dae as D  # noqa: E402
from beamng import facade as FA  # noqa: E402
from beamng import level as LV  # noqa: E402
from beamng import road as RL  # noqa: E402
from compiler import product_formats as pf  # noqa: E402
from compiler.coordinates import CRSRecord, frame_from_geodetic  # noqa: E402
from compiler.real import products_real  # noqa: E402
from compiler.tests import test_demo2 as T2  # noqa: E402

US_CRS = CRSRecord(crs_id="EPSG:6317", horizontal_datum="NAD83(2011)", realization="NAD83(2011)",
                   vertical_reference="NAD83(2011) ellipsoid (GRS80)", epoch="unspecified")
FRAME_US = dataclasses.replace(frame_from_geodetic(39.2825, -76.5935, -30.0), crs=US_CRS)
FRAME_X = frame_from_geodetic(39.2825, -76.5935, -30.0)            # WGS 84: no country from the datum

EXTRA_MATERIALS = [
    {"id": i, "pbr": {"base_color_factor_ppm": c + [1000000], "metallic_permille": 0, "roughness_permille": 900},
     "uv_tile_mm": 2000}
    for i, c in (("o3e.mat.asphalt_red", [340000, 60000, 45000]), ("o3e.mat.soil", [310000, 250000, 160000]),
                 ("o3e.mat.grass", [80000, 200000, 40000]), ("o3e.mat.concrete", [500000, 500000, 480000]))]
MAT_OF = {"asphalt": "o3e.mat.asphalt", "paved": "o3e.mat.paving_block", "pavement": "o3e.mat.paving_block",
          "bike_path": "o3e.mat.asphalt_red", "building": "o3e.mat.facade_generic", "ground": "o3e.mat.soil",
          "grass": "o3e.mat.grass", "centerline": "o3e.mat.road_marking", "bark": "o3e.mat.bark"}


def make_release(d: Path, frame, lane_country=None):
    """Generic-profile-like release (footways are class `road` with osm_highway): carriageway x -150..0 asphalt and
    0..150 sett; north footway (untagged); south: red cycleway x < 0 (untagged), brick footway x >= 0; unclassified
    ground strips y 8..10 / -10..-8 between the walks and two building rows; a mapped grass lot between the rows;
    open unclassified ground far from anything (y 70..130); OSM centrelines way/1#cl, way/2#cl."""
    d.mkdir(parents=True, exist_ok=True)

    def feat(fid, cls, P, T, attrs, key, material):
        return dict(T2._feature(fid, cls, np.zeros((0, 3)), T, attrs, [["org.osm.overpass", key]], material),
                    frame=frame.digest, positions_q=frame.local_to_ecef_q(P).reshape(-1, 3))
    feats = []
    for k, (x0, x1, s, h) in enumerate(((-150, 0, "asphalt", "residential"), (0, 150, "sett", "residential"))):
        P, T = T2._grid(x0, x1, -5, 5, 1.0)
        mat = "asphalt" if s == "asphalt" else "paved"
        feats.append(feat(f"f-road-{k}", "road", P, T, [["osm_highway", h], ["osm_surface", s]], f"way/{k + 1}", mat))
    walks = (("f-walk-n", -150, 150, 5, 8, [["osm_highway", "footway"]], "pavement"),
             ("f-walk-sw", -150, 0, -8, -5, [["osm_highway", "cycleway"]], "bike_path"),
             ("f-walk-se", 0, 150, -8, -5, [["osm_highway", "footway"], ["osm_surface", "bricks"]], "pavement"))
    for fid, x0, x1, y0, y1, attrs, mat in walks:
        P, T = T2._grid(x0, x1, y0, y1, 1.1)
        feats.append(feat(fid, "road", P, T, attrs, f"way/{fid}", mat))
    for k, (y0, y1) in enumerate(((8, 10), (-10, -8))):
        P, T = T2._grid(-150, 150, y0, y1, 1.1, step=1.0)
        feats.append(feat(f"f-gnd-{k}", "terrain", P, T, [["class_note", "DTM ground not owned"]], f"t/{k}",
                          "ground"))
    P, T = T2._grid(-150, 150, 70, 130, 1.1)
    feats.append(feat("f-gnd-open", "terrain", P, T, [], "t/open", "ground"))
    P, T = T2._grid(-10, 10, 10, 30, 1.1)
    feats.append(feat("f-grass", "terrain", P, T, [], "t/grass", "grass"))
    nb = 0
    for y0, y1 in ((10, 30), (-30, -10)):
        for x0 in range(-150, 150, 20):
            if x0 == -10 and y0 > 0:
                continue                                  # the grass lot
            PB, TB = T2._box(x0 + 0.5, x0 + 19.5, y0, y1, 1.1, 12.0)
            feats.append(feat(f"f-bld-{nb:02d}", "building", PB, TB, [], f"way/b{nb}", "building"))
            nb += 1
    for k, (x0, x1) in enumerate(((-150, -4.0), (4.0, 150))):
        PL = np.array([(x, 0.0, 1.0) for x in np.linspace(x0, x1, 7)])
        feats.append(feat(f"f-cl-{k}", "road_centerline", PL, np.zeros((0, 3), np.int64),
                          [["osm_highway", "residential"], ["part", 0]], f"way/{k + 1}#cl", "centerline"))
    feats.sort(key=lambda f: f["feature_id"])
    blobs = [pf.feature_record_bytes(f) for f in feats]
    (d / "features.arrow").write_bytes(pf.features_arrow(blobs, frame.to_record()))
    (d / "visual.glb").write_bytes(products_real.visual_glb(feats, frame))
    (d / "collision.o3col").write_bytes(products_real.collision_o3col(feats, frame))
    mat = {f["feature_id"]: MAT_OF[dict(f["attributes"])["material"]] for f in feats}
    (d / "materials.json").write_text(json.dumps({"assignments": [[f, m, "r", "DEDUCED"] for f, m in sorted(mat.items())],
                                                  "materials": T2.MATERIALS + EXTRA_MATERIALS}))
    (d / "instances.arrow").write_bytes(pf.instances_arrow([], frame.to_record(), []))
    PA, TA = T2._box(-1, 1, -0.2, 0.2, 0, 3)
    (d / "assets.glb").write_bytes(T2._glb([(T2.ASSET, [(PA, TA, 0)])], [{"name": "o3e.mat.bark"}]))
    if lane_country:
        (d / "markings.json").write_text(json.dumps({"frame": frame.digest, "frame_record": frame.to_record(),
                                                     "markings": [], "lane_tables": [{"country": lane_country}]}))
    return d


def make_textures(d: Path, asphalt_repeat_m):
    """The DEMO-2 fixture sets, with the asphalt repeat given (1.1 m: the granite kerb period 6.0 m is no multiple)."""
    T2.make_textures(d)
    man = json.loads((d / "manifest.json").read_text())
    man["materials"][0]["repeat_size_m"] = [asphalt_repeat_m, asphalt_repeat_m]
    (d / "manifest.json").write_text(json.dumps(man))
    return d


ROUTE = {"level_route_id": "fells2_test", "segments": ["way/1#cl", "way/2#cl"], "lane_offset_m": 1.5,
         "junction_gap_m": 10.0, "cameras": [0.02, 0.12, 0.22, 0.32, 0.42, 0.52, 0.62, 0.72, 0.82, 0.92]}


def _tris_by_material(out: Path) -> dict:
    """Visual triangles (ENU, from the package DAE tiles) per material."""
    lvl = next((out / "package" / "levels").iterdir())
    acc = defaultdict(list)
    for f in sorted((lvl / "art/o3e/tiles").glob("*.dae")):
        tx, ty = (int(v.replace("m", "-")) for v in f.stem.split("_")[1:3])
        off = np.array([tx * 128.0, ty * 128.0, 0.0])
        for nd in D.read_dae(f)["nodes"]:
            m = nd["material"] or ""
            if not m.startswith("o3e_col_") and len(nd["tris"]):
                acc[m].append(nd["tris"] + off)
    return {k: np.concatenate(v) for k, v in acc.items()}


def _at(tris, x0, x1, y0, y1):
    c = tris.mean(axis=1)
    return (c[:, 0] > x0) & (c[:, 0] < x1) & (c[:, 1] > y0) & (c[:, 1] < y1)


class Fells2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="fells2_", dir=base))
        (cls.tmp / "route.json").write_text(json.dumps(ROUTE))
        cls.tex = make_textures(cls.tmp / "tex", 1.1)
        q = lambda *a: None
        cls.us = make_release(cls.tmp / "rel_us", FRAME_US)
        cls.nl = make_release(cls.tmp / "rel_nl", FRAME_X, lane_country="NL")
        cls.none = make_release(cls.tmp / "rel_none", FRAME_X)
        kw = dict(log=q, write_zip=False, level="o3e_test_fells2")
        cls.rep = {}
        cls.errors = {}
        for name, rel, look in (("us", cls.us, "granite_curb"), ("us_off", cls.us, None), ("nl", cls.nl, "auto"),
                                ("none", cls.none, "auto")):
            try:
                cls.rep[name] = B.build(rel, cls.tmp / name, cls.tmp / "route.json", cls.tex, road_look=look, **kw)
            except Exception as e:                       # noqa: BLE001 - reported by the test that needs the build
                cls.errors[name] = repr(e)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def _built(self, name):
        if name in self.errors:
            self.fail(f"build {name} failed: {self.errors[name]}")
        return self.rep[name], _tris_by_material(self.tmp / name)

    # ---- (1) granite_curb ---------------------------------------------------------------------------------------
    def test_granite_curb_fits_a_gutter_period_that_does_not_divide_it(self):
        rep, mats = self._built("us")
        self.assertEqual(rep["road_look"]["style_name"], "granite_curb")
        scaled = rep["road_look"].get("gutter_grain_scaled", {})
        self.assertTrue(scaled, rep["road_look"])        # 6.0 m kerb over 1.1 m asphalt: 5 repeats, scaled
        for v in scaled.values():
            self.assertLessEqual(abs(v - 1.0), RL.GUTTER_STRETCH_MAX)
        self.assertTrue(rep["check"]["references_ok"], rep["check"].get("errors"))
        self.assertTrue(rep["check"]["route"]["obstruction"]["pass"])

    def test_gutter_period_far_from_a_fit_still_refuses(self):
        rl = RL.RoadLook.__new__(RL.RoadLook)
        rl.style_name, rl.style, rl.mats, rl.report = "granite_curb", RL.STYLES["granite_curb"], {}, {}
        rl.tex = {"asphalt": {"repeat_m": (4.0, 4.0), "files": {}}}
        with self.assertRaises(ValueError):              # 6.0 / 4.0: 2 repeats of 3.0 m = 25 % scale
            rl._edge_material("asphalt", 6.0)
        rl.tex = {"asphalt": {"repeat_m": (2.0, 2.0), "files": {}}}
        rl._edge_material("asphalt", 6.0)               # whole multiple: unchanged, nothing reported
        self.assertNotIn("gutter_grain_scaled", rl.report)

    # ---- (2) ground, walks, (3) red asphalt ----------------------------------------------------------------------
    def test_us_ground_and_walks_are_paved_by_tag_or_country(self):
        rep, mats = self._built("us")
        sidewalk, brick = mats.get("o3e_v_road_surface_sidewalk"), mats.get("o3e_v_road_surface_brick")
        self.assertIsNotNone(sidewalk, sorted(mats))
        self.assertIsNotNone(brick, sorted(mats))
        soil = mats.get(LV.visual_material_name("o3e.mat.soil"), np.zeros((0, 3, 3)))
        # untagged footway and the ground strip beside it: US concrete sidewalk; the brick walk and its strip: brick
        self.assertTrue(_at(sidewalk, -140, 140, 5.2, 9.8).sum() > 0)
        self.assertEqual(_at(brick, -150, 150, 5, 10).sum(), 0)
        self.assertTrue(_at(brick, 10, 140, -9.8, -5.2).sum() > 0)
        self.assertEqual(_at(sidewalk, 4, 150, -10, -5).sum(), 0)
        # no soil anywhere in the built-up strip; the open ground far from buildings and roads stays soil
        self.assertEqual(_at(soil, -150, 150, -10, 10).sum(), 0)
        self.assertGreater(_at(soil, -140, 140, 80, 120).sum(), 0)
        # grass only where mapped, and kept there
        grass = mats[LV.visual_material_name("o3e.mat.grass")]
        self.assertTrue(np.all(_at(grass, -10.01, 10.01, 9.99, 30.01)))
        # red cycle asphalt is not drawn outside NL
        self.assertNotIn(LV.visual_material_name("o3e.mat.asphalt_red"), mats)
        s = rep["road_look"]["surfaces"]
        self.assertEqual(s["country"], "US")
        labels = {(d["surface"], d["label"]) for d in s["decisions"]}
        self.assertIn(("brick", "OBSERVED surface tag"), labels)
        self.assertIn(("sidewalk", "INFERRED"), labels)
        self.assertIn(("sett", "OBSERVED surface tag"), labels)
        self.assertTrue(all(d["label"] == "INFERRED" for d in s["decisions"] if "ground" in d["rule"]))

    def test_nl_keeps_red_cycle_asphalt_and_unknown_country_keeps_everything(self):
        for name in ("nl", "none"):
            rep, mats = self._built(name)
            self.assertIn(LV.visual_material_name("o3e.mat.asphalt_red"), mats, name)
            self.assertIn(LV.visual_material_name("o3e.mat.soil"), mats, name)
            soil = mats[LV.visual_material_name("o3e.mat.soil")]
            self.assertGreater(_at(soil, -150, 150, 8, 10).sum(), 0, name)    # no country ground rule: as released
            self.assertFalse(any(k.startswith("o3e_v_road_surface_sidewalk") for k in mats), name)
            # the tagged surfaces (sett, brick) are observations and apply everywhere
            self.assertIn("o3e_v_road_surface_sett", mats, name)
            self.assertIn("o3e_v_road_surface_brick", mats, name)

    def test_decision_table(self):
        f = RL.feature_surface
        cyc = {"osm_highway": "cycleway"}
        self.assertIsNone(f("road", cyc, "o3e.mat.asphalt_red", "NL"))
        self.assertIsNone(f("road", cyc, "o3e.mat.asphalt_red", None))
        self.assertEqual(f("road", cyc, "o3e.mat.asphalt_red", "DE")[:3], ("palette", "o3e.mat.asphalt", "INFERRED"))
        self.assertEqual(f("road", cyc, "o3e.mat.asphalt_red", "US")[:3], ("look", "sidewalk", "INFERRED"))
        self.assertEqual(f("footway", {}, "o3e.mat.asphalt_red", "BE")[:2], ("palette", "o3e.mat.asphalt"))
        self.assertEqual(f("road", dict(cyc, osm_surface="paving_stones"), "o3e.mat.asphalt_red", "US")[:3],
                         ("palette", "o3e.mat.paving_block", "OBSERVED surface tag"))
        self.assertEqual(f("road", dict(cyc, osm_surface="wood"), "o3e.mat.asphalt_red", "US")[:2], ("look", "boards"))
        self.assertEqual(f("road", {"osm_highway": "footway", "osm_surface": "concrete"}, "o3e.mat.paving_block",
                           "DE")[:2], ("palette", "o3e.mat.concrete"))
        self.assertIsNone(f("road", {"osm_highway": "footway", "osm_surface": "paving_stones"},
                            "o3e.mat.paving_block", "US"))           # the released material already says this
        self.assertIsNone(f("road", {"osm_highway": "residential", "osm_surface": "concrete"}, "o3e.mat.concrete",
                            "US"))                                    # carriageways: as released unless sett/brick
        self.assertEqual(f("road", {"osm_highway": "residential", "osm_surface": "sett"}, "o3e.mat.paving_block",
                           None)[:2], ("look", "sett"))
        self.assertIsNone(f("terrain", {"osm_surface": "sett"}, "o3e.mat.soil", "US"))

    # ---- (5) drawn once; collision unchanged -------------------------------------------------------------------
    def test_surfaces_are_swapped_not_copied_and_collision_is_unchanged(self):
        on, m_on = self._built("us")
        off, m_off = self._built("us_off")
        added = ("o3e_v_road_edge_", "o3e_v_marking_")
        # every released triangle once, no overlay copies. FELLS-8 cuts ground triangles along the split line of a
        # mixed ground pocket, so the triangle COUNT may grow; the area may not (a copy would add area)
        def area(m):
            return sum(float(0.5 * np.linalg.norm(np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]), axis=1).sum())
                       for k, v in m.items() if not k.startswith(added))
        self.assertAlmostEqual(area(m_on), area(m_off), delta=1e-6 * area(m_off))
        n_on = sum(len(v) for k, v in m_on.items() if not k.startswith(added))
        n_off = sum(len(v) for k, v in m_off.items() if not k.startswith(added))
        self.assertGreaterEqual(n_on, n_off)
        self.assertEqual(on["tiles"]["collision_tris"], off["tiles"]["collision_tris"])
        for a, b in zip(off["check"]["route"]["lines"], on["check"]["route"]["lines"]):
            self.assertEqual(a, b)
        sett = m_on["o3e_v_road_surface_sett"]
        self.assertTrue(np.all(_at(sett, -0.01, 150.01, -5.01, 5.01)))
        self.assertNotIn(LV.visual_material_name("o3e.mat.paving_block"),
                         {k for k, v in m_on.items() if _at(v, 0, 150, -5, 5).any()})

    def test_textures_of_new_looks(self):
        tex = LV.TextureSets(self.tex)
        for name, maps in (("sw", RL.sidewalk_maps(tex, "o3e_v_road_surface_sidewalk")),
                           ("bd", RL.boards_maps("o3e_v_road_surface_boards"))):
            c = maps["baseColorMap"][0]
            self.assertEqual(c.shape[:2], (1024, 1024), name)
            self.assertEqual(maps["normalMap"][0].shape, c.shape, name)
            lum = c.astype(float).mean(axis=2)
            self.assertLess(np.percentile(lum, 0.3), 0.7 * np.median(lum), name)    # joints / gaps
        lvl = next((self.tmp / "us" / "package" / "levels").iterdir())
        mats = json.loads((lvl / "art/o3e/main.materials.json").read_text())
        for n in ("o3e_v_road_surface_sidewalk", "o3e_v_road_surface_brick", "o3e_v_road_surface_sett"):
            self.assertIn("baseColorMap", mats[n]["Stages"][0])
            self.assertNotIn("groundType", mats[n])

    def test_deterministic(self):
        rep, _ = self._built("us")
        out2 = self.tmp / "us2"
        B.build(self.us, out2, self.tmp / "route.json", self.tex, road_look="granite_curb", log=lambda *a: None,
                write_zip=False, level="o3e_test_fells2")
        a = {p.relative_to(self.tmp / "us").as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in sorted((self.tmp / "us" / "package").rglob("*")) if p.is_file()}
        b = {p.relative_to(out2).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in sorted((out2 / "package").rglob("*")) if p.is_file()}
        self.assertEqual(a, b)

    # ---- (4) balconies ------------------------------------------------------------------------------------------
    def test_midatlantic_style_never_guesses_balconies(self):
        class S:
            style = FA.STYLE_SETS["midatlantic_rowhouse"]
        for fam in FA.FAMILIES:
            F = FA.Facades._family(S, fam)
            self.assertEqual(F["balcony"], 0.0, fam)
            if fam != "masonry_old":                     # only the balcony share differs from the shared family
                self.assertEqual({k: v for k, v in F.items() if k != "balcony"},
                                 {k: v for k, v in FA.FAMILIES[fam].items() if k != "balcony"}, fam)
        S.style = FA.STYLE_SETS["temperate_brick"]       # other style sets: unchanged
        self.assertIs(FA.Facades._family(S, "modern"), FA.FAMILIES["modern"])


if __name__ == "__main__":
    unittest.main()
