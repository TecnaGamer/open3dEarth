"""RUST-2: opt-in native cross-check of the exact ownership gate (docs/NATIVE_STRATEGY.md).

The Python gate (ownership_exact.validate) stays the ONLY authority: its report is returned unchanged. When the
cross-check is on, the same call is run with two observation hooks (module attributes of ownership_exact are wrapped for
the duration of the call and restored in `finally`; ownership_exact.py itself is never edited). Each batch the gate
evaluates is re-evaluated by the native library (native/o3e-core, ONE ctypes call per batch of up to 200,000 pairs of
int64 V-coordinate triangles) and compared per pair/per sign:
  * `_classify` batches (F x F and steep pieces): pair class 0 none / 1 conflict / 2 up / 3 down, per pair;
  * `_filtered` steep-pair batches: near-parallel flag, sign(dot), projection axis, per pair;
  * level "full" also: every `_filtered` predicate batch (nonzero, flat, tilt, orients, orient, pair_steep) against the
    native exact 512-bit signs (all rows).
Any difference raises NativeDisagreement AFTER the Python report is complete (fail closed: the build must not
proceed on a gate whose independent re-computation disagrees). Missing/incompatible library: the check is skipped and
the reason is recorded (never an error, never a behaviour change).

RUST-3 (bottom of this file): `validate_accelerated` / env O3E_NATIVE_GATE=accel|shadow replaces the gate's candidate
sweep (`_box_pairs`) and `_classify` with native kernels (same flow, same report bytes); 'shadow' re-runs the Python
reference and fails closed. See docs/NATIVE_SWITCHOVER.md.

Enable: env O3E_NATIVE_GATE_CHECK = 1|decision (decision level) | full ; O3E_NATIVE_LIB overrides the library path;
O3E_NATIVE_THREADS (default 1, max 2 by project rules); O3E_NATIVE_GATE_LOG = path to append one JSON record per call.
Not thread-safe (it patches module globals). Default is OFF.
"""
from __future__ import annotations

import ctypes as C
import json
import os
import time

import numpy as np

from . import ownership_exact as OX

DEFAULT_LIB = "/home/tecnagamer/open3dearth-data/build/rust-target/release/libo3e_core.so"
_STATUS = ["OK", "NON_FINITE", "NOT_REPRESENTABLE", "OUT_OF_DOMAIN", "OUT_OF_EXTENT", "BAD_SHAPE", "BAD_ARGUMENT",
           "OVERFLOW", "PARSE", "NON_CANONICAL", "CHAIN_BROKEN", "BUFFER_TOO_SMALL", "PANIC"]
_PRED = {"_expr_nonzero": (0, 3), "_expr_flat": (1, 1), "_expr_pair_steep": (2, 4), "_expr_orients": (3, 18),
         "_expr_tilt_exclusion": (5, 2)}
_PRED_ORIENT = (6, 1)
_P = C.c_void_p
_MAX_DIFFS = 20


class NativeDisagreement(RuntimeError):
    def __init__(self, record):
        self.record = record
        super().__init__(f"native cross-check disagrees with the Python ownership gate: {record['mismatches']} "
                         f"mismatch(es), first: {record['first_diffs'][:3]}")


