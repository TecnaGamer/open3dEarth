"""MARK-2 (US): road markings from OSM tags, opt-in `--us-markings <overpass.json>` (DESIGN_MARK2.md).

ONE owner of US paint in the adapter. Rules are data (us_markings_rules.json, cited to MARK-1 section 5 / MUTCD);
every marking is INFERRED (OSM tag + rule) and visual only: flat strips draped on the released `road`-class surface,
lifted like the release markings, no collision. Nothing here runs without the option.

Pure parts (`parse_osm`, `plan`, `validate_rules`, `validate_marking`) take plain data so tests can use fixtures;
`USMarkings` binds them to a Release (identity check, georeference, kerb offsets, draping).
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import numpy as np

from . import check as CK

RULES_FILE = Path(__file__).with_name("us_markings_rules.json")
RULES_KIND = "o3e-us-markings-rules@1"
CAR = ("primary", "primary_link", "secondary", "secondary_link", "tertiary", "tertiary_link", "unclassified",
       "residential", "living_street", "service")
PARK_YES = ("lane", "street_side", "yes", "parallel", "diagonal", "perpendicular")
ORIENT = ("parallel", "diagonal", "perpendicular")
MARKED_STYLES = ("lines", "ladder", "ladder:skewed", "zebra", "yes")
EPS = 1e-6


class USMarkingsError(ValueError):
    pass


# ---- rules -------------------------------------------------------------------------------------------------------------
def load_rules(path=RULES_FILE) -> dict:
    raw = Path(path).read_bytes()
    R = json.loads(raw)
    if R.get("kind") != RULES_KIND:
        raise USMarkingsError(f"{path}: kind is not {RULES_KIND}")
    bad = validate_rules(R)
    if bad:
        raise USMarkingsError(f"rule table invalid: {bad}")
    R["_sha256"] = hashlib.sha256(raw).hexdigest()
    return R


def _v(R, k):
    return R["values"][k]["value"]


def validate_rules(R) -> list:
    """Every value inside its PUBLISHED/ESTIMATE range, and the relational MUTCD limits (MARK-1 5)."""
    out = []
    for k, e in sorted(R["values"].items()):
        lo, hi = e["range"]
        if not (lo - EPS <= e["value"] <= hi + EPS):
            out.append(f"{k}={e['value']} outside [{lo}, {hi}]")
    v = lambda k: _v(R, k)
    for w in ("line_width_local_m", "line_width_arterial_m"):
        if v("double_gap_m") > 2 * v(w) + EPS:
            out.append(f"double_gap_m {v('double_gap_m')} > 2 x {w}")
    if v("bar_gap_m") > v("bar_gap_max_ratio") * v("bar_m") + EPS:
        out.append("bar_gap_m > 2.5 x bar_m")
    return out


def validate_marking(m: dict, R: dict) -> list:
    """Problems of one generated marking record against the PUBLISHED limits (empty = valid). Used by the builder
    (an invalid marking is not drawn) and by the tests' invalid fixtures."""
    t, out = m["type"], []

    def rng(name, val, lo, hi):
        if val is None or not (lo - EPS <= val <= hi + EPS):
            out.append(f"{t}: {name}={val} outside [{lo}, {hi}]")
    if t in ("centreline", "lane_line"):
        rng("line_m", m.get("line_m"), 0.10, 0.15)
        if t == "centreline":
            g = m.get("gap_m")
            if g is None or g <= 0 or g > 2 * m.get("line_m", 0) + EPS:
                out.append(f"centreline: double gap {g} not in (0, 2 x line width]")
        if m.get("pattern") == "broken" or t == "lane_line":
            if abs(m.get("dash_m", -1) - 3.05) > 0.005 or abs(m.get("dash_gap_m", -1) - 9.14) > 0.005:
                out.append(f"{t}: broken pattern {m.get('dash_m')}/{m.get('dash_gap_m')} is not 3.05/9.14")
    elif t == "crosswalk":
        rng("width_along_m", m.get("width_along_m"), 1.83, 1e9)
        st = m.get("style")
        if st in ("transverse", "ladder"):
            rng("line_m", m.get("line_m"), 0.15, 0.61)
        if st in ("continental", "ladder"):
            rng("bar_m", m.get("bar_m"), 0.30, 0.61)
            rng("bar_gap_m", m.get("bar_gap_m"), 0.30, 1.52)
            if (m.get("bar_gap_m") or 0) > 2.5 * (m.get("bar_m") or 0) + EPS:
                out.append("crosswalk: bar gap > 2.5 x bar width")
            if st == "continental" and (m.get("n_bars") or 0) < 3:
                out.append(f"crosswalk: {m.get('n_bars')} bars < 3")
        if st not in ("transverse", "ladder", "continental"):
            out.append(f"crosswalk: style {st}")
    elif t == "stop_line":
        rng("line_m", m.get("line_m"), 0.30, 0.61)
        rng("gap_to_crosswalk_m", m.get("gap_to_crosswalk_m"), 1.22, 1e9)
    elif t in ("stall_angled", "stall_parallel"):
        rng("line_m", m.get("line_m"), 0.10, 0.15)
    else:
        out.append(f"unknown marking type {t}")
    if m.get("fact") != "INFERRED":
        out.append(f"{t}: fact {m.get('fact')} (only INFERRED without an observation input)")
    return out


# ---- OSM tags -> rule inputs (pure) ---------------------------------------------------------------------------------
def directions(tags) -> tuple:
    """(forward allowed, backward allowed)."""
    ow = tags.get("oneway", "")
    if ow in ("yes", "1", "true") or (tags.get("junction") == "roundabout" and ow != "no"):
        return True, False
    if ow == "-1":
        return False, True
    return True, True


