"""FACT-1: Maryland iMAP CAMA facts as OPEN observation facts (tools/beamng/place_evidence.py; handoffs/FACT-1-1.md).

Fail-first: on the code before FACT-1 the CAMA functions and the us.md.imap-cama@1 terms record do not exist (import /
lookup errors), and the old md_parcels facts load as PRIVATE (dropped by --facade-observations-open-only).
Fixtures are synthetic squares in local metres (identity CRS transform); no place data.
"""
import copy
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

import shapely

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "beamng")]
import place_evidence as PE  # noqa: E402
from beamng import facade as FA  # noqa: E402

TMP = os.environ.get("O3E_TEST_TMP")


def ident(x, y):
    return x, y


def sq(x0, y0, w=6.0, d=10.0):
    return shapely.box(x0, y0, x0 + w, y0 + d)


def pt(oid, x, y, acct, **at):
    a = {"OBJECTID": oid, "ACCTID": acct, "SDATDATE": "2026AUG", "DESCBLDG": "DWEL Center Unit"}
    a.update(at)
    return {"geometry": {"x": x, "y": y}, "attributes": a}


def cama(oid, acct, **at):
    a = {"OBJECTID": oid, "ACCTID": acct, "CAMADATE": "2026AUG"}
    a.update(at)
    return a


