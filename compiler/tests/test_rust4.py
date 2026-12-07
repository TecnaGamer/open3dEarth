"""RUST-4: the DIRECT native gate (native/o3e-core/src/validate.rs via native_bridge) vs the Python reference.
Invariants (handoffs/RUST-4-design.md): R1 one native call computes the whole report; R2 shadow compares the complete
report BYTE FOR BYTE (json.dumps insertion order, compact, ensure_ascii=False) and fails closed; R3 no hook path is left;
R4 the library pins the reference it implements; R5 inputs outside the native domain are refused before execution;
R6 snapshot identity: deep-copied variant, content-addressed library copy.
Skipped when the native library (with the RUST-4 symbols) is not built; O3E_REQUIRE_NATIVE=1 makes that a failure."""
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from compiler import canon, native_bridge as NB, ownership_exact as OX
from compiler.ownership_exact import Claim, Crossing, Policy
from compiler.tests import fixtures_rca as F

LIB, WHY = NB.load_library(need="rust4")
if LIB is None and os.environ.get("O3E_REQUIRE_NATIVE") == "1":
    raise RuntimeError(f"O3E_REQUIRE_NATIVE=1 but the RUST-4 native gate is unavailable: {WHY}")
TMP = os.environ.get("O3E_TEST_TMP") or None
VL = 2 ** 45


def _fixtures():
    return sorted(set(list(F.MUST_FAIL) + list(F.MUST_PASS) + ["steep_flat_straddle"]))


def _native_bytes(claims, xs, frame=F.FRAME, policy=OX.DEFAULT_POLICY, threads=1):
    return LIB.validate(NB._marshal(claims, xs, frame, policy), threads)


def _ref_bytes(claims, xs, frame=F.FRAME, policy=OX.DEFAULT_POLICY):
    return NB.reference_bytes(OX.validate(claims, xs, frame, policy))


def _scene(rng, k):
    """Random scene: 3-5 owners, flat (k even) or mixed-height triangles, declared crossings between random owners."""
    claims = []
    for o in range(int(rng.integers(3, 6))):
        n = int(rng.integers(2, 12))
        pos = rng.integers(0, 2_000_000, size=(n * 3, 3)).astype(np.int64)
        pos[:, 2] = rng.integers(0, 400_000, size=n * 3) if k % 2 else int(rng.integers(0, 3)) * 50_000
        claims.append(Claim(f"f-{o}", ["bldg", "road", "deck"][o % 3], pos + np.array([F.A_Q, 0, 0]),
                            np.arange(n * 3).reshape(n, 3)))
    xs = []
    for j in range(int(rng.integers(0, 3))):
        a, b = rng.choice(len(claims), 2, replace=False)
        xs.append(Crossing(claims[a].owner, claims[b].owner, int(rng.choice([0, 100, 5000, 2_000_000, -1])), f"x{j}"))
    return claims, xs


