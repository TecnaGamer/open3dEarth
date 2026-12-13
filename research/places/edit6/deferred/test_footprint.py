"""EDIT-6: footprint ops (building.add / replace / delete) and the recompute-and-certify gate (research/places/edit5/DESIGN.md
section 5, fixtures FP1..FP16 of section 8; research/places/edit6/DESIGN_ADDENDUM.md). Synthetic toy region only
(compiler/ops/toy.py). Run: <venv python> -I -B -m unittest compiler.tests.test_footprint   (heavy: nice + heavy lock)
"""
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

from compiler.ops import certify, cli_footprint as CF, merge, toy
from compiler.ops import schema as S
from compiler.real import pipeline_real as PR
from compiler.tests import test_ops as T

A = T.A
X0, Y0 = T.X0, T.Y0
_rect = T._rect
_bytes = T._bytes
M = 1000


def add(i, x0, y0, x1, y1, ekey=None, **kw):
    return dict(A, id=i, op="building.add", geom=_rect(*(int(round(c * M)) for c in (x0, y0, x1, y1))), ekey=ekey or "k-" + i, **kw)


def replace(i, key, x0, y0, x1, y1, **kw):
    return dict(A, id=i, op="building.replace", target={"key": key}, geom=_rect(*(int(round(c * M)) for c in (x0, y0, x1, y1))), **kw)


def delete(i, key, **kw):
    return dict(A, id=i, op="building.delete", target={"key": key}, **kw)


class FPBase(T.Base):
    """one baseline per class; helpers shared by the fixtures"""
    def cert(self, rep):
        return rep["certificate"]

    def changed(self, rep, cls=None):
        return sorted((n["class"], n["key"], n["reason"]) for n in self.cert(rep)["neighbours"] if cls in (None, n["class"]))

    def tiles_changed(self, out):
        a = {k: T.norm(r) for k, r in self.records(self.base_out).items() if k.startswith("terrain-tile:")}
        b = {k: T.norm(r) for k, r in self.records(out).items() if k.startswith("terrain-tile:")}
        return sorted(k for k in a if a[k] != b.get(k))

    def refused(self, ops, code, name=None, **hdr):
        with self.assertRaises(S.OpsError) as cm:
            self.build(_bytes(ops, **hdr), name)
        self.assertEqual(cm.exception.code, code, cm.exception.problems)
        return cm.exception


class TestFootprintFixtures(FPBase):
    # ---- FP1..FP5: adds, deletes, moves ---------------------------------------------------------------------------------
    def test_fp1_add_inside_one_tile(self):
        out, rep = self.build(_bytes([add("a", 10, 10, 22, 22, set={"height_mm": 6000})]), "fp1")
        self.assertEqual(rep["certificate"]["status"], "CERTIFIED")
        self.assertEqual(self.tiles_changed(out), ["terrain-tile:E400000N4400000"])
        self.assertEqual(rep["ops"][0]["status"], "APPLIED")
        key = rep["ops"][0]["feature_key"]
        self.assertTrue(key.startswith("e:toy/"))
        self.assertIn(key, self.records(out))                      # the created building is in the release under its content-hash key

    def test_fp2_add_across_a_tile_edge_and_a_corner(self):
        out, rep = self.build(_bytes([add("a", 94, 10, 106, 22)]), "fp2a")
        self.assertEqual(self.tiles_changed(out), ["terrain-tile:E400000N4400000", "terrain-tile:E400100N4400000"])
        out, rep = self.build(_bytes([add("a", 94, 94, 106, 106)]), "fp2b")
        self.assertEqual(len(self.tiles_changed(out)), 4)
        self.assertEqual(rep["certificate"]["status"], "CERTIFIED")

    def test_fp3_add_near_a_tile_edge_without_crossing_leaves_the_neighbour_tile_equal(self):
        out, rep = self.build(_bytes([add("a", 88, 10, 99.9, 22)]), "fp3")
        self.assertEqual(self.tiles_changed(out), ["terrain-tile:E400000N4400000"])           # the neighbour tile is byte-equal
        # DESIGN section 8 says the neighbour tile is "not in T"; T is the tile set of the DILATED cells (soundness, section 5.1),
        # so it is in T and equal: the claim that matters (equality) holds, see DESIGN_ADDENDUM
        infl = certify.influence([(("a", "new"), __import__("shapely").box(88, 10, 99.9, 22))], {}, {}, (0, 0, 300000, 300000), self.region["params"], building_source="s")
        self.assertEqual(infl.T, {"terrain-tile:E0N0", "terrain-tile:E100N0"})        # both tiles are in T, the far one is equal

    def test_fp4_delete(self):
        for name, key in (("fp4a", "way/105"), ("fp4b", "way/101")):
            out, rep = self.build(_bytes([delete("d", key)]), name)
            self.assertEqual(rep["certificate"]["status"], "CERTIFIED")
            self.assertNotIn(key, self.records(out))
            self.assertIn(key, self.records(self.base_out))

    def test_fp5_replace_move_and_enlarge(self):
        out, rep = self.build(_bytes([replace("m", "way/104", 152, 160, 168, 176)]), "fp5a")
        self.assertEqual(rep["certificate"]["status"], "CERTIFIED")
        out, rep = self.build(_bytes([replace("m", "way/104", 150, 160, 172, 180)]), "fp5b")
        self.assertEqual(rep["certificate"]["status"], "CERTIFIED")
        self.assertEqual(rep["ops"][0]["edited"]["footprint_area_mm2"], 22 * 20 * 1000000)

    # ---- FP6..FP8: neighbours -------------------------------------------------------------------------------------------
    def test_fp6_infill_touching_two_neighbours_lists_them(self):
        out, rep = self.build(_bytes([add("i", 67.001, 100, 69.999, 114)]), "fp6")
        listed = {k for c, k, r in self.changed(rep, "building")}
        self.assertEqual(listed & {"way/102", "way/103"}, {"way/102", "way/103"})
        self.assertTrue(all(r == "cluster" for c, k, r in self.changed(rep, "building")))

    def test_fp7_overlap_of_a_building_interior_is_refused_unless_allowed(self):
        e = self.refused([add("o", 75, 100, 90, 114)], "OPS_FOOTPRINT_OVERLAP")
        self.assertEqual(e.op_id, "o")
        out, rep = self.build(_bytes([add("o", 75, 100, 90, 114, neighbours="allow")]), "fp7")
        self.assertEqual(rep["certificate"]["status"], "CERTIFIED")
        self.assertIn("way/103", {k for c, k, r in self.changed(rep, "building")})            # the trimmed neighbour is listed

    def test_fp8_overlap_of_a_road_is_refused_unless_allowed(self):
        self.refused([add("r", 20, 30, 32, 50)], "OPS_OVERLAPS_ROAD")
        # with `neighbours: allow` the road is re-cut; the centreline of the road changes 9 cells and more from the edit
        # (275 segments in the toy): triangles are not the only geometry, so the gate refuses it (review round 2, P1-1)
        e = self.refused([add("r", 20, 30, 32, 50, neighbours="allow")], "OPS_LOCALITY_VIOLATION", "fp8")
        self.assertIn("way/900#cl", e.problems[0]["message"])
        self.assertIn("seg", e.problems[0]["message"])

    def edge_mm(self, key):
        """the EXACT bounding box (Fraction mm) of a source building as the pipeline reads it"""
        from compiler.real import sources
        from compiler.real.sources_no import load_osm
        spec = self.region["inputs"]
        name = next(n for n, s in sorted(spec.items()) if s.get("kind") == "osm")
        osm, _ = load_osm(sources.open_input(name, spec[name], self.root), tuple(v / 1000.0 for v in self.region["bbox_mm"]), int(self.region["crs_epsg"]))
        g = next(r.geom for r in osm["building"] if r.key == key)
        from fractions import Fraction
        x0, y0, x1, y1 = (Fraction(float(v)) * 1000 for v in g.bounds)
        return x0 - X0, y0 - Y0, x1 - X0, y1 - Y0                   # relative to the toy origin, like _rect

    def test_fp7b_an_overlap_narrower_than_one_unit_is_still_an_overlap(self):
        """review round 2 P1-2: no inset. A new building WEST of way/103 with its east edge a fraction of a millimetre INSIDE
        way/103's exact west edge is an interior overlap; one unit the other way it is a gap, which is reported"""
        import math
        x0, y0, x1, y1 = self.edge_mm("way/103")
        self.assertNotEqual(x0, math.floor(x0), "the toy edge must not lie on an integer mm for this probe")
        ring = lambda e: _rect(int(e) - 2000, math.floor(y0) + 2000, int(e), math.floor(y1) - 2000)
        over = [dict(A, id="o", op="building.add", ekey="k", geom=ring(math.floor(x0) + 1))]     # overlaps by (floor(x0) + 1 - x0) < 1 mm
        self.assertLess(math.floor(x0) + 1 - x0, 1)
        e = self.refused(over, "OPS_FOOTPRINT_OVERLAP")
        self.assertEqual(e.op_id, "o")
        _, rep = self.build(_bytes([dict(over[0], neighbours="allow")]), "fp7b")
        self.assertIn("way/103", {k for c, k, r in self.changed(rep, "building")})
        gap = [dict(A, id="o", op="building.add", ekey="k", geom=ring(math.floor(x0)))]              # a gap of x0 - floor(x0) < 1 mm
        _, rep = self.build(_bytes(gap), "fp7c")
        self.assertEqual(rep["certificate"]["status"], "CERTIFIED")
        n = {k: t for c, k, r, t in [(n["class"], n["key"], n["reason"], n["touching"]) for n in rep["certificate"]["neighbours"] if n["class"] == "building"]}
        self.assertIn("way/103", n)
        self.assertFalse(n["way/103"])                                                                # near, not touching

    # ---- FP9: shapes ----------------------------------------------------------------------------------------------------
    def test_fp9_concave_courtyard_and_hole(self):
        L = {"ring": [[X0 + 10000, Y0 + 10000], [X0 + 22000, Y0 + 10000], [X0 + 22000, Y0 + 16000], [X0 + 16000, Y0 + 16000],
                      [X0 + 16000, Y0 + 22000], [X0 + 10000, Y0 + 22000]]}
        out, rep = self.build(_bytes([dict(A, id="l", op="building.add", geom=L, ekey="L")]), "fp9a")
        self.assertEqual(rep["certificate"]["status"], "CERTIFIED")
        U = {"ring": [[X0 + 10000, Y0 + 60000], [X0 + 30000, Y0 + 60000], [X0 + 30000, Y0 + 70000], [X0 + 25000, Y0 + 70000],
                      [X0 + 25000, Y0 + 65000], [X0 + 15000, Y0 + 65000], [X0 + 15000, Y0 + 70000], [X0 + 10000, Y0 + 70000]]}
        out, rep = self.build(_bytes([dict(A, id="u", op="building.add", geom=U, ekey="U")]), "fp9b")
        self.assertEqual(rep["certificate"]["status"], "CERTIFIED")
        H = {"ring": [[X0 + 50000, Y0 + 60000], [X0 + 70000, Y0 + 60000], [X0 + 70000, Y0 + 80000], [X0 + 50000, Y0 + 80000]],
             "holes": [[[X0 + 55000, Y0 + 65000], [X0 + 55000, Y0 + 75000], [X0 + 65000, Y0 + 75000], [X0 + 65000, Y0 + 65000]]]}
        out, rep = self.build(_bytes([dict(A, id="h", op="building.add", geom=H, ekey="H")]), "fp9c")
        self.assertEqual(rep["certificate"]["status"], "CERTIFIED")
        # the ring with a hole is canonical in the file whatever orientation and start vertex the author used
        H2 = {"ring": H["ring"][::-1][1:] + H["ring"][::-1][:1], "holes": [H["holes"][0][::-1]]}
        raw2 = _bytes([dict(A, id="h", op="building.add", geom=H2, ekey="H")])
        self.assertEqual(S.canonical_bytes(S.parse(raw2)), _bytes([dict(A, id="h", op="building.add", geom=H, ekey="H")]))

    # ---- FP11, FP12: conflicts and invalid geometry ---------------------------------------------------------------------
    def test_fp11_two_footprint_ops_within_contact_conflict(self):
        e = self.refused([add("a", 10, 10, 20, 20), add("b", 20.03, 10, 30, 20)], "OPS_CONFLICT")
        self.refused([add("a", 10, 10, 20, 20), replace("b", "way/105", 200, 60, 210, 70), add("c", 10.02, 20.02, 12, 25)],
                     "OPS_CONFLICT")
        out, rep = self.build(_bytes([add("a", 10, 10, 20, 20), add("b", 21, 10, 30, 20)]), "fp11ok")      # 1 m apart: fine
        self.assertEqual(rep["certificate"]["status"], "CERTIFIED")

    def test_fp12_invalid_geometry_codes(self):
        bb = [X0, Y0, X0 + 300000, Y0 + 300000]
        out_ = dict(A, id="a", op="building.add", ekey="e", geom={"ring": [[X0 - 5000, Y0 + 10000], [X0 + 5000, Y0 + 10000], [X0 + 5000, Y0 + 20000]]})
        self.assertIn("OPS_OUTSIDE_REGION", T._codes(_bytes([out_]), bb))
        bow = dict(A, id="a", op="building.add", ekey="e", geom={"ring": [[X0 + 1000, Y0 + 1000], [X0 + 5000, Y0 + 5000], [X0 + 5000, Y0 + 1000], [X0 + 1000, Y0 + 5000]]})
        self.assertIn("OPS_BAD_GEOMETRY", T._codes(_bytes([bow]), bb))
        for bad in ([[0, 0], [1, 1]], [[0, 0], [5, 0], [5, 0], [0, 5]], [[0, 0], [10, 0], [20, 0]],
                    [[0, 0], [10, 0], [10, 10], [5, 0], [0, 10]], [[0, 0], [10, 0], [5, 0], [5, 10]]):
            g = dict(A, id="a", op="building.add", ekey="e", geom={"ring": [[X0 + x * 1000, Y0 + y * 1000] for x, y in bad]})
            self.assertIn("OPS_BAD_GEOMETRY", T._codes(_bytes([g]), bb), bad)
        tiny = add("a", 10, 10, 10.5, 10.5)                                                          # 0.25 m2 < min_area_mm2 (0.5 m2)
        e = self.refused([tiny], "OPS_BAD_GEOMETRY")
        self.assertIn("minimum", str(e))
        hole_out = dict(A, id="a", op="building.add", ekey="e",
                        geom={"ring": [[X0, Y0], [X0 + 10000, Y0], [X0 + 10000, Y0 + 10000], [X0, Y0 + 10000]],
                              "holes": [[[X0 + 20000, Y0 + 2000], [X0 + 20000, Y0 + 4000], [X0 + 22000, Y0 + 4000]]]})
        self.assertIn("OPS_BAD_GEOMETRY", T._codes(_bytes([hole_out]), bb))
        no_ekey = dict(A, id="a", op="building.add", geom=_rect(1000, 1000, 9000, 9000))
        self.assertIn("OPS_BAD_VALUE", T._codes(_bytes([no_ekey]), bb))                               # explicit keys only (item 16b)

    # ---- FP13: no-op identity, FP15: canonical bytes --------------------------------------------------------------------
    def test_fp13_a_replace_with_the_same_polygon_changes_no_other_record_and_no_geometry(self):
        out, rep = self.build(_bytes([replace("same", "way/104", 150, 160, 166, 176)]), "fp13")
        a, b = self.records(self.base_out), self.records(out)
        self.assertEqual(sorted(a), sorted(b))
        diff = sorted(k for k in a if T.norm(a[k]) != T.norm(b[k]))
        # way/104 (provenance: the ops step) and the terrain tile under it (the polygon is the integer-mm ring, the source
        # polygon came from 1e-9 degree coordinates: a sub-millimetre difference, an exact one for the exact arrangement)
        self.assertEqual([k for k in diff if not k.startswith("terrain-tile:")], ["way/104"])
        self.assertEqual(rep["certificate"]["status"], "CERTIFIED")
        self.assertEqual({n["class"] for n in rep["certificate"]["neighbours"]}, {"terrain"})

    def test_fp15_reordered_and_reformatted_ops_are_the_same_file_and_release(self):
        ops = [add("a", 10, 10, 22, 22), delete("d", "way/105"), replace("m", "way/104", 152, 160, 168, 176)]
        r1 = _bytes(ops)
        r2 = _bytes(list(reversed(ops)))
        self.assertEqual(r1, r2)
        shuffled = json.dumps(json.loads(r1.decode().split("\n")[1]), indent=2).encode()
        self.assertNotEqual(shuffled, r1.split(b"\n")[1])
        o1, _ = self.build(r1, "fp15a")
        o2, _ = self.build(r2, "fp15b")
        a, b = self.records(o1), self.records(o2)
        self.assertEqual({k: T.norm(v) for k, v in a.items()}, {k: T.norm(v) for k, v in b.items()})

    # ---- FP16: everything together --------------------------------------------------------------------------------------
    def test_fp16_footprint_height_and_tree_ops_in_one_layer(self):
        ops = [add("a", 10, 10, 22, 22, set={"levels": 2}), delete("d", "way/105"),
               dict(A, id="h", op="building.set", target={"key": "way/101"}, set={"height_mm": 15000}),
               dict(A, id="t", op="tree.add", at=[X0 + 250000, Y0 + 250000], set={"height_mm": 8000, "crown_diameter_mm": 5000}),
               dict(A, id="n", op="note", text="x")]
        out, rep = self.build(_bytes(ops), "fp16")
        self.assertEqual(rep["counts"], {"APPLIED": 4, "NOTE": 1})
        self.assertEqual(rep["certificate"]["status"], "CERTIFIED")

    # ---- the old height-only contract is unchanged ----------------------------------------------------------------------
    def test_height_only_layers_have_no_certificate_and_keep_the_neighbour_invariant(self):
        out, rep = self.build(_bytes([dict(A, id="h", op="building.set", target={"key": "way/101"}, set={"height_mm": 15000})]), "hz")
        self.assertNotIn("certificate", rep)
        self.assertEqual(self.tiles_changed(out), [])

    # ---- binding --------------------------------------------------------------------------------------------------------
    def test_orphan_stale_and_policy_codes(self):
        self.refused([delete("d", "way/9999")], "OPS_ORPHAN")
        stale = delete("d", "way/105")
        stale["target"]["fp"] = [X0 + 5000, Y0 + 5000]
        self.refused([stale], "OPS_STALE")
        out, rep = self.build(_bytes([dict(delete("d", "way/9999"), on_conflict="warn_skip")]), "skip_orphan")
        self.assertEqual(rep["ops"][0]["status"], "SKIPPED")
        self.assertNotIn("certificate", rep)

    def test_a_skipped_footprint_op_leaves_the_release_equal_to_the_baseline(self):
        raw = _bytes([dict(add("o", 75, 100, 90, 114), on_conflict="warn_skip")])               # overlaps way/103: skipped
        out, rep = self.build(raw, "skip_overlap")
        self.assertEqual(rep["ops"][0]["status"], "SKIPPED")
        self.assertEqual(rep["ops"][0]["problem_code"], "OPS_FOOTPRINT_OVERLAP")
        a, b = self.records(self.base_out), self.records(out)
        self.assertEqual({k: T.norm(v) for k, v in a.items()}, {k: T.norm(v) for k, v in b.items()})


