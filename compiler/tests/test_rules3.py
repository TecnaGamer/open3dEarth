"""RULES-3 (research/places/rules1/FIX_NOTES.md): fail-first regression tests for the RULES-2 review findings 1-6 and minors.
Run: TMPDIR=/tmp nice <venv python> -m pytest -p no:cacheprovider compiler/tests/test_rules3.py   (about 2-4 min: toy compiles)"""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import pytest

from compiler.ops import api, bind, cli, merge, toy
from compiler.ops import schema as S
from compiler.real import pipeline_real as PR
from compiler.real import roof_check as RC
from compiler.rules import registry as R
from compiler.rules import resolve as V
from compiler.tests import test_rules1 as T1
from compiler.tests import test_ui1 as U
from compiler.tests.test_rules1 import A, doc, mm, rule, sq, zone, codes


# ---- finding 2: a hit is a SELECTED, EFFECTIVE, winning rule (resolver level) ------------------------------------------------
class TestHits(unittest.TestCase):
    def rs(self, zones, rules):
        return V.RuleSet({z["id"]: {"ring": z["geom"]["ring"], "order": z.get("order", 0)} for z in zones}, rules)

    P = (mm(5, 5)[0], mm(5, 5)[1])

    def test_overridden_scalar_rule_is_not_a_hit(self):
        za, zb = zone("za", sq(0, 0, 10, 10), order=1), zone("zb", sq(0, 0, 10, 10), order=2)
        rs = self.rs([za, zb], [rule("r1", "za", "roof_allowance_mm", 1500, None), rule("r2", "zb", "roof_allowance_mm", 1800, None)])
        self.assertEqual(rs.value("roof_allowance_mm", "k", self.P, 1000), 1800)
        self.assertEqual(rs.hits["k"], {"r2"})                       # r1 was overridden by r2: not a hit

    def test_scalar_rule_equal_to_base_is_not_a_hit(self):
        rs = self.rs([zone("za", sq(0, 0, 10, 10))], [rule("r1", "za", "roof_allowance_mm", 1000, None)])
        self.assertEqual(rs.value("roof_allowance_mm", "k", self.P, 1000), 1000)
        self.assertNotIn("k", rs.hits)

    def test_table_rule_for_an_entry_the_feature_does_not_select_is_not_a_hit(self):
        rs = self.rs([zone("za", sq(0, 0, 10, 10))], [rule("r1", "za", index="shed", value=20000)])
        base = {"*": 7000, "house": 9000, "shed": 3000}
        self.assertEqual(rs.item("default_heights_mm", "k", self.P, base, "house", "*"), 9000)      # the house selects its own entry
        self.assertNotIn("k", rs.hits)
        self.assertEqual(rs.item("default_heights_mm", "k2", self.P, base, "shed", "*"), 20000)
        self.assertEqual(rs.hits["k2"], {"r1"})

    def test_table_wildcard_rule_hits_only_buildings_that_fall_to_the_wildcard(self):
        rs = self.rs([zone("za", sq(0, 0, 10, 10))], [rule("r1", "za", index="*", value=5000)])
        base = {"*": 7000, "house": 9000}
        self.assertEqual(rs.item("default_heights_mm", "a", self.P, base, "house", "*"), 9000)
        self.assertEqual(rs.item("default_heights_mm", "b", self.P, base, "barn", "*"), 5000)
        self.assertEqual(set(rs.hits), {"b"})

    def test_table_overridden_entry_rule(self):
        za, zb = zone("za", sq(0, 0, 10, 10), order=1), zone("zb", sq(0, 0, 10, 10), order=2)
        rs = self.rs([za, zb], [rule("r1", "za", value=11000), rule("r2", "zb", value=12000)])
        self.assertEqual(rs.item("default_heights_mm", "k", self.P, {"*": 1, "house": 9000}, "house", "*"), 12000)
        self.assertEqual(rs.hits["k"], {"r2"})

    def test_silent_reads_record_nothing(self):
        rs = self.rs([zone("za", sq(0, 0, 10, 10))], [rule("r1", "za", "roof_allowance_mm", 1500, None)])
        with rs.silent():
            self.assertEqual(rs.value("roof_allowance_mm", "k", self.P, 1000), 1500)
        self.assertEqual(rs.hits, {})


