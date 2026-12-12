"""MARK-3 tests: material-based suppression of US markings (research/places/mark3/DESIGN.md).

Fail-first: on a tree without us_markings.surface_gate every test here errors. Mutation harness:
<data>/build/tmp/mark3/mut.py. Run: <venv python> -I -B -m unittest discover -s compiler/tests -t . -p test_mark3.py
"""
import sys
import tempfile
import unittest

import numpy as np
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters")]

from beamng import us_markings as UM  # noqa: E402
from compiler.tests.test_mark2_us import R, scene, by_id  # noqa: E402


def sig(marks):
    return [(m["rec"]["id"], [(c, w, tuple(map(tuple, C.round(6).tolist()))) for c, w, C in m["strips"]]) for m in marks]


class TestClassTable(unittest.TestCase):
    def test_look_beats_material_beats_tag(self):
        P = UM.is_paver_feature
        self.assertTrue(P("sett", None, None))
        self.assertTrue(P("brick", "o3e.mat.asphalt", "asphalt"))
        self.assertFalse(P("sidewalk", "o3e.mat.paving_block", "sett"))      # a decided non-paver look wins
        self.assertTrue(P(None, "o3e.mat.paving_block", None))
        self.assertFalse(P(None, "o3e.mat.asphalt", "cobblestone"))          # known paint material beats a paver tag
        self.assertFalse(P(None, "o3e.mat.concrete", "sett"))
        self.assertTrue(P(None, "o3e.mat.paving_block", "asphalt"))          # paver material beats a paint tag
        self.assertTrue(P(None, "o3e.mat.something_else", "cobblestone"))    # unknown material: the tag decides
        self.assertTrue(P(None, None, "paving_stones"))

    def test_unknown_and_paint_surfaces_keep(self):
        P = UM.is_paver_feature
        for tag in (None, "asphalt", "concrete", "paved", "gravel", "unpaved", ""):
            self.assertFalse(P(None, "o3e.mat.asphalt", tag), tag)
            self.assertFalse(P(None, None, tag), tag)

    def test_mixed_way_is_kept_and_counted(self):
        def f(fid, way, surf):
            return {"class": "road", "feature_id": fid, "external_keys": [("org.osm.overpass", f"way/{way}")],
                    "attributes": [("osm_surface", surf)]}
        feats = [f("a", 1, "sett"), f("b", 1, "sett"), f("c", 2, "sett"), f("d", 2, "asphalt"), f("e", 3, None),
                 f("g", 4, "bricks"), {"class": "footway", "feature_id": "h", "external_keys": [], "attributes": []}]
        ways, mixed = UM.paver_way_set(feats, {}, lambda fid: None)
        self.assertEqual(ways, {1, 4})
        self.assertEqual(mixed, 1)
        ways, _ = UM.paver_way_set(feats, {}, lambda fid: "sidewalk" if fid == "g" else None)   # look decision wins
        self.assertEqual(ways, {1})


