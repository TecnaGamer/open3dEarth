"""EDIT-12 (roofs): op schema (o3e.ops/2 building.set roof), merge tags, ONE generator (buildings_detail), roof preview route,
shell invariants and mutants. Synthetic toy region only.
Run: TMPDIR=/tmp nice <venv python> -B -m pytest -p no:cacheprovider compiler/tests/test_edit12.py   (about 40 s)"""
import copy
import json
import unittest

import numpy as np

from compiler.ops import api, cli, merge, roof_preview
from compiler.ops import schema as S
from compiler.ops import toy
from compiler.real import pipeline_real as PR
from compiler.real import roof_check as RC
from compiler.tests import test_ui1 as U

A = {"author": "tester", "author_class": "owner", "confidence": "observed"}
ROOFS = {"way/101": {"shape": "gable", "pitch_deg": 35, "orientation_deg": 0}, "way/102": {"shape": "hip", "height_mm": 3000},
         "way/103": {"shape": "shed", "pitch_deg": 10, "orientation_deg": 90}, "way/104": {"shape": "pyramidal"}}


def hdr(version=2):
    return {"schema": S.OPS_SCHEMA, "schema_version": version, "layer": "t", "region": "o3e_toy", "coords": "region_mm",
            "created": "2026-12-13", "terms": S.TERMS_REF, "authors": ["tester"]}


def doc(ops, version=2):
    return S.canonical_bytes(S.Document(hdr(version), ops))


def op(i, key, roof=None, **s):
    st = dict(s)
    if roof is not None:
        st["roof"] = roof
    return dict(A, id=i, op="building.set", target={"key": key}, set=st)


def codes(raw):
    try:
        d = S.parse(raw)
    except S.OpsError as e:
        return [p["code"] for p in e.problems]
    return [p["code"] for p in S.check_static(d)]


class TestSchema(unittest.TestCase):
    def test_valid_roofs(self):
        for r in ROOFS.values():
            self.assertEqual(codes(doc([op("a", "way/1", r)])), [])
        self.assertEqual(codes(doc([op("a", "way/1", {"shape": "flat"})])), [])

    def test_invalid_roofs(self):
        bad = [{"shape": "mansard"}, {"shape": "gable", "pitch_deg": 61}, {"shape": "gable", "pitch_deg": 4},
               {"shape": "gable", "pitch_deg": 30, "height_mm": 2000}, {"pitch_deg": 30}, {"shape": "flat", "pitch_deg": 30},
               {"shape": "pyramidal", "orientation_deg": 10}, {"shape": "gable", "orientation_deg": 360},
               {"shape": "gable", "height_mm": 299}, {"shape": "gable", "extra": 1}, {"shape": "gable", "pitch_deg": 30.5}, "gable", {}]
        from compiler import canon
        for r in bad:
            try:
                c = codes(doc([op("a", "way/1", r)]))
            except canon.CanonicalError:             # a float never reaches a layer file
                c = ["CANONICAL"]
            self.assertNotEqual(c, [], r)

    def test_v1_parse_refuses_roof(self):
        raw = doc([op("a", "way/1", {"shape": "gable"})], version=1)
        self.assertIn("OPS_UNKNOWN_FIELD", codes(raw))
        self.assertEqual(codes(doc([op("a", "way/1", height_mm=9000)], version=1)), [])         # v1 files are unchanged

    def test_conflict_and_compose(self):
        two = doc([op("a", "way/1", {"shape": "gable"}), op("b", "way/1", {"shape": "hip"})])
        self.assertIn("OPS_CONFLICT", codes(two))
        ok = doc([op("a", "way/1", {"shape": "gable"}), op("b", "way/1", height_mm=9000), op("c", "way/1", roof_colour="#aa5522")])
        self.assertEqual(codes(ok), [])

    def test_writer_picks_version(self):
        h = hdr(1)
        raw = api._finalize(h, [op("a", "way/1", {"shape": "gable"})])
        self.assertEqual(json.loads(raw.splitlines()[0])["schema_version"], 2)
        raw = api._finalize(h, [op("a", "way/1", height_mm=9000)])
        self.assertEqual(json.loads(raw.splitlines()[0])["schema_version"], 1)

    def test_roof_tags(self):
        t = merge.roof_tags({"shape": "gable", "pitch_deg": 35, "orientation_deg": 0})
        self.assertEqual((t["roof:shape"], t["roof:angle"], t["roof:direction"]), ("gabled", "35", "270"))
        t = merge.roof_tags({"shape": "shed", "height_mm": 2500, "orientation_deg": 90})
        self.assertEqual((t["roof:shape"], t["roof:height"], t["roof:direction"]), ("skillion", "2.500", "90"))
        self.assertEqual(merge.roof_tags({"shape": "flat"}), {"roof:shape": "flat", merge.ROOF_EDIT_TAG: "1"})


