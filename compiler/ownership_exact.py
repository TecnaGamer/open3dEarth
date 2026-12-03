"""Exact physical-surface ownership validator: the ONE authoritative ownership gate (ADR-reassessment section 1a).

It judges the shipped integer geometry itself, not a proxy. Validation coordinates V = M (p - o) are an exact integer
re-coordinatization of the int64 ECEF quanta p (o = frame origin, M = round(2^12 * pinned ENU basis), recorded in the
report). |p - o| < 2^31 and |M| <= 2^12 give |V| < 2^45: exact in int64 and float64. A linear injective map preserves
incidence, containment and orientation, so every verdict below holds for the shipped quanta.

Predicates are polynomials in exact integer inputs. Each is evaluated once with a float64 filter that carries a
rigorous absolute error bound (class FE); every sign the filter cannot certify is re-evaluated with Python integers
(exact, numpy object arrays) from the same expression code. There is no area, width, percentage, sample count or
degeneracy floor. The only parameters are the declared semantic policy (Policy): coincidence distance T, flat/steep
angle theta_F, near-parallel angle alpha, and the facing rule for back-to-back contact.

Rule, per pair of claims with different owners (pointwise, complete; no sampling):
  * triangle classes: F (flat-ish) iff cos^2(theta_F) |N|^2 <= N_up^2 exactly, else S (steep).
  * F x F: exact open-interior overlap of the projections along V's up axis (separating-axis test with exact
    orientation signs). On each positive-area overlap piece dz = z_a - z_b is affine, so its range is decided exactly
    at the piece's vertices (rational, signs only). A piece whose range meets [-T, T] or changes sign is a conflict
    (DOUBLE_OWNERSHIP: coincident or crossing); otherwise it is stacked with a sign. All pieces of one owner pair must
    share one sign (INCONSISTENT_STACK_ORDER otherwise: no area discount).
  * S x S and S x F: exact near-parallel test (alpha), then the same piece test along the axis (x or y) dominant in
    the facing-corrected normal sum. A coincident piece of same-facing triangles is DOUBLE_OWNERSHIP; opposite-facing
    is back-to-back contact (allowed by the default facing policy, counted). Transversal pairs are line contact and
    not an ownership question (steep interpenetration is a declared residual).
  * declared crossings: EVERY stacked piece of the pair must be in the declared order with dz >= clearance, exactly.
  * coverage obligations are NOT checked in M1 (report field coverage = NOT_CHECKED).
Candidate generation (STRtree over exact bounding boxes) is conservative and never decides a verdict; brute force
gives the identical verdict (tested).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction

import numpy as np
import shapely

from .coordinates import Q_EXP

VALIDATOR_VERSION = "ownership-exact@2"      # @2 (M1-fix): exact mixed-phase exclusion, certified report extrema,
                                               # input domain checks. Caches key on validator_digest(), not this.
MATRIX_SHIFT = 12                  # M = round(2^12 * basis): up axis within ~2^-12 rad of ENU up
V_PER_METRE_LOG2 = MATRIX_SHIFT - Q_EXP          # 1 m ~ 2^29 V units along each axis (|M row| = 2^12 (1 +- 2^-12))
D_LIMIT = 2 ** 31                  # |p - o| per component, in quanta (frame extent 8.192 km = 2^30 q)
_U = math.ldexp(1, -53)            # unit roundoff of binary64 (written without a float literal)
_CHUNK = 200_000
_EXACT_FALLBACK = True             # test hook ONLY (mutation test): False trusts undecided float signs
MAX_POLICY_MM = 1_000_000          # domain of T and declared clearances (1 km): keeps every offset |dz - c| < 2^53
MAX_RATIO_DEN = 2 ** 24            # domain of policy ratio denominators: every lifted constant < 2^53
_INT63 = 2 ** 62                   # positions and origin must satisfy |x| < 2^62 before any int64 subtraction
_REPORT_ERR_V = 2 ** 14            # reported approximations are recomputed exactly when their bound exceeds ~30 um


def validator_digest() -> str:
    """Implementation identity of the gate (sha256 of this module's source). Ownership caches key on this, so a gate
    repair invalidates a cached verdict even if VALIDATOR_VERSION is not bumped (M1-R07)."""
    import hashlib
    from pathlib import Path
    return "sha256:" + hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def implementation_identity() -> dict:
    """Everything that implements a verdict: version label, module source digest and the runtime libraries the gate
    calls (numpy arithmetic; shapely/GEOS STRtree candidate generation). Part of every ownership action key."""
    return {"validator": VALIDATOR_VERSION, "code": validator_digest(), "numpy": np.__version__,
            "shapely": shapely.__version__, "geos": shapely.geos_version_string}


@dataclass(frozen=True)
class Policy:
    """Declared semantic policy (ADR-reassessment section 1a; defaults recorded there as reversible decisions)."""
    coincide_mm: int = 50                 # T: surfaces closer than this along the comparison axis are one surface
    theta_f_cos2: tuple = (1, 4)          # cos^2(theta_F) = 1/4 -> theta_F = 60 deg from up
    alpha_sin2: tuple = (1, 1024)         # sin^2(alpha) = 1/1024 -> alpha = asin(1/32) ~ 1.79 deg
    back_to_back: str = "ALLOWED"         # opposite-facing coincident steep pairs: ALLOWED (counted) or ERROR

    def __post_init__(self):
        if type(self.coincide_mm) is not int or not 0 <= self.coincide_mm <= MAX_POLICY_MM:
            raise ValueError(f"coincide_mm must be an int in [0, {MAX_POLICY_MM}]")
        for name in ("theta_f_cos2", "alpha_sin2"):
            n, d = getattr(self, name)
            if not (type(n) is int and type(d) is int and 0 < n < d <= MAX_RATIO_DEN):
                raise ValueError(f"{name} must be (num, den) ints with 0 < num < den <= 2^24")
        if self.back_to_back not in ("ALLOWED", "ERROR"):
            raise ValueError("back_to_back must be ALLOWED or ERROR")

    @property
    def t_v(self) -> int:
        return mm_to_v(self.coincide_mm)

    def to_record(self) -> dict:
        return {"coincide_mm": self.coincide_mm, "coincide_v": self.t_v, "theta_f_cos2": list(self.theta_f_cos2),
                "alpha_sin2": list(self.alpha_sin2), "back_to_back": self.back_to_back,
                "v_per_metre": 2 ** V_PER_METRE_LOG2}


DEFAULT_POLICY = Policy()


def mm_to_v(mm: int) -> int:
    """Integer millimetres -> V units (round half up; exact integer arithmetic)."""
    return (mm * 2 ** V_PER_METRE_LOG2 + 500) // 1000


def v_to_mm(v) -> int:
    """Approximate V -> mm, for REPORTING only (never used in a decision)."""
    return int(round(float(v) * 1000 / 2 ** V_PER_METRE_LOG2))


@dataclass(frozen=True)
class Claim:
    owner: str                 # feature ID
    feature_class: str
    positions_q: np.ndarray    # (n,3) int64 ECEF quanta (the shipped geometry)
    triangles: np.ndarray      # (m,3) int vertex indices


@dataclass(frozen=True)
class Crossing:
    over: str
    under: str
    min_clearance_mm: int
    relation_id: str


class OwnershipError(ValueError):
    def __init__(self, report):
        self.report = report
        codes = sorted({e["code"] for e in report["errors"]})
        super().__init__("ownership validation failed: " + ", ".join(codes))


# ---- number systems: float filter with rigorous error bound, and exact Python integers ---------------------------------
class FE:
    """float64 value array with a rigorous absolute error bound. Inputs are exact integers (|x| < 2^53)."""
    __slots__ = ("v", "e")

    def __init__(self, v, e):
        self.v, self.e = v, e

    def __add__(self, o):
        v = self.v + o.v
        return FE(v, (self.e + o.e + 2 * _U * np.abs(v)) * (1 + 4 * _U))

    def __sub__(self, o):
        v = self.v - o.v
        return FE(v, (self.e + o.e + 2 * _U * np.abs(v)) * (1 + 4 * _U))

    def __mul__(self, o):
        v = self.v * o.v
        return FE(v, (np.abs(self.v) * o.e + np.abs(o.v) * self.e + self.e * o.e + 2 * _U * np.abs(v)) * (1 + 8 * _U))

    def __neg__(self):
        return FE(-self.v, self.e)


class _FloatNS:
    exact = False

    @staticmethod
    def lift(a):
        return FE(np.asarray(a, np.int64).astype(np.float64), np.zeros(np.shape(a)))

    @staticmethod
    def sign(x):
        """(sign int8, decided bool). A sign is certified iff |v| > err, or err == 0 (value exact)."""
        dec = (np.abs(x.v) > x.e) | (x.e == 0)
        return np.sign(x.v).astype(np.int8), dec


class _ExactNS:
    exact = True

    @staticmethod
    def lift(a):
        return np.asarray(a, np.int64).astype(object)

    @staticmethod
    def sign(x):
        x = np.asarray(x, dtype=object)
        s = np.fromiter(((v > 0) - (v < 0) for v in x.ravel()), dtype=np.int8, count=x.size).reshape(x.shape)
        return s, np.ones(x.shape, bool)


F_NS, X_NS = _FloatNS(), _ExactNS()


def _filtered(fn, n, *arrays, stats=None, key=None):
    """Evaluate fn(ns, *arrays) -> list of expressions; return exact int8 signs (k, n). Rows with any uncertified
    sign are re-evaluated exactly (Python ints) from the same expression code."""
    exprs = fn(F_NS, *arrays)
    out = np.empty((len(exprs), n), np.int8)
    und = np.zeros(n, bool)
    for i, x in enumerate(exprs):
        s, d = F_NS.sign(x)
        out[i] = s
        und |= ~d
    rows = np.flatnonzero(und)
    if len(rows) and _EXACT_FALLBACK:
        ex = fn(X_NS, *[a[rows] for a in arrays])
        for i, x in enumerate(ex):
            out[i, rows] = X_NS.sign(x)[0]
    if stats is not None:
        stats[key] = stats.get(key, 0) + int(len(rows))
    return out


# ---- geometry expressions (written once, evaluated in either number system) ---------------------------------------------
def _orient(ns, P, Q, R):
    """2D orientation of (P,Q,R) on columns 0,1 (u,w): > 0 counter-clockwise."""
    L = ns.lift
    return L(Q[:, 0] - P[:, 0]) * L(R[:, 1] - P[:, 1]) - L(Q[:, 1] - P[:, 1]) * L(R[:, 0] - P[:, 0])


def _normal(ns, T):
    """Normal (N_u, N_w, N_h) of triangles T (n,3,3) in a right-handed (u,w,h) axis order."""
    L = ns.lift
    d1, d2 = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
    a = [L(d1[:, i]) for i in range(3)]
    b = [L(d2[:, i]) for i in range(3)]
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def _expr_nonzero(ns, T):
    return list(_normal(ns, T))


def _expr_flat(ns, T, num, den):
    """den * N_h^2 - num * |N|^2 (>= 0: flat-ish)."""
    nu, nw, nh = _normal(ns, T)
    L = ns.lift
    return [L(den) * (nh * nh) - L(num) * (nu * nu + nw * nw + nh * nh)]


def _expr_pair_steep(ns, A, B, num, den):
    """[den|Na|^2|Nb|^2 - num*den... ] -> near-parallel discriminant, facing dot, |Ns_x|^2-|Ns_y|^2 for both facings."""
    L = ns.lift
    a, b = _normal(ns, A), _normal(ns, B)
    cx = a[1] * b[2] - a[2] * b[1]
    cy = a[2] * b[0] - a[0] * b[2]
    cz = a[0] * b[1] - a[1] * b[0]
    na = a[0] * a[0] + a[1] * a[1] + a[2] * a[2]
    nb = b[0] * b[0] + b[1] * b[1] + b[2] * b[2]
    par = L(num) * (na * nb) - L(den) * (cx * cx + cy * cy + cz * cz)     # >= 0: angle <= alpha
    dot = a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
    sx, sy = a[0] + b[0], a[1] + b[1]
    dx, dy = a[0] - b[0], a[1] - b[1]
    return [par, dot, sx * sx - sy * sy, dx * dx - dy * dy]


def _const(ns, n, c):
    return ns.lift(np.full(n, c, np.int64))


def _expr_orients(ns, A, B):
    """oA[i][j] = orient(A_i, A_i+1, B_j); oB[i][j] = orient(B_i, B_i+1, A_j) (18 expressions, row-major)."""
    out = []
    for X, Y in ((A, B), (B, A)):
        for i in range(3):
            for j in range(3):
                out.append(_orient(ns, X[:, i], X[:, (i + 1) % 3], Y[:, j]))
    return out


def _expr_heights(ns, A, B, c):
    """Signs of f - c at all candidate vertices of the overlap piece, f = h_A - h_B (both triangles CCW in (u,w)):
    3 vertices of A (EA_j), 3 vertices of B (EB_j), 9 edge-edge points (p1*EA_i+1 - p2*EA_i), plus the 18 orients."""
    L = ns.lift
    n = len(A)
    nAu, nAw, nAk = _normal(ns, A)
    nBu, nBw, nBk = _normal(ns, B)
    EA = [L(A[:, j, 2] - B[:, 0, 2] - c) * nBk + nBu * L(A[:, j, 0] - B[:, 0, 0]) + nBw * L(A[:, j, 1] - B[:, 0, 1])
          for j in range(3)]
    EB = [L(A[:, 0, 2] - B[:, j, 2] - c) * nAk - nAu * L(B[:, j, 0] - A[:, 0, 0]) - nAw * L(B[:, j, 1] - A[:, 0, 1])
          for j in range(3)]
    oB = [[_orient(ns, B[:, k], B[:, (k + 1) % 3], A[:, i]) for i in range(3)] for k in range(3)]
    X = []
    for i in range(3):
        for k in range(3):
            p1, p2 = oB[k][i], oB[k][(i + 1) % 3]
            X.append(p1 * EA[(i + 1) % 3] - p2 * EA[i])
    del n
    return EA + EB + X


def _approx_heights(A, B, valid=None):
    """Approximations of f at the 15 candidates (REPORTING only; never decide). Each value is a float quotient with a
    rigorous error bound from the FE filter; rows where a valid candidate's bound exceeds _REPORT_ERR_V (ill-conditioned
    denominators, M1-R08) are recomputed from exact Python-int numerators and denominators."""
    n = len(A)
    z = np.zeros(n, np.int64)
    nA, nB = _normal(F_NS, A), _normal(F_NS, B)
    H = _expr_heights(F_NS, A, B, z)
    nums, dens = [], []
    for j in range(3):
        nums.append(H[j])
        dens.append(nB[2])
    for j in range(3):
        nums.append(H[3 + j])
        dens.append(nA[2])
    for i in range(3):
        for k in range(3):
            p1 = _orient(F_NS, B[:, k], B[:, (k + 1) % 3], A[:, i])
            p2 = _orient(F_NS, B[:, k], B[:, (k + 1) % 3], A[:, (i + 1) % 3])
            nums.append(H[6 + 3 * i + k])
            dens.append((p1 - p2) * nB[2])
    out = np.zeros((15, n))
    bad = np.zeros(n, bool)
    if valid is None:
        valid = np.ones((15, n), bool)
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        for r, (nu, de) in enumerate(zip(nums, dens)):
            ok = np.abs(de.v) > 2 * de.e
            q = np.where(ok, nu.v / np.where(de.v != 0, de.v, 1), 0)
            err = np.where(ok, (nu.e + np.abs(q) * de.e) / np.where(ok, np.abs(de.v) - de.e, 1), np.inf)
            out[r] = q
            bad |= valid[r] & ~(err <= _REPORT_ERR_V)
    rows = np.flatnonzero(bad)
    if len(rows):
        Ar, Br = A[rows], B[rows]
        zr = np.zeros(len(rows), np.int64)
        nAx, nBx = _normal(X_NS, Ar), _normal(X_NS, Br)
        Hx = _expr_heights(X_NS, Ar, Br, zr)
        dx = [nBx[2]] * 3 + [nAx[2]] * 3
        for i in range(3):
            for k in range(3):
                p1 = _orient(X_NS, Br[:, k], Br[:, (k + 1) % 3], Ar[:, i])
                p2 = _orient(X_NS, Br[:, k], Br[:, (k + 1) % 3], Ar[:, (i + 1) % 3])
                dx.append((p1 - p2) * nBx[2])
        for r in range(15):
            for m, row in enumerate(rows):
                d = int(dx[r][m])
                out[r, row] = float(Fraction(int(Hx[r][m]), d)) if d else 0
    return out


# ---- the piece machinery ------------------------------------------------------------------------------------------------
def _ccw(T, stats, key):
    """Orient triangles CCW in (u,w). Returns (T', ok) where ok is False for zero projected area (exact)."""
    s = _filtered(lambda ns, T: [_orient(ns, T[:, 0], T[:, 1], T[:, 2])], len(T), T, stats=stats, key=key)[0]
    T = T.copy()
    neg = s < 0
    T[neg] = T[neg][:, [0, 2, 1]]
    return T, s != 0


def _overlap(A, B, stats):
    """Exact positive-area overlap of CCW triangles in (u,w): separating-axis test on exact orientation signs.
    Returns (overlap mask, orient signs (18, n))."""
    o = _filtered(_expr_orients, len(A), A, B, stats=stats, key="orient_fallbacks")
    oA, oB = o[:9].reshape(3, 3, -1), o[9:].reshape(3, 3, -1)
    sep = np.zeros(len(A), bool)
    for i in range(3):
        sep |= oA[i].max(axis=0) <= 0
        sep |= oB[i].max(axis=0) <= 0
    return ~sep, o


def _validity(o):
    """Candidate validity (15, n) from the exact orient signs: A_j in closed B, B_j in closed A, crossing edges."""
    oA, oB = o[:9].reshape(3, 3, -1), o[9:].reshape(3, 3, -1)
    va = [np.all(oB[:, j, :] >= 0, axis=0) for j in range(3)]     # A_j vs every edge of B
    vb = [np.all(oA[:, j, :] >= 0, axis=0) for j in range(3)]
    vx = []
    for i in range(3):
        for k in range(3):
            p1, p2 = oB[k][i].astype(np.int16), oB[k][(i + 1) % 3].astype(np.int16)
            q1, q2 = oA[i][k].astype(np.int16), oA[i][(k + 1) % 3].astype(np.int16)
            vx.append((p1 * p2 <= 0) & (q1 * q2 <= 0) & ~((p1 == 0) & (p2 == 0)))
    return np.stack(va + vb + vx)


def _piece_signs(A, B, o, c, stats):
    """sign(f - c) at the 15 candidates (exact), already corrected for the edge-point denominator sign."""
    valid = _validity(o)
    exprs = _expr_heights(F_NS, A, B, np.full(len(A), c, np.int64))
    s = np.empty((15, len(A)), np.int8)
    und = np.zeros(len(A), bool)
    for i, x in enumerate(exprs):
        si, d = F_NS.sign(x)
        s[i] = si
        und |= ~d & valid[i]
    rows = np.flatnonzero(und)
    if len(rows) and _EXACT_FALLBACK:
        ex = _expr_heights(X_NS, A[rows], B[rows], np.full(len(rows), c, np.int64))
        for i, x in enumerate(ex):
            s[i, rows] = X_NS.sign(x)[0]
    stats["height_fallbacks"] = stats.get("height_fallbacks", 0) + int(len(rows))
    oB = o[9:].reshape(3, 3, -1)
    for i in range(3):
        for k in range(3):
            p1, p2 = oB[k][i], oB[k][(i + 1) % 3]
            den = np.where(p1 != 0, p1, -p2)                   # sign(p1 - p2) when p1 * p2 <= 0, not both zero
            s[6 + 3 * i + k] = s[6 + 3 * i + k] * den
    return s, valid


def _classify(A, B, t_v, stats):
    """For CCW (u,w,h) triangle pairs: overlap mask and per-pair class: 0 none, 1 conflict, 2 up (A above B by > T
    everywhere), 3 down. Also approximate min/max f (V units) for reporting."""
    n = len(A)
    cls = np.zeros(n, np.int8)
    lo = np.zeros(n)
    hi = np.zeros(n)
    ov, o = _overlap(A, B, stats)
    idx = np.flatnonzero(ov)
    if not len(idx):
        return cls, lo, hi, idx, o
    A2, B2, o2 = A[idx], B[idx], o[:, idx]
    s_hi, valid = _piece_signs(A2, B2, o2, t_v, stats)        # sign(f - T)
    s_lo, _ = _piece_signs(A2, B2, o2, -t_v, stats)           # sign(f + T)
    up = ~np.any(valid & (s_hi <= 0), axis=0)                 # f > T at every candidate
    down = ~np.any(valid & (s_lo >= 0), axis=0)               # f < -T at every candidate
    c = np.where(up, 2, np.where(down, 3, 1)).astype(np.int8)
    cls[idx] = c
    f = _approx_heights(A2, B2, valid)
    fv = np.where(valid, f, np.nan)
    lo[idx] = np.nanmin(fv, axis=0)
    hi[idx] = np.nanmax(fv, axis=0)
    return cls, lo, hi, idx, o


_PERM = {2: (0, 1, 2), 0: (1, 2, 0), 1: (2, 0, 1)}            # (u, w, h) for projection axis h (right-handed)


# ---- claims ---------------------------------------------------------------------------------------------------------------
def frame_matrix(frame) -> np.ndarray:
    """M = round(2^12 * basis): exact (power-of-two scaling, round-half-even of exact products)."""
    return np.rint(frame.basis * float(2 ** MATRIX_SHIFT)).astype(np.int64)


def _claim_problems(c, origin) -> list:
    p, t = c.positions_q, c.triangles
    if not isinstance(p, np.ndarray) or p.dtype != np.int64 or p.ndim != 2 or p.shape[1:] != (3,):
        return [f"positions_q must be (n,3) int64, got {getattr(p, 'shape', None)} {getattr(p, 'dtype', None)}"]
    if not isinstance(t, np.ndarray) or t.dtype.kind not in "iu" or t.ndim != 2 or t.shape[1:] != (3,):
        return [f"triangles must be (m,3) integer, got {getattr(t, 'shape', None)} {getattr(t, 'dtype', None)}"]
    if len(t) == 0:
        return ["empty claim (no triangles)"]
    if not bool(np.all((t >= 0) & (t < len(p)))):
        return ["triangle index out of range"]
    if len(p) and not (-_INT63 < int(p.min()) and int(p.max()) < _INT63):
        return ["position outside the validated domain |p| < 2^62 q (checked before int64 subtraction)"]
    d = p - origin                                             # exact: |p|, |o| < 2^62
    if len(d) and not (-D_LIMIT < int(d.min()) and int(d.max()) < D_LIMIT):
        return ["position outside the validated domain |p - o| < 2^31 q"]
    return []


def _to_v(c, origin, M) -> np.ndarray:
    d = c.positions_q - origin                                 # |d| < 2^31, exact
    V = d @ M.T                                                # |V| < 3 * 2^31 * 2^12 < 2^45: exact in int64
    return V[np.asarray(c.triangles, np.int64)]                # (m,3,3)


# ---- candidates (conservative; never decide) -----------------------------------------------------------------------------
def _box_pairs(lo, hi, owner, brute=False):
    """Index pairs (i<j by owner) of boxes that intersect (closed) and belong to different owners."""
    n = len(lo)
    if n < 2:
        return np.zeros((0, 2), np.int64)
    if brute:
        i, j = np.triu_indices(n, 1)
        keep = (owner[i] != owner[j]) & np.all(lo[i] <= hi[j], axis=1) & np.all(lo[j] <= hi[i], axis=1)
        i, j = i[keep], j[keep]
    else:
        boxes = shapely.box(lo[:, 0], lo[:, 1], hi[:, 0], hi[:, 1])
        tree = shapely.STRtree(boxes)
        ii, jj = [], []
        for k0 in range(0, n, _CHUNK):
            a, b = tree.query(boxes[k0:k0 + _CHUNK], predicate="intersects")
            a = a + k0
            m = (a < b) & (owner[a] != owner[b])
            ii.append(a[m])
            jj.append(b[m])
        i, j = np.concatenate(ii), np.concatenate(jj)
        if lo.shape[1] > 2:                                    # third dimension: plain interval test
            keep = (lo[i, 2] <= hi[j, 2]) & (lo[j, 2] <= hi[i, 2])
            i, j = i[keep], j[keep]
    swap = owner[i] > owner[j]
    i, j = np.where(swap, j, i), np.where(swap, i, j)
    pairs = np.stack([i, j], axis=1).astype(np.int64)
    o = np.lexsort((pairs[:, 1], pairs[:, 0]))
    return pairs[o]


# ---- mixed (S x S, S x F) broad phase: exact, conservative exclusion ------------------------------------------------------
def _expr_tilt_exclusion(ns, T, D, Rn, P1, P2):
    """Both > 0 iff cos^2(tilt) > cos^2(theta_F - alpha) exactly, where cos(theta_F - alpha) = c_t c_a + s_t s_a:
    X = D N_h^2 - Rn |N|^2 > 0 and X^2 - P1 P2 |N|^4 > 0 (D = den_f den_a, Rn = num_f (den_a - num_a) +
    (den_f - num_f) num_a, P1 P2 = 4 num_f (den_f - num_f) num_a (den_a - num_a))."""
    L = ns.lift
    nu, nw, nh = _normal(ns, T)
    n2 = nu * nu + nw * nw + nh * nh
    X = L(D) * (nh * nh) - L(Rn) * n2
    return [X, X * X - L(P1) * (L(P2) * (n2 * n2))]


def mixed_phase_mask(T, flat, policy, stats):
    """Triangles that take part in the S x S / S x F phase: every steep triangle, and every flat triangle that is NOT
    certified (exact integer predicate, float filter + exact fallback) to have tilt < theta_F - alpha. The angle
    between normal lines is a metric, so such a flat triangle is more than alpha from every steep triangle (tilt >
    theta_F) and the near-parallel predicate is false for all its mixed pairs: the exclusion never changes a verdict
    (M1-R01: the former float-tilt prefilter did)."""
    (nf, df), (na, da) = policy.theta_f_cos2, policy.alpha_sin2
    keep = np.ones(len(T), bool)
    if nf * da >= (da - na) * df or not len(T):                # theta_F <= alpha: nothing can be excluded
        return keep
    D, Rn = df * da, nf * (da - na) + (df - nf) * na
    P1, P2 = nf * (df - nf), 4 * na * (da - na)
    fi = np.flatnonzero(flat)
    s = _filtered(lambda ns, T: _expr_tilt_exclusion(ns, T, D, Rn, P1, P2), len(fi), T[fi], stats=stats,
                  key="tilt_fallbacks")
    keep[fi[(s[0] > 0) & (s[1] > 0)]] = False
    return keep


# ---- validate -------------------------------------------------------------------------------------------------------------
def validate(claims: list, crossings: list, frame, policy: Policy = DEFAULT_POLICY, _brute: bool = False) -> dict:
    """Return a canonical (ints/strings only) ownership report; status 'OK' or 'ERROR'."""
    claims = sorted(claims, key=lambda c: c.owner)
    origin = np.asarray(frame.origin_q, np.int64)
    if not bool(np.all(np.abs(origin) < _INT63)):
        raise ValueError("frame origin outside |o| < 2^62 q")
    M = frame_matrix(frame)
    stats: dict = {}
    errors, valid = [], []
    owners = [c.owner for c in claims]
    if len(set(owners)) != len(owners):
        errors.append({"code": "DUPLICATE_CLAIM_RECORD", "owners": sorted({o for o in owners if owners.count(o) > 1})})
    tris, own = [], []
    for c in claims:
        pr = _claim_problems(c, origin)
        if not pr:
            T = _to_v(c, origin, M)
            nz = _filtered(_expr_nonzero, len(T), T, stats=stats, key="degenerate_fallbacks")
            bad = int(np.all(nz == 0, axis=0).sum())
            if bad:
                pr = [f"{bad} exactly degenerate triangle(s) (zero normal in the shipped quanta)"]
        if pr:
            errors.append({"code": "INVALID_CLAIM", "owner": c.owner, "class": c.feature_class, "problems": pr})
            continue
        valid.append(c)
        tris.append(T)
        own.append(np.full(len(T), len(valid) - 1, np.int64))
    cls_of = [c.feature_class for c in valid]
    name_of = [c.owner for c in valid]
    T_all = np.concatenate(tris) if tris else np.zeros((0, 3, 3), np.int64)
    owner = np.concatenate(own) if own else np.zeros(0, np.int64)
    t_v = policy.t_v
    num_f, den_f = policy.theta_f_cos2
    flat = _filtered(lambda ns, T: _expr_flat(ns, T, num_f, den_f), len(T_all), T_all, stats=stats,
                     key="class_fallbacks")[0] >= 0 if len(T_all) else np.zeros(0, bool)
    stats["triangles"] = int(len(T_all))
    stats["steep_triangles"] = int((~flat).sum())

    # ---- F x F: projection along up (V axis 2) -------------------------------------------------------------------
    pieces = {}                                                # (ia, ib) -> [n_conflict, n_up, n_down, lo, hi, ...]
    fi = np.flatnonzero(flat)
    TF = T_all[fi]
    lo2, hi2 = TF[:, :, :2].min(axis=1).astype(np.float64), TF[:, :, :2].max(axis=1).astype(np.float64)
    pairs = _box_pairs(lo2, hi2, owner[fi], brute=_brute)
    stats["flat_candidates"] = int(len(pairs))
    rel_pieces = {}                                            # (ia, ib) -> list of (A, B) arrays for clearance checks
    want = {tuple(sorted((x.over, x.under))) for x in crossings}
    TFc, okF = _ccw(TF, stats, "class_fallbacks") if len(TF) else (TF, np.zeros(0, bool))
    for k0 in range(0, len(pairs), _CHUNK):
        pr = pairs[k0:k0 + _CHUNK]
        pr = pr[okF[pr[:, 0]] & okF[pr[:, 1]]]
        A, B = TFc[pr[:, 0]], TFc[pr[:, 1]]
        cls, lo, hi, idx, _ = _classify(A, B, t_v, stats)
        for k in idx:
            ia, ib = int(owner[fi[pr[k, 0]]]), int(owner[fi[pr[k, 1]]])
            rec = pieces.setdefault((ia, ib), {"c": 0, "u": 0, "d": 0, "lo": math.inf, "hi": -math.inf,
                                               "up_sep": math.inf, "down_sep": math.inf, "abs": math.inf})
            kc = int(cls[k])
            rec["c" if kc == 1 else "u" if kc == 2 else "d"] += 1
            rec["lo"], rec["hi"] = min(rec["lo"], lo[k]), max(rec["hi"], hi[k])
            if kc == 2:
                rec["up_sep"] = min(rec["up_sep"], lo[k])
            elif kc == 3:
                rec["down_sep"] = min(rec["down_sep"], -hi[k])
            else:
                rec["abs"] = min(rec["abs"], 0 if lo[k] <= 0 <= hi[k] else min(abs(lo[k]), abs(hi[k])))
            if (name_of[ia], name_of[ib]) in want:
                rel_pieces.setdefault((ia, ib), []).append((A[k], B[k]))
    stats["flat_pieces"] = int(sum(r["c"] + r["u"] + r["d"] for r in pieces.values()))

    # ---- S x S and S x F: near-parallel coincidence along the dominant horizontal axis ----------------------------------
    num_a, den_a = policy.alpha_sin2
    # conservative candidate set (exact; brute force = every triangle, the all-pairs reference)
    near = np.ones(len(T_all), bool) if _brute else mixed_phase_mask(T_all, flat, policy, stats)
    stats["mixed_phase_triangles"] = int(near.sum())
    si = np.flatnonzero(near)
    TS = T_all[si]
    lo3, hi3 = TS.min(axis=1).astype(np.float64) - t_v, TS.max(axis=1).astype(np.float64) + t_v
    sp = _box_pairs(lo3, hi3, owner[si], brute=_brute)
    sp = sp[~(flat[si[sp[:, 0]]] & flat[si[sp[:, 1]]])] if len(sp) else sp      # F x F pairs: flat path only
    stats["steep_candidates"] = int(len(sp))
    steep_conf, b2b = {}, {}
    for k0 in range(0, len(sp), _CHUNK):
        pr = sp[k0:k0 + _CHUNK]
        A0, B0 = TS[pr[:, 0]], TS[pr[:, 1]]
        g = _filtered(lambda ns, A, B: _expr_pair_steep(ns, A, B, num_a, den_a), len(pr), A0, B0, stats=stats,
                      key="steep_fallbacks")
        par, dot = g[0] >= 0, g[1]
        par &= dot != 0
        axis_x = np.where(dot > 0, g[2] >= 0, g[3] >= 0)          # |Ns_x| >= |Ns_y| -> project along x
        for ax in (0, 1):
            m = np.flatnonzero(par & (axis_x if ax == 0 else ~axis_x))
            if not len(m):
                continue
            perm = list(_PERM[ax])
            A, okA = _ccw(A0[m][:, :, perm], stats, "steep_fallbacks")
            B, okB = _ccw(B0[m][:, :, perm], stats, "steep_fallbacks")
            ok = okA & okB
            cls, lo, hi, idx, _ = _classify(A[ok], B[ok], t_v, stats)
            mm = m[ok]
            for k in idx:
                if cls[k] != 1:
                    continue
                ia, ib = int(owner[si[pr[mm[k], 0]]]), int(owner[si[pr[mm[k], 1]]])
                tgt = steep_conf if dot[mm[k]] > 0 else b2b
                tgt[(ia, ib)] = tgt.get((ia, ib), 0) + 1

    # ---- verdicts ----------------------------------------------------------------------------------------------------
    for (ia, ib), n in sorted(steep_conf.items()):
        errors.append({"code": "DOUBLE_OWNERSHIP", "owners": [name_of[ia], name_of[ib]],
                       "classes": [cls_of[ia], cls_of[ib]], "geometry": "steep", "pieces": n})
    if policy.back_to_back == "ERROR":
        for (ia, ib), n in sorted(b2b.items()):
            errors.append({"code": "BACK_TO_BACK_CONTACT", "owners": [name_of[ia], name_of[ib]],
                           "classes": [cls_of[ia], cls_of[ib]], "pieces": n})
    stacked, verdict = [], {}
    for (ia, ib), r in sorted(pieces.items()):
        a, b = name_of[ia], name_of[ib]
        if r["c"]:
            verdict[(a, b)] = "conflict"
            errors.append({"code": "DOUBLE_OWNERSHIP", "owners": [a, b], "classes": [cls_of[ia], cls_of[ib]],
                           "geometry": "flat", "pieces": r["c"], "min_abs_dz_mm_approx": v_to_mm(r["abs"])})
        elif r["u"] and r["d"]:
            verdict[(a, b)] = "mixed"
            errors.append({"code": "INCONSISTENT_STACK_ORDER", "owners": [a, b], "classes": [cls_of[ia], cls_of[ib]],
                           "up_pieces": r["u"], "down_pieces": r["d"]})
        else:
            up = bool(r["u"])
            verdict[(a, b)] = "up" if up else "down"
            upper, lower = (ia, ib) if up else (ib, ia)
            stacked.append({"upper": name_of[upper], "lower": name_of[lower], "classes": [cls_of[upper], cls_of[lower]],
                            "pieces": r["u"] + r["d"],
                            "min_separation_mm_approx": v_to_mm(r["up_sep"] if up else r["down_sep"])})
    idx_of = {nm: i for i, nm in enumerate(name_of)}
    declared = set()
    bad_x = [x for x in crossings if type(x.min_clearance_mm) is not int or
             not 0 <= x.min_clearance_mm <= MAX_POLICY_MM]
    for x in sorted(bad_x, key=lambda x: str(x.relation_id)):
        errors.append({"code": "INVALID_CROSSING", "relation": x.relation_id,
                       "problem": f"min_clearance_mm must be an int in [0, {MAX_POLICY_MM}]"})
    for x in sorted((x for x in crossings if x not in bad_x), key=lambda x: x.relation_id):
        key = tuple(sorted((x.over, x.under)))
        declared.add(key)
        v = verdict.get(key)
        if v is None:
            errors.append({"code": "CROSSING_WITHOUT_OVERLAP", "relation": x.relation_id})
            continue
        over_is_a = key[0] == x.over
        if v in ("conflict", "mixed") or (v == "up") != over_is_a:
            errors.append({"code": "COLLAPSED_STACKED_CROSSING", "relation": x.relation_id, "over": x.over,
                           "under": x.under, "verdict": v})
            continue
        ia, ib = idx_of[key[0]], idx_of[key[1]]
        AB = rel_pieces[(ia, ib)]
        A = np.stack([p[0] for p in AB])
        B = np.stack([p[1] for p in AB])
        if not over_is_a:                                       # make f = h_over - h_under
            A, B = B, A
        _, o = _overlap(A, B, stats)
        cv = mm_to_v(x.min_clearance_mm)
        s, valid = _piece_signs(A, B, o, cv, stats)             # sign(f - C)
        bad = np.any(valid & (s < 0), axis=0)
        if bad.any():
            f = np.where(valid, _approx_heights(A, B, valid), np.nan)
            errors.append({"code": "CLEARANCE_VIOLATION", "relation": x.relation_id, "over": x.over, "under": x.under,
                           "pieces_below_clearance": int(bad.sum()), "required_mm": x.min_clearance_mm,
                           "min_separation_mm_approx": v_to_mm(np.nanmin(f))})
    for s in stacked:
        s["declared_crossing"] = tuple(sorted((s["upper"], s["lower"]))) in declared
        s["order"] = "DECLARED_CERTIFIED" if s["declared_crossing"] else "OBSERVED_NOT_CERTIFIED"
    stats["back_to_back_pairs"] = len(b2b)
    stats["back_to_back_pieces"] = int(sum(b2b.values()))
    return {"schema": "o3e.ownership_report", "schema_version": 2, "validator": VALIDATOR_VERSION,
            "policy": policy.to_record(), "matrix": M.tolist(), "coverage": "NOT_CHECKED",
            "owners": sorted(set(owners)), "stacked": stacked, "stats": dict(sorted(stats.items())),
            "errors": errors, "status": "ERROR" if errors else "OK"}


# ---- exact projected overlap area (test oracle interface; not used by validate) ---------------------------------------------
def _clip_exact(subject, clipper):
    out = list(subject)
    for i in range(3):
        a, b = clipper[i], clipper[(i + 1) % 3]
        inp, out = out, []
        if not inp:
            break

        def side(p):
            return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
        for j in range(len(inp)):
            p, q = inp[j], inp[(j + 1) % len(inp)]
            sp_, sq = side(p), side(q)
            if sp_ >= 0:
                out.append(p)
            if (sp_ > 0 and sq < 0) or (sp_ < 0 and sq > 0):
                t = Fraction(sp_) / (sp_ - sq)
                out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return out


def exact_projected_overlap_area(a: Claim, b: Claim, frame) -> Fraction:
    """Exact area (V units^2, rational) of the overlap of the up-projections of two claims, summed over triangle
    pairs (equals the union overlap area when each claim's projection is a non-overlapping triangulation)."""
    origin = np.asarray(frame.origin_q, np.int64)
    M = frame_matrix(frame)
    TA, TB = _to_v(a, origin, M), _to_v(b, origin, M)
    st: dict = {}
    TA, okA = _ccw(TA, st, "x")
    TB, okB = _ccw(TB, st, "x")
    TA, TB = TA[okA], TB[okB]
    i, j = np.meshgrid(np.arange(len(TA)), np.arange(len(TB)), indexing="ij")
    i, j = i.ravel(), j.ravel()
    ov, _ = _overlap(TA[i], TB[j], st)
    total = Fraction(0)
    for k in np.flatnonzero(ov):
        sub = [(Fraction(int(p[0])), Fraction(int(p[1]))) for p in TA[i[k]]]
        clp = [(int(p[0]), int(p[1])) for p in TB[j[k]]]
        poly = _clip_exact(sub, clp)
        s = Fraction(0)
        for m in range(len(poly)):
            (x0, y0), (x1, y1) = poly[m], poly[(m + 1) % len(poly)]
            s += x0 * y1 - x1 * y0
        total += abs(s) / 2
    return total
