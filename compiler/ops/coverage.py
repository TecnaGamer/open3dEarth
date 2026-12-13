"""TERRAIN-5 (review TERRAIN-4 item 2): what the OSM acquisition of a region PROVES about structures (bridges, tunnels, covered ways, rail, man_made).

A stroke is refused near structures; that refusal is only worth something where the structure query was COMPLETE. Completeness is not assumed
from the region box: it is derived from the acquisition's own record (the sidecar's `source_urls_or_queries`, bound to the payload by the sidecar
sha256 that `sources.open_input` verifies), parsed with a deliberately tiny Overpass QL grammar. Anything this module does not recognise proves
NOTHING (fail closed: no coverage, every stroke refused).

Proof rules. The survey (`sources_no._structural`) treats an element as structural when it has a bridge / tunnel / covered tag, a layer or location
tag, man_made bridge / tunnel, `bridge:structure` or `tunnel:name`. A query covers an element type when it either lists every element of that type in
the box (`way(bbox)`), or has one UNFILTERED-BY-OTHER-TAGS statement for every one of those triggers (single-filter statements only: a statement
with a second filter returns a subset and proves nothing). Elements are returned with `out body geom` / `out geom` (complete geometry, also the part
outside the box). All statements of all queries must share one WGS84 box; the covered area is that box converted to region millimetres and
shrunk to the inscribed axis-aligned rectangle (with 2 m of slack: WGS 84 to ETRS89 is a sub-metre ESTIMATE).

What the checked-in acquisitions cover (LOCAL, from the sidecars): the Fells Point OSM file (node+way+relation(bbox), body geom) covers every
class over its box; the Bergen file (building, highway, bridge, tunnel, waterway, natural, railway, man_made=pier, ...) has no layer / covered / location /
man_made=bridge statements, so it proves NOTHING and every stroke is refused there."""
from __future__ import annotations

import re

_STMT = re.compile(r'^(node|way|relation)((?:\[[^\[\]]*\])*)\(\s*([-0-9.]+)\s*,\s*([-0-9.]+)\s*,\s*([-0-9.]+)\s*,\s*([-0-9.]+)\s*\)$')
_FILT = re.compile(r'^\["([^"\[\]]+)"(?:="([^"\[\]]*)")?\]$')
_OUT = re.compile(r'out\s+(?:body\s+)?geom\s*;?$')
TRIGGER_KEYS = ("bridge", "tunnel", "covered", "layer", "location", "bridge:structure", "tunnel:name")


def _parse_query(q: str):
    """-> ({"node"|"way"|"relation": [(filters tuple, )...]}, bbox (s, w, n, e)) or (None, why)"""
    if "data=" not in q:
        return None, "not an Overpass POST"
    body = q.split("data=", 1)[1].strip()
    m = re.match(r'^\[out:json\](?:\[timeout:\d+\])?;\((.*)\);(out[^;]*;?)$', body, re.S)
    if not m or not _OUT.match(m.group(2).strip()):
        return None, "unrecognised query form or output (complete geometry needed)"
    stmts = [s for s in m.group(1).split(";") if s.strip()]
    out, box = {"node": [], "way": [], "relation": []}, None
    for s in stmts:
        mm = _STMT.match(s.strip())
        if not mm:
            return None, "unrecognised statement"
        b = tuple(float(v) for v in mm.groups()[2:])
        if box is None:
            box = b
        elif box != b:
            return None, "statements use different boxes"
        raw = re.findall(r'\[[^\[\]]*\]', mm.group(2))
        fl = tuple(_FILT.match(f).groups() for f in raw if _FILT.match(f))
        if len(fl) != len(raw):
            return None, "unrecognised filter (regex / negation)"
        out[mm.group(1)].append(fl)
    return (out, box) if box else (None, "no statements")


def _proves(stmts: list) -> bool:
    if any(len(f) == 0 for f in stmts):
        return True                                   # everything of this element type in the box
    got = {f[0][0] if len(f[0]) and f[0][1] is None else None for f in stmts if len(f) == 1}
    man = {f[0][1] for f in stmts if len(f) == 1 and f[0][0] == "man_made"}
    man_ok = ("man_made" in {f[0][0] for f in stmts if len(f) == 1 and f[0][1] is None}) or {"bridge", "tunnel"} <= man
    return all(k in got for k in TRIGGER_KEYS) and man_ok


def structure_coverage(sidecar: dict, epsg: int) -> tuple:
    """-> (box_mm (x0, y0, x1, y1) integer region millimetres | None, reason). None = the acquisition does not prove structure coverage."""
    qs = (sidecar or {}).get("source_urls_or_queries")
    if not isinstance(qs, list) or not qs or not all(isinstance(q, str) for q in qs):
        return None, "the acquisition sidecar declares no query"
    parsed = []
    for q in qs:
        r, b = _parse_query(q)
        if r is None:
            return None, f"the acquisition query is not understood ({b})"
        parsed.append((r, b))
    if len({b for _, b in parsed}) != 1:
        return None, "the acquisition queries use different boxes"
    for t in ("node", "way", "relation"):
        merged = [f for r, _ in parsed for f in r[t]]
        if not _proves(merged) if merged else True:
            return None, f"the acquisition query does not list every structural {t} (layer / covered / location / man_made bridge or tunnel are missing)"
    s, w, n, e = parsed[0][1]
    import numpy as np
    from ..real.sources_no import LonLatToRegion
    conv = LonLatToRegion(int(epsg))
    t = np.linspace(0.0, 1.0, 21)

    def line(a, b):
        return conv([{"lat": a[0] + (b[0] - a[0]) * u, "lon": a[1] + (b[1] - a[1]) * u} for u in t])
    south, north, west, east = line((s, w), (s, e)), line((n, w), (n, e)), line((s, w), (n, w)), line((s, e), (n, e))
    x0, x1 = float(west[:, 0].max()) + 2.0, float(east[:, 0].min()) - 2.0
    y0, y1 = float(south[:, 1].max()) + 2.0, float(north[:, 1].min()) - 2.0
    if x1 <= x0 or y1 <= y0:
        return None, "the acquisition box is empty after conversion"
    return (int(np.ceil(x0 * 1000)), int(np.ceil(y0 * 1000)), int(np.floor(x1 * 1000)), int(np.floor(y1 * 1000))), "ok"