@unittest.skipIf(LIB is None, f"RUST-4 native gate not built: {WHY}")
class DirectParity(unittest.TestCase):
    def assertSameReport(self, claims, xs, frame=F.FRAME, policy=OX.DEFAULT_POLICY, label=None):
        got, cnt = _native_bytes(claims, xs, frame, policy)
        want = _ref_bytes(claims, xs, frame, policy)
        self.assertEqual(got.decode(), want.decode(), label)
        rep, rec = NB.engine(mode="shadow", lib=LIB).run(claims, xs, frame, policy)
        self.assertEqual(rec["mismatches"], 0)
        self.assertEqual(NB.reference_bytes(rep), want)
        acc, _ = NB.engine(mode="accel", lib=LIB).run(claims, xs, frame, policy)
        self.assertEqual(NB.reference_bytes(acc), want, "accel returns the native report in reference key order")
        return json.loads(want), cnt

    def test_fixtures(self):
        for name in _fixtures():
            claims, xs = getattr(F, name)()
            self.assertSameReport(claims, xs, label=name)

    def test_random_scenes_reach_every_stage(self):
        rng = np.random.default_rng(41)
        keys, codes, cnt_tot = set(), set(), {}
        for k in range(60):
            claims, xs = _scene(rng, k)
            rep, cnt = self.assertSameReport(claims, xs, label=k)
            keys |= set(rep["stats"])
            codes |= {e["code"] for e in rep["errors"]}
            for kk, v in cnt.items():
                cnt_tot[kk] = cnt_tot.get(kk, 0) + v
        for key in ("class_fallbacks", "degenerate_fallbacks", "orient_fallbacks", "height_fallbacks",
                    "steep_fallbacks", "tilt_fallbacks"):
            self.assertIn(key, keys)
        for code in ("DOUBLE_OWNERSHIP", "INCONSISTENT_STACK_ORDER", "CROSSING_WITHOUT_OVERLAP", "INVALID_CROSSING"):
            self.assertIn(code, codes)
        self.assertTrue(all(cnt_tot[k] > 0 for k in ("flat_pairs", "flat_overlapping", "steep_routed",
                                                       "steep_classified")), cnt_tot)

    def test_adversarial_inputs(self):
        base, _ = F.party_walls()
        good = base[0]
        p, t = good.positions_q, good.triangles
        cases = {
            "empty": ([], []),
            "duplicate_owner": (base + [Claim(base[0].owner, "dup", p, t)], []),
            "empty_claim": ([Claim("e", "x", p, np.zeros((0, 3), np.int64))] + base, []),
            "index_out_of_range": ([Claim("i", "x", p, t + len(p))] + base, []),
            "uint64_huge_index": ([Claim("u", "x", p, np.full((1, 3), 2 ** 64 - 1, np.uint64))] + base, []),
            "int32_tris": ([Claim("i32", "x", p, t.astype(np.int32))], []),
            "position_2_62": ([Claim("p", "x", np.full((3, 3), 2 ** 62, np.int64), np.arange(3).reshape(1, 3))], []),
            "position_far": ([Claim("f", "x", p + 2 ** 31, t)] + base, []),
            "degenerate": ([Claim("d", "x", np.repeat(p[:1], 3, 0), np.arange(3).reshape(1, 3))], []),
            "unicode_and_control_names": ([Claim("\u00e9\"\\\n\x01\x7f\u00ff\u2028\b\f\r", "cl\t\"", p, t),
                                           Claim("z", "y", p, t)], []),
            "over_equals_under": (base, [Crossing(base[0].owner, base[0].owner, 0, "self")]),
            "crossing_ints": (base, [Crossing(base[0].owner, base[1].owner, c, f"r{c}") for c in
                                     (-1, 0, 1_000_000, 1_000_001, 2 ** 70)]),
        }
        for name, fn in (("declared_deck", F.declared_deck), ("r2b_stack_plus_patch", F.r2b_stack_plus_patch)):
            claims, xs = fn()
            cases[name + "_clearance"] = (claims, [Crossing(x.over, x.under, 1_000_000, x.relation_id) for x in xs])
            cases[name + "_reversed"] = (claims, [Crossing(x.under, x.over, x.min_clearance_mm, x.relation_id)
                                                  for x in xs])
        codes = set()
        for name, (claims, xs) in cases.items():
            rep, _ = self.assertSameReport(claims, xs, label=name)
            codes |= {e["code"] for e in rep["errors"]}
        for pol in (Policy(back_to_back="ERROR"), Policy(theta_f_cos2=(1, 1024), alpha_sin2=(1, 4)),
                    Policy(coincide_mm=0), Policy(coincide_mm=1_000_000)):
            for name in ("r03_vertical_same_facing", "r03_opposite_order", "party_walls", "steep_flat_straddle"):
                claims, xs = getattr(F, name)()
                rep, _ = self.assertSameReport(claims, xs, policy=pol, label=(name, pol))
                codes |= {e["code"] for e in rep["errors"]}
        self.assertTrue({"COLLAPSED_STACKED_CROSSING", "CLEARANCE_VIOLATION", "INVALID_CLAIM", "DUPLICATE_CLAIM_RECORD",
                         "INVALID_CROSSING", "CROSSING_WITHOUT_OVERLAP", "BACK_TO_BACK_CONTACT"} <= codes, codes)

    def test_targeted_boundary_cases(self):
        # each case pins one rule that random scenes rarely reach (tools/native/rust4_mutants.py survivors)
        tri = [[(0, 0, 0), (10, 0, 0), (0, 10, 0)]]
        cases = {
            # conflict piece entirely below: min |dz| comes from hi, not lo (Python min(abs(lo), abs(hi)))
            "abs_from_hi": ([F.claim_m("a", "road", tri),
                             F.claim_m("b", "road", [[(0, 0, 0.01), (10, 0, 0.04), (0, 10, 0.04)]])], []),
            # deck exactly at the declared clearance: f - C == 0 everywhere is NOT a violation (strict s < 0)
            "clearance_exact": (F.declared_deck()[0], [Crossing("f-deck", "f-road", 6500, "rel-1")]),
            # duplicate owner: idx_of keeps the LAST index (the pieces belong to the second "a")
            "idx_of_last": ([F.claim_m("a", "road", F.rect(100, 100, 110, 110)), F.claim_m("a", "road", F.rect(0, 0, 10, 10)),
                             F.claim_m("b", "deck", F.rect(0, 0, 10, 10, 5.0))], [Crossing("b", "a", 1000, "r")]),
            # many records of one owner: the owner sort must be stable (errors carry each record's class)
            "stable_sort": ([F.claim_m("z", "x", tri)] + [F.claim_q("dup", f"c{k:02d}", [[(0, 0, 0)] * 3])
                                                          for k in range(64)] + [F.claim_m("a", "x", tri)], []),
        }
        for name, (claims, xs) in cases.items():
            self.assertSameReport(claims, xs, label=name)
        # exactly 45 degrees under theta_F = 45 degrees: flat iff den N_h^2 - num |N|^2 >= 0 (equality is flat)
        c45 = [F.claim_m("t", "road", [[(0, 0, 0), (10, 0, 0), (0, 10, 10)]]), F.claim_m("u", "road", tri)]
        rep, _ = self.assertSameReport(c45, [], policy=Policy(theta_f_cos2=(1, 2)), label="flat_equality")
        self.assertEqual(rep["stats"]["steep_triangles"], 0)

    def test_exact_reporting_path_is_reached_and_equal(self):
        # skinny stacks: ill-conditioned edge-edge denominators force the exact quotient path (M1-R08)
        n_exact = 0
        for dz in (1, 1000, 100000, 1 << 30):
            claims, xs = F.m1r08_skinny_stack(dz)
            _, cnt = self.assertSameReport(claims, xs, label=dz)
            n_exact += cnt["report_exact_rows"]
        rng = np.random.default_rng(3)
        for k in range(30):                                   # long thin slivers crossing at tiny angles
            L = 2 ** int(rng.integers(26, 31))
            claims = []
            for o in range(2):
                y = int(rng.integers(-50, 50))
                pos = np.array([[0, y, 1000 * o], [L, y + int(rng.integers(1, 4)), 1000 * o + 7],
                                [int(rng.integers(0, L)), y - int(rng.integers(1, 4)), 1000 * o + 3]], np.int64)
                claims.append(Claim(f"s{o}", "deck", pos + np.array([F.A_Q, 0, 0]), np.arange(3).reshape(1, 3)))
            _, cnt = self.assertSameReport(claims, [], label=("sliver", k))
            n_exact += cnt["report_exact_rows"]
        self.assertGreater(n_exact, 0, "the exact reporting path was never reached")

    def test_threads_do_not_change_bytes(self):
        rng = np.random.default_rng(9)
        for k in range(6):
            claims, xs = _scene(rng, k)
            self.assertEqual(_native_bytes(claims, xs, threads=1)[0], _native_bytes(claims, xs, threads=2)[0])

    def test_origin_out_of_range_raises_like_the_reference(self):
        class Fr:
            origin_q = (2 ** 62, 0, 0)
            basis = F.FRAME.basis
        claims, xs = F.party_walls()
        with self.assertRaisesRegex(ValueError, "frame origin outside"):
            OX.validate(claims, xs, Fr)
        with self.assertRaisesRegex(ValueError, "frame origin outside"):
            NB.engine(mode="accel", lib=LIB).run(claims, xs, Fr)

    def test_unsupported_inputs_are_refused_before_execution(self):
        claims, xs = F.party_walls()
        c = claims[0]
        bad = {
            "owner_not_str": ([Claim(7, c.feature_class, c.positions_q, c.triangles)], []),
            "class_not_str": ([Claim("a", None, c.positions_q, c.triangles)], []),
            "positions_float": ([Claim("a", "x", c.positions_q.astype(float), c.triangles)], []),
            "positions_int32": ([Claim("a", "x", c.positions_q.astype(np.int32), c.triangles)], []),
            "clearance_bool": (claims, [Crossing(c.owner, claims[1].owner, True, "r")]),
            "clearance_float": (claims, [Crossing(c.owner, claims[1].owner, 1.0, "r")]),
            "relation_not_str": (claims, [Crossing(c.owner, claims[1].owner, 1, 5)]),
            "surrogate": ([Claim("\udcff", "x", c.positions_q, c.triangles)], []),
        }
        with mock.patch.object(LIB, "validate", side_effect=AssertionError("native executed")):
            for name, (cl, x) in bad.items():
                for mode in ("accel", "shadow"):
                    with self.assertRaises(NB.NativeUnsupported, msg=(name, mode)):
                        NB.engine(mode=mode, lib=LIB).run(cl, x, F.FRAME)


