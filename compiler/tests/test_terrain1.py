"""TERRAIN-1 (research/places/edit14/DESIGN.md, milestones T0 + T1 + the T2 locality gate): terrain.sculpt op, evaluator, refusals,
compile consumption through ONE factory, flag-off identity, and the recompile-and-diff locality gate with its mutants.
Fail-first: every refusal has a fixture; the gate is shown to detect planted far changes in every artefact and to be blind (so the test
proves the mutant is killed by the real code, not by accident) when an artefact is skipped."""
import ast
import copy
import json
import shutil
import struct
import tempfile
import unittest
from pathlib import Path

import numpy as np

from compiler import canon
from compiler.ops import release_diff as RD, schema as S, sculpt as SC, toy
from compiler.real import terrain as T

REPO = Path(__file__).resolve().parents[2]
A = {"author": "tester", "author_class": "owner", "confidence": "inferred"}
X0, Y0 = toy.X0 * 1000, toy.Y0 * 1000


def stroke(i="t0001", **kw):
    d = {"id": i, "op": "terrain.sculpt", "mode": "offset", "path": [[X0 + 150000, Y0 + 150000]], "radius_mm": 20000,
         "hardness_permille": 300, "dz_mm": 1000}
    d.update(kw)
    return dict(A, **d)


def layer_bytes(ops, version=2):
    hdr = {"schema": S.OPS_SCHEMA, "schema_version": version, "layer": "t1", "region": "o3e_toy", "coords": "region_mm",
           "created": "2026-12-13", "terms": S.TERMS_REF, "authors": ["tester"]}
    return S.canonical_bytes(S.Document(hdr, ops))


def codes(ops, version=2, bbox=True):
    try:
        doc = S.parse(layer_bytes(ops, version))
    except S.OpsError as e:
        return [e.code]
    bb = [X0, Y0, X0 + 300000, Y0 + 300000] if bbox else None
    return sorted({p["code"] for p in S.check_static(doc, bb, "o3e_toy")})


FIELD_SHAPE = (151, 151)            # the toy window: 300 m / 2 m + 1


def base_z(noise=0.0, seed=1):
    j, i = np.mgrid[0:151, 0:151]
    z = 10.0 + 0.002 * (i * 2) + 0.001 * (j * 2)
    if noise:
        z = z + np.random.default_rng(seed).normal(0, noise, z.shape)
    return z


def ev(ops, z=None):
    return SC.evaluate(ops, base_z() if z is None else z, X0, Y0, 2000)


