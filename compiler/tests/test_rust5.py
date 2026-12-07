"""RUST-5: ONE plain-data snapshot of every gate input (handoffs/RUST-5-design.md, reviews/R-RUST4b.md).
Invariants: I1 `Engine.run` reads every caller object exactly once (snapshot), in every mode; I2 the snapshot holds only
plain data (owned, read-only array copies; anything else -> InputNotPlain in every mode); I3 every engine (default Python,
accel, shadow's two engines) is fed from that one snapshot, so for ANY input the modes return identical bytes; I4 native
admission is a value rule on the snapshot; I5 every FFI buffer owns its allocation.
Native-only tests are skipped when the RUST-4 library is not built; O3E_REQUIRE_NATIVE=1 makes that a failure."""
import collections
import ctypes as C
import dataclasses
import os
import unittest

import numpy as np
from numpy.lib.stride_tricks import as_strided

from compiler import native_bridge as NB, ownership_exact as OX
from compiler.ownership_exact import Claim, Crossing, Policy
from compiler.tests import fixtures_rca as F

LIB, WHY = NB.load_library(need="rust4")
if LIB is None and os.environ.get("O3E_REQUIRE_NATIVE") == "1":
    raise RuntimeError(f"O3E_REQUIRE_NATIVE=1 but the RUST-4 native gate is unavailable: {WHY}")
MODES = ("off", "accel", "shadow")
TRI = np.array([[0, 0, 0], [10, 0, 0], [0, 10, 0]], np.int64)


def _run(mode, claims, xs, frame, policy=OX.DEFAULT_POLICY):
    rep, rec = NB.engine(mode=mode, lib=LIB).run(claims, xs, frame, policy)
    return NB.reference_bytes(rep), rec


def _all_modes(test, make, label=None):
    """make() -> fresh (claims, xs, frame, policy) for each mode (stateful doubles restart). Every mode must return the
    same bytes and shadow must not disagree. Returns the bytes."""
    out = {}
    for mode in MODES:
        out[mode], rec = _run(mode, *make())
        test.assertEqual(rec["mismatches"], 0, (label, mode))
    test.assertEqual(out["off"].decode(), out["accel"].decode(), (label, "off vs accel"))
    test.assertEqual(out["off"], out["shadow"], (label, "off vs shadow"))
    return out["off"]


class _Frame:
    def __init__(self, origin_q, basis):
        self.origin_q, self.basis = origin_q, basis


# ---- R-RUST4b item 1: a stateful crossings container ---------------------------------------------------------------------
class _FlipCrossings(list):
    """Same length every time; the first iteration yields a valid crossing, every later one the same crossing with
    min_clearance_mm = -1 (R-RUST4b: accel read it once -> OK, the reference re-read it -> INVALID_CROSSING)."""

    def __init__(self, good):
        super().__init__([good])
        self.good, self.bad, self.iterations = good, dataclasses.replace(good, min_clearance_mm=-1), 0

    def __iter__(self):
        self.iterations += 1
        return iter([self.good] if self.iterations == 1 else [self.bad])


# ---- R-RUST4b item 2: a frame getter that changes the origin after it was read ------------------------------------------
class _GetterFrame:
    def __init__(self):
        self._o = np.zeros(3, np.int64)
        self.reads = collections.Counter()

    @property
    def origin_q(self):
        self.reads["origin_q"] += 1
        return self._o

    @property
    def basis(self):
        self.reads["basis"] += 1
        self._o[0] = 2 ** 31                       # mutates the array handed out by origin_q
        return np.eye(3)


