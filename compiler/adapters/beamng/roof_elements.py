"""ROOF-1 (DESIGN_ROOF1.md): the ONE owner of geometry that stands on roofs: parapets, chimneys, dormers, plant boxes,
pediments. Two parts:

- producer (`measure`, run offline like lidar_shapes): lidar bumps and parapet bands measured against the DRAWN roof
  -> o3e-roof-observations@1;
- builder (`RoofElements`, the one hook in build.py behind --roof-elements): observed elements where the lidar can
  see the roof, INFERRED priors (era, class, use) only where it cannot; visual only.

No random draws; sorted iteration; every number is rounded before it is written.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np

KIND = "o3e-roof-observations@1"
VERSION = "roof-elements@1"
STYLE_VERSION = "o3e-roof-elements@1"

P = {   # fixed before results (DESIGN_ROOF1.md 3; ESTIMATES)
    "rise_min_m": 0.5, "min_pts": 4, "cluster_m": 0.75, "band_m": 0.6, "ring_lo_m": 1.0, "ring_hi_m": 3.0,
    "ring_min_pts": 4, "offset_max_m": 0.5, "single_min": 0.5,
    "chimney_max_m2": 3.0, "chimney_max_side_m": 2.5, "chimney_rise_max_m": 5.0,
    "dormer_min_deg": 15.0, "dormer_max_m2": 12.0, "dormer_rise_max_m": 3.5,
    "plant_max_m2": 60.0, "plant_rise_max_m": 4.5,
    "par_band_m": 0.75, "par_lo_m": 0.3, "par_hi_m": 2.0, "par_cov": 0.6, "par_inner_m": 3.0, "par_offset_max_m": 0.3,
    "par_min_edge_m": 2.0, "par_flat_deg": 5.0, "par_inner_min_pts": 8,
    "party_m": 0.3, "obs_min_density": 2.0, "obs_min_cov": 0.7, "simplify_m": 0.05,
}
EMBED_M = 0.15            # element bases go this far below the lowest drawn roof under them (R2: never floating)
INSET_M = 0.02            # element footprints stay this far inside their building (R4)
PARAPET_T_M = 0.25
MIN_SIDE_M = 0.5
PEDIMENT_SETBACK_M = 3.0    # a pediment may sit this far behind the front line (pavilions; ESTIMATE)
PRIOR = {                 # INFERRED priors (DESIGN_ROOF1.md 3.2; ESTIMATES)
    "chimney_year": 1940, "chimney_max_m2": 400.0, "chimney_size": (1.0, 0.6), "chimney_rise_m": 1.2,
    "plant_min_m2": 400.0, "plant_per_m2": 600.0, "plant_max": 4, "plant_size": (3.0, 2.0), "plant_rise_m": 1.5,
    "plant_inset_m": 3.0, "dormer_year": 1900, "dormer_min_deg": 25.0, "dormer_every_m": 4.5, "dormer_w_m": 1.3,
    "dormer_h_m": 1.6, "dormer_depth_m": 1.8, "parapet_rise_m": 0.9, "pediment_min_front_m": 15.0,
    "pediment_deg": 15.0, "pediment_depth_m": 0.5, "pediment_year": 1940,
}
NONRES_WORDS = ("retail", "commercial", "office", "industrial", "warehouse", "shop", "kantoor", "winkel")
MATERIALS = {   # flat colours (linear-ish RGB), roughness, metallic; at most 5 extra geometries per tile
    "o3e_v_roof_brick": ((0.36, 0.17, 0.13), 0.9, 0.0),
    "o3e_v_roof_stone": ((0.66, 0.62, 0.55), 0.85, 0.0),
    "o3e_v_roof_metal": ((0.50, 0.52, 0.53), 0.55, 0.6),
    "o3e_v_roof_slate": ((0.20, 0.21, 0.23), 0.8, 0.0),
    "o3e_v_roof_render": ((0.74, 0.71, 0.64), 0.9, 0.0),
}


class RoofError(ValueError):
    pass


# ======================================================================================================================
# shared: the drawn roof (R2)
# ======================================================================================================================
def roof_digest(b) -> str:
    """sha256 of a building's drawn mesh (vertices rounded to 0.1 mm, triangles): the roof an element sits on."""
    h = hashlib.sha256()
    h.update(np.ascontiguousarray(np.round(b.P, 4)).tobytes())
    h.update(np.ascontiguousarray(b.T.astype(np.int64)).tobytes())
    return h.hexdigest()


def drawn_buildings(rel):
    """{fid: lidar_shapes.Building} of the roofs the build draws (corrected shells through a ShapedRelease)."""
    from . import lidar_shapes as LS
    return LS.released_buildings(rel)


def _footprint(b, simplify):
    import shapely
    g = shapely.make_valid(b.footprint.simplify(simplify, preserve_topology=True))
    polys = [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and p.area > 1e-6]
    return shapely.MultiPolygon(polys) if len(polys) > 1 else (polys[0] if polys else b.footprint)


def _others(fps, fid, tree, keys):
    import shapely
    g = fps[fid]
    near = [keys[i] for i in tree.query(g.buffer(3.0)) if keys[i] != fid]
    return shapely.union_all([fps[k] for k in sorted(near)]) if near else None


