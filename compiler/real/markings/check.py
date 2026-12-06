"""MARK-1 marking validators (independent of the generator: own surface loading from the release, own grid-hash point
location, own (s, t) re-projection onto the product's reference lines). Read-only. Proposed for hand-over to the
compiler/validate/ owner (M3-T3) as a release check once markings.json is a release product.

Checks (each returns counts + worst cases; FAIL never tuned):
  on_surface      |z_marking - z_support| <= tol_float_mm at every draped vertex and segment midpoint (no floating,
                  no burying), against the delivered triangles of the marking's support features
  inside_road     painted footprint (run buffered by width/2, flat caps) outside the support union closed by
                  close_mm (REF-2 declared joint gaps are 2.5 mm) <= tol_outside_mm2 per marking
  direction       draped vertices re-projected on the road key's reference line: s increasing along every line piece,
                  |s - s_authored|, |t - t_authored| <= tol_st_mm; lane-topology semantics: centre_line separates
                  opposing directions, lane_line equal directions, arrow tip downstream of its lane direction
  overlap         footprints of different markings intersect <= tol_overlap_mm2
  continuity      a solid line piece is ONE run unless the break coincides with a declared support step; draped runs
                  cover the authored s-range (gap <= tol_gap_mm); dashed: unclipped dashes start at phase (mod
                  period) and have the pattern length; a clipped dash must touch its marking's interval ends
  zones           no longitudinal piece inside a junction conflict interval of its road key; a junction_guide_line
                  (separate feature) lies INSIDE a zone of its road key
MARK-2 additions (DR3):
  phase_joins     consecutive unclipped dashes of the same road key + slot + pattern (also across feature / tile /
                  bridge joints and across separate markings) keep the global-s phase: |jump| < tol_phase_jump_mm
                  (50 mm; DR3 0.05 m)
  boundary_state  every lane boundary of every lane table has exactly ONE state: markings on one boundary never
                  overlap in s; when report.boundary_states exists each boundary 0..n is declared once and the
                  declared state agrees with the markings (marked <-> >= 1 marking)
  provenance      every marking carries a provenance class; only `observed` may confirm topology (inferred paint
                  never confirms inferred topology): confirms_topology true on any other class FAILS
MEASUREMENTS (res['measurements']): reported, never pass/fail: dash phase jump distribution, painted length by type
and provenance, boundary state summary, undeclared boundaries (DR3: report, do not gate, measured quantities)."""
from __future__ import annotations

import collections

import numpy as np
import shapely

from ...coordinates import LocalFrame
from . import product as PR

TOL = {"tol_float_mm": 2.0, "close_mm": 5.0, "tol_outside_mm2": 2000.0, "tol_st_mm": 30.0, "tol_overlap_mm2": 100.0,
       "tol_gap_mm": 50.0, "tol_phase_mm": 2.0, "tol_phase_jump_mm": 50.0, "stack_sep_mm": 100.0}


class GridSurface:
    """Up-facing triangles in a uniform plan grid (independent of drape.Surface's STRtree)."""

    def __init__(self, P, cell=4.0):
        nz = (P[:, 1, 0] - P[:, 0, 0]) * (P[:, 2, 1] - P[:, 0, 1]) - (P[:, 1, 1] - P[:, 0, 1]) * (P[:, 2, 0] - P[:, 0, 0])
        self.P = P[nz > 1e-10]                     # up-facing only (delivered winding)
        self.cell = cell
        self.grid = collections.defaultdict(list)
        lo = np.floor(self.P[:, :, :2].min(1) / cell).astype(int)
        hi = np.floor(self.P[:, :, :2].max(1) / cell).astype(int)
        for i, (a, b) in enumerate(zip(lo, hi)):
            for gx in range(a[0], b[0] + 1):
                for gy in range(a[1], b[1] + 1):
                    self.grid[(gx, gy)].append(i)

    def heights(self, x, y, eps=1e-7):
        out = []
        for i in self.grid.get((int(np.floor(x / self.cell)), int(np.floor(y / self.cell))), ()):
            (x1, y1, z1), (x2, y2, z2), (x3, y3, z3) = self.P[i]
            d = (y2 - y3) * (x1 - x3) + (x3 - x2) * (y1 - y3)
            if d == 0:
                continue
            l1 = ((y2 - y3) * (x - x3) + (x3 - x2) * (y - y3)) / d
            l2 = ((y3 - y1) * (x - x3) + (x1 - x3) * (y - y3)) / d
            l3 = 1 - l1 - l2
            if min(l1, l2, l3) >= -eps:
                out.append(l1 * z1 + l2 * z2 + l3 * z3)
        return out