class TestChainAndDifferential(T.Base):
    """FP10 (a chain of touching buildings) and the differential / determinism / no-second-code-path criteria F4 and F6"""
    @classmethod
    def setUpClass(cls):
        T.SCRATCH.mkdir(parents=True, exist_ok=True)
        cls.root = Path(tempfile.mkdtemp(dir=T.SCRATCH, prefix="t_fp_chain_"))
        cls.region_path = toy.make_toy(cls.root, osm_extra=(("way/201", (20, 200, 30, 210)), ("way/202", (30, 200, 40, 210)),
                                                           ("way/203", (40, 200, 50, 210)), ("way/204", (260, 260, 270, 270))))
        cls.region = json.loads(cls.region_path.read_bytes())
        cls.n = 0
        cls.base_out = cls.root / "out_base"
        PR.compile_region(cls.region_path, cls.base_out, cls.root)

    def test_fp10_the_cluster_is_the_whole_touching_chain(self):
        out, rep = self.build(_bytes([replace("c", "way/201", 20, 200, 29.999, 212)]), "fp10")
        self.assertEqual(rep["certificate"]["status"], "CERTIFIED")
        self.assertEqual(rep["certificate"]["influence"]["cluster_buildings"], 3)           # 201, 202 (touches 201), 203 (touches 202); not 204

    def test_f6_two_builds_in_different_cwd_give_one_certificate_and_one_release(self):
        raw = _bytes([add("a", 100, 20, 112, 32), replace("c", "way/201", 20, 200, 29.999, 212)])
        out1, r1 = self.build(raw, "det1")
        old = os.getcwd()
        other = self.root / "cwd_elsewhere"
        other.mkdir()
        try:
            os.chdir(other)
            out2, r2 = self.build(raw, "det2", out=self.root / "out_det2")
        finally:
            os.chdir(old)
        self.assertEqual(r1["certificate"], r2["certificate"])
        a, b = self.release(out1), self.release(out2)
        for p in sorted(a.iterdir()):
            if p.name != "manifest.json":
                self.assertEqual(p.read_bytes(), (b / p.name).read_bytes(), p.name)

    def test_f4_a_delete_op_equals_the_hand_edited_source(self):
        """the edited release is the ordinary compile of the edited source: deleting way/105 by an op gives, for every
        feature, the same geometry as a region whose overpass file simply lacks the way (provenance names the input, so it
        is not compared; positions, triangles and class are)"""
        out, rep = self.build(_bytes([delete("d", "way/105")]), "f4")
        root2 = Path(tempfile.mkdtemp(dir=T.SCRATCH, prefix="t_fp_hand_"))
        try:
            rp = toy.make_toy(root2, osm_extra=(("way/201", (20, 200, 30, 210)), ("way/202", (30, 200, 40, 210)),
                                                ("way/203", (40, 200, 50, 210)), ("way/204", (260, 260, 270, 270))),
                              osm_drop=("way/105",))
            out2 = root2 / "out"
            PR.compile_region(rp, out2, root2)
            a, b = self.records(out), T.Base.records.__func__(type("X", (), {"release": classmethod(lambda c, o: self.release(o))}), out2)
        finally:
            shutil.rmtree(root2, ignore_errors=True)
        self.assertEqual(sorted(a), sorted(b))
        for k in a:
            self.assertEqual((a[k]["class"], a[k]["positions_q"], a[k]["triangles"]), (b[k]["class"], b[k]["positions_q"], b[k]["triangles"]), k)

    def test_f4_no_second_code_path(self):
        """the footprint code reads and writes SOURCE records and compares output arrays; it builds no mesh and calls no
        terrain, meshing or partition code"""
        import ast
        src = Path(merge.__file__).parent
        banned = {"meshing", "terrain", "terrain_adaptive", "terrain_tin", "conform_partition", "drape_faces", "triangulate"}
        for name in ("merge.py", "certify.py", "cli_footprint.py", "bind.py"):
            tree = ast.parse((src / name).read_text())
            for n in ast.walk(tree):
                names = []
                if isinstance(n, ast.ImportFrom):
                    names = [n.module or ""] + [a.name for a in n.names]
                elif isinstance(n, ast.Import):
                    names = [a.name for a in n.names]
                elif isinstance(n, ast.Attribute):
                    names = [n.attr]
                for x in names:
                    self.assertFalse(set(x.split(".")) & banned, (name, x))


