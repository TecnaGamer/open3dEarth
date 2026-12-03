import json
import random
import struct
import unittest
from unittest import mock

import numpy as np

from compiler import canon, fixtures, pipeline, products, product_formats
from compiler.coordinates import LocalFrame
from compiler import workspace

from .helpers import TmpCase, load_spec, release_files, run_cli, write_spec

EXPECTED_FAIL = {
    "invalid_double_ownership": ("OwnershipError", "DOUBLE_OWNERSHIP"),
    "invalid_collapsed_stack": ("OwnershipError", "COLLAPSED_STACKED_CROSSING"),
    "invalid_float32_absolute": ("PrecisionError", "float32"),
    "invalid_missing_provenance": ("ProvenanceError", "licence_id"),
    "invalid_reused_id": ("IdentityError", "REUSED_EXTERNAL_ID"),
}


class FixturesCLI(TmpCase):
    def test_fixture_files_in_sync(self):
        run_cli("fixtures", check=0)

    def test_valid_pass_invalid_fail_with_specific_error(self):
        for name in fixtures.VALID:
            code, out = run_cli("compile", "--fixture", name, "--out", self.tmp / name)
            self.assertEqual((code, out.get("status")), (0, "OK"), (name, out))
            self.assertEqual(run_cli("verify", "--fixture", name, "--out", self.tmp / name)[0], 0)
        for name, (err, needle) in EXPECTED_FAIL.items():
            code, out = run_cli("compile", "--fixture", name, "--out", self.tmp / name)
            self.assertEqual(code, 2, (name, out))
            self.assertEqual(out["error"], err, (name, out))
            blob = json.dumps(out)
            self.assertIn(needle, blob, name)
            self.assertFalse((self.tmp / name / "CURRENT").exists(), f"{name}: invalid input produced a release")
            self.assertFalse(list((self.tmp / name / "releases").glob("*")) if (self.tmp / name / "releases").exists()
                             else [], name)


class Determinism(TmpCase):
    def test_byte_identical_two_runs_and_shuffled_input(self):
        c1, r1 = run_cli("compile", "--fixture", "stacked_crossing", "--out", self.tmp / "a", check=0)
        c2, r2 = run_cli("compile", "--fixture", "stacked_crossing", "--out", self.tmp / "b", check=0)
        spec = load_spec("stacked_crossing")
        rng = random.Random(42)
        rng.shuffle(spec["features"])
        spec["sources"] = dict(reversed(list(spec["sources"].items())))
        p = write_spec(spec, self.tmp / "shuffled.json")
        c3, r3 = run_cli("compile", "--fixture-file", p, "--out", self.tmp / "c", check=0)
        self.assertEqual(r1["release"], r2["release"])
        self.assertEqual(r1["release"], r3["release"])
        f1, f2, f3 = (release_files(r["release_dir"]) for r in (r1, r2, r3))
        self.assertEqual(f1, f2)
        self.assertEqual(f1, f3)
        self.assertEqual(sorted(f1), ["collision.o3col", "features.arrow", "ledger.json", "manifest.json",   # M0-fix:
                                      "ownership.json", "provenance.json", "visual.glb"])              # +ledger

    def test_pipeline_order_independent_in_memory(self):
        p = fixtures.path("at_grade_crossing")
        a = pipeline.compile_fixture(p, self.tmp / "a")
        b = pipeline.compile_fixture(p, self.tmp / "b", observation_order=lambda xs: xs[::-1])
        c = pipeline.compile_fixture(p, self.tmp / "c",
                                     observation_order=lambda xs: random.Random(3).sample(xs, len(xs)))
        self.assertEqual(a["release"], b["release"])
        self.assertEqual(a["release"], c["release"])


