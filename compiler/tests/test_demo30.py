"""DEMO-30-FIX tests: the six findings of reviews/DEMO-REV2-codex.md, each as the rule it broke, not only the example.

1. One effective licence class per observed fact: the most restrictive of the fact, its licence text and every
   source it cites; unknown is not OPEN (facade.fact_class, load_observations).
2. One lane envelope: exact distance from triangle geometry to the lane polyline (check.LaneEnvelope), used by the
   package check, the facade guard and furniture placement.
3. Occupancy: nothing enters an oriel; band storeys, punched storeys and supplied layouts alike (Facades._admit).
4. One layout schema (check_layout): a canted oriel keeps its 0.6 m front, so its cap and soffit cannot fold over.
5. One observation schema: the type of every field read later (source text, label, ids, licence, keys).
6. Every placement decision is taken on the rounded record and the geometry the builder emits from it.

Synthetic fixtures only (the DEMO-10 street with four buildings); no photo or city-model data.

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_demo30.py
"""
import copy
import json
import os
import shutil
import sys
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters")]

from beamng import check as CK  # noqa: E402
from beamng import facade as FA  # noqa: E402
from beamng.release import Release  # noqa: E402
from compiler.tests import test_demo10 as T10  # noqa: E402
from compiler.tests.test_demo12 import fact, obs_doc, run  # noqa: E402

PHOTO = dict(lic="OPEN", src="street photo, visual reading (test)")
Z0 = T10.Z0
FLAT = np.array([[[-50, -50, 0.0], [150, -50, 0.0], [150, 50, 0.0]], [[-50, -50, 0.0], [150, 50, 0.0], [-50, 50, 0.0]]])
OCCUPYING_KINDS = ("balconies", "awning", "oriel")
OPENING_KINDS = ("windows", "doors", "balcony_door", "shopfronts")


def elements(rec, typ):
    return [e for w in rec["walls"] for e in w["elements"] if e["type"] == typ]


def street_wall(rec):
    return next(w for w in rec["walls"] if w["plane"]["n"][1] < -0.99)


def seg_dist(P, A, B):
    """Brute planar distance of points P (n,2) to segments A-B (m,2) -> (n,m)."""
    d = B - A
    t = np.clip(((P[:, None] - A[None]) * d[None]).sum(-1) / np.maximum((d * d).sum(-1), 1e-18)[None], 0, 1)
    return np.linalg.norm(P[:, None] - (A[None] + t[..., None] * d[None]), axis=-1)


class FakeSeg:
    """A wall along x at y = 0, outward normal +y: local (u, v, w) = world (x, z, y)."""
    region = type("R", (), {"rect_inside": staticmethod(lambda *a: True), "v0": 0.0})()
    o, r, n = np.zeros(2), np.array([1.0, 0.0]), np.array([0.0, 1.0])
    u0, length = 0.0, 10.0

    @staticmethod
    def world(u, v, w):
        return (u, w, v)

    @staticmethod
    def world_n(a, b, c):
        return (a, c, b)


def fake_facades(ground_z):
    f = FA.Facades.__new__(FA.Facades)
    f.ground = CK.Ground(FLAT + np.array([0.0, 0.0, ground_z]))
    f.guard, f.mass = FA.LaneGuard(None, None, None), None
    f.report = {"skipped": defaultdict(int)}
    return f


def emitted_min_z(f, e):
    o = FA.Out()
    keep = f.__dict__.get("out")
    f.out = o
    f._emit(FakeSeg, FA._rounded(e), "brick_red")
    if keep is not None:
        f.out = keep
    return min(float(P[:, 2].min()) for _, (P, T, N, UV) in o.arrays())


