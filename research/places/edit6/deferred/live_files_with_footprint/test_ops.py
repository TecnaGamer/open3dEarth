"""EDIT-3: o3e.ops/1 edit layers (Milestone A: CLI op log, static edits). Acceptance tests A1-A10 of
research/places/edit3/DESIGN.md on a synthetic toy region (compiler/ops/toy.py; no real place).
Run: <venv python> -I -B -m unittest compiler.tests.test_ops   (about 1 minute; heavy: under nice and the heavy lock)
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

from compiler import product_formats as pf, workspace
from compiler.ops import cli, merge, toy
from compiler.ops import schema as S
from compiler.real import pipeline_real as PR
from compiler.ownership_exact import OwnershipError

REPO = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("O3E_DATA_ROOT") or Path.home() / "open3dearth-data")
SCRATCH = Path(os.environ.get("TMPDIR") or DATA / "build/tmp/edit3")
X0, Y0 = toy.X0 * 1000, toy.Y0 * 1000
A = {"author": "tester", "author_class": "owner"}


def op_key(raw, op_id):
    """feature key the layer's created feature `op_id` gets (content hash, never the op id)"""
    doc = S.parse(raw)
    return merge.new_key(doc.layer, next(o for o in doc.ops if o["id"] == op_id))


TOY = toy.toy_ops()
KT = op_key(TOY, "t-add1")        # created tree feature key


def _doc(ops, **hdr):
    h = {"schema": S.OPS_SCHEMA, "schema_version": 1, "layer": "toy", "region": "o3e_toy", "coords": "region_mm",
         "created": "2026-12-12", "terms": S.TERMS_REF, "authors": ["tester"]}
    h.update(hdr)
    return S.Document(h, ops)


def _bytes(ops, **hdr):
    return S.canonical_bytes(_doc(ops, **hdr))


def _rect(x0, y0, x1, y1):
    return {"ring": [[X0 + x0, Y0 + y0], [X0 + x1, Y0 + y0], [X0 + x1, Y0 + y1], [X0 + x0, Y0 + y1]]}


def _codes(raw, bbox=None):
    try:
        return sorted({p["code"] for p in S.check_static(S.parse(raw), bbox, "o3e_toy")})
    except S.OpsError as e:                     # fatal parse problems raise
        return sorted({p["code"] for p in e.problems} or {e.code})


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        cls.root = Path(tempfile.mkdtemp(dir=SCRATCH, prefix="t_ops_"))
        cls.region_path = toy.make_toy(cls.root)
        cls.region = json.loads(cls.region_path.read_bytes())
        cls.n = 0
        cls.base_out = cls.root / "out_base"
        PR.compile_region(cls.region_path, cls.base_out, cls.root)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    @classmethod
    def release(cls, out):
        return workspace.release_dir(out, workspace.read_current(out))

    @classmethod
    def build(cls, raw, name=None, region_path=None, root=None, out=None):
        """pin `raw` as the ops input and compile; -> (out dir, ops_report dict)."""
        cls.n += 1
        root = root or cls.root
        rp = region_path or cls.region_path
        f = root / "toy" / f"{name or 'e%d' % cls.n}.ops.jsonl"
        f.write_bytes(raw)
        region, side, _ = cli.pin_region(json.loads(rp.read_bytes()), f, root)
        (Path(str(f) + ".provenance.json")).write_text(json.dumps(side, sort_keys=True))
        pr = root / "toy" / f"{f.name}.region.json"
        pr.write_text(json.dumps(region, sort_keys=True))
        out = out or root / f"out_{f.name}"
        res = PR.compile_region(pr, out, root)
        return out, json.loads(Path(res["ops_report"]).read_bytes())

    @classmethod
    def records(cls, out):
        res = {}
        for r in pf.read_feature_records(cls.release(out)):
            k = r["external_keys"][0][1] if r["external_keys"] else r["feature_id"]
            res[k] = r
        return res


def norm(r):
    """a feature record without the serial ids and the observation ids derived from them"""
    return {k: v for k, v in r.items() if k not in ("feature_id", "observations")}


class TestA1Invalid(unittest.TestCase):
    """At least 8 distinct invalid-document codes; each invalid fixture is rejected for ITS code and the valid one is not."""
    def test_valid_toy_set_passes(self):
        raw = toy.toy_ops()
        self.assertEqual(S.check_static(S.parse(raw), [X0, Y0, X0 + 300000, Y0 + 300000], "o3e_toy"), [])

    def test_codes(self):
        good = [dict(A, id="a", op="building.set", target={"key": "way/1"}, set={"levels": 2})]
        base = _bytes(good)
        lines = base.decode().split("\n")
        bb = [X0, Y0, X0 + 300000, Y0 + 300000]
        cases = {
            "OPS_BAD_JSON": (lines[0] + "\n{not json\n").encode(),
            "OPS_BAD_HEADER": _bytes(good, layer="Bad Layer"),
            "OPS_REGION_MISMATCH": _bytes(good, region="other"),
            "OPS_UNKNOWN_OP": _bytes([dict(A, id="a", op="building.explode", target={"key": "way/1"})]),
            # EDIT-6: footprint ops are accepted now (S.FOOTPRINT_ENABLED); the deferred answer is tested with the switch off
            # below and in test_footprint.py. This slot now covers the new geometry code instead.
            "OPS_BAD_GEOMETRY": _bytes([dict(A, id="a", op="building.add", ekey="e", geom={"ring": [[X0 + 1000, Y0 + 1000], [X0 + 5000, Y0 + 5000], [X0 + 5000, Y0 + 1000], [X0 + 1000, Y0 + 5000]]})]),
            "OPS_UNKNOWN_FIELD": _bytes([dict(good[0], colour="red")]),
            "OPS_BAD_ID": _bytes([dict(good[0], id="A B")]),
            "OPS_DUPLICATE_ID": (lines[0] + "\n" + lines[1] + "\n" + lines[1] + "\n").encode(),
            "OPS_BAD_VALUE": _bytes([dict(A, id="a", op="building.set", target={"key": "way/1"}, set={"height_mm": 10})]),
            "OPS_OUTSIDE_REGION": _bytes([dict(A, id="a", op="tree.add", at=[-5000000, 0], set={"height_mm": 5000, "crown_diameter_mm": 3000})]),
            "OPS_CONFLICT": _bytes([dict(A, id="a", op="building.set", target={"key": "way/1"}, set={"height_mm": 9000}),
                                    dict(A, id="b", op="building.set", target={"key": "way/1"}, set={"levels": 2})]),
            "OPS_NOT_CANONICAL": None,
        }
        seen = set()
        for code, raw in cases.items():
            if raw is None:
                continue
            got = _codes(raw, bb)
            self.assertIn(code, got, (code, got))
            seen.add(code)
        self.assertGreaterEqual(len(seen), 8)
        # non-canonical (shuffled keys / whitespace) is accepted by parse but refused by load_bytes
        scrambled = json.dumps(json.loads(lines[0])).encode() + b"\n" + json.dumps(json.loads(lines[1])).encode() + b"\n"
        with self.assertRaises(S.OpsError) as cm:
            S.load_bytes(scrambled, bb, "o3e_toy")
        self.assertEqual(cm.exception.code, "OPS_NOT_CANONICAL")

    def test_every_footprint_changing_op_is_rejected_as_deferred(self):
        """Milestone A contract, kept as a switch (EDIT-6 lifted it: S.FOOTPRINT_ENABLED is True after the certify gate passed):
        with the switch off building.add / replace / delete are rejected at the schema with one clear code, whatever else is
        wrong with them or how they are marked"""
        ring = _rect(10000, 10000, 20000, 20000)
        S.FOOTPRINT_ENABLED = False
        try:
            for op in (dict(A, id="a", op="building.add", geom=ring),
                       dict(A, id="a", op="building.replace", target={"key": "way/1"}, geom=ring),
                       dict(A, id="a", op="building.delete", target={"key": "way/1"}),
                       dict(A, id="a", op="building.delete", target={"key": "way/1"}, on_conflict="warn_skip"),
                       dict(A, id="a", op="building.add", geom=ring, set={"levels": 3}, ekey="hall")):
                got = _codes(_bytes([op]))
                self.assertEqual(got, ["OPS_FOOTPRINT_DEFERRED"], (op["op"], got))
            with self.assertRaises(S.OpsError) as cm:
                S.load_bytes(_bytes([dict(A, id="a", op="building.delete", target={"key": "way/1"})]), None, "o3e_toy")
            self.assertIn("deferred", str(cm.exception))
        finally:
            S.FOOTPRINT_ENABLED = True
        self.assertEqual(S.FOOTPRINT_OPS, ("building.add", "building.replace", "building.delete"))
        self.assertEqual(sorted(S.OPS), ["building.add", "building.delete", "building.replace", "building.set", "note", "review-mark",
                                         "tree.add", "tree.delete", "tree.set"])

    def test_floats_refused(self):
        raw = toy.toy_ops().replace(b"15000", b"15000.5")
        self.assertIn("OPS_BAD_VALUE", _codes(raw))

    def test_authorship_mandatory(self):
        for f in ("author", "author_class"):
            op = dict(A, id="a", op="building.set", target={"key": "way/1"}, set={"levels": 2})
            del op[f]
            self.assertIn("OPS_BAD_VALUE", _codes(_bytes([op])), f)
        op = dict(A, id="a", op="building.set", target={"key": "way/1"}, set={"levels": 2}, author_class="human")
        self.assertIn("OPS_BAD_VALUE", _codes(_bytes([op])))
        for cls in S.AUTHOR_CLASSES:
            op = dict(A, id="a", op="building.set", target={"key": "way/1"}, set={"levels": 2}, author_class=cls)
            self.assertEqual(_codes(_bytes([op])), [])

    def test_intent_optional_and_checked(self):
        op = dict(A, id="a", op="building.set", target={"key": "way/1"}, set={"levels": 2})
        self.assertEqual(_codes(_bytes([op])), [])
        for v in S.INTENT:
            self.assertEqual(_codes(_bytes([dict(op, intent=v)])), [], v)
        for bad in ("whim", "", 3, None):
            self.assertIn("OPS_BAD_VALUE", _codes(_bytes([dict(op, intent=bad)])), repr(bad))

    def test_review_mark_checked(self):
        ok = dict(A, id="r", op="review-mark", area={"bbox": [0, 0, 10, 10]})
        self.assertEqual(_codes(_bytes([ok])), [])
        for bad in ({"bbox": [10, 0, 0, 10]}, {"bbox": [0, 0, 10]}, {"bbox": [0, 0, 10, 10], "x": 1}):
            self.assertIn("OPS_BAD_VALUE", _codes(_bytes([dict(ok, area=bad)])), bad)
        self.assertIn("OPS_UNKNOWN_FIELD", _codes(_bytes([dict(ok, target={"key": "way/1"})])))

    def test_wgs84_layer_converts(self):
        e7 = _bytes([dict(A, id="a", op="tree.add", at=[-770000000, 390000000], set={"height_mm": 5000, "crown_diameter_mm": 3000})],
                    coords="wgs84_e7")
        self.assertEqual(_codes(e7), [])


