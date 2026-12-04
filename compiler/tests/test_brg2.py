"""BRG-2 tests (compiler/real/DESIGN_BRG2.md): structure-type gate, density gate, support solver, clearance records,
per-fact licences, BRG-1 record compatibility, and the real Bergen/Rotterdam sidecar.

Fail-first / invalid fixtures: every rule is exercised with a deliberately invalid input that must be REJECTED
(validate_brg2 / clearance.check / check_fact return violations, or the classifier returns unknown).
Run: O3E_TEST_TMP=... OMP_NUM_THREADS=1 nice -n 19 <venv python> -I -B -m unittest compiler.tests.test_brg2
"""
import json
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np
import shapely

from compiler.real.bridges import clearance as clr
from compiler.real.bridges.density import L1_DEFAULT, L1_ONLY, TYPE_CLAIM, gate, measure
from compiler.real.bridges.facts import check_fact, fact, lic, licence_summary
from compiler.real.bridges.record import EXPOSED_TYPES, build, validate_brg2
from compiler.real.bridges.structure_type import classify, signature_types
from compiler.real.bridges.supports import solve
from compiler.tests.test_brg1 import check_record

DATA = Path(os.environ.get("O3E_DATA", "/home/tecnagamer/open3dearth-data"))
NVDB_LIC = lic("no.nvdb.vegobjekter.60", "1", "2026-12-03T15:52:18Z", "test", "NLOD-2.0", "test", "mapped_code")
D = {d: gate({"effective_pts_m2": d}) for d in (3.0, 6.0, 10.0)}
D[None] = gate(None)


def arch_sig(**kw):
    r = {"rise_m": 21.0, "length_m": 180.0, "n_points": 200, "residual_m": 0.1, "height_above_deck_m": 20.0}
    r.update(kw)
    return {"ribs": [r]}


def tower(h=50.0):
    return {"height_above_deck_m": h, "n_points": 200, "residual_m": 0.1}


def cat(**kw):
    c = {"n_points": 300, "residual_m": 0.1, "continues_beyond_deck_m": 0.0, "terminates_at_tower": True,
         "both_sides": True}
    c.update(kw)
    return c


def stay(**kw):
    s = {"n_lines": 6, "n_points": 300, "residual_m": 0.1, "converge_to_tower": True, "continues_beyond_deck_m": 0.0,
         "both_sides": True}
    s.update(kw)
    return s


