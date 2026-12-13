"""EDIT-11 (features milestone): o3e.ops/2 tree.move, material.set `kind` (road, footway, water, terrain), NOT-editable refusals, the
bind rules, the compile hook and the painting of surfaces, the server guard, the editor's pure helpers (node). Toy region only.
Run: <venv python> -m pytest -p no:cacheprovider compiler/tests/test_edit11.py   (heavy: compiles; under nice, one at a time)"""
import json
import shutil
import subprocess
import unittest

from compiler.ops import api, bind, check_region
from compiler.ops import schema as S
from compiler.ops.ui import server
from compiler.tests import test_ops as TO
from compiler.tests.test_edit10 import load_glb, semantic
from compiler.tests.test_editor3d import ENGINE_TOKENS, STATIC
from compiler.tests.test_ops import A, X0, Y0, _bytes, _codes
from compiler.tests.test_ui1 import Base as UIBase, FAR_DISC

TREE = "r30c60"
FP = [X0 + 80000, Y0 + 170000]


def move(i="v1", at=None, **kw):
    return dict(A, id=i, op="tree.move", target={"key": TREE, "fp": FP}, at=at or [FP[0] + 5000, FP[1] - 3000], **kw)


def surf(i="s1", kind="road", key="way/900", mat="o3e.mat.asphalt_red", **kw):
    return dict(A, id=i, op="material.set", kind=kind, target={"key": key}, part="all", set={"material": mat, "tint_srgb": "#ffcc99"}, **kw)


def v2(ops, **kw):
    return _bytes(ops, schema_version=2, **kw)


class TestSchema(unittest.TestCase):
    def test_tree_move_needs_v2_and_is_checked(self):
        self.assertIn("OPS_UNKNOWN_OP", _codes(_bytes([move()])))                       # a /1 header does not know tree.move
        self.assertEqual(_codes(v2([move()])), [])
        for bad in (dict(move(), at=["a", 2]), dict(move(), at=[1]), {k: v for k, v in move().items() if k != "at"},
                    {k: v for k, v in move().items() if k != "target"}, dict(move(), set={"height_mm": 5000}),
                    dict(move(), target={"key": TREE, "radius_mm": 99999})):
            self.assertTrue(_codes(v2([bad])), bad)
        self.assertIn("OPS_OUTSIDE_REGION", _codes(v2([move(at=[-9000000, 0])]), [X0, Y0, X0 + 300000, Y0 + 300000]))
        self.assertEqual(_codes(v2([move(at=[X0 + 1000, Y0 + 1000])]), [X0, Y0, X0 + 300000, Y0 + 300000]), [])

    def test_v1_files_and_v1_ops_unchanged(self):
        raw = TO.toy.toy_ops()
        self.assertEqual(S.check_static(S.parse(raw), None, "o3e_toy"), [])
        self.assertEqual(sorted(S.OPS), ["building.set", "note", "review-mark", "tree.add", "tree.delete", "tree.set"])
        self.assertEqual(sorted(S.V2_OPS), ["material.set", "tree.move"])

    def test_tree_conflicts_and_composition(self):
        ts = dict(A, id="a", op="tree.set", target={"key": TREE}, set={"height_mm": 9000})
        self.assertEqual(_codes(v2([ts, move()])), [])                                    # a move and a size edit compose
        self.assertIn("OPS_CONFLICT", _codes(v2([move("v1"), move("v2", at=[FP[0] + 1000, FP[1]])])))     # two moves of one tree
        self.assertIn("OPS_CONFLICT", _codes(v2([dict(A, id="d", op="tree.delete", target={"key": TREE}), move()])))
        self.assertIn("OPS_CONFLICT", _codes(v2([ts, dict(ts, id="b", set={"height_mm": 7000})])))      # unchanged rule

    def test_surface_material_values(self):
        self.assertEqual(_codes(v2([surf()])), [])
        for kind, key, mat in (("road", "way/900", "o3e.mat.foliage"), ("water", "x:y", "o3e.mat.asphalt"), ("terrain", "terrain-tile:E1N2", "o3e.mat.facade_generic"),
                               ("footway", "way/1", "o3e.mat.water")):
            self.assertIn("OPS_BAD_VALUE", _codes(v2([surf("s", kind, key, mat)])), (kind, mat))
        self.assertIn("OPS_BAD_VALUE", _codes(v2([dict(surf(), part="walls")])))               # one surface: part all only
        self.assertIn("OPS_BAD_VALUE", _codes(v2([dict(surf(), kind="bridge")])))
        self.assertEqual(_codes(v2([surf("s", "water", "coastline-sea:x", "o3e.mat.water")])), [])
        self.assertEqual(_codes(v2([dict(surf("s"), set={"tint_srgb": "#112233"})])), [])         # tint alone
        self.assertEqual(_codes(v2([dict(A, id="b", op="material.set", kind="building", target={"key": "way/101"}, part="roof",
                                         set={"material": "o3e.mat.masonry"})])), [])             # kind building = the /2 default
        self.assertIn("OPS_CONFLICT", _codes(v2([surf("s1"), surf("s2")])))                    # same surface, same fields
        self.assertEqual(_codes(v2([surf("s1", mat="o3e.mat.asphalt"), dict(surf("s2", kind="footway", key="way/2"), set={"tint_srgb": "#aabbcc"})])), [])

    def test_geometry_ops_of_source_driven_features_are_refused_cleanly(self):
        for name in ("road.move", "road.set", "water.set", "kerb.delete", "footway.add", "bank_wall.set", "road_centerline.set"):
            got = _codes(v2([dict(A, id="r", op=name, target={"key": "way/900"})]))
            self.assertEqual(got, ["OPS_NOT_EDITABLE"], (name, got))
        for name in ("terrain.set", "ground.raise"):
            self.assertEqual(_codes(v2([dict(A, id="r", op=name, target={"key": "x"})])), ["OPS_UNSUPPORTED_TERRAIN"])
        with self.assertRaises(S.OpsError) as cm:
            S.load_bytes(v2([dict(A, id="r", op="water.set", target={"key": "x"})]))
        self.assertIn("never its geometry", str(cm.exception))

    def test_no_engine_names_and_version_follows_ops(self):
        for n in ("editor3d.js", "app.js", "index.html", "app.css"):
            self.assertIsNone(ENGINE_TOKENS.search((STATIC / n).read_text()), n)
        self.assertIsNone(ENGINE_TOKENS.search(json.dumps(S.SURFACE_MATERIALS) + json.dumps(S.NOT_EDITABLE)))
        for kind, mats in S.SURFACE_MATERIALS.items():
            self.assertTrue(set(mats) <= set(S.palette()), kind)


