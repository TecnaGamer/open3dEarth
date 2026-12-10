"""SRC-1: source-terms records for the MAPS-1 open sources, and the catalogue-record invariants.

Invariant: a terms record that registers a source (status REGISTERED or UNPROVEN) carries an exact licence name and
URL, a short quoted licence sentence with its page and access date, a class A-D and explicit permissions; nothing that
the record lists as UNPROVEN may be marked usable; UNPROVEN or class C/D records grant nothing and govern no source.
Fail-first: on the loader before SRC-1 every mutation below loads without error (no status, class or quote checks).
"""
from __future__ import annotations

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path

from compiler import terms as T
from compiler.observations import ProvenanceError

ROOT = Path(__file__).resolve().parents[2]
TMP = os.environ.get("O3E_TEST_TMP")
REG = json.loads(T.REGISTRY_PATH.read_bytes())
RULES = json.loads((ROOT / "compiler" / "terms" / "attribution.json").read_bytes())["records"]

EXPECTED = {"esa.worldcover": "B", "com.microsoft.global-ml-building-footprints": "B", "us.usda.naip-nd-2024": "A",
            "org.naturalearthdata": "A", "com.polyhaven": "A", "com.ambientcg": "A", "org.gebco.grid": "B",
            "org.wri-meta.chmv2": "B", "fi.helsinki.3d-mesh": "B", "com.foursquare.os-places": "B",
            "eu.copernicus.dem-glo30": "B", "eu.copernicus.dem-glo90": "B", "gov.nasa.nasadem-v001": "A",
            "gov.usgs.landsat": "A", "com.google.open-buildings": "B", "de.nrw.geobasis-open": "A",
            "com.mapillary": "B"}
LIABILITY = ("The organisations in charge of the Copernicus programme by law or by delegation do not incur any "
             "liability for any use of the Copernicus WorldDEM")
ART6A = ("© DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the "
         "European Union and ESA; all rights reserved.")


def _rec(doc, tid):
    got = [r for r in doc["records"] if r["terms_id"] == tid]
    assert len(got) == 1, tid
    return got[0]


class Records(unittest.TestCase):
    def test_registry_loads_and_every_record_has_a_status(self):
        reg = T.TermsRegistry.load()
        self.assertTrue(all(r["status"] in T.STATUSES for r in reg.records.values()))
        self.assertEqual(_rec(REG, "us.md.imap-imagery-2023")["status"], "EXCLUDED")

    def test_expected_sources_registered_once_with_class(self):
        for tid, cls in EXPECTED.items():
            r = _rec(REG, tid)
            with self.subTest(tid=tid):
                self.assertEqual((r["status"], r["licence_class"], r["accessed"]), ("REGISTERED", cls, "2026-12-09"))
                self.assertEqual(r["sources"], [])                     # registered, not yet used by an adapter
                self.assertTrue(r["licence_quote"]["text"] and r["licence_quote"]["url"].startswith("https://"))
                self.assertIn(f"{tid}@1", RULES)
                if cls == "B":
                    self.assertTrue(RULES[f"{tid}@1"]["mandatory"])
        self.assertEqual(sum("ambientcg" in r["terms_id"] for r in REG["records"]), 1)

    def test_copernicus_notices_pass_to_redistributees(self):
        for res in ("30", "90"):
            r = _rec(REG, f"eu.copernicus.dem-glo{res}")
            text = " ".join(r["required_notices"])
            with self.subTest(res=res):
                self.assertIn(ART6A, text)
                self.assertIn(LIABILITY, text)
                self.assertIn("6(e)", text)
                self.assertIn(LIABILITY, " ".join(RULES[f"eu.copernicus.dem-glo{res}@1"]["mandatory"]))

    def test_owner_decisions_recorded(self):
        m = _rec(REG, "com.mapillary")
        self.assertIn("s.12", m["decision"]["text"])
        self.assertEqual(m["permissions"]["derived_assets"], "NO")
        self.assertTrue(any("logo" in n for n in m["required_notices"]))
        osm = _rec(REG, "org.osm")
        self.assertIn("2026-12-09", osm["decision"]["text"])
        self.assertIn("pending", osm["decision"]["text"])
        self.assertIn("ODBL_PACKAGING_DESIGN", [u["id"] for u in RULES["org.osm@1"]["unresolved"]])


