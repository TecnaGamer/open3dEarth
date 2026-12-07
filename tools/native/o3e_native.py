"""ctypes binding of native/o3e-core (C ABI, coarse batch calls). RUST-1; see docs/NATIVE_STRATEGY.md.

The wrapper owns the pointer contract: every array passed in is an exact, C-contiguous, native-endian numpy array of
the declared dtype (copied if necessary); outputs are freshly allocated. A non-zero status raises NativeError with the
status name. Library: $O3E_NATIVE_LIB or the default cargo target dir (release build).
"""
from __future__ import annotations

import ctypes as C
import os

import numpy as np

DEFAULT_LIB = "/home/tecnagamer/open3dearth-data/build/rust-target/release/libo3e_core.so"
STATUS = ["OK", "NON_FINITE", "NOT_REPRESENTABLE", "OUT_OF_DOMAIN", "OUT_OF_EXTENT", "BAD_SHAPE", "BAD_ARGUMENT",
          "OVERFLOW", "PARSE", "NON_CANONICAL", "CHAIN_BROKEN", "BUFFER_TOO_SMALL", "PANIC"]
DIGEST_LEN = 71
PRED = {"nonzero": (0, 3), "flat": (1, 1), "pair_steep": (2, 4), "orients": (3, 18), "heights": (4, 15),
        "tilt": (5, 2), "orient": (6, 1)}


class NativeError(ValueError):
    def __init__(self, code: int, what: str):
        self.code, self.status = code, STATUS[code] if 0 <= code < len(STATUS) else f"UNKNOWN_{code}"
        super().__init__(f"{what}: native status {self.status}")


_P = C.c_void_p
_lib = C.CDLL(os.environ.get("O3E_NATIVE_LIB", DEFAULT_LIB))
for _name, _args in {
    "o3e_quantize_ecef": [_P, C.c_size_t, _P], "o3e_quantize_ecef_int": [_P, C.c_size_t, _P],
    "o3e_dequantize_ecef": [_P, C.c_size_t, _P],
    "o3e_local_to_ecef_q": [_P, _P, C.c_int64, _P, C.c_size_t, _P],
    "o3e_ecef_q_to_local": [_P, _P, C.c_int64, _P, C.c_size_t, _P],
    "o3e_frame_matrix": [_P, _P], "o3e_mm_to_v": [C.c_int64, _P],
    "o3e_geodetic_to_ecef": [_P, _P, _P, C.c_size_t, _P], "o3e_ecef_to_geodetic": [_P, C.c_size_t, _P],
    "o3e_digest_bytes_batch": [_P, _P, C.c_size_t, _P],
    "o3e_canonicalize_batch": [_P, _P, C.c_size_t, _P, _P, _P, C.c_size_t, _P],
    "o3e_array_digest": [C.c_uint8, C.c_size_t, _P, C.c_size_t, _P, C.c_size_t, _P],
    "o3e_authority_valid": [_P, C.c_size_t], "o3e_format_fid": [_P, C.c_size_t, C.c_int64, _P, C.c_size_t, _P],
    "o3e_genesis_head": [_P, C.c_size_t, _P], "o3e_ledger_chain": [_P, C.c_size_t, _P, C.c_size_t, _P],
    "o3e_pred_signs": [C.c_uint32, _P, C.c_size_t, _P, C.c_size_t, C.c_size_t, _P, C.c_size_t, _P, C.c_size_t],  # ABI v2
    "o3e_classify": [_P, _P, C.c_size_t, C.c_int64, _P],
}.items():
    _f = getattr(_lib, _name)
    _f.argtypes, _f.restype = _args, C.c_int32
_lib.o3e_abi_version.restype = C.c_uint32
assert _lib.o3e_abi_version() == 2, "o3e-core ABI mismatch"


def _arr(a, dtype) -> np.ndarray:
    return np.ascontiguousarray(a, dtype=dtype)


def _ptr(a: np.ndarray):
    return a.ctypes.data_as(_P) if a.size else None


def _check(rc: int, what: str):
    if rc != 0:
        raise NativeError(rc, what)


def _bytes_ptr(b: bytes):
    return C.cast(C.c_char_p(b), _P)


