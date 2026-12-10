"""ATTR-2 (compiler/DESIGN_ATTR2.md): registry-driven licences and notices; releases pinned to the terms records
they use, not to the whole registry file.

Invariants under test:
  * every licence id in the output resolves from the governing terms record (name, URL) or a standard SPDX id;
    anything else fails closed (LICENCE_UNKNOWN);
  * a record's required notices (Copernicus Art. 6 incl. the 6(e) flow-down, Mapillary s.11 logo + link) reach the
    NOTICE of every release that uses the record;
  * class A records (CC0 material sets) are courtesy credit only;
  * a release built with an older registry stays valid when only records it does not use changed; a change to a
    record it uses, or to which record covers one of its sources, fails (TERMS_RECORD_CHANGED).
Fail-first: on the ATTR-1 code the snapshot, notice, CC0-asset and new-licence tests fail (TERMS_REGISTRY_MISMATCH,
LICENCE_UNKNOWN, missing keys or arguments).
"""
import copy
import hashlib
import json
import unittest
from pathlib import Path
from unittest import mock

from compiler import attribution as A
from compiler import canon
from compiler.terms import REGISTRY_PATH, TermsRegistry
from compiler.tests.helpers import TmpCase, run_cli
from compiler.tests.test_attr1 import Fixture, _norway

REAL_LOAD = TermsRegistry.load.__func__
REG = json.loads(REGISTRY_PATH.read_bytes())
SNAPSHOTS = REGISTRY_PATH.parent / "snapshots"


def _rec(doc, tid):
    got = [r for r in doc["records"] if r["terms_id"] == tid]
    assert len(got) == 1, tid
    return got[0]


def _unrelated():
    r = copy.deepcopy(_rec(REG, "com.polyhaven"))
    r.update(terms_id="com.example-unrelated", source_prefixes=["com.example-unrelated."])
    return r


class Base(TmpCase):
    def registry(self, mutate):
        """Write a mutated copy of the current registry; return (path, digest)."""
        doc = copy.deepcopy(REG)
        mutate(doc)
        p = self.tmp / "registry.json"
        p.write_bytes(json.dumps(doc, ensure_ascii=False, indent=1).encode())
        return p, canon.digest_bytes(p.read_bytes())

    def using(self, path):
        return mock.patch.object(TermsRegistry, "load", classmethod(lambda cls, p=None: REAL_LOAD(cls, path)))

    def code(self, fn, code):
        with self.assertRaises(A.AttributionError) as e:
            fn()
        self.assertTrue(str(e.exception).startswith(code), str(e.exception))


