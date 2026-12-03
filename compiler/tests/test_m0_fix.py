"""TASK M0-fix: fail-first regression tests for review findings M0-R01..R08 (reviews/M0-review.md).

Tests that exercise stable public behaviour (compile/verify CLI, ownership.validate, coordinates, Observation) were run
against the pre-fix code (af1043a) and failed there; see handoffs/M0-fix-1.md for the recorded failures. Tests of the
new identity-ledger API necessarily fail on the old code by absence of the API; their invariants are listed there too.
"""
import json
import random
import signal
import subprocess
import unittest
from fractions import Fraction
from pathlib import Path
from unittest import mock

import numpy as np

from compiler import canon, fixtures
from compiler import coordinates as C
from compiler.observations import Kind, Observation, Provenance

from .helpers import PY, REPO, TmpCase, load_spec, run_cli, write_spec

PROV = Provenance("src-a", "1", "2026-01-01", "synthetic", "CC0-1.0", "Test data", ("gen@1",))
TRI = np.array([[0, 1, 2]], dtype=np.int64)


def obs(key, z=0, src="src-a", cls="road", version="1"):
    p = Provenance(src, version, "2026", "synthetic", "CC0-1.0", "t", ("gen@1",))
    pos = np.array([[0, 0, z], [10, 0, z], [0, 10, z]], dtype=np.int64) + 10 ** 6
    return Observation(key, cls, Kind.OBSERVED, "sha256:" + "0" * 64, pos, TRI, p)


def ids_by_key(release_dir):
    feats = json.loads((Path(release_dir) / "features.json").read_bytes())["features"]
    return {tuple(f["external_keys"][0]): f["feature_id"] for f in feats}


def compile_ok(spec_path, out):
    code, r = run_cli("compile", "--fixture-file", spec_path, "--out", out)
    if code != 0:
        raise AssertionError(f"compile failed: {r}")
    return r