# ---- coordinates -------------------------------------------------------------------------------------------------
def quantize_ecef(xyz: np.ndarray) -> np.ndarray:
    """(n,3) float64 (or int64) metres -> (n,3) int64 quanta. dtype/shape ingress mirrors coordinates._as_xyz_f64."""
    if type(xyz) is not np.ndarray or xyz.dtype.kind not in "fi" or xyz.dtype.itemsize != 8 or xyz.ndim != 2 \
            or xyz.shape[1] != 3:
        raise NativeError(5, "quantize_ecef ingress")
    out = np.empty(xyz.shape, np.int64)
    if xyz.dtype.kind == "i":
        a = _arr(xyz, np.int64)
        _check(_lib.o3e_quantize_ecef_int(_ptr(a), a.size, _ptr(out)), "quantize_ecef")
    else:
        a = _arr(xyz, np.float64)
        _check(_lib.o3e_quantize_ecef(_ptr(a), a.size, _ptr(out)), "quantize_ecef")
    return out


def dequantize_ecef(k: np.ndarray) -> np.ndarray:
    a = _arr(k, np.int64)
    out = np.empty(a.shape, np.float64)
    _check(_lib.o3e_dequantize_ecef(_ptr(a), a.size, _ptr(out)), "dequantize_ecef")
    return out


def _frame_args(frame):
    o = np.asarray(frame.origin_q, np.int64)
    b = _arr(frame.basis, np.float64).reshape(9)
    return o, b, int(frame.max_extent_mm)


def local_to_ecef_q(frame, local_m: np.ndarray) -> np.ndarray:
    o, b, ext = _frame_args(frame)
    a = _arr(local_m, np.float64)
    if a.ndim != 2 or a.shape[1] != 3:
        raise NativeError(5, "local_to_ecef_q")
    out = np.empty(a.shape, np.int64)
    _check(_lib.o3e_local_to_ecef_q(_ptr(o), _ptr(b), ext, _ptr(a), a.size, _ptr(out)), "local_to_ecef_q")
    return out


def ecef_q_to_local(frame, k: np.ndarray) -> np.ndarray:
    o, b, ext = _frame_args(frame)
    a = _arr(k, np.int64)
    out = np.empty(a.shape, np.float64)
    _check(_lib.o3e_ecef_q_to_local(_ptr(o), _ptr(b), ext, _ptr(a), a.size, _ptr(out)), "ecef_q_to_local")
    return out


def frame_matrix(basis: np.ndarray) -> np.ndarray:
    b = _arr(basis, np.float64).reshape(9)
    out = np.empty(9, np.int64)
    _check(_lib.o3e_frame_matrix(_ptr(b), _ptr(out)), "frame_matrix")
    return out.reshape(3, 3)


def mm_to_v(mm: int) -> int:
    out = C.c_int64()
    _check(_lib.o3e_mm_to_v(mm, C.byref(out)), "mm_to_v")
    return out.value


def geodetic_to_ecef(lat, lon, h) -> np.ndarray:
    la, lo, hh = (_arr(np.atleast_1d(v), np.float64) for v in (lat, lon, h))
    out = np.empty((la.size, 3), np.float64)
    _check(_lib.o3e_geodetic_to_ecef(_ptr(la), _ptr(lo), _ptr(hh), la.size, _ptr(out)), "geodetic_to_ecef")
    return out


def ecef_to_geodetic(xyz) -> np.ndarray:
    a = _arr(xyz, np.float64)
    out = np.empty(a.shape, np.float64)
    _check(_lib.o3e_ecef_to_geodetic(_ptr(a), a.size, _ptr(out)), "ecef_to_geodetic")
    return out


# ---- canonical / digests -----------------------------------------------------------------------------------------
def _pack(items: list) -> tuple:
    data = b"".join(items)
    off = np.zeros(len(items) + 1, np.uint64)
    off[1:] = np.cumsum([len(x) for x in items], dtype=np.uint64) if items else []
    return data, off


def digest_bytes_batch(items: list) -> list:
    data, off = _pack(items)
    out = C.create_string_buffer(DIGEST_LEN * len(items))
    _check(_lib.o3e_digest_bytes_batch(_bytes_ptr(data), _ptr(off), len(items), out), "digest_bytes_batch")
    raw = out.raw
    return [raw[i * DIGEST_LEN:(i + 1) * DIGEST_LEN].decode("ascii") for i in range(len(items))]


