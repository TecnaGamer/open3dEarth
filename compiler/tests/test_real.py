"""M1-a tests: real-data adapters and scene invariants.

Unit tests use small synthetic inputs (always run). Real-region tests compile the Rotterdam slice twice from clean
(about 1-2 min total) and are skipped if the downloaded data are absent.
Run: <venv python> -I -B -m unittest discover -s compiler/tests -t .
"""
import json
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from compiler import product_formats
from compiler.adapters import AdapterError
from compiler.observations import Kind

REPO = Path(__file__).resolve().parents[2]
DATA_ROOT = Path(os.environ.get("O3E_DATA_ROOT", "/home/tecnagamer/open3dearth-data"))
REGION = REPO / "compiler" / "real" / "regions" / "rotterdam_slice1.json"
HAVE_DATA = (DATA_ROOT / "raw" / "bgt" / "rotterdam_slice1" / "wegdeel.geojson").exists()


def _bgt_feature(lid, eind=None, status="bestaand", level=0, x0=0.0):
    return {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[x0, 0], [x0 + 10, 0], [x0 + 10, 10],
                                                                                [x0, 10], [x0, 0]]]},
            "properties": {"lokaal_id": lid, "eind_registratie": eind, "termination_date": None, "status": status,
                           "relatieve_hoogteligging": level, "functie": "rijbaan lokale weg",
                           "tijdstip_registratie": "2020-01-01T00:00:00Z"}}


def _input(tmp, feats, name="bgt_wegdeel"):
    from compiler.real.sources import InputFile, sha256_file
    p = Path(tmp) / f"{name}.geojson"
    p.write_text(json.dumps({"type": "FeatureCollection", "crs_epsg": 28992, "features": feats}))
    d = sha256_file(p)
    return InputFile(name, p, "nl.bgt.wegdeel", "bgt", d, p.stat().st_size,
                     {"licence_id": "CC0-1.0", "attribution": "BGT test", "sha256": d.split(":")[1],
                      "retrieval_time_utc": "2026-12-03T00:00:00Z"})


class TestAdapters(unittest.TestCase):
    def test_ended_and_non_current_features_filtered(self):
        from compiler.real.sources import load_bgt
        with tempfile.TemporaryDirectory() as tmp:
            feats = [_bgt_feature("A", eind="2019-01-01T00:00:00Z"),          # historic version of A
                     _bgt_feature("A"),                                       # current version of A
                     _bgt_feature("B", status="plan", x0=20),                 # planned, not built
                     _bgt_feature("C", eind="2021-05-05T00:00:00Z", x0=40),   # demolished/ended
                     _bgt_feature("D", level=1, x0=60)]                       # current, elevated
            recs, rep = load_bgt(_input(tmp, feats), (0, 0, 100, 100))
            self.assertEqual([r.key for r in recs], ["A", "D"])
            self.assertEqual((rep.dropped_ended, rep.dropped_status, rep.kept), (2, 1, 2))
            self.assertEqual([r.level for r in recs], [0, 1])
            # two CURRENT versions of one id must not be silently resolved
            with self.assertRaises(AdapterError):
                load_bgt(_input(tmp, [_bgt_feature("A"), _bgt_feature("A")]), (0, 0, 100, 100))

    def test_sidecar_digest_mismatch_rejected(self):
        from compiler.real.sources import open_input
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "x.geojson"
            p.write_text("{}")
            Path(str(p) + ".provenance.json").write_text(json.dumps(
                {"licence_id": "CC0-1.0", "attribution": "t", "sha256": "0" * 64}))
            with self.assertRaises(AdapterError):
                open_input("x", {"path": "x.geojson", "source_id": "s", "kind": "bgt"}, Path(tmp))

    def test_dtm_voids_filled_and_flagged_inferred(self):
        from compiler.real.sources import DTM
        from compiler.real.terrain import build_field
        z = np.full((40, 40), 2.0)          # 0.5 m cells over 20 m x 20 m, row 0 = north
        z[10:30, 10:30] = np.nan            # 10 m x 10 m void (e.g. a building footprint)
        f = build_field(DTM(z, 0.0, 20.0, 0.5, 250), (0.0, 0.0, 20.0, 20.0), 2.0)
        self.assertTrue(np.all(np.isfinite(f.z)))
        # nodes whose 2 m window holds no valid DTM cell are exactly the inferred ones; observed ones keep 2.0
        self.assertGreater(int(f.inferred.sum()), 0)
        self.assertTrue(np.allclose(f.z[~f.inferred], 2.0))
        self.assertTrue(np.allclose(f.z[f.inferred], 2.0))       # filled from a flat surround
        gx = np.arange(f.z.shape[1]) * 2.0
        X, Y = np.meshgrid(gx, gx)
        inside = (X > 6) & (X < 14) & (Y > 6) & (Y < 14)
        self.assertTrue(np.all(f.inferred[inside]))
        self.assertFalse(np.any(f.inferred[(X < 4) | (X > 16)]))

    def test_exact_gate_verdicts_on_fixtures(self):
        """M0-S2 (replaces the scaled-vs-M0 equivalence test; ONE validator now exists): the exact gate passes every
        valid synthetic fixture and rejects the ownership-invalid ones, on the shipped quanta."""
        from compiler import fixtures
        from compiler.adapters import SyntheticAdapter
        from compiler.ownership_exact import Claim, Crossing, validate
        for name in ("flat_terrain", "stacked_crossing", "at_grade_crossing", "tunnel_hill",
                     "invalid_double_ownership", "invalid_collapsed_stack"):
            ad = SyntheticAdapter(fixtures.path(name))
            fr = ad.frame()
            claims = [Claim(o.external_key, o.feature_class, o.positions_q, o.triangles) for o in ad.observations()]
            xs = [Crossing(r.over[1], r.under[1], r.min_clearance_mm, r.relation_id) for r in ad.relations()]
            rep = validate(claims, xs, fr)
            self.assertEqual(rep["status"], "ERROR" if name.startswith("invalid") else "OK", (name, rep["errors"]))


