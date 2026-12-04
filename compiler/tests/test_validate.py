"""VAL-1: delivered-artifact validators. Greenfield fail-first: every defect fixture must be FLAGGED and its clean
control must PASS (a validator that passes everything, or flags everything, fails this file). Plus an end-to-end
release written with the real product writers (integrity, product consistency, cache)."""
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from compiler.validate import clearance, connectivity, continuity, coverage, geometry, ground
from compiler.validate.artifacts import scene_from_features
from compiler.validate.policy import DEFAULT_POLICY as POL
from compiler.validate.policy import Policy
from compiler.validate.run import validate_release

TMP = os.environ.get("O3E_TEST_TMP")


# ---------------------------------------------------------------- synthetic mesh builders (ENU metres, up = +z)
def grid(x0, x1, y0, y1, z=0.0, cell=1.0, skip=None):
    """Up-facing (CCW from above) triangulated rectangle; z = const or f(x, y); skip(cx, cy) drops a cell."""
    nx, ny = int(round((x1 - x0) / cell)), int(round((y1 - y0) / cell))
    xs, ys = np.linspace(x0, x1, nx + 1), np.linspace(y0, y1, ny + 1)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    Z = z(X, Y) if callable(z) else np.full(X.shape, float(z))
    V = np.column_stack([X.ravel(), Y.ravel(), Z.ravel()])
    idx = lambda i, j: i * (ny + 1) + j      # noqa: E731
    T = []
    for i in range(nx):
        for j in range(ny):
            if skip and skip(xs[i] + cell / 2, ys[j] + cell / 2):
                continue
            a, b, c, d = idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1)
            T += [[a, b, c], [a, c, d]]
    return V, np.array(T, np.int64).reshape(-1, 3)


def prism(x0, x1, y0, y1, base, top):
    """Axis-aligned box open at the base: roof up, walls outward."""
    c = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    V = [(x, y, top) for x, y in c] + [(x, y, base) for x, y in c]
    T = [[0, 1, 2], [0, 2, 3]]
    for k in range(4):
        a, b = k, (k + 1) % 4
        T += [[a + 4, b + 4, b], [a + 4, b, a]]          # outward for a CCW footprint
    return np.array(V, float), np.array(T, np.int64)


def slab(x0, x1, y0, y1, top, bottom):
    """Closed box (top up, underside down, walls outward): a bridge deck."""
    V, T = prism(x0, x1, y0, y1, bottom, top)
    T = np.vstack([T, [[4, 6, 5], [4, 7, 6]]])           # underside facing down
    return V, T


def F(fid, cls, VT, **attrs):
    return {"feature_id": fid, "class": cls, "V": VT[0], "T": VT[1], "attrs": attrs}


def subs(results):
    return {s["id"]: s for s in results}


