"""RUST-2/3/4: opt-in native execution of the exact ownership gate (docs/NATIVE_STRATEGY.md, docs/NATIVE_SWITCHOVER.md).

The Python gate (ownership_exact.validate) is the reference and, by default, the only engine. ONE entry point selects the
engine for a gate call: `engine()` takes an immutable snapshot (`Engine`) of the configuration (mode, loaded library,
threads, log destination, bridge digest) and that snapshot is the ONLY source of those values both for executing the
call (`Engine.run`/`validate`) and for identifying it in the cache (`Engine.variant()`); nothing is read from the
environment after the snapshot (RUST-3c I1), so the ownership action cache never serves a verdict of another engine.

Engines (env O3E_NATIVE_GATE = off | accel | shadow; unknown values are an error):
  * off (default): the Python gate, nothing else.
  * accel (RUST-4): the DIRECT native gate: ONE native call (`o3e_gate_validate`, native/o3e-core/src/validate.rs) runs
    the whole gate and returns the report bytes; no Python gate code runs. Returns that report.
  * shadow: accel + the Python reference; the native report bytes must equal
    json.dumps(reference, ensure_ascii=False, separators=(",", ":")) BYTE FOR BYTE (and canonical bytes); returns the
    PYTHON report; any difference raises NativeDisagreement (fail closed: no report, so no cache entry).
  accel and shadow REQUIRE native execution: a missing library, one without the RUST-4 symbols, or one that implements
  another reference (`o3e_gate_reference` != ownership_exact.validator_digest()) raises NativeUnavailable; inputs outside
  the native domain (non-str ids, non-int64 positions, non-int clearances, ...) raise NativeUnsupported BEFORE native
  execution. Never a silent Python fallback.
RUST-5 (handoffs/RUST-5-design.md): EVERY mode, the default included, first takes ONE plain-data snapshot of the inputs
(`snapshot` -> `GateInput`): the only code that reads the caller's claims/crossings/frame/policy, each container iterated
once and each attribute read once; it keeps only plain data (owned read-only array copies, exact str/int/..., frozen
tuples/lists/dicts) and raises InputNotPlain otherwise. The Python reference (`GateInput.reference_args`) and the native
gate (`_marshal_input`) are both fed from that one snapshot, so no input is read twice and every engine validates the
same values. Native admission is a value rule on the snapshot (no record type checks).
RUST-4 removed the hook path (per-call rebinding of ownership_exact functions: `_bound_validate`, the RUST-3 `_Accel`
and the RUST-2 `_Observer` / O3E_NATIVE_GATE_CHECK, reviews/R-RUST3{,b,c}.md): setting O3E_NATIVE_GATE_CHECK to
anything but off is an error. The per-batch kernels below remain for tools and vector tests only.

Library identity: the configured file is copied into a private per-process directory under its own sha256 and that
copy is what dlopen loads, so the recorded digest is always the digest of the executing bytes (R-RUST3c: rebinding the
configured path can no longer key one file while executing another).

FFI boundary (`_Lib`): every array is validated before the call (dtype kind, ndim, shape, equal lengths, index range),
converted to an owned C-contiguous aligned buffer, outputs are zero-initialized numpy arrays, no pointer is null (empty
arrays use a static aligned dummy). ABI v2 (RUST-3c I3): every buffer is passed as (pointer, element count) from ONE
layout table (`_ABI`); Rust re-derives every count and rejects a difference (BadShape) before forming a slice.

Env (read only by `engine()`): O3E_NATIVE_LIB overrides the library path; O3E_NATIVE_THREADS = 1 (default) or 2 (project
rule; other values are an error); O3E_NATIVE_GATE_LOG = path to append one JSON record per non-default call.
"""
from __future__ import annotations

import atexit
import copy
import ctypes as C
import dataclasses
import hashlib
import json
import os
import shutil
import tempfile
import threading
import time
import types
from fractions import Fraction
from pathlib import Path

import numpy as np

from . import ownership_exact as OX

DEFAULT_LIB = "/home/tecnagamer/open3dearth-data/build/rust-target/release/libo3e_core.so"
ABI_VERSION = 2                                   # RUST-3c: every gate-kernel buffer carries its element count
_STATUS = ["OK", "NON_FINITE", "NOT_REPRESENTABLE", "OUT_OF_DOMAIN", "OUT_OF_EXTENT", "BAD_SHAPE", "BAD_ARGUMENT",
           "OVERFLOW", "PARSE", "NON_CANONICAL", "CHAIN_BROKEN", "BUFFER_TOO_SMALL", "PANIC"]
# exact-predicate kinds (ffi.rs PRED_*): output rows per kind, and which kinds take a second triangle array
_PRED_ROWS = {0: 3, 1: 1, 2: 4, 3: 18, 4: 15, 5: 2, 6: 1}
_PRED_NEEDS_B = frozenset({2, 3, 4})
_P = C.c_void_p
_MAX_DIFFS = 20
MODES = ("off", "accel", "shadow")
_CAP_SYMBOLS = {"rust2": ("o3e_gate_classify", "o3e_gate_classify_idx", "o3e_gate_steep", "o3e_pred_signs"),
                "rust3": ("o3e_box_pairs", "o3e_gate_classify_full"),
                "rust4": ("o3e_gate_validate", "o3e_buffer_free", "o3e_gate_reference")}
_DUMMY = np.zeros(1, np.float64)                  # non-null, 8-byte aligned pointer for empty buffers (never read)