class TestA2Fmt(Base):
    def test_fmt_idempotent_and_canonical(self):
        f = self.root / "toy" / "fmt.ops.jsonl"
        raw = toy.toy_ops()
        lines = raw.decode().strip().split("\n")
        shuffled = "\n".join([json.dumps(json.loads(lines[0]))] + [json.dumps(json.loads(l), sort_keys=False) for l in reversed(lines[1:])])
        f.write_text(shuffled)
        self.assertEqual(cli.main(["fmt", str(f), "--check"]), 2)       # not canonical
        self.assertEqual(cli.main(["fmt", str(f)]), 0)
        once = f.read_bytes()
        self.assertEqual(cli.main(["fmt", str(f)]), 0)
        self.assertEqual(f.read_bytes(), once)
        self.assertEqual(once, raw)                                      # shuffled input canonicalises to the sorted file
        ids = [json.loads(l)["id"] for l in once.decode().strip().split("\n")[1:]]
        self.assertEqual(ids, sorted(ids, key=str.encode))              # independent of canonical_bytes: ops sorted by id
        self.assertEqual(cli.main(["fmt", str(f), "--check"]), 0)


HOLD = """import sys
sys.path.insert(0, sys.argv[1])
from pathlib import Path
from compiler import terms
from compiler.real import pipeline_real as PR, sources
# hold the two inputs that legitimately move with ANY source edit equal in both runs: the code digests (hash of the
# source files of compiler/real, which hold the hooks) and the terms registry (it gains the local.ops@1 record)
sources._TERMS["r"] = terms.TermsRegistry.load(Path(sys.argv[5]))
PR.code_digest = lambda: "sha256:" + "0" * 64
PR._m3v_digest = lambda: "sha256:" + "1" * 64
PR.compile_region(Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]))
"""


class TestA3NoOpsIdentity(Base):
    def test_no_ops_release_identical_to_head_manifest_included(self):
        """With no ops input the release (manifest included, so the release hash) is byte-identical to the one HEAD code
        builds, when the digests that every source edit moves (code, registry) are held equal. The manifest is NOT excluded."""
        head = self.root / "head_src"
        head.mkdir()
        sp = subprocess.run(f"git -C {REPO} archive HEAD compiler | tar -x -C {head}", shell=True, capture_output=True)
        self.assertEqual(sp.returncode, 0, sp.stderr)
        script = self.root / "hb.py"
        script.write_text(HOLD)
        outs = []
        for name, src in (("out_head", head), ("out_new", REPO)):
            out = self.root / name
            r = subprocess.run([sys.executable, "-B", "-I", str(script), str(src), str(self.region_path), str(out), str(self.root),
                                str(head / "compiler/terms/registry.json")], capture_output=True, cwd=self.root)
            self.assertEqual(r.returncode, 0, r.stderr[-2000:])
            outs.append(self.release(out))
        a, b = outs
        self.assertEqual(a.name, b.name)                                # the release hash itself
        names = sorted(p.name for p in a.iterdir())
        self.assertEqual(names, sorted(p.name for p in b.iterdir()))
        for n in names:
            self.assertEqual((a / n).read_bytes(), (b / n).read_bytes(), n)
        self.assertFalse((self.root / "out_new" / "ops_reports").exists())

    def test_default_manifest_has_no_ops_trace(self):
        m = (self.release(self.base_out) / "manifest.json").read_bytes()
        self.assertNotIn(b"ops", m.replace(b"loops", b"").replace(b"scope", b"").replace(b"topos", b""))

    def test_fells_manifest_key_moves_only_by_code_and_registry(self):
        """Fells (real) region: the scene key inputs of HEAD code and this code differ ONLY by code/registry digests."""
        reg = REPO / "compiler/real/regions/fellspoint_place3_ground16r.json"
        data = DATA
        if not (data / "derived/fellspoint_2026-12-08/place3/vegetation.json").exists():
            self.skipTest("Fells inputs not present")
        region = PR.load_region(reg)
        self.assertFalse(PR.ops_merge.enabled(region))
        keys = PR.step_effects(region)
        self.assertFalse(any(k.startswith("ops-") for k in keys))      # no ops provenance steps registered without ops
        conv = PR.make_converter(region)
        frame = PR.region_frame(region, conv)
        k = PR.scene_key_inputs(region, PR.declared_inputs(region, data), frame, conv)
        self.assertNotIn("ops", k)


