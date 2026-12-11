"""ACC-2 / ACC-3 tests: shape fallback ladder and form-aware G3 (compiler/adapters/beamng/lidar_shapes.py, research/places/acc2/DESIGN.md).
Synthetic fixtures only (DEMO-10 street release, LIDAR-1 cloud builder).

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_acc2.py
"""
import copy
import hashlib
import itertools
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters")]

from beamng import lidar_shapes as LS  # noqa: E402
from beamng.release import Release  # noqa: E402
from compiler.tests import test_demo10 as T10  # noqa: E402
from compiler.tests import test_demo14 as T14  # noqa: E402
from compiler.tests import test_lidar1 as T1  # noqa: E402

Z0, TALL = T10.Z0, T14.TALL


def gentle_gable(x, y):
    """A shallow gable (slope 0.3 = 16.7 deg, ridge +1.05 m) whose mean height equals the released flat top Z0 + 18:
    the box is off by about 0.5 m only, so the ordinary G3 gain bar (0.5 m) refuses it."""
    return Z0 + 18.0 + 1.05 - 0.3 * np.abs(y - 19.0)


def rec(status, reasons=(), mae=0.2, lod="LoD1-like extrusion of OSM footprint", levels=None):
    return {"status": status, "reasons": list(reasons), "error_after": {"mae_m": mae}, "lod": lod,
            "levels": levels or [], "wall_planes": {"regularised": 9, "staircase": 6, "expected": None}}


MESH = (np.zeros((3, 3)), np.zeros((1, 3), np.int64))


GOLDEN_DEFAULT_SHA = "4a7f0ffe8bb79d31722ff16c379c4dd73b7a61aaf65afa3cc628b1a763ffca04"
# sha256 of building_shapes.json that the producer of git HEAD (before ACC-2) writes for this synthetic fixture with
# LS.P_PLANES: a default run must still write exactly these bytes (computed once from the HEAD source, ACC-3).


class Ladder(unittest.TestCase):
    def test_regularised_wins_when_it_passes(self):
        r, m = LS.ladder_select(rec("corrected"), "REG", rec("corrected"), "STAIR")
        self.assertEqual((m, r["rung"]), ("REG", "regularised"))

    def test_staircase_when_a1_a2_refuse_regularised(self):
        r, m = LS.ladder_select(rec("kept", ["A1 wall planes 9 > staircase 6"]), "REG", rec("corrected", mae=0.15), "STAIR")
        self.assertEqual((m, r["rung"], r["status"]), ("STAIR", "unregularised", "corrected"))
        self.assertEqual(r["ladder"]["regularised_reasons"], ["A1 wall planes 9 > staircase 6"])
        self.assertEqual(r["error_after"]["mae_m"], 0.15)

    def test_box_when_staircase_fails_a_gate(self):
        for why in ("G6 footprint changed by 0.113 m2", "G8 top above highest point", "G3 gain", "G5 not closed: x"):
            r, m = LS.ladder_select(rec("kept", ["A1 x"]), "REG", rec("kept", [why]), "STAIR")
            self.assertIsNone(m)
            self.assertEqual(r["rung"], "box")
            self.assertEqual(r["status"], "kept")
            self.assertEqual(r["ladder"]["unregularised_reasons"], [why])

    def test_box_when_no_staircase_mesh(self):
        r, m = LS.ladder_select(rec("kept", ["G1 coverage 0.1 < 0.7"]), None, rec("kept", ["G1 coverage"]), None)
        self.assertIsNone(m)
        self.assertEqual(r["rung"], "box")

    def test_staircase_record_without_mesh_is_never_shipped(self):
        r, m = LS.ladder_select(rec("kept", ["A1 x"]), "REG", rec("corrected"), None)
        self.assertIsNone(m)

    def test_extra_checks_apply_to_every_rung_in_order(self):          # ACC-3 finding 4: G7 / cap before the choice
        def extra(r, m):
            return ["G7 lane: 2 hits"] if m == "REG" else []
        r, m = LS.ladder_select(rec("corrected"), "REG", rec("corrected"), "STAIR", extra)
        self.assertEqual((m, r["rung"]), ("STAIR", "unregularised"))
        self.assertIn("G7 lane: 2 hits", r["ladder"]["regularised_reasons"])
        r, m = LS.ladder_select(rec("corrected"), "REG", rec("corrected"), "STAIR", lambda r_, m_: ["C7 cap"])
        self.assertIsNone(m)
        self.assertEqual((r["rung"], r["status"]), ("box", "kept"))
        self.assertEqual(r["ladder"]["unregularised_reasons"], ["C7 cap"])
        self.assertIn("C7 cap", r["reasons"])


