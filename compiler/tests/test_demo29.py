"""DEMO-29 tests: facade shapes with real depth, opt-in by observed fact (compiler/adapters/beamng/DESIGN.md 15.4):
arched openings, oriels / bay windows, single / middle / run / round balconies, frame colour by name, ground-storey
glazing. Every protrusion goes through the one overhead-room rule (Facades._headroom) and the lane guard; the old path
is untouched. Synthetic fixtures only (the DEMO-10 street with four buildings); no photo or city-model data.

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_demo29.py
"""
import copy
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
from beamng import facade as FA  # noqa: E402
from beamng.release import Release  # noqa: E402
from compiler.tests import test_demo2 as T2  # noqa: E402
from compiler.tests import test_demo10 as T10  # noqa: E402
from compiler.tests.test_demo12 import fact, obs_doc, run  # noqa: E402

PHOTO = dict(lic="OPEN", src="street photo, visual reading (test)")
Z0 = T10.Z0
NEW_KEYS = ("arch", "shape", "oriels", "arches")


def elements(rec, typ, role=None):
    return [e for w in rec["walls"] for e in w["elements"] if e["type"] == typ and (role is None or e.get("role") == role)]


def street_wall(rec):
    return next(w for w in rec["walls"] if w["plane"]["n"][1] < -0.99)