class CamaFacts(unittest.TestCase):
    def setUp(self):
        self.keys = ["way/1", "way/2", "way/3", "way/4"]
        self.geoms = [sq(0, 0), sq(6, 0), sq(12, 0), sq(18, 0)]
        self.pts = [
            pt(1, 3, 5, "A", BLDG_STORY=3, DESCSTYL="STRY 2 Story With Basement", DESCCNST="CNST Brick"),
            pt(2, 9, 5, "B", BLDG_STORY=0, DESCSTYL="STRY 2.5 Story With Basement", DESCCNST="CNST Siding"),
            pt(3, 15, 5, "C", DESCCIUSE="Retail Store", DESCBLDG="Commercial"),
            pt(4, 21, 3, "D", DESCSTYL="STRY 2 1/2 Story No Basement", DESCCNST="CNST Stucco"),
            pt(5, 21, 7, "E", DESCSTYL="STRY 3 Story No Basement", DESCCNST="CNST Stucco"),
            pt(6, 21, 5, "F", DESCBLDG="DWEL Parking Space", BLDG_STORY=9)]
        self.cb = {"C": [cama(10, "C", BL_DSCSTYL="4 Story", BL_DSCCLSS="Masonry")]}

    def run_(self, excluded=(), validated=("floors",)):
        return PE.cama_facts(self.keys, self.geoms, self.pts, self.cb, ident, excluded, validated)

    def test_rules(self):
        cf = self.run_()
        a, b, c, d = (cf[k] for k in self.keys)
        self.assertEqual(a["floors"]["value"], 3)                          # BLDG_STORY wins over the style text
        self.assertEqual(a["floors"]["method"], "BLDG_STORY")
        self.assertEqual(a["wall"]["value"], {"material": "brick"})
        self.assertIs(a["basement"]["value"], True)
        self.assertNotIn("half_storey", a)
        self.assertEqual(b["floors"]["value"], 2)                          # 2.5 -> 2 wall storeys + half storey
        self.assertIs(b["half_storey"]["value"], True)
        self.assertEqual(b["wall_class"]["value"], "frame")                # no palette entry: unapplied class
        self.assertNotIn("wall", b)
        self.assertEqual(c["floors"]["value"], 4)                          # CAMA building style text
        self.assertIn("md_cama:cama_building OBJECTID 10", c["floors"]["ids"])
        self.assertEqual(c["wall_class"]["value"], "masonry")
        self.assertIs(c["shop"]["value"], True)
        self.assertIs(a["shop"]["value"], False)
        self.assertNotIn("floors", d)                                      # 2.5 vs 3: 50 % < 60 %: no fact
        self.assertEqual(d["wall"]["value"], {"material": "render"})
        self.assertFalse(any("OBJECTID 6" in i for f in d.values() for i in f["ids"]))   # parking space ignored
        for k in self.keys:
            for n, f in cf[k].items():
                PE.check_cama_record(n, f)
                self.assertEqual(f["licence_class"], "OPEN")
                self.assertIn("2026AUG", f["note"])
                self.assertEqual(f["label"], "OBSERVED" if n == "floors" else "INFERRED")

    def test_exclusion_drops_points_near_excluded_footprint(self):
        # building 2 is excluded: its own point (and a point of building 3 within 1 m of it) must not reach anyone
        self.pts.append(pt(7, 12.5, 5, "G", BLDG_STORY=7))
        keys, geoms = self.keys, self.geoms
        live = [0, 2, 3]
        cf = PE.cama_facts([keys[i] for i in live], [geoms[i] for i in live], self.pts, self.cb, ident, [geoms[1]],
                           ("floors",))
        self.assertNotIn("way/2", cf)
        ids = [i for f in cf["way/3"].values() for i in f["ids"]]
        self.assertFalse(any(i.endswith("OBJECTID 7") or i.endswith("OBJECTID 2") for i in ids))
        self.assertEqual(cf["way/3"]["floors"]["value"], 4)

    def test_check_exclusion_on_document(self):
        doc = {"buildings": {"f-1": {"facts": {"floors": self.run_()["way/1"]["floors"]}}}, "unapplied": {},
               "conflicts": []}
        with self.assertRaises(SystemExit):
            PE._check_exclusion(doc, {"f-1"})
        PE._check_exclusion(doc, {"f-2"})
        with self.assertRaises(SystemExit):
            PE._check_exclusion({"buildings": {}, "unapplied": {"f-2": {}}, "conflicts": []}, {"f-2"})
        with self.assertRaises(SystemExit):
            PE._check_exclusion({"buildings": {}, "unapplied": {}, "conflicts": [{"feature_id": "f-2"}]}, {"f-2"})

    def test_invalid_records_rejected(self):
        good = self.run_()["way/1"]
        bad = []
        for n, mut in (("floors", lambda f: f.update(value=0)), ("floors", lambda f: f.update(value=True)),
                       ("floors", lambda f: f.update(licence_class="PRIVATE")),
                       ("floors", lambda f: f.update(ids=["osm:way/1"])), ("floors", lambda f: f.update(ids=[])),
                       ("floors", lambda f: f.update(note="no terms")), ("floors", lambda f: f.update(extra=1)),
                       ("floors", lambda f: f.update(label="MEASURED")), ("floors", lambda f: f.pop("method")),
                       ("wall", lambda f: f.update(value={"material": "frame"})),
                       ("shop", lambda f: f.update(value="yes")), ("basement", lambda f: f.update(value=None))):
            f = copy.deepcopy(good[n])
            mut(f)
            bad.append((n, f))
        bad.append(("half_storey", dict(copy.deepcopy(good["floors"]), value=False)))
        bad.append(("roof", copy.deepcopy(good["shop"])))
        for n, f in bad:
            with self.assertRaises(ValueError, msg=(n, f)):
                PE.check_cama_record(n, f)

    def test_merge_precedence_and_conflicts(self):
        cf = self.run_()
        osm_floors = {"value": 2, "source": "OpenStreetMap building tags", "licence_class": "OPEN", "ids": ["osm:way/1"]}
        photo_wall = {"value": {"material": "painted", "rgb": [200, 200, 200]}, "source": "photo",
                      "licence_class": "PRIVATE", "ids": ["mapillary:1"]}
        facts = {"way/1": {"floors": dict(osm_floors), "wall": photo_wall}}
        stats = {}
        un, co = PE.merge_cama(facts, cf, {k: "f-" + k[-1] for k in self.keys}, {"floors", "shop"}, stats)
        self.assertEqual(facts["way/1"]["floors"]["value"], 2)             # OSM kept
        self.assertEqual(facts["way/1"]["wall"], photo_wall)              # painted brick: kept, not a conflict
        self.assertEqual([(c["feature_id"], c["fact"], c["cama"], c["kept"]) for c in co], [("f-1", "floors", 3, 2)])
        self.assertIn("floors", un["f-1"])
        self.assertEqual(facts["way/3"]["floors"]["value"], 4)             # gap filled
        self.assertNotIn("wall", facts["way/4"])                           # wall not in the apply set
        self.assertIn("wall", un["f-4"])
        self.assertIs(facts["way/3"]["shop"]["value"], True)
        for fid in un:                                                     # unapplied names stay out of buildings
            self.assertFalse({"basement", "half_storey", "wall_class"} & set(facts["way/" + fid[-1]]))