class TestGate(unittest.TestCase):
    def setUp(self):
        self.ways, self.ntags, self.offs = scene()
        self.base, _ = UM.plan(self.ways, self.ntags, self.offs, R)

    def test_off_and_empty_set_are_identical(self):
        again, cnt = UM.plan(self.ways, self.ntags, self.offs, R, None)
        self.assertEqual(sig(again), sig(self.base))
        empty, cnt2 = UM.plan(self.ways, self.ntags, self.offs, R, set())
        self.assertEqual(sig(empty), sig(self.base))
        self.assertEqual([m["rec"] for m in empty], [m["rec"] for m in self.base])
        self.assertNotIn("surface_gate", cnt)

    def test_paver_way_loses_unmarked_types_only(self):
        marks, cnt = UM.plan(self.ways, self.ntags, self.offs, R, {1})
        B, G = by_id(self.base), by_id(marks)
        self.assertEqual(set(B), set(G))                                   # records stay, auditable
        types = {m["rec"]["type"] for m in self.base if m["rec"]["source"]["osm"] == "way/1"}
        self.assertTrue({"crosswalk", "stop_line", "centreline"} <= types)
        for i, m in G.items():
            r0 = B[i]["rec"]
            if r0["source"]["osm"] != "way/1":
                self.assertEqual(sig([m]), sig([B[i]]), i)                 # other ways untouched
            elif r0["type"] in ("centreline", "lane_line", "stall_angled", "stall_parallel"):
                self.assertEqual(m["rec"]["suppressed"], "paver_surface", i)
                self.assertEqual(m["strips"], [], i)
        self.assertGreater(cnt["surface_gate"]["suppressed:centreline"], 0)

    def test_explicitly_marked_crosswalk_and_its_stop_line_stay(self):
        marks, cnt = UM.plan(self.ways, self.ntags, self.offs, R, {1})
        G, B = by_id(marks), by_id(self.base)
        for i in ("crosswalk:node/2", "crosswalk:node/6", "stop_line:node/2:fwd"):
            self.assertNotIn("suppressed", G[i]["rec"], i)
            self.assertEqual(sig([G[i]]), sig([B[i]]), i)
        self.assertEqual(cnt["surface_gate"]["kept_marked:crosswalk"], 2)

    def test_signal_without_markings_tag_is_suppressed_with_its_stop_line(self):
        self.ntags[2] = {"highway": "crossing", "crossing": "traffic_signals"}      # presence only, no markings tag
        base, _ = UM.plan(self.ways, self.ntags, self.offs, R)
        B = by_id(base)
        self.assertEqual(B["crosswalk:node/2"]["rec"]["style"], "transverse")
        self.assertIn("stop_line:node/2:fwd", B)
        G = by_id(UM.plan(self.ways, self.ntags, self.offs, R, {1})[0])
        for i in ("crosswalk:node/2", "stop_line:node/2:fwd"):
            self.assertEqual(G[i]["rec"]["suppressed"], "paver_surface", i)
            self.assertEqual(G[i]["strips"], [], i)
        self.assertNotIn("suppressed", G["crosswalk:node/6"]["rec"])              # markings=yes still stays

    def test_unrelated_way_set_changes_nothing(self):
        marks, _ = UM.plan(self.ways, self.ntags, self.offs, R, {99})
        self.assertEqual(sig(marks), sig(self.base))

    def test_suppressed_records_still_validate_and_stay_inferred(self):
        marks, _ = UM.plan(self.ways, self.ntags, self.offs, R, {1, 2})
        for m in marks:
            self.assertEqual(m["rec"]["fact"], "INFERRED")
            self.assertEqual(UM.validate_marking(m["rec"], R), [])