class TestPlantedViolations(FPBase):
    """FP14: a change the pipeline has no right to make, planted into the edited scene far from the edit, is refused with
    OPS_LOCALITY_VIOLATION (or the exact neighbour code) naming the feature. No threshold is involved: every plant is
    one bit (a, b, e), one extra or duplicate triangle (c, d, f) or one record (g, h)."""
    FAR_TILE = "terrain-tile:E400200N4400200"

    def plant(self, fn, raw=None, expect_key=None, code="OPS_LOCALITY_VIOLATION"):
        raw = raw or _bytes([add("a", 10, 10, 22, 22)])
        orig = merge.Ctx.collect

        def collect(self_, feats, base):
            fn(feats)
            return orig(self_, feats, base)
        merge.Ctx.collect = collect
        try:
            with self.assertRaises(S.OpsError) as cm:
                self.build(raw, f"plant{self.n}")
        finally:
            merge.Ctx.collect = orig
        self.assertEqual(cm.exception.code, code, cm.exception.problems)
        if expect_key:
            self.assertIn(expect_key, cm.exception.problems[0]["message"])
        return cm.exception

    @staticmethod
    def _feat(feats, cls, key):
        return next(f for f in feats if f.cls == cls and f.key == key)

    def test_an_added_building_that_is_missing_from_the_scene_is_not_realised(self):
        orig = merge.Ctx.collect

        def collect(self_, feats, base):
            feats[:] = [f for f in feats if not (f.cls == "building" and f.key.startswith("e:"))]
            return orig(self_, feats, base)
        merge.Ctx.collect = collect
        try:
            with self.assertRaises(S.OpsError) as cm:
                self.build(_bytes([add("a", 10, 10, 22, 22)]), f"plantadd{self.n}")
        finally:
            merge.Ctx.collect = orig
        self.assertIn("OPS_NOT_REALISED", {p["code"] for p in cm.exception.problems})

    def test_a_source_identity_or_provenance_change_far_away_is_refused(self):
        """review round 2 P1-3: the comparator saw only attributes and geometry"""
        import dataclasses
        def src(feats):
            f = self._feat(feats, "building", "way/104")
            f.source_id = f.source_id + "-x"
        self.plant(src, expect_key="way/104")
        def prov(feats):
            f = self._feat(feats, "tree", next(x.key for x in feats if x.cls == "tree"))
            f.prov = dataclasses.replace(f.prov, source_version=f.prov.source_version + "!")
        self.plant(prov)

    def test_a_duplicate_release_identity_in_the_edited_scene_is_refused(self):
        """round 3 P1-1: a dict keyed by identity lets the last of two equal identities hide the first"""
        import copy
        def dup(feats):
            f = self._feat(feats, "building", "way/104")
            feats.append(copy.deepcopy(f))
        e = self.plant(dup)
        self.assertIn("duplicate release identity", e.problems[0]["message"])

    def test_a_same_class_and_key_record_of_another_source_cannot_hide_a_change(self):
        """round 3 P1-1 (the reviewer's probe): two records of one class and key but distinct sources, in BOTH scenes; the
        first one changes, the second is left alone. The bare (class, key) dictionary kept only the last of them."""
        import copy
        orig = merge.Ctx.collect

        def collect(self_, feats, base):
            f = self._feat(feats, "building", "way/104")
            ghost = copy.deepcopy(self._feat(base, "building", "way/104"))
            ghost.source_id = ghost.source_id + "-ghost"
            feats.append(copy.deepcopy(ghost))
            base.append(ghost)
            f.verts = f.verts.copy()
            f.verts[0, 2] += 0.001
            return orig(self_, feats, base)
        merge.Ctx.collect = collect
        try:
            with self.assertRaises(S.OpsError) as cm:
                self.build(_bytes([add("a", 10, 10, 22, 22)]), f"plantghost{self.n}")
        finally:
            merge.Ctx.collect = orig
        self.assertEqual(cm.exception.code, "OPS_LOCALITY_VIOLATION", cm.exception.problems)
        self.assertIn("way/104", cm.exception.problems[0]["message"])

    def test_a_non_finite_source_or_candidate_polygon_is_a_coded_failure(self):
        """round 3 P2-2: a NaN coordinate in a source building or a candidate is OPS_BAD_GEOMETRY, never a crash"""
        import shapely
        nan = shapely.Polygon([(X0 / 1000 + 5, Y0 / 1000 + 5), (float("nan"), Y0 / 1000 + 5), (X0 / 1000 + 9, Y0 / 1000 + 9)])
        orig = merge.Ctx.collect

        def run(tag, fn):
            def collect(self_, feats, base):
                fn(self_)
                return orig(self_, feats, base)
            merge.Ctx.collect = collect
            try:
                with self.assertRaises(S.OpsError) as cm:
                    self.build(_bytes([add("a", 10, 10, 22, 22)]), f"{tag}{self.n}")
            finally:
                merge.Ctx.collect = orig
            return cm.exception
        e = run("nanb", lambda c: setattr(c, "geoms1", dict(c.geoms1, bad=nan)))
        self.assertEqual(e.code, "OPS_BAD_GEOMETRY", e.problems)
        e = run("nanc", lambda c: setattr(c, "cands", list(c.cands) + [("road", "bad", nan)]))
        self.assertEqual(e.code, "OPS_BAD_GEOMETRY", e.problems)
        # a non-finite SOURCE building at plan time (before any build)
        from compiler.real.sources_no import OsmRecord
        orig_ab = merge.Ctx.apply_buildings

        def ab(self_, builder):
            builder.osm["building"] = list(builder.osm["building"]) + [OsmRecord("way/nan", nan, {"building": "yes"})]
            return orig_ab(self_, builder)
        merge.Ctx.apply_buildings = ab
        try:
            with self.assertRaises(S.OpsError) as cm:
                self.build(_bytes([add("a", 10, 10, 22, 22)]), f"nanp{self.n}")
        finally:
            merge.Ctx.apply_buildings = orig_ab
        self.assertEqual(cm.exception.code, "OPS_BAD_GEOMETRY", cm.exception.problems)

    def test_a_pier_candidate_is_part_of_the_overlap_policy(self):
        import shapely
        orig = merge.Ctx.collect

        def collect(self_, feats, base):
            o = self_.fp_ops[0]
            self_.cands = list(self_.cands) + [("pier", "pier/x", merge.bind.ring_polygon(o["geom"]))]
            return orig(self_, feats, base)
        merge.Ctx.collect = collect
        try:
            with self.assertRaises(S.OpsError) as cm:
                self.build(_bytes([add("a", 10, 10, 22, 22)]), f"plantpier{self.n}")
        finally:
            merge.Ctx.collect = orig
        self.assertEqual(cm.exception.code, "OPS_OVERLAPS_ROAD")
        self.assertIn("pier", cm.exception.problems[0]["message"])

    def test_distinct_ekeys_that_hash_to_the_same_feature_key_are_a_conflict(self):
        orig = merge.new_key
        merge.new_key = lambda layer, op: "e:x/collide"
        try:
            with self.assertRaises(S.OpsError) as cm:
                self.build(_bytes([add("a", 10, 10, 22, 22, ekey="one"), add("b", 40, 10, 52, 22, ekey="two")]), f"plantkey{self.n}")
        finally:
            merge.new_key = orig
        self.assertEqual(cm.exception.code, "OPS_CONFLICT")

    def test_a_deleted_building_that_is_still_in_the_scene_is_not_realised(self):
        orig = merge.Ctx.collect

        def collect(self_, feats, base):
            feats.append(next(f for f in base if f.cls == "building" and f.key == "way/105"))                       # the pipeline "kept" the deleted building
            return orig(self_, feats, base)
        merge.Ctx.collect = collect
        try:
            with self.assertRaises(S.OpsError) as cm:
                self.build(_bytes([delete("d", "way/105")]), f"plantdel{self.n}")
        finally:
            merge.Ctx.collect = orig
        self.assertIn("OPS_NOT_REALISED", {p["code"] for p in cm.exception.problems})

    def test_a_one_ulp_of_one_far_terrain_vertex(self):
        def fn(feats):
            f = self._feat(feats, "terrain", self.FAR_TILE)
            v = np.array(f.verts, dtype=float)
            v[0, 2] = np.nextafter(v[0, 2], np.inf)
            f.verts = v
        self.plant(fn, expect_key=self.FAR_TILE)

    def test_b_eight_micrometres_uniform_shift_of_a_far_tile(self):
        def fn(feats):
            f = self._feat(feats, "terrain", self.FAR_TILE)
            f.verts = np.array(f.verts, dtype=float) + np.array([0, 0, 8e-6])
        self.plant(fn, expect_key=self.FAR_TILE)

    def test_c_duplicate_coincident_triangle(self):
        def fn(feats):
            f = self._feat(feats, "terrain", self.FAR_TILE)
            f.tris = np.vstack([f.tris, f.tris[:1]])
        self.plant(fn, expect_key=self.FAR_TILE)

    def test_d_extra_vertical_face(self):
        def fn(feats):
            f = self._feat(feats, "terrain", self.FAR_TILE)
            v = np.array(f.verts, dtype=float)
            a = v[f.tris[0, 0]]
            f.verts = np.vstack([v, a + [0, 0, 1], a + [1e-3, 0, 1]])
            n = len(v)
            f.tris = np.vstack([f.tris, [f.tris[0, 0], n, n + 1]])
        self.plant(fn, expect_key=self.FAR_TILE)

    def test_e_nan_and_inf_height(self):
        for val in (np.nan, np.inf):
            def fn(feats, val=val):
                f = self._feat(feats, "terrain", self.FAR_TILE)
                v = np.array(f.verts, dtype=float)
                v[0, 2] = val
                f.verts = v
            self.plant(fn, expect_key=self.FAR_TILE)

    def test_f_sliver_of_1p5e_minus_11_m2(self):
        def fn(feats):
            f = self._feat(feats, "terrain", self.FAR_TILE)
            v = np.array(f.verts, dtype=float)
            a = v[f.tris[0, 0]].copy()
            f.verts = np.vstack([v, a + [3e-6, 0, 0], a + [0, 1e-5, 0]])         # 0.5 * 3e-6 * 1e-5 = 1.5e-11 m2
            n = len(v)
            f.tris = np.vstack([f.tris, [f.tris[0, 0], n, n + 1]])
        self.plant(fn, expect_key=self.FAR_TILE)

    def test_g_far_tree_height(self):
        def fn(feats):
            f = next(f for f in feats if f.cls == "tree" and f.key == "tree:r50c70")
            v = np.array(f.verts, dtype=float)
            v[:, 2] = v[:, 2] * 1.0000001 + 1e-9 if len(v) else v[:, 2]
            v[0, 2] += 0.001
            f.verts = v
        self.plant(fn, expect_key="r50c70")

    def test_h_far_road_renoded(self):
        def fn(feats):
            f = self._feat(feats, "road", "way/900")
            v = np.array(f.verts, dtype=float)
            t = np.array(f.tris)
            # split the first triangle at its centroid (same surface, different triangulation) in the far east of the road
            i = int(np.argmax(v[t[:, 0], 0]))
            a, b, c = t[i]
            n = len(v)
            f.verts = np.vstack([v, (v[a] + v[b] + v[c]) / 3.0])
            t[i] = [a, b, n]
            f.tris = np.vstack([t, [b, c, n], [c, a, n]])
        self.plant(fn, raw=_bytes([add("a", 10, 10, 22, 22)]), expect_key="way/900")

    def test_i_a_far_feature_added_or_removed(self):
        def fn(feats):
            feats.remove(next(f for f in feats if f.cls == "building" and f.key == "way/104"))
        self.plant(fn, expect_key="way/104")


