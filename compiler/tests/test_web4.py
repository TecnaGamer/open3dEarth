"""WEB-4 tests (research/places/web4/DESIGN_NOTES.md): privacy zone off by default, photo-derived level sections accepted
with credits, the instruction writer's zone gate opt-in with a denylist text gate.

Fail-first: on the code before WEB-4, build_site has no privacy_zone/photo_sections, the CLI defaults keep the zone,
open_only_problems has no `accept`, attribution.build has no `sections`, write_file needs a zone and has no `deny`: every
test class below fails there (TypeError / AttributeError / the zone applied). Synthetic denylists and fixture specs only;
the optional real-data checks skip when the data root outputs are absent and print nothing from the owner's denylist.
"""
from __future__ import annotations

import hashlib
import inspect
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT)]

from compiler import attribution as A  # noqa: E402
from compiler.ops.ui import privacy  # noqa: E402
from compiler.tests.helpers import TmpCase  # noqa: E402
from compiler.tests.test_attr1 import Fixture, _norway  # noqa: E402
from compiler.web import build as WB  # noqa: E402
from compiler.web import scan  # noqa: E402
from compiler.web import __main__ as WM  # noqa: E402
from compiler.web.zone import Zone  # noqa: E402

DATA = Path(os.environ.get("O3E_DATA_ROOT") or Path.home() / "open3dearth-data")
OSM_LINE = "OpenStreetMap contributors, ODbL 1.0 (positions of lamps, bollards, benches, rails, the coastline)"
MLY_LINE = "Mapillary contributors, CC BY-SA 4.0 (street photos read by eye; image ids in the data file `photos`)"


def spec_doc(extra_photo=None):
    photos = [{"id": "111", "date": "2020-01-20", "creator": "alice", "ref": "mapillary:111"},
              {"id": "222", "date": "2018-07-22", "creator": "bob", "ref": "mapillary:222"}]
    if extra_photo:
        photos.append(extra_photo)
    return {"kind": "o3e-waterfront@1", "licence_class": "PRIVATE",
            "points": [{"kind": "lantern_lamp", "photos": photos[:1]}], "rows": [{"photos": photos[1:]}]}


class ZoneOffByDefault(unittest.TestCase):
    def test_defaults_are_off_everywhere(self):
        self.assertEqual(inspect.signature(WB.build_site).parameters["privacy_zone"].default, "off")
        from compiler.web import chunks as C
        self.assertEqual(inspect.signature(C.stitch).parameters["privacy_zone"].default, "off")
        from compiler.instr import facade_file as F
        self.assertIsNone(inspect.signature(F.write_file).parameters["zone"].default)
        self.assertEqual(WM.PHOTO_SECTIONS_DEFAULT, WB.PHOTO_SECTIONS)

    def test_zone_options_without_zone_are_refused_before_any_io(self):
        for kw in ({"zone_core": "generic", "generic_build": "/x"}, {"zone_edge": "hard"}, {"generic_build": "/x"},
                   {"privacy_zone": "maybe"}):
            with self.assertRaises(WB.BuildError, msg=kw):
                WB.build_site("/nonexistent", "/nonexistent", "/nonexistent", "/tmp/x", None, None, None, **kw)

    def test_empty_zone_scans_and_views_treat_no_building_specially(self):
        z = Zone(None)
        self.assertTrue(z.empty and z.point_clear(0.0, 0.0))
        import numpy as np
        self.assertFalse(z.tri_hits(np.zeros((1, 3, 2))).any())

    def test_text_rule_still_refuses_a_denied_identifier_with_zone_off(self):
        from compiler.tests.test_web1 import LIB, tri_prim
        from compiler.web import gltf
        glb = gltf.write_tile([tri_prim("o3e_v_gen_wall_brick", (0, 0))], LIB)
        js, doc, binary = gltf.split(glb)
        doc["asset"]["extras"] = {"note": "way/424242"}
        deny = privacy.Denylist(["way/424242"], [], [], 6347)
        self.assertTrue(scan.text_denied(deny, json.dumps(doc).encode()))
        with self.assertRaises(scan.ScanError):          # zone off (empty): the denylist text rule is the gate
            scan.scan_tile(_rebuild(js, doc, binary), Zone(None), deny, LIB, "t")
        scan.scan_tile(glb, Zone(None), deny, LIB, "t")                         # the clean tile passes


