"""MARK-2 (US) tests: rule table and marking validator (invalid fixtures from MARK-1 5 / DESIGN_MARK2.md 5 M12),
the pure planner on a synthetic street scene, draping, identity checks and the opt-in hooks.

Fail-first: on a tree without compiler/adapters/beamng/us_markings.py every test errors at import.
Run: <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_mark2_us.py
"""
import copy
import inspect
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters")]

from beamng import us_markings as UM  # noqa: E402

R = UM.load_rules()


def ident(lon, lat):
    return np.stack([np.asarray(lon, float), np.asarray(lat, float)], axis=1)


def node(i, x, y, **tags):
    return {"type": "node", "id": i, "lon": x, "lat": y, **({"tags": tags} if tags else {})}


def way(i, nodes, xy, **tags):
    return {"type": "way", "id": i, "nodes": nodes, "geometry": [{"lon": x, "lat": y} for x, y in xy], "tags": tags}


def scene(extra_ways=(), extra_nodes=(), **w1tags):
    """Way 1 (secondary, two-way, lanes 2) x 0..200 on y=0 with a junction at x=100 (way 2, residential one-way
    N-S, signals at the junction node 3), crossing nodes 6 (x=40, yes, uncontrolled), 2 (x=90, lines), 5 (x=150, no),
    a driveway (service) at node 7 (x=60) and a footway crossing way."""
    t1 = dict(highway="secondary", lanes="2", name="A")
    t1.update(w1tags)
    els = [node(1, 0, 0), node(6, 40, 0, highway="crossing", crossing="marked", **{"crossing:markings": "yes"}),
           node(7, 60, 0), node(2, 90, 0, highway="crossing", **{"crossing:markings": "lines"}),
           node(3, 100, 0, highway="traffic_signals"), node(5, 150, 0, highway="crossing",
                                                            crossing="unmarked", **{"crossing:markings": "no"}),
           node(4, 200, 0), node(10, 100, -50), node(11, 100, 50), node(12, 60, 12), node(20, 90, -8),
           node(21, 90, 8)]
    els += list(extra_nodes)
    els += [way(1, [1, 6, 7, 2, 3, 5, 4], [(0, 0), (40, 0), (60, 0), (90, 0), (100, 0), (150, 0), (200, 0)], **t1),
            way(2, [10, 3, 11], [(100, -50), (100, 0), (100, 50)], highway="residential", oneway="yes"),
            way(3, [7, 12], [(60, 0), (60, 12)], highway="service", service="driveway"),
            way(9, [20, 2, 21], [(90, -8), (90, 0), (90, 8)], highway="footway", footway="crossing")]
    els += list(extra_ways)
    ways, ntags, nxy = UM.parse_osm({"elements": els}, ident)
    offs = {1: (5.0, 5.0, "test"), 2: (4.0, 4.0, "test"), 3: (2.0, 2.0, "test")}
    for w in extra_ways:
        offs[w["id"]] = (6.0, 6.0, "test")
    return ways, ntags, offs


def by_id(marks):
    return {m["rec"]["id"]: m for m in marks}