def support_triangles(features, frame_record, fids):
    """(m,3,3) ENU triangles of the listed features (decoded release features, product_formats.read_features)."""
    frame = LocalFrame.from_record(frame_record)
    want = set(fids)
    parts = []
    for f in features:
        if f["feature_id"] not in want:
            continue
        V = frame.ecef_q_to_local(np.asarray(f["positions_q"], np.int64).reshape(-1, 3))
        T = np.asarray(f["triangles"], np.int64).reshape(-1, 3)
        if len(T):
            parts.append(V[T])
    return np.concatenate(parts) if parts else np.zeros((0, 3, 3))


def _z_near(run, xy):
    """z of a draped run at its plan point nearest to xy (linear along the nearest segment)."""
    P = np.asarray(run, float)
    if len(P) == 1:
        return float(P[0, 2])
    a, b = P[:-1], P[1:]
    d = b[:, :2] - a[:, :2]
    L2 = np.maximum((d * d).sum(1), 1e-18)
    u = np.clip(((xy - a[:, :2]) * d).sum(1) / L2, 0.0, 1.0)
    q = a[:, :2] + u[:, None] * d
    i = int(np.argmin(((q - xy) ** 2).sum(1)))
    return float(a[i, 2] + u[i] * (b[i, 2] - a[i, 2]))


def _footprint(xy, w_m, closed=False):
    if closed:
        return shapely.polygons(xy)
    return shapely.buffer(shapely.linestrings(xy), w_m / 2.0, cap_style="flat", join_style="mitre", mitre_limit=3.0)


