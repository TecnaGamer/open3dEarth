"""KERB-1: raised walks, kerb walls and crossing ramps for the generic (OSM + DEM + lidar) profile.
Design: compiler/real/DESIGN_KERB1.md (invariants K1-K5). Opt-in by region param `kerbs_osm`; the optional derived
input `kerb_obs` (compiler/real/places/kerb_measure.py) gives per-way lidar curb offsets and heights.

ONE height rule (K1/K3): carriageway faces (road_car pieces) drape on ground_z unchanged; every other draped level-0
face drapes on ground_z + o(x, y), o = h * w(d), d = distance to the kerb lines K (carriageway edges shared with a
non-carriageway draped face); ramp faces drape on ground_z + o * min(1, depth / run), exactly 0 on carriageway
boundary vertices (lattice keys). Every taper between 0 and h lies inside one owner (the ramp feature) (K2).
"""
from __future__ import annotations

import json

import numpy as np
import shapely

from ..adapters import AdapterError
from . import meshing

KERB_OSM_VERSION = "kerb-osm@1"
STEP_EVIDENCE = {
    "lidar-kerb-width": "INFERS",       # carriageway half widths = medians of lidar curb edges (detection rule)
    "lidar-kerb-height": "INFERS",      # curb height = median of lidar curb steps of the way (detection rule)
    "kerb-default-height": "INFERS",    # curb height = declared default (no lidar measurement)
    "kerb-raise": "INFERS",             # non-carriageway ground raised by the curb height near the kerb line
    "kerb-wall": "INFERS",              # vertical curb face from the carriageway to the raised side
    "kerb-ramp": "INFERS",              # curb ramp at a crossing: flush at the carriageway, rising to the walk
}
RAMP_ROLE = "kerb_ramp"
RAMP_PREC = 3                           # between road_car (2) and road_walk (4) (K5)
WALK_INPUTS = ("road_walk", "road_sidewalk", "road_cycle", "road_stairs", RAMP_ROLE)
DEFAULTS = {"kerb_default_mm": 150, "kerb_min_mm": 60, "kerb_max_mm": 250, "kerb_band_mm": 2500,
            "kerb_blend_mm": 2000, "ramp_width_mm": 2000, "ramp_run_mm": 1800, "ramp_margin_mm": 400,
            "kerb_wall_clear_mm": 100, "kerb_tag_reach_mm": 3000, "lidar_width_range_mm": [2500, 25000],
            "lidar_side_min_mm": 1000, "kerb_raise_mode": "add", "kerb_station_reach_mm": 15000,
            "ramp_merge": False, "ramp_cluster_max_m2": 12, "ramp_end_reach_mm": 0,
            # GROUND-9 (all opt-in; defaults keep the older behaviour exactly)
            "kerb_corner_radius_mm": 0, "kerb_corner_min_mm": 1200, "kerb_corner_max_mm": 8000,
            "kerb_corner_clear_mm": 500, "kerb_corner_match_mm": 3000,
            "ramp_shape": "rect", "ramp_run_slope_permille": 83, "ramp_flare_slope_permille": 100}
RAISE_MODES = ("add", "deficit", "station")        # GROUND-3 P2 / GROUND-4: "add" = o = h*w (KERB-1); "deficit" = z_R = max(ground_z, z_ref + h*w)
GATE_T_MM = 50                          # exact-gate coincidence distance (DEFAULT_POLICY.coincide_mm), read-only use


def extend_prov(base, extra: list, steps: tuple):
    """scene.combine_prov for a provenance that is ALREADY combined: licence and attribution are unions of atomic
    entries (combine_prov would nest 'A AND B' as one entry and repeat A, which the terms gate rejects)."""
    from ..observations import Provenance
    lic = sorted(set(base.licence_id.split(" AND ")) | {x for e in extra for x in e.licence_id.split(" AND ")})
    att = sorted(set(base.attribution.split(" | ")) | {x for e in extra for x in e.attribution.split(" | ")})
    contrib = ",".join(sorted({e.source_id + "@" + e.source_version.split("; ")[-1][:19] for e in extra}))
    proc = base.processing + tuple(steps) + ((f"contrib:{contrib}@1",) if contrib else ())
    terms = tuple(sorted(set(base.terms).union(*(e.terms for e in extra))))
    return Provenance(base.source_id, base.source_version, base.vintage, base.retrieved, " AND ".join(lic),
                      " | ".join(att), proc, terms)


def enabled(P: dict) -> bool:
    return bool(P.get("kerbs_osm"))


def param(P: dict, k: str):
    return P.get(k, DEFAULTS[k])


# ---- lidar measurement document ---------------------------------------------------------------------------------------
def load_obs(inp) -> dict:
    """kerb_obs document -> {way key: measured dict} (ways without a 'measured' block are absent)."""
    doc = json.loads(inp.path.read_bytes())
    if doc.get("schema") != "o3e.kerb_obs" or doc.get("schema_version") != 1:
        raise AdapterError(f"input {inp.name}: not an o3e.kerb_obs v1 document")
    return {w["key"]: w["measured"] for w in doc["ways"] if "measured" in w}


def load_stations(inp) -> dict:
    """GROUND-4 escalation (DESIGN GROUND-3 P2 alternative c): per accepted station side the kerb point (station xy +- e along
    the left normal) and the measured walk-minus-road step h there: {way key: (points (N, 2), h (N,))}."""
    doc = json.loads(inp.path.read_bytes())
    if doc.get("schema") != "o3e.kerb_obs" or doc.get("schema_version") != 1:
        raise AdapterError(f"input {inp.name}: not an o3e.kerb_obs v1 document")
    out = {}
    for w in doc["ways"]:
        P_, H_ = [], []
        for r in w["rows"]:
            nx_, ny_ = -r["t"][1], r["t"][0]
            for side, sg in (("left", 1.0), ("right", -1.0)):
                sd = r.get(side)
                if sd:
                    P_.append((r["xy"][0] + sg * nx_ * sd["e"], r["xy"][1] + sg * ny_ * sd["e"]))
                    H_.append(sd["h"])
        if P_:
            out[w["key"]] = (np.array(P_, np.float64), np.array(H_, np.float64))
    return out


def lidar_width(m: dict | None, P: dict):
    """-> (left m, right m, uncertainty mm) of a measured way, or None if absent or implausible (next rung)."""
    if m is None:
        return None
    lo, hi = param(P, "lidar_width_range_mm")
    smin = param(P, "lidar_side_min_mm") / 1000.0
    l, r = float(m["left_m"]), float(m["right_m"])
    if not (lo <= (l + r) * 1000 <= hi) or l < smin or r < smin:
        return None
    mad = m.get("width_mad_m")
    unc = mad if mad is not None else (m["left_mad_m"] ** 2 + m["right_mad_m"] ** 2) ** 0.5
    return l, r, int(round(1.4826 * unc * 1000))


def lidar_buffer(parts, l: float, r: float, box):
    """Carriageway from per-side offsets: left/right single-sided buffers (positive = left of the way direction, the
    same convention as kerb_measure's left normal) + round caps of the smaller half width (junction corners)."""
    out = []
    for g in parts:
        out.append(shapely.buffer(g, l, single_sided=True))
        out.append(shapely.buffer(g, -r, single_sided=True))
        out.append(shapely.buffer(g, min(l, r), cap_style="round"))
    return shapely.intersection(shapely.union_all(out), box)


def kerb_height(m: dict | None, P: dict) -> tuple:
    """-> (h m, rule, step) of one car way: lidar median (clamped to [kerb_min, kerb_max], counted) or default."""
    hmin, hmax = param(P, "kerb_min_mm") / 1000.0, param(P, "kerb_max_mm") / 1000.0
    if m is not None and m.get("h_median_m") is not None:
        h = float(m["h_median_m"])
        rule = "lidar_median"
        if h < hmin:
            h, rule = hmin, "lidar_median+floor"
        elif h > hmax:
            h, rule = hmax, "lidar_median+cap"
        return h, rule, "lidar-kerb-height@1"
    return param(P, "kerb_default_mm") / 1000.0, "default", "kerb-default-height@1"


