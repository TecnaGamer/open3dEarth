"""ATTR-1 (compiler/DESIGN_ATTR1.md): attribution manifest from a release's provenance; synthetic releases only."""
import copy
import hashlib
import json
import os
import unittest
from pathlib import Path

from compiler import attribution as A
from compiler import canon
from compiler.terms import TermsRegistry
from compiler.tests.helpers import TmpCase, run_cli


def _h(b):
    return hashlib.sha256(b).hexdigest()


class Fixture:
    """A tiny but intact release + data root + region config, built by hand (no compile)."""

    def __init__(self, root: Path):
        self.root = root
        self.data = root / "data"
        self.reg = TermsRegistry.load()
        self.region = {"name": "attr_test", "inputs": {}}
        self.inputs = []
        self.derived = {}
        self.obs = []
        self.config = {"terms_registry": self.reg.digest, "coordinate_conversion": {"version": "x@1"}}
        self.extra_products = {}

    def sidecar(self, rel, **fields):
        p = self.data / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        payload = ("payload " + rel).encode()
        p.write_bytes(payload)
        sc = {"sha256": _h(payload), "licence_id": "CC-BY-4.0", "attribution": "someone",
              "source_urls_or_queries": ["https://example.org/" + rel], "source_version": "v1",
              "retrieval_time_utc": "2026-12-03T00:00:00Z"}
        sc.update(fields)
        sc = {k: v for k, v in sc.items() if v is not None}
        p.with_name(p.name + ".provenance.json").write_bytes(json.dumps(sc).encode())
        return p

    def add(self, name, source_id, derived=None, observed=True, terms=None, rel=None, **fields):
        rel = rel or f"raw/{name}/f.bin"
        p = self.sidecar(rel, **fields)
        side = p.with_name(p.name + ".provenance.json").read_bytes()
        sc = json.loads(side)
        entry = {"name": name, "source_id": source_id, "digest": "sha256:" + sc["sha256"], "size": p.stat().st_size,
                 "licence_id": sc.get("licence_id", ""), "sidecar": "sha256:" + _h(side), "provenance": "sha256:0"}
        spec = {"path": rel, "source_id": source_id}
        if derived:
            self.derived.setdefault(derived, []).append(entry)
            self.region.setdefault("derived_products", {}).setdefault(derived, {}).setdefault("inputs", {})[name] = spec
        else:
            self.inputs.append(entry)
            self.region["inputs"][name] = spec
        if observed:
            self.observe(source_id, terms or self.reg.terms_for_source(source_id))

    def observe(self, source_id, terms, **fields):
        prov = {"source_id": source_id, "source_version": "v1", "attribution": "a", "terms": list(terms)}
        prov.update(fields)
        self.obs.append({"observations": [{"provenance": prov}]})

    def write(self, name="rel"):
        rel = self.root / name
        rel.mkdir(exist_ok=True)
        products = {"provenance.json": json.dumps({"features": self.obs, "relations": []}).encode()}
        products.update(self.extra_products)
        cfg = copy.deepcopy(self.config)
        if self.derived:
            cfg["derived_products"] = {k: {"inputs": v} for k, v in self.derived.items()}
            for k in self.derived:
                fn = {"markings": "markings.json", "bridge_records": "bridges.json"}[k]
                products.setdefault(fn, b'{"markings":[]}')
        used = sorted({t for o in self.obs for t in o["observations"][0]["provenance"]["terms"]})
        for n, b in products.items():
            (rel / n).write_bytes(b)
        man = {"region": self.region["name"], "inputs": self.inputs, "config": cfg, "terms": {"terms_used": used},
               "products": {n: {"digest": canon.digest_bytes(b), "size": len(b)} for n, b in products.items()}}
        (rel / "manifest.json").write_bytes(json.dumps(man).encode())
        rp = self.root / "region.json"
        rp.write_bytes(json.dumps(self.region).encode())
        return rel, rp

    def build(self, **kw):
        rel, rp = self.write()
        return A.build(rel, rp, self.data, **kw)


def _norway(fx):
    fx.add("dtm", "no.hoydedata.dtm1", licence_id="CC-BY-4.0")
    fx.add("nvdb_bru", "no.nvdb.bru", licence_id="NLOD-2.0", attribution="Contains data from NVDB, Statens vegvesen (NLOD 2.0)")
    fx.add("osm", "org.osm.overpass", licence_id="ODbL-1.0", attribution="(c) OpenStreetMap contributors")
    return fx