# ---- M0-R01: identity ---------------------------------------------------------------------------------------------
class R01Identity(TmpCase):
    def test_alternate_birth_observation_gives_same_id(self):
        """Identity must not depend on the content of the first observation (geometry/class/provenance)."""
        a = load_spec("stacked_crossing")
        b = load_spec("stacked_crossing")
        for f in b["features"]:
            if f["key"] == "bridge/deck":
                f["shape"]["profile"] = [[-15000, 7300]]
                f["class"] = "bridge_deck"
        b["sources"]["syn-roads"]["source_version"] = "2"
        ra = compile_ok(write_spec(a, self.tmp / "a.json"), self.tmp / "oa")
        rb = compile_ok(write_spec(b, self.tmp / "b.json"), self.tmp / "ob")
        self.assertEqual(ids_by_key(ra["release_dir"]), ids_by_key(rb["release_dir"]))

    def test_recovery_after_updates_keeps_ids_and_lost_pointer_fails_closed(self):
        spec = load_spec("stacked_crossing")
        p = write_spec(spec, self.tmp / "s.json")
        out = self.tmp / "out"
        compile_ok(p, out)
        for f in spec["features"]:
            if f["key"] == "bridge/deck":
                f["shape"]["profile"] = [[-15000, 7100]]
        write_spec(spec, p)
        r2 = compile_ok(p, out)
        ids2 = ids_by_key(r2["release_dir"])
        # loss of non-release state (state/ dir) must not change identity: the ledger travels with the release
        import shutil
        shutil.rmtree(out / "state", ignore_errors=True)
        r3 = compile_ok(p, out)
        self.assertEqual(ids_by_key(r3["release_dir"]), ids2)
        # loss of the commit pointer in an initialized workspace: fail closed, never silently re-genesis
        (out / "CURRENT").unlink()
        code, r = run_cli("compile", "--fixture-file", p, "--out", out)
        self.assertEqual(code, 2, r)
        self.assertIn("LEDGER", json.dumps(r))

    def test_multi_source_reconciliation_and_lineage_across_restart(self):
        from compiler.identity import IdentityError, IdentityLedger
        led = IdentityLedger("t")
        r = led.reconcile([obs("k1"), obs("k2", z=1)])
        f1 = r.assignment[obs("k1").observation_id]
        f2 = r.assignment[obs("k2", z=1).observation_id]
        b_alias = ("src-b", "B-77")
        ob = obs("B-77", src="src-b", z=3)
        led.add_alias(f1, b_alias, reason="matched by curator")
        with self.assertRaises(IdentityError):                        # unresolved: two geometries, no selection
            led.reconcile([obs("k1"), ob, obs("k2", z=1)])
        led.select(f1, ("src-a", "k1"), reason="higher accuracy")
        r = led.reconcile([obs("k1"), ob, obs("k2", z=1)])
        self.assertEqual(r.geometry[f1].observation_id, obs("k1").observation_id)
        self.assertEqual([o.observation_id for o in r.supporting[f1]], [ob.observation_id])
        led2 = IdentityLedger.from_record(json.loads(canon.canonical_bytes(led.to_record())))   # restart
        self.assertEqual(led2.digest, led.digest)
        c1, c2 = led2.split(f1, [[("src-a", "k1")], [b_alias]], reason="two carriageways")
        m = led2.merge([c2, f2], reason="joined")
        led3 = IdentityLedger.from_record(json.loads(canon.canonical_bytes(led2.to_record())))  # restart
        self.assertEqual(led3.resolve(f1), sorted([c1, m]))
        self.assertEqual(led3.resolve(f2), [m])
        self.assertEqual(led3.fid_of(b_alias), m)
        self.assertEqual(led3.entries[m]["predecessors"], sorted([c2, f2]))
        allocated = [f1, f2, c1, c2, m]
        self.assertEqual(len(set(allocated)), 5)
        serials = [led3.entries[f]["serial"] for f in allocated]
        self.assertEqual(serials, sorted(serials))                     # monotonic, never reused

    def test_ids_are_opaque_serials_independent_of_content(self):
        from compiler.identity import IdentityLedger
        a, b = IdentityLedger("t"), IdentityLedger("t")
        fa = a.reconcile([obs("k", z=0)]).assignment[obs("k", z=0).observation_id]
        fb = b.reconcile([obs("k", z=99, cls="tunnel")]).assignment[obs("k", z=99, cls="tunnel").observation_id]
        self.assertEqual(fa, fb)
        self.assertEqual(a.events[0]["type"], "CREATE")
        self.assertEqual(a.events[0]["serial"], 1)


