"""RULES-5 (research/places/rules1/DESIGN.md section 11, FIX_NOTES2.md): isolated-building scope of zone rules, one registry snapshot, editor removals, trap / scan mutants.
Run: TMPDIR=/tmp nice <venv python> -m pytest -p no:cacheprovider compiler/tests/test_rules5.py   (a few minutes: toy compiles; two real-data tests skip when the data root lacks the regions)"""
import copy
import json
import os
import pickle
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pytest
import shapely

from compiler.ops import api, merge, toy
from compiler.ops import schema as S
from compiler.real import pipeline_real as PR
try:
    from compiler.rules import isolation
except ImportError:                                  # a tree without RULES-5 (the fail-first run on a git archive of HEAD): the tests that need it fail one by one
    isolation = None
from compiler.rules import registry as R
from compiler.rules import resolve as V
from compiler.tests import test_rules1 as T1
from compiler.tests import test_rules3 as T3
from compiler.tests.test_rules1 import A, rule, sq, zone, codes, doc

DATA = Path("/home/tecnagamer/open3dearth-data")


# ---- the isolation predicate (the mesher's own block builder) ---------------------------------------------------------------------------
def box(x0, y0, x1, y1):
    return shapely.box(x0, y0, x1, y1)


class TestIsolationPredicate(unittest.TestCase):
    def test_separate_touching_and_chained_footprints(self):
        a, b, c = box(0, 0, 10, 10), box(10, 0, 20, 10), box(20, 0, 30, 10)         # a|b share a wall, b|c share a wall, a and c share nothing
        self.assertEqual(isolation.block_sizes([a, box(40, 0, 50, 10)]), [1, 1])
        self.assertEqual(isolation.block_sizes([a, b]), [2, 2])
        self.assertEqual(isolation.block_sizes([a, b, c]), [3, 3, 3])                 # a and c are linked THROUGH b: pairwise checks miss this, the block does not
        self.assertEqual(isolation.block_sizes([a, c]), [1, 1])

    def test_corner_touch_counts_and_the_lattice_is_one_millimetre(self):
        self.assertEqual(isolation.block_sizes([box(0, 0, 10, 10), box(10, 10, 20, 20)]), [2, 2])            # a single shared corner couples the walls
        self.assertEqual(isolation.block_sizes([box(0, 0, 10, 10), box(10.0004, 0, 20, 10)]), [2, 2])         # 0.4 mm apart: the same lattice vertex
        self.assertEqual(isolation.block_sizes([box(0, 0, 10, 10), box(10.002, 0, 20, 10)]), [1, 1])          # 2 mm apart: different vertices
        self.assertEqual(isolation.block_sizes([box(0, 0, 10, 10), box(5, 10, 8, 20)]), [1, 1])               # a T junction shares no vertex (the mesher does not couple it either)

    def test_it_is_the_meshers_own_block_builder(self):
        from compiler.real import buildings_detail as BD
        gs = [box(0, 0, 10, 10), box(10, 0, 20, 10), box(40, 0, 50, 10), box(50, 10, 60, 20)]
        blocks, excl = BD.blocks_of(gs, frozenset())
        self.assertEqual(excl, [])
        self.assertEqual(sorted(len(g) for g in blocks), [2, 2])
        self.assertEqual(isolation.block_sizes(gs), [2, 2, 2, 2])


# ---- the exact exemption: own height-derived fields only ----------------------------------------------------------------------------------------
TERRACE = {"way/102": (52, 100, 64, 114)}                                           # shares the whole wall x=52 with way/101
CHAIN = {"way/102": (52, 100, 64, 114), "way/103": (64, 100, 76, 114)}              # 101|102|103: 101 and 103 are linked only through 102


