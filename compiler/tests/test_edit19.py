"""EDIT-19: fail-first fixtures for the sealed public window and the independent bugs of the EDIT-17 review (findings 1-9).
Run: TMPDIR=/tmp nice <venv python> -m pytest -p no:cacheprovider compiler/tests/test_edit19.py   (compiles the toy region: one at a time)"""
import hashlib
import json
import os
import shutil
import struct
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

import numpy as np

from compiler import canon
from compiler.build import current_release
from compiler.ops import api, safeio, toy
from compiler.ops import schema as S
from compiler.ops.ui import privacy, server
from compiler.real import pipeline_real as PR
from compiler.tests.test_edit15 import A, H102, P, sha_of, wait_job
from compiler.tests.test_ui1 import CREATED, FAR_DISC, THREE, X0, Y0, write_deny

STATIC = Path(__file__).resolve().parents[1] / "ops" / "ui" / "static"


def split_glb(glb):
    jn = struct.unpack("<I", glb[12:16])[0]
    return json.loads(glb[20:20 + jn]), bytearray(glb[28 + jn:])


def join_glb(doc, binary):
    js = json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    return struct.pack("<4sII", b"glTF", 2, 28 + len(js) + len(binary)) + struct.pack("<I4s", len(js), b"JSON") + js \
        + struct.pack("<I4s", len(binary), b"BIN\x00") + bytes(binary)


class Sealed(P):
    """a started session plus helpers to forge releases that carry a CONSISTENT manifest (digest, name), so a refusal is for the
    property under test and not for a broken digest"""
    THREE = THREE

    def forge(self, glb=None, manifest=None, tag="f"):
        rel = current_release(self.out)
        m = json.loads((rel / "manifest.json").read_bytes())
        g = (rel / "visual.glb").read_bytes() if glb is None else glb
        if glb is not None:
            m["products"]["visual.glb"] = dict(m["products"]["visual.glb"], digest=canon.digest_bytes(g), size=len(g))
        if manifest:
            manifest(m)
        mb = json.dumps(m, sort_keys=True).encode()
        name = canon.hex_of(canon.digest_bytes(mb))
        d = self.root / "forged" / (tag + name[:8]) / name
        d.mkdir(parents=True, exist_ok=True)
        for f in rel.iterdir():
            if f.name not in ("manifest.json", "visual.glb"):
                shutil.copy(f, d / f.name)
        (d / "manifest.json").write_bytes(mb)
        (d / "visual.glb").write_bytes(g)
        return d, name

    def seal(self, **kw):
        reg = json.loads(self.region_path.read_bytes())
        deny = privacy.Denylist.load(write_deny(self.root, discs=[FAR_DISC], name="seal_deny.json", **kw), 6347)
        return privacy.Seal(reg, self.region_path.read_bytes(), self.root, deny)