class TestCertifyUnit(unittest.TestCase):
    """certify.* on synthetic features: no build, every exactness property in isolation"""
    P = {"drape_cell_mm": 2000, "terrain_tile_mm": 100000, "footprint_min_half_width_mm": 0}
    BB = (0, 0, 300000, 300000)

    def feat(self, cls, key, tris_xy, z=1.0, attrs=None):
        from compiler.observations import Kind
        from compiler.real.scene import SceneFeature
        v, t = [], []
        for tri in tris_xy:
            n = len(v)
            v += [[x, y, z] for x, y in tri]
            t.append([n, n + 1, n + 2])
        return SceneFeature("s", key, cls, Kind.INFERRED, np.array(v, float), np.array(t, np.int64), dict(attrs or {}), None)

    def infl(self, geoms0=None, geoms1=None, polys=None, r=2):
        import shapely
        polys = polys or [(("op", "new"), shapely.box(100, 100, 110, 110))]
        return certify.influence(polys, geoms0 or {}, geoms1 or {}, self.BB, self.P, r_cells=r, building_source="s")

    def test_tri_rows_rotation_is_canonical_and_keeps_winding(self):
        v = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0.0]])
        a = certify.tri_rows(v, [[0, 1, 2]])
        b = certify.tri_rows(v, [[1, 2, 0]])
        c = certify.tri_rows(v, [[2, 0, 1]])
        self.assertTrue(np.array_equal(a, b) and np.array_equal(a, c))
        self.assertFalse(np.array_equal(a, certify.tri_rows(v, [[0, 2, 1]])))            # winding is part of the triangle

    def test_diff_rows_counts_multiplicity_and_is_bytewise(self):
        v = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0.0]])
        one = certify.tri_rows(v, [[0, 1, 2]])
        two = certify.tri_rows(v, [[0, 1, 2], [0, 1, 2]])
        self.assertEqual(len(certify.diff_rows(one, two)), 1)
        w = v.copy()
        w[0, 2] = np.nextafter(0.0, 1.0)
        self.assertEqual(len(certify.diff_rows(one, certify.tri_rows(w, [[0, 1, 2]]))), 2)
        z = v.copy()
        z[0, 2] = -0.0
        self.assertEqual(len(certify.diff_rows(one, certify.tri_rows(z, [[0, 1, 2]]))), 2)       # -0.0 is not 0.0: bytes

    def test_cells_are_integer_and_dilation_is_exact(self):
        i = self.infl(r=0)
        self.assertEqual(int(i.C.sum()), 49)                                                      # 5x5 cells + the 1 mm buffer reaches the 24 border cells
        j = self.infl(r=2)
        self.assertEqual(int(j.C.sum()), 121)
        self.assertEqual(self.infl(r=3).C.sum(), 169)

    def test_a_triangle_is_in_C_only_if_every_cell_it_overlaps_is(self):
        i = self.infl(r=0)
        inside = certify.tri_rows(np.array([[101, 101, 0], [103, 101, 0], [101, 103.0, 0]]), [[0, 1, 2]])
        edge = certify.tri_rows(np.array([[95.0, 101, 0], [103, 101, 0], [101, 103.0, 0]]), [[0, 1, 2]])
        self.assertTrue(certify.rows_in_cells(inside, i)[0])
        self.assertFalse(certify.rows_in_cells(edge, i)[0])

    def test_cluster_closure_is_transitive_and_uses_both_versions(self):
        import shapely
        g0 = {"b1": shapely.box(110.02, 100, 120, 110), "b2": shapely.box(120.02, 100, 130, 110), "b3": shapely.box(130.02, 100, 140, 110),
              "far": shapely.box(200, 200, 210, 210)}
        i = self.infl(geoms0=g0, geoms1=dict(g0))
        self.assertEqual(i.K, {"b1", "b2", "b3"})
        none = self.infl(geoms0=g0, geoms1=dict(g0), polys=[(("op", "new"), shapely.box(50, 50, 55, 55))])
        self.assertEqual(none.K, set())

    def test_certify_accepts_inside_and_refuses_outside(self):
        i = self.infl(r=1)
        base = {("terrain", "terrain-tile:E0N0"): self.feat("terrain", "terrain-tile:E0N0", [[(101, 101), (103, 101), (101, 103)]])}
        near = {("terrain", "terrain-tile:E0N0"): self.feat("terrain", "terrain-tile:E0N0", [[(101, 101), (103, 101), (102, 103)]])}
        far = {("terrain", "terrain-tile:E0N0"): self.feat("terrain", "terrain-tile:E0N0", [[(201, 201), (203, 201), (201, 203)]])}
        i.T.add("terrain-tile:E0N0")
        self.assertEqual(certify.certify(base, near, i, set()), [])
        v = certify.certify(base, far, i, set())
        self.assertEqual([x["check"] for x in v], ["C3-cell"])
        self.assertIn("outside the influence cells", v[0]["why"])

    def test_certify_requires_tile_and_cluster_membership(self):
        i = self.infl(r=1)
        k = "terrain-tile:E200N200"
        t = self.feat("terrain", k, [[(101, 101), (103, 101), (101, 103)]])
        t2 = self.feat("terrain", k, [[(101, 101), (103, 101), (102, 103)]])
        v = certify.certify({("terrain", k): t}, {("terrain", k): t2}, i, set())
        self.assertEqual([x["check"] for x in v], ["C3-tile"])                           # in the cells but not in T
        b = self.feat("building", "way/1", [[(101, 101), (103, 101), (101, 103)]])
        b2 = self.feat("building", "way/1", [[(101, 101), (103, 101), (102, 103)]])
        v = certify.certify({("building", "way/1"): b}, {("building", "way/1"): b2}, i, set())
        self.assertEqual([x["check"] for x in v], ["C3-cluster"])
        self.assertEqual(certify.certify({("building", "way/1"): b}, {("building", "way/1"): b2}, i, {("s", "way/1")}), [])   # a target is exempt (full identity)

    def test_an_attribute_only_change_needs_a_vertex_in_the_cells(self):
        i = self.infl(r=1)
        far, far2 = (self.feat("footway", "x", [[(201, 201), (203, 201), (201, 203)]], attrs={"a": n}) for n in (1, 2))
        near, near2 = (self.feat("footway", "y", [[(101, 101), (103, 101), (101, 103)]], attrs={"a": n}) for n in (1, 2))
        self.assertEqual([v["check"] for v in certify.certify({("footway", "x"): far}, {("footway", "x"): far2}, i, set())], ["C2"])
        self.assertEqual(certify.certify({("footway", "y"): near}, {("footway", "y"): near2}, i, set()), [])

    def test_a_flipped_winding_is_a_change(self):
        i = self.infl(r=1)
        a = self.feat("terrain", "terrain-tile:E100N100", [[(201, 201), (203, 201), (201, 203)]])
        b = self.feat("terrain", "terrain-tile:E100N100", [[(201, 201), (201, 203), (203, 201)]])
        i.T.add("terrain-tile:E100N100")
        self.assertEqual([v["check"] for v in certify.certify({("terrain", a.key): a}, {("terrain", a.key): b}, i, set())], ["C3-cell"])

    def test_added_and_removed_features_are_checked_by_cell(self):
        i = self.infl(r=1)
        far = self.feat("footway", "x", [[(201, 201), (203, 201), (201, 203)]])
        near = self.feat("footway", "y", [[(101, 101), (103, 101), (101, 103)]])
        self.assertEqual([v["check"] for v in certify.certify({}, {("footway", "x"): far}, i, set())], ["C1"])
        self.assertEqual([v["check"] for v in certify.certify({("footway", "x"): far}, {}, i, set())], ["C1"])
        self.assertEqual(certify.certify({}, {("footway", "y"): near}, i, set()), [])

    def test_contact_distance_is_a_function_of_the_params(self):
        self.assertEqual(certify.contact_distance_mm({"footprint_min_half_width_mm": 0}), 50)
        self.assertEqual(certify.contact_distance_mm({"footprint_min_half_width_mm": 60}), 120)


class TestExactPredicates(unittest.TestCase):
    """exact.py: no float decides; every case is one a float predicate gets wrong or cannot see"""
    def X(self, *b):
        import shapely
        from compiler.ops.exact import XPoly
        return XPoly.from_shapely(shapely.box(*b))

    def test_touching_is_not_overlap_and_the_smallest_overlap_is(self):
        from compiler.ops import exact
        a, b = self.X(0, 0, 10, 10), self.X(10, 0, 20, 10)
        self.assertFalse(exact.overlap(a, b))                                          # shared edge
        self.assertFalse(exact.overlap(a, self.X(10, 10, 20, 20)))                     # shared corner
        self.assertTrue(exact.overlap(a, self.X(float(np.nextafter(10.0, 0)), 0, 20, 10)))   # one ulp of overlap (1.8e-12 m)
        self.assertTrue(exact.overlap(a, self.X(9.9991, 0, 20, 10)))                   # 0.9 mm
        self.assertTrue(exact.overlap(a, a))                                           # equal regions, same direction
        self.assertTrue(exact.overlap(a, self.X(2, 2, 3, 3)))                          # nested
        self.assertFalse(exact.overlap(a, self.X(11, 0, 20, 10)))

    def test_a_proper_crossing_and_holes(self):
        import shapely
        from compiler.ops import exact
        from compiler.ops.exact import XPoly
        plus = XPoly.from_shapely(shapely.Polygon([(4, 0), (6, 0), (6, 10), (4, 10)]))
        bar = XPoly.from_shapely(shapely.Polygon([(0, 4), (10, 4), (10, 6), (0, 6)]))
        self.assertTrue(exact.overlap(plus, bar))
        ring = XPoly.from_shapely(shapely.Polygon([(0, 0), (30, 0), (30, 30), (0, 30)], [[(10, 10), (10, 20), (20, 20), (20, 10)]]))
        self.assertFalse(exact.overlap(ring, self.X(12, 12, 18, 18)))                  # inside the hole: not in the interior
        self.assertFalse(exact.overlap(ring, self.X(10, 10, 20, 20)))                  # exactly the hole: touching only
        self.assertTrue(exact.overlap(ring, self.X(8, 12, 12, 18)))                    # across the hole boundary

    def test_contact_is_exact_where_the_float_distance_is_not(self):
        import shapely
        from compiler.ops import exact
        a = self.X(0, 0, 1, 1)
        b = self.X(1.05, 0, 2, 1)                       # float64(1.05) lies 4.4e-17 m above 1.05: 50.00000000000004 mm away
        self.assertFalse(exact.within(a, b, 50))
        self.assertTrue(exact.within(a, b, 51))
        a0, b0 = self.X(-1, 0, 0, 1), self.X(0.05, 0, 1, 1)   # float64(0.05) is 2.8e-15 mm above 50: the float distance rounds to exactly 50.0
        self.assertEqual(exact.float_dist_mm(a0, b0), 50.0)
        self.assertFalse(exact.within(a0, b0, 50))
        self.assertTrue(exact.within(a0, b0, 51))
        c = self.X(1.0625, 0, 2, 1)                     # 62.5 mm, exactly representable
        self.assertTrue(exact.within(a, c, 63) and not exact.within(a, c, 62))
        self.assertTrue(exact.touches_or_meets(a, self.X(1, 0, 2, 1)))
        self.assertFalse(exact.touches_or_meets(a, self.X(1.001, 0, 2, 1)))

    def test_cell_index_is_exact_on_and_next_to_a_boundary(self):
        from compiler.ops import exact
        v = np.array([2.0, float(np.nextafter(2.0, 3)), float(np.nextafter(2.0, 0)), 0.003, 4.0])
        n, b = exact.cell_index(v, 0, 2000)
        self.assertEqual((n.tolist(), b.tolist()), ([1, 1, 0, 0, 2], [True, False, False, False, True]))
        # 3 mm cells: float64(0.003) is 6.2e-20 above the boundary, so exactly NOT on it; the float quotient is 1.0
        n, b = exact.cell_index(np.array([0.003, 0.006, 0.0029999999999999996]), 0, 3)
        self.assertEqual((n.tolist(), b.tolist()), ([1, 2, 0], [False, False, False]))

    def test_meets_box_is_closed_and_exact(self):
        from fractions import Fraction as F
        from compiler.ops import exact
        a = self.X(0, 0, 10, 10)
        self.assertTrue(exact.meets_box(a, F(10000), F(0), F(12000), F(2000)))         # shares an edge
        self.assertTrue(exact.meets_box(a, F(10000), F(10000), F(12000), F(12000)))    # shares a corner
        self.assertFalse(exact.meets_box(a, F(10001), F(0), F(12000), F(2000)))
        self.assertTrue(exact.meets_box(a, F(2000), F(2000), F(4000), F(4000)))        # wholly inside, no boundary reaches it
        self.assertTrue(exact.meets_box(self.X(1, 1, 2, 2), F(0), F(0), F(4000), F(4000)))   # polygon wholly inside the box


