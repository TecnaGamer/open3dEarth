"""VERIFY-2 (V1 release model + V2 Delta/law/compare engine + mutation harness), research/places/verify1/DESIGN.md, IMPLEMENTATION_V1V2.md.

Evidence classes (see IMPLEMENTATION_V1V2.md section 6):
  POSITIVE controls : an identical release, a collision vertex renumbering, a real sculpt inside its Delta must be ACCEPTED.
  NEGATIVE tests    : every mutant of compiler/verify/mutations.py (planted change per product, structural) must NOT be accepted; each test names the mutant.
  The toy region (compiler/ops/toy.py) is compiled fresh into a temp dir; the real-data classes skip when /home/tecnagamer/open3dearth-data is absent."""
import copy
import glob
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

from compiler import canon
from compiler.ops import sculpt as SC, toy
from compiler.tests.test_terrain1 import fstroke
from compiler.verify import compare as C, delta as D, laws as L, mutations as M, release as R

DATA = Path("/home/tecnagamer/open3dearth-data")
os.environ["O3E_VERIFY_TEST_PRODUCER"] = "1"          # the "test" producer exists only where this is set (REVIEW1 L3); the CLI never sets it


def _one(p):
    return Path(sorted(glob.glob(str(p / "releases" / "*")))[0])


class Units(unittest.TestCase):
    """canonical digests, decoder registry, Delta schema (no compile)"""

    def test_decoder_registry_covers_every_admissible_product(self):
        R.check_decoder_coverage()

    def test_float_bit_patterns(self):
        self.assertNotEqual(R.tree_text({"a": 0.0}), R.tree_text({"a": -0.0}))
        self.assertNotEqual(R.tree_text({"a": 1}), R.tree_text({"a": 1.0}))
        self.assertNotEqual(R.adigest(np.array([0.0], "<f4")), R.adigest(np.array([-0.0], "<f4")))
        self.assertNotEqual(R.adigest(np.array([1], "<i4")), R.adigest(np.array([1], "<i8")))
        with self.assertRaises(ValueError):
            R.tree_text({"a": float("nan")})

    def test_fid_normalisation(self):
        # the real namespace has hyphens ("o3e-default"): a first version of the pattern silently never matched it
        a = R.Idmap({"f-o3e-default-0000000001": ("F", "road", "k1")})
        b = R.Idmap({"f-o3e-default-0000000007": ("F", "road", "k1")})
        self.assertEqual(a.digest(["f-o3e-default-0000000001"]), b.digest(["f-o3e-default-0000000007"]))
        self.assertNotEqual(a.digest(["f-o3e-default-0000000001"]), a.digest(["f-o3e-default-0000000002"]))
        self.assertNotEqual(a.digest(["f-o3e-default-0000000001"]), a.digest(["f-o3e-default-0000000001x"]))

    def test_strict_json_rejects_duplicates_and_nan(self):
        for bad in (b'{"a":1,"a":2}', b'{"a":NaN}', b"\xff"):
            with self.assertRaises(R.ReleaseRefusal):
                R.loads(bad, "x")

    def _delta(self, **kw):
        e = dict(selector={"classes": ["terrain"], "polygon_mm": [[0, 0], [10000, 0], [10000, 10000]]}, products=[], law="L-ZONLY",
                 params={"region_mm": [[0, 0], [10000, 0], [10000, 10000]], "classes": ["terrain"]})
        e.update(kw)
        return {"schema": "o3e.delta/1", "layer": "l", "baseline_recipe": "r", "baseline_ops": "none", "producer": {"name": "terrain.sculpt", "version": "1", "closure_digest": "c"},
                "entries": [e]}

    def test_delta_roundtrip_and_digest(self):
        d = D.Delta.from_record(self._delta())
        d2 = D.Delta.loads(d.canonical_bytes())
        self.assertEqual(d.digest(), d2.digest())

    def test_delta_refusals(self):
        bad = {
            "unknown law": self._delta(law="L-ANY"),
            "class outside ceiling": self._delta(selector={"classes": ["building"], "polygon_mm": [[0, 0], [10, 0], [10, 10]]}),
            "region over ceiling": self._delta(selector={"classes": ["terrain"], "polygon_mm": [[0, 0], [5000000, 0], [5000000, 5000000]]}),
            "keys under sculpt producer": self._delta(selector={"keys": [["terrain", "s", "k"]]}),
            "unknown param": self._delta(params={"region_mm": [[0, 0], [1, 0], [1, 1]], "classes": ["terrain"], "free": "all"}),
            "product not freeable": self._delta(products=["ownership.json"]),
        }
        for what, rec in bad.items():
            with self.assertRaises(D.DeltaError, msg=what):
                D.Delta.from_record(rec)
        r = self._delta()
        r["producer"]["name"] = "nobody"
        with self.assertRaises(D.DeltaError):
            D.Delta.from_record(r)
        r = self._delta()
        r["extra"] = 1
        with self.assertRaises(D.DeltaError):
            D.Delta.from_record(r)
        with self.assertRaises(D.DeltaError):
            D.Delta.loads(json.dumps(self._delta()).replace('"layer"', '"layer": "dup", "layer"').encode())
        with self.assertRaises(D.DeltaError):
            D.Delta.loads(json.dumps(self._delta()).replace("10000, 0]", "10000.5, 0]", 1).encode())      # float in an integer-only record

    def test_delta_overlap_in_keys(self):
        rec = self._delta(selector={"keys": [["building", "s", "k"]]}, law="L-OWNGEOM-Z", params={"classes": ["building"], "base": {"F/building/s\x1fk": [0]}})
        rec["producer"]["name"] = "test"
        rec["entries"].append(copy.deepcopy(rec["entries"][0]))
        with self.assertRaises(D.DeltaError):
            D.Delta.from_record(rec)