# ---------------------------------------------------------------- GEOMETRY
class Geometry(unittest.TestCase):
    def test_inverted_face_flagged_clean_passes(self):
        V, T = grid(0, 4, 0, 4)
        clean = subs(geometry.run(scene_from_features([F("t", "terrain", (V, T))]), POL))
        self.assertEqual(clean["inverted_normals"]["status"], "PASS")
        self.assertEqual(clean["orientation_consistency"]["status"], "PASS")
        T2 = T.copy()
        T2[5] = T2[5][[0, 2, 1]]
        bad = subs(geometry.run(scene_from_features([F("t", "terrain", (V, T2))]), POL))
        self.assertEqual(bad["inverted_normals"]["status"], "FAIL")
        self.assertEqual(bad["inverted_normals"]["measured"]["down_facing_open_surface_tris"], 1)
        self.assertEqual(bad["orientation_consistency"]["status"], "FAIL")
        self.assertEqual(bad["inverted_normals"]["findings"][0]["feature_ids"], ["t"])

    def test_inside_out_prism_and_wall_hole(self):
        V, T = prism(0, 4, 0, 4, 0.0, 6.0)
        ok = subs(geometry.run(scene_from_features([F("b", "building", (V, T))]), POL))
        self.assertEqual(ok["inverted_normals"]["status"], "PASS")
        self.assertEqual(ok["prism_open_above_base"]["status"], "PASS")
        inv = subs(geometry.run(scene_from_features([F("b", "building", (V, T[:, [0, 2, 1]]))]), POL))
        self.assertEqual(inv["inverted_normals"]["status"], "FAIL")
        self.assertEqual(inv["inverted_normals"]["measured"]["prisms_nonpositive_volume"], 1)
        hole = subs(geometry.run(scene_from_features([F("b", "building", (V, np.delete(T, 3, axis=0)))]), POL))
        self.assertEqual(hole["prism_open_above_base"]["status"], "FAIL")

    def test_degenerate_duplicate_nonfinite(self):
        V, T = grid(0, 2, 0, 2)
        Vd = np.vstack([V, V[0]])
        Td = np.vstack([T, [[0, 0, len(V)]], T[:1]])
        r = subs(geometry.run(scene_from_features([F("t", "terrain", (Vd, Td))]), POL))
        self.assertEqual(r["degenerate"]["status"], "FAIL")
        self.assertEqual(r["duplicate_triangles"]["status"], "FAIL")
        Vn = V.copy()
        Vn[4, 2] = np.nan
        r = subs(geometry.run(scene_from_features([F("t", "terrain", (Vn, T))]), POL))
        self.assertEqual(r["finite"]["status"], "FAIL")

    def test_self_overlap(self):
        V, T = grid(0, 2, 0, 2)
        V2, T2 = grid(1, 3, 0, 2)
        Vs = np.vstack([V, V2])
        Ts = np.vstack([T, T2 + len(V)])
        r = subs(geometry.run(scene_from_features([F("t", "terrain", (Vs, Ts))]), POL))
        self.assertEqual(r["self_overlap_2p5d"]["status"], "FAIL")
        self.assertAlmostEqual(r["self_overlap_2p5d"]["findings"][0]["overlap_m2"], 2.0, places=6)


# ---------------------------------------------------------------- COVERAGE
class Coverage(unittest.TestCase):
    def test_hole_flagged_clean_passes(self):
        clean = subs(coverage.run(scene_from_features([F("t", "terrain", grid(0, 10, 0, 10))]), POL))
        self.assertEqual(clean["ground_holes"]["status"], "PASS")
        holed = grid(0, 10, 0, 10, skip=lambda x, y: 4 < x < 6 and 4 < y < 5)
        bad = subs(coverage.run(scene_from_features([F("t", "terrain", holed)]), POL))
        self.assertEqual(bad["ground_holes"]["status"], "FAIL")
        self.assertAlmostEqual(bad["ground_holes"]["measured"]["holes_no_surface_m2"], 2.0, places=6)

    def test_hole_filled_by_other_owner_is_not_a_hole(self):
        holed = grid(0, 10, 0, 10, skip=lambda x, y: 4 < x < 6 and 4 < y < 6)
        fill = prism(4, 6, 4, 6, 0.0, 5.0)
        r = subs(coverage.run(scene_from_features([F("t", "terrain", holed), F("b", "building", fill)]), POL))
        self.assertEqual(r["ground_holes"]["status"], "PASS")

    def test_road_surface_hole(self):
        road = grid(0, 10, 0, 4, skip=lambda x, y: 5 < x < 6 and 1 < y < 2)
        r = subs(coverage.run(scene_from_features([F("r", "road", road)]), POL))
        self.assertEqual(r["road_surface_holes"]["status"], "FAIL")
        self.assertAlmostEqual(r["road_surface_holes"]["findings"][0]["uncovered_m2"], 1.0, places=6)

    def test_hole_under_deck_is_ground_missing_under_elevated(self):
        # VAL-2 / decision O: a ring covered by an owned surface is not a ground hole; covered only by a surface
        # >= passage_clearance above the rim it is ground missing under an overpass (ground_under_elevated)
        holed = grid(0, 10, 0, 10, skip=lambda x, y: 4 < x < 6 and 4 < y < 6)
        deck = grid(3, 7, 3, 7, z=6.0)
        r = subs(coverage.run(scene_from_features([F("t", "terrain", holed),
                                                   F("d", "road", deck, bgt_level=1)]), POL))
        self.assertEqual(r["ground_holes"]["status"], "PASS")
        self.assertEqual(r["ground_under_elevated"]["status"], "FAIL")
        self.assertAlmostEqual(r["ground_under_elevated"]["measured"]["elevated_only_m2"], 4.0, places=6)