# ---- minors and schema-level findings 4, 5, 6 --------------------------------------------------------------------------------
class TestSchema(unittest.TestCase):
    Z1 = zone("z1", sq(35, 95, 60, 120))

    def test_explicit_scalar_index_null_is_refused(self):
        o = rule("r1", "z1", "roof_allowance_mm", 1500, None)
        o["index"] = None
        self.assertIn("OPS_BAD_VALUE", codes(doc([self.Z1, o])))

    def test_removing_a_zone_alone_is_refused_as_orphaned_rules(self):
        d = Path(tempfile.mkdtemp())
        try:
            lay = d / "l.ops.jsonl"
            api.new_layer(lay, "t", "o3e_toy", "2026-12-13", ["tester"])
            api.append_ops(lay, [self.Z1, rule("r1", "z1")])
            with self.assertRaises(S.OpsError) as c:
                api.remove_op(lay, "z1")
            self.assertEqual(c.exception.code, "OPS_ORPHAN")
            api.append_ops(lay, [], remove_ids=["z1", "r1"])                         # zone and its rules together: allowed
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_mixed_zone_and_sculpt_is_refused_by_the_static_writer_layer(self):
        from compiler.tests.test_terrain1 import stroke
        self.assertIn("OPS_TERRAIN_REFUSED", codes(doc([self.Z1, rule("r1", "z1"), stroke()])))
        self.assertNotIn("OPS_TERRAIN_REFUSED", codes(doc([self.Z1, rule("r1", "z1")])))
        d = Path(tempfile.mkdtemp())
        try:
            lay = d / "l.ops.jsonl"
            api.new_layer(lay, "t", "o3e_toy", "2026-12-13", ["tester"])
            api.append_ops(lay, [self.Z1])
            with self.assertRaises(S.OpsError) as c:
                api.append_op(lay, stroke())
            self.assertEqual(c.exception.code, "OPS_TERRAIN_REFUSED")
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_editor_channel_cannot_add_zone_or_rule(self):
        d = Path(tempfile.mkdtemp())
        try:
            lay = d / "l.ops.jsonl"
            api.new_layer(lay, "t", "o3e_toy", "2026-12-13", ["tester"])
            gate = lambda h, ops: None
            for o in (self.Z1, dict(self.Z1, order=3)):
                with self.assertRaises(S.OpsError) as c:
                    api.append_op(lay, o, gate=gate)
                self.assertEqual(c.exception.code, "OPS_NOT_EDITABLE")
            self.assertTrue(api.validate_op(self.Z1, gate=gate))
            with self.assertRaises(S.OpsError):
                api.append_ops(lay, [self.Z1], gate=gate)
            api.append_op(lay, self.Z1)                                              # the CLI / API (no window gate) still writes it
            api.append_op(lay, dict(A, id="n1", op="note", text="x"), gate=gate)      # other ops stay editable through the gate
            api.remove_op(lay, "n1", gate=gate)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_registry_pin_is_verified_when_the_registry_is_loaded(self):
        real = R.load
        try:
            def tampered(*a, **k):
                d = real(*a, **k)
                d["registry"]["core"][0]["doc"] += " tampered"
                return d
            S._KNOBS = None
            R.load = tampered
            self.assertIn("OPS_BAD_VALUE", codes(doc([self.Z1, rule("r1", "z1")])))
            S._KNOBS = None
            with self.assertRaises(S.OpsError) as c:
                S.zone_knobs()
            self.assertIn("pin", str(c.exception))
        finally:
            R.load = real
            S._KNOBS = None
        self.assertEqual(codes(doc([self.Z1, rule("r1", "z1")])), [])

    def test_registry_change_in_process_is_seen(self):
        S._KNOBS = None
        S.zone_knobs()
        sig, k = S._KNOBS
        S._KNOBS = (("stale",) * 3, {})                                              # an entry from an older registry is never served
        self.assertIn("default_heights_mm", S.zone_knobs())

    def test_scene_key_covers_resolver_registry_and_pin(self):
        base = merge.code_digest()
        for name in ("resolve.py", "registry.json", "registry.pin"):
            p = R.HERE / name
            orig = p.read_bytes()
            try:
                p.write_bytes(orig + b"\n")
                self.assertNotEqual(merge.code_digest(), base, name)
            finally:
                p.write_bytes(orig)
        self.assertEqual(merge.code_digest(), base)

    def test_zone_ring_is_rechecked_after_projection_and_rounding(self):
        from compiler.real import geodesy

        class Collapse:                                   # a projection that folds two vertices onto one mm point
            def __init__(self, epsg):
                pass

            def __call__(self, lon, lat):
                import numpy as np
                return np.array([round(float(v) / 1e3) for v in lon]) * 0.0 + 1.0, np.array([float(v) for v in lat]) * 0.0 + 2.0
        ring = [[100, 100], [200, 100], [200, 200], [100, 200]]
        d = S.Document({"schema": S.OPS_SCHEMA, "schema_version": 3, "layer": "t", "region": "o3e_toy", "coords": "wgs84_e7", "created": "2026-12-13",
                        "terms": S.TERMS_REF, "authors": ["tester"]}, [dict(A, id="z1", op="zone.set", geom={"ring": ring})])
        orig = geodesy.Wgs84ToRegion
        geodesy.Wgs84ToRegion = Collapse
        try:
            with self.assertRaises(S.OpsError) as c:
                bind.to_region_mm(d, 6347)
        finally:
            geodesy.Wgs84ToRegion = orig
        self.assertEqual(c.exception.code, "OPS_BAD_GEOMETRY")


