"""HGT-1 tests: building HEIGHT facts (opt-in `--height-facts`, compiler/adapters/beamng/DESIGN_HGT1.md): the fact
file check (fail closed), the decision rule of the lidar wall-top reduction, the re-extrusion of released boxes
(visual and collision, topology and XY unchanged), the credit path (ATTR-4) and that no shell gate changed.
Synthetic fixtures only.

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_hgt1.py
"""
import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters")]

from beamng import facade as FA  # noqa: E402
from beamng import height_facts as HF  # noqa: E402
from beamng import lidar_shapes as LS  # noqa: E402

FRAME = "sha256:" + "ab" * 32
SRC = {"name": "test lidar", "licence_class": "OPEN", "licence": "Public Domain (test)", "attribution": "Test Survey"}


def prism(ring, zb, zt):
    """Closed prism over a convex CCW ring -> (P, T); top faces up, walls out."""
    ring = np.asarray(ring, np.float64)
    n = len(ring)
    P = np.concatenate([np.c_[ring, np.full(n, zb)], np.c_[ring, np.full(n, zt)]])
    T = [[n, n + i, n + i + 1] for i in range(1, n - 1)]          # top (CCW from above)
    T += [[0, i + 1, i] for i in range(1, n - 1)]                  # bottom (down)
    for i in range(n):
        j = (i + 1) % n
        T += [[i, j, n + j], [i, n + j, n + i]]
    return P, np.asarray(T, np.int64)


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


class FakeRel:
    """Just enough of release.Release for height_facts: features, visual meshes, collision soup, frame digest."""

    def __init__(self, parts, shapes=None):
        self.parts = parts                         # [(fid, P, T)] (several parts per fid = a stepped building)
        self.frame_digest = FRAME
        self.dir = Path("rel")
        if shapes is not None:
            self.shapes = shapes

    def features(self):
        return {"features": [{"feature_id": f, "class": "building", "attributes": []}
                             for f in sorted({p[0] for p in self.parts})]}

    def visual_meshes(self, skip_feature_ids=()):
        for fid, P, T in self.parts:
            if fid not in skip_feature_ids:
                yield {"feature_id": fid, "class": "building", "P": P, "T": T, "N": None, "material": "m"}

    def collision_soup(self):
        Vs, Ts, F, off = [], [], [], 0
        for fid, P, T in self.parts:
            Vs.append(P)
            Ts.append(T + off)
            F += [fid] * len(T)
            off += len(P)
        return (np.concatenate(Vs), np.concatenate(Ts), np.array(["building"] * len(F), dtype=object),
                np.array(F, dtype=object))


def fact(value=12.0, **kw):
    f = {"value": value, "source": "test lidar", "licence_class": "OPEN", "licence": "Public Domain (test)",
         "attribution": "Test Survey", "label": "INFERRED (test)", "ids": ["lid:tile1"]}
    f.update(kw)
    return f


def doc(buildings, **kw):
    d = {"kind": FA.OBS_KIND, "frame": FRAME, "sources": {"lid": dict(SRC)},
         "buildings": {k: {"facts": {"height": v}} for k, v in buildings.items()}}
    d.update(kw)
    return d


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(dir=os.environ.get("O3E_TEST_TMP")))

    def write(self, d, name="h.json"):
        raw = d if isinstance(d, bytes) else (json.dumps(d) + "\n").encode()
        p = self.tmp / name
        p.write_bytes(raw)
        return str(p), hashlib.sha256(raw).hexdigest()


