"""RUST-2/RUST-3: opt-in native execution of the exact ownership gate (docs/NATIVE_STRATEGY.md, docs/NATIVE_SWITCHOVER.md).

The Python gate (ownership_exact.validate) is the reference and, by default, the only engine. ONE entry point selects the
engine for a gate call: `engine()` takes a snapshot of the configuration (mode, check level, loaded library, threads) and
that snapshot both executes the call (`Engine.validate`) and identifies it for caching (`Engine.variant()`), so the
ownership action cache can never serve a verdict produced by another engine (RUST-3b, reviews/R-RUST3.md finding 1).

Engines (env O3E_NATIVE_GATE = off | accel | shadow; unknown values are an error):
  * off (default): the Python gate. Optional RUST-2 observation (env O3E_NATIVE_GATE_CHECK = off | 1 | decision | full):
    every batch the gate evaluates is re-evaluated natively and compared; any difference raises NativeDisagreement after
    the report is complete. A missing library is recorded and the check skipped (observation only, never the verdict).
  * accel (RUST-3): the reference gate flow with the candidate sweep (`_box_pairs`) and `_classify` replaced by native
    kernels; returns that report.
  * shadow: accel + per-call Python re-evaluation (class, reported extrema, stats counters, and the exact-reporting flag
    mask derived independently from the reference) + a full second reference run compared by canonical report bytes;
    returns the PYTHON report; any difference raises NativeDisagreement.
  accel and shadow REQUIRE native execution: a missing library or one without the RUST-3 symbols raises NativeUnavailable
  (never a silent Python fallback). Symbol sets are checked per capability ("rust2" for the observation, "rust3" for
  accel/shadow), so a RUST-2 library still serves the RUST-2 observation.

Kernels are passed per call: each call runs `ownership_exact.validate` from a private copy of the module's function
globals (`_bound_validate`) with its own kernels bound; the ownership_exact module object is never modified, so
concurrent calls (any mix of off / accel / shadow / check) cannot observe each other's kernels or records.

FFI boundary (`_Lib`): every array is validated before the call (dtype kind, ndim, shape, equal lengths, index range),
converted to an owned C-contiguous aligned buffer, outputs are zero-initialized numpy arrays, no pointer is null (empty
arrays use a static aligned dummy), and the Rust side re-checks null/alignment/length/aliasing (native/o3e-core/src/ffi.rs
"buffer contract").

Env: O3E_NATIVE_LIB overrides the library path; O3E_NATIVE_THREADS (default 1, max 2 by project rules);
O3E_NATIVE_GATE_LOG = path to append one JSON record per call.
"""
from __future__ import annotations

import ctypes as C
import hashlib
import json
import os
import threading
import time
import types
from pathlib import Path

import numpy as np

from . import ownership_exact as OX

DEFAULT_LIB = "/home/tecnagamer/open3dearth-data/build/rust-target/release/libo3e_core.so"
ABI_VERSION = 1
_STATUS = ["OK", "NON_FINITE", "NOT_REPRESENTABLE", "OUT_OF_DOMAIN", "OUT_OF_EXTENT", "BAD_SHAPE", "BAD_ARGUMENT",
           "OVERFLOW", "PARSE", "NON_CANONICAL", "CHAIN_BROKEN", "BUFFER_TOO_SMALL", "PANIC"]
_PRED = {"_expr_nonzero": (0, 3), "_expr_flat": (1, 1), "_expr_pair_steep": (2, 4), "_expr_orients": (3, 18),
         "_expr_tilt_exclusion": (5, 2)}
_PRED_ORIENT = (6, 1)
_P = C.c_void_p
_MAX_DIFFS = 20
MODES = ("off", "accel", "shadow")
LEVELS = ("off", "decision", "full")
_CAP_SYMBOLS = {"rust2": ("o3e_gate_classify", "o3e_gate_classify_idx", "o3e_gate_steep", "o3e_pred_signs"),
                "rust3": ("o3e_box_pairs", "o3e_gate_classify_full")}
_DUMMY = np.zeros(1, np.float64)                  # non-null, 8-byte aligned pointer for empty buffers (never read)


class NativeDisagreement(RuntimeError):
    def __init__(self, record):
        self.record = record
        super().__init__(f"native cross-check disagrees with the Python ownership gate: {record['mismatches']} "
                         f"mismatch(es), first: {record['first_diffs'][:3]}")