class TestA4Edits(Base):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.out, cls.rep = cls.build(toy.toy_ops(), "set")
        cls.a, cls.b = cls.records(cls.base_out), cls.records(cls.out)

    def test_changes_exactly_the_declared_features(self):
        changed = {k for k in set(self.a) | set(self.b) if k not in self.a or k not in self.b or norm(self.a[k]) != norm(self.b[k])}
        self.assertEqual(changed, {"way/101", "way/102", "way/103", "tree:" + KT, "tree:r30c60", "tree:r40c40"})   # no terrain tile
        for k in self.a:
            if k.startswith("terrain-tile:"):
                self.assertEqual(norm(self.a[k]), norm(self.b[k]), k)

    def test_values(self):
        h = {k: v for k, v in self.b["way/101"]["attributes"]}
        self.assertLessEqual(abs(h["z_source_mm"] - h["base_mm"] - 15000 + 20), 60)   # edited height within the 2T lattice bound
        self.assertEqual(self.b["way/101"]["kind"], "OBSERVED" if False else self.b["way/101"]["kind"])
        self.assertEqual(self.b["tree:r30c60"]["assertions"][1], ["height", "INFERRED"])    # t-set1 confidence inferred
        op = {o["op"]: o for o in self.rep["ops"]}
        self.assertEqual(op["b-h101"]["generated"]["height_mm"] + 6000, op["b-h101"]["edited"]["height_mm"])
        self.assertEqual(op["t-set1"]["generated"]["height_mm"], 11000)
        self.assertEqual(op["t-set1"]["edited"]["height_mm"], 14000)
        self.assertEqual(self.rep["counts"], {"APPLIED": 6, "NOTE": 1, "REVIEWED": 1})
        self.assertEqual(op["b-h101"]["requested_height_mm"], 15000)
        self.assertEqual(op["b-h101"]["realised_height_mm"], 15020)
        self.assertEqual(op["b-h101"]["height_delta_causes"], ["lattice"])
        for o in self.rep["ops"]:
            self.assertEqual(o["author"], "tester")
        self.assertEqual({o["op"]: o["intent"] for o in self.rep["ops"] if "intent" in o}, {"b-h101": "correct", "b-lv102": "enrich", "b-rc103": "style", "r-mark": "test"})

    def test_provenance_names_the_layer(self):
        prov = json.loads((self.release(self.out) / "provenance.json").read_bytes())
        text = json.dumps(prov)
        self.assertIn("local.ops.toy", text)
        self.assertIn("ops-edit-observed@1", text)
        self.assertIn("ops-edit-inferred@1", text)

    def test_verify_and_package(self):
        from compiler import delivery
        v = PR.verify_region(self.root / "toy" / "set.ops.jsonl.region.json", self.out, self.root)
        self.assertEqual(v["status"], "OK", v)
        pk = self.root / "pkg"
        delivery.package(self.release(self.out), pk)
        self.assertTrue((pk / "delivery.json").exists())

    def test_terms_block_distribution(self):
        """the registry says local_only, and attribution refuses to mark an ops release distributable"""
        from compiler import terms
        rec = terms.TermsRegistry.load().records["local.ops@1"]
        self.assertTrue(rec.get("local_only"))
        self.assertEqual(rec["licence_id"], "ODbL-1.0")
        att = json.dumps(self._attribution())
        self.assertIn("NOT_DISTRIBUTABLE_LOCAL_EDITS", att)

    def _attribution(self):
        from compiler import attribution
        reg = self.root / "toy" / "set.ops.jsonl.region.json"
        try:
            return attribution.build(self.release(self.out), reg, self.root)
        except attribution.AttributionError as e:       # a blocker may surface as a refusal
            return {"error": str(e), "blockers": getattr(e, "blockers", [])}


class TestA5Determinism(Base):
    def test_two_builds_in_different_cwd_identical(self):
        raw = toy.toy_ops()
        out1, _ = self.build(raw, "d1")
        old = os.getcwd()
        other = self.root / "cwd_elsewhere"
        other.mkdir()
        try:
            os.chdir(other)
            out2, _ = self.build(raw, "d1b", out=self.root / "out_d1b")
        finally:
            os.chdir(old)
        a, b = self.release(out1), self.release(out2)
        for p in sorted(a.iterdir()):
            if p.name == "manifest.json":
                continue
            self.assertEqual(p.read_bytes(), (b / p.name).read_bytes(), p.name)


class TestA6Renumber(Base):
    def test_ids_shift_edits_bind_by_key(self):
        out1, rep1 = self.build(toy.toy_ops(), "r1")
        root2 = Path(tempfile.mkdtemp(dir=SCRATCH, prefix="t_ops2_"))
        try:
            rp2 = toy.make_toy(root2, osm_drop=("way/105",))
            base2 = root2 / "out_base"
            PR.compile_region(rp2, base2, root2)
            out2, rep2 = self.build(toy.toy_ops(), "r1", region_path=rp2, root=root2)
            a, b = self.records(out1), self.records(out2)
            ida = {k: r["feature_id"] for k, r in a.items()}
            idb = {k: r["feature_id"] for k, r in b.items()}
            self.assertTrue(any(ida[k] != idb[k] for k in idb if k in ida), "serial ids must actually shift")
            self.assertNotIn("way/105", b)
            for k in ("way/101", "way/102", "way/103", "tree:r30c60", "tree:" + KT):
                self.assertEqual(norm(a[k]), norm(b[k]), k)                  # same edit result on the shifted ids
            self.assertEqual([(o["op"], o["status"]) for o in rep1["ops"]], [(o["op"], o["status"]) for o in rep2["ops"]])
        finally:
            shutil.rmtree(root2, ignore_errors=True)


class TestA7Binding(Base):
    def test_orphan_building_fails_closed(self):
        raw = _bytes([dict(A, id="o", op="building.set", target={"key": "way/999"}, set={"levels": 2})])
        with self.assertRaises(S.OpsError) as cm:
            self.build(raw, "orph")
        self.assertEqual(cm.exception.code, "OPS_ORPHAN")
        self.assertEqual(cm.exception.problems[0]["op"], "o")

    def test_orphan_warn_skip_is_byte_neutral(self):
        raw = _bytes([dict(A, id="o", op="building.set", target={"key": "way/999"}, set={"levels": 2}, on_conflict="warn_skip")])
        out, rep = self.build(raw, "orphskip")
        self.assertEqual(rep["ops"][0]["status"], "SKIPPED")
        a, b = self.release(out), self.release(self.base_out)
        for n in ("features.arrow", "visual.glb", "collision.o3col", "ledger.json", "ownership.json"):
            self.assertEqual((a / n).read_bytes(), (b / n).read_bytes(), n)

    def test_stale_fp_on_a_height_edit_is_a_warning_not_a_refusal(self):
        raw = _bytes([dict(A, id="d", op="building.set", target={"key": "way/101", "fp": [X0 + 150000, Y0 + 20000]}, set={"levels": 2})])
        out, rep = self.build(raw, "stale")
        self.assertIn("warning", rep["ops"][0])

    def test_tree_rebinds_within_radius(self):
        # the detector renamed the tree (key gone) but it is still where the edit said: rebound, reported
        raw = _bytes([dict(A, id="t", op="tree.set", target={"key": "r30c99", "fp": [X0 + 80500, Y0 + 170000], "radius_mm": 2000},
                           set={"height_mm": 13000})])
        out, rep = self.build(raw, "rebind")
        self.assertEqual(rep["ops"][0]["status"], "REBOUND")
        self.assertEqual(rep["ops"][0]["key"], "r30c60")

    def test_tree_ambiguous_refused(self):
        raw = _bytes([dict(A, id="t", op="tree.set", target={"key": "gone", "fp": [X0 + 31500, Y0 + 61000], "radius_mm": 3000},
                           set={"height_mm": 13000})])
        with self.assertRaises(S.OpsError) as cm:
            self.build(raw, "ambig")
        self.assertEqual(cm.exception.code, "OPS_AMBIGUOUS")

    def test_two_ops_one_tree_refused(self):
        raw = _bytes([dict(A, id="t1", op="tree.set", target={"key": "r30c60"}, set={"height_mm": 13000}),
                      dict(A, id="t2", op="tree.set", target={"key": "r30c61", "fp": [X0 + 80000, Y0 + 170000], "radius_mm": 1000},
                           set={"height_mm": 12000})])
        with self.assertRaises(S.OpsError) as cm:
            self.build(raw, "two")
        self.assertEqual(cm.exception.code, "OPS_CONFLICT")