def _int(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return int(f) if f.is_integer() and f >= 0 else None


def parking_side(tags, side) -> tuple:
    """-> (orientation or None, markings flag (True/False/None), metered) for side 'left'|'right'."""
    val = None
    for k in (f"parking:{side}", "parking:both", f"parking:lane:{side}", "parking:lane:both"):
        if k in tags:
            val = tags[k]
            break
    if val not in PARK_YES:
        return None, None, False
    o = None
    for k in (f"parking:{side}:orientation", "parking:both:orientation"):
        if tags.get(k) in ORIENT:
            o = tags[k]
            break
    if o is None:
        o = val if val in ORIENT else tags.get(f"parking:lane:{side}") if tags.get(f"parking:lane:{side}") in ORIENT \
            else tags.get("parking:lane:both") if tags.get("parking:lane:both") in ORIENT else "parallel"
    mk = tags.get(f"parking:{side}:markings", tags.get("parking:both:markings"))
    mkf = True if mk == "yes" else False if mk == "no" else None
    cond = tags.get(f"parking:condition:{side}", tags.get("parking:condition:both", ""))
    return o, mkf, cond == "ticket"


def parking_depth(orient, R) -> float:
    if orient is None:
        return 0.0
    if orient == "parallel":
        return _v(R, "parallel_depth_m")
    a = 90.0 if orient == "perpendicular" else _v(R, "diagonal_angle_deg")
    return _v(R, "stall_line_m") * np.sin(np.radians(a))


def line_width(hw, R) -> float:
    return _v(R, "line_width_arterial_m") if hw in R["classes"]["arterial"] else _v(R, "line_width_local_m")


def centreline_rule(tags, travel_w, R) -> tuple:
    """-> (draw?, reason). DESIGN_MARK2.md 2.1."""
    hw = tags.get("highway", "")
    fwd, bwd = directions(tags)
    if not (fwd and bwd):
        return False, "oneway"
    if tags.get("lane_markings") == "no":
        return False, "lane_markings=no"
    lanes = _int(tags.get("lanes"))
    C = R["classes"]
    if hw in C["arterial"] or hw in C["collector"]:
        if (lanes is not None and lanes >= 2) or travel_w >= _v(R, "centre_width_arterial_m") - EPS:
            return True, "arterial_collector(lanes>=2 or travel>=6.10)"
        return False, "arterial_collector_narrow"
    if hw in C["residential"]:
        if lanes is not None and lanes >= 2 and travel_w >= _v(R, "centre_width_residential_m") - EPS:
            return True, "residential(lanes>=2 and travel>=4.88)"
        return False, "residential_rule"
    return False, f"class({hw})"


def lane_split(tags) -> tuple:
    """-> (n forward, n backward, flag) of travel lanes."""
    fwd, bwd = directions(tags)
    n = _int(tags.get("lanes"))
    if not (fwd and bwd):
        return ((n or 1), 0, "") if fwd else (0, (n or 1), "")
    nf, nb = _int(tags.get("lanes:forward")), _int(tags.get("lanes:backward"))
    if nf and nb:
        return nf, nb, ""
    if n is None or n < 2:
        return 1, 1, "lanes_unknown" if n is None else ""
    if n % 2 == 0:
        return n // 2, n // 2, ""
    return n / 2.0, n / 2.0, "lane_split_unknown"


def crosswalk_style(tags, controlled) -> tuple:
    """-> (style or None, reason) for a highway=crossing node."""
    mk = tags.get("crossing:markings")
    cr = tags.get("crossing")
    if mk is not None:
        if mk in ("lines",):
            return "transverse", "markings=lines"
        if mk in ("ladder", "ladder:skewed"):
            return "ladder", f"markings={mk}"
        if mk == "zebra":
            return "continental", "markings=zebra"
        if mk == "yes":
            return ("transverse", "markings=yes,controlled") if controlled else ("continental", "markings=yes")
        return None, f"markings={mk}"
    if cr == "traffic_signals":
        return "transverse", "presence_from_signal"
    if cr in ("marked", "zebra"):
        return "continental", f"crossing={cr}"
    return None, f"unset(crossing={cr})"


def kerb_offsets(width_rule: str, width_mm) -> tuple:
    """(left m, right m, source) from the released road feature's width rule (DESIGN_MARK2.md 2)."""
    m = re.match(r"lidar_kerb\(l=(\d+)mm,r=(\d+)mm", width_rule or "")
    if m:
        return int(m.group(1)) / 1000.0, int(m.group(2)) / 1000.0, "lidar_kerb"
    w = (width_mm or 0) / 1000.0
    return w / 2.0, w / 2.0, (width_rule or "").split("(")[0] or "unknown"


# ---- way geometry ----------------------------------------------------------------------------------------------------
class Way:
    """2D polyline with arc length, miter vertex normals (left of the direction, clamped 2x)."""

    def __init__(self, xy):
        xy = np.asarray(xy, np.float64)
        keep = np.concatenate([[True], np.linalg.norm(np.diff(xy, axis=0), axis=1) > 1e-6])
        self.idx = np.nonzero(keep)[0]               # original vertex index of each kept vertex
        self.xy = xy[keep]
        d = np.diff(self.xy, axis=0)
        L = np.linalg.norm(d, axis=1)
        self.s = np.concatenate([[0.0], np.cumsum(L)])
        self.L = float(self.s[-1])
        t = d / np.maximum(L[:, None], 1e-12)
        self.seg_t = t
        sn = np.stack([-t[:, 1], t[:, 0]], axis=1)
        vn = np.vstack([sn[:1], sn[:-1] + sn[1:], sn[-1:]])
        vn = vn / np.maximum(np.linalg.norm(vn, axis=1)[:, None], 1e-12)
        segn = np.vstack([sn[:1], sn])                # normal of the segment ending at the vertex (first: next)
        cosh = np.clip((vn * segn).sum(axis=1), 0.5, 1.0)
        self.vn = vn / cosh[:, None]                  # miter: offset o keeps distance o from both segments

    def s_of_vertex(self, i_orig):
        k = int(np.searchsorted(self.idx, i_orig, side="right")) - 1
        return float(self.s[max(k, 0)])

    def _seg(self, s):
        """-> (segment index, unclipped fraction): s outside [0, L] extends the end segment straight."""
        s = np.asarray(s, np.float64)
        i = np.clip(np.searchsorted(self.s, s, side="right") - 1, 0, len(self.s) - 2)
        f = (s - self.s[i]) / np.maximum(self.s[i + 1] - self.s[i], 1e-12)
        return i, f

    def at(self, s, o=0.0):
        """Point(s) at arc length s offset o to the left (miter-interpolated normal; beyond an end the end segment
        continues straight with its own normal)."""
        i, f = self._seg(s)
        p = self.xy[i] + (self.xy[i + 1] - self.xy[i]) * f[..., None]
        fc = np.clip(f, 0.0, 1.0)[..., None]
        n = self.vn[i] + (self.vn[i + 1] - self.vn[i]) * fc
        out = np.asarray(f < 0.0) | np.asarray(f > 1.0)
        if np.any(out):
            t = self.seg_t[i]
            sn = np.stack([-t[..., 1], t[..., 0]], axis=-1)
            n = np.where(out[..., None], sn, n)
        return p + n * np.asarray(o, np.float64)[..., None]

    def tangent(self, s):
        i, _ = self._seg(s)
        return self.seg_t[i]

    def normal(self, s):
        t = self.tangent(s)
        return np.stack([-t[..., 1], t[..., 0]], axis=-1)

    def project(self, p):
        """-> (s, signed lateral offset) of point p (nearest point on the polyline)."""
        a, b = self.xy[:-1], self.xy[1:]
        ab = b - a
        tt = np.clip(((p - a) * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-12), 0, 1)
        q = a + ab * tt[:, None]
        k = int(np.argmin(np.linalg.norm(q - p, axis=1)))
        s = self.s[k] + tt[k] * np.linalg.norm(ab[k])
        n = np.array([-self.seg_t[k][1], self.seg_t[k][0]])
        return float(s), float(np.dot(p - q[k], n))


def samples(s0, s1, step):
    n = max(1, int(np.ceil((s1 - s0) / step - 1e-9)))
    return np.linspace(s0, s1, n + 1)


def subtract(intervals, cuts):
    """[a, b] intervals minus cut intervals -> sorted list."""
    out = list(intervals)
    for c0, c1 in sorted(cuts):
        nxt = []
        for a, b in out:
            if c1 <= a or c0 >= b:
                nxt.append((a, b))
                continue
            if c0 > a:
                nxt.append((a, c0))
            if c1 < b:
                nxt.append((c1, b))
        out = nxt
    return [(a, b) for a, b in out if b - a > 1e-9]


def dashes(intervals, dash, gap):
    """Broken-line dashes on a global phase (s = 0 at the way's first node) clipped to the intervals."""
    out = []
    p = dash + gap
    for a, b in intervals:
        k = int(np.floor(a / p))
        while k * p < b:
            d0, d1 = max(a, k * p), min(b, k * p + dash)
            if d1 - d0 > 1e-9:
                out.append((d0, d1))
            k += 1
    return out


# ---- OSM document (pure) ----------------------------------------------------------------------------------------------
def parse_osm(doc, project) -> tuple:
    """-> (ways {id: dict(tags, nodes, xy)}, node_tags {id: tags}, node_xy {id: xy}). project(lon, lat) -> (n,2)."""
    els = sorted(doc.get("elements", []), key=lambda e: (e.get("type", ""), int(e.get("id", 0))))
    ntags = {e["id"]: e.get("tags", {}) for e in els if e.get("type") == "node"}
    nll = {e["id"]: (e["lon"], e["lat"]) for e in els if e.get("type") == "node" and "lon" in e}
    ways = {}
    for e in els:
        if e.get("type") != "way":
            continue
        t = e.get("tags") or {}
        if t.get("highway") not in CAR or t.get("area") == "yes":
            continue
        g = e.get("geometry") or []
        if len(g) != len(e.get("nodes", [])) or any(q is None for q in g) or len(g) < 2:
            continue
        ll = np.array([(q["lon"], q["lat"]) for q in g])
        for nid, q in zip(e["nodes"], g):
            nll.setdefault(nid, (q["lon"], q["lat"]))
        ways[e["id"]] = {"tags": t, "nodes": list(e["nodes"]), "xy": project(ll[:, 0], ll[:, 1])}
    ids = sorted(nll)
    xy = project(np.array([nll[i][0] for i in ids]), np.array([nll[i][1] for i in ids])) if ids else np.zeros((0, 2))
    return ways, ntags, {i: xy[k] for k, i in enumerate(ids)}


# ---- MARK-3: material-based suppression (DESIGN in research/places/mark3/DESIGN.md) -------------------------------------
# ONE class table: a carriageway of these surfaces is not painted (paving, no paint) unless OSM says the crossing is marked
PAVER_LOOKS = ("sett", "brick")                                     # road look decisions (road.SURFACE_LOOKS values)
PAVER_MATERIALS = ("o3e.mat.paving_block", "o3e.mat.paving_brick_red", "o3e.mat.open_paving")
PAINT_MATERIALS = ("o3e.mat.asphalt", "o3e.mat.asphalt_red", "o3e.mat.concrete")     # known paint surfaces
PAVER_TAGS = ("sett", "cobblestone", "unhewn_cobblestone", "bricks", "brick", "paving_stones")   # release `osm_surface`
MARKED_CROSSING_TAGS = ("lines", "ladder", "ladder:skewed", "zebra", "yes")      # crossing:markings values that say marked


def is_paver_feature(look, material, osm_surface) -> bool:
    """One released road feature -> True when its drawn surface is a paver class (look > material > tag; unknown False)."""
    if look is not None:
        return look in PAVER_LOOKS
    if material in PAVER_MATERIALS:
        return True
    if material in PAINT_MATERIALS:                  # a known paint surface beats a conflicting OSM paver tag
        return False
    return osm_surface in PAVER_TAGS


def paver_way_set(features, material_of, look_of) -> tuple:
    """-> (OSM way ids whose EVERY released road feature is a paver class, count of mixed ways kept). Mixed = some but
    not all features paver: kept (whole-way granularity)."""
    per = {}
    for f in features:
        if f["class"] != "road":
            continue
        keys = [k for s, k in f["external_keys"] if s.startswith("org.osm.") and k.startswith("way/")]
        if not keys:
            continue
        wid = int(keys[0].split("/")[1].split("#")[0])
        a = {k: v for k, v in f["attributes"]}
        fid = f["feature_id"]
        per.setdefault(wid, []).append(is_paver_feature(look_of(fid), material_of.get(fid), a.get("osm_surface")))
    return {w for w, v in per.items() if v and all(v)}, sum(1 for v in per.values() if any(v) and not all(v))


def crossing_says_marked(tags) -> bool:
    return tags.get("crossing:markings") in MARKED_CROSSING_TAGS or tags.get("crossing") in ("marked", "zebra")


def surface_gate(marks, paver_ways, ntags, count, undraw=None) -> list:
    """The ONE suppression point. marks from plan; a record on a paver way is emptied (suppressed=paver_surface), except a
    crosswalk whose crossing node is explicitly marked in OSM and the stop lines that follow such a crosswalk."""
    keep_nodes = set()
    for m in marks:
        r = m["rec"]
        if r["type"] == "crosswalk" and not r.get("rejected") and _way_of(r) in paver_ways:
            nid = int(r["crossing_node"].split("/")[1])
            if crossing_says_marked(ntags.get(nid, {})) or r.get("explicit_marked_node"):
                keep_nodes.add(nid)
    out = []
    for m in marks:
        r = m["rec"]
        if _way_of(r) in paver_ways and not r.get("rejected"):
            nid = int(r["crossing_node"].split("/")[1]) if r["type"] in ("crosswalk", "stop_line") else None
            if nid is None or nid not in keep_nodes:
                count("surface_gate", f"suppressed:{r['type']}")
                if undraw is not None:
                    undraw(r)
                m = {"rec": dict(r, suppressed="paver_surface"), "strips": []}
            else:
                count("surface_gate", f"kept_marked:{r['type']}")
        out.append(m)
    return out


def _way_of(rec) -> int:
    return int(rec["source"]["osm"].split("/")[1])


# ---- planning (pure): OSM + kerb offsets -> logical markings (2D centre polylines + widths) ---------------------------
def plan(ways, ntags, offsets, R, paver_ways=None) -> tuple:
    """ways from parse_osm; offsets {way id: (l, r, source)} for ways with a released surface. -> (marks, counts).
    mark = dict(rec (record), strips [(colour, width, centre (m,2))])."""
    cnt = {}

    def count(k, why):
        cnt.setdefault(k, {})[why] = cnt.setdefault(k, {}).get(why, 0) + 1
    v = lambda k: _v(R, k)
    W = {}
    for wid in sorted(ways):
        if wid not in offsets:
            count("ways", "no_released_surface")
            continue
        w = ways[wid]
        geo = Way(w["xy"])
        if geo.L < 0.5:
            count("ways", "too_short")
            continue
        W[wid] = dict(w, geo=geo, lr=offsets[wid])
    at_node = {}
    for wid in sorted(W):
        for i, nid in enumerate(W[wid]["nodes"]):
            at_node.setdefault(nid, []).append((wid, i))

    def tan_at(wid, i):
        g, nodes = W[wid]["geo"], W[wid]["nodes"]
        s = g.s_of_vertex(i)
        return g.tangent(min(s + 0.01, g.L - 1e-6) if i < len(nodes) - 1 else max(s - 0.01, 0.0))

    # junction zones per way (non-service crossing ways at >= 30 degrees)
    jz, drive = {}, {}
    for wid in sorted(W):
        z, dv = [], []
        g = W[wid]["geo"]
        for i, nid in enumerate(W[wid]["nodes"]):
            s = g.s_of_vertex(i)
            tw = tan_at(wid, i)
            R_j = 0.0
            for xid, j in at_node.get(nid, []):
                if xid == wid:
                    continue
                tx = tan_at(xid, j)
                sn = abs(tw[0] * tx[1] - tw[1] * tx[0])
                if W[xid]["tags"].get("highway") == "service":
                    # driveway / alley mouth: which side of W it leaves on
                    gx = W[xid]["geo"]
                    sx = gx.s_of_vertex(j)
                    away = gx.at(min(sx + 2.0, gx.L)) - gx.at(sx) if sx < gx.L - 1e-6 else gx.at(max(sx - 2.0, 0)) - gx.at(sx)
                    side = "left" if tw[0] * away[1] - tw[1] * away[0] > 0 else "right"
                    dv.append((s, side, xid))
                    continue
                if sn < 0.5:                         # continuation of the same street (or a shallow merge)
                    continue
                lx, rx, _ = W[xid]["lr"]
                R_j = max(R_j, max(lx, rx) / max(sn, 0.5) + v("junction_extra_m"))
            if R_j > 0:
                z.append((s - R_j, s + R_j, nid))
        jz[wid], drive[wid] = z, dv

    # crossings
    cw = {}
    for nid in sorted(ntags):
        t = ntags[nid]
        if t.get("highway") != "crossing":
            continue
        on = at_node.get(nid, [])
        if not on:
            count("crosswalk", "not_on_car_way_with_surface")
            continue
        if len({w for w, _ in on}) > 1:
            # a node shared by several ways: a junction unless the others are service ways or continuations of the
            # same street (< 30 degrees); then the way passing through wins, else the lowest id
            main = [(w_, i_) for w_, i_ in on if W[w_]["tags"].get("highway") != "service"] or on
            t0 = tan_at(*main[0])
            if any(abs(t0[0] * tan_at(w_, i_)[1] - t0[1] * tan_at(w_, i_)[0]) >= 0.5 for w_, i_ in main[1:]):
                count("crosswalk", "on_junction")
                continue
            mid = [(w_, i_) for w_, i_ in main if 0 < i_ < len(W[w_]["nodes"]) - 1]
            on = sorted(mid or main)
        wid, i = on[0]
        cw.setdefault(wid, []).append((W[wid]["geo"].s_of_vertex(i), nid))

    def controls(wid, s_c, nid_c):
        """-> set of directions (+1, -1) whose approach to the crossing at s_c is controlled."""
        out = set()
        tc = ntags.get(nid_c, {})
        if tc.get("crossing") == "traffic_signals" or tc.get("highway") == "traffic_signals":
            return {+1, -1}
        g = W[wid]["geo"]
        for i, nid in enumerate(W[wid]["nodes"]):
            t = ntags.get(nid, {})
            hk = t.get("highway")
            if hk not in ("traffic_signals", "stop"):
                continue
            sk = g.s_of_vertex(i)
            dr = t.get("direction", t.get("traffic_signals:direction"))
            for d in (+1, -1):
                if not (0.0 <= (sk - s_c) * d <= v("control_window_m") + EPS):
                    continue
                if dr in ("forward", "backward") and dr != ("forward" if d > 0 else "backward"):
                    continue
                if hk == "stop" and t.get("stop") not in (None, "all") and dr is None:
                    continue
                out.add(d)
        return out

    marks = []
    for wid in sorted(W):
        w = W[wid]
        t, g = w["tags"], w["geo"]
        l, r, src = w["lr"]
        key = f"way/{wid}"
        hw = t.get("highway")
        fwd, bwd = directions(t)
        lw = line_width(hw, R)
        inset = v("kerb_inset_m")
        sides = {sd: parking_side(t, sd) for sd in ("left", "right")}
        Pl, Pr = parking_depth(sides["left"][0], R), parking_depth(sides["right"][0], R)
        lo, hi = -r + Pr, l - Pl
        band = hi - lo
        nf, nb, lflag = lane_split(t)
        c = lo + band * (nf / (nf + nb)) if (nf + nb) else 0.5 * (lo + hi)
        tagsrc = {k: t[k] for k in sorted(t) if k in ("highway", "oneway", "lanes", "lanes:forward", "lanes:backward",
                                                       "lane_markings", "junction") or k.startswith("parking")}
        base = {"fact": "INFERRED", "source": {"osm": key, "tags": tagsrc, "kerb_offsets": src}}
        # crosswalks on this way (dedup: lower node id wins within crosswalk_duplicate_m)
        wc = v("crosswalk_width_m")
        drawn_cw = []
        for s_c, nid in sorted(cw.get(wid, []), key=lambda q: q[1]):
            ct = ntags[nid]
            ctl = controls(wid, s_c, nid)
            style, why = crosswalk_style(ct, bool(ctl))
            if style is None:
                count("crosswalk", f"none:{why}")
                continue
            dup = [q for q in drawn_cw if abs(s_c - q["s"]) < v("crosswalk_duplicate_m")]
            if dup:
                count("crosswalk", "duplicate")
                if paver_ways is not None and crossing_says_marked(ct) and not dup[0]["rec"].get("explicit_marked_node"):
                    dup[0]["rec"]["explicit_marked_node"] = f"node/{nid}"      # MARK-3: the evidence survives the dedup
                continue
            if s_c - wc / 2 < 0 and s_c + wc / 2 > g.L:
                count("crosswalk", "way_too_short")
                continue
            a0, a1 = -r + inset, l - inset
            rec = dict(base, id=f"crosswalk:node/{nid}", type="crosswalk", style=style, width_along_m=wc,
                       rule=f"MUTCD 3C.03-3C.07 ({why})", crossing_node=f"node/{nid}",
                       s_m=[round(s_c - wc / 2, 3), round(s_c + wc / 2, 3)], across_m=[round(a0, 3), round(a1, 3)],
                       controlled=sorted(ctl))
            rec["source"] = dict(base["source"], crossing={k: ct[k] for k in sorted(ct) if k.startswith("crossing")})
            strips = []
            tl = v("transverse_line_m")
            if style in ("transverse", "ladder"):
                rec["line_m"] = tl
                for sc in (s_c - wc / 2 + tl / 2, s_c + wc / 2 - tl / 2):
                    oo = samples(a0, a1, v("max_seg_m"))
                    strips.append(("white", tl, g.at(np.full(len(oo), sc), oo)))
            if style in ("continental", "ladder"):
                bm, bg = v("bar_m"), v("bar_gap_m")
                A = a1 - a0
                n = int(np.floor((A + bg) / (bm + bg) + 1e-9))
                st0 = a0 + (A - (n * (bm + bg) - bg)) / 2
                s0, s1 = (s_c - wc / 2, s_c + wc / 2) if style == "continental" else \
                    (s_c - wc / 2 + tl, s_c + wc / 2 - tl)
                rec.update(bar_m=bm, bar_gap_m=bg, n_bars=n)
                ss = samples(s0, s1, v("max_seg_m"))
                for k in range(n):
                    oc = st0 + k * (bm + bg) + bm / 2
                    strips.append(("white", bm, g.at(ss, np.full(len(ss), oc))))
            bad = validate_marking(rec, R)
            if bad:
                count("crosswalk", "rejected")
                rec["rejected"] = bad
                marks.append({"rec": rec, "strips": []})
                continue
            count("crosswalk", f"drawn:{style}")
            drawn_cw.append({"s": s_c, "nid": nid, "ctl": ctl, "rec": rec})
            marks.append({"rec": rec, "strips": strips})
        # stop lines
        sw, sg = v("stop_line_m"), v("stop_gap_m")
        dbl = (v("double_gap_m") / 2 + lw)                  # half of the double centreline's total width
        stop_cuts = []
        for q in drawn_cw:
            for d in (+1, -1):
                if (d > 0 and not fwd) or (d < 0 and not bwd):
                    continue
                if d not in q["ctl"]:
                    count("stop_line", "no_control")
                    continue
                sc = q["s"] - d * (wc / 2 + sg + sw / 2)
                if sc - sw / 2 < 0 or sc + sw / 2 > g.L:
                    count("stop_line", "approach_too_short")
                    continue
                if any(a < sc < b for a, b, _ in jz[wid]):
                    count("stop_line", "in_junction")
                    continue
                if fwd and bwd:
                    a0, a1 = (-r + inset, c - dbl) if d > 0 else (c + dbl, l - inset)
                else:
                    a0, a1 = -r + inset, l - inset
                if a1 - a0 < 1.0:
                    count("stop_line", "no_room")
                    continue
                rec = dict(base, id=f"stop_line:node/{q['nid']}:{'fwd' if d > 0 else 'bwd'}", type="stop_line",
                           line_m=sw, gap_to_crosswalk_m=round(sg, 3), direction=d, crossing_node=f"node/{q['nid']}",
                           s_m=[round(sc - sw / 2, 3), round(sc + sw / 2, 3)], across_m=[round(a0, 3), round(a1, 3)],
                           rule="MUTCD 3B.19 (control node on the approach)")
                bad = validate_marking(rec, R)
                if bad:
                    count("stop_line", "rejected")
                    rec["rejected"] = bad
                    marks.append({"rec": rec, "strips": []})
                    continue
                oo = samples(a0, a1, v("max_seg_m"))
                marks.append({"rec": rec, "strips": [("white", sw, g.at(np.full(len(oo), sc), oo))]})
                stop_cuts.append((min(sc, q["s"]) - sw, max(sc, q["s"]) + sw))
                count("stop_line", "drawn")
        # longitudinal cuts
        clr = v("crosswalk_line_clear_m")
        cuts = [(a, b) for a, b, _ in jz[wid]] + [(q["s"] - wc / 2 - clr, q["s"] + wc / 2 + clr) for q in drawn_cw] \
            + stop_cuts
        # fix round (DESIGN_MARK2.md 6): a centre/lane line run shorter than one dash is a fragment between cuts
        run_min = max(v("min_piece_m"), v("min_line_run_m"))
        free = [(a, b) for a, b in subtract([(0.0, g.L)], cuts) if b - a >= run_min]
        # centreline
        draw, why = centreline_rule(t, band, R)
        if draw and band < v("min_band_m"):
            draw, why = False, "no_room"
        count("centreline", "drawn" if draw else f"none:{why}")
        if draw and free:
            n4 = (_int(t.get("lanes")) or 0) >= 4
            rec = dict(base, id=f"centreline:{key}", type="centreline", colour="yellow", pattern="double_solid",
                       line_m=lw, gap_m=v("double_gap_m"), offset_m=round(c, 3), flags=[lflag] if lflag else [],
                       rule=("MUTCD 3B.01 para 6 (4+ lanes)" if n4 else "ESTIMATE urban no-passing double solid") +
                       f"; presence {why}", pieces=len(free))
            bad = validate_marking(rec, R)
            if bad:
                rec["rejected"] = bad
                marks.append({"rec": rec, "strips": []})
            else:
                strips = []
                for a, b in free:
                    ss = samples(a, b, v("max_seg_m"))
                    for o in (c - (v("double_gap_m") / 2 + lw / 2), c + (v("double_gap_m") / 2 + lw / 2)):
                        strips.append(("yellow", lw, g.at(ss, np.full(len(ss), o))))
                marks.append({"rec": rec, "strips": strips})
        # lane lines (same-direction lanes >= 2)
        groups = []
        if fwd and bwd:
            if nf >= 2 and float(nf).is_integer():
                groups.append(("fwd", lo, c - (dbl if draw else 0.0), int(nf)))
            if nb >= 2 and float(nb).is_integer():
                groups.append(("bwd", c + (dbl if draw else 0.0), hi, int(nb)))
        else:
            n = int(nf or nb)
            if n >= 2:
                groups.append(("one", lo, hi, n))
        if t.get("lane_markings") == "no":
            groups = []
        if band < v("min_band_m"):
            groups = []
        for name, g0, g1, n in groups:
            dd = dashes(free, v("dash_m"), v("gap_m"))
            rec = dict(base, id=f"lane_line:{key}:{name}", type="lane_line", colour="white", pattern="broken",
                       line_m=lw, dash_m=v("dash_m"), dash_gap_m=v("gap_m"), lanes=n,
                       offsets_m=[round(g0 + (g1 - g0) * k / n, 3) for k in range(1, n)],
                       rule="MUTCD 3A.04 para 6, 3B.06", dashes=len(dd) * (n - 1))
            bad = validate_marking(rec, R)
            if bad:
                rec["rejected"] = bad
                marks.append({"rec": rec, "strips": []})
                continue
            strips = []
            for o in rec["offsets_m"]:
                for a, b in dd:
                    ss = samples(a, b, v("max_seg_m"))
                    strips.append(("white", lw, g.at(ss, np.full(len(ss), o))))
            marks.append({"rec": rec, "strips": strips})
            count("lane_line", "drawn")
        # parking stall marks
        pe = v("parking_end_clear_m")
        pcuts = [(a - pe, b + pe) for a, b, _ in jz[wid]] + \
            [(q["s"] - wc / 2 - pe, q["s"] + wc / 2 + pe) for q in drawn_cw] + stop_cuts
        sl, stw = v("stall_line_m"), v("stall_line_width_m")
        for side in ("left", "right"):
            orient, mkf, metered = sides[side]
            if orient is None:
                continue
            if mkf is False:
                count("stalls", f"none:{side}:markings=no")
                continue
            if orient == "parallel" and not (mkf is True or (mkf is None and metered)):
                count("stalls", "none:parallel_unmarked_rule")
                continue
            sg_ = 1.0 if side == "left" else -1.0
            kerb = (l if side == "left" else -r) - sg_ * inset
            other = Pr if side == "left" else Pl
            if (l + r) - parking_depth(orient, R) - other < v("min_travel_lane_m"):
                count("stalls", "none:no_room")
                continue
            dcut = [(s - v("driveway_clear_m"), s + v("driveway_clear_m")) for s, sd, _ in drive[wid] if sd == side]
            ok = [(a, b) for a, b in subtract([(0.0, g.L)], pcuts + dcut)]
            # travel direction of the lane next to this side
            dtrav = (+1 if side == "right" else -1) if (fwd and bwd) else (+1 if fwd else -1)
            strips, n = [], 0
            if orient == "parallel":
                sp = v("parallel_stall_m")
                tk, tb = v("tick_m"), v("t_bar_m")
                for a, b in ok:
                    for s_i in np.arange(np.ceil(a / sp) * sp, b + 1e-9, sp):
                        oo = np.array([kerb, kerb - sg_ * tk])
                        strips.append(("white", stw, g.at(np.full(2, s_i), oo)))
                        ss = np.array([max(s_i - tb / 2, 0.0), min(s_i + tb / 2, g.L)])
                        strips.append(("white", stw, g.at(ss, np.full(2, kerb - sg_ * tk))))
                        n += 1
                rule = "MUTCD 3B.27, Fig 3B-23 (parallel T marks; marked-street rule ESTIMATE)"
            else:
                ang = np.radians(90.0 if orient == "perpendicular" else v("diagonal_angle_deg"))
                sp = v("stall_width_m") / np.sin(ang)
                ds = -dtrav * sl * np.cos(ang)             # aisle end upstream of the kerb end (nose-in)
                for a, b in ok:
                    lo_s, hi_s = max(a, a - ds), min(b, b - ds)
                    if hi_s - lo_s < sp:
                        continue
                    for s_i in np.arange(np.ceil(lo_s / sp) * sp, hi_s + 1e-9, sp):
                        p0 = g.at(s_i, kerb)
                        # straight stall line: from the kerb point along the stall axis (normal at s_i rotated)
                        nrm, tg = g.normal(s_i), g.tangent(s_i)
                        axis = -sg_ * nrm * np.sin(ang) + tg * (ds / sl if sl else 0.0)
                        p1 = p0 + axis * sl
                        k = max(1, int(np.ceil(sl / v("max_seg_m"))))
                        C = p0 + np.outer(np.linspace(0, 1, k + 1), p1 - p0)
                        strips.append(("white", stw, C))
                        n += 1
                rule = "ESTIMATE angled stalls (MARK-1 5 'Angled stall'; MUTCD gives no angled dimensions)"
            rec = dict(base, id=f"stalls:{key}:{side}", type="stall_angled" if orient != "parallel" else "stall_parallel",
                       orientation=orient, line_m=stw, side=side, stall_lines=n, travel_dir=dtrav, rule=rule)
            bad = validate_marking(rec, R)
            if bad or not n:
                if bad:
                    rec["rejected"] = bad
                count("stalls", "rejected" if bad else f"none:{side}:no_free_length")
                if bad:
                    marks.append({"rec": rec, "strips": []})
                continue
            marks.append({"rec": rec, "strips": strips})
            count("stalls", f"drawn:{orient}")
    if paver_ways is not None:
        def undraw(r):                                  # suppressed is not drawn: move it between counters
            k, why = {"crosswalk": ("crosswalk", f"drawn:{r.get('style')}"), "stop_line": ("stop_line", "drawn"),
                      "centreline": ("centreline", "drawn"), "lane_line": ("lane_line", "drawn")}.get(
                r["type"], ("stalls", f"drawn:{r.get('orientation')}"))
            cnt[k][why] -= 1
            if not cnt[k][why]:
                del cnt[k][why]
        marks = surface_gate(marks, paver_ways, ntags, count, undraw)
    return marks, {k: dict(sorted(x.items())) for k, x in sorted(cnt.items())}


# ---- draping (strips on a road surface) --------------------------------------------------------------------------------
def strip_normals(C):
    d = np.diff(C, axis=0)
    d = d / np.maximum(np.linalg.norm(d, axis=1)[:, None], 1e-12)
    t = np.vstack([d[:1], d[:-1] + d[1:], d[-1:]])
    t = t / np.maximum(np.linalg.norm(t, axis=1)[:, None], 1e-12)
    return np.stack([-t[:, 1], t[:, 0]], axis=1)


def refine_strip(C, width, zfun, R, rounds=4):
    """MARK-2 fix round (DESIGN_MARK2.md 6): split a segment at its midpoint where the surface under the midpoint of
    either strip edge or of the centre departs from the chord by more than drape_tol_m, or where only the midpoint
    lacks surface; segments shorter than drape_min_seg_m are kept. Straight chords over a planar surface are
    unchanged, so the triangle count grows only at surface creases."""
    tol, smin = _v(R, "drape_tol_m"), _v(R, "drape_min_seg_m")
    for _ in range(rounds):
        nrm = strip_normals(C) * (width / 2.0)
        mid = (C[:-1] + C[1:]) / 2.0
        mn = (nrm[:-1] + nrm[1:]) / 2.0
        need = np.zeros(len(mid), bool)
        for o in (1.0, 0.0, -1.0):
            ze = zfun(C + o * nrm)
            zm = zfun(mid + o * mn)
            chord = (ze[:-1] + ze[1:]) / 2.0
            ends = np.isfinite(ze[:-1]) & np.isfinite(ze[1:])
            need |= ends & (~np.isfinite(zm) | (np.abs(np.where(np.isfinite(zm), zm, 0.0) - chord) > tol))
        need &= np.linalg.norm(C[1:] - C[:-1], axis=1) >= 2 * smin
        if not need.any():
            break
        k = np.nonzero(need)[0]
        C = np.insert(C, k + 1, mid[k], axis=0)
    return C


def drape_strip(C, width, zfun, R):
    """-> list of (P (n,3), T (k,3)) pieces of a flat strip of `width` along centre polyline C draped by zfun
    (xy (n,2) -> z or nan), lifted; split where a vertex has no surface or a jump exceeds max_dz."""
    C = np.asarray(C, np.float64)
    if len(C) < 2:
        return []
    C = refine_strip(C, width, zfun, R)
    nrm = strip_normals(C) * (width / 2.0)
    A, B = C + nrm, C - nrm
    z = zfun(np.concatenate([A, B]))
    zA, zB = z[:len(C)], z[len(C):]
    ok = np.isfinite(zA) & np.isfinite(zB)
    ok &= np.abs(np.where(ok, zA - zB, 0.0)) <= _v(R, "max_dz_m")
    jump = np.zeros(len(C) - 1, bool)
    jump |= np.abs(np.diff(np.where(ok, zA, 0.0))) > _v(R, "max_dz_m")
    jump |= np.abs(np.diff(np.where(ok, zB, 0.0))) > _v(R, "max_dz_m")
    out = []
    idx = np.nonzero(ok)[0]
    if not len(idx):
        return out
    brk = np.nonzero((np.diff(idx) > 1) | jump[idx[:-1]])[0] + 1
    lift = _v(R, "lift_m")
    for run in np.split(idx, brk):
        if len(run) < 2 or np.linalg.norm(np.diff(C[run], axis=0), axis=1).sum() < _v(R, "min_piece_m"):
            continue
        n = len(run)
        P = np.concatenate([np.column_stack([A[run], zA[run] + lift]), np.column_stack([B[run], zB[run] + lift])])
        i = np.arange(n - 1)
        T = np.concatenate([np.stack([i, i + 1, n + i], axis=1), np.stack([n + i, i + 1, n + i + 1], axis=1)])
        a, b, c = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
        flip = np.cross(b - a, c - a)[:, 2] < 0
        T[flip] = T[flip][:, ::-1]
        out.append((P, T))
    return out


class Surface:
    """The released carriageway (road-class visual triangles, up-facing): z(xy) = hit nearest the reference z."""

    def __init__(self, tris):
        tris = np.asarray(tris, np.float64).reshape(-1, 3, 3)
        n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
        self.g = CK.Ground(tris[n[:, 2] > 0])

    def z(self, xy, zref=None):
        xy = np.asarray(xy, np.float64).reshape(-1, 2)
        rows, z, _ = self.g.heights(xy)
        out = np.full(len(xy), np.nan)
        if not len(rows):
            return out
        if zref is None:
            key = -z
        else:
            key = np.abs(z - np.asarray(zref, np.float64).reshape(-1)[rows])
        o = np.lexsort((key, rows))
        r, first = np.unique(rows[o], return_index=True)
        out[r] = z[o][first]
        return out


# ---- the builder ---------------------------------------------------------------------------------------------------------
class USMarkings:
    def __init__(self, rel, features, osm_path, log=print, rules_path=RULES_FILE, surface_gate=False, rl=None):
        from . import furniture as FU
        self.rel, self.log = rel, log
        self.R = load_rules(rules_path)
        raw = Path(osm_path).read_bytes()
        self.osm_sha = hashlib.sha256(raw).hexdigest()
        prov = (rel.dir / "provenance.json").read_text() if (rel.dir / "provenance.json").is_file() else ""
        if f"sha256:{self.osm_sha}" not in prov or '"org.osm.overpass"' not in prov:
            raise USMarkingsError(f"OSM file sha256 {self.osm_sha[:16]} is not named by the release provenance")
        if rel.markings is not None:
            raise USMarkingsError("the release has markings.json: its markings own the paint (DESIGN_MARK2.md 2)")
        _, wgs, epsg, label = FU.georef(rel)
        self.ways, self.ntags, self.nxy = parse_osm(json.loads(raw), wgs)
        self.offsets = {}
        for f in features:
            if f["class"] != "road":
                continue
            keys = [k for s, k in f["external_keys"] if s.startswith("org.osm.") and k.startswith("way/")]
            if not keys:
                continue
            a = {k: v for k, v in f["attributes"]}
            wid = int(keys[0].split("/")[1].split("#")[0])
            if wid in self.ways and wid not in self.offsets:
                self.offsets[wid] = kerb_offsets(a.get("width_rule", ""), a.get("width_mm"))
        self.paver_ways = None
        if surface_gate:                               # MARK-3: way classes from the generator's own surface decisions
            mat = {vm["feature_id"]: vm["material"] for vm in rel.visual_meshes() if vm["class"] == "road"}
            self.paver_ways, self.mixed_kept = paver_way_set(
                features, mat, (lambda fid: rl.surface_look(fid)) if rl is not None else (lambda fid: None))
        road = [vm["P"][vm["T"]] for vm in rel.visual_meshes() if vm["class"] == "road"]
        self.surface = Surface(np.concatenate(road) if road else np.zeros((0, 3, 3)))
        self.report = {"style": "us-markings@1 (DESIGN_MARK2.md)", "rules_sha256": self.R["_sha256"],
                       "osm_sha256": self.osm_sha, "georef": label,
                       "labels": {"all_markings": "INFERRED (OSM tag + MUTCD rule table); none OBSERVED",
                                  "dimensions": "PUBLISHED ranges, ESTIMATE defaults (us_markings_rules.json)"},
                       "licence": "OSM-derived geometry: (c) OpenStreetMap contributors, ODbL 1.0 (ODBL-1 parked)"}

    def build(self, col, added_visual) -> dict:
        from . import level as LV
        marks, counts = plan(self.ways, self.ntags, self.offsets, self.R, self.paver_ways)
        acc = {"white": [], "yellow": []}
        recs, tris, sup_tris = [], 0, 0
        ungated = {m["rec"]["id"]: m for m in plan(self.ways, self.ntags, self.offsets, self.R)[0]} \
            if self.paver_ways is not None else {}
        for m in marks:
            rec = dict(m["rec"])
            if rec.get("suppressed"):                  # MARK-3 audit: triangles this record would have drawn (not drawn)
                rec["suppressed_tris"] = sum(len(T) for _, w_, C in ungated[rec["id"]]["strips"]
                                             for P, T in drape_strip(C, w_, self.surface.z, self.R))
                sup_tris += rec["suppressed_tris"]
            pieces = 0
            for colour, width, C in m["strips"]:
                for P, T in drape_strip(C, width, self.surface.z, self.R):
                    acc[colour].append((P, T))
                    pieces += 1
                    tris += len(T)
            rec["drawn_pieces"] = pieces
            if not rec.get("rejected") and m["strips"] and not pieces:
                rec["not_drawn"] = "no_road_surface"
            recs.append(rec)
        for colour in ("white", "yellow"):
            if not acc[colour]:
                continue
            name = f"o3e_v_marking_{colour}"
            if name not in col.mat_info:
                col.mat_info[name] = {"colour": list(LV.MARKING_COLOURS[colour]), "roughness": 0.6, "metallic": 0.0,
                                      "set": None, "wanted_set": None, "repeat": (1.0, 1.0),
                                      "o3e_id": "o3e.mat.road_marking", "emissive": False, "double_sided": False}
            o = np.cumsum([0] + [len(p[0]) for p in acc[colour]])[:-1]
            P = np.concatenate([p[0] for p in acc[colour]])
            T = np.concatenate([p[1] + oo for p, oo in zip(acc[colour], o)])
            col.add_visual(name, P, T, np.tile([0.0, 0.0, 1.0], (len(P), 1)))
            added_visual.append(P[T])
        by = {}
        for r in recs:
            k = r["type"] + ("" if not r.get("rejected") else ":rejected") + \
                (":not_drawn" if r.get("not_drawn") else "") + \
                (":suppressed" if r.get("suppressed") else "")
            by[k] = by.get(k, 0) + 1
        self.report.update(counts=counts, records_by_type=dict(sorted(by.items())), visual_tris=int(tris),
                           ways_with_surface=len(self.offsets), records=recs)
        if self.paver_ways is not None:
            self.report["surface_gate"] = {"paver_ways": sorted(self.paver_ways), "mixed_kept": self.mixed_kept,
                                           "suppressed_tris": int(sup_tris)}
        self.log(f"us markings: {self.report['records_by_type']} tris {tris}")
        return self.report


def readme_lines(r) -> list:
    by = {k: v for k, v in r.get("records_by_type", {}).items() if not k.endswith(":suppressed")}
    sup = {k[:-len(":suppressed")]: v for k, v in r.get("records_by_type", {}).items() if k.endswith(":suppressed")}
    return ["", "## US road markings (MARK-2, opt-in `--us-markings`): INFERRED FROM OSM TAGS",
            "- Centre lines, lane lines, crosswalks, stop lines and parking stall marks are generated from "
            "OpenStreetMap tags (lanes, oneway, crossing:markings, traffic_signals/stop nodes, parking orientation) "
            "with a MUTCD-based rule table (compiler/adapters/beamng/us_markings_rules.json; ESTIMATE defaults inside "
            "PUBLISHED ranges). Whether a marking exists is INFERRED, never observed; real paint may differ.",
            f"- Drawn: {', '.join(f'{k} {v}' for k, v in sorted(by.items())) or 'nothing'}; "
            f"{r.get('visual_tris', 0)} triangles, visual only (no collision), 0.02 m above the carriageway.",
            *(["- MARK-3 surface gate: no marking on paver carriageways (sett, cobblestone, brick, paving stones) unless "
               "OSM tags the crossing as marked; "
               f"{len(r['surface_gate']['paver_ways'])} paver ways. Paint is expected on asphalt and concrete only. "
               f"Suppressed, not drawn: {', '.join(f'{k} {v}' for k, v in sorted(sup.items())) or 'nothing'}."]
              if "surface_gate" in r else []),
            "- Geometry is derived from OpenStreetMap (c) OpenStreetMap contributors, ODbL 1.0: distributing this "
            "package needs the ODbL decision (ODBL-1, parked)."]
