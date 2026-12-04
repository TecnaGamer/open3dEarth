"""Deterministic support-station solver (DESIGN_BRG2 I3 / section 3).

Exact dynamic programming over a station grid along the carried road centreline. No randomness. Integer costs
(milli-units) make ties exact; ties resolve to the smaller span count, then the smaller start-abutment station, then the
lexicographically smallest station sequence. Uncertainty is the exact [min, max] station interval each support occupies
over ALL layouts whose cost is within delta_j of the optimum (forward/backward DP, no sampling).

solve(deck_start, deck_end, total_length_band=None, span_count_band=None, longest_span_band=None, evidence=(),
      forbidden=(), params=None) -> dict (JSON-serialisable)

evidence items:
  {"kind": "vertical_return", "s", "tol", "stable": bool, "id"}   stable vertical LiDAR return (may give 'measured')
  {"kind": "mapped_footprint", "s_lo", "s_hi", "id"}               mapped pier footprint projected on s (inferred)
  {"kind": "bank", "s", "tol", "id"}                               water bank / terrain break (weak attraction)
  {"kind": "contradiction", "s_lo", "s_hi", "id"}                  observed open space below (soft penalty)
forbidden items: (s_lo, s_hi, reason): no interior support may stand there (crossed carriageway, fairway, blocked).
"""
from __future__ import annotations

import math

import numpy as np

from .params import PARAMS, PARAMS_VERSION

INF = np.int64(1) << np.int64(60)
SCALE = 1000.0
SOLVER = "support-dp@1"


def _cap(a):
    return np.minimum(a, INF)


def _band(b):
    return None if b is None else (float(b[0]), float(b[1]))


def _dist(x, band):
    return max(0.0, band[0] - x, x - band[1])


