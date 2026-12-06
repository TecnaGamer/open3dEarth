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
EDGE_CLEAR_MM = 10           # ESTIMATE: clearance of an edge line whose offset convention is UNKNOWN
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
    # INT-3: dash phase anchor. origin_mm = position of local s = 0 on the road key's SOURCE linear measure (OSM way
    # first node, NVDB veglenkesekvens position 0); dashes sit at k * P on that measure (crop/tile independent)
    origin_mm: int = 0
    anchor: str = "s=0 of road_key"

    def phase_mm(self, period_mm):
        return (-int(self.origin_mm)) % int(period_mm)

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


@dataclass
class Ctx:
    """Convention context for one road key. Unknown fields stay None: the style lookup then returns None (no marking,
    reported as an 'unknown-convention' boundary state) instead of guessing."""
    country: str
    speed_class: str = "le50"            # le50 | 60_80 | ge90 (from OSM maxspeed / sign data)
    speed_kmh: int = None
    road_category: str = None            # NL: stroomweg | gebiedsontsluitingsweg | erftoegangsweg_I | erftoegangsweg_II
    built_up: bool = None                # NL: bebouwde kom (None = unknown)
    nl_mode: str = "crow"                # crow | measured_one_road (use the Vasteland aerial measurement as fallback)
    structure: str = None                # None | bridge | tunnel
    paved_mm: int = None                 # median carriageway width (filled by lines())
    lane_mm: int = None                  # paved / motor lanes (filled by lines())
    motor: bool = True


def _lab(*recs):
    return "+".join(sorted({C.label(r) for r in recs}))


def _mk(width, pat, colour, rule, w_rec, p_rec, c_rec, code=None):
    p = {"kind": "solid"} if pat == "solid" else {"kind": "dashed", "line_mm": pat[0], "gap_mm": pat[1]}
    return {"width_mm": int(width), "pattern": p, "colour": colour, "rule": rule, "code": code,
            "labels": {"width": _lab(*w_rec), "pattern": _lab(*p_rec), "colour": _lab(*c_rec)}}


_NO_CODE = {"centre_line": "1000", "lane_line": "1000", "turn_lane_line": "1008", "bus_lane_line": "1008",
            "cycle_lane_line": "1008", "junction_guide_line": "1010"}


def _no_width(ctx, band_rule=True):
    """(value_mm, [records]) by N302 Table 3.1-1 width rule: 0.10 base; 0.15 where >=60 km/h, lane >= 3.25 m and
    paved >= 7.5 m; >=90 km/h lines 0.15. Unknown lane/paved width -> base (conservative), flagged by the records."""
    base, wide, rule, g90 = (C.get("NO", "width_mm", k) for k in ("base", "wide", "wide_rule", "ge90_line"))
    if ctx.speed_class == "ge90":
        return g90["value"], [g90]
    r = rule["value"]
    if ctx.speed_class == "60_80" and ctx.lane_mm is not None and ctx.paved_mm is not None \
            and ctx.lane_mm >= r["min_lane_mm"] and ctx.paved_mm >= r["min_paved_mm"]:
        return wide["value"], [wide, rule]
    return base["value"], [base, rule]


