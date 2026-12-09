"""ROAD-1 tests: the opt-in road look of the BeamNG adapter (docs/ROAD_LOOK.md, DESIGN.md 21). Synthetic fixtures
only (the DEMO-2 street release: a 10 m road at z 1.0 between footways at z 1.12, so the release HAS a 12 cm step).

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_road1.py
"""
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
from beamng import check as CK  # noqa: E402
from beamng import level as LV  # noqa: E402
from beamng import road as RL  # noqa: E402
from beamng import route as RT  # noqa: E402
from beamng.release import Release  # noqa: E402
from compiler.tests import test_demo2 as T2  # noqa: E402

ARROW = [(0.0, 0.0), (3.0, 0.0), (3.0, -0.3), (4.0, 0.15), (3.0, 0.6), (3.0, 0.3), (0.0, 0.3)]   # 7-point glyph


def _add_symbol(rel_dir: Path, xy0=(20.0, -1.6), z=1.0):
    """Append one closed arrow outline (geometry_kind symbol) to the fixture's markings.json."""
    doc = json.loads((rel_dir / "markings.json").read_text())
    pts = np.array([(xy0[0] + x, xy0[1] + y - 0.15, z) for x, y in ARROW + ARROW[:1]])
    q = T2.FRAME.local_to_ecef_q(pts) - np.array(T2.FRAME.origin_q)
    doc["markings"].append({"marking_id": "mk-arrow", "colour_class": "white", "geometry_kind": "symbol",
                            "pieces": [{"closed": True, "runs_q": [[int(v) for v in q.ravel()]]}]})
    (rel_dir / "markings.json").write_text(json.dumps(doc))


def _edge(parts, style):
    """Split the kerb + gutter atlas material into (kerb triangles, gutter triangles) by their atlas v rows."""
    names = [k for k in parts if k.startswith(f"o3e_v_road_edge_{style}_")]
    assert len(names) == 1, names
    P, T, _, UV = parts[names[0]]
    v = UV[T][:, :, 1].mean(axis=1)
    kerb = v <= RL.ATLAS_V["kerb"][1] + 1e-9
    gut = (v >= RL.ATLAS_V["gutter"][0] - 1e-9) & (v <= RL.ATLAS_V["gutter"][1] + 1e-9)
    assert (kerb | gut).all()
    return names[0], P[T[kerb]], P[T[gut]]


def _files(out: Path) -> dict:
    root = out / "package"
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


