"""FAC-FP tests: narrow brick rowhouses, stoops, shutters and bracketed cornices
(compiler/adapters/beamng/DESIGN.md 15.6). Synthetic fixtures only.

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_facfp.py
"""
import copy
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

from beamng import check as CK  # noqa: E402
from beamng import facade as FA  # noqa: E402
from beamng import facade_tex as FT  # noqa: E402
from beamng import level as LV  # noqa: E402
from beamng.release import Release  # noqa: E402
from compiler import product_formats as pf  # noqa: E402
from compiler.real import products_real  # noqa: E402
from compiler.tests import test_demo2 as T2  # noqa: E402
from compiler.tests import test_demo10 as T10  # noqa: E402
from compiler.tests.test_demo12 import fact, obs_doc  # noqa: E402

Z0 = T10.Z0
STYLE = "midatlantic_rowhouse"
# one merged footprint of a three-storey row and a two-storey row, each with its front on y = 12
ROWS = {"f-row-three": (10.0, 32.0, 10.2), "f-row-two": (36.0, 49.0, 7.4)}


def make_release(d: Path):
    d.mkdir(parents=True, exist_ok=True)
    T2.make_release(d / "base")
    feats = [f for f in pf.find_features(d / "base")[1]["features"] if f["class"] != "building"]
    for f in feats:
        f["positions_q"] = np.asarray(f["positions_q"], np.int64).reshape(-1, 3)
        f["triangles"] = np.asarray(f["triangles"], np.int64).reshape(-1, 3)
    for fid, (x0, x1, h) in ROWS.items():
        P, T = T2._box(x0, x1, 12, 22, Z0, Z0 + h)
        feats.append(T2._feature(fid, "building", P, T, [["roof_type", "horizontal"]], [["nl.3dbag", fid]],
                                 "building"))
    P, T = T2._grid(0, 60, 8, 12, Z0)                                                       # a footway at the doors
    feats.append(T2._feature("f-row-way", "footway", P, T, [], [["nl.test", "way"]], "footway"))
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


def run(rel_dir, style=STYLE, observations=None, lane=None, s=None, layouts=None):
    rel = Release(rel_dir)
    fac = FA.Facades(rel, rel.features()["features"], LV.TextureSets(None), lane, s, style, log=lambda *a: None,
                     observations=observations)
    for vm in rel.visual_meshes():
        if vm["class"] == "building":
            fac.take(vm, vm["T"])
    fac.generate(layouts)
    return fac


def O(v):
    return fact(v, "OPEN", "seen (test)")


def elements(fac, *types, fid=None):
    return [e for f, rec in fac.layouts.items() if fid in (None, f)
            for w in rec["walls"] for e in w["elements"] if e["type"] in types]


def front(fac, fid):
    return next(w for w in fac.layouts[fid]["walls"] if w["plane"]["n"][1] < -0.99)


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="facfp_", dir=base))
        cls.rel = make_release(cls.tmp / "rel")
        cls.frame = Release(cls.rel).frame_digest
        # FELLS-4: the row style splits a footprint into houses only on evidence (a houses fact)
        cls.houses = obs_doc(cls.frame, {f: {"houses": O({"vary": True})} for f in ROWS})
        cls.row = run(cls.rel, observations=cls.houses)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def obs(self, facts, style="temperate_brick", **kw):
        return run(self.rel, style, obs_doc(self.frame, {f: dict(facts) for f in ROWS}), **kw)


