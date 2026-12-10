"""PAV-1 tests: pavilion class (opt-in `--pavilion-order`) and plaza paving evidence (opt-in `--plaza-paving`)
(compiler/adapters/beamng/DESIGN_PAV1.md). Synthetic fixtures only (boxes, a generated point cloud, a fake Overpass
file; the georeference of the paving tests is the identity as in test_fells5).
  * producer: a hip/pyramid lidar roof is found with its pitch, eave, cupola and registration offset; flat roofs,
    roofs off the ground, tall eaves and non-candidates are refused;
  * builder: the class rule (residential tags excluded), every element present (4 roof planes, cupola on the ridge,
    brackets, transom band, base, plinth, trim colours), collision unchanged, obstruction pass, other buildings'
    facade layouts and roof elements unchanged, deterministic, stale files and bad facts refused;
  * paving: OBSERVED facts (way, area with its member walks), OBSERVED area tags and INFERRED tag learning, labelled;
    existing decisions never replaced; without the flags nothing runs.

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_pav1.py
"""
import hashlib
import json
import math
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
from beamng import furniture as FU  # noqa: E402
from beamng import lidar_shapes as LS  # noqa: E402
from beamng import matlib as ML  # noqa: E402
from beamng import pavilion as PV  # noqa: E402
from beamng import paving as PA  # noqa: E402
from beamng import roof_elements as RE  # noqa: E402
from beamng.release import Release  # noqa: E402
from compiler import product_formats as pf  # noqa: E402
from compiler.real import products_real  # noqa: E402
from compiler.tests import test_demo2 as T2  # noqa: E402
from compiler.tests import test_demo10 as T10  # noqa: E402
from compiler.tests import test_fells2 as F2  # noqa: E402
from compiler.tests import test_fells5 as F5  # noqa: E402

Z0 = T10.Z0
PITCH = 26.0                                  # degrees
EAVE = 4.2                                    # eave above Z0
BUILDINGS = {     # fid: (box x0, x1, y0, y1, height above Z0), attributes, osm key
    "f-kiosk": ((30, 38, 28, 36, 5.3), [["osm_building", "kiosk"]], "way/9001"),
    "f-house": ((0, 8, 28, 36, 5.3), [["osm_building", "house"]], "way/9002"),
    "f-row-a": ((10, 16, 12, 24, 10.0), [["construction_year", 1890]], "way/9003"),
    "f-row-b": ((16, 22, 12, 24, 10.0), [["construction_year", 1890]], "way/9004"),
    "f-shop": ((-60, -20, 12, 42, 12.0), [["construction_year", 1990], ["usage", "commercial"]], "way/9005"),
}
HIP = ("f-kiosk", "f-house")
CUPOLA = (34.0, 32.0, 1.6, 1.4)               # on f-kiosk: centre, side, rise above the roof apex


def make_release(d: Path):
    d.mkdir(parents=True, exist_ok=True)
    T2.make_release(d / "base")
    feats = [f for f in pf.find_features(d / "base")[1]["features"] if f["class"] != "building"]
    for f in feats:
        f["positions_q"] = np.asarray(f["positions_q"], np.int64).reshape(-1, 3)
        f["triangles"] = np.asarray(f["triangles"], np.int64).reshape(-1, 3)
    for fid, ((x0, x1, y0, y1, h), attrs, key) in BUILDINGS.items():
        P, T = T2._box(x0, x1, y0, y1, Z0, Z0 + h)
        feats.append(T2._feature(fid, "building", P, T, attrs, [["org.osm.overpass", key]], "building"))
    feats.sort(key=lambda f: f["feature_id"])
    blobs = [pf.feature_record_bytes(f) for f in feats]
    (d / "features.arrow").write_bytes(pf.features_arrow(blobs, T2.FRAME.to_record()))
    (d / "visual.glb").write_bytes(products_real.visual_glb(feats, T2.FRAME))
    (d / "collision.o3col").write_bytes(products_real.collision_o3col(feats, T2.FRAME))
    mat_of = {"road": "o3e.mat.asphalt", "footway": "o3e.mat.paving_block", "building": "o3e.mat.facade_generic",
              "water": "o3e.mat.water", "road_centerline": "o3e.mat.road_marking", "tree": "o3e.mat.bark"}
    (d / "materials.json").write_text(json.dumps({"assignments": [[f["feature_id"], mat_of[f["class"]], "r",
                                                                   "DEDUCED"] for f in feats],
                                                  "materials": T2.MATERIALS}))
    for f in ("instances.arrow", "assets.glb", "markings.json"):
        shutil.copy(d / "base" / f, d / f)
    shutil.rmtree(d / "base")
    return d


