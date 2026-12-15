"""VERIFY-7 (Part A): the structural fixes of REVIEW2 (research/places/verify1/REVIEW2.md, disposition at its end).

  S1  freed-field registry: a field a law frees names a derivation recomputed from features.arrow / the release and compared (laws.FREED, DERIVATIONS);
      a registry test refuses a freed field without one.
  S2  mechanism-off harness (class MechanismOff below): every verifier mechanism has a switch-off patch and a list of detector tests; with the patch on, at least
      one detector must FAIL (and with it off, all must pass). A mechanism that no test notices is a test-suite defect, found by this class, not by review.
  M-A / L-A / M-B / M-C / L-B / L-C / L-D / L-E / L-F: one test (class V7) each; every negative asserts the SPECIFIC code and uses a consistent re-hash
  (observation id, features.arrow, manifest.observations, identity.assignment) so that only the mechanism it names can catch it.

Every mutant is a VALID release (mutations.write_mutant re-hashes the manifest)."""
import json
import os
import time
import unittest
from contextlib import ExitStack, contextmanager
from pathlib import Path
from unittest import mock

import numpy as np
from compiler.coordinates import ENU_TOL

os.environ["O3E_VERIFY_TEST_PRODUCER"] = "1"

from compiler import canon                                                            # noqa: E402
from compiler.tests.test_verify_v5 import V5Base, V5, codes                           # noqa: E402
from compiler.verify import (cache as CA, ceilings as CE, compare as C, delta as D, laws as L, mutations as M, release as R)    # noqa: E402


def fields(v, code):
    return sorted({x.field for x in v.violations if x.code == code})