class NativeUnavailable(RuntimeError):
    """A mode that requires native execution (accel/shadow) cannot run it (missing, incompatible or incomplete library)."""


def _sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def bridge_digest() -> str:
    """Identity of this marshalling/comparison code (part of every non-default engine identity)."""
    return "sha256:" + _sha256_file(__file__)


# ---- FFI marshalling -------------------------------------------------------------------------------------------------
def _in(a, dtype, name, tail=None, kinds="iu"):
    """Validated, owned-or-borrowed C-contiguous aligned input of `dtype`. Integer inputs must be integer arrays whose
    values survive the conversion; float inputs must be float or integer arrays. tail: required trailing shape."""
    a = np.asarray(a)
    if a.dtype.kind not in kinds:
        raise TypeError(f"{name}: dtype {a.dtype} not accepted (kinds {kinds!r})")
    if tail is not None and (a.ndim != 1 + len(tail) or tuple(a.shape[1:]) != tuple(tail)):
        raise ValueError(f"{name}: shape {a.shape} != (n, {', '.join(map(str, tail))})")
    out = np.require(a, dtype, ["C_CONTIGUOUS", "ALIGNED"])
    if out.dtype.kind in "iu" and a.dtype != out.dtype and not np.array_equal(out, a):
        raise ValueError(f"{name}: values do not fit {np.dtype(dtype)}")
    if not (out.flags.c_contiguous and out.flags.aligned and out.ctypes.data % out.dtype.alignment == 0):
        raise ValueError(f"{name}: buffer not C-contiguous/aligned after conversion")
    return out


def _pairs_in(A, B):
    A = _in(A, np.int64, "A", (3, 3))
    B = _in(B, np.int64, "B", (3, 3))
    if len(A) != len(B):
        raise ValueError(f"A and B lengths differ: {len(A)} != {len(B)}")
    return A, B


def _p(a):
    """Never-null pointer: empty arrays point at a static aligned dummy (the callee ignores pointers when count == 0)."""
    p = a.ctypes.data if a.size else 0
    return _P(p if p else _DUMMY.ctypes.data)