def hip_z(x, y, box, plan_pad=0.0, shift=(0.0, 0.0)):
    x0, x1, y0, y1, _ = box
    cx, cy = (x0 + x1) / 2 + shift[0], (y0 + y1) / 2 + shift[1]
    A, B = (x1 - x0) / 2 + plan_pad, (y1 - y0) / 2 + plan_pad
    m = np.minimum(A - np.abs(x - cx), B - np.abs(y - cy))
    return Z0 + EAVE + math.tan(math.radians(PITCH)) * m, m


def make_cloud(flat=(), plan_pad=0.0, shift=(0.0, 0.0), step=0.32, eave=None):
    """Roof returns (class 6, ~9.8 / m2): hip/pyramid roofs on HIP (plan = footprint + plan_pad, shifted), a cupola
    on f-kiosk, flat roofs elsewhere; class 2 ground on a ring around every building."""
    xyz, cls, nr = [], [], []
    for fid, (box, _, _) in sorted(BUILDINGS.items()):
        x0, x1, y0, y1, h = box
        pad = plan_pad if fid in HIP else 0.0
        sx, sy = shift if fid in HIP else (0.0, 0.0)
        gx, gy = np.meshgrid(np.arange(x0 - pad + sx + step / 2, x1 + pad + sx, step),
                             np.arange(y0 - pad + sy + step / 2, y1 + pad + sy, step), indexing="ij")
        x, y = gx.ravel(), gy.ravel()
        if fid in HIP and fid not in flat:
            z, m = hip_z(x, y, box, pad, (sx, sy))
            if eave is not None:
                z = z + (eave - EAVE)
            if fid == "f-kiosk":
                cx, cy, s, r = CUPOLA
                top = Z0 + EAVE + math.tan(math.radians(PITCH)) * ((x1 - x0) / 2 + pad) + r
                z[(np.abs(x - cx - sx) <= s / 2) & (np.abs(y - cy - sy) <= s / 2)] = top
        else:
            z = np.full(len(x), Z0 + h)
        xyz.append(np.stack([x, y, z], axis=1))
        cls.append(np.full(len(x), 6, np.uint8))
        nr.append(np.ones(len(x), np.uint8))
        ring = np.array([[x0 - 2.0 + t, y0 - 2.0] for t in np.arange(0, x1 - x0 + 4, 0.5)] +
                        [[x0 - 2.0 + t, y1 + 2.0] for t in np.arange(0, x1 - x0 + 4, 0.5)])
        xyz.append(np.column_stack([ring, np.full(len(ring), Z0)]))
        cls.append(np.full(len(ring), 2, np.uint8))
        nr.append(np.ones(len(ring), np.uint8))
    xyz = np.concatenate(xyz)
    c = LS.Cloud(xyz, np.concatenate(cls))
    n = np.concatenate(nr)
    c.extra = {"nr": n, "rn": n}
    return c


def write(doc, p):
    p.write_text(json.dumps(doc, sort_keys=True))
    return p


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="pav1_", dir=base))
        (cls.tmp / "route.json").write_text(json.dumps(T2.ROUTE))
        cls.tex = T2.make_textures(cls.tmp / "tex")
        cls.reld = make_release(cls.tmp / "rel")
        cls.rel = Release(cls.reld)
        cloud = make_cloud()
        cls.roof_obs = write(RE.measure(cls.rel, cloud, log=lambda *a: None), cls.tmp / "roof_obs.json")
        cls.doc = PV.measure(cls.rel, cloud, log=lambda *a: None)
        cls.pav_obs = write(cls.doc, cls.tmp / "pav_obs.json")
        cls.facts = write({"kind": PV.FACTS_KIND, "pavilions": [
            {"osm": "way/9001", "label": "OBSERVED (test owner view)", "source": "test", "base": "cream_brick",
             "cupola": True}]}, cls.tmp / "facts.json")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    @classmethod
    def _build(cls, name, **kw):
        args = dict(facades="midatlantic_rowhouse", facade_scale=True, facade_order=True,
                    roof_elements=str(cls.roof_obs))
        args.update(kw)
        return B.build(cls.reld, cls.tmp / f"out_{name}", cls.tmp / "route.json", cls.tex, log=lambda *a: None,
                       write_zip=False, **args)


