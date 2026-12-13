"""EDIT-29: repairs of the EDIT-28 review (research/places/edit27/REVIEW_EDIT28.md): full-string external keys, typed GLB materials, binary
literal scan (low-cost extra), manifest label pinning, the effective denylist path wired into CompileJobs, terminal status always set.
Run: TMPDIR=/tmp nice <venv python> -m pytest -p no:cacheprovider compiler/tests/test_edit29.py"""
import json
import os
import shutil
import struct
import threading
from pathlib import Path
from unittest import mock

import numpy as np

from compiler import canon
from compiler import product_formats as pf
from compiler.ops import export_package as EP
from compiler.ops import safeio
from compiler.ops.ui import compile_job, privacy, server
from compiler.tests import test_edit25 as T25
from compiler.tests.test_edit15 import sha_of, wait_job
from compiler.tests.test_edit19 import join_glb, split_glb
from compiler.tests.test_edit25 import DENIED, Pkg, pack_manifest, regen_arrow
from compiler.tests.test_edit27 import glb_with
from compiler.tests.test_ui1 import THREE


class TestExternalKeysFullString(Pkg):
    def test_free_text_after_a_valid_prefix_is_refused_for_every_branch(self):
        for src, key in (("syn-toy-osm", "way/101 note"), ("syn-toy-osm", "way/101\n"), ("org.osm.overpass", "way/101 note"),
                         ("org.osm.overpass", "coastline-sea:x private"), ("no.nvdb.bru", "123 private note"),
                         ("no.nvdb.bru", "123\n"), ("no.nvdb.bru", "lamp:no.nvdb.abc:x:1 note"), ("no.nvdb.vegnett", "123 private note"),
                         ("syn-toy-dem", "terrain-tile:E1N2 x"), ("syn-toy-veg", "tree:r1c2 x"), ("o3e.derived", "a:b note")):
            self.assertFalse(EP.external_key_ok(src, key), (src, key))
        for src, key in (("syn-toy-osm", "way/101"), ("org.osm.overpass", "coastline-sea:x"), ("no.nvdb.bru", "123-4"), ("syn-toy-veg", "tree:r1c2")):
            self.assertTrue(EP.external_key_ok(src, key), (src, key))

    def test_scanner_refuses_a_table_with_such_a_key(self):
        for key in ("way/101 note", "way/101\n"):
            def mut(r, k=key):
                r["external_keys"] = [[r["external_keys"][0][0], k]] + r["external_keys"][1:]
            files = pack_manifest(dict(self.files, **{"features.arrow": regen_arrow(self.files["features.arrow"], mut)}))
            self.refused_scan(files, repr(key))


class TestTypedMaterials(Pkg):
    def test_nested_material_content_is_dropped_and_scanner_refuses_it(self):
        glb = glb_with(self.files["visual.glb"], lambda d, b: d["materials"][0]["pbrMetallicRoughness"].__setitem__("privateNote", "424242"))
        self.assertIn(b"privateNote", glb)
        feats = pf.read_features_arrow(self.files["features.arrow"])["features"]
        table, expected = EP._table_expected(feats)
        privacy.check_glb(glb, table, privacy.Window(self.region), self.deny, expected)        # the structural gate accepts it
        self.refused_scan(pack_manifest(dict(self.files, **{"visual.glb": glb})), "nested material note")
        out = EP.build_package(self.forge_release(glb=glb, tag="mat"), self.region, self.deny)["visual.glb"]
        self.assertNotIn(b"privateNote", out)
        self.assertNotIn(b"424242", out)
        self.assertEqual(out, self.files["visual.glb"])

    def test_wrong_kinds_are_refused(self):
        for mut in (lambda d, b: d["materials"][0]["pbrMetallicRoughness"].__setitem__("metallicFactor", "0.5"),
                    lambda d, b: d["materials"][0]["pbrMetallicRoughness"].__setitem__("baseColorFactor", [1, 2]),
                    lambda d, b: d["materials"][0].__setitem__("doubleSided", 1)):
            glb = glb_with(self.files["visual.glb"], mut)
            self.refused_build(self.forge_release(glb=glb, tag="mk"))


class TestBinaryLiteral(Pkg):
    def test_denied_key_bytes_inside_position_data_are_refused(self):
        lit = DENIED.encode() + b"\x00\x00"                                # 12 bytes = one vertex of tiny finite floats near the origin
        self.assertEqual(len(lit), 12)

        def mut(doc, binary):
            ac = doc["accessors"][doc["meshes"][0]["primitives"][0]["attributes"]["POSITION"]]
            off = doc["bufferViews"][ac["bufferView"]]["byteOffset"]
            binary[off:off + 12] = lit
            pos = np.frombuffer(bytes(binary[off:off + ac["count"] * 12]), "<f4").reshape(-1, 3)
            ac["min"], ac["max"] = [float(v) for v in pos.min(axis=0)], [float(v) for v in pos.max(axis=0)]
        glb = glb_with(self.files["visual.glb"], mut)
        self.assertIn(lit[:10], glb)
        self.refused_scan(pack_manifest(dict(self.files, **{"visual.glb": glb})), "literal in POSITION")