class TestRulesAndValidator(unittest.TestCase):
    def test_table_valid_and_cited(self):
        self.assertEqual(UM.validate_rules(R), [])
        for k, e in R["values"].items():
            self.assertTrue(e["cite"] and e["label"], k)

    def test_table_rejects_bar_gap_ratio(self):
        bad = copy.deepcopy(R)
        bad["values"]["bar_gap_m"]["value"] = 1.2        # inside [0.30, 1.52] but > 2.5 x 0.46
        self.assertTrue(any("2.5" in p for p in UM.validate_rules(bad)))

    def good(self):
        return {"crosswalk": dict(type="crosswalk", style="continental", width_along_m=3.05, bar_m=0.46,
                                  bar_gap_m=0.46, n_bars=5, fact="INFERRED"),
                "ladder": dict(type="crosswalk", style="ladder", width_along_m=3.05, line_m=0.3, bar_m=0.46,
                               bar_gap_m=0.46, n_bars=3, fact="INFERRED"),
                "stop": dict(type="stop_line", line_m=0.46, gap_to_crosswalk_m=1.52, fact="INFERRED"),
                "centre": dict(type="centreline", line_m=0.10, gap_m=0.10, pattern="double_solid", fact="INFERRED"),
                "lane": dict(type="lane_line", line_m=0.10, dash_m=3.05, dash_gap_m=9.14, pattern="broken",
                             fact="INFERRED")}

    def test_valid_fixtures_pass(self):
        for k, m in self.good().items():
            self.assertEqual(UM.validate_marking(m, R), [], k)

    def test_invalid_fixtures_rejected(self):
        g = self.good()
        cases = [("crosswalk", "bar_gap_m", 1.2),           # gap > 2.5 x bar width (MUTCD 3C.06)
                 ("crosswalk", "width_along_m", 1.5),       # crosswalk < 6 ft (3C.03)
                 ("crosswalk", "n_bars", 2),                # < 3 bars
                 ("crosswalk", "bar_m", 0.2),
                 ("ladder", "line_m", 0.1),
                 ("stop", "gap_to_crosswalk_m", 1.0),       # stop line < 4 ft before the crosswalk (3B.19)
                 ("stop", "line_m", 0.2),
                 ("centre", "gap_m", 0.25),                 # double gap > 2 x line width (3A.04)
                 ("centre", "line_m", 0.2),                 # line width outside 0.10-0.15
                 ("lane", "dash_m", 3.0),                   # broken pattern not 3.05/9.14
                 ("lane", "dash_gap_m", 6.0),
                 ("lane", "fact", "OBSERVED")]              # no observation input exists
        for k, f, v in cases:
            m = dict(g[k], **{f: v})
            self.assertTrue(UM.validate_marking(m, R), f"{k}.{f}={v} accepted")


class TestTagRules(unittest.TestCase):
    def test_centreline_rule(self):
        self.assertTrue(UM.centreline_rule({"highway": "secondary", "lanes": "2"}, 6.0, R)[0])
        self.assertFalse(UM.centreline_rule({"highway": "secondary", "lanes": "2", "oneway": "yes"}, 9, R)[0])
        self.assertFalse(UM.centreline_rule({"highway": "service"}, 9, R)[0])
        self.assertFalse(UM.centreline_rule({"highway": "residential"}, 9, R)[0])          # lanes not tagged
        self.assertTrue(UM.centreline_rule({"highway": "residential", "lanes": "2"}, 5.0, R)[0])
        self.assertFalse(UM.centreline_rule({"highway": "residential", "lanes": "2"}, 4.5, R)[0])
        self.assertFalse(UM.centreline_rule({"highway": "primary", "lanes": "2", "lane_markings": "no"}, 9, R)[0])
        self.assertTrue(UM.centreline_rule({"highway": "unclassified"}, 6.2, R)[0])
        self.assertFalse(UM.centreline_rule({"highway": "unclassified"}, 5.9, R)[0])

    def test_crosswalk_style(self):
        S = UM.crosswalk_style
        self.assertEqual(S({"crossing:markings": "lines"}, False)[0], "transverse")
        self.assertEqual(S({"crossing:markings": "ladder"}, False)[0], "ladder")
        self.assertEqual(S({"crossing:markings": "zebra"}, False)[0], "continental")
        self.assertEqual(S({"crossing:markings": "yes"}, True)[0], "transverse")
        self.assertEqual(S({"crossing:markings": "yes"}, False)[0], "continental")
        self.assertIsNone(S({"crossing:markings": "no"}, True)[0])
        self.assertIsNone(S({"crossing": "unmarked"}, True)[0])
        self.assertEqual(S({"crossing": "traffic_signals"}, True), ("transverse", "presence_from_signal"))

    def test_parking_side_and_kerb_offsets(self):
        t = {"parking:left": "street_side", "parking:left:orientation": "perpendicular",
             "parking:condition:right": "ticket", "parking:right": "yes"}
        self.assertEqual(UM.parking_side(t, "left"), ("perpendicular", None, False))
        self.assertEqual(UM.parking_side(t, "right"), ("parallel", None, True))
        self.assertEqual(UM.parking_side({"parking:both": "no"}, "left")[0], None)
        self.assertEqual(UM.parking_side({"parking:lane:right": "diagonal"}, "right")[0], "diagonal")
        self.assertEqual(UM.kerb_offsets("lidar_kerb(l=6775mm,r=5900mm,unc=40mm)", 12675), (6.775, 5.9, "lidar_kerb"))
        self.assertEqual(UM.kerb_offsets("osm_lanes(2)x3000mm", 6000), (3.0, 3.0, "osm_lanes"))


