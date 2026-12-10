"""ATTR-4: credits of a level's facade facts, distribution blockers, upstream sidecar pins and credit aliases
(compiler/DESIGN_ATTR4.md).

Fail-first: on the code before ATTR-4, build() has no `facts` argument and the CLI ignores the facade facts of a build
report, so the Baltimore credit, the Mapillary blocker and the fact-source checks below all fail; upstream entries carry
no sidecar digest; the OSM credit appears in three wordings.
"""
from __future__ import annotations

import copy
import hashlib
import json
import sys
import unittest
from pathlib import Path

from compiler import attribution as A
from compiler import canon
from compiler.tests.helpers import TmpCase, run_cli
from compiler.tests.test_attr1 import Fixture, _norway

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "beamng")]
import place_evidence as PE  # noqa: E402

# the record the FELLS-3/4 facts files declare for key "mapillary" (as in the level 12 build report)
MAPILLARY = {"attribution": "Mapillary contributors (creator per fact)", "file": "manifest.json",
             "licence": "CC BY-SA 4.0 (photos; facts read by eye from them; share-alike reach unresolved)",
             "licence_class": "PRIVATE"}
BALT = "Baltimore City Real Property parcels"
PHOTOS = "Mapillary street-level photos, read by eye (FELLS-3)"
CREATOR = "mdroads (Mapillary image 508689473877178, captured 2018-04-08)"
BALT_RULE = ("Contains facts derived from Real Property Information (Open Baltimore, City of Baltimore), licensed "
             "under CC BY 3.0 (https://creativecommons.org/licenses/by/3.0/); modified by open3dearth.")


def _fact(source, cls, ids, value=1900):
    return {"value": value, "source": source, "licence_class": cls, "label": "OBSERVED", "ids": ids}


def report(balt=True, photos=False, osm=False):
    """A build report with facade facts in the shape of facade.py (buildings[].observed + observations)."""
    blds, sources, credits = {}, {}, []
    if balt:
        sources["baltimore_rp"] = dict(PE.BALT_SOURCE)
        for i in range(3):
            blds.setdefault(f"f-{i}", {}).setdefault("observed", {})["construction_year"] = \
                _fact(BALT, "OPEN", [f"baltimore_rp:BLOCKLOT {i}"])
        credits.append({"source": BALT, "licence": PE.BALT_SOURCE["licence"], "licence_class": "OPEN", "facts": 3,
                        "attribution": ["City of Baltimore"]})
    if photos:
        sources["mapillary"] = dict(MAPILLARY)
        blds.setdefault("f-0", {}).setdefault("observed", {})["shop"] = \
            _fact(PHOTOS, "PRIVATE", ["mapillary:508689473877178"], False)
        credits.append({"source": PHOTOS, "licence": "CC BY-SA 4.0", "licence_class": "PRIVATE", "facts": 1,
                        "attribution": [CREATOR]})
    if osm:
        sources["osm"] = dict(PE.OSM_SOURCE)
        blds.setdefault("f-9", {}).setdefault("observed", {})["wall"] = \
            _fact("OpenStreetMap building tags", "OPEN", ["osm:way/1"], "brick")
        credits.append({"source": "OpenStreetMap building tags", "licence": "ODbL 1.0", "licence_class": "OPEN",
                        "facts": 1, "attribution": ["(c) OpenStreetMap contributors"]})
    return {"facades": {"buildings": blds, "observations": {"sources": sources, "credits": credits}}}


class Base(TmpCase):
    def facts(self, rep):
        p = self.tmp / "build_report.json"
        p.write_text(json.dumps(rep))
        return A.facts_from_report(p)

    def code(self, fn, code):
        with self.assertRaises(A.AttributionError) as e:
            fn()
        self.assertTrue(str(e.exception).startswith(code), str(e.exception))