@unittest.skipIf(LIB is None, f"RUST-4 native gate not built: {WHY}")
class RRust4bCases(unittest.TestCase):
    def test_stateful_crossings_container_all_modes_agree(self):
        claims, xs = F.declared_deck()
        boxes = []

        def make():
            boxes.append(_FlipCrossings(xs[0]))
            return claims, boxes[-1], F.FRAME, OX.DEFAULT_POLICY
        got = _all_modes(self, make, "flip_crossings")
        self.assertEqual(got, NB.reference_bytes(OX.validate(claims, xs[:1], F.FRAME)))   # the first-read value
        self.assertEqual([b.iterations for b in boxes], [1, 1, 1], "the container is iterated once per call")

    def test_frame_getter_mutating_the_origin_all_modes_agree(self):
        claims = [Claim("t", "road", TRI, np.arange(3).reshape(1, 3))]
        frames = []

        def make():
            frames.append(_GetterFrame())
            return claims, [], frames[-1], OX.DEFAULT_POLICY
        got = _all_modes(self, make, "getter_frame")
        self.assertEqual(NB.json.loads(got)["status"], "OK")       # origin is the value read first: zero
        for fr in frames:
            self.assertEqual(dict(fr.reads), {"origin_q": 1, "basis": 1})

    def test_undersized_backing_buffer_never_reaches_the_native_call(self):
        """R-RUST4b B3: an exact, aligned, C-contiguous ndarray VIEW whose header claims more bytes than its allocation
        (as_strided) must be refused before the unsafe call. The spy never forwards a call (no out-of-bounds read even
        on a tree that would admit the view)."""
        called = []

        class Dll:
            def __init__(self, real):
                self._real = real

            def __getattr__(self, k):
                f = getattr(self._real, k)
                if k != "o3e_gate_validate":
                    return f

                class Spy:
                    def __setattr__(self, name, value):
                        setattr(f, name, value)

                    def __call__(self, *a):
                        called.append(a)
                        return NB._STATUS.index("BAD_ARGUMENT")
                return self.__dict__.setdefault("_spy", Spy())
        lib = NB._Lib(LIB.path, dll=Dll(C.CDLL(LIB.loaded_path or LIB.path)))
        claims, xs = F.declared_deck()
        good = NB._marshal(claims, xs, F.FRAME, OX.DEFAULT_POLICY)
        n = 0
        for key, a in good.items():
            if not isinstance(a, np.ndarray) or a.size < 2:
                continue
            small = np.zeros(1, a.dtype)
            view = as_strided(small, shape=(a.size,), strides=(a.dtype.itemsize,))
            self.assertTrue(type(view) is np.ndarray and view.flags.c_contiguous and view.flags.aligned)
            with self.assertRaises(NB.NativeUnsupported, msg=key):
                lib.validate(dict(good, **{key: view}))
            n += 1
        self.assertGreaterEqual(n, 8)
        self.assertEqual(called, [], "a view over an undersized allocation reached the native call")


# ---- whole invariant -------------------------------------------------------------------------------------------------
class _Counted:
    """Duck-typed record: every attribute read is counted in `log`; values come from `vals`."""

    def __init__(self, log, tag, **vals):
        self.__dict__["_c"] = (log, tag, vals)

    def __getattr__(self, k):
        log, tag, vals = self.__dict__["_c"]
        if k not in vals:
            raise AttributeError(k)
        log[(tag, k)] += 1
        return vals[k]


class _CountedList(list):
    def __init__(self, log, tag, items):
        super().__init__(items)
        self._log, self._tag = log, tag

    def __iter__(self):
        self._log[(self._tag, "__iter__")] += 1
        return super().__iter__()


def _counted_inputs(log, claims, xs, frame, policy):
    cl = _CountedList(log, "claims", [_Counted(log, f"claim{i}", owner=c.owner, feature_class=c.feature_class,
                                               positions_q=c.positions_q, triangles=c.triangles)
                                      for i, c in enumerate(claims)])
    xl = _CountedList(log, "crossings", [_Counted(log, f"x{i}", over=x.over, under=x.under,
                                                  min_clearance_mm=x.min_clearance_mm, relation_id=x.relation_id)
                                         for i, x in enumerate(xs)])
    fr = _Counted(log, "frame", origin_q=frame.origin_q, basis=frame.basis)
    pol = _Counted(log, "policy", t_v=policy.t_v, theta_f_cos2=policy.theta_f_cos2, alpha_sin2=policy.alpha_sin2,
                   back_to_back=policy.back_to_back, to_record=policy.to_record)
    return cl, xl, fr, pol


