"""MARK-1 lane tables from sources. Pure parsers; each lane property carries its evidence label.

NVDB feltoversikt (Statens vegvesen product spec 616 s4.2.4 citing Handbok V830, PUBLISHED): lanes are numbered from
the middle of the road outward to each side; odd numbers run WITH the link direction (veglenkeretning), even numbers
AGAINST it. Suffixes: H1/H2 right-turn, V1/V2 left-turn lanes of the through lane given by the leading digit; R
reversible; K bus (kollektivfelt); K+ sambruksfelt; S bicycle lane; B toll extra lane (obsolete).
OSM: lanes, lanes:forward/backward, oneway, turn:lanes[:forward|:backward], cycleway:{right,left,both}=lane,
lane_markings=no (ODbL; community-observed)."""
from __future__ import annotations

import re

from .model import Lane, LaneTable

_CODE = re.compile(r"^(\d+)(K\+|K|S|R|B|H\d+|V\d+)?$")
NOMINAL_W_MM = {"driving": 3000, "bus": 3250, "turn": 3000, "bicycle": 1500, "parking": 2000}   # ESTIMATE shares


def _fracs(types, total_w_mm=None):
    """Width shares: equal for same-type lanes; type nominal widths (ESTIMATE) when types differ."""
    w = [NOMINAL_W_MM.get(t, 3000) for t in types]
    if len(set(types)) == 1:
        w = [1] * len(types)
    s = float(sum(w))
    out = [x / s for x in w]
    out[-1] = 1.0 - sum(out[:-1])
    return out


def from_nvdb(road_key: str, feltoversikt: str, link_along_s: bool, country="NO"):
    """feltoversikt e.g. '1,2' or '1#2#3S#4K' -> LaneTable ordered left -> right of +s. link_along_s: the NVDB link
    direction agrees with +s of the reference line (DEDUCED by the caller from geometry)."""
    codes = [c for c in re.split(r"[,#]", feltoversikt or "") if c]
    if not codes:
        return None
    parsed = []
    for c in codes:
        m = _CODE.fullmatch(c)
        if not m:
            raise ValueError(f"{road_key}: unknown NVDB lane code {c!r}")
        n, suf = int(m.group(1)), (m.group(2) or "")
        typ = {"K": "bus", "K+": "bus", "S": "bicycle", "R": "driving", "B": "driving"}.get(suf, "driving")
        if suf[:1] in ("H", "V"):
            typ = "turn"
        with_link = (n % 2 == 1)
        fwd = with_link == link_along_s
        direction = "both" if suf == "R" else ("forward" if fwd else "backward")
        # lateral rank from the middle outward; turn lanes sit next to their through lane (V inside, H outside)
        rank = (n + 1) // 2 * 10 + ({"V": -5, "H": 5}.get(suf[:1], 0)) + (int(suf[1:]) if suf[:1] in "HV" and suf[1:] else 0)
        right_side = (with_link == link_along_s)       # right-hand traffic: forward lanes right of +s
        parsed.append((right_side, rank, typ, direction, c))
    left = sorted([p for p in parsed if not p[0]], key=lambda p: -p[1])    # outermost left first
    right = sorted([p for p in parsed if p[0]], key=lambda p: p[1])        # innermost right first
    seq = left + right
    fr = _fracs([p[2] for p in seq])
    lanes = []
    nl = len(left)
    for i, (p, f) in enumerate(zip(seq, fr)):
        lid = (nl - i) if i < nl else -(i - nl + 1)
        lanes.append(Lane(lid, p[2], p[3], f, {"existence": "OBSERVED", "type": "OBSERVED", "direction": "DEDUCED",
                                              "width": "INFERRED"}))
    return LaneTable(road_key, lanes, country, "right", f"no.nvdb.feltoversikt:{feltoversikt}",
                     {"count": "OBSERVED", "order": "OBSERVED", "widths": "INFERRED (nominal shares)"})


def _count(v):
    try:
        return int(str(v).split(";")[0])
    except (TypeError, ValueError):
        return None


def from_osm(road_key: str, tags: dict, way_along_s: bool, country: str):
    """OSM lane tags -> LaneTable (left -> right of +s) or None when the way says there are no lane markings or no
    usable count. Returns (table, notes)."""
    notes = []
    if tags.get("lane_markings") == "no":
        return None, ["lane_markings=no (OBSERVED absence)"]
    n = _count(tags.get("lanes"))
    oneway = tags.get("oneway") in ("yes", "1", "true", "-1")
    rev = tags.get("oneway") == "-1"
    if not n:
        return None, ["no lanes tag"]
    if oneway:
        fwd_n, bwd_n = n, 0
        ev_dir = "OBSERVED"
    else:
        f, b = _count(tags.get("lanes:forward")), _count(tags.get("lanes:backward"))
        if f is not None and b is not None:
            fwd_n, bwd_n, ev_dir = f, b, "OBSERVED"
        elif n % 2 == 0:
            fwd_n = bwd_n = n // 2
            ev_dir = "INFERRED"
        else:
            fwd_n, bwd_n, ev_dir = (n + 1) // 2, n // 2, "INFERRED"
            notes.append("odd two-way lane count split forward-heavy (INFERRED)")
    # map OSM forward to +s
    way_fwd_is_s = way_along_s != rev
    s_fwd, s_bwd = (fwd_n, bwd_n) if way_fwd_is_s else (bwd_n, fwd_n)
    tl_f = (tags.get("turn:lanes:forward") or (tags.get("turn:lanes") if oneway else None) or "").split("|")
    tl_b = (tags.get("turn:lanes:backward") or "").split("|")
    if not way_fwd_is_s:
        tl_f, tl_b = tl_b, tl_f
    types, dirs, turns = [], [], []
    # left of +s: backward lanes, listed outermost-left first; OSM turn:lanes:backward is left-to-right in ITS travel
    # direction, which, seen along +s, is right-to-left: lane j (its left) is next to the centre
    for j in range(s_bwd):
        k = s_bwd - 1 - j            # outermost first
        types.append("driving"); dirs.append("backward")
        turns.append(tl_b[k] if len(tl_b) == s_bwd else "")
    for j in range(s_fwd):            # right of +s: forward lanes left-to-right (OSM order)
        types.append("driving"); dirs.append("forward")
        turns.append(tl_f[j] if len(tl_f) == s_fwd else "")
    cw = {side: tags.get(f"cycleway:{side}") or tags.get("cycleway:both") for side in ("left", "right")}
    if cw["right"] == "lane":
        types.append("bicycle"); dirs.append("forward"); turns.append("")
    if cw["left"] == "lane" and not oneway:
        types.insert(0, "bicycle"); dirs.insert(0, "backward"); turns.insert(0, "")
    fr = _fracs(types)
    nl = sum(1 for d in dirs if d == "backward")
    lanes = []
    for i, (t, d, tu, f) in enumerate(zip(types, dirs, turns, fr)):
        lid = (nl - i) if i < nl else -(i - nl + 1)
        lanes.append(Lane(lid, t, d, f, {"existence": "OBSERVED", "type": "OBSERVED", "direction": ev_dir,
                                        "width": "INFERRED"}, tu))
    return LaneTable(road_key, lanes, country, "right", "osm:" + ",".join(
        f"{k}={tags[k]}" for k in sorted(tags) if "lane" in k or k in ("oneway", "cycleway:right", "cycleway:left",
                                                                        "cycleway:both")),
        {"count": "OBSERVED", "widths": "INFERRED (nominal shares)", "direction": ev_dir}), notes
