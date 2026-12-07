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


# TERR-3-V2 experiment (opt-in; keys absent from DEFAULTS so a V1 region's config/report is unchanged):
#   inferred_width: {"mode": "lanes", "lane_mm": 3250} | {"mode": "fixed", "total_mm": N}; applied ONLY to car parts
#                   whose width resolution says no_observed_width; never wider than the legacy footprint; evidence INFERRED
#   dg_max_mm:      limit on the DELIVERED displacement of an INFERRED stretch (TERR-3-V3: max |Z - G| over the delivered
#                   level-0 vertices in its zone, decided by judge(); parked design R-TERR3 0.3: 300 [E])
STEP_EVIDENCE_V2 = {"corridor-v2-width-inferred": "INFERS"}   # width from a design prior, never OBSERVED
V2_DEFAULTS = {"dg_max_mm": 300}
REMOVED = {"join_continuations": "TERR-3-V3: merged members received the whole merged platform (broken ownership)",
           "dg_step_mm": "TERR-3-V3: the sampled displacement check is replaced by the delivered-vertex judgement",
           "dg_report_mm": "TERR-3-V3: the sampled displacement check is replaced by the delivered-vertex judgement"}


def inferred_enabled(P: dict) -> bool:
    return bool((P.get("corridor_v1") or {}).get("inferred_width"))


def step_evidence(region: dict) -> dict:
    eff = dict(STEP_EVIDENCE)
    if inferred_enabled(region.get("params", {})):
        eff.update(STEP_EVIDENCE_V2)
    return eff


def inferred_width(d: dict, spec: dict) -> tuple:
    """(width m, source label) of the design prior for a car part without an observed width; capped at the legacy
    footprint width (the experiment may narrow an INFERRED legacy width, never widen it)."""
    lw = float(d["w"])
    if spec["mode"] == "lanes":
        lanes = max(int(d["seg"].props.get("lanes") or 1), 1)
        w, src = lanes * spec.get("lane_mm", 3250) / 1000.0, "inferred_lanes_prior"
    elif spec["mode"] == "fixed":
        w, src = spec["total_mm"] / 1000.0, "inferred_fixed_prior"
    else:
        raise ValueError("inferred_width.mode must be lanes or fixed")
    return round(min(w, lw), 3), src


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


def segment_width(refs, length, lanes, recs, cfg=None, ids_out=None) -> tuple:
    """(width m, source, None) when the WHOLE segment resolves to one observed carriageway width; else (None, None,
    reason). Linear reference: position p on ref (vlsid, p0, p1) -> station (p - p0) / (p1 - p0) * length.
    ids_out (list, optional) receives the sorted ids of the winning width records (audit trail, R-TERR3V1)."""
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
    if ids_out is not None:
        ids_out.extend(sorted({i for r in runs for i in r.record_ids}))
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


