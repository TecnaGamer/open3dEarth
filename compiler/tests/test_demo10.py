"""DEMO-10 tests: generated facades (compiler/adapters/beamng/DESIGN.md 15). Synthetic fixtures only: the DEMO-2 street
plus a gabled house with a steep roof, a tall flat block sharing a party wall with a low neighbour, and a building
with a roof step. The edge check is independent of facade.py: every emitted element's extent is tested against the
RELEASED wall triangles of its building in 3D.

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_demo10.py
"""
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
from beamng import dae as D  # noqa: E402
from beamng import facade as FA  # noqa: E402
from beamng import facade_tex as FT  # noqa: E402
from beamng import level as LV  # noqa: E402
from beamng.release import Release  # noqa: E402
from compiler import product_formats as pf  # noqa: E402
from compiler.real import products_real  # noqa: E402
from compiler.tests import test_demo2 as T2  # noqa: E402

Z0 = 1.12


def _quads(quads):
    """[(4 corners CCW seen from outside)] -> (P, T)."""
    P, T = [], []
    for q in quads:
        b = len(P)
        P.extend(q)
        T += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
    return np.array(P, np.float64), np.array(T, np.int64)


def _merge(parts):
    P, T, o = [], [], 0
    for p, t in parts:
        P.append(p)
        T.append(t + o)
        o += len(p)
    return np.concatenate(P), np.concatenate(T)


def _polys(polys):
    """[(n corners CCW seen from outside)] -> fan triangulated (P, T)."""
    P, T = [], []
    for q in polys:
        b = len(P)
        P.extend(q)
        T += [(b, b + k, b + k + 1) for k in range(1, len(q) - 1)]
    return np.array(P, np.float64), np.array(T, np.int64)


def gable_house(x0=10.0, x1=20.0, y0=12.0, y1=20.0, eave=7.0, ridge=12.0):
    e, r, ym = Z0 + eave, Z0 + ridge, 0.5 * (y0 + y1)
    return _polys([
        [(x0, y0, Z0), (x1, y0, Z0), (x1, y0, e), (x0, y0, e)],                       # front (-y)
        [(x1, y1, Z0), (x0, y1, Z0), (x0, y1, e), (x1, y1, e)],                       # back (+y)
        [(x1, y0, Z0), (x1, y1, Z0), (x1, y1, e), (x1, ym, r), (x1, y0, e)],          # east gable (+x)
        [(x0, y1, Z0), (x0, y0, Z0), (x0, y0, e), (x0, ym, r), (x0, y1, e)],          # west gable (-x)
        [(x0, y0, e), (x1, y0, e), (x1, ym, r), (x0, ym, r)],                         # roof south slope
        [(x1, y1, e), (x0, y1, e), (x0, ym, r), (x1, ym, r)]])                        # roof north slope


def step_building(x0=70.0, xm=80.0, x1=90.0, y0=12.0, y1=24.0, hi=16.0, lo=8.0):
    H, L = Z0 + hi, Z0 + lo
    return _polys([
        [(x0, y0, Z0), (xm, y0, Z0), (xm, y0, H), (x0, y0, H)],
        [(xm, y0, Z0), (x1, y0, Z0), (x1, y0, L), (xm, y0, L)],
        [(x1, y1, Z0), (xm, y1, Z0), (xm, y1, L), (x1, y1, L)],
        [(xm, y1, Z0), (x0, y1, Z0), (x0, y1, H), (xm, y1, H)],
        [(x1, y0, Z0), (x1, y1, Z0), (x1, y1, L), (x1, y0, L)],
        [(x0, y1, Z0), (x0, y0, Z0), (x0, y0, H), (x0, y1, H)],
        [(xm, y0, L), (xm, y1, L), (xm, y1, H), (xm, y0, H)],                         # step wall (+x)
        [(x0, y0, H), (xm, y0, H), (xm, y1, H), (x0, y1, H)],
        [(xm, y0, L), (x1, y0, L), (x1, y1, L), (xm, y1, L)]])


BUILDINGS = {
    "f-bld-gable": (gable_house, [["roof_type", "slanted"]]),
    "f-bld-tall": (lambda: T2._box(30, 50, 12, 26, Z0, Z0 + 18.0), [["floors", 6], ["floors_kind", "INFERRED"],
                                                                    ["roof_type", "horizontal"],
                                                                    ["usage", "retail"]]),
    "f-bld-low": (lambda: T2._box(50, 62, 12, 26, Z0, Z0 + 8.0), [["roof_type", "horizontal"]]),
    "f-bld-step": (step_building, [["roof_type", "multiple horizontal"]]),
}