class TestLoader(Base):
    BIDS = {"b1", "b2"}

    def load(self, d, **kw):
        p, s = self.write(d)
        return HF.read_facts(p, kw.pop("sha", s), kw.pop("frame", FRAME), self.BIDS, **kw)

    def bad(self, d, **kw):
        with self.assertRaises(HF.HeightFactError):
            self.load(d, **kw)

    def test_valid(self):
        out, rep = self.load(doc({"b1": fact(12.0)}))
        self.assertEqual(out["b1"]["value"], 12.0)
        self.assertEqual(out["b1"]["licence_class"], "OPEN")
        self.assertEqual(rep["facts_kept"], {"OPEN": 1})

    def test_out_of_range(self):
        for v in (1.0, 2.49, 400.5, -3.0):
            self.bad(doc({"b1": fact(v)}))

    def test_not_a_number(self):
        for v in (True, "12", None, [12]):
            self.bad(doc({"b1": fact(v)}))

    def test_duplicate_keys(self):
        raw = ('{"kind": "%s", "frame": "%s", "sources": {"lid": %s}, "buildings": {"b1": {"facts": {"height": %s}},'
               ' "b1": {"facts": {"height": %s}}}}' % (FA.OBS_KIND, FRAME, json.dumps(SRC), json.dumps(fact(12.0)),
                                                       json.dumps(fact(30.0)))).encode()
        self.bad(raw)

    def test_unknown_id(self):
        self.bad(doc({"b9": fact()}))

    def test_wrong_frame_kind(self):
        self.bad(doc({"b1": fact()}), frame="sha256:" + "cd" * 32)
        self.bad(doc({"b1": fact()}, kind="o3e-building-shapes@1"))

    def test_only_height(self):
        d = doc({"b1": fact()})
        d["buildings"]["b1"]["facts"]["floors"] = {"value": 4, "source": "x", "licence_class": "OPEN"}
        self.bad(d)
        d = doc({})
        d["buildings"]["b1"] = {"facts": {"floors": {"value": 4, "source": "x", "licence_class": "OPEN"}}}
        self.bad(d)
        d = doc({"b1": fact()})
        d["buildings"]["b1"]["bag_id"] = "x"
        self.bad(d)

    def test_label_and_citation(self):
        self.bad(doc({"b1": fact(label="GUESS 12 m")}))
        self.bad(doc({"b1": fact(label=None)}))
        self.bad(doc({"b1": fact(ids=["nope:1"])}))           # cites an undeclared source
        self.bad(doc({"b1": fact(ids=[])}))
        self.bad(doc({"b1": fact(extra="x")}))                 # not a fact record key
        self.bad(doc({"b1": fact(attribution=5)}))

    def test_sha_pin(self):
        self.bad(doc({"b1": fact()}), sha="0" * 64)
        self.bad(doc({"b1": fact()}), sha=None)

    def test_open_only_drops_private(self):
        out, rep = self.load(doc({"b1": fact(), "b2": fact(14.0, licence_class="PRIVATE", label="OBSERVED (owner)")}),
                             open_only=True)
        self.assertEqual(sorted(out), ["b1"])
        self.assertEqual(rep["private_facts_dropped"], 1)

    def test_private_source_makes_private(self):
        d = doc({"b1": fact()})
        d["sources"]["lid"]["licence_class"] = "PRIVATE"
        out, _ = self.load(d)
        self.assertEqual(out["b1"]["licence_class"], "PRIVATE")

    def test_facade_file_still_rejects_height(self):
        d = {"kind": FA.OBS_KIND, "frame": FRAME, "sources": {}, "buildings": {"b1": {"facts": {"height": fact()}}}}
        with self.assertRaises(ValueError):
            FA.load_observations(d, FRAME)


class TestDecide(unittest.TestCase):
    G6 = {"status": "kept", "reasons": ["G6 footprint changed by 0.113 m2"]}
    OK = {"measured_share": 1.0, "median_m": 20.13, "homog_share": 0.9}

    def d(self, rec=None, single=True, box=13.3, st=None, top=24.0, ov=None):
        return HF.decide(self.G6 if rec is None else rec, single, box, self.OK if st is None else st, top, ov)

    def test_accept_rounds(self):
        self.assertEqual(self.d(), (20.15, None))

    def test_reasons_in_order(self):
        self.assertEqual(self.d(rec={"status": "corrected", "reasons": []})[1], "HGT_SHELL_OWNS")
        self.assertEqual(self.d(rec={"status": "kept", "reasons": ["G3 gain: MAE 1 -> 0.9"]})[1], "HGT_NOT_ELIGIBLE")
        self.assertEqual(self.d(rec={"status": "kept", "reasons": ["G3 gain", "G6 footprint"]})[1], "HGT_NOT_ELIGIBLE")
        self.assertEqual(self.d(rec={"status": "kept", "reasons": []})[1], "HGT_NOT_ELIGIBLE")
        self.assertEqual(self.d(rec={})[1], "HGT_NOT_ELIGIBLE")
        self.assertEqual(self.d(single=False)[1], "HGT_RELEASE_NOT_SINGLE_EXTRUSION")
        self.assertEqual(self.d(st=dict(self.OK, measured_share=0.69))[1], "HGT_NO_MEASUREMENT")
        self.assertEqual(self.d(st=dict(self.OK, median_m=None))[1], "HGT_NO_MEASUREMENT")
        self.assertEqual(self.d(top=None)[1], "HGT_NO_MEASUREMENT")
        self.assertEqual(self.d(st=dict(self.OK, homog_share=0.79))[1], "HGT_MULTI_PART")
        self.assertEqual(self.d(st=dict(self.OK, median_m=2.0))[1], "HGT_RANGE")
        self.assertEqual(self.d(top=19.5)[1], "HGT_ABOVE_LIDAR_TOP")
        self.assertEqual(self.d(box=19.5)[1], "HGT_NO_GAIN")

    def test_override(self):
        rec = {"status": "kept", "reasons": ["G3 gain"]}           # overrides skip only the G6-only eligibility
        self.assertEqual(self.d(rec=rec, ov=20.6), (20.6, None))
        self.assertEqual(self.d(rec=rec, ov=21.2)[1], "HGT_DISAGREES_LIDAR")
        self.assertEqual(self.d(rec={"status": "corrected"}, ov=20.1)[1], "HGT_SHELL_OWNS")
        self.assertEqual(self.d(rec=rec, ov=20.1, st=dict(self.OK, homog_share=0.5))[1], "HGT_MULTI_PART")