def _style(country, role, ctx):
    """(style | None, reason). style: width_mm, pattern {kind[, line_mm, gap_mm]}, colour, rule, labels {width, pattern,
    colour} ('evidence/verified' of the registry records used). None + reason when no value is known (never guessed)."""
    sc = ctx.speed_class
    if country == "NO":
        white = C.get("NO", "colour", "other")
        yellow = C.get("NO", "colour", "opposing_flows")
        if role == "edge_line":
            w, wr = _no_width(ctx)
            narrow = ctx.paved_mm is not None and ctx.paved_mm < C.get("NO", "centre_line_min_paved_mm")["value"]
            if narrow:                       # two-way road too narrow for a centre line: dashed edge line 1012.2
                p = C.get("NO", "pattern_mm", "1012.2", sc)
                if p["value"] is None:
                    return None, "NO 1012.2 pattern unknown at this speed band"
                return _mk(w, p["value"], white["value"], f"NO.1012.2.{sc}", wr, [p], [white], "1012.2"), ""
            sol = C.get("NO", "solid_codes", "1012.1")
            return _mk(w, "solid", white["value"], f"NO.1012.1.{sc}", wr, [sol], [white], "1012.1"), ""
        code = _NO_CODE.get(role)
        if code is None:
            return None, f"no NO code for role {role}"
        if role == "centre_line" and ctx.motor and ctx.paved_mm is not None \
                and ctx.paved_mm < C.get("NO", "centre_line_min_paved_mm")["value"]:
            return None, "suppressed: paved width < 6.0 m (N302: marked as one-lane road, no centre line)"
        p = C.get("NO", "pattern_mm", code, sc)
        if p["value"] is None:
            return None, f"NO {code} pattern unknown"
        w, wr = _no_width(ctx)
        if code == "1008" and sc != "60_80":
            sw = C.get("NO", "width_mm", "skillelinje_le50")
            w, wr = sw["value"], [sw]
        col = yellow if role == "centre_line" else white
        return _mk(w, p["value"], col["value"], f"NO.{code}.{sc}", wr, [p], [col], code), ""
    if country == "NL":
        cat = ctx.road_category
        if cat is None:
            return None, "NL road category unknown (EHK decides edge/centre/lane lines)"
        node = C.REGISTRY["NL"]["category"].get(cat)
        if node is None:
            return None, f"unknown NL category {cat}"
        if cat == "gebiedsontsluitingsweg":
            if ctx.built_up is None:
                return None, "NL built-up status unknown"
            node = node["built_up" if ctx.built_up else "outside"]
        r = {"turn_lane_line": "lane_line"}.get(role, role)
        ent = node.get(r)
        if ent is None:
            return None, f"no NL table entry for role {role}"
        white = C.get("NL", "colour", "default")
        pr, wr = ent["pattern"], ent["width_mm"]
        if pr["value"] == "none":
            return None, f"none: category {cat} has no {r} (EHK)"
        floor = C.get("NL", "width_floor_mm")
        if pr["value"] is None and ctx.nl_mode == "measured_one_road" and cat == "gebiedsontsluitingsweg" \
                and ctx.built_up and r in ("lane_line", "edge_line"):
            m = C.REGISTRY["NL"]["measured_one_road"]
            mp = m["grid_equivalent_lane_pattern_mm"] if r == "lane_line" else m["vasteland_edge_lines"]
            st = _mk(floor["value"], mp["value"], white["value"], f"NL.{cat}.built_up.{r}.measured_one_road",
                     [dict(floor, evidence=C.EST)], [mp], [white])
            st["labels"]["width"] = "ESTIMATE/BABW-minimum-0.10m-used-as-placeholder"
            return st, ""
        if pr["value"] is None:
            return None, f"unknown-convention: NL {cat} {r} pattern"
        if wr["value"] is None:
            return None, f"unknown-convention: NL {cat} {r} width"
        return _mk(wr["value"], pr["value"], white["value"], f"NL.{cat}.{r}", [wr], [pr], [white]), ""
    raise KeyError(country)


def arrow_length_mm(country, speed_kmh):
    """(mm, label): 5.0 m at <= 60 km/h, 7.5 m at >= 70 (N302 Fig 3.4-1; CROW 7.3.2.1.2: REPORTED-UNVERIFIED);
    unknown speed or 61-69 km/h -> 5.0 m flagged ESTIMATE."""
    t = C.get(country, "arrow_length_mm", "le60" if speed_kmh is not None and speed_kmh <= 60 else "ge70") \
        if speed_kmh is not None and (speed_kmh <= 60 or speed_kmh >= 70) else None
    if t is None:
        return ARROW_LEN_MM, "ESTIMATE/speed unknown or 61-69 km/h"
    return t["value"], C.label(t)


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


def _boundary_t(cor, fr, k, interpolate=False):
    """t of lane boundary k along cor.s. interpolate: edges taken from valid stations only (used across a conflict
    zone where the corridor is not valid)."""
    tl, tr = cor.tl, cor.tr
    if interpolate and cor.valid.any():
        tl = np.interp(cor.s, cor.s[cor.valid], cor.tl[cor.valid])
        tr = np.interp(cor.s, cor.s[cor.valid], cor.tr[cor.valid])
    return tl - fr[k] * (tl - tr)