class Producer(Base):
    def test_pyramid_found_with_pitch_eave_cupola(self):
        r = self.doc["buildings"]["f-kiosk"]
        self.assertEqual(r["verdict"], "pyramid", r.get("why"))
        self.assertAlmostEqual(r["slope_deg"], PITCH, delta=1.0)
        self.assertAlmostEqual(r["z_eave"], Z0 + EAVE, delta=0.1)
        self.assertEqual(len([f for f in r["facets"] if "slope_deg" in f]), 4)
        for f in r["facets"]:
            self.assertAlmostEqual(f["slope_deg"], PITCH, delta=1.5)
        cp = r["cupola"]
        self.assertIsNotNone(cp)
        self.assertLess(math.hypot(cp["du"], cp["dv"]), 0.3)
        self.assertAlmostEqual(cp["size"][0], CUPOLA[2], delta=0.5)
        self.assertLess(abs(r["overhang_m"]), 0.3)                 # plan = footprint: a roof-outline footprint

    def test_hip_house_measured_but_flat_and_large_refused(self):
        self.assertEqual(self.doc["buildings"]["f-house"]["verdict"], "pyramid")
        self.assertIsNone(self.doc["buildings"]["f-house"]["cupola"])
        self.assertNotIn("f-shop", self.doc["buildings"])          # > 150 m2: not recorded
        rows = [self.doc["buildings"][f] for f in ("f-row-a", "f-row-b")]
        self.assertTrue(all(not r["candidate"] for r in rows))     # party wall: not free standing
        flat = PV.measure(self.rel, make_cloud(flat=("f-kiosk",)), log=lambda *a: None)
        self.assertEqual(flat["buildings"]["f-kiosk"]["verdict"], "refused")
        self.assertIn("slope", flat["buildings"]["f-kiosk"]["why"])

    def test_wall_line_overhang_and_registration(self):
        d = PV.measure(self.rel, make_cloud(plan_pad=0.9, shift=(0.0, 1.2)), log=lambda *a: None)
        r = d["buildings"]["f-kiosk"]
        self.assertNotEqual(r["verdict"], "refused", r["why"])
        self.assertAlmostEqual(r["overhang_m"], 0.9, delta=0.25)
        self.assertAlmostEqual(r["registration_m"], 1.2, delta=0.25)

    def test_tall_eave_refused(self):
        d = PV.measure(self.rel, make_cloud(eave=7.5), log=lambda *a: None)
        self.assertEqual(d["buildings"]["f-kiosk"]["verdict"], "refused")
        self.assertIn("above the ground", d["buildings"]["f-kiosk"]["why"])

    def test_deterministic(self):
        a = PV.measure(self.rel, make_cloud(), log=lambda *a: None)
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(self.doc, sort_keys=True))