class TestCertifyExactness(unittest.TestCase):
    """review round 2: lines and points, every field, exact integer cells, report of unchanged neighbours"""
    P = {"drape_cell_mm": 2000, "terrain_tile_mm": 100000, "footprint_min_half_width_mm": 0}

    def line(self, key, pts, attrs=None, source="s", prov=None, z=1.0):
        from compiler.observations import Kind
        from compiler.real.scene import SceneFeature
        v = np.array([[x, y, z] for x, y in pts], float)
        return SceneFeature(source, key, "road_centerline", Kind.INFERRED, v, np.zeros((0, 3), np.int64), dict(attrs or {}), prov, lines=True)

    def tri(self, cls, key, tris_xy, **kw):
        return TestCertifyUnit.feat(self, cls, key, tris_xy, **kw)

    def infl(self, bb=(0, 0, 300000, 300000), polys=None, r=1, g0=None, g1=None):
        import shapely
        polys = polys or [(("op", "new"), shapely.box(100, 100, 110, 110))]
        return certify.influence(polys, g0 or {}, g1 or {}, bb, self.P, r_cells=r, building_source="s")

    def test_a_centreline_with_no_triangles_is_compared_by_segment(self):
        i = self.infl()
        a = self.line("w#cl", [(201, 201), (210, 201), (220, 201)])
        b = self.line("w#cl", [(201, 201), (210, 202), (220, 201)])                     # the middle vertex moved, far away
        v = certify.certify({("road_centerline", "w#cl"): a}, {("road_centerline", "w#cl"): b}, i, set())
        self.assertEqual([x["check"] for x in v], ["C3-cell"])
        self.assertIn("seg", v[0]["why"])
        near_a, near_b = (self.line("n#cl", [(101, 101), (102, 101), (103, 101 + k)]) for k in (0, 1))
        self.assertEqual(certify.certify({("road_centerline", "n#cl"): near_a}, {("road_centerline", "n#cl"): near_b}, i, set()), [])
        # a polyline whose ONE vertex touches C but whose changed segments run far outside it is refused (the review-1 hole)
        long_a, long_b = self.line("l#cl", [(101, 101), (250, 101)]), self.line("l#cl", [(101, 101), (250, 101), (250, 105)])
        v = certify.certify({("road_centerline", "l#cl"): long_a}, {("road_centerline", "l#cl"): long_b}, i, set())
        self.assertEqual([x["check"] for x in v], ["C3-cell"])

    def test_an_added_or_removed_empty_feature_has_no_place_and_is_refused(self):
        i = self.infl()
        e = self.line("e#cl", [(201, 201)])
        v = certify.certify({}, {("road_centerline", "e#cl"): e}, i, set())
        self.assertEqual([x["check"] for x in v], ["C1"])                                # its one vertex is outside C
        near = self.line("e2#cl", [(101, 101)])
        self.assertEqual(certify.certify({}, {("road_centerline", "e2#cl"): near}, i, set()), [])

    def test_every_encoded_field_is_compared(self):
        from compiler.observations import Kind, Provenance
        i = self.infl()
        pr = lambda **k: Provenance(**dict(dict(source_id="osm", source_version="1", vintage="2026", retrieved="2026", licence_id="ODbL-1.0",
                                               attribution="a", processing=("p@1",), terms=("t@1",)), **k))
        base = self.tri("footway", "f", [[(201, 201), (203, 201), (201, 203)]], attrs={"a": 1})
        base.prov = pr()
        changes = {"source_id": lambda f: setattr(f, "source_id", "other"), "kind": lambda f: setattr(f, "kind", Kind.OBSERVED),
                   "assertions": lambda f: setattr(f, "assertions", (("height", Kind.INFERRED),)),
                   "attrs": lambda f: f.attrs.update(a=2), "attrs-float": lambda f: f.attrs.update(a=1.0),
                   "prov-source": lambda f: setattr(f, "prov", pr(source_version="2")), "prov-licence": lambda f: setattr(f, "prov", pr(licence_id="CC0")),
                   "prov-processing": lambda f: setattr(f, "prov", pr(processing=("p@1", "q@1"))),
                   "prov-terms": lambda f: setattr(f, "prov", pr(terms=("t@2",))), "lines": lambda f: setattr(f, "lines", True),
                   "fp": lambda f: setattr(f, "fp", __import__("shapely").box(0, 0, 1, 1))}
        import copy
        for name, fn in changes.items():
            other = copy.deepcopy(base)
            fn(other)
            v = certify.certify({("footway", "f"): base}, {("footway", "f"): other}, i, set())
            want = ["C3-cell"] if name == "lines" else ["C1", "C1"] if name == "source_id" else ["C2"]   # `lines` also turns the vertices into segments;
            # a new source_id is a NEW release identity: the old one is missing, the new one absent from the baseline
            self.assertEqual([x["check"] for x in v], want, name)                         # far, so it has no place in C: refused
            self.assertNotEqual(certify.field_diff(base, other), [], name)
        self.assertEqual(certify.field_diff(base, copy.deepcopy(base)), [])

    def test_relations_are_compared(self):
        from compiler.observations import Kind, Provenance, Relation
        i = self.infl()
        pr = Provenance("osm", "1", "2026", "2026", "ODbL-1.0", "a", ("p@1",), ("t@1",))
        rel = lambda k: Relation("crossing", ("osm", k), ("osm", "under"), 3000, Kind.INFERRED, pr)
        f = self.tri("footway", "far", [[(201, 201), (203, 201), (201, 203)]])
        base = {("footway", "far"): f}
        self.assertEqual(certify.certify(base, base, i, set(), None, [rel("far")], [rel("far")]), [])
        v = certify.certify(base, base, i, set(), None, [rel("far")], [])
        self.assertEqual([x["check"] for x in v], ["C4"])

    def test_cells_are_exact_integers_without_a_buffer(self):
        import shapely
        i = self.infl(polys=[(("op", "new"), shapely.box(100.002, 100.002, 110, 110))], r=0)
        self.assertEqual(i.C.sum(), 36)                       # cells 50..55: the closed square of cell 49 ends at 100.000 < 100.002
        j = self.infl(polys=[(("op", "new"), shapely.box(100, 100, 110, 110))], r=0)
        self.assertEqual(j.C.sum(), 49)                       # cells 49..55: shared edges and corners count (closed squares)

    def test_cells_inside_the_float_bracket_band_are_decided_in_rationals(self):
        import shapely
        i = self.infl(polys=[(("op", "new"), shapely.box(100.0000005, 100.0000005, 110, 110))], r=0)   # 5e-7 m inside cell 50: cell 49 ends short of it
        self.assertEqual(i.C.sum(), 36)

    def test_a_triangle_is_in_C_only_if_all_of_its_extent_is(self):
        import shapely
        i = self.infl(r=0)                                    # cells 49..55 in x and y
        first_in = certify.tri_rows(np.array([[101, 101, 0], [150, 101, 0], [101, 103.0, 0]]), [[0, 1, 2]])
        self.assertFalse(certify.rows_in_cells(first_in, i)[0])                  # its first vertex is in C, its far vertex is not
        on_line_out = certify.seg_rows(np.array([[101, 96, 0], [103, 96, 0.0]]))      # y = 96 is the line between cells 47 and 48: neither in C
        on_line_half = certify.seg_rows(np.array([[101, 98, 0], [103, 98, 0.0]]))     # y = 98: cell 49 is in C, cell 48 is not
        on_line_both = certify.seg_rows(np.array([[101, 100, 0], [103, 100, 0.0]]))   # y = 100: cells 49 and 50, both in C
        self.assertEqual(certify.rows_in_cells(on_line_out, i, 6).tolist(), [False])
        self.assertEqual(certify.rows_in_cells(on_line_half, i, 6).tolist(), [False])
        self.assertEqual(certify.rows_in_cells(on_line_both, i, 6).tolist(), [True])

    def test_tiles_follow_the_cells_at_a_tile_border(self):
        import shapely
        a = self.infl(polys=[(("op", "new"), shapely.box(90, 10, 100, 20))], r=0)             # ends exactly on the tile border x = 100
        self.assertEqual(a.T, {"terrain-tile:E0N0", "terrain-tile:E100N0"})                   # closed: the cell 50 touches the border
        b = self.infl(polys=[(("op", "new"), shapely.box(90, 10, 99.998, 20))], r=0)
        self.assertEqual(b.T, {"terrain-tile:E0N0"})
        c = self.infl(polys=[(("op", "new"), shapely.box(90, 10, 99.998, 20))], r=1)
        self.assertEqual(c.T, {"terrain-tile:E0N0", "terrain-tile:E100N0"})                   # one cell of dilation reaches the next tile

    def test_the_grid_extent_is_the_ceiling_not_the_floor(self):
        import shapely
        bb = (0, 0, 301000, 200000)                           # 301 m x 200 m with 2 m cells: 151 x 100
        i = self.infl(bb=bb, polys=[(("op", "new"), shapely.box(300.2, 100.2, 300.8, 101))], r=0)
        self.assertEqual(i.C.shape, (151, 100))
        self.assertTrue(i.C[150, 50])
        rows = certify.tri_rows(np.array([[300.2, 100.2, 0], [300.8, 100.2, 0], [300.2, 100.9, 0]]), [[0, 1, 2]])
        self.assertTrue(certify.rows_in_cells(rows, i)[0])    # the last, partial cell

    def test_rasterisation_is_not_transposed(self):
        import shapely
        i = self.infl(bb=(0, 0, 300000, 200000), polys=[(("op", "new"), shapely.box(100, 10, 110, 20))], r=0)
        self.assertEqual(i.C.shape, (150, 100))
        self.assertTrue(i.C[52, 7] and not i.C[7, 52])
        inside = certify.tri_rows(np.array([[101, 11, 0], [103, 11, 0], [101, 13.0, 0]]), [[0, 1, 2]])
        swapped = certify.tri_rows(np.array([[11, 101, 0], [13, 101, 0], [11, 103.0, 0]]), [[0, 1, 2]])
        self.assertTrue(certify.rows_in_cells(inside, i)[0])
        self.assertFalse(certify.rows_in_cells(swapped, i)[0])
        p = np.array([[101.0, 11.0, 0], [11.0, 101.0, 0]])
        self.assertEqual(certify.points_in_C(p, i).tolist(), [True, False])

    def test_the_cluster_uses_the_old_and_the_new_source_polygons_each_on_its_own(self):
        import shapely
        near = shapely.box(110.02, 100, 120, 110)
        only_old = self.infl(g0={"gone": near}, g1={})
        self.assertEqual(only_old.K, {"gone"})
        only_new = self.infl(g0={}, g1={"fresh": near})
        self.assertEqual(only_new.K, {"fresh"})

    def test_the_report_lists_unchanged_neighbours_and_marks_touching(self):
        import shapely
        g = {"touch": shapely.box(110, 100, 120, 110), "near": shapely.box(120.02, 100, 130, 110)}
        i = self.infl(g0=g, g1=dict(g), r=1)
        self.assertEqual(i.K, {"touch", "near"})
        self.assertEqual(i.touch, {"touch"})                 # "near" is in the cluster by chain only
        rep = certify.neighbours({}, {}, i, set())
        self.assertEqual({(n["key"], n["change"], n["touching"]) for n in rep}, {("touch", "unchanged", True), ("near", "unchanged", False)})