class V7(V5Base):
    # ---- helpers -----------------------------------------------------------------------------------------------------------------------------
    def moved_idx(self, owner=None):
        o = owner or self.covered[0]
        q0 = self.r0.records[("features.arrow", o)].values["positions_q"].reshape(-1, 3)
        q1 = self.r1.records[("features.arrow", o)].values["positions_q"].reshape(-1, 3)
        return [int(i) for i in np.flatnonzero((q0 != q1).any(axis=1))]

    def cons_obs_edit(self, f, owner, body_edit=None, new_id=None):
        """edit the geometry observation of `owner` in provenance.json and propagate its NEW id everywhere it is named (features.arrow, manifest.observations,
        identity.assignment): a CONSISTENT re-hash, so only the verifier's own mechanism can notice"""
        fid = self.r1.feature_by_owner[owner]["feature_id"]
        doc = json.loads(f.get("provenance.json"))
        rec = next(r for r in doc["features"] if r["feature_id"] == fid)
        ob = rec["observations"][0]
        old = ob["observation_id"]
        if body_edit:
            body_edit(ob["body"])
        new = new_id or "obs-" + canon.hex_of(canon.digest_obj(ob["body"]))
        ob["observation_id"] = new
        f.put("provenance.json", canon.canonical_bytes(doc))

        def fe(recs):
            r = self.rec_of(recs, owner)
            r["observations"] = [new if x == old else x for x in r["observations"]]
        self.feat_edit(f, fe)
        man = f.man
        man["observations"] = sorted(new if x == old else x for x in man["observations"])
        man["identity"]["assignment"] = sorted([[new if a == old else a, b] for a, b in man["identity"]["assignment"]])

    def mut_prov(self, body_edit, new_id=None, feat=None):
        def go(f):
            self.cons_obs_edit(f, self.covered[0], body_edit, new_id)
            if feat:
                self.feat_edit(f, lambda recs: feat(self.rec_of(recs, self.covered[0])))
        return self.mk(self.b1, go)

    # ================================================================ S1: the freed-field registry ====================================================
    def test_s1_registry_has_a_derivation_for_every_freed_field(self):
        self.assertEqual(L.registry_problems(), [])
        for ff in L.FREED:
            if ff.kind == "recomputed":
                self.assertIn(ff.derivation, L.DERIVATIONS, ff)
            else:
                self.assertIn(ff.derivation, L.LAW_DERIVATIONS, ff)
        self.assertEqual({ff.derivation for ff in L.FREED if ff.kind == "recomputed"}, set(L.DERIVATIONS))      # no orphan derivation either

    def test_s1_freed_field_without_a_derivation_is_refused(self):
        bad = L.FREED + (L.FreedField("features.arrow", r"attr:material", "D_NOT_THERE"),)
        self.assertTrue(L.registry_problems(bad))
        with mock.patch.object(L, "FREED", bad):
            v = self.vf(self.sculpt_delta())
        self.assertEqual(v.status, "REFUSE")
        self.assertEqual(codes(v), ["FREED_REGISTRY"])

    def test_s1_every_changed_freed_field_of_the_genuine_sculpt_is_registered_and_derived(self):
        v = self.vf(self.sculpt_delta())
        self.assertEqual(v.status, "ACCEPT")
        names = set(self.sculpt_delta().entries[0].params["attrs"])
        seen = set()
        for (p, o), a in self.r0.records.items():
            b = self.r1.records.get((p, o))
            if b is None:
                continue
            for f in L._diff_fields(a, b):
                ff = L.freed_match(p, o, f, names)
                if ff is not None:
                    seen.add(ff.derivation)
        self.assertGreaterEqual(len(seen), 5, seen)
        ran = set(v.stats["derivations"])
        for name in seen:
            self.assertIn(name, ran | L.LAW_DERIVATIONS, name)
        self.assertEqual(ran - L.LAW_DERIVATIONS, set(L.DERIVATIONS))                      # every recomputed derivation was performed for the covered owner

    def test_s1_a_freed_derivation_that_did_not_run_is_flagged(self):
        real = L.run_derivations

        def skip_obs_ids(ctx, owner, params):
            with mock.patch.dict(L.DERIVATIONS, {"D_OBS_IDS": lambda *a: []}):
                out = real(ctx, owner, params)
            ctx.ran.discard((owner, "D_OBS_IDS"))
            return out
        with mock.patch.object(L, "run_derivations", skip_obs_ids):
            v = self.vf(self.sculpt_delta())
        self.assertEqual(v.status, "REJECT")
        self.assertIn("FREED_NOT_DERIVED", codes(v))

    def test_s1_supporting_observations_and_other_fields_are_never_free(self):
        o = ("F", "terrain", "s\x1fk")
        attrs = {"z_inferred_permille"}
        free = ["obs.ids", "obs.0.positions_q", "obs.0.assertions", "obs.0.attr:z_inferred_permille"]
        for f in free:
            self.assertIsNotNone(L.freed_match("provenance.json", o, f, attrs), f)
        for f in ("obs.1.positions_q", "obs.1.assertions", "obs.1.attr:z_inferred_permille", "obs.2.rest", "obs.0.rest", "obs.0.assertion_names", "obs.0.attr:material",
                  "obs.0.attr_order", "obs.n", "obs.10.positions_q", "licence_id"):
            self.assertIsNone(L.freed_match("provenance.json", o, f, attrs), f)
        self.assertIsNone(L.freed_match("provenance.json", o, "obs.0.attr:z_inferred_permille", set()))              # an undeclared attribute is not free

    # ================================================================ M-A: provenance positions bound to the feature ==============================
    def test_a2_provenance_positions_claim_the_baseline_geometry(self):
        base = json.loads((self.b0 / "provenance.json").read_bytes())
        fid = self.r1.feature_by_owner[self.covered[0]]["feature_id"]
        r0 = {r["feature_id"]: r for r in base["features"]}
        # feature ids differ between builds only by the ledger; the toy builds share a namespace, so the covered feature's baseline digest is found by owner
        old = next(r for r in base["features"] if self.r0.feature_by_owner[self.covered[0]]["feature_id"] == r["feature_id"])["observations"][0]["body"]["positions_q"]
        self.assertNotEqual(old, self.r1.prov_obs[self.covered[0]][0]["body"]["positions_q"])
        d = self.mut_prov(lambda b: b.__setitem__("positions_q", old))
        v = self.vf(self.sculpt_delta(), d)
        self.assertEqual(v.status, "REJECT")
        self.assertEqual(fields(v, "CROSS_PRODUCT"), ["obs.0.positions_q"])
        self.assertEqual(r0[fid]["feature_id"], fid)

    def test_a2b_provenance_positions_arbitrary_digest(self):
        d = self.mut_prov(lambda b: b.__setitem__("positions_q", "sha256:" + "ab" * 32))
        v = self.vf(self.sculpt_delta(), d)
        self.assertEqual(v.status, "REJECT")
        self.assertEqual(fields(v, "CROSS_PRODUCT"), ["obs.0.positions_q"])

    # ================================================================ L-A: assertions ================================================================
    def _flip(self, kind):
        return "OBSERVED" if kind != "OBSERVED" else "INFERRED"

    def test_a3_assertion_kind_of_an_undeclared_aspect_changes_consistently(self):
        """footprint kind flipped in the observation AND the feature, id re-hashed: the producer declares only `height`"""
        def body(b):
            b["assertions"] = [[n, self._flip(k) if n == "footprint" else k] for n, k in b["assertions"]]

        def feat(r):
            r["assertions"] = [[n, self._flip(k) if n == "footprint" else k] for n, k in r["assertions"]]
        d = self.mut_prov(body, feat=feat)
        v = self.vf(self.sculpt_delta(), d)
        self.assertEqual(v.status, "REJECT")
        self.assertIn(("LAW_FIELD", "assertions"), {(x.code, x.field) for x in v.violations})

    def test_a3c_feature_assertions_differ_from_the_observation(self):
        """the DECLARED aspect (height) flipped in features.arrow only: the geometry observation (body, id) keeps the layered kind"""
        def feat(r):
            r["assertions"] = [[n, self._flip(k) if n == "height" else k] for n, k in r["assertions"]]
        d = self.mk(self.b1, lambda f: self.feat_edit(f, lambda recs: feat(self.rec_of(recs, self.covered[0]))))
        v = self.vf(self.sculpt_delta(), d)
        self.assertEqual(v.status, "REJECT")
        self.assertIn("CROSS_PRODUCT", codes(v))
        self.assertIn("obs.0.assertions", fields(v, "CROSS_PRODUCT"))

    def test_a3_the_producer_must_declare_the_aspect(self):
        d = self.sculpt_delta(aspects=())
        v = self.vf(d)
        self.assertEqual(v.status, "REJECT")
        self.assertIn(("LAW_FIELD", "assertions"), {(x.code, x.field) for x in v.violations})
        with self.assertRaises(D.DeltaError):
            self.sculpt_delta(aspects=("footprint",), producer="terrain.sculpt")           # not an aspect the sculpt producer may free

    # ================================================================ H1 with a consistent re-hash (fails when the H1 checks are off) =================
    def test_h1_a1_licence_laundering_with_a_consistent_rehash(self):
        d = self.mut_prov(lambda b: b["provenance"].__setitem__("licence_id", "PROPRIETARY-NO-REDISTRIBUTION"))
        v = self.vf(self.sculpt_delta(), d)
        self.assertEqual(v.status, "REJECT")
        self.assertEqual(fields(v, "LAW_FIELD"), ["obs.0.rest"])

    def test_h1_a1b_declared_looking_but_undeclared_attribute_with_a_consistent_rehash(self):
        d = self.mut_prov(lambda b: b.__setitem__("attributes", [a if a[0] != "material" else ["material", "water"] for a in b["attributes"]]))
        v = self.vf(self.sculpt_delta(), d)
        self.assertEqual(v.status, "REJECT")
        self.assertEqual(fields(v, "LAW_FIELD"), ["obs.0.attr:material"])

    def test_h1_id_that_is_not_the_hash_of_its_body_even_when_every_list_agrees(self):
        d = self.mut_prov(None, new_id="obs-" + "1" * 64)
        v = self.vf(self.sculpt_delta(), d)
        self.assertEqual(v.status, "REJECT")
        self.assertEqual(fields(v, "CROSS_PRODUCT"), ["obs.0"])

    def test_h1_declared_attribute_in_provenance_differs_from_the_feature(self):
        def body(b):
            b["attributes"] = [[a[0], a[1] + 1] if a[0] == "z_inferred_permille" else a for a in b["attributes"]]
        d = self.mut_prov(body)
        v = self.vf(self.sculpt_delta(), d)
        self.assertEqual(v.status, "REJECT")
        self.assertEqual(fields(v, "CROSS_PRODUCT"), ["attr:z_inferred_permille"])

    # ================================================================ M-C: the cross-product check on a MOVED vertex inside the region ===================
    def test_m2_features_only_z_change_on_a_moved_vertex(self):
        i = self.moved_idx()[len(self.moved_idx()) // 2]

        def e(recs):
            self.move_local(self.rec_of(recs, self.covered[0]), i, dz=0.004)
        d = self.mk(self.b1, lambda f: self.feat_edit(f, e))
        v = self.vf(self.sculpt_delta(), d)
        self.assertEqual(v.status, "REJECT")
        self.assertEqual(sorted({x.product for x in v.violations if x.code == "CROSS_PRODUCT"}), ["collision.o3col", "provenance.json", "visual.glb"])

    def test_m2_collision_only_z_change_on_a_moved_vertex(self):
        o = self.covered[0]
        i = self.moved_idx()[len(self.moved_idx()) // 2]
        corner = self.r1.records[("features.arrow", o)].values["positions_q"].reshape(-1, 3)[i]

        def e(f):
            h, V, T, st = M._col(f)
            origin = np.array(h["frame_record"]["origin_q"], np.int64)
            row = int(np.flatnonzero((V == (corner - origin)).all(axis=1))[0])
            V = V.copy()
            V[row, 2] += 40
            M._put_col(f, h, V, T, st)
        d = self.mk(self.b1, e)
        v = self.vf(self.sculpt_delta(), d)
        self.assertIn(("CROSS_PRODUCT", "collision.o3col"), {(x.code, x.product) for x in v.violations})
        self.assertNotEqual(v.status, "ACCEPT")

    def test_m2_glb_only_z_change_on_a_moved_vertex(self):
        o = self.covered[0]
        i = self.moved_idx()[len(self.moved_idx()) // 2]
        e1 = self.frame.ecef_q_to_local(self.r1.records[("features.arrow", o)].values["positions_q"].reshape(-1, 3)[i:i + 1])[0]
        want = np.array([e1[0], e1[2], -e1[1]], "<f4")

        def e(f):
            j, vb, arrs = M._glb(f, "visual.glb")
            fid = self.r1.feature_by_owner[o]["feature_id"]
            ni = [k for k, nd in enumerate(j["nodes"]) if nd["name"] == fid][0]
            ai = j["meshes"][j["nodes"][ni]["mesh"]]["primitives"][0]["attributes"]["POSITION"]
            bv = j["accessors"][ai]["bufferView"]
            a = np.frombuffer(vb[bv], "<f4").copy().reshape(-1, 3)
            row = int(np.flatnonzero((a.view(np.uint32) == want.view(np.uint32)).all(axis=1))[0])
            a[row, 1] = np.nextafter(a[row, 1], np.float32(np.inf))
            vb[bv][:] = a.tobytes()
            M._put_glb(f, "visual.glb", j, vb)
        d = self.mk(self.b1, e)
        v = self.vf(self.sculpt_delta(), d)
        self.assertIn(("CROSS_PRODUCT", "visual.glb"), {(x.code, x.product) for x in v.violations})
        self.assertNotEqual(v.status, "ACCEPT")

    def test_m2_control_genuine_sculpt_is_consistent(self):
        v = self.vf(self.sculpt_delta())
        self.assertEqual(v.status, "ACCEPT")
        self.assertNotIn("CROSS_PRODUCT", codes(v))

    # ================================================================ M-C: the layer bytes are digest-bound, separately from the region =================
    def test_layer_ops_with_the_same_region_but_other_bytes_are_refused(self):
        layer = self.layer_ops_bytes() + b'{"id":"n0001","op":"note","text":"x"}\n'
        v = C.verify(self.r0, self.b1, self.sculpt_delta(producer="terrain.sculpt"), layer_ops=layer)
        self.assertEqual(v.status, "REFUSE")
        self.assertTrue(any(x.code == "DELTA_INVALID" and "hash to" in x.detail for x in v.violations), [x.to_record() for x in v.violations[:3]])

    def test_a_substituted_wider_layer_is_refused_by_the_region(self):
        lines = self.layer_ops_bytes().decode().splitlines()
        op = json.loads(lines[1])
        op["radius_mm"] = min(op["radius_mm"] * 3, 100000)
        wide = ("\n".join([lines[0], json.dumps(op, sort_keys=True, separators=(",", ":"))] + lines[2:]) + "\n").encode()
        probs = CE.check(self.sculpt_delta(producer="terrain.sculpt"), self.r1, wide)
        self.assertTrue(any("hash to" in p for p in probs))

    # ================================================================ M-B: the horizontal model ====================================================
    def _normal_move(self, e_m, n_m, dz):
        """a vertex at local (e, n, 0) moved by dz ALONG ITS ELLIPSOID NORMAL (pyproj, the release frame): (q0, q1) ECEF quanta"""
        from pyproj import Transformer
        from compiler.coordinates import Q
        crs = self.r0.frame_record
        crs_id = crs.get("crs_id") or crs["crs"]["crs_id"] if isinstance(crs.get("crs", None), dict) or "crs_id" in crs else "EPSG:4978"
        geo = {"EPSG:4978": "EPSG:4979", "EPSG:6317": "EPSG:6318"}.get(crs_id, "EPSG:4979")
        q0 = self.frame.local_to_ecef_q(np.array([[e_m, n_m, 0.0]]))
        x = np.asarray(q0, np.float64) * Q
        t = Transformer.from_crs(crs_id, geo, always_xy=True)
        u = Transformer.from_crs(geo, crs_id, always_xy=True)
        lon, lat, h = t.transform(x[0, 0], x[0, 1], x[0, 2])
        x1 = np.array(u.transform(lon, lat, h + dz))
        q1 = np.round(x1 / Q).astype(np.int64).reshape(1, 3)
        return np.asarray(q0, np.int64).reshape(1, 3), q1

    def _law_xy(self, q0, q1, product="features.arrow"):
        law = L.LAWS["L-ZONLY"]
        ctx = L.Ctx(self.r0, self.r0)
        big = {"region_mm": [[-10 ** 7, -10 ** 7], [10 ** 7, -10 ** 7], [10 ** 7, 10 ** 7], [-10 ** 7, 10 ** 7]], "classes": ["terrain"]}
        return law.positions(ctx, ("F", "terrain", "x"), product, "positions_q", q0, q1, big)

    def test_mb_five_metre_sculpt_one_kilometre_from_the_origin_is_accepted(self):
        for e_m, n_m in ((1000.0, 0.0), (707.0, 707.0), (0.0, -1000.0)):
            q0, q1 = self._normal_move(e_m, n_m, 5.0)
            v = self._law_xy(q0, q1)
            self.assertEqual([x.code for x in v], [], (e_m, n_m, [x.detail for x in v]))

    def test_mb_the_old_constant_would_have_rejected_it(self):
        q0, q1 = self._normal_move(1000.0, 0.0, 5.0)
        d = np.abs(self.frame.ecef_q_to_local(q1)[0, :2] - self.frame.ecef_q_to_local(q0)[0, :2]).max()
        self.assertGreater(d, 500e-6)                                      # 554 um at 1 km for 5 m (REVIEW2 table): above the retired fixed 500 um

    def test_mb_a_lateral_move_beyond_the_derived_bound_is_rejected(self):
        q0, q1 = self._normal_move(1000.0, 0.0, 5.0)
        e1 = self.frame.ecef_q_to_local(q1)
        for extra in (0.002, 0.02):                                        # 2 mm and 2 cm beyond the along-normal position
            q1b = self.frame.local_to_ecef_q(e1 + np.array([[extra, 0.0, 0.0]]))
            v = self._law_xy(q0, np.asarray(q1b, np.int64).reshape(1, 3))
            self.assertEqual([x.code for x in v], ["LAW_XY"], extra)

    def test_l2_a_sideways_move_inside_the_magnitude_bound_is_rejected(self):
        q0, q1 = self._normal_move(8000.0, 0.0, 50.0)                      # the magnitude allowance there is about 63 mm
        self.assertEqual([x.code for x in self._law_xy(q0, q1)], [])
        e1 = self.frame.ecef_q_to_local(q1)
        q1b = np.asarray(self.frame.local_to_ecef_q(e1 + np.array([[-0.03, 0.0, 0.0]])), np.int64).reshape(1, 3)      # back toward the origin: inside the magnitude bound, off the vertical
        self.assertEqual([x.code for x in self._law_xy(q0, q1b)], ["LAW_XY"])

    def test_mb_allowed_displacement_is_a_function_of_dz_and_distance(self):
        e0 = np.array([[0.0, 0.0, 0.0], [1000.0, 0.0, 0.0], [1000.0, 0.0, 0.0], [4000.0, 0.0, 0.0]])
        e1 = e0 + np.array([[0, 0, 1.0], [0, 0, 1.0], [0, 0, 5.0], [0, 0, 5.0]])
        a = L.horizontal_allowed_m("features.arrow", e0, e1)
        self.assertTrue(a[0] < a[1] < a[2] < a[3])
        self.assertAlmostEqual(a[3], 2 * 2.0 ** -17 + 5.0 * (4000.0 / L.R_MIN_M * L.MODEL_MARGIN + ENU_TOL), places=12)
        g = L.horizontal_allowed_m("visual.glb", e0, e1)
        self.assertTrue((g >= a).all() and (g[1:] > a[1:]).all())                                     # the float32 storage of the GLB adds its own rounding

    def test_mb_there_is_no_tolerance_parameter(self):
        with self.assertRaises(D.DeltaError):
            self.sculpt_delta(tol_um=500)

    # ---- the terrain.sculpt metadata bounds (the retired release_diff.metadata_violations, test_terrain3.test_t5_metadata_whitelist_bounds) --------------
    def _attr_edit(self, name, fn):
        """a CONSISTENT edit of one height-derived attribute of the covered owner: feature record and the geometry observation (re-hashed everywhere)"""
        def body(b):
            b["attributes"] = [[a[0], fn(a[1])] if a[0] == name else a for a in b["attributes"]]

        def feat(r):
            r["attributes"] = [[a[0], fn(a[1])] if a[0] == name else a for a in r["attributes"]]
        return self.mut_prov(body, feat=feat)

    def test_t5_attribute_bounds_share_max_no_vertex_and_attribute_set(self):
        cur = {a[0]: a[1] for a in self.r1.prov_obs[self.covered[0]][0]["body"]["attributes"]}
        base = {a[0]: a[1] for a in self.r0.prov_obs[self.covered[0]][0]["body"]["attributes"]}
        share = "z_inferred_permille"
        self.assertIn(share, cur)
        self.assertEqual(self.vf(self.sculpt_delta()).status, "ACCEPT")                                          # control
        d = self._attr_edit(share, lambda v: base[share] + 1000)                                                  # a share cannot move by that much
        v = self.vf(self.sculpt_delta(), d)
        self.assertEqual(v.status, "REJECT")
        self.assertIn(("LAW_DERIVED", "attr:" + share), {(x.code, x.field) for x in v.violations})
        for name in (n for n in cur if n.endswith("_max_mm")):                                                    # a max cannot move by more than the vertical move
            d = self._attr_edit(name, lambda v: v + 10 ** 6)
            v = self.vf(self.sculpt_delta(), d)
            self.assertEqual(v.status, "REJECT")
            self.assertIn(("LAW_DERIVED", "attr:" + name), {(x.code, x.field) for x in v.violations})

    def test_t5_an_attribute_that_follows_no_moved_vertex_is_refused(self):
        """an owner with NO moved vertex may not change a height-derived attribute (LAW_NOMOVE / LAW_DERIVED): applied to the covered owner's untouched sibling"""
        sib = next((o for o in self.r1.feature_by_owner if o[1] in ("terrain",) and o not in self.moved_owners()), None)
        if sib is None:
            self.skipTest("the toy sculpt moves every terrain tile")
        self.assertNotEqual(self.vf(self.sculpt_delta(), self.mk(self.b1, lambda f: self.feat_edit(f, lambda recs: self.rec_of(recs, sib).update(
            attributes=[[a[0], a[1] + 1] if a[0] == "z_inferred_permille" else a for a in self.rec_of(recs, sib)["attributes"]])))).status, "ACCEPT")

    def moved_owners(self):
        return {o for (p, o), a in self.r0.records.items() if p == "features.arrow" and o[0] == "F" and (p, o) in self.r1.records
                and L._diff_fields(a, self.r1.records[(p, o)]) and self.moved_idx(o)}

    # ---- retired test_terrain1.Gate (synthetic deltas through sculpt.locality_violations), re-expressed on the verifier's L-ZONLY ----------------------
    def _zonly(self, pts_enu, dz, radius_m=18.82, moved=None):
        """L-ZONLY.positions on vertices given in local ENU (e, n, z) moved up by `dz` (per vertex): violations"""
        import shapely
        disk = shapely.Point(0, 0).buffer(radius_m, quad_segs=64)
        ring = [[int(round(x * 1000)), int(round(y * 1000))] for x, y in list(disk.exterior.coords)[:-1]]
        e0 = np.asarray(pts_enu, float)
        e1 = e0 + np.column_stack([np.zeros(len(e0)), np.zeros(len(e0)), np.broadcast_to(np.asarray(dz, float), len(e0))])
        q0, q1 = (np.asarray(self.frame.local_to_ecef_q(e), np.int64) for e in (e0, e1))
        ctx = L.Ctx(self.r0, self.r0)
        return L.LAWS["L-ZONLY"].positions(ctx, ("F", "terrain", "x"), "features.arrow", "positions_q", q0, q1, {"region_mm": ring, "classes": ["terrain"]})

    def test_retired_gate_ground_near_passes_ground_far_fails(self):
        self.assertEqual([x.code for x in self._zonly([[10, 0, 0], [17, 0, 0], [12, 3, 0]], 0.05)], [])
        out = self._zonly([[10, 0, 0], [60, 0, 0]], 0.05)
        self.assertEqual({x.code for x in out}, {"LAW_REGION"})                  # reported for the baseline and the layered endpoint of the vertex

    def test_retired_gate_ground_class_is_judged_per_vertex(self):
        out = self._zonly([[10, 0, 0], [90, 0, 0]], 0.05)                       # one vertex near, one 90 m away
        self.assertEqual({x.code for x in out}, {"LAW_REGION"})
        self.assertIn("1 of 2", out[0].detail)

    def test_retired_gate_no_non_ground_feature_may_change_at_any_distance(self):
        """there is no allowed set for a non-ground class: a building vertex moved (features only, a consistent z change) is UNCOVERED_CHANGE; a Delta
        that names a non-ground class under the terrain.sculpt ceiling is refused"""
        bld = next(o for o in self.r1.feature_by_owner if o[1] == "building")
        d = self.mk(self.b1, lambda f: self.feat_edit(f, lambda recs: self.move_local(self.rec_of(recs, bld), 0, dz=0.01)))
        v = self.vf(self.sculpt_delta(producer="terrain.sculpt"), d)
        self.assertEqual(v.status, "REJECT")
        self.assertIn("UNCOVERED_CHANGE", codes(v))
        e = self.sculpt_delta().entries[0]
        with self.assertRaises(D.DeltaError):
            D.Delta(self.ops_digest(), "x", {"name": "terrain.sculpt", "version": "1", "closure_digest": "x"},
                    [D.Entry({**e.selector, "classes": ["building"]}, (), e.law, {**e.params, "classes": ["building"]})])

    def test_retired_gate_the_region_boundary_is_refused(self):
        self.assertEqual([x.code for x in self._zonly([[17.5, 0, 0], [18.0, 0, 0]], 0.05)], [])
        self.assertEqual({x.code for x in self._zonly([[18.83, 0, 0]], 0.05)}, {"LAW_REGION"})
        self.assertEqual({x.code for x in self._zonly([[17.5, 0, 0]], 0.05, radius_m=1.0)}, {"LAW_REGION"})      # margin 0: the boundary case

    def test_seam_opened_by_a_moved_vertex_is_rejected(self):
        V5.test_l2_seam_counts_uncovered_owners(self)

    def test_schema_version_true_is_refused_at_load(self):
        d = self.mk(self.b0, lambda f: f.man.__setitem__("schema_version", True))
        with self.assertRaises(R.ReleaseRefusal):
            R.load_release(d)

    def test_region_a_moved_vertex_outside_the_declared_region_is_rejected(self):
        q0, q1 = self._normal_move(1000.0, 0.0, 5.0)
        law = L.LAWS["L-ZONLY"]
        ctx = L.Ctx(self.r0, self.r0)
        small = {"region_mm": [[-1000, -1000], [1000, -1000], [1000, 1000], [-1000, 1000]], "classes": ["terrain"]}
        out = law.positions(ctx, ("F", "terrain", "x"), "features.arrow", "positions_q", q0, q1, small)
        self.assertIn("LAW_REGION", [x.code for x in out])
        big = {"region_mm": [[-2 * 10 ** 6, -10 ** 6], [2 * 10 ** 6, -10 ** 6], [2 * 10 ** 6, 10 ** 6], [-2 * 10 ** 6, 10 ** 6]], "classes": ["terrain"]}
        self.assertEqual(law.positions(ctx, ("F", "terrain", "x"), "features.arrow", "positions_q", q0, q1, big), [])

    # ================================================================ L-B, L-C, L-D, L-E, L-F ============================================================
    def test_lb_bow_tie_ring_is_refused(self):
        bow = [[0, 0], [50_000_000, 50_000_000], [50_000_000, 0], [0, 50_000_000]]
        d = self.sculpt_delta()
        e = d.entries[0]
        with self.assertRaisesRegex(D.DeltaError, "simple polygon"):
            D.Delta(d.layer, d.baseline_recipe, d.producer, [D.Entry({**e.selector, "polygon_mm": bow}, e.products, e.law, {**e.params, "region_mm": bow})], d.baseline_ops)

    def test_lc_tied_sort_keys_get_an_order_record(self):
        class Rel:
            idmap = R.Idmap()
            records = {}
            counts = {}

            def add(self, product, owner, fields, values=None):
                self.records[(product, owner)] = fields
        rec = lambda a, b: {"upper": a, "lower": b, "id": a + b}                       # noqa: E731
        own = lambda r: ("R", "stacked", r["upper"], r["lower"])                       # noqa: E731
        key = lambda r: (min(r["upper"], r["lower"]), max(r["upper"], r["lower"]))     # noqa: E731
        out = []
        for lst in ([rec("a", "b"), rec("b", "a"), rec("c", "d")], [rec("b", "a"), rec("a", "b"), rec("c", "d")], [rec("a", "b"), rec("c", "d")]):
            r = Rel()
            r.records, r.counts = {}, {}
            R._partition(r, "ownership.json", {"stacked": lst}, {"stacked": own}, order={"stacked": key})
            out.append({k: v for k, v in r.records.items() if k[1][1].endswith("#tied-order")})
        self.assertEqual(len(out[0]), 1)
        self.assertNotEqual(out[0], out[1])                                # the swap of tied records is a changed record
        self.assertEqual(out[2], {})                                       # no ties, no record

    def test_ld_cached_load_honours_the_time_cap(self):
        cache = self.root / "cap-cache"
        C.verify(self.b0, self.b0, cache_dir=cache)                                    # populate
        v = C.verify(self.b0, self.b0, cache_dir=cache, time_cap_s=0)                  # a HIT must still refuse once the cap is spent
        self.assertEqual(v.status, "REFUSE")
        self.assertEqual(codes(v), ["TIME_CAP"])
        with self.assertRaises(R.ReleaseRefusal):
            CA.load(self.b0, cache, deadline=time.time() - 1)

    def test_le_the_layer_region_needs_the_switch_the_compile_needs(self):
        import copy
        r1 = copy.copy(self.r1)
        man = copy.deepcopy(self.r1.manifest)
        man["config"]["params"]["terrain_sculpt"] = "off"                          # TERRAIN-ON: only an explicit "off" switches sculpting off
        r1.manifest = man
        self.assertTrue(CE.sculpt_region(self.layer_ops_bytes(), self.r1).area > 0)
        self.assertTrue(CE.sculpt_region(self.layer_ops_bytes(), r1).is_empty)
        r2 = copy.copy(self.r1)                                                       # absent = on, the compile's default (ONE rule: real.terrain.sculpt_enabled)
        man2 = copy.deepcopy(self.r1.manifest)
        man2["config"]["params"].pop("terrain_sculpt", None)
        r2.manifest = man2
        self.assertTrue(CE.sculpt_region(self.layer_ops_bytes(), r2).equals(CE.sculpt_region(self.layer_ops_bytes(), self.r1)))
        probs = CE.check(self.sculpt_delta(producer="terrain.sculpt"), r1, self.layer_ops_bytes())
        self.assertTrue(any("not inside the region recomputed" in p for p in probs), probs)

    def test_le_region_of_a_layer_with_extra_strokes_covers_the_applied_ones(self):
        """the verifier recomputes from EVERY terrain.sculpt line of the layer (a superset of what the compile applied: skipped strokes included); a Delta over the
        applied strokes is inside it, a Delta over a stroke the layer does not hold is not"""
        lines = self.layer_ops_bytes().decode().splitlines()
        op = json.loads(lines[1])
        far = dict(op, id=op["id"] + "z", path=[[p[0] + 40000, p[1] + 40000] for p in op["path"]])
        both = ("\n".join(lines + [json.dumps(far, sort_keys=True, separators=(",", ":"))]) + "\n").encode()
        one = CE.sculpt_region(self.layer_ops_bytes(), self.r1)
        two = CE.sculpt_region(both, self.r1)
        import shapely
        self.assertTrue(shapely.covers(two, one))
        self.assertGreater(two.area, one.area)
        self.assertFalse(shapely.covers(one, two))

    def test_lf_a_nonempty_delta_without_layer_bytes_is_refused_for_every_real_producer(self):
        from compiler.verify import admission, recipe
        ent = D.Entry({"report": "ownership.json"}, (), "L-DERIVED-OWN", {})
        d = D.Delta(self.ops_digest(), recipe.digest(), {"name": "rules", "version": "1", "closure_digest": admission.producer_closure_digest("rules")}, [ent], "none")
        v = C.verify(self.r0, self.b1, d)
        self.assertEqual(v.status, "REFUSE")
        self.assertTrue(any(x.code == "DELTA_INVALID" and "needs the layer ops" in x.detail for x in v.violations), [x.to_record() for x in v.violations[:3]])

    def test_lf_baseline_ops_is_checked_against_the_recipe_when_layer_bytes_are_given(self):
        from compiler.verify import admission, recipe
        ent = D.Entry({"report": "ownership.json"}, (), "L-DERIVED-OWN", {})
        d = D.Delta(self.ops_digest(), recipe.digest(), {"name": "rules", "version": "1", "closure_digest": admission.producer_closure_digest("rules")}, [ent],
                    "sha256:" + "1" * 64)
        v = C.verify(self.r0, self.b1, d, layer_ops=self.layer_ops_bytes())
        self.assertTrue(any(x.code in ("DELTA_BINDING", "BASELINE") and x.field in ("baseline_ops", "inputs.ops") for x in v.violations), [x.to_record() for x in v.violations[:4]])


# ====================================================================== real Fells data, real producer ================================================
FELLS = Path("/home/tecnagamer/open3dearth-data")


@unittest.skipUnless((FELLS / "terrain1fells" / "out_b0").is_dir() and (FELLS / "terrain1fells" / "out_t5_flata").is_dir(), "the Fells sculpt releases are local data")
class RealFells(unittest.TestCase):
    """the REAL terrain.sculpt producer (ops.sculpt.SculptProducer: Delta from the stroke layer, the compile's params, converter and frame) judged by the verifier
    on the real Fells releases built earlier by TERRAIN-1/5 (LOCAL-MEASURED): flata/flatb ACCEPT, the 15 m bump REJECT. The compile-time wiring of the same call
    is exercised end to end by research/places/verify1/real_run_v5.py (handoffs/VERIFY-7-final.md)."""

    @staticmethod
    def rel(out):
        import glob
        return glob.glob(str(FELLS / "terrain1fells" / out / "releases" / "*"))[0]

    def judge(self, name, out):
        from compiler.coordinates import LocalFrame
        from compiler.real import geodesy
        layered = self.rel(out)
        m1 = json.loads((Path(layered) / "manifest.json").read_bytes())
        raw = (FELLS / "terrain1" / f"{name}.ops.jsonl").read_bytes()
        delta = __import__("compiler.ops.sculpt", fromlist=["x"]).SculptProducer().declare(
            raw, {"conv": geodesy.converter_for_region(m1["config"]), "frame": LocalFrame.from_record(m1["frame"]["record"])}, m1["config"]["params"])
        return C.verify(self.rel("out_b0"), layered, delta, layer_ops=raw), delta

    def test_flat_strokes_are_accepted_with_the_real_producer(self):
        for name in ("flata", "flatb"):
            v, delta = self.judge(name, f"out_t5_{name}")
            self.assertEqual(delta.producer["name"], "terrain.sculpt")
            self.assertEqual(v.status, "ACCEPT", (name, [(x.code, x.product, x.detail[:100]) for x in v.violations[:3]]))
            self.assertGreater(v.stats["covered_changed"], 0)

    def test_the_15_m_bump_is_rejected(self):
        v, _ = self.judge("bump15", "out_b1")
        self.assertEqual(v.status, "REJECT")
        self.assertTrue(v.violations)


# ====================================================================== S2: the mechanism-off harness =====================================================
@contextmanager
def drop_violations(module, name, pred):
    """switch a check off by filtering ITS violations out of the function that returns them (the rest of the function still runs)"""
    real = getattr(module, name)

    def wrapped(*a, **k):
        out = real(*a, **k)
        return [x for x in out if not pred(x)]
    with mock.patch.object(module, name, wrapped):
        yield


@contextmanager
def derivation_off(name):
    real = L.DERIVATIONS[name]
    with mock.patch.dict(L.DERIVATIONS, {name: lambda ctx, owner, params: []}):
        yield real


def _p_ceil_region():
    return mock.patch.dict(CE.LAYER_PRODUCERS, {"terrain.sculpt": lambda b, r1: __import__("shapely").box(-1e9, -1e9, 1e9, 1e9)})


def _p_ceil_layer_digest():
    return drop_violations(CE, "check", lambda p: "hash to" in p)


def _p_ceil_params():
    real = L._check_params
    return mock.patch.object(L, "_check_params", lambda params, allowed, name, ceil=None: real(params, allowed, name, None))


def _p_binding():
    return mock.patch.object(C, "binding_violations", lambda *a, **k: [])


def _p_needs_layer():
    return drop_violations(CE, "check", lambda p: "needs the layer ops" in p)


def _p_registry_guard():
    return mock.patch.object(C, "registry_problems", lambda registry=None: [])


def _p_unrun_guard():
    return mock.patch.object(C, "unrun_derivations", lambda ctx: [])


def _p_h1_fields():
    real = L.freed_match

    def loose(product, owner, field, attrs=()):
        if product == "provenance.json" and field.startswith("obs."):
            return L.FREED[7]                                                   # frees EVERY observation field (D_OBS_IDS stands in for 'something')
        return real(product, owner, field, attrs)
    return mock.patch.object(L, "freed_match", loose)


def _p_order_writer():
    return mock.patch.object(R, "check_order", lambda product, k, keys: None)


def _p_order_ties():
    return mock.patch.object(R, "tied_runs", lambda keys, seq: [])


def _p_schema_type():
    return mock.patch.object(R, "_schema_ok", lambda m: m["schema"] == "o3e.manifest" and m["schema_version"] == 1)


def _p_dup_inputs():
    return mock.patch.object(R, "_duplicate_names", lambda names: [])


def _p_static_by_digest():
    return mock.patch.object(C, "_same", lambda a, b: a == b)


def _p_manifest_config():
    return mock.patch.object(C, "manifest_violations", lambda m0, m1: [])


def _p_region_recompute_law():
    return mock.patch.object(L, "_outside_region", lambda poly, e: np.zeros(len(e), bool))


def _p_xy_model():
    """the whole XY model: the magnitude bound AND the VERIFY-9 L2 direction check (both off)"""
    st = ExitStack()
    st.enter_context(mock.patch.object(L, "horizontal_allowed_m", lambda product, e0, e1: np.full(len(e0), 1e9)))
    st.enter_context(mock.patch.object(L, "horizontal_expected_m", lambda e0, e1: (e1 - e0)[:, :2]))
    return st


def _p_xy_direction():
    """VERIFY-9 L2 only: the direction check off, the magnitude bound stays"""
    return mock.patch.object(L, "horizontal_expected_m", lambda e0, e1: (e1 - e0)[:, :2])


def _p_aspects():
    return mock.patch.object(L, "_aspect_violations", lambda *a, **k: [])


def _p_seam():
    return mock.patch.object(L.LZonly, "post", lambda self, ctx, covered, params_of: [])


def _p_ring():
    return mock.patch.object(D, "_ring_ok", lambda g: True)


def _p_switch():
    return mock.patch.object(CE, "_switch_on", lambda P: True)


def _p_cache_deadline():
    return mock.patch.object(CA, "_expired", lambda deadline: False)


def _p_derivation(name):
    def mk():
        real = L.DERIVATIONS[name]
        return mock.patch.dict(L.DERIVATIONS, {name: lambda ctx, owner, params: []})
    return mk


# mechanism -> (switch-off patch factory, detector tests "Class.test"). At least one detector must FAIL with the patch on; all must PASS with it off.
MECHANISMS = {
    "ceilings.layer_region_recomputed": (_p_ceil_region, ["V5.test_h2_region_must_come_from_the_layer"]),
    "ceilings.layer_ops_digest": (_p_ceil_layer_digest, ["V7.test_layer_ops_with_the_same_region_but_other_bytes_are_refused"]),
    "ceilings.param_registry": (_p_ceil_params, ["V5.test_h2_freeing_attributes_that_are_not_height_derived_is_refused", "V7.test_a3_the_producer_must_declare_the_aspect"]),
    "ceilings.layer_switch": (_p_switch, ["V7.test_le_the_layer_region_needs_the_switch_the_compile_needs"]),
    "ceilings.needs_layer_bytes": (_p_needs_layer, ["V7.test_lf_a_nonempty_delta_without_layer_bytes_is_refused_for_every_real_producer"]),
    "binding.all": (_p_binding, ["V5.test_h3_p4_baseline_that_already_contains_the_experiment_is_not_accepted", "V5.test_h3_layer_label_instead_of_digest"]),
    "binding.baseline_ops_vs_recipe": (_p_binding, ["V7.test_lf_baseline_ops_is_checked_against_the_recipe_when_layer_bytes_are_given"]),
    "cross.collision_from_features": (_p_derivation("D_COLLISION_FROM_FEATURES"), ["V7.test_m2_collision_only_z_change_on_a_moved_vertex"]),
    "cross.glb_from_features": (_p_derivation("D_GLB_FROM_FEATURES"), ["V7.test_m2_glb_only_z_change_on_a_moved_vertex"]),
    "cross.features_vs_others": (_p_derivation("D_COLLISION_FROM_FEATURES"), ["V7.test_m2_features_only_z_change_on_a_moved_vertex"]),
    "cross.obs_ids": (_p_derivation("D_OBS_IDS"), ["V7.test_h1_id_that_is_not_the_hash_of_its_body_even_when_every_list_agrees"]),
    "cross.prov_positions": (_p_derivation("D_PROV_POSITIONS"), ["V7.test_a2_provenance_positions_claim_the_baseline_geometry", "V7.test_a2b_provenance_positions_arbitrary_digest"]),
    "cross.assertions_agree": (_p_derivation("D_ASSERTIONS_AGREE"), ["V7.test_a3c_feature_assertions_differ_from_the_observation"]),
    "cross.prov_attr": (_p_derivation("D_PROV_ATTR"), ["V7.test_h1_declared_attribute_in_provenance_differs_from_the_feature"]),
    "cross.unrun_guard": (_p_unrun_guard, ["V7.test_s1_a_freed_derivation_that_did_not_run_is_flagged"]),
    "registry.guard": (_p_registry_guard, ["V7.test_s1_freed_field_without_a_derivation_is_refused"]),
    "h1.provenance_field_compare": (_p_h1_fields, ["V7.test_h1_a1_licence_laundering_with_a_consistent_rehash", "V7.test_h1_a1b_declared_looking_but_undeclared_attribute_with_a_consistent_rehash"]),
    "law.assertion_aspects": (_p_aspects, ["V7.test_a3_assertion_kind_of_an_undeclared_aspect_changes_consistently"]),
    "law.region": (_p_region_recompute_law, ["V7.test_region_a_moved_vertex_outside_the_declared_region_is_rejected"]),
    "law.horizontal_model": (_p_xy_model, ["V7.test_mb_a_lateral_move_beyond_the_derived_bound_is_rejected"]),
    "law.horizontal_direction": (_p_xy_direction, ["V7.test_l2_a_sideways_move_inside_the_magnitude_bound_is_rejected"]),
    "law.seam": (_p_seam, ["V7.test_seam_opened_by_a_moved_vertex_is_rejected"]),
    "order.writer_order": (_p_order_writer, ["V5.test_m1_p3a_provenance_features_order", "V5.test_m1_p3d_ownership_stacked_order"]),
    "order.tied_runs": (_p_order_ties, ["V7.test_lc_tied_sort_keys_get_an_order_record"]),
    "types.schema_version": (_p_schema_type, ["V5.test_m4_p5_schema_version_true", "V7.test_schema_version_true_is_refused_at_load"]),
    "types.duplicate_inputs": (_p_dup_inputs, ["V5.test_m4_p6_duplicate_conflicting_input"]),
    "types.static_by_digest": (_p_static_by_digest, ["V5.test_m4_static_manifest_keys_compared_by_type"]),
    "delta.ring_validity": (_p_ring, ["V7.test_lb_bow_tie_ring_is_refused"]),
    "time.cache_deadline": (_p_cache_deadline, ["V7.test_ld_cached_load_honours_the_time_cap"]),
}


def _run(cls_by_name, ident):
    cname, tname = ident.split(".", 1)
    res = unittest.TestResult()
    cls_by_name[cname](tname).run(res)
    return res


class MechanismOff(unittest.TestCase):
    """S2: for every mechanism a switch-off patch; the detector tests must pass normally and at least one must fail with the mechanism off"""

    @classmethod
    def setUpClass(cls):
        cls.classes = {"V5": V5, "V7": V7}
        V5.setUpClass()
        V7.setUpClass()

    @classmethod
    def tearDownClass(cls):
        V7.tearDownClass()
        V5.tearDownClass()

    def test_every_mechanism_has_detectors_that_exist(self):
        for name, (mk, ids) in MECHANISMS.items():
            self.assertTrue(ids, name)
            for i in ids:
                c, t = i.split(".", 1)
                self.assertTrue(hasattr(self.classes[c], t), (name, i))

    def test_detectors_pass_with_every_mechanism_on(self):
        for name, (mk, ids) in MECHANISMS.items():
            for i in ids:
                r = _run(self.classes, i)
                self.assertTrue(r.wasSuccessful(), (name, i, [str(x[1])[-400:] for x in r.failures + r.errors]))

    def test_at_least_one_detector_fails_with_each_mechanism_off(self):
        silent = []
        for name, (mk, ids) in MECHANISMS.items():
            with mk():
                outcomes = [_run(self.classes, i).wasSuccessful() for i in ids]
            if all(outcomes):
                silent.append(name)
        self.assertEqual(silent, [], f"mechanisms that no test notices when they are switched off: {silent}")
