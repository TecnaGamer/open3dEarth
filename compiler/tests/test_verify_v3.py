"""VERIFY-3 (V3 sweep + V4 admission, record, recheck, cache, recipe, CLI), research/places/verify1/IMPLEMENTATION_V3V4.md.
Honesty: the sweep, lint, vocabulary, cache and recheck tests are FAIL-FIRST where a planted fault is detected (named in the test); the determinism and
'accepted' tests are POSITIVE controls. The toy region is compiled once per class."""
import ast
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from compiler import canon
from compiler.real import code_closure as cc
from compiler.tests.test_verify import ToyBase
from compiler.verify import admission as A, cache as CA, cli, compare as C, delta as D, record as REC, recipe as RP, release as R, report as RPT, sweep as S


class SweepUnits(ToyBase):
    def test_regions_partition_every_product(self):
        for p in sorted(self.r0.manifest["products"]):
            if p in ("collision.o3col", "features.arrow", "visual.glb"):
                continue                                              # big: partition-checked by the sweep run itself
            data = (self.b0 / p).read_bytes()
            S.partition_check(S.regions_for(p, data), len(data))

    def test_partition_check_detects_a_gap(self):
        rg = S.regions_for("ownership.json", (self.b0 / "ownership.json").read_bytes())
        rg[0].spans = rg[0].spans[1:] if len(rg[0].spans) > 1 else [(rg[0].spans[0][0] + 1, rg[0].spans[0][1])]
        with self.assertRaises(AssertionError):
            S.partition_check(rg, (self.b0 / "ownership.json").stat().st_size)

    def test_plan_hits_every_region_and_lane_bit(self):
        for p in ("instances.arrow", "assets.glb"):
            data = (self.b0 / p).read_bytes()
            rg = S.regions_for(p, data)
            cov = S.coverage(rg, S.plan(rg))
            self.assertEqual((cov["uncovered"], cov["lane_bit_gaps"]), ([], []), p)

    def test_coverage_detects_a_dropped_region(self):
        data = (self.b0 / "ownership.json").read_bytes()
        rg = S.regions_for("ownership.json", data)
        fl = [f for f in S.plan(rg) if f[0] != rg[3].name]
        self.assertIn(rg[3].name, S.coverage(rg, fl)["uncovered"])

    def test_sweep_no_survivor_on_small_products(self):
        ev_cache = {}
        for p in ("ownership.json", "instances.arrow", "materials.json"):
            res = S.sweep_product(self.r0, self.b0, p)
            self.assertEqual(res["survivors"], [], (p, res["survivors"][:3]))
            self.assertEqual(res["coverage"]["uncovered"], [])
            self.assertGreater(res["outcomes"].get("CHANGED", 0) + sum(v for k, v in res["outcomes"].items() if k.startswith("REFUSE")), res["n_flips"] - 1)

    def test_evaluator_reports_same_for_the_unflipped_product(self):
        """positive control: the classifier is not 'everything changed': the original bytes classify SAME"""
        for p in ("ownership.json", "assets.glb", "collision.o3col"):
            self.assertEqual(S.Evaluator(self.r0).classify(p, (self.b0 / p).read_bytes())[0], "SAME", p)

    def test_local_classifier_agrees_with_full_verify(self):
        rg = S.regions_for("instances.arrow", (self.b0 / "instances.arrow").read_bytes())
        fl = S.plan(rg)
        out = S.cross_check(self.r0, self.b0, self.root / "cc", "instances.arrow", fl, n=12)
        self.assertTrue(all(o["agree"] for o in out), out)