class Evaluator(unittest.TestCase):
    def test_offset_weights_and_support(self):
        d, st = ev([stroke()])
        self.assertEqual(int(d[75, 75]), 1000)                                   # centre: weight 1 inside hardness*r
        self.assertEqual(int(d[75, 75 + 3]), 1000)                               # 6 m <= 0.3 * 20 m
        self.assertTrue(0 < d[75, 75 + 7] < 1000)                                # 14 m: smoothstep falloff
        self.assertEqual(int(d[75, 75 + 10]), 0)                                 # 20 m = radius: weight 0
        far = d.copy(); far[55:96, 55:96] = 0
        self.assertEqual(int(np.abs(far).max()), 0)                              # nothing outside radius
        row = d[75, 75:86]
        self.assertTrue(np.all(np.diff(row) <= 0))                               # monotone
        self.assertEqual(st["max_abs_delta_mm"], 1000)

    def test_zero_ops_and_zero_dz_are_the_identity(self):
        z = base_z(0.01)
        f = T.Field(z, np.zeros(z.shape, bool), np.zeros(z.shape, bool), X0 / 1000, Y0 / 1000, 2.0)
        self.assertIs(T.finish_field(f, None), f)
        self.assertIs(T.finish_field(f, []), f)
        g = T.finish_field(f, [stroke(dz_mm=0)])
        self.assertTrue(np.array_equal(g.z, z) and g.z.tobytes() == z.tobytes())          # zero delta: exact float bits
        self.assertFalse(g.inferred.any())

    def test_untouched_nodes_keep_exact_bits_and_touched_are_marked(self):
        z = base_z(0.01)
        f = T.Field(z, np.zeros(z.shape, bool), np.zeros(z.shape, bool), X0 / 1000, Y0 / 1000, 2.0)
        g = T.finish_field(f, [stroke()])
        ch = g.z != f.z
        self.assertTrue(ch.any() and np.array_equal(ch, g.inferred))
        self.assertEqual(g.z[~ch].tobytes(), z[~ch].tobytes())
        self.assertTrue(np.array_equal(f.z, z))                                  # the input field is untouched (copy)
        self.assertIsNot(g, f)

    def test_path_sample_count_does_not_matter(self):
        a = ev([stroke(path=[[X0 + 100000, Y0 + 150000], [X0 + 200000, Y0 + 150000]])])[0]
        b = ev([stroke(path=[[X0 + 100000, Y0 + 150000], [X0 + 130000, Y0 + 150000], [X0 + 170000, Y0 + 150000], [X0 + 200000, Y0 + 150000]])])[0]
        self.assertTrue(np.array_equal(a, b))

    def test_order_is_ascending_id_not_list_order(self):
        lv = stroke("t0002", mode="level", z_mm=14000, dz_mm=None)
        lv.pop("dz_mm")
        off = stroke("t0001", dz_mm=3000)
        a, b = ev([off, lv])[0], ev([lv, off])[0]
        self.assertTrue(np.array_equal(a, b))
        lv1 = dict(lv, id="t0000")                                               # level BEFORE offset: different result
        c = ev([lv1, off])[0]
        self.assertFalse(np.array_equal(a, c))
        z = base_z()
        self.assertAlmostEqual((z[75, 75] * 1000 + a[75, 75]) / 1000, 14.0, delta=0.0006)       # level wins last: absolute target
        self.assertAlmostEqual((z[75, 75] * 1000 + c[75, 75]) / 1000, 17.0, delta=0.0006)       # level first, then +3 m on top

    def test_level_is_absolute_and_ramp_is_a_plane(self):
        z = base_z()
        s = stroke(mode="level", z_mm=20000)
        s.pop("dz_mm")
        d = ev([s], z)[0]
        self.assertAlmostEqual(z[75, 75] + d[75, 75] / 1000, 20.0, delta=0.0006)
        r = stroke(mode="ramp", path=[[X0 + 100000, Y0 + 150000], [X0 + 200000, Y0 + 150000]], z0_mm=12000, z1_mm=22000, hardness_permille=1000)
        r.pop("dz_mm")
        d = ev([r], z)[0]
        tgt = lambda i: 12.0 + 10.0 * ((i * 2 - 100) / 100.0)
        for i in (55, 75, 95):
            self.assertAlmostEqual(z[75, i] + d[75, i] / 1000, tgt(i), delta=0.0006)

    def test_smooth_reduces_roughness_and_passes_matter(self):
        z = base_z(0.3)
        s1 = stroke(mode="smooth", passes=1, hardness_permille=1000)
        s1.pop("dz_mm")
        s4 = dict(s1, passes=4)
        rough = lambda zz: float(np.std(zz[65:86, 65:86] - base_z()[65:86, 65:86]))
        r0 = rough(z)
        r1 = rough(z + ev([s1], z)[0] / 1000.0)
        r4 = rough(z + ev([s4], z)[0] / 1000.0)
        self.assertLess(r1, r0)
        self.assertLess(r4, r1)

    def test_deterministic_integer_result(self):
        ops = [stroke("t0001", path=[[X0 + 70000, Y0 + 80000], [X0 + 120000, Y0 + 90000], [X0 + 180000, Y0 + 60000]], radius_mm=13337, hardness_permille=123),
               stroke("t0002", dz_mm=-777, radius_mm=9999)]
        a, b = ev(ops, base_z(0.2))[0], ev(ops, base_z(0.2))[0]
        self.assertEqual(a.dtype, np.int64)
        self.assertEqual(a.tobytes(), b.tobytes())

    def test_support_outside_the_node_grid_and_budget_are_refused(self):
        with self.assertRaises(ValueError) as cm:
            ev([stroke(path=[[X0 + 4000, Y0 + 150000]], radius_mm=20000)])
        self.assertEqual(str(cm.exception), "OUT_OF_REGION")
        with self.assertRaises(ValueError) as cm:
            SC.evaluate([stroke(f"t{i:05d}") for i in range(2001)], base_z(), X0, Y0, 2000)
        self.assertTrue(str(cm.exception).startswith("BUDGET"))
        old = SC.MAX_TOUCHED_NODES
        try:
            SC.MAX_TOUCHED_NODES = 100
            with self.assertRaises(ValueError):
                ev([stroke()])
        finally:
            SC.MAX_TOUCHED_NODES = old

    def test_adaptive_field_is_refused_by_the_factory(self):
        class Sub(T.Field):
            pass
        zz = base_z()
        with self.assertRaises(ValueError):
            T.finish_field(Sub(zz, np.zeros(zz.shape, bool), np.zeros(zz.shape, bool), X0 / 1000, Y0 / 1000, 2.0), [stroke()])