def _slope(b, c, d=0.5):
    """Slope (deg) and downslope unit vector of the drawn roof at c (finite differences of the top surface)."""
    q = np.array([[c[0] + d, c[1]], [c[0] - d, c[1]], [c[0], c[1] + d], [c[0], c[1] - d]])
    z = b.surface(q)
    if not np.all(np.isfinite(z)):
        return 0.0, np.array([0.0, 0.0])
    g = np.array([(z[0] - z[1]) / (2 * d), (z[2] - z[3]) / (2 * d)])
    n = float(np.hypot(*g))
    return math.degrees(math.atan(n)), (-g / n if n > 1e-9 else np.array([0.0, 0.0]))


def _edges(fp, min_len):
    """Outline edges (outer and courtyard rings) of at least min_len, with the inward unit normal."""
    out = []
    for poly in getattr(fp, "geoms", [fp]):
        for ring in [poly.exterior] + list(poly.interiors):
            c = np.asarray(ring.coords)[:, :2]
            for a, b in zip(c[:-1], c[1:]):
                e = b - a
                L = float(np.hypot(*e))
                if L < min_len:
                    continue
                u = e / L
                n = np.array([-u[1], u[0]])
                m = (a + b) / 2
                if not poly.contains(_pt(m + n * 0.05)):
                    n = -n
                out.append((a, b, u, n, L))
    return out


def _pt(xy):
    import shapely
    return shapely.points(float(xy[0]), float(xy[1]))


def _shared_share(a, u, L, others, party_m, step=0.5):
    import shapely
    if others is None:
        return 0.0
    t = np.arange(step / 2, L, step)
    pts = shapely.points(a[0] + u[0] * t, a[1] + u[1] * t)
    return float((shapely.distance(others, pts) <= party_m).mean())


# ======================================================================================================================
# producer
# ======================================================================================================================
def _clusters(xy, cell):
    """Connected components of points on a cell grid (8-neighbour), deterministic order."""
    k = np.floor(xy / cell).astype(np.int64)
    keys = {}
    for i, kk in enumerate(map(tuple, k)):
        keys.setdefault(kk, []).append(i)
    seen, comps = set(), []
    for kk in sorted(keys):
        if kk in seen:
            continue
        stack, comp = [kk], []
        seen.add(kk)
        while stack:
            q = stack.pop()
            comp += keys[q]
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    nb = (q[0] + dx, q[1] + dy)
                    if nb in keys and nb not in seen:
                        seen.add(nb)
                        stack.append(nb)
        comps.append(np.array(sorted(comp), np.int64))
    return comps


def _rect(xy, pad):
    """Oriented rectangle around points, padded per side: -> centre, unit axis (long side), (long, short)."""
    import shapely
    g = shapely.minimum_rotated_rectangle(shapely.multipoints(xy).buffer(1e-3))
    c = np.asarray(g.exterior.coords)[:4, :2]
    e1, e2 = c[1] - c[0], c[2] - c[1]
    l1, l2 = float(np.hypot(*e1)), float(np.hypot(*e2))
    if l1 >= l2:
        ax, a, b = e1 / max(l1, 1e-9), l1, l2
    else:
        ax, a, b = e2 / max(l2, 1e-9), l2, l1
    if ax[0] < 0 or (ax[0] == 0 and ax[1] < 0):          # one sign convention (determinism across platforms)
        ax = -ax
    return c.mean(axis=0), ax, (a + 2 * pad, b + 2 * pad)


def classify(area, side, rise, slope, prm=P):
    """-> kind or None (not built). One rule for producer and tests."""
    if area <= prm["chimney_max_m2"] and side <= prm["chimney_max_side_m"]:
        return "chimney" if rise <= prm["chimney_rise_max_m"] else None
    if slope >= prm["dormer_min_deg"]:
        return "dormer" if area <= prm["dormer_max_m2"] and rise <= prm["dormer_rise_max_m"] else None
    return "plant_box" if area <= prm["plant_max_m2"] and rise <= prm["plant_rise_max_m"] else None