def _rebuild(js, doc, binary):
    bad = json.dumps(doc).encode()
    bad += b" " * (-len(bad) % 4)
    return (b"glTF" + (2).to_bytes(4, "little") + (28 + len(bad) + len(binary)).to_bytes(4, "little")
            + len(bad).to_bytes(4, "little") + b"JSON" + bad + len(binary).to_bytes(4, "little") + b"BIN\0" + binary)


class OpenOnlyAccept(unittest.TestCase):
    CLEAN = {"facades": {"observations": {"open_only": True, "credits": [{"licence_class": "OPEN"}]}}}

    def test_waterfront_only_by_name(self):
        r = dict(json.loads(json.dumps(self.CLEAN)), waterfront={"licence_class": "PRIVATE", "attribution": ["x"]})
        self.assertTrue(scan.open_only_problems(r))                                 # strict default unchanged
        self.assertEqual(scan.open_only_problems(r, accept=("waterfront",)), [])
        r2 = dict(r, plaza_paving={"facts": [{"label": "PRIVATE"}]})
        self.assertTrue(scan.open_only_problems(r2, accept=("waterfront",)))       # held sections still refused
        r3 = dict(r, pavilions={"facts": {"sha256": "x"}})
        self.assertTrue(scan.open_only_problems(r3, accept=("waterfront",)))

    def test_imagery_and_facade_facts_cannot_be_accepted(self):
        for k in ("roof_colour", "ortho", "facades", "height_facts"):
            self.assertTrue(scan.open_only_problems(self.CLEAN, accept=(k,)), k)

    def test_real_web4_level_passes_only_with_waterfront_accepted(self):
        p = DATA / "web4/build_look/build_report.json"
        if not p.is_file():
            self.skipTest("web4 level not present")
        rep = json.loads(p.read_text())
        lay = json.loads((p.parent / "facade_layouts.json").read_text())
        self.assertTrue(scan.open_only_problems(rep, lay))
        self.assertEqual(scan.open_only_problems(rep, lay, accept=WB.PHOTO_SECTIONS), [])