def storey_of(rec, v):
    fl = rec["floors"]
    top = fl["z0"] + fl["ground_m"]
    return 0 if v < top else 1 + int((v - top) // fl["storey_m"])


def street_tris(fac, mat, x=(29.9, 50.1)):
    """Triangles of material `mat` on the fixture's street plane y = 12 (the tall building), as (u = x, v = z)."""
    P, T, N, UV = dict(fac.out.arrays())[mat]
    C = P[T]
    sel = (np.abs(C[:, :, 1] - 12.0).max(axis=1) < 1e-4) & (C[:, :, 0].min(axis=1) > x[0]) & \
        (C[:, :, 0].max(axis=1) < x[1])
    return C[sel][:, :, [0, 2]]


def covered(tri2, pts):
    out = np.zeros(len(pts), bool)
    for a, b, c in tri2:
        den = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(den) < 1e-12:
            continue
        for k, (u, v) in enumerate(pts):
            l1 = ((u - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (v - a[1])) / den
            l2 = ((b[0] - a[0]) * (v - a[1]) - (u - a[0]) * (b[1] - a[1])) / den
            out[k] |= l1 >= -1e-9 and l2 >= -1e-9 and l1 + l2 <= 1 + 1e-9
    return out


class Demo29(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="demo29_", dir=base))
        cls.rel = T10.make_release(cls.tmp / "rel")
        cls.frame = Release(cls.rel).frame_digest
        cls.old = {"f-bld-tall": {"construction_year": fact(1898, "OPEN", "BAG bouwjaar"),
                                  "shop": fact(False, **PHOTO)},
                   "f-bld-low": {"shop": fact(False, **PHOTO)}}
        cls.base = run(cls.rel, obs_doc(cls.frame, cls.old))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def with_facts(self, fid, facts, lane=None):
        d = copy.deepcopy(self.old)
        d.setdefault(fid, {}).update(facts)
        if lane is None:
            return run(self.rel, obs_doc(self.frame, d))
        rel = Release(self.rel)
        fac = FA.Facades(rel, rel.features()["features"], None, lane[0], lane[1], log=lambda *a: None,
                         observations=obs_doc(self.frame, d))
        for vm in rel.visual_meshes():
            if vm["class"] == "building":
                fac.take(vm, vm["T"])
        fac.generate()
        return fac

    def invariants(self, f):
        self.assertEqual(T10.edge_violations(f.elements), [])                    # F3, independent check
        for fid, (wall, holes) in f.areas.items():                               # F2: wall + openings = released
            C, _ = T10.released_walls(fid)
            A = 0.5 * np.linalg.norm(np.cross(C[:, 1] - C[:, 0], C[:, 2] - C[:, 0]), axis=1).sum()
            self.assertAlmostEqual(wall + holes, A, delta=1e-3 * A)
        self.assertEqual(f.report["summary"]["rejected"], self.base.report["summary"]["rejected"])

    def same_build_from_record(self, f, fid):
        """The builder reads only the record: the JSON round trip of the layout draws the same meshes."""
        rec = json.loads(json.dumps(f.layouts[fid]))
        g = T10.run_facades(self.rel, layouts={fid: rec})
        a, b = dict(f.out.arrays()), dict(g.out.arrays())
        for name in a:
            P0 = a[name][0]
            P1 = b[name][0]
            sel0 = (P0[:, 0] > 30.01) & (P0[:, 0] < 49.99) & (P0[:, 1] > 9.0) & (P0[:, 1] < 26.1)   # this building
            sel1 = (P1[:, 0] > 30.01) & (P1[:, 0] < 49.99) & (P1[:, 1] > 9.0) & (P1[:, 1] < 26.1)
            self.assertEqual(sel0.sum(), sel1.sum(), name)
            self.assertTrue(np.allclose(np.sort(P0[sel0], axis=0), np.sort(P1[sel1], axis=0), atol=2e-3), name)

    # ---- opt-in: without the new facts nothing changes ----------------------------------------------------------------
    def test_old_path_has_no_new_fields_or_keys(self):
        for rec in self.base.layouts.values():
            for w in rec["walls"]:
                for e in w["elements"]:
                    self.assertNotIn("arch", e)
                    self.assertNotIn("shape", e)
                    self.assertNotEqual(e["type"], "oriel")
        self.assertNotIn("oriels", self.base.report["summary"])
        self.assertNotIn("arches", self.base.report["summary"])
        f = self.with_facts("f-bld-tall", {"arches": fact({"kind": "round"}, **PHOTO)})
        for fid in ("f-bld-low", "f-bld-gable", "f-bld-step"):                  # other buildings untouched
            self.assertEqual(json.dumps(f.layouts[fid], sort_keys=True),
                             json.dumps(self.base.layouts[fid], sort_keys=True), fid)

    # ---- (1) arches ----------------------------------------------------------------------------------------------------
    def test_round_arches_on_chosen_storeys(self):
        f = self.with_facts("f-bld-tall", {"arches": fact({"kind": "round", "floors": [1]}, **PHOTO)})
        rec = f.layouts["f-bld-tall"]
        wins = elements(rec, "window") + elements(rec, "balcony_door")
        arched = [e for e in wins if e.get("arch")]
        self.assertTrue(arched)
        for e in wins:
            k = storey_of(rec, e["v"][0])
            self.assertEqual(bool(e.get("arch")), k == 1, (k, e["v"]))
        for e in arched:
            w, h = e["u"][1] - e["u"][0], e["v"][1] - e["v"][0]
            self.assertAlmostEqual(e["arch"]["rise"], min(0.5 * w, 0.45 * h), places=3)
            self.assertIsNone(e.get("lintel"))                                  # the archivolt replaces the lintel
        self.invariants(f)
        self.same_build_from_record(f, "f-bld-tall")
        info = f.report["buildings"]["f-bld-tall"]
        self.assertEqual(info["arches"], len(arched))
        self.assertIn("arches", info["observed"])

    def test_arch_spandrels_are_wall_and_crown_is_open(self):
        """The rectangle's top corners above the arch stay wall (F2 with an arch), the opening under the crown is
        glass, and the arch head is a curved reveal with real depth."""
        f = self.with_facts("f-bld-tall", {"arches": fact({"kind": "round", "floors": [2]}, **PHOTO)})
        rec = f.layouts["f-bld-tall"]
        e = next(e for e in street_wall(rec)["elements"] if e["type"] == "window" and e.get("arch"))
        (a, c), (v0, v1) = e["u"], e["v"]
        r = e["arch"]["rise"]
        # the street wall faces -y, so u runs towards -x: u = -x + const; map with the wall's own frame
        w = street_wall(rec)
        n = np.array(w["plane"]["n"])
        rr = np.array([-n[1], n[0]])
        o = n * w["plane"]["d"]

        def xz(u, v):
            p = o + u * rr
            return (float(p[0]), v)
        wall = street_tris(f, FA.wall_mat(rec["wall_material"]))
        eps = 0.02
        corners = [xz(a + eps, v1 - eps), xz(c - eps, v1 - eps)]
        crown = [xz(0.5 * (a + c), v1 - eps), xz(0.5 * (a + c), v1 - r)]
        self.assertTrue(covered(wall, corners).all())                          # spandrels are wall
        self.assertFalse(covered(wall, crown).any())                           # the arch is open
        P, T, N, UV = dict(f.out.arrays())[FA.wall_mat(rec["wall_material"])]
        Nn = N[T[:, 0]]
        C = P[T]
        head = (C[:, :, 2].min(axis=1) > v1 - r - 1e-3) & (np.abs(Nn[:, 2]) > 0.1) & (np.abs(Nn[:, 2]) < 0.99)
        self.assertTrue(head.any())                                            # slanted (curved) reveal faces
        self.invariants(f)

    def test_segmental_arches_on_doors_only(self):
        f = self.with_facts("f-bld-low", {"arches": fact({"kind": "segmental", "openings": "doors"}, **PHOTO)})
        rec = f.layouts["f-bld-low"]
        doors = elements(rec, "door")
        self.assertTrue(doors)
        for e in doors:
            w = e["u"][1] - e["u"][0]
            self.assertAlmostEqual(e["arch"]["rise"], 0.22 * w, places=3)
            self.assertIsNone(e.get("head"))
        self.assertFalse(any(e.get("arch") for e in elements(rec, "window")))
        self.invariants(f)

    def test_top_storey_arches(self):
        f = self.with_facts("f-bld-tall", {"arches": fact({"kind": "round", "floors": [0], "top": True}, **PHOTO)})
        rec = f.layouts["f-bld-tall"]
        ks = {storey_of(rec, e["v"][0]) for e in elements(rec, "window") if e.get("arch")}
        self.assertEqual(ks, {0, rec["floors"]["upper"]})
        self.invariants(f)

    # ---- (2) oriels ----------------------------------------------------------------------------------------------------
    def oriel_facts(self, shape="canted", **kw):
        v = {"shape": shape, "floors": [1, 2], "bays": "middle"}
        v.update(kw)
        return {"oriels": fact(v, **PHOTO)}

    def test_oriel_replaces_windows_and_is_clear(self):
        for shape in ("box", "canted", "round"):
            f = self.with_facts("f-bld-tall", self.oriel_facts(shape))
            rec = f.layouts["f-bld-tall"]
            sw = street_wall(rec)
            ors = [e for e in sw["elements"] if e["type"] == "oriel"]
            self.assertEqual(len(ors), 1, shape)
            self.assertEqual(len(elements(rec, "oriel")), 1, shape)             # the main facade only
            o = ors[0]
            fl = rec["floors"]
            self.assertAlmostEqual(o["v"][0], fl["z0"] + fl["ground_m"], places=3)   # bottom at storey 1 floor
            self.assertGreaterEqual(o["v"][0] - Z0, FA.CLEAR_ABOVE_GROUND_M)
            self.assertEqual(len(o["windows"]), 2)
            for e in sw["elements"]:                                            # no wall window behind it
                if e["type"] in ("window", "balcony_door", "balcony") and storey_of(rec, e["v"][0]) in (1, 2):
                    self.assertTrue(e["u"][1] <= o["u"][0] or e["u"][0] >= o["u"][1], (shape, e["u"], o["u"]))
            ext = [x for x in f.elements if x[0] == "f-bld-tall" and x[1] == "oriel"]
            self.assertEqual(len(ext), 1)
            self.assertLessEqual(ext[0][7], o["depth"] + 0.06 + 1e-6)          # w extent: body + cap
            self.assertGreater(ext[0][7], 0.25)                                 # real depth
            self.invariants(f)
            self.assertEqual(f.report["buildings"]["f-bld-tall"]["oriels"], 1)
        self.same_build_from_record(f, "f-bld-tall")

    def test_oriel_bay_choice(self):
        f = self.with_facts("f-bld-tall", self.oriel_facts("box", bays="ends"))
        self.assertEqual(len([e for e in street_wall(f.layouts["f-bld-tall"])["elements"] if e["type"] == "oriel"]), 2)
        f = self.with_facts("f-bld-tall", self.oriel_facts("box", bays="first", width_bays=2))
        o = [e for e in street_wall(f.layouts["f-bld-tall"])["elements"] if e["type"] == "oriel"]
        self.assertEqual(len(o), 1)
        self.assertGreater(o[0]["u"][1] - o[0]["u"][0], 4.0)

    def test_oriel_goes_through_the_one_headroom_rule(self):
        with mock.patch.object(FA.Facades, "_headroom", return_value=1.0):
            f = self.with_facts("f-bld-tall", self.oriel_facts())
        self.assertEqual(elements(f.layouts["f-bld-tall"], "oriel"), [])
        self.assertGreater(f.report["skipped"].get("oriel_low", 0), 0)
        # windows stay where no oriel could be built
        self.assertEqual(len(elements(f.layouts["f-bld-tall"], "window")),
                         len(elements(self.with_facts("f-bld-tall", {}).layouts["f-bld-tall"], "window")))

    def test_oriel_and_balconies_respect_the_lane(self):
        lane = (np.array([[28.0, 10.6, Z0 + 0.2], [52.0, 10.6, Z0 + 0.2]]), np.array([0.0, 24.0]))
        facts = {**self.oriel_facts("box", depth=1.2),
                 "balconies": fact({"kind": "slab", "shape": "round", "floors": [3]}, **PHOTO)}
        f = self.with_facts("f-bld-tall", facts, lane=lane)
        self.assertTrue(elements(f.layouts["f-bld-tall"], "oriel"))
        for name, (P, T, N, UV) in f.out.arrays():
            self.assertFalse(f.guard.hits(P), name)
        with mock.patch.object(FA.LaneGuard, "hits", return_value=True):      # every protrusion asks the guard
            g = self.with_facts("f-bld-tall", facts, lane=lane)
        self.assertEqual(elements(g.layouts["f-bld-tall"], "oriel"), [])
        self.assertEqual(elements(g.layouts["f-bld-tall"], "balcony"), [])
        self.assertGreater(g.report["skipped"].get("lane_guard", 0), 0)

    # ---- (3) balconies -------------------------------------------------------------------------------------------------
    def test_single_balcony_over_the_door(self):
        f = self.with_facts("f-bld-low", {"balconies": fact({"kind": "slab", "floors": [1], "bays": "door"},
                                                            **PHOTO)})
        rec = f.layouts["f-bld-low"]
        sw = street_wall(rec)
        doors = [e for e in sw["elements"] if e["type"] == "door"]
        bal = [e for e in sw["elements"] if e["type"] == "balcony"]
        self.assertTrue(doors)
        self.assertEqual(len(bal), len(doors))
        for d_, b_ in zip(sorted(doors, key=lambda e: e["u"][0]), sorted(bal, key=lambda e: e["u"][0])):
            self.assertAlmostEqual(0.5 * sum(d_["u"]), 0.5 * sum(b_["u"]), places=3)
        self.invariants(f)

    def test_middle_balcony(self):
        f = self.with_facts("f-bld-tall", {"balconies": fact({"kind": "french", "floors": [1], "bays": "middle"},
                                                             **PHOTO)})
        sw = street_wall(f.layouts["f-bld-tall"])
        bal = [e for e in sw["elements"] if e["type"] == "balcony"]
        self.assertIn(len(bal), (1, 2))
        mid = 0.5 * sum(sw["u"])
        for e in bal:
            self.assertLess(abs(0.5 * sum(e["u"]) - mid), 3.6)
        self.invariants(f)

    def test_balcony_run_on_punched_storey(self):
        f = self.with_facts("f-bld-tall", {"balconies": fact({"kind": "slab", "floors": [1], "run": True,
                                                              "slab": "light"}, **PHOTO)})
        rec = f.layouts["f-bld-tall"]
        sw = street_wall(rec)
        L = sw["u"][1] - sw["u"][0]
        bal = [e for e in sw["elements"] if e["type"] == "balcony"]
        self.assertEqual(len(bal), 1)
        self.assertGreaterEqual(bal[0]["u"][1] - bal[0]["u"][0], 0.7 * L)
        self.assertEqual(bal[0]["material"], "solid_stone_light")
        wins1 = [e for e in sw["elements"] if e["type"] == "window" and storey_of(rec, e["v"][0]) == 1]
        self.assertGreater(len(wins1), 2)                                       # punched windows stay
        self.invariants(f)

    def test_round_balcony_has_a_curved_plan(self):
        f = self.with_facts("f-bld-tall", {"balconies": fact({"kind": "slab", "floors": [2], "shape": "round",
                                                              "every_bay": True}, **PHOTO)})
        bal = elements(f.layouts["f-bld-tall"], "balcony")
        self.assertTrue(bal)
        self.assertTrue(all(e.get("shape") == "round" for e in bal))
        P, T, N, UV = dict(f.out.arrays())[FA.MAT_DETAIL]
        Nn = N[T[:, 0]]
        diag = (np.abs(Nn[:, 2]) < 0.01) & (np.abs(Nn[:, 0]) > 0.2) & (np.abs(Nn[:, 1]) > 0.2)
        self.assertTrue(diag.any())                                             # facets of the curved edge/rail
        for x in f.elements:
            if x[0] == "f-bld-tall" and x[1] == "balconies":
                self.assertGreaterEqual(x[4], Z0 + FA.CLEAR_ABOVE_GROUND_M - 0.01)
        with mock.patch.object(FA.Facades, "_headroom", return_value=1.0):
            g = self.with_facts("f-bld-tall", {"balconies": fact({"kind": "slab", "floors": [2], "shape": "round"},
                                                                 **PHOTO)})
        self.assertEqual(elements(g.layouts["f-bld-tall"], "balcony"), [])
        self.invariants(f)

    # ---- (4) frame colour ----------------------------------------------------------------------------------------------
    def test_frame_by_name(self):
        f = self.with_facts("f-bld-tall", {"frame": fact("alu", **PHOTO),
                                           "zones": fact({"lower": {"floors": 1, "frame": "dark_green"}}, **PHOTO)})
        rec = f.layouts["f-bld-tall"]
        for e in elements(rec, "window"):
            want = "solid_frame_dark_green" if storey_of(rec, e["v"][0]) == 0 else "solid_frame_alu"
            self.assertEqual(e["frame"]["material"], want)
        self.assertEqual(f.report["buildings"]["f-bld-tall"]["frame"], "alu")

    # ---- (5) ground-storey glazing -------------------------------------------------------------------------------------
    def test_ground_storey_band(self):
        f = self.with_facts("f-bld-low", {"ground_windows": fact("band", **PHOTO), "wall": fact(
            {"material": "glass", "rgb": [64, 78, 90]}, **PHOTO)})
        rec = f.layouts["f-bld-low"]
        sw = street_wall(rec)
        L = sw["u"][1] - sw["u"][0]
        g = [e for e in sw["elements"] if e["type"] in FA.OPENINGS and storey_of(rec, e["v"][0]) == 0]
        self.assertEqual(len(g), 1)
        self.assertEqual(g[0]["type"], "window")
        self.assertGreaterEqual(g[0]["u"][1] - g[0]["u"][0], 0.7 * L)
        self.assertTrue(g[0]["frame"]["mullions"])
        self.assertLess(g[0]["v"][0] - rec["floors"]["z0"], 0.5)
        self.invariants(f)

    # ---- fail closed ---------------------------------------------------------------------------------------------------
    def test_bad_values_refused(self):
        bad = [("arches", {"kind": "gothic"}), ("arches", {"kind": "round", "floors": [-1]}),
               ("arches", {"kind": "round", "openings": "shops"}), ("arches", {"kind": "round", "top": 1}),
               ("arches", {"kind": "round", "colour": "red"}), ("arches", "round"),
               ("oriels", {"shape": "hexagon", "floors": [1]}), ("oriels", {"shape": "box"}),
               ("oriels", {"shape": "box", "floors": [0]}), ("oriels", {"shape": "box", "floors": [1], "depth": 3.0}),
               ("oriels", {"shape": "box", "floors": [1], "width_bays": 0}),
               ("oriels", {"shape": "box", "floors": [1], "bays": "random"}),
               ("oriels", {"shape": "box", "floors": [1], "depth": float("nan")}),
               ("oriels", {"shape": "box", "floors": [1], "wall": {"material": "wood"}}),
               ("balconies", {"kind": "slab", "shape": "oval"}), ("balconies", {"kind": "slab", "run": "yes"}),
               ("balconies", {"kind": "slab", "slab": "gold"}), ("balconies", {"kind": "slab", "bays": "doors"}),
               ("frame", "black"), ("frame", "Alu"), ("ground_windows", "punched"), ("ground_windows", True),
               ("zones", {"lower": {"floors": 1, "frame": "pink"}})]
        for name, v in bad:
            doc = obs_doc(self.frame, {"f-bld-tall": {name: fact(v, **PHOTO)}})
            with self.assertRaises(ValueError, msg=f"{name}={v!r}"):
                FA.load_observations(doc, self.frame)

    def test_check_layout_refuses_bad_shapes(self):
        f = self.with_facts("f-bld-tall", {"arches": fact({"kind": "round"}, **PHOTO), **self.oriel_facts()})
        rec = f.layouts["f-bld-tall"]
        cases = []
        bad = copy.deepcopy(rec)
        e = next(e for e in elements(bad, "window") if e.get("arch"))
        e["arch"]["rise"] = (e["u"][1] - e["u"][0])                            # more than half the width
        cases.append(bad)
        bad = copy.deepcopy(rec)
        next(e for e in elements(bad, "window") if e.get("arch"))["arch"]["rise"] = 0.0
        cases.append(bad)
        bad = copy.deepcopy(rec)
        next(e for e in elements(bad, "window") if e.get("arch"))["arch"]["trim"] = {"material": "solid_nope",
                                                                                      "h": 0.1, "out": 0.03}
        cases.append(bad)
        for key, val in (("shape", "blob"), ("material", "unobtainium"), ("depth", 5.0), ("windows", [[0.0, -1.0]]),
                         ("cap", "solid_nope")):
            bad = copy.deepcopy(rec)
            elements(bad, "oriel")[0][key] = val
            cases.append(bad)
        bad = copy.deepcopy(rec)
        o = elements(bad, "oriel")[0]
        o["windows"] = [[o["v"][0] - 1.0, o["v"][0] + 0.5]]                    # window outside the oriel
        cases.append(bad)
        for b_ in cases:
            with self.assertRaises(ValueError):
                FA.check_layout(b_)
        FA.check_layout(rec)

    def test_supplied_oriel_outside_the_wall_is_rejected(self):
        f = self.with_facts("f-bld-tall", self.oriel_facts())
        rec = json.loads(json.dumps(f.layouts["f-bld-tall"]))
        o = elements(rec, "oriel")[0]
        o["v"] = [o["v"][0], 40.0]                                              # above the roof
        o["windows"] = []
        g = T10.run_facades(self.rel, layouts={"f-bld-tall": rec})
        self.assertEqual(g.report["buildings"]["f-bld-tall"]["rejected"], 1)

    # ---- the build path ------------------------------------------------------------------------------------------------
    def test_build_with_new_facts_passes_the_package_check(self):
        (self.tmp / "route.json").write_text(json.dumps(T2.ROUTE))
        tex = T2.make_textures(self.tmp / "tex")
        d = copy.deepcopy(self.old)
        d["f-bld-tall"].update({"arches": fact({"kind": "round", "floors": [0, 1]}, **PHOTO),
                                **self.oriel_facts("round"),
                                "balconies": fact({"kind": "slab", "floors": [3], "run": True, "shape": "round"},
                                                  **PHOTO),
                                "frame": fact("dark_green", **PHOTO)})
        d["f-bld-low"].update({"ground_windows": fact("band", **PHOTO),
                               "arches": fact({"kind": "segmental"}, **PHOTO)})
        p = self.tmp / "obs.json"
        p.write_text(json.dumps(obs_doc(self.frame, d)))
        rep = B.build(self.rel, self.tmp / "out", self.tmp / "route.json", tex, log=lambda *a: None,
                      write_zip=False, facades="temperate_brick", facade_observations=str(p))
        self.assertEqual(rep["check"]["errors"], [])
        self.assertEqual(rep["facades"]["lane_clearance"]["hits"], [])
        self.assertGreater(rep["facades"]["summary"]["oriels"], 0)
        self.assertGreater(rep["facades"]["summary"]["arches"], 0)


if __name__ == "__main__":
    unittest.main()