# ---- M0-R02: lifecycle atomicity ------------------------------------------------------------------------------------
class R02Lifecycle(unittest.TestCase):
    def _ledger(self):
        from compiler.identity import IdentityLedger
        led = IdentityLedger("t")
        r = led.reconcile([obs("a"), obs("b", z=1), obs("c", z=2)])
        return led, [r.assignment[o.observation_id] for o in (obs("a"), obs("b", z=1), obs("c", z=2))]

    def _snapshot(self, led):
        return (led.digest, canon.canonical_bytes(led.to_record()), json.dumps(led.state_record(), sort_keys=True))

    def _assert_rejected_atomically(self, led, fn):
        from compiler.identity import IdentityError, IdentityLedger
        before = self._snapshot(led)
        with self.assertRaises(IdentityError):
            fn()
        self.assertEqual(self._snapshot(led), before)
        replay = IdentityLedger.from_record(json.loads(before[1]))
        self.assertEqual(self._snapshot(replay), before)

    def test_invalid_operations_rejected_atomically(self):
        led, (fa, fb, fc) = self._ledger()
        A, B = ("src-a", "a"), ("src-a", "b")
        self._assert_rejected_atomically(led, lambda: led.split(fa, [[A], [B]], reason="x"))        # foreign alias
        self._assert_rejected_atomically(led, lambda: led.split(fa, [[], []], reason="x"))          # undisposed alias
        self._assert_rejected_atomically(led, lambda: led.split(fa, [[A]], reason="x"))             # < 2 children
        self._assert_rejected_atomically(led, lambda: led.merge([fa, fa], reason="x"))              # duplicate parents
        self._assert_rejected_atomically(led, lambda: led.merge([fa], reason="x"))                  # single parent
        self._assert_rejected_atomically(led, lambda: led.merge([fa, "f-nope"], reason="x"))        # unknown parent
        self._assert_rejected_atomically(led, lambda: led.add_alias(fb, A, reason="x"))             # owned alias
        self._assert_rejected_atomically(led, lambda: led.import_legacy(fa, [("src-x", "y")]))      # reused ID
        led.retire(fc, reason="demolished")
        self._assert_rejected_atomically(led, lambda: led.merge([fa, fc], reason="x"))              # retired parent
        self._assert_rejected_atomically(led, lambda: led.retire(fc, reason="again"))
        self._assert_rejected_atomically(led, lambda: led.reconcile([obs("c", z=5)]))               # released key
        self._assert_rejected_atomically(led, lambda: led.reconcile([obs("n1"), obs("n1", z=9)]))   # dup in batch

    def test_three_children_split_terminates_with_fresh_ids(self):
        led, (fa, fb, fc) = self._ledger()
        kids = led.split(fa, [[("src-a", "a")], [], []], reason="three")
        self.assertEqual(len(set(kids)), 3)
        self.assertTrue(set(kids).isdisjoint({fa, fb, fc}))

    def test_source_key_reuse_needs_explicit_decision(self):
        led, (fa, fb, fc) = self._ledger()
        led.retire(fc, reason="demolished")
        new = led.create([("src-a", "c")], reason="source recycled key c for a new object", reuse_released=True)
        self.assertNotEqual(new, fc)
        self.assertEqual(led.reconcile([obs("c", z=5)]).assignment[obs("c", z=5).observation_id], new)

    def test_replay_rejects_invalid_transition_even_with_valid_chain(self):
        from compiler.identity import IdentityError, IdentityLedger
        led, (fa, fb, fc) = self._ledger()
        rec = json.loads(canon.canonical_bytes(led.to_record()))
        bad = {"type": "MERGE", "parents": [fa, fa], "child": {"fid": led.format_fid(4), "serial": 4},
               "aliases": [["src-a", "a"]], "select": None, "reason": "forged"}
        bad.update(seq=len(rec["events"]), prev=rec["head"])
        rec["events"].append(bad)
        rec["head"] = canon.digest_obj(bad)
        rec["next_serial"] = 5
        with self.assertRaises(IdentityError):
            IdentityLedger.from_record(rec)


# ---- M0-R03: ownership gate ------------------------------------------------------------------------------------------
def square(x0, y0, size, z, z2=None):
    z2 = z if z2 is None else z2
    v = np.array([[x0, y0, z], [x0 + size, y0, z], [x0 + size, y0 + size, z2], [x0, y0 + size, z2]], float)
    return v[[[0, 1, 2], [0, 2, 3]]]


def fan_square(x0, y0, size, z, n=4):
    """Same square as square() but tessellated as an n x n grid (different triangulation, same surface)."""
    xs = np.linspace(x0, x0 + size, n + 1)
    out = []
    for i in range(n):
        for j in range(n):
            a, b, c, d = (xs[i], xs[j]), (xs[i + 1], xs[j]), (xs[i + 1], xs[j + 1]), (xs[i], xs[j + 1])
            out += [[a, b, c], [a, c, d]]
    t = np.array(out, float)
    return np.concatenate([t, np.full(t.shape[:2] + (1,), z)], axis=2)


def wall(x0, x1, y, z0, z1, facing=+1):
    """Vertical rectangle in the plane y=const; facing +1 => normal +y, -1 => normal -y."""
    p = np.array([[x0, y, z0], [x1, y, z0], [x1, y, z1], [x0, y, z1]], float)
    t = p[[[0, 2, 1], [0, 3, 2]]] if facing > 0 else p[[[0, 1, 2], [0, 2, 3]]]
    return t


def codes(rep):
    return sorted({e["code"] for e in rep["errors"]})