class _Lib:
    def __init__(self, path, dll=None):
        """dll: an already loaded handle (tests inject restricted/mock handles); the identity is the file's sha256,
        verified unchanged across the load."""
        self.path = str(path)
        digest = _sha256_file(path)
        lib = C.CDLL(self.path) if dll is None else dll
        if dll is None and _sha256_file(path) != digest:
            raise OSError("library file changed while it was being loaded")
        if lib.o3e_abi_version() != ABI_VERSION:
            raise OSError("o3e-core ABI mismatch")
        self.caps = set()
        sigs = {"o3e_gate_classify": [_P, _P, C.c_size_t, C.c_int64, C.c_uint32, _P, _P],
                "o3e_gate_classify_idx": [_P, C.c_size_t, _P, C.c_size_t, C.c_int64, C.c_uint32, _P, _P],
                "o3e_gate_steep": [_P, _P, C.c_size_t, C.c_int64, C.c_int64, C.c_uint32, _P, _P],
                "o3e_pred_signs": [C.c_uint32, _P, _P, C.c_size_t, _P, C.c_size_t, _P],
                "o3e_box_pairs": [_P, _P, C.c_size_t, C.c_size_t, _P, _P, C.c_size_t, _P],
                "o3e_gate_classify_full": [_P, _P, C.c_size_t, C.c_int64, C.c_uint32, _P, _P, _P, _P, _P]}
        for cap, names in _CAP_SYMBOLS.items():
            try:
                fns = {n: getattr(lib, n) for n in names}
            except AttributeError:
                continue                                  # capability absent: its modes are unavailable
            for n, f in fns.items():
                f.argtypes = sigs[n]
                f.restype = C.c_int32
            self.caps.add(cap)
        if not self.caps:
            raise OSError("o3e-core library exports no gate kernels")
        self.lib = lib
        self.identity = {"abi": ABI_VERSION, "sha256": digest, "caps": sorted(self.caps)}

    def require(self, cap):
        if cap not in self.caps:
            raise NativeUnavailable(f"native library {self.path} lacks the {cap} kernels (has {sorted(self.caps)})")

    @staticmethod
    def _chk(rc, what):
        if rc != 0:
            raise RuntimeError(f"native {what}: status {_STATUS[rc] if 0 <= rc < len(_STATUS) else rc}")

    def classify(self, A, B, t_v, threads=1):
        A, B = _pairs_in(A, B)
        out = np.zeros(len(A), np.int8)
        st = np.zeros(4, np.uint64)
        self._chk(self.lib.o3e_gate_classify(_p(A), _p(B), len(A), int(t_v), threads, _p(out), _p(st)),
                  "gate_classify")
        return out, st

    def classify_idx(self, tris, pairs, t_v, threads=1):
        tris = _in(tris, np.int64, "tris", (3, 3))
        pairs = _in(pairs, np.int64, "pairs", (2,))
        if len(pairs) and (pairs.min() < 0 or pairs.max() >= len(tris)):
            raise ValueError("pairs: index out of range")
        out = np.zeros(len(pairs), np.int8)
        st = np.zeros(4, np.uint64)
        self._chk(self.lib.o3e_gate_classify_idx(_p(tris), len(tris), _p(pairs), len(pairs), int(t_v), threads,
                                                 _p(out), _p(st)), "gate_classify_idx")
        return out, st

    def steep(self, A, B, num, den, threads=1):
        A, B = _pairs_in(A, B)
        out = np.zeros((len(A), 3), np.int8)
        st = np.zeros(4, np.uint64)
        self._chk(self.lib.o3e_gate_steep(_p(A), _p(B), len(A), int(num), int(den), threads, _p(out), _p(st)),
                  "gate_steep")
        return out, st

    def classify_full(self, A, B, t_v, threads=1):
        """RUST-3: (cls int8, lo f64, hi f64, flags uint8, stats uint64[7]) per CCW pair; see o3e_gate_classify_full."""
        A, B = _pairs_in(A, B)
        n = len(A)
        cls, flags = np.zeros(n, np.int8), np.zeros(n, np.uint8)
        lo, hi = np.zeros(n), np.zeros(n)
        st = np.zeros(7, np.uint64)
        self._chk(self.lib.o3e_gate_classify_full(_p(A), _p(B), n, int(t_v), threads, _p(cls), _p(lo), _p(hi),
                                                  _p(flags), _p(st)), "gate_classify_full")
        return cls, lo, hi, flags, st

    def box_pairs(self, lo, hi, owner):
        """RUST-3: native equivalent of ownership_exact._box_pairs (same set, same order). One FFI call (a second only
        if the first output capacity guess was too small); bytes crossing: 2 float64 boxes + int64 owner in, (k,2) int64 out."""
        lo = _in(lo, np.float64, "lo", kinds="fiu")
        hi = _in(hi, np.float64, "hi", kinds="fiu")
        owner = _in(owner, np.int64, "owner")
        if lo.ndim != 2 or lo.shape[1] not in (2, 3) or hi.shape != lo.shape:
            raise ValueError(f"boxes: lo {lo.shape} / hi {hi.shape} must both be (n, 2|3)")
        n, dim = lo.shape
        if owner.shape != (n,):
            raise ValueError(f"owner: shape {owner.shape} != ({n},)")
        cnt = np.zeros(1, np.uint64)
        cap = max(16, 8 * n)
        for _ in range(2):
            out = np.zeros((cap, 2), np.int64)
            self._chk(self.lib.o3e_box_pairs(_p(lo), _p(hi), n, dim, _p(owner), _p(out), cap, _p(cnt)), "box_pairs")
            k = int(cnt[0])
            if k <= cap:
                return out[:k]
            cap = k
        raise RuntimeError("native box_pairs: capacity protocol violated")

    def pred(self, kind, rows, A, B, params):
        A = _in(A, np.int64, "A", (3, 3))
        Bc = A if B is None else _in(B, np.int64, "B", (3, 3))
        if len(Bc) != len(A):
            raise ValueError(f"A and B lengths differ: {len(A)} != {len(Bc)}")
        prm = _in(np.asarray(params, np.int64).reshape(-1), np.int64, "params")
        out = np.zeros((rows, len(A)), np.int8)
        self._chk(self.lib.o3e_pred_signs(kind, _p(A), _p(Bc), len(A), _p(prm), len(prm), _p(out)), "pred_signs")
        return out