# ---- continuous core coordinates (R-TERR3V1 blocker 1) ----------------------------------------------------------------
class CoreMap:
    """Continuous (s, t) coordinates about a polyline core. The plane is cut by the angle bisector of every interior
    vertex (flat lines at the ends); inside the strip of segment i, t = signed distance to segment i's line (left
    positive) and s = cum_i + L_i d0 / (d0 + d1), d0 / d1 = distances to the start / end bisector. On a bisector both
    neighbours give the same (s, t) (bisector points are equidistant to both lines), so (s, t) is continuous; the contour
    |t| = r is exactly the mitred buffer of the core at r. Nearest-point projection is NOT continuous on the inside of a
    bend (measured 20 mm platform jump at 5.7 deg) and is not used. Valid while the strips do not fold within |t| <= R
    (folds() checks)."""

    def __init__(self, core):
        c = shapely.get_coordinates(core)
        keep = np.concatenate([[True], np.hypot(*np.diff(c, axis=0).T) > 1e-9])
        self.v = c = c[keep]
        d = np.diff(c, axis=0)
        self.len = np.hypot(d[:, 0], d[:, 1])
        self.tau = d / self.len[:, None]
        self.nrm = np.column_stack([-self.tau[:, 1], self.tau[:, 0]])
        m = np.empty_like(c)
        m[0], m[-1] = self.tau[0], self.tau[-1]
        if len(c) > 2:
            mm = self.tau[:-1] + self.tau[1:]
            m[1:-1] = mm / np.hypot(mm[:, 0], mm[:, 1])[:, None]
        self.m = m
        self.cum = np.concatenate([[0.0], np.cumsum(self.len)])
        self.L = float(self.cum[-1])

    def point(self, s, t):
        """(s, t) -> xy (inverse of coords)."""
        s, t = np.broadcast_arrays(np.asarray(s, np.float64), np.asarray(t, np.float64))
        sh = s.shape
        s, t = s.ravel(), t.ravel()
        i = np.clip(np.searchsorted(self.cum, s, side="right") - 1, 0, len(self.len) - 1)
        lam = np.clip((s - self.cum[i]) / self.len[i], 0.0, 1.0)
        v0, v1, m0, m1, n = self.v[i], self.v[i + 1], self.m[i], self.m[i + 1], self.nrm[i]
        q = (1 - lam)[:, None] * m0 + lam[:, None] * m1
        r1 = t + (n * v0).sum(1)
        r2 = (1 - lam) * (m0 * v0).sum(1) + lam * (m1 * v1).sum(1)
        det = n[:, 0] * q[:, 1] - n[:, 1] * q[:, 0]
        x = (r1 * q[:, 1] - n[:, 1] * r2) / det
        y = (n[:, 0] * r2 - q[:, 0] * r1) / det
        return np.stack([x, y], -1).reshape(sh + (2,))

    def coords(self, x, y, R, chunk=4096):
        """xy -> (s, t) for points with |t| <= R (zone points)."""
        P = np.column_stack([np.ravel(x), np.ravel(y)]).astype(np.float64)
        S, T = np.empty(len(P)), np.empty(len(P))
        v0, v1, m0, m1 = self.v[:-1], self.v[1:], self.m[:-1], self.m[1:]
        for a in range(0, len(P), chunk):
            p = P[a:a + chunk, None, :]
            d0 = ((p - v0) * m0).sum(-1)
            d1 = ((v1 - p) * m1).sum(-1)
            t = ((p - v0) * self.nrm).sum(-1)
            viol = np.maximum(np.maximum(-d0, -d1), np.maximum(np.abs(t) - R, 0.0)).clip(0.0)
            i = np.argmin(viol, 1)
            k = np.arange(len(i))
            D0, D1 = d0[k, i].clip(0.0), d1[k, i].clip(0.0)
            lam = np.where(D0 + D1 > 0, D0 / np.maximum(D0 + D1, 1e-300), 0.0)
            S[a:a + chunk] = self.cum[i] + lam * self.len[i]
            T[a:a + chunk] = t[k, i]
        return S, T

    def cells(self, R) -> list:
        """Strip cells C_i = {d0_i >= 0, d1_i >= 0, |t_i| <= R} as quadrilaterals (start -R, end -R, end +R, start +R);
        None for a cell whose offset edge has non-positive length (neighbouring strips fold)."""
        out = []
        for i in range(len(self.len)):
            v0, v1, tau, n, m0, m1 = self.v[i], self.v[i + 1], self.tau[i], self.nrm[i], self.m[i], self.m[i + 1]
            c, ok = [], True
            for t in (-R, R):
                lam = -t * float(n @ m0) / float(tau @ m0)                   # start bisector on the offset line
                mu = self.len[i] - t * float(n @ m1) / float(tau @ m1)       # end bisector on the offset line
                ok &= mu - lam > 1e-6
                c.append((v0 + t * n + lam * tau, v0 + t * n + mu * tau))
            out.append(shapely.Polygon([c[0][0], c[0][1], c[1][1], c[1][0]]) if ok else None)
        return out

    def single_valued(self, R, zone) -> bool:
        """I1 (TERR-3-V3, R-TERR3V2 finding 1): (s, t) is single-valued on the zone iff the strip cells are proper,
        their interiors are pairwise disjoint (sum of areas == area of the union) and their union is the zone. The
        former neighbour-only fold check missed non-adjacent strips (a spiral returning onto itself: 68.7 mm jump)."""
        cs = self.cells(R)
        if any(c is None or not c.is_valid for c in cs):
            return False
        u = shapely.union_all(cs)
        tot = float(sum(c.area for c in cs))
        tol = 1e-9 * tot + 1e-6
        return abs(tot - u.area) <= tol and shapely.symmetric_difference(u, zone).area <= tol