class TestExactExemption(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from compiler.real import scene_osm
        T3.U.SCRATCH.mkdir(parents=True, exist_ok=True)
        cls.root = Path(tempfile.mkdtemp(dir=T3.U.SCRATCH, prefix="t_rules5ex_"))
        saved = dict(toy.BUILDINGS)
        toy.BUILDINGS.update(TERRACE)
        try:
            cls.region_path = toy.make_toy(cls.root)
        finally:
            toy.BUILDINGS.clear()
            toy.BUILDINGS.update(saved)
        T1._strip_heights(cls.root)
        cls.region = json.loads(cls.region_path.read_text())
        cls.base = {f.key: f for f in scene_osm.OsmSceneBuilder(cls.region, cls.root).run()[0] if f.cls == "building"}
        b = scene_osm.OsmSceneBuilder(cls.region, cls.root)
        b._rules = V.RuleSet.from_ops([zone("za", sq(35, 95, 50, 120)), rule("ra", "za", value=6000)])         # way/101 only: 9 m -> 6 m, a level strictly inside way/102 (9 m) wall
        cls.ruled = {f.key: f for f in b.run()[0] if f.cls == "building"}
        cls.hits = dict(b._rules.hits)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def test_the_fixture_forces_a_changed_wall_on_the_untouched_neighbour(self):
        self.assertEqual(set(self.hits), {"way/101"})
        self.assertFalse(merge.same_feature(self.base["way/101"], self.ruled["way/101"]))
        self.assertFalse(merge.same_feature(self.base["way/102"], self.ruled["way/102"]))       # way/102's shared wall gained a level: a REAL change of a non-hit neighbour
        a, b = self.base["way/102"], self.ruled["way/102"]
        self.assertEqual(dict(a.attrs), dict(b.attrs))                                         # ... in its mesh only
        self.assertNotEqual(a.tris.shape, b.tris.shape)

    def test_own_change_only_accepts_the_declared_fields_and_rejects_everything_else(self):
        a, b = self.base["way/101"], self.ruled["way/101"]
        self.assertTrue(merge.own_change_only(a, b))

        def variant(**attrs):
            f = copy.copy(b)
            f.attrs = dict(b.attrs, **attrs)
            return f
        self.assertFalse(merge.own_change_only(a, variant(material="concrete")))             # an attribute outside the height families
        self.assertFalse(merge.own_change_only(a, variant(base_mm=a.attrs["base_mm"] + 1)))
        shifted = copy.copy(b)
        shifted.verts = b.verts + np.array([0.002, 0.0, 0.0])                                    # footprint moved 2 mm
        self.assertFalse(merge.own_change_only(a, shifted))
        other = copy.copy(b)
        other.cls = "tree"
        self.assertFalse(merge.own_change_only(a, other))
        asr = copy.copy(b)
        asr.assertions = tuple((n, k if n == "height" else type(k)("INFERRED") if str(k) != "INFERRED" else type(k)("OBSERVED")) for n, k in b.assertions)
        self.assertFalse(merge.own_change_only(a, asr))                                        # a non-height assertion kind changed
        gone = copy.copy(b)
        gone.verts = b.verts[:0]
        self.assertFalse(merge.own_change_only(a, gone))


# ---- refusals of non-isolated buildings (toy compiles) ---------------------------------------------------------------------------------------
class TerraceRig(T3.Rig):
    NAME = "rules5t"
    BUILDINGS = TERRACE

    def refused(self, name, ops):
        with self.assertRaises(S.OpsError) as c:
            self.compile(name, self.pin(name, ops))
        self.assertEqual(c.exception.code, "OPS_NEIGHBOUR_CHANGED")
        msg = str(c.exception)
        self.assertNotIn("way/10", msg)                                                       # named by structure, never by feature key
        return msg


class TestTerraceRefusal(TerraceRig):
    def test_rule_changing_a_building_of_a_terrace_is_refused_by_structure(self):
        msg = self.refused("one", [zone("za", sq(35, 95, 50, 120)), rule("ra", "za", value=12000)])          # only way/101 in the zone
        self.assertIn("connected block of 2", msg)

    def test_both_buildings_in_the_zone_is_refused_too(self):
        self.assertIn("connected block of 2", self.refused("both", [zone("za", sq(35, 95, 70, 120)), rule("ra", "za", value=12000)]))

    def test_the_9m_to_12m_shared_level_case_is_an_explicit_refusal_not_a_comparison(self):
        # a neighbour whose own top stays 15 m still gets a split wall when the shared level moves 9 -> 12 m; RULES-3 compared (false refuse or luck), RULES-5 refuses by rule
        # RULES-7: the neighbour's explicit height edit can no longer share the layer (refused at the writers, test_rules7); the rule alone is the refusal case
        ops = [zone("za", sq(35, 95, 50, 120)), rule("ra", "za", value=12000)]
        self.assertIn("connected block of 2", self.refused("nb15", ops))

    def test_check_region_reports_the_blocked_buildings_in_zones_as_an_advisory(self):
        self.pin("adv", [zone("za", sq(35, 95, 70, 120)), rule("ra", "za", value=12000)])
        res = api.check_layer(self.root / "toy" / "adv.ops.jsonl", self.region, self.root)
        self.assertEqual(res["binding"]["rules"]["blocked_in_zones"], 2)                      # check cannot know the hits: it counts (advisory); the compile refuses

    def test_a_rule_that_changes_nothing_in_a_terrace_is_not_refused(self):
        res = self.compile("nohit", self.pin("nohit", [zone("za", sq(35, 95, 70, 120)), rule("ra", "za", index="shed", value=20000)]))      # no building selects "shed": no hit
        for k in ("way/101", "way/102"):
            self.assertEqual(self.sig(res, k), self.sig(self.base, k))


class TestChainRefusal(TerraceRig):
    NAME = "rules5c"
    BUILDINGS = CHAIN

    def test_two_changed_buildings_linked_only_through_a_third_are_refused(self):
        ops = [zone("za", sq(35, 95, 50, 120)), zone("zb", sq(65, 95, 90, 120)), rule("ra", "za", value=12000), rule("rb", "zb", value=13000)]       # way/101 and way/103
        self.assertIn("connected block of 3", self.refused("chain", ops))

    def test_zone_on_an_isolated_building_next_to_the_chain_still_works(self):
        res = self.compile("iso", self.pin("iso", [zone("za", sq(140, 150, 175, 185)), rule("ra", "za", value=15000)]))          # way/104 stands alone
        self.assertEqual(self.sig(res, "way/101"), self.sig(self.base, "way/101"))
        self.assertIn("zone_rule", self.z_rule(res, "way/104"))
        self.assertNotEqual(self.sig(res, "way/104"), self.sig(self.base, "way/104"))


# ---- ONE registry snapshot: scene key and pin validation -------------------------------------------------------------------------------------
class TestSnapshot(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        for n in R.Snapshot.NAMES + ("ratchet.json",):
            shutil.copy(R.HERE / n, self.tmp / n)
        self.here, R.HERE = R.HERE, self.tmp                                                   # the registry files are a SCRATCH copy: nothing here writes into the checkout
        S._KNOBS = None

    def tearDown(self):
        R.HERE = self.here
        S._KNOBS = None
        shutil.rmtree(self.tmp, ignore_errors=True)

    def edit_same_size(self, name, old, new):
        p = self.tmp / name
        st = os.stat(p)
        b = p.read_bytes()
        assert old in b and len(old) == len(new)
        p.write_bytes(b.replace(old, new, 1))
        os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))                                       # same size, same mtime, same inode: only the content differs

    def test_every_rule_defining_file_is_in_the_scene_key_including_constants(self):
        base = merge.code_digest()
        for name in R.Snapshot.NAMES:
            p = self.tmp / name
            orig = p.read_bytes()
            p.write_bytes(orig + (b"\n" if not name.endswith(".pin") else b"x"))
            self.assertNotEqual(merge.code_digest(), base, name)
            p.write_bytes(orig)
        self.assertEqual(merge.code_digest(), base)
        self.edit_same_size("constants.json", b'"exempt"', b'"exemps"')
        self.assertNotEqual(merge.code_digest(), base)                                         # content-keyed: a same-size edit with a restored mtime is seen

    def test_a_constants_only_change_is_refused_by_the_pin_and_changes_the_key(self):
        S.zone_knobs()
        base = merge.code_digest()
        p = self.tmp / "constants.json"
        j = json.loads(p.read_text())
        j["exempt"]["zz:ZZ"] = "unit"
        p.write_text(json.dumps(j, sort_keys=True, indent=1) + "\n")
        self.assertNotEqual(merge.code_digest(), base)
        with self.assertRaises(S.OpsError) as c:
            S.zone_knobs()
        self.assertIn("pin", str(c.exception))
        self.assertIn("OPS_BAD_VALUE", codes(doc([zone("z1", sq(35, 95, 60, 120)), rule("r1", "z1")])))

    def test_same_size_registry_edit_with_restored_mtime_is_not_served_from_a_stale_memo(self):
        self.assertIn("default_heights_mm", S.zone_knobs())                                    # memo filled
        self.edit_same_size("registry.json", b'"core"', b'"c0re"')
        with self.assertRaises(S.OpsError):                                                    # the content changed (and no longer matches the pin): refused, not served
            S.zone_knobs()

    def test_a_registry_file_change_between_two_reads_of_one_compile_is_not_seen(self):
        with R.pinned() as snap:
            key, knobs = merge.code_digest(), S.zone_knobs()
            self.edit_same_size("registry.json", b'"core"', b'"c0re"')                         # the file changes mid-compile
            self.assertEqual(merge.code_digest(), key)                                         # key and validation still read the same bytes
            self.assertIs(S.zone_knobs(), knobs)
            self.assertIs(R.snapshot(), snap)
        self.assertNotEqual(merge.code_digest(), key)                                          # the next compile sees the change

    def test_registry_reload_after_a_real_file_change(self):
        self.assertEqual(S.zone_knobs()["roof_allowance_mm"]["bounds"]["max"], R.load()["registry"]["core"][[x["id"] for x in R.load()["registry"]["core"]].index("roof_allowance_mm")]["bounds"]["max"])
        j = json.loads((self.tmp / "registry.json").read_text())
        k = next(x for x in j["core"] if x["id"] == "roof_allowance_mm")
        old = k["bounds"]["max"]
        k["bounds"]["max"] = old - 1
        (self.tmp / "registry.json").write_bytes(R.canon(j))
        (self.tmp / "registry.pin").write_text(R.digest(j, json.loads((self.tmp / "constants.json").read_text())) + "\n")      # a consistent edit: registry + pin
        self.assertEqual(S.zone_knobs()["roof_allowance_mm"]["bounds"]["max"], old - 1)                 # the changed FILE is re-read (no in-process memo of the old one)


