"""VERIFY-5: every probe of the VERIFY-4 review (research/places/verify1/REVIEW1.md, probes in research/places/verify1/probes/) is a committed test.

FAIL-FIRST DISCIPLINE: the probe tests are written against the PUBLIC surface that exists at the pre-fix commit as well (C.verify, D.Delta, M.Files,
RP.build_baseline, REC.attach), so they run on a `git archive` of the pre-fix HEAD and FAIL there (a false ACCEPT, or a Delta that constructs); after the
fix they pass. Tests named `control_*` are positive controls that must pass on both trees where the API allows. The few tests that need a new API are
marked in their docstring "NEW API" (they error on the old tree; they are not counted as fail-first evidence).

Every mutant is a VALID release (manifest re-hashed by mutations.write_mutant), so only the verifier can catch it."""
import copy
import glob
import inspect
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

os.environ["O3E_VERIFY_TEST_PRODUCER"] = "1"

from compiler import canon                                           # noqa: E402
from compiler.coordinates import LocalFrame                          # noqa: E402
from compiler.ops import sculpt as SC                                # noqa: E402
from compiler.tests.test_verify import ToyBase                       # noqa: E402
from compiler.verify import compare as C, delta as D, laws as L, mutations as M, recipe as RP, record as REC, release as R   # noqa: E402

HAS_LAYER_OPS = "layer_ops" in inspect.signature(C.verify).parameters


def codes(v):
    return sorted({x.code for x in v.violations})


class V5Base(ToyBase):
    """toy builds + mutation helpers shared by the V5 and V7 test classes (no tests here)"""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.mut = cls.root / "v5mut"
        cls.mut.mkdir()
        cls.r1 = R.load_release(cls.b1)
        cls.frame = LocalFrame.from_record(cls.r0.frame_record)
        cls.covered = sorted(o for o in cls.r1.owners("features.arrow")
                             if cls.r0.records[("features.arrow", o)].fields["positions_q"] != cls.r1.records[("features.arrow", o)].fields["positions_q"])
        cls.n = 0

    # ---- helpers -----------------------------------------------------------------------------------------------------------------------
    def mk(self, src, fn):
        type(self).n += 1
        f = M.Files(src)
        fn(f)
        d = self.mut / f"m{type(self).n}"
        M.write_mutant(f, d)
        return d

    def vf(self, delta, layered=None, base=None, **kw):
        """verify; the layer ops are supplied for a real producer (NEW API kwarg, only when the verifier has it)"""
        if HAS_LAYER_OPS and delta.producer["name"] not in ("test", "none"):
            kw.setdefault("layer_ops", self.layer_ops_bytes())
        return C.verify(base or self.r0, layered or self.b1, delta, **kw)

    def jedit(self, f, prod, edit):
        doc = json.loads(f.get(prod))
        edit(doc)
        f.put(prod, canon.canonical_bytes(doc))

    def feat_edit(self, f, fn):
        fa, _ = M._features(f)
        recs = M._recs(fa)
        fn(recs)
        M._write_features(f, fa, recs)

    def rec_of(self, recs, owner):
        for r in recs:
            if ("F", r["class"], f"{r['external_keys'][0][0]}\x1f{r['external_keys'][0][1]}") == owner:
                return r
        raise KeyError(owner)

    def move_local(self, rec, i, de=0.0, dn=0.0, dz=0.0):
        q = np.asarray(rec["positions_q"], np.int64).reshape(-1, 3)
        e = self.frame.ecef_q_to_local(q[i:i + 1]) + np.array([[de, dn, dz]])
        rec["positions_q"][3 * i:3 * i + 3] = [int(x) for x in np.asarray(self.frame.local_to_ecef_q(e)).ravel()]

    def sculpt_delta_ok(self, producer="test", **kw):
        return self.sculpt_delta(producer=producer, **kw)