def _provenance(table, k):
    """Edge boundaries sit on the delivered outline: rule-derived. Interior boundaries rest on lane width shares:
    geometrically-inferred unless every lane width is observed."""
    if k in (0, len(table.lanes)):
        return "rule-derived"
    return "rule-derived" if all(l.evidence.get("width") == "OBSERVED" for l in table.lanes) \
        else "geometrically-inferred"


def _row(table, cor, role, k, slot, left, right, style, a, b, pcs_mm, t_b, basis_pos, evidence_speed, prov,
         extra_ev=None):
    pieces = []
    for (lo, hi, clipped) in pcs_mm:
        ss = np.r_[np.arange(lo, hi, 500), hi] / 1000.0           # 0.5 m authoring step; drape adds more
        tt = np.interp(ss, cor.s, t_b)
        pieces.append({"s0_mm": lo, "s1_mm": hi, "clipped": clipped, "s": ss, "t": tt})
    pat = style["pattern"]
    lb = style["labels"]
    ev = {"existence": "INFERRED", "type": "INFERRED", "position": basis_pos, "width": lb["width"],
          "pattern": lb["pattern"], "colour": lb["colour"], "material": "UNKNOWN", "speed_class": evidence_speed}
    ev.update(extra_ev or {})
    return {"marking_id": marking_id(table.road_key, role, slot, int(round(a * 1000))), "type": role,
            "geometry_kind": "line", "road_key": table.road_key, "slot": slot,
            "s0_mm": int(round(a * 1000)), "s1_mm": int(round(b * 1000)), "width_mm": int(style["width_mm"]),
            "pattern": dict(pat, phase_mm=cor.phase_mm(pat["line_mm"] + pat["gap_mm"]), anchor=cor.anchor,
                            origin_mm=int(cor.origin_mm)) if pat["kind"] != "solid" else pat,
            "colour_class": style["colour"], "material_class": "unknown", "retroreflective": "unknown",
            "content_class": CONTENT_CLASS, "rule": style["rule"],
            "separates": [left.direction if left else None, right.direction if right else None],
            "provenance": prov, "confirms_topology": False, "national_code": style.get("code"),
            "evidence": ev, "pieces": pieces}