class TestPlan(unittest.TestCase):
    def setUp(self):
        self.ways, self.ntags, self.offs = scene()
        self.marks, self.cnt = UM.plan(self.ways, self.ntags, self.offs, R)
        self.M = by_id(self.marks)

    def test_crosswalks_by_tag(self):
        self.assertEqual(self.M["crosswalk:node/2"]["rec"]["style"], "transverse")
        cont = self.M["crosswalk:node/6"]["rec"]
        self.assertEqual(cont["style"], "continental")
        self.assertGreaterEqual(cont["n_bars"], 3)
        self.assertNotIn("crosswalk:node/5", self.M)                   # markings=no -> none
        for m in self.marks:
            self.assertEqual(UM.validate_marking(m["rec"], R), [])
            self.assertEqual(m["rec"]["fact"], "INFERRED")
            self.assertTrue(m["rec"]["source"]["osm"].startswith("way/"))
            self.assertTrue(m["rec"]["rule"])

    def test_stop_line_only_on_controlled_approach(self):
        stops = [m["rec"] for m in self.marks if m["rec"]["type"] == "stop_line"]
        self.assertEqual([s["id"] for s in stops], ["stop_line:node/2:fwd"])   # signal 10 m downstream, forward only
        s, cw = stops[0], self.M["crosswalk:node/2"]["rec"]
        self.assertGreaterEqual(cw["s_m"][0] - s["s_m"][1], 1.22 - 1e-9)
        C = self.M["stop_line:node/2:fwd"]["strips"][0][2]
        self.assertTrue(np.all(C[:, 0] < 90 - 3.05 / 2 - 1.22))          # upstream of the crosswalk (x smaller)
        self.assertTrue(np.all(C[:, 1] <= 0.0 + 1e-9))                     # right half (forward lanes), y <= centre

    def test_no_stop_line_without_control(self):
        ways, ntags, offs = scene()
        ntags[3] = {}                                                     # remove the signal
        marks, _ = UM.plan(ways, ntags, offs, R)
        self.assertFalse([m for m in marks if m["rec"]["type"] == "stop_line"])

    def test_centreline_and_junction_zone(self):
        cl = self.M["centreline:way/1"]
        self.assertEqual(cl["rec"]["colour"], "yellow")
        pts = np.concatenate([c for _, _, c in cl["strips"]])
        self.assertFalse(np.any((pts[:, 0] > 95.0 + 1e-6) & (pts[:, 0] < 105.0 - 1e-6)))   # junction zone R = 4 + 1
        self.assertFalse(np.any((pts[:, 0] > 90 - 1.6) & (pts[:, 0] < 90 + 1.6)))          # over the crosswalk
        ys = sorted({round(float(y), 3) for y in pts[:, 1]})
        self.assertEqual(ys, [-0.125, 0.125])                              # arterial 0.15 lines, 0.10 gap
        self.assertNotIn("centreline:way/2", self.M)                      # one-way
        self.assertFalse([k for k in self.M if k.startswith(("centreline:way/3", "lane_line:way/3"))])   # service
        self.assertFalse([k for k in self.M if "way/9" in k])             # footway: never a marking

    def test_no_fragment_between_cuts(self):
        """Fix round (DESIGN_MARK2.md 6): the crosswalk at x = 92 leaves 1.2 m to the junction zone (x >= 95); no
        centreline piece may be drawn there (a fragment inside the intersection)."""
        ways, ntags, offs = scene()
        ways[1]["xy"] = ways[1]["xy"].copy()
        ways[1]["xy"][3] = (92.0, 0.0)
        cl = by_id(UM.plan(ways, ntags, offs, R)[0])["centreline:way/1"]
        pts = np.concatenate([c for _, _, c in cl["strips"]])
        self.assertFalse(np.any((pts[:, 0] > 92.0) & (pts[:, 0] < 95.0)))

    def test_lane_line_pattern(self):
        w = way(30, [31, 32], [(0, 100), (300, 100)], highway="primary", oneway="yes", lanes="2")
        ways, ntags, offs = scene(extra_ways=[w], extra_nodes=[node(31, 0, 100), node(32, 300, 100)])
        marks, _ = UM.plan(ways, ntags, offs, R)
        ll = by_id(marks)["lane_line:way/30:one"]
        self.assertEqual(ll["rec"]["offsets_m"], [0.0])
        xs = sorted((c[0, 0], c[-1, 0]) for _, _, c in ll["strips"])
        lens = [b - a for a, b in xs]
        gaps = [xs[i + 1][0] - xs[i][1] for i in range(len(xs) - 1)]
        self.assertTrue(all(abs(L - 3.05) < 1e-6 for L in lens))
        self.assertTrue(all(abs(g - 9.14) < 1e-6 for g in gaps))
        self.assertEqual(ll["strips"][0][1], 0.15)                        # arterial width
        self.assertNotIn("centreline:way/30", by_id(marks))

    def test_stalls(self):
        wp = way(40, [41, 42], [(0, -100), (100, -100)], highway="unclassified", oneway="yes", lanes="1",
                 **{"parking:left": "street_side", "parking:left:orientation": "perpendicular",
                    "parking:right": "yes", "parking:right:orientation": "parallel"})
        ways, ntags, offs = scene(extra_ways=[wp], extra_nodes=[node(41, 0, -100), node(42, 100, -100)])
        offs[40] = (9.0, 3.0, "test")
        marks, cnt = UM.plan(ways, ntags, offs, R)
        M = by_id(marks)
        st = M["stalls:way/40:left"]
        self.assertEqual(st["rec"]["orientation"], "perpendicular")
        self.assertGreater(st["rec"]["stall_lines"], 20)
        C = st["strips"][0][2]
        self.assertAlmostEqual(float(np.linalg.norm(C[-1] - C[0])), 5.49, places=6)
        self.assertAlmostEqual(float(C[0, 1]), -100 + 9.0 - 0.15, places=6)   # from the left kerb, inset 0.15
        self.assertNotIn("stalls:way/40:right", M)                         # parallel, not marked, not metered
        wp2 = dict(wp, tags=dict(wp["tags"], **{"parking:right:markings": "yes"}))
        ways, ntags, offs = scene(extra_ways=[wp2], extra_nodes=[node(41, 0, -100), node(42, 100, -100)])
        offs[40] = (9.0, 3.0, "test")
        self.assertIn("stalls:way/40:right", by_id(UM.plan(ways, ntags, offs, R)[0]))

    def test_angled_stall_leans_nose_in(self):
        wp = way(50, [51, 52], [(0, -200), (100, -200)], highway="residential", oneway="yes", lanes="1",
                 **{"parking:right": "yes", "parking:right:orientation": "diagonal"})
        ways, ntags, offs = scene(extra_ways=[wp], extra_nodes=[node(51, 0, -200), node(52, 100, -200)])
        marks, _ = UM.plan(ways, ntags, offs, R)
        C = by_id(marks)["stalls:way/50:right"]["strips"][0][2]
        d = C[-1] - C[0]                                                  # kerb end -> aisle end
        self.assertGreater(d[1], 0)                                       # into the road (right kerb at y=-206)
        self.assertLess(d[0], 0)                                          # aisle end upstream of travel (+x)
        self.assertAlmostEqual(float(np.degrees(np.arctan2(d[1], -d[0]))), 60.0, places=6)

    def test_deterministic(self):
        a, _ = UM.plan(*scene(), R)
        b, _ = UM.plan(*scene(), R)
        self.assertEqual(json.dumps([m["rec"] for m in a], default=str), json.dumps([m["rec"] for m in b], default=str))
        for ma, mb in zip(a, b):
            for sa, sb in zip(ma["strips"], mb["strips"]):
                self.assertTrue(np.array_equal(sa[2], sb[2]))