class TestInputLabelsPinned(Pkg):
    def mutated(self, mut):
        m = json.loads(self.files["manifest.json"])
        mut(m)
        return dict(self.files, **{"manifest.json": json.dumps(m, sort_keys=True, separators=(",", ":")).encode()})

    def test_scan_refuses_unregistered_labels(self):
        self.refused_scan(self.mutated(lambda m: m["inputs"][0].__setitem__("licence_id", "424242")), "licence 424242")
        self.refused_scan(self.mutated(lambda m: m["inputs"][0].__setitem__("licence_id", "CC0-1.0x")), "licence other")
        EP.scan_package(self.mutated(lambda m: None), self.region, self.deny)

    def test_build_refuses_a_release_with_unregistered_licence(self):
        rel = self.rel
        sm = json.loads((rel / "manifest.json").read_bytes())
        sm["inputs"][0]["licence_id"] = "424242"
        mb = json.dumps(sm, sort_keys=True).encode()
        name = canon.hex_of(canon.digest_bytes(mb))
        d = self.root / "forged29" / name[:8] / name
        d.mkdir(parents=True)
        for f in rel.iterdir():
            shutil.copy(f, d / f.name)
        (d / "manifest.json").write_bytes(mb)
        self.refused_build(d)
        self.assertTrue(EP.input_label_ok("syn-toy-osm", "CC0-1.0"))


class TestDenylistPathWired(T25.TestCompileScratch):
    def test_custom_denylist_inside_out_disables_compile_and_is_not_cloned(self):
        out2 = self.root / "out_custom"
        shutil.rmtree(out2, ignore_errors=True)
        shutil.copytree(self.out, out2)
        dp = self.root / "private" / "denylist.json"
        for suffix in ("", ".sha256"):
            shutil.copy(str(dp) + suffix, str(out2 / "custom_deny.json") + suffix)
        lay = self.root / "toy" / "wired.ops.jsonl"
        from compiler.ops import api
        from compiler.tests.test_edit15 import A, H102
        from compiler.tests.test_ui1 import CREATED
        api.new_layer(lay, "ui", "o3e_toy", CREATED, ["tester"])
        api.append_op(lay, dict(H102, id="e1", **A))
        s = server.Session(self.region_path, lay, out2, self.root, "tester", "owner", out2 / "custom_deny.json", THREE)
        self.assertEqual(s.jobs.private_files[0], out2 / "custom_deny.json")
        self.assertFalse(s.jobs.enabled)
        # and the clone of a store OUTSIDE the tree that links the custom file by another name skips the inode (nlink == 1 included)
        f = self.root / "single_link.json"
        f.write_bytes(b"{}")
        jobs = compile_job.CompileJobs(self.out, self.root, s.region, s.layer, s.seal, threading.Lock(), deny_paths=(f,))
        st = os.stat(f)
        self.assertEqual(st.st_nlink, 1)
        self.assertIn((st.st_dev, st.st_ino), jobs._private_inodes())


class TestTerminalStatus(T25.TestCompileScratch):
    def test_oserror_in_the_absence_check_still_ends_failed(self):
        s = self.session("oserr")
        real = os.stat

        def stat(path, *a, **kw):
            if str(path).startswith(".o3e-scope-"):
                raise PermissionError("denied")
            return real(path, *a, **kw)
        with mock.patch.object(compile_job.os, "stat", stat), mock.patch.object(compile_job.shutil, "rmtree", lambda *a, **k: None):
            s.jobs.start(sha_of(s.layer))
            j = wait_job(s, 120)
        self.assertEqual(j["status"], "failed", j)
        for p in self.root.glob(".o3e-scope-*"):
            shutil.rmtree(p, ignore_errors=True)

    def test_job_dir_deletion_failure_is_failed_and_remembered(self):
        s = self.session("jd")
        real = shutil.rmtree

        def keep(path, *a, **kw):
            if len(str(path)) == 16 and kw.get("dir_fd") is not None:
                return None
            return real(path, *a, **kw)
        with mock.patch.object(compile_job.shutil, "rmtree", keep):
            s.jobs.start(sha_of(s.layer))
            j = wait_job(s, 600)
        self.assertEqual(j["status"], "failed", j)
        self.assertIn("directory", j["message"])
        self.assertIsNone(s.jobs.compiled_glb(j["id"]))
        self.assertIsNotNone(s.jobs.last_dir, "a directory that could not be removed is remembered for the next job")
        shutil.rmtree(self.out / "_ui_compile", ignore_errors=True)


for _n in vars(T25.TestCompileScratch):
    for _c in (TestDenylistPathWired, TestTerminalStatus):
        if _n.startswith("test_") and _n not in vars(_c):
            setattr(_c, _n, None)
del _c, _n