# ---- FFI layout: ONE table for the gate kernels (RUST-3c, reviews/R-RUST3b.md finding 4) -----------------------------
# "buf" = (pointer, element count). The count passed is ALWAYS the .size of the array object passed (never recomputed
# from a caller argument); output arrays are allocated here from the problem size and _PRED_ROWS/_STATS_LEN; the Rust side
# re-derives every count from n / m / dim / kind and rejects any difference (BadShape) before forming a slice.
_STATS_LEN = {"o3e_gate_classify": 4, "o3e_gate_classify_idx": 4, "o3e_gate_steep": 4, "o3e_gate_classify_full": 7}
_ABI = {"o3e_gate_classify": ("i8*", "i8*", "size", "i64", "u32", "b1*", "u8*"),       # a b n t_v thr out stats
        "o3e_gate_classify_idx": ("i8*", "size", "i8*", "size", "i64", "u32", "b1*", "u8*"),  # tris m pairs n ...
        "o3e_gate_steep": ("i8*", "i8*", "size", "i64", "i64", "u32", "b1*", "u8*"),   # a b n num den thr out st
        "o3e_pred_signs": ("u32", "i8*", "i8*", "size", "i8*", "b1*"),                 # kind a b n params out
        "o3e_box_pairs": ("f8*", "f8*", "size", "size", "i8*", "i8*", "u8*"),          # lo hi n dim owner out count
        "o3e_gate_classify_full": ("i8*", "i8*", "size", "i64", "u32", "b1*", "f8*", "f8*", "B1*", "u8*"),
        # RUST-4 direct gate: origin basis policy n_claims pos pos_off tri tri_off cstr cstr_off n_x xstr xstr_off xclear
        # threads counters out_ptr out_len
        "o3e_gate_validate": ("i8*", "f8*", "i8*", "size", "i8*", "u8*", "i8*", "u8*", "B1*", "u8*", "size", "B1*",
                              "u8*", "i8*", "u32", "u8*", "ref", "ref"),
        "o3e_gate_reference": ("B1*",)}
# buffer element types ("<kind><bytes>*"): i = int, u = uint64, b = int8, B = uint8, f = float64. RUST-4b (R-RUST4 #3):
# `_call` checks that every buffer is EXACTLY np.ndarray (no subclass), of this dtype in NATIVE byte order, C-contiguous
# and aligned, before the unsafe call; anything else -> NativeUnsupported. The Rust side derives the element size from
# the type it reads, so a wrong dtype with the right element count could otherwise expose an undersized buffer.
# RUST-5 I5 (R-RUST4b B3): the buffer must also OWN its allocation (flags.owndata, no base): numpy allocated at least
# nbytes for it, so the header cannot claim memory that does not exist (an as_strided/frombuffer VIEW can).
_BUF_DTYPES = {"i8*": np.dtype(np.int64), "u8*": np.dtype(np.uint64), "b1*": np.dtype(np.int8),
               "B1*": np.dtype(np.uint8), "f8*": np.dtype(np.float64)}
_CT = {"size": [C.c_size_t], "i64": [C.c_int64], "u32": [C.c_uint32], "ref": [_P],
       **{k: [_P, C.c_size_t] for k in _BUF_DTYPES}}
_VALIDATE_COUNTERS = ("flat_pairs", "flat_overlapping", "steep_routed", "steep_classified", "report_exact_rows",
                      "clearance_rows")
_SIGS = {n: [t for k in spec for t in _CT[k]] for n, spec in _ABI.items()}


def _buffer_lengths(name, args) -> list:
    """The element counts of a flattened argument tuple of `name` (diagnostics/tests)."""
    out, i = [], 0
    for k in _ABI[name]:
        if k in _BUF_DTYPES:
            out.append(int(args[i + 1]))
        i += len(_CT[k])
    return out


class NativeDisagreement(RuntimeError):
    def __init__(self, record):
        self.record = record
        super().__init__(f"native cross-check disagrees with the Python ownership gate: {record['mismatches']} "
                         f"mismatch(es), first: {record['first_diffs'][:3]}")


class NativeUnavailable(RuntimeError):
    """A mode that requires native execution (accel/shadow) cannot run it (missing, incompatible, incomplete library, or
    a library implementing another reference than the imported ownership_exact)."""


class NativeUnsupported(TypeError, ValueError):
    """The input is outside the native gate's domain (RUST-4 R5); raised before native execution (fail closed)."""


def _sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


_BRIDGE_DIGEST = "sha256:" + _sha256_file(__file__)     # the source as imported (not re-read later; RUST-3c I1)


def bridge_digest() -> str:
    """Identity of this marshalling/comparison code (part of every non-default engine identity)."""
    return _BRIDGE_DIGEST


# ---- FFI marshalling -------------------------------------------------------------------------------------------------
def _in(a, dtype, name, tail=None, kinds="iu"):
    """Validated, owned-or-borrowed C-contiguous aligned input of `dtype`. Integer inputs must be integer arrays whose
    values survive the conversion; float inputs must be float or integer arrays. tail: required trailing shape."""
    a = np.asarray(a)
    if a.dtype.kind not in kinds:
        raise TypeError(f"{name}: dtype {a.dtype} not accepted (kinds {kinds!r})")
    if tail is not None and (a.ndim != 1 + len(tail) or tuple(a.shape[1:]) != tuple(tail)):
        raise ValueError(f"{name}: shape {a.shape} != (n, {', '.join(map(str, tail))})")
    out = np.require(a, dtype, ["C_CONTIGUOUS", "ALIGNED", "OWNDATA"])     # RUST-5 I5: an owned allocation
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


_PRIVATE = {"dir": None}


def _private_copy(path):
    """(copy path, sha256 hex): the file's bytes, read ONCE, written to a private per-process directory under their own
    digest (mode 0500). dlopen loads the copy, so the digest is that of the executing bytes; a changed source file gets
    a new name and therefore a new handle (never the cached handle of the old bytes)."""
    data = Path(path).read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if _PRIVATE["dir"] is None:
        _PRIVATE["dir"] = tempfile.mkdtemp(prefix="o3e-native-")
        atexit.register(shutil.rmtree, _PRIVATE["dir"], True)
    dst = Path(_PRIVATE["dir"]) / f"libo3e_core-{digest}{Path(path).suffix}"
    if not dst.exists():
        tmp = dst.with_name(dst.name + ".tmp")
        tmp.write_bytes(data)
        os.chmod(tmp, 0o500)
        os.replace(tmp, dst)
    if _sha256_file(dst) != digest:
        raise OSError("private library copy does not match its digest")
    return dst, digest