_LIB = None
_LIB_LOCK = threading.Lock()


def load_library(path=None, need=None):
    """(lib or None, reason or None). need: a capability ("rust2"/"rust3") the caller requires; a library without it
    is reported as unavailable. Callers decide whether unavailability is fatal (accel/shadow: always)."""
    global _LIB
    p = str(path or os.environ.get("O3E_NATIVE_LIB", DEFAULT_LIB))
    with _LIB_LOCK:
        lib = _LIB if _LIB is not None and _LIB.path == p else None
        if lib is None:
            try:
                lib = _LIB = _Lib(p)
            except (OSError, AttributeError) as e:
                return None, f"native library unavailable ({p}): {e}"
    if need is not None and need not in lib.caps:
        return None, f"native library unavailable ({p}): lacks the {need} kernels (has {sorted(lib.caps)})"
    return lib, None


def _strict(name, raw, table):
    v = (raw or "").strip().lower()
    if v not in table:
        raise ValueError(f"{name}={raw!r}: expected one of {sorted(k for k in table if k)}")
    return table[v]


def level_from_env() -> str:
    return _strict("O3E_NATIVE_GATE_CHECK", os.environ.get("O3E_NATIVE_GATE_CHECK"),
                   {"": "off", "0": "off", "off": "off", "1": "decision", "decision": "decision", "full": "full"})


def gate_mode() -> str:
    return _strict("O3E_NATIVE_GATE", os.environ.get("O3E_NATIVE_GATE"),
                   {"": "off", "off": "off", "accel": "accel", "shadow": "shadow"})


def _threads() -> int:
    try:
        return max(1, min(2, int(os.environ.get("O3E_NATIVE_THREADS", "1"))))
    except ValueError:
        return 1


# ---- per-call kernel binding (no module patching) ----------------------------------------------------------------------
_HOOKS = ("_box_pairs", "_classify", "_filtered")


def _bound_validate(kernels: dict):
    """ownership_exact.validate with `kernels` (subset of _HOOKS) bound for THIS call only.
    Every plain function of the module is re-created over a private copy of the module globals (same code objects,
    defaults and closures), then the kernels replace their names in that copy. The module object is not modified;
    classes, constants and exception types are shared (so `except OX.OwnershipError` still matches)."""
    bad = set(kernels) - set(_HOOKS)
    if bad:
        raise ValueError(f"not a gate kernel: {sorted(bad)}")
    src = vars(OX)
    g = dict(src)
    for k, v in src.items():
        if isinstance(v, types.FunctionType) and v.__globals__ is src:
            f = types.FunctionType(v.__code__, g, v.__name__, v.__defaults__, v.__closure__)
            f.__kwdefaults__ = v.__kwdefaults__
            f.__qualname__, f.__doc__ = v.__qualname__, v.__doc__
            g[k] = f
    g.update(kernels)
    return g["validate"]


# ---- RUST-2 observation -------------------------------------------------------------------------------------------------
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

    # -- kernels (wrap the pure reference functions of the unmodified module) ------------------------------------------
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


def _log(rec):
    path = os.environ.get("O3E_NATIVE_GATE_LOG")
    if path:
        with open(path, "a") as f:
            f.write(json.dumps(rec, sort_keys=True, default=str) + "\n")


def validate_crosschecked(claims, crossings, frame, policy=OX.DEFAULT_POLICY, *, level=None, lib=None, log=None):
    """Run the authoritative Python gate; if requested and available, cross-check every batch natively.
    Returns (report, record). The report is exactly what ownership_exact.validate returns. Raises NativeDisagreement
    (fail closed) when any compared item differs. A missing library skips the observation (recorded in the record)."""
    level = level or level_from_env()
    rec = {"level": level, "native": False, "reason": None}
    if level == "off":
        return OX.validate(claims, crossings, frame, policy), rec
    if lib is None:
        lib, why = load_library(need="rust2")
        if lib is None:
            rec["reason"] = why
            return OX.validate(claims, crossings, frame, policy), rec
    lib.require("rust2")
    obs = _Observer(lib, level, _threads())
    run = _bound_validate({"_classify": obs.wrap_classify(OX._classify),
                           "_filtered": obs.wrap_filtered(OX._filtered)})
    report = run(claims, crossings, frame, policy)
    rec.update(native=True, library=lib.path, **obs.rec)
    if log:
        with open(log, "a") as f:
            f.write(json.dumps(rec, sort_keys=True) + "\n")
    else:
        _log(rec)
    if rec["mismatches"]:
        raise NativeDisagreement(rec)
    return report, rec


