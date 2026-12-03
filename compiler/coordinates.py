"""Coordinate policy (PROVISIONAL DEFAULTS; see DESIGN_M0.md section 2).

Authoritative position: int64 ECEF quanta, q = 2^-17 m, strict domain abs(k) < 2^40 (abs(x) < 2^23 m).
Local frames: integer ECEF origin + pinned float64 ENU basis + declared max extent. Only integer arithmetic and
correctly rounded IEEE +,-,*,/ are used on the authoritative path; transcendentals only in frame tooling.
Absolute float32 (or float16) is rejected everywhere on the authoritative path.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from . import canon

Q_EXP = -17
Q = 2.0 ** Q_EXP              # metres per quantum (exact power of two)
K_LIMIT = 2 ** 40             # strict: abs(k) < K_LIMIT
DEFAULT_MAX_EXTENT_MM = 8_192_000   # 8.192 km: float32 relative spacing <= 9.8e-4 m (R-015 LOCAL-MEASURED)

# WGS 84 ellipsoid (defining parameters)
WGS84_A = 6378137.0
WGS84_F = 1.0 / 298.257223563
WGS84_E2 = WGS84_F * (2.0 - WGS84_F)
WGS84_B = WGS84_A * (1.0 - WGS84_F)
WGS84_EP2 = WGS84_E2 / (1.0 - WGS84_E2)


class PrecisionError(ValueError):
    """Raised when a value would violate the precision contract (e.g. absolute float32)."""


class FrameError(ValueError):
    pass


def reject_low_precision(arr, what: str) -> np.ndarray:
    a = np.asarray(arr)
    if a.dtype.kind == "f" and a.dtype.itemsize < 8:
        raise PrecisionError(f"{what}: {a.dtype} is forbidden on the authoritative path (absolute float32 ban)")
    if a.dtype.kind not in "fiu":
        raise PrecisionError(f"{what}: unsupported dtype {a.dtype}")
    return a


def _as_xyz_f64(arr, what: str) -> np.ndarray:
    a = reject_low_precision(arr, what).astype(np.float64, copy=False)
    if a.ndim != 2 or a.shape[1] != 3:
        raise FrameError(f"{what}: expected shape (n,3), got {a.shape}")
    if not np.all(np.isfinite(a)):
        raise PrecisionError(f"{what}: non-finite value")
    return a


def _check_domain(k: np.ndarray, what: str):
    if k.size and int(np.max(np.abs(k))) >= K_LIMIT:
        raise PrecisionError(f"{what}: quantized coordinate outside strict domain abs(k) < 2^40")


def quantize_ecef(xyz_m) -> np.ndarray:
    """Absolute ECEF metres (float64 or int) -> int64 quanta, round-half-even. Error <= q/2 per axis.
    float32 input is rejected: at ECEF magnitude its spacing is 0.5 m (R-015)."""
    a = _as_xyz_f64(xyz_m, "quantize_ecef")
    k = np.rint(a / Q).astype(np.int64)   # division by a power of two is exact
    _check_domain(k, "quantize_ecef")
    return k


def dequantize_ecef(k) -> np.ndarray:
    """int64 quanta -> float64 metres. Exact (abs(k) < 2^40 < 2^53 and q is a power of two)."""
    k = np.asarray(k)
    if k.dtype.kind not in "iu":
        raise PrecisionError("dequantize_ecef expects integer quanta")
    return k.astype(np.float64) * Q


# ---- records ---------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class CRSRecord:
    """Explicit reference-system record. Labels are PROVISIONAL defaults; no datum transformation is implemented,
    so records must match exactly or the compile fails."""
    crs_id: str = "EPSG:4978"
    horizontal_datum: str = "WGS 84"
    realization: str = "G2296"
    vertical_reference: str = "WGS 84 ellipsoid"
    unit: str = "m"
    epoch: str = "2024.0"          # string: canonical records carry no floats
    quantum_exp: int = Q_EXP

    def to_record(self) -> dict:
        return {"crs_id": self.crs_id, "horizontal_datum": self.horizontal_datum, "realization": self.realization,
                "vertical_reference": self.vertical_reference, "unit": self.unit, "epoch": self.epoch,
                "quantum_exp": self.quantum_exp}

    @classmethod
    def from_record(cls, r: dict) -> "CRSRecord":
        c = cls(**r)
        if c.quantum_exp != Q_EXP:
            raise FrameError(f"unsupported quantum 2^{c.quantum_exp}; this build uses 2^{Q_EXP}")
        if c.unit != "m":
            raise FrameError("unit must be metres")
        return c


@dataclass(frozen=True)
class LocalFrame:
    """Bounded local ENU frame. origin_q: int ECEF quanta. basis_hex: rows E, N, U (ECEF unit vectors) as
    float64 hex strings, pinned so no libm is needed to use the frame."""
    origin_q: tuple
    basis_hex: tuple
    max_extent_mm: int = DEFAULT_MAX_EXTENT_MM
    crs: CRSRecord = field(default_factory=CRSRecord)

    def __post_init__(self):
        if len(self.origin_q) != 3 or not all(isinstance(v, int) for v in self.origin_q):
            raise FrameError("origin_q must be 3 ints")
        if max(abs(v) for v in self.origin_q) >= K_LIMIT:
            raise PrecisionError("frame origin outside domain")
        if len(self.basis_hex) != 9:
            raise FrameError("basis_hex must have 9 entries")
        b = self.basis
        err = np.max(np.abs(b @ b.T - np.eye(3)))
        if not err <= 1e-15:
            raise FrameError(f"basis not orthonormal (max error {err:.3e})")
        if not (0 < self.max_extent_mm <= DEFAULT_MAX_EXTENT_MM):
            raise FrameError("max_extent_mm must be in (0, 8192000]")

    @property
    def basis(self) -> np.ndarray:
        return np.array([float.fromhex(h) for h in self.basis_hex], dtype=np.float64).reshape(3, 3)

    @property
    def extent_m(self) -> float:
        return self.max_extent_mm / 1000.0

    def to_record(self) -> dict:
        return {"schema": "o3e.frame", "schema_version": 1, "origin_q": list(self.origin_q),
                "basis_hex": list(self.basis_hex), "max_extent_mm": self.max_extent_mm, "crs": self.crs.to_record()}

    @classmethod
    def from_record(cls, r: dict) -> "LocalFrame":
        r = canon.migrate(r)
        return cls(origin_q=tuple(int(v) for v in r["origin_q"]), basis_hex=tuple(r["basis_hex"]),
                   max_extent_mm=int(r["max_extent_mm"]), crs=CRSRecord.from_record(r["crs"]))

    @property
    def digest(self) -> str:
        return canon.digest_obj(self.to_record())

    def local_to_ecef_q(self, local_m) -> np.ndarray:
        """Local ENU metres (float64) -> int64 ECEF quanta. Error <= q/2 per axis + ~1e-12 m (offsets < 8.2 km)."""
        loc = _as_xyz_f64(local_m, "local_to_ecef_q")
        if loc.size and float(np.max(np.abs(loc))) > self.extent_m:
            raise FrameError(f"local coordinate outside frame extent {self.extent_m} m")
        b = self.basis
        e, n, u = loc[:, 0], loc[:, 1], loc[:, 2]
        out = np.empty(loc.shape, dtype=np.int64)
        for c in range(3):
            off = (e * b[0, c] + n * b[1, c]) + u * b[2, c]          # fixed evaluation order, no reductions
            out[:, c] = self.origin_q[c] + np.rint(off / Q).astype(np.int64)
        _check_domain(out, "local_to_ecef_q")
        return out

    def ecef_q_to_local(self, k) -> np.ndarray:
        """int64 ECEF quanta -> local ENU metres (float64). Integer difference is exact; then <= 4 ulp."""
        k = np.asarray(k)
        if k.dtype.kind not in "iu":
            raise PrecisionError("ecef_q_to_local expects integer quanta")
        d = (k.astype(np.int64) - np.asarray(self.origin_q, dtype=np.int64)).astype(np.float64) * Q
        b = self.basis
        out = np.empty(d.shape, dtype=np.float64)
        for r in range(3):
            out[:, r] = (d[:, 0] * b[r, 0] + d[:, 1] * b[r, 1]) + d[:, 2] * b[r, 2]
        return out


# ---- geodetic tooling (uses libm; results must be pinned, never recomputed on the authoritative path) ------------
def geodetic_to_ecef(lat_deg, lon_deg, h_m) -> np.ndarray:
    lat = np.radians(np.asarray(lat_deg, dtype=np.float64))
    lon = np.radians(np.asarray(lon_deg, dtype=np.float64))
    h = np.asarray(h_m, dtype=np.float64)
    sl, cl = np.sin(lat), np.cos(lat)
    n = WGS84_A / np.sqrt(1.0 - WGS84_E2 * sl * sl)
    return np.stack([(n + h) * cl * np.cos(lon), (n + h) * cl * np.sin(lon),
                     (n * (1.0 - WGS84_E2) + h) * sl], axis=-1)


def ecef_to_geodetic(xyz) -> np.ndarray:
    """Bowring iteration (fixed 4 rounds). Round trip <= 1e-6 m for |h| < 10 km, incl. poles (tested)."""
    a = np.asarray(xyz, dtype=np.float64)
    x, y, z = a[..., 0], a[..., 1], a[..., 2]
    lon = np.arctan2(y, x)
    p = np.hypot(x, y)
    beta = np.arctan2(z, (1.0 - WGS84_F) * p)
    for _ in range(4):
        lat = np.arctan2(z + WGS84_EP2 * WGS84_B * np.sin(beta) ** 3, p - WGS84_E2 * WGS84_A * np.cos(beta) ** 3)
        beta = np.arctan2((1.0 - WGS84_F) * np.sin(lat), np.cos(lat))
    sl = np.sin(lat)
    h = p * np.cos(lat) + z * sl - WGS84_A * np.sqrt(1.0 - WGS84_E2 * sl * sl)
    return np.stack([np.degrees(lat), np.degrees(lon), h], axis=-1)


def frame_from_geodetic(lat_deg: float, lon_deg: float, h_m: float,
                        max_extent_mm: int = DEFAULT_MAX_EXTENT_MM) -> LocalFrame:
    origin = quantize_ecef(geodetic_to_ecef(lat_deg, lon_deg, h_m).reshape(1, 3))[0]
    phi, lam = math.radians(lat_deg), math.radians(lon_deg)
    sp, cp, sl, cl = math.sin(phi), math.cos(phi), math.sin(lam), math.cos(lam)
    rows = [(-sl, cl, 0.0), (-sp * cl, -sp * sl, cp), (cp * cl, cp * sl, sp)]
    return LocalFrame(origin_q=tuple(int(v) for v in origin),
                      basis_hex=tuple(float(v).hex() for r in rows for v in r), max_extent_mm=max_extent_mm)