class ToyBase(unittest.TestCase):
    """toy region: b0 = layer-free, b1 = fstroke sculpt (flat ground nothing else reads). Compiled once per class."""

    @classmethod
    def setUpClass(cls):
        from compiler.real import pipeline_real as PR
        from compiler.tests.test_terrain3 import Toy3
        cls.tmp = tempfile.TemporaryDirectory(dir="/tmp")
        cls.root = Path(cls.tmp.name)
        cls.region_path = toy.make_toy(cls.root)
        cls.region = json.loads(cls.region_path.read_text())
        cls.Toy3 = Toy3
        Toy3.root = cls.root
        Toy3.region = cls.region
        PR.compile_region(cls.region_path, cls.root / "out_b0", cls.root)
        cls.b0 = _one(cls.root / "out_b0")
        cls.stroke = fstroke()
        cls.r0 = R.load_release(cls.b0)
        PR.compile_region(Toy3.pin.__func__(Toy3, "bump", [cls.stroke]), cls.root / "out_b1", cls.root)
        cls.b1 = _one(cls.root / "out_b1")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    @classmethod
    def ops_digest(cls, b=None) -> str:
        m = json.loads((Path(b or cls.b1) / "manifest.json").read_bytes())
        return [i["digest"] for i in m["inputs"] if i["name"] == "ops"][0]

    @classmethod
    def sculpt_delta(cls, margin_m=None, shrink=1.0, producer="test", tol_um=None, attrs=None, region_scale=1.0, aspects=("height",)):
        """the sculpt Delta of the toy: selector polygon = the stroke support + the compile's own margin, bound to the layer digest, the live recipe and (for a
        real producer) the live closure. Version-tolerant on purpose: test_verify_v5 runs the same probes against the pre-fix tree."""
        from compiler.real import pipeline_real as PR, terrain as T
        from compiler.verify import recipe as RP
        conv = PR.make_converter(cls.region)
        if margin_m is None:
            P = json.loads((cls.b1 / "manifest.json").read_bytes())["config"]["params"]
            margin_m = SC.locality_margin_m(int(P["drape_cell_mm"]), T.sculpt_reach_mm(P))
        poly = SC.support_local(conv, cls.r0_frame(), SC.support_polygon([cls.stroke]), margin_m)
        c = poly.centroid
        pts = [[int(round((c.x + (x - c.x) * shrink) * 1000)), int(round((c.y + (y - c.y) * shrink) * 1000))] for x, y in list(poly.exterior.coords)[:-1]]
        big = [[int(round((c.x + (x - c.x) * shrink * region_scale) * 1000)), int(round((c.y + (y - c.y) * shrink * region_scale) * 1000))] for x, y in list(poly.exterior.coords)[:-1]]
        names = sorted(T.HEIGHT_DERIVED) if attrs is None else attrs
        params = {"region_mm": big, "classes": list(SC.GROUND_CLASSES), "attrs": names}
        if tol_um is not None:                  # there is no tolerance parameter any more (VERIFY-7 M-B): a Delta that carries one is refused
            params["tol_um"] = tol_um
        if aspects:
            params["assertion_aspects"] = sorted(aspects)
        if names:
            params["attr_kinds"] = {n: T.HEIGHT_DERIVED[n] if n in T.HEIGHT_DERIVED else "share" for n in names}
        ent = D.Entry({"classes": list(SC.GROUND_CLASSES), "polygon_mm": pts}, (), "L-ZONLY", params)
        closure = "n/a"
        try:
            from compiler.verify import admission
            closure = admission.producer_closure_digest(producer) if producer not in ("test", "none") else "n/a"
        except (ImportError, AttributeError, KeyError):
            pass
        kw = {}
        import inspect
        if "baseline_ops" in inspect.signature(D.Delta.__init__).parameters:
            kw["baseline_ops"] = "none"
        return D.Delta(cls.ops_digest(), RP.digest(), {"name": producer, "version": "1", "closure_digest": closure}, [ent], **kw)

    @classmethod
    def layer_ops_bytes(cls) -> bytes:
        return (cls.root / "bump.ops.jsonl").read_bytes()

    @classmethod
    def r0_frame(cls):
        from compiler.coordinates import LocalFrame
        return LocalFrame.from_record(cls.r0.frame_record)