class V5(V5Base):
    # ---- controls ------------------------------------------------------------------------------------------------------------------------
    def test_control_sculpt_accepted_test_producer(self):
        v = self.vf(self.sculpt_delta())
        self.assertEqual(v.status, "ACCEPT", [x.to_record() for x in v.violations[:3]])
        self.assertGreaterEqual(v.stats["covered_changed"], 4)

    @unittest.skipUnless(HAS_LAYER_OPS, "NEW API: layer_ops")
    def test_control_sculpt_accepted_real_producer_with_layer_ops(self):
        """NEW API: under the REAL producer ceiling (closure digest, layer digest, region recomputed from the layer) the genuine sculpt is ACCEPT"""
        v = self.vf(self.sculpt_delta(producer="terrain.sculpt"))
        self.assertEqual(v.status, "ACCEPT", [x.to_record() for x in v.violations[:3]])

    # ---- H1: provenance observation freed beyond digests ----------------------------------------------------------------------------------
    def _prov_edit(self, edit):
        base = {r["feature_id"]: r for r in json.loads((self.b0 / "provenance.json").read_bytes())["features"]}

        def e(doc):
            for r in doc["features"]:
                if r != base[r["feature_id"]]:
                    edit(r["observations"][0])
                    return
            raise AssertionError("no covered provenance record")
        return self.mk(self.b1, lambda f: self.jedit(f, "provenance.json", e))

    def test_h1_p1_licence_laundering_test_producer(self):
        def edit(ob):
            ob["body"]["provenance"]["licence_id"] = "PROPRIETARY-NO-REDISTRIBUTION"
            ob["body"]["provenance"]["attribution"] = ""
            ob["body"]["attributes"] = [a if a[0] != "material" else ["material", "water"] for a in ob["body"]["attributes"]]
            ob["provenance"] = "sha256:" + "0" * 64
        v = self.vf(self.sculpt_delta(), self._prov_edit(edit))
        self.assertNotEqual(v.status, "ACCEPT")

    def test_h1_p1_licence_laundering_sculpt_producer(self):
        def edit(ob):
            ob["body"]["provenance"]["licence_id"] = "PROPRIETARY-NO-REDISTRIBUTION"
        v = self.vf(self.sculpt_delta(producer="terrain.sculpt"), self._prov_edit(edit))
        self.assertNotEqual(v.status, "ACCEPT")

    def test_h1_each_non_geometry_field_of_an_observation_is_not_free(self):
        edits = {
            "licence_id": lambda ob: ob["body"]["provenance"].__setitem__("licence_id", "X-1"),
            "attribution": lambda ob: ob["body"]["provenance"].__setitem__("attribution", "someone else"),
            "source_id": lambda ob: ob["body"]["provenance"].__setitem__("source_id", "other"),
            "terms": lambda ob: ob["body"]["provenance"].__setitem__("terms", ["none@1"]),
            "processing": lambda ob: ob["body"]["provenance"]["processing"].append("laundering@1"),
            "role": lambda ob: ob.__setitem__("role", "supporting"),
            "external_key": lambda ob: ob.__setitem__("external_key", ["a", "b"]),
            "body.material": lambda ob: ob["body"].__setitem__("attributes", [a if a[0] != "material" else ["material", "water"] for a in ob["body"]["attributes"]]),
            "body.class_note": lambda ob: ob["body"].__setitem__("attributes", [a if a[0] != "class_note" else ["class_note", "x"] for a in ob["body"]["attributes"]]),
            "body.kind": lambda ob: ob["body"].__setitem__("kind", "OBSERVED"),
        }
        for name, ed in edits.items():
            with self.subTest(field=name):
                v = self.vf(self.sculpt_delta(), self._prov_edit(ed))
                self.assertNotEqual(v.status, "ACCEPT", name)

    def test_h1_observation_id_is_the_hash_of_its_body(self):
        """the id is freed (a moved owner re-hashes), but it must stay the content hash of its body: a consistent-looking foreign id is refused"""
        def edit(ob):
            ob["observation_id"] = "obs-" + "1" * 64

        def feat(recs):
            pass
        d = self._prov_edit(edit)
        v = self.vf(self.sculpt_delta(), d)
        self.assertNotEqual(v.status, "ACCEPT")

    def test_h1_declared_attr_in_provenance_must_equal_the_feature(self):
        """NEW API: the declared height-derived attribute may change in the geometry observation only to the value the feature carries"""
        def edit(ob):
            ob["body"]["attributes"] = [[a[0], a[1] + 1] if a[0] == "z_inferred_permille" and isinstance(a[1], int) else a for a in ob["body"]["attributes"]]
        v = self.vf(self.sculpt_delta(), self._prov_edit(edit))
        self.assertNotEqual(v.status, "ACCEPT")

    # ---- H2: law parameter ceilings -----------------------------------------------------------------------------------------------------
    def test_h2_tolerance_beyond_the_ceiling_is_refused_by_the_delta(self):
        for producer in ("test", "terrain.sculpt"):
            with self.subTest(producer=producer), self.assertRaises(D.DeltaError):
                self.sculpt_delta(producer=producer, tol_um=5_000_000)

    def test_h2_p2b_sideways_move_with_huge_tolerance_never_accepted(self):
        def e(recs):
            r = self.rec_of(recs, self.covered[0])
            self.move_local(r, len(r["positions_q"]) // 6, de=3.0)
        d = self.mk(self.b1, lambda f: self.feat_edit(f, e))
        for producer in ("test", "terrain.sculpt"):
            with self.subTest(producer=producer):
                try:
                    delta = self.sculpt_delta(producer=producer, tol_um=5_000_000)
                except D.DeltaError:
                    continue                                    # refused at construction: fine
                self.assertNotEqual(self.vf(delta, d).status, "ACCEPT")

    def test_h2_control_p2a_sideways_move_with_default_tolerance_rejected(self):
        def e(recs):
            r = self.rec_of(recs, self.covered[0])
            self.move_local(r, len(r["positions_q"]) // 6, de=3.0)
        d = self.mk(self.b1, lambda f: self.feat_edit(f, e))
        v = self.vf(self.sculpt_delta(), d)
        self.assertIn("LAW_XY", codes(v))

    def test_h2_region_larger_than_the_selector_is_refused(self):
        for producer in ("test", "terrain.sculpt"):
            with self.subTest(producer=producer), self.assertRaises(D.DeltaError):
                self.sculpt_delta(producer=producer, region_scale=3.0)

    def test_h2_p2d_far_vertex_with_widened_region_never_accepted(self):
        def e(recs):
            r = self.rec_of(recs, self.covered[0])
            q = np.asarray(r["positions_q"], np.int64).reshape(-1, 3)
            e3 = self.frame.ecef_q_to_local(q)
            c = e3.mean(axis=0)
            i = int(np.argmax(((e3[:, :2] - c[:2]) ** 2).sum(axis=1)))
            self.move_local(r, i, dz=5.0)
        d = self.mk(self.b1, lambda f: self.feat_edit(f, e))
        self.assertEqual(self.vf(self.sculpt_delta(), d).status, "REJECT")              # control: region = selector -> LAW_REGION
        try:
            wide = self.sculpt_delta(region_scale=1000.0)
        except D.DeltaError:
            return
        self.assertNotEqual(self.vf(wide, d).status, "ACCEPT")

    def test_h2_freeing_attributes_that_are_not_height_derived_is_refused(self):
        for attrs in (["material", "level", "class_note"], ["material"]):
            for producer in ("test", "terrain.sculpt"):
                with self.subTest(attrs=attrs, producer=producer), self.assertRaises(D.DeltaError):
                    self.sculpt_delta(producer=producer, attrs=attrs)

    def test_h2_attrs_without_a_bound_kind_are_refused(self):
        d = self.sculpt_delta()
        e = d.entries[0]
        bad = {**e.params}
        bad.pop("attr_kinds")
        with self.assertRaises(D.DeltaError):
            D.Delta(d.layer, d.baseline_recipe, d.producer, [D.Entry(e.selector, e.products, e.law, bad)])
        wrong = {**e.params, "attr_kinds": {k: "max" for k in e.params["attrs"]}}
        with self.assertRaises(D.DeltaError):
            D.Delta(d.layer, d.baseline_recipe, d.producer, [D.Entry(e.selector, e.products, e.law, wrong)])

    def test_h2_p2f_material_change_on_a_covered_owner_never_accepted(self):
        def e(recs):
            r = self.rec_of(recs, self.covered[0])
            r["attributes"] = [a if a[0] != "material" else ["material", "water"] for a in r["attributes"]]
        d = self.mk(self.b1, lambda f: self.feat_edit(f, e))
        self.assertNotEqual(self.vf(self.sculpt_delta(), d).status, "ACCEPT")           # control (the material is not declared): also rejected on the old tree
        with self.assertRaises(D.DeltaError):
            self.sculpt_delta(producer="terrain.sculpt", attrs=sorted(__import__("compiler.real.terrain", fromlist=["x"]).HEIGHT_DERIVED) + ["material"])

    @unittest.skipUnless(HAS_LAYER_OPS, "NEW API: layer_ops")
    def test_h2_region_must_come_from_the_layer(self):
        """NEW API: a selector polygon three times the stroke support (area ceiling not hit) is refused: the verifier recomputes the support from the layer ops"""
        # scale the whole polygon (selector and region) about its centroid: consistent entry, but not what the layer's strokes allow
        d = self._scaled_sculpt_delta(3.0)
        v = self.vf(d)
        self.assertEqual(v.status, "REFUSE")
        self.assertIn("DELTA_INVALID", codes(v))

    def _scaled_sculpt_delta(self, k):
        d = self.sculpt_delta(producer="terrain.sculpt")
        e = d.entries[0]
        mp = e.selector["polygon_mm"]                                        # VERIFY-9: a ring (this toy helper) or a multipolygon (parts -> rings -> points)
        mp = [[mp]] if isinstance(mp[0][0], int) else mp
        allp = np.asarray([pt for part in mp for ring in part for pt in ring], float)
        c = allp.mean(axis=0)
        big = [[[[int(round(x)), int(round(y))] for x, y in (c + (np.asarray(ring, float) - c) * k)] for ring in part] for part in mp]
        ent = D.Entry({**e.selector, "polygon_mm": big}, e.products, e.law, {**e.params, "region_mm": big})
        return D.Delta(d.layer, d.baseline_recipe, d.producer, [ent], *(["none"] if hasattr(d, "baseline_ops") else []))

    @unittest.skipUnless(HAS_LAYER_OPS, "NEW API: layer_ops")
    def test_h2_real_producer_without_layer_ops_is_refused(self):
        v = C.verify(self.r0, self.b1, self.sculpt_delta(producer="terrain.sculpt"))
        self.assertEqual(v.status, "REFUSE")

    def test_h2_test_producer_needs_the_environment_guard(self):
        """L3"""
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("O3E_VERIFY_TEST_PRODUCER", None)
            with self.assertRaises(D.DeltaError):
                self.sculpt_delta()

    # ---- H3: baseline bound to the recipe ---------------------------------------------------------------------------------------------------
    def test_h3_p4_baseline_that_already_contains_the_experiment_is_not_accepted(self):
        v = C.verify(R.load_release(self.b1), self.b1, self.sculpt_delta())
        self.assertNotEqual(v.status, "ACCEPT")
        self.assertIn("BASELINE", codes(v))

    def test_h3_layer_label_instead_of_digest(self):
        d = self.sculpt_delta()
        bad = D.Delta("sculpt", d.baseline_recipe, d.producer, d.entries)
        v = self.vf(bad)
        self.assertNotEqual(v.status, "ACCEPT")
        self.assertIn("DELTA_LAYER", codes(v))

    def test_h3_layer_digest_of_another_layer(self):
        d = self.sculpt_delta()
        v = self.vf(D.Delta("sha256:" + "0" * 64, d.baseline_recipe, d.producer, d.entries))
        self.assertIn("DELTA_LAYER", codes(v))

    def test_h3_empty_delta_with_layer_none_but_layered_build_has_ops(self):
        v = C.verify(self.r0, self.b1)
        self.assertIn("DELTA_LAYER", codes(v))
        self.assertEqual(C.verify(self.r0, self.b0).status, "ACCEPT")          # control: two builds without ops

    def test_h3_recipe_digest_is_checked(self):
        d = self.sculpt_delta()
        v = self.vf(D.Delta(d.layer, "flagoff", d.producer, d.entries))
        self.assertNotEqual(v.status, "ACCEPT")
        self.assertIn("DELTA_BINDING", codes(v))

    def test_h3_closure_digest_is_checked_for_a_real_producer(self):
        d = self.sculpt_delta(producer="terrain.sculpt")
        bad = D.Delta(d.layer, d.baseline_recipe, {**d.producer, "closure_digest": "sha256:" + "0" * 64}, d.entries)
        v = self.vf(bad)
        self.assertNotEqual(v.status, "ACCEPT")

    def test_h3_baseline_ops_is_checked(self):
        d = self.sculpt_delta()
        d.baseline_ops = "sha256:" + "0" * 64
        v = self.vf(d)
        self.assertNotEqual(v.status, "ACCEPT")
        self.assertIn("BASELINE", codes(v))

    def test_h3_persistent_workspace_never_returns_a_stale_baseline(self):
        """the review's probe_recipe: three configurations through ONE persistent workspace; each baseline must be the build of ITS configuration"""
        from compiler.tests.test_terrain3 import Toy3
        ws = self.root / "ws_stale"
        Toy3.root, Toy3.region = self.root, self.region
        rp = Toy3.pin.__func__(Toy3, "rcp", [self.stroke])
        for lw in (3000, 3100, 3200):
            reg = json.loads(Path(rp).read_text())
            reg["params"]["lane_width_mm"] = lw
            p = self.root / f"rcp_{lw}.region.json"
            p.write_text(json.dumps(reg))
            rel, _ = RP.build_baseline(p, self.root / "rcp.ops.jsonl", ws, self.root)
            got = json.loads((Path(rel) / "manifest.json").read_bytes())["config"]["params"]["lane_width_mm"]
            self.assertEqual(got, lw, f"stale baseline: asked lane_width_mm={lw}, got {got}")

    @unittest.skipUnless(hasattr(RP, "check_baseline_release"), "NEW API")
    def test_h3_a_stale_release_is_refused_by_the_recipe_check(self):
        """NEW API"""
        base = RP.baseline_region(copy.deepcopy(self.region))
        base["params"]["lane_width_mm"] = 3333
        with self.assertRaises(RP.StaleBaseline):
            RP.check_baseline_release(self.b0, base, None)
        base["params"]["lane_width_mm"] = self.r0.manifest["config"]["params"]["lane_width_mm"]
        RP.check_baseline_release(self.b0, base, None)                                   # control
        with self.assertRaises(RP.StaleBaseline):
            RP.check_baseline_release(self.b1, base, None)                               # the layered build as a "baseline"

    # ---- M1: sidecar list order ---------------------------------------------------------------------------------------------------------------
    def _swap(self, product, key):
        def e(doc):
            doc[key][0], doc[key][1] = doc[key][1], doc[key][0]
        return self.mk(self.b0, lambda f: self.jedit(f, product, e))

    def test_m1_p3a_provenance_features_order(self):
        self.assertNotEqual(C.verify(self.r0, self._swap("provenance.json", "features")).status, "ACCEPT")

    def test_m1_p3b_ownership_owners_order(self):
        self.assertNotEqual(C.verify(self.r0, self._swap("ownership.json", "owners")).status, "ACCEPT")

    def test_m1_p3c_materials_assignments_order(self):
        self.assertNotEqual(C.verify(self.r0, self._swap("materials.json", "assignments")).status, "ACCEPT")

    def test_m1_p3d_ownership_stacked_order(self):
        self.assertNotEqual(C.verify(self.r0, self._swap("ownership.json", "stacked")).status, "ACCEPT")

    def test_m1_provenance_relations_and_attribution_order(self):
        for key in ("relations", "attribution"):
            doc = json.loads((self.b0 / "provenance.json").read_bytes())
            if len(doc[key]) < 2:
                continue
            with self.subTest(key=key):
                self.assertNotEqual(C.verify(self.r0, self._swap("provenance.json", key)).status, "ACCEPT")

    def test_m1_lists_without_a_writer_rule_digest_their_order(self):
        """markings junction_zones / sources and bridges lists have no sort in their writers: their order is a compared record (not in the toy: unit test of _partition)"""
        def part(zones):
            rel = R.Release(self.b0)
            R._partition(rel, "x.json", {"junction_zones": zones}, {"junction_zones": lambda r: ("R", "z", r["id"])})
            return rel.records[("x.json", ("G", "junction_zones#order"))].digest()
        a, b = [{"id": "a"}, {"id": "b"}], [{"id": "b"}, {"id": "a"}]
        self.assertNotEqual(part(a), part(b))
        self.assertEqual(part(a), part(list(a)))

    def test_m1_control_canonical_renumbering_of_nothing_accepts(self):
        self.assertEqual(C.verify(self.r0, self.b0).status, "ACCEPT")

    # ---- M2: cross-product consistency ----------------------------------------------------------------------------------------------------------
    def test_m2_features_only_z_change_is_not_accepted(self):
        def e(recs):
            r = self.rec_of(recs, self.covered[0])
            self.move_local(r, len(r["positions_q"]) // 6, dz=0.004)             # 4 mm in z, features.arrow only: every law is satisfied per artefact
        d = self.mk(self.b1, lambda f: self.feat_edit(f, e))
        v = self.vf(self.sculpt_delta(), d)
        self.assertNotEqual(v.status, "ACCEPT")

    def test_m2_collision_only_z_change_is_not_accepted(self):
        def e(f):
            h, V, T, st = M._col(f)
            o = self.covered[0]
            c = self.r1.records[("collision.o3col", o)].values["corners"].reshape(-1, 3)[0]
            origin = np.array(h["frame_record"]["origin_q"], np.int64)
            v = int(np.flatnonzero((V == (c - origin)).all(axis=1))[0])
            V = V.copy()
            V[v, 2] += 40
            M._put_col(f, h, V, T, st)
        d = self.mk(self.b1, e)
        self.assertNotEqual(self.vf(self.sculpt_delta(), d).status, "ACCEPT")

    def test_m2_glb_only_z_change_is_not_accepted(self):
        o = self.covered[0]

        def e(f):
            j, vb, arrs = M._glb(f, "visual.glb")
            fid = self.r1.feature_by_owner[o]["feature_id"]
            ni = [i for i, nd in enumerate(j["nodes"]) if nd["name"] == fid][0]
            ai = j["meshes"][j["nodes"][ni]["mesh"]]["primitives"][0]["attributes"]["POSITION"]
            bv = j["accessors"][ai]["bufferView"]
            a = np.frombuffer(vb[bv], "<f4").copy().reshape(-1, 3)
            lo, hi = a.min(axis=0), a.max(axis=0)
            row = int(np.flatnonzero((a[:, 1] > lo[1]) & (a[:, 1] < hi[1]))[0])
            a[row, 1] = np.nextafter(a[row, 1], np.float32(np.inf))
            vb[bv][:] = a.tobytes()
            M._put_glb(f, "visual.glb", j, vb)
        d = self.mk(self.b1, e)
        self.assertNotEqual(self.vf(self.sculpt_delta(), d).status, "ACCEPT")

    def test_m2_control_genuine_sculpt_is_consistent(self):
        v = self.vf(self.sculpt_delta())
        self.assertEqual(v.status, "ACCEPT")
        self.assertNotIn("CROSS_PRODUCT", codes(v))

    # ---- M3: L-OWNGEOM-Z -----------------------------------------------------------------------------------------------------------------------
    def _geom_case(self):
        b = sorted(o for o in self.r0.owners("features.arrow") if o[1] == "building" and len(self.r0.records[("features.arrow", o)].values["positions_q"]) >= 24)[0]
        q = self.r0.records[("features.arrow", b)].values["positions_q"].reshape(-1, 3)
        z = self.frame.ecef_q_to_local(q)[:, 2]
        base = [int(i) for i in np.flatnonzero(z <= z.min() + 0.01)]
        top = [int(i) for i in np.flatnonzero(z > z.min() + 0.01)]
        return b, base, top

    def _geom_check(self, edit, base_override=None, tol=None):
        b, base, top = self._geom_case()
        d = self.mk(self.b0, lambda f: self.feat_edit(f, lambda recs: edit(self.rec_of(recs, b), base, top)))
        rm = R.load_release(d)
        key = "/".join(str(x) for x in b)
        params = {"classes": ["building"], "base": {key: base_override if base_override is not None else base}}
        if tol is not None:
            params["tol_um"] = tol
        ctx = L.Ctx(self.r0, rm)
        law = L.LAWS["L-OWNGEOM-Z"]
        return law.check(ctx, b, "features.arrow", self.r0.records[("features.arrow", b)], rm.records[("features.arrow", b)], params)

    def test_m3_positive_upper_vertices_move_in_z(self):
        def edit(r, base, top):
            for i in top:
                self.move_local(r, i, dz=1.5)
        self.assertEqual([x.code for x in self._geom_check(edit)], [])

    def test_m3_negative_upper_vertex_sideways(self):
        def edit(r, base, top):
            self.move_local(r, top[0], de=50.0)
        self.assertIn("LAW_XY", [x.code for x in self._geom_check(edit)])

    def test_m3_negative_sideways_even_when_a_big_tolerance_is_declared(self):
        with self.assertRaises(D.DeltaError):
            D.Delta(self.ops_digest(), RP.digest(), {"name": "test", "version": "1", "closure_digest": "n/a"},
                    [D.Entry({"keys": [["building", "s", "k"]]}, (), "L-OWNGEOM-Z", {"classes": ["building"], "base": {"F/building/s\x1fk": [0]}, "tol_um": 5_000_000})])

    def test_m3_negative_base_vertex_moved(self):
        def edit(r, base, top):
            self.move_local(r, base[0], dz=0.5)
        self.assertIn("LAW_BASE", [x.code for x in self._geom_check(edit)])

    def test_m3_negative_one_sided_wall(self):
        """one wall: the top vertices rise, ONE base vertex follows (a bent wall foot): the foot is frozen"""
        def edit(r, base, top):
            for i in top:
                self.move_local(r, i, dz=1.0)
            self.move_local(r, base[len(base) // 2], dz=1.0)
        self.assertIn("LAW_BASE", [x.code for x in self._geom_check(edit)])

    def test_m3_negative_declared_base_misses_the_lowest_vertex(self):
        def edit(r, base, top):
            self.move_local(r, top[0], dz=1.0)
        res = self._geom_check(edit, base_override=sorted(set(range(0, 40)) - set(self._geom_case()[1]))[:4])
        self.assertIn("LAW_BASE", [x.code for x in res])

    def test_m3_negative_no_declared_base_for_the_owner(self):
        b, base, top = self._geom_case()
        ctx = L.Ctx(self.r0, self.r0)
        res = L.LAWS["L-OWNGEOM-Z"].check(ctx, b, "features.arrow", self.r0.records[("features.arrow", b)], self.r0.records[("features.arrow", b)],
                                          {"classes": ["building"], "base": {"F/building/other\x1fk": [0]}})
        self.assertIn("LAW_BASE", [x.code for x in res])

    def test_m3_rules_producer_cannot_declare_the_law_yet(self):
        with self.assertRaises(D.DeltaError):
            D.Delta(self.ops_digest(), RP.digest(), {"name": "rules", "version": "1", "closure_digest": "c"},
                    [D.Entry({"keys": [["building", "s", "k"]]}, (), "L-OWNGEOM-Z", {"classes": ["building"], "base": {"F/building/s\x1fk": [0]}})])

    # ---- M4: strict types and duplicate inputs ---------------------------------------------------------------------------------------------------
    def test_m4_p5_schema_version_true(self):
        d = self.mk(self.b0, lambda f: f.man.__setitem__("schema_version", True))
        self.assertNotEqual(C.verify(self.r0, d).status, "ACCEPT")

    def test_m4_p6_duplicate_conflicting_input(self):
        def e(f):
            osm = [i for i in f.man["inputs"] if i.get("name") == "osm"][0]
            f.man["inputs"].insert(f.man["inputs"].index(osm), dict(osm, size=osm["size"] + 1, provenance="sha256:" + "1" * 64))
        self.assertNotEqual(C.verify(self.r0, self.mk(self.b0, e)).status, "ACCEPT")

    def test_m4_static_manifest_keys_compared_by_type(self):
        def e(f):
            f.man["region"] = f.man["region"]
            f.man["frame"]["record"] = f.man["frame"]["record"]
        # a bool where an int stands in a compared static part: use `terms` (any int value) when present, else the config params
        def e2(f):
            P = f.man["config"]["params"]
            k = next(k for k, v in P.items() if type(v) is int and v == 1 or type(v) is int and v == 0)
            P[k] = bool(P[k])
        try:
            d = self.mk(self.b0, e2)
        except StopIteration:
            self.skipTest("no 0/1 parameter in the toy config")
        self.assertNotEqual(C.verify(self.r0, d).status, "ACCEPT")

    # ---- L-items ------------------------------------------------------------------------------------------------------------------------------------
    def test_l1_p7_glb_defaulted_key_removed(self):
        def e(f):
            j, vb, arrs = M._glb(f, "visual.glb")
            j["meshes"][0]["primitives"][0].pop("mode")
            M._put_glb(f, "visual.glb", j, vb)
        self.assertNotEqual(C.verify(self.r0, self.mk(self.b0, e)).status, "ACCEPT")

    def test_l2_seam_counts_uncovered_owners(self):
        """a covered vertex that moves away from a vertex of an UNCOVERED owner opens a seam: the coincidence group includes every owner"""
        import types
        q0 = np.array([[1, 2, 3], [4, 5, 6]], np.int64)
        q1 = np.array([[1, 2, 3 + 100], [4, 5, 6]], np.int64)                 # covered owner A moves vertex 0
        other = np.array([[1, 2, 3], [7, 8, 9]], np.int64)                     # uncovered owner B keeps a vertex at A's old place
        mk = lambda a: types.SimpleNamespace(values={"positions_q": a})            # noqa: E731
        A, B = ("F", "terrain", "a"), ("F", "building", "b")
        ctx = L.Ctx.__new__(L.Ctx)
        ctx.r0 = types.SimpleNamespace(records={("features.arrow", A): mk(q0), ("features.arrow", B): mk(other)})
        ctx.r1 = types.SimpleNamespace(records={("features.arrow", A): mk(q1), ("features.arrow", B): mk(other)})
        out = L.LAWS["L-ZONLY"].post(ctx, [(A, 0)], None)
        self.assertTrue(any(x.code == "LAW_SEAM" for x in out), out)

    def test_l4_stacked_pieces_are_bounded(self):
        import types
        rec = lambda p: types.SimpleNamespace(fields={"pieces": str(p), "min_separation_mm_approx": "s"}, values={"tree": {"pieces": p, "min_separation_mm_approx": 5}})  # noqa: E731
        ctx = types.SimpleNamespace(moved_by_str=lambda s: {"topology": False, "m": 2, "n": 9, "dmax_mm": 10.0, "dz_mm": 10.0}, piece_budget=lambda: 10, pending={}, ran=set())
        owner = ("R", "stacked", "F/a/x", "F/b/y", 0)
        out = L.LAWS["L-DERIVED-OWN"].check(ctx, owner, "ownership.json", rec(5), rec(5000), {})
        self.assertTrue(any(x.code == "LAW_DERIVED" and x.field == "pieces" for x in out), out)
        self.assertEqual(L.LAWS["L-DERIVED-OWN"].check(ctx, owner, "ownership.json", rec(5), rec(9), {}), [])

    def test_l5_attach_asserts_the_core_digest_and_never_leaves_a_half_directory(self):
        d = self.sculpt_delta()
        v = self.vf(d)
        r1 = R.load_release(self.b1)
        blk = REC.make_block(v, d, self.r0, r1)
        with self.assertRaises(REC.BlockError):
            REC.attach(self.b0, blk, self.root / "att_wrong")               # a block made for another layered manifest
        dest_root = self.root / "att_crash"
        with mock.patch("os.link", side_effect=RuntimeError("disk full")), mock.patch("shutil.copyfile", side_effect=RuntimeError("disk full")):
            with self.assertRaises(RuntimeError):
                REC.attach(self.b1, blk, dest_root)
        self.assertEqual([p for p in dest_root.iterdir()] if dest_root.exists() else [], [])        # nothing named like a release is left
        dest = REC.attach(self.b1, blk, dest_root)                           # and a later attach works
        self.assertTrue((dest / "manifest.json").is_file())

    def test_l6_time_cap_applies_to_decoding(self):
        v = C.verify(self.b0, self.b0, None, time_cap_s=0.0)
        self.assertNotEqual(v.status, "ACCEPT")
        self.assertIn("TIME_CAP", codes(v))

    def test_l7_delta_encoding_is_unique(self):
        d = self.sculpt_delta()
        e = d.entries[0]
        explicit = D.Entry(e.selector, tuple(sorted(L.LAWS[e.law].free_products)), e.law, e.params)
        mp = e.selector["polygon_mm"]
        was_ring = isinstance(mp[0][0], int)
        mp = [[mp]] if was_ring else mp
        rot = list(mp[0][0])
        rot = rot[2:] + rot[:2]
        rmp = [[rot[::-1]] + mp[0][1:]] + mp[1:]                          # the first exterior rotated and reversed (a clockwise ring from another start)
        rmp = rmp[0][0] if was_ring else rmp
        rev = D.Entry({**e.selector, "polygon_mm": rmp}, (), e.law, {**e.params, "region_mm": rmp, "classes": list(reversed(e.params["classes"]))})
        a = D.Delta(d.layer, d.baseline_recipe, d.producer, [e]).digest()
        self.assertEqual(a, D.Delta(d.layer, d.baseline_recipe, d.producer, [explicit]).digest())
        self.assertEqual(a, D.Delta(d.layer, d.baseline_recipe, d.producer, [rev]).digest())

    def test_l8_height_derived_attribute_change_is_judged(self):
        """the old test of this name passed on both branches. A height-derived attribute planted on a covered owner: refused when undeclared, judged by its bound when declared"""
        def e(recs):
            r = self.rec_of(recs, self.covered[0])
            for a in r["attributes"]:
                if a[0] == "z_inferred_permille":
                    a[1] += 400
        d = self.mk(self.b1, lambda f: self.feat_edit(f, e))
        none = self.sculpt_delta(attrs=[])
        v = self.vf(none, d)
        self.assertNotEqual(v.status, "ACCEPT")
        self.assertIn("LAW_FIELD", codes(v))
        v2 = self.vf(self.sculpt_delta(), d)                                  # declared: the bound (1/n per moved vertex) refuses a +400 permille jump
        self.assertNotEqual(v2.status, "ACCEPT")

    def test_l10_verdict_digest_binds_both_manifests(self):
        a = C.verify(self.b0, self.b0)
        b = self.vf(self.sculpt_delta())
        self.assertEqual((a.status, b.status), ("ACCEPT", "ACCEPT"))
        self.assertNotEqual(a.digest(), b.digest())
        self.assertIn("bound", a.to_record())


if __name__ == "__main__":
    unittest.main()
