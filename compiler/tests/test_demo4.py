"""DEMO-4: Rotterdam textured meshes placed in a release frame (compiler/adapters/beamng/appearance_rdam.py).

Synthetic fixtures only (no Rotterdam data). Greenfield code, so the tests show that each check DETECTS a deliberately
wrong input: a missing y-up step, a horizontal datum offset, NAP heights stored as ellipsoidal heights, a building
shifted / raised / topped by a tower / untextured, and a UV that would point at the wrong texels.
"""
import importlib.util
import io
import json
import os
import struct
import tempfile
import unittest
from pathlib import Path

import numpy as np

from compiler import canon
from compiler import product_formats as pf
from compiler.coordinates import frame_from_geodetic

REPO = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("appearance_rdam",
                                               REPO / "compiler/adapters/beamng/appearance_rdam.py")
AR = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(AR)

FRAME = frame_from_geodetic(51.9081, 4.4833, 43.609)
DATUM = np.array([0.30, -0.20, -43.60])          # their offset vs ours, the synthetic "datum error"
COLOURS = [(220, 30, 30), (30, 200, 40), (30, 60, 220), (230, 220, 40)]
YUP = np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]])   # 3D Tiles 1.0 y-up -> z-up, independent of the module
TMP_ROOT = os.environ.get("O3E_TEST_TMP") or None


# ---- synthetic geometry ---------------------------------------------------------------------------------------------
def box(x0, y0, w, d, z0, z1):
    """Closed box without floor: 8 vertices, 4 walls + flat roof, outward CCW."""
    v = np.array([[x0, y0, z0], [x0 + w, y0, z0], [x0 + w, y0 + d, z0], [x0, y0 + d, z0],
                  [x0, y0, z1], [x0 + w, y0, z1], [x0 + w, y0 + d, z1], [x0, y0 + d, z1]], np.float64)
    t = np.array([[0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7],
                  [4, 5, 6], [4, 6, 7]], np.int64)
    return v, t


def merge(*meshes):
    vs, ts, base = [], [], 0
    for v, t in meshes:
        vs.append(v)
        ts.append(t + base)
        base += len(v)
    return np.concatenate(vs), np.concatenate(ts)


def local_to_ecef_m(local):
    o = np.array(FRAME.origin_q, np.float64) * 2.0 ** -17
    return o + np.asarray(local, np.float64) @ FRAME.basis


