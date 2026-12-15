"""WEB-5 tests (research/places/web5/DESIGN_NOTES.md): Mapillary facade facts accepted by fact-source key with their
conditions (credits, logo), pavilion facts and plaza paving accepted as owner reference observations (pinned files),
MD iMAP parcel facts and roof colour still refused.

Fail-first: on the code before WEB-5, open_only_problems has no `accept_fact_sources` and no dotted sections,
attribution.build has no `accept_fact_sources`, sections need a terms record and report attribution lines, the reviewed
table holds pavilions.facts/plaza_paving under `held`, build.py has no PHOTO_FACT_SOURCES / load_logos and
compiler/web/obs_filter.py does not exist: every class below fails there. Fixtures only; real-data checks skip when the
data root outputs are absent.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT)]

from compiler import attribution as A  # noqa: E402
from compiler.tests.test_attr1 import Fixture, _norway  # noqa: E402
from compiler.tests.test_attr4 import Base, report as fact_report, _fact, PHOTOS, CREATOR  # noqa: E402
from compiler.web import build as WB  # noqa: E402
from compiler.web import scan  # noqa: E402
from compiler.web import __main__ as WM  # noqa: E402

DATA = Path(os.environ.get("O3E_DATA_ROOT") or Path.home() / "open3dearth-data")
MLY = {"licence_class": "PRIVATE", "attribution": "Mapillary contributors (creator per fact)"}
PARCELS = {"licence_class": "PRIVATE", "attribution": "State of Maryland"}


def obs_report(extra_fact=None, extra_source=None, hf_classes=("OPEN",)):
    """build-report shape of a level built from the WEB-5 filtered observations (no open-only switch)"""
    f = {"value": 2, "source": PHOTOS, "licence_class": "PRIVATE", "label": "OBSERVED", "ids": ["mapillary:1", "mapillary:2"]}
    obs = {"floors": f, "construction_year": {"value": 1900, "source": "B", "licence_class": "OPEN", "ids": ["baltimore_rp:1"]}}
    if extra_fact:
        obs.update(extra_fact)
    src = {"mapillary": dict(MLY), "baltimore_rp": {"licence_class": "OPEN"}}
    if extra_source:
        src.update(extra_source)
    return {"facades": {"buildings": {"f-1": {"observed": obs}},
                        "observations": {"open_only": False, "facts_kept": {"OPEN": 1, "PRIVATE": 1}, "sources": src,
                                         "credits": [{"source": PHOTOS, "licence_class": "PRIVATE", "facts": 1},
                                                     {"source": "B", "licence_class": "OPEN", "facts": 1}]}},
            "height_facts": {"open_only": False, "facts_kept": {c: 1 for c in hf_classes}}}


def layouts(fact):
    return {"layouts": [{"feature_id": "f-1", "observed": {"floors": fact}}]}


class GateFactSources(unittest.TestCase):
    def test_strict_default_refuses_and_named_key_accepts(self):
        r = obs_report()
        self.assertTrue(scan.open_only_problems(r))                                   # default unchanged (strict)
        self.assertEqual(scan.open_only_problems(r, accept_fact_sources=("mapillary",)), [])
        lay = layouts(r["facades"]["buildings"]["f-1"]["observed"]["floors"])
        self.assertTrue(scan.open_only_problems(r, lay))
        self.assertEqual(scan.open_only_problems(r, lay, accept_fact_sources=("mapillary",)), [])
        self.assertEqual(r["facades"]["observations"]["open_only"], False)             # input not mutated

    def test_parcel_and_mixed_facts_still_refused(self):
        k = ("mapillary",)
        parcel = {"wall": _fact("MD parcels", "PRIVATE", ["md_parcels:1"], "brick")}
        self.assertTrue(scan.open_only_problems(obs_report(parcel, {"md_parcels": dict(PARCELS)}), accept_fact_sources=k))
        mixed = {"wall": _fact(PHOTOS, "PRIVATE", ["mapillary:1", "md_parcels:1"], "brick")}
        self.assertTrue(scan.open_only_problems(obs_report(mixed, {"md_parcels": dict(PARCELS)}), accept_fact_sources=k))
        # an uncited parcel source record left in the report is still a PRIVATE mark
        self.assertTrue(scan.open_only_problems(obs_report(None, {"md_parcels": dict(PARCELS)}), accept_fact_sources=k))
        # layouts carrying a parcel fact
        self.assertTrue(scan.open_only_problems(obs_report(), layouts(_fact("x", "PRIVATE", ["md_parcels:1"])),
                                                accept_fact_sources=k))
        # height facts not loaded open-only with a non-OPEN fact
        self.assertTrue(scan.open_only_problems(obs_report(hf_classes=("OPEN", "PRIVATE")), accept_fact_sources=k))
        # a fact citing no file source is never accepted
        self.assertTrue(scan.open_only_problems(obs_report({"wall": _fact(PHOTOS, "PRIVATE", ["wall:3"], "x")}),
                                                accept_fact_sources=k))
        for bad in (("wall",), ("",), ("a:b",)):
            self.assertTrue(scan.open_only_problems(obs_report(), accept_fact_sources=bad), bad)

    def test_roof_colour_and_facades_never_accepted(self):
        r = dict(obs_report(), roof_colour={"licence_class": "PRIVATE"})
        self.assertTrue(scan.open_only_problems(r, accept=WB.PHOTO_SECTIONS, accept_fact_sources=("mapillary",)))
        for k in ("roof_colour", "roof_colour.facts", "facades", "facades.observations", "height_facts"):
            self.assertTrue(scan.open_only_problems({}, accept=(k,)), k)

    def test_dotted_sections(self):
        r = {"pavilions": {"style": "o3e-pavilion@1", "facts": {"sha256": "x"}},
             "plaza_paving": {"style": "o3e-plaza-paving@1", "spec_sha256": "y"}}
        self.assertTrue(scan.open_only_problems(r))
        self.assertTrue(scan.open_only_problems(r, accept=("plaza_paving",)))
        self.assertEqual(scan.open_only_problems(r, accept=("pavilions.facts", "plaza_paving")), [])
        self.assertEqual(scan.section_get(r, "pavilions.facts"), {"sha256": "x"})
        self.assertIsNone(scan.section_get(r, "pavilions.nope"))


class AttributionFactSources(Base):
    def test_accepted_key_no_longer_blocks_and_keeps_credits(self):
        fx = _norway(Fixture(self.tmp))
        facts = self.facts(fact_report(photos=True))
        self.code(lambda: fx.build(facts=facts, distributable=True), "NOT_DISTRIBUTABLE")   # default unchanged
        doc = fx.build(facts=facts, distributable=True, accept_fact_sources=("mapillary",))
        self.assertEqual(doc["distribution_blockers"], [])
        self.assertIn(CREATOR, doc["mandatory_attribution"])
        self.assertEqual([(a["key"], a["terms"], a["facts"]) for a in doc["accepted_fact_sources"]],
                         [("mapillary", "com.mapillary@1", 1)])
        self.assertEqual([x["terms"] for x in doc["logos"]], ["com.mapillary@1"])
        self.assertIn(b"PRIVATE-class facts accepted", A.render_text(doc))
        self.assertNotIn("accepted_fact_sources", fx.build(facts=facts))                # None: no new key
        self.assertNotIn("logos", fx.build(facts=facts))

    def test_other_private_keys_still_block(self):
        rep = fact_report(photos=True, osm=True)
        rep["facades"]["buildings"]["f-9"]["observed"]["wall"]["licence_class"] = "PRIVATE"
        rep["facades"]["observations"]["credits"][-1]["licence_class"] = "PRIVATE"
        doc = _norway(Fixture(self.tmp)).build(facts=self.facts(rep), accept_fact_sources=("mapillary",))
        self.assertEqual([b["id"] for b in doc["distribution_blockers"]], ["NOT_DISTRIBUTABLE_FACTS_OSM"])

    def test_unreviewed_or_mismatched_acceptance_fails_closed(self):
        fx = _norway(Fixture(self.tmp))
        facts = self.facts(fact_report(photos=True))
        self.code(lambda: fx.build(facts=facts, accept_fact_sources=("baltimore_rp",)), "FACT_ACCEPT_UNKNOWN")
        rules = json.loads(A.SECTIONS_PATH.read_text())
        rules["fact_sources"]["mapillary"]["terms"] = "org.osm@1"
        p = self.tmp / "ls.json"
        p.write_text(json.dumps(rules))
        self.code(lambda: fx.build(facts=facts, accept_fact_sources=("mapillary",), sections_path=p),
                  "FACT_ACCEPT_MISMATCH")

    def test_record_without_redistribution_blocks_accepted_key(self):
        from compiler.terms import TermsRegistry
        now = TermsRegistry.load(A.REGISTRY_PATH)
        rec = json.loads(json.dumps(now.records["com.mapillary@1"]))
        rec["permissions"]["redistribute_compiled"] = "NO"
        reg = TermsRegistry(dict(now.records, **{"com.mapillary@1": rec}), now.digest)
        _, _, _, _, fact_rules, _ = A._load_rules(A.RULES_PATH)
        _, _, blockers = A._facts(self.facts(fact_report(photos=True)), fact_rules, reg, ("mapillary",))
        self.assertEqual([b["id"] for b in blockers], ["NOT_DISTRIBUTABLE_FACTS_MAPILLARY"])


class OwnerSections(Base):
    def setUp(self):
        super().setUp()
        self.pav = self.tmp / "pavilion_facts.json"
        self.pav.write_bytes(b'{"kind": "o3e-pavilion-facts@1", "licence_class": "PRIVATE", "pavilions": []}')
        self.plz = self.tmp / "paving_spec.json"
        self.plz.write_bytes(b'{"kind": "o3e-paving-spec@1", "licence_class": "PRIVATE", "facts": []}')
        d1, d2 = (hashlib.sha256(p.read_bytes()).hexdigest() for p in (self.pav, self.plz))
        rules = json.loads(A.SECTIONS_PATH.read_text())
        rules["sections"]["pavilions.facts"]["spec_sha256"] = ["sha256:" + d1]
        rules["sections"]["plaza_paving"]["spec_sha256"] = ["sha256:" + d2]
        self.rules = self.tmp / "level_sections.json"
        self.rules.write_text(json.dumps(rules))
        self.report = {"pavilions": {"style": "o3e-pavilion@1", "facts": {"sha256": d1, "osm_keys_absent": 0}},
                       "plaza_paving": {"style": "o3e-plaza-paving@1", "spec_sha256": d2, "facts": []}}
        self.specs = {"pavilions.facts": self.pav, "plaza_paving": self.plz}

    def build(self, report=None, specs=None, **kw):
        secs = A.sections_from_report(report or self.report, specs or self.specs)
        return _norway(Fixture(self.tmp)).build(sections=secs, sections_path=self.rules, **kw)

    def test_owner_observations_credited_without_terms(self):
        doc = self.build(distributable=True)
        names = [s["name"] for s in doc["level_sections"]]
        self.assertEqual(names, ["pavilions.facts", "plaza_paving"])
        pav = doc["level_sections"][0]
        self.assertEqual([(x["kind"], x["terms"]) for x in pav["sources"]], [("owner_observation", None)])
        self.assertIn("Project owner: reference observations of third-party imagery", pav["sources"][0]["credits"][0])
        self.assertIn("org.osm@1", doc["terms_used"])
        self.assertNotIn(None, doc["terms_used"])
        page = WB.credits_html(doc, {"area": "Test", "build": "0"})
        self.assertIn("reference observations of third-party imagery", page)
        self.assertNotIn("None", page)
        self.assertIn(b"owner_observation", A.render_text(doc))

    def test_pinned_files_fail_closed(self):
        self.pav.write_bytes(self.pav.read_bytes() + b" ")
        self.code(lambda: A.sections_from_report(self.report, self.specs), "SECTION_SPEC_CHANGED")
        r = json.loads(json.dumps(self.report))
        r["pavilions"]["facts"]["sha256"] = hashlib.sha256(self.pav.read_bytes()).hexdigest()
        self.code(lambda: self.build(r), "SECTION_UNREVIEWED")                  # an unregistered photo-fact file
        rules = json.loads(self.rules.read_text())
        del rules["sections"]["plaza_paving"]
        self.rules.write_text(json.dumps(rules))
        self.pav.write_bytes(b'{"kind": "o3e-pavilion-facts@1", "licence_class": "PRIVATE", "pavilions": []}')
        self.code(lambda: self.build(), "SECTION_UNKNOWN")

    def test_stated_lines_must_still_map(self):
        r = json.loads(json.dumps(self.report))
        r["plaza_paving"]["attribution"] = ["Someone's aerial photos, all rights reserved"]
        self.code(lambda: self.build(r), "SECTION_SOURCE_UNMAPPED")

    def test_table_rules(self):
        doc = json.loads(A.SECTIONS_PATH.read_text())
        self.assertEqual(sorted(doc["sections"]), ["pavilions.facts", "plaza_paving", "waterfront"])
        self.assertEqual(doc["held"], {})
        self.assertEqual(sorted(doc["fact_sources"]), ["mapillary"])                  # md_parcels NOT accepted
        bad = json.loads(json.dumps(doc))
        bad["sections"]["plaza_paving"]["sources"]["owner"]["terms"] = "org.osm@1"   # owner source with a record
        p = self.tmp / "x.json"
        p.write_text(json.dumps(bad))
        self.code(lambda: A._load_sections(p), "SECTION_RULES_UNREADABLE")
        bad = json.loads(json.dumps(doc))
        bad["logos"]["com.mapillary@1"]["name"] = "../x.png"
        p.write_text(json.dumps(bad))
        self.code(lambda: A._load_fact_accepts(p), "SECTION_RULES_UNREADABLE")


class Logos(Base):
    def doc(self):
        return _norway(Fixture(self.tmp)).build(facts=self.facts(fact_report(photos=True)),
                                                accept_fact_sources=("mapillary",))

    def test_logo_loaded_pinned_and_on_the_credits_page(self):
        doc = self.doc()
        (lg,) = doc["logos"]
        root = self.tmp / "data"
        p = root / lg["file"]
        p.parent.mkdir(parents=True)
        with self.assertRaises(WB.BuildError):
            WB.load_logos(doc, root)                                                  # missing
        p.write_bytes(b"\x89PNG\r\n\x1a\nnot the reviewed bytes")
        with self.assertRaises(WB.BuildError):
            WB.load_logos(doc, root)                                                  # changed
        real = DATA / lg["file"]
        if real.is_file():
            self.assertEqual(sorted(WB.load_logos(doc, DATA)), ["mapillary_logo.png"])
        page = WB.credits_html(doc, {"area": "T", "build": "0"})
        self.assertIn('<a href="https://www.mapillary.com" rel="noopener"><img src="mapillary_logo.png" alt="Mapillary"',
                      page)

    def test_required_logo_without_entry_refused(self):
        doc = dict(self.doc(), logos=[])
        with self.assertRaises(WB.BuildError):
            WB.load_logos(doc, self.tmp)


class Defaults(unittest.TestCase):
    def test_defaults(self):
        self.assertEqual(WB.PHOTO_SECTIONS, ("waterfront", "pavilions.facts", "plaza_paving"))
        self.assertEqual(WB.PHOTO_FACT_SOURCES, ("mapillary",))
        self.assertEqual(WM.PHOTO_SECTIONS_DEFAULT, WB.PHOTO_SECTIONS)
        self.assertEqual(WM.PHOTO_FACT_SOURCES_DEFAULT, WB.PHOTO_FACT_SOURCES)


class ObsFilter(unittest.TestCase):
    def doc(self):
        def f(cls, ids):
            return {"value": 2, "source": "s", "licence_class": cls, "label": "OBSERVED", "ids": ids}
        return {"kind": "o3e-facade-observations@1", "frame": "x",
                "sources": {"mapillary": dict(MLY, licence="CC BY-SA 4.0"), "md_parcels": dict(PARCELS),
                            "osm": {"licence_class": "OPEN", "attribution": "OSM", "licence": "ODbL 1.0"}},
                "buildings": {"a": {"facts": {"floors": f("PRIVATE", ["mapillary:1"]), "wall": f("PRIVATE", ["md_parcels:1"])}},
                              "b": {"facts": {"wall": f("PRIVATE", ["md_parcels:2"])}},
                              "c": {"facts": {"floors": f("OPEN", ["osm:way/1"]),
                                              "shop": f("PRIVATE", ["mapillary:3", "md_parcels:3"])}}}}

    def test_keeps_open_and_accepted_only(self):
        from compiler.web import obs_filter
        out, n = obs_filter.filter_doc(self.doc(), ["mapillary"])
        self.assertEqual(sorted(out["buildings"]), ["a", "c"])
        self.assertEqual(sorted(out["buildings"]["a"]["facts"]), ["floors"])
        self.assertEqual(sorted(out["buildings"]["c"]["facts"]), ["floors"])           # mixed ids dropped
        self.assertEqual(sorted(out["sources"]), ["mapillary", "osm"])
        self.assertEqual((n["kept_open"], n["kept_accepted"], n["dropped"]), (1, 1, 3))
        with self.assertRaises(ValueError):
            obs_filter.filter_doc(self.doc(), ["streetview"])
        with self.assertRaises(ValueError):
            obs_filter.filter_doc({"kind": "other"}, ["mapillary"])


class RealLevel(unittest.TestCase):
    """the WEB-5 Fells level: passes the gate only with the WEB-5 defaults; the WEB-4 defaults refuse it"""

    def test_web5_level(self):
        rep_p = DATA / "web5/build_look/build_report.json"
        if not rep_p.is_file():
            self.skipTest("web5 level not present")
        rep = json.loads(rep_p.read_text())
        lay = json.loads((rep_p.parent / "facade_layouts.json").read_text())
        self.assertTrue(scan.open_only_problems(rep, lay, accept=("waterfront",)))       # WEB-4 default refuses
        self.assertEqual(scan.open_only_problems(rep, lay, accept=WB.PHOTO_SECTIONS,
                                                 accept_fact_sources=WB.PHOTO_FACT_SOURCES), [])
        self.assertNotIn("md_parcels", rep["facades"]["observations"]["sources"])
        self.assertNotIn("roof_colour", rep)
        pendry = rep["facades"]["buildings"]["f-o3e-default-0000000043"]
        self.assertEqual(pendry["observed"]["floors"]["value"], 2)
        self.assertEqual((pendry.get("portals"), pendry.get("columns")), (1, 6))
        secs = A.sections_from_report(rep, {"waterfront": DATA / "derived/fells7_2026-12-09/waterfront.json",
                                            "pavilions.facts": DATA / "derived/pav1_2026-12-10/pavilion_facts.json",
                                            "plaza_paving": DATA / "derived/pav1_2026-12-10/paving_spec.json"})
        _, srules = A._load_sections(A.SECTIONS_PATH)
        for s in secs:
            self.assertIn(s["spec_sha256"], srules[s["name"]]["spec_sha256"], s["name"])


if __name__ == "__main__":
    unittest.main()