class Incremental(TmpCase):
    def _fid(self, out, key):
        return workspace.ledger_of(out, workspace.read_current(out), "o3e-default").fid_of(key)   # M0-fix API

    def test_skip_unchanged_rebuild_affected(self):
        spec = load_spec("stacked_crossing")
        p = write_spec(spec, self.tmp / "spec.json")
        out = self.tmp / "out"
        r1 = pipeline.compile_fixture(p, out)
        self.assertEqual(len(r1["executed"]), 10)
        deck = self._fid(out, ("syn-roads", "bridge/deck"))

        r2 = pipeline.compile_fixture(p, out)
        self.assertEqual(r2["executed"], [])
        self.assertEqual(r2["release"], r1["release"])

        for f in spec["features"]:                                  # geometry change of ONE feature
            if f["key"] == "bridge/deck":
                f["shape"]["profile"] = [[-15000, 7000]]
        write_spec(spec, p)
        r3 = pipeline.compile_fixture(p, out)
        self.assertEqual(sorted(r3["executed"]), sorted([f"feature:{deck}", "ownership", "features", "visual",
                                                         "collision", "provenance"]))
        self.assertEqual(len([s for s in r3["skipped"] if s.startswith("feature:")]), 4)
        self.assertEqual(self._fid(out, ("syn-roads", "bridge/deck")), deck)   # identity survives the change
        self.assertNotEqual(r3["release"], r1["release"])

        spec["sources"]["syn-dem"]["attribution"] = "Synthetic terrain fixture, attribution v2"   # provenance only
        write_spec(spec, p)
        r4 = pipeline.compile_fixture(p, out)
        terrain = self._fid(out, ("syn-dem", "terrain/1"))
        self.assertEqual(sorted(r4["executed"]), sorted([f"feature:{terrain}", "features", "provenance"]))
        self.assertIn("visual", r4["skipped"])
        self.assertIn("collision", r4["skipped"])
        prov = json.loads((out / "releases" / r4["release"] / "provenance.json").read_bytes())
        self.assertIn("attribution v2", json.dumps(prov["attribution"]))

        with mock.patch.object(products, "VISUAL_BUILDER_VERSION", "visual-glb@999"):   # stale tool version
            r5 = pipeline.compile_fixture(p, out)
        self.assertEqual(r5["executed"], ["visual"])
        self.assertIn("collision", r5["skipped"])

    def test_cache_hit_requires_valid_blob(self):
        p = fixtures.path("flat_terrain")
        out = self.tmp / "out"
        r0 = pipeline.compile_fixture(p, out)
        # M0-S2 adaptation (invariant unchanged): corrupt the blob of a product ACTION output. The former victim
        # ("first blob in digest order") became a commit/ledger blob after content changes, which no action reads.
        man = json.loads((out / "releases" / r0["release"] / "manifest.json").read_bytes())
        algo, h = man["products"]["features.arrow"]["digest"].split(":", 1)
        victim = out / "cas" / algo / h[:2] / h
        victim.write_bytes(b"corrupted")
        r = pipeline.compile_fixture(p, out)
        self.assertGreaterEqual(len(r["executed"]), 1)
        self.assertEqual(run_cli("verify", "--fixture", "flat_terrain", "--out", out)[0], 0)


class StaleCorrupt(TmpCase):
    def test_stale_manifest_and_tampered_release_detected(self):
        spec = load_spec("tunnel_hill")
        p = write_spec(spec, self.tmp / "spec.json")
        out = self.tmp / "out"
        _, r = run_cli("compile", "--fixture-file", p, "--out", out, check=0)
        self.assertEqual(run_cli("verify", "--fixture-file", p, "--out", out)[0], 0)
        # M0-S2 adaptation (invariant unchanged: a changed input makes the release STALE). A narrower road/west
        # would end with vertices ON the tunnel's end edge: a T-junction the exact ownership gate rightly rejects.
        spec["features"][1]["attributes"] = {"note": "changed input"}
        write_spec(spec, p)
        code, v = run_cli("verify", "--fixture-file", p, "--out", out)
        self.assertEqual((code, v["status"]), (3, "STALE"))
        self.assertIn("inputs", v["problems"])
        run_cli("compile", "--fixture-file", p, "--out", out, check=0)
        _, r2 = run_cli("verify", "--fixture-file", p, "--out", out, check=0)
        rel = out / "releases" / r2["release"]
        glb = rel / "visual.glb"
        orig = glb.read_bytes()
        glb.write_bytes(orig[:-1] + bytes([orig[-1] ^ 1]))
        code, v = run_cli("verify", "--fixture-file", p, "--out", out)
        self.assertEqual((code, v["status"]), (4, "CORRUPT"))
        glb.write_bytes(orig)
        m = rel / "manifest.json"
        m.write_bytes(m.read_bytes().replace(b'"fixture":"tunnel_hill"', b'"fixture":"tunnel_hilL"'))
        self.assertEqual(run_cli("verify", "--fixture-file", p, "--out", out)[0], 4)
        # recompile repairs: the corrupt release is quarantined and republished
        run_cli("compile", "--fixture-file", p, "--out", out, check=0)
        self.assertEqual(run_cli("verify", "--fixture-file", p, "--out", out)[0], 0)


def parse_glb(data):
    magic, ver, total = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF" and ver == 2 and total == len(data)
    jl, jt = struct.unpack_from("<I4s", data, 12)
    assert jt == b"JSON" and jl % 4 == 0
    js = json.loads(data[20:20 + jl])
    bl, bt = struct.unpack_from("<I4s", data, 20 + jl)
    assert bt == b"BIN\x00" and bl == js["buffers"][0]["byteLength"] and 28 + jl + bl == total
    return js, data[28 + jl:28 + jl + bl]


