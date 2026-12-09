"""ACC-1: accuracy scorecard (tools/eval/scorecard.py). Greenfield: every test feeds a deliberately invalid or
perturbed fixture and checks that the scorecard SEES it (a wrong footprint, a raised building, an out-of-range n, an
unmarked evaluation-only metric, a leaked evaluation-only file, a worse build in a comparison)."""
import importlib.util
import json
import math
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("scorecard", ROOT / "tools" / "eval" / "scorecard.py")
SC = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(SC)


def box_tris(x0, y0, x1, y1, z):
    """Two up-facing triangles of a flat rectangle at height z."""
    a, b, c, d = (x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)
    return np.array([[a, b, c], [a, c, d]], np.float64)


def gable_tris(x0, y0, x1, y1, eave, ridge):
    """Pitched roof, ridge along x at the middle of y."""
    ym = 0.5 * (y0 + y1)
    p = lambda x, y, z: (x, y, z)
    return np.array([[p(x0, y0, eave), p(x1, y0, eave), p(x1, ym, ridge)], [p(x0, y0, eave), p(x1, ym, ridge),
                     p(x0, ym, ridge)], [p(x0, ym, ridge), p(x1, ym, ridge), p(x1, y1, eave)],
                     [p(x0, ym, ridge), p(x1, y1, eave), p(x0, y1, eave)]], np.float64)


def base_metric(**kw):
    m = dict(value=0.5, unit="m", better="lower_abs", n=10, n_unit="buildings", evidence="LOCAL-MEASURED",
             source_class="OPEN", independence="independent", reference="test reference",
             raise_confidence="more samples", values=np.linspace(0, 1, 10), statfn=np.median)
    m.update(kw)
    return m


class TestRecords(unittest.TestCase):
    def test_valid_record(self):
        m = SC.make_metric("t.ok", "building", "ok", **base_metric())
        self.assertEqual(m["uncertainty"]["kind"], "bootstrap95")
        self.assertLessEqual(m["uncertainty"]["lo"], m["uncertainty"]["hi"])

    def test_out_of_range_n_refused(self):
        for bad in (dict(n=-1), dict(n=1.5), dict(n=True), dict(n=11, population=10)):
            with self.subTest(bad=bad), self.assertRaises(SC.MetricError):
                SC.make_metric("t.bad_n", "building", "bad n", **base_metric(**bad))

    def test_value_with_zero_n_refused(self):
        with self.assertRaises(SC.MetricError):
            SC.make_metric("t.zero", "building", "zero", **base_metric(n=0))

    def test_small_n_says_too_small(self):
        m = SC.make_metric("t.small", "building", "small", **base_metric(n=3, values=[1, 2, 3]))
        self.assertEqual(m["uncertainty"], {"kind": "n_too_small", "n_min": SC.N_MIN})
        m2 = dict(m, uncertainty={"kind": "bootstrap95", "lo": 0, "hi": 1})
        with self.assertRaises(SC.MetricError):          # an interval stated for n < N_MIN is refused
            SC.validate_metric(m2)

    def test_missing_labels_refused(self):
        for bad in (dict(evidence="GUESS"), dict(evidence="INFERRED"), dict(raise_confidence=" "),
                    dict(source_class="SECRET"), dict(independence="maybe"), dict(better="up")):
            with self.subTest(bad=bad), self.assertRaises(SC.MetricError):
                SC.make_metric("t.lab", "building", "labels", **base_metric(**bad))

    def test_evaluation_only_mark_enforced(self):
        m = SC.make_metric("t.eo", "street", "eval only", **base_metric(source_class="EVALUATION-ONLY"))
        self.assertTrue(m["evaluation_only"])
        with self.assertRaises(SC.MetricError):          # an eval-only reference relabelled OPEN
            SC.validate_metric(dict(m, evaluation_only=False))
        with self.assertRaises(SC.MetricError):
            SC.validate_metric(dict(m, source_class="OPEN"))

    def test_non_ok_status_carries_no_value(self):
        m = SC.missing("t.none", "quay", "none", "m", "lower", "-", "LOCAL-MEASURED", "OPEN", "same-data", "r",
                       "c", "no_reference", "no file")
        self.assertIsNone(m["value"])
        with self.assertRaises(SC.MetricError):
            SC.validate_metric(dict(m, value=1.0))

    def test_bootstrap_deterministic(self):
        v = np.random.default_rng(5).normal(size=200)
        a = SC.bootstrap(v, np.median, "x.id")
        b = SC.bootstrap(v.copy(), np.median, "x.id")
        self.assertEqual(a, b)
        blk = np.arange(200) // 10
        self.assertEqual(SC.bootstrap(v, np.median, "x.id", blk), SC.bootstrap(v, np.median, "x.id", blk))