class FormGain(unittest.TestCase):
    prm = dict(LS.P_PLANES, **LS.LADDER_KEYS)
    LOD1 = "LoD1-like extrusion of OSM footprint"

    def test_precondition(self):
        pitched = [(40.0, 20.0), (10.0, 0.0)]
        self.assertTrue(LS._form_gain(self.LOD1, pitched, self.prm))
        self.assertFalse(LS._form_gain(self.LOD1, [(50.0, 0.0)], self.prm))                # shell is flat
        self.assertFalse(LS._form_gain("LoD2.2", pitched, self.prm))                       # box already has a roof form
        self.assertFalse(LS._form_gain(self.LOD1, [(50.0, 10.0)], self.prm))
        self.assertFalse(LS._form_gain(self.LOD1, [], self.prm))

    def test_boundaries_are_strict_and_unrounded(self):                                    # ACC-3 finding 5 / 9
        sl, sh = self.prm["G3F_slope_deg"], self.prm["G3F_pitched_share"]
        self.assertFalse(LS._form_gain(self.LOD1, [(100.0, sl)], self.prm))                 # slope exactly at the bar
        self.assertTrue(LS._form_gain(self.LOD1, [(100.0, sl + 1e-6)], self.prm))
        self.assertFalse(LS._form_gain(self.LOD1, [(100.0, sl - 1e-6)], self.prm))
        self.assertFalse(LS._form_gain(self.LOD1, [(30.0, 30.0), (70.0, 0.0)], self.prm))   # share exactly at the bar
        self.assertTrue(LS._form_gain(self.LOD1, [(30.0 + 1e-6, 30.0), (70.0, 0.0)], self.prm))
        self.assertFalse(LS._form_gain(self.LOD1, [(30.0 - 1e-6, 30.0), (70.0 + 1e-6, 0.0)], self.prm))
        # a rounded slope of 15.0 (true 15.04 or 14.96) must be judged on its true value
        self.assertTrue(LS._form_gain(self.LOD1, [(100.0, 15.04)], self.prm))
        self.assertFalse(LS._form_gain(self.LOD1, [(100.0, 14.96)], self.prm))


