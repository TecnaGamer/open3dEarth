"""DEMO-23-FIX tests (reviews/DEMO-REV-codex.md findings 1-5; 7 is in test_demo20.py). Synthetic fixtures only: the
DEMO-10 street release with hand-written shells, replacement meshes and observation files. Each case is an input the
earlier code accepted or mishandled.

Run: O3E_TEST_TMP=... nice -n 19 <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_demo23.py
"""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters")]

from beamng import check as CK  # noqa: E402
from beamng import facade as FA  # noqa: E402
from beamng import lidar_shapes as LS  # noqa: E402
from beamng import run as RUN  # noqa: E402
from beamng import trees as TR  # noqa: E402
from beamng.release import Release  # noqa: E402
from compiler.tests import test_demo2 as T2  # noqa: E402
from compiler.tests import test_demo10 as T10  # noqa: E402

Z0 = T10.Z0
TALL = "f-bld-tall"                      # released box x 30..50, y 12..26; the lane runs along y = -1.6
CUBE_T = [(4, 5, 6), (4, 6, 7), (0, 2, 1), (0, 3, 2), (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7),
          (2, 7, 6), (3, 0, 4), (3, 4, 7)]
AT_HOME = (30.0, 50.0, 12.0, 26.0)
ON_LANE = (30.0, 50.0, -3.0, 0.0)


def cube(x0, x1, y0, y1, h=6.0):
    P, _ = T2._box(x0, x1, y0, y1, Z0 - 0.2, Z0 + h)
    return P.tolist(), [list(t) for t in CUBE_T]