class _FakeLib:
    """A library double returning (possibly mutated) native report bytes; everything else from the real library."""

    def __init__(self, real, mutate):
        self.real, self.mutate = real, mutate
        self.path, self.identity, self.reference_digest = real.path, dict(real.identity), real.reference_digest
        self.caps = set(real.caps)

    def require(self, cap):
        return self.real.require(cap)

    def validate(self, m, threads=1):
        data, cnt = self.real.validate(m, threads)
        return self.mutate(data), cnt


def _mut_json(fn):
    def m(data):
        d = json.loads(data)
        fn(d)
        return json.dumps(d, ensure_ascii=False, separators=(",", ":")).encode()
    return m


MUTATIONS = {
    "stats_counter_plus_one": _mut_json(lambda d: d["stats"].__setitem__("triangles", d["stats"]["triangles"] + 1)),
    "height_key_added_with_zero": _mut_json(lambda d: d["stats"].setdefault("height_fallbacks", 0) if
                                            "height_fallbacks" not in d["stats"] else d["stats"].__setitem__(
                                                "height_fallbacks", d["stats"]["height_fallbacks"] + 1)),
    "stats_key_dropped": _mut_json(lambda d: d["stats"].pop(sorted(d["stats"])[0])),
    "status_flipped": _mut_json(lambda d: d.__setitem__("status", "OK" if d["status"] == "ERROR" else "ERROR")),
    "error_dropped_or_added": _mut_json(lambda d: d["errors"].pop() if d["errors"] else
                                        d["errors"].append({"code": "X"})),
    "key_order_changed": _mut_json(lambda d: d.__setitem__("schema", d.pop("schema"))),
    "whitespace": lambda b: b.replace(b",", b", ", 1),
    "pieces_changed": _mut_json(lambda d: [s.__setitem__("pieces", s["pieces"] + 1) for s in d["stacked"]] or
                                d["stats"].__setitem__("flat_pieces", d["stats"]["flat_pieces"] + 1)),
}