class _Lib:
    def __init__(self, path):
        self.path = path
        lib = C.CDLL(path)
        if lib.o3e_abi_version() != 1:
            raise OSError("o3e-core ABI mismatch")
        i8 = C.c_int8
        lib.o3e_gate_classify.argtypes = [_P, _P, C.c_size_t, C.c_int64, C.c_uint32, _P, _P]
        lib.o3e_gate_classify_idx.argtypes = [_P, C.c_size_t, _P, C.c_size_t, C.c_int64, C.c_uint32, _P, _P]
        lib.o3e_gate_steep.argtypes = [_P, _P, C.c_size_t, C.c_int64, C.c_int64, C.c_uint32, _P, _P]
        lib.o3e_pred_signs.argtypes = [C.c_uint32, _P, _P, C.c_size_t, _P, C.c_size_t, _P]
        lib.o3e_box_pairs.argtypes = [_P, _P, C.c_size_t, C.c_size_t, _P, _P, C.c_size_t, _P]
        lib.o3e_box_pairs.restype = C.c_int32
        lib.o3e_gate_classify_full.argtypes = [_P, _P, C.c_size_t, C.c_int64, C.c_uint32, _P, _P, _P, _P, _P]
        lib.o3e_gate_classify_full.restype = C.c_int32
        for f in (lib.o3e_gate_classify, lib.o3e_gate_classify_idx, lib.o3e_gate_steep, lib.o3e_pred_signs):
            f.restype = C.c_int32
        del i8
        self.lib = lib

    @staticmethod
    def _chk(rc, what):
        if rc != 0:
            raise RuntimeError(f"native {what}: status {_STATUS[rc] if 0 <= rc < len(_STATUS) else rc}")

    @staticmethod
    def _p(a):
        return a.ctypes.data_as(_P) if a.size else None

    def classify(self, A, B, t_v, threads=1):
        A, B = np.ascontiguousarray(A, np.int64), np.ascontiguousarray(B, np.int64)
        out = np.empty(len(A), np.int8)
        st = np.zeros(4, np.uint64)
        self._chk(self.lib.o3e_gate_classify(self._p(A), self._p(B), len(A), int(t_v), threads, self._p(out),
                                             self._p(st)), "gate_classify")
        return out, st

    def classify_idx(self, tris, pairs, t_v, threads=1):
        tris, pairs = np.ascontiguousarray(tris, np.int64), np.ascontiguousarray(pairs, np.int64)
        out = np.empty(len(pairs), np.int8)
        st = np.zeros(4, np.uint64)
        self._chk(self.lib.o3e_gate_classify_idx(self._p(tris), len(tris), self._p(pairs), len(pairs), int(t_v),
                                                 threads, self._p(out), self._p(st)), "gate_classify_idx")
        return out, st

    def steep(self, A, B, num, den, threads=1):
        A, B = np.ascontiguousarray(A, np.int64), np.ascontiguousarray(B, np.int64)
        out = np.empty((len(A), 3), np.int8)
        st = np.zeros(4, np.uint64)
        self._chk(self.lib.o3e_gate_steep(self._p(A), self._p(B), len(A), int(num), int(den), threads, self._p(out),
                                          self._p(st)), "gate_steep")
        return out, st

    def classify_full(self, A, B, t_v, threads=1):
        """RUST-3: (cls int8, lo f64, hi f64, flags uint8, stats uint64[7]) per CCW pair; see o3e_gate_classify_full."""
        A, B = np.ascontiguousarray(A, np.int64), np.ascontiguousarray(B, np.int64)
        n = len(A)
        cls, flags = np.empty(n, np.int8), np.empty(n, np.uint8)
        lo, hi = np.empty(n), np.empty(n)
        st = np.zeros(7, np.uint64)
        self._chk(self.lib.o3e_gate_classify_full(self._p(A), self._p(B), n, int(t_v), threads, self._p(cls),
                                                  self._p(lo), self._p(hi), self._p(flags), self._p(st)),
                  "gate_classify_full")
        return cls, lo, hi, flags, st

    def box_pairs(self, lo, hi, owner):
        """RUST-3: native equivalent of ownership_exact._box_pairs (same set, same order). One FFI call (a second only
        if the first output capacity guess was too small); bytes crossing: 2 float64 boxes + int64 owner in, (k,2) int64 out."""
        lo, hi = np.ascontiguousarray(lo, np.float64), np.ascontiguousarray(hi, np.float64)
        owner = np.ascontiguousarray(owner, np.int64)
        n, dim = (lo.shape if lo.ndim == 2 else (len(lo), 1))
        cnt = np.zeros(1, np.uint64)
        cap = max(16, 8 * n)
        for _ in range(2):
            out = np.empty((cap, 2), np.int64)
            self._chk(self.lib.o3e_box_pairs(self._p(lo), self._p(hi), n, dim, self._p(owner), self._p(out), cap,
                                             self._p(cnt)), "box_pairs")
            k = int(cnt[0])
            if k <= cap:
                return out[:k]
            cap = k
        raise RuntimeError("native box_pairs: capacity protocol violated")

    def pred(self, kind, rows, A, B, params):
        A = np.ascontiguousarray(A, np.int64)
        Bc = np.ascontiguousarray(B if B is not None else A, np.int64)
        prm = np.ascontiguousarray(params, np.int64)
        out = np.empty((rows, len(A)), np.int8)
        self._chk(self.lib.o3e_pred_signs(kind, self._p(A), self._p(Bc), len(A), self._p(prm), len(prm),
                                          self._p(out)), "pred_signs")
        return out


_LIB = None


def load_library(path=None):
    """(lib or None, reason or None). The reason is recorded by callers; absence is never an error."""
    global _LIB
    p = path or os.environ.get("O3E_NATIVE_LIB", DEFAULT_LIB)
    if _LIB is not None and _LIB.path == p:
        return _LIB, None
    try:
        _LIB = _Lib(p)
        return _LIB, None
    except (OSError, AttributeError) as e:
        return None, f"native library unavailable ({p}): {e}"