def canonicalize_batch(texts: list) -> list:
    """JSON texts (bytes) -> [(status_name, canonical_bytes or None, digest or None)]."""
    data, off = _pack(texts)
    n = len(texts)
    cap = len(data) + 16
    while True:
        st = np.zeros(n, np.int32)
        oo = np.zeros(n + 1, np.uint64)
        dig = C.create_string_buffer(DIGEST_LEN * n)
        buf = C.create_string_buffer(cap)
        rc = _lib.o3e_canonicalize_batch(_bytes_ptr(data), _ptr(off), n, _ptr(st), dig, buf, cap, _ptr(oo))
        if rc == 11:
            cap = int(oo[n]) + 16
            continue
        _check(rc, "canonicalize_batch")
        break
    raw, draw = buf.raw, dig.raw
    out = []
    for i in range(n):
        if st[i]:
            out.append((STATUS[st[i]], None, None))
        else:
            out.append(("OK", raw[int(oo[i]):int(oo[i + 1])], draw[i * DIGEST_LEN:(i + 1) * DIGEST_LEN].decode()))
    return out


def array_digest(arr: np.ndarray) -> str:
    if arr.dtype.kind not in "iu":
        raise NativeError(6, "array_digest: integer arrays only")
    le = np.ascontiguousarray(arr, dtype=arr.dtype.newbyteorder("<"))
    shape = np.asarray(le.shape, np.uint64)
    out = C.create_string_buffer(DIGEST_LEN)
    _check(_lib.o3e_array_digest(ord(le.dtype.kind), le.dtype.itemsize, _ptr(shape), le.ndim, _ptr(le),
                                 le.nbytes, out), "array_digest")
    return out.raw.decode("ascii")


# ---- identity --------------------------------------------------------------------------------------------------
def authority_valid(a: str) -> bool:
    b = a.encode("utf-8", "surrogatepass")
    return bool(_lib.o3e_authority_valid(_bytes_ptr(b), len(b)))


def format_fid(authority: str, serial: int) -> str:
    b = authority.encode("utf-8")
    out = C.create_string_buffer(len(b) + 64)
    n = C.c_size_t()
    _check(_lib.o3e_format_fid(_bytes_ptr(b), len(b), serial, out, len(b) + 64, C.byref(n)), "format_fid")
    return out.raw[:n.value].decode("utf-8")


def genesis_head(authority: str) -> str:
    b = authority.encode("utf-8")
    out = C.create_string_buffer(DIGEST_LEN)
    _check(_lib.o3e_genesis_head(_bytes_ptr(b), len(b), out), "genesis_head")
    return out.raw.decode("ascii")


def ledger_chain(record_bytes: bytes) -> list:
    cap = record_bytes.count(b'"prev"') + 2
    while True:
        out = C.create_string_buffer(DIGEST_LEN * cap)
        n = C.c_size_t()
        rc = _lib.o3e_ledger_chain(_bytes_ptr(record_bytes), len(record_bytes), out, cap, C.byref(n))
        if rc == 11:
            cap = n.value
            continue
        _check(rc, "ledger_chain")
        break
    raw = out.raw
    return [raw[i * DIGEST_LEN:(i + 1) * DIGEST_LEN].decode("ascii") for i in range(n.value)]


# ---- exact predicates (read-only cross-check) ---------------------------------------------------------------------
def pred_signs(kind: str, A: np.ndarray, B: np.ndarray = None, params=()) -> np.ndarray:
    code, rows = PRED[kind]
    a = _arr(A, np.int64)
    n = len(a)
    b = _arr(B, np.int64) if B is not None else np.zeros((0, 3, 3), np.int64)
    p = np.asarray(params, np.int64)
    out = np.zeros((rows, n), np.int8)              # ABI v2: every buffer with its element count (checked natively)
    _check(_lib.o3e_pred_signs(code, _ptr(a), a.size, _ptr(b), b.size, n, _ptr(p), p.size, _ptr(out), out.size),
           f"pred_signs[{kind}]")
    return out


def classify(A: np.ndarray, B: np.ndarray, t_v: int) -> np.ndarray:
    a, b = _arr(A, np.int64), _arr(B, np.int64)
    out = np.empty(len(a), np.int8)
    _check(_lib.o3e_classify(_ptr(a), _ptr(b), len(a), t_v, _ptr(out)), "classify")
    return out