class TestReduction(unittest.TestCase):
    """Reduction R on a synthetic cloud: a two-height building is refused, a one-height building gets its height."""

    def cloud(self, zfun, base=1.0):
        g = np.arange(0.25, 30.0, 0.5)
        X, Y = np.meshgrid(g, g)
        x, y = X.ravel(), Y.ravel()
        xyz = np.c_[x, y, base + zfun(x, y)]
        return LS.Cloud(xyz, np.full(len(xyz), LS.CLS_BUILDING[0]))

    def run_r(self, zfun):
        P, T = prism(rect(0, 0, 30, 30), 1.0, 9.0)
        b = LS.Building("b1", P, T)
        st = HF.edge_stats(HF.edge_tops(b.footprint, self.cloud(zfun), b.base))
        return st, HF.decide({"status": "kept", "reasons": ["G6 x"]}, True, 8.0, st, 25.0)

    def test_two_parts_refused(self):
        st, (v, why) = self.run_r(lambda x, y: np.where(x < 15, 20.0, 8.0))
        self.assertEqual(st["measured_share"], 1.0)
        self.assertLess(st["homog_share"], HF.PARAMS["homog_min"])
        self.assertEqual((v, why), (None, "HGT_MULTI_PART"))

    def test_one_height(self):
        st, (v, why) = self.run_r(lambda x, y: np.full_like(x, 12.0))
        self.assertEqual(st["median_m"], 12.0)
        self.assertEqual((v, why), (12.0, None))

    def test_no_points(self):
        P, T = prism(rect(0, 0, 30, 30), 1.0, 9.0)
        b = LS.Building("b1", P, T)
        far = LS.Cloud(np.array([[500.0, 500.0, 10.0]] * 20), np.full(20, LS.CLS_BUILDING[0]))
        st = HF.edge_stats(HF.edge_tops(b.footprint, far, b.base))
        self.assertEqual(st["measured_share"], 0.0)
        self.assertEqual(HF.decide({"status": "kept", "reasons": ["G6 x"]}, True, 8.0, st, 25.0)[1],
                         "HGT_NO_MEASUREMENT")