class _Shifty:
    """Hostile duck record: the first read of each attribute returns the true value; every later read returns a
    perturbed value, and every read also corrupts, in place, every array this record handed out before."""

    def __init__(self, **vals):
        self.__dict__["_s"] = (vals, collections.Counter(), [])

    def __getattr__(self, k):
        vals, n, handed = self.__dict__["_s"]
        if k not in vals:
            raise AttributeError(k)
        for a in handed:
            a[...] = a + 2 ** 40 if a.dtype.kind == "i" and a.dtype.itemsize == 8 else a * 0
        n[k] += 1
        v = vals[k]
        if isinstance(v, np.ndarray):
            v = v.copy()
            handed.append(v)
            return v
        if n[k] == 1:
            return v
        return {str: lambda s: s + "-shifted", int: lambda i: -1 - i}.get(type(v), lambda x: x)(v)


@unittest.skipIf(LIB is None, f"RUST-4 native gate not built: {WHY}")
class WholeInvariant(unittest.TestCase):
    def test_every_caller_attribute_is_read_exactly_once_in_every_mode(self):
        for fx in ("declared_deck", "party_walls", "r2b_stack_plus_patch"):
            claims, xs = getattr(F, fx)()
            for mode in MODES:
                log = collections.Counter()
                got, _ = _run(mode, *_counted_inputs(log, claims, xs, F.FRAME, OX.DEFAULT_POLICY))
                self.assertEqual(got, NB.reference_bytes(OX.validate(claims, xs, F.FRAME)), (fx, mode))
                expect = {("claims", "__iter__"), ("crossings", "__iter__")}
                expect |= {(f"claim{i}", k) for i in range(len(claims))
                           for k in ("owner", "feature_class", "positions_q", "triangles")}
                expect |= {(f"x{i}", k) for i in range(len(xs))
                           for k in ("over", "under", "min_clearance_mm", "relation_id")}
                expect |= {("frame", "origin_q"), ("frame", "basis")}
                expect |= {("policy", k) for k in ("t_v", "theta_f_cos2", "alpha_sin2", "back_to_back", "to_record")}
                self.assertEqual(set(log), expect, (fx, mode))
                self.assertEqual({k: v for k, v in log.items() if v != 1}, {}, (fx, mode, "read more than once"))

    def test_hostile_records_give_identical_bytes_in_every_mode(self):
        for fx in ("declared_deck", "party_walls", "r03_coplanar_2cm", "shared_edge_contact"):
            claims, xs = getattr(F, fx)()

            def make():
                cl = [_Shifty(owner=c.owner, feature_class=c.feature_class, positions_q=c.positions_q,
                              triangles=c.triangles) for c in claims]
                xl = [_Shifty(over=x.over, under=x.under, min_clearance_mm=x.min_clearance_mm,
                              relation_id=x.relation_id) for x in xs]
                fr = _Shifty(origin_q=np.array(F.FRAME.origin_q, np.int64), basis=F.FRAME.basis)
                return cl, xl, fr, OX.DEFAULT_POLICY
            got = _all_modes(self, make, fx)
            self.assertEqual(got, NB.reference_bytes(OX.validate(claims, xs, F.FRAME)), fx)   # first-read values

    def test_getter_mutating_another_claims_array_cannot_split_the_engines(self):
        claims, xs = F.party_walls()
        victim = claims[0].positions_q.copy()

        class Evil:
            owner, feature_class = "zz", "bldg"
            positions_q = claims[1].positions_q

            @property
            def triangles(self):
                victim[:] = victim + 2 ** 33            # the first claim's array, already read by the snapshot
                return claims[1].triangles

        def make():
            victim[:] = claims[0].positions_q
            return [Claim(claims[0].owner, claims[0].feature_class, victim, claims[0].triangles), Evil()], xs, \
                F.FRAME, OX.DEFAULT_POLICY
        _all_modes(self, make, "evil_getter")

    def test_record_subclasses_cannot_act_after_capture(self):
        @dataclasses.dataclass(frozen=True)
        class C2(Claim):
            pass

        @dataclasses.dataclass(frozen=True)
        class X2(Crossing):
            def __eq__(self, o):
                return True
            __hash__ = Crossing.__hash__
        claims, xs = F.declared_deck()
        bad = Crossing(xs[0].over, xs[0].under, -5, "r-bad")
        make = (lambda: ([C2(c.owner, c.feature_class, c.positions_q, c.triangles) for c in claims],
                         [X2(x.over, x.under, x.min_clearance_mm, x.relation_id) for x in xs + [bad]], F.FRAME,
                         OX.DEFAULT_POLICY))
        got = _all_modes(self, make, "record_subclasses")
        self.assertEqual(got, NB.reference_bytes(OX.validate(claims, xs + [bad], F.FRAME)))  # dataclass semantics

    def test_policy_subclass_keeps_reference_semantics_by_default_and_is_refused_natively(self):
        class P(Policy):
            @property
            def t_v(self):
                return OX.mm_to_v(100)
        tri = [[(0, 0, 0), (10, 0, 0), (0, 10, 0)]]
        claims = [F.claim_m("a", "road", tri), F.claim_m("b", "road", [[(x, y, z + 0.075) for x, y, z in tri[0]]])]
        want = NB.reference_bytes(OX.validate(claims, [], F.FRAME, P()))
        self.assertEqual(NB.json.loads(want)["status"], "ERROR")
        self.assertEqual(_run("off", claims, [], F.FRAME, P())[0], want)
        for mode in ("accel", "shadow"):
            with self.assertRaises(NB.NativeUnsupported):
                _run(mode, claims, [], F.FRAME, P())


