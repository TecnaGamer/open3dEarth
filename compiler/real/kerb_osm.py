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
            "ramp_merge": False, "ramp_cluster_max_m2": 12, "ramp_end_reach_mm": 0}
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


def _plan_ramps_merged(sites, water, edge, P, cnt):
    """GROUND-5 (DESIGN GROUND-3 P3, R1), opt-in `ramp_merge`: water/box-edge sites are dropped as before; the others are
    grouped by union-find over `Z_i intersects Z_j` (key-sorted, so the result does not depend on input order); each
    cluster is ONE kerb_ramp feature (zone = union of Z, ramp = union of R, key = first key, `~<n>` suffix when n > 1
    sites). A cluster whose union ramp area exceeds ramp_cluster_max_m2 is split back to the old greedy single ramps
    (later overlapping ones dropped, counted as dropped_cluster_cap)."""
    from .scene_no import Cand
    drop_we, cap_drop = 0, 0
    items = []
    for s in sorted(sites, key=lambda s: s[0]):
        Z, R = ramp_rects(s, P)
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
            cands.append((RAMP_PREC, RAMP_ROLE, Cand(key, data), Zc))
            lines.append(shapely.boundary(Rc))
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
    if param(P, "ramp_merge"):
        return _plan_ramps_merged(sites, water, edge, P, cnt)
    cands, lines, rects, drop = [], [], [], {"water_or_box_edge": 0, "overlap": 0}
    for s in sorted(sites, key=lambda s: s[0]):
        Z, R = ramp_rects(s, P)
        if shapely.intersects(Z, water) or shapely.intersects(Z, edge):
            drop["water_or_box_edge"] += 1
            continue
        if any(shapely.intersects(Z, q) for q in rects):
            drop["overlap"] += 1
            continue
        rects.append(Z)
        cands.append((RAMP_PREC, RAMP_ROLE, Cand(s[0], {"site": s, "ramp": R, "zone": Z}), Z))
        lines.append(shapely.boundary(R))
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