def measure_building(b, fp, others, xyz, single, prm=P):
    """One building: -> record (objects, refused, parapets, observable). xyz: this building's points (subset)."""
    import shapely
    from . import lidar_shapes as LS
    area = max(float(fp.area), 1e-6)
    rec = {"roof_sha256": roof_digest(b), "points": int(len(xyz)), "density": round(len(xyz) / area, 2)}
    gx, gy, interior = LS.cell_grid(fp, 1.0, fp.buffer(-0.5))
    have = set(map(tuple, np.floor(xyz[:, :2]).astype(np.int64))) if len(xyz) else set()
    n_int = int(interior.sum())
    cov = (sum((int(x), int(y)) in have for x, y in zip(gx[interior], gy[interior])) / n_int) if n_int else 0.0
    rec["coverage"] = round(cov, 3)
    rec["observable"] = bool(rec["density"] >= prm["obs_min_density"] and cov >= prm["obs_min_cov"])
    rec["objects"], rec["refused"], rec["parapets"] = [], [], []
    if not rec["observable"]:
        return rec
    S = b.surface(xyz[:, :2])
    r = xyz[:, 2] - S
    ok = np.isfinite(r)
    pts = shapely.points(xyz[:, 0], xyz[:, 1])
    dist = shapely.distance(fp.boundary, pts)
    cand = ok & (dist > prm["band_m"]) & (r >= prm["rise_min_m"])
    spacing = 1.0 / math.sqrt(max(rec["density"], 1e-6))
    ci = np.nonzero(cand)[0]
    rest = np.nonzero(ok & ~cand)[0]
    for comp in _clusters(xyz[ci, :2], prm["cluster_m"]):
        idx = ci[comp]
        if len(idx) < prm["min_pts"]:
            continue
        hull = shapely.multipoints(xyz[idx, :2]).convex_hull
        dr = shapely.distance(hull, pts[rest])
        ring = rest[(dr >= prm["ring_lo_m"]) & (dr <= prm["ring_hi_m"])]
        c0 = xyz[idx, :2].mean(axis=0)
        base = {"c": [round(float(c0[0]), 3), round(float(c0[1]), 3)], "points": int(len(idx))}
        if len(ring) < prm["ring_min_pts"]:
            rec["refused"].append(dict(base, why="no roof ring"))
            continue
        o = float(np.median(r[ring]))
        if abs(o) > prm["offset_max_m"]:
            rec["refused"].append(dict(base, why="drawn roof off the lidar roof", offset=round(o, 2)))
            continue
        sh = None if single is None else float(single[idx].mean())
        if sh is not None and sh < prm["single_min"]:
            rec["refused"].append(dict(base, why="multi-return (tree or wire)", single=round(sh, 2)))
            continue
        rise = float(np.percentile(r[idx], 95)) - o
        if rise < prm["rise_min_m"]:
            rec["refused"].append(dict(base, why="below rise_min above the local roof", rise=round(rise, 2)))
            continue
        c, ax, (a, bb) = _rect(xyz[idx, :2], spacing / 2)
        a, bb = max(a, MIN_SIDE_M), max(bb, MIN_SIDE_M)
        slope, down = _slope(b, c)
        kind = classify(a * bb, a, rise, slope, prm)
        o_rec = dict(base, c=[round(float(c[0]), 3), round(float(c[1]), 3)],
                     axis=[round(float(ax[0]), 5), round(float(ax[1]), 5)], size=[round(a, 3), round(bb, 3)],
                     rise=round(rise, 3), z_top=round(float(np.percentile(xyz[idx, 2], 95)), 3), offset=round(o, 3),
                     slope_deg=round(slope, 1), down=[round(float(down[0]), 5), round(float(down[1]), 5)],
                     single=None if sh is None else round(sh, 2))
        if kind is None:
            rec["refused"].append(dict(o_rec, why="massing or unclassified (size/rise outside element bounds)"))
        else:
            rec["objects"].append(dict(o_rec, kind=kind))
    # parapets, per outline edge
    for a, bq, u, n, L in _edges(fp, prm["par_min_edge_m"]):
        if 1.0 - _shared_share(a, u, L, others, prm["party_m"]) < 0.5:
            continue                                          # a party wall: the neighbour's roof meets it
        flat = [_slope(b, a + u * t + n * 1.0)[0] for t in np.linspace(0.25 * L, 0.75 * L, 3)]
        if max(flat) > prm["par_flat_deg"]:
            continue
        d = xyz[:, :2] - a
        t, s = d @ u, d @ n
        on = ok & (t >= 0) & (t <= L)
        band = on & (s >= 0) & (s <= prm["par_band_m"])
        inner = on & (s > prm["par_band_m"]) & (s <= prm["par_inner_m"])
        if inner.sum() < prm["par_inner_min_pts"]:
            continue
        oe = float(np.median(r[inner]))
        if abs(oe) > prm["par_offset_max_m"]:
            continue
        rr = r - oe
        rising = band & (rr >= prm["par_lo_m"]) & (rr <= prm["par_hi_m"])
        if not rising.any():
            continue
        st = np.arange(0.5, L, 1.0)
        tr = np.sort(t[rising])
        lo = np.searchsorted(tr, st - 1.0, "left")
        hi = np.searchsorted(tr, st + 1.0, "right")
        cov_e = float((hi > lo).mean()) if len(st) else 0.0
        if cov_e >= prm["par_cov"]:
            rec["parapets"].append({"a": [round(float(a[0]), 3), round(float(a[1]), 3)],
                                    "b": [round(float(bq[0]), 3), round(float(bq[1]), 3)],
                                    "rise": round(float(np.median(rr[rising])), 3), "coverage": round(cov_e, 2),
                                    "offset": round(oe, 3)})
    return rec


def measure(rel, cloud, prm=P, subset="all", shapes=None, log=print):
    """-> o3e-roof-observations@1 document. `rel` is the (shaped) release the build draws; `cloud` has its building
    points selected already (class 6 default, or Cloud.select_building)."""
    import shapely
    from . import lidar_shapes as LS
    blds = drawn_buildings(rel)
    keys = sorted(blds)
    fps = {k: _footprint(blds[k], prm["simplify_m"]) for k in keys}
    tree = shapely.STRtree([fps[k] for k in keys])
    nr = cloud.extra.get("nr")
    out = {}
    for i, fid in enumerate(keys):
        fp = fps[fid]
        idx = cloud.in_poly(blds[fid].footprint, LS.CLS_BUILDING)
        if subset != "all":
            idx = idx[cloud.half_index[idx] == (0 if subset == "even" else 1)]
        oth = _others(fps, fid, tree, keys)
        if oth is not None and len(idx):
            idx = idx[~shapely.contains_xy(oth, cloud.xyz[idx, 0], cloud.xyz[idx, 1])]
        single = None if nr is None else (np.asarray(nr)[idx] == 1)
        out[fid] = measure_building(blds[fid], fp, oth, cloud.xyz[idx], single, prm)
        if i % 200 == 0:
            log(f"roof measure {i}/{len(keys)}")
    n_obj = {}
    for r in out.values():
        for o in r["objects"]:
            n_obj[o["kind"]] = n_obj.get(o["kind"], 0) + 1
    summary = {"buildings": len(out), "observable": sum(r["observable"] for r in out.values()),
               "objects": dict(sorted(n_obj.items())), "parapet_edges": sum(len(r["parapets"]) for r in out.values()),
               "refused": {}}
    for r in out.values():
        for x in r["refused"]:
            summary["refused"][x["why"]] = summary["refused"].get(x["why"], 0) + 1
    return {"kind": KIND, "version": VERSION, "frame": rel.frame_digest, "release": rel.dir.name, "shapes": shapes,
            "subset": subset, "params": prm, "selection": cloud.selection or {"rule": "ASPRS class 6"},
            "labels": {"objects": "OBSERVED (lidar returns above the drawn roof)", "size": "ESTIMATE (padded hull)"},
            "summary": summary, "buildings": out}