class Builder(Base):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.off = cls._build("off")
        cls.on = cls._build("on", pavilion_order=str(cls.pav_obs), pavilion_facts=str(cls.facts))

    def _layouts(self, name):
        return {r["feature_id"]: r for r in
                json.loads((self.tmp / f"out_{name}" / "facade_layouts.json").read_text())["layouts"]}

    def test_class_rule(self):
        p = self.on["pavilions"]
        self.assertEqual(sorted(p["buildings"]), ["f-kiosk"])          # the house is residential: not a pavilion
        self.assertEqual(p["refused"].get("residential OSM building tag"), 1)
        self.assertEqual(self.on["walls_rung"]["f-kiosk"], "pavilion")

    def test_elements(self):
        b = self.on["pavilions"]["buildings"]["f-kiosk"]
        c = b["counts"]
        self.assertEqual(b["roof"]["planes"], 4)
        self.assertAlmostEqual(b["roof"]["slope_deg"], PITCH, delta=1.0)
        self.assertGreaterEqual(c["brackets"], 4)
        self.assertEqual(c["cupola"], 1)
        self.assertTrue(all(w["transoms"] >= w["bays"] for w in b["walls"]))
        self.assertGreaterEqual(b["roof"]["overhang_m"], 0.6)          # prior: the footprint is the roof outline
        self.assertTrue(b["roof"]["overhang_source"].startswith("INFERRED"))
        self.assertTrue(b["elements"]["base"]["source"].startswith("OBSERVED"))
        self.assertTrue(b["elements"]["roof"]["source"].startswith("INFERRED"))
        self.assertTrue(b["cupola"]["label"].startswith("OBSERVED"))
        ridge = np.asarray(b["roof"]["ridge"])[:, :2]
        cc = np.asarray(b["cupola"]["c"])
        self.assertLess(float(np.min(np.linalg.norm(ridge - cc, axis=1))), 0.5)
        lab = {m: ML.lab(np.clip(np.where(np.asarray(v["lin_rgb"]) <= 0.0031308, 12.92 * np.asarray(v["lin_rgb"]),
                                          1.055 * np.asarray(v["lin_rgb"]) ** (1 / 2.4) - 0.055), 0, 1) * 255)
               for m, v in self.on["pavilions"]["materials"].items()}
        cream, dark, white = lab["o3e_v_pav_brick_cream"], lab["o3e_v_pav_stone_dark"], lab["o3e_v_pav_white"]
        self.assertTrue(cream[0] >= 60 and cream[2] >= 12, cream)
        self.assertLessEqual(dark[0], 40)
        self.assertTrue(white[0] >= 85 and abs(white[1]) <= 8 and abs(white[2]) <= 10, white)

    def test_visual_only_and_lane_clear(self):
        self.assertEqual(self.on["tiles"]["collision_tris"], self.off["tiles"]["collision_tris"])
        self.assertTrue(self.on["check"]["route"]["obstruction"]["pass"])

    def test_other_buildings_unchanged(self):
        a, b = self._layouts("off"), self._layouts("on")
        self.assertIn("f-kiosk", a)
        self.assertNotIn("f-kiosk", b)
        for fid in sorted(b):
            self.assertEqual(json.dumps(a[fid], sort_keys=True), json.dumps(b[fid], sort_keys=True), fid)
        ra = [e for e in self.off["roof_elements"]["list"] if e["feature_id"] != "f-kiosk"]
        self.assertEqual(ra, self.on["roof_elements"]["list"])
        self.assertEqual(self.on["roof_elements"]["skipped_other_owner"], 1)

    def test_off_has_no_trace(self):
        self.assertNotIn("pavilions", self.off)
        self.assertFalse(any(k.startswith("o3e_v_pav_") for k in self.off["materials"]))
        self.assertNotIn("skipped_other_owner", self.off["roof_elements"])

    def test_geometry_deterministic_and_inside_reach(self):
        rel = Release(self.reld)
        runs = []
        for _ in range(2):
            pv = PV.Pavilions(rel, str(self.pav_obs), rel.features()["features"], str(self.facts), None,
                              log=lambda *a: None)
            pv.build()
            runs.append(pv.arrays())
        for (m1, P1, T1, N1), (m2, P2, T2_, N2) in zip(*runs):
            self.assertEqual(m1, m2)
            self.assertTrue(np.array_equal(P1, P2) and np.array_equal(T1, T2_))
        P = np.concatenate([a[1] for a in runs[0]])
        x0, x1, y0, y1, _ = BUILDINGS["f-kiosk"][0]
        self.assertGreaterEqual(P[:, 0].min(), x0 - 0.05)              # roof outline = footprint (+ trims)
        self.assertLessEqual(P[:, 0].max(), x1 + 0.05)
        self.assertLessEqual(P[:, 2].max(), Z0 + EAVE + math.tan(math.radians(PITCH)) * 4 + CUPOLA[3] + 0.05)

    def test_needs_flags_and_fails_closed(self):
        with self.assertRaises(ValueError):
            self._build("x1", facade_order=False, pavilion_order=str(self.pav_obs))
        with self.assertRaises(ValueError):
            self._build("x2", roof_elements=None, pavilion_order=str(self.pav_obs))
        with self.assertRaises(ValueError):
            self._build("x3", pavilion_facts=str(self.facts))
        bad = json.loads(self.pav_obs.read_text())
        bad["buildings"]["f-kiosk"]["roof_sha256"] = "0" * 64
        with self.assertRaises(PV.PavilionError):
            self._build("x4", pavilion_order=str(write(bad, self.tmp / "stale.json")))
        for fact in ({"osm": "way/9001", "label": "INFERRED x", "source": "t"},
                     {"osm": "way/9001", "label": "OBSERVED x", "source": "t", "roof": "thatch"},
                     {"osm": "way/9001", "label": "OBSERVED x", "source": "t", "cupola": "yes"}):
            p = write({"kind": PV.FACTS_KIND, "pavilions": [fact]}, self.tmp / "badfact.json")
            with self.assertRaises(PV.PavilionError):
                PV.load_facts(p, self.rel)

    def test_fact_cannot_add_cupola_without_lidar(self):
        rel = Release(self.reld)
        obs = json.loads(self.pav_obs.read_text())
        obs["buildings"]["f-kiosk"]["cupola"] = None
        p = write(obs, self.tmp / "nocupola.json")
        pv = PV.Pavilions(rel, str(p), rel.features()["features"], str(self.facts), None, log=lambda *a: None)
        rep = pv.build()
        self.assertEqual(rep["buildings"]["f-kiosk"]["counts"]["cupola"], 0)
        self.assertEqual(rep["refused"].get("cupola fact without a lidar cupola (not drawn)"), 1)