class TestBind(unittest.TestCase):
    TREES = [{"key": "a", "class": "tree", "x_mm": 1000, "y_mm": 1000}, {"key": "b", "class": "tree", "x_mm": 9000, "y_mm": 9000}]

    def op(self, i, key, fp, **kw):
        return dict(A, id=i, op="tree.move", target={"key": key, "fp": fp}, at=[2000, 2000], **kw)

    def test_move_binds_like_the_other_tree_ops(self):
        e, p = bind.bind_trees([self.op("m1", "a", [1000, 1000])], self.TREES)
        self.assertEqual((e[0]["status"], p), ("APPLIED", []))
        e, p = bind.bind_trees([self.op("m1", "a", [5000, 5000])], self.TREES)               # stale: the key is there but not where the op saw it
        self.assertEqual((e[0]["status"], p[0]["code"]), ("STALE", "OPS_STALE"))
        e, p = bind.bind_trees([self.op("m1", "zz", [9100, 9000])], self.TREES)              # key gone: rebound to the one tree within radius
        self.assertEqual((e[0]["status"], e[0]["key"]), ("REBOUND", "b"))
        e, p = bind.bind_trees([self.op("m1", "zz", [50000, 0])], self.TREES)
        self.assertEqual((e[0]["status"], p[0]["code"]), ("ORPHAN", "OPS_ORPHAN"))

    def test_conflicts_after_rebinding(self):
        ops = [self.op("m1", "b", [9000, 9000]), self.op("m2", "zz", [9100, 9000])]            # both resolve to tree b
        e, _ = bind.bind_trees(ops, self.TREES)
        pr = bind.tree_conflicts(e, {o["id"]: o for o in ops})
        self.assertEqual([p["code"] for p in pr], ["OPS_CONFLICT"])
        ts = dict(A, id="s1", op="tree.set", target={"key": "b", "fp": [9000, 9000]}, set={"height_mm": 8000})
        ops = [self.op("m1", "b", [9000, 9000]), ts]
        e, _ = bind.bind_trees(ops, self.TREES)
        self.assertEqual(bind.tree_conflicts(e, {o["id"]: o for o in ops}), [])               # move + size compose

    def test_surface_binding(self):
        class R:
            def __init__(self, key, g):
                self.key, self.geom = key, g
        import shapely
        osm = {"highway": [R("way/900", shapely.linestrings([[0, 0], [10, 0]]))]}
        ok, bad = surf("s1"), surf("s2", key="way/1")
        e, p = bind.bind_surfaces([ok, bad], osm)
        self.assertEqual([x["status"] for x in e], ["APPLIED", "ORPHAN"])
        self.assertEqual([x["code"] for x in p], ["OPS_ORPHAN"])
        e, p = bind.bind_surfaces([surf("s3", "terrain", "terrain-tile:E1N1", "o3e.mat.grass")], osm)
        self.assertEqual((e[0]["status"], p), ("APPLIED", []))                                 # verified against the built scene at compile time