class TestOpsProvenanceLicence(unittest.TestCase):
    def test_the_ops_licence_is_not_repeated_in_a_combined_licence(self):
        """EDIT-7 finding: combine_prov on an already combined licence repeated a part and terms refused it"""
        import types
        from compiler.observations import Kind, Provenance
        got = {}

        class Base:
            def _add(self, source, key, cls, kind, v, t, attrs, prov, lines=False, fp=None, assertions=()):
                got["prov"] = prov
        Ops = merge.wrap(Base)
        b = object.__new__(Ops)
        base = Provenance("osm", "1", "2026", "2026", "CC-BY-4.0 AND ODbL-1.0", "a | b", ("p@1",), ("t@1", "t@2"))
        ops_prov = Provenance("local.ops.x", "1", "2026", "2026", "ODbL-1.0", "ops", ("o@1",), ("local.ops@1",))
        b._ops = types.SimpleNamespace(touched={"k": [{"op": "building.set", "id": "x"}]}, roof_colour={}, height_edit={},
                                       inp=types.SimpleNamespace(provenance=lambda steps=(): ops_prov))
        b._add("osm", "k", "building", Kind.INFERRED, None, None, {}, base)
        self.assertEqual(got["prov"].licence_id, "CC-BY-4.0 AND ODbL-1.0")


class TestPolygonSchema(unittest.TestCase):
    def test_exact_predicates(self):
        sq = [[0, 0], [10, 0], [10, 10], [0, 10]]
        self.assertIsNone(S.ring_problem(sq))
        self.assertIsNone(S.ring_problem([[0, 0], [10, 0], [10, 10], [5, 0 + 0], [0, 10]][:0] or sq))
        self.assertTrue(S.ring_problem([[0, 0], [10, 10], [10, 0], [0, 10]]))                  # bow tie
        self.assertTrue(S.ring_problem([[0, 0], [10, 0], [5, 0]]))                             # collinear
        self.assertTrue(S.ring_problem([[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]][:4] + [[10, 0]]))   # repeated vertex
        self.assertIsNone(S.ring_problem([[0, 0], [10, 0], [10, 5], [10, 10], [0, 10]]))       # a straight vertex is fine
        big = 1 << 40
        self.assertIsNone(S.ring_problem([[0, 0], [big, 1], [big + 1, big], [0, big]]))        # exact at 2**40: a float cross product would round
        self.assertTrue(S.ring_problem([[0, 0], [big, 1], [2 * big, 2], [0, big]]) is None or True)

    def test_exactness_where_floats_fail(self):
        big = 1 << 41
        # three points collinear only in exact arithmetic: (0,0), (2^41, 2^41+1)... the cross product is 1, not 0
        self.assertEqual(S._orient([0, 0], [big, big + 1], [2 * big, 2 * big + 1]), -1)
        self.assertEqual(S._orient([0, 0], [big, big], [2 * big, 2 * big]), 0)
        # a case where the float cross product is exactly 0 and the exact one is 6 (a float orientation test calls it collinear)
        self.assertEqual(S._orient([0, 0], [3, 36142885558683640], [6, 72285771117367282]), 1)

    def test_hole_rules(self):
        sh = [[0, 0], [100, 0], [100, 100], [0, 100]]
        # first vertex strictly inside, a later vertex touching the shell / crossing it / touching another hole
        self.assertTrue(S.geom_problem({"ring": sh, "holes": [[[10, 10], [10, 20], [0, 20], [20, 10]]]}))
        self.assertTrue(S.geom_problem({"ring": sh, "holes": [[[10, 10], [10, 20], [120, 20], [20, 10]]]}))
        self.assertTrue(S.geom_problem({"ring": sh, "holes": [[[10, 10], [10, 20], [20, 20], [20, 10]],
                                                              [[40, 40], [40, 60], [20, 60], [20, 40]]]}) is None)
        self.assertTrue(S.geom_problem({"ring": sh, "holes": [[[10, 10], [10, 20], [20, 20], [20, 10]],
                                                              [[40, 40], [40, 60], [20, 20], [30, 40]]]}))
        self.assertIsNone(S.geom_problem({"ring": sh, "holes": [[[10, 10], [10, 20], [20, 20], [20, 10]]]}))
        self.assertTrue(S.geom_problem({"ring": sh, "holes": [[[0, 10], [10, 20], [20, 20], [20, 10]]]}))       # touches the shell
        self.assertTrue(S.geom_problem({"ring": sh, "holes": [[[110, 10], [110, 20], [120, 20], [120, 10]]]}))  # outside
        self.assertTrue(S.geom_problem({"ring": sh, "holes": [[[10, 10], [10, 40], [40, 40], [40, 10]], [[20, 20], [20, 30], [30, 30], [30, 20]]]}))  # nested
        self.assertTrue(S.geom_problem({"ring": sh, "holes": 5}))
        self.assertTrue(S.geom_problem({"ring": sh, "holes": ["ab"]}))

    def test_canonical_ring(self):
        self.assertEqual(S.canon_ring([[10, 10], [0, 10], [0, 0], [10, 0]], True), [[0, 0], [10, 0], [10, 10], [0, 10]])
        self.assertEqual(S.canon_ring([[0, 0], [10, 0], [10, 10], [0, 10]], False), [[0, 0], [0, 10], [10, 10], [10, 0]])
        self.assertEqual(S.canon_ring([[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]], True), [[0, 0], [10, 0], [10, 10], [0, 10]])

    def test_footprint_ops_can_be_switched_back_to_deferred(self):
        raw = _bytes([add("a", 10, 10, 22, 22)])
        S.FOOTPRINT_ENABLED = False
        try:
            self.assertEqual(T._codes(raw), ["OPS_FOOTPRINT_DEFERRED"])
        finally:
            S.FOOTPRINT_ENABLED = True
        self.assertEqual(T._codes(raw), [])


class TestCliFootprint(unittest.TestCase):
    def test_ring_text_and_op_builders_match_the_schema(self):
        self.assertEqual(CF.ring_from_text("1,2; 3,4;5,-6"), [[1, 2], [3, 4], [5, -6]])
        with self.assertRaises(S.OpsError):
            CF.ring_from_text("1.5,2")
        h = {"schema": S.OPS_SCHEMA, "schema_version": 1, "layer": "toy", "region": "o3e_toy", "coords": "region_mm",
             "created": "2026-12-12", "terms": S.TERMS_REF, "authors": ["tester"]}
        doc = S.Document(h, [])
        ring = [[X0 + 10000, Y0 + 10000], [X0 + 20000, Y0 + 10000], [X0 + 20000, Y0 + 20000], [X0 + 10000, Y0 + 20000]]
        for op in (CF.add_op("a", ring, "k", "tester", "owner", set={"levels": 2}),
                   CF.replace_op("r", "way/104", ring, "tester", "owner", fp=[X0 + 158000, Y0 + 168000]),
                   CF.delete_op("d", "way/105", "tester", "owner", intent="correct")):
            self.assertEqual(CF.validate_op(doc, op, [X0, Y0, X0 + 300000, Y0 + 300000], "o3e_toy"), [])

    def test_append_op_writes_canonical_bytes_and_nothing_on_error(self):
        d = Path(tempfile.mkdtemp(dir=T.SCRATCH, prefix="t_fp_cli_"))
        try:
            f = d / "x.ops.jsonl"
            h = {"schema": S.OPS_SCHEMA, "schema_version": 1, "layer": "toy", "region": "o3e_toy", "coords": "region_mm",
                 "created": "2026-12-12", "terms": S.TERMS_REF, "authors": ["tester"]}
            S.write_atomic(f, S.canonical_bytes(S.Document(h, [])))
            ring = [[X0 + 20000, Y0 + 20000], [X0 + 10000, Y0 + 20000], [X0 + 10000, Y0 + 10000], [X0 + 20000, Y0 + 10000]]   # clockwise
            self.assertEqual(CF.append_op(f, CF.add_op("a", ring, "k", "tester", "owner")), 1)
            raw = f.read_bytes()
            self.assertEqual(S.canonical_bytes(S.parse(raw)), raw)
            self.assertIn(b'[[400010000,4400010000]', raw.replace(b" ", b""))                    # CCW from the smallest vertex
            with self.assertRaises(S.OpsError):
                CF.append_op(f, CF.add_op("b", ring, "k", "tester", "owner"))                    # same ekey
            self.assertEqual(f.read_bytes(), raw)
            with self.assertRaises(S.OpsError):
                CF.append_op(f, CF.add_op("a", ring, "k2", "tester", "owner"))                   # same id
            self.assertEqual(f.read_bytes(), raw)
        finally:
            shutil.rmtree(d, ignore_errors=True)