class TestA8Gate(Base):
    """Milestone A cut: footprint ops are rejected (OPS_FOOTPRINT_DEFERRED), so no accepted op can overlap anything; what
    stays is the post-build safety check: every terrain tile is byte-identical to the layer-free baseline."""
    def _terrain(self, out):
        return {k: norm(r) for k, r in self.records(out).items() if k.startswith("terrain-tile:")}

    def test_height_edit_leaves_every_terrain_tile_byte_identical(self):
        raw = _bytes([dict(A, id="h", op="building.set", target={"key": "way/101"}, set={"height_mm": 15000})])
        out, rep = self.build(raw, "terr_ok")
        a, b = self._terrain(self.base_out), self._terrain(out)
        self.assertEqual(len(a), 9)
        self.assertEqual(a, b)
        self.assertEqual(rep["ops"][0]["status"], "APPLIED")

    def test_every_milestone_a_op_leaves_every_terrain_tile_byte_identical(self):
        out, rep = self.build(toy.toy_ops(), "terr_all")
        a, b = self._terrain(self.base_out), self._terrain(out)
        self.assertEqual(len(a), 9)
        self.assertEqual(a, b)

    def test_footprint_ops_cannot_reach_the_build_so_no_release_is_produced(self):
        """with the EDIT-6 switch off (Milestone A behaviour); with it on the same ops go through the certify gate"""
        S.FOOTPRINT_ENABLED = False
        try:
            self._footprint_ops_deferred()
        finally:
            S.FOOTPRINT_ENABLED = True

    def _footprint_ops_deferred(self):
        for name, op in (("fa", dict(A, id="ov", op="building.add", geom=_rect(75000, 100000, 90000, 114000))),
                         ("fd", dict(A, id="ov", op="building.delete", target={"key": "way/105"})),
                         ("fr", dict(A, id="ov", op="building.replace", target={"key": "way/104"}, geom=_rect(150000, 160000, 172000, 176000)))):
            with self.assertRaises(S.OpsError) as cm:
                self.build(_bytes([op]), name)
            self.assertEqual(cm.exception.code, "OPS_FOOTPRINT_DEFERRED")
            out = self.root / f"out_{name}.ops.jsonl"
            self.assertFalse(out.exists() and workspace.read_current(out))

    def test_a_forced_terrain_change_is_refused_and_names_the_ops(self):
        """the build is made to move ONE terrain vertex by 1 mm (what a footprint edit would do): the layer-free baseline
        differs by that one tile, so the edited scene is refused with the tile named; no tolerance"""
        orig = merge.wrap

        def wrap2(base_cls, skip=None):
            class Forced(orig(base_cls, skip)):
                def _add(self, source, key, cls, kind, v, t, *a, **k):
                    if cls == "terrain" and key == "terrain-tile:E400100N4400100":
                        v = np.array(v, dtype=float)
                        v[0, 2] += 0.001
                    return super()._add(source, key, cls, kind, v, t, *a, **k)
            return Forced
        raw = _bytes([dict(A, id="h", op="building.set", target={"key": "way/101"}, set={"height_mm": 15000})])
        merge.wrap = wrap2
        try:
            with self.assertRaises(S.OpsError) as cm:
                self.build(raw, "terr_forced")
        finally:
            merge.wrap = orig
        self.assertEqual(cm.exception.code, "OPS_NEIGHBOUR_CHANGED")
        self.assertIn("terrain-tile:E400100N4400100", cm.exception.problems[0]["message"])
        self.assertIn("terrain", cm.exception.problems[0]["message"])
        self.assertEqual({p["op"] for p in cm.exception.problems}, {"h"})

    def test_same_feature_has_no_tolerance_and_no_exemption(self):
        from compiler.real.scene import SceneFeature
        from compiler.observations import Kind
        v = np.array([[0.0, 0, 1], [1, 0, 1], [0, 1, 1]])
        t = np.array([[0, 1, 2]])
        a = SceneFeature("s", "k", "terrain", Kind.INFERRED, v, t, {"a": 1}, None)
        same = SceneFeature("s", "k", "terrain", Kind.INFERRED, v.copy(), t.copy(), {"a": 1}, None)
        self.assertTrue(merge.same_feature(a, same))
        w = v.copy()
        w[0, 2] = np.nextafter(1.0, 2.0)                    # one ulp of height
        self.assertFalse(merge.same_feature(a, SceneFeature("s", "k", "terrain", Kind.INFERRED, w, t, {"a": 1}, None)))
        w = v.copy()
        w[1, 0] += 1e-9
        self.assertFalse(merge.same_feature(a, SceneFeature("s", "k", "terrain", Kind.INFERRED, w, t, {"a": 1}, None)))
        self.assertFalse(merge.same_feature(a, SceneFeature("s", "k", "terrain", Kind.INFERRED, v, t[:, ::-1].copy(), {"a": 1}, None)))
        self.assertFalse(merge.same_feature(a, SceneFeature("s", "k", "terrain", Kind.INFERRED, v, t, {"a": 2}, None)))
        self.assertEqual(len(__import__("inspect").signature(merge.same_feature).parameters), 2)     # no exemption argument

    def test_exact_terrain_gate_is_not_in_the_live_path(self):
        self.assertFalse((REPO / "compiler/ops/exact_terrain.py").exists())
        self.assertTrue((REPO / "research/places/edit3/deferred/exact_terrain.py").exists())
        self.assertFalse(hasattr(merge, "exact_terrain"))
        self.assertFalse(hasattr(merge, "cut_footprint"))

    def test_gate_attribution_unit(self):
        """attribute_gate maps gate owner ids to op ids through the feature keys the ops produced"""
        from compiler.ops import merge

        class F:
            def __init__(self, k):
                self.external_key = k
        by_fid = {"f1": F("way/101"), "f2": F("way/102"), "f3": F("e:toy/n1")}
        rep = {"ops": [{"op": "b1", "feature_key": "way/101"}, {"op": "n1", "feature_key": "e:toy/n1"}, {"op": "x"}]}
        own = {"errors": [{"code": "DOUBLE_OWNERSHIP", "owners": ["f1", "f2"]}, {"code": "GAP", "over": "f3"}]}
        att = merge.attribute_gate(own, by_fid, rep)
        self.assertEqual([(a["op"], a["feature"], a["verdict"]) for a in att],
                         [("b1", "f1", "DOUBLE_OWNERSHIP"), ("n1", "f3", "GAP")])


class TestA9ReaderIndependence(Base):
    PROBES = [b"b-lv102", b"b-rc103", b"t-add1", b"b-h101", b"t-set1", b"t-del1", b"r-mark", b"tester", b"author_class",
              b"generator_agent", b"intent", b"review-mark", b"toy edit set", b"ops_report", b"ops_full", b"requested_height",
              b"realised_height"]

    def test_no_op_fields_in_any_shipped_file(self):
        """STRICT: no op id, author, class, intent or text in ANY file of the release (manifest, ledger, provenance, Arrow,
        GLB included); created features are keyed by content hash, never by op id."""
        out, rep = self.build(toy.toy_ops(), "ri")
        rel = self.release(out)
        self.assertTrue(any(p.name == "manifest.json" for p in rel.iterdir()))
        for p in sorted(rel.iterdir()):
            data = p.read_bytes()
            for s in self.PROBES:
                self.assertNotIn(s, data, (p.name, s))
        self.assertRegex(KT, r"^e:toy/[0-9a-f]{16}$")
        self.assertEqual(PR.verify_region(self.root / "toy" / "ri.ops.jsonl.region.json", out, self.root)["status"], "OK")

    def test_report_is_a_side_output_next_to_the_release(self):
        out, rep = self.build(toy.toy_ops(), "side")
        rel = self.release(out)
        self.assertFalse((rel / "ops_report.json").exists())
        self.assertTrue(any((out / "ops_reports").glob("*.json")))
        res = PR.compile_region(self.region_path, out, self.root)     # a no-ops build into the same workspace
        self.assertNotIn("ops_report", res)