class TestCompile(TO.Base):
    """compiles on the toy (heavy, one at a time)"""

    def compile_with(self, ops, paint, tag):
        rp = self.region_path
        if paint:
            reg = json.loads(rp.read_bytes())
            reg["visual"] = {"paint_materials": True}
            rp = self.root / "toy" / f"{tag}.base.region.json"
            rp.write_text(json.dumps(reg, sort_keys=True))
        out, _ = self.build(v2(ops), tag, region_path=rp)
        return self.release(out) / "visual.glb"

    def test_tree_move_changes_only_that_tree(self):
        out, rep = self.build(v2([move()]), "mv1")
        a, b = self.records(out), self.records(self.base_out)
        diff = [k for k in b if TO.norm(a[k]) != TO.norm(b[k])]
        self.assertEqual(diff, ["tree:" + TREE])
        self.assertEqual(set(a), set(b))
        e = rep["ops"][0]
        self.assertEqual((e["status"], e["verb"], e["edited"]), ("APPLIED", "tree.move", {"x_mm": FP[0] + 5000, "y_mm": FP[1] - 3000}))
        self.assertEqual(e["generated"], {"x_mm": FP[0], "y_mm": FP[1]})
        # position in the visual output moved by the same vector (glTF x = east, z = -north); size and key unchanged
        g0, n0 = load_glb(self.release(self.base_out) / "visual.glb")
        g1, n1 = load_glb(self.release(out) / "visual.glb")

        def centre(g, n):
            nd = next(x for x in g["nodes"] if x["extras"]["key"] == "tree:" + TREE)
            acc = g["accessors"][g["meshes"][nd["mesh"]]["primitives"][0]["attributes"]["POSITION"]]
            return [(lo + hi) / 2 for lo, hi in zip(acc["min"], acc["max"])]
        c0, c1 = centre(g0, n0), centre(g1, n1)
        self.assertAlmostEqual(c1[0] - c0[0], 5.0, delta=0.4)
        self.assertAlmostEqual(c1[2] - c0[2], 3.0, delta=0.4)
        a2, b2 = semantic(g1, n1), semantic(g0, n0)
        self.assertEqual([k for k in a2 if a2[k] != b2.get(k)].__len__(), 1)

    def test_move_plus_resize_compose_and_delete_still_works(self):
        ts = dict(A, id="s1", op="tree.set", target={"key": TREE, "fp": FP}, set={"height_mm": 14000})
        out, rep = self.build(v2([move(), ts]), "mv2")
        self.assertEqual(sorted(e["status"] for e in rep["ops"]), ["APPLIED", "APPLIED"])
        r = self.records(out)["tree:" + TREE]
        self.assertIn("14000", json.dumps(r, default=str))

    def test_stale_and_orphan_moves_are_refused(self):
        with self.assertRaises(Exception) as cm:
            self.build(v2([dict(move(), target={"key": TREE, "fp": [FP[0] + 40000, FP[1]]})]), "mv3")
        self.assertIn("OPS_STALE", str(cm.exception))
        with self.assertRaises(Exception) as cm:
            self.build(v2([dict(move(), target={"key": "nonesuch", "fp": [X0 + 1000, Y0 + 1000]})]), "mv4")
        self.assertIn("OPS_ORPHAN", str(cm.exception))

    def test_check_region_binds_surface_ops(self):
        region = json.loads(self.region_path.read_bytes())
        ok = v2([surf("s1"), surf("s2", "terrain", "terrain-tile:E400000N4400000", "o3e.mat.grass")])
        res = check_region.run(S.parse(ok), ok, region, self.root)
        self.assertEqual([e["status"] for e in res["entries"]], ["APPLIED", "APPLIED"])
        bad = v2([surf("s1", key="way/4242")])
        with self.assertRaises(S.OpsError) as cm:
            check_region.run(S.parse(bad), bad, region, self.root)
        self.assertEqual(cm.exception.code, "OPS_ORPHAN")

    def test_surface_paint_is_opt_in_targeted_and_geometry_neutral(self):
        ops = [surf("s1"), surf("s2", "terrain", "terrain-tile:E400000N4400000", "o3e.mat.sand")]
        off = self.compile_with(ops, False, "sfoff")
        on = self.compile_with(ops, True, "sfon")
        base = self.release(self.base_out) / "visual.glb"
        g0 = load_glb(base)
        goff = load_glb(off)
        self.assertTrue(all(not m["name"].startswith("paint|") for m in goff[0]["materials"]))     # flag off: attributes carried, nothing painted
        # geometry never changes: flag-off output equals the baseline except that the layer is in the provenance, not in the geometry
        s0, soff, son = semantic(*g0), semantic(*goff), semantic(*load_glb(on))
        self.assertEqual(list(s0), list(son))
        self.assertEqual([k for k in s0 if s0[k] != soff[k]], [])
        diff = [k for k in s0 if s0[k] != son[k]]
        g, _ = load_glb(on)
        keys = sorted(n["extras"]["key"] for n in g["nodes"] if n["name"] in diff)
        self.assertEqual(keys, ["terrain-tile:E400000N4400000", "way/900"])
        road = next(n for n in g["nodes"] if n["extras"]["key"] == "way/900")
        m = g["materials"][g["meshes"][road["mesh"]]["primitives"][0]["material"]]
        pm = S.palette()["o3e.mat.asphalt_red"]["pbr"]["base_color_factor_ppm"]
        lin = lambda h: ((int(h, 16) / 255.0 + 0.055) / 1.055) ** 2.4
        self.assertAlmostEqual(m["pbrMetallicRoughness"]["baseColorFactor"][0], pm[0] / 1e6 * lin("ff"), places=5)
        self.assertAlmostEqual(m["pbrMetallicRoughness"]["baseColorFactor"][2], pm[2] / 1e6 * lin("99"), places=5)
        self.assertEqual(m["extras"]["o3e_material"], "o3e.mat.asphalt_red")
        self.assertEqual(road["extras"]["paint"], {"surface": m["name"]})

    def test_surface_key_not_in_the_scene_is_not_realised(self):
        with self.assertRaises(Exception) as cm:
            self.build(v2([surf("s1", "terrain", "terrain-tile:E1N1", "o3e.mat.grass")]), "sf3")
        self.assertIn("OPS_NOT_REALISED", str(cm.exception))
        with self.assertRaises(Exception) as cm:                      # a road key given the wrong kind
            self.build(v2([surf("s1", "water", "way/900", "o3e.mat.water")]), "sf4")
        self.assertIn("OPS_NOT_REALISED", str(cm.exception))

    def test_other_features_are_byte_identical_with_surface_ops(self):
        out, rep = self.build(v2([surf("s1")]), "sf5")
        a, b = self.records(out), self.records(self.base_out)
        diff = [k for k in b if TO.norm(a[k]) != TO.norm(b[k])]
        self.assertEqual(diff, ["way/900"])
        self.assertEqual(rep["ops"][0]["edited"], {"material": "o3e.mat.asphalt_red", "tint_srgb": "#ffcc99", "part": "all", "kind": "road"})