def make_release(d: Path):
    """The DEMO-2 street (road, footways, centreline, tree, marking) with the BUILDINGS above instead of its box."""
    d.mkdir(parents=True, exist_ok=True)
    T2.make_release(d / "base")
    base = pf.find_features(d / "base")[1]["features"]
    feats = [f for f in base if f["class"] != "building"]
    for f in feats:
        f["positions_q"] = np.asarray(f["positions_q"], np.int64).reshape(-1, 3)
        f["triangles"] = np.asarray(f["triangles"], np.int64).reshape(-1, 3)
    for fid, (mk, attrs) in BUILDINGS.items():
        P, T = mk()
        feats.append(T2._feature(fid, "building", P, T, attrs, [["nl.3dbag", fid]], "building"))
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


def released_walls(fid):
    P, T = BUILDINGS[fid][0]()
    C = P[T]
    n = np.cross(C[:, 1] - C[:, 0], C[:, 2] - C[:, 0])
    n = n / np.linalg.norm(n, axis=1)[:, None]
    return C[np.abs(n[:, 2]) < 1e-3], n[np.abs(n[:, 2]) < 1e-3]


def edge_violations(elements, tol=0.01, grid=9):
    """Independent F3 check: sample every element's extent on its wall plane; each sample must lie inside one of the
    RELEASED wall triangles of its building facing the same way (3D barycentric). -> list of offending elements."""
    bad = []
    cache = {}
    for fid, kind, u0, u1, v0, v1, w0, w1, o, r, n in elements:
        if fid not in cache:
            cache[fid] = released_walls(fid)
        C, N = cache[fid]
        sel = (N[:, :2] @ n > 0.999) & (np.abs((C[:, 0, :2] - o) @ n) < 0.02)
        Cs = C[sel]
        uu, vv = np.meshgrid(np.linspace(u0 + tol, u1 - tol, grid), np.linspace(v0 + tol, v1 - tol, grid))
        X = np.stack([o[0] + uu.ravel() * r[0], o[1] + uu.ravel() * r[1], vv.ravel()], axis=1)
        ok = np.zeros(len(X), bool)
        for a, b, c in Cs:
            v0_, v1_ = b - a, c - a
            w = X - a
            d00, d01, d11 = v0_ @ v0_, v0_ @ v1_, v1_ @ v1_
            d20, d21 = w @ v0_, w @ v1_
            den = d00 * d11 - d01 * d01
            s = (d11 * d20 - d01 * d21) / den
            t = (d00 * d21 - d01 * d20) / den
            ok |= (s >= -1e-6) & (t >= -1e-6) & (s + t <= 1 + 1e-6)
        if not ok.all():
            bad.append((fid, kind, round(u0, 2), round(u1, 2), round(v0, 2), round(v1, 2)))
    return bad


def run_facades(rel_dir, lane=None, s=None, layouts=None):
    rel = Release(rel_dir)
    fac = FA.Facades(rel, rel.features()["features"], LV.TextureSets(None), lane, s, log=lambda *a: None)
    for vm in rel.visual_meshes():
        if vm["class"] == "building":
            fac.take(vm, vm["T"])
    fac.generate(layouts)
    return fac