class Produce(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="acc2_", dir=base))
        cls.rel = Release(T10.make_release(cls.tmp / "rel"))
        cls.lane, _ = T14.lane_of(cls.rel)
        with mock.patch.object(T1, "true_gable", gentle_gable):
            cls.cloud = T1.unclassified_cloud(cls.rel, trees=False)
        cls.cloud.select_building(LS.P_PLANES)
        cls.P_L = dict(LS.P_PLANES, **LS.LADDER_KEYS)
        cls.P_NOLADDER = dict(LS.P_PLANES, G3F_abs_m=0.2, G3F_pitched_share=0.3, G3F_slope_deg=15.0)   # form gate, no ladder
        cls.STEP = next(k for k in LS.released_buildings(cls.rel) if k.endswith("step"))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_produce(self, prm, name, **kw):
        real = LS.released_buildings

        def lod1(rel):                                    # the synthetic release has no lod attribute; Fells boxes carry this one
            out = real(rel)
            for b in out.values():
                b.lod = "LoD1-like extrusion of OSM footprint"
            return out

        with mock.patch.object(LS, "released_buildings", lod1):
            return self._produce(prm, name, **kw)

    def _produce(self, prm, name, **kw):
        return LS.produce(self.rel, self.cloud, self.lane, self.tmp / name, log=lambda *a: None, prm=prm, **kw)

    def a1(self, name, prm=None, **kw):
        """A real A1 refusal of the regularised rung (expected wall count far off), no injected status."""
        return self.run_produce(prm or self.P_L, name, expected_walls={TALL: 100}, **kw)

    # ---- default path ---------------------------------------------------------------------------------------------
    def test_default_run_is_unchanged(self):
        recs, meshes, meta, sha = self.run_produce(LS.P_PLANES, "d")
        doc = json.loads((self.tmp / "d" / "building_shapes.json").read_text())
        self.assertEqual(doc["version"], "lidar-shapes@2")
        self.assertNotIn("ladder", doc["params"])
        self.assertNotIn("cap_dropped", doc)
        self.assertTrue(all("rung" not in r and "ladder" not in r and "g3_form" not in r and "off_cells" not in r
                            for r in recs.values()))
        self.assertEqual(recs[TALL]["status"], "kept")                       # 0.5 m gain bar refuses the shallow gable
        self.assertTrue(any(x.startswith("G3") for x in recs[TALL]["reasons"]), recs[TALL]["reasons"])
        self.assertEqual(sha, GOLDEN_DEFAULT_SHA)                            # byte identity with the pre-ACC-2 producer
        self.assertEqual(sha, hashlib.sha256((self.tmp / "d" / "building_shapes.json").read_bytes()).hexdigest())

    # ---- form-aware G3 --------------------------------------------------------------------------------------------
    def test_form_aware_g3_accepts_a_pitched_roof_under_a_flat_box(self):
        recs, meshes, meta, sha = self.run_produce(self.P_L, "l")
        r = recs[TALL]
        self.assertEqual(r["status"], "corrected", r.get("reasons"))
        self.assertTrue(r.get("g3_form"), r)
        self.assertLess(r["error_after"]["mae_m"], 0.5 * r["error_before"]["mae_m"])
        self.assertLess(r["error_before"]["mae_m"] - r["error_after"]["mae_m"], 0.5)   # ordinary G3 would have refused
        self.assertLess(r["footprint_change_m2"], 0.05)
        self.assertTrue(LS.mesh_closed(*meshes[TALL])[0])
        doc = json.loads((self.tmp / "l" / "building_shapes.json").read_text())
        self.assertEqual(doc["version"], "lidar-shapes@3")

    def test_form_gate_keeps_its_ratio_and_flatness_conditions(self):
        recs, _, _, _ = self.run_produce(self.P_L, "l2")
        low = recs["f-bld-low"]
        self.assertEqual(low["status"], "kept")
        self.assertFalse(low.get("g3_form"))

    def _g3f(self, name, mb, ma, **over):
        """Producer run with the unrounded before/after MAE of every assessment replaced by (mb, ma) (they are always asked
        for as a before/after pair): the G3F decision is then a pure function of these two numbers; the rounded record
        values stay the real ones."""
        pair = itertools.cycle([mb, ma])
        with mock.patch.object(LS, "_mae_raw", lambda s, r: next(pair)):
            recs, _, _, _ = self.run_produce(dict(self.P_L, **over), name)
        return recs[TALL]

    def test_g3f_gain_and_ratio_boundaries_use_unrounded_values(self):
        gain = dict(G3F_abs_m=0.25, G3_ratio=0.9)                                  # binary-exact numbers, only the gain binds
        self.assertTrue(self._g3f("g1", 0.75, 0.5 - 1e-9, **gain).get("g3_form"))   # gain just above the bar
        self.assertTrue(self._g3f("g2", 0.75, 0.5, **gain).get("g3_form"))          # exactly at the bar (>=)
        self.assertFalse(self._g3f("g3", 0.75, 0.5 + 1e-9, **gain).get("g3_form"))  # just below: refused
        r = self._g3f("g3b", 0.75, 0.5 + 1e-9, **gain)
        self.assertTrue(any(x.startswith("G3 gain") for x in r["reasons"]), r["reasons"])
        ratio = dict(G3F_abs_m=0.05)                                               # only the ratio (G3_ratio 0.5) binds
        self.assertTrue(self._g3f("g4", 0.5, 0.25, **ratio).get("g3_form"))         # exactly 0.5 (<=)
        self.assertFalse(self._g3f("g5", 0.5, 0.25 + 1e-9, **ratio).get("g3_form")) # just above

    def test_g3f_levels_are_passed_unrounded(self):
        seen = []
        real = LS._form_gain
        with mock.patch.object(LS, "_form_gain", lambda lod, lv, prm: (seen.append(list(lv)), real(lod, lv, prm))[1]):
            self.run_produce(self.P_L, "g7")
        flat = [a for lv in seen for a, _ in lv]
        self.assertTrue(flat and any(abs(a - round(a, 1)) > 1e-9 for a in flat), flat)

    # ---- ladder through the real producer ---------------------------------------------------------------------------
    def test_ladder_takes_the_staircase_when_a1_refuses(self):
        base, _, _, _ = self.a1("b", self.P_NOLADDER)
        self.assertEqual(base[TALL]["status"], "kept")                         # without the ladder: the box
        lad, meshes, _, _ = self.a1("m")
        r = lad[TALL]
        self.assertEqual(r["status"], "corrected", r.get("reasons"))
        self.assertEqual(r["rung"], "unregularised")
        self.assertTrue(any(x.startswith("A1 wall planes") for x in r["ladder"]["regularised_reasons"]), r["ladder"])
        self.assertLess(r["footprint_change_m2"], 0.05)
        self.assertTrue(LS.mesh_closed(*meshes[TALL])[0])

    def test_ladder_keeps_the_box_when_the_staircase_fails_g6(self):       # the staircase is judged by the same gates
        real = LS._staircase_params
        with mock.patch.object(LS, "_staircase_params", lambda p: dict(real(p), G6_max_m2=-1.0)):
            lad, meshes, _, _ = self.a1("g6")
        r = lad[TALL]
        self.assertEqual((r["status"], r["rung"]), ("kept", "box"))
        self.assertNotIn(TALL, meshes)
        self.assertTrue(any(x.startswith("G6") for x in r["ladder"]["unregularised_reasons"]), r["ladder"])

    def test_a2_refuses_a_worse_regularised_fit_through_the_producer(self):
        real = LS._staircase_params                                         # regularised fit degraded by the caller's merge_dz_m
        over = dict(self.P_L, merge_dz_m=10.0)
        with mock.patch.object(LS, "_staircase_params", lambda p: dict(real(p), merge_dz_m=self.P_L["merge_dz_m"])):
            recs, meshes, _, _ = self.run_produce(over, "a2")
        r = recs[self.STEP]
        self.assertEqual((r["status"], r["rung"]), ("kept", "box"))
        self.assertTrue(any(x.startswith("A2 shape error") for x in r["reasons"]), r["reasons"])
        self.assertNotIn(self.STEP, meshes)
        # ... and the A3 check sees the cells the degraded shell would put off
        self.assertGreater(r["off_cells"]["after"], r["off_cells"]["before"])
        self.assertTrue(any(x.startswith("A3 off cells") for x in r["reasons"]), r["reasons"])

    def test_staircase_is_assessed_with_the_regularised_roof_model_and_thresholds(self):   # ACC-3 finding 6
        calls = []
        real = LS.assess

        def spy(b, cloud, others, prm=LS.P, *a, **k):
            rec_, mesh = real(b, cloud, others, prm, *a, **k)
            if b.fid == TALL:
                calls.append((bool(prm.get("regularise")), prm.get("G3F_abs_m"), (rec_.get("roof_choice") or {}).get("model")))
            return rec_, mesh

        realp = LS._staircase_params                                       # the staircase alone would now choose the OTHER model
        with mock.patch.object(LS, "assess", spy), \
                mock.patch.object(LS, "_staircase_params", lambda p: dict(realp(p), choose_gain_m=99.0)):
            self.a1("m6")
        regs = [c for c in calls if c[0]]
        stairs = [c for c in calls if not c[0]]
        self.assertEqual(regs[0][2], "planes")
        self.assertEqual(len(regs), 1)
        self.assertGreaterEqual(len(stairs), 2)                              # first fit chose terrace, refit with the model forced
        self.assertEqual(stairs[0][2], "terrace")
        self.assertEqual(stairs[-1][2], "planes")                             # the one A1/A2 and the ladder use
        self.assertTrue(all(c[1] == self.P_L["G3F_abs_m"] for c in stairs))   # caller thresholds kept

    def test_ladder_g7_is_evaluated_before_the_choice(self):               # ACC-3 finding 4
        n = {"c": 0}
        real = LS.CK.route_obstruction if hasattr(LS, "CK") else None
        from beamng import check as CK
        real = CK.route_obstruction

        def ob(tris, fids, ground, route):
            out = real(tris, fids, ground, route)
            if fids[0] == TALL:
                n["c"] += 1
                if n["c"] == 1:                                            # the regularised candidate hits the lane
                    return dict(out, pass_=False, hits=[{"x": 1}], **{"pass": False})
            return out

        with mock.patch.object(CK, "route_obstruction", ob):
            recs, meshes, _, _ = self.run_produce(self.P_L, "g7")
        r = recs[TALL]
        self.assertEqual(r["status"], "corrected", r.get("reasons"))
        self.assertEqual(r["rung"], "unregularised")
        self.assertIn("G7 lane: 1 hits", r["ladder"]["regularised_reasons"])

    def test_triangle_caps_fall_to_the_box(self):                          # ACC-3 finding 2
        recs, meshes, _, _ = self.run_produce(self.P_L, "c0")
        n = len(meshes[TALL][1])
        ok, m_ok, _, _ = self.run_produce(dict(self.P_L, cap_tris_shell=n), "c1")
        self.assertEqual(ok[TALL]["status"], "corrected")                    # exactly at the cap (<=)
        over, m_over, meta, _ = self.run_produce(dict(self.P_L, cap_tris_shell=n - 1), "c2")
        r = over[TALL]
        self.assertTrue(r["status"] == "kept" and r["rung"] == "box" or len(m_over[TALL][1]) <= n - 1, r.get("reasons"))
        if TALL not in m_over:
            self.assertTrue(any(x.startswith("C7 shell triangles") for x in r["reasons"] + r["ladder"]["unregularised_reasons"]))
        # aggregate: the largest shells revert to the box, listed in the file's meta
        agg, m_agg, meta, _ = self.run_produce(dict(self.P_L, cap_tris_total=n - 1), "c3")
        self.assertEqual(agg[TALL]["rung"], "box")
        self.assertNotIn(TALL, m_agg)
        self.assertIn(TALL, meta["cap_dropped"])
        self.assertTrue(any("aggregate cap" in x for x in agg[TALL]["reasons"]))
        doc = json.loads((self.tmp / "c3" / "building_shapes.json").read_text())
        self.assertIn(TALL, doc["cap_dropped"])
        self.assertNotIn("mesh", doc["buildings"][TALL])
        none, _, meta0, _ = self.run_produce(dict(self.P_L, cap_tris_total=10**9), "c4")
        self.assertEqual(meta0["cap_dropped"], [])

    def test_ladder_run_is_deterministic(self):
        a = self.run_produce(self.P_L, "d1")[3]
        b = self.run_produce(self.P_L, "d2")[3]
        self.assertEqual(a, b)


