"""MARK-2 tests: conventions registry rebuilt from DR1/VERIFY-1 (value records with source / verified / evidence; unknowns
stay None; no 2015-draft values), N302:2025 and NL road-category rules in the generator, provenance classes and the
'inferred paint never confirms topology' invariant, dash phase in global s (phase_joins), exactly-one-state lane
boundaries, junction rule (lane lines stop at the conflict area, separate guide-line feature), checker measurements.
Fail-first: each new validator is shown to FAIL a deliberately invalid fixture, and the retired MARK-1 defaults
(blanket 'no NL edge lines', 2015-draft source, N302 stop-line width 500 'ESTIMATE') are asserted gone.
Synthetic only. Run: <venv python> -I -B -m unittest compiler.tests.test_mark2   (PYTHONPATH=repo root)"""
import copy
import json
import unittest

import numpy as np

from compiler.real.markings import check as CK
from compiler.real.markings import conventions as C
from compiler.real.markings import generate as G
from compiler.real.markings import model as MD
from compiler.real.markings import product as PR
from compiler.real.markings.proto import corridor, drape_all
from compiler.tests.test_mark1 import FREC, LEN, _fixture, _first

VERIFIED = {"VERIFIED-PRIMARY", "REPORTED-UNVERIFIED", "UNKNOWN", "DEDUCED-DEFAULT", "MEASURED-ONE-ROAD"}
EVID = {"PUBLISHED", "MEASURED", "ESTIMATE"}


def _table(country, key="test:road", lanes=((1, "backward"), (-1, "forward"))):
    ls = [MD.Lane(i, "driving", d, 1.0 / len(lanes)) for i, d in lanes]
    return MD.LaneTable(key, ls, country)


def _build(ref, surf, table, ctx, zones=(), guide=False, key="test:road"):
    cor = corridor(ref, surf.union(), key, s_hi=LEN)
    for z in zones:
        cor.zones.append(z)
    marks, rep = G.lines(table, cor, ctx.speed_class, "PROCEDURAL", ctx=ctx, guide_lines=guide)
    drape_all(marks, surf, lambda s, t: ref.point(np.asarray(s), np.asarray(t)))
    sr = np.r_[np.arange(0, LEN, 1.0), LEN]
    zr = [{"zone_id": z[2], "road_key": key, "s0_mm": int(z[0] * 1000), "s1_mm": int(z[1] * 1000)} for z in zones]
    rep2 = {"support_steps_mm": [[int(x * 1000), int(y * 1000), int(d * 1000)] for x, y, d in surf.steps],
            "boundary_states": {key: {str(k): v for k, v in rep["boundary_states"].items()}}}
    data = PR.encode(marks, FREC, [table.to_record()], zr, {"release": "synthetic"}, rep2,
                     {key: np.c_[ref.xy(sr), np.zeros(len(sr))]})
    return marks, rep, PR.decode(data)


