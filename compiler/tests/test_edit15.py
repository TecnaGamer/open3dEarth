"""EDIT-15: reproduction (fail-first) and regression tests for the 20 EDIT-13 review findings on the editor stack.
Every test plants an input or fixture; nothing here is a mock of the code under test except where a test says so.
Run: TMPDIR=/tmp nice <venv python> -B -m pytest -p no:cacheprovider compiler/tests/test_edit15.py  (heavy: compiles; one at a time)"""
import json
import os
import struct
import time
import unittest
from pathlib import Path

from compiler import product_formats as pf
from compiler.build import current_release
from compiler.ops import api, bind, toy
from compiler.ops import schema as S
from compiler.ops import safeio
from compiler.ops.ui import privacy, server
from compiler.real import pipeline_real as PR
from compiler.tests.test_ui1 import Base, CREATED, FAR_DISC, THREE, X0, Y0, write_deny

A = {"author": "tester", "author_class": "owner", "confidence": "observed"}
H102 = {"op": "building.set", "target": {"key": "way/102"}, "set": {"height_mm": 12000}}


def sha_of(p):
    return api.sha256_hex(Path(p).read_bytes())


def wait_job(sess, secs=600):
    t0 = time.time()
    while time.time() - t0 < secs:
        j = sess.jobs.json()
        if j and j["status"] != "running":
            return j
        time.sleep(0.5)
    raise AssertionError("job did not finish")


class P(Base):
    THREE = THREE

    def post(self, sess, path, body, **kw):
        return self.req(sess, "POST", path, body, **kw)

    def base(self, sess):
        return self.req(sess, "GET", "/api/ops")[1]["sha256"]