class Admission(unittest.TestCase):
    def test_lint_clean(self):
        self.assertEqual(A.lint(), [])

    def test_lint_detects_unregistered_producer_and_law(self):
        with tempfile.TemporaryDirectory() as d:
            pkg = Path(d)
            (pkg / "verify").mkdir()
            (pkg / "rogue.py").write_text("from compiler.verify.delta import DeltaProducer\nclass X(DeltaProducer):\n    pass\n")
            probs = A.lint(pkg)
            self.assertTrue(any("rogue.py" in p for p in probs), probs)

    def test_lint_detects_ceiling_without_module(self):
        with mock.patch.dict(A.PRODUCER_MODULES, {}, clear=False):
            saved = dict(A.PRODUCER_MODULES)
            A.PRODUCER_MODULES.pop("rules")
            try:
                self.assertTrue(any("rules" in p for p in A.lint()))
            finally:
                A.PRODUCER_MODULES.update(saved)

    def test_mechanism_digest_tracks_the_closure(self):
        base = A.mechanism_digest()
        self.assertEqual(base, A.mechanism_digest())
        real = cc.read_bytes
        target = A.PKG / "canon.py"

        def patched(p, *a, **k):
            b = real(p, *a, **k)
            return b + b"# x" if Path(p).resolve() == target.resolve() else b
        if hasattr(cc, "read_bytes"):
            with mock.patch.object(cc, "read_bytes", patched):
                self.assertNotEqual(base, A.mechanism_digest())

    def test_closure_contains_decoder_dependencies_and_producer(self):
        names = {Path(p).name for p in A.closure_modules().values()}
        for n in ("canon.py", "product_formats.py", "sculpt.py", "isolation.py"):
            self.assertIn(n, names)

    def test_vocabulary_covers_every_emitted_code(self):
        used = set()
        for f in (A.PKG / "verify").glob("*.py"):
            for n in ast.walk(ast.parse(f.read_bytes())):
                if isinstance(n, ast.Call):
                    fn = getattr(n.func, "id", getattr(n.func, "attr", ""))
                    if fn in ("refuse", "Violation"):
                        for a in list(n.args) + [k.value for k in n.keywords]:
                            if isinstance(a, ast.Constant) and isinstance(a.value, str) and a.value.isupper() and "_" in a.value or (isinstance(a, ast.Constant) and a.value in ("ROUNDTRIP", "FRAME", "MANIFEST", "OWNER_SET")):
                                used.add(a.value)
        missing = sorted(c for c in used if c not in RPT.VOCAB)
        self.assertEqual(missing, [])

    def test_recipe_lockstep_with_ops_schema(self):
        from compiler.ops import schema
        fam = {o for f in schema.EXPERIMENTAL_FAMILIES for o in f[2]}
        self.assertEqual(fam, set(RP.EXPERIMENTAL_OPS))

    def test_baseline_ops_text(self):
        head = json.dumps({"schema": "x"})
        lay = "\n".join([head, json.dumps({"op": "note", "id": "a"}), json.dumps({"op": "terrain.sculpt", "id": "b"})]) + "\n"
        text, removed = RP.baseline_ops_text(lay)
        self.assertEqual(removed, ["b"])
        RP.assert_baseline(text)
        only = "\n".join([head, json.dumps({"op": "terrain.sculpt", "id": "b"})]) + "\n"
        self.assertEqual(RP.baseline_ops_text(only)[0], None)
        with self.assertRaises(AssertionError):
            RP.assert_baseline(lay)