class FactCredits(Base):
    def test_open_baltimore_facts_get_the_baltimore_credit(self):
        doc = _norway(Fixture(self.tmp)).build(facts=self.facts(report()))
        self.assertIn("us.md.baltimore-city.real-property@1", doc["terms_used"])
        self.assertIn("City of Baltimore", doc["mandatory_attribution"])
        self.assertIn(BALT_RULE, doc["mandatory_attribution"])
        t = doc["terms"]["us.md.baltimore-city.real-property@1"]
        self.assertEqual([x["id"] for x in t["licences"]], ["CC-BY-3.0"])
        self.assertTrue(any("CC BY 3.0 (s.4(b))" in n["text"] for n in doc["required_notices"]))
        self.assertEqual(doc["distribution_blockers"], [])
        self.assertEqual(doc["distribution_status"], "BLOCKED")          # never lifted
        self.assertEqual([(s["key"], s["facts"]["OPEN"], s["distributable"]) for s in doc["fact_sources"]],
                         [("baltimore_rp", 3, True)])
        self.assertIn(b"City of Baltimore", A.render_text(doc))

    def test_private_mapillary_facts_block_distribution_with_the_reason(self):
        fx = _norway(Fixture(self.tmp))
        facts = self.facts(report(photos=True))
        doc = fx.build(facts=facts)
        self.assertEqual([b["id"] for b in doc["distribution_blockers"]], ["NOT_DISTRIBUTABLE_FACTS_MAPILLARY"])
        self.assertIn("licence class PRIVATE", doc["distribution_blockers"][0]["text"])
        self.assertIn(b"NOT DISTRIBUTABLE", A.render_text(doc))
        self.assertIn(CREATOR, doc["mandatory_attribution"])                       # per-image creator credit
        self.assertIn(CREATOR, doc["terms"]["com.mapillary@1"]["mandatory"])
        self.assertTrue(any("Mapillary logo" in n["text"] for n in doc["required_notices"]))   # Terms s.11
        self.code(lambda: fx.build(facts=facts, distributable=True), "NOT_DISTRIBUTABLE")
        fx.build(facts=self.facts(report()), distributable=True)                 # OPEN facts only: not refused
        other = dict(report(), release="ab" * 32)                                 # report of another release
        self.assertEqual([b["id"] for b in fx.build(facts=self.facts(other))["distribution_blockers"]],
                         ["REPORT_RELEASE_MISMATCH"])
        self.code(lambda: fx.build(facts=self.facts(other), distributable=True), "NOT_DISTRIBUTABLE")

    def test_open_fact_under_a_record_without_redistribution_is_a_blocker(self):
        rep = report(balt=False, photos=True)
        f = rep["facades"]["buildings"]["f-0"]["observed"]["shop"]
        f["licence_class"] = "OPEN"
        rep["facades"]["observations"]["credits"][0]["licence_class"] = "OPEN"
        facts = self.facts(rep)
        import compiler.terms as T
        now = T.TermsRegistry.load()
        rec = copy.deepcopy(now.records["com.mapillary@1"])
        rec["permissions"]["redistribute_compiled"] = "NO"
        reg = T.TermsRegistry(dict(now.records, **{"com.mapillary@1": rec}), now.digest)
        _, _, blockers = A._facts(facts, A._load_rules(A.RULES_PATH)[4], reg)
        self.assertIn("redistribute_compiled 'NO'", blockers[0]["text"])

    def test_fact_source_without_a_record_fails_closed(self):
        fx = _norway(Fixture(self.tmp))
        rep = report()
        rep["facades"]["observations"]["sources"]["foo"] = {"licence_class": "OPEN", "licence": "CC0"}
        rep["facades"]["buildings"]["f-0"]["observed"]["construction_year"]["ids"].append("foo:1")
        self.code(lambda: fx.build(facts=self.facts(rep)), "FACT_SOURCE_UNKNOWN")

    def test_every_other_fact_defect_fails_closed(self):
        fx = _norway(Fixture(self.tmp))
        cases = []
        rep = report()                                       # the reviewed record was edited
        rep["facades"]["observations"]["sources"]["baltimore_rp"]["licence"] = "CC0 1.0"
        cases.append((rep, "FACT_SOURCE_UNREVIEWED"))
        rep = report()                                       # cited but not declared
        del rep["facades"]["observations"]["sources"]["baltimore_rp"]
        cases.append((rep, "FACT_SOURCE_UNDECLARED"))
        rep = report()                                       # no fact source id: cannot be credited
        rep["facades"]["buildings"]["f-1"]["observed"]["construction_year"]["ids"] = ["wall:3"]
        cases.append((rep, "FACT_SOURCE_MISSING"))
        rep = report()                                       # credits do not cover the applied facts
        rep["facades"]["observations"]["credits"][0]["facts"] = 2
        cases.append((rep, "FACT_CREDITS_INCONSISTENT"))
        rep = report()                                       # a credit for no applied fact
        rep["facades"]["observations"]["credits"].append(
            {"source": "x", "licence": None, "licence_class": "OPEN", "facts": 1, "attribution": ["x"]})
        cases.append((rep, "FACT_CREDITS_INCONSISTENT"))
        rep = report()
        rep["facades"]["buildings"]["f-2"]["observed"]["construction_year"]["licence_class"] = "MAYBE"
        cases.append((rep, "FACTS_MALFORMED"))
        rep = report()
        del rep["facades"]["observations"]
        cases.append((rep, "FACTS_MALFORMED"))
        for rep, code in cases:
            self.code(lambda: fx.build(facts=self.facts(rep)), code)

    def test_no_facts_no_extra_credits(self):
        fx = _norway(Fixture(self.tmp))
        base = fx.build()
        empty = fx.build(facts=self.facts({"facades": {"buildings": {"f-0": {"rung": "generated"}}}}))
        none = fx.build(facts=self.facts({"texture_sets_used": {}}))
        for d in (empty, none):
            self.assertEqual({k: v for k, v in d.items() if k != "build_report"},
                             {k: v for k, v in base.items() if k != "build_report"})
            self.assertEqual((d["fact_sources"], d["fact_credits"], d["distribution_blockers"]), ([], [], []))

    def test_cli_output_is_deterministic_and_pins_the_report(self):
        fx = _norway(Fixture(self.tmp))
        rel, rp = fx.write()
        rep = report(photos=True, osm=True)
        p = self.tmp / "build_report.json"
        p.write_text(json.dumps(rep))
        outs = []
        for i, order in enumerate((1, -1)):
            r = copy.deepcopy(rep)
            r["facades"]["buildings"] = dict(sorted(r["facades"]["buildings"].items())[::order])
            r["facades"]["observations"]["credits"] = r["facades"]["observations"]["credits"][::order]
            q = self.tmp / f"report{i}.json"
            q.write_text(json.dumps(r, sort_keys=True))
            out = self.tmp / f"out{i}"
            run_cli("attribution", "--release", rel, "--region", rp, "--data-root", fx.data, "--out", out,
                    "--build-report", q, check=0)
            outs.append(out)
        texts = [(o / A.TEXT_NAME).read_bytes().decode().splitlines() for o in outs]
        self.assertEqual(*[[x for x in t if not x.startswith("Level build report:")] for t in texts])  # order-free
        again = self.tmp / "again"
        run_cli("attribution", "--release", rel, "--region", rp, "--data-root", fx.data, "--out", again,
                "--build-report", self.tmp / "report0.json", check=0)
        for n in (A.TEXT_NAME, A.MANIFEST_NAME):                                  # a rerun is byte-identical
            self.assertEqual((again / n).read_bytes(), (outs[0] / n).read_bytes())
        m = json.loads((outs[0] / A.MANIFEST_NAME).read_bytes())
        self.assertEqual(m["build_report"], canon.digest_bytes((self.tmp / "report0.json").read_bytes()))
        self.assertIn(b"City of Baltimore", (outs[0] / A.TEXT_NAME).read_bytes())
        code, res = run_cli("attribution", "--release", rel, "--region", rp, "--data-root", fx.data, "--out",
                            self.tmp / "out_d", "--build-report", p, "--distributable")
        self.assertEqual(code, 2)
        self.assertTrue(res["detail"].startswith("NOT_DISTRIBUTABLE"), res)
        self.assertFalse((self.tmp / "out_d" / A.MANIFEST_NAME).exists())