def load_observations(path, rel, blds, shapes_sha256=None):
    """Fail closed: kind, frame, release, shapes sha and every roof digest must match what this build draws (R2)."""
    raw = Path(path).read_bytes()
    doc = json.loads(raw)
    if not isinstance(doc, dict) or doc.get("kind") != KIND:
        raise RoofError(f"{path}: kind is not {KIND}")
    if doc.get("frame") != rel.frame_digest or doc.get("release") != rel.dir.name:
        raise RoofError(f"{path}: measured on another release or frame")
    sh = (doc.get("shapes") or {}).get("sha256") if isinstance(doc.get("shapes"), dict) else None
    if sh != shapes_sha256:
        raise RoofError(f"{path}: measured against shapes {sh} but the build draws {shapes_sha256}")
    bad = []
    for fid, r in sorted(doc.get("buildings", {}).items()):
        if fid not in blds:
            bad.append(f"{fid} not drawn")
        elif r.get("roof_sha256") != roof_digest(blds[fid]):
            bad.append(f"{fid} roof digest differs")
    if bad:
        raise RoofError(f"{path}: stale roof observations: {bad[:5]} ({len(bad)} buildings)")
    return doc, hashlib.sha256(raw).hexdigest()


# ======================================================================================================================
# geometry
# ======================================================================================================================
def box(c, ax, size, z0, z1):
    """Oriented box without a bottom: -> P (8, 3), T (10, 3), outward winding."""
    ax = np.asarray(ax, np.float64)
    pe = np.array([-ax[1], ax[0]])
    a, b = size[0] / 2, size[1] / 2
    xy = [c - ax * a - pe * b, c + ax * a - pe * b, c + ax * a + pe * b, c - ax * a + pe * b]
    P = np.array([[p[0], p[1], z0] for p in xy] + [[p[0], p[1], z1] for p in xy], np.float64)
    T = np.array([[4, 5, 6], [4, 6, 7],                     # top
                  [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]], np.int64)
    return P, T


def prism(a, b, n_in, depth, z0, rise):
    """Triangular prism (pediment): base a-b at z0, apex at the middle, depth inward along n_in. No bottom."""
    a, b, n_in = np.asarray(a, float), np.asarray(b, float), np.asarray(n_in, float)
    m = (a + b) / 2
    f = [[a[0], a[1], z0], [b[0], b[1], z0], [m[0], m[1], z0 + rise]]
    k = [[p[0] + n_in[0] * depth, p[1] + n_in[1] * depth, p[2]] for p in f]
    P = np.array(f + k, np.float64)
    T = np.array([[0, 1, 2], [3, 5, 4], [1, 4, 5], [1, 5, 2], [0, 2, 5], [0, 5, 3]], np.int64)
    # outward winding: front faces away from n_in
    fn = np.cross(P[1] - P[0], P[2] - P[0])
    if fn[0] * n_in[0] + fn[1] * n_in[1] > 0:
        T = T[:, ::-1]
    return P, T


def dormer(c, down, width, depth, z0, z_top, cap):
    """Box along the downslope direction with a gabled cap (ridge along `down`). z_top includes the cap."""
    down = np.asarray(down, float)
    P, T = box(c, down, (depth, width), z0, z_top - cap)
    pe = np.array([-down[1], down[0]])
    h = depth / 2
    r0 = np.array([*(c - down * h), z_top])
    r1 = np.array([*(c + down * h), z_top])
    Q = np.vstack([P, r0, r1])                     # 8 = ridge back, 9 = ridge front
    # top of the box (4..7) is replaced by the cap: two roof planes and two gable ends
    T = np.vstack([T[2:], [[4, 5, 9], [4, 9, 8], [6, 7, 8], [6, 8, 9], [5, 6, 9], [7, 4, 8]]])
    return Q, T


def _orient_up(P, T):
    """Flip triangles whose normal points into the element (centroid test), so faces are outward."""
    c = P.mean(axis=0)
    tri = P[T]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    inward = np.einsum("ij,ij->i", n, tri.mean(axis=1) - c) < 0
    T = T.copy()
    T[inward] = T[inward][:, ::-1]
    return T


# ======================================================================================================================
# builder
# ======================================================================================================================
def _year(info):
    y = info.get("year")
    return y if isinstance(y, (int, float)) else None