class TestSealedWindow(Sealed):
    def test_clean_forged_copy_passes(self):                         # the helper itself is sound, so the refusals below are specific
        d, name = self.forge()
        self.seal().check_release(d, name=name)

    # ---- finding 1 (HIGH): geometry, not labels
    def test_f1_approved_label_with_geometry_in_a_denied_zone(self):
        rel = current_release(self.out)
        doc, binary = split_glb((rel / "visual.glb").read_bytes())
        node = next(n for n in doc["nodes"] if n["extras"]["class"] == "building")           # label and feature_id stay valid
        acc = doc["accessors"][doc["meshes"][node["mesh"]]["primitives"][0]["attributes"]["POSITION"]]
        v = doc["bufferViews"][acc["bufferView"]]
        arr = np.frombuffer(bytes(binary), "<f4", count=acc["count"] * 3, offset=v["byteOffset"]).reshape(-1, 3).copy()
        arr[:, 0] += 400.0                                                                    # 400 m east: where a zone would be
        binary[v["byteOffset"]:v["byteOffset"] + arr.nbytes] = arr.astype("<f4").tobytes()
        d, name = self.forge(join_glb(doc, binary))
        with self.assertRaises(privacy.PrivacyError) as cm:
            self.seal().check_release(d, name=name)
        self.assertIn("outside the window", str(cm.exception))

    def test_f1_closed_vocabulary_and_no_dark_bytes(self):
        rel = current_release(self.out)
        doc0, bin0 = split_glb((rel / "visual.glb").read_bytes())
        forged = []
        d1 = json.loads(json.dumps(doc0)); d1["nodes"][0]["extras"]["note"] = "anything"; forged.append(("extra key", d1, bin0))
        d2 = json.loads(json.dumps(doc0)); d2["nodes"][0]["translation"] = [900, 0, 0]; forged.append(("node transform", d2, bin0))
        d3 = json.loads(json.dumps(doc0)); d3["nodes"][0]["extras"]["key"] = "way/999"; forged.append(("label not in table", d3, bin0))
        d4 = json.loads(json.dumps(doc0)); d4["buffers"][0]["byteLength"] += 8; forged.append(("dark bytes", d4, bin0 + b"\x01" * 8))
        d5 = json.loads(json.dumps(doc0)); d5["asset"]["extras"]["o3e_frame"]["origin_q"][0] += 1; forged.append(("other frame", d5, bin0))
        d6 = json.loads(json.dumps(doc0)); d6["extensionsUsed"] = ["X"]; forged.append(("unknown member", d6, bin0))
        for label, doc, b in forged:
            d, name = self.forge(join_glb(doc, b), tag="v")
            with self.assertRaises(privacy.PrivacyError, msg=label):
                self.seal().check_release(d, name=name)

    def test_f1_denied_key_anywhere_in_the_glb_text(self):
        rel = current_release(self.out)
        doc, binary = split_glb((rel / "visual.glb").read_bytes())
        key = doc["nodes"][0]["extras"]["key"]
        d, name = self.forge()
        with self.assertRaises(privacy.PrivacyError):
            self.seal(keys=[key]).check_release(d, name=name)

    # ---- finding 2 (HIGH): manifest identity is compared
    def test_f2_manifest_crs_vertical_profile_frame_inputs_are_compared(self):
        muts = {"crs": lambda m: m["config"].__setitem__("crs_epsg", 32618),
                "vertical": lambda m: m["config"].__setitem__("vertical_epsg", 5702),
                "profile": lambda m: m["config"].__setitem__("profile", "nl"),
                "frame": lambda m: m["frame"].__setitem__("digest", "sha256:" + "0" * 64),
                "conversion": lambda m: m["config"].__setitem__("coordinate_conversion", {"x": 1}),
                "input digest": lambda m: m["inputs"][0].__setitem__("digest", "sha256:" + "1" * 64),
                "input missing": lambda m: m["inputs"].pop(),
                "extra input": lambda m: m["inputs"].append(dict(m["inputs"][0], name="other"))}
        for label, f in muts.items():
            d, name = self.forge(manifest=f, tag="m")
            with self.assertRaises(privacy.PrivacyError, msg=label):
                self.seal().check_release(d, name=name)

    def test_f2_name_must_be_the_manifest_digest(self):
        d, name = self.forge()
        with self.assertRaises(privacy.PrivacyError):
            self.seal().check_release(d, name="0" * 64)

    def test_session_exposes_one_seal_digest(self):
        s1, s2 = self.start(), self.start()
        j = self.req(s1, "GET", "/api/session")[1]
        self.assertRegex(j["seal"], r"^[0-9a-f]{64}$")
        self.assertEqual(j["seal"], self.req(s2, "GET", "/api/session")[1]["seal"])