class TestApply(Base):
    def rel(self, shapes=None, stepped=False, shared=False):
        P1, T1 = prism(rect(0, 0, 10, 10), 1.0, 9.0)
        P2, T2 = prism(rect(20, 0, 30, 10), 2.0, 14.0)
        parts = [("b1", P1, T1), ("b2", P2, T2)]
        if stepped:
            P3, T3 = prism(rect(0, 10, 10, 20), 1.0, 6.0)
            parts.append(("b1", P3, T3))
        r = FakeRel(parts, shapes)
        if shared:                                   # b2's collision reuses one of b1's top vertices
            base = r.collision_soup

            def soup():
                V, T, ph, fid = base()
                T = T.copy()
                T[np.nonzero(fid == "b2")[0][0], 0] = 4      # vertex 4 = b1 top corner
                return V, T, ph, fid
            r.collision_soup = soup
        return r

    def apply(self, rel, d, **kw):
        p, s = self.write(d)
        return HF.apply(rel, p, s, log=lambda *a: None, **kw)

    def test_none_is_identity(self):
        r = self.rel()
        self.assertIs(HF.apply(r, None), r)

    def test_reextrude_visual_and_collision(self):
        r0 = self.rel()
        h = self.apply(self.rel(), doc({"b1": fact(20.0)}))
        vm0 = {v["feature_id"]: v for v in r0.visual_meshes()}
        vm1 = {v["feature_id"]: v for v in h.visual_meshes()}
        P0, P1 = vm0["b1"]["P"], vm1["b1"]["P"]
        np.testing.assert_array_equal(P0[:, :2], P1[:, :2])           # XY unchanged
        np.testing.assert_array_equal(vm0["b1"]["T"], vm1["b1"]["T"])  # topology unchanged
        self.assertAlmostEqual(float(P1[:, 2].max()), 1.0 + 20.0, places=9)
        self.assertAlmostEqual(float(P1[:, 2].min()), 1.0, places=9)
        self.assertTrue(LS.mesh_closed(P1, vm1["b1"]["T"])[0])
        np.testing.assert_array_equal(vm0["b2"]["P"], vm1["b2"]["P"])  # the other building: byte-equal
        V0, T0, _, f0 = r0.collision_soup()
        V1, T1, _, f1 = h.collision_soup()
        np.testing.assert_array_equal(T0, T1)
        self.assertAlmostEqual(float(V1[np.unique(T1[f1 == "b1"]), 2].max()), 21.0, places=9)
        np.testing.assert_array_equal(V0[np.unique(T0[f0 == "b2"])], V1[np.unique(T1[f1 == "b2"])])
        self.assertIn("b1", h.height_report["applied"])
        self.assertEqual(h.height_report["applied"]["b1"]["box_m"], 8.0)

    def test_lowering_kept_above_min(self):
        h = self.apply(self.rel(), doc({"b2": fact(3.0)}))
        vm = {v["feature_id"]: v for v in h.visual_meshes()}
        self.assertAlmostEqual(float(vm["b2"]["P"][:, 2].max()), 5.0, places=9)

    def test_shell_owned_refused(self):
        with self.assertRaises(HF.HeightFactError):
            self.apply(self.rel(shapes={"b1": None}), doc({"b1": fact(20.0)}))

    def test_stepped_refused(self):
        with self.assertRaises(HF.HeightFactError):
            self.apply(self.rel(stepped=True), doc({"b1": fact(20.0)}))

    def test_shared_vertex_not_moved(self):
        r0 = self.rel(shared=True)
        h = self.apply(self.rel(shared=True), doc({"b1": fact(20.0)}))
        V0, T0, _, f0 = r0.collision_soup()
        V1, T1, _, f1 = h.collision_soup()
        np.testing.assert_array_equal(V0[T0[f0 == "b2"]], V1[T1[f1 == "b2"]])   # b2 keeps its geometry
        self.assertAlmostEqual(float(V1[np.unique(T1[f1 == "b1"]), 2].max()), 21.0, places=9)

    def test_credit_path(self):
        from compiler import attribution as AT
        h = self.apply(self.rel(), doc({"b1": fact(20.0)}))
        fac = {"buildings": {"b1": {"observed": {}}, "b2": {}},
               "observations": {"sources": {}, "credits": []}}
        HF.credit(fac, h)
        self.assertEqual(fac["buildings"]["b1"]["observed"]["height"]["value"], 20.0)
        self.assertNotIn("observed", fac["buildings"]["b2"])
        self.assertEqual(fac["observations"]["credits"][0]["facts"], 1)
        self.assertIn("lid", fac["observations"]["sources"])
        p = self.tmp / "build_report.json"
        p.write_text(json.dumps({"release": "r", "facades": fac}))
        fx = AT.facts_from_report(p)
        self.assertIn(("b1", "height"), [(a, b) for a, b, _ in fx["facts"]])
        self.assertTrue(any("b1" in ln for ln in HF.readme_lines(h.height_report)))

    def test_credit_needs_facade_record(self):
        h = self.apply(self.rel(), doc({"b1": fact(20.0)}))
        with self.assertRaises(HF.HeightFactError):
            HF.credit({"buildings": {}}, h)


class TestGatesUnchanged(unittest.TestCase):
    """B10: the shell gates and their parameters are not touched by this path."""

    def test_gate_params(self):
        self.assertEqual({k: LS.P[k] for k in ("G1_min_coverage", "G3_ratio", "G3_abs_m", "G6_max_m2",
                                                "G8_top_margin_m", "G8_min_above_base_m")},
                         {"G1_min_coverage": 0.70, "G3_ratio": 0.5, "G3_abs_m": 0.5, "G6_max_m2": 0.05,
                          "G8_top_margin_m": 0.5, "G8_min_above_base_m": 2.5})

    def test_shapes_apply_untouched(self):
        r = FakeRel([("b1",) + prism(rect(0, 0, 10, 10), 1.0, 9.0)])
        self.assertIs(LS.apply(r, None), r)
        self.assertFalse(hasattr(LS, "HeightedRelease"))


if __name__ == "__main__":
    unittest.main()