class Demo23Fix(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="demo23_", dir=base))
        cls.reldir = T10.make_release(cls.tmp / "rel")
        cls.rel = Release(cls.reldir)
        cls.route = cls.tmp / "route.json"
        cls.route.write_text(json.dumps(T2.ROUTE))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def shapes(self, V, T, name="s.json", pad=0):
        p = self.tmp / name
        p.write_text(json.dumps({"kind": LS.KIND, "version": LS.VERSION, "frame": self.rel.frame_digest, "release": self.rel.dir.name, "buildings": {
            TALL: {"status": "corrected", "mesh": {"V": V, "T": T}}}}) + " " * pad)
        return p

    def obs(self, facts, sources=None, name="o.json", pad=0):
        doc = {"kind": FA.OBS_KIND, "frame": self.rel.frame_digest, "sources": sources or {},
               "buildings": {TALL: {"facts": facts}}}
        p = self.tmp / name
        p.write_text(json.dumps(doc) + " " * pad)
        return p

    def build(self, out, *extra):
        return RUN.main(["build", "--release", str(self.reldir), "--out", str(self.tmp / out), "--route",
                         str(self.route), "--no-zip", *extra])

    # ---- 1: indices ------------------------------------------------------------------------------------------------
    def test_good_shell_loads(self):
        self.assertIn(TALL, LS.load_shapes(self.shapes(*cube(*AT_HOME)), self.rel))

    def test_negative_index_refused(self):
        """-1 used consistently for vertex 7 closes the mesh, renders right, and collides with another mesh's vertex."""
        V, T = cube(*AT_HOME)
        T = [[-1 if i == 7 else i for i in t] for t in T]
        with self.assertRaises(LS.ShapeError):
            LS.load_shapes(self.shapes(V, T), self.rel)
        self.assertFalse(LS.mesh_closed(np.array(V), np.array(T))[0])

    def test_malformed_meshes_refused(self):
        V, T = cube(*AT_HOME)
        for bad in ([[8 if i == 7 else i for i in t] for t in T], [[float(i) + 0.5 if i == 7 else i for i in t]
                                                                  for t in T], [t[:2] for t in T], []):
            with self.assertRaises(LS.ShapeError, msg=repr(bad[:2])):
                LS.load_shapes(self.shapes(V, bad), self.rel)

    # ---- 4: numbers and sizes ----------------------------------------------------------------------------------------
    def test_non_finite_vertex_refused(self):
        for x in (float("nan"), float("inf")):
            V, T = cube(*AT_HOME)
            V[6][2] = x
            with self.assertRaises(LS.ShapeError, msg=repr(x)):
                LS.load_shapes(self.shapes(V, T), self.rel)
            self.assertFalse(LS.mesh_closed(np.array(V), np.array(T))[0])

    def test_bad_numbers_in_observations_refused_on_load(self):
        for name, v in (("bay_m", float("nan")), ("bay_m", 0.0), ("storey_m", 0.0), ("storey_m", -3.0),
                        ("win_frac", float("inf")), ("floors", 10 ** 9), ("construction_year", float("nan")),
                        ("zones", {"lower": {"floors": 10 ** 9, "windows": "none"}})):
            fact = {name: {"value": v, "source": "t", "licence_class": "OPEN"}}
            for src in (self.obs(fact), json.loads(self.obs(fact).read_text())):
                with self.assertRaises(ValueError, msg=f"{name}={v!r}"):
                    FA.load_observations(src, self.rel.frame_digest)

    def test_oversized_files_refused(self):
        pad = 17 * 2 ** 20
        with self.assertRaises(ValueError):
            LS.load_shapes(self.shapes(*cube(*AT_HOME), name="big_s.json", pad=pad), self.rel)
        with self.assertRaises(ValueError):
            FA.load_observations(self.obs({}, name="big_o.json", pad=pad), self.rel.frame_digest)

    # ---- 2: one obstruction rule, nonzero exit ---------------------------------------------------------------------
    def test_shell_away_from_its_building_refused(self):
        with self.assertRaises(LS.ShapeError):
            LS.load_shapes(self.shapes(*cube(*ON_LANE)), self.rel)

    def test_shapes_only_build_across_lane_exits_nonzero(self):
        """The lane rule on its own (the footprint rule is switched off here)."""
        with mock.patch.object(LS, "FOOTPRINT_MARGIN_M", 1e9, create=True):
            rc = self.build("lane_s", "--building-shapes", str(self.shapes(*cube(*ON_LANE), name="lane.json")))
        self.assertEqual(rc, 3)
        rep = json.loads((self.tmp / "lane_s" / "check_report.json").read_text())
        self.assertFalse(rep["route"]["obstruction"]["pass"])

    def test_replacement_only_build_across_lane_exits_nonzero(self):
        d = self.tmp / "repl"
        d.mkdir(exist_ok=True)
        P, T = T2._box(*ON_LANE, Z0 - 0.2, Z0 + 6.0)
        (d / "a.glb").write_bytes(T2._glb([("a", [(P, T, 0)])], [{"name": "brick"}]))
        (d / "index.json").write_text(json.dumps({"frame_digest": self.rel.frame_digest, "groups": [
            {"file": "a.glb", "sha256": hashlib.sha256((d / "a.glb").read_bytes()).hexdigest(), "usable": True,
             "feature_ids": [TALL]}]}))
        self.assertEqual(self.build("lane_r", "--replacements", str(d / "index.json")), 3)

    def test_clean_geometry_build_exits_zero_and_was_checked(self):
        rc = self.build("ok_s", "--building-shapes", str(self.shapes(*cube(*AT_HOME), name="home.json")))
        self.assertEqual(rc, 0)
        rep = json.loads((self.tmp / "ok_s" / "check_report.json").read_text())
        self.assertTrue(rep["route"]["obstruction"]["pass"])

    def test_visual_only_option_geometry_over_lane_exits_nonzero(self):
        P = np.array([(x, y, 2.5) for x, y in ((30, -3), (50, -3), (50, 0), (30, 0))], np.float64)  # 1.5 m up
        T = np.array([(0, 1, 2), (0, 2, 3)])
        part = (P, T, np.tile([0.0, 0.0, 1.0], (4, 1)), P[:, :2] / 20.0)
        with mock.patch.object(TR, "tree_meshes", lambda *a, **k: iter([("x", {"wood": part, "leaves": part})])):
            self.assertEqual(self.build("lane_t", "--trees"), 3)
        rep = json.loads((self.tmp / "lane_t" / "check_report.json").read_text())
        self.assertTrue(rep["route"]["obstruction"]["visual_hits"])

    # ---- 3: ground clearance under observed awnings ----------------------------------------------------------------
    @staticmethod
    def facades_over(strip_z, w=(0.4, 0.8), x=(2.4, 2.6)):
        """A Facades with only what the awning rule reads: flat ground at 0 plus a 0.2 m wide strip at strip_z that
        lies between the 1 m probe columns and inside the 1.2 m depth (not at its outer edge). Wall along +x, out +y."""
        def quad(x0, x1, y0, y1, z):
            return [[(x0, y0, z), (x1, y0, z), (x1, y1, z)], [(x0, y0, z), (x1, y1, z), (x0, y1, z)]]

        class Seg:
            region = type("R", (), {"rect_inside": staticmethod(lambda *a: True)})()

            @staticmethod
            def world(u, v, w):
                return (u, w, v)                         # a tuple, as the real Segment returns
        f = FA.Facades.__new__(FA.Facades)
        f.ground = CK.Ground(np.array(quad(-5, 15, -1, 5, 0.0) + quad(x[0], x[1], w[0], w[1], strip_z), np.float64))
        f.guard, f.mass = FA.LaneGuard(None, None, None), None
        f.report = {"skipped": defaultdict(int)}
        return f, Seg

    B = {"z0": 0.0, "g": 3.5, "awning": True, "awning_obs": {"run": False}, "awning_kind": "white"}
    SH = [(1.0, 4.0, 0.2, 2.9)]

    def test_observed_awning_sees_narrow_raised_strip(self):
        top = 3.5 - FA.AWNING_OBS_DROP                  # at the wall; 0.5 m lower at 1.2 m out; valance 0.2 m more
        under = top - 0.5 * 0.8 / 1.2                   # underside above the strip's outer side (w = 0.8)
        for z, made in ((0.0, 1), (under - 2.6, 1), (under - 2.4, 0)):          # headroom 2.6 m kept, 2.4 m dropped
            f, seg = self.facades_over(z)
            self.assertEqual(len(f._layout_awnings_obs(seg, self.B, self.SH)), made, z)
        self.assertEqual(f.report["skipped"]["awning_low"], 1)

    def test_headroom_is_judged_where_the_ground_is(self):
        """Ground a few cm high AT THE WALL, 0.7 m below the awning's top there, is no violation; the same level
        across the outer edge (under the valance, between probes) is."""
        z = 3.5 - FA.AWNING_OBS_DROP - 0.7 - FA.CLEAR_ABOVE_GROUND_M + 0.05     # 2.45 m under the valance bottom
        for w, made in (((0.0, 0.1), 1), ((1.1, 1.3), 0)):
            f, seg = self.facades_over(z, w)
            self.assertEqual(len(f._layout_awnings_obs(seg, self.B, self.SH)), made, w)

    def test_strip_between_probe_columns_at_the_outer_edge(self):
        """The reviewed case: probes up to 1 m apart along the wall (here at u = 1.725 and 2.5) step over it."""
        low = 3.5 - FA.AWNING_OBS_DROP - 0.7
        f, seg = self.facades_over(low - FA.CLEAR_ABOVE_GROUND_M + 0.1, (1.0, 1.4), (2.0, 2.2))
        self.assertEqual(f._layout_awnings_obs(seg, self.B, self.SH), [])

    def test_near_vertical_face_is_not_ground(self):
        """Released footways carry near-vertical up-facing slivers; one under an awning must not read as high ground."""
        f, seg = self.facades_over(0.0)
        sliver = np.array([[(2.4, 0.5, 0.0), (2.6, 0.5, 0.0), (2.5, 0.501, 5.0)]], np.float64)
        f.ground = CK.Ground(np.concatenate([f.ground.tris, sliver]))
        self.assertEqual(len(f._layout_awnings_obs(seg, self.B, self.SH)), 1)

    def test_surface_maximum_is_exact_over_the_footprint(self):
        g = CK.Ground(np.array([[(0, 0, 0), (10, 0, 10), (0, 10, 0)]], np.float64))     # z = x
        self.assertAlmostEqual(g.max_z_within([(1, 1), (3, 1), (3, 2), (1, 2)], -5, 20), 3.0)
        self.assertAlmostEqual(g.max_z_within([(1, 2), (3, 2), (3, 1), (1, 1)], -5, 20), 3.0)    # clockwise
        self.assertIsNone(g.max_z_within([(20, 20), (21, 20), (21, 21)], -5, 20))
        self.assertIsNone(g.max_z_within([(1, 1), (3, 1), (3, 2)], -5, 0.5))                   # wholly above z_hi

    # ---- 3b: one overhead-room rule for every protrusion (balconies, awnings, fascia, courses, cornices) -------------
    def over(self, strip_z, w, x=(1.6, 1.8), top=6.0):
        """facades_over with a wall region of u 1..4 that also answers the band questions. The strip is off every
        point the former probes used (balcony centre u = 2.0 / cell ends and middle, awning centre u = 2.5)."""
        f, seg = self.facades_over(strip_z, w, x)
        seg.u0, seg.length = 1.0, 3.0
        seg.region = type("R", (), {"v0": 0.0, "rect_inside": staticmethod(lambda *a: True),
                                    "band_spans": staticmethod(lambda v0, v1, min_len=0.3: [(1.0, 4.0)]),
                                    "top_runs": staticmethod(lambda: [(1.0, 4.0, top)])})()
        f._bal_here = lambda *a: True
        return f, seg

    # DEMO-30: decisions are taken on the emitted geometry, so fixture materials must be real atlas cells
    BAL = {"F": {"balcony_kind": "slab", "trim": "stone_light"}, "z0": 0.0, "rail": "glass", "bal_alt": False}

    def test_balcony_sees_strip_between_probes(self):
        for z, made in ((0.4, 1), (0.6, 0)):                       # underside 3.0 m: 2.6 m kept, 2.4 m dropped
            f, seg = self.over(z, (0.5, 0.7))
            self.assertEqual(f._layout_balcony(seg, 2.0, 3.0, 3.2, self.BAL) is not None, bool(made), z)
            f._occ = []                                    # DEMO-30: a fresh wall (that balcony occupies the cell)
            self.assertEqual(len(f._layout_balcony_runs(seg, 1, 1, 3.0, 3.2, self.BAL)), made, z)
        self.assertEqual(f.report["skipped"]["balcony_low"], 2)

    def test_drawn_awning_sees_strip_and_keeps_the_full_rule(self):
        B = {"z0": 0.0, "g": 4.2, "awning": True, "awning_obs": None, "awning_kind": "black", "fascia": "black"}
        low = 4.2 - 1.5                                             # underside of the valance as drawn
        for z, lift in ((0.1, 0.0), (0.3, 0.1), (0.5, None), (1.0, None)):   # clear; mounted higher; dropped
            f, seg = self.over(z, (1.0, 1.4))
            got = [e for e in f._layout_shop_trims(seg, B, self.SH) if e["type"] == "awning"]
            self.assertEqual(len(got), 0 if lift is None else 1, z)
            if got:
                under = got[0]["v"][0] - got[0]["valance"]
                self.assertAlmostEqual(under, low + lift, places=4)
                self.assertGreaterEqual(under - z, FA.CLEAR_ABOVE_GROUND_M)

    def test_fascia_course_and_cornice_are_cut_over_the_strip(self):
        def covers(els, role):
            return [e["u"] for e in els if e.get("role") == role and e["u"][0] < 1.8 and e["u"][1] > 1.6]
        for z in (0.0, 1.0):
            f, seg = self.over(z, (0.0, 0.03), top=3.6)
            B = {"z0": 0.0, "g": 3.5, "awning": False, "fascia": "black"}
            fascia = f._layout_shop_trims(seg, B, self.SH)
            B = {"F": FA.FAMILIES["masonry_old"], "z0": 0.0, "base": 0.0, "g": 3.5, "s": 3.0, "n_up": 1,
                 "course": True, "cornice": 0.3}
            bands = f._layout_bands(seg, B, [])
            for els, role in ((fascia, "fascia"), (bands, "course"), (bands, "cornice")):
                self.assertTrue([e for e in els if e.get("role") == role], (z, role))      # the clear rest stays
                self.assertEqual(bool(covers(els, role)), z == 0.0, (z, role))
            self.assertTrue(covers(bands, "plinth"))                       # starts at the ground by design

    def test_ground_above_the_element_is_not_another_level(self):
        """A raised street beside the wall (higher than the awning itself) must not read as 'no ground there'."""
        f, seg = self.facades_over(3.2, (0.0, 1.4), (-5, 15))
        self.assertEqual(f._layout_awnings_obs(seg, self.B, self.SH), [])

    # ---- 5: open-only report ----------------------------------------------------------------------------------------
    def test_open_only_report_holds_no_private_source(self):
        sources = {"city": "textured city model (licence NOT cleared): PRIVATE", "bag": "register (Public Domain Mark)",
                   "osm": "OpenStreetMap (ODbL 1.0)", "mapillary": "Mapillary, CC BY-SA 4.0",
                   "unknown": "somewhere", "rec": {"licence_class": "PRIVATE"}}
        p = self.obs({}, sources)
        _, rep = FA.load_observations(p, self.rel.frame_digest, open_only=True)
        self.assertEqual(sorted(rep["sources"]), ["bag", "mapillary", "osm"])
        _, rep = FA.load_observations(p, self.rel.frame_digest)
        self.assertEqual(rep["sources"], sources)


if __name__ == "__main__":
    unittest.main()