class Road1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="road1_", dir=base))
        (cls.tmp / "route.json").write_text(json.dumps(T2.ROUTE))
        cls.tex = T2.make_textures(cls.tmp / "tex")
        cls.rel = T2.make_release(cls.tmp / "rel")
        _add_symbol(cls.rel)
        cls.rel_step = T2.make_release(cls.tmp / "rel_step", step=True)    # two road features: a seam at x = 70
        q = lambda *a: None
        with mock.patch.object(RL, "RoadLook", side_effect=AssertionError("road.py called without the flag")), \
                mock.patch.object(RL, "readme_lines", side_effect=AssertionError("road.py called without the flag")):
            cls.off = B.build(cls.rel, cls.tmp / "off", cls.tmp / "route.json", cls.tex, log=q, write_zip=False)
        cls.on = B.build(cls.rel, cls.tmp / "on", cls.tmp / "route.json", cls.tex, log=q, write_zip=False,
                         road_look="auto")
        cls.on2 = B.build(cls.rel, cls.tmp / "on2", cls.tmp / "route.json", cls.tex, log=q, write_zip=False,
                          road_look="auto")
        cls.rl, cls.parts = cls._direct(cls.rel)
        cls.rl_step, cls.parts_step = cls._direct(cls.rel_step)

    @classmethod
    def _direct(cls, rel_dir):
        """RoadLook and its strips on a fixture release, for geometric checks."""
        r = Release(rel_dir)
        feats = r.features()
        rt = RT.resolve(RT.load_spec(cls.tmp / "route.json"), RT.centerlines(feats["features"], r.frame))
        rl = RL.RoadLook(r, LV.TextureSets(cls.tex), rt["lane"], r.instance_feature_ids(), "auto", False,
                         log=lambda *a: None)
        V, T, phys, fid = r.collision_soup()
        return rl, rl.strips(CK.Ground(V[T]))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # ---- without the flag: nothing changes -------------------------------------------------------------------------
    def test_off_has_no_road_look(self):
        self.assertNotIn("road_look", self.off)
        files = _files(self.tmp / "off")
        self.assertFalse(any("/textures/road/" in k for k in files))
        mats = json.loads(next(v for k, v in files.items() if k.endswith("main.materials.json")))
        self.assertFalse(any(k.startswith("o3e_v_road_") for k in mats))
        # the arrow symbol is ignored by the default path exactly as before
        self.assertNotIn("obstruction", self.off["check"]["route"])

    # ---- with the flag --------------------------------------------------------------------------------------------
    def test_package_passes_with_obstruction_gate(self):
        rep = self.on["check"]
        self.assertTrue(rep["references_ok"], rep.get("errors"))
        self.assertIn("obstruction", rep["route"])
        self.assertTrue(rep["route"]["obstruction"]["pass"])
        self.assertTrue(rep["pass"])
        # collision untouched: the route floor report is identical with and without the flag
        for a, b in zip(self.off["check"]["route"]["lines"], rep["route"]["lines"]):
            self.assertEqual(a, b)
        self.assertEqual(self.off["tiles"]["collision_tris"], self.on["tiles"]["collision_tris"])

    def test_deterministic(self):
        a, b = _files(self.tmp / "on"), _files(self.tmp / "on2")
        self.assertEqual(sorted(a), sorted(b))
        for k in a:
            self.assertEqual(a[k], b[k], k)

    def test_style_from_country_and_unknown_style_refuses(self):
        class R:
            markings = {"lane_tables": [{"country": "US"}, {"country": "US"}, {"country": "NL"}]}
        self.assertEqual(RL.resolve_style(R, "auto")[0], "concrete_curb_gutter")
        self.assertEqual(RL.resolve_style(R, "granite_curb"), ("granite_curb", "flag"))
        R.markings = {}
        self.assertEqual(RL.resolve_style(R, None)[0], RL.DEFAULT_STYLE)
        with self.assertRaises(ValueError):
            RL.resolve_style(R, "cobbles_of_atlantis")
        out = self.tmp / "bad"
        with self.assertRaises(ValueError):
            B.build(self.rel, out, self.tmp / "route.json", self.tex, log=lambda *a: None, write_zip=False,
                    road_look="cobbles_of_atlantis")
        self.assertFalse((out / "package").exists())

    def test_kerb_outside_gutter_inside_face_at_step(self):
        st = self.on["road_look"]["strips"]
        # both road edges (y = +-5) are kerbs over the whole 300 m except where they end
        self.assertGreater(st["kerb_m"], 2 * 290)
        self.assertGreater(st["gutter_m"], 2 * 290)
        self.assertGreater(st["face_m"], 2 * 290)          # the fixture has a 12 cm step: the face fills it
        name, C, Cg = _edge(self.parts, self.rl.style_name)
        self.assertEqual(name, f"o3e_v_road_edge_{self.rl.style_name}_asphalt")      # ONE material: kerb + gutter
        n = np.cross(C[:, 1] - C[:, 0], C[:, 2] - C[:, 0])
        flat = n[:, 2] > 0.5 * np.linalg.norm(n, axis=1)
        vert = np.abs(n[:, 2]) < 1e-6 * np.linalg.norm(n, axis=1)
        self.assertEqual(int((~flat & ~vert).sum()), 0)
        Kf = C[flat].reshape(-1, 3)
        top_w = RL.STYLES[self.rl.style_name]["kerb"]["top_w"]
        tol = 1e-3                                         # the fixture frame round trip moves points by microns
        self.assertTrue(np.all((np.abs(Kf[:, 1]) >= 5 - tol) & (np.abs(Kf[:, 1]) <= 5 + top_w + tol)))
        np.testing.assert_allclose(Kf[:, 2], 1.12 + RL.LIFT_KERB_M, atol=tol)       # on the footway floor
        Kv = C[vert].reshape(-1, 3)
        np.testing.assert_allclose(np.abs(Kv[:, 1]), 5.0, atol=tol)
        self.assertAlmostEqual(float(Kv[:, 2].min()), 1.0, delta=tol)
        self.assertAlmostEqual(float(Kv[:, 2].max()), 1.12 + RL.LIFT_KERB_M, delta=tol)
        # the face looks at the road
        nv = n[vert][:, 1] * -np.sign(C[vert][:, 0, 1])
        self.assertTrue(np.all(nv > 0))
        G = Cg.reshape(-1, 3)
        w = RL.STYLES[self.rl.style_name]["gutter"]["w"]
        self.assertTrue(np.all((np.abs(G[:, 1]) <= 5 + tol) & (np.abs(G[:, 1]) >= 5 - w - tol)))
        np.testing.assert_allclose(G[:, 2], 1.0 + RL.LIFT_GUTTER_M, atol=tol)       # on the road floor
        self.assertTrue(np.all(np.cross(Cg[:, 1] - Cg[:, 0], Cg[:, 2] - Cg[:, 0])[:, 2] > 0))

    def test_no_kerb_at_road_seam_or_slice_edge(self):
        for parts in (self.parts, self.parts_step):
            _, K, G = _edge(parts, self.rl_step.style_name)
            C = np.concatenate([K, G]).reshape(-1, 3)
            self.assertFalse((np.abs(C[:, 1]) < 4.0).any())     # nothing crosses the carriageway
        e = self.rl_step.report["edges_m"]
        self.assertGreater(e.get("seam_between_road_features", 0), 9.0)     # the x = 70 step between two features
        self.assertGreater(e.get("no_surface", 0), 19.0)                     # the slice ends at x = +-150

    def test_flush_edge_has_no_face(self):
        X = np.array([[0.0, 0.0, 1.0], [1.0, 0.0, 1.0], [2.0, 0.0, 1.0]])
        nv, s = RL.right_normals(X)
        zb = np.full(3, 1.0)
        self.assertIsNone(RL.RoadLook._face(X, nv, zb, zb + 0.002, np.full(3, 0.002), s))
        self.assertIsNotNone(RL.RoadLook._face(X, nv, zb, zb + 0.10, np.full(3, 0.10), s))
        self.assertIsNone(RL.RoadLook._face(X, nv, zb, zb + 0.5, np.full(3, 0.5), s))     # a wall, not a kerb

    def test_paving_angle_follows_kerb_or_long_axis(self):
        rl = RL.RoadLook.__new__(RL.RoadLook)
        a = math.radians(30.0)
        d = np.array([math.cos(a), math.sin(a), 0.0])
        P0 = np.array([d * k for k in range(5)])
        rl.edges = {"P0": P0, "P1": P0 + d, "fid": np.array(["f1"] * 5, dtype=object)}
        long = np.array([[[0, 0, 0], [10, 0, 0], [10, 1, 0]], [[0, 0, 0], [10, 1, 0], [0, 1, 0]]], np.float64)
        b = math.radians(120.0)
        Rz = np.array([[math.cos(b), -math.sin(b), 0], [math.sin(b), math.cos(b), 0], [0, 0, 1]])
        sq = np.array([[[0, 0, 0], [3, 0, 0], [3, 3, 0]], [[0, 0, 0], [3, 3, 0], [0, 3, 0]]], np.float64)
        ang = rl._paving_angles({"f1": [sq], "f2": [long @ Rz.T], "f3": [sq]})
        self.assertAlmostEqual(math.degrees(ang["f1"]), 30.0, places=3)
        self.assertAlmostEqual(math.degrees(ang["f2"]) % 180, 120.0, places=3)
        self.assertNotIn("f3", ang)                        # square, no kerb: world axes as before
        rl.paving_angle = ang
        uv = rl.paving_uv("f1", {"set": "paving_block", "repeat": (2.0, 2.0)}, P0, None)
        np.testing.assert_allclose(uv[:, 1], 0.0, atol=1e-5)   # u runs along the kerb (angle stored to 1e-6 rad)
        self.assertIsNone(rl.paving_uv("f1", {"set": "asphalt", "repeat": (2.0, 2.0)}, P0, None))
        # the fixture's footways run along x: the angle is 0 (mod 180)
        for f in ("f-foot-0", "f-foot-1"):
            self.assertAlmostEqual(math.sin(self.rl.paving_angle[f]), 0.0, places=6)

    def test_arrow_triangulated_and_bad_outline_refused(self):
        P = np.array([(x, y, 0.0) for x, y in ARROW])
        T = RL.triangulate(P)
        self.assertEqual(len(T), len(ARROW) - 2)
        cr = lambda u, v: u[..., 0] * v[..., 1] - u[..., 1] * v[..., 0]
        area = sum(0.5 * abs(cr(P[b, :2] - P[a, :2], P[c, :2] - P[a, :2])) for a, b, c in T)
        x, y = P[:, 0], P[:, 1]
        self.assertAlmostEqual(area, 0.5 * abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))), places=9)
        Cc = P[T]
        self.assertTrue(np.all(cr(Cc[:, 1, :2] - Cc[:, 0, :2], Cc[:, 2, :2] - Cc[:, 0, :2]) > 0))
        with self.assertRaises(ValueError):
            RL.triangulate([(0, 0, 0), (1, 1, 0), (1, 0, 0), (0, 1, 0)])            # bow tie
        with self.assertRaises(ValueError):
            RL.triangulate([(0, 0, 0), (1, 0, 0), (float("nan"), 1, 0)])
        with self.assertRaises(ValueError):
            RL.triangulate([(0, 0, 0), (1, 0, 0), (2, 0, 0)])
        sy = self.on["road_look"]["symbols"]
        self.assertEqual(sy["drawn"], 1)
        self.assertLess(sy["nearest_to_route_lane_m"], 1.0)   # the fixture arrow lies on the lane

    def test_textures_power_of_two_and_gutter_meets_road(self):
        from PIL import Image
        lvl = next((self.tmp / "on" / "package" / "levels").iterdir())
        d = lvl / "art/o3e/textures/road"
        names = sorted(p.name for p in d.iterdir())
        base = f"o3e_v_road_edge_{self.rl.style_name}_asphalt"
        self.assertEqual(sorted({n.split("_b.")[0].split("_r.")[0].split("_nm.")[0].split("_ao.")[0] for n in names}),
                         [base])
        for n in names:
            w, h = Image.open(d / n).size
            self.assertEqual(w & (w - 1), 0, n)
            self.assertEqual(h & (h - 1), 0, n)
        a = np.asarray(Image.open(d / f"{base}_b.color.png").convert("RGB"), np.float64)
        q = a.shape[0] // 4                               # image rows top -> bottom: v 1 -> 0 (ATLAS_V quarters)
        g, k = a[q:2 * q], a[3 * q:]
        # gutter: its inner edge (and the padding above it) is exactly the road set (fixture asphalt: flat 90 grey)
        np.testing.assert_allclose(a[:q + 1], 90.0, atol=1.0)
        self.assertLess(g[-1].mean(), 80.0)               # darker at the kerb
        col = k.mean(axis=(0, 2))
        self.assertLess(col.min(), 0.7 * np.median(col))  # joints between stones
        mats = json.loads((lvl / "art/o3e/main.materials.json").read_text())
        for n, m in mats.items():
            if n.startswith("o3e_v_road_"):
                self.assertIn("baseColorMap", m["Stages"][0])
                self.assertIn("normalMap", m["Stages"][0])
                self.assertNotIn("groundType", m)          # visual only

    def test_every_style_makes_its_maps(self):
        tex = LV.TextureSets(self.tex)                     # no kerb_stone / concrete sets: procedural fallbacks
        for style, st in sorted(RL.STYLES.items()):
            k = RL.kerb_maps(tex, {**st["kerb"], "kind": "kerb", "stone": st["kerb"]["kind"]}, "k_" + style)
            g = st["gutter"]
            if g["kind"] == "pan":
                m = RL.pan_maps(tex, {**g, "kind": "pan", "u_m": g["joint_m"]}, "p_" + style)
            else:
                m = RL.grime_maps(tex, {**g, "kind": "grime", "set": "asphalt", "u_m": 2.0}, "g_" + style, True)
            for maps in (k, m):
                self.assertIn("procedural", maps["_source"] + k["_source"])
                c = maps["baseColorMap"][0]
                self.assertEqual(c.ndim, 3)
                self.assertEqual(maps["normalMap"][0].shape, c.shape)
                self.assertEqual(maps["roughnessMap"][0].shape, c.shape[:2])
                self.assertTrue(np.isfinite(c).all())

    def test_arrow_interior_clears_a_bulging_surface(self):
        """The release drapes symbol outlines at their vertices; the interior must stay above a convex carriageway."""
        rl = RL.RoadLook.__new__(RL.RoadLook)
        rl.lane = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]])
        rl.report = {}
        xs = np.linspace(-1, 5, 61)
        car = []
        for x0, x1 in zip(xs[:-1], xs[1:]):              # a 6 m road strip with a 3 cm crown at x = 2
            z = lambda x: 0.03 * (1 - ((x - 2.0) / 3.0) ** 2)
            a, b, c, d = (x0, -2, z(x0)), (x1, -2, z(x1)), (x1, 2, z(x1)), (x0, 2, z(x0))
            car += [(a, b, c), (a, c, d)]
        rl.g_car = CK.Ground(np.array(car))
        poly = np.array([(x, y, 0.0) for x, y in ARROW + ARROW[:1]])

        class Rel:
            @staticmethod
            def marking_symbols():
                yield "mk", "white", poly
        rl.rel = Rel
        (colour, P, T), = rl.symbols(0.02)
        C = P[T]
        S = np.concatenate([C.mean(axis=1), (C + np.roll(C, -1, axis=1)).reshape(-1, 3) / 2.0])
        z, _ = RL._nearest_hit(rl.g_car, S[:, :2], S[:, 2], 0.5)
        self.assertTrue(np.all(S[:, 2] - z >= 0.02 - 1e-9))
        self.assertEqual(rl.report["symbols"]["raised_to_clear_surface"], 1)

    def test_walk_roads_get_kerbs_and_setts_get_a_swap(self):
        """Generic-profile release: footways are class `road` with osm_highway=footway; the carriageway carries
        osm_surface=sett (the release material is only 'paved')."""
        rel_dir = self.tmp / "rel_osm"
        if not rel_dir.exists():
            T2.make_release(rel_dir)
            from compiler import product_formats as pf
            doc = pf.find_features(rel_dir)[1]
            feats = []
            for f in doc["features"]:
                f = dict(f)
                if f["class"] == "footway":
                    f["class"] = "road"
                    f["attributes"] = list(f["attributes"]) + [["osm_highway", "footway"]]
                elif f["class"] == "road":
                    f["attributes"] = list(f["attributes"]) + [["osm_highway", "residential"], ["osm_surface", "sett"]]
                feats.append(f)
            r0 = Release(rel_dir)

            class Wrapped:                                 # the same release with the edited feature records
                def __getattr__(self, k):
                    return getattr(r0, k)

                def features(self):
                    return {"features": feats}

                def visual_meshes(self, skip=()):
                    cls = {f["feature_id"]: f["class"] for f in feats}
                    for vm in r0.visual_meshes(skip):
                        yield dict(vm, **{"class": cls.get(vm["feature_id"], vm["class"])})
            self.__class__._osm_rel = Wrapped()
        rel = self._osm_rel
        rt = RT.resolve(RT.load_spec(self.tmp / "route.json"),
                        RT.centerlines(Release(rel_dir).features()["features"], rel.frame))
        V, T, _, _ = rel.collision_soup()
        for style in ("concrete_curb_gutter", "granite_curb"):          # pan and grime gutters alike
            rl = RL.RoadLook(rel, LV.TextureSets(self.tex), rt["lane"], rel.instance_feature_ids(), style,
                             False, log=lambda *a: None)
            parts = rl.strips(CK.Ground(V[T]))
            self.assertGreater(rl.report["strips"]["kerb_m"], 2 * 290)    # footway-class roads are kerbed
            self.assertNotIn("gutter_m", rl.report["strips"])            # a sett carriageway gets no gutter band
        # FELLS-2: the sett look is a material swap of the released triangles (surface_parts), never an overlay copy
        self.assertFalse(any(k.startswith("o3e_v_road_surface_") for k in parts))
        n_sett = 0
        for vm in rel.visual_meshes(rel.instance_feature_ids()):
            look = rl.surface_look(vm["feature_id"])
            if vm["class"] != "road" or look != "sett":
                continue
            n_sett += 1
            (d, P, Ts, _, UV), = rl.surface_parts(vm["feature_id"], vm["class"], vm["material"], vm["P"], vm["T"],
                                                  vm["N"])
            self.assertEqual(d[:3], ("look", "sett", "OBSERVED surface tag"))
            self.assertIs(P, vm["P"])                     # the released vertices themselves
            u_span = np.ptp(UV[np.unique(Ts), 0]) * RL.SETT["period_m"]   # u runs along the road (x)
            self.assertGreater(u_span, 250.0)
        self.assertEqual(n_sett, 1)
        maps = RL.sett_maps("o3e_v_road_surface_sett")
        c = maps["baseColorMap"][0].astype(float).mean(axis=2)
        self.assertLess(np.percentile(c, 5), 0.6 * np.median(c))         # dark joints between blocks
        self.assertEqual(maps["normalMap"][0].shape, maps["baseColorMap"][0].shape)
        b = RL.brick_maps(LV.TextureSets(self.tex), "o3e_v_road_surface_brick")
        self.assertIn("procedural", b["_source"])

    def test_country_from_frame_datum(self):
        class R:
            markings = None
            collision = {"header": {"frame_record": {"crs": {"horizontal_datum": "NAD83(2011)"}}}}
        self.assertEqual(RL.resolve_style(R, "auto"), ("concrete_curb_gutter",
                                                       "country US (release frame datum NAD83(2011))"))
        R.collision = {"header": {"frame_record": {"crs": {"horizontal_datum": "ETRS89"}}}}
        self.assertEqual(RL.resolve_style(R, "auto")[0], RL.DEFAULT_STYLE)

    def test_every_style_has_whole_gutter_repeats(self):
        for style, st in RL.STYLES.items():
            Lk = sum(st["kerb"]["stones_m"])
            u = st["gutter"]["joint_m"] if st["gutter"]["kind"] == "pan" else 2.0
            self.assertAlmostEqual(Lk / u, round(Lk / u), places=9, msg=style)

    def test_check_detects_missing_road_map(self):
        dst = self.tmp / "broken"
        shutil.copytree(self.tmp / "on" / "package", dst / "package")
        lvl = next((dst / "package" / "levels").iterdir())
        victim = sorted((lvl / "art/o3e/textures/road").iterdir())[0]
        victim.unlink()
        rep = CK.check_package(dst / "package", self.tmp / "on" / "route.json")
        self.assertFalse(rep["references_ok"])


if __name__ == "__main__":
    unittest.main()