@unittest.skipIf(LIB is None, f"RUST-4 native gate not built: {WHY}")
class ShadowFailsClosed(unittest.TestCase):
    def test_every_report_mutation_fails_closed_and_writes_no_cache_entry(self):
        from compiler.build import Builder
        for mname, mut in MUTATIONS.items():
            for fx in ("shared_edge_contact", "party_walls", "declared_deck", "r03_coplanar_2cm"):
                claims, xs = getattr(F, fx)()
                eng = NB.engine(mode="shadow", lib=_FakeLib(LIB, mut))
                with tempfile.TemporaryDirectory(prefix="o3e-r4-", dir=TMP) as td:
                    b = Builder(Path(td))
                    with self.assertRaises(NB.NativeDisagreement, msg=(mname, fx)):
                        b.run("ownership", "v", {"x": fx}, lambda: canon.canonical_bytes(eng.validate(claims, xs,
                                                                                                      F.FRAME)),
                              variant=eng.variant())
                    self.assertEqual(list(b.actions_dir.iterdir()) if b.actions_dir.exists() else [], [],
                                     (mname, fx))

    def test_unmutated_double_passes(self):
        claims, xs = F.party_walls()
        NB.engine(mode="shadow", lib=_FakeLib(LIB, lambda b: b)).run(claims, xs, F.FRAME)


