"""Coordinate policy (PROVISIONAL DEFAULTS; see DESIGN_M0.md section 2).

Authoritative position: int64 ECEF quanta, q = 2^-17 m, strict domain abs(k) < 2^40 (abs(x) < 2^23 m).
Local frames: integer ECEF origin + pinned float64 ENU basis + declared max extent. Only integer arithmetic and
correctly rounded IEEE +,-,*,/ are used on the authoritative path; transcendentals only in frame tooling.
Absolute float32 (or float16) is rejected everywhere on the authoritative path.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import numpy as np

from . import canon

Q_EXP = -17
Q = 2.0 ** Q_EXP              # metres per quantum (exact power of two)
K_LIMIT = 2 ** 40             # strict: abs(k) < K_LIMIT
DEFAULT_MAX_EXTENT_MM = 8_192_000   # 8.192 km: float32 relative spacing <= 9.8e-4 m (R-015 LOCAL-MEASURED)

# Supported reference-system contracts (fail closed on anything else). EPSG:4936 (ETRS89 geocentric) is the frame of
# real regions, reached only through compiler/real/geodesy.py (pinned EPSG operations + verified PROJ grids, GEO-1);
# the former "EPSG:4936-approx" (Helmert + constant geoid offset ESTIMATE) contract is withdrawn.
SUPPORTED_CRS = {
    "EPSG:4978": {"horizontal_datum": {"WGS 84"}, "vertical_reference": {"WGS 84 ellipsoid"}, "epoch_required": True},
    "EPSG:4936": {"horizontal_datum": {"ETRS89"}, "vertical_reference": {"ETRS89 ellipsoid (GRS80)"},
                  "epoch_required": False},
    # PLACE-2: NAD83(2011) geocentric, reached through geodesy.py profile us-utmNN-navd88-geoid18 (GEOID18)
    "EPSG:6317": {"horizontal_datum": {"NAD83(2011)"}, "vertical_reference": {"NAD83(2011) ellipsoid (GRS80)"},
                  "epoch_required": False},
}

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


def _ingress(obj, what: str, kinds: str, allow_scalar: bool = False) -> np.ndarray:
    """THE single ingress rule (M0-S1, review-2 H): an exact numpy.ndarray (no subclass, no masked array) whose dtype
    is a plain 64-bit float ('f') or 64-bit signed integer ('i'), as allowed by `kinds`. Python sequences are rejected
    BEFORE np.asarray could promote hidden float32 rows; object, structured, subarray, extended-precision and narrow
    dtypes are rejected. allow_scalar (frame tooling only): a Python float/int or a numpy float64/int64 scalar."""
    if allow_scalar and type(obj) in (float, int):
        return np.asarray(obj, dtype=np.float64 if type(obj) is float else np.int64)
    if allow_scalar and isinstance(obj, np.generic) and not isinstance(obj, np.bool_):
        obj = np.asarray(obj)
    if type(obj) is not np.ndarray:
        raise PrecisionError(f"{what}: expected a numpy.ndarray of float64/int64, got {type(obj).__name__} "
                             "(sequences and array subclasses are not an authoritative-path ingress)")
    dt = obj.dtype
    if dt.fields is not None or dt.subdtype is not None or dt.kind not in kinds or dt.itemsize != 8:
        raise PrecisionError(f"{what}: dtype {dt} is forbidden on the authoritative path "
                             f"(allowed: {', '.join({'f': 'float64', 'i': 'int64'}[k] for k in kinds)})")
    return obj


def reject_low_precision(arr, what: str) -> np.ndarray:
    """Frame tooling ingress: float64/int64 ndarray or a float64/int64 scalar."""
    return _ingress(arr, what, "fi", allow_scalar=True)


def _in_domain(a: np.ndarray) -> bool:
    """Explicit lower AND upper comparison in the array's own dtype (no abs: abs(int64 min) overflows)."""
    if not a.size:
        return True
    if a.dtype.kind == "u":
        return bool(np.all(a < K_LIMIT))
    return bool(np.all((a > -K_LIMIT) & (a < K_LIMIT)))


def validate_quanta(k, what: str) -> np.ndarray:
    """Integer quanta: an int64 ndarray, with the strict domain checked before any arithmetic."""
    try:
        a = _ingress(k, what, "i")
    except PrecisionError as e:
        raise PrecisionError(f"{e} (expected int64 quanta)") from None
    if not _in_domain(a):
        raise PrecisionError(f"{what}: quantized coordinate outside strict domain -2^40 < k < 2^40")
    return a.astype(np.int64)