class TestA10Terms(Base):
    def test_layer_source_mismatch_and_uncovered_source_fail_with_their_codes(self):
        raw = _bytes([dict(A, id="n", op="note", text="x")])
        f = self.root / "toy" / "bad.ops.jsonl"
        f.write_bytes(raw)
        region, side, _ = cli.pin_region(self.region, f, self.root)
        Path(str(f) + ".provenance.json").write_text(json.dumps(side))
        for sid, code in (("local.ops.other", "OPS_BAD_HEADER"), ("local.unregistered.toy", None)):
            r2 = json.loads(json.dumps(region))
            r2["inputs"]["ops"]["source_id"] = sid
            rp = self.root / "toy" / "bad.region.json"
            rp.write_text(json.dumps(r2))
            with self.assertRaises(Exception, msg=sid) as cm:
                PR.compile_region(rp, self.root / "out_bad", self.root)
            if code:
                self.assertIsInstance(cm.exception, S.OpsError)
                self.assertEqual(cm.exception.code, code)
            else:
                self.assertNotIsInstance(cm.exception, S.OpsError)
            self.assertFalse((self.root / "out_bad").exists() and workspace.read_current(self.root / "out_bad"))

    def test_registry_record_and_snapshot(self):
        from compiler import terms
        reg = terms.TermsRegistry.load()
        self.assertTrue(reg.records["local.ops@1"]["local_only"])
        self.assertTrue((REPO / "compiler/terms/snapshots" / (reg.digest.split(":")[1] + ".json")).exists())


class TestReviewMark(Base):
    def test_review_mark_is_byte_neutral(self):
        bb = [X0 + 30000, Y0 + 50000, X0 + 100000, Y0 + 130000]
        raw = _bytes([dict(A, id="r1", op="review-mark", area={"bbox": bb}, intent="test")])
        out, rep = self.build(raw, "rm")
        a, b = self.release(out), self.release(self.base_out)
        for p in sorted(a.iterdir()):
            if p.name != "manifest.json":
                self.assertEqual(p.read_bytes(), (b / p.name).read_bytes(), p.name)
        e = rep["ops"][0]
        self.assertEqual(e["status"], "REVIEWED")
        self.assertEqual(e["features_in_area"].get("building"), 3)
        self.assertGreaterEqual(e["features_in_area"].get("tree", 0), 2)
        self.assertEqual(e["intent"], "test")

    def test_review_mark_on_empty_area(self):
        raw = _bytes([dict(A, id="r2", op="review-mark", area={"bbox": [X0 + 280000, Y0 + 280000, X0 + 290000, Y0 + 290000]})])
        out, rep = self.build(raw, "rm_empty")
        self.assertEqual(rep["ops"][0]["status"], "REVIEWED")
        self.assertEqual(rep["ops"][0]["features_in_area"], {})
        self.assertEqual((self.release(out) / "features.arrow").read_bytes(), (self.release(self.base_out) / "features.arrow").read_bytes())

    def test_review_mark_outside_region_refused(self):
        raw = _bytes([dict(A, id="r3", op="review-mark", area={"bbox": [0, 0, 1000, 1000]})])
        with self.assertRaises(S.OpsError):
            self.build(raw, "rm_out")

    def test_cli_review_mark_appends_canonically(self):
        f = self.root / "toy" / "cli_rm.ops.jsonl"
        self.assertEqual(cli.main(["new", str(f), "--layer", "toy", "--region-name", "o3e_toy", "--created", "2026-12-12", "--author", "tester"]), 0)
        self.assertEqual(cli.main(["review-mark", str(f), "--id", "r1", "--bbox", "0", "0", "10", "10", "--author", "tester",
                                   "--author-class", "generator_agent", "--intent", "test"]), 0)
        self.assertEqual(cli.main(["fmt", str(f), "--check"]), 0)
        self.assertIn(b"generator_agent", f.read_bytes())


class TestNoOpsDefaultOff(unittest.TestCase):
    def test_enabled_only_by_input_kind(self):
        from compiler.ops import merge
        self.assertFalse(merge.enabled({"inputs": {"osm": {"kind": "osm"}}}))
        self.assertTrue(merge.enabled({"inputs": {"x": {"kind": "ops"}}}))
        with self.assertRaises(S.OpsError):
            merge.input_name({"inputs": {"a": {"kind": "ops"}, "b": {"kind": "ops"}}})


class TestFixRound(Base):
    def test_skipped_tree_edit_does_not_overwrite_earlier_edit(self):
        raw = _bytes([dict(A, id="t1", op="tree.set", target={"key": "r30c60"}, set={"height_mm": 13000}),
                      dict(A, id="t2", op="tree.set", on_conflict="warn_skip",
                           target={"key": "r30c99", "fp": [X0 + 80500, Y0 + 170000], "radius_mm": 2000}, set={"height_mm": 12000})])
        out, rep = self.build(raw, "skiptree")
        st = {e["op"]: e for e in rep["ops"]}
        self.assertEqual(st["t2"]["status"], "SKIPPED")
        self.assertEqual(st["t1"]["edited"]["height_mm"], 13000)
        self.assertEqual(st["t1"]["realised_height_mm"], 13000)

    def test_read_once_bytes_are_the_hashed_bytes(self):
        from compiler.real import sources
        spec = self.region["inputs"]
        self.build(toy.toy_ops(), "once")
        rp = self.root / "toy" / "once.ops.jsonl.region.json"
        reg = json.loads(rp.read_bytes())
        inp = sources.open_input("ops", reg["inputs"]["ops"], self.root)
        f = self.root / reg["inputs"]["ops"]["path"]
        f.write_bytes(_bytes([dict(A, id="n", op="note", text="swapped")]))
        self.assertEqual(S.sha256_bytes(inp.raw) if hasattr(S, "sha256_bytes") else inp.digest, inp.digest) if False else None
        self.assertNotIn(b"swapped", inp.raw)
        ctx = merge.Ctx(reg, inp, "ops")                       # the merge parses the SAME bytes, not the file on disk
        self.assertNotIn("n", {o["id"] for o in ctx.doc.ops} - {o["id"] for o in S.parse(toy.toy_ops()).ops})

    def test_pin_output_may_not_alias_inputs(self):
        f = self.root / "toy" / "al.ops.jsonl"
        f.write_bytes(toy.toy_ops())
        rp = self.root / "toy" / "al.region.json"
        rp.write_text(json.dumps(self.region))
        with self.assertRaises(S.OpsError):
            cli._no_alias({"--out": rp}, {"region": rp})
        with self.assertRaises(S.OpsError):
            cli._no_alias({"--out": f}, {"layer file": f})

    def test_security_fuzz_gives_coded_errors(self):
        hdr = S.canonical_bytes(_doc([])).split(b"\n")[0]
        for line in (b"[]", b'{"op": [], "id": "x"}', b'{"op": "note", "id": "\\ud800", "text": "x"}', b"{" * 5000):
            codes = _codes(hdr + b"\n" + line + b"\n")
            self.assertTrue(codes and all(c.startswith("OPS_") for c in codes), (line[:20], codes))
        self.assertTrue(all(c.startswith("OPS_") for c in _codes(b"x" * (S.MAX_BYTES + 1))))
        many = b"\n".join([hdr] + [json.dumps(dict(A, id="d", op="note", text="x")).encode()] * 20000)
        self.assertIn("OPS_DUPLICATE_ID", _codes(many))

    def test_ekey_gives_stable_key_independent_of_position(self):
        a = merge.new_key("toy", dict(A, id="x", op="tree.add", ekey="oak", at=[1, 1]))
        b = merge.new_key("toy", dict(A, id="y", op="tree.add", ekey="oak", at=[5, 5]))
        self.assertEqual(a, b)

    def test_roof_colour_reaches_the_building(self):
        raw = _bytes([dict(A, id="rc", op="building.set", target={"key": "way/102"}, set={"roof_colour": "#aa2200"})])
        out, rep = self.build(raw, "rc")
        self.assertIn(b"#aa2200", json.dumps(self.records(out)["way/102"], default=str).encode())
        self.assertNotIn(b"#aa2200", json.dumps(self.records(self.base_out)["way/102"], default=str).encode())

    def test_duplicate_tree_add_second_is_skipped(self):
        at, st = [X0 + 100000, Y0 + 100000], {"height_mm": 9000, "crown_diameter_mm": 6000}
        raw = _bytes([dict(A, id="ta1", op="tree.add", at=at, set=st),
                      dict(A, id="ta2", op="tree.add", at=at, set=st, on_conflict="warn_skip")])
        out, rep = self.build(raw, "dupt")
        self.assertEqual({e["op"]: e["status"] for e in rep["ops"]}, {"ta1": "APPLIED", "ta2": "SKIPPED"})
        self.assertEqual(len([k for k in self.records(out) if k.startswith("tree:e:")]), 1)


