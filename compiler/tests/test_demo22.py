"""DEMO-22 tests: the opt-in daylight look of the BeamNG adapter (compiler/adapters/beamng/DESIGN.md 18).
Synthetic fixtures only (the DEMO-2 street release and texture set); the real package is built by run.py --daylight.

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_demo22.py
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters")]

from beamng import build as B  # noqa: E402
from beamng import check as CK  # noqa: E402
from beamng import level as LV  # noqa: E402
from beamng import look as LK  # noqa: E402
from compiler.tests import test_demo2 as T2  # noqa: E402

# the default Sky group exactly as every build before DEMO-22 wrote it (byte identity without the flag)
DEFAULT_SKY = (
    '{"name":"theLevelInfo","class":"LevelInfo","persistentId":"%s","__parent":"Sky","canvasClearColor":"black",'
    '"fogDensity":0.0002,"fogAtmosphereHeight":300,"gravity":-9.81,"visibleDistance":3000,'
    '"globalEnviromentMap":"BNG_Sky_02_cubemap"}\n'
    '{"name":"sunsky","class":"ScatterSky","persistentId":"%s","__parent":"Sky","position":[0,0,50],'
    '"skyBrightness":40,"sunScale":[1,0.95,0.88,1]}\n'
    '{"name":"tod","class":"TimeOfDay","persistentId":"%s","__parent":"Sky","position":[0,0,50],"axisTilt":10,'
    '"play":false,"startTime":0.1,"time":0.1}\n') % (LV.pid("LevelInfo"), LV.pid("ScatterSky"), LV.pid("TimeOfDay"))


def _sky(out):
    lvl = next((out / "package" / "levels").iterdir())
    return lvl, (lvl / "main/MissionGroup/Sky/items.level.json").read_text()


class Demo22(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="demo22_", dir=base))
        (cls.tmp / "route.json").write_text(json.dumps(T2.ROUTE))
        cls.tex = T2.make_textures(cls.tmp / "tex")
        cls.rel = T2.make_release(cls.tmp / "rel")
        q = lambda *a: None
        cls.off = B.build(cls.rel, cls.tmp / "off", cls.tmp / "route.json", cls.tex, log=q, write_zip=False)
        cls.on = B.build(cls.rel, cls.tmp / "on", cls.tmp / "route.json", cls.tex, log=q, write_zip=False,
                         daylight=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # ---- without the flag ----------------------------------------------------------------------------------------
    def test_default_sky_unchanged(self):
        _, text = _sky(self.tmp / "off")
        self.assertEqual(text, DEFAULT_SKY)
        self.assertNotIn("daylight", self.off)
        self.assertEqual(self.off["materials"]["o3e_v_asphalt"]["repeat_m"], [2.0, 2.0])

    def test_scene_tree_none_is_default(self):
        a = LV.scene_tree("x", [], {"name": "s", "position": [0, 0, 0], "rotationMatrix": [1, 0, 0, 0, 1, 0, 0, 0, 1]},
                          [])
        self.assertEqual(a["main/MissionGroup/Sky/items.level.json"], DEFAULT_SKY)

    # ---- with the flag -------------------------------------------------------------------------------------------
    def test_package_passes(self):
        ck = self.on["check"]
        self.assertEqual(ck["errors"], [])
        self.assertTrue(ck["route"]["pass"])
        self.assertIn("## Daylight look (DEMO-22", (self.tmp / "on" / "README.md").read_text())

    def test_sky_objects(self):
        _, text = _sky(self.tmp / "on")
        objs = {o["class"]: o for o in map(json.loads, text.splitlines())}
        self.assertEqual(set(objs), {"LevelInfo", "ScatterSky", "TimeOfDay"})
        for c, n in (("LevelInfo", "LevelInfo"), ("ScatterSky", "ScatterSky"), ("TimeOfDay", "TimeOfDay")):
            self.assertEqual(objs[c]["persistentId"], LV.pid(n))           # same objects, new fields
        tod = objs["TimeOfDay"]
        self.assertEqual(tod["time"], 0.125)
        self.assertEqual(tod["startTime"], tod["time"])
        self.assertIs(tod["play"], False)
        lat, lon = LK.place(B.Release(self.rel))
        self.assertEqual((tod["latitude"], tod["longitude"]), (lat, lon))
        self.assertAlmostEqual(tod["utcOffset"], lon / 15.0, places=3)
        self.assertEqual(objs["ScatterSky"]["nightColor"], [0, 0, 0, 1])
        self.assertGreater(objs["LevelInfo"]["fogDensity"], 0.0002)
        self.assertEqual(self.on["daylight"]["place"]["latitude"], lat)

    def test_sky_declares_its_own_afternoon_sun(self):
        # DEMO-24: in game the TimeOfDay did not move the sun (it stayed at the ScatterSky defaults 35 / 0), so the
        # ScatterSky itself must carry the sun's position
        _, text = _sky(self.tmp / "on")
        objs = {o["class"]: o for o in map(json.loads, text.splitlines())}
        sky, tod = objs["ScatterSky"], objs["TimeOfDay"]
        self.assertIn("elevation", sky)
        self.assertIn("azimuth", sky)
        self.assertTrue(30.0 <= sky["elevation"] <= 60.0, sky["elevation"])
        self.assertTrue(200.0 <= sky["azimuth"] <= 290.0, sky["azimuth"])        # afternoon: south-west to west
        el, az = LK.solar_position(*LK.SKY_DATE, LK.SOLAR_HOUR - tod["longitude"] / 15.0, tod["latitude"],
                                   tod["longitude"])
        self.assertEqual((sky["elevation"], sky["azimuth"]), (el, az))          # same instant as the TimeOfDay
        self.assertEqual(self.on["daylight"]["sun"], {"elevation_deg": el, "azimuth_deg": az})
        readme = (self.tmp / "on" / "README.md").read_text()
        self.assertEqual((sky["atmoMieScattering"], sky["atmoMieExtinction"]),
                         ([0.079992] * 3, [0.1776] * 3))                      # vec3 fields (demo32: scalars gave 0)
        for s in (f"`elevation` = {el}", f"`azimuth` = {az}", "atmoMieScattering"):
            self.assertIn(s, readme)

    def test_sun_models_agree_on_daylight(self):
        # the chosen time gives a ~45 deg sun under all three candidate engine models at the demo place (Rotterdam)
        sm = LK.sun_models(51.9081, 4.4833)
        for k in ("celestial_noon0", "torque_simplified_noon0", "torque_azimuth_override"):
            self.assertTrue(38.0 <= sm[k]["elevation_deg"] <= 50.0, (k, sm[k]))
        self.assertLess(sm["if_midnight0_instead"]["elevation_deg"], 0.0)      # the documented risk (DESIGN 18)
        el, az = LK.solar_position(2026, 6, 21, 12.0 - 4.4833 / 15.0, 51.9081, 4.4833)
        self.assertAlmostEqual(el, 90 - 51.9081 + 23.44, delta=1.0)           # solar noon at the solstice
        self.assertAlmostEqual(az, 180.0, delta=3.0)

    def test_ground_material_matte_and_macro(self):
        from PIL import Image
        lvl, _ = _sky(self.tmp / "on")
        mats = json.loads((lvl / "art/o3e/main.materials.json").read_text())
        st = mats["o3e_v_asphalt"]["Stages"][0]
        self.assertEqual(st["roughnessFactor"], 1.0)
        for f in ("baseColorMap", "normalMap", "roughnessMap", "ambientOcclusionMap"):
            self.assertIn(f, st)
        r = np.asarray(Image.open(lvl / st["roughnessMap"].split(f"{lvl.name}/", 1)[1]), np.float64) / 255
        self.assertAlmostEqual(r.mean(), LK.GROUND["asphalt"][0], delta=0.02)
        self.assertGreaterEqual(r.min(), LK.ROUGH_MIN - 1 / 255)
        c = Image.open(lvl / st["baseColorMap"].split(f"{lvl.name}/", 1)[1])
        self.assertEqual(c.size, (LK.COLOUR_PX, LK.COLOUR_PX))
        self.assertEqual(self.on["materials"]["o3e_v_asphalt"]["repeat_m"], [8.0, 8.0])     # UVs follow
        info = self.on["daylight"]["ground_sets"]["asphalt"]
        self.assertEqual(info["ao"], "procedural cavity from colour")
        # sets outside GROUND are untouched: the failing facade_window set stays a flat colour as before
        self.assertEqual(self.on["materials"].get("o3e_v_facade_generic_wall", {}).get("texture_set"),
                         self.off["materials"].get("o3e_v_facade_generic_wall", {}).get("texture_set"))

    def test_macro_field_seamless_and_deterministic(self):
        f = LK.macro_field(256, "asphalt")
        self.assertTrue(np.array_equal(f, LK.macro_field(256, "asphalt")))
        self.assertFalse(np.array_equal(f, LK.macro_field(256, "grass")))
        step_in = np.abs(np.diff(f, axis=1)).max()
        self.assertLessEqual(np.abs(f[:, 0] - f[:, -1]).max(), step_in * 1.01)    # wraps like an inner step
        self.assertLessEqual(np.abs(f[0, :] - f[-1, :]).max(), np.abs(np.diff(f, axis=0)).max() * 1.01)
        self.assertAlmostEqual(float(np.abs(f).max()), 1.0, places=6)

    def test_check_detects_missing_generated_map(self):
        # validation must see a broken daylight package: drop the generated AO map
        work = self.tmp / "broken"
        shutil.copytree(self.tmp / "on" / "package", work)
        lvl = next((work / "levels").iterdir())
        ao = next(lvl.rglob("asphalt_ao.data.png"))
        ao.unlink()
        rep = CK.check_package(work, None, load_collision=False)
        self.assertFalse(rep["references_ok"])
        self.assertTrue(any("ambientOcclusionMap" in e for e in rep["errors"]), rep["errors"])

    def test_deterministic(self):
        q = lambda *a: None
        B.build(self.rel, self.tmp / "on2", self.tmp / "route.json", self.tex, log=q, write_zip=False, daylight=True)
        a = sorted(p.relative_to(self.tmp / "on") for p in (self.tmp / "on").rglob("*") if p.is_file())
        b = sorted(p.relative_to(self.tmp / "on2") for p in (self.tmp / "on2").rglob("*") if p.is_file())
        self.assertEqual(a, b)
        for p in a:
            self.assertEqual((self.tmp / "on" / p).read_bytes(), (self.tmp / "on2" / p).read_bytes(), str(p))


if __name__ == "__main__":
    unittest.main()