class R03Ownership(unittest.TestCase):
    """M0-S2: ported to the ONE exact gate (ownership_exact); the two approximate validators were deleted."""
    def validators(self):
        from compiler.ownership_exact import validate
        from compiler.tests.fixtures_rca import FRAME
        return (("exact", lambda claims, xs: validate(claims, xs, FRAME)),)

    def test_tiny_coplanar_claims_rejected(self):
        from compiler.tests.fixtures_rca import claim_m as Claim
        for name, v in self.validators():
            rep = v([Claim("f-a", "road", square(0, 0, 0.02, 0)), Claim("f-b", "road", square(0, 0, 0.02, 0))], [])
            self.assertIn("DOUBLE_OWNERSHIP", codes(rep), name)

    def test_coincident_vertical_surfaces_rejected_back_to_back_allowed(self):
        from compiler.tests.fixtures_rca import claim_m as Claim
        for name, v in self.validators():
            same = v([Claim("f-a", "building", wall(0, 10, 0, 0, 5, +1)),
                      Claim("f-b", "building", wall(2, 12, 0.01, 0, 5, +1))], [])
            self.assertIn("DOUBLE_OWNERSHIP", codes(same), name)
            party = v([Claim("f-a", "building", wall(0, 10, 0, 0, 5, +1)),
                       Claim("f-b", "building", wall(0, 10, 0, 0, 5, -1))], [])
            self.assertEqual(party["status"], "OK", (name, party["errors"]))

    def test_empty_degenerate_and_nonfinite_claims_rejected_not_crashing(self):
        # M0-S2: claims are shipped int64 quanta, so "non-finite" becomes a float payload (wrong dtype) and an
        # out-of-domain position; degenerate means EXACTLY zero normal (no area floor)
        from compiler.ownership_exact import Claim as QC
        from compiler.tests.fixtures_rca import claim_m as Claim, claim_q
        good = Claim("f-g", "road", square(100, 100, 5, 0))
        degenerate = claim_q("f-x", "road", [[(0, 0, 0), (1, 1, 0), (2, 2, 0)]])          # collinear, zero area
        empty = QC("f-x", "road", np.zeros((0, 3), np.int64), np.zeros((0, 3), np.int64))
        floaty = QC("f-x", "road", good.positions_q.astype(float), good.triangles)
        far = QC("f-x", "road", good.positions_q + 2 ** 32, good.triangles)
        badidx = QC("f-x", "road", good.positions_q, good.triangles + 100)
        for name, v in self.validators():
            for bad in (empty, degenerate, floaty, far, badidx):
                rep = v([good, bad], [])
                self.assertIn("INVALID_CLAIM", codes(rep), name)

    def test_opposite_order_overlaps_between_same_owners_rejected(self):
        from compiler.tests.fixtures_rca import claim_m as Claim
        a = np.concatenate([square(0, 0, 10, 5), square(100, 0, 10, 0)])
        b = np.concatenate([square(0, 0, 10, 0), square(100, 0, 10, 5)])
        for name, v in self.validators():
            rep = v([Claim("f-a", "road", a), Claim("f-b", "road", b)], [])
            self.assertIn("INCONSISTENT_STACK_ORDER", codes(rep), name)

    def test_tessellation_independent_and_threshold(self):
        from compiler.ownership_exact import DEFAULT_POLICY
        from compiler.tests.fixtures_rca import claim_m as Claim
        COINCIDE_TOL = DEFAULT_POLICY.coincide_mm / 1000.0
        for name, v in self.validators():
            rep = v([Claim("f-a", "road", square(0, 0, 10, 0)), Claim("f-b", "terrain", fan_square(0, 0, 10, 0.0))], [])
            self.assertIn("DOUBLE_OWNERSHIP", codes(rep), name)
            near = v([Claim("f-a", "road", square(0, 0, 10, 0)),
                      Claim("f-b", "terrain", fan_square(0, 0, 10, COINCIDE_TOL - 0.001))], [])
            self.assertIn("DOUBLE_OWNERSHIP", codes(near), name)
            far = v([Claim("f-a", "road", square(0, 0, 10, 0)),
                     Claim("f-b", "terrain", fan_square(0, 0, 10, COINCIDE_TOL + 0.001))], [])
            self.assertEqual(far["status"], "OK", name)
            self.assertEqual(len(far["stacked"]), 1, name)