class TermsAndLoader(unittest.TestCase):
    def test_terms_record_and_source(self):
        src = PE.cama_source()
        self.assertEqual(src["licence_class"], "OPEN")
        self.assertEqual(src["terms"], "us.md.imap-cama@1")
        self.assertIn("acknowledge the State of Maryland", src["terms_text"])
        self.assertNotIn("licence", src)
        reg = json.loads((ROOT / "compiler" / "terms" / "registry.json").read_bytes())
        img = [r for r in reg["records"] if r["terms_id"] == "us.md.imap-imagery-2023"]
        self.assertEqual(len(img), 1)
        self.assertEqual(img[0]["fact_class"], "EXCLUDED")
        rules = json.loads((ROOT / "compiler" / "terms" / "attribution.json").read_bytes())["records"]
        self.assertIn("us.md.imap-cama@1", rules)

    def test_terms_record_fail_closed(self):
        reg = json.loads((ROOT / "compiler" / "terms" / "registry.json").read_bytes())
        with tempfile.TemporaryDirectory(dir=TMP) as d:
            p = Path(d) / "registry.json"
            for mut in (lambda r: r["records"].__setitem__(slice(None), [x for x in r["records"]
                                                                          if x["terms_id"] != "us.md.imap-cama"]),
                        lambda r: [x.update(fact_class="PRIVATE") for x in r["records"]
                                   if x["terms_id"] == "us.md.imap-cama"],
                        lambda r: [x.pop("decision") for x in r["records"] if x["terms_id"] == "us.md.imap-cama"],
                        lambda r: r["records"].extend([x for x in r["records"] if x["terms_id"] == "us.md.imap-cama"])):
                r = copy.deepcopy(reg)
                mut(r)
                p.write_text(json.dumps(r))
                with self.assertRaises(ValueError):
                    PE.cama_source(p)

    def _doc(self, src):
        cf = PE.cama_facts(["way/1"], [sq(0, 0)], [pt(1, 3, 5, "A", BLDG_STORY=3, DESCCNST="CNST Brick")], {}, ident,
                           [], ("floors",))["way/1"]
        return {"kind": FA.OBS_KIND, "frame": "sha256:x", "sources": {"md_cama": src},
                "buildings": {"f-1": {"facts": {n: cf[n] for n in ("floors", "wall", "shop")}}}}

    def test_open_only_keeps_cama_facts(self):
        out, rep = FA.load_observations(self._doc(PE.cama_source()), "sha256:x", open_only=True)
        self.assertEqual(sorted(out["f-1"]), ["floors", "shop", "wall"])
        self.assertEqual(rep["private_facts_dropped"], 0)
        self.assertTrue(all(f["licence_class"] == "OPEN" for f in out["f-1"].values()))

    def test_undeclared_or_private_source_is_not_open(self):
        for src in (dict(PE.cama_source(), licence_class="PRIVATE"),
                    dict(PE.cama_source(), licence="MD iMAP custom terms; NOT cleared")):
            out, rep = FA.load_observations(self._doc(src), "sha256:x", open_only=True)
            self.assertEqual(out, {})
            self.assertEqual(rep["private_facts_dropped"], 3)
        doc = self._doc(PE.cama_source())
        doc["sources"] = {}
        self.assertEqual(FA.load_observations(doc, "sha256:x", open_only=True)[0], {})

    def test_loader_ignores_unapplied_and_conflicts(self):
        doc = self._doc(PE.cama_source())
        plain = FA.load_observations(copy.deepcopy(doc), "sha256:x")
        doc["unapplied"] = {"f-1": {"basement": {"value": True}}}
        doc["conflicts"] = [{"feature_id": "f-1", "fact": "floors", "cama": 3, "kept": 2}]
        doc["cama"] = {"apply": ["floors"]}
        self.assertEqual(FA.load_observations(doc, "sha256:x"), plain)

    def test_old_md_parcels_flag_refused(self):
        with self.assertRaises(SystemExit):
            PE.main(["facades", "--release", "x", "--region", "x", "--osm", "x", "--out", "x",
                     "--maryland-parcels", "x"])
        with self.assertRaises(SystemExit):
            PE.main(["facades", "--release", "x", "--region", "x", "--osm", "x", "--out", "x",
                     "--md-cama", "x", "--cama-apply", "basement"])


if __name__ == "__main__":
    unittest.main()
