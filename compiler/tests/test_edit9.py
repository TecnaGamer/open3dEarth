"""EDIT-9: o3e.ops/2 material.set (M2), neutral palette, batch supersede / undo-last-save, editor helpers (node), engine-name scans.
Run: <venv python> -m pytest -p no:cacheprovider compiler/tests/test_edit9.py   (toy region only)"""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

from compiler.ops import api, check_region
from compiler.ops import schema as S
from compiler.ops.ui import server
from compiler.tests.test_editor3d import ENGINE_TOKENS, STATIC
from compiler.tests import test_ops as TO
from compiler.tests.test_ops import A, _bytes, _codes
from compiler.tests.test_ui1 import Base as UIBase

OPS_DIR = Path(S.__file__).resolve().parent
M = {"op": "material.set", "target": {"key": "way/101"}, "part": "walls", "set": {"material": "o3e.mat.masonry", "tint_srgb": "#b9876c"}}


def mop(i="m1", **kw):
    return dict(A, id=i, **dict(M, **kw))


class TestSchema(unittest.TestCase):
    def test_v1_files_still_parse_unchanged(self):
        raw = TO.toy.toy_ops()                                   # the toy layer is an o3e.ops/1 file
        self.assertEqual(S.parse(raw).header["schema_version"], 1)
        self.assertEqual(S.check_static(S.parse(raw), None, "o3e_toy"), [])
        self.assertEqual(S.canonical_bytes(S.parse(raw)), raw)

    def test_v2_header_with_only_v1_ops_parses(self):               # strict superset
        raw = _bytes([dict(A, id="a", op="building.set", target={"key": "way/1"}, set={"levels": 2})], schema_version=2)
        self.assertEqual(_codes(raw), [])

    def test_material_op_needs_v2_header(self):
        self.assertIn("OPS_UNKNOWN_OP", _codes(_bytes([mop()], schema_version=1)))
        self.assertEqual(_codes(_bytes([mop()], schema_version=2)), [])
        self.assertIn("OPS_BAD_HEADER", _codes(_bytes([mop()], schema_version=3)))
        self.assertIn("OPS_BAD_HEADER", _codes(_bytes([mop()], schema_version=True)))

    def test_material_values_checked(self):
        bad = {"part": "floor", "x": None}
        cases = [mop(part="floor"), mop(set={"material": "o3e.mat.water"}), mop(set={"material": "o3e.mat.nope"}),
                 mop(set={"material": "beamng.x"}), mop(set={"tint_srgb": "#B9876C"}), mop(set={"tint_srgb": "red"}),
                 mop(set={}), mop(set={"colour": "#aaaaaa"}), mop(set={"material": 5})]
        for c in cases:
            self.assertTrue({"OPS_BAD_VALUE", "OPS_UNKNOWN_FIELD"} & set(_codes(_bytes([c], schema_version=2))), c)
        o = mop()
        del o["part"]
        self.assertIn("OPS_BAD_VALUE", _codes(_bytes([o], schema_version=2)))
        self.assertEqual(_codes(_bytes([mop(set={"tint_srgb": "#ffeedd"})], schema_version=2)), [])
        self.assertEqual(_codes(_bytes([mop(set={"material": "o3e.mat.timber"}, part="all")], schema_version=2)), [])

    def test_material_conflicts_are_per_part(self):
        ok = _bytes([mop("a", part="walls"), mop("b", part="roof")], schema_version=2)
        self.assertEqual(_codes(ok), [])
        for p1, p2 in (("walls", "walls"), ("all", "roof"), ("roof", "all"), ("all", "all")):
            self.assertIn("OPS_CONFLICT", _codes(_bytes([mop("a", part=p1), mop("b", part=p2)], schema_version=2)), (p1, p2))
        # different fields of one part compose
        self.assertEqual(_codes(_bytes([mop("a", set={"material": "o3e.mat.timber"}), mop("b", set={"tint_srgb": "#aaaaaa"})], schema_version=2)), [])
        # a material op never conflicts with a building.set on the same building
        h = dict(A, id="h", op="building.set", target={"key": "way/101"}, set={"height_mm": 9000})
        self.assertEqual(_codes(_bytes([mop(), h], schema_version=2)), [])