class SectionCredits(TmpCase):
    def setUp(self):
        super().setUp()
        self.spec = self.tmp / "waterfront.json"
        self.spec.write_bytes(json.dumps(spec_doc()).encode())
        self.dig = hashlib.sha256(self.spec.read_bytes()).hexdigest()
        self.rules = self.tmp / "level_sections.json"
        real = json.loads(A.SECTIONS_PATH.read_text())
        real["sections"]["waterfront"]["spec_sha256"] = ["sha256:" + self.dig]
        self.rules.write_text(json.dumps(real))
        self.report = {"waterfront": {"style": "o3e-waterfront@1", "spec_sha256": self.dig, "licence_class": "PRIVATE",
                                      "attribution": [OSM_LINE, MLY_LINE]}}

    def code(self, fn, code):
        with self.assertRaises(A.AttributionError) as e:
            fn()
        self.assertTrue(str(e.exception).startswith(code), str(e.exception))

    def build(self, report=None, **kw):
        secs = A.sections_from_report(report or self.report, {"waterfront": self.spec})
        return _norway(Fixture(self.tmp)).build(sections=secs, sections_path=self.rules, **kw)

    def test_accepted_with_record_and_creator_credits(self):
        doc = self.build(distributable=True)
        self.assertIn("com.mapillary@1", doc["terms_used"])
        self.assertIn("org.osm@1", doc["terms_used"])
        for c in ("alice (Mapillary image 111, captured 2020-01-20)", "bob (Mapillary image 222, captured 2018-07-22)",
                  "Mapillary contributors, CC BY-SA 4.0 (creator recorded per fact)"):
            self.assertIn(c, doc["mandatory_attribution"])
        self.assertTrue(any("Mapillary logo" in n["text"] for n in doc["required_notices"]))
        (sec,) = doc["level_sections"]
        self.assertEqual(sorted(x["terms"] for x in sec["sources"]), ["com.mapillary@1", "org.osm@1"])
        self.assertEqual(doc["distribution_blockers"], [])
        self.assertIn(b"Level section waterfront", A.render_text(doc))
        page = WB.credits_html(doc, {"area": "Test", "build": "0"})
        for s in ("Photo-derived facts", "Mapillary contributors", "OpenStreetMap contributors",
                  "alice (Mapillary image 111", "https://www.mapillary.com"):
            self.assertIn(s, page)

    def test_without_sections_the_manifest_is_unchanged(self):
        fx = _norway(Fixture(self.tmp))
        self.assertNotIn("level_sections", fx.build())

    def test_fail_closed(self):
        self.spec.write_bytes(self.spec.read_bytes() + b" ")                         # spec edited after the build
        self.code(lambda: A.sections_from_report(self.report, {"waterfront": self.spec}), "SECTION_SPEC_CHANGED")
        self.spec.write_bytes(json.dumps(spec_doc()).encode())
        self.code(lambda: A.sections_from_report(self.report, {"waterfront": self.tmp / "nope.json"}),
                  "SECTION_SPEC_MISSING")
        self.code(lambda: A.sections_from_report({}, {"waterfront": self.spec}), "SECTION_MISSING")
        bad = json.loads(json.dumps(self.report))
        bad["waterfront"]["attribution"].append("Somebody's photos, all rights reserved")
        self.code(lambda: self.build(bad), "SECTION_SOURCE_UNMAPPED")
        # a photo from an unstated source
        self.spec.write_bytes(json.dumps(spec_doc({"creator": "carol", "ref": "streetview:9"})).encode())
        r = json.loads(json.dumps(self.report))
        r["waterfront"]["spec_sha256"] = hashlib.sha256(self.spec.read_bytes()).hexdigest()
        self.code(lambda: self.build(r), "SECTION_UNREVIEWED")                      # unreviewed file first
        rules = json.loads(self.rules.read_text())
        rules["sections"]["waterfront"]["spec_sha256"].append("sha256:" + r["waterfront"]["spec_sha256"])
        self.rules.write_text(json.dumps(rules))
        self.code(lambda: self.build(r), "SECTION_SOURCE_UNMAPPED")
        self.spec.write_bytes(json.dumps(spec_doc()).encode())
        # WEB-5: plaza_paving is now reviewed (owner answer after WEB-4): an unreviewed file of it still fails closed;
        # a section without any table entry is SECTION_UNKNOWN as before
        held = {"plaza_paving": dict(self.report["waterfront"], style="o3e-plaza-paving@1")}
        self.code(lambda: _norway(Fixture(self.tmp)).build(
            sections=A.sections_from_report(held, {"plaza_paving": self.spec}), sections_path=self.rules),
            "SECTION_UNREVIEWED")
        unknown = {"street_imagery": dict(self.report["waterfront"], style="o3e-street-imagery@1")}
        self.code(lambda: _norway(Fixture(self.tmp)).build(
            sections=A.sections_from_report(unknown, {"street_imagery": self.spec}), sections_path=self.rules),
            "SECTION_UNKNOWN")

    def test_record_without_redistribution_blocks(self):
        reg = json.loads(Path(A.REGISTRY_PATH).read_text())
        for r in reg["records"]:
            if r["terms_id"] == "com.mapillary":
                r["permissions"]["redistribute_compiled"] = "NO"
        p = self.tmp / "registry.json"
        p.write_text(json.dumps(reg))
        # the fixture release pins its own registry snapshot; answer the section's record from a modified registry
        secs = A.sections_from_report(self.report, {"waterfront": self.spec})
        _, srules = A._load_sections(self.rules)
        from compiler.terms import TermsRegistry
        entries, _, blockers = A._sections(secs, srules, TermsRegistry.load(p))
        self.assertEqual([b["id"] for b in blockers], ["NOT_DISTRIBUTABLE_SECTION_WATERFRONT"])

    def test_reviewed_table_holds_pavilion_and_plaza(self):
        # WEB-5: the owner's answer after WEB-4 accepted pavilions.facts and plaza_paving (owner reference observations);
        # the WEB-4 hold is superseded (test_web5.OwnerSections.test_table_rules pins the new table)
        doc = json.loads(A.SECTIONS_PATH.read_text())
        self.assertIn("waterfront", doc["sections"])
        self.assertFalse(set(doc["held"]) & set(doc["sections"]))

    def test_real_waterfront_spec_is_the_reviewed_one(self):
        p = DATA / "derived/fells7_2026-12-09/waterfront.json"
        r = DATA / "web4/build_look/build_report.json"
        if not (p.is_file() and r.is_file()):
            self.skipTest("waterfront spec or web4 level not present")
        rep = json.loads(r.read_text())
        (s,) = A.sections_from_report(rep, {"waterfront": p})
        _, srules = A._load_sections(A.SECTIONS_PATH)
        self.assertIn(s["spec_sha256"], srules["waterfront"]["spec_sha256"])
        self.assertTrue(all(ref.startswith("mapillary:") for ref, _, _ in s["photos"]))