class Demo30Lane(unittest.TestCase):
    """Finding 2: lane envelope measured against the lane polyline, exactly, for every producer."""
    LANE = np.array([[0.0, 0.0, 0.0], [20.0, 0.0, 0.0]])          # samples every 0.25 m: x = 10.0, 10.25, ...
    S = np.array([0.0, 20.0])

    def route(self, tris, labels=None):
        return CK.route_obstruction(np.asarray(tris, np.float64), labels, CK.Ground(FLAT),
                                    {"lane": self.LANE, "s": self.S})

    def test_thin_pole_between_lane_samples_is_inside(self):
        def pole(y):                                    # 1 cm wide, 0.5-1.5 m up, midway between two lane samples
            return [[(10.125, y, 0.5), (10.135, y, 0.5), (10.125, y, 1.5)]]
        self.assertEqual(len(self.route(pole(1.099))["hits"]), 1)            # 1.099 m from the lane line
        self.assertEqual(len(self.route(pole(-1.099))["hits"]), 1)
        self.assertEqual(self.route(pole(1.101))["hits"], [])                # just outside: unchanged
        h = self.route(pole(1.099))["hits"][0]
        self.assertAlmostEqual(h["lateral_m"], 1.099, places=3)

    def test_facade_guard_between_lane_samples(self):
        g = FA.LaneGuard(self.LANE, self.S, None)
        self.assertTrue(g.hits([[10.125, 1.245, 1.0]]))                     # guard: 1.1 + 0.15 m
        self.assertFalse(g.hits([[10.125, 1.255, 1.0]]))

    def test_exact_against_dense_sampling_on_a_bent_lane(self):
        """Whole invariant on random triangles: a triangle is reported iff some point of it is inside the envelope
        (checked by dense sampling of the triangle against the lane segments, with 3 cm of tolerance)."""
        lane = np.array([[0.0, 0.0, 0.0], [10.0, 0.0, 0.0], [17.0, 6.0, 0.0]])
        s = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(lane[:, :2], axis=0), axis=1))])
        rng = np.random.default_rng(30)
        tris = []
        for _ in range(300):
            c = np.array([rng.uniform(1, 16), rng.uniform(-3, 6), rng.uniform(-0.5, 3.0)])
            tris.append(c + rng.normal(0, 0.6, (3, 3)) * np.array([1.0, 1.0, 0.8]))
        tris = np.asarray(tris)
        ob = CK.route_obstruction(tris, np.arange(len(tris)).astype(str), CK.Ground(FLAT), {"lane": lane, "s": s})
        got = {int(h["ground_type"]) for h in ob["hits"]}
        from beamng.route import resample
        L, _ = resample(lane, s, CK.CLEAR_LANE_STEP_M)
        A, B = L[:-1, :2], L[1:, :2]
        g = np.linspace(0, 1, 81)
        uu, vv = np.meshgrid(g, g)
        m = uu + vv <= 1
        u, v = uu[m], vv[m]

        def inside(t, w, lo, hi):
            P = t[0] + u[:, None] * (t[1] - t[0]) + v[:, None] * (t[2] - t[0])
            d = seg_dist(P[:, :2], A, B).min(axis=1)
            return bool(((d <= w) & (P[:, 2] >= lo) & (P[:, 2] <= hi)).any())
        for i, t in enumerate(tris):
            if inside(t, CK.CLEAR_HALF_W_M - 0.03, CK.CLEAR_LO_M + 0.03, CK.CLEAR_HI_M - 0.03):
                self.assertIn(i, got, f"triangle {i} has a point well inside but was not reported")
            if i in got:
                self.assertTrue(inside(t, CK.CLEAR_HALF_W_M + 0.03, CK.CLEAR_LO_M - 0.03, CK.CLEAR_HI_M + 0.03),
                                f"triangle {i} reported but no point of it is near the envelope")
        self.assertGreater(len(got), 10)

    def test_a_bend_between_samples_is_not_cut(self):                          # DEMO-REV3 finding 3
        lane = np.array([(0, 0, 0), (.125, 0, 0), (.125, .375, 0)], float)
        env = CK.LaneEnvelope(lane, np.array([0, .125, .5]), None)
        self.assertTrue(any(np.allclose(p, (.125, 0)) for p in env.L[:, :2]))

    def test_distance_is_to_the_polyline(self):
        env = CK.LaneEnvelope(self.LANE, self.S, None)
        d, z, s = env.distance([[10.125, 1.0], [-1.0, 0.0], [25.0, 3.0]])
        np.testing.assert_allclose(d, [1.0, 1.0, np.hypot(5.0, 3.0)], atol=1e-9)
        np.testing.assert_allclose(s, [10.125, 0.0, 20.0], atol=1e-9)


