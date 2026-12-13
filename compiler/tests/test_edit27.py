"""EDIT-27: the package guarantee made literal (research/places/edit27/GUARANTEE.md): regenerated GLB, per-class attribute allowlists, typed
external keys and manifest values, public-projection digests, publication race, compile scope ordering. Each test fails against the code of
commit d0214fd (see SCORES.md). Run: TMPDIR=/tmp nice <venv python> -m pytest -p no:cacheprovider compiler/tests/test_edit27.py"""
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from compiler import canon
from compiler import product_formats as pf
from compiler.build import current_release
from compiler.ops import export_package as EP
from compiler.ops import safeio, toy
from compiler.ops.ui import compile_job, privacy, server
from compiler.real import pipeline_real as PR
from compiler.tests.test_edit15 import sha_of, wait_job
from compiler.tests.test_edit19 import join_glb, split_glb
from compiler.tests import test_edit25 as T25
from compiler.tests.test_edit25 import DENIED, Pkg, pack_manifest, regen_arrow
from compiler.tests.test_ui1 import FAR_DISC, SCRATCH, write_deny

LEAK = "way/777777"


def glb_with(files_glb, mutate):
    doc, binary = split_glb(files_glb)
    mutate(doc, binary)
    doc["buffers"][0]["byteLength"] = len(binary)
    return join_glb(doc, binary)


def add_view(doc, binary, raw, comp, typ, count):
    """append a buffer view (4-aligned) and an accessor over `raw`; -> accessor index"""
    assert len(binary) % 4 == 0 and len(raw) % 4 == 0
    doc["bufferViews"].append({"buffer": 0, "byteOffset": len(binary), "byteLength": len(raw), "target": 34962})
    doc["accessors"].append({"bufferView": len(doc["bufferViews"]) - 1, "componentType": comp, "count": count, "type": typ})
    binary.extend(raw)
    return len(doc["accessors"]) - 1


def with_attr(arrow, cls, key, value):
    def mut(r):
        if r["class"] == cls and not any(k == key for k, _ in r["attributes"]):
            r["attributes"] = sorted(r["attributes"] + [[key, value]])
    return regen_arrow(arrow, mut)