class _Lib:
    def __init__(self, path, dll=None):
        """dll: an already loaded handle (tests inject restricted/mock handles; identity = the file's sha256). Otherwise
        the library is loaded from its private content-addressed copy (`_private_copy`)."""
        self.path = str(path)
        if dll is None:
            loaded, digest = _private_copy(path)
            lib = C.CDLL(str(loaded))
            self.loaded_path = str(loaded)
        else:
            digest, lib, self.loaded_path = _sha256_file(path), dll, None
        if lib.o3e_abi_version() != ABI_VERSION:
            raise OSError("o3e-core ABI mismatch")
        self.caps = set()
        for cap, names in _CAP_SYMBOLS.items():
            try:
                fns = {n: getattr(lib, n) for n in names}
            except AttributeError:
                continue                                  # capability absent: its modes are unavailable
            for n, f in fns.items():
                if n == "o3e_buffer_free":
                    f.argtypes, f.restype = [_P, C.c_size_t], None
                    continue
                f.argtypes = _SIGS[n]
                f.restype = C.c_int32
            self.caps.add(cap)
        if not self.caps:
            raise OSError("o3e-core library exports no gate kernels")
        self.lib = lib
        self.identity = {"abi": ABI_VERSION, "sha256": digest, "caps": sorted(self.caps)}
        self.reference_digest = self.reference() if "rust4" in self.caps else None
        if self.reference_digest is not None:
            self.identity["reference"] = self.reference_digest

    def require(self, cap):
        if cap not in self.caps:
            raise NativeUnavailable(f"native library {self.path} lacks the {cap} kernels (has {sorted(self.caps)})")

    @staticmethod
    def _chk(rc, what):
        if rc != 0:
            raise RuntimeError(f"native {what}: status {_STATUS[rc] if 0 <= rc < len(_STATUS) else rc}")

    def _call(self, name, *args):
        """Call `name` with arguments in _ABI order; a buffer argument is a numpy array checked against its _ABI element
    type (see _BUF_DTYPES) and becomes (pointer, .size)."""
        spec = _ABI[name]
        if len(args) != len(spec):
            raise TypeError(f"{name}: {len(args)} arguments for layout {spec}")
        flat = []
        for i, (k, a) in enumerate(zip(spec, args)):
            if k in _BUF_DTYPES:
                want = _BUF_DTYPES[k]
                if not (type(a) is np.ndarray and a.dtype == want and a.dtype.isnative and a.flags.c_contiguous
                        and a.flags.aligned and a.ctypes.data % want.alignment == 0 and a.flags.owndata
                        and a.base is None):
                    raise NativeUnsupported(
                        f"{name}: argument {i} must be an exact, C-contiguous, aligned, native-order {want} ndarray "
                        f"that OWNS its allocation (RUST-5 I5: no view); got {type(a).__name__} "
                        f"{getattr(a, 'dtype', None)}")
                flat += [_p(a), a.size]
            elif k == "ref":
                if not isinstance(a, (C.c_void_p, C.c_size_t)):
                    raise TypeError(f"{name}: out-parameter must be a ctypes c_void_p/c_size_t")
                flat.append(_P(C.addressof(a)))
            else:
                flat.append(int(a))
        self._chk(getattr(self.lib, name)(*flat), name[4:])

    @staticmethod
    def _threads(threads):
        if threads not in (1, 2):
            raise ValueError(f"threads={threads!r}: expected 1 or 2")
        return threads

    def classify(self, A, B, t_v, threads=1):
        A, B = _pairs_in(A, B)
        out = np.zeros(len(A), np.int8)
        st = np.zeros(_STATS_LEN["o3e_gate_classify"], np.uint64)
        self._call("o3e_gate_classify", A, B, len(A), t_v, self._threads(threads), out, st)
        return out, st

    def classify_idx(self, tris, pairs, t_v, threads=1):
        tris = _in(tris, np.int64, "tris", (3, 3))
        pairs = _in(pairs, np.int64, "pairs", (2,))
        if len(pairs) and (pairs.min() < 0 or pairs.max() >= len(tris)):
            raise ValueError("pairs: index out of range")
        out = np.zeros(len(pairs), np.int8)
        st = np.zeros(_STATS_LEN["o3e_gate_classify_idx"], np.uint64)
        self._call("o3e_gate_classify_idx", tris, len(tris), pairs, len(pairs), t_v, self._threads(threads), out, st)
        return out, st

    def steep(self, A, B, num, den, threads=1):
        A, B = _pairs_in(A, B)
        out = np.zeros((len(A), 3), np.int8)
        st = np.zeros(_STATS_LEN["o3e_gate_steep"], np.uint64)
        self._call("o3e_gate_steep", A, B, len(A), num, den, self._threads(threads), out, st)
        return out, st

    def classify_full(self, A, B, t_v, threads=1):
        """RUST-3: (cls int8, lo f64, hi f64, flags uint8, stats uint64[7]) per CCW pair; see o3e_gate_classify_full."""
        A, B = _pairs_in(A, B)
        n = len(A)
        cls, flags = np.zeros(n, np.int8), np.zeros(n, np.uint8)
        lo, hi = np.zeros(n), np.zeros(n)
        st = np.zeros(_STATS_LEN["o3e_gate_classify_full"], np.uint64)
        self._call("o3e_gate_classify_full", A, B, n, t_v, self._threads(threads), cls, lo, hi, flags, st)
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
            self._call("o3e_box_pairs", lo, hi, n, dim, owner, out, cnt)
            k = int(cnt[0])
            if k <= cap:
                return out[:k]
            cap = k
        raise RuntimeError("native box_pairs: capacity protocol violated")

    def reference(self) -> str:
        """The ownership_exact.py digest this library's direct gate reproduces ("sha256:<hex>")."""
        out = np.zeros(71, np.uint8)
        self._call("o3e_gate_reference", out)
        return out.tobytes().decode("ascii")

    def validate(self, m: dict, threads=1):
        """RUST-4: run the direct native gate on marshalled input `m` (`_marshal`). Returns (report bytes, counters)."""
        cnt = np.zeros(len(_VALIDATE_COUNTERS), np.uint64)
        ptr, ln = C.c_void_p(), C.c_size_t()
        try:
            self._call("o3e_gate_validate", m["origin"], m["basis"], m["policy"], m["n_claims"], m["pos"], m["pos_off"],
                       m["tri"], m["tri_off"], m["cstr"], m["cstr_off"], m["n_x"], m["xstr"], m["xstr_off"],
                       m["xclear"], self._threads(threads), cnt, ptr, ln)
            if not ptr.value:
                raise RuntimeError("native validate: OK status without a report buffer")
            data = C.string_at(ptr.value, ln.value)
        finally:
            if ptr.value:
                self.lib.o3e_buffer_free(ptr, ln.value)
        return data, dict(zip(_VALIDATE_COUNTERS, (int(x) for x in cnt)))

    def pred(self, kind, A, B, params):
        """Exact signs (rows, n) of predicate `kind`; rows come from _PRED_ROWS (the caller cannot choose a size).
        B is required for the kinds in _PRED_NEEDS_B and must be None otherwise."""
        if kind not in _PRED_ROWS:
            raise ValueError(f"unknown predicate kind {kind!r}")
        A = _in(A, np.int64, "A", (3, 3))
        if kind in _PRED_NEEDS_B:
            if B is None:
                raise ValueError(f"predicate kind {kind} needs B")
            Bc = _in(B, np.int64, "B", (3, 3))
            if len(Bc) != len(A):
                raise ValueError(f"A and B lengths differ: {len(A)} != {len(Bc)}")
        else:
            if B is not None:
                raise ValueError(f"predicate kind {kind} takes no B")
            Bc = np.zeros((0, 3, 3), np.int64)
        prm = _in(np.asarray(params, np.int64).reshape(-1), np.int64, "params")
        out = np.zeros((_PRED_ROWS[kind], len(A)), np.int8)
        self._call("o3e_pred_signs", kind, A, Bc, len(A), prm, out)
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
        if lib is not None:                             # RUST-4b: same path, different bytes -> load the new bytes
            try:
                if _sha256_file(p) != lib.identity["sha256"]:
                    lib = None
            except OSError as e:
                return None, f"native library unavailable ({p}): {e}"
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