class Loader(unittest.TestCase):
    """ACC-3 finding 7: the consumer rejects what it does not know (through load_shapes, the real reader)."""

    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="acc3_", dir=base))
        cls.rel = Release(T10.make_release(cls.tmp / "rel"))
        cls.lane, _ = T14.lane_of(cls.rel)
        with mock.patch.object(T1, "true_gable", gentle_gable):
            cls.cloud = T1.unclassified_cloud(cls.rel, trees=False)
        cls.cloud.select_building(LS.P_PLANES)
        prm = dict(LS.P_PLANES, **LS.LADDER_KEYS)
        real = LS.released_buildings

        def lod1(rel):
            out = real(rel)
            for b in out.values():
                b.lod = "LoD1-like extrusion of OSM footprint"
            return out

        with mock.patch.object(LS, "released_buildings", lod1):
            LS.produce(cls.rel, cls.cloud, cls.lane, cls.tmp / "o", log=lambda *a: None, prm=prm)
        cls.doc = json.loads((cls.tmp / "o" / "building_shapes.json").read_text())

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def load(self, mutate, name):
        d = copy.deepcopy(self.doc)
        mutate(d)
        p = self.tmp / f"{name}.json"
        p.write_text(json.dumps(d))
        return LS.load_shapes(p, self.rel)

    def test_valid_file_loads(self):
        self.assertIn(TALL, self.load(lambda d: None, "ok"))

    def test_unknown_version_is_rejected(self):
        for i, v in enumerate(("lidar-shapes@9", "lidar-shapes@0", "", None, 3)):
            def mut(d, v=v):
                d["version"] = v
                for r in d["buildings"].values():
                    r.pop("rung", None)                       # only the version is unknown, no rung to reject it by
            with self.assertRaises(LS.ShapeError, msg=repr(v)):
                self.load(mut, f"v{i}")

    def test_older_versions_without_rung_still_load(self):
        for v in ("lidar-shapes@1", "lidar-shapes@2"):
            def mut(d, v=v):
                d["version"] = v
                for r in d["buildings"].values():
                    r.pop("rung", None)
            self.assertIn(TALL, self.load(mut, "old" + v[-1]))

    def test_unknown_rung_is_rejected(self):
        for i, rung in enumerate(("box", "weird", "", None, 1)):
            with self.assertRaises(LS.ShapeError, msg=repr(rung)):
                self.load(lambda d, rung=rung: d["buildings"][TALL].__setitem__("rung", rung), f"r{i}")

    def test_missing_rung_on_the_ladder_version_is_rejected(self):
        with self.assertRaises(LS.ShapeError):
            self.load(lambda d: d["buildings"][TALL].pop("rung"), "norung")

    def test_rung_on_an_older_version_is_rejected(self):
        with self.assertRaises(LS.ShapeError):
            self.load(lambda d: d.__setitem__("version", "lidar-shapes@2"), "rung_v2")


if __name__ == "__main__":
    unittest.main()
