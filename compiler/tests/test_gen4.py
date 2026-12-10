"""GEN-4 tests: the civic order vocabulary (opt-in `--facade-order`, compiler/adapters/beamng/DESIGN_GEN4.md):
portal arch, free-standing columns with entablature, balconettes, aedicule surrounds, consoles, mirrored
composition. Synthetic fixtures only.

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_gen4.py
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

from beamng import facade as FA  # noqa: E402
from beamng import level as LV  # noqa: E402
from beamng.release import Release  # noqa: E402
from compiler import product_formats as pf  # noqa: E402
from compiler.real import products_real  # noqa: E402
from compiler.tests import test_demo2 as T2  # noqa: E402
from compiler.tests import test_demo10 as T10  # noqa: E402

Z0 = T10.Z0
H = 13.3
# civic hall with two pavilions standing 1 m in front of a 22 m centre facet (the composition case)
PAV = [(60, 13), (64, 13), (64, 12), (69, 12), (69, 13), (91, 13), (91, 12), (96, 12), (96, 13), (100, 13),
       (100, 43), (60, 43)]
PAV_ROOF = [(60, 100, 13, 43), (64, 69, 12, 13), (91, 96, 12, 13)]
BOXES = {     # fid: (box x0, x1, y0, y1, height above Z0), release attributes
    "f-civic": ((120, 160, 12, 42, H), [["construction_year", 1910], ["floors", 2]]),     # plain box, 40 m front
    "f-office": ((-100, -60, 12, 42, 20.0), [["construction_year", 1990], ["usage", "office"]]),   # commercial
    "f-modern": ((-50, -10, 12, 42, 15.0), [["construction_year", 1990]]),                         # domestic
    "f-row": ((10, 16, 12, 24, 10.0), [["construction_year", 1900]]),                              # domestic
}


def prism(poly, roofs, z0, z1):
    """Walls of a CCW footprint polygon extruded from z0 to z1 (outward CCW) and a flat roof from rectangles."""
    P, T = [], []
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        b = len(P)
        P += [(x0, y0, z0), (x1, y1, z0), (x1, y1, z1), (x0, y0, z1)]
        T += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
    for x0, x1, y0, y1 in roofs:
        b = len(P)
        P += [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        T += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
    return np.asarray(P, np.float64), np.asarray(T, np.int64)


def make_release(d: Path):
    d.mkdir(parents=True, exist_ok=True)
    T2.make_release(d / "base")
    feats = [f for f in pf.find_features(d / "base")[1]["features"] if f["class"] != "building"]
    for f in feats:
        f["positions_q"] = np.asarray(f["positions_q"], np.int64).reshape(-1, 3)
        f["triangles"] = np.asarray(f["triangles"], np.int64).reshape(-1, 3)
    for fid, ((x0, x1, y0, y1, h), attrs) in BOXES.items():
        P, T = T2._box(x0, x1, y0, y1, Z0, Z0 + h)
        feats.append(T2._feature(fid, "building", P, T, attrs, [["nl.3dbag", fid]], "building"))
    P, T = prism(PAV, PAV_ROOF, Z0, Z0 + H)
    feats.append(T2._feature("f-pav", "building", P, T, [["construction_year", 1914], ["floors", 2]],
                             [["nl.3dbag", "f-pav"]], "building"))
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


def run(rel_dir, layouts=None, **kw):
    rel = Release(rel_dir)
    fac = FA.Facades(rel, rel.features()["features"], LV.TextureSets(None), None, None, "temperate_brick",
                     log=lambda *a: None, **kw)
    for vm in rel.visual_meshes():
        if vm["class"] == "building":
            fac.take(vm, vm["T"])
    fac.generate(layouts)
    return fac


def els(rec, *types):
    return [e for w in rec["walls"] for e in w["elements"] if e["type"] in types]


def front_walls(rec):
    return [w for w in rec["walls"] if np.dot(w["plane"]["n"], (0.0, -1.0)) > 0.99]


def world_x(w, u):
    n = np.asarray(w["plane"]["n"])
    r = np.array([-n[1], n[0]])
    return float((n * w["plane"]["d"] + u * r)[0])


def obs_doc(rel, fid, value):
    return {"kind": FA.OBS_KIND, "frame": rel.frame_digest, "sources": {"test": "test source, CC0"},
            "buildings": {fid: {"facts": {"order": {"value": value, "source": "test", "licence_class": "OPEN",
                                                    "label": "OBSERVED"}}}}}


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="gen4_", dir=base))
        cls.rel = make_release(cls.tmp / "rel")
        cls.old = run(cls.rel, scale=True)
        cls.new = run(cls.rel, scale=True, order=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)


class Identity(Base):
    def test_no_order_without_prior(self):           # domestic and commercial (no prior, no fact): byte-identical
        for fid in ("f-row", "f-modern", "f-office"):
            self.assertEqual(json.dumps(self.old.layouts[fid], sort_keys=True),
                             json.dumps(self.new.layouts[fid], sort_keys=True), fid)
            self.assertNotIn("order", self.new.report["buildings"][fid])
        self.assertEqual(self.new.report["buildings"]["f-office"]["scale"]["value"], "commercial")

    def test_needs_scale(self):
        with self.assertRaises(ValueError):
            run(self.rel, order=True)

    def test_off_has_no_trace(self):
        for fid, rec in self.old.layouts.items():
            self.assertFalse(els(rec, "portal", "column", "balconette", "console"), fid)
            self.assertNotIn("order", self.old.report["buildings"][fid])


class Composition(Base):
    def rec(self):
        return self.new.layouts["f-pav"]

    def centre(self):
        return max(front_walls(self.rec()), key=lambda w: w["u"][1] - w["u"][0])

    def test_order_applied_and_labelled(self):
        o = self.new.report["buildings"]["f-pav"]["order"]
        self.assertTrue(o["source"].startswith("INFERRED"))
        self.assertEqual(o["pavilion_walls"], 2)
        self.assertGreaterEqual(o["chain_walls"], 5)

    def test_portal(self):                            # fail-first: no portal type existed
        c = self.centre()
        ps = [e for e in c["elements"] if e["type"] == "portal"]
        self.assertEqual(len(ps), 1)
        p = ps[0]
        self.assertAlmostEqual(0.5 * (p["u"][0] + p["u"][1]), 0.5 * (c["u"][0] + c["u"][1]), delta=0.05)
        self.assertGreaterEqual(p["ring"]["n"], 9)
        wins = [e for e in c["elements"] if e["type"] == "window" and e.get("arch", {}).get("key")]
        pitch = float(np.median(np.diff(sorted(0.5 * (e["u"][0] + e["u"][1]) for e in wins))))
        self.assertGreaterEqual(p["u"][1] - p["u"][0], 1.5 * pitch)       # a multi-bay arch
        self.assertFalse([e for e in c["elements"] if e["type"] == "door"])  # the portal is the entrance
        fl = self.rec()["floors"]
        self.assertLess(p["v"][1] + p["ring"]["h"] + 0.06, fl["z0"] + fl["profile"][0] - FA.ORDER_BAND[0] + 1e-3)

    def test_columns_entablature_balconettes(self):
        c = self.centre()
        fl = self.rec()["floors"]
        cols = [e for e in c["elements"] if e["type"] == "column"]
        self.assertGreaterEqual(len(cols), 4)
        bands = [e for e in c["elements"] if e["type"] == "band"]
        sty = [e for e in bands if e["role"] == "stylobate"]
        ent = sorted((e for e in bands if e["role"] == "entablature"), key=lambda e: e["v"][0])
        self.assertEqual((len(sty), len(ent)), (1, 3))
        for e in cols:                                # O5: standing on the stylobate, under the entablature
            self.assertGreater(e["gap"], 0.0)
            self.assertGreaterEqual(e["v"][1] - e["v"][0], 0.8 * fl["profile"][1] - 1.5)
            self.assertAlmostEqual(e["v"][0], sty[0]["v"][1], places=3)
            self.assertAlmostEqual(e["v"][1], ent[0]["v"][0], places=3)
            self.assertTrue(sty[0]["u"][0] <= e["u"][0] and e["u"][1] <= sty[0]["u"][1])
            self.assertTrue(ent[0]["u"][0] <= e["u"][0] and e["u"][1] <= ent[0]["u"][1])
            self.assertGreaterEqual(sty[0]["depth"], e["depth"])
        ow = [e for e in c["elements"] if e["type"] == "window" and e.get("arch", {}).get("key")]
        self.assertGreaterEqual(len(ow), 3)
        gen1 = max(front_walls(self.old.layouts["f-pav"]), key=lambda w: w["u"][1] - w["u"][0])
        h1 = max(e["v"][1] - e["v"][0] for e in gen1["elements"] if e["type"] == "window"
                 and e["v"][0] > fl["z0"] + fl["profile"][0])
        bal = [e for e in c["elements"] if e["type"] == "balconette"]
        self.assertEqual(len(bal), len(ow))
        sup = [e for e in bands if e["role"] in ("course", "stylobate")]
        for w in ow:                                  # tall, arched, a balconette on a band under it
            self.assertGreater(w["v"][1] - w["v"][0], h1)
            b = [x for x in bal if x["u"][0] < w["u"][0] and x["u"][1] > w["u"][1]]
            self.assertEqual(len(b), 1)
            self.assertTrue(any(s["u"][0] <= b[0]["u"][0] + 1e-3 and s["u"][1] >= b[0]["u"][1] - 1e-3 and
                                abs(s["v"][1] - b[0]["v"][0]) < 1e-3 and s["depth"] >= b[0]["depth"]
                                for s in sup))

    def test_pavilion_surrounds_and_consoles(self):
        rec = self.rec()
        sur = els(rec, "window")
        self.assertGreaterEqual(sum(1 for e in sur if e.get("surround")), 2)
        self.assertEqual(len(els(rec, "console")), 2)

    def test_mirrored_front(self):                    # storey-1 windows mirror about the axis (x = 80)
        rec = self.rec()
        fl = rec["floors"]
        xs = sorted(world_x(w, 0.5 * (e["u"][0] + e["u"][1])) for w in front_walls(rec) for e in w["elements"]
                    if e["type"] == "window" and e["v"][0] > fl["z0"] + fl["profile"][0])
        self.assertGreaterEqual(len(xs), 5)
        for a, b in zip(xs, xs[::-1]):
            self.assertAlmostEqual(a - 80.0, 80.0 - b, delta=0.05)

    def test_box_front_end_bays_are_pavilions(self):  # no pavilion walls, >= 7 bays: end bays get the surround
        rec = self.new.layouts["f-civic"]
        f = front_walls(rec)[0]
        if len([e for e in f["elements"] if e["type"] == "window" and e["v"][0] > rec["floors"]["z0"] +
                rec["floors"]["profile"][0]]) >= 7:
            self.assertEqual(sum(1 for e in f["elements"] if e.get("surround")), 2)
        self.assertEqual(len([e for e in f["elements"] if e["type"] == "portal"]), 1)

    def test_triangles_bounded(self):
        add = self.new.report["buildings"]["f-pav"]["tris"] - self.old.report["buildings"]["f-pav"]["tris"]
        self.assertGreater(add, 0)
        self.assertLessEqual(add, 6000)

    def test_inside_walls_and_counted(self):          # F3 extents and report counts
        rep = self.new.report["buildings"]["f-pav"]
        rec = self.rec()
        for k, t in (("portals", "portal"), ("columns", "column"), ("balconettes", "balconette"),
                     ("consoles", "console")):
            self.assertEqual(rep.get(k, 0), len(els(rec, t)), k)
        for f, kind, u0, u1, v0, v1, w0, w1, o, r, n in self.new.elements:
            if f == "f-pav":
                self.assertLessEqual(v1, Z0 + H + 1e-6, kind)


class Records(Base):
    def test_supplied_rebuilds_the_same(self):        # the builder reads the record only (same admit decisions)
        fac = run(self.rel, layouts={"f-pav": self.new.layouts["f-pav"]}, scale=True, order=True)
        self.assertEqual(fac.report["buildings"]["f-pav"]["tris"], self.new.report["buildings"]["f-pav"]["tris"])
        self.assertEqual(fac.report["buildings"]["f-pav"]["rejected"], 0)

    def test_invalid_records_refused(self):           # validation detects deliberately invalid fixtures
        rec = self.new.layouts["f-pav"]
        bad = []
        for t, mut in (("portal", lambda e: e["ring"].update(n=10)),
                       ("portal", lambda e: e["frame"]["mullions"].append(e["u"][1] + 1.0)),
                       ("column", lambda e: e.update(gap=e["gap"] + 0.3)),
                       ("balconette", lambda e: e.update(spacing=0.01)),
                       ("console", lambda e: e.update(material="no_such_cell"))):
            r = json.loads(json.dumps(rec))
            e = next(e for w in r["walls"] for e in w["elements"] if e["type"] == t)
            mut(e)
            bad.append(r)
        r = json.loads(json.dumps(rec))
        e = next(e for w in r["walls"] for e in w["elements"] if e.get("surround"))
        e["lintel"] = {"material": "solid_stone_light", "h": 0.2, "over": 0.1, "out": 0.03}
        bad.append(r)
        FA.check_layout(rec)
        for r in bad:
            with self.assertRaises(ValueError):
                FA.check_layout(r)


class Facts(Base):
    def test_observed_order_on_commercial(self):      # a fact enables elements; OBSERVED, credited
        rel = Release(self.rel)
        fac = run(self.rel, scale=True, order=True,
                  observations=obs_doc(rel, "f-office", {"portal": {"bays": 1}, "consoles": True}))
        b = fac.report["buildings"]["f-office"]
        self.assertTrue(b["order"]["source"].startswith("OBSERVED"))
        self.assertIn("order", b["observed"])
        rec = fac.layouts["f-office"]
        self.assertEqual(len(els(rec, "portal")), 1)
        self.assertFalse(els(rec, "column"))
        self.assertIn("order", rec["observed"])

    def test_bad_fact_refused(self):
        rel = Release(self.rel)
        for v in ({"portal": {"bays": 0}}, {"columns": {"depth_m": 5.0}}, {"colonnade": True}, {}):
            with self.assertRaises(ValueError):
                run(self.rel, scale=True, order=True, observations=obs_doc(rel, "f-pav", v))

    def test_fact_off_without_flag(self):             # the fact is ignored without the flag
        rel = Release(self.rel)
        fac = run(self.rel, scale=True, observations=obs_doc(rel, "f-office", {"portal": True}))
        self.assertFalse(els(fac.layouts["f-office"], "portal"))


if __name__ == "__main__":
    unittest.main()