class Rowhouses(Base):
    def test_row_is_split_into_narrow_houses_with_their_own_walls(self):
        for fid, (x0, x1, _) in ROWS.items():
            spans = front(self.row, fid)["spans"]
            widths = [s["u"][1] - s["u"][0] for s in spans]
            self.assertGreaterEqual(len(spans), 2)
            self.assertTrue(all(3.0 <= w <= 6.0 for w in widths), widths)
            self.assertAlmostEqual(sum(widths), x1 - x0, places=2)
            self.assertTrue(all(a["material"] != b["material"] for a, b in zip(spans, spans[1:])))
        used = {s["material"] for f in ROWS for s in front(self.row, f)["spans"]}
        self.assertGreaterEqual(len(used), 3)
        self.assertTrue({"o3e_v_gen_wall_" + m for m in used} <= set(self.row.out.m))

    def test_row_parts_present_and_cornices_differ(self):
        for t in ("window", "door", "stoop", "shutter", "cornice"):
            self.assertTrue(elements(self.row, t), t)
        cor = [e for e in front(self.row, "f-row-three")["elements"] if e["type"] == "cornice"]
        self.assertGreaterEqual(len({(round(e["v"][0], 2), round(e["v"][1], 2)) for e in cor}), 3)
        windows = [e for e in front(self.row, "f-row-three")["elements"] if e["type"] == "window"
                   and e["v"][0] > Z0 + 4]
        self.assertTrue(all((e["v"][1] - e["v"][0]) / (e["u"][1] - e["u"][0]) > 1.5 for e in windows))   # tall sashes
        self.assertTrue(all(e["lintel"] and e["sill"] for e in windows))
        self.assertGreater(self.row.report["summary"]["stoops"], 0)
        self.assertGreater(self.row.report["summary"]["shutters"], 0)

    def test_stoop_climbs_to_its_door(self):
        doors = elements(self.row, "door")
        for s in elements(self.row, "stoop"):
            d = next(d for d in doors if s["u"][0] < d["u"][0] and d["u"][1] < s["u"][1]
                     and abs(d["v"][0] - s["v"][1]) < 1e-3)
            self.assertGreater(d["v"][0], Z0 + 0.1)
            self.assertIsNone(d["step"])
            self.assertLessEqual((s["v"][1] - s["v"][0]) / s["steps"], FA.STOOP_MAX_RISER + 0.01)

    def test_openings_and_walls_hold_the_old_invariants(self):
        for fid, (x0, x1, h) in ROWS.items():
            wall_m2, open_m2 = self.row.areas[fid]
            self.assertAlmostEqual(wall_m2 + open_m2, 2 * ((x1 - x0) + 10.0) * h, delta=0.05)     # F2
        for fid, kind, u0, u1, v0, v1, w0, w1, o, r, n in self.row.elements:                      # F3
            x0, x1, h = ROWS[fid]
            ends = [o + u0 * r, o + u1 * r]
            for p in ends:
                self.assertTrue(x0 - 0.7 <= p[0] <= x1 + 0.7 and 11.3 <= p[1] <= 22.7)
            self.assertLessEqual(v1, Z0 + h + 1e-6, (fid, kind))
        for fid in ROWS:
            els = front(self.row, fid)["elements"]
            holes = [e for e in els if e["type"] in FA.OPENINGS]
            for s in (e for e in els if e["type"] in ("shutter", "cornice")):
                for h_ in holes:
                    self.assertFalse(min(s["u"][1], h_["u"][1]) - max(s["u"][0], h_["u"][0]) > 1e-3 and
                                     min(s["v"][1], h_["v"][1]) - max(s["v"][0], h_["v"][0]) > 1e-3, (s, h_))

    def test_deterministic_and_records_rebuild_the_same_mesh(self):
        again = run(self.rel, observations=self.houses)
        self.assertEqual(json.dumps(again.layouts, sort_keys=True), json.dumps(self.row.layouts, sort_keys=True))
        sup = run(self.rel, layouts=json.loads(json.dumps(self.row.layouts)))
        self.assertEqual(sup.out.tris(), self.row.out.tris())
        self.assertTrue(all(sup.report["buildings"][f]["rejected"] == 0 for f in ROWS))

    def test_atlas_extras_only_when_used(self):
        self.assertTrue(np.array_equal(FT.detail_atlas()[0], FT.detail_atlas(False)[0]))
        for name in FT.EXTRA_CELLS:
            x0, y0, x1, y1 = FT.CELLS[name]
            self.assertEqual(FT.detail_atlas()[0][y0:y1, x0:x1].max(), 0)
            self.assertGreater(FT.detail_atlas(True)[0][y0:y1, x0:x1].max(), 0)
        old = run(self.rel, "temperate_brick")
        self.assertFalse(FA.Facades._uses_extra_cells(old.layouts))
        self.assertTrue(FA.Facades._uses_extra_cells(self.row.layouts))

    def test_old_styles_have_none_of_it(self):
        for style in ("temperate_brick", "rendered"):
            old = run(self.rel, style)
            self.assertFalse(elements(old, "stoop", "shutter", "cornice"))
            self.assertFalse(any("spans" in w for r in old.layouts.values() for w in r["walls"]))
            self.assertNotIn("stoops", old.report["summary"])
        for st in ("temperate_brick", "rendered"):
            self.assertFalse(set(FT.STYLE_WALL_TYPES) & {k for w in FA.STYLE_SETS[st]["walls"].values() for k in w})
        for name, (kind, col, _, _) in FT.STYLE_WALL_TYPES.items():
            self.assertNotEqual(FA.nearest_wall(col, kind), name)             # old palette snapping unchanged
            self.assertEqual(FA.nearest_wall(col, kind, tuple(FT.STYLE_WALL_TYPES)), name)