def _as_xyz_f64(arr, what: str) -> np.ndarray:
    a = _ingress(arr, what, "fi")
    if a.ndim != 2 or a.shape[1] != 3:
        raise FrameError(f"{what}: expected shape (n,3), got {a.shape}")
    if a.dtype.kind in "iu":
        if not bool(np.all((a > -(2 ** 53)) & (a < 2 ** 53))):
            raise PrecisionError(f"{what}: integer value not exactly representable as float64")
    a = a.astype(np.float64, copy=False)
    if not np.all(np.isfinite(a)):
        raise PrecisionError(f"{what}: non-finite value")
    return a


def _check_domain(k: np.ndarray, what: str):
    if not _in_domain(k):
        raise PrecisionError(f"{what}: quantized coordinate outside strict domain -2^40 < k < 2^40")


def quantize_ecef(xyz_m) -> np.ndarray:
    """Absolute ECEF metres (float64 or int) -> int64 quanta, round-half-even on the absolute grid (THE tie policy).
    Error <= q/2 per axis. Range is checked in float64 BEFORE the integer cast (no overflow/wrap).
    float32 input is rejected: at ECEF magnitude its spacing is 0.5 m (R-015)."""
    a = _as_xyz_f64(xyz_m, "quantize_ecef")
    r = np.rint(a / Q)                     # division by a power of two is exact; rint is half-even
    if r.size and not bool(np.all((r > -K_LIMIT) & (r < K_LIMIT))):
        raise PrecisionError("quantize_ecef: coordinate outside strict domain -2^40 < k < 2^40")
    return r.astype(np.int64)


def dequantize_ecef(k) -> np.ndarray:
    """int64 quanta -> float64 metres. Exact (abs(k) < 2^40 < 2^53 and q is a power of two)."""
    return validate_quanta(k, "dequantize_ecef").astype(np.float64) * Q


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

    def __post_init__(self):
        for name in ("crs_id", "horizontal_datum", "realization", "vertical_reference", "unit", "epoch"):
            v = getattr(self, name)
            if not isinstance(v, str) or not v.strip():
                raise FrameError(f"crs.{name} missing or empty")
        spec = SUPPORTED_CRS.get(self.crs_id)
        if spec is None:
            raise FrameError(f"unsupported CRS {self.crs_id!r}; supported: {sorted(SUPPORTED_CRS)}")
        if self.horizontal_datum not in spec["horizontal_datum"]:
            raise FrameError(f"{self.crs_id}: horizontal_datum {self.horizontal_datum!r} not in {spec['horizontal_datum']}")
        if spec["vertical_reference"] is not None and self.vertical_reference not in spec["vertical_reference"]:
            raise FrameError(f"{self.crs_id}: vertical_reference {self.vertical_reference!r} unsupported")
        if not (re.fullmatch(r"[0-9]{4}\.[0-9]+", self.epoch) or (self.epoch == "unspecified" and not spec["epoch_required"])):
            raise FrameError(f"{self.crs_id}: epoch {self.epoch!r} must be a decimal year"
                             + ("" if spec["epoch_required"] else " or 'unspecified'"))
        if type(self.quantum_exp) is not int or self.quantum_exp != Q_EXP:
            raise FrameError(f"unsupported quantum 2^{self.quantum_exp}; this build uses 2^{Q_EXP}")
        if self.unit != "m":
            raise FrameError("unit must be metres")

    def to_record(self) -> dict:
        return {"crs_id": self.crs_id, "horizontal_datum": self.horizontal_datum, "realization": self.realization,
                "vertical_reference": self.vertical_reference, "unit": self.unit, "epoch": self.epoch,
                "quantum_exp": self.quantum_exp}

    @classmethod
    def from_record(cls, r: dict) -> "CRSRecord":
        keys = {"crs_id", "horizontal_datum", "realization", "vertical_reference", "unit", "epoch", "quantum_exp"}
        if not isinstance(r, dict) or set(r) != keys:
            raise FrameError(f"crs record must have exactly the fields {sorted(keys)}")
        return cls(**r)


# Frame orientation contract (M0-S1, review-2 H). A pinned basis must be the ENU basis of its own origin, recomputed
# independently from the integer origin (geodetic latitude/longitude on WGS 84). Tolerance (DEDUCED): origin
# quantization moves the recomputed axes by <= sqrt(3)*q/2 / 1e5 m ~ 7e-11 rad at the supported minimum distance from
# the polar axis, Bowring adds < 1e-12 rad, libm differences ~1e-16; 1e-9 per component keeps > 10x margin and still
# rejects any reflection, axis swap or rotation above ~1e-9 rad. Supported origins: |h| <= 15 km and at least 100 km
# from the polar axis (|lat| < ~89.1 deg), where longitude (hence E and N) is well conditioned. Polar frames fail closed.
ENU_TOL = 1e-9
ENU_MAX_ABS_H_M = 15_000.0
ENU_MIN_AXIS_DIST_M = 100_000.0