def level_from_env() -> str:
    v = os.environ.get("O3E_NATIVE_GATE_CHECK", "").strip().lower()
    return {"": "off", "0": "off", "off": "off", "1": "decision", "decision": "decision", "full": "full"}.get(v, "off")


def _threads() -> int:
    try:
        return max(1, min(2, int(os.environ.get("O3E_NATIVE_THREADS", "1"))))
    except ValueError:
        return 1


class _Observer:
    def __init__(self, lib, level, threads):
        self.lib, self.level, self.threads = lib, level, threads
        self.rec = {"level": level, "threads": threads, "compared": {}, "mismatches": 0, "first_diffs": [],
                    "native_s": 0.0, "py_classify_s": 0.0, "py_steep_s": 0.0, "native_stats": {}}

    def _diff(self, what, got, want, extra=None):
        bad = np.flatnonzero((got != want).reshape(len(got), -1).any(axis=1)) if len(got) else np.zeros(0, int)
        self.rec["compared"][what] = self.rec["compared"].get(what, 0) + int(len(got))
        if len(bad):
            self.rec["mismatches"] += int(len(bad))
            for i in bad[: max(0, _MAX_DIFFS - len(self.rec["first_diffs"]))]:
                self.rec["first_diffs"].append({"kind": what, "row": int(i), "native": np.asarray(got[i]).tolist(),
                                                "python": np.asarray(want[i]).tolist(), **(extra or {})})

    def _stats(self, st):
        s = self.rec["native_stats"]
        for k, v in zip(("pairs", "overlapping", "height_exact", "steep_exact"), st):
            s[k] = s.get(k, 0) + int(v)

    # -- hooks -----------------------------------------------------------------------------------------------------
    def wrap_classify(self, orig):
        def classify(A, B, t_v, stats):
            t0 = time.perf_counter()
            res = orig(A, B, t_v, stats)
            t1 = time.perf_counter()
            got, st = self.lib.classify(A, B, t_v, self.threads)
            t2 = time.perf_counter()
            self.rec["py_classify_s"] += t1 - t0
            self.rec["native_s"] += t2 - t1
            self._stats(st)
            self._diff("classify", got, res[0])
            return res
        return classify

    def wrap_filtered(self, orig):
        def filtered(fn, n, *arrays, stats=None, key=None):
            t0 = time.perf_counter()
            out = orig(fn, n, *arrays, stats=stats, key=key)
            t1 = time.perf_counter()
            names = set(fn.__code__.co_names) | {fn.__name__}
            free = {}
            if fn.__closure__:
                free = {k: c.cell_contents for k, c in zip(fn.__code__.co_freevars, fn.__closure__)}
            try:
                if "_expr_pair_steep" in names:
                    self.rec["py_steep_s"] += t1 - t0
                    got, st = self.lib.steep(arrays[0], arrays[1], free["num_a"], free["den_a"], self.threads)
                    self.rec["native_s"] += time.perf_counter() - t1
                    self._stats(st)
                    g = out
                    par = (g[0] >= 0) & (g[1] != 0)
                    axis_x = np.where(g[1] > 0, g[2] >= 0, g[3] >= 0)
                    want = np.stack([par, g[1], axis_x], axis=1).astype(np.int8)
                    self._diff("steep_route", got, want)
                elif self.level == "full":
                    t2 = time.perf_counter()
                    self._full(fn, names, free, arrays, out)
                    self.rec["native_s"] += time.perf_counter() - t2
            except KeyError as e:                                       # unexpected closure shape: fail closed
                self.rec["mismatches"] += 1
                self.rec["first_diffs"].append({"kind": "hook", "problem": f"closure variable missing: {e}"})
            return out
        return filtered

    def _full(self, fn, names, free, arrays, out):
        params = []
        if fn.__name__ in _PRED:
            label = fn.__name__
            kind, rows = _PRED[label]
        elif "_expr_flat" in names:
            label = "_expr_flat"
            kind, rows = _PRED[label]
            params = [free["num_f"], free["den_f"]]
        elif "_expr_tilt_exclusion" in names:
            label = "_expr_tilt_exclusion"
            kind, rows = _PRED[label]
            params = [free["D"], free["Rn"], free["P1"], free["P2"]]
        elif "_orient" in names and len(arrays) == 1:
            label = "_orient"
            kind, rows = _PRED_ORIENT
        else:
            self.rec["compared"]["unhandled_predicate_batches"] = self.rec["compared"].get(
                "unhandled_predicate_batches", 0) + 1
            return
        if len(arrays[0]) == 0:
            return
        got = self.lib.pred(kind, rows, arrays[0], arrays[1] if len(arrays) > 1 else None, params)
        self._diff("pred" + label, got.T, out.T)