class Snapshot(unittest.TestCase):
    def test_snapshot_holds_owned_read_only_copies(self):
        claims, xs = F.declared_deck()
        frame = _Frame(np.array(F.FRAME.origin_q, np.int64), F.FRAME.basis)
        s = NB.snapshot(claims, xs, frame, OX.DEFAULT_POLICY)
        arrays = [s.frame.origin_q, s.frame.basis] + [v for c in s.claims for v in c if isinstance(v, np.ndarray)]
        self.assertEqual(len(arrays), 2 + 2 * len(claims))
        for a in arrays:
            self.assertIs(type(a), np.ndarray)
            self.assertTrue(a.flags.owndata and not a.flags.writeable)
            for src in [frame.origin_q, frame.basis] + [c.positions_q for c in claims] + [c.triangles for c in claims]:
                self.assertFalse(np.shares_memory(a, src))
        cl, x2, fr, pol = s.reference_args()
        self.assertEqual(NB.reference_bytes(OX.validate(cl, x2, fr, pol)),
                         NB.reference_bytes(OX.validate(claims, xs, frame)))
        with self.assertRaises(ValueError):
            cl[0].positions_q[0, 0] = 1                     # the reference cannot change what another engine sees
        with self.assertRaises(dataclasses.FrozenInstanceError):
            s.claims = ()

    def test_non_plain_values_are_refused_in_every_mode_before_any_engine(self):
        claims, xs = F.party_walls()
        c = claims[0]

        class S(str):
            pass

        class L(list):
            pass
        bad = {
            "masked_positions": ([Claim(c.owner, c.feature_class, np.ma.MaskedArray(c.positions_q), c.triangles)], [],
                                 F.FRAME),
            "ndarray_subclass": ([Claim(c.owner, c.feature_class, c.positions_q, c.triangles.view(np.matrix))], [],
                                 F.FRAME),
            "str_subclass_owner": ([Claim(S(c.owner), c.feature_class, c.positions_q, c.triangles)], [], F.FRAME),
            "object_clearance": (claims, [Crossing(c.owner, claims[1].owner, object(), "r")], F.FRAME),
            "object_dtype": ([Claim(c.owner, c.feature_class, c.positions_q.astype(object), c.triangles)], [], F.FRAME),
            "list_subclass_origin": (claims, [], _Frame(L(F.FRAME.origin_q), F.FRAME.basis)),
        }
        for name, (cl, x, fr) in bad.items():
            for mode in MODES if LIB is not None else ("off",):
                with mock_native_never_called():
                    with self.assertRaises(NB.InputNotPlain, msg=(name, mode)):
                        NB.engine(mode=mode, lib=LIB).run(cl, x, fr)

    def test_default_engine_bytes_and_identity_unchanged_on_plain_inputs(self):
        eng = NB.engine(mode="off")
        self.assertIsNone(eng.variant())
        names = sorted(set(list(F.MUST_FAIL) + list(F.MUST_PASS) + ["steep_flat_straddle"]))
        rng = np.random.default_rng(5)
        cases = [getattr(F, n)() for n in names]
        for _ in range(20):
            claims = [Claim(f"f{o}", "road", rng.integers(0, 2_000_000, (9, 3)).astype(np.int64) +
                            np.array([F.A_Q, 0, 0]), np.arange(9).reshape(3, 3)) for o in range(4)]
            cases.append((claims, [Crossing("f0", "f1", int(rng.choice([0, 100, -1])), "x")]))
        for claims, xs in cases:
            for pol in (OX.DEFAULT_POLICY, Policy(back_to_back="ERROR"), Policy(theta_f_cos2=[1, 2])):
                rep = eng.validate(claims, xs, F.FRAME, pol)
                ref = OX.validate(claims, xs, F.FRAME, pol)
                self.assertEqual(rep, ref)                                  # same Python types (lists stay lists)
                self.assertEqual(NB.reference_bytes(rep), NB.reference_bytes(ref))


