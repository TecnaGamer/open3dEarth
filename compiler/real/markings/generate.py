"""MARK-1 generation: lane table + reference line + carriageway edges + junction zones -> markings in (s, t).

ONE rule set (DESIGN_MARK1.md):
- longitudinal lines sit on lane boundaries of the lane table; their ROLE comes from lane topology (model.boundary_role),
  never from geometry; their lateral position from the carriageway edges tl(s) > tr(s) (observed outline or the
  reference-line road width) and the lane width shares;
- lines exist only on VALID stations: edges defined, carriageway width within [w_min, w_max], s outside every junction
  conflict zone (no line through a conflict area) and inside the road key's extent;
- dash phase is anchored to s = 0 of the road key (its own linear measure): a dash never restarts at a tile, feature
  or bridge/approach joint; it may only be clipped where the line itself ends (zone, extent, invalid section);
- every marking is VISUAL-ONLY, carries a stable ID (model.marking_id) and per-property evidence.
Pure: no I/O, no randomness."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from . import conventions as C
from .model import CONTENT_CLASS, LaneTable, boundary_role, marking_id

ARROW_LEN_MM = 5000          # ESTIMATE (BNE research rule 7: ~5 m EU urban); not a national dimension
ARROW_BACK_MM = 15000        # ESTIMATE: arrow tip this far before the stop end of the lane
MIN_PIECE_MM = 300           # pieces shorter than this after clipping are dropped (reported)


@dataclass
class Corridor:
    """Sampled cross-section of one road key: stations s (m, increasing), edges tl > tr (m, t positive left), and a
    validity mask (edge defined and width plausible). zones: [(s_a, s_b, zone_id)] conflict intervals along s."""
    road_key: str
    s: np.ndarray
    tl: np.ndarray
    tr: np.ndarray
    valid: np.ndarray
    zones: list = field(default_factory=list)
    edge_basis: str = "INFERRED"

    def intervals(self, min_len=1.0):
        ok = self.valid.copy()
        for (a, b, _) in self.zones:
            ok &= ~((self.s >= a) & (self.s <= b))
        out, i, n = [], 0, len(ok)
        while i < n:
            if ok[i]:
                j = i
                while j + 1 < n and ok[j + 1]:
                    j += 1
                a, b = float(self.s[i]), float(self.s[j])
                if b - a >= min_len:
                    out.append((a, b))
                i = j + 1
            else:
                i += 1
        return out


def _style(country, role, speed_class):
    """(width_mm, pattern {kind, line_mm, gap_mm}, colour, rule, basis) for a role. speed_class: le50 | 60_80 | ge90."""
    if country == "NO":
        w = C.get("NO", "width_mm", "line_le50" if speed_class == "le50" else "line_ge60_wide")
        col = C.get("NO", "colour", "centre_line" if role == "centre_line" else "default")
        if role == "edge_line":
            return w["value"], {"kind": "solid"}, col["value"], "NO.edge.solid", w["basis"]
        p = C.get("NO", "pattern_mm", "lane_line_le50" if speed_class == "le50" else "lane_line_60_80")
        return w["value"], {"kind": "dashed", "line_mm": p["value"][0], "gap_mm": p["value"][1]}, col["value"], \
            f"NO.{role}.kjorefeltlinje1000.{speed_class}", p["basis"]
    if country == "NL":
        w = C.get("NL", "width_mm", "line_municipal" if speed_class == "le50" else "line_rural")
        col = C.get("NL", "colour", "default")
        if role == "edge_line":
            return w["value"], {"kind": "solid"}, col["value"], "NL.edge.solid", "ESTIMATE"
        p = C.get("NL", "pattern_mm", "centre_urban" if role == "centre_line" else
                  ("lane_line_urban" if speed_class == "le50" else "lane_line_rural"))
        return w["value"], {"kind": "dashed", "line_mm": p["value"][0], "gap_mm": p["value"][1]}, col["value"], \
            f"NL.{role}.{speed_class}", p["basis"]
    raise KeyError(country)


def dash_intervals(a_m, b_m, line_mm, gap_mm, phase_mm=0):
    """Dash s-intervals of a line valid on [a, b], phase anchored at s = 0 of the road key: dash k = [k P + phase,
    k P + phase + L]. Integer-mm arithmetic (exact, deterministic)."""
    a, b = int(round(a_m * 1000)), int(round(b_m * 1000))
    P = line_mm + gap_mm
    k0 = (a - phase_mm - line_mm) // P + 1
    out = []
    k = k0
    while True:
        d0 = k * P + phase_mm
        if d0 >= b:
            break
        lo, hi = max(d0, a), min(d0 + line_mm, b)
        if hi - lo >= MIN_PIECE_MM:
            out.append((lo, hi, lo != d0 or hi != d0 + line_mm))
        k += 1
    return out


def lines(table: LaneTable, cor: Corridor, speed_class="le50", evidence_speed="UNKNOWN", edge_lines=True):
    """Longitudinal markings of one corridor. Returns (markings, report). A marking = dict with (s, t) pieces."""
    fr = table.boundary_fracs()
    n = len(table.lanes)
    rep = {"boundaries": n + 1, "roles": {}, "dropped_short_pieces": 0}
    out = []
    ivals = cor.intervals()
    motor = any(l.type in ("driving", "bus", "turn") for l in table.lanes)
    if not motor:
        edge_lines = False                 # cycle-only road key: no edge lines (ESTIMATE: no primary rule read)
        rep["cycle_track"] = True
    for k in range(n + 1):
        role = boundary_role(table, k)
        rep["roles"][k] = role
        if role is None or (role == "edge_line" and not edge_lines):
            continue
        w_mm, pat, col, rule, basis = _style(table.country, role, speed_class)
        if not motor:
            rule, basis = rule + ".cycle_track", "ESTIMATE (motor-road convention applied to a cycle track)"
        f = fr[k]
        t_b = cor.tl - f * (cor.tl - cor.tr)
        if role == "edge_line":                          # line inside the carriageway, its outer edge at the edge
            off = C.get(table.country, "edge_offset_mm")["value"] / 1000.0 + w_mm / 2000.0
            t_b = t_b - off if k == 0 else t_b + off
        left, right = table.sides(k)
        slot = f"b{k}:{left.lane_id if left else 'edge'}|{right.lane_id if right else 'edge'}"
        for (a, b) in ivals:
            if pat["kind"] == "solid":
                pcs = [(int(round(a * 1000)), int(round(b * 1000)), False)]
            else:
                pcs = dash_intervals(a, b, pat["line_mm"], pat["gap_mm"])
            if not pcs:
                continue
            pieces = []
            for (lo, hi, clipped) in pcs:
                ss = np.r_[np.arange(lo, hi, 500), hi] / 1000.0           # 0.5 m authoring step; drape adds more
                tt = np.interp(ss, cor.s, t_b)
                pieces.append({"s0_mm": lo, "s1_mm": hi, "clipped": clipped, "s": ss, "t": tt})
            mid = marking_id(table.road_key, role, slot, int(round(a * 1000)))
            out.append({
                "marking_id": mid, "type": role, "geometry_kind": "line", "road_key": table.road_key, "slot": slot,
                "s0_mm": int(round(a * 1000)), "s1_mm": int(round(b * 1000)), "width_mm": int(w_mm),
                "pattern": dict(pat, phase_mm=0, anchor="s=0 of road_key") if pat["kind"] != "solid" else pat,
                "colour_class": col, "material_class": "unknown", "retroreflective": "unknown",
                "content_class": CONTENT_CLASS, "rule": rule,
                "separates": [left.direction if left else None, right.direction if right else None],
                "evidence": {"existence": "INFERRED", "type": "INFERRED", "position": cor.edge_basis,
                             "width": basis, "pattern": basis, "colour": basis, "material": "UNKNOWN",
                             "speed_class": evidence_speed},
                "pieces": pieces})
    return out, rep


def arrows(table: LaneTable, cor: Corridor, end: str):
    """Turn arrows from observed turn:lanes tokens, one per lane, tip ARROW_BACK_MM before the conflict zone at the
    lane's downstream end. end: 'high' (forward lanes reach the zone at large s) or 'low'. Outline in (s, t)."""
    ivals = cor.intervals()
    if not ivals:
        return []
    fr = table.boundary_fracs()
    out = []
    for i, lane in enumerate(table.lanes):
        if not lane.turn or lane.direction not in ("forward", "backward"):
            continue
        downstream_high = lane.direction == "forward"
        if (end == "high") != downstream_high:
            continue
        sgn = 1.0 if downstream_high else -1.0
        s_end = ivals[-1][1] if downstream_high else ivals[0][0]
        tip = s_end - sgn * ARROW_BACK_MM / 1000.0
        tail = tip - sgn * ARROW_LEN_MM / 1000.0
        tc = float(np.interp(0.5 * (tip + tail), cor.s, cor.tl - 0.5 * (fr[i] + fr[i + 1]) * (cor.tl - cor.tr)))
        code = lane.turn.replace(";", "_") or "none"
        if code in ("none", ""):
            continue
        # simple straight-arrow outline (shaft 0.15 m, head 0.6 m wide, 1.2 m long): ESTIMATE shape, code carries
        # the semantic; a consumer draws the national glyph from the code
        L = ARROW_LEN_MM / 1000.0
        sh, hw, hl = 0.075, 0.30, 1.2
        u = np.array([0, L - hl, L - hl, L, L - hl, L - hl, 0])
        v = np.array([sh, sh, hw, 0, -hw, -sh, -sh])
        ss = tail + sgn * u
        tt = tc + sgn * v
        mid = marking_id(table.road_key, "arrow", f"lane{lane.lane_id}:{code}", int(round(tip * 1000)))
        out.append({"marking_id": mid, "type": "arrow", "geometry_kind": "symbol", "road_key": table.road_key,
                    "slot": f"lane{lane.lane_id}", "symbol_code": code, "direction": lane.direction,
                    "s0_mm": int(round(min(tip, tail) * 1000)), "s1_mm": int(round(max(tip, tail) * 1000)),
                    "width_mm": 600, "colour_class": "white", "material_class": "unknown",
                    "retroreflective": "unknown", "content_class": CONTENT_CLASS, "rule": "osm.turn:lanes",
                    "evidence": {"existence": "INFERRED", "type": "OBSERVED", "position": "PROCEDURAL",
                                 "shape": "PROCEDURAL", "colour": "INFERRED"},
                    "pieces": [{"s0_mm": int(round(min(tip, tail) * 1000)), "s1_mm": int(round(max(tip, tail) * 1000)),
                                "clipped": False, "s": ss, "t": tt, "closed": True}]})
    return out
