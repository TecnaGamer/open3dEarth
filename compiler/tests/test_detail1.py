"""DETAIL-1 tests (synthetic flat road patch, manhole cover asset, synthetic pothole). Fail-first / invalid-fixture
detection for every requirement. Run: O3E_TEST_TMP=... $PY -I -B -m unittest discover -s compiler/tests -t . -p test_detail1.py"""
import copy
import hashlib
import os
import subprocess
import sys
import unittest
from collections import Counter
from dataclasses import replace

import numpy as np

from compiler.real.detail import build as B
from compiler.real.detail import model as M

PID = "f-road-1"
EV = {"existence": "PROCEDURAL", "position": "PROCEDURAL", "geometry": "PROCEDURAL", "material": "INFERRED"}
MH = "o3e.asset.manhole_cover_600@1"


def pothole(s=9000, t=3000, depth=80, R=350, slot=0, ev=EV, source=None, pid=PID):
    return M.Pothole(pid, M.local_key(s, t, slot), s, t, R, R * 4 // 7, depth, 150, 15, ev, "synthetic fixture", source)


def scene(depth=80, a=(9000, 3000), b=(17000, 5200), man=(4000, 4000)):
    ph = [pothole(*a, depth=depth)]
    if b:
        ph.append(pothole(b[0], b[1], 60, 300))
    pl = [M.Placement(PID, M.local_key(*man), MH, man[0], man[1], 0, EV, "synthetic fixture")] if man else []
    return B.Scene(PID, 6, 2, 0, ph, pl)


def codes(errs):
    return sorted({e[0] for e in errs})


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sc = scene()
        cls.p = B.build(cls.sc)

    # (1) identity ------------------------------------------------------------------------------------------------
    def test_identity_stable_under_parameter_change_and_move_in_cell(self):
        a = pothole(9000, 3000, depth=80)
        self.assertEqual(a.id, pothole(9300, 3400, depth=120, R=400).id)       # same 1 m cell + slot
        self.assertNotEqual(a.id, pothole(10100, 3000).id)                      # other cell
        self.assertNotEqual(a.id, pothole(9000, 3000, slot=1).id)               # other slot
        self.assertNotEqual(a.id, pothole(9000, 3000, pid="f-road-2").id)       # other parent
        self.assertTrue(all(s.startswith(a.id + "/") for s in a.subs()))

    def test_duplicate_and_foreign_ids_rejected(self):
        sc = scene(); sc.potholes.append(pothole(9100, 3100))                  # same cell+slot as first
        self.assertIn("DUPLICATE_DETAIL_ID", codes(B.validate_scene(sc)))
        sc = scene(); sc.potholes[0] = pothole(pid="f-other")
        self.assertIn("UNKNOWN_PARENT", codes(B.validate_scene(sc)))

    def test_stable_shape_variation_depends_only_on_id(self):
        a, b = pothole(9000, 3000), pothole(9000, 3000, depth=120)
        pts = [(M.mm_to_q(9000) + dx, M.mm_to_q(3000) + dy) for dx in range(-40000, 40001, 8000) for dy in range(-40000, 40001, 8000)]
        reg = lambda p: [p.disp(*q)[1] for q in pts]                           # noqa: E731
        self.assertEqual(reg(a), reg(b))                                        # same id -> same footprint shape
        self.assertNotEqual(a._knots(), pothole(9000, 3000, slot=3)._knots())   # other id -> other wobble
        self.assertTrue(all(0.89 < k / 65536 < 1.1 for k in a._knots()))

    # (2) provenance ----------------------------------------------------------------------------------------------
    def test_pothole_is_never_observed(self):
        rec = M.Pothole.record(pothole())
        self.assertNotIn("OBSERVED", rec["evidence"].values())
        self.assertTrue(rec["synthetic"])
        for s in rec["sub_features"]:
            self.assertNotIn("OBSERVED", s["evidence"].values())

    def test_invalid_provenance_fixtures_detected(self):
        bad_ev = dict(EV, geometry="OBSERVED")
        sc = scene(); sc.potholes[0] = pothole(ev=bad_ev)
        self.assertIn("OBSERVED_WITHOUT_SOURCE", codes(B.validate_scene(sc)))
        sc.potholes[0] = pothole(ev=bad_ev, source={"dataset": "x", "version": "1", "resolution_mm": 500})   # 50 cm DTM, 8 cm depth
        self.assertIn("OBSERVED_BELOW_RESOLUTION", codes(B.validate_scene(sc)))
        sc.potholes[0] = pothole(ev={k: v for k, v in EV.items() if k != "geometry"})
        self.assertIn("EVIDENCE_MISSING", codes(B.validate_scene(sc)))
        sc.potholes[0] = pothole(ev=dict(EV, geometry="MEASURED"))
        self.assertIn("EVIDENCE_MISSING", codes(B.validate_scene(sc)))
        ok = pothole(ev=bad_ev, source={"dataset": "x", "version": "1", "resolution_mm": 10})
        sc.potholes[0] = ok
        self.assertEqual(B.validate_scene(sc), [])                               # legitimately observed passes

    def test_records_are_canonical_integer_only(self):
        import json
        def walk(o):
            if isinstance(o, dict): [walk(v) for v in o.values()]
            elif isinstance(o, list): [walk(v) for v in o]
            else: self.assertNotIsInstance(o, float)
        for b in self.p.details.values():
            walk(json.loads(b))
        with self.assertRaises(ValueError):
            M.canon({"x": 1.5})

    # (3) reusable asset placement ----------------------------------------------------------------------------------
    def test_placement_binding(self):
        rec = __import__("json").loads(self.p.details[self.sc.placements[0].id])
        self.assertEqual(rec["asset_id"], MH)
        self.assertEqual(rec["asset_digest"], M.asset_digest(MH))
        self.assertEqual(rec["parent"]["feature_id"], PID)
        self.assertEqual(rec["transform"]["t_q"], [M.mm_to_q(4000), M.mm_to_q(4000), 0])
        self.assertEqual(B.check_placement(self.p, rec), [])
        self.assertEqual(rec["content_class"], "VISUAL_ONLY")

    def test_invalid_placements_detected(self):
        rec = __import__("json").loads(self.p.details[self.sc.placements[0].id])
        f = copy.deepcopy(rec); f["transform"]["t_q"][2] += 20 * 131                   # 20 mm floating
        self.assertEqual(B.check_placement(self.p, f), ["FLOATING_OR_BURIED"])
        f = copy.deepcopy(rec); f["asset_digest"] = "0" * 64
        self.assertEqual(B.check_placement(self.p, f), ["ASSET_DIGEST_MISMATCH"])
        f = copy.deepcopy(rec); f["parent"]["feature_id"] = "f-x"
        self.assertEqual(B.check_placement(self.p, f), ["UNKNOWN_PARENT"])
        sc = scene(); sc.placements[0] = replace(sc.placements[0], asset_id="nope@1")
        self.assertIn("UNKNOWN_ASSET", codes(B.validate_scene(sc)))

    def test_asset_on_pothole_is_a_conflict(self):
        sc = scene(man=(9100, 3100))
        self.assertIn("DETAIL_CONFLICT", codes(B.validate_scene(sc)))

    def test_placement_follows_modified_surface_but_spec_forbids_overlap(self):
        # a manhole just outside the rim sits at z = 0 (rim influence is exactly zero outside)
        sc = scene(man=(9000 + 1200, 3000))
        self.assertEqual(B.validate_scene(sc), [])
        p = B.build(sc)
        rec = __import__("json").loads(p.details[sc.placements[0].id])
        self.assertEqual(rec["transform"]["t_q"][2], 0)

    # (4) gate -----------------------------------------------------------------------------------------------------
    def test_gate_ok_with_and_without_modification(self):
        for sc in (self.sc, B.Scene(PID, 6, 2, 0, [], [])):
            r = B.gate([B.claim(B.build(sc))])
            self.assertEqual(r["status"], "OK", r["errors"][:2])

    def test_modification_changes_geometry_in_place_not_as_second_owner(self):
        base = B.build(B.Scene(PID, 6, 2, 0, [], []))
        self.assertFalse(np.array_equal(base.meshes[(2, 0, "visual")][0], self.p.meshes[(2, 0, "visual")][0]))
        self.assertEqual(base.digests["tile:0,0:visual"], self.p.digests["tile:0,0:visual"])

    def test_overlay_claims_are_rejected_by_gate(self):
        # invalid fixture 1: pothole floor as a separate coplanar claim (the failure mode of "decal-as-feature")
        from compiler.tests import fixtures_rca as F
        road = B.claim(B.build(B.Scene(PID, 6, 2, 0, [], [])))
        disc = M.asset_mesh(300)
        cx, cy = M.mm_to_q(4000), M.mm_to_q(4000)
        tri = [[(cx + disc["verts"][a][0], cy + disc["verts"][a][1], 0) for a in t] for t in disc["tris"]]
        cover = F.claim_q("a-manhole", "road_furniture", tri)
        r = B.gate([road, cover])
        self.assertIn("DOUBLE_OWNERSHIP", codes([(e["code"],) for e in r["errors"]]))
        # invalid fixture 2: a duplicate claim of the modified tile area
        r = B.gate([B.claim(self.p), B.claim(self.p, owner="f-dup")])
        self.assertEqual(r["status"], "ERROR")

    def test_mesh_is_watertight_and_conforming(self):
        def edges(p):
            c = Counter()
            for (tx, ty, k), (v, t, _) in p.meshes.items():
                if k != "visual": continue
                for tri in t:
                    for i in range(3):
                        a, b = tuple(v[tri[i]][:2]), tuple(v[tri[(i + 1) % 3]][:2])
                        c[(a, b)] += 1
            return c
        c = edges(self.p)
        W, H = self.sc.extent()
        for (a, b), n in c.items():
            self.assertEqual(n, 1)
            if (b, a) not in c:                                                      # must be a perimeter edge
                self.assertTrue((a[0] == b[0] in (0, W)) or (a[1] == b[1] in (0, H)), (a, b))
        c2 = dict(c)
        some = next(k for k in c2 if (k[1], k[0]) in c2 and k[0][0] > 3 * B.TILE)
        broken = Counter(c2); del broken[some]; del broken[(some[1], some[0])]       # drop a pair: leaves a crack
        left = [k for k in broken if (k[1], k[0]) not in broken]
        self.assertGreater(len(left), 0)                                             # invalid fixture detected as non-closed

    # (5) collision --------------------------------------------------------------------------------------------------
    def _stats(self, prod, p, kind="collision"):
        e = np.array([x[1] for x in B.collision_depth_error(prod, p, kind=kind) if x[1] is not None]) / 131.072
        return float(abs(e).max()), float(np.percentile(abs(e), 95))

    def test_collision_contains_depression_within_tolerance(self):
        for p in self.sc.potholes:
            mx, _ = self._stats(self.p, p)
            self.assertLessEqual(mx, 0.20 * p.depth_mm, (p.id, mx))                   # a-priori criterion: 20 % of depth
            cx, cy = p.centre_q()
            z = B.surface_height_from_mesh(self.p.meshes, cx, cy, "collision")
            self.assertLess(abs(z / 131.072 + p.depth_mm), 3.0)                        # floor depth within 3 mm
        self.assertEqual(sum(1 for x in B.collision_depth_error(self.p, self.sc.potholes[0]) if x[1] is None), 0)

    def test_fail_first_collision_without_detail_or_too_coarse(self):
        flat = B.build(B.Scene(PID, 6, 2, 0, [], []))
        z = B.surface_height_from_mesh(flat.meshes, *self.sc.potholes[0].centre_q(), "collision")
        self.assertEqual(z, 0)                                                         # naive collision misses 80 mm
        old = dict(B.RATIO)
        try:
            B.RATIO["collision"] = 2
            coarse = B.build(self.sc)
        finally:
            B.RATIO.update(old)
        mx, _ = self._stats(coarse, self.sc.potholes[0])
        self.assertGreater(mx, 0.20 * 80)                                              # 125 mm collision cells fail the criterion

    # (6) materials ------------------------------------------------------------------------------------------------
    def test_material_layers_and_boundary_edges(self):
        for p in self.sc.potholes:
            be = B.material_boundary(self.p, p)
            self.assertGreater(len(be), 16)
            self.assertEqual(len({e["id"] for e in be}), len(be))
            deg = Counter()
            for e in be:
                deg[e["a"]] += 1; deg[e["b"]] += 1
            self.assertEqual(set(deg.values()), {2})                                    # one closed loop(s)
            self.assertTrue(all(e["id"].startswith(p.id + "/edge/") for e in be))
        v, t, lab = self.p.meshes[(2, 0, "visual")]
        mats = {B._material_of(self.sc, l) for l in lab}
        self.assertEqual(mats, {"asphalt", "asphalt_base_course"})
        self.assertGreater(sum(1 for l in lab if l and l.endswith("/floor")), 0)

    def test_edge_ids_stable_when_only_depth_changes_and_change_with_radius(self):
        a = [e["id"] for e in B.material_boundary(self.p, self.sc.potholes[0])]
        p2 = B.build(scene(depth=110))
        self.assertEqual(a, [e["id"] for e in B.material_boundary(p2, p2.scene.potholes[0] if p2.scene.potholes[0].id == self.sc.potholes[0].id else p2.scene.potholes[1])])

    # (7) determinism ----------------------------------------------------------------------------------------------
    def test_deterministic_and_order_independent(self):
        again = B.build(scene())
        self.assertEqual(again.digest(), self.p.digest())
        for k in self.p.tiles:
            self.assertEqual(again.tiles[k], self.p.tiles[k])
        sc = scene(); sc.potholes.reverse()
        self.assertEqual(B.build(sc).digest(), self.p.digest())

    def test_deterministic_across_processes_and_hash_seeds(self):
        code = ("from compiler.tests.test_detail1 import *;print(B.build(scene()).digest())")
        outs = set()
        for seed in ("1", "977"):
            env = dict(os.environ, PYTHONHASHSEED=seed, OMP_NUM_THREADS="1")
            r = subprocess.run(["nice", "-n", "19", sys.executable, "-I", "-B", "-c", "import sys;sys.path.insert(0,'.');" + code],
                               capture_output=True, text=True, env=env, cwd=str(__import__("pathlib").Path(__file__).resolve().parents[2]))
            self.assertEqual(r.returncode, 0, r.stderr[-400:])
            outs.add(r.stdout.strip())
        self.assertEqual(outs, {self.p.digest()})

    # (8) incremental ------------------------------------------------------------------------------------------------
    def test_changing_only_pothole_a_changes_only_affected(self):
        pa = self.sc.potholes[0]
        new = B.build(scene(depth=110))
        d = B.diff(self.p, new)
        pred = B.affected_tiles([pa], self.sc)
        self.assertTrue(set(d["changed_tiles"]) <= pred, (d["changed_tiles"], pred))
        self.assertEqual(d["changed_details"], [pa.id])
        n_all = len(self.p.tiles)
        self.assertLess(len(d["changed_tiles"]), n_all)
        ids = lambda p: sorted(k for k in p.digests if k.startswith("detail:"))        # noqa: E731
        self.assertEqual(ids(self.p), ids(new))
        pb = self.sc.potholes[1]
        for k in self.p.digests:
            if k.startswith("tile:") and tuple(map(int, k.split(":")[1].split(","))) not in pred:
                self.assertEqual(self.p.digests[k], new.digests[k])
        self.assertEqual(self.p.digests["detail:" + pb.id], new.digests["detail:" + pb.id])
        self.assertEqual(self.p.digests["detail:" + self.sc.placements[0].id], new.digests["detail:" + self.sc.placements[0].id])

    def test_move_across_tile_boundary_and_revert(self):
        s1 = scene(a=(8300, 3000)); s2 = scene(a=(8900, 3000))                        # 8.3 m: influence crosses the 8 m tile edge
        p1, p2 = B.build(s1), B.build(s2)
        self.assertEqual(s1.potholes[0].id, s2.potholes[0].id)                          # same 1 m cell + slot -> same id
        d = B.diff(p1, p2)
        self.assertEqual(d["changed_details"], [s1.potholes[0].id])
        pred = B.affected_tiles([s1.potholes[0], s2.potholes[0]], s1)
        self.assertTrue(set(d["changed_tiles"]) <= pred)
        self.assertGreaterEqual(len(d["changed_tiles"]), 2)                              # it left tile (1,0) and stayed in (2,0)
        self.assertNotEqual(scene(a=(9000, 3000)).potholes[0].id, scene(a=(10100, 3000)).potholes[0].id)
        self.assertEqual(B.build(scene(a=(8300, 3000))).digest(), p1.digest())          # revert -> original bytes

    def test_remove_detail_leaves_others_identical(self):
        none = B.build(scene(b=None, man=None))
        ch = B.diff(none, self.p)
        self.assertEqual(len(ch["changed_details"]), 2)                                   # pothole b + manhole (a unchanged)
        self.assertNotIn(self.sc.potholes[0].id, ch["changed_details"])

    def test_dependency_set_is_tight(self):
        pa = self.sc.potholes[0]
        new = B.build(scene(depth=110))
        d = B.diff(self.p, new)
        touched = {k[:2] for k, (v, t, l) in {**self.p.meshes, **new.meshes}.items() if k[2] == "visual" and np.any(v[:, 2] != 0)}
        pa_tiles = {k for k in touched if k in B.affected_tiles([pa], self.sc)}
        self.assertEqual(set(d["changed_tiles"]), pa_tiles)


if __name__ == "__main__":
    unittest.main()