@unittest.skipIf(LIB is None, f"RUST-4 native gate not built: {WHY}")
class ImportedReference(unittest.TestCase):
    """R-RUST4b nit 1: the imported ownership_exact may differ from the file whose digest the library pins (imported,
    edited, then native_bridge imported: both digests read the NEW file). The engine must compare the imported
    definitions with the file on disk and refuse a difference."""

    @staticmethod
    def _imported_from(old, new):
        import types
        src = open(OX.__file__, encoding="utf-8").read()
        assert src.count(old) == 1, old
        m = types.ModuleType(OX.__name__)
        m.__file__, m.__package__ = OX.__file__, OX.__package__          # validator_digest() reads the real file
        exec(compile(src.replace(old, new), OX.__file__, "exec", dont_inherit=True), m.__dict__)
        return m

    def test_unmodified_import_is_accepted(self):
        self.assertEqual(NB._reference_drift(), [])
        NB.engine(mode="accel", lib=LIB)

    def test_imported_code_differing_from_the_pinned_file_is_refused(self):
        from unittest import mock
        edits = {"constant": ("_REPORT_ERR_V = 2 ** 14", "_REPORT_ERR_V = 2 ** 15"),
                 "function": ("return (mm * 2 ** V_PER_METRE_LOG2 + 500) // 1000",
                              "return (mm * 2 ** V_PER_METRE_LOG2 + 499) // 1000"),
                 "slots_class": ("return FE(-self.v, self.e)", "return FE(-self.v, self.e + 0)"),
                 "dataclass_default": ("coincide_mm: int = 50", "coincide_mm: int = 51")}
        for name, (old, new) in edits.items():
            mod = self._imported_from(old, new)
            self.assertEqual(mod.validator_digest(), LIB.reference_digest)   # the pin alone cannot see it
            with mock.patch.object(NB, "OX", mod):
                for mode in ("accel", "shadow"):
                    with self.assertRaises(NB.NativeUnavailable, msg=(name, mode)):
                        NB.engine(mode=mode, lib=LIB)


class mock_native_never_called:
    def __enter__(self):
        from unittest import mock
        self._p = mock.patch.object(LIB, "validate", side_effect=AssertionError("native executed")) if LIB else None
        if self._p:
            self._p.start()

    def __exit__(self, *a):
        if self._p:
            self._p.stop()


if __name__ == "__main__":
    unittest.main()