def _mark2(doc, res, tol, fail):
    """phase_joins, boundary_state, provenance + measurements (see module docstring)."""
    from .model import PROVENANCE, may_confirm_topology
    ms = doc["markings"]
    meas = {"painted_length_m_by_type": {}, "markings_by_provenance": {}, "dash_phase_jump_mm": {}}
    # ---- provenance
    for m in ms:
        res["provenance"]["checked"] += 1
        pv = m.get("provenance")
        if pv not in PROVENANCE:
            fail("provenance", m["marking_id"], "provenance missing or unknown", pv)
            continue
        meas["markings_by_provenance"][pv] = meas["markings_by_provenance"].get(pv, 0) + 1
        if m.get("confirms_topology") and not may_confirm_topology(pv):
            fail("provenance", m["marking_id"], "non-observed paint confirms topology", pv)
        if m["geometry_kind"] == "line":
            L = sum(p["s1_mm"] - p["s0_mm"] for p in m["pieces"]) / 1000.0
            meas["painted_length_m_by_type"][m["type"]] = round(meas["painted_length_m_by_type"].get(m["type"], 0.0) + L, 1)
    # ---- dash phase across joins (global s)
    groups = collections.defaultdict(list)
    for m in ms:
        pat = m.get("pattern", {})
        if m["geometry_kind"] == "line" and pat.get("kind") == "dashed":
            for p in m["pieces"]:
                if not p["clipped"]:
                    groups[(m["road_key"], m["slot"].split("@")[0], pat["line_mm"], pat["gap_mm"], pat["phase_mm"])].append(p["s0_mm"])
    jumps = []
    for (rk, slot, ln, gp, ph), s0s in groups.items():
        P_ = ln + gp
        s0s.sort()
        for a, b in zip(s0s[:-1], s0s[1:]):
            res["phase_joins"]["checked"] += 1
            d = (b - a) % P_
            j = min(d, P_ - d)
            jumps.append(j)
            if j >= tol["tol_phase_jump_mm"]:
                fail("phase_joins", f"{rk}|{slot}", "dash phase jump mm between consecutive dashes", [a, b, j])
    if jumps:
        meas["dash_phase_jump_mm"] = {"n": len(jumps), "max": int(max(jumps)), "p50": int(sorted(jumps)[len(jumps) // 2])}
    # ---- boundary states
    per = collections.defaultdict(lambda: collections.defaultdict(list))
    for m in ms:
        if m["geometry_kind"] == "line" and m["slot"].startswith("b") and "@" not in m["slot"]:
            k = int(m["slot"][1:].split(":")[0])
            per[m["road_key"]][k].append((m["s0_mm"], m["s1_mm"], m["marking_id"]))
    declared = doc["report"].get("boundary_states", {})
    summary, undeclared = collections.Counter(), 0
    for t in doc["lane_tables"]:
        rk, n = t["road_key"], len(t["lanes"])
        dk = declared.get(rk)
        for k in range(n + 1):
            res["boundary_state"]["checked"] += 1
            iv = sorted(per[rk].get(k, []))
            for (a0, a1, ia), (b0, b1, ib) in zip(iv[:-1], iv[1:]):
                if b0 < a1:
                    fail("boundary_state", f"{rk}|b{k}", "two markings overlap on one lane boundary", [ia, ib])
            if dk is None:
                if not iv:
                    undeclared += 1
                continue
            st = dk.get(str(k))
            if st is None:
                fail("boundary_state", f"{rk}|b{k}", "boundary has no declared state", k)
                continue
            summary[st.split(":")[0]] += 1
            if (st == "marked") != bool(iv):
                fail("boundary_state", f"{rk}|b{k}", "declared state disagrees with markings", [st, len(iv)])
    meas["boundary_states"] = dict(summary)
    meas["undeclared_empty_boundaries"] = undeclared
    res["measurements"] = meas


def run(doc: dict, features: list, tol=None) -> dict:
    tol = dict(TOL, **(tol or {}))
    frame_record = doc["frame_record"]
    res = {k: {"checked": 0, "fail": 0, "worst": []} for k in
           ("on_surface", "inside_road", "direction", "overlap", "continuity", "zones", "phase_joins",
            "boundary_state", "provenance")}
    refl = {}
    for k, q in doc.get("reference_lines", {}).items():
        P = PR.runs_enu(doc, {"runs_q": [q]})[0]
        refl[k] = shapely.linestrings(P[:, :2])
    steps = [tuple(s) for s in doc["report"].get("support_steps_mm", [])]
    zones = collections.defaultdict(list)
    for z in doc["junction_zones"]:
        zones[z["road_key"]].append((z["s0_mm"], z["s1_mm"], z["zone_id"]))
    surf_cache, union_cache = {}, {}
    foot = []

    def fail(name, mid, what, val):
        res[name]["fail"] += 1
        if len(res[name]["worst"]) < 8:
            res[name]["worst"].append([mid, what, val])

    for m in doc["markings"]:
        mid, w = m["marking_id"], m["width_mm"] / 1000.0
        mkey = tuple(m["support_features"])

        def surface_of(key):
            """(grid surface, closed carrier union) of ONE carrier set (cached)."""
            if key not in surf_cache:
                P = support_triangles(features, frame_record, key)
                surf_cache[key] = GridSurface(P) if len(P) else None
                union_cache[key] = shapely.buffer(shapely.buffer(shapely.union_all(shapely.polygons(P[:, :, :2]),
                                                                                   grid_size=0.0005),
                                                                 tol["close_mm"] / 1000), -tol["close_mm"] / 1000) \
                    if len(P) else shapely.Polygon()
            return surf_cache[key], union_cache[key]

        def run_key(p, ri):
            """INT-3b: a run is judged against the carriers IT names (v2: run_surface_features[ri]); a run that names
            none (or a v1 document) is judged against nothing / the marking-wide set respectively."""
            rsf = p.get("run_surface_features")
            return mkey if rsf is None else tuple(rsf[ri])
        line = m["geometry_kind"] == "line"
        # --- semantics (direction part 1)
        res["direction"]["checked"] += 1
        sep = m.get("separates")
        if m["type"] == "centre_line" and sep and not ({"forward", "backward"} <= set(sep) or "both" in sep):
            fail("direction", mid, "centre_line does not separate opposing lanes", sep)
        if m["type"] in ("lane_line", "turn_lane_line") and sep and (sep[0] != sep[1]):
            fail("direction", mid, "lane_line between different directions", sep)
        rl = refl.get(m["road_key"])
        prev_s1 = None
        pieces = sorted(m["pieces"], key=lambda p: p["s0_mm"])
        for p in pieces:
            st = np.asarray(p["st_mm"], float).reshape(-1, 2) / 1000.0
            runs = PR.runs_enu(doc, p)
            # --- zones
            if line and m["type"] == "junction_guide_line":
                res["zones"]["checked"] += 1
                if not any(a <= p["s0_mm"] and p["s1_mm"] <= b for (a, b, _z) in zones.get(m["road_key"], ())):
                    fail("zones", mid, "guide line piece outside every conflict zone", p["s0_mm"])
            elif line:
                res["zones"]["checked"] += 1
                for (a, b, zid) in zones.get(m["road_key"], ()):
                    if p["s0_mm"] < b and p["s1_mm"] > a:
                        fail("zones", mid, f"piece {p['s0_mm']}-{p['s1_mm']} inside zone", zid)
            if m["type"] == "arrow":
                tip_s = st[3, 0]
                want = st[:, 0].max() if m.get("direction") == "forward" else st[:, 0].min()
                if abs(tip_s - want) > 1e-6:
                    fail("direction", mid, "arrow tip not downstream", m.get("direction"))
            # --- continuity
            res["continuity"]["checked"] += 1
            if line and len(runs) > 1:
                for r0, r1 in zip(runs[:-1], runs[1:]):
                    gap = float(np.hypot(*(r1[0, :2] - r0[-1, :2])))
                    at_step = any(np.hypot(r0[-1, 0] - sx / 1000, r0[-1, 1] - sy / 1000) < 0.01 for sx, sy, _ in steps)
                    if gap > tol["tol_gap_mm"] / 1000 or not at_step:
                        fail("continuity", mid, "line piece broken (no declared support step)", round(gap * 1000, 1))
            if line:
                cov = sum(float(np.hypot(*np.diff(r[:, :2], axis=0).T).sum()) for r in runs)
                exp = float(np.hypot(*np.diff(st, axis=0).T).sum()) if rl is None else None
                if rl is not None and runs:
                    s_lo = rl.project(shapely.points(runs[0][0, :2]))
                    s_hi = rl.project(shapely.points(runs[-1][-1, :2]))
                    exp = None if s_hi is None else (p["s1_mm"] - p["s0_mm"]) / 1000.0
                    if abs((s_hi - s_lo) - exp) > max(tol["tol_gap_mm"] / 1000, 0.002 * exp):
                        fail("continuity", mid, "draped run does not span the authored s-range",
                             round((s_hi - s_lo - exp) * 1000, 1))
                    if abs(s_lo - p["s0_mm"] / 1000.0) * 1000 > tol["tol_st_mm"]:
                        fail("continuity", mid, "draped start != authored s0 (phase position), mm",
                             round((s_lo - p["s0_mm"] / 1000.0) * 1000, 1))
                elif not runs:
                    fail("continuity", mid, "piece has no draped run", p["s0_mm"])
                pat = m.get("pattern", {})
                if pat.get("kind") == "dashed":
                    P_ = pat["line_mm"] + pat["gap_mm"]
                    if not p["clipped"]:
                        if (p["s0_mm"] - pat["phase_mm"]) % P_ > tol["tol_phase_mm"] and \
                                P_ - (p["s0_mm"] - pat["phase_mm"]) % P_ > tol["tol_phase_mm"]:
                            fail("continuity", mid, "dash phase", p["s0_mm"])
                        if abs(p["s1_mm"] - p["s0_mm"] - pat["line_mm"]) > tol["tol_phase_mm"]:
                            fail("continuity", mid, "dash length", p["s1_mm"] - p["s0_mm"])
                    elif p["s0_mm"] != m["s0_mm"] and p["s1_mm"] != m["s1_mm"]:
                        fail("continuity", mid, "clipped dash away from the line ends", p["s0_mm"])
                if prev_s1 is not None and pat.get("kind") == "solid" and p["s0_mm"] != prev_s1:
                    fail("continuity", mid, "solid line pieces not contiguous", [prev_s1, p["s0_mm"]])
                prev_s1 = p["s1_mm"]
            for ri, r in enumerate(runs):
                gs, _U = surface_of(run_key(p, ri))
                # --- on_surface
                pts = np.r_[r, 0.5 * (r[1:] + r[:-1])]
                for x, y, z in pts:
                    res["on_surface"]["checked"] += 1
                    hs = gs.heights(x, y) if gs else []
                    if not hs and gs:
                        # vertex on the support boundary: quantisation (2^-17 m) can put it microns outside; accept
                        # triangles within ~1 mm (barycentric 5e-4 of a >= 2 m triangle), never further
                        hs = gs.heights(x, y, eps=5e-4)
                    if not hs:
                        fail("on_surface", mid, "no support under vertex", [round(x, 3), round(y, 3)])
                        continue
                    dz = min(hs, key=lambda h: abs(z - h)) - z
                    if abs(dz) * 1000 > tol["tol_float_mm"]:
                        fail("on_surface", mid, "dz_mm", round(-dz * 1000, 2))
                # --- direction part 2 (re-projection)
                if rl is not None and line and len(r) >= 2:
                    s = shapely.line_locate_point(rl, shapely.points(r[:, :2]))
                    if np.any(np.diff(s) < -1e-4):
                        fail("direction", mid, "s decreasing along a line piece", float(np.diff(s).min()))
                    near = shapely.line_interpolate_point(rl, s)
                    nxy = shapely.get_coordinates(near)
                    ahead = shapely.get_coordinates(shapely.line_interpolate_point(rl, np.minimum(s + 0.05, rl.length)))
                    behind = shapely.get_coordinates(shapely.line_interpolate_point(rl, np.maximum(s - 0.05, 0.0)))
                    tv = ahead - behind
                    side = np.sign(tv[:, 0] * (r[:, 1] - nxy[:, 1]) - tv[:, 1] * (r[:, 0] - nxy[:, 0]))
                    t = side * np.hypot(r[:, 0] - nxy[:, 0], r[:, 1] - nxy[:, 1])
                    t_auth = np.interp(s, st[:, 0], st[:, 1])
                    dt = np.abs(t - t_auth).max()
                    if dt * 1000 > tol["tol_st_mm"]:
                        fail("direction", mid, "draped t != authored t (wrong side / offset), mm", round(dt * 1000, 1))
            # --- inside_road + overlap footprints
            for ri, r in enumerate(runs):
                if len(r) < 2:
                    continue
                U = surface_of(run_key(p, ri))[1]
                fp = _footprint(r[:, :2], w, closed=bool(p.get("closed")))
                res["inside_road"]["checked"] += 1
                out_a = shapely.difference(fp, U).area * 1e6
                if out_a > tol["tol_outside_mm2"]:
                    fail("inside_road", mid, "outside area mm2", round(out_a))
                foot.append((mid, fp, r))
    if foot:
        polys = [f for _, f, _ in foot]
        tree = shapely.STRtree(polys)
        a_idx, b_idx = tree.query(polys, predicate="intersects")
        for a, b in zip(a_idx, b_idx):
            if a >= b or foot[a][0] == foot[b][0]:
                continue
            res["overlap"]["checked"] += 1
            inter = shapely.intersection(polys[a], polys[b])
            ar = inter.area * 1e6
            if ar > tol["tol_overlap_mm2"]:
                # INT-3: paint on two STACKED surfaces (deck over road) overlaps in plan only; it is an overlap only
                # when both draped runs are within stack_sep_mm vertically at the intersection
                c = np.asarray(inter.representative_point().coords[0])
                za = _z_near(foot[a][2], c)
                zb = _z_near(foot[b][2], c)
                if abs(za - zb) * 1000 >= tol["stack_sep_mm"]:
                    res["overlap"].setdefault("stacked_pairs", 0)
                    res["overlap"]["stacked_pairs"] += 1
                    continue
                fail("overlap", foot[a][0], f"overlaps {foot[b][0]} mm2", round(ar))
    _mark2(doc, res, tol, fail)
    res["status"] = "OK" if all(v["fail"] == 0 for k, v in res.items() if isinstance(v, dict) and "fail" in v) \
        else "FAIL"
    res["tolerances"] = tol
    return res