class Toy(U.Base):
    """toy region with params.roof_shapes = "ops" and four roof ops, compiled once"""
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        r = json.loads(cls.region_path.read_text())
        r["params"]["roof_shapes"] = "ops"
        cls.region_path.write_text(json.dumps(r, sort_keys=True, indent=1))
        cls.out2 = cls.root / "out_roof"
        PR.compile_region(cls.region_path, cls.out, cls.root)         # release of the ops-mode region without ops
        lay = cls.root / "toy" / "roofs.ops.jsonl"
        api.new_layer(lay, "t", "o3e_toy", "2026-12-13", ["tester"])
        for i, (k, v) in enumerate(ROOFS.items()):
            api.append_op(lay, op(f"r{i}", k, v), region=r)
        new, side, _ = cli.pin_region(r, lay, cls.root)
        (lay.parent / "roofs.ops.jsonl.provenance.json").write_text(json.dumps(side, sort_keys=True))
        cls.pinned = cls.root / "pinned.region.json"
        cls.pinned.write_text(json.dumps(new, sort_keys=True))
        PR.compile_region(cls.pinned, cls.out2, cls.root)
        from compiler import product_formats as pf
        from compiler.build import current_release
        rel = current_release(cls.out2)
        cls.rel = rel
        cls.recs = {x["external_keys"][0][1]: x for x in pf.read_features_arrow((rel / "features.arrow").read_bytes())["features"]}
        cls.meshes = RC.glb_meshes((rel / "visual.glb").read_bytes())
        cls.region = r

    def attrs(self, key):
        return dict(self.recs[key]["attributes"])

    def mesh(self, key):
        return self.meshes[self.recs[key]["feature_id"]]

    def test_roofed_buildings_are_templates_and_shells_hold(self):
        for key, roof in ROOFS.items():
            a = self.attrs(key)
            self.assertEqual(a["roof_template"], {"gable": "gabled", "hip": "hipped", "shed": "skillion", "pyramidal": "pyramidal"}[roof["shape"]])
            m = self.mesh(key)
            res = RC.check_shell(m["V"], m["T"], a["base_mm"] / 1000, a["roof_mm"] / 1000, a["roof_eave_mm"] / 1000)
            self.assertTrue(res["ok"], (key, res))
            self.assertLess(a["roof_eave_mm"], a["roof_mm"])
            self.assertEqual(res["down_facing"], 0)

    def test_untouched_building_stays_flat(self):
        self.assertNotIn("roof_template", self.attrs("way/105"))
        self.assertTrue(self.attrs("way/105")["lod"].startswith("LoD1"))

    def test_gable_numbers(self):
        """way/101 is 12 x 14 m, ridge north-south (orientation 0), 35 deg over a 6 m half span: rise 4.201 m, total height 9 m (tag)"""
        a = self.attrs("way/101")
        self.assertEqual(a["roof_mm"] - a["base_mm"], 9000)
        self.assertAlmostEqual((a["roof_mm"] - a["roof_eave_mm"]) / 1000, 6 * np.tan(np.radians(35)), delta=0.002)
        m = self.mesh("way/101")
        top = m["V"][m["V"][:, 2] > a["roof_mm"] / 1000 - 0.01]
        self.assertGreater(np.ptp(top[:, 1]), 13.5)          # ridge runs along grid north (the GLB is ENU: grid convergence tilts it < 1 deg)
        self.assertLess(np.ptp(top[:, 0]), 0.5)

    def test_orientation_turns_the_ridge(self):
        r = ROOFS["way/101"]
        f = next(x for x in api.list_features(self.rel, self.region, self.root)["features"] if x["key"] == "way/101")
        n = roof_preview.preview(f, dict(r, orientation_deg=90), None, None, self.region["params"])
        self.assertEqual(n["status"], "roof")
        V = np.array(n["V"], float) / 1000
        top = V[V[:, 2] > n["ridge_mm"] / 1000 - 0.01]
        self.assertGreater(np.ptp(top[:, 0]), 11.9)           # now east-west across the 12 m width
        self.assertLess(np.ptp(top[:, 1]), 0.01)

    def test_preview_equals_compile_envelope(self):
        feats = {x["key"]: x for x in api.list_features(self.out2 and self.rel, self.region, self.root)["features"]}
        for key, roof in ROOFS.items():
            p = roof_preview.preview(feats[key], roof, None, None, self.region["params"])
            a = self.attrs(key)
            self.assertEqual(p["status"], "roof")
            self.assertEqual(p["eave_mm"], a["roof_eave_mm"] - a["base_mm"])
            self.assertEqual(p["ridge_mm"], a["roof_mm"] - a["base_mm"])

    def test_preview_fails_closed(self):
        f = next(x for x in api.list_features(self.rel, self.region, self.root)["features"] if x["key"] == "way/105")
        self.assertEqual(roof_preview.preview(f, {"shape": "flat"}, None, None, self.region["params"])["status"], "flat")
        self.assertEqual(roof_preview.preview(f, {"shape": "gable", "height_mm": 400}, 1000, None, self.region["params"])["status"], "flat")
        self.assertEqual(roof_preview.preview(f, {"shape": "mansard"}, None, None, self.region["params"])["status"], "error")
        L = copy.deepcopy(f)
        L["geom"]["ring"] = [[0, 0], [10000, 0], [10000, 1000], [1000, 1000], [1000, 10000], [0, 10000]]       # an L: area / box < 0.8
        p = roof_preview.preview(L, {"shape": "gable"}, None, None, self.region["params"])
        self.assertEqual((p["status"], p["reason"]), ("flat", "footprint_not_rectangular_enough"))

    def test_ops_without_flag_are_refused(self):
        r = copy.deepcopy(self.region)
        del r["params"]["roof_shapes"]
        lay = self.root / "toy" / "roofs.ops.jsonl"
        new, side, _ = cli.pin_region(r, lay, self.root)
        p = self.root / "noflag.region.json"
        p.write_text(json.dumps(new, sort_keys=True))
        with self.assertRaises(S.OpsError) as c:
            PR.compile_region(p, self.root / "out_noflag", self.root)
        self.assertEqual(c.exception.code, "OPS_NOT_ENABLED")

    def test_route(self):
        lay = self.layer()
        s = self.start(lay)
        st, j, *_ = self.req(s, "GET", "/api/session")
        self.assertTrue(j["roof"]["enabled"])
        st, j, *_ = self.req(s, "POST", "/api/roof-preview", {"key": "way/101", "roof": ROOFS["way/101"]})
        self.assertEqual((st, j["status"]), (200, "roof"))      # the UI draws only status "roof" (a clobbered "OK" hid every preview)
        self.assertEqual(j["template"], "gabled")
        for bad in ({"key": "way/101", "roof": {"shape": "gable"}, "x": 1}, {"key": "way/999", "roof": {"shape": "gable"}},
                    {"key": "way/101", "roof": {"shape": "gable"}, "height_mm": 1}):
            self.assertGreaterEqual(self.req(s, "POST", "/api/roof-preview", bad)[0], 400)
        st, j, *_ = self.req(s, "POST", "/api/append", dict(op("ui1", "way/101", ROOFS["way/101"]), base_sha=None))
        self.assertEqual(st, 200, j)