def jpeg_quadrants(n=256):
    from PIL import Image
    im = Image.new("RGB", (n, n))
    h = n // 2
    for k, c in enumerate(COLOURS):
        im.paste(c, ((k % 2) * h, (k // 2) * h, (k % 2) * h + h, (k // 2) * h + h))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=95)
    return b.getvalue()


def quadrant_uv(n_vert, k, rng):
    """UVs well inside quadrant k (so the colour there is COLOURS[k])."""
    u0, v0 = (k % 2) * 0.5, (k // 2) * 0.5
    return np.stack([u0 + 0.1 + 0.3 * rng.random(n_vert), v0 + 0.1 + 0.3 * rng.random(n_vert)], 1)


def split_roof(v, t):
    """Give up-facing triangles their own vertices (a separate UV island). -> v, t, roof vertex mask."""
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    up = np.cross(b - a, c - a)[:, 2] > 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    rv = np.unique(t[up])
    nv = np.concatenate([v, v[rv]])
    remap = {int(o): len(v) + i for i, o in enumerate(rv)}
    t = t.copy()
    for i in np.nonzero(up)[0]:
        t[i] = [remap[int(x)] for x in t[i]]
    used = np.unique(t)
    keep = np.zeros(len(nv), bool)
    keep[used] = True
    idx = np.cumsum(keep) - 1
    mask = np.zeros(len(nv), bool)
    mask[len(v):] = True
    return nv[keep], idx[t], mask[keep]


def roof_k(k):
    return (k + 1) % 4


def glb_bytes(prims, images, node_matrix=None):
    """prims: list of dict(pos (n,3) glTF-space, uv or None, batch (n,), tri (m,3), textured bool)."""
    bufs, views, accs = [], [], []

    def add(arr, ctype, kind):
        data = np.ascontiguousarray(arr).tobytes()
        off = sum(len(x) for x in bufs)
        bufs.append(data + b"\0" * ((4 - len(data) % 4) % 4))
        views.append({"buffer": 0, "byteOffset": off, "byteLength": len(data)})
        accs.append({"bufferView": len(views) - 1, "componentType": ctype, "count": int(arr.shape[0]), "type": kind})
        return len(accs) - 1
    meshes, mats = [], []
    for p in prims:
        at = {"POSITION": add(p["pos"].astype(np.float32), 5126, "VEC3"),
              "_BATCHID": add(p["batch"].astype(np.float32), 5126, "SCALAR")}
        if p["uv"] is not None:
            at["TEXCOORD_0"] = add(p["uv"].astype(np.float32), 5126, "VEC2")
            mats.append({"pbrMetallicRoughness": {"baseColorTexture": {"index": 0, "texCoord": 0}}})
        else:
            mats.append({"pbrMetallicRoughness": {"baseColorFactor": [0.8, 0.8, 0.8, 1]}})
        meshes.append({"primitives": [{"attributes": at, "indices": add(p["tri"].reshape(-1).astype(np.uint32),
                                                                         5125, "SCALAR"),
                                       "material": len(mats) - 1, "mode": 4}]})
    for img in images:
        off = sum(len(x) for x in bufs)
        bufs.append(img + b"\0" * ((4 - len(img) % 4) % 4))
        views.append({"buffer": 0, "byteOffset": off, "byteLength": len(img)})
    nodes = [{"children": list(range(1, len(meshes) + 1))}]
    if node_matrix is not None:
        nodes[0]["matrix"] = [float(x) for x in np.asarray(node_matrix).T.ravel()]
    nodes += [{"mesh": i} for i in range(len(meshes))]
    g = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": nodes, "meshes": meshes,
         "materials": mats, "accessors": accs, "bufferViews": views,
         "images": [{"bufferView": len(views) - len(images) + i, "mimeType": "image/jpeg"} for i in range(len(images))],
         "textures": [{"source": 0}] if images else []}
    binary = b"".join(bufs)
    g["buffers"] = [{"byteLength": len(binary)}]
    js = json.dumps(g).encode()
    js += b" " * ((4 - len(js) % 4) % 4)
    total = 12 + 8 + len(js) + 8 + len(binary)
    return struct.pack("<4sII", b"glTF", 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + js + \
        struct.pack("<II", len(binary), 0x004E4942) + binary


def b3dm_bytes(glb, rtc, ids):
    ft = json.dumps({"BATCH_LENGTH": len(ids), "RTC_CENTER": [float(x) for x in rtc]}).encode()
    ft += b" " * ((8 - (28 + len(ft)) % 8) % 8)
    bt = json.dumps({"id": ids}).encode()
    bt += b" " * ((8 - len(bt) % 8) % 8)
    total = 28 + len(ft) + len(bt) + len(glb)
    return struct.pack("<4sIIIIII", b"b3dm", 1, total, len(ft), 0, len(bt), 0) + ft + bt + glb


def their_tile(buildings, rtc_local=(5.0, -3.0, 0.0), node_matrix=None, textured=None):
    """buildings: list of (bag, local verts (ENU, already carrying the datum error), tri, quadrant k).
    Encodes verts as glTF y-up positions relative to RTC so that the documented chain reproduces them."""
    rtc = local_to_ecef_m(np.array([rtc_local]))[0]
    M = np.eye(3) if node_matrix is None else np.asarray(node_matrix)[:3, :3]
    rng = np.random.default_rng(1)
    prims, ids = [], []
    for bi, (bag, v, t, k) in enumerate(buildings):
        e = local_to_ecef_m(v) - rtc
        gl = e @ YUP @ np.linalg.inv(M).T                       # inverse of: ecef = Yup @ M @ p + rtc
        tex = textured is None or textured[bi]
        uv = None
        if tex:                                 # walls in quadrant k, roof (own vertices) in quadrant roof_k(k)
            roof = np.zeros(len(v), bool)
            a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
            cr = np.cross(b - a, c - a)
            roof[np.unique(t[cr[:, 2] > 0.5 * np.linalg.norm(cr, axis=1)])] = True
            uv = np.where(roof[:, None], quadrant_uv(len(v), roof_k(k), rng), quadrant_uv(len(v), k, rng))
        prims.append({"pos": gl, "uv": uv,
                      "batch": np.full(len(v), bi), "tri": t})
        ids.append(f"BAG_{bag}")
    nm = None
    if node_matrix is not None:
        nm = np.eye(4)
        nm[:3, :3] = M
    return b3dm_bytes(glb_bytes(prims, [jpeg_quadrants()], nm), rtc, ids)


def feature_record(fid, bag, v, t):
    q = FRAME.local_to_ecef_q(v)
    return canon.canonical_bytes({
        "schema": "o3e.feature", "schema_version": 1, "feature_id": fid, "class": "building", "kind": "INFERRED",
        "frame": canon.digest_obj(FRAME.to_record()), "observations": [], "external_keys": [["nl.bgt.pand", fid]],
        "attributes": [["src_bag_pnd", bag]], "assertions": [],
        "positions_q": [int(x) for x in q.ravel()], "triangles": [int(x) for x in t.ravel()]})


def scenario():
    """16 BAG groups: 12 good (with DATUM), 4 deliberately bad. -> (ours {bag: (v, t)}, theirs list, expected bad)."""
    ours, theirs, bad = {}, [], {}
    for i in range(16):
        bag = f"0599100000{i:06d}"
        x0, y0 = -150.0 + (i % 4) * 70.0, -150.0 + (i // 4) * 70.0
        w, d, h = 14.0 + i % 3, 10.0 + (i % 5), 9.0 + i
        v, t = box(x0, y0, w, d, 2.5, 2.5 + h)
        ours[bag] = (v, t)
        tv, tt = v + DATUM, t
        textured = True
        if i == 12:
            tv = tv + [1.2, 0.0, 0.0]
            bad[bag] = "HORIZONTAL_RESIDUAL"
        elif i == 13:
            tv = tv + [0.0, 0.0, 2.0]
            bad[bag] = "ROOF_HEIGHT"
        elif i == 14:                                   # their tower on 30% of the footprint
            tw = box(x0, y0, w * 0.55, d * 0.55, 2.5, 2.5 + h + 25.0)
            tv, tt = merge((v, t), tw)
            tv = tv + DATUM
            bad[bag] = "ROOF_SHAPE"
        elif i == 15:
            textured = False
            bad[bag] = "TEXTURE_COVERAGE"
        tv, tt, _ = split_roof(tv, tt)
        theirs.append((bag, tv, tt, i % 4, textured))
    return ours, theirs, bad


def write_fixture(root: Path, ours, theirs, extra_feature=True):
    raw = root / "raw"
    (raw / "layer" / "18").mkdir(parents=True)
    man = []
    for n, chunk in enumerate((theirs[:9], theirs[9:])):
        data = their_tile([(b, v, t, k) for b, v, t, k, _ in chunk], textured=[x[4] for x in chunk],
                          node_matrix=None if n == 0 else np.array([[0, -1, 0, 0], [1, 0, 0, 0], [0, 0, 1, 0],
                                                                    [0, 0, 0, 1.0]]))
        f = f"layer/18/{n}.b3dm"
        (raw / f).write_bytes(data)
        man.append({"file": f, "sha256": "x", "leaf": True})
    (raw / "layer" / "18" / "parent.b3dm").write_bytes(b"not read: not a leaf")
    man.append({"file": "layer/18/parent.b3dm", "sha256": "y", "leaf": False})
    (raw / "MANIFEST.json").write_text(json.dumps(man))
    rel_root = root / "rel"
    rel = rel_root / "releases" / "abc"
    rel.mkdir(parents=True)
    (rel_root / "CURRENT").write_text(json.dumps({"commit": "x"}))
    blobs = [feature_record(f"f-{i:04d}", bag, v, t) for i, (bag, (v, t)) in enumerate(sorted(ours.items()))]
    if extra_feature:                                   # a building whose BAG id is not in their tiles
        v, t = box(200.0, 200.0, 10, 10, 2.5, 12.5)
        blobs.append(feature_record("f-9999", "0599100099999999", v, t))
    (rel / "features.arrow").write_bytes(pf.features_arrow(blobs, FRAME.to_record()))
    (rel / "manifest.json").write_text(json.dumps({"frame": {"digest": canon.digest_obj(FRAME.to_record()),
                                                             "record": FRAME.to_record()},
                                                   "config": {"bbox_rd_mm": [92300000, 435400000, 93300000,
                                                                             436400000]}}))
    return raw, rel_root


class FrameChain(unittest.TestCase):
    def test_tile_round_trip_with_node_rotation(self):
        v, t = box(10.0, 20.0, 8.0, 6.0, 1.0, 11.0)
        rot = np.array([[0, -1, 0, 0], [1, 0, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1.0]])
        for nm in (None, rot):
            tile = AR.parse_b3dm(their_tile([("0599100000000001", v, t, 0)], node_matrix=nm))
            prims = AR.tile_primitives(tile)
            loc = AR.ecef_to_local(FRAME, prims[0]["pos"])
            self.assertLess(np.abs(loc - v).max(), 2e-3)        # float32 glTF positions near the RTC centre
            self.assertEqual(tile["ids"], ["BAG_0599100000000001"])

    def test_missing_y_up_step_is_detected(self):
        v, t = box(10.0, 20.0, 8.0, 6.0, 1.0, 11.0)
        tile = AR.parse_b3dm(their_tile([("0599100000000001", v, t, 0)]))
        saved = AR.Y_UP_TO_Z_UP
        try:
            AR.Y_UP_TO_Z_UP = np.eye(3)
            loc = AR.ecef_to_local(FRAME, AR.tile_primitives(tile)[0]["pos"])
        finally:
            AR.Y_UP_TO_Z_UP = saved
        self.assertGreater(np.abs(loc - v).max(), 1.0)

    def test_gzip_and_corrupt_input(self):
        import gzip
        v, t = box(0, 0, 5, 5, 0, 5)
        raw = their_tile([("0599100000000001", v, t, 0)])
        self.assertEqual(AR.parse_b3dm(gzip.compress(raw))["ids"], ["BAG_0599100000000001"])
        for bad in (raw[:40], b"b3dm" + raw[4:20] + b"\xff" * 8 + raw[28:], b"xxxx" + raw[4:]):
            with self.assertRaises((AR.TileFormatError, ValueError, json.JSONDecodeError)):
                AR.tile_primitives(AR.parse_b3dm(bad))

    def test_bag_id_parsing(self):
        self.assertEqual(AR.bag_of("BAG_0599100000702518"), "0599100000702518")
        for x in ("br05A040", "BAG_05991", "BAG_0599100000702518x", None):
            self.assertIsNone(AR.bag_of(x))


class Measure(unittest.TestCase):
    def test_offsets_are_measured(self):
        v, t = box(0.0, 0.0, 20.0, 12.0, 2.0, 14.0)
        m = AR.measure_group([(v + DATUM, t)], [(v, t)])
        self.assertAlmostEqual(m["best_shift_m"][0], 0.30, delta=0.04)
        self.assertAlmostEqual(m["best_shift_m"][1], -0.20, delta=0.04)
        self.assertAlmostEqual(m["dz_roof_median_m"], -43.60, delta=0.01)
        m2 = AR.measure_group([(v + DATUM, t)], [(v, t)], corr=-DATUM)
        self.assertGreater(m2["iou"], 0.97)
        self.assertLess(m2["best_shift_abs_m"], 0.04)
        self.assertAlmostEqual(m2["dz_roof_median_m"], 0.0, delta=0.01)

    def test_correction_is_one_constant_from_the_population(self):
        rng = np.random.default_rng(3)
        raw = {}
        for i in range(30):
            raw[str(i)] = {"iou_after_best_shift": 0.95, "best_shift_m": [0.3 + rng.normal(0, 0.02),
                                                                         -0.2 + rng.normal(0, 0.02)],
                           "dz_roof_median_m": -43.6 + rng.normal(0, 0.05)}
        raw["outlier"] = {"iou_after_best_shift": 0.95, "best_shift_m": [5.0, 5.0], "dz_roof_median_m": 30.0}
        c = AR.derive_correction(raw, 43.609)
        np.testing.assert_allclose(c["correction_enu_m"], [-0.3, 0.2, 43.6], atol=0.03)
        zero = {k: dict(v, best_shift_m=[rng.normal(0, 0.02), rng.normal(0, 0.02)]) for k, v in raw.items()}
        self.assertEqual(AR.derive_correction(zero, None)["correction_enu_m"][:2], [0.0, 0.0])
        with self.assertRaises(ValueError):
            AR.derive_correction({k: raw[k] for k in list(raw)[:5]}, None)

    def test_usable_rule_detects_each_defect(self):
        ok = {"iou": 0.95, "best_shift_abs_m": 0.05, "dz_roof_median_m": 0.1, "roof_overlap_frac": 0.99,
              "roof_frac_absdz_gt_2m": 0.0}
        self.assertEqual(AR.usable_verdict(ok, 1.0, False), (True, []))
        cases = [({"iou": 0.5}, 1.0, False, "FOOTPRINT_IOU"), ({"best_shift_abs_m": 0.8}, 1.0, False,
                                                               "HORIZONTAL_RESIDUAL"),
                 ({"dz_roof_median_m": -1.5}, 1.0, False, "ROOF_HEIGHT"),
                 ({"roof_frac_absdz_gt_2m": 0.3}, 1.0, False, "ROOF_SHAPE"),
                 ({"roof_overlap_frac": 0.2}, 1.0, False, "ROOF_NOT_COMPARABLE"),
                 ({}, 0.5, False, "TEXTURE_COVERAGE"), ({}, 1.0, True, "PARTIAL_GROUP")]
        for patch, tf, part, code in cases:
            u, r = AR.usable_verdict(dict(ok, **patch), tf, part)
            self.assertFalse(u)
            self.assertIn(code, r)


class Texture(unittest.TestCase):
    def test_uv_rects_islands_and_merge(self):
        px = np.array([[10, 10], [20, 10], [10, 20], [200, 200], [210, 200], [200, 210], [15, 15], [25, 15],
                       [15, 25]], float)
        tri = np.array([[0, 1, 2], [3, 4, 5], [6, 7, 8]])
        rects = AR.uv_rects(px, tri, 256, 256)
        self.assertEqual(len(rects), 2)                     # islands 0 and 2 overlap -> merged
        cover = sum(m.astype(int) for _, m in rects)
        self.assertTrue((cover == 1).all())
        for (x0, y0, x1, y1), m in rects:
            q = px[m]
            self.assertTrue((q[:, 0] >= x0).all() and (q[:, 0] <= x1).all() and (q[:, 1] >= y0).all()
                            and (q[:, 1] <= y1).all())

    def test_shelf_pack_no_overlap(self):
        sizes = [(30, 20), (50, 10), (10, 40), (64, 64), (5, 5)]
        pos, W, H = AR.shelf_pack(sizes)
        occ = np.zeros((H, W), int)
        for (x, y), (w, h) in zip(pos, sizes):
            occ[y:y + h, x:x + w] += 1
        self.assertLessEqual(occ.max(), 1)

    def test_glb_round_trip(self):
        v, t = box(-100.0, 50.0, 10.0, 8.0, 2.0, 12.0)
        uv = np.random.default_rng(0).random((len(v), 2))
        data = AR.write_glb([(v, None, uv, t)], [], jpeg_quadrants(), [-95.0, 54.0, 2.0], {"bag_id": "x"})
        with tempfile.TemporaryDirectory(dir=TMP_ROOT) as d:
            p = Path(d) / "a.glb"
            p.write_bytes(data)
            (P, tri, uv2, tex), = AR.load_out_glb(p)
        self.assertLess(np.abs(P - v).max(), 1e-5)
        np.testing.assert_array_equal(tri, t)
        self.assertLess(np.abs(uv2 - uv).max(), 1e-6)
        self.assertEqual(tex.shape, (256, 256, 3))


class EndToEnd(unittest.TestCase):
    def test_run_measures_corrects_flags_and_maps_textures(self):
        ours, theirs, bad = scenario()
        with tempfile.TemporaryDirectory(dir=TMP_ROOT) as d:
            root = Path(d)
            raw, rel_root = write_fixture(root, ours, theirs)
            out = root / "out" / "demo4"
            out.parent.mkdir()
            idx = AR.run(raw, rel_root, out, layer="layer", log=lambda *_: None)
            corr = np.array(idx["correction"]["correction_enu_m"])
            np.testing.assert_allclose(corr, -DATUM, atol=0.05)
            groups = {g["bag_id"]: g for g in idx["groups"]}
            self.assertEqual(len(groups), 16)
            for bag, g in groups.items():
                if bag in bad:
                    self.assertFalse(g["usable"], bag)
                    self.assertIn(bad[bag], g["reasons"], bag)
                else:
                    self.assertTrue(g["usable"], (bag, g["reasons"]))
                    self.assertLess(g["alignment"]["best_shift_abs_m"], 0.05)
                    self.assertLess(abs(g["alignment"]["dz_roof_median_m"]), 0.02)
            unmatched = {u["feature_id"]: u["reason"] for u in idx["no_textured_match"]}
            self.assertEqual(unmatched["f-9999"], "NOT_IN_TEXTURED_TILES")
            self.assertEqual(sum(1 for r in unmatched.values() if r.startswith("UNUSABLE")), len(bad))
            # texture mapping: every textured triangle samples its own quadrant colour in the new atlas; geometry
            # lands on our building after the correction
            for i, (bag, tv, tt, k, textured) in enumerate(theirs):
                g = groups[bag]
                pieces = AR.load_out_glb(out / g["file"])
                if bag not in bad:
                    allp = np.concatenate([p[0] for p in pieces])
                    self.assertLess(np.abs(allp.min(0) - ours[bag][0].min(0)).max(), 0.05)
                for P, tri, uv, tex in pieces:
                    if uv is None:
                        self.assertFalse(textured)
                        continue
                    c = uv[tri].mean(1)
                    px = tex[(c[:, 1] * tex.shape[0]).astype(int), (c[:, 0] * tex.shape[1]).astype(int)]
                    cr = np.cross(P[tri[:, 1]] - P[tri[:, 0]], P[tri[:, 2]] - P[tri[:, 0]])
                    up = cr[:, 2] > 0.5 * np.linalg.norm(cr, axis=1)
                    want = np.where(up[:, None], COLOURS[roof_k(k)], COLOURS[k])
                    self.assertGreater(up.sum(), 0)
                    self.assertLess(np.abs(px.astype(int) - want).max(), 40, bag)
            first = (out / "index.json").read_bytes()
            files = {p.name: p.read_bytes() for p in (out / "buildings").iterdir()}
            AR.run(raw, rel_root, out, layer="layer", log=lambda *_: None)          # determinism + atomic replace
            self.assertEqual((out / "index.json").read_bytes(), first)
            self.assertEqual({p.name: p.read_bytes() for p in (out / "buildings").iterdir()}, files)
            self.assertFalse((out.parent / "demo4.tmp").exists())

    def test_refuses_output_inside_repo(self):
        # the guard is a pure path check (never runs the pipeline): inside any git work tree -> refused
        for bad in (REPO / "out_demo4_x", REPO / "compiler" / "x" / "y"):
            with self.assertRaises(SystemExit):
                AR.check_out_dir(bad)
        with tempfile.TemporaryDirectory(dir=TMP_ROOT) as d:
            (Path(d) / "w" / ".git").mkdir(parents=True)
            with self.assertRaises(SystemExit):
                AR.check_out_dir(Path(d) / "w" / "sub" / "demo4")
            self.assertEqual(AR.check_out_dir(Path(d) / "demo4"), (Path(d) / "demo4").resolve())
        self.assertFalse((REPO / "out_demo4_x").exists())

if __name__ == "__main__":
    unittest.main()
