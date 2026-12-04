"""MARK-1 tests: lane tables from NVDB / OSM codes, topology-derived roles, dash phase anchored to the road key (tile
invariance), stable IDs, exact draping on a curved, sloped, banked strip with a crest 'deck' between two approach
features, product determinism / fail-closed decoding, and the checker against deliberately invalid fixtures
(fail-first: every invalid fixture must FAIL the named check; a naive vertex-only drape must fail on_surface).
Synthetic only. Run: <venv python> -I -B -m unittest compiler.tests.test_mark1
"""
import copy
import json
import unittest

import numpy as np

from compiler.coordinates import LocalFrame, frame_from_geodetic
from compiler.real.markings import check as CK
from compiler.real.markings import generate as G
from compiler.real.markings import lanes as LN
from compiler.real.markings import model as MD
from compiler.real.markings import product as PR
from compiler.real.markings.drape import Surface
from compiler.real.markings.proto import corridor, drape_all
from compiler.real.refline.core import RefLine

FRAME = frame_from_geodetic(60.385, 5.34, 50.0)
FREC = FRAME.to_record()
R, LEN, HALF = 150.0, 120.0, 4.0


def _z(s, t):
    return 0.03 * s + 0.04 * t + 1.0 * np.exp(-((s - 60.0) / 8.0) ** 2)      # slope + banking + crest ("deck")


def _fixture():
    u = np.arange(0.0, LEN + 20.0, 1.0)
    ref = RefLine(np.c_[R * np.sin(u / R), R - R * np.cos(u / R)], tol_m=0.01)
    st = np.arange(0.0, LEN + 1e-9, 2.0)
    fr = np.array([-1, -0.5, 0, 0.5, 1]) * HALF
    feats, V_all, T_all, F_all = [], [], [], []
    for name, (a, b) in (("f-a", (0, 40)), ("f-deck", (40, 80)), ("f-c", (80, 120))):
        ss = st[(st >= a) & (st <= b)]
        S, Tt = np.meshgrid(ss, fr, indexing="ij")
        XY = ref.point(S.ravel(), Tt.ravel())
        V = np.c_[XY, _z(S.ravel(), Tt.ravel())]
        n, m = len(ss), len(fr)
        q = (np.arange(n - 1)[:, None] * m + np.arange(m - 1)[None, :]).ravel()
        T = np.r_[np.c_[q, q + m, q + m + 1], np.c_[q, q + m + 1, q + 1]]
        feats.append({"feature_id": name, "positions_q": FRAME.local_to_ecef_q(V).ravel(), "triangles": T.ravel()})
        V_all.append(V); T_all.append(T + sum(len(v) for v in V_all[:-1])); F_all += [name] * len(T)
    # the surface the generator sees is the DELIVERED one: decoded from quanta like a release
    Vd = [FRAME.ecef_q_to_local(np.asarray(f["positions_q"]).reshape(-1, 3)) for f in feats]
    surf = Surface(np.concatenate(Vd), np.concatenate(T_all), np.array(F_all))
    return ref, surf, feats


def _build(ref, surf, felt="1,2", zones=()):
    key = "test:road"
    cor = corridor(ref, surf.union(), key, s_hi=LEN)
    for z in zones:
        cor.zones.append(z)
    table = LN.from_nvdb(key, felt, True)
    marks, rep = G.lines(table, cor, "le50", "PROCEDURAL")
    drape_all(marks, surf, lambda s, t: ref.point(np.asarray(s), np.asarray(t)))
    sr = np.r_[np.arange(0, LEN, 1.0), LEN]
    zr = [{"zone_id": z[2], "road_key": key, "s0_mm": int(z[0] * 1000), "s1_mm": int(z[1] * 1000)} for z in zones]
    rep2 = {"support_steps_mm": [[int(x * 1000), int(y * 1000), int(d * 1000)] for x, y, d in surf.steps]}
    data = PR.encode(marks, FREC, [table.to_record()], zr, {"release": "synthetic"}, rep2,
                     {key: np.c_[ref.xy(sr), np.zeros(len(sr))]})
    return marks, data


def _set_run(doc, m_i, p_i, r_i, enu):
    origin = np.asarray(FREC["origin_q"], np.int64)
    q = FRAME.local_to_ecef_q(np.asarray(enu, float)) - origin
    doc["markings"][m_i]["pieces"][p_i]["runs_q"][r_i] = [int(v) for v in q.ravel()]


def _first(doc, mtype, slot=""):
    return next(i for i, m in enumerate(doc["markings"]) if m["type"] == mtype and m["slot"].startswith(slot))