# ---- finding 3: coverage (static per-site + runtime trap) ---------------------------------------------------------------------
def _tree(tmp_path) -> Path:
    import shutil as sh
    for sd in R.SCAN_DIRS:
        sh.copytree(R.REPO / sd, tmp_path / sd, ignore=sh.ignore_patterns("__pycache__", "tests"))
    return tmp_path


def test_static_raw_read_beside_the_scoped_call_in_the_same_file_fails(tmp_path):
    root = _tree(tmp_path)
    assert R.check(root=root) == []
    p = root / "compiler/real/scene_osm.py"
    p.write_text(p.read_text() + '\ndef _mutant(self):\n    return self.P["roof_allowance_mm"]\n')
    v = R.check(root=root)
    assert any("roof_allowance_mm" in m and "scene_osm.py" in m and "read raw" in m for m in v), v
    p.write_text(p.read_text().replace('return self.P["roof_allowance_mm"]', 'return self.P.get("default_heights_mm")'))
    assert any("default_heights_mm" in m and "scene_osm.py" in m and "read raw" in m for m in R.check(root=root))


class TrapRig(unittest.TestCase):
    """the toy scene built by the generic builder with the zone-scopable knobs wrapped in `resolve.Trap`: every read outside the resolver raises"""

    @classmethod
    def setUpClass(cls):
        U.SCRATCH.mkdir(parents=True, exist_ok=True)
        cls.root = Path(tempfile.mkdtemp(dir=U.SCRATCH, prefix="t_rules3trap_"))
        cls.region_path = toy.make_toy(cls.root)
        T1._strip_heights(cls.root)
        cls.region = json.loads(cls.region_path.read_text())
        cls.knobs = {k["id"] for k in R.load()["registry"]["core"] if R.zone_scopable(k)}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def build(self, mutant=None):
        from compiler.real import scene_osm
        region = dict(self.region)
        region["params"] = V.trap_params(self.region["params"], self.knobs)
        cls = scene_osm.OsmSceneBuilder
        if mutant is not None:
            orig = cls._plan_building_no

            class M(cls):
                def _plan_building_no(self, p):
                    mutant(self)
                    return orig(self, p)
            cls = M
        return cls(region, self.root).run()

    def test_the_real_builder_reads_zone_scopable_knobs_only_through_the_resolver(self):
        feats, _, _ = self.build()
        self.assertTrue(any(f.cls == "building" for f in feats))

    def test_second_raw_readers_are_caught_at_runtime(self):
        use = lambda v: (v + 1) if not isinstance(v, dict) else v["*"] + 1
        mutants = {
            "direct": lambda s: use(s.P["roof_allowance_mm"]),
            "get": lambda s: use(s.P.get("default_heights_mm")),
            "getattr": lambda s: use(getattr(s, "P")["roof_allowance_mm"]),
            "copy": lambda s: use(s.P.copy()["default_heights_mm"]),
            "dict": lambda s: use(dict(s.P)["roof_allowance_mm"]),
            "splat": lambda s: use({**s.P}["default_heights_mm"]),
            "alias": lambda s: (lambda q: use(q["roof_allowance_mm"]))(s.P),
            "items": lambda s: [use(v) for k, v in s.P.items() if k == "default_heights_mm"],
        }
        for name, m in mutants.items():
            with self.assertRaises(V.RawKnobRead, msg=name):
                self.build(m)