class TestPrivacyGate(P):
    # ---- finding 1: the gate must check what is served, and the release must be the region's
    def test_f1_release_of_another_region_is_refused(self):
        rp2 = toy.make_toy(self.root, name="o3e_toy2")
        out2 = self.root / "out_other"
        PR.compile_region(rp2, out2, self.root)
        with self.assertRaises(server.StartError):
            server.Session(self.region_path, self.layer(), out2, self.root, "tester", "owner", None, self.THREE)

    def test_f1_release_with_other_bbox_is_refused(self):
        reg = json.loads(self.region_path.read_bytes())
        reg["bbox_mm"] = [v + 1_000_000 for v in reg["bbox_mm"]]
        rp = self.root / "toy" / "shifted.region.json"
        rp.write_text(json.dumps(reg, sort_keys=True))
        with self.assertRaises(server.StartError):
            server.Session(rp, self.layer(), self.out, self.root, "tester", "owner", None, self.THREE)

    def test_f1_denied_key_of_an_unlisted_class_is_refused(self):
        rel = current_release(self.out)
        recs = pf.read_features_arrow((rel / "features.arrow").read_bytes())["features"]
        cl = next(r for r in recs if r["class"] == "road_centerline")
        p = write_deny(self.root, discs=[FAR_DISC], keys=[cl["external_keys"][0][1]], name="deny_cl.json")
        with self.assertRaises(server.StartError):
            server.Session(self.region_path, self.layer(), self.out, self.root, "tester", "owner", p, self.THREE)

    def test_f1_glb_node_with_denied_key_is_refused(self):
        def glb(extras):
            js = json.dumps({"asset": {"version": "2.0"}, "nodes": [{"name": "f1", "extras": extras}]}).encode()
            js += b" " * (-len(js) % 4)
            return struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(js)) + struct.pack("<I4s", len(js), b"JSON") + js
        deny = privacy.Denylist(["way/9"], [], [], 6347)
        self.assertTrue(hasattr(privacy, "check_glb"))
        privacy.check_glb(glb({"feature_id": "f1", "key": "way/1"}), {"f1": {"way/1"}}, deny)           # clean: passes
        for bad in ({"feature_id": "f1", "key": "way/9"}, {"feature_id": "zz", "key": "way/1"}, {"feature_id": "f1", "key": "way/2"}):
            with self.assertRaises(privacy.PrivacyError):
                privacy.check_glb(glb(bad), {"f1": {"way/1"}}, deny)

    # ---- findings 2 and 3: the compile job
    def _job_layer(self):
        lay = self.layer()
        api.append_op(lay, dict(H102, id="e1", **A))
        return lay

    def test_f2_current_is_not_advanced_before_the_privacy_check(self):
        sess = self.start(self._job_layer())
        before = current_release(self.out).name
        d = privacy.Denylist(["way/103"], [], [], 6347)
        sess.deny = sess.jobs.deny = d
        sess.jobs.start(sha_of(sess.layer))
        j = wait_job(sess)
        self.assertEqual(j["status"], "failed", j)
        self.assertEqual(current_release(self.out).name, before, "live CURRENT advanced although the compiled release was refused")

    def test_f3_symlinked_compile_dir_is_not_followed(self):
        lay = self._job_layer()
        sess = self.start(lay)
        victim = self.root / "victim_dir"
        victim.mkdir(exist_ok=True)
        import shutil
        shutil.rmtree(self.out / "_ui_compile", ignore_errors=True)
        os.symlink(victim, self.out / "_ui_compile")
        try:
            sess.jobs.start(sha_of(sess.layer))
            wait_job(sess)
            self.assertEqual(list(victim.iterdir()), [], "the compile wrote through a planted symlink")
        finally:
            os.unlink(self.out / "_ui_compile")

    def test_f3_hardlinked_snapshot_is_not_overwritten(self):
        lay = self._job_layer()
        sess = self.start(lay)
        victim = self.root / "victim_file"
        victim.write_bytes(b"precious")
        d = self.out / "_ui_compile" / sha_of(lay)[:16]
        d.mkdir(parents=True, exist_ok=True)
        os.link(victim, d / "snapshot.ops.jsonl")
        sess.jobs.start(sha_of(sess.layer))
        wait_job(sess)
        self.assertEqual(victim.read_bytes(), b"precious")

    # ---- findings 4 and 5: the op log and the diagnostics
    def test_f4_existing_layer_with_denied_target_refuses_start(self):
        lay = self.layer()
        api.append_op(lay, dict(H102, id="e1", target={"key": "way/999"}, **A))
        p = write_deny(self.root, discs=[FAR_DISC], keys=["way/999"], name="deny_op.json")
        with self.assertRaises(server.StartError):
            server.Session(self.region_path, lay, self.out, self.root, "tester", "owner", p, self.THREE)

    def test_f4_ops_and_diff_do_not_expose_a_denied_op_written_later(self):
        lay = self.layer()
        sess = self.start(lay)
        sess.deny = sess.jobs.deny = privacy.Denylist(["way/103"], [], [], 6347)
        api.append_op(lay, dict(H102, id="e2", target={"key": "way/103"}, **A))          # a cooperating writer that has no guard
        for path in ("/api/ops", "/api/diff"):
            st, j, raw, _ = self.req(sess, "GET", path)
            self.assertNotIn(b"way/103", raw, path)
            self.assertGreaterEqual(st, 400, path)

    def test_f4_check_does_not_reveal_a_denied_tree_key(self):
        lay = self.layer()
        sess = self.start(lay)
        tree = next(f for f in sess.features["features"] if f["class"] == "tree")
        tk = tree["veg_key"]
        sess.deny = sess.jobs.deny = privacy.Denylist([tk, "tree:" + tk], [], [], 6347)
        op = dict(op="tree.set", id="t1", target={"key": "r99c99", "fp": tree["at"]}, set={"height_mm": 8000}, **A)
        api.append_op(lay, op)
        st, j, raw, _ = self.post(sess, "/api/check", {"base_sha": self.base(sess)})
        self.assertNotIn(tk.encode(), raw)

    def test_f4_compile_error_text_is_not_the_child_stderr(self):
        sess = self.start(self._job_layer())
        sess.jobs.data_root = self.root / "nonexistent_root_for_error"
        sess.jobs.start(sha_of(sess.layer))
        j = wait_job(sess)
        self.assertEqual(j["status"], "failed")
        self.assertNotIn("Traceback", j.get("message", ""))
        self.assertNotIn(str(self.root), j.get("message", ""))

    def test_f5_wgs84_layer_is_refused_in_a_browser_session(self):
        import pyproj
        lon, lat = pyproj.Transformer.from_crs("EPSG:6347", "EPSG:4326", always_xy=True).transform(X0 + 1000.0, Y0 + 150.0)
        lay = self.root / "toy" / "wgs.ops.jsonl"
        api.new_layer(lay, "ui", "o3e_toy", CREATED, ["tester"], coords="wgs84_e7")
        api.append_op(lay, dict(op="tree.add", id="w1", at=[int(lon * 1e7), int(lat * 1e7)], set={"height_mm": 8000, "crown_diameter_mm": 4000}, **A))
        with self.assertRaises(server.StartError):
            server.Session(self.region_path, lay, self.out, self.root, "tester", "owner", None, self.THREE)

    # ---- findings 17, 18, 19
    def test_f17_bad_input_is_never_a_500(self):
        sess = self.start()
        b = self.base(sess)
        ok = dict(H102, id="x1")
        bodies = [("/api/batch", {"ops": [dict(ok, id={"a": 1})], "base_sha": b}), ("/api/batch", {"ops": [dict(ok, target={"key": ["z"]})], "base_sha": b}),
                  ("/api/batch", {"ops": [dict(ok, set="x")], "base_sha": b}), ("/api/batch", {"ops": [dict(ok, at=[1.5, 2])], "base_sha": b}),
                  ("/api/batch", {"ops": [[1]], "base_sha": b}), ("/api/batch", {"ops": [ok], "remove": [["q"]], "base_sha": b}),
                  ("/api/batch", {"ops": [dict(ok, area={"bbox": [1, 2, 3]})], "base_sha": b}),
                  ("/api/batch", {"ops": [dict(ok, op=["building.set"])], "base_sha": b}), ("/api/batch", {"ops": [dict(ok, confidence={})], "base_sha": b}),
                  ("/api/batch", {"ops": [dict(ok, geom=7)], "base_sha": b}), ("/api/batch", {"ops": [dict(ok, target={"key": "way/102", "fp": "ab"})], "base_sha": b}),
                  ("/api/batch", {"ops": [dict(ok, target={"key": "way/102", "fp": [10 ** 30, 1]})], "base_sha": b}),
                  ("/api/append", dict(ok, target=5, base_sha=b)), ("/api/append", dict(ok, set={"height_mm": {}}, base_sha=b)),
                  ("/api/validate", dict(ok, area=[1], base_sha=b)), ("/api/remove", {"id": ["a"], "base_sha": b}), ("/api/remove", {"id": "x", "base_sha": 5}),
                  ("/api/roof-preview", {"key": 5}), ("/api/roof-preview", {"key": "way/101", "roof": 7}), ("/api/roof-preview", {"key": "way/101", "roof": {"shape": []}})]
        bad = [(p, bd, self.post(sess, p, bd)[0]) for p, bd in bodies]
        self.assertEqual([x for x in bad if x[2] >= 500], [])

    def test_f17_append_does_not_silently_repair_an_invalid_header(self):
        lay = self.layer()
        raw = lay.read_bytes().replace(b'"schema_version":1', b'"schema_version":7')
        self.assertNotEqual(raw, lay.read_bytes())
        lay.write_bytes(raw)
        with self.assertRaises(S.OpsError):
            api.append_op(lay, dict(H102, id="e1", **A))
        self.assertEqual(lay.read_bytes(), raw)

    def test_f18_post_replace_failure_is_reported_as_uncertain_with_the_sha(self):
        lay = self.layer()
        sess = self.start(lay)
        b = self.base(sess)
        real = os.fsync
        import stat

        def flaky(fd):
            if stat.S_ISDIR(os.fstat(fd).st_mode):
                raise OSError(5, "injected directory fsync failure")
            return real(fd)
        safeio.os = type("o", (), {"__getattr__": lambda s, n: getattr(os, n), "fsync": staticmethod(flaky)})()
        try:
            st, j, raw, _ = self.post(sess, "/api/batch", {"ops": [dict(H102, id="e1")], "base_sha": b})
        finally:
            safeio.os = os
        self.assertEqual(j.get("code"), "OPS_WRITE_UNCERTAIN", j)
        self.assertEqual(j.get("intended_sha256"), sha_of(lay))

    def test_f18_pre_replace_failure_is_a_plain_error_and_writes_nothing(self):
        lay = self.layer()
        sess = self.start(lay)
        b, before = self.base(sess), lay.read_bytes()
        real = os.fsync

        def bad(fd):
            raise OSError(5, "injected file fsync failure")
        safeio.os = type("o", (), {"__getattr__": lambda s, n: getattr(os, n), "fsync": staticmethod(bad)})()
        try:
            st, j, raw, _ = self.post(sess, "/api/batch", {"ops": [dict(H102, id="e1")], "base_sha": b})
        finally:
            safeio.os = os
        self.assertNotEqual(j.get("code"), "OPS_WRITE_UNCERTAIN", j)
        self.assertEqual(lay.read_bytes(), before)

    def test_f19_every_mutation_needs_base_sha(self):
        lay = self.layer()
        sess = self.start(lay)
        b = self.base(sess)
        self.assertEqual(self.post(sess, "/api/append", dict(H102, id="e1"), base=False)[0], 400)
        self.assertEqual(self.post(sess, "/api/batch", {"ops": [dict(H102, id="e1")]}, base=False)[0], 400)
        self.assertEqual(self.post(sess, "/api/remove", {"id": "e1"}, base=False)[0], 400)
        self.assertEqual(self.post(sess, "/api/check", {}, base=False)[0], 400)
        self.assertEqual(self.post(sess, "/api/compile", {}, base=False)[0], 400)
        self.assertEqual(self.post(sess, "/api/append", dict(H102, id="e1", base_sha=b))[0], 200)


