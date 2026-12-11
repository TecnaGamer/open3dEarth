"""GROUND-16 tests (review findings of GROUND-15, research/places/ground15/REVIEW.md): the wedge triangle block is protected by a CRC32 signature
over its ECEF-quanta coordinates (product_formats.wedge_signature), range/metadata errors raise, and the REAL chain scene encoder -> release
writers (features.arrow, visual.glb) -> B.build() paints exactly the wedge triangles in the walk material.

Each fail-first check is a mutation: the same assertion helper is run against a deliberately broken variant (mock.patch of the dispatch, the
split start, the material, the signature) and must FAIL there while passing on the real code.

Run: O3E_TEST_TMP=<writable dir> <venv python> -B -m unittest compiler.tests.test_ground16
"""
import json
import os
import shutil
import struct
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import mock

import numpy as np

from compiler.tests import test_ground9 as G9
G9._adapters_path()
from beamng import build as B  # noqa: E402
from compiler import product_formats as pf  # noqa: E402
from compiler.observations import Kind  # noqa: E402
from compiler.real import pipeline_real as PR  # noqa: E402
from compiler.real import products_real  # noqa: E402
from compiler.tests import test_demo2 as T2  # noqa: E402
from compiler.tests import test_demo7 as T7  # noqa: E402

FID = "f-kerb-1"
Y, Z0, Z1 = -12.0, 1.12, 1.27


def quad(x0, x1):
    """vertical quad in the plane y = Y, two triangles"""
    return [[(x0, Y, Z0), (x1, Y, Z0), (x1, Y, Z1)], [(x0, Y, Z0), (x1, Y, Z1), (x0, Y, Z1)]]


def tri_list():
    """ordinary block: quad 10-11, [degenerate], quad 11-12; wedge block: quad 12-13, [degenerate], quad 13-14 (triangles as coordinates)"""
    degen = lambda x: [(x, Y, Z0), (x, Y, Z0), (x + 1.0, Y, Z0)]                  # repeated vertex: exactly degenerate in the quanta
    ordinary = quad(10, 11) + [degen(10)] + quad(11, 12)
    wedge = quad(12, 13) + [degen(12)] + quad(13, 14)
    return ordinary, wedge


def scene_feature(attrs=None, swap=False):
    ordinary, wedge = tri_list()
    allt = (wedge + ordinary) if swap else (ordinary + wedge)          # swap: same triangles, the blocks exchanged
    P = np.array([v for t in allt for v in t], float)
    T = np.arange(len(P)).reshape(-1, 3)
    attrs = {"level": 0, "wedge_tri_from": len(ordinary), "wedge_tri_count": len(wedge)} if attrs is None else attrs
    mk = lambda: NS(with_step=lambda s: mk(), to_record=lambda: {"s": 1})      # noqa: E731
    return NS(verts=P, tris=T, source_id="s", key=FID, cls="kerb", kind=Kind.INFERRED, assertions=(), prov=mk(), attrs=attrs)


CONV = NS(to_ecef_q=lambda x: T2.FRAME.local_to_ecef_q(np.asarray(x, float)), step="c")


def parse_blob(blob):
    (hl,) = struct.unpack_from("<Q", blob, 8)
    h = json.loads(blob[16:16 + hl])
    off = 16 + hl
    nv, nt = sum(m["nv"] for m in h["features"]), sum(m["nt"] for m in h["features"])
    q = np.frombuffer(blob, "<i8", nv * 3, off).reshape(nv, 3)
    t = np.frombuffer(blob, "<i8", nt * 3, off + nv * 24).reshape(nt, 3)
    return h["features"], q, t


def encode(feat):
    meta, q, t = parse_blob(PR.encode_scene([feat], [], {}, CONV))
    return meta[0], q.copy(), t.copy()


def feature_record(meta, q, t):
    attrs = sorted([["material", "kerb_stone"]] + [list(a) for a in meta["attrs"] if a[0] != "level"])
    return T2._feature(FID, "kerb", np.zeros((0, 3)), np.zeros((0, 3), np.int64), [], [["osm", FID]], "kerb_stone") | {
        "attributes": attrs, "positions_q": q, "triangles": t}


