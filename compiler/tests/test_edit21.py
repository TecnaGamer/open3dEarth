"""EDIT-21: end-to-end fail-first fixtures for the six findings of the EDIT-20 review (research/places/edit21/FINDINGS.md).
Run: TMPDIR=/tmp nice <venv python> -m pytest -p no:cacheprovider compiler/tests/test_edit21.py"""
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np

from compiler import canon
from compiler import product_formats as pf
from compiler.build import current_release
from compiler.ops import api, toy
from compiler.ops import schema as S
from compiler.ops.ui import privacy, server
from compiler.real import pipeline_real as PR
from compiler.real import products_real as PRD
from compiler.tests.test_edit15 import A, H102, P, sha_of, wait_job
from compiler.tests.test_edit19 import STATIC, Sealed, join_glb, split_glb
from compiler.tests.test_ui1 import Base, CREATED, FAR_DISC, THREE, X0, Y0, SCRATCH, write_deny

SHIFT_Q = 400 * 2 ** 17                    # ~400 m in ECEF quanta (2^-17 m)


def far_tree_toy(root, name="o3e_toy"):
    """the toy region plus one tree ~400 m outside the window (a 'private-zone' tree: its key is on NO key denylist)"""
    rp = toy.make_toy(root, name=name)
    reg = json.loads(rp.read_bytes())
    spec = reg["inputs"]["veg_obs"]
    vp = Path(root) / spec["path"]
    doc = json.loads(vp.read_bytes())
    bb = reg["bbox_mm"]
    x, y = bb[2] + 400_000, bb[3] + 400_000
    doc["trees"].append({"key": "r77c77", "class": "tree", "x_mm": x, "y_mm": y, "centroid_mm": [x, y], "height_mm": 9100,
                         "crown_diameter_mm": 4200, "crown_area_mm2": 25000000, "rough_mm": 500})
    doc["stats"]["trees"] = len(doc["trees"])
    vp.write_text(json.dumps(doc, sort_keys=True, indent=0))
    toy._sidecar(vp)
    old = spec["sha256"].removeprefix("sha256:")
    new = hashlib.sha256(vp.read_bytes()).hexdigest()
    rp.write_text(json.dumps(reg, sort_keys=True, indent=1).replace(old, new))       # the pin AND the CRS declaration that names the file
    return rp, (x, y)


class TestScopedCompile(unittest.TestCase):
    """finding 1: a compile job binds only against window-cut source records; the existence of an out-of-window or private tree is not observable"""

    MUTATING = Base.MUTATING

    @classmethod
    def setUpClass(cls):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        cls.root = Path(tempfile.mkdtemp(dir=SCRATCH, prefix="t_e21_"))
        cls.region_path, (cls.tx, cls.ty) = far_tree_toy(cls.root)
        cls.out = cls.root / "out_base"
        PR.compile_region(cls.region_path, cls.out, cls.root)
        # a zone ON that tree (but a key list that does not name it): the window itself stays far from it
        write_deny(cls.root, discs=[{"e": cls.tx / 1000.0, "n": cls.ty / 1000.0, "r_mm": 20000}])
        cls.n = 0

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def session(self, key):
        type(self).n += 1
        lay = self.root / "toy" / f"s{type(self).n}.ops.jsonl"
        api.new_layer(lay, "ui", "o3e_toy", CREATED, ["tester"])
        api.append_op(lay, dict(op="tree.delete", id="t1", target={"key": key}, **A))
        return server.Session(self.region_path, lay, self.out, self.root, "tester", "owner", None, THREE)

    def test_f1_private_tree_by_exact_key_is_exactly_as_absent_as_a_missing_key(self):
        res = {}
        for label, key in (("private", "r77c77"), ("absent", "r88c88")):
            s = self.session(key)
            b = sha_of(s.layer)
            res[label] = {"check": self._check(s, b), "job": self._job(s, b)}
        self.assertEqual(res["private"]["check"], res["absent"]["check"], "the check tells a private tree from an absent one")
        self.assertEqual(res["private"]["job"], res["absent"]["job"], "the compile tells a private tree from an absent one")
        self.assertEqual(res["private"]["job"][0], "failed")

    def _check(self, s, b):
        try:
            s.check_json(b)
            return "ok"
        except S.OpsError as e:
            return (e.code, e.args[0] if e.args else None)

    def _job(self, s, b):
        s.jobs.start(b)                           # directly: the compile child itself must scope its binding, not only the pre-check
        j = wait_job(s)
        return (j["status"], j.get("message"))

    def test_f1_compile_endpoint_requires_a_passing_check_of_the_same_layer(self):
        import threading
        s = self.session("r88c88")
        threading.Thread(target=s.httpd.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (s.httpd.shutdown(), s.httpd.server_close()))
        st, j, raw, _ = Base.req(self, s, "POST", "/api/compile", {"base_sha": sha_of(s.layer)})
        self.assertGreaterEqual(st, 400, raw)
        self.assertIsNone(s.jobs.json(), "a job started although the layer does not pass its check")

    def test_f1_nothing_but_the_gated_package_is_retained_after_a_job(self):
        lay = self.root / "toy" / "keep.ops.jsonl"
        api.new_layer(lay, "ui", "o3e_toy", CREATED, ["tester"])
        api.append_op(lay, dict(H102, id="e1", **A))
        s = server.Session(self.region_path, lay, self.out, self.root, "tester", "owner", None, THREE)
        b0 = s.seal.digest
        s.jobs.start(sha_of(lay))
        j = wait_job(s)
        self.assertEqual(j["status"], "done", j)
        cdir = self.out / "_ui_compile"
        self.assertEqual(list(cdir.iterdir()) if cdir.exists() else [], [], "the job's store / ops report is still on disk after the job")
        self.assertEqual(s.seal.digest, b0, "the startup seal changed when a job finished (EDIT-21 5)")
        self.assertTrue(s.jobs.compiled_glb(j["id"]))