class Workflow(ToyBase):
    def test_build_baseline_equals_flag_off_compile(self):
        rp = self.Toy3.pin("bump2", [self.stroke])
        rel, removed = RP.build_baseline(rp, self.root / "bump2.ops.jsonl", self.root / "ws", self.root)
        self.assertTrue(removed)
        self.assertEqual(R.load_release(rel).manifest_digest, self.r0.manifest_digest)

    def _verdict(self):
        d = self.sculpt_delta()
        d = D.Delta(d.layer, RP.digest(), d.producer, d.entries, d.baseline_ops)
        v = C.verify(self.r0, self.b1, d)
        self.assertEqual(v.status, "ACCEPT")
        return d, v

    def unblocked(self):
        """b1 without its verification block (the compile publishes one since VERIFY-7): a valid release re-hashed without the key"""
        from compiler import canon
        m = json.loads((self.b1 / "manifest.json").read_bytes())
        m.pop("verification", None)
        mb = canon.canonical_bytes(m)
        d = self.root / "unblocked" / canon.hex_of(canon.digest_bytes(mb))
        if not d.exists():
            d.mkdir(parents=True)
            for n in set(m["products"]) | {"ledger.json"}:
                shutil.copyfile(self.b1 / n, d / n)
            (d / "manifest.json").write_bytes(mb)
        return d

    def test_attach_recheck_ok_and_failures(self):
        d, v = self._verdict()
        r1 = R.load_release(self.b1)
        blk = REC.make_block(v, d, self.r0, r1)
        dest = REC.attach(self.b1, blk, self.root / "att")
        self.assertTrue(REC.recheck(dest, self.b0, d).ok)
        self.assertEqual(REC.recheck(self.unblocked(), self.b0, d).status, "NO_BLOCK")      # (VERIFY-7: the compile's own b1 now carries the gate's block)
        # wrong delta
        e = d.entries[0]
        d2 = D.Delta(d.layer, d.baseline_recipe, d.producer, [D.Entry(e.selector, e.products, e.law, {**e.params, "assertion_aspects": []})], d.baseline_ops)
        self.assertEqual(REC.recheck(dest, self.b0, d2).status, "DELTA_MISMATCH")
        # wrong baseline
        self.assertEqual(REC.recheck(dest, self.b1, d).status, "BASELINE_MISMATCH")
        # stale mechanism
        with mock.patch.object(A, "mechanism_digest", lambda: "0" * 64), mock.patch.object(C, "mechanism_digest", lambda: "0" * 64):
            self.assertEqual(REC.recheck(dest, self.b0, d).status, "STALE_MECHANISM")
        # a block that is not ACCEPT cannot be made
        bad = C.verify(self.r0, self.b1)
        with self.assertRaises(REC.BlockError):
            REC.make_block(bad, d, self.r0, r1)

    def test_tampered_block_and_manifest_refused(self):
        d, v = self._verdict()
        blk = REC.make_block(v, d, self.r0, R.load_release(self.b1))
        for mut in (lambda b: b.update(extra=1), lambda b: b.update(status="REJECT"), lambda b: b.update(verdict_digest="")):
            b = dict(blk)
            mut(b)
            with self.assertRaises(REC.BlockError):
                REC.check_block(b)
        dest = REC.attach(self.b1, blk, self.root / "att2")
        m = json.loads((dest / "manifest.json").read_bytes())
        m["verification"]["verdict_digest"] = "f" * 64
        (dest / "manifest.json").write_bytes(canon.canonical_bytes(m))
        self.assertIn(REC.recheck(dest, self.b0, d).status, ("VERDICT_MISMATCH", "NOT_ACCEPT", "BLOCK_INVALID", "CORE_MISMATCH"))

    def test_block_does_not_change_the_core_digest(self):
        d, v = self._verdict()
        r1 = R.load_release(self.b1)
        dest = REC.attach(self.b1, REC.make_block(v, d, self.r0, r1), self.root / "att3")
        self.assertEqual(R.load_release(dest).manifest_core_digest, r1.manifest_core_digest)
        self.assertEqual(C.verify(self.r0, dest, d).status, "ACCEPT")

    def test_cache_hit_miss_tamper_and_key(self):
        cd = self.root / "cache"
        st = {}
        a = CA.load(self.b0, cd, stats=st)
        self.assertEqual(st["cache"], "miss")
        st = {}
        b = CA.load(self.b0, cd, stats=st)
        self.assertEqual(st["cache"], "hit")
        self.assertEqual(a.manifest_digest, b.manifest_digest)
        v1 = C.verify(self.b0, self.b1, self.sculpt_delta(), cache_dir=cd)
        v2 = C.verify(self.b0, self.b1, self.sculpt_delta(), cache_dir=cd)
        self.assertEqual(v1.digest(), v2.digest())
        self.assertEqual(v2.meta["cache"], {"baseline": "hit", "layered": "hit"})
        # key follows the mechanism
        self.assertNotEqual(CA.key_for(self.b0, "a"), CA.key_for(self.b0, "b"))
        # corrupt entry = rebuilt
        for f in cd.glob("*.universe"):
            f.write_bytes(f.read_bytes()[:-10])
        st = {}
        CA.load(self.b0, cd, stats=st)
        self.assertEqual(st["cache"], "miss")
        # a product edited under an unchanged manifest is refused, never served from the cache
        cp = self.root / "tamper"
        shutil.copytree(self.b0, cp)
        CA.load(cp, cd)
        data = bytearray((cp / "ownership.json").read_bytes())
        data[-3] ^= 1
        (cp / "ownership.json").unlink()
        (cp / "ownership.json").write_bytes(bytes(data))
        with self.assertRaises(R.ReleaseRefusal):
            CA.load(cp, cd)

    def test_deterministic_verdict_digest_and_baseline_build(self):
        d = self.sculpt_delta()
        self.assertEqual(C.verify(self.b0, self.b1, d).digest(), C.verify(self.r0, R.load_release(self.b1), d).digest())
        rp = self.Toy3.pin("bump3", [self.stroke])
        a, _ = RP.build_baseline(rp, self.root / "bump3.ops.jsonl", self.root / "wsa", self.root)
        b, _ = RP.build_baseline(rp, self.root / "bump3.ops.jsonl", self.root / "wsb", self.root)
        for f in sorted(p.name for p in a.iterdir()):
            self.assertEqual((a / f).read_bytes(), (b / f).read_bytes(), f)

    def test_cli_report_codes_recheck_attach(self):
        import io
        import contextlib
        d, v = self._verdict()
        dp = self.root / "d.json"
        dp.write_text(json.dumps(d.to_record()))
        def run(*a):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli.main(list(a))
            return rc, buf.getvalue()
        rc, out = run("verify", str(self.b0), str(self.b1), "--delta", str(dp))
        self.assertEqual(rc, 0)
        self.assertIn("ACCEPT", out)
        rc, out = run("verify", str(self.b0), str(self.b1))
        self.assertEqual(rc, 1)
        self.assertIn("UNCOVERED_CHANGE", out)
        rc, out = run("codes")
        self.assertEqual(rc, 0)
        self.assertIn("UNCOVERED_CHANGE", out)
        rc, out = run("attach", str(self.b0), str(self.b1), "--delta", str(dp), "--dest", str(self.root / "att4"))
        self.assertEqual(rc, 0)
        dest = next((self.root / "att4").iterdir())
        rc, out = run("verify", "--recheck", str(dest), "--baseline", str(self.b0), "--delta", str(dp))
        self.assertEqual(rc, 0, out)
        rc, out = run("verify", "--recheck", str(self.b1), "--baseline", str(self.b0), "--delta", str(dp))
        self.assertEqual(rc, 3)



class LayeredMutants(ToyBase):
    """A5 layered mode: mutate the LAYERED build and judge (B0, mutant, Delta). Positive control first: the unmutated layered build is ACCEPT."""

    def test_layered_mutants_not_accepted(self):
        from compiler.verify import mutations as M
        d = self.sculpt_delta()
        self.assertEqual(C.verify(self.r0, self.b1, d).status, "ACCEPT")                     # the control
        res = M.run_layered(self.b0, self.b1, self.root / "lay", d, self.r0)
        applied = [r for r in res if r["status"] != "SKIP"]
        self.assertGreaterEqual(len(applied), 4, res)
        for r in applied:
            with self.subTest(mutant=r["name"]):
                self.assertTrue(r["ok"], r)
        self.last = res
        print("LAYERED", [(r["name"], r["status"], r.get("codes")) for r in res])


if __name__ == "__main__":
    unittest.main()