def make_release(d, meta, q, t):
    """T2's synthetic street + the kerb feature written by the real release writers (features.arrow, visual.glb, collision.o3col, materials.json)"""
    T2.make_release(d)
    base = pf.find_features(d)[1]["features"]
    feats = [f for f in base if f["class"] != "building"] + [feature_record(meta, q, t)]
    feats.sort(key=lambda f: f["feature_id"])
    (d / "features.arrow").write_bytes(pf.features_arrow([pf.feature_record_bytes(f) for f in feats], T2.FRAME.to_record()))
    (d / "visual.glb").write_bytes(products_real.visual_glb(feats, T2.FRAME))
    (d / "collision.o3col").write_bytes(products_real.collision_o3col(feats, T2.FRAME))
    mat_of = {"road": "o3e.mat.asphalt", "footway": "o3e.mat.paving_block", "water": "o3e.mat.water", "road_centerline": "o3e.mat.road_marking",
              "tree": "o3e.mat.bark", "kerb": "o3e.mat.kerb_stone"}
    mats = T2.MATERIALS + [{"id": "o3e.mat.kerb_stone", "pbr": {"base_color_factor_ppm": [500000, 500000, 500000, 1000000], "metallic_permille": 0,
                                                              "roughness_permille": 900}, "uv_tile_mm": 1000}]
    (d / "materials.json").write_text(json.dumps({"assignments": [[f["feature_id"], mat_of[f["class"]], "r", "DEDUCED"] for f in feats], "materials": mats}))
    return d


def rt(a):
    return tuple(sorted(map(tuple, np.round(np.asarray(a, float), 3).tolist())))


def painted(out):
    """{node material prefix: set of triangles (rounded world coordinates, y = -12 plane only)} of the BUILT level"""
    got = {}
    for pos, nd in T7.nodes(out):
        tr = nd["tris"] + pos
        sel = np.all(np.isclose(tr[:, :, 1], Y, atol=1e-3), axis=1) & np.all(tr[:, :, 0] >= 9.9, axis=1)
        for x in tr[sel]:
            got.setdefault(nd["name"].rsplit("_", 1)[0] if nd["name"][-1].isdigit() else nd["name"], set()).add(rt(x))
    return got