def lines(table: LaneTable, cor: Corridor, speed_class="le50", evidence_speed="UNKNOWN", edge_lines=True, ctx=None,
          guide_lines=False):
    """Longitudinal markings of one corridor. Returns (markings, report). A marking = dict with (s, t) pieces.
    report['boundary_states'][k] is the ONE state of every lane boundary: marked | none:<why> | suppressed:<why> |
    unknown-convention:<why> (DESIGN_MARK1 MARK-2: no boundary is silently dropped).
    Conflict areas (cor.zones): longitudinal lines stop at the zone boundary; guide_lines=True adds SEPARATE
    junction_guide_line features through each zone (NO 1010 / NL 1-1), provenance geometrically-inferred."""
    ctx = ctx or Ctx(table.country, speed_class)
    if ctx.country != table.country:
        raise ValueError("ctx.country != lane table country")
    fr = table.boundary_fracs()
    n = len(table.lanes)
    rep = {"boundaries": n + 1, "roles": {}, "dropped_short_pieces": 0, "boundary_states": {}, "warnings": []}
    out = []
    ivals = cor.intervals()
    motor = any(l.type in ("driving", "bus", "turn") for l in table.lanes)
    ctx.motor = motor
    nm = max(1, sum(1 for l in table.lanes if l.type in ("driving", "bus", "turn")))
    if cor.valid.any():
        ctx.paved_mm = int(round(1000 * float(np.median((cor.tl - cor.tr)[cor.valid]))))
        ctx.lane_mm = ctx.paved_mm // nm
    if not motor:
        edge_lines = False                 # cycle-only road key: no edge lines (ESTIMATE: no primary rule read)
        rep["cycle_track"] = True
    rep["paved_mm"], rep["lane_mm"] = ctx.paved_mm, ctx.lane_mm
    for k in range(n + 1):
        role = boundary_role(table, k)
        rep["roles"][k] = role
        if role is None:
            rep["boundary_states"][k] = "none:no marking by lane topology"
            continue
        if role == "edge_line" and not edge_lines:
            rep["boundary_states"][k] = "none:edge lines disabled by caller"
            continue
        style, why = _style(table.country, role, ctx)
        if style is None:
            tag = "suppressed" if why.startswith("suppressed") else ("none" if why.startswith("none") else
                                                                     "unknown-convention")
            rep["boundary_states"][k] = f"{tag}:{why}"
            continue
        rule, extra = style["rule"], {}
        if not motor:
            style = dict(style, rule=rule + ".cycle_track",
                         labels={**style["labels"], "pattern": "ESTIMATE/motor-road convention on a cycle track"})
        if ctx.structure == "tunnel" and table.country == "NO" and role == "centre_line":
            rep["warnings"].append("NO two-way tunnel: N302 forbids 1000 as centre line; replacement code unresolved "
                                   "(REPORTED-UNVERIFIED): emitted 1000 flagged")
            extra["structure_exception"] = "NO tunnel two-way: 1000 not allowed (code unresolved)"
        f = fr[k]
        t_b = cor.tl - f * (cor.tl - cor.tr)
        basis_pos = cor.edge_basis
        if role == "edge_line":
            w_mm = style["width_mm"]
            if table.country == "NO":                    # N302: line CENTRE >= 0.25 m from the asphalt edge
                o = C.get("NO", "edge_line_centre_from_asphalt_mm")
                off = o["value"] / 1000.0
                extra["edge_offset"] = C.label(o)
            else:
                o = C.get("NL", "edge_line_offset_mm")
                if o["value"] is None:                   # UNKNOWN convention: geometry-only placement
                    off = w_mm / 2000.0 + EDGE_CLEAR_MM / 1000.0
                    extra["edge_offset"] = (f"ESTIMATE/UNKNOWN-convention: outer edge {EDGE_CLEAR_MM} mm inside the "
                                            "delivered carriageway edge (clearance for outline noise, not a rule)")
                else:
                    off = o["value"] / 1000.0
                    extra["edge_offset"] = C.label(o)
            t_b = t_b - off if k == 0 else t_b + off
        left, right = table.sides(k)
        slot = f"b{k}:{left.lane_id if left else 'edge'}|{right.lane_id if right else 'edge'}"
        pat = style["pattern"]
        prov = _provenance(table, k)
        emitted = 0
        for (a, b) in ivals:
            if pat["kind"] == "solid":
                pcs = [(int(round(a * 1000)), int(round(b * 1000)), False)]
            else:
                pcs = dash_intervals(a, b, pat["line_mm"], pat["gap_mm"], cor.phase_mm(pat["line_mm"] + pat["gap_mm"]))
            if not pcs:
                continue
            out.append(_row(table, cor, role, k, slot, left, right, style, a, b, pcs, t_b, basis_pos,
                            evidence_speed, prov, extra))
            emitted += 1
        rep["boundary_states"][k] = "marked" if emitted else "none:no valid interval"
        if guide_lines and role in ("lane_line", "centre_line", "turn_lane_line") and cor.zones:
            out += _guide(table, cor, ctx, k, role, slot, left, right, fr, evidence_speed, rep)
    return out, rep