class Pinning(Base):
    """The release pins the current registry digest (Fixture default); the registry then changes."""

    def test_unrelated_record_keeps_release_valid(self):
        fx = _norway(Fixture(self.tmp))
        p, d = self.registry(lambda doc: doc["records"].append(_unrelated()))
        with self.using(p):
            doc = fx.build()
        self.assertEqual(doc["terms_registry"], d)
        self.assertEqual(doc["release_terms_registry"], fx.reg.digest)
        self.assertEqual(set(doc["terms_records"]), set(doc["terms_used"]))

    def test_unrelated_record_edit_keeps_release_valid(self):
        fx = _norway(Fixture(self.tmp))
        p, _ = self.registry(lambda doc: _rec(doc, "com.mapillary").update(scope="changed"))
        with self.using(p):
            fx.build()

    def test_edit_of_used_record_fails(self):
        fx = _norway(Fixture(self.tmp))
        for mutate in (lambda doc: _rec(doc, "org.osm").update(attribution="(c) someone else"),
                       lambda doc: _rec(doc, "no.nvdb").update(licence_url="https://example.org/other"),
                       lambda doc: _rec(doc, "no.hoydedata").update(version=2)):
            p, _ = self.registry(mutate)
            with self.using(p):
                self.code(fx.build, "TERMS_RECORD_CHANGED")

    def test_new_record_covering_a_used_source_fails(self):
        fx = _norway(Fixture(self.tmp))
        rec = dict(_unrelated(), terms_id="org.osm.other", source_prefixes=["org.osm.over"])
        p, _ = self.registry(lambda doc: doc["records"].append(rec))
        with self.using(p):
            self.code(fx.build, "TERMS_RECORD_CHANGED")

    def test_new_label_mapping_for_an_upstream_label_fails(self):
        fx = Fixture(self.tmp)
        up = fx.sidecar("raw/up/x.json", licence_id="CC0-1.0")
        fx.add("veg_obs", "no.hoydedata.canopy", source_urls_or_queries=None,
               inputs={"x": {"path": "raw/up/x.json", "sha256": hashlib.sha256(up.read_bytes()).hexdigest()}})
        fx.build()
        rec = dict(_unrelated(), licence_id="PDM-1.0", sidecar_licence_ids=["CC0-1.0"])
        p, _ = self.registry(lambda doc: doc["records"].insert(0, rec))
        with self.using(p):
            self.code(fx.build, "TERMS_RECORD_CHANGED")

    def test_no_snapshot_or_corrupt_snapshot_fails(self):
        fx = _norway(Fixture(self.tmp))
        fx.config["terms_registry"] = "sha256:" + "0" * 64
        self.code(fx.build, "TERMS_REGISTRY_MISMATCH")
        snaps = self.tmp / "snaps"
        snaps.mkdir()
        (snaps / ("0" * 64 + ".json")).write_bytes(REGISTRY_PATH.read_bytes())
        self.code(lambda: fx.build(snapshot_dir=snaps), "TERMS_SNAPSHOT_CORRUPT")

    def test_current_registry_is_snapshotted_and_snapshots_are_intact(self):
        cur = canon.digest_bytes(REGISTRY_PATH.read_bytes())
        self.assertTrue((SNAPSHOTS / (canon.hex_of(cur) + ".json")).is_file(),
                        "registry.json changed: copy it to compiler/terms/snapshots/<sha256>.json")
        for f in SNAPSHOTS.glob("*.json"):
            self.assertEqual(hashlib.sha256(f.read_bytes()).hexdigest() + ".json", f.name)