class Chain(unittest.TestCase):
    """scene encoder -> real release writers -> B.build -> built triangles per material"""

    @classmethod
    def setUpClass(cls):
        base = Path(os.environ.get("O3E_TEST_TMP", tempfile.gettempdir()))
        base.mkdir(parents=True, exist_ok=True)
        cls.tmp = Path(tempfile.mkdtemp(prefix="ground16_", dir=base))
        (cls.tmp / "route.json").write_text(json.dumps(T2.ROUTE))
        cls.meta, cls.q, cls.t = encode(scene_feature())
        cls.rel = make_release(cls.tmp / "rel", cls.meta, cls.q, cls.t)
        ordinary, wedge = tri_list()
        real = lambda ts: {rt(x) for x in ts if x[0] != x[1]}                  # the repeated-vertex triangles are not in the release
        cls.want_wedge, cls.want_ord = real(wedge), real(ordinary)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_build(self, name):
        shutil.rmtree(self.tmp / name, ignore_errors=True)
        B.build(self.rel, self.tmp / name, self.tmp / "route.json", None, log=lambda *a: None, write_zip=False)
        return painted(self.tmp / name)

    def detected(self, name):
        try:
            return self.verdict(self.run_build(name)) is not None
        except ValueError:
            return True

    def verdict(self, got):
        """-> None if the built triangles per material are exactly right, else a reason string"""
        by = {k: v for k, v in got.items()}
        wk = [k for k in by if "paving_block" in k]
        kk = [k for k in by if "kerb_stone" in k]
        if len(wk) != 1 or len(kk) != 1:
            return f"materials {sorted(by)}"
        if by[wk[0]] != self.want_wedge:
            return "wedge material set wrong"
        if by[kk[0]] != self.want_ord:
            return "kerb material set wrong"
        return None

    def test_encoder_attrs(self):
        m = self.meta
        a = dict(m["attrs"])
        self.assertEqual((a["wedge_tri_from"], a["wedge_tri_count"]), (4, 4))                # input (5, 5): one degenerate before, one inside
        self.assertEqual(a["wedge_tri_sig"], pf.wedge_signature(self.q, self.t[4:8]))
        self.assertEqual(m["nt"], 8)
        for k in pf.WEDGE_KEYS:
            self.assertIs(type(a[k]), int)

    def test_real_build_paints_exact_triangles_per_material(self):
        self.assertIsNone(self.verdict(self.run_build("ok")))

    def test_mutation_dispatch_without_wedge_is_detected(self):
        orig = B._add_feature_visual
        with mock.patch.object(B, "_add_feature_visual", lambda *a, **kw: orig(*a, **dict(kw, wedge=None))):
            self.assertTrue(self.detected("m1"))

    def test_mutation_split_start_shifted_by_one_is_detected(self):
        orig = B.split_wedge
        with mock.patch.object(B, "split_wedge", lambda P, T, rng, fid="": orig(P, T, (rng[0] + 1, rng[1]), fid)):
            self.assertTrue(self.detected("m2"))

    def test_mutation_wrong_material_is_detected(self):
        with mock.patch.object(B, "WEDGE_MATERIAL", "o3e.mat.asphalt"):
            self.assertTrue(self.detected("m3"))

    def test_mutation_unrecomputed_range_after_degenerate_drop_is_detected(self):
        """the removed degenerate remap: the SAME expectations on a scene whose attrs were not moved (from 5 not 4) must not pass the signature"""
        for frm, msg in ((5, "outside"), (3, "signature mismatch")):                   # not moved by the drop: past the end / one early
            meta = json.loads(json.dumps(self.meta))
            a = dict(meta["attrs"])
            a["wedge_tri_from"] = frm
            meta["attrs"] = sorted([k, v] for k, v in a.items())
            with self.assertRaisesRegex(ValueError, msg):
                self.check_feature(meta, self.q, self.t)

    def check_feature(self, meta, q, t):
        feat = feature_record(meta, q, t)
        frame = T2.FRAME
        P = frame.ecef_q_to_local(q)
        vm = {"feature_id": FID, "T": t, "P": P}
        rng = B.wedge_ranges([feat])[FID]
        B.check_wedge(vm, feat, frame, rng)

    def test_swapped_blocks_fail_closed(self):
        """P1 of the review: ordinary and wedge blocks exchanged (same length, all vertical) -> the compiled signature no longer matches"""
        meta, q, t = encode(scene_feature(swap=True))                      # the encoder signs what it emits; take the GOOD signature instead:
        good_meta, _, _ = encode(scene_feature())
        meta["attrs"] = good_meta["attrs"]                                  # attrs as compiled for the unshuffled order
        with self.assertRaisesRegex(ValueError, "signature mismatch"):
            self.check_feature(meta, q, t)
        self.check_feature(good_meta, self.q, self.t)                      # control: the good one passes
        # and through build(): a release carrying the shuffled geometry with the old attrs is refused
        bad = make_release(self.tmp / "bad", meta, q, t)
        with self.assertRaisesRegex(ValueError, "signature mismatch"):
            B.build(bad, self.tmp / "badout", self.tmp / "route.json", None, log=lambda *a: None, write_zip=False)

    def test_rewrite_guard_rejects_same_length_changes(self):
        feat = feature_record(self.meta, self.q, self.t)
        vm = {"feature_id": FID, "T": self.t.copy(), "P": T2.FRAME.ecef_q_to_local(self.q), "N": None, "material": "o3e.mat.kerb_stone",
              "class": "kerb"}
        wedges, fmap, calls = B.wedge_ranges([feat]), {FID: feat}, []
        rel = NS(frame=T2.FRAME)
        with mock.patch.object(B, "_add_feature_visual", lambda *a, **kw: calls.append(kw.get("wedge"))):
            B.paint_visual(None, rel, None, vm, vm["T"].copy(), wedges, fmap)               # an equal copy is fine
            self.assertEqual(len(calls), 1)
            swapped = np.concatenate([vm["T"][4:], vm["T"][:4]])                              # same length, different order
            with self.assertRaisesRegex(ValueError, "rewritten"):
                B.paint_visual(None, rel, None, vm, swapped, wedges, fmap)

    def test_glb_differing_from_the_record_is_refused(self):
        feat = feature_record(self.meta, self.q, self.t)
        vm = {"feature_id": FID, "T": self.t[::-1].copy(), "P": T2.FRAME.ecef_q_to_local(self.q)}
        with self.assertRaisesRegex(ValueError, "triangles differ"):
            B.check_wedge(vm, feat, T2.FRAME, B.wedge_ranges([feat])[FID])