class KerbField:
    """K, o(x, y), ramp heights and the wall plan of one scene (built by sb._level0_ready)."""

    def __init__(self, sb, P):
        self.sb, self.P = sb, P
        self.B = param(P, "kerb_band_mm") / 1000.0
        self.L = param(P, "kerb_blend_mm") / 1000.0
        self.run = param(P, "ramp_run_mm") / 1000.0
        self.raise_mode = param(P, "kerb_raise_mode")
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
        rown = np.full(len(rf), -1, np.int64)
        off = 0
        self.ramps = [p for p in R if p.inp == RAMP_ROLE]
        self.piece_ramp_mask = {}
        ramp_ix = {id(p): j for j, p in enumerate(self.ramps)}     # identity, not dataclass equality
        for p in R:
            if p.inp == RAMP_ROLE:
                reps = shapely.get_coordinates(shapely.point_on_surface(p.faces))
                rr = p.rec.data["ramp"]
                shapely.prepare(rr)
                ramp_mask[off:off + len(p.faces)] = shapely.contains_xy(rr, reps[:, 0], reps[:, 1])
                self.piece_ramp_mask[id(p)] = ramp_mask[off:off + len(p.faces)].copy()
                rown[off:off + len(p.faces)] = ramp_ix[id(p)]
            off += len(p.faces)
        self.rf, self.ramp_mask, self.rown = rf, ramp_mask, rown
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
        self.k_rface = rF[ri]
        hs = sb._kerb_h
        self.k_h = np.array([hs[k][0] for k in self.k_owner], np.float64) if len(ci) else np.zeros(0)
        self.tree = shapely.STRtree(shapely.linestrings(np.stack([self.kA, self.kB], 1))) if len(ci) else None
        # ramp-internal edges (ramp face | margin face of the same ramp piece) -> returned faces
        self.ret = []
        m_r = ramp_mask[rF]
        if self.ramps:
            for j in range(len(self.ramps)):
                sel_r = np.flatnonzero(m_r & (rown[rF] == j))
                sel_m = np.flatnonzero(~m_r & (rown[rF] == j))
                _, i1, i2 = _match(rkey[sel_r], rkey[sel_m])
                self.ret.append((rA[sel_r][i1], rB[sel_r][i1]))
            # K2 fail-closed: a ramp face must not share an edge with a non-carriageway face of another owner
            sel_r = np.flatnonzero(m_r)
            sel_o = np.flatnonzero(rown[rF] < 0)
            _, i1, _ = _match(rkey[sel_r], rkey[sel_o])
            if len(i1):
                raise AdapterError(f"KERB-1: {len(i1)} ramp face edges border another owner's raised ground "
                                   f"(first at {rA[sel_r][i1[0]].tolist()}): a taper between owners")
        L = np.hypot(*(self.kB - self.kA).T) if len(ci) else np.zeros(0)
        self.stats = {"kerb_line_mm": int(round(float(L.sum()) * 1000)),        # report: integers only (canonical)
                      "kerb_line_flush_ramp_mm": int(round(float(L[self.k_ramp].sum()) * 1000))}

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

    def walls(self, buildings):
        """{carriageway key: (verts, tris, length m, h p50 mm)} of kerb walls (K4) and per-ramp returned faces."""
        sb = self.sb
        out = {}
        clear = param(self.P, "kerb_wall_clear_mm") / 1000.0
        bb = shapely.boundary(shapely.union_all(buildings)) if buildings else None
        keep = ~self.k_ramp
        if bb is not None and keep.any():
            segs = shapely.linestrings(np.stack([self.kA, self.kB], 1))
            near = shapely.dwithin(segs, bb, clear)
            self.stats["kerb_wall_skipped_near_building_mm"] = int(round(
                float(np.hypot(*(self.kB - self.kA)[keep & near].T).sum()) * 1000))
            keep &= ~near
        A, Bv, own = self.kA[keep], self.kB[keep], self.k_owner[keep]
        zt_a, zt_b = self.rest_z(A[:, 0], A[:, 1]), self.rest_z(Bv[:, 0], Bv[:, 1])
        zb_a, zb_b = sb.ground_z(A[:, 0], A[:, 1]), sb.ground_z(Bv[:, 0], Bv[:, 1])
        hmin = (GATE_T_MM + 1) / 1000.0
        if len(A) and (min((zt_a - zb_a).min(), (zt_b - zb_b).min()) < hmin):
            raise AdapterError("KERB-1: a kerb wall end is not above the gate distance (K2 violated)")
        for k in sorted(set(own.tolist())):
            m = own == k
            v, t = _quads(A[m], Bv[m], zb_a[m], zb_b[m], zt_a[m], zt_b[m],
                          lambda P0, P1: _left_of(P0, P1, self.c_directed))
            hh = np.concatenate([zt_a[m] - zb_a[m], zt_b[m] - zb_b[m]])
            out[k] = (v, t, float(np.hypot(*(Bv[m] - A[m]).T).sum()), int(round(np.median(hh) * 1000)))
        ret = {}
        for j, (a, b) in enumerate(self.ret):
            if not len(a):
                continue
            za_t, zb_t = self.rest_z(a[:, 0], a[:, 1]), self.rest_z(b[:, 0], b[:, 1])
            za_b, zb_b = self.ramp_z(a[:, 0], a[:, 1]), self.ramp_z(b[:, 0], b[:, 1])
            if param(self.P, "ramp_merge"):
                # GROUND-5: an end height under 1 mm is a tip, exactly 0 (a 3 um height leaves a near-degenerate sloped
                # sliver triangle that the exact gate classes as flat and coincident with the walk faces)
                za_t, zb_t = np.where(za_t - za_b < 1e-3, za_b, za_t), np.where(zb_t - zb_b < 1e-3, zb_b, zb_t)
            ok = np.maximum(za_t - za_b, zb_t - zb_b) > 1e-3
            if not ok.any():
                continue
            ramp = self.ramps[j]
            v, t = _quads(a[ok], b[ok], za_b[ok], zb_b[ok], za_t[ok], zb_t[ok],
                          lambda P0, P1, dk=self.ramp_directed[j]: _left_of(P0, P1, dk))
            ret[ramp.rec.key] = (v, t, float(np.hypot(*(b[ok] - a[ok]).T).sum()))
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