class LaneTables(unittest.TestCase):
    def roles(self, t):
        return [MD.boundary_role(t, k) for k in range(len(t.lanes) + 1)]

    def test_nvdb_two_way(self):
        t = LN.from_nvdb("k", "1,2", True)
        self.assertEqual([(l.lane_id, l.direction) for l in t.lanes], [(1, "backward"), (-1, "forward")])
        self.assertEqual(self.roles(t), ["edge_line", "centre_line", "edge_line"])
        t2 = LN.from_nvdb("k", "1,2", False)            # link against +s: odd lane (with link) now backward, left
        self.assertEqual([l.direction for l in t2.lanes], ["backward", "forward"])

    def test_nvdb_four_lanes_bus_turn(self):
        t = LN.from_nvdb("k", "1,2,3,4", True)
        self.assertEqual(self.roles(t), ["edge_line", "lane_line", "centre_line", "lane_line", "edge_line"])
        t = LN.from_nvdb("k", "1#2#3K#4K", True)
        self.assertEqual(self.roles(t), ["edge_line", "bus_lane_line", "centre_line", "bus_lane_line", "edge_line"])
        t = LN.from_nvdb("k", "1,1H1,2", True)
        self.assertEqual([l.type for l in t.lanes], ["driving", "driving", "turn"])
        self.assertEqual(self.roles(t)[2], "turn_lane_line")
        with self.assertRaises(ValueError):
            LN.from_nvdb("k", "1X", True)

    def test_osm(self):
        t, _ = LN.from_osm("k", {"lanes": "2"}, True, "NL")
        self.assertEqual(self.roles(t), ["edge_line", "centre_line", "edge_line"])
        t, _ = LN.from_osm("k", {"lanes": "2", "oneway": "yes", "turn:lanes": "left|through;right"}, True, "NL")
        self.assertEqual([l.turn for l in t.lanes], ["left", "through;right"])
        self.assertEqual(self.roles(t)[1], "lane_line")
        t, notes = LN.from_osm("k", {"lanes": "2", "lane_markings": "no"}, True, "NL")
        self.assertIsNone(t)
        t, _ = LN.from_osm("k", {"lanes": "2", "turn:lanes:forward": "left|right", "lanes:forward": "2",
                                 "lanes:backward": "1"}, False, "NL")
        # way runs against +s: its forward lanes are left of +s, travelling backward
        self.assertEqual([l.direction for l in t.lanes], ["backward", "backward", "forward"])


class DashAndIds(unittest.TestCase):
    def test_phase_anchor_tile_invariance(self):
        whole = G.dash_intervals(0.0, 100.0, 3000, 9000)
        cut = 37.3
        parts = G.dash_intervals(0.0, cut, 3000, 9000) + G.dash_intervals(cut, 100.0, 3000, 9000)
        merged = []
        for lo, hi, _ in parts:
            if merged and merged[-1][1] == lo:
                merged[-1] = (merged[-1][0], hi)
            else:
                merged.append((lo, hi))
        self.assertEqual([(lo, hi) for lo, hi, _ in whole], merged)
        self.assertTrue(all((lo % 12000) == 0 for lo, hi, c in whole if not c))

    def test_stable_id(self):
        a = MD.marking_id("no.nvdb.bru:1#refline", "centre_line", "b1:1|-1", 12_345)
        self.assertEqual(a, MD.marking_id("no.nvdb.bru:1#refline", "centre_line", "b1:1|-1", 12_400))
        self.assertNotEqual(a, MD.marking_id("no.nvdb.bru:1#refline", "edge_line", "b1:1|-1", 12_345))


class DrapeAndCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref, cls.surf, cls.feats = _fixture()
        cls.marks, cls.data = _build(cls.ref, cls.surf)
        cls.doc = PR.decode(cls.data)

    def run_check(self, doc):
        return CK.run(doc, self.feats)

    def test_valid_passes_and_crosses_deck_joints(self):
        res = self.run_check(self.doc)
        self.assertEqual(res["status"], "OK", json.dumps({k: v for k, v in res.items() if isinstance(v, dict)
                                                          and v.get("fail")}, default=str)[:1500])
        types = sorted({m["type"] for m in self.doc["markings"]})
        self.assertEqual(types, ["centre_line", "edge_line"])
        sup = set().union(*[set(m["support_features"]) for m in self.doc["markings"]])
        self.assertEqual(sup, {"f-a", "f-deck", "f-c"})          # lines run across both approach/deck joints
        edge = self.doc["markings"][_first(self.doc, "edge_line")]
        self.assertEqual(len(edge["pieces"]), 1)
        self.assertEqual(len(edge["pieces"][0]["runs_q"]), 1)      # one continuous run over the joints
        self.assertEqual(self.doc["markings"][_first(self.doc, "centre_line")]["colour_class"], "yellow")

    def test_determinism(self):
        _, data2 = _build(self.ref, self.surf)
        self.assertEqual(self.data, data2)

    def test_decode_fail_closed(self):
        d = json.loads(self.data)
        d["schema_version"] = 2
        with self.assertRaises(PR.MarkingsFormatError):
            PR.decode(json.dumps(d).encode())
        with self.assertRaises(PR.MarkingsFormatError):
            PR.decode(self.data.replace(b'"schema":"o3e.markings"', b'"schema": "o3e.markings"'))
        d = json.loads(self.data)
        d["markings"].append(d["markings"][0])
        from compiler import canon
        with self.assertRaises(PR.MarkingsFormatError):
            PR.decode(canon.canonical_bytes(d))

    # ---- fail-first invalid fixtures -------------------------------------------------------------------------
    def mutated(self, fn):
        d = copy.deepcopy(self.doc)
        fn(d)
        return self.run_check(d)

    def test_invalid_floating(self):
        def f(d):
            i = _first(d, "edge_line")
            r = PR.runs_enu(d, d["markings"][i]["pieces"][0])[0]
            r[len(r) // 2:, 2] += 0.05
            _set_run(d, i, 0, 0, r)
        self.assertGreater(self.mutated(f)["on_surface"]["fail"], 0)

    def test_invalid_outside_road(self):
        def f(d):
            i = _first(d, "edge_line", "b0:")                     # LEFT edge (t > 0): left normal ~ +y here
            r = PR.runs_enu(d, d["markings"][i]["pieces"][0])[0]
            r[:, 1] += 1.0                                      # pushed outward off the strip
            _set_run(d, i, 0, 0, r)
        res = self.mutated(f)
        self.assertGreater(res["inside_road"]["fail"], 0)

    def test_invalid_wrong_direction(self):
        def f(d):
            i = _first(d, "edge_line")
            r = PR.runs_enu(d, d["markings"][i]["pieces"][0])[0]
            _set_run(d, i, 0, 0, r[::-1])
        self.assertGreater(self.mutated(f)["direction"]["fail"], 0)

    def test_invalid_semantic_direction(self):
        def f(d):
            d["markings"][_first(d, "centre_line")]["separates"] = ["forward", "forward"]
        self.assertGreater(self.mutated(f)["direction"]["fail"], 0)

    def test_invalid_overlap(self):
        def f(d):
            dup = copy.deepcopy(d["markings"][_first(d, "edge_line")])
            dup["marking_id"] = "mk-duplicate"
            d["markings"].append(dup)
        self.assertGreater(self.mutated(f)["overlap"]["fail"], 0)

    def test_invalid_discontinuity(self):
        def f(d):
            i = _first(d, "edge_line")
            r = PR.runs_enu(d, d["markings"][i]["pieces"][0])[0]
            k = len(r) // 2
            origin = np.asarray(FREC["origin_q"], np.int64)
            d["markings"][i]["pieces"][0]["runs_q"] = [
                [int(v) for v in (FRAME.local_to_ecef_q(x) - origin).ravel()] for x in (r[:k], r[k + 3:])]
        self.assertGreater(self.mutated(f)["continuity"]["fail"], 0)

    def test_invalid_dash_phase(self):
        def f(d):
            m = d["markings"][_first(d, "centre_line")]
            p = next(p for p in m["pieces"] if not p["clipped"])
            p["s0_mm"] += 500
            p["s1_mm"] += 500
        self.assertGreater(self.mutated(f)["continuity"]["fail"], 0)

    def test_invalid_zone(self):
        def f(d):
            d["junction_zones"].append({"zone_id": "jz-test", "road_key": "test:road", "s0_mm": 50_000,
                                        "s1_mm": 56_000})
        self.assertGreater(self.mutated(f)["zones"]["fail"], 0)

    def test_zone_respected_by_generator(self):
        marks, data = _build(self.ref, self.surf, zones=[(50.0, 56.0, "jz-a")])
        doc = PR.decode(data)
        self.assertEqual(self.run_check(doc)["status"], "OK")
        for m in doc["markings"]:
            for p in m["pieces"]:
                self.assertFalse(p["s0_mm"] < 56_000 and p["s1_mm"] > 50_000)

    def test_naive_vertex_drape_floats(self):
        """Regression for the drape mechanism: heights sampled only at authoring vertices (no split at triangle
        edges) leave chords off the crest surface; the checker must catch it, the real drape must not."""
        def f(d):
            i = _first(d, "edge_line")
            m = d["markings"][i]
            st = np.asarray(m["pieces"][0]["st_mm"], float).reshape(-1, 2)[::8] / 1000.0
            xy = self.ref.point(st[:, 0], st[:, 1])
            z = []
            for p in xy:
                j = self.surf.locate(p)
                z.append(self.surf.z_on(j, p))
            _set_run(d, i, 0, 0, np.c_[xy, z])
        self.assertGreater(self.mutated(f)["on_surface"]["fail"], 0)


if __name__ == "__main__":
    unittest.main()
