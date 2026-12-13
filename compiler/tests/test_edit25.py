"""EDIT-25: the closed shareable package (compiler/ops/export_package.py), the coastline provenance source fix and the compile scratch
directory (research/places/edit25/DESIGN.md). Each test fails against the code before EDIT-25 (see SCORES.md).
Run: TMPDIR=/tmp nice <venv python> -m pytest -p no:cacheprovider compiler/tests/test_edit25.py"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import threading
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from compiler import canon
from compiler import product_formats as pf
from compiler.build import current_release
from compiler.ops import api
from compiler.ops import export_package as EP
from compiler.ops.ui import compile_job, privacy, server
from compiler.tests.test_edit15 import A, H102, sha_of, wait_job
from compiler.tests.test_edit19 import join_glb, split_glb
from compiler.tests.test_ui1 import Base, CREATED, FAR_DISC, THREE, write_deny

REPO = Path(__file__).resolve().parents[2]
DENIED = "way/424242"


def pack_manifest(files):
    """the package manifest of `files` with its products entries recomputed (so a refusal is for the property under test)"""
    m = json.loads(files["manifest.json"])
    for n in ("features.arrow", "visual.glb"):
        m["products"][n] = {"sha256": hashlib.sha256(files[n]).hexdigest(), "size": len(files[n])}
    return dict(files, **{"manifest.json": json.dumps(m, sort_keys=True, separators=(",", ":")).encode()})


def regen_arrow(arrow, mutate):
    parsed = pf.read_features_arrow(arrow)
    blobs = []
    for f in parsed["features"]:
        r = json.loads(pf.feature_record_bytes(f))
        mutate(r)
        blobs.append(canon.canonical_bytes(r))
    return pf.features_arrow(blobs, parsed["frame_record"])


def with_metadata(arrow, schema_md=None, field_md=None, batch_md=None):
    """the same table rewritten with EXTRA metadata (what a foreign writer or an attacker can add and product_formats still reads)"""
    import pyarrow as pa
    t = pa.ipc.open_file(pa.py_buffer(arrow)).read_all()
    if schema_md:
        md = dict(t.schema.metadata or {})
        md.update({k.encode(): v.encode() for k, v in schema_md.items()})
        t = t.replace_schema_metadata(md)
    if field_md:
        i = t.schema.get_field_index("class")
        t = t.set_column(i, t.schema.field(i).with_metadata({k.encode(): v.encode() for k, v in field_md.items()}), t.column(i))
    sink = pa.BufferOutputStream()
    with pa.ipc.new_file(sink, t.schema, options=pa.ipc.IpcWriteOptions(compression=None, use_threads=False)) as w:
        for b in t.to_batches():
            w.write_batch(b, custom_metadata=pa.KeyValueMetadata({b"n": batch_md.encode()}) if batch_md else None)
    return sink.getvalue().to_pybytes()


class Pkg(Base):
    """a compiled toy release, a denylist whose key list names an id that is on NO feature, and helpers to forge source releases/packages"""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        write_deny(cls.root, discs=[FAR_DISC], keys=[DENIED, "Straße-9"])
        cls.region = json.loads(cls.region_path.read_bytes())
        cls.deny = EP.FoldedDenylist.of(privacy.Denylist.load(cls.root / "private" / "denylist.json", 6347))
        cls.rel = current_release(cls.out)
        cls.files = EP.build_package(cls.rel, cls.region, cls.deny)

    def forge_release(self, arrow=None, glb=None, tag="r"):
        rel = self.rel
        m = json.loads((rel / "manifest.json").read_bytes())
        g = (rel / "visual.glb").read_bytes() if glb is None else glb
        a = (rel / "features.arrow").read_bytes() if arrow is None else arrow
        for nm, raw in (("visual.glb", g), ("features.arrow", a)):
            m["products"][nm] = dict(m["products"][nm], digest=canon.digest_bytes(raw), size=len(raw))
        mb = json.dumps(m, sort_keys=True).encode()
        name = canon.hex_of(canon.digest_bytes(mb))
        d = self.root / "forged25" / (tag + name[:8]) / name
        d.mkdir(parents=True, exist_ok=True)
        for f in rel.iterdir():
            if f.name not in ("manifest.json", "visual.glb", "features.arrow"):
                shutil.copy(f, d / f.name)
        (d / "manifest.json").write_bytes(mb)
        (d / "visual.glb").write_bytes(g)
        (d / "features.arrow").write_bytes(a)
        return d

    def refused_build(self, d, msg=""):
        with self.assertRaises(EP.Refused, msg=msg):
            EP.build_package(d, self.region, self.deny)

    def refused_scan(self, files, msg=""):
        with self.assertRaises(EP.Refused, msg=msg):
            EP.scan_package(files, self.region, self.deny)


class TestClosedPackage(Pkg):
    def test_honest_package_is_closed_and_passes_from_disk(self):
        self.assertEqual(set(self.files), set(EP.FILES))
        m = json.loads(self.files["manifest.json"])
        self.assertEqual(set(m), EP.MANIFEST_KEYS)
        for banned in ("scene", "relations", "observations", "identity", "ledger", "provenance.json", "collision", "assets.glb", "tools", "terms"):
            self.assertNotIn(banned, self.files["manifest.json"].decode(), banned)
        self.assertNotIn("ops", [i["name"] for i in m["inputs"]])
        # EDIT-27: the Arrow is the PUBLIC PROJECTION of the release table (allowlisted attributes, observation ids derived after projection);
        # geometry, identity and external keys are carried unchanged
        src = pf.read_features_arrow((self.rel / "features.arrow").read_bytes())["features"]
        pkg = pf.read_features_arrow(self.files["features.arrow"])["features"]
        self.assertEqual([f["feature_id"] for f in src], [f["feature_id"] for f in pkg])
        for a, b in zip(src, pkg):
            self.assertEqual((a["external_keys"], a["class"], a["kind"], a["positions_q"].tolist(), a["triangles"].tolist()),
                             (b["external_keys"], b["class"], b["kind"], b["positions_q"].tolist(), b["triangles"].tolist()))
            self.assertNotEqual(a["observations"], b["observations"])
        out = self.root / "pkg_ok"
        shutil.rmtree(out, ignore_errors=True)
        r = EP.export(self.region_path, self.out, out, self.root)
        self.assertEqual(sorted(os.listdir(out)), sorted(EP.FILES))
        self.assertEqual(r["features"], 21)
        EP.verify_package(out, self.region, self.deny)
        with self.assertRaises(EP.Refused):                          # never over an existing destination
            EP.export(self.region_path, self.out, out, self.root)

    def test_cli_export_and_refusal_without_leak(self):
        out = self.root / "pkg_cli"
        shutil.rmtree(out, ignore_errors=True)
        cmd = [sys.executable, "-m", "compiler", "ops", "export", "--region", str(self.region_path), "--out", str(self.out), "--package", str(out),
               "--data-root", str(self.root)]
        p = subprocess.run(cmd, capture_output=True, text=True, cwd=REPO, env=dict(os.environ, PYTHONPATH=str(REPO), TMPDIR="/tmp"))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout.splitlines()[-1])["status"], "OK")
        EP.verify_package(out, self.region, self.deny)
        # a refusal prints a fixed message only (here: no denylist at that data root)
        p2 = subprocess.run(cmd[:-2] + ["--data-root", str(self.root / "nowhere")], capture_output=True, text=True, cwd=REPO,
                            env=dict(os.environ, PYTHONPATH=str(REPO), TMPDIR="/tmp"))
        self.assertEqual(p2.returncode, 2)
        self.assertNotIn(DENIED, p2.stdout + p2.stderr)

    def test_foreign_release_with_only_denied_arrow_metadata_mutated(self):
        a = (self.rel / "features.arrow").read_bytes()
        for label, kw in (("extra schema key", dict(schema_md={"o3e.note": DENIED})),
                          ("approved key, denied value", dict(schema_md={"o3e.positions": "int32 offsets " + DENIED})),
                          ("field metadata", dict(field_md={"note": DENIED})),
                          ("batch metadata", dict(batch_md=DENIED))):
            forged = with_metadata(a, **kw)
            self.assertNotEqual(forged, a)
            pf.read_features_arrow(forged)                                   # the product reader accepts it: the leak this closes
            self.refused_build(self.forge_release(arrow=forged, tag="md"), label)
            self.refused_scan(pack_manifest(dict(self.files, **{"features.arrow": forged})), label)

    def test_straße_strasse_case_fold_both_directions(self):
        d = self.deny
        for t in ("strasse-9", "STRASSE-9", "Straße-9", "STRASSE​-9", "ｓtrasse-9"):
            self.assertTrue(d.text_denied(t), t)
            self.assertTrue(d.obj_denied({"k": t}), t)
        self.assertFalse(d.text_denied("strasse-90"))
        self.assertTrue(EP.FoldedDenylist(["strasse-7"], [], [], 6347).text_denied("STRAßE-7"))
        self.assertTrue(d.key_denied("STRASSE-9"))
        old = privacy.Denylist(["Straße-9"], [], [], 6347)                  # the pre-EDIT-25 rule misses the fold (EDIT-23 finding 5)
        self.assertFalse(old.text_denied("strasse-9"))
        def say(text):
            def mut(r):                                     # an ALLOWLISTED text attribute of a building (the class allows osm_name)
                if r["class"] == "building" and not any(k == "osm_name" for k, _ in r["attributes"]):
                    r["attributes"] = sorted(r["attributes"] + [["osm_name", text]])
            return mut
        files = dict(self.files, **{"features.arrow": regen_arrow(self.files["features.arrow"], say("see STRASSE-9"))})
        self.refused_scan(pack_manifest(files), "a case-folded spelling of a denied key in a feature attribute passed")
        self.refused_build(self.forge_release(arrow=regen_arrow((self.rel / "features.arrow").read_bytes(), say("strasse-9")), tag="fold"))

    def test_sub_ulp_accessor_bound_is_refused(self):
        doc, binary = split_glb(self.files["visual.glb"])
        ac = next(a for a in doc["accessors"] if "max" in a and abs(a["max"][0]) > 0.01)
        exact = ac["max"][0]
        bumped = exact + abs(exact) * 1e-10 + 1e-12
        self.assertNotEqual(bumped, exact)
        self.assertEqual(np.float32(bumped), np.float32(exact), "the fixture must be below the float32 resolution")
        ac["max"][0] = bumped
        glb = join_glb(doc, binary)
        self.assertIsNotNone(EP.exact_bounds_problem(glb))
        self.assertIsNone(EP.exact_bounds_problem(self.files["visual.glb"]))
        self.refused_scan(pack_manifest(dict(self.files, **{"visual.glb": glb})), "a sub-ULP bound passed")
        # EDIT-27: the builder REGENERATES the visual product, so a source with a sub-ULP bound yields the canonical honest bytes
        self.assertEqual(EP.build_package(self.forge_release(glb=glb, tag="ulp"), self.region, self.deny)["visual.glb"], self.files["visual.glb"])

    def test_out_of_window_coastline_id_never_reaches_the_package(self):
        leak = "way/777777"          # not on the denylist, not a feature of the release: only the sea feature's provenance named it
        src = regen_arrow((self.rel / "features.arrow").read_bytes(), lambda r: r["attributes"].append(["coastline_ways", leak]) if r["class"] == "road_centerline" or r["kind"] else None)
        self.assertIn(leak.encode(), src)
        pkg = EP.build_package(self.forge_release(arrow=src, tag="coast"), self.region, self.deny)
        for n, raw in pkg.items():
            self.assertNotIn(b"777777", raw, n)
        # and the scanner, which judges the bytes alone, refuses a package that carries it (as the dropped key or under another name)
        self.refused_scan(pack_manifest(dict(self.files, **{"features.arrow": src})), "coastline_ways present")
        # the scanner, which judges the bytes alone, refuses an attribute outside the class allowlist (any name), and an allowlisted text
        # attribute that names ANY source record, a package feature's own key included (EDIT-27: ids are typed external keys only)
        other = regen_arrow(self.files["features.arrow"], lambda r: r["attributes"].append(["note", "ways " + leak + ", way/1"]))
        self.refused_scan(pack_manifest(dict(self.files, **{"features.arrow": other})), "an attribute outside the allowlist passed")
        own = next(k for f in pf.read_features_arrow(self.files["features.arrow"])["features"] for _, k in f["external_keys"] if k.startswith("way/"))

        def name_it(text):
            def mut(r):
                if r["class"] == "building" and not any(k == "osm_name" for k, _ in r["attributes"]):
                    r["attributes"] = sorted(r["attributes"] + [["osm_name", text]])
            return mut
        for text in ("next to " + own, own + "suffix", leak, "x " + leak.replace("/", " / ")):
            bad = regen_arrow(self.files["features.arrow"], name_it(text))
            self.refused_scan(pack_manifest(dict(self.files, **{"features.arrow": bad})), text)
        ok = regen_arrow(self.files["features.arrow"], name_it("Toy Hall"))      # a plain name passes the typed rule (observation ids re-derived)
        parsed = pf.read_features_arrow(ok)
        self.assertIsNotNone(parsed)

    def test_manifest_is_a_closed_projection(self):
        m = json.loads(self.files["manifest.json"])
        for label, mut in (("scene report", lambda x: x.__setitem__("scene", {"report": 1})),
                           ("companion ref", lambda x: x["products"].__setitem__("collision.o3col", {"sha256": "0" * 64, "size": 1})),
                           ("input field", lambda x: x["inputs"][0].__setitem__("provenance", "sha256:" + "1" * 64)),
                           ("other region", lambda x: x.__setitem__("region", "o3e_other")),
                           ("denied text", lambda x: x["builders"].__setitem__("note", DENIED))):
            x = json.loads(json.dumps(m))
            mut(x)
            self.refused_scan(dict(self.files, **{"manifest.json": json.dumps(x, sort_keys=True, separators=(",", ":")).encode()}), label)
        self.refused_scan(dict(self.files, **{"visual.glb": self.files["visual.glb"] + b"\0\0\0\0"}), "product bytes differ from the manifest entry")
        with self.assertRaises(EP.Refused):
            EP.scan_package({k: v for k, v in self.files.items() if k != "visual.glb"}, self.region, self.deny)
        d = self.root / "pkg_extra"
        shutil.rmtree(d, ignore_errors=True)
        EP.write_package(self.files, d)
        (d / "collision.o3col").write_bytes(b"x")
        with self.assertRaises(EP.Refused):
            EP.verify_package(d, self.region, self.deny)

    def test_attribute_provenance_keys_are_dropped_and_geometry_is_unchanged(self):
        src = regen_arrow((self.rel / "features.arrow").read_bytes(), lambda r: r["attributes"].append(["corridor_v1", "nwb/9"]))
        pkg = EP.build_package(self.forge_release(arrow=src, tag="corr"), self.region, self.deny)
        self.assertEqual(pkg["features.arrow"], self.files["features.arrow"])
        self.assertEqual(pkg["visual.glb"], self.files["visual.glb"])

    def test_a_package_outside_the_window_or_with_a_denied_feature_fails(self):
        key = next(k for f in pf.read_features_arrow(self.files["features.arrow"])["features"] for _, k in f["external_keys"])
        deny = EP.FoldedDenylist([key], [], [], 6347)
        with self.assertRaises(EP.Refused):
            EP.scan_package(self.files, self.region, deny)

        def shift(r):
            if r["positions_q"]:
                r["positions_q"] = [v + (400 * 2 ** 17 if i % 3 == 0 else 0) for i, v in enumerate(r["positions_q"])]
        self.refused_scan(pack_manifest(dict(self.files, **{"features.arrow": regen_arrow(self.files["features.arrow"], shift)})), "out-of-window vertices")


class TestSeaProvenance(unittest.TestCase):
    """EDIT-23 finding 1 at the SOURCE: coastline_ways derives from the same set as the sea geometry"""

    def test_wholly_out_of_window_coastline_is_not_a_contributor(self):
        import shapely
        from compiler.real.sources_no import OsmRecord, sea_polygon, sea_polygon_ways
        box = (0.0, 0.0, 100.0, 100.0)
        inside = OsmRecord("way/1", shapely.linestrings([(0, 50), (100, 50)]), {"natural": "coastline"})
        crossing = OsmRecord("way/2", shapely.linestrings([(50, -500), (50, 50)]), {"natural": "coastline"})
        touch = OsmRecord("way/3", shapely.linestrings([(100, 100), (300, 300)]), {"natural": "coastline"})        # one shared point only
        outside = OsmRecord("way/999", shapely.linestrings([(500, 500), (900, 500)]), {"natural": "coastline"})
        coast = [inside, crossing, touch, outside]
        sea, votes, ways = sea_polygon_ways(coast, box)
        self.assertEqual(ways, ["way/1", "way/2"])
        sea0, votes0 = sea_polygon(coast, box)                                  # the geometry API is unchanged
        self.assertTrue(shapely.equals_exact(sea, sea0, 0) and votes == votes0)
        sea1, votes1, _ = sea_polygon_ways(coast[:3], box)                      # varying the out-of-window way changes neither
        self.assertTrue(shapely.equals_exact(sea, sea1, 0) and votes == votes1)
        self.assertEqual(sea_polygon_ways([], box)[2], [])


class TestCompileScratch(unittest.TestCase):
    """EDIT-23 finding 2: the denied-key scope file is never inside the output tree and is gone before the terminal status"""

    @classmethod
    def setUpClass(cls):
        from compiler.real import pipeline_real as PR
        from compiler.ops import toy
        from compiler.tests.test_ui1 import SCRATCH
        import tempfile
        SCRATCH.mkdir(parents=True, exist_ok=True)
        cls.root = Path(tempfile.mkdtemp(dir=SCRATCH, prefix="t_e25_"))
        cls.region_path = toy.make_toy(cls.root)
        cls.out = cls.root / "out_base"
        PR.compile_region(cls.region_path, cls.out, cls.root)
        write_deny(cls.root, discs=[FAR_DISC], keys=[DENIED])

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def session(self, name):
        lay = self.root / "toy" / f"{name}.ops.jsonl"
        api.new_layer(lay, "ui", "o3e_toy", CREATED, ["tester"])
        api.append_op(lay, dict(H102, id="e1", **A))
        return server.Session(self.region_path, lay, self.out, self.root, "tester", "owner", None, THREE)

    def scopes(self, base):
        return [p for p in Path(base).rglob("*") if p.name.endswith(".scope.json") or p.name.startswith(".o3e-scope-")]

    def test_scope_file_is_private_outside_the_output_and_removed_before_done(self):
        s = self.session("scr")
        seen = {}
        real_run = subprocess.run

        def spy(cmd, **kw):                       # at the moment the child would read it
            seen["in_out"] = self.scopes(self.out)
            seen["private"] = [p for p in self.scopes(self.root) if p.name.endswith(".scope.json")]
            seen["modes"] = [oct(p.parent.stat().st_mode & 0o777) for p in seen["private"]]
            seen["denied_in_out"] = [p for p in self.out.rglob("*") if p.is_file() and DENIED.encode() in p.read_bytes()]
            return real_run(cmd, **kw)
        with mock.patch.object(compile_job.subprocess, "run", spy):
            s.jobs.start(sha_of(s.layer))
            j = wait_job(s)
        self.assertEqual(j["status"], "done", j)
        self.assertEqual(seen["in_out"], [], "the scope file was inside the output tree while the child ran")
        self.assertEqual(seen["denied_in_out"], [], "a denied key was written under the output tree")
        self.assertEqual(len(seen["private"]), 1)
        self.assertEqual(seen["modes"], ["0o700"])
        self.assertEqual(self.scopes(self.root), [], "a scope file or scratch directory outlives the job (done)")

    def test_scratch_is_removed_when_the_compile_fails_or_the_child_dies(self):
        s = self.session("fail")

        def boom(cmd, **kw):
            raise OSError("child could not start")
        with mock.patch.object(compile_job.subprocess, "run", boom):
            s.jobs.start(sha_of(s.layer))
            j = wait_job(s)
        self.assertEqual(j["status"], "failed", j)
        self.assertEqual(self.scopes(self.root), [], "a scope file or scratch directory outlives the job (failed)")

    def test_a_scratch_that_cannot_be_removed_fails_the_job(self):
        s = self.session("stuck")
        real = compile_job.shutil.rmtree

        def keep(path, *a, **kw):
            if str(path).startswith(".o3e-scope-"):
                return None
            return real(path, *a, **kw)
        with mock.patch.object(compile_job.shutil, "rmtree", keep):
            s.jobs.start(sha_of(s.layer))
            j = wait_job(s)
        self.assertEqual(j["status"], "failed", j)
        for p in self.root.glob(".o3e-scope-*"):
            real(p)


if __name__ == "__main__":
    unittest.main()
