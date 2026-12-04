"""M3-V2 tests: registry objects (BGT / OSM) for instances, deterministic matching, CHM-grid height sampling,
combined multi-source provenance through the terms gate, and the release check for VISUAL-ONLY benches and the
kind <-> geometry-evidence rule. Synthetic only; fail-first: each invalid fixture must be rejected or filtered.
Run: <venv python> -I -B -m unittest compiler.tests.test_m3v2
"""
import hashlib
import json
import random
import tempfile
import unittest
from pathlib import Path

import numpy as np

from compiler import canon
from compiler import product_formats as pf
from compiler import terms as T
from compiler.real import materials as M
from compiler.real import products_real
from compiler.real import sources as S
from compiler.real.assets import canopy as C
from compiler.real.assets import check as CK
from compiler.real.assets import furniture as FU
from compiler.real.assets import instances as I
from compiler.real.assets import library as L
from compiler.tests import fixtures_rca as F
from compiler.tests.test_m3v import _parsed, _tree_record

BB = (0, 0, 100_000, 100_000)


def _bgt(lid, x, y, pt, end=None, status="bestaand", reg="2020-01-01T00:00:00Z", ver="v1"):
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [x, y]},
            "properties": {"lokaal_id": lid, "plus_type": pt, "eind_registratie": end, "status": status,
                           "tijdstip_registratie": reg, "version": ver}}


class TestLoaders(unittest.TestCase):
    def test_bgt_current_only_latest_version_and_unmodelled_types(self):
        feats = [_bgt("A", 10, 10, "lichtmast"),
                 _bgt("B", 20, 20, "lichtmast", end="2019-01-01T00:00:00Z"),        # superseded version: never kept
                 _bgt("C", 30, 30, "lichtmast", status="gesloopt"),                 # not existing
                 _bgt("D", 40, 40, "portaal"),                                      # gantry: not a point pole
                 _bgt("E", 50, 50, "vlaggenmast", reg="2020-01-01T00:00:00Z", ver="old"),
                 _bgt("E", 51, 51, "vlaggenmast", reg="2024-01-01T00:00:00Z", ver="new"),   # duplicate: latest wins
                 _bgt("F", 200, 200, "lichtmast")]                                  # outside bbox
        objs, rep = FU.load_bgt("furn_bgt_paal", "nl.bgt.paal", json.dumps({"features": feats}).encode(), BB)
        self.assertEqual([(o.key, o.cls, o.type_class, o.x_mm) for o in objs],
                         [("A", "streetlight", "lichtmast", 10000), ("E", "pole", "flagpole", 51000)])
        self.assertEqual(rep["not_current"], 2)
        self.assertEqual(rep["not_modelled:portaal"], 1)
        self.assertEqual(rep["duplicate_current_lokaal_id"], 1)
        objs, rep = FU.load_bgt("x", "nl.bgt.straatmeubilair",
                                json.dumps({"features": [_bgt("L", 5, 5, "lichtpunt")]}).encode(), BB)
        self.assertEqual(objs, [])                                     # facade/catenary light points: not posts
        self.assertEqual(rep["not_modelled:lichtpunt"], 1)

    def test_osm_classes_tags_and_road_nodes(self):
        el = [{"type": "node", "id": 3, "lon": 0.010, "lat": 0.010, "tags": {"natural": "tree", "height": "12 m",
                                                                              "leaf_type": "needleleaved"}},
              {"type": "node", "id": 2, "lon": 0.020, "lat": 0.020, "tags": {"natural": "tree", "height": "tall"}},
              {"type": "node", "id": 1, "lon": 0.030, "lat": 0.030, "tags": {"highway": "traffic_signals"}},
              {"type": "node", "id": 4, "lon": 0.040, "lat": 0.040, "tags": {"amenity": "bench", "direction": "90"}},
              {"type": "node", "id": 5, "lon": 0.050, "lat": 0.050, "tags": {"amenity": "bench", "direction": "NE"}}]
        to = lambda lon, lat: (np.asarray(lon) * 1e6, np.asarray(lat) * 1e6)     # degrees -> mm-ish metres
        objs, rep = FU.load_osm("furn_osm", "org.osm.furniture", json.dumps({"elements": el}).encode(),
                                (0, 0, 10 ** 9, 10 ** 9), to)
        by = {o.key: o for o in objs}
        self.assertEqual(sorted(by), ["node/2", "node/3", "node/4", "node/5"])
        self.assertEqual(rep["skipped_road_node_or_other"], 1)        # signal on the road way: no object position
        self.assertEqual(by["node/3"].prop("height_mm"), 12000)
        self.assertIsNone(by["node/2"].prop("height_mm"))             # unparseable: not guessed
        self.assertEqual(by["node/4"].prop("direction_mdeg"), 90000)
        self.assertIsNone(by["node/5"].prop("direction_mdeg"))