class Content(TmpCase):
    def test_mandatory_strings_unresolved_and_blocked(self):
        doc = _norway(Fixture(self.tmp)).build()
        att = doc["mandatory_attribution"]
        self.assertIn("©Kartverket", att)
        self.assertIn("Contains data from NVDB, Statens vegvesen (NLOD 2.0)", att)
        self.assertTrue(any("OpenStreetMap contributors" in s for s in att))
        self.assertEqual(doc["distribution_status"], "BLOCKED")
        ids = {u["id"] for u in doc["unresolved"]}
        self.assertTrue({"NVDB_NLOD_VERSION", "ODBL_4_6_OFFER", "HOYDEDATA_WCS_LICENCE"} <= ids, ids)
        by = {s["name"]: s for s in doc["sources"]}
        nv = by["nvdb_bru"]["licences"][0]
        self.assertEqual((nv["status"], nv["candidates"]), ("UNRESOLVED", ["NLOD-1.0", "NLOD-2.0"]))
        self.assertEqual(by["dtm"]["urls"], ["https://example.org/raw/dtm/f.bin"])
        self.assertEqual(by["dtm"]["version"], "v1")

    def test_derived_only_source_is_listed(self):
        fx = Fixture(self.tmp)
        fx.add("dtm", "no.hoydedata.dtm1")
        fx.add("osm_lanes", "org.osm.overpass", derived="markings", observed=False, licence_id="ODbL-1.0")
        doc = fx.build()
        self.assertIn("org.osm@1", doc["terms_used"])
        self.assertTrue(any("OpenStreetMap" in s for s in doc["mandatory_attribution"]))

    def test_upstream_of_derived_observation(self):
        fx = Fixture(self.tmp)
        dtm = fx.sidecar("raw/up/dtm.tif", attribution="upstream credit")
        laz = fx.sidecar("cache/dl/t.LAZ", licence_id="CC0-1.0 AND CC-BY-4.0", url="https://example.org/t.LAZ",
                         source_urls_or_queries=None)
        fx.add("veg_obs", "nl.ahn4.canopy", licence_id="CC0-1.0 AND CC-BY-4.0", source_urls_or_queries=None,
               producer="canopy@2", inputs={"dtm": {"path": "raw/up/dtm.tif", "sha256": _h(dtm.read_bytes())},
                                            "tiles": [{"laz": str(laz), "sha256": _h(laz.read_bytes())}]})
        # upstream CC BY is carried by the derived record (CC0 AND CC BY)
        doc = fx.build()
        up = doc["sources"][0]["upstream"]
        self.assertEqual(sorted(u["urls"][0] for u in up),
                         ["https://example.org/raw/up/dtm.tif", "https://example.org/t.LAZ"])
        self.assertIn("upstream credit", doc["mandatory_attribution"])
        self.assertTrue(any("GeoTiles" in s for s in doc["mandatory_attribution"]))
        self.assertNotIn(str(self.tmp), json.dumps(doc))

    def test_grid_attribution(self):
        fx = Fixture(self.tmp)
        fx.add("osm", "org.osm.overpass", licence_id="ODbL-1.0")
        fx.config["coordinate_conversion"]["grids"] = [{"name": "g.tif", "sha256": "00", "licence_id": "CC-BY-4.0",
                                                        "producer": "Kartverket", "url": "https://cdn.proj.org/g.tif",
                                                        "version": "1"}]
        doc = fx.build()
        self.assertIn("g.tif: Kartverket (CC-BY-4.0)", doc["mandatory_attribution"])
        self.assertIn("©Kartverket", doc["mandatory_attribution"])

    def test_imagery_measurement_flagged(self):
        fx = Fixture(self.tmp)
        fx.add("osm_lanes", "org.osm.overpass", derived="markings", observed=False, licence_id="ODbL-1.0")
        fx.add("w", "nl.bgt.wegdeel", licence_id="CC0-1.0")
        fx.extra_products["markings.json"] = b'{"markings":[{"evidence":{"pattern":"MEASURED/MEASURED-ONE-ROAD"}}]}'
        self.assertIn("PDOK_ORTHO_MEASUREMENT", {u["id"] for u in fx.build()["unresolved"]})

    def test_outputs_deterministic_and_release_untouched(self):
        fx = _norway(Fixture(self.tmp))
        rel, rp = fx.write()
        before = {p.name: p.read_bytes() for p in rel.iterdir()}
        A.write(rel, rp, fx.data, self.tmp / "o1")
        A.write(rel, rp, fx.data, self.tmp / "o2")
        for n in (A.MANIFEST_NAME, A.TEXT_NAME):
            self.assertEqual((self.tmp / "o1" / n).read_bytes(), (self.tmp / "o2" / n).read_bytes())
        self.assertEqual(before, {p.name: p.read_bytes() for p in rel.iterdir()})
        doc = json.loads((self.tmp / "o1" / A.MANIFEST_NAME).read_bytes())
        txt = (self.tmp / "o1" / A.TEXT_NAME).read_bytes()
        self.assertEqual(doc["text_digest"], canon.digest_bytes(txt))
        self.assertEqual(doc["release_manifest"], canon.digest_bytes(before["manifest.json"]))
        self.assertIn("BLOCKED", txt.decode())
        self.assertIn("©Kartverket", txt.decode())