def enu_basis_for_origin(origin_q) -> np.ndarray:
    """Independent ENU reference (rows E, N, U) for an integer ECEF origin. FrameError outside supported origins."""
    x = np.array([float(v) * Q for v in origin_q], dtype=np.float64)
    p = math.hypot(float(x[0]), float(x[1]))
    lat, lon, h = (float(v) for v in ecef_to_geodetic(x))
    if not (abs(h) <= ENU_MAX_ABS_H_M and p >= ENU_MIN_AXIS_DIST_M):
        raise FrameError(f"frame origin unsupported for an ENU frame (h={h:.1f} m, distance from polar axis "
                         f"{p:.0f} m); supported: |h| <= {ENU_MAX_ABS_H_M:.0f} m, >= {ENU_MIN_AXIS_DIST_M:.0f} m")
    phi, lam = math.radians(lat), math.radians(lon)
    sp, cp, sl, cl = math.sin(phi), math.cos(phi), math.sin(lam), math.cos(lam)
    return np.array([(-sl, cl, 0.0), (-sp * cl, -sp * sl, cp), (cp * cl, cp * sl, sp)], dtype=np.float64)


def _check_enu_orientation(origin_q, b: np.ndarray):
    ref = enu_basis_for_origin(origin_q)
    dev = float(np.max(np.abs(b - ref)))
    det = float(np.linalg.det(b))
    if not (dev <= ENU_TOL and det > 0.0):
        raise FrameError(f"basis is not the ENU basis of its origin (max component deviation {dev:.3e}, det {det:+.3f}); "
                         "reflected, swapped or rotated frames are rejected")