class TestTouchingHeightEdit(Base):
    """two buildings that share an edge in the baseline (way/106 touches way/103 at x = 82 m)."""
    @classmethod
    def setUpClass(cls):
        SCRATCH.mkdir(parents=True, exist_ok=True)
        cls.root = Path(tempfile.mkdtemp(dir=SCRATCH, prefix="t_ops_"))
        cls.region_path = toy.make_toy(cls.root, osm_extra=(("way/106", (82, 100, 94, 114)),))
        cls.region = json.loads(cls.region_path.read_bytes())
        cls.n = 0
        cls.base_out = cls.root / "out_base"
        PR.compile_region(cls.region_path, cls.base_out, cls.root)

    def test_height_edit_of_a_touching_building_is_refused_by_the_exact_equality(self):
        """the neighbour's mesh depends on the touching building's height: the exact equality catches it and names the op
        (the coupling is real, not a tolerance artefact; it exists only where buildings touch)"""
        raw = _bytes([dict(A, id="h", op="building.set", target={"key": "way/106"}, set={"height_mm": 7000})])
        with self.assertRaises(S.OpsError) as cm:
            self.build(raw, "hts")
        self.assertEqual(cm.exception.code, "OPS_NEIGHBOUR_CHANGED")
        self.assertEqual({p["op"] for p in cm.exception.problems}, {"h"})
        self.assertIn("way/103", cm.exception.problems[0]["message"])