class TestGeometry(unittest.TestCase):
    def setUp(self):
        self.g = SC.Grid(0.0, 0.0, 80, 80, 0.25)        # 20 m x 20 m

    def test_zbuffer_top_surface(self):
        t = np.concatenate([box_tris(0, 0, 20, 20, 1.0), box_tris(5, 5, 15, 15, 10.0)])
        Z, L = SC.zbuffer(self.g, t, np.array([0, 0, 1, 1]))
        self.assertAlmostEqual(float(self.g.sample(Z, [10.0], [10.0])[0]), 10.0)
        self.assertAlmostEqual(float(self.g.sample(Z, [2.0], [2.0])[0]), 1.0)
        self.assertEqual(int(L[40, 40]), 1)
        self.assertEqual(int(L[4, 4]), 0)

    def test_raised_building_seen_as_bias(self):
        """A building drawn 1 m too high must come out as +1.0 m bias and 0 shape error."""
        ref = np.concatenate([box_tris(0, 0, 20, 20, 0.0), gable_tris(4, 4, 16, 16, 6.0, 9.0)])
        bad = np.concatenate([box_tris(0, 0, 20, 20, 0.0), gable_tris(4, 4, 16, 16, 7.0, 10.0)])
        R1 = SC.coarse_median(SC.zbuffer(self.g, ref)[0])
        B1 = SC.coarse_median(SC.zbuffer(self.g, bad)[0])
        inside = np.zeros_like(R1, bool)
        inside[5:15, 5:15] = True
        e = (B1 - R1)[inside]
        self.assertAlmostEqual(float(np.median(e)), 1.0, places=6)
        self.assertAlmostEqual(float(np.mean(np.abs(e - np.median(e)))), 0.0, places=6)
        same = (SC.coarse_median(SC.zbuffer(self.g, ref)[0]) - R1)[inside]
        self.assertAlmostEqual(float(np.max(np.abs(same))), 0.0, places=9)

    def test_roof_form_rule(self):
        g1 = self.g.coarse()
        own = np.full((g1.nx, g1.ny), -1, np.int32)
        own[4:16, 4:16] = 0
        flat = SC.coarse_median(SC.zbuffer(self.g, box_tris(4, 4, 16, 16, 6.0))[0])
        pitched = SC.coarse_median(SC.zbuffer(self.g, gable_tris(4, 4, 16, 16, 3.0, 9.0))[0])
        sf, _ = SC.slope_share(flat, own, 0)
        sp, n = SC.slope_share(pitched, own, 0)
        self.assertEqual(sf, 0.0)
        self.assertGreater(sp, 0.3)
        self.assertGreaterEqual(n, 10)

    def test_cell_median_and_fill(self):
        g1 = SC.Grid(0, 0, 4, 4, 1.0)
        M, N = SC.cell_median(g1, np.array([0.5, 0.6, 0.7, 3.5]), np.array([0.5, 0.5, 0.5, 3.5]),
                              np.array([3.0, 1.0, 2.0, 7.0]))
        self.assertEqual(M[0, 0], 2.0)
        self.assertEqual(N[0, 0], 3)
        F = SC.fill_nearest(M)
        self.assertTrue(np.isfinite(F).all())


class TestFootprintDetection(unittest.TestCase):
    def iou(self, shift):
        import shapely
        g1 = SC.Grid(-10, -10, 50, 50, 1.0)
        fps = {"b": shapely.box(0 + shift, 0, 10 + shift, 10)}
        own, interior, edge = SC._footprint_rasters(g1, fps, ["b"])
        lidar = np.zeros_like(own, bool)
        lidar[10:20, 10:20] = True                       # the real building: x 0..10, y 0..10
        R = own >= 0
        zone = SC._zone(R | lidar, 3)
        return (R & lidar)[zone].sum() / (R | lidar)[zone].sum()

    def test_wrong_footprint_seen(self):
        self.assertAlmostEqual(self.iou(0), 1.0)
        self.assertAlmostEqual(self.iou(3), 70 / 130, places=6)

    def test_party_wall_not_an_edge(self):
        import shapely
        g1 = SC.Grid(-5, -5, 40, 30, 1.0)
        fps = {"a": shapely.box(0, 0, 10, 10), "b": shapely.box(10, 0, 20, 10)}
        own, interior, edge = SC._footprint_rasters(g1, fps, ["a", "b"])
        xs, ys = g1.centres()
        i = int(np.searchsorted(xs, 9.5))                # cell centre 9.5: 0.5 m from the shared wall
        j = int(np.searchsorted(ys, 5.5))
        self.assertFalse(edge[i, j])
        i0 = int(np.searchsorted(xs, 0.5)) + 0           # 0.5..1.5 m inside the free west wall
        self.assertTrue(edge[i0 + 0, j] or edge[i0 + 1, j])