class TestPalette(unittest.TestCase):
    def test_palette_is_neutral_and_complete(self):
        raw = (OPS_DIR / "palette" / "materials.json").read_text()
        self.assertIsNone(ENGINE_TOKENS.search(raw))
        self.assertIsNone(re.search(r"beamng|unreal|unity|godot|\.cs\b|\.dds|\.material", raw, re.I))
        mats = json.loads(raw)["materials"]
        self.assertEqual(len(mats), 20)
        self.assertEqual(len({m["id"] for m in mats}), 20)
        for m in mats:
            self.assertRegex(m["id"], r"^o3e\.mat\.[a-z_]+$")
            self.assertEqual(set(m["pbr"]), {"base_color_factor_ppm", "metallic_permille", "roughness_permille"})
            self.assertTrue(all(isinstance(v, int) for v in m["pbr"]["base_color_factor_ppm"]) and len(m["pbr"]["base_color_factor_ppm"]) == 4)
        self.assertGreaterEqual(sum(m["building_surface"] for m in mats), 6)

    def test_palette_matches_the_release_materials_table(self):
        from compiler.real import materials as RM
        table = {m["id"]: m for m in RM.table()}         # the release materials.json is built from this table
        self.assertEqual(set(table), set(S.palette()))
        for i, m in S.palette().items():
            self.assertEqual((m["pbr"], m["srgb"], m["uv_tile_mm"]), (table[i]["pbr"], table[i]["srgb"], table[i]["uv_tile_mm"]), i)

    def test_no_engine_names_in_core(self):
        for p in (OPS_DIR / "schema.py", OPS_DIR / "bind.py", OPS_DIR / "api.py", OPS_DIR / "palette" / "materials.json",
                  STATIC / "editor3d.js", STATIC / "app.js", STATIC / "index.html", STATIC / "app.css"):
            self.assertIsNone(ENGINE_TOKENS.search(p.read_text()), p.name)


class TestApiVersioning(UIBase):
    def test_version_follows_the_ops_used(self):
        lay = self.layer()
        self.assertEqual(S.parse(S.read_file(lay)).header["schema_version"], 1)
        api.append_op(lay, dict(A, id="h1", op="building.set", target={"key": "way/101"}, set={"height_mm": 9000}))
        self.assertEqual(S.parse(S.read_file(lay)).header["schema_version"], 1)             # still readable by an /1 reader
        api.append_op(lay, mop("m1"))
        self.assertEqual(S.parse(S.read_file(lay)).header["schema_version"], 2)
        api.remove_op(lay, "m1")
        self.assertEqual(S.parse(S.read_file(lay)).header["schema_version"], 1)             # back to /1 when no /2 op remains