# ---- GROUND-9 (i): rounded kerb corners (opt-in `kerb_corner_radius_mm` > 0) ---------------------------------------------
def load_corners(inp) -> list:
    """kerb_obs document -> [(x, y, r_m)] of lidar-measured kerb-return radii (optional key `corners`; none if absent)."""
    doc = json.loads(inp.path.read_bytes())
    if doc.get("schema") != "o3e.kerb_obs" or doc.get("schema_version") != 1:
        raise AdapterError(f"input {inp.name}: not an o3e.kerb_obs v1 document")
    return [(float(c["xy"][0]), float(c["xy"][1]), float(c["r_mm"]) / 1000.0) for c in doc.get("corners", [])]


def corners_enabled(P: dict) -> bool:
    return bool(P.get("kerbs_osm")) and param(P, "kerb_corner_radius_mm") > 0


def _block_corners(ring):
    """Convex corners of a carriageway hole (block outline): [(V, interior angle deg, leg len a, leg len b)] taken from the
    Douglas-Peucker 0.15 m skeleton of the ring (its vertices are ring vertices), corners 50..140 deg only (round caps of
    way ends and shallow bends are not corners)."""
    blk = shapely.Polygon(ring)
    r = shapely.simplify(blk.exterior, 0.15)
    c = np.asarray(r.coords)[:-1]
    n = len(c)
    ccw = shapely.is_ccw(blk.exterior)
    out = []
    for i in range(n):
        a, b, e = c[i - 1], c[i], c[(i + 1) % n]
        u, v = b - a, e - b
        lu, lv = float(np.hypot(*u)), float(np.hypot(*v))
        if lu < 1e-6 or lv < 1e-6:
            continue
        turn = np.degrees(np.arctan2(u[0] * v[1] - u[1] * v[0], u @ v))
        turn = turn if ccw else -turn
        interior = 180.0 - turn
        if 50.0 <= interior <= 140.0 and turn > 0:
            out.append((b, float(interior), lu, lv))
    return out


def round_corners(road_cands, buildings, obs, P, box, report):
    """ONE rule (GROUND-9): every convex block corner of the carriageway union gets a circular kerb return. Radius = the lidar
    measurement within `kerb_corner_match_mm` of the corner if a `corners` entry exists (clamped to [min, max]), else
    `kerb_corner_radius_mm`; shrunk by 25 % steps (min `kerb_corner_min_mm`) until the fillet is shorter than half of each
    leg and keeps `kerb_corner_clear_mm` from every building; if even the minimum does not fit the corner stays sharp
    (counted). Fillet piece = block - opening(block, r) near the corner, given to the car way nearest the corner (smallest key
    on ties); it overlaps the old carriageway by 5 cm so the union has no sliver. Replaces: sharp corners of the buffer union."""
    car = [(i, c, g) for i, (_, role, c, g) in enumerate(road_cands) if role == "road_car"]
    if not car:
        return road_cands
    U = shapely.union_all([g for _, _, g in car])
    rmin, rmax = param(P, "kerb_corner_min_mm") / 1000.0, param(P, "kerb_corner_max_mm") / 1000.0
    rdef = param(P, "kerb_corner_radius_mm") / 1000.0
    clear = param(P, "kerb_corner_clear_mm") / 1000.0
    match = param(P, "kerb_corner_match_mm") / 1000.0
    bld = shapely.buffer(shapely.union_all(buildings), clear) if buildings else shapely.Polygon()
    shapely.prepare(bld)
    obs_xy = np.array([(x, y) for x, y, _ in obs]) if obs else np.zeros((0, 2))
    inner = shapely.buffer(box, -2.0)
    stats = {"corners": 0, "rounded": 0, "measured": 0, "clamped_legs": 0, "clamped_building": 0, "sharp_no_fit": 0}
    radii, add = [], {}
    corners = []
    for blk in sorted(shapely.get_parts(shapely.difference(box, U)), key=lambda g: (g.bounds, g.area)):
        if blk.geom_type != "Polygon" or blk.area < 40.0:
            continue
        for V, ang, lu, lv in _block_corners(blk.exterior.coords):
            if shapely.contains_xy(inner, V[0], V[1]):
                corners.append((tuple(map(float, V)), ang, lu, lv, blk))
    corners.sort(key=lambda c: c[0])
    for V, ang, lu, lv, blk in corners:
        stats["corners"] += 1
        r0, src = rdef, "default"
        if len(obs_xy):
            dd = np.hypot(*(obs_xy - np.array(V)).T)
            j = int(np.argmin(dd))
            if dd[j] <= match:
                r0, src = min(max(obs[j][2], rmin), rmax), "measured"
        half = np.tan(np.radians(ang) / 2.0)             # tangent length t = r / tan(interior / 2)
        r, F, why = r0, None, ""
        while r >= rmin - 1e-9:
            t = r / half
            if t > 0.5 * min(lu, lv):
                why, r = "legs", r * 0.75
                continue
            op = shapely.buffer(shapely.buffer(blk, -r, quad_segs=16), r, quad_segs=16)
            d = shapely.intersection(shapely.difference(blk, op), shapely.buffer(shapely.Point(V), t * 1.05 + 0.2))
            parts = [q for q in shapely.get_parts(d) if q.geom_type == "Polygon" and q.area > 0.05]
            if not parts:
                why, r = "legs", r * 0.75
                continue
            q = min(parts, key=lambda g: (shapely.distance(g, shapely.Point(V)), -g.area))
            if shapely.intersects(q, bld):
                why, r = "building", r * 0.75
                continue
            F = q
            break
        if F is None:
            stats["sharp_no_fit"] += 1
            continue
        if r < r0 - 1e-9:
            stats["clamped_" + why] += 1
        stats["rounded"] += 1
        stats["measured"] += src == "measured"
        radii.append(int(round(r * 1000)))
        Fx = F                                    # shares its legs exactly with the block ring (no overlap band: it would carry another way's area into this way)
        k = min(car, key=lambda c: (shapely.distance(c[2], shapely.Point(V)), c[1].key))[0]
        add.setdefault(k, []).append(Fx)
    out = list(road_cands)
    for k in sorted(add):
        pr, role, c, g = out[k]
        out[k] = (pr, role, c, shapely.set_precision(shapely.union_all([g] + add[k]), meshing.WELD_MM / 1000.0))   # the partition's own 1 mm lattice: legs merge, no hairline gap
    stats["radius_mm_sorted"] = sorted(radii)
    report["kerb_corners"] = stats
    return out


# ---- crossings and ramps (before the partition) ----------------------------------------------------------------------
def osm_nodes(path, epsg: int, bbox):
    """Crossing and kerb nodes of the OSM document (load_osm keeps no nodes): [(key, xy, tags)]."""
    from .sources_no import LonLatToRegion
    doc = json.loads(path.read_bytes())
    conv = LonLatToRegion(epsg)
    out = []
    for e in doc["elements"]:
        tg = e.get("tags") or {}
        if e["type"] != "node" or not (tg.get("highway") == "crossing" or "kerb" in tg or tg.get("barrier") == "kerb"):
            continue
        xy = conv([{"lon": e["lon"], "lat": e["lat"]}])[0]
        if bbox[0] <= xy[0] < bbox[2] and bbox[1] <= xy[1] < bbox[3]:
            out.append((f"node/{e['id']}", xy, {k: str(v) for k, v in tg.items()}))
    return sorted(out)