class Products(TmpCase):
    def setUp(self):
        super().setUp()
        self.r = pipeline.compile_fixture(fixtures.path("stacked_crossing"), self.tmp / "out")
        self.files = release_files(self.r["release_dir"])
        self.frame = LocalFrame.from_record(fixtures.FRAME)
        self.feats = [products.parse_feature(product_formats.feature_record_bytes(f))
                      for f in product_formats.read_features_arrow(self.files["features.arrow"])["features"]]

    def test_glb_structure_and_float32_error_bound(self):
        js, binary = parse_glb(self.files["visual.glb"])
        self.assertEqual(len(js["nodes"]), len(self.feats))
        by_name = {f["feature_id"]: f for f in self.feats}
        for node in js["nodes"]:
            prim = js["meshes"][node["mesh"]]["primitives"][0]
            pa, ia = js["accessors"][prim["attributes"]["POSITION"]], js["accessors"][prim["indices"]]
            pv, iv = js["bufferViews"][pa["bufferView"]], js["bufferViews"][ia["bufferView"]]
            self.assertLessEqual(pv["byteOffset"] + pv["byteLength"], len(binary))
            pos = np.frombuffer(binary, "<f4", pa["count"] * 3, pv["byteOffset"]).reshape(-1, 3)
            idx = np.frombuffer(binary, "<u4", ia["count"], iv["byteOffset"])
            self.assertLess(int(idx.max()), pa["count"])
            self.assertEqual(pa["min"], [float(v) for v in pos.min(0)])
            f = by_name[node["extras"]["feature_id"]]
            enu = self.frame.ecef_q_to_local(f["positions_q"])
            back = np.stack([pos[:, 0], -pos[:, 2], pos[:, 1]], axis=1).astype(np.float64)
            self.assertLessEqual(float(np.max(np.abs(back - enu))), products.VISUAL_MAX_ERROR_M)
            self.assertTrue(np.array_equal(idx.reshape(-1, 3), f["triangles"]))

    def test_collision_precise_and_independently_derivable(self):
        header, v, t, s = products.read_o3col(self.files["collision.o3col"])
        # BIN-1 (o3col v2): vertices are welded across features, so compare per triangle corner; exact (same decode)
        corners = np.concatenate([self.frame.ecef_q_to_local(f["positions_q"])[f["triangles"]] for f in self.feats])
        self.assertTrue(np.array_equal(v[t], corners))
        self.assertLessEqual(len(v), sum(len(f["positions_q"]) for f in self.feats))
        self.assertEqual(len(t), sum(len(f["triangles"]) for f in self.feats))
        self.assertEqual({x["physics_material"] for x in header["surfaces"]}, {"soil", "asphalt", "concrete"})
        # each product is a pure function of the authoritative snapshot; neither needs the other
        with mock.patch.object(products, "visual_glb", side_effect=AssertionError("visual used")):
            self.assertEqual(products.collision_o3col(self.feats, self.frame), self.files["collision.o3col"])
        with mock.patch.object(products, "collision_o3col", side_effect=AssertionError("collision used")):
            self.assertEqual(products.visual_glb(self.feats, self.frame), self.files["visual.glb"])

    def test_manifest_and_provenance_traceable(self):
        m = json.loads(self.files["manifest.json"])
        prov = json.loads(self.files["provenance.json"])
        feats = product_formats.read_features_arrow(self.files["features.arrow"])["features"]
        self.assertEqual(sorted(m["observations"]), sorted(o for f in feats for o in f["observations"]))
        pf = {f["feature_id"]: f for f in prov["features"]}
        self.assertEqual(set(pf), {f["feature_id"] for f in feats})
        for f in feats:
            p = pf[f["feature_id"]]["observations"][0]["provenance"]
            self.assertTrue(p["licence_id"] and p["attribution"] and p["source_version"] and p["processing"])
            self.assertEqual(pf[f["feature_id"]]["kind"], f["kind"])
        self.assertEqual({f["kind"] for f in feats}, {"OBSERVED", "INFERRED"})
        for name, ent in m["products"].items():
            self.assertEqual(canon.digest_bytes(self.files[name]), ent["digest"])
        for k in ("compiler", "tools", "adapter", "inputs", "builders", "frame", "identity"):
            self.assertIn(k, m)
        self.assertEqual(len(prov["relations"]), 1)
        for banned in ("time", "date", "host", "user", "pid"):              # no run-specific fields in the manifest
            self.assertFalse(any(banned in k for k in m), banned)


if __name__ == "__main__":
    unittest.main()