class Demo10(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="demo10_", dir=base))
        (cls.tmp / "route.json").write_text(json.dumps(T2.ROUTE))
        cls.tex = T2.make_textures(cls.tmp / "tex")
        cls.rel = make_release(cls.tmp / "rel")
        cls.rep = cls._build("on", facades="temperate_brick")
        cls.fac = run_facades(cls.rel)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    @classmethod
    def _build(cls, name, **kw):
        return B.build(cls.rel, cls.tmp / f"out_{name}", cls.tmp / "route.json", cls.tex, log=lambda *a: None,
                       write_zip=False, **kw)

    def _files(self, name):
        root = self.tmp / f"out_{name}"
        return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}

    def _nodes(self, name):
        pkg = self.tmp / f"out_{name}" / "package"
        out = []
        for f in sorted(pkg.rglob("*.dae")):
            out.extend(D.read_dae(f)["nodes"])
        return out

    # ---- package -----------------------------------------------------------------------------------------------------
    def test_package_passes_and_lane_clear(self):
        ck = self.rep["check"]
        self.assertEqual(ck["errors"], [])
        self.assertTrue(ck["route"]["pass"])
        self.assertTrue(ck["route"]["obstruction"]["pass"])
        self.assertTrue(self.rep["facades"]["lane_clearance"]["pass"])

    def test_default_path_untouched_and_byte_identical(self):
        self._build("off_a")
        with mock.patch.object(FA, "Facades", side_effect=AssertionError("facade code touched")):
            self._build("off_b")
        a, b = self._files("off_a"), self._files("off_b")
        self.assertEqual(a.keys(), b.keys())
        self.assertTrue(all(a[k] == b[k] for k in a))
        self.assertFalse(any("facade" in k and "textures" in k for k in a))

    def test_collision_identical(self):
        self._build("off_c")
        col = lambda n: sorted((nd["tris"].round(4).tobytes() for nd in self._nodes(n)
                                if nd["name"] == D.COLLISION_NODE))
        self.assertEqual(col("on"), col("off_c"))

    def test_deterministic(self):
        self._build("on2", facades="temperate_brick")
        a, b = self._files("on"), self._files("on2")
        self.assertEqual(a.keys(), b.keys())
        diff = [k for k in a if a[k] != b[k]]
        self.assertEqual(diff, [])

    def test_rung_recorded_per_building_and_labelled(self):
        rung = self.rep["walls_rung"]
        self.assertEqual(sorted(rung), sorted(BUILDINGS))
        self.assertEqual(set(rung.values()), {"generated"})
        info = self.rep["facades"]["buildings"]
        self.assertIn("INFERRED", info["f-bld-gable"]["family"]["source"])
        self.assertEqual(info["f-bld-tall"]["use"]["source"], "release attribute usage")
        self.assertIn("release attribute floors", info["f-bld-tall"]["floors"]["source"])
        self.assertEqual(info["f-bld-tall"]["floors"]["value"], 6)
        self.assertIn("INVENTED", self.rep["facades"]["appearance"])
        readme = (self.tmp / "out_on" / "README.md").read_text()
        self.assertIn("INVENTED APPEARANCE", readme)

    def test_photo_mesh_rung(self):
        d = self.tmp / "demo4"
        d.mkdir(exist_ok=True)
        PB, TB = T2._box(50, 62, 12, 26, Z0, Z0 + 8.0)
        (d / "b.glb").write_bytes(T2._glb([("b", [(PB, TB, 0)])], [{"name": "brick"}]))
        import hashlib
        sha = hashlib.sha256((d / "b.glb").read_bytes()).hexdigest()
        (d / "index.json").write_text(json.dumps({"frame_digest": T2.FD, "groups": [
            {"file": "b.glb", "sha256": sha, "usable": True, "feature_ids": ["f-bld-low"]}]}))
        rep = B.build(self.rel, self.tmp / "out_repl", self.tmp / "route.json", self.tex, d / "index.json",
                      log=lambda *a: None, write_zip=False, facades="temperate_brick")
        self.assertEqual(rep["walls_rung"]["f-bld-low"], "photo_mesh")
        self.assertEqual(rep["walls_rung"]["f-bld-tall"], "generated")
        self.assertNotIn("f-bld-low", rep["facades"]["buildings"])
        # the photo-mesh neighbour still blinds the party wall (released mass, F4)
        self.assertEqual(rep["facades"]["buildings"]["f-bld-tall"]["windows"],
                         self.rep["facades"]["buildings"]["f-bld-tall"]["windows"])

    # ---- F3: nothing crosses a wall or roof edge ---------------------------------------------------------------------
    def test_elements_never_cross_wall_or_roof_edges(self):
        el = self.fac.elements
        kinds = {e[1] for e in el}
        self.assertTrue({"windows", "doors", "shopfronts", "cornice", "plinth"} <= kinds, kinds)
        self.assertEqual(edge_violations(el), [])

    def test_edge_check_detects_a_placer_without_the_region_test(self):
        """Fail-first fixture: with the containment test switched off, windows run over the gable slopes, past the
        roof step and across the eave; the independent check must catch them."""
        with mock.patch.object(FA.Region, "rect_inside", lambda self, *a, **k: True):
            fac = run_facades(self.rel)
        bad = edge_violations(fac.elements)
        self.assertGreater(len(bad), 5)
        self.assertTrue({"f-bld-gable", "f-bld-step"} <= {b[0] for b in bad}, bad[:5])

    def test_gable_and_step_windows_fit(self):
        el = [e for e in self.fac.elements if e[1] in ("windows", "balconies")]
        gable = [e for e in el if e[0] == "f-bld-gable" and abs(e[10][0]) > 0.99]       # gable walls (+-x)
        self.assertTrue(gable)
        for e in gable:                     # below the rake: top must be under the roof line at both sides
            u0, u1, v1 = e[2], e[3], e[5]
            ym = 16.0
            for u in (u0, u1):
                y = e[8][1] + u * e[9][1]
                roof = Z0 + 7.0 + 5.0 * (1 - abs(y - ym) / 4.0)
                self.assertLess(v1, roof - FA.TOP_MARGIN + 1e-6 + 0.01)
        step_hi = [e for e in el if e[0] == "f-bld-step" and e[10][1] < -0.99 and e[5] > Z0 + 8.0]
        self.assertTrue(step_hi)
        self.assertTrue(all(e[8][0] + e[3] * e[9][0] <= 80.0 - FA.SIDE_MARGIN + 1e-6 for e in step_hi))

    def test_walls_kept_exactly_minus_openings(self):
        """F2 whole invariant: per building, emitted wall area + opening area == released vertical wall area."""
        for fid in BUILDINGS:
            C, _ = released_walls(fid)
            area = 0.5 * np.linalg.norm(np.cross(C[:, 1] - C[:, 0], C[:, 2] - C[:, 0]), axis=1).sum()
            wall, holes = self.fac.areas[fid]
            self.assertGreater(holes, 0.0, fid)
            self.assertAlmostEqual(wall + holes, area, delta=1e-6 * area, msg=fid)

    # ---- layout record (o3e-facade-layout@1) separate from the builder --------------------------------------------
    def test_layout_record_round_trip_drives_the_same_builder(self):
        """The builder reads only the record: a JSON round trip of the generated layouts rebuilds identical meshes
        (this is the path a photo-derived layout would take)."""
        doc = json.loads(json.dumps(self.fac.layouts))
        self.assertEqual(sorted(doc), sorted(BUILDINGS))
        fac2 = run_facades(self.rel, layouts=doc)
        a, b = dict(self.fac.out.arrays()), dict(fac2.out.arrays())
        self.assertEqual(sorted(a), sorted(b))
        for m in a:
            for x, y in zip(a[m], b[m]):
                np.testing.assert_array_equal(x, y)
        self.assertEqual(fac2.report["buildings"]["f-bld-tall"]["rung"], "layout record")
        lay = json.loads((self.tmp / "out_on" / "facade_layouts.json").read_text())
        self.assertEqual(lay["kind"], FA.LAYOUT_KIND + "-set")
        self.assertEqual([r["feature_id"] for r in lay["layouts"]], sorted(BUILDINGS))

    def test_record_format_and_depth_on_every_floor(self):
        for fid, rec in self.fac.layouts.items():
            self.assertEqual(rec["kind"], FA.LAYOUT_KIND)
            self.assertIn("INVENTED", rec["source"])
            self.assertIn(rec["wall_material"], FT.WALL_TYPES)
            for w in rec["walls"]:
                self.assertEqual(len(w["plane"]["n"]), 2)
                for e in w["elements"]:
                    self.assertIn(e["type"], FA.ELEMENT_TYPES)
                    self.assertGreater(e["depth"], 0.0)
                    for k, v in e.items():
                        if k == "material" or k in ("glass", "rail"):
                            self.assertIn(v, FT.CELLS)
                    if e["type"] in ("window", "balcony_door"):
                        self.assertEqual(e["frame"]["style"], "modelled")     # real depth on all floors
                        self.assertGreaterEqual(e["depth"], 0.12)
        tall = [e for w in self.fac.layouts["f-bld-tall"]["walls"] for e in w["elements"] if e["type"] == "window"]
        self.assertGreater(max(e["v"][0] for e in tall), Z0 + 12.0)      # upper floors present, modelled too

    def test_supplied_layout_cannot_cut_a_wall_open(self):
        rec = json.loads(json.dumps(self.fac.layouts["f-bld-gable"]))
        wall = next(w for w in rec["walls"] if abs(w["plane"]["n"][0]) > 0.99)     # a gable wall
        um = 0.5 * (wall["u"][0] + wall["u"][1])
        wall["elements"].append({"type": "window", "u": [um - 3.0, um + 3.0], "v": [Z0 + 9.0, Z0 + 12.5], "depth": 0.15,
                                 "frame": {"style": "painted"}, "glass": "glass_white_sash_0", "sill": None,
                                 "lintel": None})                         # crosses the gable rake
        fac = run_facades(self.rel, layouts={"f-bld-gable": rec})
        self.assertEqual(fac.report["buildings"]["f-bld-gable"]["rejected"], 1)
        self.assertEqual(edge_violations([e for e in fac.elements if e[0] == "f-bld-gable"]), [])
        C, _ = released_walls("f-bld-gable")
        area = 0.5 * np.linalg.norm(np.cross(C[:, 1] - C[:, 0], C[:, 2] - C[:, 0]), axis=1).sum()
        self.assertAlmostEqual(sum(fac.areas["f-bld-gable"]), area, delta=1e-6 * area)

    def test_malformed_layout_refused(self):
        rec = json.loads(json.dumps(self.fac.layouts["f-bld-low"]))
        rec["walls"][0]["elements"].append({"type": "gargoyle", "u": [0, 1], "v": [1, 2], "depth": 0.1})
        with self.assertRaises(ValueError):
            run_facades(self.rel, layouts={"f-bld-low": rec})
        with self.assertRaises(ValueError):
            run_facades(self.rel, layouts={"f-bld-low": dict(rec, kind="something-else")})

    # ---- F4: party walls stay blind below the neighbour's roof -------------------------------------------------------
    def test_party_wall_blind_below_neighbour(self):
        party = [e for e in self.fac.elements if e[0] == "f-bld-tall" and e[10][0] > 0.99]
        self.assertTrue(party, "windows expected above the low neighbour")
        self.assertTrue(all(e[4] > Z0 + 8.0 for e in party), [e[4] for e in party])
        self.assertFalse([e for e in self.fac.elements if e[0] == "f-bld-low" and e[10][0] < -0.99])

    def test_all_optional_elements_forced_on(self):
        """Every family with string courses, lintels, balconies and awnings everywhere: still no element across an
        edge (F3) and nothing on a party wall below the neighbour's roof (F4)."""
        fams = {k: dict(v, course=1.0, lintel=1.0, balcony=1.0, shop=1.0) for k, v in FA.FAMILIES.items()}
        with mock.patch.object(FA, "FAMILIES", fams):
            fac = run_facades(self.rel)
        kinds = {e[1] for e in fac.elements}
        self.assertTrue({"course", "balconies"} <= kinds, kinds)
        self.assertEqual(edge_violations(fac.elements), [])
        self.assertFalse([e for e in fac.elements if e[0] == "f-bld-low" and e[10][0] < -0.99])
        self.assertTrue(all(e[4] > Z0 + 8.0 for e in fac.elements if e[0] == "f-bld-tall" and e[10][0] > 0.99))

    # ---- floors, ground floor, balconies -----------------------------------------------------------------------------
    def test_floors_fit_height_and_shop_on_street(self):
        info = self.fac.report["buildings"]["f-bld-tall"]
        self.assertTrue(info["shopfronts"] >= 3)
        top = max(e[5] for e in self.fac.elements if e[0] == "f-bld-tall" and e[1] == "windows")
        self.assertLessEqual(top, Z0 + 18.0 - FA.TOP_MARGIN + 1e-6)
        shop = [e for e in self.fac.elements if e[1] == "shopfronts" and e[0] == "f-bld-tall"]
        self.assertTrue(all(e[10][1] < -0.99 for e in shop))                   # only on the street side (-y)

    def test_balconies_high_and_visual_only(self):
        bal = [e for e in self.fac.elements if e[1] == "balconies"]
        for e in bal:
            self.assertGreaterEqual(e[4], Z0 + FA.CLEAR_ABOVE_GROUND_M - 0.01)
        self.assertTrue(all(e[7] <= 1.25 for e in self.fac.elements))            # nothing protrudes > 1.25 m

    def test_lane_guard(self):
        lane = np.array([[0.0, 0.0, 1.0], [20.0, 0.0, 1.0]])
        g = FA.LaneGuard(lane, np.array([0.0, 20.0]), None)
        self.assertTrue(g.hits([[10.0, 0.5, 2.5]]))            # 0.5 m beside the lane, 1.5 m up
        self.assertFalse(g.hits([[10.0, 3.0, 2.5]]))           # 3 m beside
        self.assertFalse(g.hits([[10.0, 0.5, 4.0]]))           # above the envelope

    # ---- materials and textures ---------------------------------------------------------------------------------------
    def test_few_shared_materials_and_power_of_two_textures(self):
        mats = json.loads(next((self.tmp / "out_on" / "package").rglob("main.materials.json")).read_text())
        gen = [m for m in mats if m.startswith("o3e_v_gen_")]
        self.assertTrue(gen)
        self.assertLessEqual(len(gen), 2 + len(FT.WALL_TYPES))
        self.assertNotIn("o3e_v_facade_generic_wall", mats)
        from PIL import Image
        for p in (self.tmp / "out_on" / "package").rglob("textures/facade/*.png"):
            self.assertRegex(p.name, r"\.(color|data|normal)\.png$")
            with Image.open(p) as im:
                w, h = im.size
            self.assertEqual(w & (w - 1), 0)
            self.assertEqual(h & (h - 1), 0)
        st = self.fac.out.m
        self.assertIn(FA.MAT_ROOF, st)                       # the steep gable roof gets tiles

    def test_atlas_cells_inside_and_disjoint(self):
        boxes = list(FT.CELLS.values())
        for i, (x0, y0, x1, y1) in enumerate(boxes):
            self.assertTrue(0 <= x0 < x1 <= FT.ATLAS_PX and 0 <= y0 < y1 <= FT.ATLAS_PX)
            for (a0, b0, a1, b1) in boxes[i + 1:]:
                self.assertTrue(x1 <= a0 or a1 <= x0 or y1 <= b0 or b1 <= y0)

    def test_unknown_style_refused(self):
        with self.assertRaises(ValueError):
            self._build("bad", facades="no_such_style")