class Demo33Phase(unittest.TestCase):
    def test_wall_texture_runs_on_across_facets(self):
        ang = np.linspace(0.0, np.pi / 2, 7)                          # a quarter column, far from the origin
        ring = np.c_[200 + 2 * np.cos(ang), 300 + 2 * np.sin(ang)]
        tris = []
        for p, q in zip(ring[:-1], ring[1:]):
            tris += [[(*p, 0), (*q, 0), (*q, 3)], [(*p, 0), (*q, 3), (*p, 3)]]
        segs = FA.wall_segments(np.array(tris, float))
        self.assertEqual(len(segs), 6)
        at = defaultdict(list)                                         # plan corner -> texture u on each side
        for s in segs:
            for u in (s.u0, s.u1):
                at[tuple(np.round(s.o + u * s.r, 2))].append(u + s.phase)
        shared = [v for v in at.values() if len(v) == 2]
        self.assertEqual(len(shared), 5)
        for a, b in shared:
            self.assertAlmostEqual(a, b, delta=0.01)


class Demo30Facades(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="demo30_", dir=base))
        cls.rel = T10.make_release(cls.tmp / "rel")
        cls.frame = Release(cls.rel).frame_digest
        cls.old = {"f-bld-tall": {"construction_year": fact(1898, "OPEN", "BAG bouwjaar"),
                                  "shop": fact(False, **PHOTO)},
                   "f-bld-low": {"shop": fact(False, **PHOTO)}}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def doc(self, fid, facts, sources=None):
        d = copy.deepcopy(self.old)
        d.setdefault(fid, {}).update(facts)
        doc = obs_doc(self.frame, d)
        if sources is not None:
            doc["sources"] = sources
        return doc

    # ---- finding 1: one effective licence class per fact -------------------------------------------------------------
    SOURCES = {"city": "textured city model (licence NOT cleared): PRIVATE",
               "bag": "register (Public Domain Mark 1.0)", "mapillary": "street photos, CC BY-SA 4.0",
               "testopen": "test source, CC0"}

    def test_open_fact_citing_a_private_source_is_not_open(self):
        wall = {"material": "brick", "rgb": [150, 60, 40]}
        cases = {"city": dict(ids=["city:buildings/x.glb"]),                   # cites a PRIVATE source
                 "undeclared": dict(ids=["somewhere:42"]),                     # cites a source the file lacks
                 "licence": dict(licence="licence NOT cleared")}               # its own licence text is not open
        for name, kw in cases.items():
            d = self.doc("f-bld-tall", {"wall": fact(wall, **PHOTO, **kw)}, self.SOURCES)
            out, rep = FA.load_observations(d, self.frame, open_only=True)
            self.assertNotIn("wall", out.get("f-bld-tall", {}), name)
            self.assertEqual(rep["private_facts_dropped"], 1, name)
            out, rep = FA.load_observations(d, self.frame, open_only=False)
            self.assertEqual(out["f-bld-tall"]["wall"]["licence_class"], "PRIVATE", name)
        for kw in (dict(ids=["bag:0599", "wall:f_1"]), dict(ids=["mapillary:123"], licence="CC BY-SA 4.0")):
            d = self.doc("f-bld-tall", {"wall": fact(wall, **PHOTO, **kw)}, self.SOURCES)
            out, rep = FA.load_observations(d, self.frame, open_only=True)
            self.assertEqual(out["f-bld-tall"]["wall"]["licence_class"], "OPEN", kw)
            self.assertEqual(rep["private_facts_dropped"], 0, kw)

    def test_open_only_build_carries_nothing_from_a_private_source(self):
        """The whole path: report credits, per-building observed facts and the layout records."""
        d = self.doc("f-bld-tall", {"wall": fact({"material": "brick", "rgb": [150, 60, 40]}, **PHOTO,
                                                  ids=["city:buildings/x.glb"], attribution="Someone (city)")},
                     self.SOURCES)
        f = run(self.rel, d, open_only=True)
        rep = f.report
        txt = json.dumps(rep) + json.dumps(f.layouts)
        self.assertNotIn("city:buildings", txt)
        self.assertNotIn("Someone", txt)
        self.assertNotIn("wall", rep["buildings"]["f-bld-tall"].get("observed") or {})
        self.assertEqual(rep["summary"]["observed"]["by_licence_class"].get("PRIVATE", 0), 0)
        g = run(self.rel, d, open_only=False)                    # not open-only: applied, but as PRIVATE
        self.assertEqual(g.report["buildings"]["f-bld-tall"]["observed"]["wall"]["licence_class"], "PRIVATE")
        self.assertTrue(all(c["licence_class"] == "PRIVATE" for c in g.report["observations"]["credits"]
                            if c["attribution"]))

    # ---- finding 5: one observation schema -------------------------------------------------------------------------------
    def test_observation_fields_read_later_are_typed(self):
        good = fact("dark", **PHOTO)
        FA.load_observations(self.doc("f-bld-tall", {"frame": good}), self.frame)
        bad_facts = [dict(good, source=["street photo"]), dict(good, source={"a": 1}), dict(good, source="  "),
                     dict(good, label=5), dict(good, ids="bag:1"), dict(good, ids=[1, 2]),
                     dict(good, licence_class="open"), dict(good, licence=["CC BY 4.0"]),
                     dict(good, attribution={"name": "x"}), dict(good, colour="red")]
        for b in bad_facts:
            with self.assertRaises(ValueError, msg=str(b)):
                FA.load_observations(self.doc("f-bld-tall", {"frame": b}), self.frame)
        d = self.doc("f-bld-tall", {"frame": good})
        d["sources"] = {"x": ["not", "a", "record"]}
        with self.assertRaises(ValueError):
            FA.load_observations(d, self.frame)
        d = self.doc("f-bld-tall", {"frame": good})
        d["buildings"]["f-bld-tall"]["extra"] = 1
        with self.assertRaises(ValueError):
            FA.load_observations(d, self.frame)

    def test_layout_fields_read_later_are_typed(self):
        f = run(self.rel, self.doc("f-bld-tall", {"balconies": fact({"kind": "slab", "every_bay": True}, **PHOTO),
                                                  "awning": fact({"kind": "black"}, **PHOTO)}))
        rec = f.layouts["f-bld-tall"]
        FA.check_layout(rec)
        first = {t: lambda r, t=t: elements(r, t)[0] for t in ("window", "balcony", "band", "door")}
        edits = [("window", "u", ["a", "b"]), ("window", "glass", "nope"), ("window", "frame", {"style": "x"}),
                 ("window", "sill", {"material": "solid_slab", "h": "0.1", "over": 0, "out": 0.1}),
                 ("balcony", "rail", "rail_nope"), ("balcony", "rail_h", "1.05"), ("balcony", "kind", 3),
                 ("band", "faces", "xyz"), ("band", "role", 7), ("door", "head", {"material": "solid_slab"}),
                 ("window", "depth", float("nan")), ("balcony", "unknown_key", 1)]
        for typ, key, val in edits:
            bad = copy.deepcopy(rec)
            first[typ](bad)[key] = val
            with self.assertRaises(ValueError, msg=(typ, key, val)):
                FA.check_layout(bad)
        for path, val in ((("floors", "z0"), "1"), (("wall_material",), "unobtainium")):
            bad = copy.deepcopy(rec)
            tgt = bad
            for k in path[:-1]:
                tgt = tgt[k]
            tgt[path[-1]] = val
            with self.assertRaises(ValueError, msg=path):
                FA.check_layout(bad)
        bad = copy.deepcopy(rec)
        bad["walls"][0]["plane"] = {"n": [1.0], "d": 0.0}
        with self.assertRaises(ValueError):
            FA.check_layout(bad)

    # ---- finding 4: a canted oriel's front never folds over --------------------------------------------------------------
    def oriel(self, shape="canted", **kw):
        v = {"shape": shape, "floors": [1, 2], "bays": "middle"}
        v.update(kw)
        return {"oriels": fact(v, **PHOTO)}

    def test_canted_oriel_record_keeps_its_front(self):
        f = run(self.rel, self.doc("f-bld-tall", self.oriel(depth=1.2)))
        rec = f.layouts["f-bld-tall"]
        o = elements(rec, "oriel")
        self.assertTrue(o)
        for e in o:                                              # laid out: the depth was capped
            self.assertGreaterEqual(e["u"][1] - e["u"][0] - 2 * e["depth"], 0.6 - 1e-3)
        bad = copy.deepcopy(rec)
        e = elements(bad, "oriel")[0]
        e["u"] = [e["u"][0], e["u"][0] + 2.0]                    # 2 m wide, 1.2 m deep: reversed front
        e["depth"] = 1.2
        with self.assertRaises(ValueError):
            FA.check_layout(bad)
        with self.assertRaises(ValueError):                      # the builder takes no such record
            T10.run_facades(self.rel, layouts={"f-bld-tall": bad})

    # ---- findings 3 and 6, and the whole invariant --------------------------------------------------------------------------
    def test_band_storey_balconies_and_windows_stay_out_of_the_oriel(self):
        f = run(self.rel, self.doc("f-bld-tall", {**self.oriel("box"), "windows": fact("band", **PHOTO),
                                                  "balconies": fact({"kind": "slab", "every_bay": True}, **PHOTO)}))
        rec = f.layouts["f-bld-tall"]
        o = elements(rec, "oriel")
        self.assertEqual(len(o), 1)
        (u0, u1), (vb, vt) = o[0]["u"], o[0]["v"]
        sw = street_wall(rec)
        bal = [e for e in sw["elements"] if e["type"] == "balcony"]
        self.assertTrue(bal)                                     # balconies still run where there is no oriel
        for e in bal:
            self.assertFalse(e["u"][0] < u1 and e["u"][1] > u0 and e["v"][0] < vt and e["v"][1] + 1.05 > vb, e)
        for e in sw["elements"]:
            if e["type"] in FA.OPENINGS:
                self.assertFalse(e["u"][0] < u1 + 0.15 and e["u"][1] > u0 - 0.15 and e["v"][0] < vt and
                                 e["v"][1] > vb, e)
        self.whole_invariant(f)

    def whole_invariant(self, f):
        """Over the emitted extents (Facades.elements, from the builder's own output): every overhead protrusion
        clears the ground by CLEAR_ABOVE_GROUND_M under its whole box (5 cm grid, its lowest point), no two bodies
        of one wall overlap, and no opening lies behind an oriel."""
        by_wall = defaultdict(list)
        for x in f.elements:
            fid, kind, u0, u1, z0, z1, w0, w1, o, r, n = x
            by_wall[(fid, tuple(np.round(o, 6)), tuple(np.round(n, 6)))].append((kind, (u0, u1, z0, z1, w0, w1)))
            if kind in ("plinth", "windows", "doors", "balcony_door", "shopfronts") or w1 <= 0.0:
                continue
            uu, ww = np.meshgrid(np.linspace(u0, u1, max(2, int((u1 - u0) / 0.05) + 1)),
                                 np.linspace(max(w0, 0.0), w1, max(2, int(w1 / 0.05) + 1)))
            xy = o + uu.ravel()[:, None] * r + ww.ravel()[:, None] * n
            rows, z, _ = f.ground.heights(xy)
            z = z[z <= z1 + FA.CLEAR_ABOVE_GROUND_M]
            if len(z):
                self.assertGreaterEqual(z0 - z.max(), FA.CLEAR_ABOVE_GROUND_M - 1e-9, (fid, kind, x[2:8]))
        for key, items in by_wall.items():
            bodies = [b for k, b in items if k in OCCUPYING_KINDS]
            for i in range(len(bodies)):
                for j in range(i + 1, len(bodies)):
                    a, b = bodies[i], bodies[j]
                    self.assertFalse(all(min(a[2 * k + 1], b[2 * k + 1]) - max(a[2 * k], b[2 * k]) > 1e-4
                                         for k in range(3)), (key, a, b))
            for k, b in items:
                if k in OPENING_KINDS:
                    for k2, ob in items:
                        if k2 == "oriel":
                            self.assertFalse(b[0] < ob[1] and b[1] > ob[0] and b[2] < ob[3] and b[3] > ob[2],
                                             (key, k, b, ob))

    def test_whole_invariant_over_fact_combinations(self):
        combos = [{**self.oriel("canted", bays="all"), "balconies": fact({"kind": "slab", "run": True}, **PHOTO)},
                  {**self.oriel("round", floors=[1]), "windows": fact("band", **PHOTO),
                   "balconies": fact({"kind": "french", "every_bay": True}, **PHOTO)},
                  {**self.oriel("box", bays="ends"), "balconies": fact({"kind": "slab", "shape": "round",
                                                                         "every_bay": True}, **PHOTO),
                   "course": fact(True, **PHOTO)}]
        for facts in combos:
            self.whole_invariant(run(self.rel, self.doc("f-bld-tall", facts)))

    def test_supplied_layout_goes_through_the_same_decision(self):
        """A supplied record whose balcony hangs 1 m above the ground, or which puts a balcony into an oriel, is not
        built as given."""
        f = run(self.rel, self.doc("f-bld-tall", {**self.oriel("box"),
                                                  "balconies": fact({"kind": "slab", "floors": [3]}, **PHOTO)}))
        rec = json.loads(json.dumps(f.layouts["f-bld-tall"]))
        base = T10.run_facades(self.rel, layouts={"f-bld-tall": rec}).report["buildings"]["f-bld-tall"]["rejected"]
        low = copy.deepcopy(rec)
        b = elements(low, "balcony")[0]
        b["v"] = [Z0 + 1.0, Z0 + 1.2]
        g = T10.run_facades(self.rel, layouts={"f-bld-tall": low})
        self.assertEqual(g.report["buildings"]["f-bld-tall"]["rejected"], base + 1)
        into = copy.deepcopy(rec)
        o = elements(into, "oriel")[0]
        b = elements(into, "balcony")[0]
        b["u"], b["v"] = [o["u"][0] + 0.2, o["u"][1] - 0.2], [o["v"][0] + 0.5, o["v"][0] + 0.7]
        g = T10.run_facades(self.rel, layouts={"f-bld-tall": into})
        self.assertEqual(g.report["buildings"]["f-bld-tall"]["rejected"], base + 1)

    def test_decision_is_taken_after_rounding(self):
        """Finding 6: the underside is 2.50002 m above the ground before rounding and 2.49998 m after (the record
        stores 0.1 mm). Whatever the decision, the emitted geometry of the stored record keeps the full rule."""
        gz = 0.20002
        f = fake_facades(gz)
        B = {"F": {"balcony_kind": "slab", "trim": "stone_light"}, "z0": 0.0, "rail": "glass", "bal_alt": False}
        e = f._layout_balcony(FakeSeg, 2.0, 3.0, 2.90004, B)
        if e is not None:
            self.assertGreaterEqual(emitted_min_z(f, e) - gz, FA.CLEAR_ABOVE_GROUND_M)
        e = f._layout_balcony(FakeSeg, 6.0, 3.0, 2.90007, B)             # 2.50005 -> 2.50008: kept either way
        self.assertIsNotNone(e)
        self.assertGreaterEqual(emitted_min_z(f, e) - gz, FA.CLEAR_ABOVE_GROUND_M)

    # ---- DEMO-REV3 (reviews/DEMO-REV3-codex.md) ----------------------------------------------------------------------
    def test_a_fact_without_a_cited_source_is_not_open(self):
        wall = {"material": "brick", "rgb": [150, 60, 40]}
        for kw in (dict(ids=None), dict(ids=None, src="city"), dict(ids=["wall:f_1"]), dict(ids=["city"])):
            d = self.doc("f-bld-tall", {"wall": fact(wall, **dict(PHOTO, **kw))}, self.SOURCES)
            out, _ = FA.load_observations(d, self.frame, open_only=True)
            self.assertNotIn("wall", out.get("f-bld-tall", {}), kw)
        both = {"city": {"licence_class": "OPEN", "licence": "PRIVATE"}}            # a record that contradicts itself
        d = self.doc("f-bld-tall", {"wall": fact(wall, **PHOTO, ids=["city:42"])}, dict(self.SOURCES, **both))
        out, rep = FA.load_observations(d, self.frame, open_only=True)
        self.assertNotIn("wall", out.get("f-bld-tall", {}))
        self.assertNotIn("city", rep["sources"])

    def test_unhashable_values_are_validation_errors(self):
        d = self.doc("f-bld-tall", {"wall": dict(fact({"material": "brick"}, **PHOTO), licence_class=[])})
        with self.assertRaises(ValueError):
            FA.load_observations(d, self.frame)
        rec = run(self.rel, self.doc("f-bld-tall", {})).layouts["f-bld-tall"]
        with self.assertRaises(ValueError):
            FA.check_layout(dict(rec, wall_material={}))

    def test_a_deep_band_cannot_pass_as_a_plinth(self):
        rec = copy.deepcopy(run(self.rel, self.doc("f-bld-tall", {})).layouts["f-bld-tall"])
        FA.check_layout(rec)
        band = elements(rec, "band")[0]
        band.update(role="plinth", depth=1.0)
        with self.assertRaises(ValueError):
            FA.check_layout(rec)


if __name__ == "__main__":
    unittest.main()