class TestPackage(Sealed):
    """finding 2: the shareable package is verified end to end; findings 3 and 5 at the release boundary"""

    def forge2(self, glb=None, arrow=None, manifest=None, tag="g"):
        rel = current_release(self.out)
        m = json.loads((rel / "manifest.json").read_bytes())
        g = (rel / "visual.glb").read_bytes() if glb is None else glb
        a = (rel / "features.arrow").read_bytes() if arrow is None else arrow
        for nm, raw in (("visual.glb", g), ("features.arrow", a)):
            m["products"][nm] = dict(m["products"][nm], digest=canon.digest_bytes(raw), size=len(raw))
        if manifest:
            manifest(m)
        mb = json.dumps(m, sort_keys=True).encode()
        name = canon.hex_of(canon.digest_bytes(mb))
        d = self.root / "forged2" / (tag + name[:8]) / name
        d.mkdir(parents=True, exist_ok=True)
        for f in rel.iterdir():
            if f.name not in ("manifest.json", "visual.glb", "features.arrow"):
                shutil.copy(f, d / f.name)
        (d / "manifest.json").write_bytes(mb)
        (d / "visual.glb").write_bytes(g)
        (d / "features.arrow").write_bytes(a)
        return d, name

    def refused(self, d, name, msg=""):
        with self.assertRaises(privacy.PrivacyError, msg=msg):
            self.seal(keys=["way/424242"]).check_release(d, name=name)

    def test_f2_arrow_only_vertex_mutation_is_refused(self):
        rel = current_release(self.out)
        parsed = pf.read_features_arrow((rel / "features.arrow").read_bytes())
        blobs = []
        for i, f in enumerate(parsed["features"]):
            r = json.loads(pf.feature_record_bytes(f))
            if i == 0:
                pq = np.array(r["positions_q"], dtype=np.int64).reshape(-1, 3)
                pq[:, 0] += SHIFT_Q
                r["positions_q"] = pq.ravel().tolist()
            blobs.append(canon.canonical_bytes(r))
        arrow = pf.features_arrow(blobs, parsed["frame_record"])
        d, name = self.forge2(arrow=arrow)
        self.refused(d, name, "features.arrow with a vertex 400 m away passed (the GLB is untouched)")

    def test_f2_glb_declared_bounds_must_be_the_bytes(self):
        rel = current_release(self.out)
        doc, binary = split_glb((rel / "visual.glb").read_bytes())
        ac = next(a for a in doc["accessors"] if "min" in a)
        ac["max"] = [v + 5000.0 for v in ac["max"]]
        d, name = self.forge2(join_glb(doc, binary))
        self.refused(d, name, "an accessor max that the vertices do not have passed")

    def test_f2_every_renderable_row_needs_a_node_and_every_node_a_row(self):
        rel = current_release(self.out)
        feats = pf.read_features(rel)
        frame = privacy.Window(json.loads(self.region_path.read_bytes())).frame
        drop = next(f for f in feats if len(f["positions_q"]) and len(f["triangles"]))
        sub = [f for f in feats if f["feature_id"] != drop["feature_id"]]
        glb = PRD.visual_glb(sub, frame)                       # a self-consistent GLB that simply omits one renderable row
        d, name = self.forge2(glb)
        self.refused(d, name, "a GLB that omits a renderable row passed")
        full = PRD.visual_glb(feats, frame)                    # and the honest rebuild passes (the fixtures are sound)
        d, name = self.forge2(full, tag="ok")
        self.seal().check_release(d, name=name)

    def test_f2_material_extras_and_gltf_text_are_scanned_decoded(self):
        rel = current_release(self.out)
        doc, binary = split_glb((rel / "visual.glb").read_bytes())
        doc["materials"][0]["extras"] = {"note": "way/424242"}          # a denied key that is on NO feature of the release
        js = json.dumps(doc, sort_keys=True, separators=(",", ":")).encode().replace(b"way/424242", b"\\u0077ay/424242")   # ASCII-escaped spelling
        glb = _glb_from_json(js, binary)
        d, name = self.forge2(glb)
        self.refused(d, name, "an escaped spelling of a denied key in material extras passed")
        doc["materials"][0]["extras"] = {"note": "\uff57\uff41\uff59/424242"}                                       # full-width spelling
        d, name = self.forge2(join_glb(doc, binary), tag="fw")
        self.refused(d, name, "a full-width spelling of a denied key in material extras passed")

    def test_f5_duplicate_input_names_derived_products_and_frame_record(self):
        muts = {"duplicate input name": lambda m: m["inputs"].append(dict(m["inputs"][0])),
                "derived products": lambda m: m["config"].__setitem__("derived_products", {"markings": {"options": {"a": 1}, "inputs": []}}),
                "frame record": lambda m: m["frame"]["record"].__setitem__("max_extent_mm", 1)}
        for label, f in muts.items():
            d, name = self.forge2(manifest=f, tag="m")
            self.refused(d, name, label)

    def test_f5_startup_ops_input_is_bound_to_the_layer_it_starts_with(self):
        reg = json.loads(self.region_path.read_bytes())
        reg["inputs"]["ops"] = {"path": "toy/x.ops.jsonl", "source_id": "ops-x", "kind": "ops"}
        deny = privacy.Denylist.load(write_deny(self.root, discs=[FAR_DISC], name="d_ops.json"), 6347)
        seal = privacy.Seal(reg, b"{}", self.root, deny)
        d, name = self.forge2(manifest=lambda m: m["inputs"].append({"name": "ops", "digest": "sha256:" + "5" * 64, "source_id": "ops-x"}), tag="o")
        with self.assertRaises(privacy.PrivacyError):
            seal.check_startup(d, "6" * 64)
        seal.check_startup(d, "5" * 64)
        with self.assertRaises(privacy.PrivacyError):                    # a release built with a layer, started with NO layer binding
            seal.check_startup(d, None)