class Licences(Base):
    def own(self, mutate):
        """A release pinned to a mutated registry (no snapshot needed: pinned == current)."""
        p, d = self.registry(mutate)
        fx = Fixture(self.tmp)
        fx.config["terms_registry"] = d
        return p, fx

    def test_every_usable_record_produces_a_notice(self):
        for r in REG["records"]:
            if r["status"] not in ("IN_USE", "REGISTERED") or r.get("products") or r["synthetic"]:
                continue
            sid = (r["sources"] or [p + "x" for p in r["source_prefixes"]])[0]
            with self.subTest(r["terms_id"]):
                (self.tmp / r["terms_id"]).mkdir()
                fx = Fixture(self.tmp / r["terms_id"])
                fx.add("in", sid, licence_id=r["licence_id"], attribution="sidecar credit")
                doc = fx.build()
                t = doc["terms"][f"{r['terms_id']}@{r['version']}"]
                for lic in t["licences"]:
                    self.assertTrue(lic["name"] and lic["url"].startswith("https://"), lic)
                if r.get("licence_name"):
                    self.assertEqual(t["licences"][0]["name"], r["licence_name"])
                if r.get("licence_url") and " | " not in r["licence_url"]:
                    self.assertEqual(t["licences"][0]["url"], r["licence_url"])
                self.assertEqual(t["required_notices"], r.get("required_notices") or [])
                txt = A.render_text(doc).decode()
                for n in r.get("required_notices") or []:
                    self.assertIn(n, txt)
                if r.get("licence_class") == "A":
                    self.assertNotIn(r["attribution"], doc["mandatory_attribution"])

    def test_record_ids_unknown_fail_closed(self):
        for mutate in (lambda doc: _rec(doc, "no.nvdb").update(licence_id="NLOD-9.9"),
                       lambda doc: _rec(doc, "no.nvdb").update(licence_id="LicenseRef-Nope", licence_url="none"),
                       lambda doc: _rec(doc, "no.nvdb").pop("licence_url")
                       and _rec(doc, "no.nvdb").update(licence_id="LicenseRef-Nope")):
            p, fx = self.own(mutate)
            lic = _rec(json.loads(p.read_bytes()), "no.nvdb")["licence_id"]
            fx.add("nvdb", "no.nvdb.bru", licence_id=lic)
            with self.using(p):
                self.code(fx.build, "LICENCE_UNKNOWN")

    def test_upstream_and_grid_ids_unknown_fail_closed(self):
        fx = Fixture(self.tmp)
        up = fx.sidecar("raw/up/x.json", licence_id="LicenseRef-Not-Carried")
        fx.add("veg_obs", "no.hoydedata.canopy", source_urls_or_queries=None,
               inputs={"x": {"path": "raw/up/x.json", "sha256": hashlib.sha256(up.read_bytes()).hexdigest()}})
        self.code(fx.build, "LICENCE_UNKNOWN")
        (self.tmp / "g").mkdir()
        fx = _norway(Fixture(self.tmp / "g"))
        fx.config["coordinate_conversion"]["grids"] = [{"name": "g.tif", "sha256": "00", "licence_id": "LicenseRef-X",
                                                        "producer": "P", "url": "https://x.org/g.tif", "version": "1"}]
        self.code(fx.build, "LICENCE_UNKNOWN")

    def test_upstream_input_named_laz_and_carrier_licenceref(self):
        """PLACE-2/KERB-1 sidecars name their input "laz" ({"laz": {"path", "sha256"}}); the USGS LicenseRef upstream
        label is known through the carrying record. ATTR-1 read the outer dict as a leaf (UPSTREAM_UNBOUND)."""
        rec = _rec(REG, "us.usgs.3dep-kerb")
        p, fx = self.own(lambda doc: _rec(doc, "us.usgs.3dep-kerb").pop("products"))
        up = fx.sidecar("raw/up/t.laz", licence_id=rec["licence_id"], attribution="U.S. Geological Survey")
        fx.add("kerb_obs", "us.usgs.3dep.kerb_obs", licence_id=rec["licence_id"], source_urls_or_queries=None,
               inputs={"laz": {"path": str(up), "sha256": hashlib.sha256(up.read_bytes()).hexdigest()}})
        with self.using(p):
            doc = fx.build()
        self.assertIn("U.S. Geological Survey", doc["courtesy_attribution"])      # attribution_required false
        self.assertIn(rec["attribution"], doc["courtesy_attribution"])
        self.assertTrue(any("not approved or endorsed by the USGS" in s for s in doc["mandatory_attribution"]))
        self.assertEqual(doc["terms"]["us.usgs.3dep-kerb@1"]["licences"][0]["url"], rec["licence_url"])

    def test_noaa_grid_is_known_and_courtesy(self):
        fx = _norway(Fixture(self.tmp))
        fx.config["coordinate_conversion"]["grids"] = [{
            "name": "us_noaa_g2018u0.tif", "sha256": "00", "licence_id": "LicenseRef-US-NOAA-PD",
            "producer": "NOAA NGS (via PROJ-data)", "url": "https://cdn.proj.org/us_noaa_g2018u0.tif", "version": "1"}]
        doc = fx.build()
        line = "us_noaa_g2018u0.tif: NOAA NGS (via PROJ-data) (LicenseRef-US-NOAA-PD)"
        self.assertIn(line, doc["courtesy_attribution"])
        self.assertEqual(doc["transformation_grids"][0]["licences"][0]["url"], "https://cdn.proj.org/us_noaa_README.txt")

    def test_copernicus_notices_and_flow_down(self):
        fx = Fixture(self.tmp)
        fx.add("dem", "eu.copernicus.dem-glo30.tile", licence_id="LicenseRef-Copernicus-DEM-GLO-30")
        doc = fx.build()
        rec = _rec(REG, "eu.copernicus.dem-glo30")
        t = doc["terms"]["eu.copernicus.dem-glo30@1"]
        self.assertEqual(t["licences"][0]["name"], rec["licence_name"])
        self.assertEqual(t["licences"][0]["url"], rec["licence_url"])
        notices = [n["text"] for n in doc["required_notices"]]
        self.assertTrue(any(n.startswith("Art. 6(e) flow-down") for n in notices), notices)
        self.assertTrue(any("do not incur any liability" in n for n in notices))
        self.assertIn(rec["attribution"], doc["mandatory_attribution"])
        self.assertFalse(set(notices) & set(doc["mandatory_attribution"]))          # listed once, as notices
        self.assertIn("EU_COPERNICUS_DEM_GLO30_OWNER_DECISION_1", {u["id"] for u in doc["unresolved"]})
        txt = A.render_text(doc).decode()
        self.assertIn("Art. 6(e) flow-down", txt)
        self.assertIn(rec["licence_url"], txt)
        self.assertIn(doc["modification_notice"], txt)

    def test_mapillary_facts_carry_section_11_logo_and_link(self):
        fx = Fixture(self.tmp)
        fx.add("photo_facts", "com.mapillary.photo_facts", licence_id="CC-BY-SA-4.0",
               attribution="Mapillary contributors (creator per fact)")
        doc = fx.build()
        notices = [n["text"] for n in doc["required_notices"] if n["terms"] == "com.mapillary@1"]
        s11 = [n for n in notices if "Mapillary logo" in n and "(Terms s.11)" in n]
        self.assertEqual(len(s11), 1, notices)
        self.assertIn("https://www.mapillary.com", doc["terms"]["com.mapillary@1"]["links"])
        self.assertIn("Mapillary contributors, CC BY-SA 4.0 (creator recorded per fact)", doc["mandatory_attribution"])
        txt = A.render_text(doc).decode()
        self.assertIn(s11[0], txt)
        self.assertIn("https://www.mapillary.com", txt)

    def test_excluded_record_refused(self):
        fx = Fixture(self.tmp)
        fx.add("ortho", "us.md.imap.ortho_2023_3in", licence_id="LicenseRef-MD-iMAP-2023-Vendor-Restricted")
        self.code(fx.build, "TERMS_NOT_USABLE")