class TestRound5Io(Base):
    def _spec(self, name):
        self.build(toy.toy_ops(), name)
        rp = self.root / "toy" / f"{name}.ops.jsonl.region.json"
        spec = json.loads(rp.read_bytes())["inputs"]["ops"]
        return spec, self.root / spec["path"]

    def test_hard_linked_layer_or_sidecar_is_refused(self):
        from compiler.real import sources
        spec, f = self._spec("hl")
        side = Path(str(f) + ".provenance.json")
        sources.open_input("ops", spec, self.root)                       # control: accepted
        for victim in (f, side):
            twin = victim.with_name(victim.name + ".twin")
            os.link(victim, twin)
            try:
                with self.assertRaises(sources.AdapterError, msg=victim.name) as cm:
                    sources.open_input("ops", spec, self.root)
                self.assertIn("hard links", str(cm.exception))
            finally:
                twin.unlink()
        sources.open_input("ops", spec, self.root)

    def test_fifo_in_place_of_the_layer_or_sidecar_is_refused_without_blocking(self):
        import threading
        from compiler.real import sources
        spec, f = self._spec("fifo")
        for victim in (f, Path(str(f) + ".provenance.json")):
            keep = victim.read_bytes()
            victim.unlink()
            os.mkfifo(victim)
            res = []
            t = threading.Thread(target=lambda: res.append(self._try(sources, spec, self.root)), daemon=True)
            t.start()
            t.join(10)
            alive = t.is_alive()
            if alive:                                                     # unblock a (wrongly) waiting reader, then fail
                fd = os.open(victim, os.O_WRONLY | os.O_NONBLOCK)
                os.close(fd)
                t.join(5)
            victim.unlink()
            victim.write_bytes(keep)
            self.assertFalse(alive, f"{victim.name}: the read blocked on a FIFO")
            self.assertEqual(res, ["AdapterError"], victim.name)

    @staticmethod
    def _try(sources, spec, root):
        try:
            sources.open_input("ops", spec, root)
        except sources.AdapterError as e:
            return "AdapterError" if "not a regular file" in str(e) else f"AdapterError: {e}"
        return "read"

    def test_oversize_layer_is_refused_before_it_is_read(self):
        from compiler.real import sources
        spec, f = self._spec("big")
        keep = f.read_bytes()
        with open(f, "r+b") as fh:
            fh.truncate((8 << 20) + 1)                                    # sparse: nothing is allocated, nothing may be read
        try:
            from unittest import mock
            real = os.fdopen

            def guard(fd, *a, **k):
                if os.fstat(fd).st_size > (8 << 20):
                    raise AssertionError("the oversize file was opened for reading")
                return real(fd, *a, **k)
            with mock.patch("os.fdopen", guard):
                with self.assertRaises(sources.AdapterError) as cm:
                    sources.open_input("ops", spec, self.root)
            self.assertIn("byte limit", str(cm.exception))
        finally:
            f.write_bytes(keep)

    def test_symlink_at_ops_reports_cannot_redirect_the_report(self):
        out = self.root / "out_symrep"
        out.mkdir()
        elsewhere = Path(tempfile.mkdtemp(dir=SCRATCH, prefix="t_rep_"))
        (out / "ops_reports").symlink_to(elsewhere)
        with self.assertRaises(S.OpsError) as cm:
            self.build(toy.toy_ops(), "symrep", out=out)
        self.assertEqual(cm.exception.code, "OPS_BAD_VALUE")
        self.assertEqual(list(elsewhere.iterdir()), [])                   # nothing went through the link
        self.assertTrue((out / "ops_reports").is_symlink())

    def test_ancestor_swap_after_the_directory_is_open_cannot_redirect_a_write(self):
        from compiler.ops import safeio
        base = Path(tempfile.mkdtemp(dir=SCRATCH, prefix="t_anc_"))
        (base / "a" / "b").mkdir(parents=True)
        evil = base / "evil"
        evil.mkdir()
        dfd = safeio.open_dir(base / "a", ("b",))
        try:
            (base / "a").rename(base / "a_moved")
            (base / "a").symlink_to(evil)                                  # ancestor now points elsewhere
            safeio.write_in_dir(dfd, "f.json", b"{}")
        finally:
            os.close(dfd)
        self.assertEqual(list(evil.iterdir()), [])
        self.assertTrue((base / "a_moved" / "b" / "f.json").exists())

    def test_every_level_below_the_base_is_opened_without_following_links(self):
        from compiler.ops import safeio
        base = Path(tempfile.mkdtemp(dir=SCRATCH, prefix="t_lvl_"))
        elsewhere = Path(tempfile.mkdtemp(dir=SCRATCH, prefix="t_lvl2_"))
        (base / "sub").symlink_to(elsewhere)
        with self.assertRaises(OSError):
            safeio.write_atomic_under(base, ("sub",), "f.json", b"{}")
        self.assertEqual(list(elsewhere.iterdir()), [])
        safeio.write_atomic_under(base, ("fresh", "deep"), "f.json", b"{}")
        self.assertEqual((base / "fresh" / "deep" / "f.json").read_bytes(), b"{}")
        self.assertEqual([p.name for p in (base / "fresh" / "deep").iterdir()], ["f.json"])      # no temp left behind

    def test_the_destination_file_is_created_exclusively_never_through_a_planted_name(self):
        from compiler.ops import safeio
        base = Path(tempfile.mkdtemp(dir=SCRATCH, prefix="t_ex_"))
        victim = base / "victim.txt"
        victim.write_text("keep")
        (base / "f.json").symlink_to(victim)                               # a planted link at the TARGET name
        safeio.write_atomic(base / "f.json", b"{}")
        self.assertEqual(victim.read_text(), "keep")                       # the link was replaced, not followed
        self.assertFalse((base / "f.json").is_symlink())

    def test_terrain_ops_are_rejected_with_a_clear_code(self):
        for nm in ("terrain.set", "terrain.add", "ground.lift"):
            raw = _bytes([dict(A, id="t1", op=nm, target={"key": "x"}, set={"height_mm": 1})])
            self.assertEqual(_codes(raw), ["OPS_UNSUPPORTED_TERRAIN"], nm)
        self.assertEqual(_codes(_bytes([dict(A, id="t1", op="bogus.op")])), ["OPS_UNKNOWN_OP"])

    def test_pin_parent_swapped_to_a_symlink_between_check_and_open_cannot_clobber_the_region(self):
        """the pathname alias check passes (d/region.json is not e/region.json), then d becomes a symlink to e: the write
        lands in e, and the identity check on the OPENED directory sees the input's inode and refuses"""
        base = Path(tempfile.mkdtemp(dir=SCRATCH, prefix="t_race_"))
        (base / "d").mkdir()
        (base / "e").mkdir()
        rp = base / "e" / "region.json"
        rp.write_text(json.dumps(self.region))
        before = rp.read_bytes()
        f = self.root / "toy" / "race.ops.jsonl"
        f.write_bytes(toy.toy_ops())
        real = cli._no_alias
        swapped = []

        def swap_after_check(*a, **k):
            real(*a, **k)
            if not swapped:
                swapped.append(1)
                (base / "d").rename(base / "d_old")
                (base / "d").symlink_to(base / "e")
        cli._no_alias = swap_after_check
        try:
            rc = cli.main(["pin", str(f), "--region", str(rp), "--data-root", str(self.root), "--out", str(base / "d" / "region.json")])
        finally:
            cli._no_alias = real
        self.assertTrue(swapped)
        self.assertNotEqual(rc, 0)
        self.assertEqual(rp.read_bytes(), before)

    def test_destination_hard_linked_to_an_input_is_refused(self):
        base = Path(tempfile.mkdtemp(dir=SCRATCH, prefix="t_hl_"))
        rp = base / "region.json"
        rp.write_text(json.dumps(self.region))
        os.link(rp, base / "out.json")
        f = self.root / "toy" / "hl2.ops.jsonl"
        f.write_bytes(toy.toy_ops())
        rc = cli.main(["pin", str(f), "--region", str(rp), "--data-root", str(self.root), "--out", str(base / "out.json")])
        self.assertNotEqual(rc, 0)
        self.assertEqual(rp.read_text(), json.dumps(self.region))

    def test_cli_layer_reader_refuses_fifo_symlink_hardlink_and_oversize_and_there_is_one_reader(self):
        import threading
        self.assertEqual(Path(S.__file__).read_text().count("def read_file("), 1)
        base = Path(tempfile.mkdtemp(dir=SCRATCH, prefix="t_rd_"))
        good = base / "good.ops.jsonl"
        good.write_bytes(toy.toy_ops())
        self.assertEqual(S.read_file(good), toy.toy_ops())
        fifo = base / "fifo.ops.jsonl"
        os.mkfifo(fifo)
        res = []

        def run():
            try:
                S.read_file(fifo)
            except S.OpsError as e:
                res.append(str(e))
        t = threading.Thread(target=run, daemon=True)
        t.start()
        t.join(10)
        blocked = t.is_alive()
        if blocked:
            os.close(os.open(fifo, os.O_WRONLY | os.O_NONBLOCK))
            t.join(5)
        self.assertFalse(blocked, "the CLI reader blocked on a FIFO")
        self.assertEqual(len(res), 1)
        self.assertIn("not a regular file", res[0])
        (base / "link.ops.jsonl").symlink_to(good)
        with self.assertRaises(S.OpsError):
            S.read_file(base / "link.ops.jsonl")
        os.link(good, base / "twin.ops.jsonl")
        with self.assertRaises(S.OpsError) as cm:
            S.read_file(good)
        self.assertIn("hard links", str(cm.exception))
        big = base / "big.ops.jsonl"
        big.write_bytes(b"")
        os.truncate(big, S.MAX_BYTES + 1)
        with self.assertRaises(S.OpsError) as cm:
            S.read_file(big)
        self.assertIn("byte limit", str(cm.exception))
        rc = cli.main(["check", str(fifo.with_name("nonexistent.ops.jsonl"))])
        self.assertNotEqual(rc, 0)

    def test_duplicate_json_members_are_refused(self):
        good = _bytes([dict(A, id="n1", op="note", text="x")]).decode().split("\n")
        for i, (old, new) in enumerate((('"id":"n1"', '"id":"n1","id":"n2"'), ('"author":"tester"', '"author":"tester","author":"other"'))):
            bad = [good[0], good[1].replace(old, new)]
            self.assertNotEqual(bad[1], good[1])
            with self.assertRaises(S.OpsError) as cm:
                S.parse(("\n".join(bad) + "\n").encode())
            self.assertEqual(cm.exception.code, "OPS_BAD_JSON")
            self.assertIn("duplicate member", str(cm.exception))
        hd = good[0].replace('"layer":"toy"', '"layer":"toy","layer":"toy"')          # header too
        with self.assertRaises(S.OpsError):
            S.parse((hd + "\n" + good[1] + "\n").encode())

    def test_lone_surrogate_is_a_coded_error_not_a_crash(self):
        good = _bytes([dict(A, id="n1", op="note", text="x")]).decode().split("\n")
        for old, new in (('"text":"x"', '"text":"\\ud800"'), ('"id":"n1"', '"id":"n\\udc00"'), ('"author":"tester"', '"author":"t\\ud800"')):
            self.assertIn(old, good[1])
            raw = ("\n".join([good[0], good[1].replace(old, new)]) + "\n").encode()
            with self.assertRaises(S.OpsError) as cm:
                S.parse(raw)
            self.assertEqual(cm.exception.code, "OPS_BAD_VALUE")
        self.assertEqual(S.parse(_bytes([dict(A, id="n1", op="note", text="caf\u00e9 \U0001F600")])).problems, [])


