"""PROBE-1: the BeamNG probe result reader (research/places/probes/read_results.py) against synthetic fixtures.

Fail-first: every probe has a fixture with one deliberate failure (fixtures/fail/<probe>) that must be flagged FAIL
(b9, information only: INVALID); fixtures/pass/<probe> must give PASS (b9: INFO). B-1, the gate, also gets the special
roots written by make_fixtures.py --all into a temporary folder: a rebuild during render-only streaming, the paced
rescue, a noisy oracle, a blind rebuild detector, too few ops, a 131k-DAE control that does not hitch, a missing env key.
The on-disk fixtures must equal a fresh deterministic build. Stdlib only; well under 10 s.
"""
from __future__ import annotations

import filecmp
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROBE_DIR = Path(__file__).resolve().parents[2] / "research" / "places" / "probes"
FIX = PROBE_DIR / "fixtures"


def _load(name):
    spec = importlib.util.spec_from_file_location(f"probe1_{name}", PROBE_DIR / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RR = _load("read_results")
MF = _load("make_fixtures")


class TestPercentile(unittest.TestCase):
    def test_nearest_rank(self):
        vals = list(range(1, 101))
        self.assertEqual(RR.pctl(vals, 0.99), 99)
        self.assertEqual(RR.pctl(vals, 0.50), 50)
        self.assertEqual(RR.pctl([5.0], 0.99), 5.0)
        self.assertEqual(RR.pctl([3, 1, 2], 1.0), 3)
        with self.assertRaises(RR.Invalid):
            RR.pctl([], 0.5)


class TestFixturesOnDisk(unittest.TestCase):
    def test_pass_root(self):
        for p in RR.PROBES:
            r = RR.evaluate(FIX / "pass", p)
            want = "INFO" if p == "b9" else "PASS"
            self.assertEqual(r["status"], want, f"{p}: {r}")

    def test_fail_first_root(self):
        expect = {"b1": ("FAIL", "H2"), "b2": ("FAIL", "DISTRICT"), "b3": ("FAIL", "< 8192"),
                  "b4": ("FAIL", "TRIANGLE"), "b4x": ("FAIL", "NOT ONE BLOCK"), "b5": ("FAIL", "DISTRICT"),
                  "b6": ("FAIL", "RIBBONS"), "b7": ("FAIL", "DECIMATE"), "b8": ("FAIL", "rejected"),
                  "b9": ("INVALID", "no verdict"), "c1": ("FAIL", "dead")}
        self.assertEqual(sorted(expect), sorted(RR.PROBES))
        for p, (st, word) in expect.items():
            r = RR.evaluate(FIX / "fail", p)
            self.assertEqual(r["status"], st, f"{p}: {r}")
            self.assertIn(word, r["decision"], f"{p}: {r}")

    def test_decisions_carry_the_numbers(self):
        r = RR.evaluate(FIX / "fail", "b4x")
        self.assertEqual(r["metrics"]["usable_radius_m"], 1000.0)
        r = RR.evaluate(FIX / "pass", "b2")
        self.assertEqual(r["metrics"]["budget_blocks"], 16)
        r = RR.evaluate(FIX / "pass", "b8")
        self.assertIn("stream 5k", r["decision"])
        r = RR.evaluate(FIX / "pass", "c1")
        self.assertEqual(r["metrics"]["response_lag_steps"], 1)
        r = RR.evaluate(FIX / "fail", "c1")
        self.assertEqual(r["metrics"]["c_full"], "CLOSED")

    def test_missing_probe(self):
        with tempfile.TemporaryDirectory() as t:
            r = RR.evaluate(Path(t), "b1")
            self.assertEqual(r["status"], "MISSING")

    def test_fixtures_are_reproducible(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "fixtures"
            MF.build(out)
            cmp = filecmp.dircmp(FIX, out)
            stack, diffs = [cmp], []
            while stack:
                c = stack.pop()
                diffs += c.left_only + c.right_only + c.diff_files
                stack += list(c.subdirs.values())
            self.assertEqual(diffs, [], "fixtures on disk differ from make_fixtures.py output: rerun it")


class TestB1Gate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name) / "fixtures"
        MF.build(cls.root, specials=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def b1(self, root):
        return RR.evaluate(self.root / root, "b1")

    def test_rebuild_is_h2_even_with_good_frames(self):
        r = self.b1("b1_rebuild")
        self.assertEqual((r["status"], r["decision"]), ("FAIL", "H2"))
        self.assertIn("rebuild", r["reasons"][0])

    def test_paced_rescue(self):
        r = self.b1("b1_paced")
        self.assertEqual((r["status"], r["decision"]), ("PASS", "H1-PACED"))

    def test_invalid_cases(self):
        for root, word in (("b1_noisy", "noisy"), ("b1_blind", "blind"), ("b1_fewops", "creates"),
                           ("ctrl_nohitch", "131k DAE"), ("env_missing", "gpu")):
            r = self.b1(root)
            self.assertEqual(r["status"], "INVALID", root)
            self.assertIn(word, r["reasons"][0], root)

    def test_cli_strict_exit_codes(self):
        script = str(PROBE_DIR / "read_results.py")
        ok = subprocess.run([sys.executable, "-I", script, str(FIX / "pass"), "--strict"],
                            capture_output=True, text=True, timeout=30)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("b1   PASS", ok.stdout)
        bad = subprocess.run([sys.executable, "-I", script, str(self.root / "b1_rebuild"), "--probe", "b1",
                              "--strict", "--json"], capture_output=True, text=True, timeout=30)
        self.assertEqual(bad.returncode, 1, bad.stdout + bad.stderr)
        self.assertIn('"status": "FAIL"', bad.stdout)


if __name__ == "__main__":
    unittest.main()