def _end_extensions(part, key_base, C, Cb, reach, pts, add):
    """GROUND-6 E1 (opt-in `ramp_end_reach_mm` > 0): a crossing way whose END node lies inside the approximate carriageway C
    (the outline is wider than the real kerb there) never crosses the outline at that end, so HEAD makes no site. The end is
    extended along its last segment by at most `reach`; the first crossing of the outline gives the site (axis = the extended
    line). Skipped when the way already has an outline crossing within 2 m of the end (that end has its site)."""
    c = np.asarray(part.coords)
    for tag, i, j in (("e0", 0, 1), ("e1", -1, -2)):
        t = c[i] - c[j]
        nt = np.hypot(*t)
        if nt < 1e-6:
            continue
        t = t / nt
        e = shapely.Point(c[i])
        if not shapely.contains(C, e) or (len(pts) and np.hypot(*(pts - c[i]).T).min() < 2.0):
            continue
        ext = shapely.LineString([c[i], c[i] + reach * t])
        hit = shapely.get_coordinates(shapely.intersection(ext, Cb))
        if not len(hit):
            continue
        X = hit[np.argmin(np.hypot(*(hit - c[i]).T))]
        add(f"{key_base}.{tag}", shapely.LineString([c[i] - 1.0 * t, X + 1.0 * t]), np.array([X]))


def ramp_sites(sb, road_cands, walk_ways, nodes, P):
    """Crossing points on the approximate carriageway outline -> ramp candidates.
    road_cands: [(prec, role, Cand, geom)] (car); walk_ways: [OsmRecord] with footway=crossing; nodes: osm_nodes().
    Returns ([(key, X, n, t, evidence, kerb_tag)], counts)."""
    box = shapely.box(*sb.bbox)
    car = [g for _, role, _, g in road_cands if role == "road_car"]
    if not car:
        return [], {}
    bld = shapely.union_all([g for _, _, _, g in sb._kerb_building_cands]) if sb._kerb_building_cands else None
    C = shapely.union_all(car)
    if bld is not None:
        C = shapely.difference(C, bld)
    Cb = shapely.boundary(C)
    shapely.prepare(C)
    reach = param(P, "kerb_tag_reach_mm") / 1000.0
    kerb_nodes = [(k, xy, tg) for k, xy, tg in nodes if "kerb" in tg or tg.get("barrier") == "kerb"]
    kn_xy = np.array([xy for _, xy, _ in kerb_nodes]) if kerb_nodes else np.zeros((0, 2))
    cnt = {"crossing_points": 0, "ramps_osm_tag": 0, "ramps_inferred": 0, "raised_no_ramp": 0}
    sites = []

    def add(key_base, line, pts):
        for k, X in enumerate(pts):
            # ramp axis along the crossing line, pointing out of the carriageway
            s = shapely.line_locate_point(line, shapely.Point(X))
            a = line.interpolate(max(s - 1.0, 0.0))
            b = line.interpolate(min(s + 1.0, line.length))
            d = np.array([b.x - a.x, b.y - a.y])
            if np.hypot(*d) < 1e-6:
                continue
            d /= np.hypot(*d)
            pin, pout = shapely.contains_xy(C, *(X - 0.3 * d)), shapely.contains_xy(C, *(X + 0.3 * d))
            if pin and not pout:
                n = d
            elif pout and not pin:
                n = -d
            else:
                continue
            cnt["crossing_points"] += 1
            tag, ev = None, "INFERRED"
            if len(kn_xy):
                dist = np.hypot(*(kn_xy - X).T)
                j = int(np.argmin(dist))
                if dist[j] <= reach:
                    tag = kerb_nodes[j][2].get("kerb")
                    ev = "OSM_TAG" if tag else "INFERRED"
            if tag == "raised":
                cnt["raised_no_ramp"] += 1
                continue
            cnt["ramps_osm_tag" if ev == "OSM_TAG" else "ramps_inferred"] += 1
            sites.append((f"{key_base}#ramp{k}", np.asarray(X, np.float64), n, np.array([-n[1], n[0]]), ev, tag or ""))

    end_reach = param(P, "ramp_end_reach_mm") / 1000.0       # GROUND-6 E1, opt-in (0 = off)
    covered = []
    for w in walk_ways:
        for pi, part in enumerate(g for g in shapely.get_parts(w.geom) if g.geom_type == "LineString"):
            inter = shapely.intersection(part, Cb)
            pts = shapely.get_coordinates(inter)
            if end_reach > 0:
                _end_extensions(part, w.key + (f".{pi}" if pi else ""), C, Cb, end_reach, pts, add)
            if not len(pts):
                continue
            order = np.argsort(shapely.line_locate_point(part, shapely.points(pts)))
            add(w.key + (f".{pi}" if pi else ""), part, pts[order])
            covered.append(part)
    cov = shapely.union_all(covered) if covered else None
    car_lines = [(c.key, c.data["parts"]) for _, role, c, _ in road_cands if role == "road_car"]
    car_ml = shapely.multilinestrings([p for _, ps in car_lines for p in ps])
    for key, xy, tg in nodes:
        if tg.get("highway") != "crossing":
            continue
        P0 = shapely.Point(xy)
        if cov is not None and shapely.distance(P0, cov) < 3.0:
            continue                                   # already a crossing way
        if not shapely.contains(C, P0):
            continue
        # crossing line perpendicular to the car way at the node
        s = shapely.line_locate_point(car_ml, P0)
        q = shapely.line_interpolate_point(car_ml, s)
        near = shapely.get_parts(car_ml)[int(np.argmin(shapely.distance(shapely.get_parts(car_ml), q)))]
        s2 = shapely.line_locate_point(near, P0)
        a, b = near.interpolate(max(s2 - 1.0, 0.0)), near.interpolate(min(s2 + 1.0, near.length))
        t = np.array([b.x - a.x, b.y - a.y])
        if np.hypot(*t) < 1e-6:
            continue
        t /= np.hypot(*t)
        n = np.array([-t[1], t[0]])
        line = shapely.linestrings([xy - 25 * n, xy + 25 * n])
        pts = shapely.get_coordinates(shapely.intersection(line, Cb))
        if not len(pts):
            continue
        sv = (pts - xy) @ n
        pick = [pts[sv > 0][np.argmin(sv[sv > 0])]] if (sv > 0).any() else []
        pick += [pts[sv < 0][np.argmax(sv[sv < 0])]] if (sv < 0).any() else []
        add(key, line, np.array(pick))
    del box
    return sites, cnt


FLARE_FLOOR_M = (GATE_T_MM + 2) / 1000.0      # GROUND-10 I-SEAM: lowest raised join between two owners (gate distance + 2 mm)


def flared_frame(site, P, hs):
    """GROUND-9/10 (ii), `ramp_shape` = "flared": geometry of one lowered-kerb ramp in the site frame (u along n out of the carriageway,
    v along t). Central width 2a (`ramp_width_mm`), running slope sr (1:12 = 83 permille): run = hs / sr; side flares of slope sf
    (1:10 = 100 permille): flare length f = hs / sf; hs = the nominal kerb height of the site (m).
    Three face groups, one height function each (KerbField.ramp_z_for / flare_z_for): the central group C (everything of R outside the two
    flare triangles; flush at the carriageway, plane sr * d), the flare triangles T (P0 = (0, +-a), P1 = (0, +-(a + f)), P2 = (run, +-(a + f)); a
    plane that starts at FLOOR above the carriageway at the kerb line, GROUND-10 seam rule I-SEAM) and the margin.
    Returns (Z zone incl. margin, R rectangle |v| <= a + f, u in [-0.5, run], crease lines P0-P2, frame tuple, [T_left, T_right])."""
    _, X, n, t, _, _ = site
    a = param(P, "ramp_width_mm") / 2000.0
    sr, sf = param(P, "ramp_run_slope_permille") / 1000.0, param(P, "ramp_flare_slope_permille") / 1000.0
    run, f = hs / sr, hs / sf
    m = param(P, "ramp_margin_mm") / 1000.0

    def pt(u, v):
        return X + u * n + v * t

    def rect(half, u0, u1):
        return shapely.Polygon([pt(u0, -half), pt(u0, half), pt(u1, half), pt(u1, -half)])
    R = rect(a + f, -0.5, run)
    Z = rect(a + f + m, -0.5 - m, run + m)
    creases = [shapely.LineString([pt(0.0, s * a), pt(run, s * (a + f))]) for s in (-1.0, 1.0)]
    # the flare group reaches 0.5 m behind the kerb line (like R): the carriageway edge is then inside it, never on its boundary (an edge
    # at u = 0 differs from the lattice-noded carriageway edge by about 1 mm and would leave a steep 1 mm sliver of the central group)
    tri = [shapely.Polygon([pt(-0.5, s * a), pt(-0.5, s * (a + f)), pt(run, s * (a + f)), pt(0.0, s * a)]) for s in (-1.0, 1.0)]
    fr = (np.asarray(X, np.float64), np.asarray(t, np.float64), np.asarray(n, np.float64), a, sr, sf, float(hs), FLARE_FLOOR_M, f, run)
    return Z, R, creases, fr, tri