def _glb_from_json(js: bytes, binary) -> bytes:
    import struct
    js = js + b" " * (-len(js) % 4)
    return struct.pack("<4sII", b"glTF", 2, 28 + len(js) + len(binary)) + struct.pack("<I4s", len(js), b"JSON") + js \
        + struct.pack("<I4s", len(binary), b"BIN\x00") + bytes(binary)


class TestScanner(Sealed):
    """finding 3: decoded keys and values at BOTH boundaries, exact boundaries for references"""
    KEY = "way/424242"

    def deny(self):
        return privacy.Denylist([self.KEY, "tree:r55c55"], [], [], 6347)

    def test_f3_reference_boundaries(self):
        d = self.deny()
        for t in ("way/424242", "ref/way/424242", "see /way/424242/x", "tree:r55c55", "r55c55", "x way/424242#a", "WAY/424242"):
            self.assertTrue(d.text_denied(t), t)
        for t in ("way/4242421", "away/424242", "way/42424", "r55c556"):
            self.assertFalse(d.text_denied(t), t)

    def test_f3_escaped_and_fullwidth_spellings_at_the_response_boundary(self):
        seal = privacy.Seal(json.loads(self.region_path.read_bytes()), b"{}", self.root, self.deny())
        for body in (json.dumps({"x": "\uff57\uff41\uff59/424242"}), '{"x":"\\u0077ay/424242"}', json.dumps({"\uff57ay/424242": 1})):
            with self.assertRaises(privacy.PrivacyError, msg=body):
                seal.egress(body.encode())
        seal.egress(b'{"x":"way/4242421"}')

    def test_f3_layer_boundary_decoded_text_and_reference_forms(self):
        seal = privacy.Seal(json.loads(self.region_path.read_bytes()), b"{}", self.root, self.deny())
        hdr = {"coords": "region_mm", "region": "o3e_toy", "authors": ["tester"]}
        for txt in ("see ref/way/424242", "\uff57\uff41\uff59/424242", "way\u200b/424242"):
            with self.assertRaises(privacy.PrivacyError, msg=txt):
                seal.check_layer(hdr, [{"op": "note", "id": "n1", "text": txt}])
        seal.check_layer(hdr, [{"op": "note", "id": "n1", "text": "way/4242421"}])