class _Problem:
    def __init__(self, deck_start, deck_end, L_band, K_band, M_band, evidence, forbidden, P):
        self.P = P
        h = float(P["grid_m"])
        if not (0.1 - 1e-12 <= h <= 0.25 + 1e-12):
            raise ValueError("grid_m must be within [0.1, 0.25] m")
        self.h = h
        tol = float(P["abutment_tol_m"])
        self.x0 = math.floor((deck_start - tol) / h) * h
        self.N = int(math.ceil((deck_end + tol - self.x0) / h)) + 1
        self.x = self.x0 + np.arange(self.N) * h
        self.start_idx = np.flatnonzero(np.abs(self.x - deck_start) <= tol + 1e-9)
        self.end_mask = np.abs(self.x - deck_end) <= tol + 1e-9
        self.L_band, self.K_band, self.M_band = L_band, K_band, M_band
        wa = float(P["w_abutment"]) * SCALE                    # abutments stay at the measured deck ends unless paid
        self.abut_start = np.rint(wa * np.abs(self.x - deck_start)).astype(np.int64)
        self.abut_end = np.rint(wa * np.abs(self.x - deck_end)).astype(np.int64)
        smin = min(P["span_min_m"], M_band[0]) if M_band else P["span_min_m"]   # an inventory span may be shorter
        self.dmin = max(1, int(math.ceil(smin / h - 1e-9)))
        self.dmax = int(math.floor(M_band[1] / h + 1e-9)) if M_band else self.N - 1
        self.dflag = int(math.ceil(M_band[0] / h - 1e-9)) if M_band else 0
        self.f0 = 1 if self.dflag <= self.dmin else 0
        lam = float(P["lambda_span2"]) if M_band else 0.0      # no inventory span bound -> no span preference
        if M_band:                                             # the balance term may never pay for an extra support
            lam = min(lam, 0.5 * P["c_support"] / max(M_band[1], 1e-9) ** 2)
        self.lam = lam
        d = np.arange(self.N, dtype=np.float64)
        self.span = np.rint(lam * (d * h) ** 2 * SCALE).astype(np.int64)
        ev = np.full(self.N, float(P["c_support"]))
        self.n_reward = 0
        for e in evidence:
            k = e["kind"]
            if k == "vertical_return":
                w = np.clip(1.0 - np.abs(self.x - e["s"]) / max(e["tol"], h), 0.0, 1.0)
                ev -= P["w_vertical_return"] * w
                self.n_reward += 1
            elif k == "mapped_footprint":
                ev -= P["w_mapped_footprint"] * ((self.x >= e["s_lo"] - 1e-9) & (self.x <= e["s_hi"] + 1e-9))
                self.n_reward += 1
            elif k == "bank":
                ev -= P["w_bank"] * np.clip(1.0 - np.abs(self.x - e["s"]) / max(e["tol"], h), 0.0, 1.0)
                self.n_reward += 1
            elif k == "contradiction":
                ev += P["w_contradiction"] * ((self.x >= e["s_lo"]) & (self.x <= e["s_hi"]))
            else:
                raise ValueError("unknown evidence kind %r" % k)
        node = np.rint(ev * SCALE).astype(np.int64)
        for (a, b, _why) in forbidden:
            node[(self.x >= a - 1e-9) & (self.x <= b + 1e-9)] = INF
        self.node = node

    def Lcost(self, i):
        """length cost of ending at each grid index, given the start index i (int64 array)."""
        if self.L_band is None:
            return self.abut_end.copy()
        length = (np.arange(self.N) - i) * self.h
        dist = np.maximum(0.0, np.maximum(self.L_band[0] - length, length - self.L_band[1]))
        return np.rint(self.P["w_length"] * dist * SCALE).astype(np.int64) + self.abut_end

    def _dr(self):
        return range(self.dmin, min(self.dmax, self.N - 1) + 1)

    def forward(self, K, starts):
        N = self.N
        F = np.full((K + 1, 2, N), INF, np.int64)
        F[0, self.f0, starts] = self.abut_start[starts]
        for k in range(1, K + 1):
            A = F[k - 1].copy()
            if k - 1 >= 1:
                A = _cap(A + self.node[None, :])
            for d in self._dr():
                f2 = 1 if d >= self.dflag else None
                for f in (0, 1):
                    src = A[f, :N - d]
                    if src.min() >= INF:
                        continue
                    tf = f2 if f2 is not None else f
                    np.minimum(F[k, tf, d:], _cap(src + self.span[d]), out=F[k, tf, d:])
        return F

    def backward(self, K, endcost):
        N = self.N
        G = np.full((K + 1, 2, N), INF, np.int64)
        G[K, 1, :] = np.where(self.end_mask, endcost, INF)
        for k in range(K - 1, -1, -1):
            nxt = G[k + 1].copy()
            if k + 1 < K:
                nxt = _cap(nxt + self.node[None, :])
            for d in self._dr():
                f2 = 1 if d >= self.dflag else None
                for f in (0, 1):
                    tf = f2 if f2 is not None else f
                    src = nxt[tf, d:]
                    if src.min() >= INF:
                        continue
                    np.minimum(G[k, f, :N - d], _cap(src + self.span[d]), out=G[k, f, :N - d])
        return G


def _counts(pb):
    P = pb.P
    if pb.K_band:
        return int(pb.K_band[0]), int(pb.K_band[1])
    geo = (pb.x[pb.end_mask].max() - pb.x[pb.start_idx].min()) if len(pb.start_idx) and pb.end_mask.any() else 0.0
    if pb.M_band:
        Lhi = max(geo, pb.L_band[1]) if pb.L_band else geo
        Llo = min(geo - 2 * P["abutment_tol_m"], pb.L_band[0]) if pb.L_band else geo - 2 * P["abutment_tol_m"]
        kmin = max(1, int(math.ceil(max(Llo, 0.0) / pb.M_band[1] - 1e-9)))
        kmax = max(kmin, int(math.ceil(Lhi / pb.M_band[1] - 1e-9))) + int(P["count_search_extra"])
        return kmin, kmax
    return 1, pb.n_reward + 1


