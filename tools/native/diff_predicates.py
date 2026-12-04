"""RUST-1 differential test: exact integer predicates of the ownership gate (READ-ONLY cross-check). Rust evaluates
every sign exactly in 512-bit integers; the reference is compiler/ownership_exact.py's own filtered path (float filter
+ exact Python-int fallback, `_filtered`) AND its pure exact path (X_NS). Decision level: _ccw + _classify.
--mutate: disables the gate's exact fallback via its designated in-memory test hook (_EXACT_FALLBACK; the file is
never edited) and corrupts one fixture; both must be detected."""
from __future__ import annotations

import _common as H
import numpy as np

import o3e_native as N
from compiler import ownership_exact as OX

A = H.args(__doc__)
rng = np.random.default_rng(A.seed)
ck = H.Checker("predicates")
VL = 2 ** 45
n = max(2000, A.n // 4)


def tris(k, scale, offset_scale=0):
    """k triangles: vertices = offset + small random spans (scale), offsets up to offset_scale."""
    off = rng.integers(-offset_scale, offset_scale + 1, size=(k, 1, 3)) if offset_scale else 0
    t = off + rng.integers(-scale, scale + 1, size=(k, 3, 3))
    return np.clip(t, -VL + 1, VL - 1).astype(np.int64)


def near_degenerate(k):
    """Almost collinear (u,w) at huge coordinates: exact orient is tiny while the float filter cannot decide."""
    p = rng.integers(-VL // 2, VL // 2, size=(k, 1, 3))
    d = rng.integers(-2 ** 20, 2 ** 20, size=(k, 1, 3))
    m = rng.integers(1, 2 ** 20, size=(k, 2, 1))
    t = np.concatenate([p, p + m[:, :1] * d, p + m[:, 1:] * d], axis=1)
    t[:, 2, :2] += rng.integers(-1, 2, size=(k, 2))       # perturb by -1/0/+1 unit
    return np.clip(t, -VL + 1, VL - 1).astype(np.int64)


def adversarial_pairs():
    base = tris(400, 2 ** 25, 2 ** 40)
    out_a, out_b = [], []
    t_v = OX.DEFAULT_POLICY.t_v
    for T in base:
        for B in (T.copy(), T[[1, 2, 0]], T[[0, 2, 1]],                       # coincident, rotated, reflected
                  T + np.array([0, 0, t_v]), T - np.array([0, 0, t_v]),      # exactly at +-T: f - T == 0
                  T + np.array([0, 0, t_v + 1]), T + np.array([0, 0, t_v - 1]),
                  np.stack([T[0], T[1], T[0] * 2 - T[2]]),                   # shares an edge
                  np.stack([T[0], T[0] + (T[0] - T[1]), T[0] + (T[0] - T[2])]),  # shares a vertex
                  np.stack([T[0], T[1], T[0] + 2 * (T[1] - T[0])]),           # degenerate (collinear)
                  T.copy() * 0 + T[0]):                                       # point triangle
            out_a.append(T)
            out_b.append(np.clip(B, -VL + 1, VL - 1))
    ext = np.array([[[-VL + 1, -VL + 1, -VL + 1], [VL - 1, -VL + 1, VL - 1], [-VL + 1, VL - 1, VL - 1]]])
    out_a += [ext[0], ext[0]]
    out_b += [-ext[0], ext[0][[0, 2, 1]]]
    return np.stack(out_a).astype(np.int64), np.stack(out_b).astype(np.int64)


Aa, Ba = adversarial_pairs()
sets = {"random_small": (tris(n, 2 ** 20, 2 ** 30), tris(n, 2 ** 20, 2 ** 30)),
        "random_large": (tris(n, 2 ** 43), tris(n, 2 ** 43)),
        "small_at_far_offset": (tris(n, 2 ** 6, 2 ** 44), tris(n, 2 ** 6, 2 ** 44)),
        "near_degenerate": (near_degenerate(n), near_degenerate(n)),
        "adversarial": (Aa, Ba)}
pol = OX.DEFAULT_POLICY
nf, df = pol.theta_f_cos2
na, da = pol.alpha_sin2
D, Rn = df * da, nf * (da - na) + (df - nf) * na
P1, P2 = nf * (df - nf), 4 * na * (da - na)
ratios = [(nf, df), (1, 2), (3, 4), (2 ** 24 - 1, 2 ** 24), (1, 2 ** 24)]

# (name, python expression fn(ns, *arrays), uses B, native params)
PREDS = [("nonzero", lambda ns, T: OX._expr_nonzero(ns, T), False, ()),
         ("orient", lambda ns, T: [OX._orient(ns, T[:, 0], T[:, 1], T[:, 2])], False, ()),
         ("tilt", lambda ns, T: OX._expr_tilt_exclusion(ns, T, D, Rn, P1, P2), False, (D, Rn, P1, P2)),
         ("orients", lambda ns, A_, B_: OX._expr_orients(ns, A_, B_), True, ())]
for (num, den) in ratios:
    PREDS.append(("flat", (lambda num, den: lambda ns, T: OX._expr_flat(ns, T, num, den))(num, den), False, (num, den)))
    PREDS.append(("pair_steep", (lambda num, den: lambda ns, A_, B_: OX._expr_pair_steep(ns, A_, B_, num, den))(num, den),
                  True, (num, den)))
for c in (0, pol.t_v, -pol.t_v, OX.mm_to_v(OX.MAX_POLICY_MM), 1):
    PREDS.append(("heights", (lambda c: lambda ns, A_, B_: OX._expr_heights(ns, A_, B_, np.full(len(A_), c, np.int64)))(c),
                  True, (c,)))

if A.mutate:
    OX._EXACT_FALLBACK = False                     # designated test hook (in memory only): trust undecided float signs
    sets = {"near_degenerate": sets["near_degenerate"], "small_at_far_offset": sets["small_at_far_offset"]}

fallbacks = {}
for sname, (SA, SB) in sets.items():
    for kind, fn, uses_b, params in PREDS:
        arrays = (SA, SB) if uses_b else (SA,)
        stats = {}
        ref = OX._filtered(fn, len(SA), *arrays, stats=stats, key="k")
        nat = N.pred_signs(kind, SA, SB if uses_b else None, params)
        nat2 = N.pred_signs(kind, SA, SB if uses_b else None, params)
        ck.feed(nat)
        ck.check(f"determinism.{kind}", 1, int(nat.tobytes() != nat2.tobytes()))
        case = f"{kind}{list(params) if kind != 'tilt' else ''}.{sname}"
        ck.eq_arrays(f"gate_filtered.{case}", nat.T.copy(), ref.T.copy(), SA)
        fallbacks[case] = stats.get("k", 0)
        if not A.mutate and len(SA) <= 5000 or sname in ("near_degenerate", "adversarial") and not A.mutate:
            m = min(len(SA), 3000)                 # pure exact reference (slow Python ints): subset
            ex = fn(OX.X_NS, *(a[:m] for a in arrays))
            pure = np.stack([OX.X_NS.sign(x)[0] for x in ex])
            ck.eq_arrays(f"pure_exact.{case}", nat[:, :m].T.copy(), pure.T.copy())

# decision level: CCW orientation + F x F piece classification (the gate's _classify), for several T values
for sname, (SA, SB) in sets.items():
    for t_v in (pol.t_v, 0, 1, OX.mm_to_v(OX.MAX_POLICY_MM)):
        stats = {}
        TA, okA = OX._ccw(SA, stats, "c")
        TB, okB = OX._ccw(SB, stats, "c")
        ok = okA & okB
        cls, _, _, _, _ = OX._classify(TA[ok], TB[ok], t_v, stats)
        nat = N.classify(SA, SB, t_v)
        ck.feed(nat)
        ck.check(f"classify.ok_mask.{sname}", len(ok), int(((nat >= 0) != ok).sum()))
        ck.eq_arrays(f"classify.T{t_v}.{sname}", nat[ok], cls)
        if sname == "adversarial":
            ck.note(f"classify adversarial t_v={t_v}: class histogram native {np.bincount(nat[ok], minlength=4).tolist()}")

ck.note({"gate_filter_fallback_rows (exact re-evaluations needed by the Python gate)":
         {k: v for k, v in sorted(fallbacks.items()) if v}})
# domain guard: out-of-domain V and overflow-safe rejection
bad = np.full((1, 3, 3), VL, np.int64)
try:
    N.pred_signs("orient", bad)
    st = "OK"
except N.NativeError as e:
    st = e.status
ck.eq("domain_guard.V=2^45", st, "OUT_OF_DOMAIN")

if A.mutate:
    ck.results = {k: v for k, v in ck.results.items() if k.startswith("gate_filtered.") and v["mismatches"]}
    ck.note(f"mutant (no exact fallback) detected in {len(ck.results)} predicate/set combinations")
    if not ck.results:
        ck.check("no_fallback_mutant_detected", 1, 0)
    good = N.pred_signs("orient", sets["near_degenerate"][0][:100])
    wrong = good.copy()
    wrong[0, 7] = -wrong[0, 7] if wrong[0, 7] else 1
    ck.eq_arrays("corrupted_fixture", good, wrong)
    raise SystemExit(ck.report(expect_mismatch=True))
raise SystemExit(ck.report())