class TestJob(Sealed):
    def _sess(self):
        lay = self.layer()
        api.append_op(lay, dict(H102, id="e1", **A))
        return self.start(lay)

    # ---- finding 3 (HIGH): rooted in the opened descriptor
    def test_f3_planted_link_before_the_child_resolves_its_path(self):
        sess = self._sess()
        victim = self.root / "victim19"
        victim.mkdir(exist_ok=True)
        real = safeio.clone_tree_links

        def hook(src_fd, dst_fd, skip=(), **kw):    # after the job directory exists the attacker (who can list <out>/_ui_compile) swaps its parent for a link
            real(src_fd, dst_fd, skip, **kw)
            if skip:
                cdir = self.out / "_ui_compile"
                jid = next(cdir.iterdir()).name
                os.rename(cdir, self.out / "_ui_compile_real")
                os.symlink(victim, cdir)
                (victim / jid).mkdir()
                shutil.copy(self.region_path, victim / jid / "compile.region.json")
        safeio.clone_tree_links = hook
        try:
            sess.jobs.start(sha_of(sess.layer))
            j = wait_job(sess)
        finally:
            safeio.clone_tree_links = real
            os.unlink(self.out / "_ui_compile")
            shutil.rmtree(self.out / "_ui_compile", ignore_errors=True)
            os.rename(self.out / "_ui_compile_real", self.out / "_ui_compile")
        outs = [p.name for d in victim.iterdir() for p in d.iterdir() if p.name != "compile.region.json"]
        self.assertEqual(outs, [], "the child compiled into a directory reached through a planted link")
        self.assertIn(j["status"], ("done", "failed"), j)          # the layer input is still read by contained pathname: failing closed is the right answer

    def test_f3_clone_refuses_a_planted_symlink_and_links_the_inspected_inode(self):
        src, dst = self.root / "clone_src", self.root / "clone_dst"
        src.mkdir(exist_ok=True); dst.mkdir(exist_ok=True)
        (src / "ok").write_bytes(b"x")
        os.symlink("/etc/passwd", src / "evil")
        sfd, dfd = os.open(src, os.O_RDONLY), os.open(dst, os.O_RDONLY)
        try:
            with self.assertRaises(safeio.SafeIOError):
                safeio.clone_tree_links(sfd, dfd)
        finally:
            os.close(sfd); os.close(dfd)
        os.unlink(src / "evil")
        sfd, dfd = os.open(src, os.O_RDONLY), os.open(dst / "..", os.O_RDONLY)
        try:
            shutil.rmtree(dst); dst.mkdir()
            dfd2 = os.open(dst, os.O_RDONLY)
            safeio.clone_tree_links(sfd, dfd2)
            os.close(dfd2)
        finally:
            os.close(sfd); os.close(dfd)
        self.assertEqual(os.stat(dst / "ok").st_ino, os.stat(src / "ok").st_ino)

    def test_f3_refused_job_leaves_nothing_on_disk(self):
        sess = self._sess()
        sess.seal.deny = privacy.Denylist(["way/103"], [], [], 6347)
        before = current_release(self.out).name
        sess.jobs.start(sha_of(sess.layer))
        j = wait_job(sess)
        self.assertEqual(j["status"], "failed", j)
        cdir = self.out / "_ui_compile"
        self.assertEqual(list(cdir.iterdir()) if cdir.exists() else [], [], "a refused job's directory (CURRENT, products) is still on disk")
        self.assertEqual(current_release(self.out).name, before)

    def test_job_release_is_checked_against_the_checked_layer(self):
        sess = self._sess()
        sess.jobs.start(sha_of(sess.layer))
        self.assertEqual(wait_job(sess)["status"], "done")


