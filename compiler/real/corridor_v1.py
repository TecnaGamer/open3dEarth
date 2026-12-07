"""TERR-3-V1 corridor vertical slice (design: compiler/real/DESIGN_TERR3_V1.md). Opt-in: region params.corridor_v1.

ONE mechanism: the level-0 height function ground_z is replaced inside declared corridor zones by
    platform  Z = G + w(s) (a(s) + b(s) t - G)                 |t| <= hw
    side ring Z = G(x, y) + (1 - u) (Z_edge - G_edge)           hw < |t| <= hw + rw,  u = (|t| - hw) / rw
and equals ground_z everywhere else (continuous; equal to ground_z on the zone boundary). Every level-0 owner is draped
by that one pointwise function, so road, footway and terrain share vertex heights on every shared edge by construction.
a(s), b(s): per-station least-squares plane of the delivered ground over the inner carriageway band (measured centre
elevation and crossfall). No smoothing beyond the fit window, no grade/crossfall clamp, no draping of the platform.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

import numpy as np
import shapely
import shapely.ops

VERSION = "corridor-v1@1"
STEP_EVIDENCE = {"corridor-v1-width": "INFERS",       # observed total width, symmetric placement about the centreline
                 "corridor-v1-platform": "INFERS",    # plane fit a + b t of the DTM ground on the inner carriageway band
                 "corridor-v1-ring": "INFERS"}        # side ring blended linearly from the platform edge to the ground
OBSERVED_SOURCES = ("nvdb_838_kjorebane", "nvdb_583_kjorebane")
WIDTH_ATTR = {838: (9800, "nvdb_838_kjorebane", 9539), 583: (5556, "nvdb_583_kjorebane", None)}
DEFAULTS = {
    "width_inputs": ["nvdb_width_838", "nvdb_width_583"],
    "station_mm": 1000,            # platform fit station spacing
    "fit_half_len_mm": 1000,       # along-road half window of the plane fit
    "fit_band_permille": 800,      # fit on |t| <= 0.8 hw (the 1 m raster blurs the carriageway edge, DESIGN_TERR3 0.2)
    "taper_mm": 5000,              # longitudinal blend platform <-> ground at both core ends
    "ring_min_mm": 1000, "ring_max_mm": 4000, "ring_step_mm": 500,
    "side_slope_permille": 667,    # PRIOR 1:1.5 (N200 fill/cut range 1:1.25-1:3 [E]); ring absorbs |Z_edge - G| at this
    "junction_margin_mm": 2000,    # extra clearance from any other car-road polygon
    "building_margin_mm": 1000,
    "structure_margin_mm": 10000,  # plus refline_sites.ext when refline_decks is on
    "width_spread_mm": 500,        # observed width runs on one segment must agree within this
    "min_core_mm": 20000,          # core shorter than this after trimming: rejected
}


def enabled(region: dict) -> bool:
    return "corridor_v1" in region.get("params", {})


def config(P: dict) -> dict:
    c = dict(DEFAULTS)
    c.update(P.get("corridor_v1") or {})
    return c


# ---- width (reuses the TERR-3 width resolver) ------------------------------------------------------------------------
def load_width_records(paths) -> tuple:
    """{veglenkesekvensid: [record dict]} from NVDB 838/583 vegobjekter documents; report of skipped objects."""
    out, rep = {}, {"objects": 0, "ended": 0, "no_carriageway_width": 0, "lane_specific": 0, "records": 0}
    for p in paths:
        doc = json.loads(p.read_bytes())
        ty = int((doc.get("vegobjekttype") or {}).get("id", 0) if isinstance(doc.get("vegobjekttype"), dict)
                 else doc.get("vegobjekttype", 0))
        for o in doc["objekter"]:
            rep["objects"] += 1
            if (o.get("metadata") or {}).get("sluttdato"):
                rep["ended"] += 1
                continue
            t = ty or int(o.get("metadata", {}).get("type", {}).get("id", 0))
            attr, src, acc_id = WIDTH_ATTR[t]
            eg = {e["id"]: e.get("verdi") for e in o.get("egenskaper", [])}
            if eg.get(attr) is None or not float(eg[attr]) > 0:
                rep["no_carriageway_width"] += 1
                continue
            acc = float(eg[acc_id]) / 100.0 if acc_id and eg.get(acc_id) is not None else None
            for k, s in enumerate((o.get("lokasjon") or {}).get("stedfestinger", [])):
                if s.get("kjørefelt"):
                    rep["lane_specific"] += 1
                    continue
                out.setdefault(int(s["veglenkesekvensid"]), []).append(
                    dict(id="%d:%d#%d" % (t, o["id"], k), vlsid=int(s["veglenkesekvensid"]), a0=float(s["startposisjon"]),
                         a1=float(s["sluttposisjon"]), total=float(eg[attr]), source=src, accuracy=acc))
                rep["records"] += 1
    for v in out.values():
        v.sort(key=lambda r: (r["a0"], r["a1"], r["id"]))
    return out, rep


def segment_width(refs, length, lanes, recs, cfg=None) -> tuple:
    """(width m, source, None) when the WHOLE segment resolves to one observed carriageway width; else (None, None,
    reason). Linear reference: position p on ref (vlsid, p0, p1) -> station (p - p0) / (p1 - p0) * length."""
    from .corridor.width import Record, resolve_width
    cfg = cfg or DEFAULTS
    rs = []
    for vlsid, p0, p1 in refs:
        if not p1 > p0:
            continue
        for r in recs.get(vlsid, ()):
            a, b = max(r["a0"], p0), min(r["a1"], p1)
            s0, s1 = (a - p0) / (p1 - p0) * length, (b - p0) / (p1 - p0) * length
            if s1 - s0 < 1e-3:
                continue
            rs.append(Record(str(r["id"]), r["source"], s0, s1, total=r["total"], accuracy=r["accuracy"]))
    if not rs:
        return None, None, "no_observed_width"
    runs = resolve_width(rs, max(int(lanes), 1), length)
    obs = [r for r in runs if r.side_source[0] in OBSERVED_SOURCES and r.side_source[1] in OBSERVED_SOURCES]
    if len(obs) != len(runs):
        return None, None, "width_partial"
    if any(e["code"] in ("OBSERVED_WIDTH_DISAGREEMENT", "WIDTH_RECORD_ID_CONFLICT") for r in runs for e in r.register):
        return None, None, "width_disagreement"
    tot = [(r.wl + r.wr, r.s1 - r.s0, r.side_source[0]) for r in runs]
    if max(t[0] for t in tot) - min(t[0] for t in tot) > cfg["width_spread_mm"] / 1000.0 + 1e-9:
        return None, None, "width_varies"
    w, _, src = max(tot, key=lambda t: (t[1], -t[0]))
    return round(w, 3), src, None


# ---- core trimming -------------------------------------------------------------------------------------------------------
def _lines(g):
    return [p for p in shapely.get_parts(g) if p.geom_type == "LineString" and p.length > 0]


def trim_core(part, obstacles, hw, rwmax, cfg) -> tuple:
    """Core pieces of one road part: minus every obstacle neighbourhood (geom, margin[, reason]), minus tight bends
    (radius < 2 (hw + rwmax): the projection onto the core would be ambiguous), minus pieces < min_core.
    Returns (cores, {reason: metres removed})."""
    rej = {}
    line = part
    for ob in obstacles:
        g, m = ob[0], ob[1]
        why = ob[2] if len(ob) > 2 else "junction_or_structure"
        if g is None or g.is_empty:
            continue
        before = line.length
        line = shapely.difference(line, shapely.buffer(g, m))
        if before - line.length > 1e-9:
            rej[why] = rej.get(why, 0.0) + before - line.length
    reach = hw + rwmax
    out = []
    for piece in _lines(line):
        n = max(2, int(np.ceil(piece.length / 2.0)) + 1)
        s = np.linspace(0.0, piece.length, n)
        p = shapely.get_coordinates(shapely.line_interpolate_point(piece, s))
        hd = np.arctan2(np.diff(p[:, 1]), np.diff(p[:, 0]))
        dth = np.abs((np.diff(hd) + np.pi) % (2 * np.pi) - np.pi)
        step = s[1] - s[0]
        bad = np.flatnonzero(dth * 2.0 * reach > step + 1e-12)          # radius step / dth < 2 reach
        if len(bad):
            before = piece.length
            cut = shapely.union_all(shapely.buffer(shapely.points(p[bad + 1]), reach))
            piece = shapely.difference(piece, cut)
            rej["tight_bend"] = rej.get("tight_bend", 0.0) + before - piece.length
        for q in _lines(piece):
            if q.length < cfg["min_core_mm"] / 1000.0:
                rej["short_after_trim"] = rej.get("short_after_trim", 0.0) + q.length
            else:
                out.append(q)
    return out, rej


# ---- platform fit and ring --------------------------------------------------------------------------------------------
def _frame(core, s):
    """Points and unit left normals of the core at stations s."""
    L = core.length
    p = shapely.get_coordinates(shapely.line_interpolate_point(core, s))
    a = shapely.get_coordinates(shapely.line_interpolate_point(core, np.clip(s - 0.25, 0, L)))
    b = shapely.get_coordinates(shapely.line_interpolate_point(core, np.clip(s + 0.25, 0, L)))
    t = b - a
    t /= np.hypot(t[:, 0], t[:, 1])[:, None]
    return p, np.column_stack([-t[:, 1], t[:, 0]])


@dataclass
class Stations:
    s: np.ndarray
    a: np.ndarray        # centre elevation (m)
    b: np.ndarray        # crossfall dz/dt (left positive)
    rmse: np.ndarray


def fit_stretch(core, hw, ground_fn, cfg) -> Stations:
    L = core.length
    n = max(2, int(np.ceil(L / (cfg["station_mm"] / 1000.0))) + 1)
    s = np.linspace(0.0, L, n)
    h = cfg["fit_half_len_mm"] / 1000.0
    ds = np.array([-h, -h / 2, 0.0, h / 2, h])
    tt = np.linspace(-1.0, 1.0, 9) * hw * cfg["fit_band_permille"] / 1000.0
    S = np.clip(s[:, None] + ds[None, :], 0.0, L)                       # (n, 5)
    p, nrm = _frame(core, S.ravel())
    X = p[:, None, :] + tt[None, :, None] * nrm[:, None, :]              # (n*5, 9, 2)
    z = ground_fn(X[..., 0].ravel(), X[..., 1].ravel()).reshape(n, 5 * len(tt))
    A = np.stack([np.ones((n, 5, len(tt))), np.broadcast_to(tt, (n, 5, len(tt))),
                  np.broadcast_to((S - s[:, None])[:, :, None], (n, 5, len(tt)))], -1).reshape(n, -1, 3)
    AtA = np.einsum("nki,nkj->nij", A, A)
    Atz = np.einsum("nki,nk->ni", A, z)
    coef = np.linalg.solve(AtA, Atz[..., None])[..., 0]
    res = z - np.einsum("nki,ni->nk", A, coef)
    return Stations(s, coef[:, 0], coef[:, 1], np.sqrt((res ** 2).mean(1)))


def choose_ring(core, hw, st: Stations, ground_fn, cfg) -> tuple:
    """(rw, h_max): smallest ring width on the step lattice that absorbs the largest earthwork height
    h = |platform edge - ground at the edge| at the side-slope prior; (None, h_max) when even ring_max cannot."""
    p, nrm = _frame(core, st.s)
    h = 0.0
    for sg in (1.0, -1.0):
        e = p + sg * hw * nrm
        h = max(h, float(np.abs(st.a + sg * st.b * hw - ground_fn(e[:, 0], e[:, 1])).max()))
    k = cfg["side_slope_permille"] / 1000.0
    lo, hi, step = (cfg[x] / 1000.0 for x in ("ring_min_mm", "ring_max_mm", "ring_step_mm"))
    need = h / k
    if need > hi + 1e-9:
        return None, h
    return max(lo, float(np.ceil(need / step - 1e-9) * step)), h


@dataclass
class Stretch:
    key: str
    core: object
    hw: float
    rw: float
    st: Stations
    taper: float = DEFAULTS["taper_mm"] / 1000.0
    zone: object = None
    info: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.zone is None:
            self.zone = shapely.buffer(self.core, self.hw + self.rw, cap_style="flat")
        shapely.prepare(self.zone)
        c = shapely.get_coordinates(self.core)
        self._c = c
        self._cum = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(c, axis=0).T))])

    def platform(self):
        return shapely.buffer(self.core, self.hw, cap_style="flat")

    def eval(self, x, y, g, base_fn):
        L, hw = self.core.length, self.hw
        sv = shapely.line_locate_point(self.core, shapely.points(x, y))
        pr = shapely.get_coordinates(shapely.line_interpolate_point(self.core, sv))
        dx, dy = x - pr[:, 0], y - pr[:, 1]
        d = np.hypot(dx, dy)
        i = np.clip(np.searchsorted(self._cum, sv, side="right") - 1, 0, len(self._c) - 2)
        tg = self._c[i + 1] - self._c[i]
        sgn = np.sign(tg[:, 0] * dy - tg[:, 1] * dx)
        a = np.interp(sv, self.st.s, self.st.a)
        b = np.interp(sv, self.st.s, self.st.b)
        w = np.clip(np.minimum(sv, L - sv) / self.taper, 0.0, 1.0)
        z = g + w * (a + b * sgn * d - g)
        ring = d > hw
        if ring.any():
            k = np.flatnonzero(ring)
            ex = pr[k, 0] + hw * dx[k] / d[k]
            ey = pr[k, 1] + hw * dy[k] / d[k]
            ge = base_fn(ex, ey)
            u = np.minimum(1.0, (d[k] - hw) / self.rw)
            z[k] = g[k] + (1.0 - u) * w[k] * (a[k] + b[k] * sgn[k] * hw - ge)     # edge displacement, linear decay
        return z


class CorridorField:
    """The corridor part of the ONE level-0 height function: apply(x, y, ground_z values) -> heights."""
    def __init__(self, stretches, base_fn):
        self.stretches = list(stretches)
        self.base_fn = base_fn

    def apply(self, x, y, g):
        x = np.asarray(x, np.float64)
        y = np.asarray(y, np.float64)
        z = np.array(g, np.float64, copy=True)
        if not self.stretches or not x.size:
            return z
        shp = z.shape
        xf, yf, zf = x.ravel(), y.ravel(), z.ravel()
        done = np.zeros(xf.shape, bool)
        for s in self.stretches:
            m = shapely.contains_xy(s.zone, xf, yf) & ~done
            if m.any():
                k = np.flatnonzero(m)
                zf[k] = s.eval(xf[k], yf[k], zf[k], self.base_fn)
                done |= m
        return zf.reshape(shp)

    def lines(self):
        return [shapely.boundary(s.zone) for s in self.stretches]


# ---- planning inside the Norway scene builder ---------------------------------------------------------------------------
def _near(tree, geoms, probe, skip=()):
    idx = [int(i) for i in tree.query(probe) if int(i) not in skip]
    return shapely.union_all(geoms[idx]) if idx else None


def plan(b, cands, base_fn):
    """Decide widths and corridor stretches; mutates eligible car-road candidates (observed width) and returns
    (cands, CorridorField, report). Untreated roads are unchanged; every rejection is recorded with its metres."""
    cfg = config(b.P)
    box = shapely.box(*b.bbox)
    paths = [b.inputs[n].path for n in cfg["width_inputs"]]
    recs, wrep = load_width_records(paths)
    rep = {"version": VERSION, "config": {k: cfg[k] for k in sorted(cfg)}, "width_records": wrep,
           "rejected_mm": {}, "stretches": []}
    rej_m = {}

    def reject(why, m):
        rej_m[why] = rej_m.get(why, 0.0) + m

    car = [i for i, c in enumerate(cands) if c[1] in ("road_car", "road_lane")]
    widths, legacy = {}, {}
    for i in car:
        pr, role, cand, g = cands[i]
        d = cand.data
        sg = d["seg"]
        L = float(shapely.length(shapely.linestrings(sg.line[:, :2])))
        plen = sum(p.length for p in d["parts"])
        if sg.props.get("z_sentinel"):
            reject("nvdb_z_sentinel", plen)
            continue
        w, src, why = segment_width(sg.refs, L, sg.props["lanes"], recs, cfg)
        if why:
            reject(why, plen)
            continue
        widths[i] = (w, src)
        legacy[i] = (cands[i], {k: d[k] for k in ("w", "wrule")})
        cap = "round" if role in ("road_car", "road_lane") else "flat"
        ng = shapely.intersection(shapely.buffer(shapely.multilinestrings(d["parts"]), w / 2.0, cap_style=cap), box)
        d.update(w=w, wrule=f"{src}({int(round(w * 1000))}mm)", width_source=src)
        cands[i] = (pr, role, cand, ng)
    rwmax = cfg["ring_max_mm"] / 1000.0
    geo = {}
    for c in cands:
        geo.setdefault(c[1], []).append(c[3])
    car_geoms = np.array([cands[i][3] for i in car], dtype=object)
    car_tree = shapely.STRtree(car_geoms)
    groups = []
    for roles, why, key in ((("building",), "building", "building_margin_mm"), (("water",), "water", "building_margin_mm"),
                            (("pier", "tunnel_cut"), "structure", "structure_margin_mm")):
        gs = [g for r in roles for g in geo.get(r, [])]
        groups.append((why, key, np.array(gs, dtype=object)))
    st_extra = [d["geom"] for d in getattr(b, "comps", [])] + \
        [shapely.buffer(e["line"], e["r"]["w"] / 2.0) for e in getattr(b, "tun", [])]
    groups[2] = ("structure", "structure_margin_mm", np.array(list(groups[2][2]) + st_extra, dtype=object))
    trees = [(why, key, gs, shapely.STRtree(gs)) for why, key, gs in groups]
    ext = (b.P.get("refline_sites", {}).get("ext_mm", 0) / 1000.0) if b.P.get("refline_decks") else 0.0
    stretches = []
    pos = {i: j for j, i in enumerate(car)}
    for members, part in _units(cands, car, widths, cfg, rep):
        w, src = widths[members[0]]
        lead = cands[members[0]][2]
        hw = w / 2.0
        reach = hw + 2 * rwmax + cfg["junction_margin_mm"] / 1000.0
        skip = {pos[i] for i in members}
        obstacles = [(_near(car_tree, car_geoms, shapely.buffer(part, reach + 1.0), skip=skip), reach, "junction")]
        for why, key, gs, tree in trees:
            m = hw + rwmax + cfg[key] / 1000.0 + (ext if why == "structure" else 0.0)
            obstacles.append((_near(tree, gs, shapely.buffer(part, m + 1.0)), m, why))
        cores, rej = trim_core(part, obstacles, hw, rwmax, cfg)
        for k_, v in rej.items():
            reject(k_, v)
        for core in cores:
            st = fit_stretch(core, hw, base_fn, cfg)
            rw, hmax = choose_ring(core, hw, st, base_fn, cfg)
            if rw is None:
                reject("needs_retaining_wall", core.length)
                continue
            key = "%s#%d" % (lead.key, sum(1 for o in stretches if o.key.startswith(lead.key + "#")))
            s = Stretch(key, core, hw, rw, st, taper=cfg["taper_mm"] / 1000.0)
            if not shapely.within(s.zone, box):
                s.zone = shapely.intersection(s.zone, box)
                shapely.prepare(s.zone)
            if any(shapely.intersects(s.zone, o.zone) for o in stretches):
                reject("zone_overlap", core.length)
                continue
            xy = shapely.get_coordinates(shapely.line_interpolate_point(core, st.s))
            segs = [cands[i][2].data["seg"] for i in members]
            dist = np.stack([shapely.distance(shapely.linestrings(g.line[:, :2]), shapely.points(xy)) for g in segs])
            zall = np.stack([CentreZ(g.line)(xy[:, 0], xy[:, 1]) for g in segs])
            zc = zall[np.argmin(dist, 0), np.arange(len(xy))]
            grade = np.abs(np.diff(st.a) / np.maximum(np.diff(st.s), 1e-9))
            sg0 = segs[0]
            s.info = {"key": s.key, "segments": [cands[i][2].key for i in members], "length_mm": _mm(core.length),
                      "width_mm": _mm(w), "width_source": src, "ring_mm": _mm(rw), "earthwork_h_max_mm": _mm(hmax),
                      "crossfall_abs_permyriad": _q(np.abs(st.b), 1e4), "grade_abs_permyriad": _q(grade, 1e4),
                      "fit_rmse_mm": _q(st.rmse, 1e3), "nvdb_z_minus_platform_mm": _q(zc - st.a, 1e3, signed=True),
                      "adresse": sg0.props.get("adresse", ""),
                      "vegsystemreferanse": sg0.props.get("vegsystemreferanse", "")}
            stretches.append(s)
            rep["stretches"].append(s.info)
            for i in members:
                cands[i][2].data.setdefault("corridor", []).append(s.key)
    # Untreated segments keep the legacy footprint and width exactly (no scope bleed onto the legacy path). The cores
    # were trimmed against the observed-width polygons; a legacy polygon can be wider, so every zone is re-checked
    # against the FINAL car-road footprints, and a segment that loses its last stretch is restored as well.
    def restore():
        for i, (old, dw) in legacy.items():
            if not cands[i][2].data.get("corridor") and cands[i] is not old:
                cands[i][2].data.update(dw)
                cands[i][2].data.pop("width_source", None)
                cands[i][2].data.pop("corridor", None)
                cands[i] = old
    restore()
    for s in list(stretches):
        own = {pos[i] for i in car if s.key in cands[i][2].data.get("corridor", [])}
        hit = [int(k) for k in car_tree.query(s.zone) if int(k) not in own]
        if any(shapely.intersects(s.zone, cands[car[k]][3]) for k in hit):
            reject("junction_recheck", s.core.length)
            stretches.remove(s)
            rep["stretches"] = [x for x in rep["stretches"] if x["key"] != s.key]
            for i in car:
                c = cands[i][2].data.get("corridor")
                if c and s.key in c:
                    c.remove(s.key)
    restore()
    # Footprint of a treated segment: the observed width ONLY on the full-weight platform (core minus both tapers);
    # the legacy footprint everywhere else. Where w(s) < 1 the surface is still partly the draped ground, so a widened
    # strip there would be drivable bank (measured: +6.3 m2 over-limit in the first narrow run).
    for i, (old, dw) in legacy.items():
        own = [x for x in stretches if x.key in (cands[i][2].data.get("corridor") or [])]
        if not own:
            continue
        inner = [shapely.ops.substring(x.core, x.taper, x.core.length - x.taper) for x in own]
        zone = shapely.union_all([shapely.buffer(c, x.hw + x.rw, cap_style="flat") for c, x in zip(inner, own)])
        plat = shapely.union_all([shapely.buffer(c, x.hw, cap_style="flat") for c, x in zip(inner, own)])
        g = shapely.intersection(shapely.union(shapely.difference(old[3], zone), plat), box)
        pr, role, cand, _ = cands[i]
        cand.data["wrule"] = "%s(%dmm)@platform+%s" % (cand.data["width_source"], _mm(cand.data["w"]), dw["wrule"])
        cands[i] = (pr, role, cand, g)
    rep["width_applied_segments"] = sum(1 for i in widths if cands[i][2].data.get("corridor"))
    rep["rejected_mm"] = {k: _mm(v) for k, v in sorted(rej_m.items())}
    rep["treated_mm"] = _mm(sum(s.core.length for s in stretches))
    rep["eligible_width_segments"] = len(widths)
    rep["car_segments"] = len(car)
    rep["car_part_mm"] = _mm(sum(p.length for i in car for p in cands[i][2].data["parts"]))
    return cands, CorridorField(stretches, base_fn), rep


def _units(cands, car, widths, cfg, rep):
    """(member car indices, line) units to trim and fit. Default: every part of every eligible segment alone. With
    join_continuations: parts of eligible segments with the SAME width that meet end to end at a node where exactly two
    car-road parts end (no third car road) are merged first, so only real junctions trim the core."""
    units = [([i], p) for i in sorted(widths) for p in cands[i][2].data["parts"]]
    if not cfg.get("join_continuations"):
        return units

    def key(c):
        return (round(c[0], 2), round(c[1], 2))
    deg = {}
    for i in car:
        for p in cands[i][2].data["parts"]:
            c = shapely.get_coordinates(p)
            for e in (c[0], c[-1]):
                deg[key(e)] = deg.get(key(e), 0) + 1
    par = list(range(len(units)))

    def find(u):
        while par[u] != u:
            par[u] = par[par[u]]
            u = par[u]
        return u
    ends = {}
    for u, (m, p) in enumerate(units):
        c = shapely.get_coordinates(p)
        for e in (c[0], c[-1]):
            ends.setdefault(key(e), []).append(u)
    joins = 0
    for k in sorted(ends):
        us = ends[k]
        if deg.get(k) == 2 and len(us) == 2 and us[0] != us[1] and \
                abs(widths[units[us[0]][0][0]][0] - widths[units[us[1]][0][0]][0]) < 1e-6:
            a, b = find(us[0]), find(us[1])
            if a != b:
                par[max(a, b)] = min(a, b)
                joins += 1
    groups = {}
    for u in range(len(units)):
        groups.setdefault(find(u), []).append(u)
    out = []
    for g in sorted(groups):
        us = groups[g]
        if len(us) == 1:
            out.append(units[us[0]])
            continue
        merged = shapely.line_merge(shapely.multilinestrings([units[u][1] for u in us]))
        mem = sorted({i for u in us for i in units[u][0]})
        if merged.geom_type == "LineString":
            out.append((mem, merged))
        else:
            out.extend(units[u] for u in us)
    rep["joined_continuations"] = joins
    return out


class CentreZ:
    def __init__(self, xyz):
        self.xyz = np.asarray(xyz, np.float64)
        self.line = shapely.linestrings(self.xyz[:, :2])
        self.cum = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(self.xyz[:, :2], axis=0).T))])

    def __call__(self, x, y):
        s = shapely.line_locate_point(self.line, shapely.points(x, y))
        return np.interp(s, self.cum, self.xyz[:, 2])


def _mm(v):
    return int(round(float(v) * 1000.0))


def _q(v, scale, signed=False):
    """Quantiles as ints (canonical records allow no floats): value * scale, rounded."""
    v = np.asarray(v, np.float64)
    if not v.size:
        return {}
    q = {"p50": np.percentile(v, 50), "p95": np.percentile(v, 95), "max": v.max()}
    if signed:
        q.update(p5=np.percentile(v, 5), min=v.min())
    return {k: int(round(float(x) * scale)) for k, x in sorted(q.items())}