class Registry(unittest.TestCase):
    def test_every_value_is_a_record_with_provenance_fields(self):
        n = 0
        for path, r in C.walk():
            n += 1
            self.assertIn(r["verified"], VERIFIED | {"UNKNOWN"}, path)
            self.assertIn(r["evidence"], EVID | {"ESTIMATE"}, path)
            self.assertTrue(r["source"], path)
            if r["value"] is None:
                self.assertEqual(r["verified"], "UNKNOWN", path)
            if r["verified"] == "VERIFIED-PRIMARY":
                self.assertEqual(r["evidence"], "PUBLISHED", path)
        self.assertGreater(n, 80)
        json.dumps(C.to_record())                    # canonical-serialisable (no floats)

    def test_retired_mark1_defaults_are_gone(self):
        text = json.dumps(C.REGISTRY)
        for bad in ("PUBLISHED-DRAFT", "hearing draft", "BNE research doc", "SECONDARY"):
            self.assertNotIn(bad, text)
        # old: NO stop line 500 mm 'ESTIMATE'; NO edge offset 0; NO min centre width 5500; NL stop line 300
        self.assertIsNone(C.get("NO", "width_mm", "stop_line_1020")["value"])
        self.assertEqual(C.get("NO", "centre_line_min_paved_mm")["value"], 6000)
        self.assertEqual(C.get("NO", "edge_line_centre_from_asphalt_mm")["value"], 250)
        self.assertEqual(C.get("NL", "stop_line_min_width_mm")["value"], 200)

    def test_unknowns_stay_none(self):
        for path in (("NO", "width_mm", "stop_line_1020"), ("NO", "width_mm", "give_way_1022_triangle"),
                     ("NL", "edge_line_offset_mm"), ("NL", "centre_line_min_paved_mm")):
            r = C.get(*path)
            self.assertIsNone(r["value"], path)
            self.assertEqual(r["verified"], "UNKNOWN")
        self.assertIsNone(C.get("NL", "category", "gebiedsontsluitingsweg", "built_up", "edge_line", "pattern")["value"])

    def test_n302_table_31_values(self):
        p = lambda c, b: C.get("NO", "pattern_mm", c, b)["value"]
        self.assertEqual([p("1000", b) for b in ("le50", "60_80", "ge90")], [[1000, 3000], [3000, 9000], [3000, 9000]])
        self.assertEqual([p("1002", b) for b in ("le50", "60_80", "ge90")], [[3000, 1000], [9000, 3000], [9000, 3000]])
        self.assertEqual(p("1010", "le50"), [1000, 1000])
        self.assertEqual(p("1012.2", "le50"), [3000, 3000])
        self.assertEqual(C.get("NO", "pattern_mm", "1012.2_past_junction")["value"], [2000, 2000])
        self.assertEqual(C.get("NO", "pattern_mm", "1000", "le50")["verified"], "VERIFIED-PRIMARY")
        self.assertEqual(C.get("NO", "width_mm", "wide_rule")["value"],
                         {"min_speed_kmh": 60, "min_lane_mm": 3250, "min_paved_mm": 7500})

    def test_nl_category_table_and_measured_entry(self):
        gow = C.REGISTRY["NL"]["category"]["gebiedsontsluitingsweg"]["outside"]
        self.assertEqual(gow["lane_line"]["pattern"]["value"], [3000, 9000])
        self.assertEqual(gow["edge_line"]["pattern"]["value"], [3000, 3000])
        self.assertEqual(gow["centre_line"]["pattern"]["value"], "solid")
        self.assertEqual(C.REGISTRY["NL"]["category"]["erftoegangsweg_I"]["lane_line"]["width_mm"]["value"], 100)
        m = C.get("NL", "measured_one_road", "vasteland_s100_50kmh_lane_line")
        self.assertEqual((m["evidence"], m["verified"]), ("MEASURED", "MEASURED-ONE-ROAD"))
        self.assertEqual(m["value"], [1120, 2760])
        self.assertEqual(C.get("NL", "shark_teeth", "height_outside_mm")["value"], 700)
        self.assertEqual(C.get("NL", "zebra", "min_width_mm")["verified"], "VERIFIED-PRIMARY")

    def test_digest_stable(self):
        self.assertEqual(C.digest(), C.digest())