class ToyRelease(ToyBase):
    def test_roundtrip_on_every_product(self):
        self.assertEqual(set(self.r0.roundtrip), set(self.r0.products))
        self.assertGreaterEqual(len(self.r0.products), 8)             # toy has instances, assets and materials too

    def test_every_record_has_one_owner_and_counts(self):
        for (p, o), rec in self.r0.records.items():
            self.assertEqual(rec.owner, o)
        self.assertEqual(self.r0.counts["features.arrow"], len([1 for (p, o) in self.r0.records if p == "features.arrow"]))

    def test_identity_with_empty_delta_accepts(self):
        v = C.verify(self.r0, self.b0)
        self.assertEqual(v.status, "ACCEPT", v.violations[:2])
        self.assertEqual(v.stats["changed"], 0)

    def test_deterministic_verdict(self):
        d = self.sculpt_delta()
        a, b = C.verify(self.b0, self.b1, d), C.verify(self.b0, self.b1, d)
        self.assertEqual(a.digest(), b.digest())

    def test_real_sculpt_accepted_inside_its_delta(self):
        v = C.verify(self.r0, self.b1, self.sculpt_delta())
        self.assertEqual(v.status, "ACCEPT", [x.to_record() for x in v.violations[:3]])
        pp = v.stats["per_product"]
        self.assertGreater(v.stats["covered_changed"], 0)
        kinds = [p for p in ("features.arrow", "visual.glb", "collision.o3col", "provenance.json") if pp.get(p, {}).get("covered", 0) > 0]
        self.assertGreaterEqual(len(kinds), 3, pp)

    def test_same_sculpt_with_empty_delta_rejected(self):
        v = C.verify(self.r0, self.b1)
        self.assertEqual(v.status, "REJECT")
        self.assertIn("UNCOVERED_CHANGE", {x.code for x in v.violations})

    def test_law_that_frees_too_little_rejected(self):
        """A3h: right owners selected, region too small => the law is enforced inside the Delta"""
        v = C.verify(self.r0, self.b1, self.sculpt_delta(shrink=0.3))
        self.assertEqual(v.status, "REJECT")
        self.assertTrue({"LAW_REGION", "LAW_SEAM"} & {x.code for x in v.violations}, [x.code for x in v.violations])

    def test_undeclared_height_derived_attribute_rejected(self):
        """the genuine sculpt with NO attribute declared: ACCEPT only if it changed no height-derived attribute (the non-vacuous planted case is test_verify_v5 L8)"""
        v = C.verify(self.r0, self.b1, self.sculpt_delta(attrs=[]))
        if any(x.code == "LAW_FIELD" for x in v.violations):
            self.assertEqual(v.status, "REJECT")
        else:
            self.assertEqual(v.status, "ACCEPT", v.stats["per_product"]["features.arrow"])

    def test_baseline_vs_itself_flag_off_identical_path(self):
        """identical releases through the CLI-level API: ACCEPT with 0 changed records"""
        v = C.verify(self.b0, self.b0, D.Delta.empty())
        self.assertEqual((v.status, v.stats["changed"]), ("ACCEPT", 0))

    def test_cli(self):
        from compiler.verify import cli
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = cli.main(["verify", str(self.b0), str(self.b0), "--json"])
        self.assertEqual((rc, json.loads(out.getvalue())["status"]), (0, "ACCEPT"))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["verify", str(self.b0), str(self.b1), "--json"]), 1)