# ---- the toy compiles: findings 1 and 2 end to end ----------------------------------------------------------------------------
class Rig(unittest.TestCase):
    NAME = "rules3"
    BUILDINGS = None

    @classmethod
    def setUpClass(cls):
        U.SCRATCH.mkdir(parents=True, exist_ok=True)
        cls.root = Path(tempfile.mkdtemp(dir=U.SCRATCH, prefix=f"t_{cls.NAME}_"))
        saved = dict(toy.BUILDINGS)
        if cls.BUILDINGS:
            toy.BUILDINGS.update(cls.BUILDINGS)
        try:
            cls.region_path = toy.make_toy(cls.root)
        finally:
            toy.BUILDINGS.clear()
            toy.BUILDINGS.update(saved)
        T1._strip_heights(cls.root)
        cls.region = json.loads(cls.region_path.read_text())
        U.write_deny(cls.root, discs=[U.FAR_DISC])
        cls.base = cls.compile("base", cls.region_path)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    pin = classmethod(T1.Toy.pin.__func__)
    compile = classmethod(T1.Toy.compile.__func__)
    sig = staticmethod(T1.Toy.sig)
    height = staticmethod(T1.Toy.height)

    @classmethod
    def ops_report(cls, name):
        d = cls.root / f"out_{name}" / "ops_reports"
        return json.loads(sorted(d.glob("*.json"))[-1].read_text())

    def z_rule(self, res, k):
        return dict(res["recs"][k]["attributes"])["z_rule"]


class TestWarmCachePrivacy(Rig):
    def test_denylist_added_after_a_cached_compile_refuses_the_zone(self):
        ops = [zone("za", sq(35, 95, 55, 120)), rule("ra", "za", value=12000)]
        p = self.pin("warm", ops)
        self.compile("warm", p)                                                      # builds + caches the scene
        U.write_deny(self.root, discs=[U.NEAR_DISC])                                 # the denylist now covers building way/101
        try:
            with self.assertRaises(S.OpsError) as c:
                self.compile("warm", p)                                              # the scene comes from the cache: the verdict must not depend on it
            self.assertEqual(c.exception.code, "OPS_BAD_VALUE")
            self.assertNotIn("denied", str(c.exception).lower())
            self.assertNotIn("way/101", str(c.exception))
        finally:
            U.write_deny(self.root, discs=[U.FAR_DISC])
        self.compile("warm", p)                                                      # and with the denylist lifted the same compile passes