class FailClosed(TmpCase):
    def code(self, fx, code, **kw):
        with self.assertRaises(A.AttributionError) as e:
            fx.build(**kw)
        self.assertTrue(str(e.exception).startswith(code), str(e.exception))

    def test_sidecar_lacks_licence(self):
        fx = Fixture(self.tmp)
        fx.add("dtm", "no.hoydedata.dtm1", licence_id=None)
        self.code(fx, "SIDECAR_INCOMPLETE")

    def test_sidecar_lacks_url(self):
        fx = Fixture(self.tmp)
        fx.add("dtm", "no.hoydedata.dtm1", source_urls_or_queries=None)
        self.code(fx, "SOURCE_URL_MISSING")

    def test_unverified_licence_label(self):
        fx = Fixture(self.tmp)
        fx.add("dtm", "no.hoydedata.dtm1", licence_id="UNVERIFIED (maybe CC0)")
        self.code(fx, "LICENCE_MISMATCH")

    def test_unknown_source(self):
        fx = Fixture(self.tmp)
        fx.add("x", "xx.unknown", observed=False)
        self.code(fx, "UNKNOWN_TERMS")

    def test_changed_sidecar(self):
        fx = _norway(Fixture(self.tmp))
        side = fx.data / "raw/dtm/f.bin.provenance.json"
        side.write_bytes(side.read_bytes() + b" ")
        self.code(fx, "SIDECAR_CHANGED")

    def test_missing_sidecar(self):
        fx = _norway(Fixture(self.tmp))
        (fx.data / "raw/dtm/f.bin.provenance.json").unlink()
        self.code(fx, "SIDECAR_MISSING")

    def test_registry_mismatch(self):
        fx = _norway(Fixture(self.tmp))
        fx.config["terms_registry"] = "sha256:" + "0" * 64
        self.code(fx, "TERMS_REGISTRY_MISMATCH")

    def test_no_rule_and_empty_mandatory(self):
        rules = json.loads(A.RULES_PATH.read_bytes())
        for mutate, code in ((lambda r: r["records"].pop("org.osm@1"), "NO_ATTRIBUTION_RULE"),
                             (lambda r: r["records"]["nl.3dbag@1"].update(mandatory=[]), "NO_MANDATORY_ATTRIBUTION")):
            r = copy.deepcopy(rules)
            mutate(r)
            p = self.tmp / "rules.json"
            p.write_text(json.dumps(r))
            fx = Fixture(self.tmp)
            fx.add("osm", "org.osm.overpass", licence_id="ODbL-1.0")
            fx.add("bag", "nl.3dbag.pand")
            self.code(fx, code, rules_path=p)

    def test_provenance_terms_without_source(self):
        fx = _norway(Fixture(self.tmp))
        fx.observe("o3e.derived", ["nl.3dbag@1"])
        self.code(fx, "NO_SOURCE_FOR_TERMS")

    def test_provenance_undeclared_source(self):
        fx = _norway(Fixture(self.tmp))
        fx.observe("no.nvdb.other", ["no.nvdb@1"])
        self.code(fx, "UNDECLARED_SOURCE")

    def test_ahn5_under_ahn4_record(self):
        fx = Fixture(self.tmp)
        fx.add("dtm", "nl.ahn4.dtm05", licence_id="CC0-1.0", source_version="AHN5 current service")
        self.code(fx, "AHN5_ATTRIBUTION")

    def test_ahn5_rule_is_mandatory_when_registered(self):
        rules = json.loads(A.RULES_PATH.read_bytes())["records"]["nl.ahn5@1"]
        self.assertTrue(rules["mandatory"] and "AHN5" in rules["mandatory"][0])

    def test_upstream_licence_not_carried(self):
        fx = Fixture(self.tmp)
        up = fx.sidecar("raw/up/x.json", licence_id="ODbL-1.0")
        fx.add("veg_obs", "no.hoydedata.canopy", source_urls_or_queries=None,
               inputs={"x": {"path": "raw/up/x.json", "sha256": _h(up.read_bytes())}})
        self.code(fx, "UPSTREAM_LICENCE_NOT_CARRIED")

    def test_upstream_without_sidecar(self):
        fx = Fixture(self.tmp)
        fx.add("veg_obs", "no.hoydedata.canopy", source_urls_or_queries=None,
               inputs={"x": {"path": "raw/up/none.json", "sha256": "00"}})
        self.code(fx, "SIDECAR_MISSING")

    def test_free_text_licence_needs_pinned_review(self):
        fx = Fixture(self.tmp)
        up = fx.sidecar("raw/up/t.laz", licence_id=None, licence="points CC0; tiling CC BY")
        fx.add("veg_obs", "nl.ahn4.canopy", licence_id="CC0-1.0 AND CC-BY-4.0", source_urls_or_queries=None,
               inputs={"t": {"path": "raw/up/t.laz", "sha256": _h(up.read_bytes())}})
        self.code(fx, "SIDECAR_INCOMPLETE")
        rules = json.loads(A.RULES_PATH.read_bytes())
        m = {"payload_sha256": _h(up.read_bytes()), "licence_text_sha256": _h(b"points CC0; tiling CC BY"),
             "licence_id": "CC0-1.0 AND CC-BY-4.0"}
        p = self.tmp / "rules.json"
        for bad in ("licence_text_sha256", "payload_sha256"):
            p.write_text(json.dumps(dict(rules, reviewed_labels=[dict(m, **{bad: "0"})])))
            self.code(fx, "SIDECAR_INCOMPLETE", rules_path=p)
        p.write_text(json.dumps(dict(rules, reviewed_labels=[m])))
        self.assertEqual(fx.build(rules_path=p)["sources"][0]["upstream"][0]["licence_id_source"], "REVIEWED_MAPPING")

    def test_grid_without_licence(self):
        fx = _norway(Fixture(self.tmp))
        fx.config["coordinate_conversion"]["grids"] = [{"name": "g.tif", "sha256": "00"}]
        self.code(fx, "GRID_INCOMPLETE")

    def test_tampered_release(self):
        fx = _norway(Fixture(self.tmp))
        rel, rp = fx.write()
        (rel / "provenance.json").write_bytes(b"{}")
        with self.assertRaisesRegex(A.AttributionError, "RELEASE_NOT_INTACT"):
            A.build(rel, rp, fx.data)

    def test_failure_removes_stale_output_and_refuses_release_dir(self):
        fx = _norway(Fixture(self.tmp))
        rel, rp = fx.write()
        out = self.tmp / "o"
        A.write(rel, rp, fx.data, out)
        (fx.data / "raw/dtm/f.bin.provenance.json").unlink()
        with self.assertRaises(A.AttributionError):
            A.write(rel, rp, fx.data, out)
        self.assertEqual(os.listdir(out), [])
        with self.assertRaisesRegex(A.AttributionError, "OUTPUT_INSIDE_RELEASE"):
            A.write(rel, rp, fx.data, rel)

    def test_cli(self):
        fx = _norway(Fixture(self.tmp))
        rel, rp = fx.write()
        args = ("attribution", "--release", rel, "--region", rp, "--data-root", fx.data, "--out", self.tmp / "o")
        code, out = run_cli(*args, check=0)
        self.assertEqual((out["status"], out["distribution_status"]), ("OK", "BLOCKED"))
        (fx.data / "raw/dtm/f.bin.provenance.json").unlink()
        code, out = run_cli(*args, check=2)
        self.assertEqual(out["error"], "AttributionError")


if __name__ == "__main__":
    unittest.main()
