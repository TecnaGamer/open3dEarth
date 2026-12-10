"""CAL-0: every module-level numeric constant of the audited modules, and every numeric region param, is registered.

Fail-first/invalid-fixture: the scanner and `check` must flag a deliberately unregistered constant, a stale entry, a
bad label and an empty evidence string; the checked-in registry must be complete."""
import copy
import os
import tempfile
import unittest

from compiler.calibration import registry as R


class TestCal0(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = R.load_registry()

    def test_registry_complete(self):
        c = R.check(self.reg)
        self.assertEqual(c["unregistered"], [], "unregistered numeric constants: register them in compiler/calibration/registry.json")
        self.assertEqual(c["stale"], [], "registry entries with no constant in the code")
        self.assertEqual(c["bad_entries"], [])

    def test_all_audited_files_present_and_nonempty(self):
        for rel in R.AUDITED:
            self.assertTrue(os.path.exists(os.path.join(R.ROOT, rel)), rel)
            self.assertGreater(len(R.scan_module(rel)), 0, rel)

    def test_scanner_counts_tables_and_tuples(self):
        got = R.scan_source("A = 1\nB = (1.0, 2)\nC = {'k': {'x': 3}, 's': 'str'}\nD = 'text'\nE = True\nF = x(2)\n__all__ = [1]\n"
                            "T = {}\nT['n'] = 5\na, b = 1, 2\nG: int = 7\n")
        self.assertEqual(sorted(got), ["A", "B", "C", "F", "G", "T", "a", "b"])

    def test_invalid_fixture_unregistered_constant_detected(self):
        with tempfile.TemporaryDirectory() as td:
            rel = "compiler/adapters/beamng/trees.py"
            os.makedirs(os.path.join(td, os.path.dirname(rel)))
            with open(os.path.join(R.ROOT, rel), encoding="utf-8") as f:
                src = f.read()
            for r in R.AUDITED:
                p = os.path.join(td, r)
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(os.path.join(R.ROOT, r), encoding="utf-8") as f:
                    body = f.read()
                with open(p, "w", encoding="utf-8") as f:
                    f.write(body + ("\nNEW_UNREGISTERED_PRIOR = 4.2\n" if r == rel else ""))
            os.makedirs(os.path.join(td, "compiler/real/regions"))
            c = R.check(self.reg, root=td)
            self.assertEqual(c["unregistered"], [R.py_id(rel, "NEW_UNREGISTERED_PRIOR")])

    def test_invalid_fixture_region_param_detected(self):
        import json
        with tempfile.TemporaryDirectory() as td:
            for r in R.AUDITED:
                p = os.path.join(td, r)
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(os.path.join(R.ROOT, r), encoding="utf-8") as f:
                    body = f.read()
                with open(p, "w", encoding="utf-8") as f:
                    f.write(body)
            os.makedirs(os.path.join(td, "compiler/real/regions"))
            with open(os.path.join(td, "compiler/real/regions/x.json"), "w") as f:
                json.dump({"params": {"brand_new_width_mm": 3000, "flag": True}}, f)
            c = R.check(self.reg, root=td)
            self.assertIn(R.region_id("brand_new_width_mm"), c["unregistered"])
            self.assertNotIn(R.region_id("flag"), c["unregistered"])

    def test_invalid_registry_entries_detected(self):
        bad = copy.deepcopy(self.reg)
        k = sorted(bad["entries"])[0]
        bad["entries"][k]["label"] = "VIBES"
        bad["entries"][sorted(bad["entries"])[1]]["evidence"] = " "
        bad["entries"]["compiler/real/materials.py::GONE"] = copy.deepcopy(bad["entries"][k])
        del bad["entries"][sorted(bad["entries"])[2]]
        c = R.check(bad)
        self.assertEqual(len(c["bad_entries"]), 3)  # bad label, empty evidence, and the copy with the bad label
        self.assertEqual(c["stale"], ["compiler/real/materials.py::GONE"])
        self.assertEqual(len(c["unregistered"]), 1)

    def test_every_entry_has_label_role_evidence(self):
        for k, e in self.reg["entries"].items():
            self.assertIn(e["label"], R.LABELS, k)
            self.assertIn(e["role"], R.ROLES, k)
            self.assertTrue(e["evidence"].strip(), k)


if __name__ == "__main__":
    unittest.main()