class Schema(unittest.TestCase):
    def test_valid_layer_is_canonical_and_round_trips(self):
        raw = layer_bytes([stroke()])
        doc = S.load_bytes(raw, bbox_mm=[X0, Y0, X0 + 300000, Y0 + 300000], region_name="o3e_toy")
        self.assertEqual(S.canonical_bytes(doc), raw)

    def test_each_refusal_has_its_code(self):
        bad = {
            "float coordinate": (dict(path=[[1.5, 2]]), None),
            "no path": (dict(path=[]), "OPS_BAD_VALUE"),
            "65 points": (dict(path=[[X0 + 100000 + i * 100, Y0 + 100000] for i in range(65)]), "OPS_BAD_VALUE"),
            "radius too small": (dict(radius_mm=999), "OPS_BAD_VALUE"),
            "radius too big": (dict(radius_mm=100001), "OPS_BAD_VALUE"),
            "dz too big": (dict(dz_mm=50001), "OPS_BAD_VALUE"),
            "dz float": (dict(dz_mm=500.5), None),
            "hardness": (dict(hardness_permille=1001), "OPS_BAD_VALUE"),
            "bad mode": (dict(mode="raise"), "OPS_BAD_VALUE"),
            "level without z": (dict(mode="level"), "OPS_BAD_VALUE"),
            "offset without dz": (None, "OPS_BAD_VALUE"),
            "z_mm on offset": (dict(z_mm=1000), "OPS_UNKNOWN_FIELD"),
            "passes 9": (dict(mode="smooth", passes=9, dz_mm=None), "OPS_BAD_VALUE"),
            "ramp 3 points": (dict(mode="ramp", dz_mm=None, z0_mm=1, z1_mm=2, path=[[X0 + 100000, Y0 + 100000]] * 3), "OPS_BAD_VALUE"),
            "ramp same point": (dict(mode="ramp", dz_mm=None, z0_mm=1, z1_mm=2, path=[[X0 + 100000, Y0 + 100000]] * 2), "OPS_BAD_VALUE"),
            "height out of range": (dict(mode="level", dz_mm=None, z_mm=9000001), "OPS_BAD_VALUE"),
            "unknown field": (dict(colour="red"), "OPS_UNKNOWN_FIELD"),
            "leaves the region": (dict(path=[[X0 + 5000, Y0 + 150000]]), "OPS_OUTSIDE_REGION"),
            "leaves with radius": (dict(path=[[X0 + 290000, Y0 + 150000]], radius_mm=20000), "OPS_OUTSIDE_REGION"),
        }
        for name, (kw, code) in bad.items():
            o = stroke(**(kw or {}))
            if name == "offset without dz":
                o.pop("dz_mm")
            if kw and "dz_mm" in kw and kw["dz_mm"] is None:
                o.pop("dz_mm")
            if code is None:                                                      # floats are refused at parse (never silently rounded)
                with self.assertRaises(S.OpsError) as cm:
                    S.parse((layer_bytes([]).decode().splitlines()[0] + "\n" + json.dumps(o) + "\n").encode())
                self.assertEqual(cm.exception.code, "OPS_BAD_VALUE", name)
                continue
            self.assertIn(code, codes([o]), name)

    def test_needs_the_v2_header_and_unknown_terrain_ops_stay_unsupported(self):
        self.assertEqual(codes([stroke()], version=1), ["OPS_UNKNOWN_OP"])
        self.assertEqual(codes([dict(A, id="r", op="terrain.set", target={"key": "x"})]), ["OPS_UNSUPPORTED_TERRAIN"])
        self.assertEqual(codes([dict(A, id="r", op="terrain.patch", target={"key": "x"})]), ["OPS_UNSUPPORTED_TERRAIN"])

    def test_two_strokes_do_not_conflict_and_too_many_are_refused(self):
        self.assertEqual(codes([stroke("t0001"), stroke("t0002")]), [])
        many = [stroke(f"t{i:05d}") for i in range(2001)]
        self.assertIn("OPS_BAD_VALUE", codes(many))

    def test_wgs84_path_is_converted(self):
        from compiler.ops import bind
        doc = S.parse(layer_bytes([stroke(path=[[int(-76.6 * 1e7), int(39.28 * 1e7)]])]).replace(b'"region_mm"', b'"wgs84_e7"'))
        d2 = bind.to_region_mm(doc, 6347)
        p = d2.ops[0]["path"][0]
        self.assertTrue(abs(p[0]) > 1e8 and abs(p[1]) > 1e9)