class InstrWriterDefaults(unittest.TestCase):
    def test_text_gate_refuses_denied_identifier_in_records(self):
        from compiler.instr import facade_file as F, records as R
        deny = privacy.Denylist(["way/424242"], [], [], 6347)
        ok = [{"type": b"IDS ", "payload": R.encode_records([["building", "osm", "way/1"]])}]
        F.text_gate(ok, deny)
        F.text_gate(ok, None)
        bad = [{"type": b"IDS ", "payload": R.encode_records([["building", "osm", "way/424242"]])}]
        with self.assertRaises(F.DeniedText):
            F.text_gate(bad, deny)

    def test_no_zone_means_no_private_building(self):
        import shapely
        from compiler.instr import facade_file as F
        fp = shapely.box(0, 0, 10, 10)
        self.assertFalse(F.private(fp, None))
        bs = [{"fid": "a"}]
        keep, held = F.select_public(bs, {"a": fp}, None)
        self.assertEqual((len(keep), held), (1, 0))
        self.assertTrue(F.private(fp, Zone(shapely.Point(5, 5).buffer(1))))     # opt-in zone still works


class RealSite(unittest.TestCase):
    """the default Fells site draws the house like any building: the WEB-1 zone scanner (opt-in) REFUSES it, the default
    scan passes. Reads the owner's pinned denylist through Zone.load (nothing from it is printed)."""

    def test_default_site_has_no_zone_treatment(self):
        site = DATA / "web4/site"
        deny = DATA / "private/denylist.json"
        rep = DATA / "web4/build_look/build_report.json"
        region = ROOT / "compiler/real/regions/fellspoint_place3_cv9r.json"
        if not (site.is_dir() and deny.is_file() and rep.is_file()):
            self.skipTest("web4 site or denylist not present")
        z, d = Zone.load(deny, json.loads(region.read_text()), json.loads(rep.read_text())["frame"])
        if z.empty:
            self.skipTest("denylist without geometry")
        st = scan.scan_site(site, Zone(None), d)
        self.assertGreater(st["tiles"], 0)
        with self.assertRaises(scan.ScanError):
            scan.scan_site(site, z, d)
        idx = json.loads(next(site.glob("tiles/*/*/index.json")).read_text())
        lib = json.loads(next(site.glob("tiles/*/*/materials.json")).read_text())
        self.assertFalse([m for m in lib if "~e" in m])                # no edge-fade variants
        self.assertGreaterEqual(len(idx["views"]), 3)


if __name__ == "__main__":
    unittest.main()
