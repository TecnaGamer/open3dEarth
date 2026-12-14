"""TERRAIN-3: the seven findings of the TERRAIN-2 review (research/places/terrain1/REVIEW.md) as fail-first tests.

Root invariant: a terrain.sculpt Save may only advance CURRENT if the RELEASED artefacts (features, glb, collision, instances, manifest
frame) differ from the layer-free baseline only inside the allowed set, verified on the staged products before commit_generation, with
exhaustive identity mapping per product, and refusals fail closed.

Every compile here is fresh (own output directory, read-only pinned inputs under the test root); every on-disk mutation is applied to a COPY of
the sculpted release and judged by the verifier (compiler/verify) with the Delta of the terrain.sculpt producer (VERIFY-7; release_diff.py is gone); a control (the unmutated copy) must pass."""
import copy
import hashlib
import inspect
import json
import shutil
import struct
import tempfile
import unittest
from pathlib import Path

import numpy as np

from compiler import canon, product_formats as pf, workspace
from compiler.ops import schema as S, sculpt as SC, toy
from compiler.real import terrain as T
from compiler.tests.test_terrain1 import A, X0, Y0, stroke, fstroke, codes, rehash_release, run_verify, Loc


class Toy3(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(dir="/tmp")
        cls.root = Path(cls.tmp.name)
        cls.region_path = toy.make_toy(cls.root)
        cls.region = json.loads(cls.region_path.read_text())
        cls.cache = {}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    # -- helpers --------------------------------------------------------------------------------------------------------------
    @classmethod
    def pin(cls, name, strokes, flag="ops", mutate=None, region=None):
        from compiler.ops import api, cli
        base = copy.deepcopy(region or cls.region)
        if flag:
            base["params"]["terrain_sculpt"] = flag
        if mutate:
            mutate(base)
        lay = cls.root / f"{name}.ops.jsonl"
        if lay.exists():
            lay.unlink()
        api.new_layer(lay, name, base["name"], "2026-12-13", ["tester"])
        api.append_ops(lay, strokes, None, None, base)
        new, side, _ = cli.pin_region(base, lay, cls.root)
        Path(str(lay) + ".provenance.json").write_text(json.dumps(side, sort_keys=True))
        rp = cls.root / f"{name}.region.json"
        rp.write_text(json.dumps(new, sort_keys=True))
        return rp

    @classmethod
    def compile(cls, rp, tag):
        from compiler.real import pipeline_real as PR
        return PR.compile_region(rp, cls.root / f"out_{tag}", cls.root)

    @classmethod
    def rel(cls, tag):
        return sorted((cls.root / f"out_{tag}" / "releases").iterdir())[0]

    def b0(self):
        if "b0" not in self.cache:
            self.compile(self.region_path, "b0")
            self.cache["b0"] = self.rel("b0")
        return self.cache["b0"]

    def b1(self):
        if "b1" not in self.cache:
            self.compile(self.pin("bump", [fstroke()]), "b1")
            self.cache["b1"] = self.rel("b1")
        return self.cache["b1"]

    def conv(self):
        from compiler.real import pipeline_real as PR
        return PR.make_converter(self.region)

    def copy_b1(self, name):
        dst = self.root / f"mut_{name}"
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(self.b1(), dst)
        return dst

    def judge(self, dst, ops=None):
        return run_verify(self.b0(), dst, self.root)

    def centre_local(self, rel_obj, e=150.0, n=150.0):
        q = self.conv().to_ecef_q(np.array([[X0 / 1000 + e, Y0 / 1000 + n, 0.0]]))
        return rel_obj.frame.ecef_q_to_local(q)[0, :2]

    def far_key(self, rel_obj, cls):
        c = self.centre_local(rel_obj)
        ks = sorted(k for k in rel_obj.feats if k[0] == cls)
        return max((float(np.linalg.norm(rel_obj.feats[k]["enu"][:, :2].mean(axis=0) - c)), k) for k in ks)[1]

    # glb / o3col editing -----------------------------------------------------------------------------------------------------
    @staticmethod
    def glb_edit(path, fn_json=None, fn_blob=None):
        g = path.read_bytes()
        ln = struct.unpack("<I", g[12:16])[0]
        j = json.loads(g[20:20 + ln])
        bl = struct.unpack("<I", g[20 + ln:24 + ln])[0]
        blob = bytearray(g[28 + ln:28 + ln + bl])
        if fn_json:
            fn_json(j)
        if fn_blob:
            fn_blob(j, blob)
        js = json.dumps(j, sort_keys=True, separators=(",", ":")).encode()
        js += b" " * ((4 - len(js) % 4) % 4)
        total = 12 + 8 + len(js) + 8 + len(blob)
        path.write_bytes(struct.pack("<4sII", b"glTF", 2, total) + struct.pack("<I4s", len(js), b"JSON") + js
                         + struct.pack("<I4s", len(blob), b"BIN\x00") + bytes(blob))

    @staticmethod
    def col_header_edit(path, fn):
        raw = bytearray(path.read_bytes())
        hl = struct.unpack_from("<I", raw, 8)[0]
        h = json.loads(bytes(raw[12:12 + hl]))
        fn(h)
        nb = canon.canonical_bytes(h)
        assert len(nb) <= hl, "edited header does not fit"
        raw[12:12 + hl] = nb + b" " * (hl - len(nb))
        path.write_bytes(bytes(raw))

    def node_of(self, j, key):
        return next(n for n in j["nodes"] if (n.get("extras") or {}).get("key") == key[1] and n["extras"].get("class") == key[0])

    def control_passes(self):
        dst = self.copy_b1("control")
        res = self.judge(dst)
        self.assertTrue(res["ok"], res["violations"])

    # ============================================================ finding 1: the gate is wired and uses the right product set ====
    def test_f1_gate_holds_on_the_normal_compile(self):
        self.b1()                                                   # compiled through compile_region: the gate ran inside it
        self.control_passes()

    def test_f1_a_failed_verdict_prevents_current_from_advancing(self):
        """a far collision change that the scene-level check cannot see (the scene is built before the product writers): the compile
        must raise and CURRENT must not exist / not move"""
        from compiler.real import products_real as PRR
        real = PRR.collision_o3col

        calls = []

        def evil(features, frame):
            raw = bytearray(real(features, frame))
            calls.append(1)
            if len(calls) > 1:                                      # the first call is the sculpted build; the gate's baseline build is the second
                return bytes(raw)
            c = pf.read_o3col(bytes(raw))
            hl = struct.unpack_from("<I", raw, 8)[0]
            fid = next(f["feature_id"] for f in features if f["external_keys"] and f["external_keys"][0][1] == "way/105")    # the far building
            i = [s["feature_id"] for s in c["header"]["surfaces"]].index(fid)
            v = int(c["T"][c["S"] == i][0, 0])
            struct.pack_into("<i", raw, 12 + hl + v * 12 + 8, struct.unpack_from("<i", raw, 12 + hl + v * 12 + 8)[0] + 1)
            return bytes(raw)
        PRR.collision_o3col = evil
        try:
            rp = self.pin("evilcol", [fstroke()])
            with self.assertRaises(S.OpsError) as cm:
                self.compile(rp, "evilcol")
        finally:
            PRR.collision_o3col = real
        self.assertEqual(cm.exception.code, "OPS_TERRAIN_NEIGHBOUR_CHANGED")
        out = self.root / "out_evilcol"
        self.assertIsNone(workspace.read_current(out))
        self.assertFalse(list((out / "releases").glob("*")) if (out / "releases").exists() else [])

    def test_f1_mixed_layer_is_refused_with_a_typed_refusal(self):
        mixed = [fstroke(), dict(A, id="b0001", op="building.set", target={"key": "way/101"}, set={"height_mm": 12000})]
        rp = self.pin("mixed", mixed)
        with self.assertRaises(S.OpsError) as cm:
            self.compile(rp, "mixed")
        self.assertEqual(cm.exception.code, "OPS_TERRAIN_REFUSED")
        self.assertIn("own layer", str(cm.exception))

    def test_f1_required_products_come_from_the_build_config(self):
        """no instances in the build config -> no instances.arrow in either build -> the gate must not demand one"""
        def no_inst(r):
            r["params"].pop("instances", None)
        rp = self.pin("noinst", [fstroke()], mutate=no_inst)
        self.compile(rp, "noinst")                                   # the gate ran inside
        rel = self.rel("noinst")
        self.assertFalse((rel / "instances.arrow").exists())
        region = json.loads(rp.read_text())
        b0 = self.root / "noinst_b0.region.json"
        base = copy.deepcopy(self.region)
        base["params"].pop("instances", None)
        b0.write_text(json.dumps(base, sort_keys=True))
        self.compile(b0, "noinst_b0")
        res = run_verify(self.rel("noinst_b0"), rel, self.root)
        self.assertTrue(res["ok"], res["violations"])
        self.assertNotIn("instances.arrow", res["verdict"].stats["per_product"])

    def test_f1_product_set_mismatch_is_a_violation(self):
        dst = self.copy_b1("prodset")
        m = json.loads((dst / "manifest.json").read_text())
        m["products"].pop("instances.arrow")
        (dst / "manifest.json").write_text(json.dumps(m))
        self.assertFalse(self.judge(dst)["ok"])

    # ============================================================ finding 2: exhaustive identity, semantics ======================
    def test_f2_glb_node_transform_on_a_far_feature(self):
        self.control_passes()
        dst = self.copy_b1("glbxf")
        a = Loc(self.b0())
        key = self.far_key(a, "building")
        self.glb_edit(dst / "visual.glb", lambda j: self.node_of(j, key).update(translation=[0.0, 0.5, 0.0]))
        self.assertFalse(self.judge(dst)["ok"])

    def test_f2_glb_duplicate_and_orphan_nodes_are_refused(self):
        a = Loc(self.b0())
        key = self.far_key(a, "building")
        dup = self.copy_b1("glbdup")

        def add_dup(j):
            n = copy.deepcopy(self.node_of(j, key))
            j["meshes"].append(copy.deepcopy(j["meshes"][n["mesh"]]))
            n["mesh"] = len(j["meshes"]) - 1
            j["nodes"].append(n)
            j["scenes"][0]["nodes"].append(len(j["nodes"]) - 1)
        self.glb_edit(dup / "visual.glb", add_dup)
        self.assertFalse(self.judge(dup)["ok"])
        orph = self.copy_b1("glborph")

        def add_orphan(j):
            n = copy.deepcopy(self.node_of(j, key))
            n["extras"] = dict(n["extras"], key="way/999999")
            j["meshes"].append(copy.deepcopy(j["meshes"][n["mesh"]]))
            n["mesh"] = len(j["meshes"]) - 1
            j["nodes"].append(n)
            j["scenes"][0]["nodes"].append(len(j["nodes"]) - 1)
        self.glb_edit(orph / "visual.glb", add_orphan)
        self.assertFalse(self.judge(orph)["ok"])

    def test_f2_glb_unsupported_structure_is_refused(self):
        dst = self.copy_b1("glbchild")
        a = Loc(self.b0())
        key = self.far_key(a, "building")
        self.glb_edit(dst / "visual.glb", lambda j: self.node_of(j, key).update(children=[0]))
        self.assertFalse(self.judge(dst)["ok"])
        dst2 = self.copy_b1("glbext")
        self.glb_edit(dst2 / "visual.glb", lambda j: j.update(extensionsUsed=["KHR_x"]))
        self.assertFalse(self.judge(dst2)["ok"])

    def test_f2_collision_physics_material_on_a_far_surface(self):
        dst = self.copy_b1("colmat")
        a = Loc(self.b0())
        fid = a.feats[self.far_key(a, "building")]["id"]

        def edit(h):
            for s in h["surfaces"]:
                if s["feature_id"] == fid:
                    s["physics_material"] = "concreta"                     # same length as "concrete"
        self.col_header_edit(dst / "collision.o3col", edit)
        self.assertFalse(self.judge(dst)["ok"])

    def test_f2_collision_duplicate_and_orphan_surface_ids(self):
        dst = self.copy_b1("coldup")
        self.col_header_edit(dst / "collision.o3col", lambda h: h["surfaces"][1].update(feature_id=h["surfaces"][0]["feature_id"]))
        self.assertFalse(self.judge(dst)["ok"])
        dst2 = self.copy_b1("colorph")
        self.col_header_edit(dst2 / "collision.o3col", lambda h: h["surfaces"][1].update(feature_id="f-o3e-default-9999999999"))
        self.assertFalse(self.judge(dst2)["ok"])

    def instances_edit(self, path, fn):
        import pyarrow as pa
        t = pa.ipc.open_file(pa.BufferReader(path.read_bytes())).read_all()
        t = fn(t)
        sink = pa.BufferOutputStream()
        with pa.ipc.new_file(sink, t.schema, options=pa.ipc.IpcWriteOptions(compression=None, use_threads=False)) as w:
            w.write_table(t)
        path.write_bytes(sink.getvalue().to_pybytes())

    def test_f2_instances_asset_metadata_and_row_fields_and_duplicates(self):
        dst = self.copy_b1("instmeta")

        def meta(t):
            md = dict(t.schema.metadata)
            assets = json.loads(md[b"o3e.assets"])
            assets[0] = dict(assets[0], **{[k for k in assets[0] if k != "asset_id"][0]: "changed"})
            md[b"o3e.assets"] = canon.canonical_bytes(assets)
            return t.replace_schema_metadata(md)
        self.instances_edit(dst / "instances.arrow", meta)
        self.assertFalse(self.judge(dst)["ok"])
        dst2 = self.copy_b1("instrow")

        def row(t):
            import pyarrow as pa
            i = t.schema.get_field_index("height_mm")
            col = t.column(i).to_pylist()
            col[-1] += 7
            return t.set_column(i, t.schema.field(i), pa.array(col, t.schema.field(i).type))
        self.instances_edit(dst2 / "instances.arrow", row)
        self.assertFalse(self.judge(dst2)["ok"])
        dst3 = self.copy_b1("instdup")

        def dup(t):
            import pyarrow as pa
            ids = t.column(0).to_pylist()
            ids[1] = ids[0]
            return t.set_column(0, t.schema.field(0), pa.array(ids, t.schema.field(0).type))
        self.instances_edit(dst3 / "instances.arrow", dup)
        self.assertFalse(self.judge(dst3)["ok"])

    def test_f2_manifest_frame_and_product_frame(self):
        dst = self.copy_b1("mframe")
        m = json.loads((dst / "manifest.json").read_text())
        m["frame"]["record"] = dict(m["frame"]["record"], max_extent_mm=m["frame"]["record"]["max_extent_mm"] + 1)
        (dst / "manifest.json").write_text(json.dumps(m))
        self.assertFalse(self.judge(dst)["ok"])
        dst2 = self.copy_b1("cframe")

        def edit(h):
            h["frame_record"] = dict(h["frame_record"], max_extent_mm=h["frame_record"]["max_extent_mm"] + 1)
            h["frame"] = canon.digest_obj(h["frame_record"])
        self.col_header_edit(dst2 / "collision.o3col", edit)
        self.assertFalse(self.judge(dst2)["ok"])

    def rewrite_features(self, path, fn):
        fa = pf.read_features_arrow(path.read_bytes())
        feats = fn([dict(f) for f in fa["features"]], fa)
        path.write_bytes(pf.features_arrow([pf.feature_record_bytes(f) for f in feats], fa["frame_record"]))

    def test_f2_features_roundtrip_control_one_quantum_and_duplicates(self):
        dst = self.copy_b1("featrt")
        self.rewrite_features(dst / "features.arrow", lambda fs, fa: fs)
        self.assertTrue(self.judge(dst)["ok"], "the rewrite helper itself must be neutral")
        a = Loc(self.b0())
        key = self.far_key(a, "building")
        dst2 = self.copy_b1("feat1q")

        def one_q(fs, fa):
            for f in fs:
                if (f["class"], f["external_keys"][0][1]) == key:
                    q = np.array(f["positions_q"], np.int64).copy()
                    q[0, 2] += 1
                    f["positions_q"] = q
            return fs
        self.rewrite_features(dst2 / "features.arrow", one_q)
        self.assertFalse(self.judge(dst2)["ok"])
        dst3 = self.copy_b1("featdup")

        def dup(fs, fa):
            c = dict(next(f for f in fs if (f["class"], f["external_keys"][0][1]) == key))
            c["feature_id"] = "f-o3e-default-9999999999"
            return fs + [c]
        self.rewrite_features(dst3 / "features.arrow", dup)
        self.assertFalse(self.judge(dst3)["ok"])

    # ============================================================ finding 3: near change cannot mask a far change ================
    def changed_tile(self, a):
        """the terrain tile whose vertices the sculpt moved (it has a NEAR change in the features table)"""
        b = Loc(self.b1())
        ks = [k for k in a.feats if k[0] == "terrain" and k in b.feats and not np.array_equal(a.feats[k]["q"], b.feats[k]["q"])]
        self.assertTrue(ks)
        return ks[0]

    def far_vertex_of(self, rel_obj, key):
        c = self.centre_local(rel_obj)
        d = np.linalg.norm(rel_obj.feats[key]["enu"][:, :2] - c, axis=1)
        return int(np.argmax(d)), float(d.max())

    def test_f3_far_glb_change_on_a_feature_with_a_near_arrow_change(self):
        a = Loc(self.b0())
        key = self.changed_tile(a)
        i, dist = self.far_vertex_of(a, key)
        self.assertGreater(dist, 60.0)
        dst = self.copy_b1("mixglb")

        def blob(j, b):
            nd = self.node_of(j, key)
            acc = j["accessors"][j["meshes"][nd["mesh"]]["primitives"][0]["attributes"]["POSITION"]]
            bv = j["bufferViews"][acc["bufferView"]]
            pos = bv.get("byteOffset", 0) + acc.get("byteOffset", 0) + i * 12 + 4         # y (up) of vertex i
            struct.pack_into("<f", b, pos, struct.unpack_from("<f", b, pos)[0] + 0.01)
        self.glb_edit(dst / "visual.glb", None, blob)
        res = self.judge(dst)
        self.assertFalse(res["ok"])
        self.assertIn("terrain", json.dumps(res["violations"], default=str))

    def test_f3_far_collision_change_on_a_feature_with_a_near_arrow_change(self):
        a = Loc(self.b0())
        key = self.changed_tile(a)
        fid = a.feats[key]["id"]
        c = pf.read_o3col((self.b0() / "collision.o3col").read_bytes())
        idx = [s["feature_id"] for s in c["header"]["surfaces"]].index(fid)
        ctr = self.centre_local(a)
        mine = np.unique(c["T"][c["S"] == idx])
        shared = np.unique(c["T"][c["S"] != idx])
        own = np.setdiff1d(mine, shared)                                  # vertices only this tile uses (not welded to a neighbour)
        enu = a.frame.ecef_q_to_local(c["q"][own])
        far = int(own[int(np.argmax(np.linalg.norm(enu[:, :2] - ctr, axis=1)))])
        self.assertGreater(float(np.linalg.norm(a.frame.ecef_q_to_local(c["q"][[far]])[0, :2] - ctr)), 60.0)
        dst = self.copy_b1("mixcol")
        raw = bytearray((dst / "collision.o3col").read_bytes())
        hl = struct.unpack_from("<I", raw, 8)[0]
        c1 = pf.read_o3col(bytes(raw))
        vq = c["q"][far]
        w = int(np.nonzero((c1["q"] == vq).all(axis=1))[0][0])
        o = 12 + hl + w * 12 + 8
        struct.pack_into("<i", raw, o, struct.unpack_from("<i", raw, o)[0] + 100)
        (dst / "collision.o3col").write_bytes(bytes(raw))
        self.assertFalse(self.judge(dst)["ok"])

    # RETIRED (VERIFY-7): test_f3_tile_seam_crack_is_detected (unit test of RD.seam_violations on fake releases) -> test_verify_v7.V7.test_seam_opened_by_a_moved_vertex_is_rejected
    #                      and test_t5_glb_only_seam_crack_is_detected_on_real_bytes below

    def test_f3_tile_corner_stroke_compiles_and_every_tile_agrees(self):
        s = stroke(path=[[X0 + 200000, Y0 + 100000]], radius_mm=15000)         # on the corner of four 100 m tiles
        self.compile(self.pin("corner", [s]), "corner")                          # the gate (incl. seam check) ran inside the compile
        res = run_verify(self.b0(), self.rel("corner"), self.root)
        self.assertTrue(res["ok"], res["violations"])
        a, b = Loc(self.b0()), Loc(self.rel("corner"))
        moved = [k for k in a.feats if k[0] == "terrain" and not np.array_equal(a.feats[k]["q"], b.feats[k]["q"])]
        self.assertGreaterEqual(len(moved), 4)                                   # the four tiles at the corner all moved, and the verdict accepts them

    # ============================================================ finding 4: structures + private zones ==========================
    def osm_region(self, name, ways, query=None):
        reg = self.root / "toy" / name
        if reg.exists():
            shutil.rmtree(reg)
        shutil.copytree(self.root / "toy" / "o3e_toy", reg)
        osm = reg / "overpass.json"
        doc = json.loads(osm.read_text())
        import pyproj
        to_ll = pyproj.Transformer.from_crs("EPSG:6347", "EPSG:4326", always_xy=True)
        for i, (tags, pts) in enumerate(ways):
            doc["elements"].append({"type": "way", "id": 9000 + i, "tags": tags,
                                    "geometry": [dict(zip(("lon", "lat"), (round(v, 9) for v in to_ll.transform(X0 / 1000 + x, Y0 / 1000 + y)))) for x, y in pts]})
        osm.write_text(json.dumps(doc, sort_keys=True, indent=0))
        old = json.loads((reg / "overpass.json.provenance.json").read_text())
        toy._sidecar(osm, licence_id="CC0-1.0", source_urls_or_queries=query or old["source_urls_or_queries"])
        region = copy.deepcopy(self.region)
        region["inputs"]["osm"]["path"] = f"toy/{name}/overpass.json"
        return region

    def test_f4_rail_bridge_man_made_bridge_and_rail_tunnel_are_refused(self):
        centre = stroke(path=[[X0 + 150000, Y0 + 150000]], radius_mm=10000)
        for name, tags in (("rail", {"railway": "rail", "bridge": "yes"}), ("manmade", {"man_made": "bridge"}),
                           ("railtun", {"railway": "rail", "tunnel": "yes"}), ("layer", {"waterway": "stream", "layer": "-1"})):
            region = self.osm_region("o3e_toy_" + name, [(tags, [(2, 175), (298, 175)])])         # 25 m north of the stroke centre
            rp = self.pin(name, [centre], region=region)
            with self.assertRaises(S.OpsError, msg=name) as cm:
                self.compile(rp, name)
            self.assertEqual(cm.exception.code, "OPS_TERRAIN_REFUSED", name)

    def test_f4_survey_keeps_the_part_outside_the_region_and_unlocated_structures_are_counted(self):
        from compiler.real import sources, sources_no
        region = self.osm_region("o3e_toy_edge", [({"highway": "residential", "bridge": "yes"}, [(250, 150), (400, 150)])])
        inp = sources.open_input("osm", region["inputs"]["osm"], self.root)
        geoms, unlocated = sources_no.structure_survey(inp, 6347)
        self.assertEqual(unlocated, 0)
        self.assertTrue(any(g.bounds[2] > X0 / 1000 + 350 for g in geoms))      # unclipped: reaches 100 m beyond the 300 m box
        _, un = sources_no.structure_survey(type("I", (), {"path": self.root / "toy" / "o3e_toy_edge" / "overpass.json"})(), 6347)
        self.assertEqual(un, 0)

    def test_f4_stroke_whose_clearance_leaves_the_surveyed_box_is_refused(self):
        # the acquisition record declares a box 100 m inside the region on every side: coverage is DERIVED from it, not assumed from the region
        import pyproj
        to_ll = pyproj.Transformer.from_crs("EPSG:6347", "EPSG:4326", always_xy=True)
        w, s_ = to_ll.transform(toy.X0 + 100, toy.Y0 + 100)
        e, n = to_ll.transform(toy.X0 + 200, toy.Y0 + 200)
        bb = f"({s_:.6f},{w:.6f},{n:.6f},{e:.6f})"
        q = f"POST https://overpass-api.de/api/interpreter data=[out:json][timeout:25];(node{bb};way{bb};relation{bb};);out body geom;"
        region = self.osm_region("o3e_toy_smallbox", [], query=[q])
        near_edge = stroke(path=[[X0 + 150000, Y0 + 150000]], radius_mm=40000)       # inside the region AND the box, but clearance + margin leave the box
        rp = self.pin("edge", [near_edge], region=region)
        with self.assertRaises(S.OpsError) as cm:
            self.compile(rp, "edge")
        self.assertEqual(cm.exception.code, "OPS_TERRAIN_REFUSED")
        self.assertIn("survey", str(cm.exception))

    def deny_root(self, discs, name="denyroot"):
        root = self.root / name
        if root.exists():
            shutil.rmtree(root)
        shutil.copytree(self.root / "toy", root / "toy")
        (root / "private").mkdir()
        p = root / "private" / "denylist.json"
        p.write_text(json.dumps({"crs_epsg": 6347, "feature_keys": [], "discs": discs, "polygons_wkt": []}, sort_keys=True))
        Path(str(p) + ".sha256").write_text(hashlib.sha256(p.read_bytes()).hexdigest())
        return root

    def test_f4_private_zone_refuses_in_the_compile_with_the_generic_text(self):
        from compiler.real import pipeline_real as PR
        root = self.deny_root([{"e": X0 / 1000 + 250.0 + 30.0, "n": Y0 / 1000 + 150.0, "r_mm": 10000}])
        rp = self.pin("priv", [fstroke()])
        shutil.copy(rp, root / "priv.region.json")
        for n in ("priv.ops.jsonl", "priv.ops.jsonl.provenance.json"):
            shutil.copy(self.root / n, root / n)
        with self.assertRaises(S.OpsError) as cm:
            PR.compile_region(root / "priv.region.json", root / "out", root)
        self.assertEqual(cm.exception.code, "OPS_TERRAIN_REFUSED")
        self.assertEqual(str(cm.exception.problems[0]["message"]), SC.GENERIC_REFUSAL)
        txt = json.dumps(cm.exception.problems) + str(cm.exception)
        self.assertNotIn("denylist", txt)
        self.assertNotIn(str(int(X0 / 1000 + 210)), txt)
        far = self.deny_root([{"e": X0 / 1000 + 150.0 + 260.0, "n": Y0 / 1000 + 150.0, "r_mm": 10000}], "denyroot2")      # clear: no refusal
        shutil.copy(rp, far / "priv.region.json")
        for n in ("priv.ops.jsonl", "priv.ops.jsonl.provenance.json"):
            shutil.copy(self.root / n, far / n)
        PR.compile_region(far / "priv.region.json", far / "out", far)

    def test_f4_private_zone_refuses_in_region_validation(self):
        from compiler.ops import check_region
        root = self.deny_root([{"e": X0 / 1000 + 250.0 + 30.0, "n": Y0 / 1000 + 150.0, "r_mm": 10000}], "denyroot3")
        rp = self.pin("privchk", [fstroke()])
        region = json.loads(rp.read_text())
        raw = (self.root / "privchk.ops.jsonl").read_bytes()
        shutil.copy(self.root / "privchk.ops.jsonl", root / "privchk.ops.jsonl")
        shutil.copy(self.root / "privchk.ops.jsonl.provenance.json", root / "privchk.ops.jsonl.provenance.json")
        with self.assertRaises(S.OpsError) as cm:
            check_region.run(S.parse(raw), raw, region, root)
        self.assertEqual(cm.exception.code, "OPS_TERRAIN_REFUSED")
        self.assertEqual(cm.exception.problems[0]["message"], SC.GENERIC_REFUSAL)

    def test_f4_editor_layer_check_denies_a_sculpt_stroke_near_a_zone(self):
        from compiler.ops.ui import privacy
        win = copy.deepcopy(self.region)
        x1 = win["bbox_mm"][2]
        root = self.deny_root([{"e": x1 / 1000 + 150.0, "n": Y0 / 1000 + 150.0, "r_mm": 10000}], "denyroot4")
        deny = privacy.Denylist.load(root / "private" / "denylist.json", 6347)
        seal = privacy.Seal(win, self.region_path.read_bytes(), root, deny)
        hdr = {"schema": S.OPS_SCHEMA, "schema_version": 2, "layer": "t1", "region": "o3e_toy", "coords": "region_mm",
               "created": "2026-12-13", "terms": S.TERMS_REF, "authors": ["tester"]}
        ok = stroke(path=[[X0 + 150000, Y0 + 150000]], radius_mm=20000)
        seal.check_layer(hdr, [ok])                                              # far from the zone: allowed
        edge = stroke(path=[[x1 - 5000, Y0 + 150000]], radius_mm=100000)         # box reaches ~99 m beyond the window edge: 37 m from the zone
        with self.assertRaises(privacy.PrivacyError) as cm:
            seal.check_layer(hdr, [edge])
        self.assertEqual(str(cm.exception), privacy.GENERIC_REFUSAL)
        bad = stroke(mode=["x"])
        with self.assertRaises(privacy.PrivacyError):
            seal.check_layer(hdr, [bad])

    def test_f4_private_box_is_rounded_outward_and_contains_the_support(self):
        op = stroke(path=[[1001, 2003], [50007, 2003]], radius_mm=12345)
        x0, y0, x1, y1 = SC.private_box_mm(op, 2000, 4500)
        m = SC.margin_mm_up(2000, 4500)
        self.assertEqual((x0, y0, x1, y1), (1001 - 12345 - m, 2003 - 12345 - m, 50007 + 12345 + m, 2003 + 12345 + m))
        self.assertGreaterEqual(m / 1000.0, SC.locality_margin_m(2000, 4500))

    # ============================================================ finding 5: numeric exactness, bounds, budgets ==================
    def test_f5_mode_type_guard(self):
        for bad in (["offset"], {"a": 1}, 7, None):
            self.assertIn("OPS_BAD_VALUE", codes([stroke(mode=bad)]), repr(bad))

    def test_f5_numeric_bounds(self):
        self.assertIn("OPS_BAD_VALUE", codes([stroke(path=[[0, 0], [1 << 40, 0]])], bbox=False))
        self.assertIn("OPS_BAD_VALUE", codes([stroke(path=[[0, 0], [SC.MAX_EXTENT_MM + 1, 0]])], bbox=False))

    @staticmethod
    def exact_dist_um(px, py, a, b):
        import math
        (ax, ay), (bx, by) = a, b
        vx, vy = bx - ax, by - ay
        den = vx * vx + vy * vy
        def isq(n, d):
            return math.isqrt((n * 10 ** 6) // d)
        if den == 0:
            return isq((px - ax) ** 2 + (py - ay) ** 2, 1)
        num = (px - ax) * vx + (py - ay) * vy
        if num <= 0:
            return isq((px - ax) ** 2 + (py - ay) ** 2, 1)
        if num >= den:
            return isq((px - bx) ** 2 + (py - by) ** 2, 1)
        cross = (px - ax) * vy - (py - ay) * vx
        return isq(cross * cross, den)

    def test_f5_distance_is_the_exact_integer_floor(self):
        rng = np.random.default_rng(3)
        for path in ([[1000, 1000], [30001, 7777]], [[0, 0], [30000, 0]], [[5, 5], [5, 40001]], [[0, 0], [3000, 4000]], [[7, 9]]):
            X = rng.integers(-5000, 40000, (60, 60)).astype(np.int64) * 1
            Y = rng.integers(-5000, 40000, (60, 60)).astype(np.int64)
            X[:5], Y[:5] = (X[:5] // 2000) * 2000, (Y[:5] // 2000) * 2000                  # lattice nodes: many exactly-integer distances
            d = SC._distance_um(X, Y, path)
            a, b = path[0], path[-1]
            ref = np.array([[self.exact_dist_um(int(x), int(y), a, b) for x, y in zip(rx, ry)] for rx, ry in zip(X, Y)], np.int64)
            self.assertTrue(np.array_equal(d, ref), path)

    def test_f5_ramp_height_is_the_exact_rounding(self):
        num = np.array([[0, 1, 2999999999, 3000000000, 1500000000]], np.int64)
        den = np.full_like(num, 3000000000)
        got = SC._fdiv_round(-7, num, den)
        ref = [(2 * -7 * int(n) + int(d)) // (2 * int(d)) for n, d in zip(num[0], den[0])]
        self.assertEqual(got[0].tolist(), ref)

    def test_f5_budgets_are_checked_before_any_array_exists(self):
        ops = [stroke("t%04d" % i, path=[[X0 + 150000, Y0 + 150000]], radius_mm=100000) for i in range(2000)]
        orig = np.zeros
        calls = []
        np.zeros = lambda *a, **k: (calls.append(a), orig(*a, **k))[1]
        try:
            with self.assertRaises(ValueError) as cm:
                SC.plan_windows(ops, X0, Y0, 2000, 151, 151)
        finally:
            np.zeros = orig
        self.assertIn("BUDGET", str(cm.exception))
        self.assertEqual(calls, [])
        with self.assertRaises(ValueError) as cm:
            SC.plan_windows([stroke()], 0, 0, 2000, 40000, 40000)
        self.assertIn("grid", str(cm.exception))

    def test_f5_aggregate_budget_is_a_plan_refusal_not_a_per_stroke_dry_run(self):
        from compiler.ops import merge
        src = inspect.getsource(merge.Ctx.apply_terrain)
        self.assertNotIn("np.zeros", src)
        self.assertNotIn("SC.evaluate", src)

    def test_f5_smoothing_works_on_the_window_plus_halo_not_the_grid(self):
        n = 1001
        z = 10.0 + 0.001 * np.arange(n)[None, :] + np.random.default_rng(1).normal(0, 0.05, (n, n))
        sizes = []
        real = np.rint
        np.rint = lambda a, *k, **kw: (sizes.append(np.asarray(a).size), real(a, *k, **kw))[1]
        try:
            op = stroke(mode="smooth", passes=4, path=[[X0 + 500000, Y0 + 500000]], radius_mm=20000, hardness_permille=500)
            op.pop("dz_mm")
            d, st = SC.evaluate([op], z, X0, Y0, 2000)
        finally:
            np.rint = real
        self.assertLess(max(sizes), 0.02 * n * n)
        # equals the full-grid Jacobi reference built from the same weights
        zmm = np.rint(z * 1000).astype(np.int64)
        ref = np.zeros_like(zmm)
        pl = SC.plan_windows([op], X0, Y0, 2000, n, n)[0]
        _, i0, i1, j0, j1, passes = pl
        X = (X0 + np.arange(i0, i1 + 1) * 2000)[None, :] + np.zeros((j1 - j0 + 1, 1), np.int64)
        Y = (Y0 + np.arange(j0, j1 + 1) * 2000)[:, None] + np.zeros((1, i1 - i0 + 1), np.int64)
        w = SC._weight_ppm(SC._distance_um(X, Y, op["path"]), 20000, 500)
        for _ in range(passes):
            cur = zmm + ref
            s9 = sum(cur[j0 + dj:j1 + 1 + dj, i0 + di:i1 + 1 + di] for dj in (-1, 0, 1) for di in (-1, 0, 1))
            ref[j0:j1 + 1, i0:i1 + 1] += (((s9 // 9) - cur[j0:j1 + 1, i0:i1 + 1]) * w) // 1_000_000
        self.assertTrue(np.array_equal(d, ref))

    # ============================================================ finding 6: reach from the pinned params, conservative boundary ===
    def test_f6_margin_comes_from_the_compiles_pinned_params(self):
        """the producer's declared region uses the compile's pinned params (cell, kerb reach), never a caller-supplied reach; the verifier recomputes the same"""
        from compiler.coordinates import LocalFrame
        from compiler.verify import ceilings as CE, release as R
        raw = (self.root / "bump.ops.jsonl").read_bytes() if (self.root / "bump.ops.jsonl").exists() else (self.b1(), (self.root / "bump.ops.jsonl").read_bytes())[1]
        r1 = R.load_release(self.b1())
        frame, conv = LocalFrame.from_record(r1.frame_record), self.conv()
        plain = self.region["params"]
        kerbs = dict(plain, kerbs_osm=True, kerb_band_mm=2500, kerb_blend_mm=2000)
        area = lambda P: list(e for e in SC.SculptProducer().declare(raw, {"conv": conv, "frame": frame}, P).entries if e.law == "L-ZONLY")[0].params["region_mm"]
        import shapely
        a_plain, a_kerb = (shapely.polygons(np.asarray(area(P), float) / 1000.0).area for P in (plain, kerbs))
        self.assertGreater(a_kerb, a_plain)
        want = shapely.union_all([SC.support_local(conv, frame, SC.support_polygon([fstroke()]), SC.locality_margin_m(int(P["drape_cell_mm"]), T.sculpt_reach_mm(P)))
                                  for P in (kerbs,)])
        self.assertAlmostEqual(a_kerb, want.area, delta=0.02 * want.length + 1.0)
        self.assertAlmostEqual(SC.locality_margin_m(int(kerbs["drape_cell_mm"]), T.sculpt_reach_mm(kerbs)), 2 * 2 ** 0.5 + 1 + 4.5)
        self.assertTrue(CE.sculpt_region(raw, r1).covers(shapely.polygons(np.asarray(area(plain), float) / 1000.0)))

    def test_f6_allowed_set_boundary_is_conservative(self):
        import shapely
        rel = Loc(self.b0())
        ctr = self.centre_local(rel, 250.0, 130.0)
        sup = SC.support_local(self.conv(), rel.frame, SC.support_polygon([fstroke()]), 3.83)
        r_ok, r_edge = 15.0 + 3.83 - 0.5, 15.0 + 3.83
        for ang in (0.0, 0.7, 1.6, 3.1, 4.5):
            p_in = ctr + r_ok * np.array([np.cos(ang), np.sin(ang)])
            p_on = ctr + r_edge * np.array([np.cos(ang), np.sin(ang)])
            self.assertTrue(shapely.contains_xy(sup, *p_in), ang)
            self.assertFalse(shapely.contains_xy(sup, *p_on), ang)                                    # ON the boundary: refused

    def test_f6_circumscribed_refusal_zone_contains_the_true_capsule(self):
        import shapely
        s = stroke(path=[[0, 0], [30000, 10000]], radius_mm=100000)
        outer, inner = SC.support_polygon([s], outer=True), SC.support_polygon([s])
        true = shapely.LineString([(0, 0), (30, 10)]).buffer(100.0, quad_segs=256)
        self.assertTrue(outer.contains(true))
        self.assertTrue(true.contains(inner))

    # ============================================================ finding 7: the tests themselves ============================
    def test_f7_dem_and_inputs_untouched_by_a_fresh_sculpt_compile(self):
        dem = self.root / "toy/o3e_toy/dem.tif"
        osm = self.root / "toy/o3e_toy/overpass.json"
        before = [hashlib.sha256(p.read_bytes()).hexdigest() for p in (dem, osm)]
        rp = self.pin("fresh", [fstroke()])
        self.assertFalse((self.root / "out_fresh").exists())                      # the compile below is a FRESH one, inside the bracket
        r = self.compile(rp, "fresh")
        self.assertGreater(r["executed"], 0)
        self.assertEqual(before, [hashlib.sha256(p.read_bytes()).hexdigest() for p in (dem, osm)])

    def test_f7_there_is_one_verdict_and_it_is_the_gate_on_the_staged_products(self):
        """VERIFY-7: the verifier is THE verdict. The old differ (release_diff), the scene-level twin and sculpt.locality_violations are gone"""
        from compiler.ops import merge, sculpt
        self.assertFalse(hasattr(merge.Ctx, "_collect_sculpt"))
        self.assertFalse((Path(sculpt.__file__).parent / "release_diff.py").exists())
        self.assertFalse(hasattr(sculpt, "locality_violations") or hasattr(sculpt, "FeatureDelta"))
        from compiler.real import pipeline_real as PR
        self.assertIn("_sculpt_gate", inspect.getsource(PR.compile_region))
        self.assertIn("_sculpt_private_gate", inspect.getsource(PR.compile_region))
        self.assertIn("vcompare.verify(", inspect.getsource(PR._sculpt_gate))
        self.assertIn("make_block", inspect.getsource(PR._sculpt_gate))

    # ============================================================ VERIFY-7 (V5): the verifier is the gate inside compile_region ===
    def test_v5_the_verification_block_is_published_with_the_release(self):
        """the ACCEPT block is part of the committed manifest (one commit); an offline recheck against the gate's own baseline recomputes it"""
        import glob
        from compiler.coordinates import LocalFrame
        from compiler.real import geodesy
        from compiler.verify import record as REC
        b1 = self.b1()
        m = json.loads((b1 / "manifest.json").read_bytes())
        blk = m["verification"]
        self.assertEqual((blk["schema"], blk["status"]), ("o3e.verification/1", "ACCEPT"))
        REC.check_block(blk)
        base = glob.glob(str(self.root / "out_b1.verify" / "baseline" / "*" / "out" / "releases" / "*"))
        self.assertEqual(len(base), 1)
        raw = (self.root / "bump.ops.jsonl").read_bytes()
        delta = SC.SculptProducer().declare(raw, {"conv": geodesy.converter_for_region(m["config"]), "frame": LocalFrame.from_record(m["frame"]["record"])},
                                            m["config"]["params"])
        rc = REC.recheck(b1, base[0], delta, layer_ops=raw)
        self.assertEqual(rc.status, "OK", rc.detail)
        self.assertEqual(blk["delta_digest"], delta.digest())

    def test_v5_flags_off_compile_has_no_verification_and_no_workspace(self):
        b0 = self.b0()
        self.assertNotIn("verification", json.loads((b0 / "manifest.json").read_bytes()))
        self.assertFalse((self.root / "out_b0.verify").exists())                 # the verifier costs nothing for a layer without sculpt ops

    def test_v5_a_layer_without_sculpt_strokes_does_not_run_the_verifier(self):
        from compiler.ops import api, cli
        base = copy.deepcopy(self.region)
        lay = self.root / "noteonly.ops.jsonl"
        if lay.exists():
            lay.unlink()
        api.new_layer(lay, "noteonly", base["name"], "2026-12-13", ["tester"])
        api.append_ops(lay, [dict(A, id="n0001", op="note", text="inert")], None, None, base)
        new, side, _ = cli.pin_region(base, lay, self.root)
        Path(str(lay) + ".provenance.json").write_text(json.dumps(side, sort_keys=True))
        rp = self.root / "noteonly.region.json"
        rp.write_text(json.dumps(new, sort_keys=True))
        self.compile(rp, "noteonly")
        self.assertFalse((self.root / "out_noteonly.verify").exists())
        self.assertNotIn("verification", json.loads((self.rel("noteonly") / "manifest.json").read_bytes()))

    def test_v5_a_stale_baseline_workspace_is_never_used(self):
        """the baseline workspace is keyed by the digest of (baseline region, recipe, namespace): another namespace builds its own, the stored one is untouched"""
        import glob
        self.b1()
        before = sorted(glob.glob(str(self.root / "out_b1.verify" / "baseline" / "*")))
        from compiler.verify import recipe as RP
        self.assertEqual(len(before), 1)
        key = Path(before[0]).name
        base = RP.baseline_region(json.loads((self.root / "bump.region.json").read_text()))
        self.assertNotEqual(key, canon.hex_of(canon.digest_obj({"region": base, "recipe": RP.digest(), "namespace": "other"}))[:32])

    # ============================================================ TERRAIN-5: exact scope =========================================
    def pair_copies(self, name):
        """copies of the baseline AND the sculpted release: a mutation applied to BOTH is invisible to the diff (equal bytes) and can only be
        caught by a strict decoder / reconciliation rule: this is what the TERRAIN-4 review items 3 need (the old decoder accepted all of them)"""
        d0, d1 = self.root / f"p0_{name}", self.root / f"p1_{name}"
        for d, src in ((d0, self.b0()), (d1, self.b1())):
            if d.exists():
                shutil.rmtree(d)
            shutil.copytree(src, d)
        return d0, d1

    def judge_pair(self, d0, d1):
        return run_verify(d0, d1, self.root)

    def test_t5_pair_control_passes(self):
        d0, d1 = self.pair_copies("control")
        res = self.judge_pair(d0, d1)
        self.assertTrue(res["ok"], res["violations"])

    def test_t5_glb_bytestride_on_a_building_position_view_is_refused(self):
        a = Loc(self.b0())
        key = self.far_key(a, "building")
        d0, d1 = self.pair_copies("stride")

        def edit(j):
            n = self.node_of(j, key)
            acc = j["accessors"][j["meshes"][n["mesh"]]["primitives"][0]["attributes"]["POSITION"]]
            j["bufferViews"][acc["bufferView"]]["byteStride"] = 12
        for d in (d0, d1):
            self.glb_edit(d / "visual.glb", edit)
        res = self.judge_pair(d0, d1)
        self.assertFalse(res["ok"])
        self.assertEqual(res["status"], "REFUSE")                       # a strict decoder refuses a structure it does not model (the same bytes in BOTH releases)
        self.assertTrue(res["violations"])

    def test_t5_glb_feature_id_is_reconciled_with_arrow(self):
        a = Loc(self.b0())
        key = self.far_key(a, "building")
        d0, d1 = self.pair_copies("fid")

        def edit(j):
            ex = self.node_of(j, key)["extras"]
            ex["feature_id"] = ex["feature_id"][:-1] + ("0" if ex["feature_id"][-1] != "0" else "1")
        for d in (d0, d1):
            self.glb_edit(d / "visual.glb", edit)
        res = self.judge_pair(d0, d1)
        self.assertFalse(res["ok"])
        self.assertTrue(res["violations"])

    def test_t5_instance_row_must_match_its_feature_asset(self):
        d0, d1 = self.pair_copies("asset")

        def bad(t):
            import pyarrow as pa
            i = t.schema.get_field_index("asset_id")
            ids = t.column(i).to_pylist()
            alt = next(x for x in json.loads(t.schema.metadata[b"o3e.assets"]) if x["asset_id"] != ids[0])["asset_id"]
            ids[0] = alt
            return t.set_column(i, t.schema.field(i), pa.array(ids, t.schema.field(i).type))
        for d in (d0, d1):
            self.instances_edit(d / "instances.arrow", bad)
        res = self.judge_pair(d0, d1)
        self.assertFalse(res["ok"])
        self.assertTrue(res["violations"])

    def test_t5_instance_rows_are_exactly_the_asset_features(self):
        d0, d1 = self.pair_copies("rows")

        def drop(t):
            return t.slice(0, t.num_rows - 1)
        for d in (d0, d1):
            self.instances_edit(d / "instances.arrow", drop)
        self.assertFalse(self.judge_pair(d0, d1)["ok"])

    def corner_release(self):
        if "corner" not in self.cache:
            s = fstroke(path=[[X0 + 200000, Y0 + 100000]], radius_mm=15000)
            self.compile(self.pin("corner5", [s]), "corner5")
            self.cache["corner"] = (self.rel("corner5"), s)
        return self.cache["corner"]

    def test_t5_glb_only_seam_crack_is_detected_on_real_bytes(self):
        """a GLB-only change of ONE moved vertex of a tile seam (the Arrow and the collision untouched): the verifier's cross-product check must refuse"""
        rel1, s = self.corner_release()
        a, b = Loc(self.b0()), Loc(rel1)
        res0 = run_verify(self.b0(), rel1, self.root)
        self.assertTrue(res0["ok"], res0["violations"])
        pick = None
        terr = sorted(k for k in a.feats if k[0] == "terrain")
        for k0 in terr:
            qa, qb = a.feats[k0]["q"], b.feats[k0]["q"]
            others = np.concatenate([a.feats[k]["q"] for k in terr if k != k0])
            for i in np.flatnonzero((qa != qb).any(axis=1)):
                if (others == qa[i]).all(axis=1).any():                      # a moved vertex that another tile shares in the baseline: a SEAM vertex
                    pick = (k0, int(i))
                    break
            if pick:
                break
        self.assertIsNotNone(pick, "no moved coincident seam vertex in the corner release")
        dst = self.root / "mut_glbseam"
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(rel1, dst)
        key, vi = pick

        def blob(j, bl):
            n = self.node_of(j, key)
            acc = j["accessors"][j["meshes"][n["mesh"]]["primitives"][0]["attributes"]["POSITION"]]
            o = j["bufferViews"][acc["bufferView"]].get("byteOffset", 0) + acc.get("byteOffset", 0) + vi * 12 + 4
            struct.pack_into("<f", bl, o, struct.unpack_from("<f", bl, o)[0] + 0.02)
        self.glb_edit(dst / "visual.glb", None, blob)
        res = run_verify(self.b0(), dst, self.root)
        self.assertFalse(res["ok"])
        self.assertIn("CROSS_PRODUCT", {x["code"] for x in res["violations"]})
        self.assertIn("LAW_SEAM", {x["code"] for x in res["violations"]})                          # the crack itself (coincident in the baseline, apart now)
        self.assertTrue(all(x["message"].startswith("visual.glb") for x in res["violations"]))     # the Arrow is untouched: only the GLB disagrees

    # RETIRED (VERIFY-7): test_t5_collision_only_seam_crack_is_detected (synthetic RD.seam_violations) -> test_verify_v7.V7.test_m2_collision_only_z_change_on_a_moved_vertex
    #                     (a collision-only change of a moved vertex) and V7.test_seam_opened_by_a_moved_vertex_is_rejected (the coincidence group, every product)
    # RETIRED (VERIFY-7): test_t5_metadata_whitelist_bounds (unit test of RD.metadata_violations) -> test_verify_v7.V7.test_t5_attribute_bounds_share_max_no_vertex_and_attribute_set

    def test_t5_undeclared_attribute_on_a_moved_ground_feature_is_refused(self):
        """an attribute the producer does not declare height-derived, changed consistently in the features table of a moved tile: LAW_FIELD"""
        res = run_verify(self.b0(), self.b1(), self.root)
        self.assertTrue(res["ok"], res["violations"])                                   # control: unmutated passes
        self.assertNotIn("material", T.HEIGHT_DERIVED)
        dst = self.copy_b1("attrride")
        a = Loc(self.b0())
        key = self.changed_tile(a)
        fid = a.feats[key]["id"]

        def edit(fs, fa):
            for f in fs:
                if f["feature_id"] == fid:
                    attrs = [list(x) for x in f["attributes"]]
                    k = next(i for i, x in enumerate(attrs) if x[0] == "material")
                    attrs[k][1] = "water" if attrs[k][1] != "water" else "grass"
                    f["attributes"] = [tuple(x) for x in attrs]
            return fs
        self.rewrite_features(dst / "features.arrow", edit)
        res = self.judge(dst)
        self.assertFalse(res["ok"])
        self.assertIn(("LAW_FIELD", True), {(x["code"], "attr:material" in x["message"]) for x in res["violations"]})

    def test_t5_a_building_that_would_change_is_refused_with_no_distance_policy(self):
        """a stroke on the building row: the compile is refused by the gate (buildings read the ground under them); the old policy accepted it"""
        s = fstroke(path=[[X0 + 60000, Y0 + 107000]], radius_mm=12000)
        rp = self.pin("onbuilding", [s])
        with self.assertRaises(S.OpsError) as cm:
            self.compile(rp, "onbuilding")
        self.assertEqual(cm.exception.code, "OPS_TERRAIN_NEIGHBOUR_CHANGED")
        probs = cm.exception.problems
        self.assertTrue(any("building" in x["message"] and x["code"] in ("LAW_FIELD", "UNCOVERED_CHANGE", "LAW_XY") for x in probs), probs[:3])       # VERIFY-7: the verifier's codes
        self.assertIsNone(workspace.read_current(self.root / "out_onbuilding"))

    def test_t5_line_um_is_exact_for_the_reported_probe_and_random_large_values(self):
        import math
        shape = (1,)
        cross = np.array([291552141710404], np.int64)
        got = int(SC._line_um(cross, 291552141710404, shape)[0])
        exact = math.isqrt((291552141710404 ** 2 * 1_000_000) // 291552141710404)
        self.assertEqual(exact, 17074898000)
        self.assertEqual(got, exact)
        rng = np.random.default_rng(5)
        for _ in range(300):
            den = int(rng.integers(1, 1 << 52))
            cr = int(rng.integers(0, 1 << 52))
            g = int(SC._line_um(np.array([cr], np.int64), den, shape)[0])
            self.assertEqual(g, math.isqrt((cr * cr * 1_000_000) // den), (cr, den))
        # perfect squares: cross = k * sqrt(den) exactly
        for r in (3, 12345, 9_999_999, 94_906_265):
            self.assertEqual(int(SC._line_um(np.array([r * 7], np.int64), 49, shape)[0]), r * 1000)

    def test_t5_isqrt_and_ramp_division_exact_on_large_values(self):
        import math
        rng = np.random.default_rng(6)
        for _ in range(200):
            n = int(rng.integers(1, 1 << 52)); d = int(rng.integers(1, 1 << 20))
            g = int(SC._isqrt_um(np.array([n], np.int64), np.array([d], np.int64))[0])
            self.assertEqual(g, math.isqrt(n * 1_000_000 // d), (n, d))
            c = int(rng.integers(1, 1 << 52)); b = int(rng.integers(0, c + 1)); a = int(rng.integers(0, 1 << 23))
            r = int(SC._fdiv_round(a, np.array([b], np.int64), np.array([c], np.int64))[0])
            self.assertEqual(r, (2 * a * b + c) // (2 * c), (a, b, c))

    def test_t5_the_baseline_scene_is_not_built_before_the_cheap_planner_checks(self):
        from compiler.real import scene_osm
        calls = []
        real = scene_osm.OsmSceneBuilder.build_ground

        def count(self):
            calls.append(1)
            return real(self)
        old = SC.MAX_TOUCHED_NODES
        scene_osm.OsmSceneBuilder.build_ground = count
        SC.MAX_TOUCHED_NODES = 10
        try:
            rp = self.pin("overcap", [fstroke()])
            with self.assertRaises(S.OpsError) as cm:
                self.compile(rp, "overcap")
        finally:
            SC.MAX_TOUCHED_NODES = old
            scene_osm.OsmSceneBuilder.build_ground = real
        self.assertEqual(cm.exception.code, "OPS_BAD_VALUE")
        self.assertEqual(calls, [], "a scene (baseline or sculpted) was built before the budget refusal")

    def test_t5_private_zone_is_checked_on_a_warm_scene_cache(self):
        from compiler.real import pipeline_real as PR
        from compiler.ops import merge
        root = self.deny_root([{"e": X0 / 1000 + 250.0 + 30.0, "n": Y0 / 1000 + 150.0, "r_mm": 10000}], "denywarm")
        den = root / "private" / "denylist.json"
        side = Path(str(den) + ".sha256")
        hold = root / "held"
        hold.mkdir()
        shutil.move(str(den), hold / "denylist.json")
        shutil.move(str(side), hold / "denylist.json.sha256")
        rp = self.pin("warm", [fstroke()])
        shutil.copy(rp, root / "warm.region.json")
        for n in ("warm.ops.jsonl", "warm.ops.jsonl.provenance.json"):
            shutil.copy(self.root / n, root / n)
        r1 = PR.compile_region(root / "warm.region.json", root / "out", root)              # no zone: compiles, the scene is now in the cache
        self.assertTrue(r1["release"])
        shutil.move(str(hold / "denylist.json"), den)
        shutil.move(str(hold / "denylist.json.sha256"), side)
        calls = []
        real = merge.Ctx.apply_terrain
        merge.Ctx.apply_terrain = lambda self, *a, **k: (calls.append(1), real(self, *a, **k))[1]
        try:
            with self.assertRaises(S.OpsError) as cm:
                PR.compile_region(root / "warm.region.json", root / "out", root)
        finally:
            merge.Ctx.apply_terrain = real
        self.assertEqual(calls, [], "the scene was rebuilt: this does not exercise the warm cache")
        self.assertEqual(cm.exception.code, "OPS_TERRAIN_REFUSED")
        self.assertEqual(cm.exception.problems[0]["message"] if cm.exception.problems else str(cm.exception).split(": ", 1)[1].split(" (op")[0],
                         SC.GENERIC_REFUSAL)

    def test_t5_a_failed_gate_leaves_an_existing_current_untouched(self):
        from compiler.real import products_real as PRR
        tag = "keepcur"
        out = self.root / f"out_{tag}"
        if out.exists():
            shutil.rmtree(out)
        self.compile(self.region_path, tag)                                              # layer-free release first: CURRENT exists
        cur = workspace.read_current(out)
        self.assertIsNotNone(cur)

        def snap():
            h = hashlib.sha256()
            for p in sorted((out / "releases").rglob("*")):
                if p.is_file():
                    h.update(str(p.relative_to(out)).encode() + p.read_bytes())
            cf = out / "CURRENT"
            return repr(workspace.read_current(out)), h.hexdigest(), cf.read_bytes() if cf.exists() else b""
        before = snap()
        real = PRR.collision_o3col
        calls = []

        def evil(features, frame):
            raw = bytearray(real(features, frame))
            calls.append(1)
            if len(calls) > 1:
                return bytes(raw)
            c = pf.read_o3col(bytes(raw))
            hl = struct.unpack_from("<I", raw, 8)[0]
            fid = next(f["feature_id"] for f in features if f["external_keys"] and f["external_keys"][0][1] == "way/105")
            i = [s["feature_id"] for s in c["header"]["surfaces"]].index(fid)
            v = int(c["T"][c["S"] == i][0, 0])
            struct.pack_into("<i", raw, 12 + hl + v * 12 + 8, struct.unpack_from("<i", raw, 12 + hl + v * 12 + 8)[0] + 1)
            return bytes(raw)
        PRR.collision_o3col = evil
        try:
            from compiler.real import pipeline_real as PR
            with self.assertRaises(S.OpsError) as cm:
                PR.compile_region(self.pin("keepcur", [fstroke()]), out, self.root)
        finally:
            PRR.collision_o3col = real
        self.assertEqual(cm.exception.code, "OPS_TERRAIN_NEIGHBOUR_CHANGED")
        self.assertEqual(snap(), before)

class MechanismOffGate(unittest.TestCase):
    """S2 for the compile wiring (VERIFY-7 Part B): with the gate switched off (the verifier never consulted) or the block not published, the detectors FAIL"""
    DETECTORS = {
        "gate.verifier_is_consulted": ["test_f1_a_failed_verdict_prevents_current_from_advancing", "test_t5_a_building_that_would_change_is_refused_with_no_distance_policy"],
        "gate.block_is_published": ["test_v5_the_verification_block_is_published_with_the_release"],
    }

    @classmethod
    def setUpClass(cls):
        Toy3.setUpClass()

    @classmethod
    def tearDownClass(cls):
        Toy3.tearDownClass()

    def run_detector(self, name):
        res = unittest.TestResult()
        Toy3(name).run(res)
        return res.wasSuccessful()

    def test_detectors_pass_with_the_gate_on(self):
        for mech, names in self.DETECTORS.items():
            for n in names:
                self.assertTrue(self.run_detector(n), (mech, n))

    def test_each_mechanism_off_is_noticed(self):
        from unittest import mock
        from compiler.real import pipeline_real as PR
        patches = {"gate.verifier_is_consulted": lambda: mock.patch.object(PR, "_sculpt_gate", lambda *a, **k: {"schema": "o3e.verification/1"}),
                   "gate.block_is_published": lambda: mock.patch.object(PR, "_sculpt_gate", lambda *a, **k: None)}
        silent = []
        for mech, names in self.DETECTORS.items():
            Toy3.tearDownClass()                                                # a FRESH root: a cached or committed b1 would hide the patched compile
            Toy3.setUpClass()
            with patches[mech]():
                if all(self.run_detector(n) for n in names):
                    silent.append(mech)
        Toy3.tearDownClass()
        Toy3.setUpClass()
        self.assertEqual(silent, [])


if __name__ == "__main__":
    unittest.main()