class StructureType(unittest.TestCase):
    def test_flat_deck_without_inventory_is_unknown_at_every_density(self):
        for d, g in D.items():
            with self.subTest(d):
                dec = classify([], {"towers": [], "ribs": [], "catenaries": [], "stay_families": []}, g)
                self.assertEqual((dec["structure_type"], dec["structure_type_basis"]), ("unknown", "unknown"))

    def test_signatures_never_yield_deck_types(self):
        sig = {"towers": [tower()], "catenaries": [cat()], "stay_families": [stay(), stay()], "ribs": arch_sig()["ribs"],
               "lattice": {"panels": 8, "diagonals": True, "chords": 2}}
        types, _ = signature_types(sig)
        self.assertTrue(types)
        self.assertTrue(types <= set(EXPOSED_TYPES))

    def test_inventory_type_and_unknown_code(self):
        dec = classify([{"system": "nvdb", "field": "Byggverkstype", "value": "Kassebru (415)", "record_id": "1",
                         "licence": NVDB_LIC}])
        self.assertEqual((dec["structure_type"], dec["structure_type_basis"]), ("box_girder", "measured"))
        self.assertIn("Kassebru", dec["structure_type_source"])
        dec = classify([{"system": "nvdb", "field": "Byggverkstype", "value": "Fagverksbru-ukjent (999)",
                         "record_id": "1", "licence": NVDB_LIC}])
        self.assertEqual(dec["structure_type"], "unknown")

    def test_density_gate_on_arch_signature(self):
        self.assertEqual(classify([], arch_sig(), D[10.0])["structure_type"], "arch")
        self.assertEqual(classify([], arch_sig(), D[10.0])["structure_type_basis"], "inferred")
        mid = classify([], arch_sig(), D[6.0])
        self.assertEqual(mid["structure_type"], "unknown")
        self.assertEqual(mid["hint"]["types"], ["arch"])
        for d in (3.0, None):
            low = classify([], arch_sig(), D[d])
            self.assertEqual(low["structure_type"], "unknown")
            self.assertIsNone(low["hint"])

    def test_small_or_noisy_rib_rejected(self):
        for kw in ({"rise_m": 2.0}, {"n_points": 40}, {"residual_m": 0.8}, {"length_m": 8.0}):
            with self.subTest(kw):
                self.assertEqual(classify([], arch_sig(**kw), D[10.0])["structure_type"], "unknown")

    def test_power_line_look_alikes_rejected(self):
        ok = {"towers": [tower()], "catenaries": [cat()]}
        self.assertEqual(classify([], ok, D[10.0])["structure_type"], "suspension")
        for kw in ({"continues_beyond_deck_m": 60.0}, {"terminates_at_tower": False}, {"both_sides": False}):
            with self.subTest(kw):
                bad = {"towers": [tower()], "catenaries": [cat(**kw)]}
                self.assertEqual(classify([], bad, D[10.0])["structure_type"], "unknown")
        self.assertEqual(classify([], {"catenaries": [cat()]}, D[10.0])["structure_type"], "unknown")   # no tower

    def test_cable_stayed_needs_tower_and_two_families(self):
        self.assertEqual(classify([], {"towers": [tower()], "stay_families": [stay()]}, D[10.0])["structure_type"],
                         "unknown")
        self.assertEqual(classify([], {"towers": [tower()], "stay_families": [stay(), stay()]}, D[10.0])[
            "structure_type"], "cable_stayed")
        self.assertEqual(classify([], {"towers": [tower(4.0)], "stay_families": [stay(), stay()]}, D[10.0])[
            "structure_type"], "unknown")

    def test_truss_needs_repeated_lattice(self):
        self.assertEqual(classify([], {"lattice": {"panels": 0, "diagonals": False, "chords": 2}}, D[10.0])[
            "structure_type"], "unknown")
        self.assertEqual(classify([], {"lattice": {"panels": 6, "diagonals": True, "chords": 2}}, D[10.0])[
            "structure_type"], "truss")
        self.assertEqual(classify([], {"lattice": {"panels": 6, "diagonals": True, "chords": 2,
                                                   "continues_beyond_deck_m": 40.0}}, D[10.0])["structure_type"],
                         "unknown")

    def test_hybrid_is_unknown(self):
        sig = dict(arch_sig(), lattice={"panels": 6, "diagonals": True, "chords": 2})
        dec = classify([], sig, D[10.0])
        self.assertEqual(dec["structure_type"], "unknown")
        self.assertEqual(dec["hint"]["status"], "hybrid_or_ambiguous")

    def test_conflicts_recorded_with_precedence(self):
        inv = [{"system": "nvdb", "field": "Byggverkstype", "value": "Kassebru (415)", "record_id": "1",
                "licence": NVDB_LIC},
               {"system": "osm", "field": "bridge:structure", "value": "truss", "record_id": "way/1",
                "licence": NVDB_LIC}]
        dec = classify(inv, arch_sig(), D[10.0])
        self.assertEqual(dec["structure_type"], "box_girder")
        self.assertEqual(len(dec["conflicts"]), 1)
        self.assertGreaterEqual(len(dec["conflicts"][0]["sources"]), 3)
        self.assertIn("precedence nvdb", dec["conflicts"][0]["resolution"])
        eq = [{"system": "nvdb", "field": "Byggverkstype", "value": "Kassebru (415)", "record_id": "1"},
              {"system": "nvdb", "field": "Byggverkstype", "value": "Platebru (211)", "record_id": "2"}]
        self.assertEqual(classify(eq)["structure_type"], "unknown")

    def test_movable_from_parts_needs_coverage(self):
        part = {"system": "rws_gar", "field": "type", "value": "Vaste brug", "record_id": "x", "scope": "part",
                "licence": NVDB_LIC}
        self.assertEqual(classify([dict(part, coverage=0.6)])["movable"], "unknown")
        self.assertEqual(classify([dict(part, coverage=0.97)])["movable"], "none")
        self.assertEqual(classify([dict(part, coverage=0.97)])["structure_type"], "unknown")   # no load path


class Density(unittest.TestCase):
    def test_measure_and_gate(self):
        poly = shapely.box(0, 0, 20, 10)
        g = np.mgrid[0.05:20:0.316, 0.05:10:0.316].reshape(2, -1).T          # ~10 pts/m2, deterministic lattice
        m = measure(g, poly)
        self.assertAlmostEqual(m["mean_pts_m2"], len(g) / 200.0, places=3)
        self.assertGreater(m["effective_pts_m2"], 8.0)
        holed = g[g[:, 0] > 12.0]                                              # 60 % of the deck without returns
        self.assertLess(measure(holed, poly)["effective_pts_m2"], 4.0)        # holes lower the effective density
        self.assertEqual(gate({"effective_pts_m2": 3.99})["gate"], L1_ONLY)
        self.assertEqual(gate({"effective_pts_m2": 4.0})["gate"], L1_DEFAULT)
        self.assertEqual(gate({"effective_pts_m2": 7.99})["gate"], L1_DEFAULT)
        self.assertEqual(gate({"effective_pts_m2": 8.0})["gate"], TYPE_CLAIM)
        self.assertEqual(gate(None)["reason"], "no_point_cloud")