# ---- M0-R04: numeric and frame boundaries ---------------------------------------------------------------------------
FRAME = C.LocalFrame.from_record(fixtures.FRAME)
I64MIN = np.iinfo(np.int64).min


class R04Numeric(unittest.TestCase):
    def test_sentinels_and_unsigned_rejected_before_narrowing(self):
        prov = Provenance("s", "1", "2026", "synthetic", "CC0-1.0", "x", ("p@1",))
        bad_rows = [np.array([[I64MIN, 0, 0], [0, 0, 0], [1, 1, 1]], np.int64),
                    np.array([[2 ** 64 - 1, 0, 0], [0, 0, 0], [1, 1, 1]], np.uint64),
                    np.array([[2 ** 40, 0, 0], [0, 0, 0], [1, 1, 1]], np.int64),
                    np.array([[-(2 ** 40), 0, 0], [0, 0, 0], [1, 1, 1]], np.int64)]
        for rows in bad_rows:
            with self.assertRaises(C.PrecisionError, msg=str(rows[0])):
                Observation("k", "road", Kind.OBSERVED, FRAME.digest, rows, TRI, prov)
        for x in (1e300, -1e300, 2.0 ** 23, -(2.0 ** 23)):
            with self.assertRaises(C.PrecisionError, msg=str(x)):
                C.quantize_ecef(np.array([[x, 0.0, 0.0]]))
        with self.assertRaises(C.PrecisionError):
            C.quantize_ecef([[np.float32(1.5), 0.0, 0.0]])                      # mixed sequence, low precision
        with self.assertRaises(C.PrecisionError):
            C.geodetic_to_ecef(np.float32(52.0), 4.5, 0.0)                      # frame tooling also guarded

    def test_inverse_checks_shape_domain_and_extent(self):
        far = np.array([list(FRAME.origin_q)], np.int64)
        far[0, 0] += int(12000 / C.Q)
        for bad, err in ((far, C.FrameError), (np.array([[I64MIN, 0, 0]], np.int64), C.PrecisionError),
                         (np.zeros((2, 2), np.int64), C.FrameError), (np.zeros((2, 3), np.float64), C.PrecisionError)):
            with self.assertRaises(err, msg=str(bad)):
                FRAME.ecef_q_to_local(bad)

    def test_single_tie_policy_for_both_routes(self):
        # M0-S1 adaptation (invariant unchanged: one half-even tie policy on the ABSOLUTE grid, independent of origin
        # parity). Frames must now be the true ENU of their origin (review-2 H), so the identity basis at an origin
        # 8 km from the geocentre is replaced by the exact 0/1 ENU basis at lat=0, lon=0 (E=+Y, N=+Z, U=+X).
        basis = tuple(float(v).hex() for v in (0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 1.0, 0.0, 0.0))
        a_q = int(C.WGS84_A) * 2 ** 17
        for origin in ((a_q + 1, 3, -7), (a_q, 4, 8)):
            fr = C.LocalFrame(origin, basis)
            loc = np.array([[0.5 * C.Q, 1.5 * C.Q, -2.5 * C.Q], [-0.5 * C.Q, 2.5 * C.Q, 0.5 * C.Q]])
            absolute = C.dequantize_ecef(np.array([origin], np.int64)) + loc[:, [2, 0, 1]]
            self.assertTrue(np.array_equal(fr.local_to_ecef_q(loc), C.quantize_ecef(absolute)), origin)

    def test_frame_and_crs_records_validated(self):
        r = json.loads(json.dumps(FRAME.to_record()))
        r["origin_q"][0] = r["origin_q"][0] + 0.9
        with self.assertRaises(C.FrameError):
            C.LocalFrame.from_record(r)
        for field, val in (("crs_id", "EPSG:9999"), ("horizontal_datum", ""), ("epoch", ""), ("realization", " ")):
            r = json.loads(json.dumps(FRAME.to_record()))
            r["crs"][field] = val
            with self.assertRaises(C.FrameError, msg=field):
                C.LocalFrame.from_record(r)

    def test_forward_against_exact_rational_oracle_and_inverse_error_bound(self):
        b = [[Fraction(float.fromhex(h)) for h in FRAME.basis_hex[3 * i:3 * i + 3]] for i in range(3)]
        bf = FRAME.basis
        rng = np.random.default_rng(11)
        pts = np.concatenate([rng.uniform(-8192, 8192, (300, 3)),
                              np.array([[8192.0, 8192.0, 8192.0], [-8192.0, 8192.0, -8192.0], [1e-9, -1e-9, 0.0],
                                        [8191.999999, -8191.999999, 4095.5]])])
        k = FRAME.local_to_ecef_q(pts)
        q = Fraction(C.Q)
        u = Fraction(1, 2 ** 53)
        g3 = 3 * u / (1 - 3 * u)
        for p, kk in zip(pts, k):
            pf = [Fraction(float(v)) for v in p]
            for c in range(3):
                terms = [pf[r] * b[r][c] for r in range(3)]
                exact = FRAME.origin_q[c] + sum(terms) / q
                bound = g3 * sum(abs(t) for t in terms) / q                    # forward arithmetic error, quanta
                fl, fr_ = int(np.floor(float(exact))), exact - int(np.floor(float(exact)))
                if abs(fr_ - Fraction(1, 2)) > bound:                           # not within error of a tie
                    want = fl + (1 if fr_ > Fraction(1, 2) else 0)
                    self.assertEqual(int(kk[c]), want)
                else:
                    self.assertIn(int(kk[c]), (fl, fl + 1))
        back = FRAME.ecef_q_to_local(k)
        for kk, bb in zip(k, back):
            d = [Fraction(int(kk[c] - FRAME.origin_q[c])) * q for c in range(3)]
            for r in range(3):
                terms = [d[c] * Fraction(float(bf[r, c])) for c in range(3)]
                err = abs(Fraction(float(bb[r])) - sum(terms))
                self.assertLessEqual(err, g3 * sum(abs(t) for t in terms))