class Refusals(unittest.TestCase):
    def road(self, x0=0, x1=300, y=150):
        import shapely
        return shapely.LineString([(toy.X0 + x0, toy.Y0 + y), (toy.X0 + x1, toy.Y0 + y)])

    def test_stroke_near_a_bridge_is_refused_and_far_is_not(self):
        near = stroke(path=[[X0 + 150000, Y0 + 160000]])                      # 10 m from the bridge axis (+ radius 20 m)
        far = stroke("t0002", path=[[X0 + 150000, Y0 + 270000]], radius_mm=10000)
        p = SC.refusals([near, far], [self.road()], 20000)
        self.assertEqual([x["op"] for x in p], ["t0001"])
        self.assertEqual(p[0]["code"], "OPS_TERRAIN_REFUSED")
        self.assertEqual(SC.refusals([near], [], 20000), [])                       # no structure: nothing to refuse

    def test_clearance_is_a_distance_not_a_flag(self):
        s = stroke(path=[[X0 + 150000, Y0 + 195000]], radius_mm=10000)           # support edge 5 m... 45 m from the bridge: 35 m to its edge
        self.assertEqual(SC.refusals([s], [self.road()], 20000), [])
        self.assertEqual(len(SC.refusals([s], [self.road()], 60000)), 1)

    def test_private_zone_refusal_is_generic(self):
        seen = []
        def private(x0, y0, x1, y1):
            seen.append((x0, y0, x1, y1))
            return x0 <= X0 + 150000 <= x1 and y0 <= Y0 + 150000 <= y1
        p = SC.refusals([stroke()], [], 20000, private)
        self.assertEqual(len(p), 1)
        self.assertEqual(p[0]["message"], "this operation cannot be applied here")          # no rule, no place, no number
        self.assertNotIn(str(X0), p[0]["message"])
        self.assertTrue(seen and seen[0][2] - seen[0][0] > 40000)                               # asked with the support box + margin
        self.assertEqual(SC.refusals([stroke(path=[[X0 + 50000, Y0 + 50000]])], [], 20000, private), [])


class Gate(unittest.TestCase):
    """invariant L on synthetic deltas (the shape is what the decoders produce), then on released artefacts below"""
    def sup(self):
        import shapely
        return shapely.Point(0, 0).buffer(15.0)

    def d(self, cls, key, xy, topo=False, present=(True, True), arts=("features",)):
        xy = np.asarray(xy, float).reshape(-1, 2)
        return SC.FeatureDelta(cls, key, present[0], present[1], True, topo, xy, xy, arts)

    def test_near_changes_pass_far_changes_fail(self):
        ok = [self.d("terrain", "t1", [[10, 0], [17, 0]]), self.d("building", "b1", [[18, 0], [30, 5]])]
        self.assertEqual(SC.locality_violations(ok, self.sup(), 3.83), [])
        far = ok + [self.d("tree", "tr9", [[60, 0]])]
        v = SC.locality_violations(far, self.sup(), 3.83)
        self.assertEqual([x["feature"] for x in v], [("tree", "tr9")])

    def test_ground_class_is_judged_per_vertex(self):
        long_road = self.d("road", "r1", [[10, 0], [90, 0]])                       # one vertex near, one 90 m away
        v = SC.locality_violations([long_road], self.sup(), 3.83)
        self.assertEqual(len(v), 1)
        self.assertIn("beyond", v[0]["message"])

    def test_presence_mismatch_and_one_hop_coupling(self):
        v = SC.locality_violations([self.d("building", "b", [[5, 5]], present=(True, False))], self.sup(), 3.83)
        self.assertEqual(len(v), 1)
        near = self.d("building", "b1", [[18, 0], [40, 0]])
        coupled = self.d("building", "b2", [[40, 0], [70, 0]])                     # shares the lattice vertex (40, 0) with b1
        self.assertEqual(SC.locality_violations([near, coupled], self.sup(), 3.83), [])
        alone = self.d("building", "b3", [[200, 0], [210, 0]])
        self.assertEqual(len(SC.locality_violations([near, coupled, alone], self.sup(), 3.83)), 1)
        trees = self.d("tree", "t", [[40, 0], [70, 0]])
        self.assertEqual(len(SC.locality_violations([near, trees], self.sup(), 3.83)), 1)       # only buildings couple

    def test_margin_zero_rejects_the_boundary_case(self):
        edge = self.d("building", "b1", [[17.5, 0], [20, 0]])
        self.assertEqual(SC.locality_violations([edge], self.sup(), 3.83), [])
        self.assertEqual(len(SC.locality_violations([edge], self.sup(), 0.0)), 1)


