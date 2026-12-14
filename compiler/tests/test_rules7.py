"""RULES-7 (research/places/rules1/FIX_NOTES3.md): rule layers are EXPERIMENTAL with the narrowest sound scope (until VERIFY-1).
Run: TMPDIR=/tmp nice <venv python> -m pytest -p no:cacheprovider compiler/tests/test_rules7.py"""
import copy
import json
import shutil
import tempfile
import types
import unittest
from pathlib import Path

import numpy as np

from compiler.ops import api, merge, toy
from compiler.ops import schema as S
from compiler.rules import registry as R
from compiler.tests import test_rules1 as T1
from compiler.tests import test_rules3 as T3
from compiler.tests import test_rules5 as T5
from compiler.tests.test_rules1 import A, codes, doc, rule, sq, zone

BSET = dict(A, id="b1", op="building.set", target={"key": "way/101"}, set={"height_mm": 15000})
MSET = dict(A, id="m1", op="material.set", target={"key": "way/101"}, part="walls", set={"material": "o3e.mat.concrete"})
TSET = dict(A, id="t1", op="tree.set", target={"key": "tree/1"}, set={"height_mm": 5000})
NOTE = dict(A, id="n1", op="note", text="hello")
MARK = dict(A, id="k1", op="review-mark", area={"bbox": [0, 0, 10, 10]}, text="x")


def zr():
    return [zone("z1", sq(35, 95, 55, 120)), rule("r1", "z1", value=12000)]


# ---- (1) exclusivity at the static validator / writers ----------------------------------------------------------------------------------------
class TestExclusive(unittest.TestCase):
    def test_every_explicit_feature_op_next_to_a_rule_layer_is_refused_with_a_typed_code(self):
        for extra in (BSET, MSET, TSET):
            c = codes(doc(zr() + [extra]))
            self.assertIn("OPS_RULES_REFUSED", c, extra["op"])

    def test_notes_and_review_marks_are_allowed(self):
        self.assertNotIn("OPS_RULES_REFUSED", codes(doc(zr() + [NOTE, MARK])))

    def test_terrain_family_uses_the_same_helper_and_keeps_its_code(self):
        sc = dict(A, id="s1", op="terrain.sculpt")
        for ops in ([sc, BSET], [sc, zone("z1", sq(35, 95, 55, 120))]):
            r = S.experimental_exclusive(ops)
            self.assertIsNotNone(r)
            self.assertEqual(r[0], "OPS_TERRAIN_REFUSED")
        self.assertEqual(S.experimental_exclusive(zr() + [BSET])[0], "OPS_RULES_REFUSED")
        self.assertIsNone(S.experimental_exclusive([sc, NOTE, MARK]))
        self.assertIsNone(S.experimental_exclusive(zr() + [NOTE, MARK]))
        self.assertIsNone(S.experimental_exclusive([BSET, MSET, TSET]))                    # no experimental op: ordinary layers are untouched
        self.assertIsNone(S.experimental_exclusive(zr() + [BSET], skipped={"b1"}))          # a dropped (warn_skip) op does not count

    def test_merge_uses_the_one_helper(self):
        import inspect
        self.assertIn("experimental_exclusive", inspect.getsource(merge.Ctx.apply_terrain))
        self.assertIn("experimental_exclusive", inspect.getsource(merge.Ctx.apply_rules))
        self.assertIn("experimental_exclusive", inspect.getsource(S._check_rules))
        self.assertIsNone(S.experimental_exclusive([dict(A, id="s1", op="terrain.sculpt"), BSET], static=True))      # terrain + feature op: plan-time only, unchanged

    def test_the_writer_refuses_a_mixed_batch_and_a_later_append(self):
        tmp = Path(tempfile.mkdtemp(dir=T3.U.SCRATCH if T3.U.SCRATCH.exists() else None))
        try:
            lay = tmp / "a.ops.jsonl"
            api.new_layer(lay, "t", "o3e_toy", "2026-12-13", ["tester"])
            with self.assertRaises(S.OpsError) as c:
                api.append_ops(lay, zr() + [BSET])
            self.assertEqual(c.exception.code, "OPS_RULES_REFUSED")
            api.append_ops(lay, zr())
            with self.assertRaises(S.OpsError) as c:
                api.append_ops(lay, [MSET])
            self.assertEqual(c.exception.code, "OPS_RULES_REFUSED")
            api.append_ops(lay, [NOTE])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class TestNoTargetExemptionInARuleLayer(unittest.TestCase):
    """collect(): with a rule set installed the target_keys skip is off, so an explicitly targeted feature that changed is a refusal (fail closed even if a writer let one through)"""
    setUpClass = classmethod(T5.TestExactExemption.setUpClass.__func__)
    tearDownClass = classmethod(T5.TestExactExemption.tearDownClass.__func__)

    def run_collect(self, rules, targets):
        c = merge.Ctx.__new__(merge.Ctx)
        op = dict(A, id="r1", op="rule.set")
        c.runtime, c.tree_ops, c.surface_ops, c.sculpt = [], {}, {}, []
        c.doc = types.SimpleNamespace(ops=[op])
        c.ops, c.skipped, c.rules, c.target_keys, c.block = {"r1": op}, {}, rules, set(targets), {}
        return c.collect(list(self.ruled.values()), list(self.base.values()))

    def test_a_targeted_changed_feature_is_exempt_without_rules_and_refused_with_rules(self):
        targets = {"way/101", "way/102"}                                       # both changed in the fixture (102 through the shared wall level)
        self.assertEqual(self.run_collect(None, targets), [])
        probs = self.run_collect(types.SimpleNamespace(hits={}), targets)
        self.assertTrue(probs)
        self.assertTrue(all(p["code"] == "OPS_NEIGHBOUR_CHANGED" for p in probs))