def _no_check_level():
    """RUST-4: the RUST-2 per-batch observation (O3E_NATIVE_GATE_CHECK) was removed with the hook path; a set value is an
    error (never silently ignored): use O3E_NATIVE_GATE=shadow (whole-report byte comparison)."""
    raw = os.environ.get("O3E_NATIVE_GATE_CHECK")
    if (raw or "").strip().lower() not in ("", "0", "off"):
        raise ValueError(f"O3E_NATIVE_GATE_CHECK={raw!r}: the per-batch observation was removed (RUST-4); "
                         "use O3E_NATIVE_GATE=shadow")


def gate_mode() -> str:
    return _strict("O3E_NATIVE_GATE", os.environ.get("O3E_NATIVE_GATE"),
                   {"": "off", "off": "off", "accel": "accel", "shadow": "shadow"})


def _check_threads(v) -> int:
    """1 or 2 (project rule: at most 2 threads); anything else is an error (no silent clamping)."""
    try:
        t = int(str(v).strip())
    except ValueError:
        t = 0
    if t not in (1, 2):
        raise ValueError(f"O3E_NATIVE_THREADS={v!r}: expected 1 or 2")
    return t


def _threads_from_env() -> int:
    raw = os.environ.get("O3E_NATIVE_THREADS")
    return 1 if raw is None or not raw.strip() else _check_threads(raw)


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


# ---- RUST-4: the DIRECT native gate ----------------------------------------------------------------------------------
_I64 = (-(2 ** 63), 2 ** 63 - 1)


def _unsupported(what):
    raise NativeUnsupported(f"input outside the native gate domain (RUST-4 R5): {what}")


def _utf8(v, what):
    if type(v) is not str:
        _unsupported(f"{what} must be str, got {type(v).__name__}")
    try:
        return v.encode("utf-8")
    except UnicodeEncodeError:
        _unsupported(f"{what} is not encodable as UTF-8")


def _blob(parts):
    off = np.zeros(len(parts) + 1, np.uint64)
    off[1:] = np.cumsum([len(b) for b in parts], dtype=np.uint64) if parts else []
    data = np.frombuffer(b"".join(parts), np.uint8).copy() if parts else np.zeros(0, np.uint8)
    return data, off


def _exact_int(v, what):
    if type(v) is not int or not _I64[0] <= v <= _I64[1]:
        _unsupported(f"{what} must be an int (exact type) in int64, got {type(v).__name__}")
    return v


# ---- RUST-5: ONE plain-data snapshot of every gate input (handoffs/RUST-5-design.md) -----------------------------------
class InputNotPlain(NativeUnsupported):
    """RUST-5 I2: a gate input value is not plain data, so no engine can be given a pinned copy of it (ndarray subclasses
    such as MaskedArray, object arrays, str/int/list subclasses, arbitrary objects). Raised by `snapshot` in EVERY mode,
    the default Python engine included, before any engine runs (a NativeUnsupported: also outside the native domain)."""


# exact types kept as they are (immutable, no caller code can run on them); numpy bool/int/float/complex scalars too
_PLAIN_SCALARS = frozenset({str, int, float, bool, complex, bytes, type(None)} |
                           {np.dtype(c).type for c in "?" + np.typecodes["AllInteger"] + np.typecodes["AllFloat"]})


class _FrozenList(tuple):
    """A caller list, frozen (thawed back to a list for the reference: list semantics are kept)."""
    __slots__ = ()


class _FrozenDict(tuple):
    """A caller dict, frozen as (key, value) pairs in insertion order (thawed back to a dict for the reference)."""
    __slots__ = ()