class TestLayerGate(Sealed):
    # ---- finding 4: denied identifier as an op id, postimage gating, no echo
    def _deny(self, *keys):
        return write_deny(self.root, discs=[FAR_DISC], keys=list(keys), name="d19.json")

    def test_f4_denied_identifier_as_op_id_is_refused_on_write(self):
        s = self.start(denylist_path=self._deny("r99c99"))
        n0 = s.layer.read_bytes()
        for oid in ("r99c99", "note-r99c99", "r99c99.x"):
            st, j, raw, _ = self.req(s, "POST", "/api/append", {"op": "note", "id": oid, "text": "hello"})
            self.assertEqual(st, 400, oid)
            self.assertNotIn(b"r99c99", raw)
        self.assertEqual(s.layer.read_bytes(), n0)

    def test_f4_replaced_layer_is_not_served_or_echoed_and_cannot_be_mutated(self):
        s = self.start(denylist_path=self._deny("r99c99"))
        api.append_op(s.layer, {"op": "note", "id": "r99c99", "text": "x", "author": "tester", "author_class": "owner"})   # a writer with no gate
        for path in ("/api/ops", "/api/diff", "/api/session"):
            st, j, raw, _ = self.req(s, "GET", path)
            self.assertGreaterEqual(st, 400, path)
            self.assertNotIn(b"r99c99", raw, path)
        b = sha_of(s.layer)
        st, j, raw, _ = self.req(s, "POST", "/api/append", {"op": "note", "id": "fine", "text": "ok", "base_sha": b})
        self.assertEqual(st, 400, "a benign op was appended to a layer that holds a denied identifier (only the incoming op was gated)")
        self.assertNotIn(b"r99c99", raw)

    def test_f4_egress_scan_withholds_any_body_with_a_denied_token(self):
        s = self.start()
        s.seal.deny = privacy.Denylist(["way/101"], [], [], 6347)            # a key that /api/features carries
        st, j, raw, _ = self.req(s, "GET", "/api/features")
        self.assertEqual(st, 500)
        self.assertNotIn(b"way/101", raw)

    # ---- finding 5: binding cannot see a denied record
    def test_f5_tree_delete_cannot_rebind_to_a_denied_tree(self):
        lay = self.layer()
        tree = next(f for f in self.start(lay).features["features"] if f["class"] == "tree")
        tk = tree["veg_key"]
        api.append_op(lay, dict(op="tree.delete", id="t2", target={"key": "r98c98", "fp": tree["at"]}, **A))
        reg = json.loads(self.region_path.read_bytes())
        res = api.check_layer(lay, reg, self.root)                                   # unfiltered: the op rebinds to the tree by distance
        self.assertEqual([(e["status"], e.get("key")) for e in res["binding"]["entries"]], [("REBOUND", tk)])
        keep = lambda k, x=None, y=None: not privacy.key_hit(privacy.Denylist([tk], [], [], 6347), k)
        with self.assertRaises(S.OpsError) as cm:                                    # filtered by the sealed window: the denied record is not a candidate
            api.check_layer(lay, reg, self.root, keep)
        self.assertEqual(cm.exception.code, "OPS_ORPHAN")
        self.assertNotIn(tk, json.dumps(cm.exception.problems))

    # ---- finding 6: typed validation before spatial math, coded errors
    BAD = [{"geom": {"ring": [[1, 2]], "holes": 1}}, {"at": [10 ** 400, 1]}, {"target": {"key": "way/102", "fp": [10 ** 400, 1]}},
           {"area": {"bbox": [10 ** 400, 0, 1, 1]}}, {"set": 1}, {"set": [[]]}, {"geom": 5}, {"geom": {"ring": 3}}]

    def test_f6_malformed_values_are_coded_errors_through_every_endpoint(self):
        s = self.start()
        b = self.base(s)
        bad500 = []
        for i, extra in enumerate(self.BAD):
            op = dict(H102, id=f"x{i}", **extra)
            for path, body in (("/api/append", dict(op, base_sha=b)), ("/api/validate", dict(op, base_sha=b)),
                               ("/api/batch", {"ops": [op], "base_sha": b})):
                st, j, raw, _ = self.req(s, "POST", path, body, base=False)
                if st >= 500 or (st == 200 and path != "/api/validate"):
                    bad500.append((path, extra, st))
                self.assertTrue(j is None or "status" in j)
        self.assertEqual(bad500, [])

    def test_f6_check_static_survives_set_1_and_nested_lists(self):
        hdr = {"schema": S.OPS_SCHEMA, "schema_version": 1, "layer": "t", "region": "x", "coords": "region_mm", "created": CREATED,
               "terms": S.TERMS_REF, "authors": ["tester"]}
        for sv in (1, [[]], [], "x", {"height_mm": [[]]}):
            ops = [dict(A, id="a", op="building.set", target={"key": "way/1"}, set=sv), dict(A, id="b", op="building.set", target={"key": "way/1"}, set={"levels": 2})]
            raw = b"".join(canon_line(o) for o in [hdr] + ops)
            doc = S.parse(raw)
            probs = S.check_static(doc)                                 # must not raise
            self.assertTrue(probs, sv)

    def test_f6_malformed_existing_document_is_a_coded_error(self):
        s = self.start()
        b = self.base(s)
        lay = s.layer
        hdr = lay.read_bytes().splitlines()[0]
        for sv in (b"1", b"[[]]"):
            lay.write_bytes(hdr + b"\n" + b'{"author":"tester","author_class":"owner","id":"a","op":"building.set","set":' + sv +
                            b',"target":{"key":"way/1"}}\n{"author":"tester","author_class":"owner","id":"b","op":"building.set","set":{"levels":2},"target":{"key":"way/1"}}\n')
            for method, path, body in (("GET", "/api/ops", None), ("GET", "/api/diff", None), ("GET", "/api/session", None),
                                       ("POST", "/api/check", {"base_sha": sha_of(lay)}), ("POST", "/api/append", dict(H102, id="n1", base_sha=sha_of(lay))),
                                       ("POST", "/api/remove", {"id": "a", "base_sha": sha_of(lay)})):
                st = self.req(s, method, path, body, base=False)[0]
                self.assertLess(st, 500, (path, sv))

    # ---- finding 9: one central SHA validator
    def test_f9_sha_is_validated_as_64_lower_hex_centrally(self):
        s = self.start()
        good = self.base(s)
        for bad in (good[:63], good.upper(), "g" * 64, good + "0", 5, None):
            self.assertFalse(api.valid_sha(bad))
        self.assertTrue(api.valid_sha(good))
        for path, body in (("/api/check", {}), ("/api/compile", {}), ("/api/append", dict(H102, id="n1")), ("/api/remove", {"id": "n1"}),
                           ("/api/batch", {"ops": [dict(H102, id="n1")]})):
            for bad in ("g" * 64, good.upper(), good[:63]):
                st = self.req(s, "POST", path, dict(body, base_sha=bad), base=False)[0]
                self.assertEqual(st, 400, (path, bad[:5]))
        with self.assertRaises(S.OpsError):
            api.append_op(s.layer, dict(H102, id="n2", **A), "g" * 64)

    def test_check_button_sends_the_sha(self):
        t = (STATIC / "app.js").read_text()
        self.assertIn("api('/api/check',{base_sha:S.sha})", t)

    def test_roof_preview_is_retyped(self):
        bb = [0, 0, 1000, 1000]
        self.assertEqual(privacy.typed_preview({"status": "flat", "reason": "rise_below_0.3m", "ridge_mm": 5}, bb)["reason"], "rise_below_0.3m")
        self.assertEqual(privacy.typed_preview({"status": "flat", "reason": "shell_check_failed: way/9 foo"}, bb)["reason"], "shell_check_failed")
        for bad in ({"status": "roof", "V": [[5000, 1, 1]], "T": []}, {"status": "roof", "V": [[1, 1, 1]], "T": [[0, 0, 9]]}, {"status": "x"}):
            with self.assertRaises(privacy.PrivacyError):
                privacy.typed_preview(bad, bb)