# ---- M0-R05: release + ledger as one transaction -------------------------------------------------------------------
class R05Transaction(TmpCase):
    def _driver(self, out, spec, point):
        from .test_crash import DRIVER
        return subprocess.run([PY, "-I", "-B", "-c", DRIVER, str(REPO), str(out), str(spec), point],
                              capture_output=True, text=True)

    def test_no_window_where_current_and_identity_state_disagree(self):
        spec = write_spec(load_spec("stacked_crossing"), self.tmp / "spec.json")
        out = self.tmp / "out"
        # M0-S1: the former "registry" kill point never fired any more (review-2 I). Kill right after the reference
        # switch instead (the old CURRENT/marker window); the committed state must verify with nothing else run.
        p = self._driver(out, spec, "after_current")
        self.assertEqual(p.returncode, -signal.SIGKILL, p.stderr)
        self.assertEqual(run_cli("verify", "--fixture-file", spec, "--out", out)[0], 0)

    def test_update_crash_keeps_old_generation_then_different_input_restart(self):
        d = load_spec("stacked_crossing")
        spec = write_spec(d, self.tmp / "spec.json")
        out = self.tmp / "out"
        old = compile_ok(spec, out)
        old_ids = ids_by_key(old["release_dir"])
        d2 = json.loads(json.dumps(d))
        d2["features"][3]["shape"]["profile"] = [[-15000, 7200]]
        write_spec(d2, spec)
        p = self._driver(out, spec, "current")
        self.assertEqual(p.returncode, -signal.SIGKILL, p.stderr)
        write_spec(d, self.tmp / "old.json")
        self.assertEqual(run_cli("verify", "--fixture-file", self.tmp / "old.json", "--out", out)[0], 0)
        d3 = json.loads(json.dumps(d2))                                         # different input on restart
        d3["features"].append(fixtures._strip("road/new", "road", "OBSERVED", "x", 200000, 230000, c=200000))
        write_spec(d3, spec)
        new = compile_ok(spec, out)
        new_ids = ids_by_key(new["release_dir"])
        for k, v in old_ids.items():
            self.assertEqual(new_ids[k], v, k)
        self.assertNotIn(new_ids[("syn-roads", "road/new")], old_ids.values())
        self.assertEqual(run_cli("verify", "--fixture-file", spec, "--out", out)[0], 0)

    def test_repair_never_removes_the_live_release(self):
        d = load_spec("flat_terrain")
        spec = write_spec(d, self.tmp / "spec.json")
        out = self.tmp / "out"
        r = compile_ok(spec, out)
        m = Path(r["release_dir"]) / "manifest.json"
        m.write_bytes(m.read_bytes().replace(b'"fixture":"flat_terrain"', b'"fixture":"flat_terraiN"'))
        p = self._driver(out, spec, "release")                                  # killed while republishing
        self.assertEqual(p.returncode, -signal.SIGKILL, p.stderr)
        from compiler.build import current_release
        cur = current_release(out)
        self.assertTrue(cur is not None and cur.is_dir(), "CURRENT dangles after an interrupted repair")
        compile_ok(spec, out)
        self.assertEqual(run_cli("verify", "--fixture-file", spec, "--out", out)[0], 0)

    def test_malformed_pointer_fails_closed(self):
        spec = write_spec(load_spec("flat_terrain"), self.tmp / "spec.json")
        out = self.tmp / "out"
        compile_ok(spec, out)
        (out / "CURRENT").write_text("../../../etc\n")
        self.assertEqual(run_cli("verify", "--fixture-file", spec, "--out", out)[0], 4)
        self.assertEqual(run_cli("compile", "--fixture-file", spec, "--out", out)[0], 2)

    def test_no_writer_exclusion_fails_closed(self):
        import builtins
        from compiler.store import OutputLock, StoreError
        real_import = builtins.__import__

        def no_fcntl(name, *a, **k):
            if name == "fcntl":
                raise ImportError("no fcntl")
            return real_import(name, *a, **k)
        with mock.patch.object(builtins, "__import__", no_fcntl):
            with self.assertRaises(StoreError):
                with OutputLock(self.tmp / "o"):
                    pass

    def test_verify_reads_one_captured_generation(self):
        from compiler import build, pipeline
        d = load_spec("flat_terrain")
        spec = write_spec(d, self.tmp / "spec.json")
        out = self.tmp / "out"
        first = compile_ok(spec, out)
        d2 = json.loads(json.dumps(d))
        d2["sources"]["syn-dem"]["attribution"] = "changed"
        spec2 = write_spec(d2, self.tmp / "spec2.json")
        real = build.verify_release

        def interleave(rel_dir, *a, **k):
            run_cli("compile", "--fixture-file", spec2, "--out", out, check=0)   # a writer commits meanwhile
            return real(rel_dir, *a, **k)
        with mock.patch.object(pipeline, "verify_release", interleave):
            v = pipeline.verify(spec, out)
        self.assertEqual((v["status"], v["release"]), ("OK", first["release"]))