# ---------------------------------------------------------------- CONTINUITY + CONNECTIVITY
def bridge_scene(deck_z, x_start=10.0, extra=()):
    a = F("a", "road", grid(0, 10, 0, 4), bgt_level=0)
    b = F("b", "road", grid(x_start, x_start + 10, 0, 4, z=deck_z), bgt_level=1)
    return scene_from_features([a, b, *extra])


class Continuity(unittest.TestCase):
    def test_step_at_bridge_end_flagged(self):
        r = subs(continuity.run(bridge_scene(0.5), POL))
        self.assertEqual(r["bridge_end_steps"]["status"], "FAIL")
        self.assertAlmostEqual(r["bridge_end_steps"]["measured"]["max_step_m"], 0.5, places=9)
        be = r["bridge_ends"]
        self.assertEqual(be["status"], "FAIL")
        self.assertTrue(be["findings"][0]["floating"])
        self.assertIsNone(be["findings"][0]["gap"])          # touching neighbour is a step, not a gap

    def test_ramp_clean_control(self):
        r = subs(continuity.run(bridge_scene(lambda x, y: 0.05 * (x - 10)), POL))
        self.assertEqual(r["bridge_end_steps"]["status"], "PASS")
        self.assertEqual(r["bridge_ends"]["status"], "PASS")
        self.assertEqual(r["bridge_end_steps"]["measured"]["max_step_m"], 0.0)

    def test_floating_deck_with_gap(self):
        r = subs(continuity.run(bridge_scene(0.3, x_start=10.4), POL))
        be = r["bridge_ends"]["findings"][0]
        self.assertTrue(be["floating"])
        self.assertAlmostEqual(be["gap"]["min_gap_m"], 0.4, places=6)
        c = subs(connectivity.run(bridge_scene(0.3, x_start=10.4), POL))
        self.assertEqual(c["drivable_graph"]["status"], "FAIL")
        self.assertEqual(c["drivable_graph"]["measured"]["isolated_elevated_components"], 1)

    def test_high_floating_slab_is_floating_not_landing(self):
        r = subs(continuity.run(bridge_scene(9.0), POL))
        self.assertEqual(r["bridge_end_steps"]["measured"]["joints_ge_passage_clearance"], 1)
        self.assertEqual(r["bridge_ends"]["status"], "FAIL")
        self.assertAlmostEqual(r["bridge_ends"]["findings"][0]["min_end_step_m"], 9.0, places=9)

    def test_tunnel_below_coincident_boundary_is_not_a_joint(self):
        # a bore floor 20 m below terrain whose outline coincides with terrain boundaries: stacked, not adjacent
        t1 = F("t1", "terrain", grid(0, 10, 0, 4), level=0)
        t2 = F("t2", "terrain", grid(0, 10, 4, 8), level=0)
        tr = F("tr", "tunnel_road", grid(0, 10, 0, 4, z=-20.0), level=-1)
        r = subs(continuity.run(scene_from_features([t1, t2, tr]), POL))
        self.assertEqual(r["joint_census"]["measured"]["by_kind"]["portal"], 0)
        self.assertEqual(r["walkable_steps"]["status"], "PASS")

    def test_same_side_coincident_edges_are_not_joints(self):
        # deck over a road, deck side edges on the road side edges (BGT-style shared outline): stacked, not abutting
        a = F("a", "road", grid(0, 20, 0, 4), bgt_level=0)
        b = F("b", "road", grid(5, 15, 0, 4, z=6.0), bgt_level=1)
        r = subs(continuity.run(scene_from_features([a, b]), POL))
        self.assertEqual(r["joint_census"]["measured"]["by_kind"]["bridge_end"], 0)
        self.assertGreater(r["joint_census"]["measured"]["excluded_matches"]["same_side"], 0)

    def test_road_road_step_and_grade_break(self):
        a = F("a", "road", grid(0, 10, 0, 4))
        b = F("b", "road", grid(10, 20, 0, 4, z=lambda x, y: 0.2 + 0.0 * x))
        r = subs(continuity.run(scene_from_features([a, b]), POL))
        self.assertEqual(r["road_road_steps"]["status"], "FAIL")
        c = F("c", "road", grid(10, 20, 0, 4, z=lambda x, y: 0.10 * (x - 10)))
        r = subs(continuity.run(scene_from_features([a, c]), POL))
        self.assertEqual(r["road_road_steps"]["measured"]["joints_over_step"], 0)
        self.assertAlmostEqual(r["road_road_steps"]["measured"]["max_grade_break"], 0.10, places=9)
        self.assertEqual(r["road_road_steps"]["status"], "FAIL")          # 10 % break > 5 % policy

    def test_centreline_offset(self):
        a = F("a", "road", grid(0, 10, 0, 4))
        c = F("c", "road_centerline", (np.zeros((0, 3)), np.zeros((0, 3), np.int64)))   # M3-T3: class-selected lines
        a = [a, c]
        s = scene_from_features(a, lines={"c": np.array([[0.5, 2, 0.0], [9.5, 2, 0.0]])})
        self.assertEqual(subs(continuity.run(s, POL))["centreline_profile"]["status"], "PASS")
        s = scene_from_features(a, lines={"c": np.array([[0.5, 2, 1.0], [9.5, 2, 1.0]])})
        self.assertEqual(subs(continuity.run(s, POL))["centreline_profile"]["status"], "FAIL")