class TestBind(unittest.TestCase):
    def test_f6_three_ops_on_one_tree_after_rebinding_conflict(self):
        mk = lambda i, f: dict(A, id=i, op="tree.set", target={"key": "gone" + i}, set={f: 5000})
        o1, o2, o3 = mk("a", "height_mm"), mk("b", "crown_diameter_mm"), mk("c", "height_mm")
        ents = [{"op": i, "status": "REBOUND", "key": "T"} for i in "abc"]
        probs = bind.tree_conflicts(ents, {"a": o1, "b": o2, "c": o3})
        self.assertTrue(any(p["op"] == "c" for p in probs), probs)


# ======================================================================================================================
# compiler-side: findings 7, 8, 9, 16
# ======================================================================================================================
import shutil
import tempfile

import numpy as np
import shapely

from compiler.real import buildings_detail as BD
from compiler.tests.test_edit10 import load_glb, semantic
from compiler.tests.test_ui1 import SCRATCH


class TestCompilerOptIn(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        cls.root = Path(tempfile.mkdtemp(dir=SCRATCH, prefix="t_e15_"))
        cls.n = 0

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def region(self, name="o3e_toy", extra=(), params=None, tagfix=None):
        rp = toy.make_toy(self.root, name=name, osm_extra=extra)
        if tagfix:
            osm = self.root / "toy" / name / "overpass.json"
            d = json.loads(osm.read_text())
            for e in d["elements"]:
                if "way/%d" % e["id"] in tagfix:
                    e["tags"].update(tagfix["way/%d" % e["id"]])
            osm.write_text(json.dumps(d, sort_keys=True, indent=0))
            toy._sidecar(osm, licence_id="CC0-1.0")
        reg = json.loads(rp.read_bytes())
        reg["params"].update(params or {})
        rp.write_text(json.dumps(reg, sort_keys=True, indent=1))
        return rp

    def compile(self, rp, ops, paint=False, out=None, tag="c"):
        from compiler.ops import cli
        type(self).n += 1
        reg = json.loads(rp.read_bytes())
        if ops is not None:
            lay = self.root / "toy" / f"{tag}{self.n}.ops.jsonl"
            api.new_layer(lay, "ui", reg["name"], CREATED, ["tester"])
            for o in ops:
                api.append_op(lay, dict(o, **A))
            reg, side, _ = cli.pin_region(reg, lay, self.root)
            Path(str(lay) + ".provenance.json").write_text(json.dumps(side, sort_keys=True))
        if paint:
            reg["visual"] = {"paint_materials": True}
        r2 = self.root / "toy" / f"{tag}{self.n}.region.json"
        r2.write_text(json.dumps(reg, sort_keys=True))
        res = PR.compile_region(r2, out or self.root / f"out_{tag}{self.n}", self.root)
        return Path(res["release_dir"]) / "visual.glb"

    # ---- 7
    def test_f7_surface_paint_is_in_the_visual_cache_key(self):
        rp = self.region()
        out = self.root / "out_f7"
        road = lambda tint: [dict(op="material.set", id="r1", target={"key": "way/900"}, kind="road", part="all",
                                  set={"material": "o3e.mat.asphalt_red", "tint_srgb": tint})]
        a = self.compile(rp, road("#aa0000"), True, out, "f7a").read_bytes()
        b = self.compile(rp, road("#00aa00"), True, out, "f7b").read_bytes()
        self.assertTrue(a != b, "the second compile served the first one's cached GLB")

    # ---- 8
    def test_f8_legacy_roof_path_is_byte_identical_to_the_pre_roof_shapes_code(self):
        fx = json.loads((Path(__file__).parent / "fixtures_edit15_legacy_roofs.json").read_text())
        out = []
        for c in fx:
            shape, w, h, ang = c["case"]
            g = shapely.affinity.rotate(shapely.box(0, 0, w, h), ang, origin=(0, 0))
            m = BD.osm_roof_model(g, {"roof:shape": shape}, 3.0, 5.0)
            out.append({"case": c["case"], "model": None if m is None else {
                "faces": [[repr(f.fid), [repr(tuple(map(float, q))) for q in (f.poly.exterior.coords if f.poly is not None else [])],
                           [repr(float(x)) for x in np.ravel(f.plane)]] for f in m.faces],
                "lines": [[repr(tuple(map(float, q))) for q in l.coords] for l in m.lines],
                "attrs": {k: repr(v) for k, v in sorted(m.attrs.items())}}})
        self.assertEqual(json.loads(json.dumps(out)), fx)

    # ---- 9
    def test_f9_ops_mode_never_remeshes_untargeted_members_of_a_block(self):
        extra = [("way/106", (52, 114, 64, 126))]               # touches way/101 at one corner vertex: one block
        rp = self.region(extra=extra, params={"roof_shapes": "ops"})
        base = semantic(*load_glb(self.compile(rp, None, False, None, "f9b")))
        edit = semantic(*load_glb(self.compile(rp, [dict(op="building.set", id="r1", target={"key": "way/101"},
                                                         set={"roof": {"shape": "gable", "pitch_deg": 10}})], False, None, "f9e")))
        gb = {k: v for k, v in base.items()}
        changed = sorted(k for k in gb if gb[k] != edit[k])
        feats = {}
        g, _ = load_glb(self.compile(rp, None, False, None, "f9n"))
        for n in g["nodes"]:
            feats[n["name"]] = n["extras"]["key"]
        self.assertEqual([feats.get(k, k) for k in changed], ["way/101"])

    def test_f9_a_source_roof_edit_tag_does_not_mark_a_roof_as_edited(self):
        tag = {"way/104": {"roof:shape": "gabled", "o3e:roof_edit": "1"}}
        rp = self.region(params={"roof_shapes": "ops"}, tagfix=tag)
        base = semantic(*load_glb(self.compile(rp, None, False, None, "f9t0")))
        rp2 = self.region(params={"roof_shapes": "ops"})
        plain = semantic(*load_glb(self.compile(rp2, None, False, None, "f9t1")))
        # the tagged building is meshed exactly like the untagged one: no roof from a tag of the source in ops mode
        self.assertEqual({k: v[1] for k, v in base.items()}, {k: v[1] for k, v in plain.items()})

    # ---- 16
    def test_f16_steep_roof_faces_are_painted_as_roof(self):
        rp = self.region(params={"roof_shapes": "ops"})
        ops = [dict(op="building.set", id="r1", target={"key": "way/105"}, set={"roof": {"shape": "gable", "height_mm": 20000, "orientation_deg": 0}}),
               dict(op="material.set", id="m1", target={"key": "way/105"}, part="roof", set={"material": "o3e.mat.masonry", "tint_srgb": "#ff0000"})]
        g, bn = load_glb(self.compile(rp, ops, True, None, "f16"))
        node = next(n for n in g["nodes"] if n["extras"].get("key") == "way/105")
        prims = g["meshes"][node["mesh"]]["primitives"]
        roof = [p for p in prims if g["materials"][p["material"]].get("extras", {}).get("o3e_material")]
        self.assertTrue(roof, "no painted roof primitive")
        a = g["accessors"][roof[0]["indices"]]
        self.assertGreaterEqual(a["count"] // 3, 4, "steep roof faces (about 76 deg) were classified as walls")


class TestClientModel(unittest.TestCase):
    """findings 15 (explicit removal, field-level supersede keeping metadata); runs the real editor3d.js under node"""
    def run_js(self, body):
        import subprocess
        js = (Path(__file__).resolve().parents[1] / "ops" / "ui" / "static" / "editor3d.js").read_text()
        prog = ("global.window={};global.document={getElementById:()=>null};global.THREE={Raycaster:function(){},Vector2:function(){}};" + js +
                ";const E=window.O3E_EDITOR;" + body)
        return json.loads(subprocess.run(["node", "-e", prog], capture_output=True, text=True, check=True).stdout)

    def test_f15_supersede_only_overlapping_fields_and_keep_metadata(self):
        o = self.run_js("""
          const saved=[{id:'a',op:'building.set',author:'me',intent:'enrich',confidence:'inferred',why:'old',target:{key:'k'},set:{height_mm:9000}},
                       {id:'b',op:'material.set',author:'me',intent:'style',confidence:'observed',target:{key:'k'},part:'walls',set:{material:'o3e.mat.masonry'}}];
          const plan=E.planSave({k:{roof_colour:'#aa0000'}},saved,'me',{confidence:'observed',intent:'correct'},{});
          console.log(JSON.stringify(plan))""")
        self.assertEqual(o["remove"], [])                          # nothing overlaps: both older ops (and their metadata) stay untouched
        self.assertEqual([x["op"] for x in o["ops"]], ["building.set"])
        o = self.run_js("""
          const saved=[{id:'a',op:'building.set',author:'me',intent:'enrich',confidence:'inferred',why:'old',target:{key:'k'},set:{height_mm:9000,roof_colour:'#112233'}}];
          const plan=E.planSave({k:{height_mm:12000}},saved,'me',{confidence:'observed',intent:'correct'},{});
          console.log(JSON.stringify(plan))""")
        self.assertEqual(o["remove"], ["a"])
        keep = [x for x in o["ops"] if x["set"].get("roof_colour")][0]
        self.assertEqual((keep["intent"], keep["confidence"], keep["why"]), ("enrich", "inferred", "old"))   # the kept field keeps ITS metadata
        self.assertEqual([x for x in o["ops"] if x["set"].get("height_mm")][0]["intent"], "correct")

    def test_f15_explicit_removal_of_a_saved_field(self):
        o = self.run_js("""
          const saved=[{id:'b',op:'material.set',author:'me',target:{key:'k'},part:'all',set:{material:'o3e.mat.masonry',tint_srgb:'#112233'}}];
          const pend={k:{walls:{material:null,tint_srgb:null},roof:{tint_srgb:null}}};
          const eff=E.mergeEntry(E.entriesFromOps(saved).k,pend.k);
          const plan=E.planSave(pend,saved,'me',{confidence:'observed'},{});
          console.log(JSON.stringify({eff:eff,plan:plan}))""")
        self.assertEqual(o["eff"], {"roof": {"material": "o3e.mat.masonry"}})        # the pending removal overrides the saved field
        self.assertEqual(o["plan"]["remove"], ["b"])
        self.assertEqual([(x["part"], x["set"]) for x in o["plan"]["ops"]], [("roof", {"material": "o3e.mat.masonry"})])


if __name__ == "__main__":
    unittest.main()