def _guide(table, cor, ctx, k, role, slot, left, right, fr, evidence_speed, rep):
    """Separate junction_guide_line features through conflict zones (N302 1010 1/1; CROW 1-1). Never replaces the
    lane line: that one stops at the zone boundary. Position = the boundary interpolated from the valid flanks."""
    country = table.country
    if country == "NO":
        code = "1010"
        p = C.get("NO", "pattern_mm", "1010", ctx.speed_class)
        w, wr = _no_width(ctx)
        col = C.get("NO", "colour", "opposing_flows" if role == "centre_line" else "other")
        style = _mk(w, p["value"], col["value"], f"NO.1010.{ctx.speed_class}", wr, [p], [col], "1010")
    else:
        p = C.get("NL", "junction", "guide_line_pattern")
        floor = C.get("NL", "width_floor_mm")
        col = C.get("NL", "colour", "default")
        style = _mk(floor["value"], p["value"], col["value"], "NL.junction_guide_1-1", [floor], [p], [col])
        style["labels"]["width"] = "ESTIMATE/BABW-minimum-0.10m-used-as-placeholder"
    t_b = _boundary_t(cor, fr, k, interpolate=True)
    res = []
    for (za, zb, zid) in cor.zones:
        # same integer-mm truncation as the product's junction_zones (proto: int(a * 1000)): piece within zone
        a, b = max(int(za * 1000), int(cor.s[0] * 1000)) / 1000.0, min(int(zb * 1000), int(cor.s[-1] * 1000)) / 1000.0
        if b - a < 1.0:
            continue
        gp = style["pattern"]
        pcs = dash_intervals(a, b, gp["line_mm"], gp["gap_mm"], cor.phase_mm(gp["line_mm"] + gp["gap_mm"]))
        if not pcs:
            continue
        gslot = f"{slot}@{zid}"
        row = _row(table, cor, "junction_guide_line", k, gslot, left, right, style, a, b, pcs, t_b, "INFERRED",
                   evidence_speed, "geometrically-inferred", {"zone": zid, "continues": role})
        res.append(row)
    return res


def _arrow_colour(country):
    """Registry record of the arrow colour (white = the non-opposing-flow / default marking colour), so the colour
    label follows the verified-values rule like every other value (INT-3, M3-R-05)."""
    return C.get("NO", "colour", "other") if country == "NO" else C.get("NL", "colour", "default")


def arrows(table: LaneTable, cor: Corridor, end: str, speed_kmh=None):
    """Turn arrows from observed turn:lanes tokens, one per lane, tip ARROW_BACK_MM before the conflict zone at the
    lane's downstream end. end: 'high' (forward lanes reach the zone at large s) or 'low'. Outline in (s, t)."""
    ivals = cor.intervals()
    if not ivals:
        return []
    fr = table.boundary_fracs()
    out = []
    alen, alab = arrow_length_mm(table.country, speed_kmh)
    for i, lane in enumerate(table.lanes):
        if not lane.turn or lane.direction not in ("forward", "backward"):
            continue
        downstream_high = lane.direction == "forward"
        if (end == "high") != downstream_high:
            continue
        sgn = 1.0 if downstream_high else -1.0
        s_end = ivals[-1][1] if downstream_high else ivals[0][0]
        tip = s_end - sgn * ARROW_BACK_MM / 1000.0
        tail = tip - sgn * alen / 1000.0
        # INT-3: the whole arrow must lie on ONE valid corridor interval (invalid stations carry tl = tr = 0: an arrow
        # there collapsed onto t = 0 and stacked with the other lanes' arrows - found by the release overlap check)
        lo_, hi_ = min(tip, tail), max(tip, tail)
        if not any(a_ <= lo_ and hi_ <= b_ for a_, b_ in ivals):
            continue
        tc = float(np.interp(0.5 * (tip + tail), cor.s, cor.tl - 0.5 * (fr[i] + fr[i + 1]) * (cor.tl - cor.tr)))
        code = lane.turn.replace(";", "_") or "none"
        if code in ("none", ""):
            continue
        # simple straight-arrow outline (shaft 0.15 m, head 0.6 m wide, 1.2 m long): ESTIMATE shape, code carries
        # the semantic; a consumer draws the national glyph from the code
        L = alen / 1000.0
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
                    "retroreflective": "unknown", "content_class": CONTENT_CLASS, "rule": "osm.turn:lanes", "provenance": "rule-derived", "confirms_topology": False,
                    "evidence": {"existence": "INFERRED", "type": "OBSERVED", "position": "PROCEDURAL",
                                 "shape": "PROCEDURAL", "colour": C.label(_arrow_colour(table.country)),
                                 "width": "ESTIMATE/arrow glyph width 0.6 m (shape estimate; the code carries the semantic)",
                                 "length": alab},
                    "pieces": [{"s0_mm": int(round(min(tip, tail) * 1000)), "s1_mm": int(round(max(tip, tail) * 1000)),
                                "clipped": False, "s": ss, "t": tt, "closed": True}]})
    return out