# ---- RUST-3: accelerated gate (native candidate sweep + native classification with bit-identical reporting) ----------
def expected_report_mask(A, B, idx, o) -> np.ndarray:
    """Python-side expected FLAG_REPORT_EXACT mask (n,) bool for CCW pairs A/B, derived from the REFERENCE expressions
    and the reference `_classify` outputs idx (overlapping rows) and o (18 x n exact orient signs), independently of the
    native flags: a row is flagged iff it overlaps and some valid candidate's FE reporting bound is not <= _REPORT_ERR_V
    (the `bad` rule of ownership_exact._approx_heights) or it has no valid candidate (then lo/hi are undefined)."""
    n = len(A)
    m = np.zeros(n, bool)
    if not len(idx):
        return m
    A2, B2 = A[idx], B[idx]
    valid = OX._validity(o[:, idx])
    F = OX.F_NS
    nA, nB = OX._normal(F, A2), OX._normal(F, B2)
    H = OX._expr_heights(F, A2, B2, np.zeros(len(idx), np.int64))
    dens = [nB[2]] * 3 + [nA[2]] * 3
    for i in range(3):
        for k in range(3):
            p1 = OX._orient(F, B2[:, k], B2[:, (k + 1) % 3], A2[:, i])
            p2 = OX._orient(F, B2[:, k], B2[:, (k + 1) % 3], A2[:, (i + 1) % 3])
            dens.append((p1 - p2) * nB[2])
    bad = ~valid.any(axis=0)
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        for r in range(15):
            nu, de = H[r], dens[r]
            ok = np.abs(de.v) > 2 * de.e
            q = np.where(ok, nu.v / np.where(de.v != 0, de.v, 1), 0)
            err = np.where(ok, (nu.e + np.abs(q) * de.e) / np.where(ok, np.abs(de.v) - de.e, 1), np.inf)
            bad |= valid[r] & ~(err <= OX._REPORT_ERR_V)
    m[idx] = bad
    return m


class _Accel:
    """Native replacements of ownership_exact._box_pairs and _classify for ONE validate() call (bound per call by
    _bound_validate). The surrounding Python flow is the unchanged reference code, so the report is byte-identical iff
    these two replacements are. `check=True` (shadow) re-runs the pure reference functions per call and compares every
    output, including the exact-reporting flag mask against `expected_report_mask`."""

    def __init__(self, lib, threads, check, orig_box=None, orig_classify=None):
        self.lib, self.threads, self.check = lib, threads, check
        self.ob = orig_box or OX._box_pairs                     # the module's own (pure reference) functions
        self.oc = orig_classify or OX._classify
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
        native_mask = (flags & 1).astype(bool)
        rows = np.flatnonzero(native_mask)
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
            rc, rl, rh, ri, ro = self.oc(A, B, t_v, s2)
            want_mask = expected_report_mask(A, B, ri, ro)
            self.rec["ref_s"] += time.perf_counter() - t0
            if not np.array_equal(native_mask, want_mask):
                d = np.flatnonzero(native_mask != want_mask)
                self._bad("classify_report_mask", {"rows": int(len(d)), "first_row": int(d[0]),
                                                   "native": bool(native_mask[d[0]]), "python": bool(want_mask[d[0]])})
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