class Ranges(unittest.TestCase):
    def enc(self, attrs, n=5):
        f = scene_feature(attrs)
        f.verts, f.tris = f.verts[:3 * n], f.tris[:n]
        return PR.encode_scene([f], [], {}, CONV)

    def test_original_range_validated_before_remap(self):
        for a in ({"wedge_tri_from": 4, "wedge_tri_count": 3},      # overruns 5 triangles
                  {"wedge_tri_from": -1, "wedge_tri_count": 2},
                  {"wedge_tri_from": 1, "wedge_tri_count": 0},      # zero count with from
                  {"wedge_tri_from": 9, "wedge_tri_count": 1}):
            with self.assertRaises(ValueError, msg=str(a)):
                self.enc(a)
        self.enc({"wedge_tri_from": 3, "wedge_tri_count": 2})       # exactly at the end: fine

    def test_overrun_hidden_by_a_degenerate_drop_is_still_rejected(self):
        f = scene_feature({"wedge_tri_from": 8, "wedge_tri_count": 5})          # 10 input triangles (2 degenerate: 8 remain); 8 + 5 = 13 > 10
        with self.assertRaises(ValueError):
            PR.encode_scene([f], [], {}, CONV)
        f = scene_feature({"wedge_tri_from": 5, "wedge_tri_count": 5})          # control: the exact range is accepted
        PR.encode_scene([f], [], {}, CONV)

    def test_partial_metadata_raises(self):
        F, C, S = "wedge_tri_from", "wedge_tri_count", "wedge_tri_sig"
        for a in ({F: 1}, {C: 1}, {S: 5}, {F: 1, S: 5}, {C: 1, S: 5}):
            with self.assertRaises(ValueError, msg=str(a)):
                B.wedge_ranges([{"feature_id": "x", "attributes": [[k, v] for k, v in a.items()]}])
        for a in ({F: 1, C: 1}, {F: 1, C: 2, S: "x"}, {F: 1, C: 0, S: 3}, {F: 1, C: 1, S: -1}, {F: 1.0, C: 1, S: 3}):    # no sig / bad values
            with self.assertRaises(ValueError, msg=str(a)):
                B.wedge_ranges([{"feature_id": "x", "attributes": [[k, v] for k, v in a.items()]}])
        self.assertEqual(B.wedge_ranges([{"feature_id": "x", "attributes": [["material", "m"]]}]), {})
        with self.assertRaises(ValueError):                                       # the scene encoder rejects a pre-set sig and partial attrs too
            self.enc({F: 1, C: 1, S: 4})
        with self.assertRaises(ValueError):
            self.enc({F: 1})

    def test_zero_wedge_after_drop_omits_all_attrs(self):
        f = scene_feature({"wedge_tri_from": 2, "wedge_tri_count": 1})
        f.verts = np.array([[0., 0, 0], [1, 0, 0], [0, 0, 1], [0, 0, 0], [0, 0, 0], [2, 0, 0]]); f.tris = np.array([[0, 1, 2], [3, 4, 5]])
        f.attrs = {"wedge_tri_from": 1, "wedge_tri_count": 1}                      # the second triangle is collinear: the whole block vanishes
        meta, _, t = parse_blob(PR.encode_scene([f], [], {}, CONV))
        self.assertEqual(len(t), 1)
        self.assertFalse(set(pf.WEDGE_KEYS) & {k for k, _ in meta[0]["attrs"]})

    def test_signature_is_order_and_content_sensitive_and_index_free(self):
        q = np.arange(36).reshape(-1, 3) * 7
        t = np.array([[0, 1, 2], [3, 4, 5], [6, 7, 8]])
        s = pf.wedge_signature(q, t)
        self.assertNotEqual(s, pf.wedge_signature(q, t[::-1]))
        self.assertNotEqual(s, pf.wedge_signature(q, t[:2]))
        q2 = np.concatenate([q[9:], q[:9]])                                            # re-indexed vertex array, same triangles
        self.assertEqual(s, pf.wedge_signature(q2, (t + 3) % 12))


if __name__ == "__main__":
    unittest.main()