def flare_groups(R_all, central_polys, tris):
    """(C, Fl): the flare group Fl = (union of the flare triangles of the cluster, inside R_all) minus the union of the central
    parts of the cluster's sites; C = R_all minus Fl. Disjoint and exhaustive, so every face of the ramp is in exactly one group."""
    fl = shapely.difference(shapely.intersection(shapely.union_all(tris), R_all), shapely.union_all(central_polys))
    parts = [q for q in shapely.get_parts(fl) if q.geom_type == "Polygon" and q.area > 1e-4]
    Fl = shapely.union_all(parts) if parts else shapely.Polygon()
    C = shapely.difference(R_all, Fl) if not Fl.is_empty else R_all
    return C, Fl


def ramp_rects(site, P):
    """(Z rectangle incl. margins on all four sides, ramp rectangle reaching 0.5 m into the carriageway; the
    carriageway cuts both)."""
    _, X, n, t, _, _ = site
    a = param(P, "ramp_width_mm") / 2000.0
    r = param(P, "ramp_run_mm") / 1000.0 + 0.3          # ramp polygon a little deeper than the run (back line flat)
    m = param(P, "ramp_margin_mm") / 1000.0

    def rect(half, back, depth):
        c = [X - half * t - back * n, X + half * t - back * n, X + half * t + depth * n, X - half * t + depth * n]
        return shapely.Polygon(c)
    # the zone also has a margin on the carriageway side: where the carriageway is shallower than the ramp base
    # (near a corner), the ramp still borders only its own margin, never another owner (K2)
    return rect(a + m, 0.5 + m, r + m), rect(a, 0.5, r)


CLOSE_M = 0.06                          # > T = 50 mm: no neck or notch of a merged zone is narrower than 2 x this


def _close(g):
    """Morphological closing with square corners: two rectangles that only just overlap would leave a neck of
    micro-metre edges that the partition and the exact gate cannot represent (a sliver wall); a neck narrower than
    2 x CLOSE_M is filled instead. A single rectangle is returned unchanged."""
    c = shapely.buffer(shapely.buffer(g, CLOSE_M, join_style="mitre", mitre_limit=5.0),
                       -CLOSE_M, join_style="mitre", mitre_limit=5.0)
    return c if c.geom_type == "Polygon" and not c.is_empty else g


def _site_hs(sb, road_cands, X, P):
    """Nominal kerb height (m) of a ramp site: the highest kerb height of the car ways within 12 m (the walk offset o never exceeds it)."""
    kh = getattr(sb, "_kerb_h", {}) or {}
    p = shapely.Point(X)
    hs = [kh[c.key][0] for _, role, c, g in road_cands if role == "road_car" and c.key in kh and shapely.distance(g, p) <= 12.0]
    return max(hs) if hs else param(P, "kerb_default_mm") / 1000.0


def _plan_ramps_merged(sites, water, edge, P, cnt, shapes=None):
    """GROUND-5 (DESIGN GROUND-3 P3, R1), opt-in `ramp_merge`: water/box-edge sites are dropped as before; the others are
    grouped by union-find over `Z_i intersects Z_j` (key-sorted, so the result does not depend on input order); each
    cluster is ONE kerb_ramp feature (zone = union of Z, ramp = union of R, key = first key, `~<n>` suffix when n > 1
    sites). A cluster whose union ramp area exceeds ramp_cluster_max_m2 is split back to the old greedy single ramps
    (later overlapping ones dropped, counted as dropped_cluster_cap)."""
    from .scene_no import Cand
    drop_we, cap_drop = 0, 0
    items = []
    for s in sorted(sites, key=lambda s: s[0]):
        Z, R = (shapes[s[0]][:2] if shapes else ramp_rects(s, P))
        if shapely.intersects(Z, water) or shapely.intersects(Z, edge):
            drop_we += 1
            continue
        items.append((s, Z, R))
    par = list(range(len(items)))

    def find(x):
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x
    for i in range(len(items)):
        for j in range(i):
            if shapely.intersects(items[i][1], items[j][1]):
                a, b = find(i), find(j)
                par[max(a, b)] = min(a, b)
    groups = {}
    for i in range(len(items)):
        groups.setdefault(find(i), []).append(i)
    cap = float(param(P, "ramp_cluster_max_m2"))
    cands, lines, merged, nclust = [], [], 0, 0
    for root in sorted(groups):
        ix = groups[root]
        R = shapely.union_all([items[i][2] for i in ix]) if len(ix) > 1 else items[ix[0]][2]
        if len(ix) > 1 and R.area > cap:
            kept = []
            for i in ix:
                if any(shapely.intersects(items[i][1], items[j][1]) for j in kept):
                    cap_drop += 1
                else:
                    kept.append(i)
            parts = [[i] for i in kept]
        else:
            parts = [ix]
        for part in parts:
            s0 = items[part[0]][0]
            if len(part) == 1:
                Zc, Rc, key, data = items[part[0]][1], items[part[0]][2], s0[0], {"site": s0}
            else:
                Zc = _close(shapely.union_all([items[i][1] for i in part]))
                Rc = shapely.intersection(_close(shapely.union_all([items[i][2] for i in part])), Zc)
                key = f"{s0[0]}~{len(part)}"
                data = {"site": s0, "sites": [items[i][0] for i in part]}
                merged += len(part)
            data.update(ramp=Rc, zone=Zc)
            nclust += 1
            lines.append(shapely.boundary(Rc))
            if shapes:
                sh = [shapes[items[i][0][0]] for i in part]
                data["frames"] = [x[3] for x in sh]
                lines.extend(cr for x in sh for cr in x[2])
                cen = [shapely.difference(items[i][2], shapely.union_all(shapes[items[i][0][0]][4])) for i in part]
                data["ramp"], data["flare"] = flare_groups(Rc, cen, [q for x in sh for q in x[4]])
                if not data["flare"].is_empty:
                    lines.append(shapely.boundary(data["flare"]))
            cands.append((RAMP_PREC, RAMP_ROLE, Cand(key, data), Zc))
    cnt.update(dropped_water_or_box_edge=drop_we, dropped_overlap=0, dropped_cluster_cap=cap_drop,
               merged_sites=merged, clusters=nclust, ramps=len(cands))
    return cands, lines, cnt