THREE = dict(total_length_band=(299.0, 301.0), span_count_band=(3, 3), longest_span_band=(179.5, 180.5))
RET = [{"kind": "vertical_return", "s": 60.0, "tol": 1.0, "stable": True, "id": "p1"},
       {"kind": "vertical_return", "s": 240.0, "tol": 1.0, "stable": True, "id": "p2"}]


class Supports(unittest.TestCase):
    def test_deterministic(self):
        a = json.dumps(solve(0, 300, **THREE), sort_keys=True)
        b = json.dumps(solve(0, 300, **THREE), sort_keys=True)
        self.assertEqual(a, b)

    def test_main_span_position_ambiguity_is_unknown_with_lexicographic_pick(self):
        r = solve(0, 300, **THREE)
        self.assertEqual(r["status"], "solved")
        self.assertEqual([s["basis"] for s in r["supports"]], ["unknown", "unknown"])
        self.assertTrue(all(s["value"] is None for s in r["supports"]))
        # the three mirror layouts (main span first / middle / last) tie exactly; the lexicographically smallest
        # station sequence puts the main span LAST (LOCAL-MEASURED pick: stations 59.0, 120.5; spans 59/61.5/179.5)
        sp = r["spans_best_m"]
        self.assertEqual(sp[-1], max(sp))
        self.assertTrue(179.5 <= max(sp) <= 180.5)
        self.assertLess(r["supports"][0]["procedural_candidate_s"], 65.0)
        self.assertEqual(r["margin_to_material_alternative"], 0.0)

    def test_stable_returns_give_measured(self):
        r = solve(0, 300, evidence=RET, **THREE)
        self.assertEqual([(s["value"], s["basis"]) for s in r["supports"]], [(60.0, "measured"), (240.0, "measured")])
        self.assertTrue(r["supports_complete"])

    def test_unstable_return_is_not_measured(self):
        ev = [dict(e, stable=False) for e in RET]
        r = solve(0, 300, evidence=ev, **THREE)
        self.assertNotIn("measured", [s["basis"] for s in r["supports"]])

    def test_tight_bands_give_inferred(self):
        r = solve(0, 120, total_length_band=(119, 121), span_count_band=(2, 2), longest_span_band=(59.75, 60.25))
        self.assertEqual(len(r["supports"]), 1)
        s = r["supports"][0]
        self.assertEqual(s["basis"], "inferred")
        self.assertLessEqual(s["width_m"], 3.0)
        self.assertAlmostEqual(s["value"], 60.0, delta=0.5)

    def test_forbidden_and_span_bounds_respected(self):
        fb = [(55.0, 65.0, "rail")]
        r = solve(0, 300, forbidden=fb, evidence=RET, **THREE)
        for s in r["supports"]:
            self.assertFalse(55.0 <= s["procedural_candidate_s"] <= 65.0)
            self.assertFalse(55.0 <= s["interval"][0] <= 65.0 and 55.0 <= s["interval"][1] <= 65.0)
        self.assertLessEqual(max(r["spans_best_m"]), 180.5 + 1e-9)
        inf = solve(0, 300, forbidden=[(1.5, 298.5, "fairway")], **THREE)
        self.assertEqual(inf["status"], "infeasible")

    def test_grid_sensitivity(self):
        a = solve(0, 300, evidence=RET, params={"grid_m": 0.25}, **THREE)
        b = solve(0, 300, evidence=RET, params={"grid_m": 0.1}, **THREE)
        for x, y in zip(a["supports"], b["supports"]):
            self.assertLessEqual(abs(x["value"] - y["value"]), 0.25)
        with self.assertRaises(ValueError):
            solve(0, 300, params={"grid_m": 0.5}, **THREE)

    def test_no_inventory_no_evidence(self):
        self.assertEqual(solve(0, 100)["status"], "insufficient_evidence")

    def test_parsimonious_count_from_longest_span_only(self):
        r = solve(0, 488.692, total_length_band=(481.14, 490.86), longest_span_band=(40.85, 41.85))
        self.assertEqual(r["K_best"], 12)                 # = ceil(L / S): the release's derived lower bound
        self.assertTrue(all(s["basis"] == "unknown" for s in r["supports"]))   # positions not determined

    def test_evidence_only_is_incomplete(self):
        ev = [{"kind": "mapped_footprint", "s_lo": 99.0, "s_hi": 101.5, "id": "bgt:x"}]
        r = solve(0, 300, evidence=ev)
        self.assertEqual(len(r["supports"]), 1)
        self.assertEqual(r["supports"][0]["basis"], "inferred")
        self.assertFalse(r["supports_complete"])