# ---- (2) the scene key carries the admission mechanism ------------------------------------------------------------------------------------
class TestSceneKey(unittest.TestCase):
    def test_isolation_py_is_in_the_scene_key(self):
        self.assertIn("isolation.py", merge.ADMISSION_MODULES)
        tmp = Path(tempfile.mkdtemp())
        try:
            (tmp / "ops").mkdir()
            (tmp / "rules").mkdir()
            for p in (Path(merge.__file__).parent).glob("*.py"):
                shutil.copy(p, tmp / "ops" / p.name)
            real = Path(merge.__file__).resolve().parents[1] / "rules" / "isolation.py"
            shutil.copy(real, tmp / "rules" / "isolation.py")
            old = merge.__file__
            merge.__file__ = str(tmp / "ops" / "merge.py")
            try:
                k0 = merge.code_digest()
                (tmp / "rules" / "isolation.py").write_bytes(real.read_bytes() + b"\n# an isolation-only change\n")
                k1 = merge.code_digest()
            finally:
                merge.__file__ = old
            self.assertNotEqual(k0, k1)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


# ---- (3) own_change_only: exact fields, bit-exact geometry ---------------------------------------------------------------------------------
class TestOwnChange(unittest.TestCase):
    setUpClass = classmethod(T5.TestExactExemption.setUpClass.__func__)
    tearDownClass = classmethod(T5.TestExactExemption.tearDownClass.__func__)

    def pair(self):
        return self.base["way/101"], self.ruled["way/101"]

    def var(self, b, **kw):
        f = copy.copy(b)
        for k, v in kw.items():
            setattr(f, k, v)
        return f

    def test_the_real_rule_change_is_accepted(self):
        a, b = self.pair()
        self.assertTrue(merge.own_change_only(a, b))
        self.assertTrue(set(k for k in set(a.attrs) | set(b.attrs) if a.attrs.get(k) != b.attrs.get(k)) <= merge.DECLARED_FIELDS)

    def test_appearance_and_prefix_fields_are_refused(self):
        a, b = self.pair()
        for k in ("roof_colour", "roof_template", "facade_kind", "z_other", "roof_pieces"):
            self.assertFalse(merge.own_change_only(a, self.var(b, attrs=dict(b.attrs, **{k: "x"}))), k)
        for k in sorted(merge.DECLARED_FIELDS):                                      # exact names still pass
            self.assertTrue(merge.own_change_only(a, self.var(b, attrs=dict(b.attrs, **{k: "x"}))), k)

    def test_an_upper_vertex_moved_sideways_is_refused(self):
        a, b = self.pair()
        v = b.verts.copy()
        up = np.nonzero(np.rint(v[:, 2] * 1000.0).astype(np.int64) != int(a.attrs["base_mm"]))[0]
        self.assertTrue(len(up))
        v[up[0], 0] += 50.0
        self.assertFalse(merge.own_change_only(a, self.var(b, verts=v)))

    def test_changed_connectivity_with_the_same_base_vertices_is_refused(self):
        a, b = self.pair()
        t = b.tris.copy()
        t[[0, -1]] = t[[-1, 0]]
        if np.array_equal(t, b.tris):
            t = t[:, ::-1].copy()
        self.assertFalse(merge.own_change_only(a, self.var(b, tris=t)))
        self.assertFalse(merge.own_change_only(a, self.var(b, tris=b.tris[:-1])))

    def test_negative_zero_is_not_positive_zero(self):
        a, b = self.pair()
        v = b.verts.copy()
        zero = np.nonzero(v[:, 0] == 0.0)[0]
        if not len(zero):                                                           # force a +0.0 coordinate pair in both
            a = self.var(a, verts=np.where(a.verts == a.verts[0, 0], 0.0, a.verts))
            b = self.var(b, verts=np.where(b.verts == b.verts[0, 0], 0.0, b.verts))
            v = b.verts.copy()
            zero = np.nonzero(v[:, 0] == 0.0)[0]
        self.assertTrue(merge.own_change_only(a, b))
        v[zero[0], 0] = -0.0
        self.assertFalse(merge.own_change_only(a, self.var(b, verts=v)))

    def test_a_base_vertex_height_change_is_refused(self):
        a, b = self.pair()
        v = b.verts.copy()
        base = np.nonzero(np.rint(v[:, 2] * 1000.0).astype(np.int64) == int(a.attrs["base_mm"]))[0]
        v[base[0], 2] += 0.0004                                                      # still rounds to the same mm: the bits differ
        self.assertFalse(merge.own_change_only(a, self.var(b, verts=v)))