def validate_crosschecked(claims, crossings, frame, policy=OX.DEFAULT_POLICY, *, level=None, lib=None, log=None):
    """Run the authoritative Python gate; if requested and available, cross-check every batch natively.
    Returns (report, record). The report is exactly what ownership_exact.validate returns. Raises NativeDisagreement
    (fail closed) when any compared item differs."""
    level = level or level_from_env()
    rec = {"level": level, "native": False, "reason": None}
    if level == "off":
        return OX.validate(claims, crossings, frame, policy), rec
    if lib is None:
        lib, why = load_library()
        if lib is None:
            rec["reason"] = why
            return OX.validate(claims, crossings, frame, policy), rec
    obs = _Observer(lib, level, _threads())
    o_cls, o_fil = OX._classify, OX._filtered
    OX._classify, OX._filtered = obs.wrap_classify(o_cls), obs.wrap_filtered(o_fil)
    try:
        report = OX.validate(claims, crossings, frame, policy)
    finally:
        OX._classify, OX._filtered = o_cls, o_fil
    rec.update(native=True, library=lib.path, **obs.rec)
    path = log or os.environ.get("O3E_NATIVE_GATE_LOG")
    if path:
        with open(path, "a") as f:
            f.write(json.dumps(rec, sort_keys=True) + "\n")
    if rec["mismatches"]:
        raise NativeDisagreement(rec)
    return report, rec


def validate(claims, crossings, frame, policy=OX.DEFAULT_POLICY):
    """Drop-in for ownership_exact.validate at gate call sites: identical return value, optional opt-in cross-check."""
    mode = gate_mode()                                          # RUST-3, opt-in: O3E_NATIVE_GATE=accel|shadow
    if mode != "off":
        return validate_accelerated(claims, crossings, frame, policy, mode=mode)[0]
    return validate_crosschecked(claims, crossings, frame, policy)[0]


# ---- RUST-3: accelerated gate (native candidate sweep + native classification with bit-identical reporting) ----------
class _Accel:
    """Replaces ownership_exact._box_pairs and _classify for the duration of one validate() call. The surrounding
    Python flow (aggregation, verdicts, steep route, clearance checks, report assembly) is the unchanged reference code,
    so the report is byte-identical iff these two replacements are. Every replaced value is a pure function of its
    inputs; `check=True` additionally re-runs the Python function per call and compares (shadow mode)."""

    def __init__(self, lib, threads, check, orig_box, orig_classify):
        self.lib, self.threads, self.check = lib, threads, check
        self.ob, self.oc = orig_box, orig_classify
        self.rec = {"threads": threads, "check": check, "box_calls": 0, "box_pairs": 0, "classify_calls": 0,
                    "classify_pairs": 0, "report_exact_rows": 0, "mismatches": 0, "first_diffs": [],
                    "native_s": 0.0, "ref_s": 0.0, "ffi_bytes_in": 0, "ffi_bytes_out": 0}

    def _bad(self, kind, detail):
        self.rec["mismatches"] += 1
        if len(self.rec["first_diffs"]) < _MAX_DIFFS:
            self.rec["first_diffs"].append({"kind": kind, **detail})

    def box_pairs(self, lo, hi, owner, brute=False):
        if brute:
            return self.ob(lo, hi, owner, brute=True)
        t0 = time.perf_counter()
        res = self.lib.box_pairs(lo, hi, owner)
        self.rec["native_s"] += time.perf_counter() - t0
        self.rec["box_calls"] += 1
        self.rec["box_pairs"] += int(len(res))
        self.rec["ffi_bytes_in"] += int(lo.nbytes + hi.nbytes + owner.nbytes)
        self.rec["ffi_bytes_out"] += int(res.nbytes)
        if self.check:
            t0 = time.perf_counter()
            ref = self.ob(lo, hi, owner)
            self.rec["ref_s"] += time.perf_counter() - t0
            if ref.shape != res.shape or not np.array_equal(ref, res):
                self._bad("box_pairs", {"native": int(len(res)), "python": int(len(ref))})
                return ref                                          # fail closed afterwards; keep running on reference
        return res

    def classify(self, A, B, t_v, stats):
        t0 = time.perf_counter()
        cls, lo, hi, flags, st = self.lib.classify_full(A, B, t_v, self.threads)
        self.rec["classify_calls"] += 1
        self.rec["classify_pairs"] += int(len(A))
        self.rec["ffi_bytes_in"] += int(A.nbytes + B.nbytes)
        self.rec["ffi_bytes_out"] += int(cls.nbytes + lo.nbytes + hi.nbytes + flags.nbytes)
        stats["orient_fallbacks"] = stats.get("orient_fallbacks", 0) + int(st[4])
        idx = np.flatnonzero(cls != 0)
        if len(idx):
            stats["height_fallbacks"] = stats.get("height_fallbacks", 0) + int(st[5])
        rows = np.flatnonzero(flags & 1)
        if len(rows):                                               # ill-conditioned reporting rows: Python exact path
            self.rec["report_exact_rows"] += int(len(rows))
            c2, l2, h2, _, _ = self.oc(A[rows], B[rows], t_v, {})
            if not np.array_equal(c2, cls[rows]):
                self._bad("classify_report_rows", {"rows": int(len(rows))})
            lo[rows], hi[rows] = l2, h2
        self.rec["native_s"] += time.perf_counter() - t0
        if self.check:
            t0 = time.perf_counter()
            s2 = {}
            rc, rl, rh, ri, _ = self.oc(A, B, t_v, s2)
            self.rec["ref_s"] += time.perf_counter() - t0
            for what, g, w in (("cls", cls, rc), ("lo", lo, rl), ("hi", hi, rh)):
                # identical bits, except that +0.0 vs -0.0 (np.nanmin/nanmax tie order) is accepted: every consumer of
                # lo/hi (min/max/abs/comparisons, v_to_mm -> int) is insensitive to the sign of zero. Counted, not hidden.
                if g.tobytes() != w.tobytes():
                    diff = np.flatnonzero((g.view(np.uint8).reshape(len(g), -1) !=
                                           w.view(np.uint8).reshape(len(w), -1)).any(axis=1))
                    real = diff[~(g[diff] == w[diff])] if what != "cls" else diff
                    self.rec["signed_zero_only_diffs"] = self.rec.get("signed_zero_only_diffs", 0) + int(len(diff) - len(real))
                    if len(real):
                        self._bad("classify_" + what, {"first_row": int(real[0]), "native": repr(g[real[0]]),
                                                       "python": repr(w[real[0]])})
            if s2.get("height_fallbacks") != (int(st[5]) if len(idx) else None) or s2["orient_fallbacks"] != int(st[4]):
                self._bad("classify_stats", {"python": s2, "native": [int(st[4]), int(st[5])]})
        return cls, lo, hi, idx, None                              # callers of the gate never read the orient signs