# ---------------------------------------------------------------- CLEARANCE
class Clearance(unittest.TestCase):
    def scene(self, underside):
        road = F("r", "road", grid(0, 20, 0, 4))
        deck = F("d", "bridge_structure", slab(5, 15, -2, 6, underside + 1.0, underside), level=1)
        rel = [{"relation_id": "x", "kind": "crossing", "over": "d", "under": "r", "min_clearance_mm": 150}]
        return scene_from_features([road, deck], relations=rel)

    def test_low_deck_fails_declared_and_headroom(self):
        r = subs(clearance.run(self.scene(0.10), POL))
        self.assertEqual(r["declared_crossings"]["status"], "FAIL")
        self.assertAlmostEqual(r["declared_crossings"]["findings"][0]["min_clearance_m"], 0.10, places=9)
        self.assertEqual(r["road_headroom"]["status"], "FAIL")

    def test_clean_control(self):
        r = subs(clearance.run(self.scene(4.5), POL))
        self.assertEqual(r["declared_crossings"]["status"], "PASS")
        self.assertEqual(r["road_headroom"]["status"], "PASS")
        self.assertEqual(r["bridge_support"]["status"], "FAIL")          # no piers, no abutment: floating slab

    def test_tunnel_cover(self):
        ground = F("g", "terrain", grid(0, 20, 0, 10, z=10.0))
        bore_ok = F("b", "tunnel_bore", slab(5, 15, 2, 8, 6.0, 0.0), level=-1)
        r = subs(clearance.run(scene_from_features([ground, bore_ok]), POL))
        self.assertEqual(r["tunnel_cover"]["status"], "PASS")
        bore_bad = F("b", "tunnel_bore", slab(5, 15, 2, 8, 9.8, 3.8), level=-1)
        r = subs(clearance.run(scene_from_features([ground, bore_bad]), POL))
        self.assertEqual(r["tunnel_cover"]["status"], "FAIL")
        self.assertAlmostEqual(r["tunnel_cover"]["findings"][0]["min_cover_m"], 0.2, places=9)


# ---------------------------------------------------------------- GROUND CONTACT
class GroundContact(unittest.TestCase):
    def scene(self, base):
        terr = grid(0, 20, 0, 20, skip=lambda x, y: 8 < x < 12 and 8 < y < 12)
        return scene_from_features([F("t", "terrain", terr), F("b", "building", prism(8, 12, 8, 12, base, 9.0))])

    def test_below_ground_floating_and_clean(self):
        r = subs(ground.run(self.scene(0.0), POL))
        self.assertEqual(r["buildings_ground"]["status"], "PASS")
        r = subs(ground.run(self.scene(-1.0), POL))
        self.assertEqual(r["buildings_ground"]["status"], "FAIL")
        self.assertEqual(r["buildings_ground"]["findings"][0]["flags"], ["sunk"])
        self.assertAlmostEqual(r["buildings_ground"]["findings"][0]["sink_m"], 1.0, places=9)
        r = subs(ground.run(self.scene(0.3), POL))
        self.assertEqual(r["buildings_ground"]["findings"][0]["flags"], ["floating"])

    def test_slope_does_not_bias_contact(self):
        # base at the lowest outline ground on a 50 % slope: no floating flag (probes on the outline, not outside)
        terr = grid(0, 20, 0, 20, z=lambda x, y: 0.5 * x, skip=lambda x, y: 8 < x < 12 and 8 < y < 12)
        s = scene_from_features([F("t", "terrain", terr), F("b", "building", prism(8, 12, 8, 12, 4.0, 12.0))])
        self.assertEqual(subs(ground.run(s, POL))["buildings_ground"]["status"], "PASS")