class Assets(Base):
    SETS = {"brick_red": {"licence": "CC0-1.0", "source": "https://ambientcg.com/a/Bricks076", "asset_id": "Bricks076"},
            "plaster": {"licence": "CC0-1.0", "source": "https://polyhaven.com/a/plaster_wall", "asset_id": "plaster_wall"}}

    def test_cc0_material_sets_are_courtesy(self):
        fx = _norway(Fixture(self.tmp))
        doc = fx.build(texture_sets=self.SETS)
        self.assertTrue({"com.ambientcg@1", "com.polyhaven@1"} <= set(doc["terms_used"]))
        c = doc["courtesy_attribution"]
        line = ("Created using Bricks076 from ambientCG.com, licensed under the Creative Commons CC0 1.0 Universal "
                "License.")
        self.assertIn(line, c)
        self.assertIn("Poly Haven (polyhaven.com), CC0", c)
        m = " ".join(doc["mandatory_attribution"])
        self.assertNotIn("ambientCG", m)
        self.assertNotIn("Poly Haven", m)
        self.assertFalse([n for n in doc["required_notices"] if n["terms"] in ("com.ambientcg@1", "com.polyhaven@1")])
        self.assertNotIn("<asset name>", json.dumps(doc))
        self.assertEqual(sorted((a["source_id"], a["terms"]) for a in doc["assets"]),
                         [("com.ambientcg.Bricks076", "com.ambientcg@1"), ("com.polyhaven.plaster_wall", "com.polyhaven@1")])
        txt = A.render_text(doc).decode()
        self.assertIn(line, txt)

    def test_asset_fail_closed(self):
        fx = _norway(Fixture(self.tmp))
        for sets, code in (({"x": dict(self.SETS["brick_red"], source="https://example.org/a/X")}, "ASSET_UNKNOWN"),
                           ({"x": dict(self.SETS["brick_red"], licence="CC-BY-4.0")}, "LICENCE_MISMATCH"),
                           ({"x": dict(self.SETS["brick_red"], asset_id="")}, "ASSET_INCOMPLETE")):
            self.code(lambda: fx.build(texture_sets=sets), code)

    def test_cli_build_report(self):
        fx = _norway(Fixture(self.tmp))
        rel, rp = fx.write()
        rep = self.tmp / "build_report.json"
        rep.write_text(json.dumps({"texture_sets_used": self.SETS}))
        args = ("attribution", "--release", rel, "--region", rp, "--data-root", fx.data, "--out", self.tmp / "o",
                "--build-report", rep)
        run_cli(*args, check=0)
        doc = json.loads((self.tmp / "o" / A.MANIFEST_NAME).read_bytes())
        self.assertIn("com.ambientcg@1", doc["terms_used"])


if __name__ == "__main__":
    unittest.main()