class TestMatching(unittest.TestCase):
    def test_greedy_is_one_to_one_radius_bounded_and_order_independent(self):
        rng = random.Random(7)
        a = [(f"a{i}", rng.randrange(0, 50_000), rng.randrange(0, 50_000)) for i in range(60)]
        b = [(f"b{i}", x + rng.randrange(-2500, 2500), y + rng.randrange(-2500, 2500)) for i, (_, x, y) in enumerate(a)]
        ref = {(a[i][0], b[j][0]) for i, j, _ in FU.greedy_match(a, b, 2000)}
        for _ in range(5):
            a2, b2 = a[:], b[:]
            rng.shuffle(a2)
            rng.shuffle(b2)
            got = FU.greedy_match(a2, b2, 2000)
            self.assertEqual({(a2[i][0], b2[j][0]) for i, j, _ in got}, ref)
            self.assertEqual(len({i for i, _, _ in got}), len(got))
            self.assertEqual(len({j for _, j, _ in got}), len(got))
            self.assertTrue(all(d <= 2000 for _, _, d in got))
        # nearest pair wins a conflict
        self.assertEqual(FU.greedy_match([("p", 0, 0)], [("far", 1500, 0), ("near", 500, 0)], 2000), [(0, 1, 500)])


class TestChmGrid(unittest.TestCase):
    def test_roundtrip_max_keeps_pole_and_skips_nodata(self):
        g = C.Grid(0, 10_000, 500, 20, 20)
        chm = np.zeros((20, 20), np.int64)
        valid = np.ones((20, 20), bool)
        chm[5, 5] = 9000                                   # one 0.5 m pole cell
        valid[15:, 15:] = False                            # DTM void
        cg = I.ChmGrid(json.loads(json.dumps(C.chm_grid(chm, valid, g))))
        v, seen = cg.max_within(2750, 7250, 1000)          # pole cell centre (2.75, 7.25)
        self.assertEqual((v, seen), (9000, True))
        v, seen = cg.max_within(9000, 1000, 600)           # inside the void
        self.assertEqual((v, seen), (-1, False))


def _input(name, sid, lic, kind="furn_obs"):
    return S.InputFile(name, Path("/nonexistent"), sid, kind, "sha256:" + "0" * 64, 0,
                       {"source_version": "test", "retrieval_time_utc": "2026-12-03T00:00:00Z", "attribution": name,
                        "licence_id": lic, "sha256": "0" * 64})


class TestCombinedProvenance(unittest.TestCase):
    def test_multi_source_terms_pass_the_gate_and_missing_terms_fail(self):
        reg = S.terms_registry()
        bgt = _input("furn_bgt_paal", "nl.bgt.paal", "CC0-1.0")
        osm = _input("furn_osm", "org.osm.furniture", "ODbL-1.0")
        veg = _input("veg_obs", "nl.ahn4.canopy", "CC0-1.0 AND CC-BY-4.0", kind="veg_obs")
        steps = ("instance-ground@1", "furniture-merge@1", "trunk-proxy@1")
        p = I._combined_prov(bgt, [osm, veg], steps)
        eff = dict(I.STEP_EVIDENCE, **{"contrib:*": "PRESERVES"})
        T.check_provenance(p, I.Kind.INFERRED, reg, eff, "test")
        self.assertIn("org.osm@1", p.terms)                           # OSM-touched feature stays separable
        with self.assertRaises(T.ProvenanceError):                    # OBSERVED through an INFERS step: rejected
            T.check_provenance(p, I.Kind.OBSERVED, reg, eff, "test")
        bad = type(p)(p.source_id, p.source_version, p.vintage, p.retrieved, "CC0-1.0", p.attribution, p.processing,
                      tuple(t for t in p.terms if not t.startswith("org.osm")))
        with self.assertRaises(T.ProvenanceError):                    # dropped OSM terms: licence mismatch
            T.check_provenance(bad, I.Kind.INFERRED, reg, eff, "test")
        pd = I._combined_prov(bgt, [], steps[:1] + ("furniture-default@1",))
        with self.assertRaises(T.ProvenanceError):                    # PROCEDURAL default but labelled INFERRED
            T.check_provenance(pd, I.Kind.INFERRED, reg, eff, "test")


def _bench_record(fid, x, y, yaw_mdeg=0, kind="PROCEDURAL", tris=False, collision_attr="VISUAL-ONLY", ev=None):
    frame = F.FRAME
    import math
    a = math.radians(yaw_mdeg / 1000)
    hx, hy = 0.9 * math.cos(a), 0.9 * math.sin(a)
    v = np.array([(x - hx, y - hy, 0.0), (x + hx, y + hy, 0.0)])
    if tris:
        v = np.vstack([v, [(x, y + 0.3, 0.0)]])
    pq = frame.local_to_ecef_q(v)
    aq = frame.local_to_ecef_q(np.array([[x, y, 0.0]]))[0]
    ev = ev or {"existence": "OBSERVED", "position": "OBSERVED", "height": "PROCEDURAL", "type_class": "OBSERVED",
                "yaw": "PROCEDURAL", "length": "PROCEDURAL"}
    attrs = {"asset": "bench_generic", "asset_id": L.library()["bench_generic"][0], "anchor_qx": int(aq[0]),
             "anchor_qy": int(aq[1]), "anchor_qz": int(aq[2]), "height_mm": 850, "seed": 7, "yaw_mdeg": yaw_mdeg,
             "evidence": I.evidence_str(ev), "material": "metal", "content_class": collision_attr}
    return {"schema": "o3e.feature", "schema_version": 1, "feature_id": fid, "class": "bench", "kind": kind,
            "frame": canon.digest_obj(frame.to_record()), "observations": ["obs:" + fid],
            "external_keys": [["test.src", fid]], "attributes": sorted([k, v] for k, v in attrs.items()),
            "assertions": [["footprint", "OBSERVED"], ["width", "PROCEDURAL"]],
            "positions_q": pq.ravel().tolist(), "triangles": [0, 1, 2] if tris else []}