class TestRound2(unittest.TestCase):
    def stall_scene(self):
        ways, ntags, offs = scene(**{"parking:right": "lane", "parking:right:orientation": "diagonal"})
        offs[1] = (7.0, 7.0, "test")
        return ways, ntags, offs

    def test_paver_way_with_stalls_loses_stall_paint(self):
        ways, ntags, offs = self.stall_scene()
        base, _ = UM.plan(ways, ntags, offs, R)
        stalls = [m for m in base if m["rec"]["type"].startswith("stall") and m["rec"]["source"]["osm"] == "way/1"]
        self.assertTrue(stalls and all(m["strips"] for m in stalls))
        G, cnt = UM.plan(ways, ntags, offs, R, {1})
        for m in G:
            if m["rec"]["type"].startswith("stall") and m["rec"]["source"]["osm"] == "way/1":
                self.assertEqual(m["strips"], [])
                self.assertEqual(m["rec"]["suppressed"], "paver_surface")
        self.assertNotIn("drawn:diagonal", cnt.get("stalls", {}))             # suppressed is not counted as drawn
        self.assertGreater(cnt["surface_gate"]["suppressed:stall_angled"], 0)

    def test_every_explicit_marked_tag_keeps_the_crosswalk(self):
        for tags in ({"crossing:markings": "lines"}, {"crossing:markings": "ladder"},
                     {"crossing:markings": "ladder:skewed"}, {"crossing:markings": "zebra"},
                     {"crossing:markings": "yes"}, {"crossing": "marked"}, {"crossing": "zebra"}):
            ways, ntags, offs = scene()
            ntags[2] = dict({"highway": "crossing"}, **tags)
            G = by_id(UM.plan(ways, ntags, offs, R, {1})[0])
            self.assertNotIn("suppressed", G["crosswalk:node/2"]["rec"], tags)
            self.assertTrue(G["crosswalk:node/2"]["strips"], tags)

    def test_dedup_keeps_explicit_marking_evidence(self):
        ways, ntags, offs = scene()
        ntags[2] = {"highway": "crossing", "crossing": "traffic_signals"}        # lower id, signal only: wins the dedup
        ntags[100] = {"highway": "crossing", "crossing:markings": "zebra"}       # 1 m away, explicit
        w = ways[1]
        i = w["nodes"].index(2)
        w["nodes"].insert(i + 1, 100)
        w["xy"] = np.insert(w["xy"], i + 1, [91.0, 0.0], axis=0)
        base = by_id(UM.plan(ways, ntags, offs, R)[0])
        self.assertIn("crosswalk:node/2", base)
        self.assertNotIn("crosswalk:node/100", base)                             # the dedup happened
        self.assertNotIn("explicit_marked_node", base["crosswalk:node/2"]["rec"])   # default output unchanged
        G, cnt = UM.plan(ways, ntags, offs, R, {1})
        G = by_id(G)
        self.assertNotIn("suppressed", G["crosswalk:node/2"]["rec"])
        self.assertEqual(G["crosswalk:node/2"]["rec"]["explicit_marked_node"], "node/100")
        self.assertNotIn("suppressed", G["stop_line:node/2:fwd"]["rec"])
        # control: the signal-only node alone is suppressed
        ntags[100] = {"highway": "crossing", "crossing": "traffic_signals"}
        G = by_id(UM.plan(ways, ntags, offs, R, {1})[0])
        self.assertEqual(G["crosswalk:node/2"]["rec"]["suppressed"], "paver_surface")

    def test_counters_and_readme_separate_suppressed_from_drawn(self):
        ways, ntags, offs = self.stall_scene()
        base_cnt = UM.plan(ways, ntags, offs, R)[1]
        marks, cnt = UM.plan(ways, ntags, offs, R, {1, 2})
        self.assertNotIn("drawn:continental", [k for k in cnt.get("crosswalk", {}) if k.endswith("continental") and cnt["crosswalk"][k] <= 0])
        drawn = sum(v for k, v in cnt.get("centreline", {}).items() if k == "drawn")
        self.assertEqual(drawn + cnt["surface_gate"].get("suppressed:centreline", 0), base_cnt["centreline"].get("drawn", 0))
        r = {"records_by_type": {"centreline": 3, "centreline:suppressed": 2, "crosswalk": 1}, "visual_tris": 5,
             "surface_gate": {"paver_ways": [1]}}
        txt = "\n".join(UM.readme_lines(r))
        self.assertIn("Drawn: centreline 3, crosswalk 1;", txt)
        self.assertIn("Suppressed, not drawn: centreline 2.", txt)


class TestOptIn(unittest.TestCase):
    def test_build_refuses_gate_without_markings(self):
        from beamng import build as B
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaisesRegex(ValueError, "needs --us-markings"):
                B.build("none", t, "none", level="o3e_t", us_markings_surface_gate=True)

    def test_flag_is_wired(self):
        run = (ROOT / "compiler/adapters/beamng/run.py").read_text()
        self.assertIn("--us-markings-surface-gate", run)
        self.assertIn('"us_markings_surface_gate": True', run)
        self.assertIn("paver_ways", (ROOT / "compiler/adapters/beamng/us_markings.py").read_text())


if __name__ == "__main__":
    unittest.main()