# ---- paving ------------------------------------------------------------------------------------------------------------
def paving_spec(d: Path, facts=(), ways=(), rules=None):
    d.mkdir(parents=True, exist_ok=True)
    raw = json.dumps({"elements": list(ways)}).encode()
    (d / "osm.json").write_bytes(raw)
    spec = {"kind": PA.KIND, "sources": {"osm": {"format": "osm-overpass-json", "path": "osm.json",
                                                 "sha256": hashlib.sha256(raw).hexdigest()}},
            "facts": list(facts), "rules": rules or {"area_tags": True, "tag_learning": True}}
    return write(spec, d / "spec.json")


class Paving(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="pav1p_", dir=base))
        (cls.tmp / "route.json").write_text(json.dumps(F2.ROUTE))
        cls.tex = F2.make_textures(cls.tmp / "tex", 2.0)
        cls.rel = F2.make_release(cls.tmp / "rel", F2.FRAME_US)
        sq = [(-150, 4.0), (150, 4.0), (150, 10.5), (-150, 10.5), (-150, 4.0)]
        south = [(-150, -10.2), (150, -10.2), (150, -7.9), (-150, -7.9), (-150, -10.2)]
        cls.spec = paving_spec(cls.tmp / "spec", facts=[
            {"osm_area": "way/77", "look": "brick", "label": "OBSERVED (test owner view)", "source": "test"}],
            ways=[F5._way(77, sq, place="square"), F5._way(78, south, place="square", surface="sett")])
        cls.kw = dict(log=lambda *a: None, write_zip=False, level="o3e_test_pav1", road_look="granite_curb")
        with mock.patch.object(FU, "georef", F5.fake_georef):
            cls.on = B.build(cls.rel, cls.tmp / "on", cls.tmp / "route.json", cls.tex, plaza_paving=str(cls.spec),
                             **cls.kw)
            cls.off = B.build(cls.rel, cls.tmp / "off", cls.tmp / "route.json", cls.tex, **cls.kw)
        cls.m_on = F2._tris_by_material(cls.tmp / "on")
        cls.m_off = F2._tris_by_material(cls.tmp / "off")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_area_fact_paints_ground_and_member_walks(self):
        brick = self.m_on["o3e_v_road_surface_brick"]
        self.assertGreater(F2._at(brick, -140, 140, 5.2, 7.8).sum(), 0)          # the member walk (untagged)
        self.assertGreater(F2._at(brick, -140, 140, 8.2, 9.8).sum(), 0)          # the ground strip
        self.assertEqual(F2._at(self.m_on["o3e_v_road_surface_sidewalk"], -140, 140, 5.2, 9.8).sum(), 0)
        self.assertGreater(F2._at(self.m_off["o3e_v_road_surface_sidewalk"], -140, 140, 5.2, 7.8).sum(), 0)
        labels = {d["label"] for d in self.on["road_look"]["surfaces"]["decisions"] if d["surface"] == "brick"}
        self.assertIn("OBSERVED (test owner view); test", labels)

    def test_area_tag_observed(self):
        sett = self.m_on["o3e_v_road_surface_sett"]
        self.assertGreater(F2._at(sett, -140, 140, -9.8, -8.2).sum(), 0)
        self.assertTrue(any(d["label"] == "OBSERVED surface tag (pedestrian area)"
                            for d in self.on["road_look"]["surfaces"]["decisions"]))

    def test_collision_and_route_unchanged(self):
        self.assertEqual(self.on["tiles"]["collision_tris"], self.off["tiles"]["collision_tris"])
        for a, b in zip(self.off["check"]["route"]["lines"], self.on["check"]["route"]["lines"]):
            self.assertEqual(a, b)
        self.assertNotIn("plaza_paving", self.off)

    def test_needs_road_look_and_fails_closed(self):
        with mock.patch.object(FU, "georef", F5.fake_georef):
            with self.assertRaises(ValueError):
                B.build(self.rel, self.tmp / "x", self.tmp / "route.json", self.tex, plaza_paving=str(self.spec),
                        log=lambda *a: None, write_zip=False, level="o3e_test_pav1")
        for fact in ({"osm": "way/1", "look": "brick", "label": "INFERRED x", "source": "t"},
                     {"osm": "way/1", "look": "marble", "label": "OBSERVED x", "source": "t"},
                     {"osm": "way/1", "osm_area": "way/2", "look": "brick", "label": "OBSERVED x", "source": "t"},
                     {"osm": "way/1", "look": "brick", "label": "OBSERVED x"}):
            p = paving_spec(self.tmp / "bad", facts=[fact])
            with self.assertRaises(PA.PavingError):
                PA.load_spec(p)
        p = paving_spec(self.tmp / "bad2", facts=[])
        doc = json.loads(p.read_text())
        doc["sources"]["osm"]["sha256"] = "0" * 64
        with self.assertRaises(PA.PavingError):
            PA.load_spec(write(doc, p))

    def test_existing_decision_kept_and_tag_learning(self):
        import shapely
        p = paving_spec(self.tmp / "learn", rules={"area_tags": False, "tag_learning": True})
        with mock.patch.object(FU, "georef", F5.fake_georef):
            pv = PA.Paving(Release(self.rel), p, log=lambda *a: None)
        pv.attrs = {f"x{i}": {"osm_highway": "footway", "osm_surface": "paving_stones"} for i in range(6)}
        pv.attrs["y0"] = {"osm_highway": "footway", "osm_surface": "asphalt"}
        pv.hull = {k: shapely.Point(float(i) * 20.0, 0.0).buffer(1.0) for i, k in enumerate(sorted(pv.attrs))}
        obs = {f"x{i}": ("look", "brick", "OBSERVED test", "r") for i in range(3)}
        out = pv.overrides({"features": dict(obs), "ground": [], "colours": {}})
        for i in range(3):
            self.assertEqual(out["features"][f"x{i}"], obs[f"x{i}"])            # never replaced
        for k in ("x3", "x4", "x5"):
            self.assertEqual(out["features"][k][:2], ("look", "brick"))
            self.assertTrue(out["features"][k][2].startswith("INFERRED"))
        self.assertNotIn("y0", out["features"])                                # asphalt names its material
        few = pv.overrides({"features": {"x0": obs["x0"], "x1": obs["x1"]}, "ground": [], "colours": {}})
        self.assertNotIn("x3", few["features"])                                # < 3 observations
        mixed = dict(obs, x2=("look", "sett", "OBSERVED test", "r"))
        self.assertNotIn("x4", pv.overrides({"features": mixed, "ground": [], "colours": {}})["features"])
        doc = json.loads(p.read_text())                                        # owner decision: off by default
        del doc["rules"]
        with mock.patch.object(FU, "georef", F5.fake_georef):
            pv0 = PA.Paving(Release(self.rel), write(doc, p), log=lambda *a: None)
        self.assertFalse(pv0.rules["tag_learning"])
        pv0.attrs, pv0.hull = pv.attrs, pv.hull
        self.assertNotIn("x3", pv0.overrides({"features": dict(obs), "ground": [], "colours": {}})["features"])


if __name__ == "__main__":
    unittest.main()