def card(metrics, assertions=()):
    data = {"metrics": sorted(metrics, key=lambda m: m["id"]), "assertions": list(assertions)}
    return {"kind": SC.CARD_KIND, "tool": SC.TOOL, "build": {"level": "x"}, "inputs": {}, **data,
            "data_sha256": "0" * 64}


class TestCompare(unittest.TestCase):
    def mk(self, mid, value, better, unit="m", **kw):
        return SC.make_metric(mid, "footprint", mid, **base_metric(value=value, better=better, unit=unit, **kw))

    def test_worse_flagged_every_direction(self):
        a = card([self.mk("f.iou", 0.9, "higher", "IoU"), self.mk("b.bias", -0.2, "lower_abs"),
                  self.mk("r.mae", 0.3, "lower"), self.mk("f.ratio", 1.1, "target_1", "ratio")])
        b = card([self.mk("f.iou", 0.54, "higher", "IoU"), self.mk("b.bias", 0.3, "lower_abs"),
                  self.mk("r.mae", 0.3, "lower"), self.mk("f.ratio", 0.85, "target_1", "ratio")])
        c = SC.compare(a, b)
        self.assertEqual(c["worse"], ["b.bias", "f.iou", "f.ratio"])
        self.assertEqual(c["improved"], [])
        r = {x["id"]: x for x in c["rows"]}
        self.assertAlmostEqual(r["f.iou"]["delta"], -0.36)
        self.assertFalse(r["r.mae"]["worse"])

    def test_definition_change_refused(self):
        a = card([self.mk("x", 1.0, "lower")])
        b = card([self.mk("x", 1.0, "higher")])
        with self.assertRaises(SC.ScoreError):
            SC.compare(a, b)

    def test_invalid_card_refused(self):
        m = self.mk("x", 1.0, "lower")
        a = card([m])
        b = card([dict(m, n=-4)])
        with self.assertRaises(SC.MetricError):
            SC.compare(a, b)

    def test_only_one_side_listed(self):
        c = SC.compare(card([self.mk("x", 1.0, "lower")]), card([self.mk("y", 1.0, "lower")]))
        self.assertEqual((c["only_a"], c["only_b"]), (["x"], ["y"]))


class TestLeakAndOutput(unittest.TestCase):
    def test_leak_detected(self):
        tmp = Path(tempfile.mkdtemp(dir=os.environ.get("O3E_TEST_TMP")))
        ref = tmp / "eop.json"
        ref.write_text('{"features": []}')
        sha = SC.sha256_file(ref)
        rel = tmp / "rel"
        out = tmp / "out"
        rel.mkdir()
        out.mkdir()
        (out / "build_report.json").write_text("{}")
        ctx = type("C", (), {})()
        ctx.rv = type("R", (), {"dir": rel})()
        ctx.out = out
        ctx.assertions = []
        ctx.inputs = {"eop": {"path": "raw/eop.json", "sha256": sha, "licence_class": "EVALUATION-ONLY",
                              "evaluation_only": True}}
        (rel / "manifest.json").write_text(json.dumps({"inputs": {"x": "clean"}}))
        SC._leak_check(ctx)
        self.assertTrue(ctx.assertions[-1]["ok"])
        (rel / "manifest.json").write_text(json.dumps({"inputs": {"x": sha}}))      # deliberately leaked
        SC._leak_check(ctx)
        self.assertFalse(ctx.assertions[-1]["ok"])

    def test_output_deterministic_and_sorted(self):
        ctx = type("C", (), {})()
        ms = [SC.make_metric(k, "ground", k, **base_metric()) for k in ("z.b", "a.a")]
        ctx.metrics, ctx.assertions, ctx.inputs, ctx.build_info = ms, [], {}, {"level": "x"}
        d1 = SC.canonical(SC.card_doc(ctx))
        ctx.metrics = list(reversed(ms))
        d2 = SC.canonical(SC.card_doc(ctx))
        self.assertEqual(d1, d2)
        self.assertNotIn("time", json.loads(d1))
        ctx.metrics = ms + [ms[0]]
        with self.assertRaises(SC.MetricError):
            SC.card_doc(ctx)

    def test_side_metrics_rule(self):
        def win(u0, v0):
            return {"type": "window", "u": [u0, u0 + 1.0], "v": [v0, v0 + 1.5]}
        rec = {"walls": [{"plane": {"n": [0.0, 1.0], "d": 10.0}, "u": [0.0, 12.0],
                          "elements": [win(1, 1), win(4, 1), win(7, 1), win(1, 4), win(4, 4), win(7, 4),
                                       {"type": "door", "u": [10, 11], "v": [0, 2.2]}]}]}
        s = SC.side_metrics(rec)["N"]
        self.assertEqual((s["openings"], s["rows"]), (7, 2))
        self.assertAlmostEqual(s["pitch"], 3.0)
        self.assertEqual(SC.side_metrics(rec, box=[100, 100, 200, 200]), {})


if __name__ == "__main__":
    unittest.main()