# ---- M0-R07: provenance terms and evidence --------------------------------------------------------------------------
class R07Provenance(TmpCase):
    def _fails(self, spec, needle):
        code, r = run_cli("compile", "--fixture-file", write_spec(spec, self.tmp / "s.json"), "--out", self.tmp / "o")
        self.assertEqual((code, r.get("error")), (2, "ProvenanceError"), r)
        self.assertIn(needle, r["detail"])
        self.assertFalse((self.tmp / "o" / "CURRENT").exists())

    def test_unknown_or_missing_terms_rejected(self):
        s = load_spec("flat_terrain")
        s["sources"]["syn-dem"]["terms"] = ["no.such.terms@1"]
        self._fails(s, "UNKNOWN_TERMS")
        s = load_spec("flat_terrain")
        s["sources"]["syn-dem"].pop("terms", None)
        self._fails(s, "UNKNOWN_TERMS")

    def test_licence_label_must_match_resolved_terms(self):
        s = load_spec("flat_terrain")
        s["sources"]["syn-dem"]["licence_id"] = "CC-BY-4.0"
        self._fails(s, "TERMS_LICENCE_MISMATCH")

    def test_inferred_derivation_cannot_be_labelled_observed(self):
        s = load_spec("flat_terrain")
        s["sources"]["syn-dem"]["processing"] = ["synthetic.generate@1", "synthetic.infer-height@1"]
        self._fails(s, "MISLABELED_EVIDENCE")
        s["features"][0]["kind"] = "INFERRED"
        compile_ok(write_spec(s, self.tmp / "ok.json"), self.tmp / "ok")
        s["sources"]["syn-dem"]["processing"] = ["synthetic.generate@1", "unregistered-step@1"]
        self._fails(s, "UNKNOWN_PROCESSING_STEP")

    def test_observation_arrays_cannot_be_made_writable(self):
        o = obs("k")
        for arr in (o.positions_q, o.triangles):
            with self.assertRaises(ValueError):
                arr.flags.writeable = True

    def test_release_retains_rehashable_observation_records(self):
        r = compile_ok(fixtures.path("stacked_crossing"), self.tmp / "o")
        rel = Path(r["release_dir"])
        prov = json.loads((rel / "provenance.json").read_bytes())
        feats = {f["feature_id"]: f for f in json.loads((rel / "features.json").read_bytes())["features"]}
        for pf in prov["features"]:
            for o in pf["observations"]:
                self.assertEqual("obs-" + canon.hex_of(canon.digest_obj(o["body"])), o["observation_id"])
                self.assertTrue(o["provenance"]["terms"])
            g = pf["observations"][0]["body"]
            f = feats[pf["feature_id"]]
            pos = np.array(f["positions_q"], np.int64).reshape(-1, 3)
            self.assertEqual(canon.array_digest(pos), g["positions_q"])