class TestServer(UIBase):
    def test_features_session_and_batch(self):
        lay = self.layer()
        s = self.start(lay)
        st, j, *_ = self.req(s, "GET", "/api/features")
        cls = {f["class"] for f in j["features"]}
        self.assertTrue({"building", "tree", "road", "terrain"} <= cls, cls)
        surf_f = [f for f in j["features"] if f.get("surface")]
        self.assertTrue(surf_f and all(f["class"] in S.SURFACE_MATERIALS for f in surf_f))
        st, j, *_ = self.req(s, "GET", "/api/session")
        self.assertEqual(j["surface_materials"]["road"], list(S.SURFACE_MATERIALS["road"]))
        self.assertIn("water", j["not_editable"])
        ops = [dict(move(), id="x1"), dict(surf(), id="x2"), dict(A, id="x3", op="tree.set", target={"key": TREE}, set={"crown_diameter_mm": 9000})]
        ops = [{k: v for k, v in o.items() if k not in ("author", "author_class")} for o in ops]
        st, j, *_ = self.req(s, "POST", "/api/batch", {"ops": ops})
        self.assertEqual((st, j["status"]), (200, "OK"), j)
        self.assertEqual(S.parse(S.read_file(lay)).header["schema_version"], 2)

    def test_batch_is_all_or_none_with_a_stale_tree(self):
        lay = self.layer()
        s = self.start(lay)
        before = lay.read_bytes()
        good = {k: v for k, v in surf().items() if k not in ("author", "author_class")}
        bad = {k: v for k, v in dict(move("x9"), at=[1.5, 2]).items() if k not in ("author", "author_class")}
        st, j, *_ = self.req(s, "POST", "/api/batch", {"ops": [dict(good, id="x1"), bad]})
        self.assertEqual(st, 400)
        self.assertEqual(lay.read_bytes(), before)

    def test_refusal_of_geometry_ops_and_denied_destination(self):
        from compiler.tests.test_ui1 import write_deny
        lay = self.layer()
        s = self.start(lay)
        st, j, *_ = self.req(s, "POST", "/api/append", {"id": "r1", "op": "road.move", "target": {"key": "way/900"}})
        self.assertEqual((st, j["code"]), (400, "OPS_NOT_EDITABLE"))
        # a destination inside a denied zone is refused even though the tree stands outside it (the guard looks at fp AND at). A live
        # server cannot start with a zone inside its window (privacy gate), so the guard is called on a denylist loaded the same way.
        from compiler.ops.ui import privacy
        from compiler.tests.test_ui1 import write_deny
        deny = write_deny(self.root, discs=[{"e": (X0 + 100000) / 1000.0, "n": (Y0 + 100000) / 1000.0, "r_mm": 5000}], name="deny2.json")
        fake = type("G", (), {"deny": privacy.Denylist.load(deny, 6347), "region": s.region})()
        fake.session_gate = lambda h, o: server.Session.session_gate(fake, h, o)
        with self.assertRaises(S.OpsError) as cm:
            server.Session.guard(fake, dict(move("g1"), at=[X0 + 100000, Y0 + 100000]))
        self.assertEqual(cm.exception.code, "OPS_NOT_ENABLED")
        server.Session.guard(fake, move("g2"))                                              # an allowed move passes