def _record(sol, quality=None):
    dec = classify([{"system": "nvdb", "field": "Byggverkstype", "value": "Kassebru (415)", "record_id": "1",
                     "licence": NVDB_LIC}])
    sl = lic("open3dearth.brg2.support-dp", "t", "-", "p", "LOCAL-DERIVED", "t", "derived_inference",
             derived_from=["NLOD-2.0"])
    rec = build("t", [{"road_id": "r", "s_range": [0.0, 300.0], "level": 1}], dec, None, gate(None), sol,
                [clr.record()], {"deck_width_m": fact(10.5, "measured", "nvdb:1 Bredde", NVDB_LIC)},
                support_licence=sl)
    if quality:
        rec["quality_level"] = quality
    return rec


class Records(unittest.TestCase):
    def test_valid_records_pass_brg1_and_brg2(self):
        for sol in (solve(0, 300, evidence=RET, **THREE), solve(0, 300, **THREE),
                    solve(0, 300, evidence=[{"kind": "mapped_footprint", "s_lo": 99.0, "s_hi": 101.0, "id": "b"}])):
            rec = _record(sol)
            with self.subTest(sol["status"]):
                self.assertEqual(check_record(rec), [])
                self.assertEqual(validate_brg2(rec), [])
        self.assertEqual(_record(solve(0, 300, evidence=RET, **THREE))["quality_level"], "L2")
        self.assertEqual(_record(solve(0, 300, **THREE))["quality_level"], "L1")

    def test_invalid_records_rejected(self):
        good = _record(solve(0, 300, evidence=RET, **THREE))
        cases = {
            "procedural support": lambda r: r["brg2"]["supports"]["supports"][0].update(basis="procedural"),
            "even spacing claimed inferred with wide interval": lambda r: r["brg2"]["supports"]["supports"][0].update(
                basis="inferred", interval=[10.0, 150.0], source="even spacing"),
            "measured without vertical return": lambda r: r["brg2"]["supports"]["supports"][0].update(
                source="support-dp@1 bands"),
            "support inside forbidden": lambda r: r["brg2"]["supports"]["inputs"].update(
                forbidden=[[59.0, 61.0, "rail"]]),
            "L2 with incomplete supports": lambda r: r["brg2"]["supports"].update(supports_complete=False),
            "lidar type below gate": lambda r: (r.update(structure_type="arch", structure_type_basis="inferred",
                                                         structure_type_source="lidar"),
                                                r["brg2"]["type_decision"].update(
                                                    structure_type_evidence="lidar_signature")),
            "lidar deck type": lambda r: (r.update(structure_type="slab", structure_type_basis="inferred"),
                                          r["brg2"]["type_decision"].update(structure_type_evidence="lidar_signature"),
                                          r["brg2"]["density_gate"].update(gate=TYPE_CLAIM)),
            "fact without licence": lambda r: r["properties"]["deck_width_m"].pop("licence"),
            "procedural type": lambda r: r.update(structure_type_basis="procedural"),
        }
        for label, fn in cases.items():
            r = json.loads(json.dumps(good))
            fn(r)
            with self.subTest(label):
                self.assertTrue(validate_brg2(r), label)