def plan_ramps(sb, road_cands, P):
    """Ramp candidates (role kerb_ramp) and their ramp outlines (extra arrangement lines), K5 exclusions applied."""
    walk = [h for h in sb.osm["highway"] if h.tags.get("footway") == "crossing" or h.tags.get("highway") == "crossing"]
    nodes = osm_nodes(sb.inputs["osm"].path, sb.epsg, sb.bbox)
    sites, cnt = ramp_sites(sb, road_cands, walk, nodes, P)
    from .scene_no import Cand
    water = shapely.union_all([sb.sea] + [w.geom for w in sb.osm["water"]])
    edge = shapely.buffer(shapely.boundary(shapely.box(*sb.bbox)), 1.0)
    shapes = None
    if param(P, "ramp_shape") == "flared":                # GROUND-9 (ii)
        shapes = {s[0]: flared_frame(s, P, _site_hs(sb, road_cands, s[1], P)) for s in sites}
    elif param(P, "ramp_shape") != "rect":
        raise AdapterError(f"KERB-1: ramp_shape {param(P, 'ramp_shape')!r} not in ('rect', 'flared')")
    if param(P, "ramp_merge"):
        return _plan_ramps_merged(sites, water, edge, P, cnt, shapes)
    cands, lines, rects, drop = [], [], [], {"water_or_box_edge": 0, "overlap": 0}
    for s in sorted(sites, key=lambda s: s[0]):
        Z, R = (shapes[s[0]][:2] if shapes else ramp_rects(s, P))
        if shapely.intersects(Z, water) or shapely.intersects(Z, edge):
            drop["water_or_box_edge"] += 1
            continue
        if any(shapely.intersects(Z, q) for q in rects):
            drop["overlap"] += 1
            continue
        rects.append(Z)
        dat = {"site": s, "ramp": R, "zone": Z}
        lines.append(shapely.boundary(R))
        if shapes:
            dat["frames"] = [shapes[s[0]][3]]
            lines.extend(shapes[s[0]][2])
            cen = [shapely.difference(R, shapely.union_all(shapes[s[0]][4]))]
            dat["ramp"], dat["flare"] = flare_groups(R, cen, shapes[s[0]][4])
            if not dat["flare"].is_empty:
                lines.append(shapely.boundary(dat["flare"]))
        cands.append((RAMP_PREC, RAMP_ROLE, Cand(s[0], dat), Z))
    cnt.update({f"dropped_{k}": v for k, v in drop.items()}, ramps=len(cands))
    return cands, lines, cnt


# ---- after the partition: kerb lines, offset field, walls --------------------------------------------------------------
def _directed_keys(faces):
    """Set (as sorted int pairs array) of DIRECTED ring edges (a -> b) of faces oriented CCW (holes CW): the face lies
    to the LEFT of every listed edge. Exact (lattice keys), unlike a containment probe on short or corner segments."""
    out = []
    for f in shapely.orient_polygons(np.asarray(faces, dtype=object)) if len(faces) else []:
        for ring in meshing.rings_of(f):
            ax, ay = meshing.lattice_key(ring[:-1, 0], ring[:-1, 1])
            bx, by = meshing.lattice_key(ring[1:, 0], ring[1:, 1])
            out.append(np.stack([ax * (1 << 32) + ay, bx * (1 << 32) + by], 1))
    return np.concatenate(out) if out else np.zeros((0, 2), np.int64)


def _left_of(P0, P1, directed):
    """+1 where the directed edge P0 -> P1 is in `directed` (the face is on its left), else -1."""
    ax, ay = meshing.lattice_key(P0[:, 0], P0[:, 1])
    bx, by = meshing.lattice_key(P1[:, 0], P1[:, 1])
    q = np.stack([ax * (1 << 32) + ay, bx * (1 << 32) + by], 1)
    _, iq, _ = _match(q, directed)
    f = -np.ones(len(P0), np.int64)
    f[iq] = 1
    return f


def _face_edges(faces):
    """Ring segments of an array of faces -> (ka, kb lattice int keys (unordered pair sorted), a xy, b xy, face idx)."""
    ka, kb, A, B, F = [], [], [], [], []
    for i, f in enumerate(faces):
        for ring in meshing.rings_of(f):
            a, b = ring[:-1], ring[1:]
            A.append(a)
            B.append(b)
            F.append(np.full(len(a), i, np.int64))
    if not A:
        z = np.zeros(0, np.int64)
        return z, z, np.zeros((0, 2)), np.zeros((0, 2)), z
    A, B, F = np.concatenate(A), np.concatenate(B), np.concatenate(F)
    ax, ay = meshing.lattice_key(A[:, 0], A[:, 1])
    bx, by = meshing.lattice_key(B[:, 0], B[:, 1])
    k1, k2 = ax * (1 << 32) + ay, bx * (1 << 32) + by
    return np.minimum(k1, k2), np.maximum(k1, k2), A, B, F


TIE_M = 0.003          # GROUND-11: kerb segments closer than this to a point count as the same kerb line for its height