@unittest.skipUnless(HAVE_DATA, "Rotterdam slice data not present")
class TestRotterdamRegion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from compiler.real import pipeline_real
        cls.pr = pipeline_real
        cls._td = tempfile.TemporaryDirectory(prefix="o3e-m1-", dir=os.environ.get("O3E_TEST_TMP"))
        cls.tmp = Path(cls._td.name)
        cls.r1 = pipeline_real.compile_region(REGION, cls.tmp / "a", DATA_ROOT)
        cls.rel = Path(cls.r1["release_dir"])
        cls.features = product_formats.read_feature_records(cls.rel)
        cls.prov = json.loads((cls.rel / "provenance.json").read_bytes())
        cls.own = json.loads((cls.rel / "ownership.json").read_bytes())

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def _attrs(self, f):
        return dict((k, v) for k, v in f["attributes"])

    def test_deterministic_bytes_and_incremental_rerun(self):
        r2 = self.pr.compile_region(REGION, self.tmp / "b", DATA_ROOT)
        self.assertEqual(self.r1["release"], r2["release"])
        for p in sorted(self.rel.iterdir()):
            self.assertEqual(p.read_bytes(), (Path(r2["release_dir"]) / p.name).read_bytes(), p.name)
        r3 = self.pr.compile_region(REGION, self.tmp / "b", DATA_ROOT)      # warm rerun
        self.assertEqual(r3["executed"], 0)
        self.assertEqual(r3["release"], self.r1["release"])
        self.assertEqual(self.pr.verify_region(REGION, self.tmp / "b", DATA_ROOT)["status"], "OK")

    def test_provenance_on_every_feature(self):
        pf = {p["feature_id"]: p for p in self.prov["features"]}
        self.assertEqual(set(pf), {f["feature_id"] for f in self.features})
        self.assertGreater(len(pf), 2000)
        for fid, p in pf.items():
            self.assertIn(p["kind"], {k.value for k in Kind})
            for o in p["observations"]:
                pr = o["provenance"]
                for k in ("source_id", "source_version", "vintage", "retrieved", "licence_id", "attribution"):
                    self.assertTrue(pr[k], (fid, k))
                self.assertTrue(pr["processing"])
                self.assertIn("sha256:", pr["source_version"])          # pinned input digest
        # buildings whose height comes from 3D BAG carry its CC-BY-4.0 terms
        for f in self.features:
            a = self._attrs(f)
            if f["class"] == "building" and a.get("bag3d_h_dak_70p_mm") is not None:
                lic = pf[f["feature_id"]]["observations"][0]["provenance"]["licence_id"]
                self.assertIn("CC-BY-4.0", lic)
        lic_all = {a["licence_id"] for a in self.prov["attribution"]}
        self.assertTrue(any("CC-BY-4.0" in l for l in lic_all))

    def test_no_ended_bgt_feature_in_scene(self):
        keys = {f["external_keys"][0][1].split("#")[0] for f in self.features if f["external_keys"][0][0] == "nl.bgt.wegdeel"}
        raw = json.loads((DATA_ROOT / "raw/bgt/rotterdam_slice1/wegdeel.geojson").read_bytes())["features"]
        ended_only = {f["properties"]["lokaal_id"] for f in raw if f["properties"]["eind_registratie"]} - \
            {f["properties"]["lokaal_id"] for f in raw if not f["properties"]["eind_registratie"]}
        self.assertTrue(ended_only)
        self.assertFalse(keys & ended_only)

    def test_bridge_deck_not_collapsed(self):
        self.assertEqual(self.own["status"], "OK")
        bridges = {f["feature_id"]: f for f in self.features if f["class"] == "bridge_structure"}
        self.assertTrue(bridges)
        declared = [s for s in self.own["stacked"] if s["declared_crossing"]]
        self.assertGreaterEqual(len(declared), 10)
        for s in declared:
            self.assertIn(s["upper"], bridges)                     # the bridge is above, never below
            self.assertGreaterEqual(s["min_separation_mm_approx"], 150)
        main = [f for f in bridges.values() if self._attrs(f).get("bgt_level") == 3]
        self.assertEqual(len(main), 1)                            # Erasmusbrug deck (BGT overbruggingsdeel, level 3)
        under_water = [s for s in declared if s["upper"] == main[0]["feature_id"] and s["classes"][1] == "water"]
        self.assertTrue(under_water)
        self.assertGreaterEqual(max(s["min_separation_mm_approx"] for s in under_water), 5000)

    def test_validator_rejects_collapsed_deck(self):
        """Fail-first evidence on real geometry: flatten the Erasmusbrug onto the river and the gate must fail."""
        from compiler.ownership_exact import Claim, Crossing, validate as _v
        region = self.pr.load_region(REGION)
        frame = self.pr.region_frame(region, self.pr.make_converter(region))
        byid = {f["feature_id"]: f for f in self.features}
        main = [f for f in self.features if f["class"] == "bridge_structure" and self._attrs(f).get("bgt_level") == 3][0]
        s = [s for s in self.own["stacked"] if s["upper"] == main["feature_id"] and s["classes"][1] == "water"][0]
        water = byid[s["lower"]]

        def validate(claims, xs):
            return _v(claims, xs, frame)

        def claim(f, flatten_to=None, drop_collapsed=False):
            pos = np.array(f["positions_q"], dtype=np.int64).reshape(-1, 3)
            tri = np.array(f["triangles"], dtype=np.int64).reshape(-1, 3)
            if flatten_to is not None:
                loc = frame.ecef_q_to_local(pos)
                loc[:, 2] = flatten_to
                pos = frame.local_to_ecef_q(loc)
            if drop_collapsed:     # the slab's vertical sides collapse to (near) zero area when flattened
                t = frame.ecef_q_to_local(pos)[tri]
                n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
                tri = tri[np.abs(n[:, 2]) > 0.5 * np.sqrt((n * n).sum(axis=1))]      # keep the flat-ish surfaces
            return Claim(f["feature_id"], f["class"], pos, tri)
        wz = float(frame.ecef_q_to_local(np.array(water["positions_q"][:3], dtype=np.int64).reshape(1, 3))[0, 2])
        xs = [Crossing(main["feature_id"], water["feature_id"], 150, "rel-test")]
        ok = validate([claim(main), claim(water)], xs)
        self.assertEqual(ok["status"], "OK")
        # flattening as-is must fail (collapsed slab: coincident surfaces and/or exactly degenerate sides) ...
        self.assertEqual(validate([claim(main, flatten_to=wz), claim(water)], xs)["status"], "ERROR")
        # ... and the collapsed deck SURFACE (degenerate sides removed) must fail with the specific code
        bad = validate([claim(main, flatten_to=wz, drop_collapsed=True), claim(water)], xs)
        self.assertEqual(bad["status"], "ERROR")
        self.assertIn("COLLAPSED_STACKED_CROSSING", {e["code"] for e in bad["errors"]})

    def test_inferred_labelling(self):
        """M0-S2 (ADR-reassessment 1b): kind = meet of the assertion vector, no thresholds. One void-filled, graded
        or shore-raised vertex makes the height INFERRED; extruded buildings have an inferred surface; crossings
        have an observed order and an inferred (policy) clearance. The OBSERVED count drops: that is the honest
        result (M0-fix had > 1000 OBSERVED under the 50 permille vote)."""
        from compiler.observations import Kind, meet
        n_obs = 0
        for f in self.features:
            a = self._attrs(f)
            asr = dict(f["assertions"])
            self.assertEqual(f["kind"], meet(Kind(k) for k in asr.values()).value, f["feature_id"])
            if f["class"] in ("water", "bank_wall", "bridge_structure", "bridge_pier", "building"):
                self.assertEqual(f["kind"], "INFERRED", f["class"])
            if f["class"] == "deck_surface" and f["kind"] != "INFERRED":
                # M2-a: a deck surface is OBSERVED only if EVERY vertex is an unedited PC-1 AHN4 fit value and its BGT
                # footprint is untrimmed (meet over vertices and assertions); everything else stays INFERRED
                self.assertEqual((a.get("deck_z_observed_permille"), asr["footprint"], asr["height"]),
                                 (1000, "OBSERVED", "OBSERVED"), f["feature_id"])
            if a.get("z_inferred_permille", 0) > 0:
                self.assertEqual(asr["height"], "INFERRED")
            if f["kind"] == "OBSERVED":
                n_obs += 1
        self.assertLess(n_obs, len(self.features) // 10)
        cls = {f["feature_id"]: f["class"] for f in self.features}
        for r in self.prov["relations"]:
            # M1-R06: order is OBSERVED (relatieveHoogteligging of both BGT objects) except against the derived
            # remainder, which has no level statement of its own
            order = "INFERRED" if cls[r["under"]] == "ground_unclassified" else "OBSERVED"
            self.assertEqual((r["evidence"], dict(r["assertions"])), ("INFERRED", {"clearance": "INFERRED",
                                                                                  "order": order}))

    def test_displacement_recorded_and_bounded(self):
        """M1-R03: elevation edits recorded per feature and checked against the declared rounding bound."""
        from compiler.tests.test_m1_fix import check_displacement_records
        check_displacement_records(self, self.features)