class Clearance(unittest.TestCase):
    L = lic("x", "1", "t", "v", "CC0-1.0", "s", "as_published")

    def test_rules(self):
        ok = clr.record(5.2, "structural", "measured", "lidar", self.L, "road1", "road_surface", 2.1, "NAP")
        self.assertEqual(clr.check(ok), [])
        bad = {
            "navigation without datum": clr.record(9.1, "navigation_reference", "measured", "fis", self.L, "ch", "MHW"),
            "over water without water level": clr.record(9.1, "structural", "measured", "x", self.L, "ch",
                                                          "water_surface", None, "NAP"),
            "procedural value": clr.record(4.0, "structural", "procedural", "policy", self.L, "r", "road_surface",
                                           0.0, "NAP"),
            "value with unknown basis": dict(clr.record(), value_m=4.0),
            "no kind": clr.record(4.0, None, "measured", "x", self.L),
            "dynamic without time": clr.record(7.0, "dynamic", "measured", "ris", self.L, accuracy_m=0.1),
        }
        for label, r in bad.items():
            with self.subTest(label):
                self.assertTrue(clr.check(r))
        dyn = clr.record(3.0, "dynamic", "measured", "ris", self.L, observation_time="2026-12-04T10:00Z",
                         accuracy_m=0.1)
        self.assertEqual(clr.check(dyn), [])
        self.assertFalse(dyn["static_use_allowed"])
        self.assertIs(clr.static_minimum([dyn, ok]), ok)          # dynamic never becomes the static minimum
        forced = dict(dyn, static_use_allowed=True)
        self.assertTrue(clr.check(forced))


class Licences(unittest.TestCase):
    def test_fact_and_summary(self):
        L = lic("x", "1", "t", "v", "CC0-1.0", "s", "as_published")
        self.assertEqual(check_fact(fact(1.0, "measured", "x", L), "f"), [])
        for k in ("source_dataset", "retrieved_at", "licence_scope"):
            bad = dict(L)
            bad.pop(k)
            self.assertTrue(check_fact(fact(1.0, "measured", "x", bad), "f"))
        self.assertTrue(check_fact(fact(1.0, "measured", "x", dict(L, licence_id="WTFPL")), "f"))
        self.assertTrue(check_fact(fact(1.0, "measured", "x", dict(L, licence_id="LOCAL-DERIVED")), "f"))
        s = licence_summary([("a", fact(1, "measured", "x", L)),
                             ("b", fact(2, "measured", "y", dict(L, licence_id="UNVERIFIED")))])
        self.assertFalse(s["redistributable"])
        self.assertEqual(s["blocking_facts"], ["b"])
        s = licence_summary([("a", fact(1, "measured", "x", L)), ("o", fact(2, "measured", "o",
                                                                           dict(L, licence_id="ODbL-1.0")))])
        self.assertEqual(s["class"], "share_alike")


@unittest.skipUnless((DATA / "raw" / "nvdb" / "bergen_slice1" / "vegobjekter_60_bru.json").is_file()
                     and (DATA / "raw" / "rws-kunstwerken-brg2").is_dir(), "real inputs not on disk")
class RealSidecar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from compiler.real.bridges.real import run
        tmp = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir())) / "brg2_test"
        cls.doc, cls.sha = run(tmp)

    def test_every_record_valid(self):
        self.assertEqual(sum(len(v) for v in self.doc["validation"].values()), 0)
        for r in self.doc["bergen"]["records"] + self.doc["rotterdam"]["records"]:
            with self.subTest(r["structure_id"]):
                self.assertEqual(check_record(r), [])
                self.assertEqual(validate_brg2(r), [])

    def test_bergen_types_only_from_nvdb(self):
        recs = self.doc["bergen"]["records"]
        self.assertEqual(len(recs), 17)
        for r in recs:
            if r["structure_type"] != "unknown":
                self.assertEqual(r["structure_type_basis"], "measured")
                self.assertTrue(r["structure_type_source"].startswith("nvdb:"))
            self.assertEqual(r["brg2"]["density_gate"]["gate"], L1_ONLY)

    def test_rotterdam_types_unknown_and_density_reported(self):
        for r in self.doc["rotterdam"]["records"]:
            self.assertEqual(r["structure_type"], "unknown")
            self.assertIn("gate", r["brg2"]["density_gate"])
            self.assertNotIn(r["quality_level"], ("L2", "L3", "L4"))       # BGT piers only: supports incomplete

    def test_refline_groups_use_the_generic_path(self):
        recs = self.doc["ref2_groups"]["records"]
        for r in recs:
            self.assertEqual(check_record(r), [])
            self.assertEqual(validate_brg2(r), [])
            self.assertTrue(r["carried"][0]["road_id"].startswith("refline:"))
        if self.doc["inputs"]["ref2"]:
            self.assertEqual(len(recs), sum(m["accepted"] for m in self.doc["inputs"]["ref2"]))

    def test_no_l2_without_complete_supports(self):
        for r in self.doc["bergen"]["records"] + self.doc["rotterdam"]["records"] + self.doc["ref2_groups"]["records"]:
            if r["quality_level"] == "L2":
                self.assertTrue(r["brg2"]["supports"]["supports_complete"])


if __name__ == "__main__":
    unittest.main()