class KerbField:
    """K, o(x, y), ramp heights and the wall plan of one scene (built by sb._level0_ready)."""

    def __init__(self, sb, P):
        self.sb, self.P = sb, P
        self.B = param(P, "kerb_band_mm") / 1000.0
        self.L = param(P, "kerb_blend_mm") / 1000.0
        self.run = param(P, "ramp_run_mm") / 1000.0
        self.raise_mode = param(P, "kerb_raise_mode")
        self.flared = param(P, "ramp_shape") == "flared"
        if self.raise_mode == "station":
            self.stations = getattr(sb, "_kerb_stations", None)
            if self.stations is None:
                raise AdapterError("KERB-1: kerb_raise_mode 'station' needs the kerb_obs input")
            self.station_reach = param(P, "kerb_station_reach_mm") / 1000.0
            self.hmin, self.hmax = param(P, "kerb_min_mm") / 1000.0, param(P, "kerb_max_mm") / 1000.0
        if self.raise_mode not in RAISE_MODES:
            raise AdapterError(f"KERB-1: kerb_raise_mode {self.raise_mode!r} not in {RAISE_MODES}")
        C = [p for p in sb.L0 if p.inp == "road_car"]
        R = [p for p in sb.L0 if p.inp in WALK_INPUTS]
        cf = np.concatenate([p.faces for p in C]) if C else np.zeros(0, dtype=object)
        cown = np.concatenate([np.full(len(p.faces), i) for i, p in enumerate(C)]) if C else np.zeros(0, np.int64)
        rf = [p.faces for p in R] + ([sb._unowned] if len(sb._unowned) else [])
        rf = np.concatenate(rf) if rf else np.zeros(0, dtype=object)
        # ramp faces (inside a ramp piece's ramp rectangle) and their owner
        ramp_mask = np.zeros(len(rf), bool)
        flare_mask = np.zeros(len(rf), bool)
        rown = np.full(len(rf), -1, np.int64)
        off = 0
        self.ramps = [p for p in R if p.inp == RAMP_ROLE]
        self.piece_ramp_mask = {}
        self.piece_flare_mask = {}
        ramp_ix = {id(p): j for j, p in enumerate(self.ramps)}     # identity, not dataclass equality
        for p in R:
            if p.inp == RAMP_ROLE:
                reps = shapely.get_coordinates(shapely.point_on_surface(p.faces))
                rr = p.rec.data["ramp"]
                shapely.prepare(rr)
                ramp_mask[off:off + len(p.faces)] = shapely.contains_xy(rr, reps[:, 0], reps[:, 1])
                self.piece_ramp_mask[id(p)] = ramp_mask[off:off + len(p.faces)].copy()
                fl = p.rec.data.get("flare") if self.flared else None
                if fl is not None and not fl.is_empty:            # GROUND-10: the flare group, disjoint from the central group
                    shapely.prepare(fl)
                    flare_mask[off:off + len(p.faces)] = shapely.contains_xy(fl, reps[:, 0], reps[:, 1])
                self.piece_flare_mask[id(p)] = flare_mask[off:off + len(p.faces)].copy()
                rown[off:off + len(p.faces)] = ramp_ix[id(p)]
            off += len(p.faces)
        self.rf, self.ramp_mask, self.flare_mask, self.rown = rf, ramp_mask, flare_mask, rown
        ca, cb, cA, cB, cF = _face_edges(cf)
        ra, rb, rA, rB, rF = _face_edges(rf)
        self.c_vertex_keys = np.unique(np.concatenate([ca, cb]))
        self.c_directed = _directed_keys(cf)
        self.ramp_directed = [_directed_keys(rf[(rown == j) & ramp_mask]) for j in range(len(self.ramps))]
        # K = carriageway edges shared with a non-carriageway draped face
        ckey = np.stack([ca, cb], 1)
        rkey = np.stack([ra, rb], 1)
        _, ci, ri = _match(ckey, rkey)
        self.kA, self.kB = cA[ci], cB[ci]
        self.k_owner = np.array([C[cown[cF[i]]].rec.key for i in ci], dtype=object) if len(ci) else np.zeros(0, object)
        self.k_ramp = ramp_mask[rF[ri]] if len(ri) else np.zeros(0, bool)
        self.k_flare = flare_mask[rF[ri]] if len(ri) else np.zeros(0, bool)
        self.k_rface = rF[ri]
        hs = sb._kerb_h
        self.k_h = np.array([hs[k][0] for k in self.k_owner], np.float64) if len(ci) else np.zeros(0)
        self.tree = shapely.STRtree(shapely.linestrings(np.stack([self.kA, self.kB], 1))) if len(ci) else None
        # ramp-internal edges (ramp face | margin face of the same ramp piece) -> returned faces
        self.ret, self.ret_f, self.ret_fm = [], [], []
        m_r = ramp_mask[rF]
        m_f = flare_mask[rF]
        if self.ramps:
            for j in range(len(self.ramps)):
                sel_r = np.flatnonzero(m_r & (rown[rF] == j))
                sel_m = np.flatnonzero(~m_r & ~m_f & (rown[rF] == j))
                _, i1, i2 = _match(rkey[sel_r], rkey[sel_m])
                self.ret.append((rA[sel_r][i1], rB[sel_r][i1]))
                sel_f = np.flatnonzero(m_f & (rown[rF] == j))             # GROUND-10: central | flare edges (same owner), tops = flare plane
                _, i1, i2 = _match(rkey[sel_r], rkey[sel_f])
                self.ret_f.append((rA[sel_r][i1], rB[sel_r][i1]))
                # GROUND-12: flare | margin edges (same owner). The flare plane and the margin height can differ along the shared edge
                # (up to 0.16 m on the level 25 ramps); without a wall that step is an open slit (dark crease). Flared only.
                _, i1, i2 = _match(rkey[sel_f], rkey[sel_m])
                self.ret_fm.append((rA[sel_f][i1], rB[sel_f][i1]) if self.flared else (np.zeros((0, 2)), np.zeros((0, 2))))
            # K2 fail-closed: a ramp face must not share an edge with a non-carriageway face of another owner
            sel_r = np.flatnonzero(m_r | m_f)
            sel_o = np.flatnonzero(rown[rF] < 0)
            _, i1, _ = _match(rkey[sel_r], rkey[sel_o])
            if len(i1):
                raise AdapterError(f"KERB-1: {len(i1)} ramp face edges border another owner's raised ground "
                                   f"(first at {rA[sel_r][i1[0]].tolist()}): a taper between owners")
        L = np.hypot(*(self.kB - self.kA).T) if len(ci) else np.zeros(0)
        self.stats = {"kerb_line_mm": int(round(float(L.sum()) * 1000)),        # report: integers only (canonical)
                      "kerb_line_flush_ramp_mm": int(round(float(L[self.k_ramp].sum()) * 1000))}
        if self.flared:
            self.stats["kerb_line_flare_mm"] = int(round(float(L[self.k_flare].sum()) * 1000))

    def offset(self, x, y):
        x, y = np.asarray(x, np.float64), np.asarray(y, np.float64)
        if self.tree is None or not x.size:
            return np.zeros(x.shape), np.full(x.shape, np.inf)
        pts = shapely.points(x.ravel(), y.ravel())
        idx, dist = self.tree.query_nearest(pts, return_distance=True, all_matches=False)
        d = np.full(x.size, np.inf)
        d[idx[0]] = dist
        h = np.zeros(x.size)
        h[idx[0]] = self.k_h[idx[1]]
        if getattr(self, "P", None) is not None and corners_enabled(self.P):
            # GROUND-11: at a point within TIE_M of several kerb segments (a fillet leg lies on another way's kerb line, kerb heights may differ) the
            # nearest segment is decided by lattice noise, so the height was not a function of the point; take the maximum over all segments in reach
            # (deterministic, one value for wall ends and walk vertices alike). Only with corner rounding on (default and ramp-only output unchanged).
            near_pt = np.flatnonzero(d < TIE_M)
            if len(near_pt):
                qi, ti = self.tree.query(pts[near_pt], predicate="dwithin", distance=TIE_M)
                if len(qi):
                    hm = h.copy()
                    np.maximum.at(hm, near_pt[qi], self.k_h[ti])
                    h = hm
        w = np.clip((self.B + self.L - d) / self.L, 0.0, 1.0)
        o = h * w
        mode = getattr(self, "raise_mode", "add")
        if mode in ("deficit", "station"):
            # GROUND-4 (DESIGN GROUND-3 P2, H1): the DEM already holds the walk level beyond the smeared kerb face, so the
            # raise is only the deficit to z_ref + h*w; z_ref = ground_z at the nearest point of the nearest kerb line
            # (the carriageway level there; at a kerb vertex that point is the vertex, so o = h exactly: K2 kept).
            near = np.isfinite(d) & (w > 0)
            o = np.zeros(x.size)
            if near.any():
                sidx = np.zeros(x.size, np.int64)
                sidx[idx[0]] = idx[1]
                si = sidx[near]
                A, Bv = self.kA[si], self.kB[si]
                e = Bv - A
                t = np.clip(((x.ravel()[near] - A[:, 0]) * e[:, 0] + (y.ravel()[near] - A[:, 1]) * e[:, 1])
                            / np.maximum((e * e).sum(1), 1e-18), 0.0, 1.0)
                q = A + t[:, None] * e
                zref = self.sb.ground_z(q[:, 0], q[:, 1])
                gz = self.sb.ground_z(x.ravel()[near], y.ravel()[near])
                hh = h[near]
                if mode == "station":                  # nearest measured station step of the same way (<= reach), else way h
                    hh = hh.copy()
                    own = self.k_owner[si]
                    for key in set(own.tolist()):
                        st = self.stations.get(key)
                        if st is None:
                            continue
                        m = own == key
                        dd = np.hypot(q[m, None, 0] - st[0][None, :, 0], q[m, None, 1] - st[0][None, :, 1])
                        j = dd.argmin(1)
                        ok = dd[np.arange(len(j)), j] <= self.station_reach
                        hm = hh[m]
                        hm[ok] = np.clip(st[1][j[ok]], self.hmin, self.hmax)
                        hh[m] = hm
                o[near] = np.maximum(0.0, zref + hh * w[near] - gz)
        return o.reshape(x.shape), d.reshape(x.shape)

    def rest_z(self, x, y):
        return self.sb.ground_z(x, y) + self.offset(x, y)[0]

    def ramp_z(self, x, y):
        x, y = np.asarray(x, np.float64), np.asarray(y, np.float64)
        o, d = self.offset(x, y)
        kx, ky = meshing.lattice_key(x, y)
        on_c = np.isin(kx * (1 << 32) + ky, self.c_vertex_keys)
        oz = np.where(on_c, 0.0, o * np.minimum(1.0, d / self.run))
        return self.sb.ground_z(x, y) + oz

    def _frame_terms(self, x, y, fr):
        """(|v| - a clipped at 0, u, d-free pieces) of one site frame for points x, y."""
        X, t, n, a, sr, sf, hs, fl, f, run = fr
        av = np.abs((x - X[0]) * t[0] + (y - X[1]) * t[1])
        u = (x - X[0]) * n[0] + (y - X[1]) * n[1]
        return av, u

    def ramp_z_for(self, ramp):
        """Height function of the CENTRAL group C of one ramp piece: the legacy depth ramp, or (flared) min(o, min over the cluster's sites of
        max(sr * d, sf * (|v| - a)+)); vertices on the carriageway edge are exactly flush (0; GROUND-10 I-SEAM: flush join, identical 3D vertex)."""
        frames = ramp.rec.data.get("frames") if self.flared else None
        if not frames:
            return self.ramp_z

        def fn(x, y):
            x, y = np.asarray(x, np.float64), np.asarray(y, np.float64)
            o, d = self.offset(x, y)
            kx, ky = meshing.lattice_key(x, y)
            on_c = np.isin(kx * (1 << 32) + ky, self.c_vertex_keys)
            best = o.copy()
            for fr in frames:
                av, _ = self._frame_terms(x, y, fr)
                a, sr, sf = fr[3], fr[4], fr[5]
                f = np.maximum(d * sr, np.maximum(av - a, 0.0) * sf)
                best = np.minimum(best, np.where(f >= o - 1e-4, o, f))
            return self.sb.ground_z(x, y) + np.where(on_c, 0.0, best)
        return fn

    def flare_z_for(self, ramp):
        """Height function of the FLARE group Fl (GROUND-10 seam rule I-SEAM): inside a site's flare triangle the plane
        FLOOR + (hs - FLOOR) * (|v| - a) / f (>= FLOOR on the whole kerb-line edge: a raised join, wall ends >= the gate distance), elsewhere the
        original formula; min(o, ...) over the sites. Never below the central function at the same point (g_i >= f_i), so a returned wall between
        the groups is never inverted. A flare vertex on the carriageway edge is at least min(o, FLOOR) above it."""
        frames = ramp.rec.data.get("frames")
        tol = 2e-3                                  # two lattice steps: kerb-line vertices are lattice-noded, about 1 mm off the frame

        def fn(x, y):
            x, y = np.asarray(x, np.float64), np.asarray(y, np.float64)
            o, d = self.offset(x, y)
            kx, ky = meshing.lattice_key(x, y)
            on_c = np.isin(kx * (1 << 32) + ky, self.c_vertex_keys)
            best = o.copy()
            for fr in frames:
                av, u = self._frame_terms(x, y, fr)
                a, sr, sf, hs, fl, f, run = fr[3], fr[4], fr[5], fr[6], fr[7], fr[8], fr[9]
                xx = av - a
                inT = (xx >= -tol) & (xx <= f + tol) & (u >= -0.5 - tol) & (u <= run * np.maximum(xx, 0.0) / f + tol)
                lifted = fl + (hs - fl) * np.clip(xx / f, 0.0, 1.0)
                g = np.where(inT, lifted, np.maximum(d * sr, np.maximum(xx, 0.0) * sf))
                best = np.minimum(best, np.where(g >= o - 1e-4, o, g))
            best = np.where(on_c, np.maximum(best, np.minimum(o, FLARE_FLOOR_M)), best)
            return self.sb.ground_z(x, y) + best
        return fn

    def walls(self, buildings):
        """{carriageway key: (verts, tris, length m, h p50 mm)} of kerb walls (K4) and per-ramp returned faces. GROUND-10: every wall (ordinary,
        flare wedge, returned) keeps `kerb_wall_clear_mm` from a building outline; wall end heights come from the SAME functions as the draped
        surface vertices (ramp_z_for / flare_z_for / rest_z), so the seam rule I-SEAM holds for surface and wall alike."""
        sb = self.sb
        out = {}
        self.wedge_range = {}                         # GROUND-15: carriageway key -> (first triangle, count) of the flare wedge block
        clear = param(self.P, "kerb_wall_clear_mm") / 1000.0
        bb = shapely.boundary(shapely.union_all(buildings)) if buildings else None

        def near_bld(a_, b_):
            if bb is None or not len(a_):
                return np.zeros(len(a_), bool)
            return shapely.dwithin(shapely.linestrings(np.stack([a_, b_], 1)), bb, clear)
        flat = self.k_ramp | self.k_flare
        keep = ~flat
        near = near_bld(self.kA, self.kB)
        if bb is not None and keep.any():
            self.stats["kerb_wall_skipped_near_building_mm"] = int(round(
                float(np.hypot(*(self.kB - self.kA)[keep & near].T).sum()) * 1000))
            keep &= ~near
        A, Bv, own = self.kA[keep], self.kB[keep], self.k_owner[keep]
        isw = np.zeros(len(A), bool)                  # GROUND-15: flare wedge walls (appended below, flared only)
        zt_a, zt_b = self.rest_z(A[:, 0], A[:, 1]), self.rest_z(Bv[:, 0], Bv[:, 1])
        zb_a, zb_b = sb.ground_z(A[:, 0], A[:, 1]), sb.ground_z(Bv[:, 0], Bv[:, 1])
        hmin = (GATE_T_MM + 1) / 1000.0
        if len(A) and (min((zt_a - zb_a).min(), (zt_b - zb_b).min()) < hmin):
            raise AdapterError("KERB-1: a kerb wall end is not above the gate distance (K2 violated)")
        if self.flared and self.k_ramp.any():
            # I-SEAM, flush side: every carriageway-edge vertex of a central ramp face is exactly at the carriageway height (identical 3D vertex)
            for j, ramp in enumerate(self.ramps):
                se = np.flatnonzero(self.k_ramp & (self.rown[self.k_rface] == j))
                if len(se):
                    fn = self.ramp_z_for(ramp)
                    for E in (self.kA[se], self.kB[se]):
                        if np.any(fn(E[:, 0], E[:, 1]) != sb.ground_z(E[:, 0], E[:, 1])):
                            raise AdapterError("KERB-1: I-SEAM: a flush ramp kerb-line vertex is not at the carriageway height")
        if self.flared and self.k_flare.any():
            # I-SEAM, raised side: the flare's kerb-line edge is a wedge wall from the ground to the flare surface; both ends >= the gate distance
            fa, fb, fo, fza, fzb, fta, ftb = [], [], [], [], [], [], []
            skipped = 0.0
            for j, ramp in enumerate(self.ramps):
                se = np.flatnonzero(self.k_flare & (self.rown[self.k_rface] == j))
                if not len(se):
                    continue
                fn = self.flare_z_for(ramp)
                a_, b_ = self.kA[se], self.kB[se]
                ta, tb = fn(a_[:, 0], a_[:, 1]), fn(b_[:, 0], b_[:, 1])
                ga, gb = sb.ground_z(a_[:, 0], a_[:, 1]), sb.ground_z(b_[:, 0], b_[:, 1])
                if min((ta - ga).min(), (tb - gb).min()) < hmin:
                    raise AdapterError("KERB-1: I-SEAM: a flare kerb-line vertex is between 0 and the gate distance above the carriageway")
                nb = near[se]
                skipped += float(np.hypot(*(b_ - a_)[nb].T).sum())
                ok = ~nb
                fa.append(a_[ok]), fb.append(b_[ok]), fo.append(self.k_owner[se][ok])
                fza.append(ga[ok]), fzb.append(gb[ok]), fta.append(ta[ok]), ftb.append(tb[ok])
            self.stats["flare_wall_skipped_near_building_mm"] = int(round(skipped * 1000))
            if fa:
                isw = np.concatenate([isw] + [np.ones(len(x), bool) for x in fa])
                A, Bv, own = np.concatenate([A] + fa), np.concatenate([Bv] + fb), np.concatenate([own] + fo)
                zb_a, zb_b = np.concatenate([zb_a] + fza), np.concatenate([zb_b] + fzb)
                zt_a, zt_b = np.concatenate([zt_a] + fta), np.concatenate([zt_b] + ftb)
        for k in sorted(set(own.tolist())):
            m = own == k
            v, t, w0, wn = owner_blocks(A[m], Bv[m], zb_a[m], zb_b[m], zt_a[m], zt_b[m], isw[m],
                                        lambda P0, P1: _left_of(P0, P1, self.c_directed))
            if wn:
                self.wedge_range[k] = (w0, wn)
            hh = np.concatenate([zt_a[m] - zb_a[m], zt_b[m] - zb_b[m]])
            out[k] = (v, t, float(np.hypot(*(Bv[m] - A[m]).T).sum()), int(round(np.median(hh) * 1000)))
        ret = {}
        ret_skipped = 0.0
        for j in range(len(self.ret)):
            parts = []
            for edges, topfn in ((self.ret[j], self.rest_z), (self.ret_f[j], self.flare_z_for(self.ramps[j]) if self.flared else None)):
                a, b = edges
                if not len(a) or topfn is None:
                    continue
                keepe = ~near_bld(a, b) if self.flared else np.ones(len(a), bool)       # clearance for returned walls: flared only (default stays byte-identical)
                ret_skipped += float(np.hypot(*(b - a)[~keepe].T).sum())
                parts.append((a[keepe], b[keepe], topfn))
            if not parts:
                continue
            rz = self.ramp_z_for(self.ramps[j])
            aa, bb_, zat, zbt, zab, zbb = [], [], [], [], [], []
            for a, b, topfn in parts:
                if not len(a):
                    continue
                za_t, zb_t = topfn(a[:, 0], a[:, 1]), topfn(b[:, 0], b[:, 1])
                za_b, zb_b = rz(a[:, 0], a[:, 1]), rz(b[:, 0], b[:, 1])
                if param(self.P, "ramp_merge"):
                    # GROUND-5: an end height under 1 mm is a tip, exactly 0 (a 3 um height leaves a near-degenerate sloped
                    # sliver triangle that the exact gate classes as flat and coincident with the walk faces)
                    za_t, zb_t = np.where(za_t - za_b < 1e-3, za_b, za_t), np.where(zb_t - zb_b < 1e-3, zb_b, zb_t)
                ok = np.maximum(za_t - za_b, zb_t - zb_b) > 1e-3
                aa.append(a[ok]), bb_.append(b[ok]), zat.append(za_t[ok]), zbt.append(zb_t[ok]), zab.append(za_b[ok]), zbb.append(zb_b[ok])
            if not aa or not sum(len(x) for x in aa):
                continue
            a, b = np.concatenate(aa), np.concatenate(bb_)
            ramp = self.ramps[j]
            v, t = _quads(a, b, np.concatenate(zab), np.concatenate(zbb), np.concatenate(zat), np.concatenate(zbt),
                          lambda P0, P1, dk=self.ramp_directed[j]: _left_of(P0, P1, dk))
            ret[ramp.rec.key] = (v, t, float(np.hypot(*(b - a).T).sum()))
        if self.flared:
            # GROUND-12: flare | margin step walls (an unwalled step is an open slit), then merge them and the flare wedge walls into the ramp's feature
            extra = {}
            step_len = 0.0
            for j, ramp in enumerate(self.ramps):
                a, b = self.ret_fm[j]
                if not len(a):
                    continue
                keepe = ~near_bld(a, b)
                ret_skipped += float(np.hypot(*(b - a)[~keepe].T).sum())
                a, b = a[keepe], b[keepe]
                if not len(a):
                    continue
                fz = self.flare_z_for(ramp)
                dir_f = _directed_keys(self.rf[(self.rown == j) & self.flare_mask])
                dir_m = _directed_keys(self.rf[(self.rown == j) & ~self.ramp_mask & ~self.flare_mask])
                v, t, ln = step_wall(a, b, fz(a[:, 0], a[:, 1]), fz(b[:, 0], b[:, 1]), self.rest_z(a[:, 0], a[:, 1]), self.rest_z(b[:, 0], b[:, 1]),
                                     dir_f, dir_m)
                if not len(t):
                    continue
                step_len += ln
                extra.setdefault(ramp.rec.key, []).append((v, t, ln))
            for key, lst in extra.items():
                parts_v = ([ret[key][0]] if key in ret else []) + [x[0] for x in lst]
                parts_t = ([ret[key][1]] if key in ret else []) + [x[1] for x in lst]
                off = np.cumsum([0] + [len(x) for x in parts_v[:-1]])
                ret[key] = (np.concatenate(parts_v), np.concatenate([t + o for t, o in zip(parts_t, off)]),
                            (ret[key][2] if key in ret else 0.0) + sum(x[2] for x in lst))
            self.stats["ramp_step_wall_mm"] = int(round(step_len * 1000))
            self.stats["ramp_return_skipped_near_building_mm"] = int(round(ret_skipped * 1000))
        return out, ret