class Units(unittest.TestCase):
    def test_fit_floors(self):
        g, s, n, src = FA.fit_floors(18.0, 4.0, 3.1)
        self.assertAlmostEqual(g + n * s + FA.TOP_MARGIN, 18.0)
        self.assertTrue(2.6 <= s <= 4.2)
        g, s, n, src = FA.fit_floors(18.0, 4.0, 3.1, n_floors=5)
        self.assertEqual((n, src), (4, "release attribute floors"))
        g, s, n, src = FA.fit_floors(18.0, 4.0, 3.1, n_floors=12)      # implausible: refit
        self.assertEqual(src, "fitted to eave height")
        self.assertEqual(FA.fit_floors(3.5, 3.4, 3.0)[2], 0)

    def test_region_rect_inside_exact(self):
        # L-shaped region: lower right part only 2 m tall
        r = FA.Region([[(0, 0), (4, 0), (4, 6)], [(0, 0), (4, 6), (0, 6)], [(4, 0), (8, 0), (8, 2)],
                       [(4, 0), (8, 2), (4, 2)]])
        self.assertTrue(r.rect_inside(1, 3, 1, 5))
        self.assertTrue(r.rect_inside(3, 7, 0.5, 1.5))
        self.assertFalse(r.rect_inside(3, 5, 1, 3))           # crosses the step corner
        self.assertFalse(r.rect_inside(-0.1, 1, 1, 2))        # crosses the side edge
        self.assertEqual(r.top_runs(min_len=1.0)[0][2], 6.0)

    def test_wall_pieces_keep_released_vertices(self):
        P, T = T2._box(0, 10, 0, 5, 0.0, 6.0)
        C = P[T]
        fn = np.cross(C[:, 1] - C[:, 0], C[:, 2] - C[:, 0])
        segs = FA.wall_segments(C[np.abs(fn[:, 2]) < 1e-9])
        self.assertEqual(len(segs), 4)
        for sg in segs:
            for ti in range(len(sg.src)):
                A = FA._affine(sg, ti)
                X = np.c_[sg.tri2[ti], np.ones(3)] @ A.T
                np.testing.assert_allclose(X, sg.src[ti], atol=1e-9)
            self.assertTrue(np.allclose(np.cross(np.r_[sg.r, 0], [0, 0, 1])[:2], sg.n))


if __name__ == "__main__":
    unittest.main()