class Facts(Base):
    """The same parts as observed facts, under a style set that draws none of them."""

    def test_stoop_shutters_cornice_lintels_transom(self):
        fac = self.obs({"stoop": O({"steps": 3, "material": "brick", "rail": True}),
                        "shutters": O({"kind": "panel", "colour": "red", "floors": [1]}),
                        "cornice": O({"kind": "bracketed", "colour": "cream"}), "lintels": O("brownstone"),
                        "door_transom": O(True), "shop": O(False)})
        st = elements(fac, "stoop")
        self.assertTrue(st)
        self.assertEqual({(e["material"], e["rail"]) for e in st}, {("solid_brick_lintel", "solid_metal_dark")})
        sh = elements(fac, "shutter")
        self.assertTrue(sh)
        self.assertEqual({(e["style"], e["material"]) for e in sh}, {("panel", "solid_paint_red")})
        self.assertEqual({e["material"] for e in elements(fac, "cornice")}, {"solid_frame_cream"})
        lint = {e["lintel"]["material"] for e in elements(fac, "window") if e["lintel"]}
        self.assertEqual(lint, {"solid_sandstone_red"})
        self.assertTrue(all("transom" in d for d in elements(fac, "door")))

    def test_houses_fact_with_colours(self):
        fac = self.obs({"houses": O({"width_m": 4.4, "bays": 2, "colours": [{"rgb": [226, 222, 212]},
                                                                           {"rgb": [150, 62, 42],
                                                                            "material": "brick"}]})})
        spans = front(fac, "f-row-three")["spans"]
        self.assertEqual(len(spans), 5)
        self.assertEqual([s["material"] for s in spans[:3]], ["render_white", "brick_red", "render_white"])

    def test_none_values_remove_them_from_the_row_style(self):
        fac = self.obs({"stoop": O({"steps": 0}), "shutters": O({"kind": "none"}), "cornice": O({"kind": "none"})},
                       STYLE)
        self.assertFalse(elements(fac, "stoop", "shutter", "cornice"))
        for fid in ROWS:
            self.assertFalse([e for e in front(fac, fid)["elements"] if e.get("role") == "cornice"])

    def test_observed_wall_wins_over_house_variation(self):
        fac = self.obs({"wall": O({"rgb": [150, 62, 42], "material": "brick"}), "houses": O({"vary": True})}, STYLE)
        self.assertEqual({s["material"] for f in ROWS for s in front(fac, f)["spans"]}, {"brick_red"})

    def test_bad_values_refused(self):
        bad = {"houses": [{}, {"width_m": 1.0}, {"bays": 9}, {"colours": []}, {"x": 1}, True],
               "stoop": [True, {}, {"steps": 7}, {"steps": 2, "material": "gold"}, {"steps": 2.5}],
               "cornice": ["bracketed", {}, {"kind": "x"}, {"kind": "plain", "colour": "pink"}],
               "shutters": [True, {}, {"kind": "louvred", "floors": []}, {"kind": "louvred", "extra": 1}],
               "lintels": ["gold", True, {}], "door_transom": [1, "yes"]}
        for name, values in bad.items():
            for v in values:
                with self.subTest(name=name, value=v), self.assertRaises(ValueError):
                    self.obs({name: O(v)})

    def test_bad_records_refused(self):
        rec = self.row.layouts["f-row-three"]

        def spoil(t, **change):
            r = copy.deepcopy(next(r for r in self.row.layouts.values()
                                   if any(e["type"] == t for w in r["walls"] for e in w["elements"])))
            e = next(e for w in r["walls"] for e in w["elements"] if e["type"] == t)
            e.update(change)
            return r
        bad = [spoil("stoop", steps=0), spoil("stoop", steps=2.0), spoil("stoop", rail="x"), spoil("stoop", extra=1),
               spoil("stoop", v=[Z0, Z0 + 3.0]), spoil("shutter", depth=0.5), spoil("shutter", style="x"),
               spoil("cornice", depth=1.5), spoil("cornice", brackets={"spacing": 0.0, "width": 0.1}),
               spoil("door", transom={"h": 5.0, "material": "solid_slab", "glass": "bare_dark"})]
        r = copy.deepcopy(rec)
        next(w for w in r["walls"] if "spans" in w)["spans"][0]["material"] = "gold"
        bad.append(r)
        r = copy.deepcopy(rec)
        next(w for w in r["walls"] if "spans" in w)["spans"].reverse()
        bad.append(r)
        for i, r in enumerate(bad):
            with self.subTest(i=i), self.assertRaises(ValueError):
                FA.check_layout(r)