class TestServer(UIBase):
    def test_materials_route_serves_the_neutral_palette(self):
        s = self.start()
        st, j, *_ = self.req(s, "GET", "/api/materials")
        self.assertEqual((st, len(j["materials"])), (200, 20))
        self.assertIsNone(ENGINE_TOKENS.search(json.dumps(j)))

    def test_material_op_through_the_one_write_path(self):
        lay = self.layer()
        s = self.start(lay)
        st, j, *_ = self.req(s, "POST", "/api/append", dict(M, id="m1"))
        self.assertEqual((st, j["status"]), (200, "OK"))
        self.assertEqual(S.parse(S.read_file(lay)).header["schema_version"], 2)
        st, j, *_ = self.req(s, "POST", "/api/append", dict(M, id="m2", set={"material": "o3e.mat.water"}))
        self.assertEqual(st, 400)

    def test_batch_supersede_and_undo_last_save(self):
        lay = self.layer()
        s = self.start(lay)
        h = {"op": "building.set", "target": {"key": "way/101"}, "set": {"height_mm": 15000}, "confidence": "observed"}
        st, j1, *_ = self.req(s, "POST", "/api/batch", {"ops": [dict(h, id="x1")]})
        self.assertEqual(st, 200)
        sha1 = api.sha256_hex(lay.read_bytes())
        before = S.read_file(lay)
        # a second edit of the same field replaces the first in ONE batch (otherwise OPS_CONFLICT)
        st, j2, *_ = self.req(s, "POST", "/api/batch", {"ops": [dict(h, id="x2", set={"height_mm": 18000})]})
        self.assertEqual(st, 400)
        self.assertEqual(S.read_file(lay), before)
        st, j2, *_ = self.req(s, "POST", "/api/batch", {"ops": [dict(h, id="x2", set={"height_mm": 18000})], "remove": ["x1"], "base_sha": sha1})
        self.assertEqual((st, j2["added"], j2["removed"]), (200, 1, 1))
        ids = [o["id"] for o in S.parse(S.read_file(lay)).ops]
        self.assertEqual(ids, ["x2"])
        # undo the save: remove what it added, put back what it superseded, atomically; bytes equal the state before
        st, j3, *_ = self.req(s, "POST", "/api/batch", {"ops": [S.parse(before).ops[0]], "remove": ["x2"]})
        self.assertEqual(st, 200)
        self.assertEqual(S.read_file(lay), before)

    def test_batch_remove_failures_write_nothing(self):
        lay = self.layer()
        s = self.start(lay)
        before = S.read_file(lay)
        self.assertEqual(self.req(s, "POST", "/api/batch", {"ops": [], "remove": ["nope"]})[0], 400)
        self.assertEqual(self.req(s, "POST", "/api/batch", {"ops": [], "remove": []})[0], 400)
        self.assertEqual(self.req(s, "POST", "/api/batch", {"ops": [], "remove": ["a", "a"]})[0], 400)
        self.assertEqual(self.req(s, "POST", "/api/batch", {"ops": [dict(M, id="m1")], "remove": ["nope"]})[0], 400)
        self.assertEqual(S.read_file(lay), before)


class TestCompile(TO.Base):
    def test_default_unchanged_and_material_is_opt_in(self):
        raw = _bytes([dict(A, id="m1", op="material.set", target={"key": "way/102"}, part="all",
                           set={"material": "o3e.mat.masonry", "tint_srgb": "#b9876c"})], schema_version=2)
        out, rep = self.build(raw, "mat1")
        r = self.records(out)["way/102"]
        txt = json.dumps(r, default=str)
        self.assertIn("material_walls", txt)
        self.assertIn("o3e.mat.masonry", txt)
        base = json.dumps(self.records(self.base_out)["way/102"], default=str)
        self.assertNotIn("material_walls", base)
        self.assertEqual([e["status"] for e in rep["ops"]], ["APPLIED"])
        # every other building is untouched
        a, b = self.records(out), self.records(self.base_out)
        for k in b:
            if k != "way/102":
                self.assertEqual(TO.norm(a[k]), TO.norm(b[k]), k)

    def test_check_region_binds_and_orphans(self):
        region = json.loads(self.region_path.read_bytes())
        ok = _bytes([mop("m1", target={"key": "way/101"})], schema_version=2)
        res = check_region.run(S.parse(ok), ok, region, self.root)
        self.assertEqual([e["status"] for e in res["entries"]], ["APPLIED"])
        bad = _bytes([mop("m1", target={"key": "way/9999"})], schema_version=2)
        with self.assertRaises(S.OpsError) as cm:
            check_region.run(S.parse(bad), bad, region, self.root)
        self.assertEqual(cm.exception.code, "OPS_ORPHAN")