def _legacy_o3col_v1(feats, frame):
    """The pre-BIN-1 collision layout (o3col v1: f64 ENU unshared, per-triangle surface index), for reader tests."""
    import struct
    from compiler import canon
    feats = sorted((f for f in feats if len(f["triangles"])), key=lambda f: f["feature_id"])
    V = np.concatenate([frame.ecef_q_to_local(f["positions_q"]) for f in feats]).astype("<f8")
    off = np.cumsum([0] + [len(f["positions_q"]) for f in feats])
    T = np.concatenate([np.asarray(f["triangles"]) + off[i] for i, f in enumerate(feats)]).astype("<u4")
    S = np.concatenate([np.full(len(f["triangles"]), i) for i, f in enumerate(feats)]).astype("<u4")
    header = canon.canonical_bytes({"format": "collision-o3col-real@1", "frame": frame.digest, "n_vertices": len(V),
                                    "n_triangles": len(T), "surfaces": [{"index": i, "feature_id": f["feature_id"],
                                                                         "class": f["class"]}
                                                                        for i, f in enumerate(feats)]})
    header += b" " * ((8 - (len(header) + 12) % 8) % 8)
    return b"O3ECOL\x00\x01" + struct.pack("<I", len(header)) + header + V.tobytes() + T.tobytes() + S.tobytes()


def _synthetic_release(rel, feats, frame, legacy):
    from compiler import canon, product_formats
    from compiler.real import products_real
    rel.mkdir()
    recs = [{"schema": "o3e.feature", "schema_version": 1, "frame": frame.digest, "observations": [],
             "assertions": [], **dict(f, positions_q=f["positions_q"].ravel().tolist(),
                                      triangles=f["triangles"].ravel().tolist())} for f in feats]
    files = {"visual.glb": products_real.visual_glb(feats, frame), "provenance.json": json.dumps({"relations": []}).encode()}
    if legacy:
        files["collision.o3col"] = _legacy_o3col_v1(feats, frame)
        files["features.json"] = canon.canonical_bytes({"schema": "o3e.feature", "schema_version": 1,
                                                        "collection": True, "features": recs})
    else:
        files["collision.o3col"] = products_real.collision_o3col(feats, frame)
        files["features.arrow"] = product_formats.features_arrow([canon.canonical_bytes(r) for r in recs],
                                                                 frame.to_record())
    for n, b in files.items():
        (rel / n).write_bytes(b)
    man = {"region": "synthetic", "frame": {"digest": frame.digest, "record": frame.to_record()},
           "products": {n: {"digest": "sha256:" + hashlib.sha256(b).hexdigest(), "size": len(b)}
                                  for n, b in files.items()}}
    (rel / "manifest.json").write_text(json.dumps(man))
    return rel