class SidecarPins(Base):
    def test_editing_an_upstream_sidecar_changes_the_manifest(self):
        fx = Fixture(self.tmp)
        up = fx.sidecar("raw/up/x.json", licence_id="CC-BY-4.0", attribution="Kartverket, x")
        fx.add("veg_obs", "no.hoydedata.canopy", source_urls_or_queries=None,
               inputs={"x": {"path": "raw/up/x.json", "sha256": hashlib.sha256(up.read_bytes()).hexdigest()}})
        d1 = fx.build()
        side = up.with_name(up.name + ".provenance.json")
        self.assertEqual(d1["sources"][0]["upstream"][0]["sidecar"], canon.digest_bytes(side.read_bytes()))
        sc = json.loads(side.read_bytes())
        sc["note"] = "edited"
        side.write_bytes(json.dumps(sc).encode())
        d2 = fx.build()
        self.assertNotEqual(canon.canonical_bytes(d1), canon.canonical_bytes(d2))
        self.assertNotEqual(d1["sources"][0]["upstream"][0]["sidecar"], d2["sources"][0]["upstream"][0]["sidecar"])
        sc["sha256"] = "0" * 64                                     # a different payload claim still fails
        side.write_bytes(json.dumps(sc).encode())
        self.code(fx.build, "UPSTREAM_CHANGED")