class Margin(unittest.TestCase):
    def test_margin_includes_the_reach_of_far_readers(self):
        self.assertAlmostEqual(SC.locality_margin_m(2000), 2 ** 0.5 * 2 + 1)
        self.assertAlmostEqual(SC.locality_margin_m(2000, 4500), 2 ** 0.5 * 2 + 1 + 4.5)
        P = {"kerbs_osm": True, "kerb_band_mm": 2500, "kerb_blend_mm": 2000}
        self.assertEqual(T.sculpt_reach_mm(P), 4500)                 # kerb offsets read ground_z at the nearest kerb point (LOCAL-MEASURED, Fells)
        self.assertEqual(T.sculpt_reach_mm({}), 0)


class Static(unittest.TestCase):
    """E1-style scan: no code builds a Field without the one factory (research/places/edit14/DESIGN.md 2.1)"""
    CTORS = ("build_field", "prepare_field", "build_adaptive_field", "Field", "AdaptiveField", "TinField")
    OWN = ("compiler/real/terrain.py", "compiler/real/terrain_adaptive.py")
    EXEMPT = {"compiler/real/scene.py": "profile nl: ops are refused there (OPS_PROFILE_UNSUPPORTED), so sculpt ops cannot reach it",
              "compiler/real/corridor_v1.py": "CorridorField wraps ground_z inside zones; it is not the node Field (and is refused with sculpt)",
              "compiler/real/kerbs.py": "BandField / kerb band fields are not the ground Field"}

    def scan(self, root):
        bad = []
        for p in sorted((root / "compiler/real").rglob("*.py")):
            rel = p.relative_to(root).as_posix()
            if rel in self.OWN or rel in self.EXEMPT or "/tests/" in rel:
                continue
            tree = ast.parse(p.read_text())
            wrapped = set()
            for n in ast.walk(tree):
                if isinstance(n, ast.Call) and getattr(n.func, "id", getattr(n.func, "attr", None)) == "finish_field":
                    wrapped.update(id(c) for a in n.args for c in ast.walk(a))
            for n in ast.walk(tree):
                if isinstance(n, ast.Call) and getattr(n.func, "id", getattr(n.func, "attr", None)) in self.CTORS and id(n) not in wrapped:
                    bad.append(f"{rel}:{n.lineno}")
        return bad

    def test_every_field_construction_goes_through_finish_field(self):
        bad = self.scan(REPO)
        # scene_no (adaptive branch) assigns first and finishes on the next line: it is allowed ONLY because finish_field follows
        allowed = {b for b in bad if b.startswith("compiler/real/scene_no.py")}
        src = (REPO / "compiler/real/scene_no.py").read_text()
        self.assertIn("self.field = finish_field(self.field", src)
        self.assertEqual(sorted(set(bad) - allowed), [])

    def test_a_planted_unfinished_field_is_detected(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            shutil.copytree(REPO / "compiler/real", root / "compiler/real", ignore=shutil.ignore_patterns("__pycache__", "tests"))
            clean = self.scan(root)
            (root / "compiler/real/zz_new.py").write_text("from .terrain import build_field\n\ndef f(d, b):\n    return build_field(d, b, 2.0)\n")
            planted = self.scan(root)
            self.assertEqual(sorted(set(planted) - set(clean)), ["compiler/real/zz_new.py:4"])
            (root / "compiler/real/zz_new.py").write_text("from .terrain import build_field, finish_field\n\ndef f(d, b):\n    return finish_field(build_field(d, b, 2.0), None)\n")
            self.assertEqual(sorted(set(self.scan(root)) - set(clean)), [])

    def test_exemptions_each_have_a_reason(self):
        for k, v in self.EXEMPT.items():
            self.assertTrue((REPO / k).is_file() and len(v) > 20, k)


# ---- end to end on the toy region (compiled once) -----------------------------------------------------------------------------------
class Toy(unittest.TestCase):
    root = None

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(dir="/tmp")
        cls.root = Path(cls.tmp.name)
        cls.region_path = toy.make_toy(cls.root)
        cls.region = json.loads(cls.region_path.read_text())

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    # -- helpers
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
        out = cls.root / f"out_{tag}"
        return PR.compile_region(rp, out, cls.root)

    @classmethod
    def rel(cls, tag):
        return sorted((cls.root / f"out_{tag}" / "releases").iterdir())[0]

    def b0(self):
        if not (self.root / "out_b0").exists():
            self.compile(self.region_path, "b0")
        return self.rel("b0")

    def b1(self):
        if not (self.root / "out_b1").exists():
            self.compile(self.pin("bump", [stroke()]), "b1")
        return self.rel("b1")

    def conv(self):
        from compiler.real import pipeline_real as PR
        return PR.make_converter(self.region)

    # -- tests
    def test_a_gate_holds_on_real_released_artefacts_and_matches_the_design(self):
        res = RD.verify(self.b0(), self.b1(), self.conv(), [stroke()])
        self.assertTrue(res["ok"], res["violations"])
        self.assertEqual(res["features"], 21)
        self.assertEqual(res["by_class"], {"building": 1, "terrain": 1})           # design 2.3 toy: 2 of 21 (1 tile, 1 building)

    def test_b_the_dem_is_never_touched_and_flag_off_ops_are_refused(self):
        dem = self.root / "toy/o3e_toy/dem.tif"
        import hashlib
        h = hashlib.sha256(dem.read_bytes()).hexdigest()
        self.b1()
        self.assertEqual(hashlib.sha256(dem.read_bytes()).hexdigest(), h)
        rp = self.pin("off", [stroke()], flag=None)
        with self.assertRaises(S.OpsError) as cm:
            self.compile(rp, "off")
        self.assertEqual(cm.exception.code, "OPS_NOT_ENABLED")
        self.assertIn("terrain_sculpt", str(cm.exception))

    def test_c_zero_delta_changes_no_product_file(self):
        self.b0()
        rp = self.pin("zero", [stroke(dz_mm=0)])
        self.compile(rp, "zero")
        a, b = self.rel("b0"), self.rel("zero")
        for f in ("visual.glb", "collision.o3col", "features.arrow", "instances.arrow"):
            self.assertEqual((a / f).read_bytes(), (b / f).read_bytes(), f)

    def ctx(self, name, strokes, mutate=None):
        """merge.Ctx over the pinned layer with a stand-in builder (the plan stage only: refusals happen before any scene is built)"""
        import types
        from compiler.ops import merge
        rp = self.pin(name, strokes, mutate=mutate)
        region = json.loads(rp.read_text())
        raw = (self.root / f"{name}.ops.jsonl").read_bytes()
        inp = types.SimpleNamespace(raw=raw, source_id="local.ops." + name, digest="sha256:" + canon.digest_bytes(raw))
        return merge.Ctx(region, inp, "ops"), types.SimpleNamespace(osm={"highway": []}, sculpt_ops=None)

    def test_d_refusals_in_the_plan(self):
        for name, mut in (("adaptive", lambda r: r["params"].update(terrain_mode="adaptive")),
                          ("corridor", lambda r: r["params"].update(corridor_v1=True))):
            c, b = self.ctx(name, [stroke()], mut)
            with self.assertRaises(S.OpsError) as cm:
                c.apply_terrain(b)
            self.assertEqual(cm.exception.code, "OPS_NOT_ENABLED", name)
            self.assertIsNone(b.sculpt_ops)
        c, b = self.ctx("flagoff", [stroke()], lambda r: r["params"].pop("terrain_sculpt"))
        with self.assertRaises(S.OpsError) as cm:
            c.apply_terrain(b)
        self.assertEqual(cm.exception.code, "OPS_NOT_ENABLED")
        c, b = self.ctx("okplan", [stroke()])
        c.apply_terrain(b)
        self.assertEqual([o["id"] for o in b.sculpt_ops], ["t0001"])
        with self.assertRaises(S.OpsError) as cm:                                  # the static check refuses a stroke leaving the box at pin time
            self.pin("outside", [stroke(path=[[X0 + 150000, Y0 + 3000]])])
        self.assertEqual(cm.exception.code, "OPS_OUTSIDE_REGION")

    def test_e_bridge_refusal_in_the_compile_and_warn_skip_drops_the_op(self):
        reg = self.root / "toy" / "o3e_toy_bridge"
        shutil.copytree(self.root / "toy" / "o3e_toy", reg)
        osm = reg / "overpass.json"
        doc = json.loads(osm.read_text())
        road = [e for e in doc["elements"] if "highway" in e["tags"]][0]
        br = json.loads(json.dumps(road))
        br["id"] = 901
        br["tags"] = {"highway": "residential", "bridge": "yes", "layer": "1"}
        import pyproj
        to_ll = pyproj.Transformer.from_crs("EPSG:6347", "EPSG:4326", always_xy=True)
        br["geometry"] = [dict(zip(("lon", "lat"), (round(v, 9) for v in to_ll.transform(toy.X0 + x, toy.Y0 + 170)))) for x in (2, 298)]
        doc["elements"].append(br)
        osm.write_text(json.dumps(doc, sort_keys=True, indent=0))
        toy._sidecar(osm, licence_id="CC0-1.0")
        region = copy.deepcopy(self.region)
        region["inputs"]["osm"]["path"] = "toy/o3e_toy_bridge/overpass.json"
        rp = self.pin("bridge", [stroke(path=[[X0 + 150000, Y0 + 150000]])], region=region)
        with self.assertRaises(S.OpsError) as cm:
            self.compile(rp, "bridge")
        self.assertEqual(cm.exception.code, "OPS_TERRAIN_REFUSED")
        far = stroke(path=[[X0 + 150000, Y0 + 60000]], radius_mm=15000)
        rp2 = self.pin("bridge_ok", [far], region=region)
        self.compile(rp2, "bridge_ok")                                               # 110 m away from the bridge: allowed
        rp3 = self.pin("bridge_skip", [dict(stroke(path=[[X0 + 150000, Y0 + 150000]]), on_conflict="warn_skip")], region=region)
        r = self.compile(rp3, "bridge_skip")
        rep = json.loads(Path(r["ops_report"]).read_text())
        self.assertEqual([(e["op"], e["status"], e["problem_code"]) for e in rep["ops"]], [("t0001", "SKIPPED", "OPS_TERRAIN_REFUSED")])

    def test_f_scene_level_gate_kills_a_far_change(self):
        """mutant of the evaluator: it also lifts ground 100 m away; the compile must refuse (fail closed), naming the stroke"""
        from compiler.real import scene_no
        real = scene_no.finish_field

        def evil(field, ops):
            f = real(field, ops)
            if ops and f is not field:
                z = f.z.copy()
                z[20:30, 20:30] += 0.5
                f = T.Field(z, f.inferred, f.graded, f.x0, f.y0, f.cell)
            return f
        rp = self.pin("evil", [stroke()])
        scene_no.finish_field = evil
        try:
            with self.assertRaises(S.OpsError) as cm:
                self.compile(rp, "evil")
        finally:
            scene_no.finish_field = real
        self.assertEqual(cm.exception.code, "OPS_TERRAIN_NEIGHBOUR_CHANGED")
        self.assertIn("t0001", str(cm.exception) + json.dumps(cm.exception.problems))

    # -- mutants of the released-artefact gate (each artefact decoder is exercised; each mutant is killed by the real gate and missed if
    #    that artefact is skipped, which proves the artefact is really compared)
    def far_key(self, rel_obj, cls):
        ks = sorted(k for k in rel_obj.feats if k[0] == cls)
        d = [(np.linalg.norm(rel_obj.feats[k]["enu"][:, :2].mean(axis=0)), k) for k in ks]
        return max(d)[1]

    def mutate(self, which):
        a, b = RD.Release(self.b0()), RD.Release(self.b1())
        key = self.far_key(b, "tree") if which in ("instances",) else self.far_key(b, "building")
        fid = b.feats[key]["id"]
        if which == "features":
            f = copy.deepcopy(b.feats[key])
            f["rec"] = "x" * 8
            b.feats[key] = f
        elif which == "ulp":                                                             # a one-quantum shift of one far vertex: only the records differ
            f = copy.deepcopy(b.feats[key])
            f["q"][0, 2] += 1
            f["rec"] = "y" * 8
            b.feats[key] = f
        elif which == "glb":
            b.glb[key] = "poisoned"
        elif which == "collision":
            b.col[fid] = "poisoned"
        elif which == "instances":
            b.inst[fid] = "poisoned"
        return a, b, key

    def verdict(self, a, b, artefacts=RD.ARTEFACTS):
        d = RD.diff(a, b, artefacts)
        sup = RD.support_local(self.conv(), b.frame, SC.support_polygon([stroke()]), SC.locality_margin_m())
        return SC.locality_violations(d, sup, 0.0) + RD.z_only_violations(a, b)

    def test_g_mutants_are_killed_by_their_artefact_and_missed_without_it(self):
        for which in ("features", "glb", "collision", "instances"):
            a, b, key = self.mutate(which)
            v = self.verdict(a, b)
            self.assertIn(key, [x["feature"] for x in v], which)
            skip = tuple(x for x in RD.ARTEFACTS if x != which)
            # skipping the artefact (and, for the features record, the one that carries the poisoned digest) blinds the gate to THIS mutant
            keys_without = [x["feature"] for x in self.verdict(a, b, skip)]
            self.assertNotIn(key, keys_without, which)
        a, b, key = self.mutate("ulp")                                                      # 1 quantum on a far vertex of a far building
        self.assertIn(key, [x["feature"] for x in self.verdict(a, b)])

    def test_h_topology_change_in_a_ground_class_is_killed(self):
        a, b = RD.Release(self.b0()), RD.Release(self.b1())
        key = next(k for k in b.feats if k[0] == "terrain")
        f = copy.deepcopy(b.feats[key])
        f["tris"] = f["tris"][:-1]
        b.feats[key] = f
        z = RD.z_only_violations(a, b)
        self.assertEqual([x["feature"] for x in z], [key])
        # a horizontal move of 1 mm on a ground vertex
        a, b = RD.Release(self.b0()), RD.Release(self.b1())
        f = copy.deepcopy(b.feats[key])
        f["q"][0] += 1000                                  # 1 quantum = 1 um?  shift far more than the 0.1 mm tolerance in every axis
        f["enu"] = f["enu"].copy()
        f["enu"][0, :2] += 0.002
        b.feats[key] = f
        self.assertEqual([x["feature"] for x in RD.z_only_violations(a, b)], [key])

    def test_i_byte_level_mutants_of_collision_and_glb(self):
        """patch the released bytes of a far feature in a COPY of B1 (no decoder is bypassed)"""
        dst = self.root / "mut_rel"
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(self.b1(), dst)
        a, b0 = RD.Release(self.b0()), RD.Release(dst)
        key = self.far_key(b0, "building")
        fid = b0.feats[key]["id"]
        from compiler import product_formats as pf
        raw = bytearray((dst / "collision.o3col").read_bytes())
        c = pf.read_o3col(bytes(raw))
        hl = struct.unpack_from("<I", raw, 8)[0]
        i = [s["feature_id"] for s in c["header"]["surfaces"]].index(fid)
        v = int(c["T"][c["S"] == i][0, 0])
        struct.pack_into("<i", raw, 12 + hl + v * 12 + 8, struct.unpack_from("<i", raw, 12 + hl + v * 12 + 8)[0] + 1)
        (dst / "collision.o3col").write_bytes(bytes(raw))
        m = RD.Release(dst)
        self.assertNotEqual(m.col[fid], a.col[fid])
        self.assertEqual(self.verdict_between(a, m)[0], True)
        # GLB: patch one float of the node's POSITION accessor
        g = bytearray((dst / "visual.glb").read_bytes())
        ln = struct.unpack("<I", g[12:16])[0]
        j = json.loads(bytes(g[20:20 + ln]))
        off = 20 + ln + 8
        nd = next(n for n in j["nodes"] if (n.get("extras") or {}).get("key") == key[1] and "mesh" in n)
        acc = j["accessors"][j["meshes"][nd["mesh"]]["primitives"][0]["attributes"]["POSITION"]]
        bv = j["bufferViews"][acc["bufferView"]]
        pos = off + bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
        struct.pack_into("<f", g, pos, struct.unpack_from("<f", g, pos)[0] + 0.001)
        (dst / "visual.glb").write_bytes(bytes(g))
        m2 = RD.Release(dst)
        self.assertNotEqual(m2.glb[key], a.glb[key])

    def verdict_between(self, a, m):
        d = RD.diff(a, m)
        sup = RD.support_local(self.conv(), m.frame, SC.support_polygon([stroke()]), SC.locality_margin_m())
        v = SC.locality_violations(d, sup, 0.0)
        return (any(x["feature"][0] == "building" for x in v), v)

    def test_j_release_is_deterministic(self):
        self.b1()
        self.compile(self.pin("bump", [stroke()]), "b1again")
        a, b = self.rel("b1"), self.rel("b1again")
        for f in ("visual.glb", "collision.o3col", "features.arrow", "instances.arrow"):
            self.assertEqual((a / f).read_bytes(), (b / f).read_bytes(), f)

    def test_k_decoder_failure_fails_closed(self):
        dst = self.root / "mut_rel2"
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(self.b1(), dst)
        (dst / "collision.o3col").write_bytes(b"junk")
        with self.assertRaises(S.OpsError) as cm:
            RD.Release(dst)
        self.assertEqual(cm.exception.code, "OPS_TERRAIN_NEIGHBOUR_CHANGED")


if __name__ == "__main__":
    unittest.main()