# ---- (4) flags off: the decorator opens no rule file ----------------------------------------------------------------------------------------
class TestLazySnapshot(unittest.TestCase):
    def count(self):
        n, orig = [0], R.Snapshot.__init__

        def counting(self, *a, **k):
            n[0] += 1
            orig(self, *a, **k)
        R.Snapshot.__init__ = counting
        self.addCleanup(setattr, R.Snapshot, "__init__", orig)
        return n

    def test_decorator_reads_nothing_until_asked(self):
        n = self.count()

        @R.pinned_call
        def f():
            return 1
        self.assertEqual(f(), 1)
        self.assertEqual(n[0], 0)

        @R.pinned_call
        def g():
            return R.snapshot().digest, R.snapshot().digest
        a, b = g()
        self.assertEqual((a, n[0]), (b, 1))                                         # read once, on first use, one snapshot for the whole call

    def test_eager_pinned_is_unchanged(self):
        n = self.count()
        with R.pinned() as snap:
            self.assertIs(R.snapshot(), snap)
        self.assertEqual(n[0], 1)


class TestFlagsOffTouchesNoRuleFile(T3.Rig):
    NAME = "rules7f"

    def test_a_layer_free_compile_creates_no_snapshot(self):
        n, orig = [0], R.Snapshot.__init__

        def counting(self, *a, **k):
            n[0] += 1
            orig(self, *a, **k)
        R.Snapshot.__init__ = counting
        try:
            self.compile("off", self.region_path)
        finally:
            R.Snapshot.__init__ = orig
        self.assertEqual(n[0], 0)


if __name__ == "__main__":
    unittest.main()