def _match(a, b):
    """Rows of a and b (int64 pairs) that are equal -> (keys, index in a, index in b); a and b rows unique enough."""
    if not len(a) or not len(b):
        z = np.zeros(0, np.int64)
        return z, z, z
    va = a.view([("p", a.dtype), ("q", a.dtype)]).ravel() if a.flags["C_CONTIGUOUS"] else \
        np.ascontiguousarray(a).view([("p", a.dtype), ("q", a.dtype)]).ravel()
    vb = np.ascontiguousarray(b).view([("p", b.dtype), ("q", b.dtype)]).ravel()
    common, ia, ib = np.intersect1d(va, vb, assume_unique=False, return_indices=True)
    return common, ia, ib


def step_wall(a, b, zfa, zfb, zma, zmb, dir_f, dir_m):
    """GROUND-12: wall closing the height step along an edge a -> b shared by a flare face (heights zf at a, b) and a margin face (zm); the wall
    spans [min, max] at each end and shows its face toward the LOWER side (dir_f / dir_m = directed keys of the flare / margin faces, as
    _directed_keys). A step under 1 mm at one end is a tip (exactly 0, the GROUND-5 rule of the returned walls); a wall under 1 mm at both ends
    is dropped. -> (verts, tris, length m)."""
    lo_a, hi_a, lo_b, hi_b = np.minimum(zfa, zma), np.maximum(zfa, zma), np.minimum(zfb, zmb), np.maximum(zfb, zmb)
    hi_a, hi_b = np.where(hi_a - lo_a < 1e-3, lo_a, hi_a), np.where(hi_b - lo_b < 1e-3, lo_b, hi_b)
    ok = np.maximum(hi_a - lo_a, hi_b - lo_b) > 1e-3
    if not ok.any():
        return np.zeros((0, 3)), np.zeros((0, 3), np.int64), 0.0
    low_f = ((zfa - zma) + (zfb - zmb))[ok] < 0
    v, t = _quads(a[ok], b[ok], lo_a[ok], lo_b[ok], hi_a[ok], hi_b[ok],
                  lambda P0, P1: np.where(low_f, _left_of(P0, P1, dir_f), _left_of(P0, P1, dir_m)))
    return v, t, float(np.hypot(*(b[ok] - a[ok]).T).sum())