def mitre_buffer(core, r):
    return shapely.buffer(core, r, cap_style="flat", join_style="mitre", mitre_limit=10.0)


# ---- platform fit and ring --------------------------------------------------------------------------------------------
@dataclass
class Stations:
    s: np.ndarray
    a: np.ndarray        # centre elevation (m)
    b: np.ndarray        # crossfall dz/dt (left positive)
    rmse: np.ndarray


def fit_stretch(core, hw, ground_fn, cfg) -> Stations:
    cm = CoreMap(core)
    L = cm.L
    n = max(2, int(np.ceil(L / (cfg["station_mm"] / 1000.0))) + 1)
    s = np.linspace(0.0, L, n)
    h = cfg["fit_half_len_mm"] / 1000.0
    ds = np.array([-h, -h / 2, 0.0, h / 2, h])
    tt = np.linspace(-1.0, 1.0, 9) * hw * cfg["fit_band_permille"] / 1000.0
    S = np.clip(s[:, None] + ds[None, :], 0.0, L)                       # (n, 5)
    X = cm.point(np.repeat(S.ravel()[:, None], len(tt), 1), np.broadcast_to(tt, (S.size, len(tt))))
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
    h = |platform edge - ground at the edge| at the side-slope prior (a sampled-displacement PRIOR, not a bound on the
    delivered ring slope); (None, h_max) when even ring_max cannot."""
    cm = CoreMap(core)
    h = 0.0
    for sg in (1.0, -1.0):
        e = cm.point(st.s, np.full(st.s.shape, sg * hw))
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
        self.map = CoreMap(self.core)
        if self.zone is None:
            self.zone = mitre_buffer(self.core, self.hw + self.rw)
        shapely.prepare(self.zone)

    def platform(self):
        return mitre_buffer(self.core, self.hw)

    def eval(self, x, y, g, base_fn):
        """Z for zone points: platform G + w (P - G) on |t| <= hw; ring G + (1 - u) w (P_edge - G_edge) beyond, with
        the edge point at the same s. Continuous in (x, y); equal to G on the zone outline (|t| = hw + rw, s = 0, L)."""
        hw, L = self.hw, self.map.L
        sv, t = self.map.coords(x, y, hw + self.rw + 1e-6)
        a = np.interp(sv, self.st.s, self.st.a)
        b = np.interp(sv, self.st.s, self.st.b)
        w = np.clip(np.minimum(sv, L - sv) / self.taper, 0.0, 1.0)
        z = g + w * (a + b * t - g)
        ring = np.abs(t) > hw
        if ring.any():
            k = np.flatnonzero(ring)
            sgn = np.sign(t[k])
            e = self.map.point(sv[k], sgn * hw)
            ge = base_fn(e[:, 0], e[:, 1])
            u = np.minimum(1.0, (np.abs(t[k]) - hw) / self.rw)
            z[k] = g[k] + (1.0 - u) * w[k] * (a[k] + b[k] * sgn * hw - ge)     # edge displacement, linear decay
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

    # TERR-3-V3: set by plan() from judge(): receivers {delivered item id: sorted stretch keys} (provenance of every
    # surface the corridor changed, extent-only changes included) and the adopted delivered arrangement.
    receivers: dict = None
    delivered: object = None


# ---- planning inside the Norway scene builder ---------------------------------------------------------------------------
def _near(tree, geoms, probe, skip=()):
    idx = [int(i) for i in tree.query(probe) if int(i) not in skip]
    return shapely.union_all(geoms[idx]) if idx else None


def plan(b, cands, base_fn):
    """Decide widths and corridor stretches; returns (cands, CorridorField, report). Untreated roads are unchanged; every
    rejection is recorded with its metres.

    TERR-3-V3 (DESIGN_TERR3_V1.md section 7): planner-side rules only REJECT (construction preconditions). Acceptance,
    late rejection and provenance come from ONE comparison of the delivered level-0 arrangements (judge): b.partition_l0
    (cands, extra_lines) -> object with .items {item id: (footprint, faces, receivable)} is the scene's own level-0
    partition; it runs once on the unmodified candidates (legacy) and once per round on the planned ones, until a round
    rejects nothing. The adopted arrangement is returned as CorridorField.delivered (no further partition needed)."""
    cfg = config(b.P)
    for k in sorted(REMOVED):
        if k in cfg:
            raise ValueError("corridor_v1.%s is no longer supported (%s)" % (k, REMOVED[k]))
    part_fn = getattr(b, "partition_l0", None)
    if part_fn is None:
        raise ValueError("corridor_v1.plan needs b.partition_l0: acceptance is judged on the delivered arrangement")
    box = shapely.box(*b.bbox)
    paths = [b.inputs[n].path for n in cfg["width_inputs"]]
    recs, wrep = load_width_records(paths)
    rep = {"version": VERSION, "config": {k: cfg[k] for k in sorted(cfg)}, "width_records": wrep,
           "rejected_mm": {}, "stretches": []}
    rej_m = {}
    rej_st = {}
    inf = cfg.get("inferred_width") or None
    if inf:
        v2 = dict(V2_DEFAULTS)
        v2.update({k: cfg[k] for k in V2_DEFAULTS if k in cfg})
        rep["v2"] = {"inferred_width": inf, **v2, "width_evidence": "INFERRED"}
        rep["dg_register"] = []

    def reject(why, m, street=None):
        rej_m[why] = rej_m.get(why, 0.0) + m
        if street is not None:
            e = rej_st.setdefault(street, {})
            e[why] = e.get(why, 0.0) + m

    legacy_cands = list(cands)                 # the unmodified candidates: the default path's level-0 arrangement
    car = [i for i, c in enumerate(cands) if c[1] in ("road_car", "road_lane")]
    widths, widths_inf, wids, pg = {}, {}, {}, {}
    for i in car:
        pr, role, cand, g = cands[i]
        d = cand.data
        sg = d["seg"]
        L = float(shapely.length(shapely.linestrings(sg.line[:, :2])))
        plen = sum(p.length for p in d["parts"])
        if sg.props.get("z_sentinel"):
            reject("nvdb_z_sentinel", plen, sg.props.get("adresse", "") if inf else None)
            continue
        ids = []
        w, src, why = segment_width(sg.refs, L, sg.props["lanes"], recs, cfg, ids_out=ids)
        if why:
            if inf and why == "no_observed_width":           # TERR-3-V2: INFERRED width candidate (no polygon change yet)
                widths_inf[i] = inferred_width(d, inf)
                continue
            reject(why, plen)
            continue
        widths[i] = (w, src)
        wids[i] = ids
        cap = "round" if role in ("road_car", "road_lane") else "flat"
        # provisional observed-width polygon: used ONLY to trim cores against neighbours (the candidate is not changed)
        pg[i] = shapely.intersection(shapely.buffer(shapely.multilinestrings(d["parts"]), w / 2.0, cap_style=cap), box)
    rwmax = cfg["ring_max_mm"] / 1000.0
    geo = {}
    for c in cands:
        geo.setdefault(c[1], []).append(c[3])
    car_geoms = np.array([pg.get(i, cands[i][3]) for i in car], dtype=object)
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
    stretches, own, owner, reg = [], {}, {}, {}
    pos = {i: j for j, i in enumerate(car)}
    W = {**widths, **widths_inf}
    # observed-width parts first (identical to V1), then INFERRED ones, so a V2 run never displaces a V1 stretch.
    # Every unit is ONE part of ONE segment (join_continuations removed: member ownership).
    units = [(i, p) for i in sorted(widths) for p in cands[i][2].data["parts"]] + \
        [(i, p) for i in sorted(widths_inf) for p in cands[i][2].data["parts"]]
    for i, part in units:
        w, src = W[i]
        inferred = i in widths_inf
        lead = cands[i][2]
        street = lead.data["seg"].props.get("adresse", "") if inferred else None
        hw = w / 2.0
        reach = hw + 2 * rwmax + cfg["junction_margin_mm"] / 1000.0
        obstacles = [(_near(car_tree, car_geoms, shapely.buffer(part, reach + 1.0), skip={pos[i]}), reach, "junction")]
        for why, key, gs, tree in trees:
            m = hw + rwmax + cfg[key] / 1000.0 + (ext if why == "structure" else 0.0)
            obstacles.append((_near(tree, gs, shapely.buffer(part, m + 1.0)), m, why))
        # R-TERR3V1 blocker 1b: a zone cut by the region box keeps an active correction at the cut (0.70 m step);
        # cores keep clear of the box edge instead of clipping the zone
        obstacles.append((box.exterior, hw + rwmax + 1.0, "region_edge"))
        cores, rej = trim_core(part, obstacles, hw, rwmax, cfg)
        for k_, v in rej.items():
            reject(k_, v, street)
        for core in cores:
            st = fit_stretch(core, hw, base_fn, cfg)
            ent = None
            if inf:
                ent = {"segment": lead.key, "adresse": lead.data["seg"].props.get("adresse", ""),
                       "evidence": "INFERRED" if inferred else "OBSERVED", "width_mm": _mm(w), "width_source": src,
                       "length_mm": _mm(core.length), "decision": "accepted"}
                rep["dg_register"].append(ent)

            def no(why_):
                if ent:
                    ent["decision"] = why_
                reject(why_, core.length, street)
            rw, hmax = choose_ring(core, hw, st, base_fn, cfg)
            if rw is None:
                no("needs_retaining_wall")
                continue
            if inferred:                    # the ring must reach the legacy edge: the narrowed strip is conformed
                need = float(lead.data["w"]) / 2.0 - hw
                step = cfg["ring_step_mm"] / 1000.0
                if need > rwmax + 1e-9:
                    no("narrowing_exceeds_ring")
                    continue
                if need > rw:
                    rw = float(np.ceil(need / step - 1e-9) * step)
            key = "%s#%d" % (lead.key, sum(1 for o in stretches if o.key.startswith(lead.key + "#")))
            s = Stretch(key, core, hw, rw, st, taper=cfg["taper_mm"] / 1000.0)
            # I1: (s, t) single-valued on the whole zone (every pair of strips, not only neighbours); zone unclipped
            why_ = "strip_overlap" if not s.map.single_valued(hw + rw, s.zone) else \
                ("region_edge" if not shapely.within(s.zone, box) else None)
            if why_:
                no(why_)
                continue
            if any(shapely.intersects(s.zone, o.zone) for o in stretches):
                no("zone_overlap")
                continue
            if ent:
                ent["key"] = key
                reg[key] = ent
            xy = s.map.point(st.s, np.zeros(st.s.shape))
            sg0 = lead.data["seg"]
            zc = CentreZ(sg0.line)(xy[:, 0], xy[:, 1])
            grade = np.abs(np.diff(st.a) / np.maximum(np.diff(st.s), 1e-9))
            s.info = {"key": s.key, "segments": [lead.key], "length_mm": _mm(core.length),
                      "width_mm": _mm(w), "width_source": src, "ring_mm": _mm(rw), "earthwork_h_max_mm": _mm(hmax),
                      "crossfall_abs_permyriad": _q(np.abs(st.b), 1e4), "grade_abs_permyriad": _q(grade, 1e4),
                      "fit_rmse_mm": _q(st.rmse, 1e3), "nvdb_z_minus_platform_mm": _q(zc - st.a, 1e3, signed=True),
                      "adresse": sg0.props.get("adresse", ""),
                      "vegsystemreferanse": sg0.props.get("vegsystemreferanse", "")}
            if not inferred:
                s.info["width_record_ids"] = sorted(wids.get(i, []))
            if ent:
                s.info["width_evidence"] = ent["evidence"]
            stretches.append(s)
            own.setdefault(i, []).append(s.key)
            owner[s.key] = i

    def drop(s, why):
        e_ = reg.get(s.key)
        if e_:
            e_["decision"] = why
        reject(why, s.core.length, e_["adresse"] if e_ and e_["evidence"] == "INFERRED" else None)
        stretches.remove(s)
        own[owner[s.key]].remove(s.key)

    # Untreated segments keep the legacy footprint and width exactly. A treated segment owns its width ONLY on the
    # full-weight platform (core minus both tapers; where w(s) < 1 the surface is partly draped ground, measured +6.3 m2
    # over-limit when widened there); the legacy footprint everywhere else. An INFERRED platform is cut to the legacy
    # candidate (I6: never wider, R-TERR3V2 finding 5: a mitred bend reached 0.0013 m2 past the round-capped buffer).
    def final_footprint(i):
        old = cands[i][3]
        mine = [x for x in stretches if x.key in own.get(i, ())]
        if not mine:
            return old
        inner = [shapely.ops.substring(x.core, x.taper, x.core.length - x.taper) for x in mine]
        zone = shapely.union_all([mitre_buffer(c, x.hw + x.rw) for c, x in zip(inner, mine)])
        plat = shapely.union_all([mitre_buffer(c, x.hw) for c, x in zip(inner, mine)])
        if i in widths_inf:
            plat = shapely.intersection(plat, old)
        return shapely.intersection(shapely.union(shapely.difference(old, zone), plat), box)

    # R-TERR3V1 blocker 2: every zone is re-checked against the FINAL car-road footprints (rebuilt after every removal:
    # a removed stretch restores a possibly wider legacy polygon that can hit another zone) until nothing is removed.
    def recheck():
        while True:
            final = {i: final_footprint(i) for i in car}
            ftree = shapely.STRtree(np.array([final[i] for i in car], dtype=object))
            gone = [s for s in stretches
                    if any(car[int(k)] != owner[s.key] and shapely.intersects(s.zone, final[car[int(k)]])
                           for k in ftree.query(s.zone))]
            if not gone:
                return final
            for s in gone:
                drop(s, "junction_recheck")

    legacy_d = part_fn(legacy_cands, [])
    rounds, verdict = 0, None
    while True:
        final = recheck()
        if not stretches:
            delivered = legacy_d                # nothing treated: the delivered arrangement IS the legacy one
            break
        out = list(cands)
        for i in car:
            if own.get(i):
                out[i] = cands[i][:3] + (final[i],)
        field = CorridorField(stretches, base_fn)
        cur = part_fn(out, field.lines())
        rounds += 1
        treated = {("piece", cands[i][1], cands[i][2].key): i for i in car if own.get(i)}
        verdict = judge(stretches, legacy_d.items, cur.items, field, base_fn, treated,
                        {k for k, i in treated.items() if i in widths_inf}, owner,
                        rep["v2"]["dg_max_mm"] / 1000.0 if inf else None, {s.key for s in stretches if owner[s.key] in widths_inf})
        rep.setdefault("judge_rejections", []).extend(
            dict(e, round=rounds) for e in verdict["evidence"])
        rep["judge_rejections"].extend({"keys": [k], "reason": "dg_exceeds_limit", "round": rounds,
                                        "dg_max_mm": _mm(verdict["dg_max"][k])}
                                       for k, why in sorted(verdict["reject"].items()) if why == "dg_exceeds_limit")
        for k, v in verdict["dg_max"].items():
            if k in reg:                        # the register reports the DELIVERED maximum (also for judged rejections)
                reg[k]["dg_max_mm"] = _mm(v)
        if not verdict["reject"]:
            delivered = cur
            break
        for s in [x for x in stretches if x.key in verdict["reject"]]:
            drop(s, verdict["reject"][s.key])
    for i in car:
        if not own.get(i):
            continue
        pr, role, cand, _ = cands[i]
        d = cand.data
        lw = d["wrule"]
        if i in widths_inf:                 # TERR-3-V2: the INFERRED width applies on the full-weight platform only
            d.update(w=widths_inf[i][0], width_source=widths_inf[i][1], width_evidence="INFERRED")
        else:
            d.update(w=widths[i][0], width_source=widths[i][1])
        d["wrule"] = "%s(%dmm)@platform+%s" % (d["width_source"], _mm(d["w"]), lw)
        d["corridor"] = list(own[i])
        cands[i] = (pr, role, cand, final[i])
    field = CorridorField(stretches, base_fn)
    field.receivers = verdict["receivers"] if verdict and stretches else {}
    field.delivered = delivered
    dg = verdict["dg_max"] if verdict and stretches else {}
    for s in stretches:
        s.info["delivered_dg_max_mm"] = _mm(dg.get(s.key, 0.0))
        if s.key in reg:
            reg[s.key]["dg_max_mm"] = _mm(dg.get(s.key, 0.0))
        rep["stretches"].append(s.info)
    rep["judge"] = {"rounds": rounds, "partitions": rounds + 1, "receivers": len(field.receivers),
                    "receivers_by_kind": {k: sum(1 for r in field.receivers if r[0] == k)
                                          for k in sorted({r[0] for r in field.receivers})}}
    if inf:
        rep["inferred_treated_mm"] = _mm(sum(s.core.length for s in stretches if s.info.get("width_evidence") == "INFERRED"))
        rep["inferred_width_segments"] = len(widths_inf)
        rep["inferred_applied_segments"] = sum(1 for i in widths_inf if own.get(i))
        rep["inferred_part_mm"] = _mm(sum(p.length for i in widths_inf for p in cands[i][2].data["parts"]))
        rep["inferred_rejected_by_street_mm"] = {k: {w_: _mm(v) for w_, v in sorted(e.items())}
                                                 for k, e in sorted(rej_st.items())}
    rep["width_applied_segments"] = sum(1 for i in widths if own.get(i))
    rep["rejected_mm"] = {k: _mm(v) for k, v in sorted(rej_m.items())}
    rep["treated_mm"] = _mm(sum(s.core.length for s in stretches))
    rep["eligible_width_segments"] = len(widths)
    rep["car_segments"] = len(car)
    rep["car_part_mm"] = _mm(sum(p.length for i in car for p in cands[i][2].data["parts"]))
    return cands, field, rep


# ---- the ONE authoritative step: delivered arrangement vs legacy arrangement (TERR-3-V3) ------------------------------
SNAP_ERODE = 0.001      # m: a footprint difference that a 1 mm erosion removes is snap rounding (<= sqrt(2)/2 mm), not a change
NEAR = 0.002            # m: attribution of a change at / just outside a zone outline to that zone


def _diff_core(a, b):
    """Eroded symmetric difference of two delivered footprints (None when they agree up to snap rounding)."""
    if a is b or shapely.equals_exact(a, b, tolerance=0.0) or shapely.equals(a, b):
        return None
    d = shapely.symmetric_difference(a, b, grid_size=1e-3)
    c = shapely.buffer(d, -SNAP_ERODE)
    return None if c.is_empty or c.area <= 0.0 else c


def judge(stretches, legacy, current, field, base_fn, treated, inferred_items, owner, dg_max, inferred_keys) -> dict:
    """Compare the delivered level-0 arrangement `current` with the `legacy` one (items: {id: (footprint, faces,
    receivable)}) and decide, from that single comparison:
      reject {stretch key: reason}: feature_set_change (I3: an item exists in only one arrangement), nonlocal_change (I2:
        a change outside every zone, attributed to the zones within NEAR of it), inferred_widens (I6), dg_exceeds_limit
        (I4: INFERRED stretch whose delivered vertices in its zone move more than dg_max);
      receivers {item id: sorted keys}: receivable items whose footprint or any vertex height differs (I5);
      dg_max {key: max |Z - G| over the delivered vertices in the zone}.
    Raises RuntimeError for a change no zone can explain (the design has no mechanism that could produce one)."""
    zones = {s.key: s.zone for s in stretches}
    keys = sorted(zones)
    zarr = np.array([zones[k] for k in keys], dtype=object)
    ztree = shapely.STRtree(zarr)
    zu = shapely.union_all(zarr)
    shapely.prepare(zu)
    reject, recv = {}, {}

    def near(g):
        return sorted({keys[int(j)] for j in ztree.query(g, predicate="dwithin", distance=NEAR)})

    evid = []

    def rej(ks, why, what, g=None):
        if not ks:
            raise RuntimeError("corridor judge: %s at %s explained by no zone" % (why, what))
        if g is not None:                       # evidence for the report: item, area and position of the change
            c = shapely.centroid(g)
            evid.append({"keys": list(ks), "reason": why, "item": list(what), "area_mm2": _mm(g.area * 1000.0),
                         "at_mm": [_mm(c.x), _mm(c.y)] if not c.is_empty else []})
        for k in ks:
            reject.setdefault(k, why)
    def tiles(items):
        return {k: v for k, v in items.items() if k[0] == "tile"}
    # The unowned remainder is ONE delivered surface binned into terrain tiles by face position. A face straddling a
    # tile line that a zone outline splits can move to the neighbouring tile (measured on Bergen: 0.243 m2 at
    # N6733900); the remainder itself is unchanged there. So I2 / I3 judge the remainder as one item, and every tile
    # whose extent changed (re-binning included) is an extent receiver of the zones next to the change.
    lt, ct = tiles(legacy), tiles(current)
    lu = shapely.union_all([v[0] for v in lt.values()]) if lt else shapely.Polygon()
    cu = shapely.union_all([v[0] for v in ct.values()]) if ct else shapely.Polygon()
    c = _diff_core(lu, cu)
    if c is not None:
        out = shapely.difference(c, zu)
        if not out.is_empty and out.area > 1e-9:                     # I2 on the remainder
            rej(near(out), "nonlocal_change", ("remainder", "terrain"), out)
    for iid in sorted(set(lt) | set(ct)):
        a, b = lt.get(iid), ct.get(iid)
        c = _diff_core(a[0], b[0]) if a is not None and b is not None else (a or b)[0]
        if c is None:
            continue
        ks = near(c)
        if not ks:
            raise RuntimeError("corridor judge: tile %s changed with no zone next to the change" % (iid,))
        recv.setdefault(iid, set()).update(ks)
    for iid in sorted((set(legacy) | set(current)) - set(lt) - set(ct)):
        a, b = legacy.get(iid), current.get(iid)
        if a is None or b is None:                                   # I3: created or deleted by a corridor
            rej(near((a or b)[0]), "feature_set_change", iid, (a or b)[0])
            continue
        c = _diff_core(a[0], b[0])
        if c is None:
            continue
        out = shapely.difference(c, zu)
        if not out.is_empty and out.area > 1e-9:                     # I2
            rej(near(out), "nonlocal_change", iid, out)
        ks = [keys[int(j)] for j in ztree.query(c, predicate="intersects")]
        if iid in inferred_items and shapely.buffer(shapely.difference(b[0], a[0], grid_size=1e-3), -SNAP_ERODE).area > 0:
            rej([k for k in keys if owner[k] == treated[iid]], "inferred_widens", iid, shapely.difference(b[0], a[0]))
        if b[2] and ks:
            recv.setdefault(iid, set()).update(ks)
    # vertex heights: every delivered vertex inside a zone (outside zones Z == G by CorridorField.apply's construction)
    hit = [iid for iid, it in current.items() if len(it[1]) and shapely.intersects(zu, it[0])]
    dg = {k: 0.0 for k in keys}
    if hit:
        F = np.concatenate([current[iid][1] for iid in hit])
        cnt = shapely.get_num_coordinates(F)
        xy = shapely.get_coordinates(F)
        fid = np.repeat(np.concatenate([np.full(len(current[iid][1]), n) for n, iid in enumerate(hit)]), cnt)
        g = base_fn(xy[:, 0], xy[:, 1])
        D = np.abs(field.apply(xy[:, 0], xy[:, 1], g) - g)
        for k in keys:
            m = shapely.contains_xy(zones[k], xy[:, 0], xy[:, 1])
            if m.any():
                dg[k] = float(D[m].max())
                for n in np.unique(fid[m & (D > 0)]).tolist():
                    if current[hit[n]][2]:
                        recv.setdefault(hit[n], set()).add(k)
        if dg_max is not None:
            for k in sorted(inferred_keys):
                if dg[k] > dg_max + 1e-9:
                    reject.setdefault(k, "dg_exceeds_limit")
    return {"reject": reject, "receivers": {k: sorted(v) for k, v in sorted(recv.items())}, "dg_max": dg,
            "evidence": evid}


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