class TestHitsEndToEnd(Rig):
    def test_rule_for_another_table_entry_changes_nothing_and_is_not_authored(self):
        p = self.pin("shed", [zone("za", sq(35, 95, 55, 120)), rule("ra", "za", index="shed", value=20000)])      # way/101 is a "house"
        res = self.compile("shed", p)
        self.assertEqual(self.sig(res, "way/101"), self.sig(self.base, "way/101"))
        self.assertNotIn("zone_rule", self.z_rule(res, "way/101"))
        e = next(x for x in self.ops_report("shed")["ops"] if x["op"] == "ra")
        self.assertEqual((e["status"], e["applied_to"]), ("NO_EFFECT", 0))

    def test_overridden_rule_is_not_reported_as_applied(self):
        zs = [zone("za", sq(35, 95, 55, 120), order=1), zone("zb", sq(35, 95, 55, 120), order=2)]
        p = self.pin("over", zs + [rule("ra", "za", value=11000), rule("rb", "zb", value=12000)])
        res = self.compile("over", p)
        self.assertAlmostEqual(self.height(res, "way/101"), 12000, delta=100)
        st = {x["op"]: (x["status"], x["applied_to"]) for x in self.ops_report("over")["ops"] if x["op"] in ("ra", "rb")}
        self.assertEqual(st, {"ra": ("NO_EFFECT", 0), "rb": ("APPLIED", 1)})

    def test_height_edit_wins_over_a_rule_levels_edit_uses_the_scoped_allowance(self):
        ops = [zone("za", sq(35, 95, 70, 120)), rule("ra", "za", "roof_allowance_mm", 2500, None),
               dict(A, id="b1", op="building.set", target={"key": "way/101"}, set={"height_mm": 15000}),
               dict(A, id="b2", op="building.set", target={"key": "way/102"}, set={"levels": 2})]
        res = self.compile("edits", self.pin("edits", ops))
        self.assertAlmostEqual(self.height(res, "way/101"), 15000, delta=100)       # explicit height_mm: the rule is not used (not a hit, no zone token)
        self.assertNotIn("zone_rule", self.z_rule(res, "way/101"))
        self.assertAlmostEqual(self.height(res, "way/102"), 2 * self.region["params"]["storey_height_mm"] + 2500, delta=100)
        self.assertIn("zone_rule", self.z_rule(res, "way/102"))
        rep = {x["op"]: x for x in self.ops_report("edits")["ops"]}
        self.assertEqual(rep["b2"]["requested_height_mm"], 2 * self.region["params"]["storey_height_mm"] + 2500)      # the report resolves the same way
        self.assertNotIn("b1", rep["ra"].get("feature_keys", []))
        self.assertEqual(rep["ra"]["feature_keys"], ["way/102"])


class TestSharedWalls(Rig):
    NAME = "walls"
    BUILDINGS = {"way/102": (52, 100, 64, 114)}                                      # shares the whole wall x=52 with way/101

    def test_two_rule_changed_buildings_sharing_a_wall_are_refused(self):
        p = self.pin("wall", [zone("za", sq(35, 95, 70, 120)), rule("ra", "za", value=12000)])        # both way/101 and way/102 fall in the zone
        with self.assertRaises(S.OpsError) as c:
            self.compile("wall", p)
        self.assertEqual(c.exception.code, "OPS_NEIGHBOUR_CHANGED")

    def test_one_rule_changed_building_and_a_non_exempt_neighbour(self):
        p = self.pin("wall1", [zone("za", sq(35, 95, 50, 120)), rule("ra", "za", value=12000)])       # only way/101 is in the zone
        try:
            res = self.compile("wall1", p)
        except S.OpsError as e:
            self.assertEqual(e.code, "OPS_NEIGHBOUR_CHANGED")                         # the unchanged neighbour changed (shared wall levels): refused by the baseline comparison
        else:
            self.assertEqual(self.sig(res, "way/102"), self.sig(self.base, "way/102"))     # or it is bit-identical