class TestDrape(unittest.TestCase):
    def test_lift_and_split(self):
        # road surface: x in [0, 10] at z = 1 + 0.01 x; nothing for x in (4, 5)
        tris = []
        for x0, x1 in ((0, 4), (5, 10)):
            a, b, c, d = [x0, -5, 1 + .01 * x0], [x1, -5, 1 + .01 * x1], [x1, 5, 1 + .01 * x1], [x0, 5, 1 + .01 * x0]
            tris += [[a, b, c], [a, c, d]]
        S = UM.Surface(np.array(tris, float))
        C = np.column_stack([np.linspace(0, 10, 21), np.zeros(21)])
        parts = UM.drape_strip(C, 0.3, S.z, R)
        self.assertEqual(len(parts), 2)
        for P, T in parts:
            self.assertTrue(np.allclose(P[:, 2] - (1 + .01 * P[:, 0]), 0.02))
            self.assertFalse(np.any((P[:, 0] > 4 + 1e-9) & (P[:, 0] < 5 - 1e-9)))
            n = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
            self.assertTrue(np.all(n[:, 2] > 0))
        self.assertEqual(UM.drape_strip(C + [0, 50], 0.3, S.z, R), [])   # off the carriageway: nothing

    def test_crease_inside_a_chord(self):
        """Fix-round regression (DESIGN_MARK2.md 6, M6): a surface crease between two 1 m samples (a 0.10 m dip at
        x = 0.5) must not leave the paint face outside 0.010-0.030 m above the surface."""
        xs = [0.0, 0.5, 1.0, 1.5, 2.0]
        zs = [0.0, -0.10, 0.0, -0.10, 0.0]
        tris = []
        for i in range(4):
            a, b = [xs[i], -2, zs[i]], [xs[i + 1], -2, zs[i + 1]]
            c, d = [xs[i + 1], 2, zs[i + 1]], [xs[i], 2, zs[i]]
            tris += [[a, b, c], [a, c, d]]
        S = UM.Surface(np.array(tris, float))
        C = np.array([[0.0, 0.0], [1.0, 0.0], [2.0, 0.0]])
        parts = UM.drape_strip(C, 0.15, S.z, R)
        P, T = parts[0]
        cen = P[T].mean(axis=1)
        dz = cen[:, 2] - S.z(cen[:, :2])
        self.assertTrue(np.all((dz >= 0.010) & (dz <= 0.030)), dz)


