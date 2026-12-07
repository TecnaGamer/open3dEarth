"""Ground-displacement limit D_g (DESIGN_TERR3 3.3 width promotion blocker), evaluated on the DELIVERED corridor surface.

D_g(run, side) = max |z_r(s,t) - B_obs(s,t)| over the whole supported part of the INFERRED half-strip: dense (s,t) sampling over the
run (strip edge t = w included, every point between stations included; z_r is the exact piecewise-linear law of xsec.RefLine).
B_obs(P) returns the observed ground at (n,2) points, NaN where unsupported (void-filled).  Outcome WIDTH_UNSUPPORTED (fallback
legacy_path) when D_g > dg_max or when less than `min_support` of the strip has observed ground (explicit NO_OBSERVED_SUPPORT).
Limit: sampling, not a certificate; pass `lipschitz` (L_B) to additionally require D_g + (L_B + |c|max) h/2 <= limit (conservative).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

DG_MAX = 0.30            # ESTIMATE [E]
MIN_SUPPORT = 0.5        # [E]


@dataclass
class Decision:
    run: object
    outcome: str
    reason: str
    d_g: float
    worst_side: str = ""
    worst_s: float = math.nan
    worst_t: float = math.nan
    support_fraction: float = 1.0
    fallback: str = ""
    register: list = field(default_factory=list)


def _axis(lo, hi, step):
    n = max(int(math.ceil((hi - lo) / step)), 1)
    return np.linspace(lo, hi, n + 1)


def decide(ref, runs, B, limit=DG_MAX, s_step=0.1, t_step=0.05, reg_step=2.0, min_support=MIN_SUPPORT, lipschitz=None):
    out = []
    for run in runs:
        reg = []
        best = (-1.0, "", math.nan, math.nan)
        tot = fin = 0
        margin = 0.0
        ss = np.unique(np.concatenate([_axis(run.s0, run.s1, s_step), ref.s[(ref.s > run.s0) & (ref.s < run.s1)]]))
        for side, w in (("left", run.wl), ("right", run.wr)):
            if w <= 0:
                continue
            ts = _axis(0.0, w, t_step)
            S, T = np.meshgrid(ss, ts, indexing="ij")
            sg = 1.0 if side == "left" else -1.0
            P = ref.xy_st(S.ravel(), sg * T.ravel())
            zr = ref.height_st(S.ravel(), sg * T.ravel())
            b = np.asarray(B(P), float)
            ok = np.isfinite(b)
            tot += len(b); fin += int(ok.sum())
            dz = np.where(ok, np.abs(zr - b), -1.0).reshape(S.shape)
            if lipschitz is not None:
                cmax = float(max(np.abs(ref.cl).max(), np.abs(ref.cr).max()))
                margin = (lipschitz + cmax) * math.hypot(s_step, t_step) / 2.0
            k = int(np.argmax(dz))
            i, j = np.unravel_index(k, dz.shape)
            if dz[i, j] > best[0]:
                best = (float(dz[i, j]), side, float(ss[i]), float(ts[j]))
            edges = np.arange(run.s0, run.s1 + reg_step, reg_step)
            for e0, e1 in zip(edges[:-1], edges[1:]):
                m = (ss >= e0 - 1e-12) & (ss <= e1 + 1e-12)
                if m.any():
                    sub = dz[m]
                    if sub.max() >= 0:
                        reg.append({"s": float(0.5 * (e0 + min(e1, run.s1))), "side": side, "d_g": float(sub.max())})
        sup = fin / tot if tot else 0.0
        if fin == 0 or sup < min_support:
            out.append(Decision(run, "WIDTH_UNSUPPORTED" if run.needs_displacement_check else "SUPPORTED",
                                "NO_OBSERVED_SUPPORT" if run.needs_displacement_check else "OBSERVED_WIDTH",
                                math.nan, "", math.nan, math.nan, sup, "legacy_path" if run.needs_displacement_check else "", reg))
            continue
        if not run.needs_displacement_check:
            out.append(Decision(run, "SUPPORTED", "OBSERVED_WIDTH", best[0], best[1], best[2], best[3], sup, "", reg))
        elif best[0] + margin > limit:
            out.append(Decision(run, "WIDTH_UNSUPPORTED", "D_G_EXCEEDED", best[0], best[1], best[2], best[3], sup, "legacy_path", reg))
        else:
            out.append(Decision(run, "SUPPORTED", "D_G_WITHIN_LIMIT", best[0], best[1], best[2], best[3], sup, "", reg))
    return out
