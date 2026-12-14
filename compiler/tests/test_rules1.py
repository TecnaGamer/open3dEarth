"""RULES-1 (research/places/rules1/DESIGN.md): o3e.ops/3 zone.set + rule.set, the ONE resolver, registry value schema, locality, labels.
Synthetic toy region only. Run: TMPDIR=/tmp nice <venv python> -m pytest -p no:cacheprovider compiler/tests/test_rules1.py   (about 1-2 min: three toy compiles)"""
import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import pytest

from compiler.ops import api, cli, merge, toy
from compiler.ops import schema as S
from compiler.real import pipeline_real as PR
from compiler.real import roof_check as RC
from compiler.rules import registry as R
from compiler.rules import resolve as V
from compiler.tests import test_ui1 as U

A = {"author": "tester", "author_class": "owner", "confidence": "observed"}
X0, Y0 = toy.X0, toy.Y0
mm = lambda x, y: [(X0 + x) * 1000, (Y0 + y) * 1000]            # metres relative to the toy origin -> absolute region mm


def sq(x0, y0, x1, y1):
    return [mm(x0, y0), mm(x1, y0), mm(x1, y1), mm(x0, y1)]


def hdr(version=3):
    return {"schema": S.OPS_SCHEMA, "schema_version": version, "layer": "t", "region": "o3e_toy", "coords": "region_mm",
            "created": "2026-12-13", "terms": S.TERMS_REF, "authors": ["tester"]}


def doc(ops, version=3):
    return S.canonical_bytes(S.Document(hdr(version), ops))


def zone(i, ring, **kw):
    return dict(A, id=i, op="zone.set", geom={"ring": ring}, **kw)


def rule(i, z, knob="default_heights_mm", value=12000, index="house", **kw):
    o = dict(A, id=i, op="rule.set", knob=knob, value=value, scope={"kind": "zone", "zone": z}, **kw)
    if index is not None:
        o["index"] = index
    return o


def codes(raw, bbox=None):
    try:
        d = S.parse(raw)
    except S.OpsError as e:
        return [p["code"] for p in e.problems]
    return [p["code"] for p in S.check_static(d, bbox)]


Z1 = zone("z1", sq(35, 95, 60, 120))