class TestStartup(Sealed):
    """finding 4"""

    def test_f4_header_is_gated_before_the_locked_write(self):
        p = write_deny(self.root, discs=[FAR_DISC], keys=["tester"], name="d_author.json")
        lay = self.root / "toy" / "never.ops.jsonl"
        with self.assertRaises(server.StartError):
            server.Session(self.region_path, lay, self.out, self.root, "tester", "owner", p, THREE)
        self.assertFalse(lay.exists(), "the layer file was written before its header was gated")

    def test_f4_startup_errors_never_quote_a_member_name(self):
        p = write_deny(self.root, discs=[FAR_DISC], keys=["way/424242"], name="d_dup.json")
        lay = self.root / "toy" / "dup.ops.jsonl"
        good = self.layer().read_bytes().splitlines()[0]
        lay.write_bytes(good + b"\n" + b'{"id":"a","op":"note","way/424242":1,"way/424242":2}\n')
        with self.assertRaises(server.StartError) as cm:
            server.Session(self.region_path, lay, self.out, self.root, "tester", "owner", p, THREE)
        self.assertNotIn("424242", str(cm.exception))


class TestBrowser(unittest.TestCase):
    """finding 6: the reconciliation read is validated before it changes any state"""

    def run_js(self, ops_body, base="a" * 64, intended=None):
        src = (STATIC / "app.js").read_text()
        a, b = src.index("function validOps"), src.index("const S={session:null")
        prog = ("const S={sha:'" + base + "',ops:['keep'],marker:1};function renderOps(){S.rendered=1;};"
                "async function api(p,body){ if(p==='/api/ops')return " + json.dumps(ops_body) + ";"
                "return {status:'ERROR',code:'OPS_WRITE_UNCERTAIN',_http:503,intended_sha256:" + json.dumps(intended) + "};}\n"
                + src[a:b] + "\nmutate('/api/batch',{base_sha:'" + base + "'}).then(r=>console.log(JSON.stringify([r.state,S.sha,S.ops,!!S.rendered])));")
        return json.loads(subprocess.run(["node", "-"], input=prog, capture_output=True, text=True, check=True).stdout)

    def test_f6_an_error_response_is_not_a_snapshot(self):
        for body in ({"status": "ERROR", "code": "INTERNAL", "_http": 500},                       # refused read
                     {"status": "ERROR", "_http": 500, "ops": [], "sha256": "b" * 64},            # error body that still carries fields
                     {"_http": 200, "ops": [], "sha256": "short"}):
            state, sha, ops, rendered = self.run_js(body, intended="b" * 64)
            self.assertEqual(state, "unknown", body)
            self.assertEqual((sha, ops, rendered), ("a" * 64, ["keep"], False), "local state changed from an error response")

    def test_f6_undo_record_is_kept_while_the_outcome_is_unknown(self):
        t = (STATIC / "editor3d.js").read_text()
        i = t.index("Undo outcome UNKNOWN")
        self.assertIn("undo record is kept", t[i:i + 200])
        self.assertNotIn("P.saves=[]", t[i - 80:i])


if __name__ == "__main__":
    unittest.main()