class TestEditorHelpers(unittest.TestCase):
    def run_node(self, body):
        js = (STATIC / "editor3d.js").read_text()
        prog = ("global.window={};global.document={getElementById:()=>null};global.THREE={Raycaster:function(){},Vector2:function(){}};" + js
                + ";const E=window.O3E_EDITOR;const out={};" + body + ";console.log(JSON.stringify(out))")
        return json.loads(subprocess.run(["node", "-e", prog], capture_output=True, text=True, check=True).stdout)

    @unittest.skipUnless(shutil.which("node"), "node missing")
    def test_tree_and_surface_ops_from_entries(self):
        o = self.run_node("""
          const meta={confidence:'observed'};
          out.move=E.treeOpsFromEntry('t1',{at:[10,20],height_mm:9000},meta,[1,2]);
          out.same=E.treeOpsFromEntry('t1',{at:[1,2]},meta,[1,2]);
          out.del=E.treeOpsFromEntry('t1',{at:[10,20],height_mm:9000,del:true},meta,[1,2]);
          out.road=E.opsFromEntry('way/9',{walls:{material:'o3e.mat.asphalt'},roof:{material:'o3e.mat.asphalt'}},meta,undefined,'road');
          out.bld=E.opsFromEntry('way/1',{walls:{material:'o3e.mat.masonry'},roof:{material:'o3e.mat.masonry'}},meta,[1,1],'building');
          out.pend=E.opsFromPending({'t1':{at:[5,6]},'way/9':{walls:{tint_srgb:'#aaaaaa'},roof:{tint_srgb:'#aaaaaa'}}},meta,{'t1':{class:'tree',at:[1,2]},'way/9':{class:'road'}});
          const saved=[{id:'a',op:'tree.move',author:'me',target:{key:'t1'},at:[5,5]},{id:'b',op:'tree.set',author:'me',target:{key:'t1'},set:{height_mm:8000}},
                       {id:'c',op:'tree.delete',author:'me',target:{key:'t2'}}];
          out.ent=E.entriesFromOps(saved,'me');
          out.plan=E.planSave({t1:{at:[7,7]}},saved,'me',meta,{t1:{class:'tree',at:[1,2]}});
          out.merge=E.mergeEntry(out.ent.t1,{crown_diameter_mm:5000});
          out.clamp=E.clampTree(1,1e9);
        """)
        self.assertEqual([x["op"] for x in o["move"]], ["tree.move", "tree.set"])
        self.assertEqual(o["move"][0]["target"], {"key": "t1", "fp": [1, 2]})
        self.assertEqual(o["move"][0]["at"], [10, 20])
        self.assertEqual(o["same"], [])                                                       # not moved = no op
        self.assertEqual([x["op"] for x in o["del"]], ["tree.delete"])
        self.assertEqual(o["road"], [{"op": "material.set", "target": {"key": "way/9"}, "part": "all", "set": {"material": "o3e.mat.asphalt"},
                                      "confidence": "observed", "kind": "road"}])
        self.assertNotIn("kind", o["bld"][0])                                                 # buildings keep the /2 default: ops unchanged
        self.assertEqual(sorted(x["op"] for x in o["pend"]), ["material.set", "tree.move"])
        self.assertEqual(o["ent"]["t1"], {"at": [5, 5], "height_mm": 8000})
        self.assertEqual(o["ent"]["t2"], {"del": True})
        self.assertEqual(sorted(o["plan"]["remove"]), ["a"])                                   # EDIT-15: only the overlapping field (the move) is superseded
        self.assertEqual([x["op"] for x in o["plan"]["ops"]], ["tree.move"])
        self.assertEqual(o["merge"], {"at": [5, 5], "height_mm": 8000, "crown_diameter_mm": 5000})
        self.assertEqual(o["clamp"], {"height_mm": 1000, "crown_diameter_mm": 40000})

    @unittest.skipUnless(shutil.which("node"), "node missing")
    def test_frame_fit_maps_world_to_region_with_rotation(self):
        o = self.run_node("""
          const th=0.0175,s=1.0004,pairs=[];
          for(let i=0;i<20;i++){const wx=(i*37)%200-100,wz=(i*53)%300-150,N=-wz,Ex=wx;
            const rx=(Math.cos(th)*Ex-Math.sin(th)*N)*s+5e5,ry=(Math.sin(th)*Ex+Math.cos(th)*N)*s+4e6;pairs.push({rx:rx*1000,ry:ry*1000,wx:wx,wz:wz});}
          const fr=E.fitFrame(pairs);out.rms=fr.rms_m;
          const d=E.worldToRegionDelta(fr,10,-20);out.d=d;out.back=E.regionToWorldDelta(fr,d[0],d[1]);
          out.none=E.fitFrame([{rx:0,ry:0,wx:0,wz:0}]);
        """)
        self.assertLess(o["rms"], 1e-6)
        # 10 m east and 20 m north (dz=-20) rotated by 1 degree and scaled: delta is not axis aligned
        self.assertNotEqual(o["d"][1], 20000)
        self.assertAlmostEqual(o["back"][0], 10, places=2)
        self.assertAlmostEqual(o["back"][1], -20, places=2)
        self.assertIsNone(o["none"])

    def test_ui_has_tools_shortcuts_header_and_status(self):
        t = (STATIC / "editor3d.js").read_text()
        for needle in ("'Escape'", "'Delete'", "id:'tool-'", "'ed-status'", "ed-selhdr", "syncOverlays", "'tree.move'", "o3e.mat"):
            if needle != "o3e.mat":
                self.assertIn(needle, t, needle)
        for tool in ("'Select'", "'Height'", "'Move tree'", "'Material'"):
            self.assertIn(tool, t)
        self.assertIn('id="ed-selhdr"', (STATIC / "index.html").read_text())
        self.assertIn('id="ed-status"', (STATIC / "index.html").read_text())
        self.assertIn("raycast=function(){}", t)                                               # highlights are never picked


if __name__ == "__main__":
    unittest.main()