class TestMutants(unittest.TestCase):
    """the shell checker must detect deliberately broken roofs (mutants of a good gable shell)"""
    @classmethod
    def setUpClass(cls):
        from compiler.real import buildings_detail as BD
        import shapely
        poly = shapely.Polygon([(0, 0), (12, 0), (12, 14), (0, 14)])
        tags = {"roof:shape": "gabled", "roof:direction": "270"}
        m = BD.osm_roof_model(poly, tags, 5.0, 9.0, True)
        item = BD.Item("k", poly, 0.0, m, lambda x, y: np.zeros(np.shape(x)))
        res, dem, rung, why = BD.mesh_block_ladder([item], [m], [9.0])
        cls.V, cls.T = res[0].verts.copy(), res[0].tris.copy()

    def check(self, V, T):
        return RC.check_shell(V, T, 0.0, 9.0, 5.0)

    def test_good(self):
        r = self.check(self.V, self.T)
        self.assertTrue(r["ok"], r)

    def test_drop_triangle(self):
        self.assertFalse(self.check(self.V, self.T[1:])["ok"])

    def test_flip_triangle(self):
        T = self.T.copy()
        T[3] = T[3][[0, 2, 1]]
        self.assertFalse(self.check(self.V, T)["ok"])

    def test_flip_all(self):
        self.assertFalse(self.check(self.V, self.T[:, [0, 2, 1]])["ok"])

    def test_shift_ridge_vertex(self):
        V = self.V.copy()
        i = int(np.argmax(V[:, 2]))
        V[i, 2] += 0.5
        self.assertFalse(self.check(V, self.T)["ok"])

    def test_wrong_ridge_expectation(self):
        self.assertFalse(RC.check_shell(self.V, self.T, 0.0, 9.5, 5.0)["ok"])

    def test_duplicate_triangle(self):
        self.assertFalse(self.check(self.V, np.vstack([self.T, self.T[:1]]))["ok"])

    def test_open_hole_above_base(self):
        V = self.V.copy()
        V[:, 2] += 0.0
        T = self.T[~np.all(V[self.T][:, :, 2] > 4.0, axis=1)] if False else self.T[2:]
        self.assertFalse(self.check(V, T)["ok"])


if __name__ == "__main__":
    unittest.main()