def _set(tid, path, value):
    def f(doc):
        r = _rec(doc, tid)
        for k in path[:-1]:
            r = r[k]
        if value is _DROP:
            r.pop(path[-1])
        else:
            r[path[-1]] = value
    return f


_DROP = object()


class FailClosed(unittest.TestCase):
    MUTATIONS = {
        "no status": _set("nl.bgt", ["status"], _DROP),
        "unknown status": _set("nl.bgt", ["status"], "OK"),
        "no licence quote": _set("esa.worldcover", ["licence_quote"], _DROP),
        "empty quote text": _set("esa.worldcover", ["licence_quote", "text"], ""),
        "quote without page": _set("esa.worldcover", ["licence_quote", "url"], "see report"),
        "quote without access date": _set("esa.worldcover", ["licence_quote", "accessed"], "today"),
        "no licence url": _set("org.gebco.grid", ["licence_url"], _DROP),
        "no licence name": _set("org.gebco.grid", ["licence_name"], ""),
        "no class": _set("com.polyhaven", ["licence_class"], _DROP),
        "bad class": _set("com.polyhaven", ["licence_class"], "A+"),
        "no access date": _set("com.polyhaven", ["accessed"], _DROP),
        "missing permission": _set("com.polyhaven", ["permissions"], {"offline_compile": "YES"}),
        "bad permission": _set("com.polyhaven", ["permissions", "derived_assets"], "MAYBE"),
        "usable while unproven": _set("com.mapillary", ["permissions", "derived_assets"], "YES_WITH_CONDITIONS"),
        "unproven blocks unknown permission": _set("com.mapillary", ["unproven"],
                                                   [{"item": "x", "blocks": ["sell"]}]),
        "unproven item without text": _set("org.gebco.grid", ["unproven"], [{"item": "", "blocks": []}]),
        "UNPROVEN status with a grant": _set("gov.usgs.landsat", ["status"], "UNPROVEN"),
        "registered class D": _set("com.ambientcg", ["licence_class"], "D"),
        "class B redistributes unconditionally": _set("esa.worldcover", ["permissions", "redistribute_compiled"], "YES"),
        "class B without attribution": _set("esa.worldcover", ["attribution"], ""),
        "class A with mandatory attribution": _set("gov.usgs.landsat", ["attribution_required"], True),
        "bad evidence label": _set("nl.bgt", ["evidence"], [{"ref": "x", "label": "VERIFIED"}]),
    }

    def _load(self, mutate):
        doc = copy.deepcopy(REG)
        mutate(doc)
        with tempfile.TemporaryDirectory(dir=TMP) as d:
            p = Path(d) / "registry.json"
            p.write_text(json.dumps(doc))
            return T.TermsRegistry.load(p)

    def test_unmodified_copy_loads(self):
        self.assertEqual(len(self._load(lambda d: None).records), len(REG["records"]))

    def test_each_invalid_record_fails(self):
        for name, mutate in self.MUTATIONS.items():
            with self.subTest(name=name), self.assertRaises(ProvenanceError):
                self._load(mutate)

    def test_unproven_record_grants_nothing_and_governs_no_source(self):
        def unproven(doc, prefixes):
            r = _rec(doc, "gov.usgs.landsat")
            r.update(status="UNPROVEN", source_prefixes=prefixes,
                     permissions=dict.fromkeys(T.PERMISSIONS, "UNPROVEN"))
        self.assertNotIn("gov.usgs.landsat.x", self._load(lambda d: unproven(d, [])).covering("gov.usgs.landsat.x"))
        with self.assertRaises(ProvenanceError):
            self._load(lambda d: unproven(d, ["gov.usgs.landsat."]))
        with self.assertRaises(ProvenanceError):          # class C cannot be marked usable either
            self._load(_set("com.polyhaven", ["licence_class"], "C"))


if __name__ == "__main__":
    unittest.main()