def canon_line(o):
    from compiler import canon as C
    return C.canonical_bytes(o) + b"\n"


# ---- finding 7: ONE reconciliation path in the page (runs the real app.js function under node)
class TestBrowserReconcile(unittest.TestCase):
    def run_js(self, status, intended, fresh, base):
        src = (STATIC / "app.js").read_text()
        a = src.index("function validOps")
        b = src.index("const S={session:null")
        prog = ("const S={sha:'" + base + "',ops:[]};function renderOps(){};"
                "async function api(p,body){ if(p==='/api/ops')return {ops:[],sha256:'" + fresh + "',_http:200};"
                "return " + json.dumps({"status": "ERROR", "code": "OPS_WRITE_UNCERTAIN" if status == 503 else "OPS_BAD_VALUE", "_http": status, "intended_sha256": intended}) + ";}\n"
                + src[a:b] + "\nmutate('/api/batch',{base_sha:'" + base + "'}).then(r=>console.log(r.state));")
        return subprocess.run(["node", "-"], input=prog, capture_output=True, text=True, check=True).stdout.strip()

    def test_f7_503_is_reconciled_by_comparing_fresh_sha_with_intended_and_base(self):
        self.assertEqual(self.run_js(503, "b" * 64, "b" * 64, "a" * 64), "applied")
        self.assertEqual(self.run_js(503, "b" * 64, "a" * 64, "a" * 64), "not-applied")
        self.assertEqual(self.run_js(503, "b" * 64, "c" * 64, "a" * 64), "changed")
        self.assertEqual(self.run_js(400, None, "a" * 64, "a" * 64), "refused")

    def test_f7_every_write_handler_uses_mutate(self):
        for f in ("app.js", "editor3d.js"):
            t = (STATIC / f).read_text()
            for path in ("/api/batch", "/api/append", "/api/remove"):
                import re
                self.assertEqual(re.findall(r"(?:H\.)?api\('" + path + "'", t), [], f"{f}: {path} bypasses mutate()")


# ---- finding 8: roof ops with the legacy block detail
class TestRoofLegacy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from compiler.tests.test_ui1 import SCRATCH
        SCRATCH.mkdir(parents=True, exist_ok=True)
        cls.root = Path(tempfile.mkdtemp(dir=SCRATCH, prefix="t_e19_"))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def test_f8_roof_op_with_building_detail_legacy_is_refused_explicitly(self):
        from compiler.ops import cli
        rp = toy.make_toy(self.root, osm_extra=[("way/106", (52, 114, 64, 126))])        # touches way/101
        reg = json.loads(rp.read_bytes())
        reg["params"].update({"roof_shapes": "ops", "building_detail": "osm_roof_shape"})
        lay = self.root / "toy" / "l8.ops.jsonl"
        api.new_layer(lay, "ui", reg["name"], CREATED, ["tester"])
        api.append_op(lay, dict(op="building.set", id="r1", target={"key": "way/101"}, set={"roof": {"shape": "gable", "pitch_deg": 10}}, **A))
        reg, side, _ = cli.pin_region(reg, lay, self.root)
        Path(str(lay) + ".provenance.json").write_text(json.dumps(side, sort_keys=True))
        r2 = self.root / "toy" / "l8.region.json"
        r2.write_text(json.dumps(reg, sort_keys=True))
        with self.assertRaises(S.OpsError) as cm:
            PR.compile_region(r2, self.root / "out_l8", self.root)
        self.assertEqual(cm.exception.code, "OPS_NOT_ENABLED")


if __name__ == "__main__":
    unittest.main()