class Aliases(Base):
    OSM = "© OpenStreetMap contributors (https://www.openstreetmap.org/copyright)"

    def test_osm_credit_has_one_wording(self):
        doc = _norway(Fixture(self.tmp)).build(facts=self.facts(report(osm=True)))
        osm = [s for s in doc["mandatory_attribution"] if "OpenStreetMap contributors" in s]
        self.assertEqual(osm, [self.OSM])
        self.assertIn(self.OSM, doc["terms"]["org.osm@1"]["mandatory"])
        self.assertTrue(any("Open Database License" in s for s in doc["mandatory_attribution"]))  # ODbL still named
        self.assertNotIn("(c) OpenStreetMap contributors, ODbL 1.0", json.dumps(doc["terms"]))
        self.assertIn("(c) OpenStreetMap contributors", [s["attribution"] for s in doc["sources"]])  # data verbatim

    def rules(self, mutate):
        doc = json.loads(A.RULES_PATH.read_bytes())
        mutate(doc)
        p = self.tmp / "rules.json"
        p.write_text(json.dumps(doc, ensure_ascii=False))
        return p

    def test_alias_never_demotes_and_must_be_anchored(self):
        fx = _norway(Fixture(self.tmp))
        p = self.rules(lambda d: d["records"]["org.osm@1"].update(courtesy=["OSM courtesy"]) or
                       d["credit_aliases"].update({"(c) OpenStreetMap contributors": "OSM courtesy"}))
        doc = fx.build(rules_path=p)
        self.assertIn("OSM courtesy", doc["mandatory_attribution"])           # took the alias's mandatory duty
        self.assertNotIn("OSM courtesy", doc["courtesy_attribution"])
        p = self.rules(lambda d: d["credit_aliases"].update({"(c) OpenStreetMap contributors": "invented"}))
        self.code(lambda: fx.build(rules_path=p), "ALIAS_UNANCHORED")
        p = self.rules(lambda d: d["credit_aliases"].update({"invented": "(c) OpenStreetMap contributors"}))
        self.code(lambda: fx.build(rules_path=p), "RULES_UNREADABLE")                  # alias chains refused


if __name__ == "__main__":
    unittest.main()