# ---- M0-R06 / R08 (medium, cheap parts) ----------------------------------------------------------------------------
class R06R08(TmpCase):
    def test_manifest_shape_and_exact_product_set(self):
        from compiler.build import verify_release
        r = compile_ok(fixtures.path("flat_terrain"), self.tmp / "o")
        rel = Path(r["release_dir"])
        m = json.loads((rel / "manifest.json").read_bytes())
        for mutate in (lambda m: m["products"].pop("visual.glb"), lambda m: m["products"].update({"visual.glb": 7}),
                       lambda m: m.update({"products": []})):
            mm = json.loads(json.dumps(m))
            mutate(mm)
            d = self.tmp / "fake" / canon.hex_of(canon.digest_bytes(canon.canonical_bytes(mm)))
            d.mkdir(parents=True)
            for p in rel.iterdir():
                (d / p.name).write_bytes(p.read_bytes())
            (d / "manifest.json").write_bytes(canon.canonical_bytes(mm))
            self.assertEqual(verify_release(d)["status"], "CORRUPT")

    def test_malformed_cache_entry_is_a_miss(self):
        from compiler import pipeline
        out = self.tmp / "o"
        pipeline.compile_fixture(fixtures.path("flat_terrain"), out)
        for e in (out / "cache" / "actions").glob("*.json"):
            e.write_bytes(b"[1,2]")
        r = pipeline.compile_fixture(fixtures.path("flat_terrain"), out)
        self.assertGreater(len(r["executed"]), 0)

    def test_raw_permutation_and_relation_order(self):
        s = load_spec("stacked_crossing")
        extra = dict(s["relations"][0], min_clearance_mm=1000)
        s["relations"].append(extra)
        a = compile_ok(write_spec(s, self.tmp / "a.json"), self.tmp / "oa")
        rng = random.Random(5)

        def permute(o):
            if isinstance(o, dict):
                items = list(o.items())
                rng.shuffle(items)
                return {k: permute(v) for k, v in items}
            if isinstance(o, list) and o and isinstance(o[0], dict):
                o = [permute(v) for v in o]
                rng.shuffle(o)
                return o
            return o
        raw = permute(json.loads(json.dumps(s)))
        (self.tmp / "b.json").write_text(json.dumps(raw))               # raw, unsorted bytes (no fixture writer)
        b = compile_ok(self.tmp / "b.json", self.tmp / "ob")
        self.assertEqual(a["release"], b["release"])


if __name__ == "__main__":
    unittest.main()