class TestReleaseCheckV2(unittest.TestCase):
    def _release(self, d, recs):
        blobs = [canon.canonical_bytes(r) for r in recs]
        fr = F.FRAME.to_record()
        parsed = [_parsed(r) for r in recs]
        files = {"features.arrow": pf.features_arrow(blobs, fr),
                 "collision.o3col": products_real.collision_o3col(parsed, F.FRAME),
                 "instances.arrow": pf.instances_arrow(I.instance_rows(parsed), fr, L.asset_index()),
                 "assets.glb": L.assets_glb(), "materials.json": M.materials_doc(parsed)}
        for n, b in files.items():
            (d / n).write_bytes(b)
        man = {"frame": {"record": fr}, "products": {n: {"digest": "sha256:" + hashlib.sha256(b).hexdigest(),
                                                         "size": len(b)} for n, b in files.items()}}
        (d / "manifest.json").write_text(json.dumps(man))
        return d

    def test_bench_passes_and_invalid_benches_and_kinds_fail(self):
        import os
        cases = [("ok", [_tree_record("F1", 3.0, 4.0), _bench_record("F2", 10.0, 2.0, 30000)], "PASS"),
                 ("bench_with_tris", [_bench_record("F2", 10.0, 2.0, tris=True)], "FAIL"),
                 ("bench_physical", [_bench_record("F2", 10.0, 2.0, collision_attr="PHYSICAL")], "FAIL"),
                 ("bench_kind_inferred", [_bench_record("F2", 10.0, 2.0, kind="INFERRED")], "FAIL"),
                 ("tree_procedural_no_cause", [_tree_record("F1", 3.0, 4.0, kind="PROCEDURAL")], "FAIL"),
                 ("tree_procedural_height", [_tree_record("F1", 3.0, 4.0, kind="PROCEDURAL", ev={
                     "existence": "OBSERVED", "position": "OBSERVED", "height": "PROCEDURAL",
                     "crown_diameter": "PROCEDURAL", "crown_form": "INFERRED", "trunk_diameter": "INFERRED",
                     "species_class": "OBSERVED", "leaf_type": "OBSERVED", "seasonal_trait": "UNKNOWN",
                     "yaw": "PROCEDURAL", "seed": "PROCEDURAL"})], "PASS")]
        with tempfile.TemporaryDirectory(dir=os.environ.get("O3E_TEST_TMP")) as td:
            for name, recs, want in cases:
                d = Path(td) / name
                d.mkdir()
                res = CK.check_release(self._release(d, recs))
                self.assertEqual(res["status"], want, (name, res))
                if name == "ok":
                    self.assertEqual(res["stats"]["instance_classes"], {"bench": 1, "tree": 1})

    def test_sign_is_visual_only_and_physical_sign_fails(self):
        import os
        def sign(**kw):
            r = _bench_record("F3", 5.0, 5.0, **kw)
            r["class"] = "sign"
            r["attributes"] = [[k, (L.library()["sign_post"][0] if k == "asset_id" else
                                    "sign_post" if k == "asset" else v)] for k, v in r["attributes"]]
            return r
        with tempfile.TemporaryDirectory(dir=os.environ.get("O3E_TEST_TMP")) as td:
            for name, recs, want in (("ok", [sign()], "PASS"), ("physical", [sign(collision_attr="PHYSICAL")], "FAIL")):
                d = Path(td) / name
                d.mkdir()
                self.assertEqual(CK.check_release(self._release(d, recs))["status"], want, name)

    def test_proxy_conflict_rule_constant_exceeds_gate_tolerance(self):
        self.assertGreater(I.PROXY_GAP_MM, 50)          # exact gate T = 50 mm (ownership_exact DEFAULT_POLICY)
        self.assertIn("sign", __import__("compiler.real.scene", fromlist=["x"]).LINE_CLASSES)
        self.assertIn("bench", __import__("compiler.real.scene_no", fromlist=["x"]).LINE_CLASSES)

    def test_bench_row_has_no_collision_and_asset_store_has_new_assets(self):
        rows = I.instance_rows([_parsed(_bench_record("F2", 10.0, 2.0))])
        self.assertEqual(rows[0]["collision"], "none")
        names = {a["name"] for a in L.asset_index()}
        self.assertTrue({"bench_generic", "sign_post", "tree_broadleaf_round"} <= names)
        mats = {m["id"] for m in M.table()}
        for _, r, _ in L.library().values():
            for p in r["primitives"]:
                self.assertIn(p["material"], mats)


if __name__ == "__main__":
    unittest.main()