def building_info(fid, b, feat, layout):
    """Class, year, use for priors: the facade layout record when facades ran (read only), else the release."""
    from . import facade as FA
    attrs = dict(feat.get("attributes", [])) if feat else {}
    year = None
    if layout and isinstance(layout.get("observed", {}).get("construction_year"), dict):
        year = layout["observed"]["construction_year"].get("value")
    if year is None:
        for k in getattr(FA, "YEAR_KEYS", ("construction_year",)):
            v = attrs.get(k)
            try:
                year = int(str(v)[:4]) if v is not None else None
            except ValueError:
                year = None
            if year:
                break
    usage = str(attrs.get("usage", "") or "")
    ob = attrs.get("osm_building") or attrs.get("building")
    if layout and isinstance(layout.get("scale"), dict):
        cls, why = layout["scale"]["class"], "facade layout scale class (GEN-1)"
    else:
        fam = "masonry_old" if (year is not None and year < 1940) else "other"
        cls, why = FA.scale_class(float(b.area), fam, None, usage, ob)
    nonres = any(w in (usage + " " + str(ob or "")).lower() for w in NONRES_WORDS)
    return {"class": cls, "class_why": why, "year": year, "nonres": nonres,
            "wall_material": (layout or {}).get("wall_material")}


def _coping(wall_material):
    w = str(wall_material or "")
    if w.startswith("brick"):
        return "o3e_v_roof_stone"
    if w.startswith(("render", "painted", "stucco")):
        return "o3e_v_roof_render"
    return "o3e_v_roof_stone"