@dataclass(frozen=True)
class LocalFrame:
    """Bounded local ENU frame. origin_q: int ECEF quanta. basis_hex: rows E, N, U (ECEF unit vectors) as
    float64 hex strings, pinned so no libm is needed to use the frame."""
    origin_q: tuple
    basis_hex: tuple
    max_extent_mm: int = DEFAULT_MAX_EXTENT_MM
    crs: CRSRecord = field(default_factory=CRSRecord)

    def __post_init__(self):
        if not isinstance(self.origin_q, tuple) or len(self.origin_q) != 3 or \
                not all(type(v) is int for v in self.origin_q):
            raise FrameError("origin_q must be a tuple of 3 Python ints (no floats, no bools, no truncation)")
        if not all(-K_LIMIT < v < K_LIMIT for v in self.origin_q):
            raise PrecisionError("frame origin outside domain")
        if not isinstance(self.basis_hex, tuple) or len(self.basis_hex) != 9 or \
                not all(isinstance(h, str) for h in self.basis_hex):
            raise FrameError("basis_hex must be a tuple of 9 hex strings")
        try:
            b = self.basis
        except ValueError:
            raise FrameError("basis_hex entries must be float.hex() strings") from None
        if not np.all(np.isfinite(b)):
            raise FrameError("basis must be finite")
        err = max(abs(math.fsum(float(b[i, k]) * float(b[j, k]) for k in range(3)) - (1.0 if i == j else 0.0))
                  for i in range(3) for j in range(3))
        if not err <= 1e-15:
            raise FrameError(f"basis not orthonormal (max error {err:.3e})")
        _check_enu_orientation(self.origin_q, b)
        if not isinstance(self.crs, CRSRecord):
            raise FrameError("crs must be a CRSRecord")
        if type(self.max_extent_mm) is not int or not (0 < self.max_extent_mm <= DEFAULT_MAX_EXTENT_MM):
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
        keys = {"schema", "schema_version", "origin_q", "basis_hex", "max_extent_mm", "crs"}
        if not isinstance(r, dict) or set(r) != keys:
            raise FrameError(f"frame record must have exactly the fields {sorted(keys)}")
        r = canon.migrate(r)
        if not isinstance(r["origin_q"], list) or not isinstance(r["basis_hex"], list):
            raise FrameError("origin_q and basis_hex must be lists")
        return cls(origin_q=tuple(r["origin_q"]), basis_hex=tuple(r["basis_hex"]),
                   max_extent_mm=r["max_extent_mm"], crs=CRSRecord.from_record(r["crs"]))

    @property
    def digest(self) -> str:
        return canon.digest_obj(self.to_record())

    def local_to_ecef_q(self, local_m) -> np.ndarray:
        """Local ENU metres (float64) -> int64 ECEF quanta.

        Error budget (DEDUCED; tested against an exact rational oracle in test_m0_fix): the offset per component is
        off = fl(fl(fl(e*b0)+fl(n*b1))+fl(u*b2)), |off - exact| <= g3 * sum|terms| with g3 = 3u/(1-3u), u = 2^-53;
        at |local| <= 8192 m and |b| <= 1 this is <= 3 * 8192 * 3.4e-16 ~ 8.2e-12 m ~ 1.1e-6 q. The result equals the
        exact half-even quantization of origin + exact offset unless that value lies within this bound of a tie,
        where it is one of the two neighbours. Absolute error <= q/2 + 8.2e-12 m per axis."""
        loc = _as_xyz_f64(local_m, "local_to_ecef_q")
        if loc.size and float(np.max(np.abs(loc))) > self.extent_m:
            raise FrameError(f"local coordinate outside frame extent {self.extent_m} m")
        b = self.basis
        e, n, u = loc[:, 0], loc[:, 1], loc[:, 2]
        out = np.empty(loc.shape, dtype=np.int64)
        for c in range(3):
            off = (e * b[0, c] + n * b[1, c]) + u * b[2, c]          # fixed evaluation order, no reductions
            t = off / Q                                               # exact (power of two); |t| < 2^41
            f = np.floor(t)
            frac = t - f                                              # exact for |t| < 2^52
            base = self.origin_q[c] + f.astype(np.int64)              # in range: |origin| < 2^40, |f| < 2^41
            # round-half-even on the ABSOLUTE grid (same tie policy as quantize_ecef), independent of origin parity
            up = (frac > 0.5) | ((frac == 0.5) & (base % 2 != 0))
            out[:, c] = base + up.astype(np.int64)
        _check_domain(out, "local_to_ecef_q")
        return out

    def ecef_q_to_local(self, k) -> np.ndarray:
        """int64 ECEF quanta -> local ENU metres (float64).

        Error budget (DEDUCED; tested): integer difference and scaling by q are exact; each output component has
        |err| <= g3 * sum_c |d_c * b_rc| (bounded relative to the sum of absolute products, not to the result, so
        no uniform ULP-of-result claim under cancellation); <= ~8.2e-12 m at the 8192 m extent. Round trip
        local -> quanta -> local: <= sqrt(3) * q/2 (~6.61 um, quantization, orthonormal basis) + basis defect
        (|B B^T - I| <= 1e-15 enforced, contributes <= ~3e-15 * 8192 * sqrt(3) ~ 4.3e-11 m) + 2 * 8.2e-12 m."""
        k = validate_quanta(k, "ecef_q_to_local")                 # dtype + strict domain before any arithmetic
        if k.ndim != 2 or k.shape[1] != 3:
            raise FrameError(f"ecef_q_to_local: expected shape (n,3), got {k.shape}")
        d = (k - np.asarray(self.origin_q, dtype=np.int64)).astype(np.float64) * Q   # |diff| < 2^41: exact
        b = self.basis
        out = np.empty(d.shape, dtype=np.float64)
        for r in range(3):
            out[:, r] = (d[:, 0] * b[r, 0] + d[:, 1] * b[r, 1]) + d[:, 2] * b[r, 2]
        if out.size and float(np.max(np.abs(out))) > self.extent_m + Q:
            raise FrameError(f"ecef_q_to_local: point outside frame extent {self.extent_m} m")
        return out


# ---- geodetic tooling (uses libm; results must be pinned, never recomputed on the authoritative path) ------------
def geodetic_to_ecef(lat_deg, lon_deg, h_m) -> np.ndarray:
    lat = np.radians(reject_low_precision(lat_deg, "lat").astype(np.float64))
    lon = np.radians(reject_low_precision(lon_deg, "lon").astype(np.float64))
    h = reject_low_precision(h_m, "h").astype(np.float64)
    sl, cl = np.sin(lat), np.cos(lat)
    n = WGS84_A / np.sqrt(1.0 - WGS84_E2 * sl * sl)
    return np.stack([(n + h) * cl * np.cos(lon), (n + h) * cl * np.sin(lon),
                     (n * (1.0 - WGS84_E2) + h) * sl], axis=-1)


def ecef_to_geodetic(xyz) -> np.ndarray:
    """Bowring iteration (fixed 4 rounds). Round trip <= 1e-6 m for |h| < 10 km, incl. poles (tested)."""
    a = reject_low_precision(xyz, "ecef_to_geodetic").astype(np.float64)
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