class ToyMutations(ToyBase):
    """one test per mutant: each NOT_ACCEPT mutant is caught, each positive control accepted. Sub-tests name the mutant."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.setUpVerdicts()

    @classmethod
    def setUpVerdicts(cls):
        """the verdicts of the whole mutation corpus, computed at CLASS level (VERIFY-11 H1: the inventory traces this hook and re-runs it inside site_off)"""
        cls.results = M.run(cls.b0, cls.root / "mut", base_release=cls.r0)

    def test_every_mutant_judged_as_expected(self):
        applied = [r for r in self.results if r["status"] != "SKIP"]
        self.assertGreaterEqual(len(applied), 40, [r["name"] for r in self.results if r["status"] == "SKIP"])
        for r in applied:
            with self.subTest(mutant=r["name"]):
                self.assertTrue(r["ok"], r)

    def test_positive_controls_exist_and_pass(self):
        pos = [r for r in self.results if r.get("expect") == "ACCEPT"]
        self.assertTrue(pos)
        for r in pos:
            self.assertEqual(r["status"], "ACCEPT", r)

    def test_every_product_has_a_planted_change(self):
        got = {r["product"] for r in self.results if r["status"] != "SKIP" and r.get("expect") == "NOT_ACCEPT"}
        for p in self.r0.products:
            self.assertIn(p, got, f"no applied mutant for product {p}")

    def test_skips_are_only_absent_products_or_known(self):
        skipped = {r["name"] for r in self.results if r["status"] == "SKIP"}
        absent = {m.name for m in M.MUTATIONS if m.product not in self.r0.products}
        self.assertLessEqual(skipped - absent, {"glb.vertex_negzero", "glb.padding_byte"}, skipped)

    def test_negative_zero_far_vertex(self):
        """+0.0 -> -0.0 in ONE float32 vertex coordinate (a value strictly inside the accessor's min/max, so only the bit-pattern comparison can see it).
        Step 1 builds a valid base' with that coordinate exactly +0.0; step 2 flips its sign bit. base' vs base' ACCEPT, base' vs mutant REJECT."""
        import struct
        f = M.Files(self.b0)
        j, vb, arrs = M._glb(f, "visual.glb")
        site = None
        for nd in j["nodes"]:
            for p in j["meshes"][nd["mesh"]]["primitives"]:
                ai = p["attributes"]["POSITION"]
                a = arrs[ai]
                lo, hi = a.min(axis=0), a.max(axis=0)
                for col in (0, 2):
                    if len(a) >= 3 and lo[col] < 0.0 < hi[col]:
                        row = int(np.argmax((a[:, col] > lo[col]) & (a[:, col] < hi[col])))
                        site = (ai, row, col)
                        break
                if site:
                    break
            if site:
                break
        self.assertIsNotNone(site)
        ai, row, col = site
        view = j["accessors"][ai]["bufferView"]
        off = (row * 3 + col) * 4
        vb[view][off:off + 4] = struct.pack("<f", 0.0)
        M._put_glb(f, "visual.glb", j, vb)
        base = self.root / "nz_base"
        M.write_mutant(f, base)
        f2 = M.Files(base)
        data = bytearray(f2.get("visual.glb"))
        j2, vb2, _ = M._glb(f2, "visual.glb")
        goff = 20 + struct.unpack("<I", data[12:16])[0] + 8 + j2["bufferViews"][view].get("byteOffset", 0) + off
        self.assertEqual(bytes(data[goff:goff + 4]), b"\x00\x00\x00\x00")
        data[goff + 3] |= 0x80
        f2.put("visual.glb", bytes(data))
        mut = self.root / "nz_mut"
        M.write_mutant(f2, mut)
        rb = R.load_release(base)
        self.assertEqual(C.verify(rb, base).status, "ACCEPT")
        v = C.verify(rb, mut)
        self.assertEqual(v.status, "REJECT")
        self.assertTrue(any(x.code == "UNCOVERED_CHANGE" and x.product == "visual.glb" for x in v.violations), [x.to_record() for x in v.violations[:2]])

    def test_fuzz_sample_never_accepts(self):
        for p in ("features.arrow", "collision.o3col", "visual.glb", "instances.arrow"):
            for off, status, codes in M.fuzz(self.b0, self.root / "fz", p, 6, base_release=self.r0):
                self.assertNotEqual(status, "ACCEPT", (p, off))


@unittest.skipUnless((DATA / "terrain1fells").is_dir(), "real Fells releases not present")
class RealFells(unittest.TestCase):
    def test_roundtrip_and_sculpts(self):
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "research/places/verify1"))
        import real_run
        a = R.load_release(real_run.rp("out_b0"))
        self.assertEqual(len(a.roundtrip), 8)
        self.assertEqual(C.verify(a, a).status, "ACCEPT")
        v = C.verify(a, real_run.rp("out_t5_flata"), real_run.delta_for("flata"))
        self.assertEqual(v.status, "ACCEPT", [x.to_record() for x in v.violations[:2]])
        self.assertEqual(v.stats["covered_changed"], 8)
        v = C.verify(a, real_run.rp("out_b1"), real_run.delta_for("bump15"))
        self.assertEqual(v.status, "REJECT")                    # the 15 m stroke reaches two buildings (as the TERRAIN-5 gate says)
        self.assertTrue(any(x.owner[1] == "building" for x in v.violations))


if __name__ == "__main__":
    unittest.main()