class TestGlbRegeneration(Pkg):
    """finding 1: the visual product is REGENERATED; bytes the renderer does not need cannot carry a record id"""

    def normal_mutant(self, text):
        def mut(doc, binary):
            prim = doc["meshes"][0]["primitives"][0]
            n = doc["accessors"][prim["attributes"]["POSITION"]]["count"]
            raw = (text.encode() * (n * 12 // len(text) + 1))[:n * 12]
            prim["attributes"]["NORMAL"] = add_view(doc, binary, raw, 5126, "VEC3", n)
        return glb_with(self.files["visual.glb"], mut)

    def test_normal_buffer_carrying_an_id_is_refused_and_never_rebuilt(self):
        glb = self.normal_mutant(LEAK + " ")
        self.assertIn(LEAK.encode(), glb)
        w = privacy.Window(self.region)
        feats = pf.read_features_arrow(self.files["features.arrow"])["features"]
        table, expected = EP._table_expected(feats)
        privacy.check_glb(glb, table, w, self.deny, expected)               # the old gate (JSON only; normals: shape and finiteness) accepts it
        self.refused_scan(pack_manifest(dict(self.files, **{"visual.glb": glb})), "a normal buffer with an id passed the scanner")
        pkg = EP.build_package(self.forge_release(glb=glb, tag="nrm"), self.region, self.deny)       # the builder REGENERATES: no source byte
        for n, raw in pkg.items():
            self.assertNotIn(b"777777", raw, n)
        regen = EP.regen_glb(glb)                                           # normals are recomputed from the geometry alone
        doc, binary = split_glb(regen)
        nrm = doc["accessors"][doc["meshes"][0]["primitives"][0]["attributes"]["NORMAL"]]
        v = doc["bufferViews"][nrm["bufferView"]]
        arr = np.frombuffer(bytes(binary), "<f4", count=nrm["count"] * 3, offset=v["byteOffset"]).reshape(-1, 3)
        self.assertTrue(np.isfinite(arr).all())
        self.assertTrue(np.allclose(np.linalg.norm(arr, axis=1), 1.0, atol=1e-5))

    def test_unused_index_accessor_is_dropped_and_scanner_wants_canonical_bytes(self):
        def mut(doc, binary):
            raw = np.arange(12, dtype="<u4").tobytes()                      # values below the vertex count: the old gate allows an unused list
            doc["bufferViews"].append({"buffer": 0, "byteOffset": len(binary), "byteLength": len(raw), "target": 34963})
            doc["accessors"].append({"bufferView": len(doc["bufferViews"]) - 1, "componentType": 5125, "count": 12, "type": "SCALAR"})
            binary.extend(raw)
        glb = glb_with(self.files["visual.glb"], mut)
        feats = pf.read_features_arrow(self.files["features.arrow"])["features"]
        table, expected = EP._table_expected(feats)
        privacy.check_glb(glb, table, privacy.Window(self.region), self.deny, expected)
        self.refused_scan(pack_manifest(dict(self.files, **{"visual.glb": glb})), "an unused accessor passed")
        self.assertEqual(EP.build_package(self.forge_release(glb=glb, tag="unused"), self.region, self.deny)["visual.glb"], self.files["visual.glb"])

    def test_glb_strings_follow_the_identifier_rule(self):
        for label, mut in (("material name", lambda d, b: d["materials"][0].__setitem__("name", "paint " + LEAK)),
                           ("material extras", lambda d, b: d["materials"][0].__setitem__("extras", {"note": LEAK})),
                           ("generator", lambda d, b: d["asset"].__setitem__("generator", "x " + LEAK)),
                           ("z_rule", lambda d, b: d["nodes"][0]["extras"].__setitem__("z_rule", "r " + LEAK))):
            glb = glb_with(self.files["visual.glb"], mut)
            self.refused_scan(pack_manifest(dict(self.files, **{"visual.glb": glb})), label)
            try:                                                            # a builder either refuses the source or rebuilds without the string
                pkg = EP.build_package(self.forge_release(glb=glb, tag="gs"), self.region, self.deny)
            except EP.Refused:
                continue
            self.assertNotIn(b"777777", pkg["visual.glb"], label)


class TestAttributeAllowlists(Pkg):
    """finding 2: per-class allowlists, typed external keys, value hardening"""

    def test_norway_identifier_attributes_are_not_shared(self):
        arrow = (self.rel / "features.arrow").read_bytes()
        for key, val, cls in (("nvdb_bru", "272321214", "road"), ("nvdb_bru_members", "272321214,272321215", "road"),
                              ("refline_site", "bru272321214", "road"), ("nvdb_bridge", "272321214", "road"),
                              ("refline_owner", "bru272321214", "road"), ("osm_ref_bygningsnr", "117834824", "building"),
                              ("coastline_ways", LEAK, "road"), ("sources", "org.osm.furniture:node/10757899554", "tree")):
            src = with_attr(arrow, cls, key, val)
            self.assertIn(val.encode(), src)
            self.refused_scan(pack_manifest(dict(self.files, **{"features.arrow": with_attr(self.files["features.arrow"], cls, key, val)})), key)
            pkg = EP.build_package(self.forge_release(arrow=src, tag="n" + key[:6]), self.region, self.deny)
            self.assertNotIn(val.encode(), pkg["features.arrow"], key)
            self.assertEqual(pkg["features.arrow"], self.files["features.arrow"], key + ": dropped attributes leave the package unchanged")

    def test_road_name_and_ref_free_text_is_typed(self):
        arrow = (self.rel / "features.arrow").read_bytes()
        bad = ["Lane " + LEAK, "Road way/424242suffix", "Road way/42\n4242", "Rd 424242", "A way / 5 B", "x" * 200, "ctl\x01", "Road ​way/9"]
        for t in bad:
            src = with_attr(arrow, "building", "osm_name", t)
            self.refused_scan(pack_manifest(dict(self.files, **{"features.arrow": with_attr(self.files["features.arrow"], "building", "osm_name", t)})), repr(t))
            pkg = EP.build_package(self.forge_release(arrow=src, tag="nm"), self.region, self.deny)
            self.assertEqual(pkg["features.arrow"], self.files["features.arrow"], repr(t) + ": the failing value is dropped")
        good = EP.build_package(self.forge_release(arrow=with_attr(arrow, "building", "osm_name", "Toy Hall"), tag="ok"), self.region, self.deny)
        self.assertIn(b"Toy Hall", good["features.arrow"])

    def test_denied_id_spellings_in_values(self):
        deny = EP.FoldedDenylist([DENIED], [], [], 6347)
        for t in ("way/424242suffix", "way/42\n4242", "WAY/424242", "x way/424242 y", "w​ay/424242"):
            self.assertTrue(deny.text_denied(t), repr(t))
            self.assertTrue(deny.obj_denied({"k": t}), repr(t))
        self.assertTrue(deny.obj_denied({"level": 424242}, numeric=True))    # the integer variant (feature values)
        self.assertTrue(deny.obj_denied(["a", "b 424242"], numeric=True))
        self.assertFalse(deny.obj_denied({"level": 4242, "w": True}, numeric=True))
        self.assertFalse(deny.obj_denied({"byteOffset": 424242, "sha": "sha256:" + "a" * 20 + "424242" + "b" * 38}), "JSON structure numbers are not ids")
        self.assertFalse(deny.obj_denied(["obs-" + "c" * 20 + "424242" + "d" * 38], numeric=True), "digests are not ids")
        self.assertFalse(deny.text_denied("way/12"))
        old = privacy.Denylist([DENIED], [], [], 6347)                       # the pre-EDIT-27 token rule misses the suffix spelling
        self.assertFalse(old.text_denied("way/424242suffix"))
        # in a feature: denied integer under an allowlisted int attribute is refused by the build (output scan) and by the scanner
        arrow = (self.rel / "features.arrow").read_bytes()
        src = regen_arrow(arrow, lambda r: r["attributes"].__setitem__(slice(None), [["level", 424242]] + [a for a in r["attributes"] if a[0] != "level"])
                          if r["class"] == "building" else None)
        self.refused_build(self.forge_release(arrow=src, tag="int"))

    def test_external_keys_are_typed(self):
        arrow = self.files["features.arrow"]
        for label, src, key in (("unknown source", "org.example.evil", "way/101"), ("key with text", "org.osm.overpass", "way/101 note"),
                                ("osm key on a tile source", "no.hoydedata.dtm1", "way/101"), ("newline", "org.osm.overpass", "way/101\n"),
                                ("fullwidth", "org.osm.overpass", "ｗay/101")):
            def mut(r, s=src, k=key):
                if r["class"] == "building":
                    r["external_keys"] = [[s, k]] + r["external_keys"][1:]
            self.refused_scan(pack_manifest(dict(self.files, **{"features.arrow": regen_arrow(arrow, mut)})), label)
        for s in ("syn-toy-osm",):
            self.assertTrue(EP.external_key_ok(s, "way/101"))
        self.assertFalse(EP.external_key_ok("syn-toy-osm", "way/101#"))
        self.assertTrue(EP.external_key_ok("org.osm.overpass", "coastline-sea:bergen_slice1#bank"))

    def test_every_class_attribute_is_typed_and_unknown_class_refused(self):
        self.assertTrue(all(isinstance(v, frozenset) and v for v in EP.CLASS_ATTRS.values()))
        forbidden = {"nvdb_bru", "nvdb_bru_members", "refline_site", "coastline_ways", "corridor_v1", "removed_on_structures", "nvdb_portal_structures",
                     "bag3d_part_ids", "nvdb_bridge", "refline_owner", "sources", "detect_key", "osm_ref_bygningsnr"}
        for c, keys in EP.CLASS_ATTRS.items():
            self.assertFalse(keys & forbidden, c)
        arrow = regen_arrow(self.files["features.arrow"], lambda r: r.__setitem__("class", "secret_site") if r["class"] == "tree" else None)
        self.refused_scan(pack_manifest(dict(self.files, **{"features.arrow": arrow})), "unknown class")


class TestManifestPinning(Pkg):
    """finding 5"""

    def mutated(self, mut):
        m = json.loads(self.files["manifest.json"])
        mut(m)
        return dict(self.files, **{"manifest.json": json.dumps(m, sort_keys=True, separators=(",", ":")).encode()})

    def test_values_are_pinned(self):
        m = json.loads(self.files["manifest.json"])
        self.assertEqual(m["compiler"], EP.PKG_COMPILER)
        self.assertEqual(m["builders"], EP.PKG_BUILDERS)
        for label, mut in (("compiler id", lambda x: x.__setitem__("compiler", LEAK)),
                           ("compiler other text", lambda x: x.__setitem__("compiler", "9.9.9")),
                           ("builder extra key", lambda x: x["builders"].__setitem__("collision", "collision-o3col@2")),
                           ("builder value", lambda x: x["builders"].__setitem__("visual", "visual-glb-real@1")),
                           ("digest text", lambda x: x["inputs"][0].__setitem__("digest", "not-a-hash")),
                           ("digest wrong", lambda x: x["inputs"][0].__setitem__("digest", "sha256:" + "0" * 64)),
                           ("licence text", lambda x: x["inputs"][0].__setitem__("licence_id", "x " + LEAK)),
                           ("source id", lambda x: x["inputs"][0].__setitem__("source_id", "org.example.evil")),
                           ("input name", lambda x: x["inputs"][0].__setitem__("name", "private-notes"))):
            self.refused_scan(self.mutated(mut), label)
        EP.scan_package(self.mutated(lambda x: None), self.region, self.deny)

    def test_input_digest_is_derived_from_package_features_only(self):
        m = json.loads(self.files["manifest.json"])
        recs = [EP.project_record(r) for r in EP._records(pf.read_features_arrow(self.files["features.arrow"]))]
        for i in m["inputs"]:
            self.assertEqual(i["digest"], EP.input_digest(i["name"], i["source_id"], recs))
        rel_inputs = json.loads((self.rel / "manifest.json").read_bytes())["inputs"]
        self.assertTrue({i["digest"] for i in m["inputs"]}.isdisjoint({i["digest"] for i in rel_inputs}), "no full-source digest is shared")


class TestPublicProjection(unittest.TestCase):
    """finding 3, covered case: only a record OUTSIDE the window differs (loader -> scene -> export); the release manifests differ, the three
    package files do not"""

    @classmethod
    def setUpClass(cls):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        cls.base = Path(tempfile.mkdtemp(dir=SCRATCH, prefix="t_e27_"))
        cls.pk = {}
        cls.rel = {}
        outside = (toy.SIZE + 60, 10, toy.SIZE + 90, 40)
        for tag, extra in (("a", ()), ("b", (("way/555", outside),)), ("c", (("way/556", (toy.SIZE + 300, 200, toy.SIZE + 340, 240)),))):
            root = cls.base / tag
            root.mkdir()
            rp = toy.make_toy(root, osm_extra=extra)
            out = root / "out"
            PR.compile_region(rp, out, root)
            write_deny(root, discs=[FAR_DISC], keys=[DENIED])
            region = json.loads(rp.read_bytes())
            deny = EP.FoldedDenylist.of(privacy.Denylist.load(root / "private" / "denylist.json", 6347))
            rel = current_release(out)
            cls.rel[tag] = json.loads((rel / "manifest.json").read_bytes())
            cls.pk[tag] = EP.build_package(rel, region, deny)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.base, ignore_errors=True)

    def test_release_inputs_differ_but_all_three_package_files_are_equal(self):
        d = lambda t: {i["name"]: i["digest"] for i in self.rel[t]["inputs"]}
        self.assertNotEqual(d("a")["osm"], d("b")["osm"], "the fixture must change the full input digest")
        for n in EP.FILES:
            self.assertEqual(self.pk["a"][n], self.pk["b"][n], n)
            self.assertEqual(self.pk["a"][n], self.pk["c"][n], n)

    def test_observation_ids_follow_projection(self):
        feats = pf.read_features_arrow(self.pk["a"]["features.arrow"])["features"]
        for f in feats:
            self.assertEqual(f["observations"], EP.obs_ids(EP.project_record(json.loads(pf.feature_record_bytes(f)))))


class TestPublicationRace(Pkg):
    """finding 4"""

    def dest(self, name):
        d = self.root / "pub27" / name
        d.parent.mkdir(exist_ok=True)
        shutil.rmtree(d, ignore_errors=True)
        return d

    def leftovers(self, d):
        return [p.name for p in d.parent.iterdir() if p.name.startswith("." + d.name + ".")]

    def test_empty_destination_created_between_stat_and_rename_is_never_replaced(self):
        d = self.dest("race1")
        real = EP._publish_rename

        def racing(pfd, tmp, name):
            os.mkdir(d)                                                     # an empty directory appears after the existence check
            return real(pfd, tmp, name)
        with mock.patch.object(EP, "_publish_rename", racing):
            with self.assertRaises(EP.Refused):
                EP.write_package(self.files, d)
        self.assertEqual(os.listdir(d), [], "the other party's empty directory was replaced or filled")
        self.assertEqual(self.leftovers(d), [])

    def test_swapped_staging_directory_is_not_published_or_deleted(self):
        d = self.dest("race2")
        evil = {}

        def swap(got):                                                     # between verification and publication
            tmp = next(p for p in d.parent.iterdir() if p.name.startswith("." + d.name + "."))
            moved = tmp.with_name(tmp.name + ".moved")
            os.rename(tmp, moved)
            os.mkdir(tmp)
            (tmp / "manifest.json").write_bytes(b"evil")
            evil.update(tmp=tmp, moved=moved)
        with self.assertRaises(EP.Refused):
            EP.write_package(self.files, d, check=swap)
        self.assertFalse(d.exists(), "a swapped directory was published")
        self.assertEqual((evil["tmp"] / "manifest.json").read_bytes(), b"evil", "the swapped-in directory was deleted by our cleanup")
        shutil.rmtree(evil["tmp"], ignore_errors=True)
        shutil.rmtree(evil["moved"], ignore_errors=True)

    def test_staged_bytes_are_verified_through_the_descriptor(self):
        d = self.dest("race3")
        real = safeio.write_in_dir

        def corrupt(dfd, name, data):
            return real(dfd, name, data[:-1] + b"X" if name == "visual.glb" else data)
        with mock.patch.object(safeio, "write_in_dir", corrupt):
            with self.assertRaises(EP.Refused):
                EP.write_package(self.files, d)
        self.assertFalse(d.exists())
        self.assertEqual(self.leftovers(d), [])

    def test_check_sees_the_staged_bytes_and_a_refusing_check_leaves_nothing(self):
        d = self.dest("race4")
        seen = {}

        def check(got):
            seen.update(got)
            raise EP.Refused("no")
        with self.assertRaises(EP.Refused):
            EP.write_package(self.files, d, check=check)
        self.assertEqual(seen, self.files)
        self.assertFalse(d.exists())
        self.assertEqual(self.leftovers(d), [])

    def test_post_rename_fsync_failure_is_reported_separately(self):
        d = self.dest("race5")
        real_rename, real_fsync, state = EP._publish_rename, os.fsync, {"renamed": False}

        def rename(pfd, tmp, name):
            real_rename(pfd, tmp, name)
            state["renamed"] = True

        def fsync(fd):
            if state["renamed"]:
                raise OSError(5, "EIO")
            return real_fsync(fd)
        with mock.patch.object(EP, "_publish_rename", rename), mock.patch.object(EP.os, "fsync", fsync):
            with self.assertRaises(EP.PublishedUncertain):
                EP.write_package(self.files, d)
        self.assertEqual(EP.verify_package(d, self.region, self.deny)["features"], 21)       # the verified package is in place and untouched

    def test_existing_nonempty_destination_is_refused_untouched(self):
        d = self.dest("race6")
        d.mkdir()
        (d / "keep").write_bytes(b"1")
        with self.assertRaises(EP.Refused):
            EP.write_package(self.files, d)
        self.assertEqual(os.listdir(d), ["keep"])

    def test_export_publishes_the_verified_staged_inode(self):
        d = self.dest("race7")
        r = EP.export(self.region_path, self.out, d, self.root)
        self.assertEqual(r["features"], 21)
        self.assertEqual(sorted(os.listdir(d)), sorted(EP.FILES))
        self.assertEqual(oct(d.stat().st_mode & 0o777), "0o755")


class TestCompileScopeOrdering(T25.TestCompileScratch):
    """finding 6: no terminal status before the scratch is gone, on every path; private files are never cloned"""

    def watch(self, s, violations, stop):
        while not stop.is_set():
            j = s.jobs.json()
            if j and j["status"] != "running" and self.scopes(self.root):
                violations.append(j["status"])
            time.sleep(0.002)

    def run_job(self, s):
        violations, stop = [], threading.Event()
        t = threading.Thread(target=self.watch, args=(s, violations, stop), daemon=True)
        t.start()
        try:
            s.jobs.start(sha_of(s.layer))
            j = wait_job(s)
        finally:
            time.sleep(0.05)
            stop.set()
            t.join()
        return j, violations

    def test_exception_before_child_launch_cleans_before_failed(self):
        s = self.session("pre")
        real = compile_job.CompileJobs._drop_scratch
        at_cleanup = []

        def spy(ddfd, name):
            at_cleanup.append(s.jobs.json()["status"])
            time.sleep(0.2)                                                # slow cleanup: a premature status would be observed
            return real(ddfd, name)
        from compiler.ops import cli as ops_cli
        with mock.patch.object(ops_cli, "pin_region", side_effect=RuntimeError("boom")), \
                mock.patch.object(compile_job.CompileJobs, "_drop_scratch", staticmethod(spy)):
            j, violations = self.run_job(s)
        self.assertEqual(j["status"], "failed", j)
        self.assertEqual(at_cleanup, ["running"], "the failed status was published before the scratch was removed")
        self.assertEqual(violations, [])
        self.assertEqual(self.scopes(self.root), [])

    def test_blocked_cleanup_fails_conclusively_without_an_earlier_status(self):
        s = self.session("blk")
        real = compile_job.shutil.rmtree

        def keep(path, *a, **kw):
            if str(path).startswith(".o3e-scope-"):
                return None
            return real(path, *a, **kw)
        with mock.patch.object(compile_job.shutil, "rmtree", keep):
            j, _ = self.run_job(s)
        self.assertEqual(j["status"], "failed")
        self.assertIn("scratch", j["message"])
        for p in self.root.glob(".o3e-scope-*"):
            real(p)

    def test_done_is_published_after_cleanup(self):
        s = self.session("okord")
        j, violations = self.run_job(s)
        self.assertEqual(j["status"], "done", j)
        self.assertEqual(violations, [])
        self.assertEqual(self.scopes(self.root), [])

    def test_private_files_are_not_cloned_and_a_tree_containing_them_disables_compile(self):
        s = self.session("priv")
        deny = self.root / "private" / "denylist.json"
        leak = self.out / "leak27.json"
        os.link(deny, leak)                                                 # a hard link to the denylist inside the live output tree
        self.addCleanup(lambda: leak.unlink())
        seen = {}
        real_run = subprocess.run

        def spy(cmd, **kw):
            seen["clone"] = sorted(p.name for p in self.out.glob("_ui_compile/*/out/*"))
            return real_run(cmd, **kw)
        with mock.patch.object(compile_job.subprocess, "run", spy):
            s.jobs.start(sha_of(s.layer))
            j = wait_job(s)
        self.assertEqual(j["status"], "done", j)
        self.assertTrue(seen["clone"], "the clone must hold the store")
        self.assertNotIn("leak27.json", seen["clone"])
        priv_out = self.root / "private"                                    # an output tree that contains the denylist itself
        jobs = compile_job.CompileJobs(priv_out, self.root, json.loads(self.region_path.read_bytes()), s.layer, s.seal, threading.Lock())
        self.assertFalse(jobs.enabled)
        self.assertTrue(compile_job.CompileJobs(self.out, self.root, json.loads(self.region_path.read_bytes()), s.layer, s.seal, threading.Lock()).enabled)

    def test_clone_skips_listed_inodes(self):
        src, dst = self.root / "cs_src", self.root / "cs_dst"
        shutil.rmtree(src, ignore_errors=True)
        shutil.rmtree(dst, ignore_errors=True)
        (src / "sub").mkdir(parents=True)
        dst.mkdir()
        (src / "a").write_bytes(b"a")
        (src / "sub" / "b").write_bytes(b"b")
        st = os.stat(src / "sub" / "b")
        sfd, dfd = safeio.open_dir(src), safeio.open_dir(dst)
        try:
            safeio.clone_tree_links(sfd, dfd, skip_inodes=frozenset({(st.st_dev, st.st_ino)}))
        finally:
            os.close(sfd)
            os.close(dfd)
        self.assertEqual(sorted(p.name for p in dst.rglob("*")), ["a", "sub"])


for _n in vars(T25.TestCompileScratch):                                      # the EDIT-25 tests run in test_edit25, not twice
    if _n.startswith("test_") and _n not in vars(TestCompileScopeOrdering):
        setattr(TestCompileScopeOrdering, _n, None)


class TestCliHelpStatesTheLimit(unittest.TestCase):
    def test_help_does_not_claim_independence(self):
        from compiler.ops import cli
        import io
        import contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), self.assertRaises(SystemExit):
            cli.main(["export", "--help"])
        h = "".join(buf.getvalue().split())                          # argparse re-wraps lines (even at hyphens)
        for phrase in ("DOES NOT PROMISE", "independence of the geometry", "PUBLIC-PROJECTION"):
            self.assertIn("".join(phrase.split()), h)


if __name__ == "__main__":
    unittest.main()