def validate_accelerated(claims, crossings, frame, policy=OX.DEFAULT_POLICY, *, mode="accel", lib=None):
    """mode 'accel': run the reference gate flow with native candidate sweep + classification (Python reference NOT
    re-run; every native call is checked only by the unit/regression harness) and return its report.
    mode 'shadow': same, plus per-call Python re-evaluation AND a full second reference validate(); returns the PYTHON
    report and raises NativeDisagreement on any difference (fail closed). Returns (report, record).
    Native execution is REQUIRED: no library / no RUST-3 kernels -> NativeUnavailable."""
    if mode not in ("accel", "shadow"):
        raise ValueError(f"mode {mode!r}: expected 'accel' or 'shadow'")
    if lib is None:
        lib, why = load_library(need="rust3")
        if lib is None:
            raise NativeUnavailable(f"O3E_NATIVE_GATE={mode} requires the native gate: {why}")
    lib.require("rust3")
    rec = {"mode": mode, "native": True, "reason": None, "library": lib.path,
           "library_sha256": getattr(lib, "identity", {}).get("sha256")}
    acc = _Accel(lib, _threads(), mode == "shadow")
    run = _bound_validate({"_box_pairs": acc.box_pairs, "_classify": acc.classify})
    t0 = time.perf_counter()
    fast = run(claims, crossings, frame, policy)
    rec["accel_total_s"] = time.perf_counter() - t0
    rec["accel"] = acc.rec
    if mode == "accel":
        return fast, rec
    from . import canon
    ref = OX.validate(claims, crossings, frame, policy)          # the unmodified module: pure reference
    rec["mismatches"] = acc.rec["mismatches"]
    rec["first_diffs"] = list(acc.rec["first_diffs"])
    if canon.canonical_bytes(fast) != canon.canonical_bytes(ref):
        rec["mismatches"] += 1
        rec["first_diffs"].append({"kind": "report_bytes"})
    _log(rec)
    if rec["mismatches"]:
        raise NativeDisagreement(rec)
    return ref, rec


# ---- the one engine selection --------------------------------------------------------------------------------------------
class Engine:
    """Immutable snapshot of the gate engine for one or more gate calls. `variant()` is the cache identity of every
    verdict this engine produces; `validate()` produces it. Built only by `engine()`."""

    def __init__(self, mode, check, lib, threads, reason):
        self.mode, self.check, self.lib, self.threads, self.reason = mode, check, lib, threads, reason

    def variant(self):
        """None for the default Python gate (cache entries and action keys unchanged); otherwise everything that
        produced or verified the verdict: mode, observation level, native library identity (sha256 of the loaded file,
        ABI, capabilities; None when an observation was requested but the library is absent), bridge code digest,
        native thread count."""
        if self.mode == "off" and self.check == "off":
            return None
        return {"schema": "o3e.gate-engine", "schema_version": 1, "gate": self.mode, "check": self.check,
                "native": None if self.lib is None else dict(self.lib.identity), "bridge": bridge_digest(),
                "threads": self.threads}

    def validate(self, claims, crossings, frame, policy=OX.DEFAULT_POLICY):
        if self.mode == "off":
            if self.check == "off":
                return OX.validate(claims, crossings, frame, policy)
            if self.lib is None:                                # observation requested, library absent at snapshot
                _log({"level": self.check, "native": False, "reason": self.reason})
                return OX.validate(claims, crossings, frame, policy)
            return validate_crosschecked(claims, crossings, frame, policy, level=self.check, lib=self.lib)[0]
        return validate_accelerated(claims, crossings, frame, policy, mode=self.mode, lib=self.lib)[0]


def engine(mode=None, check=None, lib=None) -> Engine:
    """Snapshot the engine (arguments override the env). accel/shadow: the library must load and export the RUST-3
    kernels, else NativeUnavailable (raised BEFORE any cache lookup, so a warm cache cannot hide it)."""
    mode = gate_mode() if mode is None else _strict("mode", mode, {m: m for m in MODES})
    check = level_from_env() if check is None else _strict("check", check, {lv: lv for lv in LEVELS})
    if mode != "off":
        check = "off"                                           # accel/shadow carry their own comparison
        if lib is None:
            lib, why = load_library(need="rust3")
            if lib is None:
                raise NativeUnavailable(f"O3E_NATIVE_GATE={mode} requires the native gate: {why}")
        lib.require("rust3")
        return Engine(mode, check, lib, _threads(), None)
    if check == "off":
        return Engine(mode, check, None, _threads(), None)
    reason = None
    if lib is None:
        lib, reason = load_library(need="rust2")
    else:
        lib.require("rust2")
    return Engine(mode, check, lib, _threads(), reason)


def validate(claims, crossings, frame, policy=OX.DEFAULT_POLICY):
    """Drop-in for ownership_exact.validate at gate call sites: the engine selected by the environment."""
    return engine().validate(claims, crossings, frame, policy)