class TestEditorHelpers(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "node missing")
    def test_pure_helpers(self):
        js = (STATIC / "editor3d.js").read_text()
        prog = ("global.window={};global.document={getElementById:()=>null};global.THREE={Raycaster:function(){},Vector2:function(){}};" + js + ";"
                "const E=window.O3E_EDITOR;const me='tester';"
                "const saved=[{id:'a',op:'building.set',author:me,target:{key:'k1'},set:{height_mm:9000,roof_colour:'#aa0000'}},"
                "{id:'b',op:'material.set',author:me,target:{key:'k1'},part:'all',set:{material:'o3e.mat.masonry'}},"
                "{id:'c',op:'material.set',author:'other',target:{key:'k2'},part:'roof',set:{tint_srgb:'#112233'}}];"
                "const ent=E.entriesFromOps(saved,me);const all=E.entriesFromOps(saved);"
                "const merged=E.mergeEntry(ent.k1,{levels:4,walls:{tint_srgb:'#ffeedd'}});"
                "const plan=E.planSave({k1:{walls:{tint_srgb:'#ffeedd'}}},saved,me,{confidence:'observed'},{});"
                "const ctx={sha:'S2',checkedSha:'S2',compiledSha:null};"
                "const r={ent:ent,all:Object.keys(all),merged:merged,plan:plan,"
                " st:[E.statusOf('k1',{k1:{levels:2}},all,ctx),E.statusOf('k1',{},all,ctx),E.statusOf('k1',{},all,{sha:'S3',checkedSha:'S2'}),"
                "E.statusOf('k1',{},all,{sha:'S2',compiledSha:'S2'}),E.statusOf('zz',{},all,ctx)],"
                " col:E.paletteColour({pbr:{base_color_factor_ppm:[500000,250000,1000000,1000000]}},'#ffffff'),"
                " same:E.opsFromEntry('k',{walls:{material:'o3e.mat.timber'},roof:{material:'o3e.mat.timber'}},{}),"
                " diff:E.opsFromEntry('k',{walls:{material:'o3e.mat.timber'},roof:{tint_srgb:'#aaaaaa'}},{})};"
                "console.log(JSON.stringify(r))")
        out = json.loads(subprocess.run(["node", "-e", prog], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(out["ent"], {"k1": {"height_mm": 9000, "roof_colour": "#aa0000", "walls": {"material": "o3e.mat.masonry"}, "roof": {"material": "o3e.mat.masonry"}}})
        self.assertEqual(out["all"], ["k1", "k2"])                               # other authors' ops are shown (WYSIWYG) ...
        self.assertEqual(out["merged"]["levels"], 4)
        self.assertNotIn("height_mm", out["merged"])
        self.assertEqual(out["merged"]["walls"], {"material": "o3e.mat.masonry", "tint_srgb": "#ffeedd"})
        # ... but a save supersedes only the session author's own ops
        # EDIT-15 15: only the op whose FIELDS overlap the pending edit ('b': the walls part) is superseded; 'a' (height, roof colour) stays
        self.assertEqual(out["plan"]["remove"], ["b"])
        self.assertEqual([o["op"] for o in out["plan"]["ops"]], ["material.set", "material.set"])
        self.assertIn({"material": "o3e.mat.masonry", "tint_srgb": "#ffeedd"}, [o["set"] for o in out["plan"]["ops"] if o["part"] == "walls"])   # the carried field is not lost
        self.assertEqual(out["st"], ["pending", "checked", "saved", "compiled", "release"])
        self.assertEqual(len(out["same"]), 1)
        self.assertEqual(out["same"][0]["part"], "all")
        self.assertEqual([o["part"] for o in out["diff"]], ["walls", "roof"])
        self.assertAlmostEqual(out["col"][0], 0.5)

    def test_error_box_layout_and_note_split(self):
        html = (STATIC / "index.html").read_text()
        self.assertLess(html.index('id="deferred"'), html.index('id="error"'))             # info note is its own block, not under the error box
        self.assertIn("real errors only", html)
        app = (STATIC / "app.js").read_text()
        self.assertNotRegex(app, r"showError\([^)]*footprint")
        css = (STATIC / "app.css").read_text()
        self.assertIn("position:sticky", css)                                              # fixed action bar (stable layout)

    def test_action_bar_is_first_and_save_does_not_reorder(self):
        t = (STATIC / "editor3d.js").read_text()
        self.assertLess(t.index("id:'ed-bar'"), t.index("id:'ed-badge'"))
        self.assertLess(t.index("id:'ed-save'"), t.index("id:'ed-cert'"))


if __name__ == "__main__":
    unittest.main()