# ---------------------------------------------------------------- end-to-end release (real writers)
class EndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from compiler.coordinates import frame_from_geodetic
        from compiler.real import products_real
        cls._td = tempfile.TemporaryDirectory(prefix="o3e-val1-", dir=TMP)
        cls.root = Path(cls._td.name)
        frame = frame_from_geodetic(51.9, 4.48, 0.0)
        feats = []
        for fid, cls_, (V, T), attrs in (
                ("f-1", "road", grid(0, 10, 0, 4), [["bgt_level", 0], ["material", "asphalt"]]),
                ("f-2", "road", grid(10, 20, 0, 4, z=0.5), [["bgt_level", 1], ["material", "asphalt"]]),
                ("f-3", "terrain", grid(0, 20, 4, 10), [["bgt_level", 0], ["material", "grass"]])):
            feats.append({"feature_id": fid, "class": cls_, "kind": "INFERRED", "attributes": attrs,
                          "external_keys": [["test", fid]], "positions_q": frame.local_to_ecef_q(V), "triangles": T})
        cls.rel = _synthetic_release(cls.root / "rel", feats, frame, legacy=False)
        cls.rel_legacy = _synthetic_release(cls.root / "rel_v1", feats, frame, legacy=True)

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def test_cache_warm_equals_cold_across_dependency_changes(self):
        """EDGE-1 / M2-R2-08: shared decoder code, runtime identity, effective policy and raw-source availability /
        identity are part of every key: after each change the warm run recomputes and equals a cold run."""
        from unittest import mock
        from compiler.validate import run as R
        from compiler.validate import sources as S
        cache = self.root / "cache_r208"
        strip = lambda r: [{k: v for k, v in c.items() if k not in ("cache", "cache_key", "profile")}  # noqa: E731
                           for c in r["checks"]]
        chk = ["geometry", "source_fidelity"]
        self.assertEqual([c["cache"] for c in validate_release(self.rel, chk, cache_dir=cache)["checks"]], ["MISS"] * 2)
        self.assertEqual([c["cache"] for c in validate_release(self.rel, chk, cache_dir=cache)["checks"]], ["HIT"] * 2)
        with mock.patch.object(R, "shared_code_digest", lambda: {"compiler/product_formats.py": "sha256:changed"}):
            self.assertEqual([c["cache"] for c in validate_release(self.rel, chk, cache_dir=cache)["checks"]],
                             ["MISS"] * 2)
        with mock.patch.object(R, "runtime_identity", lambda: {"pyarrow": "0.0-other"}):
            self.assertEqual([c["cache"] for c in validate_release(self.rel, chk, cache_dir=cache)["checks"]],
                             ["MISS"] * 2)
        # a policy field no check lists in POLICY_FIELDS still changes every key (effective policy = whole record)
        r = validate_release(self.rel, ["geometry"], policy=Policy(open_surface_classes=("structure", "x")),
                             cache_dir=cache)
        self.assertEqual(r["checks"][0]["cache"], "MISS")
        # raw source availability / identity: a region with a raw file the fidelity check reads
        with tempfile.TemporaryDirectory(prefix="o3e-r208-", dir=TMP) as td:
            raw = Path(td) / "raw" / "x.json"
            raw.parent.mkdir(parents=True)
            raw.write_text("{}")
            regions = dict(S.REGIONS, synthetic={"crs": "EPSG:28992", "bbox_key": "bbox_rd_mm",
                                                 "files": {"bgt_wegdeel": "raw/x.json"}})
            with mock.patch.dict(os.environ, {S.DATA_ROOT_ENV: td}), mock.patch.object(S, "REGIONS", regions):
                cold = validate_release(self.rel, ["source_fidelity"], cache_dir=None)
                w1 = validate_release(self.rel, ["source_fidelity"], cache_dir=cache)
                self.assertEqual(strip(w1), strip(cold))
                self.assertEqual(validate_release(self.rel, ["source_fidelity"], cache_dir=cache)["checks"][0]["cache"],
                                 "HIT")
                raw.write_text('{"altered": 1}')                      # altered after the warm run
                w2 = validate_release(self.rel, ["source_fidelity"], cache_dir=cache)
                self.assertEqual(w2["checks"][0]["cache"], "MISS")
                self.assertEqual(strip(w2), strip(validate_release(self.rel, ["source_fidelity"], cache_dir=None)))
                raw.unlink()                                          # removed
                self.assertEqual(validate_release(self.rel, ["source_fidelity"], cache_dir=cache)["checks"][0]["cache"],
                                 "MISS")
                raw.write_text("{}")                                  # restored: the original key (and verdict) again
                w3 = validate_release(self.rel, ["source_fidelity"], cache_dir=cache)
                self.assertEqual(w3["checks"][0]["cache"], "HIT")
                self.assertEqual(strip(w3), strip(cold))

    def test_release_consistency_cache_and_integrity(self):
        cache = self.root / "cache"
        r1 = validate_release(self.rel, ["geometry", "continuity"], cache_dir=cache)
        self.assertEqual(r1["integrity"]["status"], "PASS")
        g = subs(r1["checks"][0]["subchecks"])
        self.assertEqual(g["product_consistency"]["status"], "PASS")
        self.assertEqual(g["product_consistency"]["measured"]["collision_max_abs_err_m"], 0.0)
        c = subs(r1["checks"][1]["subchecks"])
        self.assertAlmostEqual(c["bridge_end_steps"]["measured"]["max_step_m"], 0.5, delta=2e-5)   # quanta
        self.assertEqual([x["cache"] for x in r1["checks"]], ["MISS", "MISS"])
        r2 = validate_release(self.rel, ["geometry", "continuity"], cache_dir=cache)
        self.assertEqual([x["cache"] for x in r2["checks"]], ["HIT", "HIT"])
        self.assertEqual(r2["checks"][1]["subchecks"], r1["checks"][1]["subchecks"])
        r3 = validate_release(self.rel, ["continuity"], policy=Policy(step_max_m=0.6), cache_dir=cache)
        self.assertEqual(r3["checks"][0]["cache"], "MISS")                    # policy is part of the key
        # corrupt cache entry -> recomputed, never trusted
        for p in cache.glob("*.json"):
            p.write_text('{"key": "sha256:00", "result": {}}')
        r4 = validate_release(self.rel, ["geometry"], cache_dir=cache)
        self.assertEqual(r4["checks"][0]["cache"], "MISS")
        # tampered product -> integrity FAIL, no verdicts
        bad = self.root / "bad"
        bad.mkdir()
        for p in self.rel.iterdir():
            (bad / p.name).write_bytes(p.read_bytes())
        b = bytearray((bad / "collision.o3col").read_bytes())
        b[-5] ^= 1
        (bad / "collision.o3col").write_bytes(bytes(b))
        r5 = validate_release(bad, None, cache_dir=cache)
        self.assertEqual(r5["status"], "FAIL")
        self.assertEqual(r5["integrity"]["status"], "FAIL")
        self.assertEqual(r5["checks"], [])

    def test_legacy_v1_release_reads_to_the_same_scene_and_verdicts(self):
        """BIN-1: old baselines (features.json v1 + o3col v1) stay readable; the judged geometry and verdicts are
        identical to the v2 products of the same features (format change only)."""
        from compiler.validate.artifacts import artifact_digests, load_scene
        a = load_scene(self.rel, artifact_digests(self.rel))
        b = load_scene(self.rel_legacy, artifact_digests(self.rel_legacy))
        self.assertEqual((a.meta["feature_product"], b.meta["feature_product"]), ("features.arrow", "features.json"))
        self.assertEqual(a.fids, b.fids)
        self.assertTrue(np.array_equal(a.V[a.T], b.V[b.T]))            # same triangles, same doubles, exactly
        self.assertTrue(np.array_equal(a.S, b.S))
        self.assertLess(len(a.V), len(b.V))                             # v2 welds shared quanta
        ra = validate_release(self.rel, ["geometry", "continuity"], cache_dir=self.root / "c2")
        rb = validate_release(self.rel_legacy, ["geometry", "continuity"], cache_dir=self.root / "c1")
        for ca, cb in zip(ra["checks"], rb["checks"]):
            self.assertEqual([(x["id"], x["status"]) for x in ca["subchecks"]],
                             [(x["id"], x["status"]) for x in cb["subchecks"]])

    def test_corrupt_or_unknown_version_products_fail_integrity(self):
        from compiler.validate.artifacts import IntegrityError, load_scene
        for fname, mutate in (("features.arrow", lambda b: b[: len(b) // 2]),                 # truncated
                              ("collision.o3col", lambda b: b[:-4]),                          # truncated
                              ("collision.o3col", lambda b: b[:7] + b"\x09" + b[8:])):       # unknown version
            bad = self.root / f"bad-{fname}-{len(list(self.root.iterdir()))}"
            bad.mkdir()
            for p in self.rel.iterdir():
                (bad / p.name).write_bytes(p.read_bytes())
            (bad / fname).write_bytes(mutate((bad / fname).read_bytes()))
            with self.assertRaises(IntegrityError):
                load_scene(bad, {})


if __name__ == "__main__":
    unittest.main()