def _freeze(v, what):
    """The plain-data copy of one value (RUST-5 I2): exact plain scalars as is; exact tuple/list/dict recursively frozen;
    an exact non-object np.ndarray COPIED into an owned C-ordered buffer of the same dtype and made read-only (nothing
    outside the snapshot aliases it, and no engine can write it); anything else -> InputNotPlain."""
    t = type(v)
    if t in _PLAIN_SCALARS:
        return v
    if t is np.ndarray:
        if v.dtype.hasobject:
            raise InputNotPlain(f"{what}: object-dtype ndarray is not plain data (RUST-5 I2)")
        c = np.array(v, dtype=v.dtype, order="C", copy=True)
        c.flags.writeable = False
        return c
    if t is tuple:
        return tuple(_freeze(x, what) for x in v)
    if t is list:
        return _FrozenList(_freeze(x, what) for x in v)
    if t is dict:
        return _FrozenDict((_freeze(k, what), _freeze(x, what)) for k, x in v.items())
    raise InputNotPlain(f"{what}: {t.__module__}.{t.__qualname__} is not plain data (RUST-5 I2: exact str/int/float/"
                        "bool/None, numpy scalars, tuple/list/dict of those, or an exact non-object np.ndarray)")


def _thaw(v):
    """Fresh caller-shaped containers over the frozen leaves (arrays and scalars are shared: immutable)."""
    t = type(v)
    if t is _FrozenList:
        return [_thaw(x) for x in v]
    if t is _FrozenDict:
        return {_thaw(k): _thaw(x) for k, x in v}
    if t is tuple:
        return tuple(_thaw(x) for x in v)
    return v


def _strict_key(v):
    """Type-strict comparison key of frozen data (True != 1, [1] != (1,), equal arrays equal)."""
    t = type(v)
    if t is np.ndarray:
        return (t, v.dtype.str, v.shape, v.tobytes())
    if t in (tuple, _FrozenList, _FrozenDict):
        return (t, tuple(_strict_key(x) for x in v))
    return (t, v)


@dataclasses.dataclass(frozen=True, eq=False)
class FrameSnapshot:
    """The frame as the reference reads it: origin_q and basis (frozen); duck-compatible with ownership_exact."""
    origin_q: object
    basis: object


@dataclasses.dataclass(frozen=True, eq=False)
class PolicySnapshot:
    """The policy as the reference observes it (everything `ownership_exact.validate` reads: t_v, the two ratios,
    back_to_back, to_record()), each read ONCE; a Policy subclass keeps the semantics it had at capture time."""
    t_v: object
    theta_f_cos2: object
    alpha_sin2: object
    back_to_back: object
    record: object                      # frozen to_record()

    def to_record(self):
        return _thaw(self.record)

    def key(self):
        return tuple(_strict_key(getattr(self, f.name)) for f in dataclasses.fields(self))

    @classmethod
    def capture(cls, policy):
        return cls(*(_freeze(getattr(policy, k), f"policy.{k}") for k in ("t_v", "theta_f_cos2", "alpha_sin2",
                                                                            "back_to_back")),
                   record=_freeze(policy.to_record(), "policy.to_record()"))


_CLAIM_FIELDS = ("owner", "feature_class", "positions_q", "triangles")
_CROSSING_FIELDS = ("over", "under", "min_clearance_mm", "relation_id")


@dataclasses.dataclass(frozen=True, eq=False)
class GateInput:
    """RUST-5: the ONE immutable plain-data snapshot of a gate call. claims / crossings are tuples of frozen field tuples
    (_CLAIM_FIELDS / _CROSSING_FIELDS order). Built only by `snapshot`; every engine is fed from it."""
    claims: tuple
    crossings: tuple
    frame: FrameSnapshot
    policy: PolicySnapshot

    def reference_args(self):
        """(claims, crossings, frame, policy) for ownership_exact.validate: fresh containers of exact Claim/Crossing
        records over the frozen values (lists/dicts thawed back, arrays shared read-only)."""
        claims = [OX.Claim(*(_thaw(v) for v in c)) for c in self.claims]
        xs = [OX.Crossing(*(_thaw(v) for v in x)) for x in self.crossings]
        fr = FrameSnapshot(_thaw(self.frame.origin_q), _thaw(self.frame.basis))
        p = self.policy
        pol = PolicySnapshot(_thaw(p.t_v), _thaw(p.theta_f_cos2), _thaw(p.alpha_sin2), p.back_to_back, p.record)
        return claims, xs, fr, pol


def snapshot(claims, crossings, frame, policy=OX.DEFAULT_POLICY) -> GateInput:
    """RUST-5 I1: the ONLY reader of the caller's gate inputs. Fixed order: frame.origin_q, frame.basis, the policy
    observables, the claims container (iterated ONCE) and per claim owner, feature_class, positions_q, triangles, the
    crossings container (iterated ONCE) and per crossing over, under, min_clearance_mm, relation_id. Every attribute is
    read exactly once and frozen immediately (`_freeze`); records are never kept (attributes are read and rebuilt), so
    record subclasses, properties and __eq__ cannot act after capture. Non-plain values -> InputNotPlain."""
    origin = _freeze(frame.origin_q, "frame.origin_q")
    fr = FrameSnapshot(origin, _freeze(frame.basis, "frame.basis"))
    pol = PolicySnapshot.capture(policy)
    cl = tuple(tuple(_freeze(getattr(c, k), f"claim.{k}") for k in _CLAIM_FIELDS) for c in claims)
    xs = tuple(tuple(_freeze(getattr(x, k), f"crossing.{k}") for k in _CROSSING_FIELDS) for x in crossings)
    return GateInput(cl, xs, fr, pol)


def _native_policy(p: PolicySnapshot) -> list:
    """RUST-5 I4: the native gate implements ownership_exact.Policy. A captured policy is admitted iff it is
    indistinguishable (type-strict) from the capture of the canonical Policy built from its own fields; an overridden
    t_v / to_record or a non-int field shows up as a different captured value -> NativeUnsupported."""
    rec = _thaw(p.record)
    try:
        q = OX.Policy(coincide_mm=rec["coincide_mm"], theta_f_cos2=_thaw(p.theta_f_cos2),
                      alpha_sin2=_thaw(p.alpha_sin2), back_to_back=p.back_to_back)
    except (TypeError, ValueError, KeyError, IndexError) as e:
        _unsupported(f"policy is not an ownership_exact.Policy value ({type(e).__name__}: {e})")
    if PolicySnapshot.capture(q).key() != p.key():
        _unsupported("policy observables (t_v, ratios, back_to_back, to_record) differ from ownership_exact.Policy with "
                     "the same fields (subclass override)")
    return [q.coincide_mm, *q.theta_f_cos2, *q.alpha_sin2, 1 if q.back_to_back == "ERROR" else 0]