class RoofElements:
    """The one build hook (R1). `obs_path` None -> priors only (stated in the report)."""

    def __init__(self, rel, obs_path, features, layouts=None, shapes_sha256=None, log=print, prm=P, prior=PRIOR,
                 skip=()):
        import shapely
        self.rel, self.log, self.prm, self.prior = rel, log, prm, prior
        self.skip = frozenset(skip)         # PAV-1: buildings another owner draws whole (pavilions); none by default
        self.blds = drawn_buildings(rel)
        self.keys = sorted(self.blds)
        self.fps = {k: _footprint(self.blds[k], prm["simplify_m"]) for k in self.keys}
        self.tree = shapely.STRtree([self.fps[k] for k in self.keys])
        self.feats = {f["feature_id"]: f for f in features if f["class"] == "building"}
        self.layouts = layouts or {}
        self.obs, self.obs_sha = (None, None)
        if obs_path is not None:
            self.obs, self.obs_sha = load_observations(obs_path, rel, self.blds, shapes_sha256)
        self.parts = {m: [] for m in MATERIALS}
        self.elements, self.refused = [], {}
        self.tris = 0

    # -- placement ------------------------------------------------------------------------------------------------------
    def _accept(self, fid, others, poly, kind):
        """R4: inside the own footprint (shrunk INSET_M), outside every other footprint."""
        ok = self.fps[fid].buffer(-INSET_M + 1e-4).contains(poly) and \
            (others is None or poly.intersection(others).area < 1e-4)
        if not ok:
            self.refused[f"{kind}: outside its own roof"] = self.refused.get(f"{kind}: outside its own roof", 0) + 1
        return ok

    def _base(self, b, xy):
        z = b.surface(np.asarray(xy, float).reshape(-1, 2))
        z = z[np.isfinite(z)]
        return (float(z.min()) - EMBED_M, float(z.max())) if len(z) else (None, None)

    def _add(self, mat, P, T, fid, kind, label, c, top):
        self.parts[mat].append((P, T))
        self.tris += len(T)
        self.elements.append({"feature_id": fid, "kind": kind, "label": label,
                              "c": [round(float(c[0]), 3), round(float(c[1]), 3)], "z_top": round(float(top), 3)})

    def _box_elem(self, fid, b, others, kind, mat, c, ax, size, top, label):
        import shapely
        ax = np.asarray(ax, float)
        pe = np.array([-ax[1], ax[0]])
        q = [c + ax * sx * size[0] / 2 + pe * sy * size[1] / 2 for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        poly = shapely.Polygon(q)
        if not self._accept(fid, others, poly, kind):
            return False
        z0, zmax = self._base(b, q + [c])
        if z0 is None or top <= zmax + 0.05:
            self.refused[f"{kind}: no height above the drawn roof"] = \
                self.refused.get(f"{kind}: no height above the drawn roof", 0) + 1
            return False
        P, T = box(np.asarray(c, float), ax, size, z0, top)
        self._add(mat, P, T, fid, kind, label, c, top)
        return True

    def _parapet(self, fid, b, others, a, bq, rise, mat, label):
        import shapely
        a, bq = np.asarray(a, float), np.asarray(bq, float)
        e = bq - a
        L = float(np.hypot(*e))
        u = e / L
        n = np.array([-u[1], u[0]])
        fp = self.fps[fid]
        if not fp.contains(_pt((a + bq) / 2 + n * 0.05)):
            n = -n
        a2, b2 = a + u * INSET_M * 2, bq - u * INSET_M * 2     # keep clear of the corner neighbours
        c = (a2 + b2) / 2 + n * (INSET_M + PARAPET_T_M / 2 + 1e-3)
        size = (float(np.hypot(*(b2 - a2))), PARAPET_T_M)
        q = [c + u * sx * size[0] / 2 + n * sy * size[1] / 2 for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        poly = shapely.Polygon(q)
        if not self._accept(fid, others, poly, "parapet"):
            return False
        st = [a2 + (b2 - a2) * f + n * 0.1 for f in np.linspace(0, 1, max(3, int(L) + 1))]
        z = b.surface(np.array(st))
        z = z[np.isfinite(z)]
        if not len(z):
            return False
        z0, top = float(z.min()) - EMBED_M, float(np.median(z)) + rise
        P, T = box(c, u, size, z0, top)
        self._add(mat, P, T, fid, "parapet", label, c, top)
        return True

    def _front(self, fid):
        """Merged collinear facade walls carrying a door or a GEN-4 portal (layout record, read only): -> (a, b, n_in) or None."""
        lay = self.layouts.get(fid)
        if not lay:
            return None
        groups = []
        for w in lay.get("walls", []):
            if not any(isinstance(e, dict) and e.get("type") in ("door", "portal")      # portal: GEN-4 entrance
                       for e in w.get("elements", [])):
                continue
            n, d, (u0, u1) = np.asarray(w["plane"]["n"], float), float(w["plane"]["d"]), w["u"]
            for g in groups:
                if float(np.dot(g["n"], n)) > 0.995 and abs(g["d"] - d) < 1.5:
                    g["u"] = [min(g["u"][0], u0), max(g["u"][1], u1)]
                    break
            else:
                groups.append({"n": n, "d": d, "u": [u0, u1]})
        if not groups:
            return None
        g = max(groups, key=lambda g: (g["u"][1] - g["u"][0], g["d"]))
        n = g["n"]
        t = np.array([-n[1], n[0]])                 # the layout's u axis: u = t . xy (checked against the footprint)
        p0 = n * g["d"]
        a, bq = p0 + t * g["u"][0], p0 + t * g["u"][1]
        fp = self.fps[fid]
        if fp.distance(_pt((a + bq) / 2)) > 1.0:
            t = -t
            a, bq = p0 + t * g["u"][0], p0 + t * g["u"][1]
            if fp.distance(_pt((a + bq) / 2)) > 1.0:
                return None
        mid = (a + bq) / 2                          # inward = the side where the roof is (the line may lie outside)
        n_in = -n if fp.distance(_pt(mid - n * 2.0)) <= fp.distance(_pt(mid + n * 2.0)) else n
        return a, bq, n_in

    # -- per building ---------------------------------------------------------------------------------------------------
    def _observed(self, fid, b, others, r):
        lab = "OBSERVED (lidar bump above the drawn roof; size ESTIMATE)"
        n = 0
        for o in r["objects"]:
            c, ax, size, top = np.asarray(o["c"], float), np.asarray(o["axis"], float), o["size"], None
            zs = b.surface(c[None, :])
            if not np.isfinite(zs[0]):
                continue
            top = float(o["z_top"]) - o["offset"]       # the observed top, moved with the drawn roof's local offset
            if o["kind"] == "chimney":
                n += self._box_elem(fid, b, others, "chimney", "o3e_v_roof_brick", c, ax, size, top, lab)
            elif o["kind"] == "plant_box":
                n += self._box_elem(fid, b, others, "plant_box", "o3e_v_roof_metal", c, ax, size, top, lab)
            elif o["kind"] == "dormer":
                n += self._dormer(fid, b, others, c, np.asarray(o["down"], float), size, top, lab)
        for p in r["parapets"]:
            n += self._parapet(fid, b, others, p["a"], p["b"], p["rise"],
                               _coping(self.info[fid]["wall_material"]), "OBSERVED (lidar outline band)")
        return n

    def _dormer(self, fid, b, others, c, down, size, top, label):
        import shapely
        if not np.any(down):
            return self._box_elem(fid, b, others, "dormer", "o3e_v_roof_slate", c, (1.0, 0.0), size, top, label)
        width, depth = min(size), max(size)
        pe = np.array([-down[1], down[0]])
        q = [c + down * sx * depth / 2 + pe * sy * width / 2 for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        if not self._accept(fid, others, shapely.Polygon(q), "dormer"):
            return False
        z0, zmax = self._base(b, q + [c])
        front = self._base(b, [c + down * depth / 2])[1]
        if z0 is None or front is None or top <= front + 0.3:
            self.refused["dormer: no height above the drawn roof"] = \
                self.refused.get("dormer: no height above the drawn roof", 0) + 1
            return False
        cap = min(0.35 * width, max(top - front - 0.3, 0.05))
        P, T = dormer(c, down, width, depth, z0, top, cap)
        self._add("o3e_v_roof_slate", P, _orient_up(P, T), fid, "dormer", label, c, top)
        return True

    def _priors(self, fid, b, others):
        """INFERRED elements (R3: only where the lidar cannot see the roof, or without an observation file)."""
        info, pr = self.info[fid], self.prior
        lab = "INFERRED (prior by era, class and use; DESIGN_ROOF1.md 3.2)"
        fp = self.fps[fid]
        area = float(fp.area)
        y = _year(info)
        flat_c = _slope(b, np.asarray(fp.representative_point().coords[0]))[0] < self.prm["par_flat_deg"]
        if info["class"] == "domestic" and (y is None or y < pr["chimney_year"]) and area <= pr["chimney_max_m2"]:
            edges = [(_shared_share(a, u, L, others, self.prm["party_m"]), a, bq, u, nn, L)
                     for a, bq, u, nn, L in _edges(fp, 1.5)]
            shared = [e for e in edges if e[0] >= 0.5]
            if shared:
                _, a, bq, u, nn, L = max(shared, key=lambda e: (e[5], tuple(e[1])))
                sz = pr["chimney_size"]
                c = (a + bq) / 2 + nn * (INSET_M + sz[1] / 2 + 0.4)
            else:
                from shapely.ops import polylabel
                c, u, sz = np.asarray(polylabel(fp if fp.geom_type == "Polygon" else
                                                max(fp.geoms, key=lambda g: g.area), 0.1).coords[0]), \
                    np.array([1.0, 0.0]), pr["chimney_size"]
            zs = b.surface(np.asarray(c)[None, :])
            if np.isfinite(zs[0]):
                self._box_elem(fid, b, others, "chimney", "o3e_v_roof_brick", np.asarray(c), u, sz,
                               float(zs[0]) + pr["chimney_rise_m"], lab)
        if (info["class"] == "commercial" or info["nonres"]) and area >= pr["plant_min_m2"] and flat_c:
            k = int(min(pr["plant_max"], max(1, area // pr["plant_per_m2"])))
            inner = fp.buffer(-pr["plant_inset_m"])
            if not inner.is_empty:
                import shapely
                rr = shapely.minimum_rotated_rectangle(inner)
                cc = np.asarray(rr.exterior.coords)[:4, :2]
                e1, e2 = cc[1] - cc[0], cc[2] - cc[1]
                ax = e1 if np.hypot(*e1) >= np.hypot(*e2) else e2
                L = float(np.hypot(*ax))
                ax = ax / L
                if ax[0] < 0 or (ax[0] == 0 and ax[1] < 0):
                    ax = -ax
                m = cc.mean(axis=0)
                for i in range(k):
                    c = m + ax * L * ((i + 0.5) / k - 0.5)
                    zs = b.surface(c[None, :])
                    if np.isfinite(zs[0]) and inner.contains(_pt(c)):
                        self._box_elem(fid, b, others, "plant_box", "o3e_v_roof_metal", c, ax, pr["plant_size"],
                                       float(zs[0]) + pr["plant_rise_m"], lab)
        if info["class"] == "domestic" and y is not None and y < pr["dormer_year"]:
            self._prior_dormers(fid, b, others, lab)
        if info["class"] in ("civic", "commercial") and flat_c:
            for a, bq, u, nn, L in _edges(fp, self.prm["par_min_edge_m"]):
                if 1.0 - _shared_share(a, u, L, others, self.prm["party_m"]) >= 0.5 and \
                        _slope(b, (a + bq) / 2 + nn * 1.0)[0] <= self.prm["par_flat_deg"]:
                    self._parapet(fid, b, others, a, bq, pr["parapet_rise_m"], _coping(info["wall_material"]), lab)

    def _prior_dormers(self, fid, b, others, lab):
        from . import mesh as M
        pr = self.prior
        fn, ar = M.face_normals(b.P, b.T)
        up = fn[:, 2] > 0.05
        sl = np.degrees(np.arccos(np.clip(fn[:, 2], -1, 1)))
        sel = np.nonzero(up & (sl >= pr["dormer_min_deg"]) & (ar > 1e-6))[0]
        if not len(sel):
            return
        key = np.round(fn[sel, :2] * 20).astype(np.int64)          # planes grouped by normal (about 3 deg)
        for kk in sorted(set(map(tuple, key))):
            grp = sel[np.all(key == kk, axis=1)]
            if ar[grp].sum() < 8.0:
                continue
            d = -fn[grp[0], :2]
            d = d / np.hypot(*d)
            pe = np.array([-d[1], d[0]])
            V = b.P[b.T[grp]].reshape(-1, 3)
            along, across = V[:, :2] @ d, V[:, :2] @ pe
            L = float(across.max() - across.min())
            n = int(L // pr["dormer_every_m"])
            for i in range(n):
                s_ac = across.min() + L * (i + 0.5) / n
                s_dn = along.max() - 0.35 * (along.max() - along.min())
                c = d * s_dn + pe * s_ac
                zs = b.surface(c[None, :])
                if not np.isfinite(zs[0]):
                    continue
                front = b.surface((c + d * pr["dormer_depth_m"] / 2)[None, :])
                top = float(front[0] if np.isfinite(front[0]) else zs[0]) + pr["dormer_h_m"]
                self._dormer(fid, b, others, c, d, (pr["dormer_depth_m"], pr["dormer_w_m"]), top, lab)

    def _pediment(self, fid, b, others):
        info, pr = self.info[fid], self.prior
        y = _year(info)
        if info["class"] != "civic" or (y is not None and y >= pr["pediment_year"]):
            return
        fr = self._front(fid)
        if fr is None:
            self.refused["pediment: no front wall in the facade layout"] = \
                self.refused.get("pediment: no front wall in the facade layout", 0) + 1
            return
        a, bq, n_in = fr
        L = float(np.hypot(*(bq - a)))
        if L < pr["pediment_min_front_m"]:
            return
        import shapely
        m, u = (a + bq) / 2, (bq - a) / L
        w, dp = L / 3, pr["pediment_depth_m"]
        # the merged front line can lie on a projecting pavilion's face: set the pediment back, 0.1 m at a time (up
        # to PEDIMENT_SETBACK_M), to the first wall face whose centre third is wholly roof (R4 decides, as always)
        inner = self.fps[fid].buffer(-INSET_M + 1e-4)
        for k in range(int(PEDIMENT_SETBACK_M / 0.1) + 1):
            off = INSET_M + 0.1 * k
            pa, pb = m - u * w / 2 + n_in * off, m + u * w / 2 + n_in * off
            poly = shapely.Polygon([pa, pb, pb + n_in * dp, pa + n_in * dp])
            if inner.contains(poly):
                break
        if not self._accept(fid, others, poly, "pediment"):
            return
        st = [pa + (pb - pa) * f + n_in * 0.3 for f in np.linspace(0, 1, 7)]
        z = b.surface(np.array(st))
        if not np.all(np.isfinite(z)) or _slope(b, (pa + pb) / 2 + n_in * 1.0)[0] > self.prm["par_flat_deg"]:
            return
        rise = math.tan(math.radians(pr["pediment_deg"])) * w / 2
        z0 = float(z.min())
        P, T = prism(pa, pb, n_in, pr["pediment_depth_m"], z0 - EMBED_M, rise + EMBED_M)
        self._add(_coping(info["wall_material"]), P, T, fid, "pediment",
                  "INFERRED (civic front prior; DESIGN_ROOF1.md 3.2)", m, z0 + rise)

    # -- run ------------------------------------------------------------------------------------------------------------
    def build(self):
        self.info = {fid: building_info(fid, self.blds[fid], self.feats.get(fid), self.layouts.get(fid))
                     for fid in self.keys}
        src = {"observed": 0, "prior": 0, "none": 0}
        for fid in self.keys:
            if fid in self.skip:
                continue
            b = self.blds[fid]
            others = _others(self.fps, fid, self.tree, self.keys)
            r = (self.obs or {}).get("buildings", {}).get(fid) if self.obs else None
            if r is not None and r.get("observable"):
                self._observed(fid, b, others, r)
                src["observed"] += 1
            else:
                self._priors(fid, b, others)
                src["prior"] += 1
            self._pediment(fid, b, others)
        counts = {}
        for e in self.elements:
            k = (e["kind"], e["label"].split(" ")[0])
            counts[f"{k[0]} {k[1]}"] = counts.get(f"{k[0]} {k[1]}", 0) + 1
        self.report = {"style": STYLE_VERSION, "observations": None if self.obs is None else
                       {"sha256": self.obs_sha, "subset": self.obs.get("subset"), "summary": self.obs.get("summary")},
                       "buildings": len(self.keys), "buildings_by_source": src,
                       "elements": dict(sorted(counts.items())), "refused": dict(sorted(self.refused.items())),
                       "triangles": self.tris, "collision": "none (visual only; DESIGN_ROOF1.md R5)",
                       "list": self.elements}
        if self.skip:
            self.report["skipped_other_owner"] = len(self.skip)
        if self.obs is None:
            self.report["note"] = "no observation file: INFERRED priors only"
        self.log(f"roof elements: {self.report['elements']} tris {self.tris} refused {self.report['refused']}")
        return self.report

    def arrays(self):
        """-> [(material, P, T)] merged per material (sorted)."""
        out = []
        for m in sorted(self.parts):
            if not self.parts[m]:
                continue
            o = np.cumsum([0] + [len(p) for p, _ in self.parts[m]])[:-1]
            out.append((m, np.concatenate([p for p, _ in self.parts[m]]),
                        np.concatenate([t + oo for (_, t), oo in zip(self.parts[m], o)])))
        return out

    @staticmethod
    def material_info(name):
        colour, rough, metal = MATERIALS[name]
        return {"colour": list(colour), "roughness": rough, "metallic": metal, "set": None, "wanted_set": None,
                "repeat": (1.0, 1.0), "o3e_id": "procedural.roof_element", "emissive": False, "double_sided": False}


# ======================================================================================================================
# CLI (producer)
# ======================================================================================================================
def main(argv=None):
    import argparse
    from . import lidar_shapes as LS
    from .release import Release
    ap = argparse.ArgumentParser(description="ROOF-1 roof observations (DESIGN_ROOF1.md 3.1)")
    ap.add_argument("cmd", choices=("measure",))
    ap.add_argument("--release", required=True)
    ap.add_argument("--points", required=True, help="lidar_shapes frame npz in the release frame")
    ap.add_argument("--building-shapes", default=None)
    ap.add_argument("--building-shapes-sha256", default=None)
    ap.add_argument("--require-bound-shapes", action="store_true",
                    help="ACC-8: refuse every legacy shapes version (@1-@3); the per-building observation binding is always on")
    ap.add_argument("--building-classes", default=None, metavar="C[,C...]",
                    help="clouds without class 6: the LIDAR-1 rule (classes, last-or-only return, 2 m above ground)")
    ap.add_argument("--subset", choices=("all", "even", "odd"), default="all")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    if a.building_shapes and not a.building_shapes_sha256:
        ap.error("--building-shapes needs --building-shapes-sha256")
    rel = LS.apply(Release(a.release), a.building_shapes, a.building_shapes_sha256, a.require_bound_shapes)
    cloud = LS.Cloud.load(a.points, rel.frame_digest)
    if a.building_classes:
        prm = dict(LS.P_PLANES, building_classes=tuple(int(c) for c in a.building_classes.split(",")))
        print(json.dumps({"building_points": cloud.select_building(prm)}))
    shapes = {"file": Path(a.building_shapes).name, "sha256": a.building_shapes_sha256} if a.building_shapes else None
    doc = measure(rel, cloud, P, a.subset, shapes)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(doc, sort_keys=True, separators=(",", ":")) + "\n").encode()
    tmp = out.with_suffix(".tmp")
    tmp.write_bytes(raw)
    tmp.replace(out)
    Path(str(out) + ".sha256").write_text(hashlib.sha256(raw).hexdigest() + "\n")
    print(json.dumps({"summary": doc["summary"], "sha256": hashlib.sha256(raw).hexdigest()}))


if __name__ == "__main__":
    import sys
    sys.path[:0] = [str(Path(__file__).resolve().parents[3]), str(Path(__file__).resolve().parents[1])]
    from beamng import roof_elements as _m
    _m.main()