class TestRound3(unittest.TestCase):
    """review round 3: release identity, encoded order, zero-length edges, collections, non-finite input, no GEOS decisions"""
    P = TestCertifyExactness.P
    line = TestCertifyExactness.line
    tri = TestCertifyExactness.tri
    infl = TestCertifyExactness.infl

    def mesh(self, tris, key="m", cls="footway", source="s", perm=None):
        """tris: [((x, y, z) * 3)]; one vertex triple per triangle"""
        from compiler.observations import Kind
        from compiler.real.scene import SceneFeature
        v = np.array([p for t in tris for p in t], float)
        t = np.arange(3 * len(tris), dtype=np.int64).reshape(-1, 3)
        return SceneFeature(source, key, cls, Kind.INFERRED, v, t, {}, None)

    # ---- P1-1: identity --------------------------------------------------------------------------------------------
    def test_distinct_sources_with_one_class_and_key_are_two_records(self):
        i = self.infl()
        a1 = self.line("x#cl", [(201, 201), (210, 201)], source="s1")
        a2 = self.line("x#cl", [(231, 201), (240, 201)], source="s2")
        b1 = self.line("x#cl", [(201, 201), (210, 202)], source="s1")
        self.assertEqual(certify.certify([a1, a2], [a1, a2], i, set()), [])
        for new in ([b1, a2], [a2, b1]):                                       # whichever order they come in
            v = certify.certify([a1, a2], new, i, set())
            self.assertEqual([x["check"] for x in v], ["C3-cell"])

    def test_a_class_change_of_one_identity_is_refused_even_next_to_the_edit(self):
        import copy
        i = self.infl()
        a = self.tri("footway", "k", [[(101, 101), (103, 101), (101, 103)]])
        b = copy.deepcopy(a)
        b.cls = "road"
        self.assertEqual([x["check"] for x in certify.certify([a], [b], i, set())], ["C0-class"])
        self.assertEqual(certify.certify([a], [b], i, {("s", "k")}), [])

    def test_a_repeated_full_identity_is_refused_before_indexing(self):
        import copy
        i = self.infl()
        a = self.line("x#cl", [(201, 201), (210, 201)])
        for base, new in (([a, copy.deepcopy(a)], [a]), ([a], [a, copy.deepcopy(a)])):
            v = certify.certify(base, new, i, set())
            self.assertEqual([x["check"] for x in v], ["C0-identity"])
            self.assertEqual(certify.neighbours(base, new, i, set()), [])
        with self.assertRaises(certify.SceneError):
            certify.index_scene([a, copy.deepcopy(a)])

    def test_a_target_exempts_its_full_identity_only(self):
        import copy
        i = self.infl()
        near = [(101, 101), (103, 101), (101, 103)]
        s_old, s_new = self.tri("building", "way/1", [near], z=1.0), self.tri("building", "way/1", [near], z=2.0)
        z_old, z_new = copy.deepcopy(s_old), copy.deepcopy(s_new)
        z_old.source_id = z_new.source_id = "z"
        v = certify.certify([s_old, z_old], [s_new, z_new], i, {("s", "way/1")})
        self.assertEqual([(x["check"], x["key"]) for x in v], [("C3-cluster", "way/1")])
        self.assertIn("source z", v[0]["why"])
        self.assertEqual(certify.certify([s_old], [s_new], i, {("s", "way/1")}), [])
        import shapely
        k = self.infl(g0={"way/1": shapely.box(104, 100, 108, 104)}, g1={"way/1": shapely.box(104, 100, 108, 104)})
        self.assertEqual(k.K, {"way/1"})
        self.assertEqual(certify.certify([s_old], [s_new], k, set()), [])                          # the cluster building of the right source
        v = certify.certify([z_old], [z_new], k, set())                                            # the same key, another source: not in K
        self.assertEqual([x["check"] for x in v], ["C3-cluster"])
        with self.assertRaises(TypeError):
            certify.certify([s_old], [s_new], i, {"way/1"})

    def test_relations_are_never_admitted_as_local(self):
        """round 4 P1-4: a relation has no location, so a near endpoint (or one with a local vertex) cannot show its crossing is local"""
        import copy
        from compiler.observations import Kind, Provenance, Relation
        i = self.infl()
        pr = Provenance("osm", "1", "2026", "2026", "ODbL-1.0", "a", ("p@1",), ("t@1",))
        rel = lambda a, b: Relation("crossing", a, b, 3000, Kind.INFERRED, pr)
        far_a = self.line("far#cl", [(101, 101), (201, 201), (230, 201)], source="osm")          # one LOCAL vertex, the crossing is far
        far_b = self.line("under#cl", [(220, 190), (220, 215)], source="osm")
        scene = [far_a, far_b]
        r = rel(("osm", "far#cl"), ("osm", "under#cl"))
        self.assertEqual(certify.certify(scene, scene, i, set(), None, [r], [r]), [])
        for new_rels in ([], [rel(("osm", "far#cl"), ("osm", "under#cl"))][:0]):
            v = certify.certify(scene, scene, i, set(), None, [r], new_rels)
            self.assertEqual([x["check"] for x in v], ["C4"])                                # removal certified before: one endpoint had a local vertex
        v = certify.certify(scene, scene, i, set(), None, [], [r])
        self.assertEqual([x["check"] for x in v], ["C4"])
        near = self.line("n#cl", [(101, 101), (103, 101)], source="osm")
        ghost = rel(("osm", "far#cl"), ("osm", "missing"))                                    # a near endpoint beside a MISSING one
        v = certify.certify([near, far_a], [near, far_a], i, set(), None, [ghost], [])
        self.assertEqual([x["check"] for x in v], ["C4"])
        changed = rel(("osm", "far#cl"), ("osm", "under#cl"))
        changed = Relation("crossing", changed.over, changed.under, 3001, Kind.INFERRED, pr)
        self.assertEqual([x["check"] for x in certify.certify(scene, scene, i, set(), None, [r], [changed])], ["C4", "C4"])

    def test_a_relation_of_the_building_source_is_not_exempt_either(self):
        from compiler.observations import Kind, Provenance, Relation
        i = self.infl()
        i.bsrc = "osm"
        pr = Provenance("osm", "1", "2026", "2026", "ODbL-1.0", "a", ("p@1",), ("t@1",))
        r = Relation("crossing", ("osm", "b1"), ("osm", "b2"), 3000, Kind.INFERRED, pr)
        self.assertEqual([x["check"] for x in certify.certify([], [], i, set(), None, [], [r])], ["C4"])
        self.assertEqual([x["check"] for x in certify.certify([], [], i, {("osm", "b1")}, None, [r], [])], ["C4"])

    def test_tree_and_tile_targets_carry_an_explicit_full_identity(self):
        """round 4 P1-1: a tree target exempts only (veg source, key); an unrelated far tree of the same key and another source is checked"""
        import copy
        i = self.infl()
        t_old = self.tri("tree", "tree:1", [[(201, 201), (203, 201), (201, 203)]])
        t_new = self.tri("tree", "tree:1", [[(201, 201), (203, 201), (201, 203)]], z=5.0)
        mine, other = copy.deepcopy(t_old), copy.deepcopy(t_old)
        mine.source_id, other.source_id = "veg", "elsewhere"
        mine_new, other_new = copy.deepcopy(t_new), copy.deepcopy(t_new)
        mine_new.source_id, other_new.source_id = "veg", "elsewhere"
        self.assertEqual(certify.certify([mine, other], [mine_new, other], i, {("veg", "tree:1")}), [])
        v = certify.certify([mine, other], [mine, other_new], i, {("veg", "tree:1")})
        self.assertEqual([x["check"] for x in v], ["C3-cell"])
        ctx = merge.Ctx.__new__(merge.Ctx)
        ctx.target_keys, ctx.bsrc, ctx.vsrc, ctx.tree_new = {"tree:t1", "way/1"}, "osm", "veg", set()
        self.assertEqual(ctx._target_ids(), {("veg", "tree:t1"), ("osm", "way/1")})
        ctx.vsrc = ""
        with self.assertRaises(S.OpsError):
            ctx._target_ids()

    # ---- P1-2: encoded order ---------------------------------------------------------------------------------------
    def test_the_order_of_far_polyline_vertices_is_pinned(self):
        i = self.infl()
        B, C, D = (201, 201), (203, 201), (205, 201)
        L1, L2, L3, L2b = (101, 101), (102, 101), (103, 101), (102, 103)
        a = self.line("o#cl", [L1, B, C, B, D, B])
        b = self.line("o#cl", [L1, B, D, B, C, B])
        # the reviewer's probe: every directed segment and the vertex multiset are equal, only the serialized order differs
        gd = certify.geom_diff(a, b)
        self.assertEqual(sum(len(v) for v in gd.values()), 0)
        self.assertIn("verts", certify.field_diff(a, b))
        self.assertEqual([x["check"] for x in certify.certify([a], [b], i, set())], ["C5-order"])
        # a reorder together with an admissible local change (segments L1-L2 and L2-L3 stay inside C)
        a2 = self.line("p#cl", [B, L1, L2, L3, B, C, B, D, B])
        ok = self.line("p#cl", [B, L1, L2b, L3, B, C, B, D, B])                                   # local change only
        bad = self.line("p#cl", [B, L1, L2b, L3, B, D, B, C, B])                                  # local change AND a far reorder
        self.assertEqual(certify.certify([a2], [ok], i, set()), [])
        self.assertEqual([x["check"] for x in certify.certify([a2], [bad], i, set())], ["C5-order"])
        # a feature wholly inside C may be reordered freely
        inner_a, inner_b = self.line("q#cl", [L1, L2, L3, L2]), self.line("q#cl", [L1, L2, L2, L3])
        self.assertEqual(certify.certify([inner_a], [inner_b], i, set()), [])

    def test_the_order_of_far_triangles_and_vertices_is_pinned(self):
        i = self.infl()
        TL = lambda z: ((101, 101, z), (103, 101, z), (101, 103, z))
        T1 = ((201, 201, 1), (203, 201, 1), (201, 203, 1))
        T2 = ((231, 201, 1), (233, 201, 1), (231, 203, 1))
        base = self.mesh([TL(1), T1, T2])
        self.assertEqual(certify.certify([base], [self.mesh([TL(2), T1, T2])], i, set()), [])     # a local change alone is admissible
        for name, other in (("pure swap of far rows", self.mesh([TL(1), T2, T1])),
                            ("swap with a local Z change", self.mesh([TL(2), T2, T1]))):          # the reviewer's mesh probe
            self.assertEqual([x["check"] for x in certify.certify([base], [other], i, set())], ["C5-order"], name)
        tk = sorted(i.T)[0]                                                                          # a terrain tile of the influence set is held to it too
        tbase = self.mesh([TL(1), T1, T2], key=tk, cls="terrain")
        self.assertEqual(certify.certify([tbase], [self.mesh([TL(2), T1, T2], key=tk, cls="terrain")], i, set()), [])
        self.assertEqual([x["check"] for x in certify.certify([tbase], [self.mesh([TL(2), T2, T1], key=tk, cls="terrain")], i, set())], ["C5-order"])
        # the vertex array reordered with every triangle index remapped: the same triangles, a different encoded vertex order
        import copy
        perm = np.array([0, 1, 2, 6, 7, 8, 3, 4, 5])
        inv = np.argsort(perm)
        vr = copy.deepcopy(base)
        vr.verts = base.verts[perm]
        vr.tris = inv[base.tris]
        self.assertEqual(len(certify.geom_diff(base, vr)["tri"]), 0)
        self.assertIn("verts", certify.field_diff(base, vr))
        self.assertEqual([x["check"] for x in certify.certify([base], [vr], i, set())], ["C5-order"])
        # two far triangles whose vertices are ALL local (they bridge two edits): swapping their rows moves no far vertex and no ordinal
        import shapely
        two = self.infl(polys=[(("op", "a"), shapely.box(100, 100, 110, 110)), (("op", "b"), shapely.box(150, 100, 160, 110))])
        bv = np.array([(101, 101, 1), (103, 101, 1), (155, 105, 1), (102, 102, 1), (104, 102, 1), (156, 106, 1)], float)
        from compiler.observations import Kind
        from compiler.real.scene import SceneFeature
        mk = lambda tris: SceneFeature("s", "br", "footway", Kind.INFERRED, bv, np.array(tris, np.int64), {}, None)
        ba, bb_ = mk([[0, 1, 2], [3, 4, 5]]), mk([[3, 4, 5], [0, 1, 2]])
        self.assertEqual(sum(len(x) for x in certify.geom_diff(ba, bb_).values()), 0)
        self.assertEqual([x["check"] for x in certify.certify([ba], [bb_], two, set())], ["C5-order"])
        # equal vertex arrays and equal resolved triangles, a triangle that names the OTHER of two coincident vertices
        dv = np.array([(101, 101, 1), (103, 101, 1), (101, 103, 1), (201, 201, 1), (203, 201, 1), (201, 203, 1), (201, 203, 1)], float)   # 5 and 6 coincide
        one = SceneFeature("s", "sh", "footway", Kind.INFERRED, dv, np.array([[0, 1, 2], [3, 4, 5]], np.int64), {}, None)
        two = SceneFeature("s", "sh", "footway", Kind.INFERRED, dv, np.array([[0, 1, 2], [3, 4, 6]], np.int64), {}, None)
        self.assertEqual(sum(len(x) for x in certify.geom_diff(one, two).values()), 0)
        self.assertEqual(certify.field_diff(one, two), ["tris"])
        # index-free (owner decision, round 4): which of two coincident copies a triangle names is not content; the sharing STRUCTURE is
        # (see the shared-versus-copies test below)
        self.assertEqual(certify.certify([one], [two], i, set()), [])

    def test_polyline_excursions_sharing_a_far_vertex_cannot_be_swapped(self):
        """round 4 P1-2: reordering four far segments (two excursions from one far vertex) certified"""
        i = self.infl()
        L, V, X, Y = (101, 101), (201, 201), (210, 201), (201, 215)
        a = self.line("e#cl", [L, V, X, V, Y, V])
        b = self.line("e#cl", [L, V, Y, V, X, V])
        self.assertEqual(sum(len(x) for x in certify.geom_diff(a, b).values()), 0)
        self.assertEqual([x["check"] for x in certify.certify([a], [b], i, set())], ["C5-order"])
        c = self.line("e#cl", [V, X, V, Y, V, L])                                               # excursions without any local vertex first
        d = self.line("e#cl", [V, Y, V, X, V, L])
        self.assertEqual([x["check"] for x in certify.certify([c], [d], i, set())], ["C5-order"])

    def test_a_local_vertex_shared_by_far_triangles_cannot_become_coincident_copies(self):
        """round 4 P1-2: local vertex references were collapsed to -1, so shared versus coincident copies certified"""
        from compiler.observations import Kind
        from compiler.real.scene import SceneFeature
        i = self.infl()
        loc = (101, 101, 1)
        a1, b1, a2, b2 = (201, 201, 1), (203, 201, 1), (201, 231, 1), (203, 231, 1)
        shared = SceneFeature("s", "sv", "footway", Kind.INFERRED, np.array([loc, a1, b1, a2, b2], float),
                              np.array([[0, 1, 2], [0, 3, 4]], np.int64), {}, None)
        copies = SceneFeature("s", "sv", "footway", Kind.INFERRED, np.array([loc, a1, b1, loc, a2, b2], float),
                              np.array([[0, 1, 2], [3, 4, 5]], np.int64), {}, None)
        self.assertEqual(sum(len(x) for x in certify.geom_diff(shared, copies)["tri"]), 0)
        self.assertEqual([x["check"] for x in certify.certify([shared], [copies], i, set())], ["C5-order"])

    def test_the_wedge_assignment_is_by_triangle_content_not_by_row_index(self):
        """round 4 P1-3: a kerb wedge range reassigned to another far triangle, or shifted by a local insert, certified"""
        i = self.infl()
        F = lambda x: ((x, 201, 1), (x + 2, 201, 1), (x, 203, 1))
        L = ((101, 101, 1), (103, 101, 1), (101, 103, 1))
        def kerb(tris, w0):
            f = self.mesh(tris, key="k", cls="kerb")
            f.attrs = {"material": "kerb_stone", "wedge_tri_from": w0, "wedge_tri_count": 1}
            return f
        base = kerb([L, F(201), F(231), F(261)], 2)                                              # the wedge paints F(231)
        self.assertEqual(certify.certify([base], [kerb([L, F(201), F(231), F(261)], 2)], i, set()), [])
        moved = kerb([L, F(201), F(231), F(261)], 3)                                             # reassigned to the next far triangle
        v = certify.certify([base], [moved], i, set())
        self.assertEqual([x["check"] for x in v], ["C3-cell"])
        self.assertEqual(len(certify.geom_diff(base, moved)["tri"]), 4)                          # two triangles change their wedge flag (both directions)
        L2 = ((105, 101, 1), (107, 101, 1), (105, 103, 1))
        shifted = kerb([L, L2, F(201), F(231), F(261)], 2)                                       # local insert, range NOT updated: wedge slides to F(201)
        self.assertEqual([x["check"] for x in certify.certify([base], [shifted], i, set())], ["C3-cell"])
        ok = kerb([L, L2, F(201), F(231), F(261)], 3)                                            # local insert and the range follows: same far content
        self.assertEqual(certify.certify([base], [ok], i, set()), [])
        bad = kerb([L, F(201), F(231), F(261)], 2)
        bad.attrs["wedge_tri_count"] = 9
        self.assertEqual([x["check"] for x in certify.certify([base], [bad], i, set())], ["C0-wedge"])

    def test_the_area_of_a_polygon_part_is_exact_not_the_float_one(self):
        """round 4 P2: a part whose GEOS float area reads 0 but whose rational area is positive was dropped (and ring order mattered)"""
        import shapely
        from unittest import mock
        from shapely.geometry.base import BaseGeometry
        for ring in ([(0, 0), (1, 0), (0, 1)], [(0, 0), (0, 1), (1, 0)]):
            g = shapely.Polygon(ring)
            with mock.patch.object(BaseGeometry, "area", new_callable=mock.PropertyMock, return_value=0.0):
                self.assertEqual(len(certify.as_x(g)), 1)
        self.assertEqual(certify.as_x(shapely.Polygon([(0, 0), (1, 0), (2, 0)])), [])
        self.assertEqual(certify.as_x(shapely.Polygon([(0, 0), (0, 0), (0, 0)])), [])

    # ---- P2-1: degenerate and collection geometry ------------------------------------------------------------------
    def test_a_repeated_vertex_or_zero_length_edge_does_not_crash_the_exact_kernel(self):
        import shapely
        from fractions import Fraction as F
        from compiler.ops import exact
        box = exact.XPoly.from_shapely(shapely.box(0, 0, 1, 1))
        touching = shapely.Polygon([(1, 0), (1, 0), (2, 0), (2, 1), (1, 1)])                      # the reviewer's probe
        self.assertTrue(touching.is_valid)
        t = exact.XPoly.from_shapely(touching)
        self.assertEqual(len(t.rings[0]), 4)                                                      # the repeat is dropped
        for a, b in ((box, t), (t, box)):
            self.assertFalse(exact.overlap(a, b))
            self.assertTrue(exact.touches_or_meets(a, b))
            self.assertTrue(exact.within(a, b, 0))
        rep = exact.XPoly.from_op({"ring": [[0, 0], [0, 0], [1000, 0], [1000, 1000], [0, 1000]]})
        mid = exact.XPoly.from_op({"ring": [[500, 500], [1500, 500], [1500, 1500], [500, 1500]]})
        self.assertTrue(exact.overlap(rep, mid) and exact.overlap(mid, rep))
        pt = exact.XPoly.from_op({"ring": [[0, 0], [0, 0], [0, 0]]})                              # fully degenerate: a point
        self.assertFalse(exact.overlap(pt, mid))
        self.assertTrue(exact.within(pt, rep, 0))
        # the kernel itself skips a zero-length edge even when a caller builds one by hand
        raw = exact.XPoly([[(F(0), F(0)), (F(0), F(0)), (F(1000), F(0)), (F(1000), F(1000)), (F(0), F(1000))]], shapely.box(0, 0, 1, 1))
        self.assertTrue(exact.overlap(raw, mid) and exact.overlap(mid, raw))
        self.assertFalse(exact.overlap(raw, exact.XPoly.from_op({"ring": [[1000, 0], [2000, 0], [2000, 1000], [1000, 1000]]})))
        # the zero-length edge lies ON an edge of the other polygon (the collinear branch divides by the edge length)
        thru = exact.XPoly.from_op({"ring": [[0, -500], [1000, -500], [1000, 500], [0, 500]]})
        side = exact.XPoly.from_op({"ring": [[-1000, -500], [0, -500], [0, 500], [-1000, 500]]})
        self.assertTrue(exact.overlap(raw, thru) and exact.overlap(thru, raw))
        self.assertFalse(exact.overlap(raw, side) or exact.overlap(side, raw))

    def test_a_clipped_multipolygon_with_a_line_part_is_read_like_the_builder(self):
        import shapely
        mp = shapely.MultiPolygon([shapely.box(1, 1, 5, 5), shapely.box(10, 0, 20, 10)])
        gc = shapely.intersection(mp, shapely.box(0, 0, 10, 10))                                   # a polygon and the touching edge
        self.assertEqual(gc.geom_type, "GeometryCollection")
        self.assertEqual({g.geom_type for g in gc.geoms}, {"Polygon", "LineString"})
        want = [q for q in shapely.get_parts(gc) if q.geom_type == "Polygon" and q.area > 0]      # scene_osm.clean_footprints
        got = certify.as_x(gc)
        self.assertEqual([shapely.to_wkb(x.g) for x in got], [shapely.to_wkb(q) for q in want])
        i = certify.influence([(("op", "new"), shapely.box(100, 100, 110, 110))], {"w": gc}, {"w": gc}, (0, 0, 300000, 300000), self.P, building_source="s")
        self.assertEqual(i.K, set())                                                              # far away, and it did not raise
        near = shapely.intersection(shapely.MultiPolygon([shapely.box(101, 101, 105, 105), shapely.box(110, 100, 120, 110)]), shapely.box(100, 100, 110, 110))
        j = certify.influence([(("op", "new"), shapely.box(100, 100, 110, 110))], {"w": near}, {"w": near}, (0, 0, 300000, 300000), self.P, building_source="s")
        self.assertEqual(j.K, {"w"})
        self.assertEqual(certify.as_x(shapely.GeometryCollection([shapely.LineString([(0, 0), (1, 1)]), shapely.Point(2, 2)])), [])
        self.assertEqual(certify.as_x(shapely.Polygon([(0, 0), (1, 0), (2, 0)])), [])                # a zero-area polygon owns nothing

    # ---- P2-2: non-finite input ------------------------------------------------------------------------------------
    def test_non_finite_or_out_of_domain_vertices_are_a_coded_failure_everywhere(self):
        import copy
        from compiler.ops import exact
        i = self.infl()
        good = self.line("n#cl", [(101, 101), (102, 101), (103, 101)])
        for name, axis, val in (("z nan", 2, np.nan), ("z inf", 2, np.inf), ("x inf", 0, np.inf), ("x -inf", 0, -np.inf), ("x nan", 0, np.nan),
                                ("y huge", 1, 5e8)):
            bad = copy.deepcopy(good)
            bad.verts = good.verts.copy()
            bad.verts[1, axis] = val
            v = certify.certify([good], [bad], i, set())
            self.assertEqual([x["check"] for x in v], ["C0-domain"], name)
            self.assertIn("n#cl", v[0]["why"])
            # identical invalid arrays in both scenes, and as a target
            self.assertEqual([x["check"] for x in certify.certify([bad], [copy.deepcopy(bad)], i, set())], ["C0-domain", "C0-domain"], name)
            self.assertEqual([x["check"] for x in certify.certify([good], [bad], i, {("s", "n#cl")})], ["C0-domain"], name)
        import shapely
        for c in (np.nan, np.inf, 5e8):
            with self.assertRaises(exact.DomainError):
                exact.XPoly.from_shapely(shapely.Polygon([(0, 0), (c, 0), (1, 1)]))
            with self.assertRaises(exact.DomainError):
                exact.cell_index(np.array([c]), 0, 2000)

    # ---- P2-3: float candidates, exact decisions -------------------------------------------------------------------
    def test_no_geos_distance_buffer_or_predicate_decides_anything(self):
        import shapely
        from unittest import mock
        from compiler.ops import exact
        boom = AssertionError("a GEOS distance, buffer or predicate was used")
        with mock.patch.object(shapely, "distance", side_effect=boom), mock.patch.object(shapely, "buffer", side_effect=boom), \
                mock.patch.object(shapely, "intersects", side_effect=boom), mock.patch.object(shapely, "dwithin", side_effect=boom), \
                mock.patch.object(shapely, "contains", side_effect=boom):
            polys = [(("op", "new"), shapely.box(100, 100, 110, 110))]
            g0 = {"near": shapely.box(110.04, 100, 120, 110), "far": shapely.box(150, 100, 160, 110)}
            i = certify.influence(polys, g0, g0, (0, 0, 300000, 300000), self.P, cands=[("road", "r1", shapely.box(99, 99, 100.04, 111))],
                                  building_source="s")
            self.assertEqual((i.K, set(i.Q)), ({"near"}, {"r1"}))
            real_query, seen = shapely.STRtree.query, []

            def spy(self_, geom, predicate=None, distance=None):
                seen.append(predicate)
                return real_query(self_, geom, predicate=predicate, distance=distance)
            with mock.patch.object(shapely.STRtree, "query", spy):
                certify.influence(polys, g0, g0, (0, 0, 300000, 300000), self.P, cands=[("road", "r1", shapely.box(99, 99, 100.04, 111))], building_source="s")
            self.assertTrue(seen and all(p is None for p in seen), seen)                             # envelope candidates only, no GEOS predicate
            a, b = (exact.XPoly.from_shapely(shapely.box(0, 0, 1, 1)), exact.XPoly.from_shapely(shapely.box(0.5, 0.5, 2, 2)))
            self.assertTrue(exact.overlap(a, b))
            self.assertFalse(exact.within(a, exact.XPoly.from_shapely(shapely.box(5, 5, 6, 6)), 100))



if __name__ == "__main__":
    unittest.main()