def owner_blocks(A, B, za_b, zb_b, za_t, zb_t, is_wedge, facing):
    """GROUND-15 (design D1c): the kerb walls of ONE feature -> (verts, tris, wedge_from, wedge_count). The ordinary walls come first, the flare wedge
    walls (`is_wedge`) form a separate TRAILING triangle block; the facing function and the lattice edges are the same, so the geometry equals the
    single-`_quads` emission as a set (only the triangle order differs). Without wedge walls: exactly the single call, (0, 0)."""
    if not np.any(is_wedge):
        v, t = _quads(A, B, za_b, zb_b, za_t, zb_t, facing)
        return v, t, 0, 0
    o, w = ~is_wedge, is_wedge
    v1, t1 = _quads(A[o], B[o], za_b[o], zb_b[o], za_t[o], zb_t[o], facing)
    v2, t2 = _quads(A[w], B[w], za_b[w], zb_b[w], za_t[w], zb_t[w], facing)
    return np.concatenate([v1, v2]), np.concatenate([t1, t2 + len(v1)]), len(t1), len(t2)


def _quads(A, B, za_b, zb_b, za_t, zb_t, facing):
    """Vertical quads A->B between bottom and top heights; triangles face where facing(P0, P1) says (+1: the left
    normal of A->B is the visible side)."""
    n = len(A)
    if not n:
        return np.zeros((0, 3)), np.zeros((0, 3), np.int64)
    f = facing(A, B)
    P0 = np.where(f[:, None] > 0, B, A)            # reverse where the left normal points away from the visible side
    P1 = np.where(f[:, None] > 0, A, B)
    z0b = np.where(f > 0, zb_b, za_b)
    z1b = np.where(f > 0, za_b, zb_b)
    z0t = np.where(f > 0, zb_t, za_t)
    z1t = np.where(f > 0, za_t, zb_t)
    v = np.empty((n, 4, 3))
    v[:, 0, :2], v[:, 1, :2], v[:, 2, :2], v[:, 3, :2] = P0, P1, P1, P0
    v[:, 0, 2], v[:, 1, 2], v[:, 2, 2], v[:, 3, 2] = z0b, z1b, z1t, z0t
    idx = np.arange(n)[:, None] * 4
    t = np.concatenate([idx + [0, 1, 2], idx + [0, 2, 3]])
    return v.reshape(-1, 3), t.astype(np.int64)