class Placement(Base):
    def lane(self, y):
        L = np.array([[0.0, y, Z0], [60.0, y, Z0]])
        return L, np.array([0.0, 60.0])

    def plan_pts(self, fac, types):
        out = []
        for fid, kind, u0, u1, v0, v1, w0, w1, o, r, n in fac.elements:
            if kind in types:
                out += [o + u * r + w * n for u in (u0, u1) for w in (w0, w1)]
        return np.array(out)

    def test_steps_stay_out_of_the_lane_even_below_the_overhead_envelope(self):
        free = run(self.rel, observations=self.houses)
        self.assertTrue(elements(free, "stoop"))
        lane, s = self.lane(10.6)                       # envelope edge (1.1 + 0.15 m) at y = 11.85, wall at y = 12
        fac = run(self.rel, lane=lane, s=s, observations=self.houses)
        self.assertFalse(elements(fac, "stoop"))
        self.assertGreater(fac.report["skipped"]["stoop_lane"], 0)
        self.assertTrue(elements(fac, "door"))          # the doors stay, at ground level, with no step into it
        self.assertTrue(all(d["v"][0] < Z0 + 0.05 for d in elements(fac, "door")))

    def test_steps_stay_off_the_road_surface(self):
        rel = Release(self.rel)
        fac = FA.Facades(rel, rel.features()["features"], LV.TextureSets(None), style_set=STYLE, log=lambda *a: None,
                         observations=self.houses)
        y = 11.6                                        # a road surface 0.4 m in front of the front walls
        q = np.array([[0, 0, Z0], [60, 0, Z0], [60, y, Z0], [0, y, Z0]], float)
        fac.road = CK.Ground(q[[[0, 1, 2], [0, 2, 3]]])
        for vm in rel.visual_meshes():
            if vm["class"] == "building":
                fac.take(vm, vm["T"])
        fac.generate()
        for p in self.plan_pts(fac, ("stoops", "stoop")):
            self.assertGreater(p[1], y)
        self.assertGreater(fac.report["skipped"]["stoop_road"], 0)

    def test_supplied_stoop_goes_through_the_same_decision(self):
        recs = json.loads(json.dumps(self.row.layouts))
        lane, s = self.lane(10.6)
        fac = run(self.rel, lane=lane, s=s, layouts=recs)
        self.assertEqual(len(self.plan_pts(fac, ("stoop",))), 0)
        self.assertGreater(sum(fac.report["buildings"][f]["rejected"] for f in ROWS), 0)
        r = json.loads(json.dumps(self.row.layouts))    # a "stoop" hung in the air is not a stoop
        for rec in r.values():
            for w in rec["walls"]:
                for e in w["elements"]:
                    if e["type"] == "stoop":
                        e["v"] = [e["v"][0] + 4.0, e["v"][1] + 4.0]
        fac = run(self.rel, layouts=r)
        self.assertEqual(len(self.plan_pts(fac, ("stoop",))), 0)

    def test_facade_geometry_clear_of_the_lane(self):
        lane, s = self.lane(9.5)
        fac = run(self.rel, lane=lane, s=s, observations=self.houses)
        X = np.concatenate([P[T] for _, (P, T, N, UV) in fac.out.arrays()])
        env = CK.LaneEnvelope(lane, s, fac.ground)
        self.assertFalse(env.any_hit(X))


if __name__ == "__main__":
    unittest.main()