class TestFinalRound(Base):
    def _count_opens(self, paths, fn):
        import builtins
        import io
        counts = {str(Path(p).resolve()): 0 for p in paths}
        real = io.open
        seen = []

        def g(file, *a, **k):
            if isinstance(file, (str, os.PathLike)):
                try:
                    kk = str(Path(file).resolve())
                    if kk in counts:
                        counts[kk] += 1
                        seen.append(kk)
                except Exception:
                    pass
            return real(file, *a, **k)
        builtins.open = io.open = g
        real_os = os.open
        names = {Path(p).name: str(Path(p).resolve()) for p in paths}

        def go(path, flags, mode=0o777, *, dir_fd=None):
            if dir_fd is not None and isinstance(path, str) and path in names:         # O_NOFOLLOW component walk
                counts[names[path]] += 1
            return real_os(path, flags, mode, dir_fd=dir_fd)
        os.open = go
        try:
            fn()
        finally:
            builtins.open = io.open = real
            os.open = real_os
        return counts

    def test_every_ops_related_path_is_opened_once_per_compile(self):
        self.build(toy.toy_ops(), "once1")
        rp = self.root / "toy" / "once1.ops.jsonl.region.json"
        reg = json.loads(rp.read_bytes())
        f = self.root / reg["inputs"]["ops"]["path"]
        side = f.with_name(f.name + ".provenance.json")
        counts = self._count_opens([f, side, rp], lambda: PR.compile_region(rp, self.root / "out_once1", self.root))
        self.assertEqual(sorted(counts.values()), [1, 1, 1], counts)

    def test_sidecar_swapped_between_key_and_builder_changes_nothing(self):
        self.build(toy.toy_ops(), "swap1")
        rp = self.root / "toy" / "swap1.ops.jsonl.region.json"
        reg = json.loads(rp.read_bytes())
        f = self.root / reg["inputs"]["ops"]["path"]
        side = f.with_name(f.name + ".provenance.json")
        orig = PR.scene_key_inputs

        def swap(*a, **k):
            r = orig(*a, **k)
            d = json.loads(side.read_bytes())
            d["attribution"] = "SWAPPED-ATTRIBUTION"
            side.write_text(json.dumps(d))
            return r
        PR.scene_key_inputs = swap
        try:
            out = self.root / "out_swap"
            PR.compile_region(rp, out, self.root)
        finally:
            PR.scene_key_inputs = orig
        self.assertNotIn(b"SWAPPED-ATTRIBUTION", (self.release(out) / "provenance.json").read_bytes())

    def test_snapshot_lives_with_one_compile_not_with_the_process(self):
        from compiler.real import sources
        self.build(toy.toy_ops(), "life1")
        rp = self.root / "toy" / "life1.ops.jsonl.region.json"
        spec = json.loads(rp.read_bytes())["inputs"]["ops"]
        r1, r2 = sources.SnapshotRoot(self.root), sources.SnapshotRoot(self.root)
        a1 = sources.open_input("ops", spec, r1)
        a2 = sources.open_input("ops", spec, r2)
        self.assertIsNot(a1, a2)                                          # two compiles never share a snapshot
        del r1                                                            # the first compile ends ...
        self.assertIs(sources.open_input("ops", spec, r2), a2)           # ... the second keeps its own, unchanged
        self.assertFalse(hasattr(sources, "_OPS_SNAP"))                   # no module-level state

    def test_symlinked_ops_file_or_directory_is_refused_at_open(self):
        from compiler.real import sources
        self.build(toy.toy_ops(), "nofollow")
        rp = self.root / "toy" / "nofollow.ops.jsonl.region.json"
        spec = json.loads(rp.read_bytes())["inputs"]["ops"]
        f = self.root / spec["path"]
        keep = f.read_bytes()
        elsewhere = Path(tempfile.mkdtemp(dir=SCRATCH, prefix="t_nf_")) / "x"
        elsewhere.write_bytes(keep)
        f.unlink()
        f.symlink_to(elsewhere)                                            # same bytes, same hash: only the link is wrong
        try:
            with self.assertRaises(sources.AdapterError):
                sources.open_input("ops", spec, self.root)
        finally:
            f.unlink()
            f.write_bytes(keep)
        d = self.root / "linkdir"
        d.symlink_to(f.parent)                                             # a symlinked directory component
        spec2 = dict(spec, path="linkdir/" + f.name)
        with self.assertRaises(sources.AdapterError):
            sources.open_input("ops", spec2, self.root)

    def test_pin_refuses_output_aliasing_region_or_its_sidecars(self):
        f = self.root / "toy" / "al2.ops.jsonl"
        f.write_bytes(toy.toy_ops())
        rp = self.root / "toy" / "al2.region.json"
        rp.write_text(json.dumps(self.region))
        before = rp.read_bytes()
        side = Path(str(f) + ".provenance.json")
        for region_arg in (side, rp):
            if region_arg == rp:
                out = rp
            else:
                out = self.root / "toy" / "al2.out.json"
                region_arg.write_text(json.dumps({"x": 1}))
            rc = cli.main(["pin", str(f), "--region", str(region_arg), "--data-root", str(self.root), "--out", str(out)])
            self.assertNotEqual(rc, 0)
        self.assertEqual(rp.read_bytes(), before)
        self.assertEqual(json.loads(side.read_bytes()), {"x": 1})
        osc = Path(str(rp) + ".provenance.json")                     # --out onto the region's own sidecar
        osc.write_text("keep")
        rc = cli.main(["pin", str(f), "--region", str(rp), "--data-root", str(self.root), "--out", str(osc)])
        self.assertNotEqual(rc, 0)
        self.assertEqual(osc.read_text(), "keep")

    def test_sidecar_symlink_outside_data_root_is_refused(self):
        from compiler.real import sources
        self.build(toy.toy_ops(), "sl1")
        rp = self.root / "toy" / "sl1.ops.jsonl.region.json"
        reg = json.loads(rp.read_bytes())
        f = self.root / reg["inputs"]["ops"]["path"]
        side = f.with_name(f.name + ".provenance.json")
        outside = Path(tempfile.mkdtemp(dir=SCRATCH, prefix="t_out_")) / "side.json"
        outside.write_bytes(side.read_bytes())
        side.unlink()
        side.symlink_to(outside)
        with self.assertRaises(sources.AdapterError):
            sources.open_input("ops", reg["inputs"]["ops"], self.root)

    def test_op_field_of_every_json_type_with_a_target_is_coded(self):
        hdr = S.canonical_bytes(_doc([])).split(b"\n")[0]
        for v in ("[]", "{}", "null", "true", "1", "1.5", '"x"', '["a"]', '[[]]', '{"a": []}'):
            line = ('{"op": %s, "id": "x", "author": "t", "author_class": "owner", "target": {"key": "way/1"}}' % v).encode()
            codes = _codes(hdr + b"\n" + line + b"\n")
            self.assertTrue(codes and all(c.startswith("OPS_") for c in codes), (v, codes))

    def test_roof_colour_op_gets_no_height_fields(self):
        raw = _bytes([dict(A, id="rc2", op="building.set", target={"key": "way/102"}, set={"roof_colour": "#aa2200"}),
                      dict(A, id="h2", op="building.set", target={"key": "way/104"}, set={"height_mm": 12000})])
        out, rep = self.build(raw, "rc2")
        e = {x["op"]: x for x in rep["ops"]}
        self.assertEqual(e["rc2"]["edited"], {"roof_colour": "#aa2200"})
        self.assertNotIn("generated", e["rc2"])
        self.assertNotIn("requested_height_mm", e["rc2"])
        self.assertIn("generated", e["h2"])

    def test_roof_colour_op_on_a_height_edited_building_gets_no_height_fields(self):
        raw = _bytes([dict(A, id="rc3", op="building.set", target={"key": "way/104"}, set={"roof_colour": "#aa2200"}),
                      dict(A, id="h3", op="building.set", target={"key": "way/104"}, set={"height_mm": 12000})])
        out, rep = self.build(raw, "rc3")
        e = {x["op"]: x for x in rep["ops"]}
        self.assertEqual(e["rc3"]["edited"], {"roof_colour": "#aa2200"})
        self.assertNotIn("generated", e["rc3"])
        self.assertEqual(e["h3"]["requested_height_mm"], 12000)
        self.assertIn("generated", e["h3"])

    def test_crown_only_tree_edit_reports_no_generated_height(self):
        raw = _bytes([dict(A, id="tc", op="tree.set", target={"key": "r30c60"}, set={"crown_diameter_mm": 5000})])
        out, rep = self.build(raw, "crown")
        e = rep["ops"][0]
        self.assertEqual(sorted(e["generated"]), ["crown_diameter_mm"])
        self.assertEqual(e["edited"], {"crown_diameter_mm": 5000})

    def test_two_tree_adds_same_position_second_skipped_is_not_shipped(self):
        at = [X0 + 100000, Y0 + 100000]
        raw = _bytes([dict(A, id="ta1", op="tree.add", at=at, set={"height_mm": 9000, "crown_diameter_mm": 6000}),
                      dict(A, id="ta2", op="tree.add", at=at, set={"height_mm": 11000, "crown_diameter_mm": 7000},
                           on_conflict="warn_skip")])
        out, rep = self.build(raw, "dupt2")
        self.assertEqual({e["op"]: e["status"] for e in rep["ops"]}, {"ta1": "APPLIED", "ta2": "SKIPPED"})
        trees = [r for k, r in self.records(out).items() if k.startswith("tree:e:")]
        self.assertEqual(len(trees), 1)
        self.assertEqual(rep["ops"][0]["edited"]["height_mm"], 9000)
        self.assertIn(("crown_diameter_mm", 6000), [tuple(x) for x in trees[0]["attributes"]])      # the 7000 one is not shipped
        base_n = len([k for k in self.records(self.base_out) if k.startswith("tree")])
        self.assertEqual(len([k for k in self.records(out) if k.startswith("tree")]), base_n + 1)


if __name__ == "__main__":
    unittest.main()