@unittest.skipIf(LIB is None, f"RUST-4 native gate not built: {WHY}")
class NoHookPath(unittest.TestCase):
    def test_hook_machinery_is_gone(self):
        for name in ("_bound_validate", "_Accel", "_Observer", "_HOOKS", "validate_crosschecked", "_observe",
                     "_accelerate", "level_from_env"):
            self.assertFalse(hasattr(NB, name), name)

    def test_accel_runs_no_python_gate_code(self):
        claims, xs = F.declared_deck()
        boom = AssertionError("Python gate code executed in accel")
        names = [n for n, v in vars(OX).items() if callable(v) and n.startswith("_") and not n.startswith("__")
                 and n not in ("_U",)] + ["validate", "mixed_phase_mask", "frame_matrix"]
        with mock.patch.multiple(OX, **{n: mock.DEFAULT for n in names}) as mocks:
            for mk in mocks.values():
                mk.side_effect = boom
            rep, rec = NB.engine(mode="accel", lib=LIB).run(claims, xs, F.FRAME)
        self.assertEqual(rec["entry"], "direct")
        self.assertEqual(NB.reference_bytes(rep), _ref_bytes(claims, xs))

    def test_check_level_env_is_an_error_not_ignored(self):
        with mock.patch.dict(os.environ, {"O3E_NATIVE_GATE_CHECK": "full"}):
            with self.assertRaisesRegex(ValueError, "removed"):
                NB.engine()
        with mock.patch.dict(os.environ, {"O3E_NATIVE_GATE_CHECK": "off"}):
            self.assertIs(NB.engine(mode="off"), NB._DEFAULT_ENGINE)


@unittest.skipIf(LIB is None, f"RUST-4 native gate not built: {WHY}")
class Identity(unittest.TestCase):
    def test_reference_pin(self):
        self.assertEqual(LIB.reference(), OX.validator_digest())
        fake = _FakeLib(LIB, lambda b: b)
        fake.reference_digest = "sha256:" + "0" * 64
        for mode in ("accel", "shadow"):
            with self.assertRaisesRegex(NB.NativeUnavailable, "rebuild"):
                NB.engine(mode=mode, lib=fake)

    def test_variant_is_a_deep_copy(self):
        eng = NB.engine(mode="shadow", lib=LIB)
        v1 = eng.variant()
        v1["native"]["caps"].clear()
        v1["native"]["sha256"] = "x"
        self.assertEqual(eng.variant(), NB.engine(mode="shadow", lib=LIB).variant())
        self.assertNotEqual(eng.variant()["native"]["caps"], [])
        self.assertEqual(eng.variant()["entry"], "direct")

    def test_library_is_executed_from_its_content_addressed_copy(self):
        with tempfile.TemporaryDirectory(prefix="o3e-r4lib-", dir=TMP) as td:
            src = Path(td) / "libo3e_core.so"
            shutil.copyfile(LIB.path, src)
            a = NB._Lib(src)
            self.assertNotEqual(a.loaded_path, str(src))
            self.assertIn(a.identity["sha256"], a.loaded_path)
            with open(src, "ab") as f:                          # rebind: same path, different bytes
                f.write(b"\0" * 16)
            b = NB._Lib(src)
            self.assertNotEqual(a.identity["sha256"], b.identity["sha256"])
            self.assertNotEqual(a.loaded_path, b.loaded_path)  # a new handle, never the cached handle of a
            self.assertEqual(NB._sha256_file(b.loaded_path), b.identity["sha256"])
            claims, xs = F.party_walls()
            self.assertEqual(b.validate(NB._marshal(claims, xs, F.FRAME, OX.DEFAULT_POLICY))[0],
                             _ref_bytes(claims, xs))


if __name__ == "__main__":
    unittest.main()