def _marshal_input(inp: GateInput) -> dict:
    """Pack one snapshot into the flat arrays of `o3e_gate_validate`. Native admission is a rule on the snapshot's plain
    VALUES (RUST-5 I4): str ids, exact-int clearances, native-order int64 (n,3) positions, integer (m,3) triangles, 3
    int / (3,) integer-array origin, native-order float64 (3,3) basis, a Policy value; anything else ->
    NativeUnsupported, never a report. Every buffer is a fresh OWNED array of the ABI dtype (value preserving). No
    verdict and no value-domain check happen here (those are native)."""
    pol = _native_policy(inp.policy)
    oq = inp.frame.origin_q
    if type(oq) in (tuple, _FrozenList):
        if len(oq) != 3 or any(type(v) is not int for v in oq):
            _unsupported("frame.origin_q must be 3 ints")
    elif not (type(oq) is np.ndarray and oq.dtype.kind == "i" and oq.shape == (3,)):
        _unsupported(f"frame.origin_q must be a tuple of 3 ints or a (3,) integer ndarray, got {type(oq).__name__}")
    origin = np.array(tuple(oq) if type(oq) is _FrozenList else oq, np.int64)   # the reference's conversion
    if int(origin.min()) == _I64[0]:                             # reference: np.abs wraps at int64 min (accepts it)
        _unsupported("frame.origin_q component -2^63 (the reference's np.abs check wraps)")
    basis = inp.frame.basis
    if not (type(basis) is np.ndarray and basis.dtype == np.float64 and basis.dtype.isnative and basis.shape == (3, 3)):
        _unsupported("frame.basis must be an exact (3,3) native-order float64 ndarray")
    pos, tri, pos_off, tri_off, cstr = [], [], [0], [0], []
    for owner, fclass, p, t in inp.claims:
        cstr += [_utf8(owner, "owner"), _utf8(fclass, "feature_class")]
        if not (type(p) is np.ndarray and p.dtype == np.int64 and p.dtype.isnative and p.ndim == 2
                and p.shape[1:] == (3,)):
            _unsupported(f"positions_q of {owner!r} must be an (n,3) native-order int64 ndarray")
        if not (type(t) is np.ndarray and t.dtype.kind in "iu" and t.ndim == 2 and t.shape[1:] == (3,)):
            _unsupported(f"triangles of {owner!r} must be an (m,3) integer ndarray")
        if t.dtype.kind == "u" and t.dtype.itemsize == 8:          # values >= 2^63 are out of range either way
            t = np.where(t > np.uint64(_I64[1]), np.uint64(_I64[1]), t)
        pos.append(p.reshape(-1))
        tri.append(t.reshape(-1))
        pos_off.append(pos_off[-1] + p.size)
        tri_off.append(tri_off[-1] + t.size)
    xstr, xclear = [], []
    for over, under, v, rel in inp.crossings:
        xstr += [_utf8(over, "crossing.over"), _utf8(under, "crossing.under"), _utf8(rel, "crossing.relation_id")]
        if type(v) is not int:
            _unsupported(f"min_clearance_mm of {rel!r} must be int, got {type(v).__name__}")
        xclear.append(v if _I64[0] <= v <= _I64[1] else -1)           # out of int64: invalid either way (same error)
    cs, co = _blob(cstr)
    xs, xo = _blob(xstr)
    # one owned int64 buffer; value preserving: integer inputs only, uint64 above int64 max clamped above (the cast of
    # the former per-claim np.array(x, np.int64), without the per-claim copy)
    cat = (lambda a: np.concatenate(a, dtype=np.int64, casting="unsafe") if a else np.zeros(0, np.int64))
    return {"origin": origin, "basis": np.array(basis.reshape(-1), np.float64),
            "policy": np.asarray(pol, np.int64), "n_claims": len(inp.claims), "pos": cat(pos),
            "pos_off": np.asarray(pos_off, np.uint64), "tri": cat(tri), "tri_off": np.asarray(tri_off, np.uint64),
            "cstr": cs, "cstr_off": co, "n_x": len(inp.crossings), "xstr": xs, "xstr_off": xo,
            "xclear": np.asarray(xclear, np.int64)}


def _marshal(claims, crossings, frame, policy) -> dict:
    """Tools/tests: `_marshal_input(snapshot(...))`."""
    return _marshal_input(snapshot(claims, crossings, frame, policy))