class TestCompileTakesOneSnapshot(T3.Rig):
    NAME = "rules5s"

    def test_one_snapshot_per_compile(self):
        p = self.pin("snap", [zone("za", sq(35, 95, 55, 120)), rule("ra", "za", value=12000)])
        n, orig = [0], R.Snapshot.__init__

        def counting(self, *a, **k):
            n[0] += 1
            orig(self, *a, **k)
        R.Snapshot.__init__ = counting
        try:
            self.compile("snap", p)
        finally:
            R.Snapshot.__init__ = orig
        self.assertEqual(n[0], 1)


# ---- the editor channel cannot remove zone / rule ops -------------------------------------------------------------------------------------------
class TestEditorRemovals(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.lay = self.d / "l.ops.jsonl"
        api.new_layer(self.lay, "t", "o3e_toy", "2026-12-13", ["tester"])
        api.append_ops(self.lay, [zone("z1", sq(35, 95, 60, 120)), rule("r1", "z1"), dict(A, id="n1", op="note", text="x"), dict(A, id="n2", op="note", text="y")])
        self.gate = lambda h, ops: None
        self.sha = api.sha256_hex(self.lay.read_bytes())

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def refused(self, fn):
        with self.assertRaises(S.OpsError) as c:
            fn()
        self.assertEqual(c.exception.code, "OPS_NOT_EDITABLE")
        self.assertEqual(api.sha256_hex(self.lay.read_bytes()), self.sha)                     # nothing was written

    def test_remove_op_of_a_rule_or_a_zone(self):
        self.refused(lambda: api.remove_op(self.lay, "r1", gate=self.gate))
        self.refused(lambda: api.remove_op(self.lay, "z1", gate=self.gate))

    def test_removal_only_batches(self):
        self.refused(lambda: api.append_ops(self.lay, [], remove_ids=["r1"], gate=self.gate))
        self.refused(lambda: api.append_ops(self.lay, [], remove_ids=["r1", "z1"], gate=self.gate))               # a zone together with its rules
        self.refused(lambda: api.append_ops(self.lay, [], remove_ids=["n1", "r1"], gate=self.gate))               # mixed with an ordinary removal
        self.refused(lambda: api.append_ops(self.lay, [dict(A, id="n3", op="note", text="z")], remove_ids=["r1"], gate=self.gate))

    def test_ordinary_removals_through_the_gate_and_every_removal_without_it_still_work(self):
        api.remove_op(self.lay, "n1", gate=self.gate)
        api.append_ops(self.lay, [], remove_ids=["n2"], gate=self.gate)
        api.append_ops(self.lay, [], remove_ids=["z1", "r1"])                                   # the CLI / API: zone and rule removed together
        self.assertEqual(api.load_layer(self.lay)["ops"], [])


# ---- trap and scan mutants (a REGRESSION GUARD, not a security boundary: see FIX_NOTES2 residuals) ------------------------------------------------
class TestTrapMutants(unittest.TestCase):
    def test_pickle_and_copy_do_not_expose_the_wrapped_value(self):
        t = V.Trap("roof_allowance_mm", 1000)
        for dump in (pickle.dumps, lambda x: pickle.dumps(x, protocol=0), lambda x: pickle.dumps(x, protocol=2), lambda x: pickle.dumps(x, protocol=5)):
            with self.assertRaises(V.RawKnobRead):
                dump(t)
        with self.assertRaises(V.RawKnobRead):
            pickle.dumps({"P": {"k": t}})
        for dup in (copy.copy, copy.deepcopy):
            c = dup(t)
            self.assertIs(type(c), V.Trap)                                                       # a copy keeps the wrapper
            with self.assertRaises(V.RawKnobRead):
                c + 1
        self.assertEqual(V.base_value({"k": t}, "k"), 1000)                                      # the resolver's own read still works
        with self.assertRaises(V.RawKnobRead):
            t.__reduce_ex__(2)

    def test_the_params_copy_is_still_trapped_after_deepcopy(self):
        P = V.trap_params({"roof_allowance_mm": 1000, "other": 3}, {"roof_allowance_mm"})
        with self.assertRaises(V.RawKnobRead):
            copy.deepcopy(P)["roof_allowance_mm"] + 1


MUTANTS = {
    "getattr + computed key": ("compiler/real/scene_osm.py", 'def _m(self):\n    return getattr(self, "P")["roof_" + "allowance_mm"]\n', "roof_allowance_mm"),
    "getattr(P, 'get') call": ("compiler/real/scene_osm.py", 'def _m(self):\n    return getattr(self.P, "get")("default_heights_mm")\n', "default_heights_mm"),
    "f-string constant key": ("compiler/real/scene_osm.py", 'def _m(self):\n    return self.P[f"roof_allowance_mm"]\n', "roof_allowance_mm"),
}
ALIASES = {
    "aliased from-import, keyword key": ("compiler/real/geodesy.py", "from compiler.rules.resolve import base_value as bv\n\n\ndef _m(P):\n    return bv(P, knob='roof_allowance_mm')\n"),
    "module alias attribute": ("compiler/real/geodesy.py", "import compiler.rules.resolve as rr\n\n\ndef _m(P):\n    return rr.base_value(P, 'storey_height_mm')\n"),
    "getattr(resolve, 'base_value')": ("compiler/real/geodesy.py", "import compiler.rules.resolve as rr\n\n\ndef _m(P):\n    return getattr(rr, 'base_value')(P, 'x')\n"),
}


@pytest.mark.parametrize("name", sorted(MUTANTS))
def test_static_scan_mutants_are_caught(tmp_path, name):
    rel, code, knob = MUTANTS[name]
    root = T3._tree(tmp_path)
    assert R.check(root=root) == []
    p = root / rel
    p.write_text(p.read_text() + "\n" + code)
    assert any(knob in m and "read raw" in m for m in R.check(root=root)), R.check(root=root)


@pytest.mark.parametrize("name", sorted(ALIASES))
def test_base_value_outside_the_accessor_is_caught(tmp_path, name):
    rel, code = ALIASES[name]
    root = T3._tree(tmp_path)
    assert R.check(root=root) == []
    p = root / rel
    p.write_text(p.read_text() + "\n" + code)
    assert any("RAW-READ" in m and "base_value" in m for m in R.check(root=root)), R.check(root=root)


# ---- the predicate against the mesher on the real building sets ---------------------------------------------------------------------------------------
def _feature_blocks(feats, classes):
    """independent derivation from the OUTPUT meshes: connected components of the footprints by shared base-level 1 mm lattice vertices"""
    from compiler.real import meshing
    keys = {}
    for f in feats:
        if f.cls in classes and len(f.verts):
            kx, ky = meshing.lattice_key(f.verts[:, 0], f.verts[:, 1])
            keys.setdefault(f.key.split("#")[0], set()).update(zip(kx.tolist(), ky.tolist()))       # split parts (#partN, building under a deck) belong to their pand
    parent = {k: k for k in keys}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    owner = {}
    for k, ks in keys.items():
        for v in ks:
            o = owner.setdefault(v, k)
            if o != k:
                parent[find(k)] = find(o)
    comp = {}
    for k in keys:
        comp.setdefault(find(k), []).append(k)
    return {k: len(g) for g in comp.values() for k in g}


def _has_region(name):
    return (Path(__file__).resolve().parents[1] / "real/regions" / f"{name}.json").exists() and DATA.exists()


@pytest.mark.skipif(not _has_region("fellspoint_place3_pier1"), reason="real Fells data not available here")
def test_predicate_agrees_with_the_output_meshes_on_the_real_fells_building_set():
    from compiler.real import scene_osm, sources
    region = PR.load_region(Path(__file__).resolve().parents[1] / "real/regions/fellspoint_place3_pier1.json")
    b = scene_osm.OsmSceneBuilder(region, sources.SnapshotRoot(DATA))
    feats = b.run()[0]
    pred = isolation.level0([p for p in b.L0 if p.inp == "building"])
    bysize = {p.rec.key: pred[id(p)] for p in b.L0 if p.inp == "building"}
    out = _feature_blocks(feats, {"building"})
    assert bysize and set(out) <= set(bysize)
    assert {k: v for k, v in bysize.items() if k in out} == out
    full = isolation.level0(b.L0)                                       # with piers and portals included, a block can only grow
    assert all(full[id(p)] >= bysize[p.rec.key] for p in b.L0 if p.inp == "building")


@pytest.mark.skipif(not _has_region("rotterdam_slice1"), reason="real Rotterdam data not available here")
def test_predicate_agrees_with_the_output_meshes_on_the_real_rotterdam_building_set():
    from compiler.real import scene, sources
    region = PR.load_region(Path(__file__).resolve().parents[1] / "real/regions/rotterdam_slice1.json")
    b = scene.SceneBuilder(region, sources.SnapshotRoot(DATA))
    feats = b.run()[0]
    pieces = [p for p in b.levels[0] if p.inp == "bgt_pand"]
    pred = {p.rec.key: n for p, n in zip(pieces, isolation.block_sizes([p.geom for p in pieces]))}
    out = _feature_blocks(feats, {"building"})
    assert pred and set(out) <= set(pred)
    assert {k: v for k, v in pred.items() if k in out} == out
    assert any(v > 1 for v in pred.values()) and any(v == 1 for v in pred.values())      # the dense city set has both terraces and detached buildings