def gate_mode() -> str:
    v = os.environ.get("O3E_NATIVE_GATE", "").strip().lower()
    return v if v in ("accel", "shadow") else "off"


def validate_accelerated(claims, crossings, frame, policy=OX.DEFAULT_POLICY, *, mode="accel", lib=None):
    """mode 'accel': run the reference gate flow with native candidate sweep + classification (Python reference NOT
    re-run; every native call is checked only by the unit/regression harness) and return its report.
    mode 'shadow': same, plus per-call Python re-evaluation AND a full second reference validate(); returns the PYTHON
    report and raises NativeDisagreement on any difference (fail closed). Returns (report, record)."""
    rec = {"mode": mode, "native": False, "reason": None}
    if lib is None:
        lib, why = load_library()
        if lib is None:
            rec["reason"] = why
            return OX.validate(claims, crossings, frame, policy), rec
    o_box, o_cls = OX._box_pairs, OX._classify
    acc = _Accel(lib, _threads(), mode == "shadow", o_box, o_cls)
    OX._box_pairs, OX._classify = acc.box_pairs, acc.classify
    try:
        t0 = time.perf_counter()
        fast = OX.validate(claims, crossings, frame, policy)
        rec["accel_total_s"] = time.perf_counter() - t0
    finally:
        OX._box_pairs, OX._classify = o_box, o_cls
    rec.update(native=True, library=lib.path, **{"accel": acc.rec})
    if mode == "accel":
        return fast, rec
    from . import canon
    ref = OX.validate(claims, crossings, frame, policy)
    rec["mismatches"] = acc.rec["mismatches"]
    rec["first_diffs"] = list(acc.rec["first_diffs"])
    if canon.canonical_bytes(fast) != canon.canonical_bytes(ref):
        rec["mismatches"] += 1
        rec["first_diffs"].append({"kind": "report_bytes"})
    path = os.environ.get("O3E_NATIVE_GATE_LOG")
    if path:
        with open(path, "a") as f:
            f.write(json.dumps(rec, sort_keys=True) + "\n")
    if rec["mismatches"]:
        raise NativeDisagreement(rec)
    return ref, rec