def solve(deck_start, deck_end, total_length_band=None, span_count_band=None, longest_span_band=None, evidence=(),
          forbidden=(), params=None):
    P = dict(PARAMS)
    P.update(params or {})
    L_band, K_band, M_band = _band(total_length_band), _band(span_count_band), _band(longest_span_band)
    ev = sorted(evidence, key=lambda e: (e["kind"], e.get("s", e.get("s_lo")), str(e.get("id"))))
    mx = float(P["footprint_max_extent_m"])
    ignored = [e for e in ev if e["kind"] == "mapped_footprint" and e["s_hi"] - e["s_lo"] > mx]
    ev = [e for e in ev if e not in ignored]           # an elongated footprint (wall, pylon base) is not ONE support
    fb = sorted((float(a), float(b), str(w)) for a, b, w in forbidden)
    out = {"solver": SOLVER, "params_version": PARAMS_VERSION, "grid_m": float(P["grid_m"]),
           "inputs": {"deck_s": [round(deck_start, 3), round(deck_end, 3)], "total_length_band_m": L_band,
                      "span_count_band": K_band, "longest_span_band_m": M_band,
                      "evidence": [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in e.items()} for e in ev],
                      "forbidden": [[round(a, 3), round(b, 3), w] for a, b, w in fb]},
           "supports": [], "spans_best_m": None, "supports_complete": False, "notes": []}
    if ignored:
        out["inputs"]["ignored_elongated_footprints"] = [
            {k: (round(v, 3) if isinstance(v, float) else v) for k, v in e.items()} for e in ignored]
        out["notes"].append("%d mapped footprint(s) longer than %g m along s ignored as point-support evidence "
                            "(unresolved: wall, pylon base or several supports)" % (len(ignored), mx))
    pb = _Problem(deck_start, deck_end, L_band, K_band, M_band, ev, fb, P)
    if not (K_band or M_band or pb.n_reward):
        out["status"] = "insufficient_evidence"
        out["notes"].append("no span count, no longest span and no support evidence: support positions unknown")
        return out
    kmin, kmax = _counts(pb)
    out["count_search"] = [kmin, kmax]
    per_K = {}
    per_start = pb.L_band is not None
    for K in range(kmin, kmax + 1):
        if per_start:
            occ = np.full((K + 1, pb.N), INF, np.int64)
            Js = []
            for i in pb.start_idx:
                G = pb.backward(K, pb.Lcost(int(i)))
                J = int(min(INF, G[0, pb.f0, i] + pb.abut_start[i]))
                Js.append(J)
                if J >= INF:
                    continue
                F = pb.forward(K, np.array([i]))
                o = _cap(np.minimum(F[:, 0, :] + G[:, 0, :], F[:, 1, :] + G[:, 1, :]))
                occ = np.minimum(occ, o)
            Jk = min(Js) if Js else int(INF)
        else:
            G = pb.backward(K, pb.Lcost(0))
            F = pb.forward(K, pb.start_idx)
            occ = _cap(np.minimum(F[:, 0, :] + G[:, 0, :], F[:, 1, :] + G[:, 1, :]))
            Js = [int(min(INF, G[0, pb.f0, i] + pb.abut_start[i])) for i in pb.start_idx]
            Jk = min(Js) if Js else int(INF)
        occ[1:K] = _cap(occ[1:K] + pb.node[None, :])         # interior nodes pay their own cost
        per_K[K] = (Jk, occ, Js)
    feasible = {K: v for K, v in per_K.items() if v[0] < INF}
    if not feasible:
        out["status"] = "infeasible"
        out["notes"].append("no layout satisfies the hard constraints (span bounds, count band, forbidden intervals, "
                            "abutment bands)")
        return out
    Jstar = min(v[0] for v in feasible.values())
    dJ = int(round(P["delta_j"] * SCALE))
    near_K = sorted(K for K, v in feasible.items() if v[0] <= Jstar + dJ)
    Kb = min(K for K, v in feasible.items() if v[0] == Jstar)
    # lexicographic reconstruction for Kb: smallest start, then smallest station at each step
    Js = per_K[Kb][2]
    i = int(pb.start_idx[next(n for n, J in enumerate(Js) if J == Jstar)])
    G = pb.backward(Kb, pb.Lcost(i) if per_start else pb.Lcost(0))
    path, acc, cur, f = [i], int(pb.abut_start[i]), i, pb.f0
    for k in range(1, Kb + 1):
        for d in pb._dr():
            j = cur + d
            if j >= pb.N:
                break
            f2 = 1 if d >= pb.dflag else f
            if k < Kb:
                tot = acc + int(pb.span[d]) + int(pb.node[j]) + int(G[k, f2, j])
            else:
                tot = acc + int(pb.span[d]) + int(G[Kb, f2, j])
            if tot == Jstar:
                acc += int(pb.span[d]) + (int(pb.node[j]) if k < Kb else 0)
                path.append(j)
                cur, f = j, f2
                break
        else:
            raise AssertionError("reconstruction failed (internal)")
    xs = [float(pb.x[j]) for j in path]
    occ = per_K[Kb][1]
    thr = Jstar + dJ
    unique_K = near_K == [Kb]
    bounded = bool(K_band or M_band)
    margin = [per_K[K][0] - Jstar for K in feasible if K != Kb]
    sup = []
    for k in range(1, Kb):
        ok = occ[k] <= thr
        lo, hi = float(pb.x[ok].min()), float(pb.x[ok].max())
        far = np.abs(pb.x - xs[k]) > P["material_shift_m"]
        if (occ[k][far] < INF).any():
            margin.append(int(occ[k][far].min()) - Jstar)
        width = hi - lo
        basis, src = "unknown", None
        ret = [e for e in ev if e["kind"] == "vertical_return" and e.get("stable")
               and lo >= e["s"] - e["tol"] - 1e-9 and hi <= e["s"] + e["tol"] + 1e-9]
        mapped = [e for e in ev if e["kind"] == "mapped_footprint" and lo >= e["s_lo"] - 1e-9 and hi <= e["s_hi"] + 1e-9]
        if unique_K and ret:
            basis, src = "measured", "stable vertical return %s" % ret[0].get("id")
        elif unique_K and width <= P["inferred_max_width_m"] + 1e-9 and (bounded or mapped):
            basis = "inferred"
            src = "%s near-optimal interval (%s)" % (SOLVER, "mapped footprint %s" % mapped[0].get("id") if mapped
                                                      else "inventory bands")
        sup.append({"k": k, "value": round(xs[k], 3) if basis != "unknown" else None, "basis": basis,
                    "source": src, "interval": [round(lo, 3), round(hi, 3)], "width_m": round(width, 3),
                    "interval_contiguous": bool(ok[np.flatnonzero(ok).min():np.flatnonzero(ok).max() + 1].all()),
                    "procedural_candidate_s": round(xs[k], 3)})
    spans = [round(xs[n + 1] - xs[n], 3) for n in range(len(xs) - 1)]
    out.update(status="solved", K_best=Kb, K_near_optimal=near_K, J_best=Jstar / SCALE,
               margin_to_material_alternative=(min(margin) / SCALE) if margin else None,
               abutments_best=[round(xs[0], 3), round(xs[-1], 3)], spans_best_m=spans, supports=sup,
               supports_complete=bool(unique_K and bounded),
               lambda_effective=pb.lam)
    if not unique_K:
        out["notes"].append("span count not unique among near-optimal layouts %s: count-dependent supports unknown"
                            % near_K)
    if not bounded:
        out["notes"].append("no inventory count or longest span: supports exist where evidence pays; further supports "
                            "may exist (incomplete)")
    return out