def reference_bytes(report) -> bytes:
    """The byte form the native gate reproduces: json.dumps in insertion order, compact, ensure_ascii=False."""
    return json.dumps(report, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")


def _first_diff(a: bytes, b: bytes) -> dict:
    k = next((i for i in range(min(len(a), len(b))) if a[i] != b[i]), min(len(a), len(b)))
    return {"kind": "report_bytes", "offset": k, "native_len": len(a), "python_len": len(b),
            "native": a[max(0, k - 60):k + 60].decode("utf-8", "replace"),
            "python": b[max(0, k - 60):k + 60].decode("utf-8", "replace")}


def _run_native(eng, inp: GateInput):
    """(native report bytes, record) for snapshot `inp`. Status errors raise: origin out of range -> ValueError (as the
    reference), domain -> NativeUnsupported, anything else -> RuntimeError; never a report."""
    t0 = time.perf_counter()
    m = _marshal_input(inp)
    t1 = time.perf_counter()
    try:
        data, counters = eng.lib.validate(m, eng.threads)
    except RuntimeError as e:
        msg = str(e)
        if msg.endswith("OUT_OF_EXTENT"):
            raise ValueError("frame origin outside |o| < 2^62 q") from e
        if msg.endswith("OUT_OF_DOMAIN") or msg.endswith("BAD_ARGUMENT"):
            raise NativeUnsupported(f"native gate refused the input ({msg}); the reference raises or the frame "
                                    "matrix is outside |M| <= 2^12") from e
        raise
    t2 = time.perf_counter()
    rec = {"mode": eng.mode, "native": True, "entry": "direct", "library": eng.lib.path,
           "library_sha256": eng.lib.identity.get("sha256"), "reference": eng.lib.reference_digest,
           "threads": eng.threads, "marshal_s": t1 - t0, "native_s": t2 - t1, "report_bytes": len(data),
           "ffi_bytes_in": int(sum(v.nbytes for v in m.values() if isinstance(v, np.ndarray))),
           "counters": counters, "mismatches": 0, "first_diffs": []}
    return data, rec


def _direct(eng, inp: GateInput):
    """accel / shadow for engine `eng` on snapshot `inp`: (report, record). accel: the native report. shadow: the PYTHON
    report on the SAME snapshot after the native bytes were compared byte for byte (and canonically) with it."""
    data, rec = _run_native(eng, inp)
    native = json.loads(data.decode("utf-8"))
    if eng.mode != "shadow":
        return native, rec
    from . import canon
    t0 = time.perf_counter()
    ref = OX.validate(*inp.reference_args())
    rec["ref_s"] = time.perf_counter() - t0
    want = reference_bytes(ref)
    if data != want:
        rec["mismatches"] += 1
        rec["first_diffs"].append(_first_diff(data, want))
    if canon.canonical_bytes(native) != canon.canonical_bytes(ref):
        rec["mismatches"] += 1
        rec["first_diffs"].append({"kind": "canonical_bytes"})
    return ref, rec


def _write_log(path, rec):
    if path:
        with open(path, "a") as f:
            f.write(json.dumps(rec, sort_keys=True, default=str) + "\n")


def _fail_closed(rec):
    """THE disagreement rule (RUST-3c I2): a record with any mismatch raises; Engine.run applies it to every non-default
    call before returning, so a disagreeing call never returns a report (and Builder.run writes no cache entry)."""
    if rec.get("mismatches"):
        raise NativeDisagreement(rec)


def validate_accelerated(claims, crossings, frame, policy=OX.DEFAULT_POLICY, *, mode="accel", lib=None):
    """mode 'accel': the direct native gate's report; mode 'shadow': the Python report after a byte-for-byte comparison
    with the native report. Any difference raises NativeDisagreement. Returns (report, record). Native execution is
    REQUIRED (NativeUnavailable otherwise). Thin wrapper over one engine snapshot."""
    if mode not in ("accel", "shadow"):
        raise ValueError(f"mode {mode!r}: expected 'accel' or 'shadow'")
    return engine(mode=mode, lib=lib).run(claims, crossings, frame, policy)


# ---- the one engine selection --------------------------------------------------------------------------------------------
@dataclasses.dataclass(frozen=True, eq=False)
class Engine:
    """Immutable snapshot of the gate engine (RUST-3c I1): the ONLY source of mode, library, thread count and log
    destination for both the cache identity (`variant()`) and execution (`run()`/`validate()`); nothing is read from the
    environment after `engine()` built it. Built only by `engine()`."""
    mode: str
    lib: object                   # the loaded library object (identity hashed at load), None for the default engine
    threads: int | None           # None for the default engine (never reads O3E_NATIVE_THREADS)
    log: str | None               # O3E_NATIVE_GATE_LOG at snapshot time
    bridge: str | None            # bridge code digest at snapshot time (non-default engines)

    @property
    def is_default(self) -> bool:
        return self.mode == "off"

    def variant(self):
        """None for the default Python gate (cache entries and action keys unchanged); otherwise everything that
        produced or verified the verdict: mode, entry (direct), native library identity (sha256 of the executing copy,
        ABI, capabilities, implemented reference digest), bridge code digest, thread count. A fresh deep copy per call:
        mutating a returned variant cannot change a later key (R-RUST3c)."""
        if self.is_default:
            return None
        return copy.deepcopy({"schema": "o3e.gate-engine", "schema_version": 2, "gate": self.mode, "entry": "direct",
                              "native": self.lib.identity, "bridge": self.bridge, "threads": self.threads})

    def run(self, claims, crossings, frame, policy=OX.DEFAULT_POLICY):
        """(report, record). EVERY mode first takes the one snapshot (RUST-5 I1) and feeds every engine from it (I3).
        Non-default engines: one log record per call, then fail closed on any mismatch."""
        t0 = time.perf_counter()
        inp = snapshot(claims, crossings, frame, policy)
        if self.is_default:
            return OX.validate(*inp.reference_args()), {"mode": "off", "native": False, "mismatches": 0}
        snap_s = time.perf_counter() - t0
        report, rec = _direct(self, inp)
        rec["snapshot_s"] = snap_s
        _write_log(self.log, rec)
        _fail_closed(rec)
        return report, rec

    def validate(self, claims, crossings, frame, policy=OX.DEFAULT_POLICY):
        return self.run(claims, crossings, frame, policy)[0]


_DEFAULT_ENGINE = Engine("off", None, None, None, None)


_REFERENCE_AT_IMPORT = OX.validator_digest()     # digest of ownership_exact.py as imported with this bridge (RUST-4b)


_NOT_DEFINED = object()


def _same_definition(a, b, depth=0) -> bool:
    """True iff two module-level definitions are the same code/value: functions by code object and defaults, classes
    member by member, properties/static/class methods by their functions, dataclass fields by their parameters,
    containers/scalars/arrays type-strictly, other instances by class and attributes. Shared objects (imported modules,
    builtins, library classes) compare by identity."""
    if a is b:
        return True
    if depth > 12:
        return False
    d = depth + 1
    if isinstance(a, types.FunctionType) and isinstance(b, types.FunctionType):
        return (a.__code__ == b.__code__ and _same_definition(a.__defaults__, b.__defaults__, d)
                and _same_definition(a.__kwdefaults__, b.__kwdefaults__, d))
    if isinstance(a, type) and isinstance(b, type):
        skip = {"__dict__", "__weakref__"}
        va, vb = ({k: v for k, v in vars(c).items() if k not in skip} for c in (a, b))
        return (a.__qualname__ == b.__qualname__ and len(a.__mro__) == len(b.__mro__) and set(va) == set(vb)
                and all(_same_definition(va[k], vb[k], d) for k in va)
                and all(_same_definition(x, y, d) for x, y in zip(a.__mro__[1:], b.__mro__[1:])))
    if type(a) is not type(b):                          # instances of module classes (e.g. DEFAULT_POLICY, F_NS)
        return _same_definition(type(a), type(b), d) and _same_state(a, b, d)
    if isinstance(a, (types.MemberDescriptorType, types.GetSetDescriptorType)):      # __slots__ members
        return a.__name__ == b.__name__
    if isinstance(a, property):
        return all(_same_definition(getattr(a, k), getattr(b, k), d) for k in ("fget", "fset", "fdel"))
    if isinstance(a, (staticmethod, classmethod)):
        return _same_definition(a.__func__, b.__func__, d)
    if isinstance(a, dataclasses.Field):
        return all(_same_definition(getattr(a, k), getattr(b, k), d) for k in
                   ("name", "type", "default", "default_factory", "init", "repr", "hash", "compare", "kw_only"))
    if isinstance(a, (tuple, list)):
        return len(a) == len(b) and all(_same_definition(x, y, d) for x, y in zip(a, b))
    if isinstance(a, dict):
        return list(a) == list(b) and all(_same_definition(a[k], b[k], d) for k in a)
    if isinstance(a, np.ndarray):
        return _strict_key(a) == _strict_key(b)
    if isinstance(a, (int, float, complex, str, bytes, Fraction, type(None))):
        return a == b or (a != a and b != b)
    if isinstance(a, (types.ModuleType, types.BuiltinFunctionType, type(_same_definition.__code__))):
        return False                                    # not the same object
    return _same_state(a, b, d)


def _same_state(a, b, d) -> bool:
    """Instance state (__dict__ and/or __slots__) of two objects whose classes are the same definition."""
    slots = []
    for c in type(a).__mro__:
        s = c.__dict__.get("__slots__", ())
        slots += [s] if isinstance(s, str) else list(s)
    has_dict = hasattr(a, "__dict__") and hasattr(b, "__dict__")
    if not slots and not has_dict:
        return False
    return ((not has_dict or _same_definition(vars(a), vars(b), d)) and
            all(_same_definition(getattr(a, s, _NOT_DEFINED), getattr(b, s, _NOT_DEFINED), d) for s in slots))


def _reference_drift(mod=None) -> list:
    """R-RUST4b nit 1: the module-level names whose IMPORTED definition in ownership_exact differs from the source now
    on disk ([] = the imported code is exactly the code the on-disk digest, and so the library pin, identifies). The
    on-disk source (repo code: the file the import itself executed) is executed into a private module object, never
    registered in sys.modules, and every module-level name is compared with `_same_definition`. Closes the window
    'ownership_exact imported, file edited, native_bridge imported' that the import-time digest left open."""
    mod = OX if mod is None else mod
    path = mod.__file__
    probe = types.ModuleType(mod.__name__)
    probe.__file__, probe.__package__ = path, mod.__package__
    try:
        exec(compile(Path(path).read_bytes(), path, "exec", dont_inherit=True), probe.__dict__)
    except Exception as e:                              # unreadable / mid-edit file: cannot be shown equal -> drift
        return [f"<on-disk source not loadable: {type(e).__name__}: {e}>"]
    live, disk = vars(mod), vars(probe)
    names = {n for n in set(live) | set(disk) if not (n.startswith("__") and n.endswith("__"))}
    return sorted(n for n in names if not _same_definition(live.get(n, _NOT_DEFINED), disk.get(n, _NOT_DEFINED)))


def _require_direct(lib):
    """RUST-4 R4 + RUST-4b + RUST-5: the library's pinned reference must equal the file now on disk, that file must equal
    the digest captured at bridge import, and the IMPORTED ownership_exact definitions must be exactly those of the file
    on disk (`_reference_drift`); otherwise the imported code is not the pinned one or the library is stale ->
    NativeUnavailable (fail closed)."""
    lib.require("rust4")
    want = OX.validator_digest()
    if want != _REFERENCE_AT_IMPORT:
        raise NativeUnavailable(f"ownership_exact.py changed on disk since import ({_REFERENCE_AT_IMPORT} -> {want}): "
                                "restart the process before using the native gate (RUST-4b)")
    drift = _reference_drift()
    if drift:
        raise NativeUnavailable(f"the imported ownership_exact differs from {want} on disk in {drift[:8]}: restart the "
                                "process before using the native gate (RUST-5)")
    if lib.reference_digest != want:
        raise NativeUnavailable(f"native library {lib.path} implements ownership_exact {lib.reference_digest}, the "
                                f"imported reference is {want}: rebuild/re-port the native gate (RUST-4 R4)")


def engine(mode=None, lib=None, threads=None, log=None) -> Engine:
    """Snapshot the engine (arguments override the env; this is the only place the O3E_NATIVE_* variables are read).
    accel/shadow: the library must load, export the RUST-4 direct gate and implement the imported reference, else
    NativeUnavailable (raised BEFORE any cache lookup, so a warm cache cannot hide it). The default engine reads nothing
    else (but a set O3E_NATIVE_GATE_CHECK is an error: the observation was removed)."""
    _no_check_level()
    mode = gate_mode() if mode is None else _strict("mode", mode, {m: m for m in MODES})
    if mode == "off":
        return _DEFAULT_ENGINE
    threads = _threads_from_env() if threads is None else _check_threads(threads)
    log = (os.environ.get("O3E_NATIVE_GATE_LOG") or None) if log is None else str(log)
    if lib is None:
        lib, why = load_library(need="rust4")
        if lib is None:
            raise NativeUnavailable(f"O3E_NATIVE_GATE={mode} requires the native gate: {why}")
    _require_direct(lib)
    return Engine(mode, lib, threads, log, bridge_digest())


def validate(claims, crossings, frame, policy=OX.DEFAULT_POLICY):
    """Drop-in for ownership_exact.validate at gate call sites: the engine selected by the environment."""
    return engine().validate(claims, crossings, frame, policy)