class TestSchema(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(codes(doc([Z1, rule("r1", "z1")])), [])
        self.assertEqual(codes(doc([Z1, rule("r1", "z1", "roof_allowance_mm", 1500, None)])), [])
        self.assertEqual(codes(doc([Z1, rule("r1", "z1", index="*", value=500), rule("r2", "z1", index="shed", value=200000)])), [])

    def test_invalid_fixtures_are_detected(self):
        bad = {
            "unknown knob": ([Z1, rule("r1", "z1", "no_such_knob", 1, None)], "OPS_UNKNOWN_FIELD"),
            "registered but not zone-scopable": ([Z1, rule("r1", "z1", "kerb_default_mm", 100, None)], "OPS_NOT_SCOPABLE"),
            "storey knob has a second reader: not scoped in R1": ([Z1, rule("r1", "z1", "storey_height_mm", 3000, None)], "OPS_NOT_SCOPABLE"),
            "wrong type (text)": ([Z1, rule("r1", "z1", value="12000")], "OPS_BAD_VALUE"),
            "wrong type (bool)": ([Z1, rule("r1", "z1", value=True)], "OPS_BAD_VALUE"),
            "above bound": ([Z1, rule("r1", "z1", value=200001)], "OPS_BAD_VALUE"),
            "below bound": ([Z1, rule("r1", "z1", "roof_allowance_mm", -1, None)], "OPS_BAD_VALUE"),
            "table without index": ([Z1, rule("r1", "z1", index=None)], "OPS_BAD_VALUE"),
            "index not in the closed list": ([Z1, rule("r1", "z1", index="castle")], "OPS_BAD_VALUE"),
            "scalar with an index": ([Z1, rule("r1", "z1", "roof_allowance_mm", 1500, "house")], "OPS_BAD_VALUE"),
            "unknown zone": ([Z1, rule("r1", "zz")], "OPS_ORPHAN"),
            "class scope is R2": ([Z1, dict(rule("r1", "z1"), scope={"kind": "class", "key": "house"})], "OPS_BAD_VALUE"),
            "duplicate rule on one (zone, knob, index)": ([Z1, rule("r1", "z1"), rule("r2", "z1", value=13000)], "OPS_CONFLICT"),
            "self-crossing ring": ([zone("z1", [mm(0, 0), mm(10, 10), mm(10, 0), mm(0, 10)])], "OPS_BAD_GEOMETRY"),
            "zero-area ring": ([zone("z1", [mm(0, 0), mm(5, 0), mm(10, 0)])], "OPS_BAD_GEOMETRY"),
            "two vertices": ([zone("z1", [mm(0, 0), mm(5, 0)])], "OPS_BAD_VALUE"),
            "bad order": ([dict(Z1, order=10001)], "OPS_BAD_VALUE"),
            "extra field": ([dict(Z1, holes=[])], "OPS_UNKNOWN_FIELD"),
            "hole in geom": ([dict(Z1, geom={"ring": sq(35, 95, 60, 120), "holes": []})], "OPS_BAD_VALUE"),
        }
        for name, (ops, code) in bad.items():
            self.assertIn(code, codes(doc(ops)), name)

    def test_outside_region(self):
        far = zone("z1", [mm(0, 0), mm(400, 0), mm(400, 50)])
        self.assertIn("OPS_OUTSIDE_REGION", codes(doc([far]), [X0 * 1000, Y0 * 1000, (X0 + 300) * 1000, (Y0 + 300) * 1000]))

    def test_limits(self):
        zs = [zone(f"z{i:03d}", sq(i, 0, i + 1, 1)) for i in range(S.MAX_ZONES + 1)]
        self.assertIn("OPS_BAD_VALUE", codes(doc(zs)))
        ring = [[int(1000 * (1 + (i % 2) * 0.0)), i * 10] for i in range(S.MAX_ZONE_VERTICES + 1)]
        self.assertIn("OPS_BAD_VALUE", codes(doc([zone("z1", ring)])))

    def test_version_gating(self):
        raw1 = doc([Z1, rule("r1", "z1")], version=1)
        raw2 = doc([Z1, rule("r1", "z1")], version=2)
        self.assertIn("OPS_UNKNOWN_OP", codes(raw1))
        self.assertIn("OPS_UNKNOWN_OP", codes(raw2))
        note = dict(A, id="n1", op="note", text="x")
        self.assertIn("OPS_BAD_HEADER", codes(doc([note], version=3)))            # a /3 header without a /3 op: one canonical byte form
        self.assertEqual(codes(doc([note], version=1)), [])                       # /1 files are unchanged

    def test_writer_picks_the_version(self):
        h = hdr(1)
        self.assertEqual(json.loads(api._finalize(h, [Z1, rule("r1", "z1")]).splitlines()[0])["schema_version"], 3)
        self.assertEqual(json.loads(api._finalize(h, [dict(A, id="n1", op="note", text="x")]).splitlines()[0])["schema_version"], 1)

    def test_order_independent_canonical_bytes(self):
        a = doc([Z1, rule("r1", "z1"), rule("r2", "z1", "roof_allowance_mm", 1500, None)])
        b = doc([rule("r2", "z1", "roof_allowance_mm", 1500, None), rule("r1", "z1"), Z1])
        self.assertEqual(a, b)
        d = S.parse(a)
        self.assertEqual(S.canonical_bytes(d), a)
        closed = dict(Z1, geom={"ring": sq(35, 95, 60, 120) + [mm(35, 95)]})
        self.assertEqual(S.canonical_bytes(S.Document(hdr(), [closed])), S.canonical_bytes(S.Document(hdr(), [Z1])))


class TestResolver(unittest.TestCase):
    def rs(self, zones, rules):
        return V.RuleSet({z["id"]: {"ring": z["geom"]["ring"], "order": z.get("order", 0)} for z in zones}, rules)

    def test_containment_exact_and_boundary_inclusive(self):
        r = [[0, 0], [10, 0], [10, 10], [0, 10]]
        for p, want in (([5, 5], True), ([0, 0], True), ([10, 5], True), ([5, 10], True), ([11, 5], False), ([-1, 5], False), ([5, 11], False)):
            self.assertEqual(V.contains(r, p), want, p)
        big = 1 << 41                                  # integer arithmetic: no float rounding near the coordinate limit
        r = [[0, 0], [big, 1], [big, big], [0, big]]
        self.assertTrue(V.contains(r, [big - 1, big - 1]))
        self.assertFalse(V.contains(r, [big - 1, 0]))

    def test_locator_is_integer_mm_centre_of_bbox(self):
        self.assertEqual(V.locator((1.0, 2.0, 3.0, 6.0)), (2000, 4000))
        self.assertEqual(V.locator((1.0005, 0.0, 2.0, 1.0)), (1500, 500))          # 1000.5 mm rounds half-even to 1000; (1000+2000)//2

    def test_precedence_order_then_id_later_wins(self):
        za, zb = zone("za", sq(0, 0, 100, 100), order=5), zone("zb", sq(0, 0, 100, 100), order=5)
        zc = zone("zc", sq(0, 0, 100, 100), order=1)
        rs = self.rs([za, zb, zc], [rule("r1", "za", value=1000), rule("r2", "zb", value=2000), rule("r3", "zc", value=3000)])
        base = {"*": 9000, "house": 9000}
        t = rs.item("default_heights_mm", "k", (mm(50, 50)[0], mm(50, 50)[1]), base, "house", "*")
        self.assertEqual(t, 2000)                      # order 5 beats order 1; ids za < zb: zb is later
        self.assertEqual(base["house"], 9000)          # the base table object is never mutated
        self.assertEqual(rs.hits["k"], {"r2"})         # RULES-3: only the rule whose value was selected is a hit; r1 and r3 were overridden

    def test_no_match_returns_the_base_object_and_scalar_wins_last(self):
        rs = self.rs([zone("za", sq(0, 0, 10, 10))], [rule("r1", "za", "roof_allowance_mm", 1500, None)])
        base = {"*": 1}
        self.assertEqual(rs.item("default_heights_mm", "k", (mm(50, 50)[0], mm(50, 50)[1]), base, "house", "*"), 1)       # no rule matches: the base entry
        self.assertEqual(rs.value("roof_allowance_mm", "k2", (mm(5, 5)[0], mm(5, 5)[1]), 1000), 1500)
        self.assertEqual(rs.value("roof_allowance_mm", "k3", (mm(50, 50)[0], mm(50, 50)[1]), 1000), 1000)
        self.assertNotIn("k3", rs.hits)

    def test_ring_problems(self):
        self.assertIsNone(V.ring_problem([[0, 0], [10, 0], [10, 10], [0, 10]]))
        self.assertIsNone(V.ring_problem([[0, 0], [10, 0], [10, 10], [5, 10], [5, 5], [0, 5]]))
        for r in ([[0, 0], [10, 10], [10, 0], [0, 10]], [[0, 0], [10, 0], [10, 10], [5, 0]], [[0, 0], [0, 0], [5, 5]], [[0, 0], [10, 0], [20, 0], [5, 0]]):
            self.assertIsNotNone(V.ring_problem(r), r)


# ---- coverage: the registry value schema and the scoped-reader rule --------------------------------------------------------------
def _tree(tmp_path) -> Path:
    for sd in R.SCAN_DIRS:
        shutil.copytree(R.REPO / sd, tmp_path / sd, ignore=shutil.ignore_patterns("__pycache__", "tests"))
    return tmp_path


def test_zone_scopable_knobs_pass_the_coverage_check():
    d = R.load()
    ks = [k["id"] for k in d["registry"]["core"] if R.zone_scopable(k)]
    assert ks == ["default_heights_mm", "roof_allowance_mm"]
    assert R.check() == []


def test_raw_read_of_a_zone_scopable_knob_fails(tmp_path):
    root = _tree(tmp_path)
    assert R.check(root=root) == []
    with open(root / "compiler/real/geodesy.py", "a") as f:
        f.write('\ndef _x(P):\n    return P["roof_allowance_mm"]\n')
    v = R.check(root=root)
    assert any("ZONE-SCOPABLE knob 'roof_allowance_mm' is read raw in compiler/real/geodesy.py" in m for m in v), v


def test_stale_unscoped_reader_and_missing_scoped_reader_fail(tmp_path):
    root = _tree(tmp_path)
    p = root / "compiler/real/scene_osm.py"
    p.write_text(p.read_text().replace('self.rule("roof_allowance_mm", p.geom, p.rec.key)', 'self.P["roof_allowance_mm"]'))
    v = R.check(root=root)
    assert any("roof_allowance_mm" in m and "scene_osm.py" in m for m in v), v


@pytest.mark.parametrize("mutate,needle", [
    (lambda k: k.update(bounds=None), "needs bounds"),
    (lambda k: k.update(zone=None), "zone section"),
    (lambda k: k["zone"].update(item_bounds={"min": 1, "max": 2}), "item_bounds/index belong to table knobs"),
    (lambda k: k.update(type="str", default=None, bounds=None), "zone-scopable type"),
])
def test_bad_zone_schema_is_refused(mutate, needle):
    reg = copy.deepcopy(R.load()["registry"])
    k = next(x for x in reg["core"] if x["id"] == "roof_allowance_mm")
    mutate(k)
    assert any(needle in m for m in R.validate_schema(reg)), R.validate_schema(reg)


def test_table_without_item_bounds_is_refused():
    reg = copy.deepcopy(R.load()["registry"])
    k = next(x for x in reg["core"] if x["id"] == "default_heights_mm")
    del k["zone"]["item_bounds"]
    assert any("item_bounds" in m for m in R.validate_schema(reg))


def test_pin_covers_the_new_fields():
    d = R.load()
    reg = copy.deepcopy(d["registry"])
    next(x for x in reg["core"] if x["id"] == "roof_allowance_mm")["bounds"]["max"] = 9999
    assert R.digest(reg, d["constants"]) != d["pin"]


def test_sculpt_layers_cannot_mix_with_zones():
    sc = {"op": "terrain.sculpt", "id": "s1"}                          # RULES-7: the ONE exclusivity helper (schema.experimental_exclusive) replaced the Ctx tuple
    for z in ("zone.set", "rule.set"):
        assert S.experimental_exclusive([sc, {"op": z, "id": "z1"}])[0] == "OPS_TERRAIN_REFUSED"


# ---- the real compile on the toy region -------------------------------------------------------------------------------------------
def _strip_heights(root: Path, name="o3e_toy"):
    """toy buildings 101, 102, 104 lose their height tag (they fall to the default-height rung), 103 gets building:levels=3 (the levels rung)"""
    p = root / "toy" / name / "overpass.json"
    j = json.loads(p.read_text())
    for e in j["elements"]:
        if e["id"] in (101, 102, 104):
            e["tags"].pop("height")
        if e["id"] == 103:
            e["tags"].pop("height")
            e["tags"]["building:levels"] = "3"
    p.write_text(json.dumps(j, sort_keys=True, indent=0))
    sc = Path(str(p) + ".provenance.json")
    d = json.loads(sc.read_text())
    d["sha256"] = toy.sha(p.read_bytes())
    sc.write_text(json.dumps(d, sort_keys=True, indent=1))


class Toy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        U.SCRATCH.mkdir(parents=True, exist_ok=True)
        cls.root = Path(tempfile.mkdtemp(dir=U.SCRATCH, prefix="t_rules1_"))
        cls.region_path = toy.make_toy(cls.root)
        _strip_heights(cls.root)
        cls.region = json.loads(cls.region_path.read_text())
        U.write_deny(cls.root, discs=[U.FAR_DISC])
        cls.base = cls.compile("base", cls.region_path)
        cls.n = 0
        # zone A holds way/101 only (its bbox centre is x=46); zone B holds way/103 only; way/102 (centre x=61) and 104 are outside both
        cls.zones = [zone("za", sq(35, 95, 55, 120)), zone("zb", sq(65, 95, 90, 120))]
        cls.ruled = cls.compile("ruled", cls.pin("ruled", cls.zones + [rule("ra", "za", value=12000),
                                                                         rule("rb", "zb", "roof_allowance_mm", 2000, None)]))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    @classmethod
    def pin(cls, name, ops):
        lay = cls.root / "toy" / f"{name}.ops.jsonl"
        api.new_layer(lay, "t", "o3e_toy", "2026-12-13", ["tester"])
        api.append_ops(lay, ops, region=cls.region)
        new, side, _ = cli.pin_region(cls.region, lay, cls.root)
        (lay.parent / f"{name}.ops.jsonl.provenance.json").write_text(json.dumps(side, sort_keys=True))
        p = cls.root / f"{name}.region.json"
        p.write_text(json.dumps(new, sort_keys=True))
        return p

    @classmethod
    def compile(cls, name, region_path):
        from compiler import product_formats as pf
        from compiler.build import current_release
        out = cls.root / f"out_{name}"
        PR.compile_region(region_path, out, cls.root)
        rel = current_release(out)
        recs = {x["external_keys"][0][1]: x for x in pf.read_features_arrow((rel / "features.arrow").read_bytes())["features"]}
        meshes = RC.glb_meshes((rel / "visual.glb").read_bytes())
        return {"rel": rel, "recs": recs, "meshes": meshes}

    @staticmethod
    def sig(res, key):
        r = res["recs"][key]
        m = res["meshes"][r["feature_id"]]
        return (json.dumps(r["attributes"], sort_keys=True, default=str), m["V"].tobytes(), m["T"].tobytes())

    @staticmethod
    def height(res, key):
        a = dict(res["recs"][key]["attributes"])
        return a["roof_mm"] - a["base_mm"]

    def test_only_features_inside_a_zone_change(self):
        changed = {k for k in self.base["recs"] if self.sig(self.base, k) != self.sig(self.ruled, k)}
        self.assertEqual(set(self.base["recs"]), set(self.ruled["recs"]))
        self.assertEqual(changed, {"way/101", "way/103"})            # every other feature (road, ground tiles, trees, buildings 102/104/105) is bit-identical

    def test_values(self):
        h = self.height                                                     # the generator snaps tops to a step lattice (tens of mm), so compare to the rung value within 100 mm
        self.assertAlmostEqual(h(self.base, "way/101"), 9000, delta=100)
        self.assertAlmostEqual(h(self.ruled, "way/101"), 12000, delta=100)  # default_heights_mm[house] = 12000 inside zone A
        self.assertAlmostEqual(h(self.base, "way/103"), 3 * 3000 + 1000, delta=100)
        self.assertAlmostEqual(h(self.ruled, "way/103"), 3 * 3000 + 2000, delta=100)   # roof_allowance_mm = 2000 inside zone B
        self.assertEqual(self.sig(self.ruled, "way/102"), self.sig(self.base, "way/102"))     # next to 101 (3 m gap), outside every zone: bit-identical

    def test_authored_label(self):
        for k in ("way/101", "way/103"):
            self.assertTrue(dict(self.ruled["recs"][k]["attributes"])["z_rule"].endswith("+zone_rule"), k)
            self.assertNotIn("zone_rule", dict(self.base["recs"][k]["attributes"])["z_rule"])
        self.assertNotIn("zone_rule", dict(self.ruled["recs"]["way/102"]["attributes"])["z_rule"])
        blob = b"".join(p.read_bytes() for p in Path(self.ruled["rel"]).rglob("*") if p.is_file() and p.suffix in (".arrow", ".json", ".glb"))
        for op_id in (b"\"ra\"", b"\"rb\"", b"\"za\""):
            self.assertNotIn(op_id, blob)                                  # op ids never reach a product

    def test_undo_is_per_feature_identical(self):
        res = self.compile("undo", self.pin("undo", self.zones))       # zones without rules: the rule layer is removed
        for k in self.base["recs"]:
            self.assertEqual(self.sig(self.base, k), self.sig(res, k), k)

    def test_check_region_and_report(self):
        lay = self.root / "toy" / "ruled.ops.jsonl"
        res = api.check_layer(lay, self.region, self.root)
        self.assertEqual(res["binding"]["rules"], {"zones": 2, "rules": 2, "blocked_in_zones": 0})

    def test_zone_meeting_a_denied_area_is_refused_generically(self):
        U.write_deny(self.root, discs=[U.NEAR_DISC])
        try:
            lay = self.root / "toy" / "ruled.ops.jsonl"
            with self.assertRaises(S.OpsError) as c:
                api.check_layer(lay, self.region, self.root)
            self.assertEqual(c.exception.code, "OPS_BAD_VALUE")
            self.assertNotIn("denied", str(c.exception).lower())
        finally:
            U.write_deny(self.root, discs=[U.FAR_DISC])
