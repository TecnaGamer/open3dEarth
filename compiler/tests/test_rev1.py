"""REV-1 regression tests: trailing-newline regexes, validation overall states, cache identity by code digest."""
import re
import unittest

from compiler import coordinates, workspace
from compiler.identity import AUTHORITY_RE, IdentityError, IdentityLedger


class TrailingNewline(unittest.TestCase):
    def test_authority_rejects_trailing_newline(self):
        for bad in ("o3e\n", "o3e-x\n", "\no3e"):
            with self.assertRaises(IdentityError):
                IdentityLedger(bad)
            self.assertIsNone(AUTHORITY_RE.fullmatch(bad))
        IdentityLedger("o3e")

    def test_workspace_patterns_reject_trailing_newline(self):
        h = "a" * 64
        for rx, good in ((workspace.RELEASE_NAME_RE, h), (workspace.RELEASE_NAME_RE, h + "~3"),
                         (workspace.DIGEST_RE, "sha256:" + h), (workspace.HEX_RE, h)):
            self.assertTrue(rx.fullmatch(good))
            self.assertIsNone(rx.fullmatch(good + "\n"))
        tail = b'"next_serial":3,"schema":"o3e.identity_ledger","schema_version":1}'
        self.assertTrue(workspace._LEDGER_TAIL.search(tail))
        self.assertIsNone(workspace._LEDGER_TAIL.search(tail + b"\n"))


def _chk(cid, *subs):
    r = {"check": cid, "subchecks": [{"id": i, "status": st} for i, st in subs]}
    r["status"] = "FAIL" if any(st == "FAIL" for _, st in subs) else "PASS"
    return r


ALL = ["geometry", "coverage", "source_fidelity", "landing_crosscheck"]


class OverallState(unittest.TestCase):
    def run_(self, results, kind="standard"):
        from compiler.validate.report import overall
        return overall(results, ALL, kind)

    def full(self):
        return [_chk("geometry", ("a", "PASS"), ("watertight", "NOT_CHECKED")),
                _chk("coverage", ("ground_holes", "NOT_CHECKED"), ("b", "PASS")),
                _chk("source_fidelity", ("x", "PASS")), _chk("landing_crosscheck", ("landing_steps", "PASS"))]

    def test_states_and_exit_codes(self):
        from compiler.validate.report import exit_code
        o = self.run_(self.full())
        self.assertEqual((o["state"], exit_code(o["state"])), ("COMPLETE_PASS", 0))
        self.assertEqual(o["not_certified"], ["geometry.watertight"])
        # optional source check unavailable: distinct state/exit, passes only when explicitly allowed
        r = self.full()
        r[2] = _chk("source_fidelity", ("sources_bound", "NOT_CHECKED"))
        o = self.run_(r)
        self.assertEqual((o["state"], exit_code(o["state"])), ("PASS_WITH_OPTIONAL_UNAVAILABLE", 5))
        self.assertEqual(exit_code(o["state"], True), 0)
        # ...but mandatory for a publication release
        o = self.run_(r, "publication")
        self.assertEqual((o["state"], exit_code(o["state"])), ("INCOMPLETE", 3))
        # a mandatory check that did not run, or an unclassified NOT_CHECKED: INCOMPLETE (the old aggregate said PASS)
        o = self.run_(self.full()[1:])
        self.assertEqual(o["state"], "INCOMPLETE")
        self.assertEqual(o["mandatory_not_run"], ["geometry"])
        r = self.full()
        r[0] = _chk("geometry", ("mystery", "NOT_CHECKED"))
        o = self.run_(r)
        self.assertEqual((o["state"], exit_code(o["state"])), ("INCOMPLETE", 3))
        self.assertEqual(exit_code(o["state"], True), 0)
        # FAIL dominates and is never allowed
        r = self.full()
        r[1] = _chk("coverage", ("b", "FAIL"))
        o = self.run_(r)
        self.assertEqual((o["state"], exit_code(o["state"], True)), ("FAIL", 1))

    def test_legacy_aggregate_unchanged(self):
        from compiler.validate.report import aggregate
        self.assertEqual(aggregate([{"status": "PASS"}, {"status": "NOT_CHECKED"}]), "PASS")


class CliExit(unittest.TestCase):
    def test_integrity_failure_exit_4_and_report_written(self):
        import json
        import argparse
        import tempfile
        from pathlib import Path
        from compiler.validate.run import main_cli
        with tempfile.TemporaryDirectory(dir=__import__("os").environ.get("O3E_TEST_TMP")) as d:
            a = argparse.Namespace(release=d, checks="", out=str(Path(d) / "rep.json"), summary="", cache_dir="",
                                   no_cache=True, release_kind="standard", allow_incomplete=True)
            self.assertEqual(main_cli(a), 4)            # --allow-incomplete never rescues an integrity FAIL
            rep = json.loads((Path(d) / "rep.json").read_text())
            self.assertEqual(rep["overall_state"], "FAIL")
            self.assertEqual(rep["status"], "FAIL")


from .helpers import TmpCase, load_spec, write_spec


class CacheIdentity(TmpCase):
    def test_product_actions_miss_when_implementation_changes_without_version_bump(self):
        from unittest import mock
        from compiler import pipeline, products
        p = write_spec(load_spec("stacked_crossing"), self.tmp / "spec.json")
        out = self.tmp / "out"
        r1 = pipeline.compile_fixture(p, out)
        self.assertEqual(pipeline.compile_fixture(p, out)["executed"], [])
        real = products.code_digest
        with mock.patch.object(products, "code_digest", lambda extra=(): real(extra) + "-edited"):   # edit, no bump
            r2 = pipeline.compile_fixture(p, out)
        ex = set(r2["executed"])
        self.assertTrue({"features", "visual", "collision", "provenance"} <= ex, ex)
        self.assertEqual(sum(1 for e in ex if e.startswith("feature:")), sum(1 for e in r1["executed"] if e.startswith("feature:")))
        self.assertNotIn("ownership", ex)                 # keyed by its own implementation identity already

    def test_code_digest_tracks_file_bytes(self):
        from compiler import products
        from compiler.real import products_real
        f = self.tmp / "impl.py"
        f.write_text("A = 1\n")
        d1 = products.code_digest([f])
        self.assertEqual(d1, products.code_digest([f]))
        f.write_text("A = 2\n")
        self.assertNotEqual(d1, products.code_digest([f]))
        self.assertNotEqual(products.code_digest(), products_real.code_digest())


if __name__ == "__main__":
    unittest.main()