class TestIdentityAndHooks(unittest.TestCase):
    class FakeRel:
        def __init__(self, d, markings=None):
            self.dir, self.markings = Path(d), markings

    def test_refuses_unknown_osm_file_and_release_markings(self):
        with tempfile.TemporaryDirectory() as d:
            osm = Path(d) / "o.json"
            osm.write_text('{"elements": []}')
            (Path(d) / "provenance.json").write_text('{"source_id":"org.osm.overpass","source_version":"sha256:00"}')
            with self.assertRaises(UM.USMarkingsError):
                UM.USMarkings(self.FakeRel(d), [], osm, log=lambda *a: None)
            import hashlib
            h = hashlib.sha256(osm.read_bytes()).hexdigest()
            (Path(d) / "provenance.json").write_text('{"source_id":"org.osm.overpass","source_version":"sha256:%s"}'
                                                     % h)
            with self.assertRaises(UM.USMarkingsError):
                UM.USMarkings(self.FakeRel(d, markings={"markings": []}), [], osm, log=lambda *a: None)

    def test_opt_in_hooks(self):
        from beamng import build as B
        self.assertIsNone(inspect.signature(B.build).parameters["us_markings"].default)
        src = (ROOT / "compiler/adapters/beamng/run.py").read_text()
        self.assertIn('"--us-markings"', src)
        self.assertIn('**({"us_markings": a.us_markings} if a.us_markings else {})', src)


if __name__ == "__main__":
    unittest.main()