class StyleRules(unittest.TestCase):
    def ctx(self, **kw):
        return G.Ctx("NO", **kw)

    def test_no_width_rule(self):
        st = lambda **k: G._style("NO", "lane_line", self.ctx(**k))[0]
        self.assertEqual(st(speed_class="le50", lane_mm=3500, paved_mm=7600)["width_mm"], 100)
        self.assertEqual(st(speed_class="60_80", lane_mm=3300, paved_mm=7600)["width_mm"], 150)
        self.assertEqual(st(speed_class="60_80", lane_mm=3200, paved_mm=7600)["width_mm"], 100)   # lane < 3.25
        self.assertEqual(st(speed_class="60_80", lane_mm=3500, paved_mm=7000)["width_mm"], 100)   # paved < 7.5
        self.assertEqual(st(speed_class="ge90", lane_mm=3500, paved_mm=9000)["width_mm"], 150)
        self.assertEqual(st(speed_class="60_80", lane_mm=3300, paved_mm=7600)["pattern"],
                         {"kind": "dashed", "line_mm": 3000, "gap_mm": 9000})

    def test_no_centre_line_min_paved_and_dashed_edge(self):
        s, why = G._style("NO", "centre_line", self.ctx(paved_mm=5900))
        self.assertIsNone(s)
        self.assertTrue(why.startswith("suppressed"))
        self.assertIsNotNone(G._style("NO", "centre_line", self.ctx(paved_mm=6000))[0])
        e = G._style("NO", "edge_line", self.ctx(paved_mm=5900))[0]
        self.assertEqual(e["code"], "1012.2")
        self.assertEqual(e["pattern"], {"kind": "dashed", "line_mm": 3000, "gap_mm": 3000})
        e = G._style("NO", "edge_line", self.ctx(paved_mm=7000))[0]
        self.assertEqual((e["code"], e["pattern"]["kind"]), ("1012.1", "solid"))

    def test_no_colour_opposing_yellow_else_white(self):
        self.assertEqual(G._style("NO", "centre_line", self.ctx())[0]["colour"], "yellow")
        for r in ("lane_line", "edge_line", "turn_lane_line", "bus_lane_line"):
            self.assertEqual(G._style("NO", r, self.ctx())[0]["colour"], "white", r)

    def test_nl_edge_lines_depend_on_category_not_blanket(self):
        def st(cat, role, **k):
            return G._style("NL", role, G.Ctx("NL", road_category=cat, **k))
        self.assertEqual(st("stroomweg", "edge_line")[0], None)                       # width unknown -> nothing
        self.assertEqual(st("stroomweg", "lane_line")[0]["pattern"], {"kind": "dashed", "line_mm": 3000, "gap_mm": 9000})
        g = st("gebiedsontsluitingsweg", "edge_line", built_up=False)[0]
        self.assertEqual(g["pattern"], {"kind": "dashed", "line_mm": 3000, "gap_mm": 3000})
        self.assertEqual(g["width_mm"], 150)
        self.assertIsNone(st("gebiedsontsluitingsweg", "edge_line", built_up=True)[0])    # unknown, not guessed
        self.assertIsNone(st("gebiedsontsluitingsweg", "edge_line")[0])                  # built-up status unknown
        self.assertIsNone(st("erftoegangsweg_II", "edge_line")[0])
        self.assertTrue(st("erftoegangsweg_II", "edge_line")[1].startswith("none"))
        self.assertIsNone(st(None, "edge_line")[0])

    def test_nl_measured_fallback_is_flagged_one_road(self):
        s, _ = G._style("NL", "lane_line", G.Ctx("NL", road_category="gebiedsontsluitingsweg", built_up=True,
                                                 nl_mode="measured_one_road"))
        self.assertEqual(s["pattern"], {"kind": "dashed", "line_mm": 1000, "gap_mm": 3000})
        self.assertIn("MEASURED", s["labels"]["pattern"])
        self.assertTrue(s["labels"]["width"].startswith("ESTIMATE"))
        e, _ = G._style("NL", "edge_line", G.Ctx("NL", road_category="gebiedsontsluitingsweg", built_up=True,
                                                 nl_mode="measured_one_road"))
        self.assertEqual(e["pattern"], {"kind": "solid"})

    def test_arrow_length_by_speed(self):
        self.assertEqual(G.arrow_length_mm("NO", 50)[0], 5000)
        self.assertEqual(G.arrow_length_mm("NO", 60)[0], 5000)
        self.assertEqual(G.arrow_length_mm("NL", 70)[0], 7500)
        self.assertEqual(G.arrow_length_mm("NL", 80)[0], 7500)
        ln, lab = G.arrow_length_mm("NL", None)
        self.assertEqual((ln, lab.split("/")[0]), (5000, "ESTIMATE"))
        self.assertEqual(G.arrow_length_mm("NL", 65)[0], 5000)


class Generated(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref, cls.surf, cls.feats = _fixture()

    def check(self, doc):
        return CK.run(doc, self.feats)

    def fixture_no(self, **kw):
        return _build(self.ref, self.surf, _table("NO"), G.Ctx("NO", "le50"), **kw)

    def test_no_edge_offset_is_centre_250(self):
        marks, rep, doc = self.fixture_no()
        e = [m for m in marks if m["type"] == "edge_line"]
        self.assertEqual(len(e), 2)
        cor = corridor(self.ref, self.surf.union(), "test:road", s_hi=LEN)
        k = 0.5 * (cor.s[0] + LEN)
        left = next(m for m in e if m["slot"].startswith("b0:"))
        t_edge = float(np.interp(k, cor.s, cor.tl))
        p = left["pieces"][0]
        self.assertAlmostEqual(float(np.interp(k, p["s"], p["t"])), t_edge - 0.25, delta=0.003)
        self.assertEqual(e[0]["evidence"]["edge_offset"], "PUBLISHED/REPORTED-UNVERIFIED@NO/edge_line_centre_from_asphalt_mm")   # evidence/verified@registry record (INT-3b)

    def test_nl_gow_urban_has_edge_lines_with_provenance_and_states(self):
        ctx = G.Ctx("NL", "le50", road_category="gebiedsontsluitingsweg", built_up=True, nl_mode="measured_one_road")
        marks, rep, doc = _build(self.ref, self.surf, _table("NL", lanes=((2, "forward"), (1, "forward"))), ctx)
        types = sorted({m["type"] for m in marks})
        self.assertEqual(types, ["edge_line", "lane_line"])        # fail-first: MARK-1 emitted NO edge lines for NL
        self.assertEqual(rep["boundary_states"], {0: "marked", 1: "marked", 2: "marked"})
        prov = {m["type"] + m["slot"][:2]: m["provenance"] for m in marks}
        self.assertEqual(prov["lane_lineb1"], "geometrically-inferred")        # width-share position
        self.assertEqual(prov["edge_lineb0"], "rule-derived")
        e = next(m for m in marks if m["type"] == "edge_line")
        self.assertIn("UNKNOWN-convention", e["evidence"]["edge_offset"])
        self.assertEqual(self.check(doc)["status"], "OK")

    def test_unknown_convention_emits_nothing_but_declares_state(self):
        ctx = G.Ctx("NL", "le50", road_category="gebiedsontsluitingsweg", built_up=True)        # crow mode
        marks, rep, doc = _build(self.ref, self.surf, _table("NL"), ctx)
        self.assertEqual(marks, [])
        self.assertTrue(all(v.startswith("unknown-convention") for v in rep["boundary_states"].values()))
        self.assertEqual(self.check(doc)["status"], "OK")       # nothing to paint, all states declared and agree

    def test_ehk_type2_no_lines_declared_none(self):
        ctx = G.Ctx("NL", "le50", road_category="erftoegangsweg_II", built_up=True)
        marks, rep, _ = _build(self.ref, self.surf, _table("NL"), ctx)
        self.assertEqual(marks, [])
        self.assertTrue(all(v.startswith("none") for v in rep["boundary_states"].values()))

    def test_valid_passes_and_measures(self):
        marks, rep, doc = self.fixture_no()
        res = self.check(doc)
        self.assertEqual(res["status"], "OK", json.dumps({k: v for k, v in res.items() if isinstance(v, dict)
                                                          and v.get("fail")}, default=str)[:1200])
        self.assertGreater(res["phase_joins"]["checked"], 5)
        self.assertEqual(res["boundary_state"]["checked"], 3)
        self.assertEqual(res["measurements"]["dash_phase_jump_mm"]["max"], 0)
        self.assertIn("centre_line", res["measurements"]["painted_length_m_by_type"])
        self.assertNotIn("fail", res["measurements"])            # measurements are reported, never gated

    # ---- invalid fixtures (each must FAIL its check) ----------------------------------------------------------
    def mutated(self, fn, **kw):
        _, _, doc = self.fixture_no(**kw)
        d = copy.deepcopy(doc)
        fn(d)
        return self.check(d)

    def test_invalid_dash_phase_jump_at_join(self):
        def f(d):                                   # second half of the centre line restarts its dashes 400 mm late
            m = d["markings"][_first(d, "centre_line")]
            for p in m["pieces"]:
                if p["s0_mm"] > 60_000:
                    p["s0_mm"] += 400
                    p["s1_mm"] += 400
        self.assertGreater(self.mutated(f)["phase_joins"]["fail"], 0)

    def test_phase_continues_across_zone_gap(self):
        marks, rep, doc = self.fixture_no(zones=[(50.0, 56.0, "jz-a")])
        res = self.check(doc)
        self.assertEqual(res["phase_joins"]["fail"], 0)
        self.assertEqual(res["measurements"]["dash_phase_jump_mm"]["max"], 0)     # global s: no restart after the zone
        centre = [m for m in doc["markings"] if m["type"] == "centre_line"]
        self.assertEqual(len(centre), 2)                                          # one line per side of the zone

    def test_invalid_two_states_on_one_boundary(self):
        def f(d):
            m = copy.deepcopy(d["markings"][_first(d, "edge_line")])
            m["marking_id"] = "mk-dup"
            d["markings"].append(m)
        self.assertGreater(self.mutated(f)["boundary_state"]["fail"], 0)

    def test_invalid_declared_state_disagrees(self):
        def f(d):
            d["report"]["boundary_states"]["test:road"]["1"] = "none:declared absent but painted"
        self.assertGreater(self.mutated(f)["boundary_state"]["fail"], 0)

    def test_invalid_boundary_without_state(self):
        def f(d):
            del d["report"]["boundary_states"]["test:road"]["2"]
        self.assertGreater(self.mutated(f)["boundary_state"]["fail"], 0)

    def test_invalid_inferred_paint_confirms_topology(self):
        def f(d):
            d["markings"][_first(d, "centre_line")]["confirms_topology"] = True
        self.assertGreater(self.mutated(f)["provenance"]["fail"], 0)

    def test_invalid_provenance_missing(self):
        def f(d):
            del d["markings"][0]["provenance"]
        self.assertGreater(self.mutated(f)["provenance"]["fail"], 0)

    def test_observed_may_confirm_others_may_not(self):
        self.assertTrue(MD.may_confirm_topology("observed"))
        for p in ("source-semantic", "rule-derived", "geometrically-inferred"):
            self.assertFalse(MD.may_confirm_topology(p))
        with self.assertRaises(ValueError):
            MD.may_confirm_topology("guess")
        marks, _, _ = self.fixture_no()
        self.assertTrue(all(m["confirms_topology"] is False and m["provenance"] in MD.PROVENANCE for m in marks))

    # ---- junction rule -----------------------------------------------------------------------------------------
    def test_lane_lines_stop_at_zone_guide_line_is_separate(self):
        z = [(50.0, 62.0, "jz-g")]
        ctx = G.Ctx("NO", "le50")
        marks, rep, doc = _build(self.ref, self.surf, _table("NO", lanes=((2, "forward"), (1, "forward"))), ctx,
                                 zones=z, guide=True)
        guides = [m for m in doc["markings"] if m["type"] == "junction_guide_line"]
        longi = [m for m in doc["markings"] if m["geometry_kind"] == "line" and m["type"] != "junction_guide_line"]
        self.assertEqual(len(guides), 1)                                   # lane line only: edges are not continued
        g = guides[0]
        self.assertEqual(g["provenance"], "geometrically-inferred")
        self.assertEqual(g["national_code"], "1010")
        self.assertEqual(g["pattern"]["line_mm"], 1000)
        self.assertEqual(g["pattern"]["gap_mm"], 1000)
        self.assertEqual(g["colour_class"], "white")
        for p in g["pieces"]:
            self.assertTrue(50_000 <= p["s0_mm"] and p["s1_mm"] <= 62_000)
        for m in longi:
            for p in m["pieces"]:
                self.assertFalse(p["s0_mm"] < 62_000 and p["s1_mm"] > 50_000)
        self.assertEqual(self.check(doc)["status"], "OK")
        # without the option no guide feature exists (optional by design)
        _, _, doc0 = _build(self.ref, self.surf, _table("NO", lanes=((2, "forward"), (1, "forward"))), ctx, zones=z)
        self.assertFalse([m for m in doc0["markings"] if m["type"] == "junction_guide_line"])

    def test_invalid_guide_line_outside_zone(self):
        z = [(50.0, 62.0, "jz-g")]
        _, _, doc = _build(self.ref, self.surf, _table("NO", lanes=((2, "forward"), (1, "forward"))),
                           G.Ctx("NO", "le50"), zones=z, guide=True)
        d = copy.deepcopy(doc)
        d["junction_zones"][0]["s0_mm"] = 55_000
        self.assertGreater(self.check(d)["zones"]["fail"], 0)

    def test_tunnel_exception_flagged_not_silent(self):
        ctx = G.Ctx("NO", "le50", structure="tunnel")
        marks, rep, _ = _build(self.ref, self.surf, _table("NO"), ctx)
        self.assertTrue(any("tunnel" in w for w in rep["warnings"]))
        self.assertTrue(any(m["type"] == "centre_line" for m in marks))      # paint continues, flagged
        self.assertEqual(C.get("NO", "structure_rules", "default")["value"], "continue")
        self.assertEqual(C.get("NL", "structure_rules", "default")["value"], "continue")


if __name__ == "__main__":
    unittest.main()
