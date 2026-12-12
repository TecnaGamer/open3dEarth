"""PAV-1 (DESIGN_PAV1.md): the ONE owner of pavilion-class buildings: small, free-standing, rectangular buildings whose
lidar roof is a hip or pyramid. Two parts:

- producer (`measure`, offline like roof_elements.measure): a hip/pyramid roof model fitted to the lidar building
  points around each candidate -> o3e-pavilion-observations@1 (roof form OBSERVED; registration offset recorded);
- builder (`Pavilions`, the one hook in build.py behind --pavilion-order): the class rule, and ALL visual geometry of
  those buildings (plinth, cream brick base, white trim and posts, transom band, shutters, fascia, soffit, curved
  brackets, standing-seam hip roof, louvred cupola). facade.py and roof_elements.py are told to skip them. Visual only:
  the released collision stays.

The release footprint is the authority for where the walls stand; the lidar gives the roof FORM (eave and apex heights,
pitch, overhang, cupola position relative to the roof centre). No random draws; sorted iteration; rounded outputs.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np

if __package__:
    from . import roof_elements as RE
else:                                      # run as a script (CLI): the same package path as __main__ below
    import sys as _sys
    _sys.path[:0] = [str(Path(__file__).resolve().parents[3]), str(Path(__file__).resolve().parents[1])]
    from beamng import roof_elements as RE

KIND = "o3e-pavilion-observations@1"
FACTS_KIND = "o3e-pavilion-facts@1"
VERSION = "pavilion@1"
STYLE_VERSION = "o3e-pavilion@1"

P = {   # fixed before results (DESIGN_PAV1.md 3.1; ESTIMATES)
    "max_m2": 150.0, "min_fill": 0.92, "free_m": 1.5, "search_m": 3.0, "simplify_m": 0.05,
    "min_pts": 40, "facet_min_pts": 6, "slope_lo_deg": 10.0, "slope_hi_deg": 45.0, "aspect_tol_deg": 30.0,
    "rms_max_m": 0.25, "plan_lo_m": -0.5, "plan_hi_m": 4.0, "offset_max_m": 3.0, "resid_m": 0.35, "passes": 3,
    "pyramid_ridge_m": 0.5, "cupola_rise_m": 0.5, "cupola_cell_m": 0.75, "cupola_min_pts": 4, "cupola_ridge_m": 1.0,
    "cupola_single": 0.5, "eave_band_m": 1.0,
    "ground_tol_m": 1.0, "max_eave_m": 6.0, "wall_line_min_m": 0.3,     # A2/A3 (section 6, before any build)
}
RESIDENTIAL = ("house", "detached", "residential", "apartments", "terrace", "semidetached_house", "garage", "garages",
               "shed", "hut", "cabin", "bungalow", "carport", "farm", "dormitory")
G = {   # builder sizes (DESIGN_PAV1.md 3.2; ESTIMATES)
    "plinth_h": 0.35, "plinth_out": 0.05, "base_top": 1.0, "base_out": 0.03, "ledge_h": 0.06, "ledge_out": 0.18,
    "fascia_h": 0.28, "frieze_h": 0.30, "frieze_out": 0.04, "transom_h": 0.65, "rail_h": 0.10, "rail_out": 0.05,
    "bay_m": 2.6, "post_w": 0.30, "post_out": 0.07, "bracket_drop": 0.90, "bracket_t": 0.10, "bracket_min_o": 0.45,
    "overhang_lo": 0.3, "overhang_hi": 1.5, "seam_m": 0.45, "seam_h": 0.04, "seam_w": 0.03,
    "cupola_lo": 1.0, "cupola_hi": 2.2, "embed": 0.15,
    "overhang_prior": 0.8, "wall_min_half": 1.5,                     # A2 (section 6, before any build)
}
MATERIALS = {   # flat colours (linear RGB), roughness, metallic
    "o3e_v_pav_white": ((0.78, 0.77, 0.72), 0.7, 0.0),
    "o3e_v_pav_shutter": ((0.66, 0.66, 0.62), 0.75, 0.0),
    "o3e_v_pav_brick_cream": ((0.62, 0.52, 0.32), 0.9, 0.0),
    "o3e_v_pav_stone_dark": ((0.10, 0.10, 0.10), 0.8, 0.0),
    "o3e_v_pav_metal_roof": ((0.13, 0.14, 0.15), 0.45, 0.6),
    "o3e_v_pav_glass": ((0.04, 0.05, 0.06), 0.1, 0.0),
    "o3e_v_pav_louvre": ((0.05, 0.05, 0.05), 0.8, 0.0),
}
ELEMENT_VALUES = {"roof": ("standing_seam_metal",), "trim": ("white",), "base": ("cream_brick", "none"),
                  "plinth": ("dark_stone", "none"), "transom": (True, False), "shutters": (True, False),
                  "brackets": (True, False), "cupola": (True, False)}
PRIOR = {"roof": "standing_seam_metal", "trim": "white", "base": "cream_brick", "plinth": "dark_stone",
         "transom": True, "shutters": True, "brackets": True, "cupola": True}


class PavilionError(ValueError):
    pass


# ======================================================================================================================
# shared geometry of a footprint
# ======================================================================================================================
def rect_frame(fp):
    """Minimum rotated rectangle of a footprint: -> centre (2,), unit long axis (2,), half sizes (a >= b), fill."""
    import shapely
    rr = shapely.minimum_rotated_rectangle(fp)
    c = np.asarray(rr.exterior.coords)[:4, :2]
    e1, e2 = c[1] - c[0], c[2] - c[1]
    l1, l2 = float(np.hypot(*e1)), float(np.hypot(*e2))
    ax, a, b = (e1 / max(l1, 1e-9), l1 / 2, l2 / 2) if l1 >= l2 else (e2 / max(l2, 1e-9), l2 / 2, l1 / 2)
    if ax[0] < 0 or (ax[0] == 0 and ax[1] < 0):            # one sign convention (determinism)
        ax = -ax
    return c.mean(axis=0), ax, a, b, float(fp.area / max(rr.area, 1e-9))


def _to_uv(xy, c, ax):
    pe = np.array([-ax[1], ax[0]])
    d = np.asarray(xy, np.float64).reshape(-1, 2) - c
    return d @ ax, d @ pe


def _hip_m(u, v, cu, cv, A, B):
    """Distance in from the eave outline of the plan rectangle (the hip model's height / pitch)."""
    return np.minimum(A - np.abs(u - cu), B - np.abs(v - cv))


# ======================================================================================================================
# producer
# ======================================================================================================================
def fit_roof(u, v, z, single=None, prm=P):
    """Hip/pyramid model on points in the rectangle frame -> record (verdict, why, plan, heights, facets, cupola)."""
    out = {"points": int(len(z))}
    if len(z) < prm["min_pts"]:
        return dict(out, verdict="refused", why=f"{len(z)} roof points < {prm['min_pts']}")
    keep = np.ones(len(z), bool)
    for _ in range(prm["passes"] + 1):
        uq, vq = u[keep], v[keep]
        u1, u9 = np.percentile(uq, [1, 99])
        v1, v9 = np.percentile(vq, [1, 99])
        cu, cv, A, B = (u1 + u9) / 2, (v1 + v9) / 2, (u9 - u1) / 2, (v9 - v1) / 2
        m = _hip_m(u, v, cu, cv, A, B)
        sel = keep & (m >= -0.3)
        if sel.sum() < prm["min_pts"]:
            return dict(out, verdict="refused", why="too few points inside the roof plan")
        X = np.column_stack([np.ones(sel.sum()), np.maximum(m[sel], 0.0)])
        (ze, s), *_ = np.linalg.lstsq(X, z[sel], rcond=None)
        # A1 (section 6): the keep test uses the model extended past the eave (no clamp) and no plan cut, so the plan
        # can grow back to the drip edge in the next pass (the first version only ever shrank it)
        res = z - (ze + s * m)
        keep = (np.abs(res) <= prm["resid_m"]) & (m >= -1.5)
    res = z - (ze + s * np.maximum(m, 0.0))
    roof = keep & (m >= 0.0)
    out.update(plan={"cu": round(float(cu), 3), "cv": round(float(cv), 3), "A": round(float(A), 3),
                     "B": round(float(B), 3)},
               z_eave=round(float(ze), 3), slope_deg=round(math.degrees(math.atan(max(s, 0.0))), 2),
               z_apex=round(float(ze + s * min(A, B)), 3), ridge_m=round(2 * abs(A - B), 3),
               rms=round(float(np.sqrt(np.mean(res[roof] ** 2))) if roof.any() else 99.0, 3),
               roof_points=int(roof.sum()))
    # observed heights for scoring (DESIGN_PAV1.md 5 V2, V3): independent of the model's apex extrapolation
    out["z_ridge_obs"] = round(float(np.percentile(z[roof], 99)), 3) if roof.any() else None
    band = roof & (m <= prm["eave_band_m"])                 # outer band of the plan (m >= 0 by `roof`)
    out["z_eave_obs"] = round(float(np.percentile(z[band], 10)), 3) if band.sum() >= 3 else None
    # facets: nearest eave side
    du, dv = u - cu, v - cv
    on_u = (A - np.abs(du)) < (B - np.abs(dv))
    names = np.where(on_u, np.where(du > 0, "+u", "-u"), np.where(dv > 0, "+v", "-v"))
    outward = {"+u": (1.0, 0.0), "-u": (-1.0, 0.0), "+v": (0.0, 1.0), "-v": (0.0, -1.0)}
    facets, bad = [], []
    for nm in ("+u", "-u", "+v", "-v"):
        f = roof & (names == nm)
        rec = {"side": nm, "points": int(f.sum())}
        if f.sum() < prm["facet_min_pts"]:
            facets.append(rec)
            bad.append(f"facet {nm}: {int(f.sum())} points")
            continue
        X = np.column_stack([u[f], v[f], np.ones(f.sum())])
        (ga, gb, gc), *_ = np.linalg.lstsq(X, z[f], rcond=None)
        g = float(np.hypot(ga, gb))
        sl = math.degrees(math.atan(g))
        down = np.array([-ga, -gb]) / max(g, 1e-9)
        ang = math.degrees(math.acos(float(np.clip(down @ np.array(outward[nm]), -1, 1))))
        r = z[f] - X @ np.array([ga, gb, gc])
        rec.update(slope_deg=round(sl, 2), aspect_err_deg=round(ang, 1), rms=round(float(np.sqrt(np.mean(r * r))), 3))
        facets.append(rec)
        if not (prm["slope_lo_deg"] <= sl <= prm["slope_hi_deg"]):
            bad.append(f"facet {nm}: slope {sl:.1f} deg")
        elif ang > prm["aspect_tol_deg"]:
            bad.append(f"facet {nm}: faces {ang:.0f} deg off its eave")
    out["facets"] = facets
    if out["rms"] > prm["rms_max_m"]:
        bad.append(f"model rms {out['rms']} m")
    # cupola: a bump above the model on the ridge
    out["cupola"] = None
    up = (z - (ze + s * np.maximum(_hip_m(u, v, cu, cv, A, B), 0.0)) >= prm["cupola_rise_m"]) & \
        (_hip_m(u, v, cu, cv, A, B) > 0.3)
    if up.sum() >= prm["cupola_min_pts"]:
        ci = np.nonzero(up)[0]
        comps = RE._clusters(np.column_stack([u[ci], v[ci]]), prm["cupola_cell_m"])
        comps = sorted(comps, key=lambda k: (-len(k), int(ci[k].min())))
        k = comps[0]
        idx = ci[k]
        mu, mv = float(u[idx].mean()), float(v[idx].mean())
        if A >= B:                                          # ridge segment along u
            d = math.hypot(max(abs(mu - cu) - abs(A - B), 0.0), mv - cv)
        else:
            d = math.hypot(mu - cu, max(abs(mv - cv) - abs(A - B), 0.0))
        sh = None if single is None else float(np.asarray(single)[idx].mean())
        if len(idx) >= prm["cupola_min_pts"] and d <= prm["cupola_ridge_m"] and (sh is None or
                                                                                  sh >= prm["cupola_single"]):
            density = len(z) / max(4 * A * B, 1e-6)
            pad = 0.5 / math.sqrt(max(density, 1e-6))
            out["cupola"] = {"du": round(mu - float(cu), 3), "dv": round(mv - float(cv), 3),
                             "size": [round(float(np.ptp(u[idx])) + 2 * pad, 3),
                                      round(float(np.ptp(v[idx])) + 2 * pad, 3)],
                             "z_top": round(float(np.percentile(z[idx], 95)), 3), "points": int(len(idx)),
                             "ridge_dist_m": round(d, 3), "single": None if sh is None else round(sh, 2)}
    if bad:
        return dict(out, verdict="refused", why="; ".join(bad))
    return dict(out, verdict="pyramid" if out["ridge_m"] < prm["pyramid_ridge_m"] else "hip", why="")


def measure_building(b, fp, others, xyz, single, prm=P, ground_z=None):
    """One candidate building -> record. xyz: building points near it (not in other footprints); ground_z: median
    lidar ground (class 2) around it, None when there is none."""
    c, ax, a, bb, fill = rect_frame(fp)
    rec = {"roof_sha256": RE.roof_digest(b), "frame": {"c": [round(float(c[0]), 3), round(float(c[1]), 3)],
                                                      "axis": [round(float(ax[0]), 6), round(float(ax[1]), 6)],
                                                      "a": round(a, 3), "b": round(bb, 3)},
           "area_m2": round(float(fp.area), 2), "fill": round(fill, 3)}
    why = []
    if fp.area > prm["max_m2"]:
        why.append(f"footprint {fp.area:.0f} m2 > {prm['max_m2']:.0f}")
    if fill < prm["min_fill"]:
        why.append(f"not rectangular (fill {fill:.2f})")
    if others is not None and others.distance(fp) < prm["free_m"]:
        why.append(f"not free standing (another footprint within {prm['free_m']} m)")
    # A3 (section 6): a pavilion stands on the ground and has one tall storey
    rec["ground_z"] = None if ground_z is None else round(float(ground_z), 3)
    if ground_z is None:
        why.append("no lidar ground around it")
    elif abs(float(b.base) - ground_z) > prm["ground_tol_m"]:
        why.append(f"base {b.base:.1f} m not on the ground ({ground_z:.1f} m)")
    rec["candidate"] = not why
    if why:
        return dict(rec, verdict="refused", why="; ".join(why))
    u, v = _to_uv(xyz[:, :2], c, ax)
    r = fit_roof(u, v, xyz[:, 2], single, prm)
    rec.update(r)
    if r.get("plan"):
        pl = r["plan"]
        off = math.hypot(pl["cu"], pl["cv"])
        rec["registration_m"] = round(off, 3)
        rec["overhang_m"] = round(((pl["A"] - a) + (pl["B"] - bb)) / 2, 3)
        if rec["verdict"] != "refused":
            bad = []
            if ground_z is not None and float(r["z_eave"]) - ground_z > prm["max_eave_m"]:
                bad.append(f"eave {float(r['z_eave']) - ground_z:.1f} m above the ground > {prm['max_eave_m']}")
            if off > prm["offset_max_m"]:
                bad.append(f"roof plan {off:.1f} m off the footprint")
            for nm, L, F in (("long", pl["A"], a), ("short", pl["B"], bb)):
                if not (prm["plan_lo_m"] <= 2 * (L - F) <= prm["plan_hi_m"]):
                    bad.append(f"plan {nm} side {2 * L:.1f} m vs footprint {2 * F:.1f} m")
            if bad:
                rec.update(verdict="refused", why="; ".join(bad))
    return rec


def measure(rel, cloud, prm=P, shapes=None, log=print):
    """-> o3e-pavilion-observations@1. `rel` is the (shaped) release the build draws; `cloud` has its building points
    selected already (class 6 default, or Cloud.select_building)."""
    import shapely
    from . import lidar_shapes as LS
    blds = RE.drawn_buildings(rel)
    keys = sorted(blds)
    fps = {k: RE._footprint(blds[k], prm["simplify_m"]) for k in keys}
    tree = shapely.STRtree([fps[k] for k in keys])
    nr = cloud.extra.get("nr")
    bm = cloud.bmask if cloud.bmask is not None else np.isin(cloud.cls, list(LS.CLS_BUILDING))
    out = {}
    for fid in keys:
        fp = fps[fid]
        if fp.area > prm["max_m2"]:
            continue                                        # not a candidate: not recorded (file stays small)
        oth = RE._others(fps, fid, tree, keys)
        x0, y0, x1, y1 = fp.buffer(prm["search_m"]).bounds
        idx = cloud.in_bbox((x0, y0), (x1, y1))
        idx = idx[bm[idx]]
        near = fp.buffer(prm["search_m"])
        idx = idx[shapely.contains_xy(near, cloud.xyz[idx, 0], cloud.xyz[idx, 1])]
        if oth is not None and len(idx):
            idx = idx[~shapely.contains_xy(oth, cloud.xyz[idx, 0], cloud.xyz[idx, 1])]
        idx = np.sort(idx)
        single = None if nr is None else (np.asarray(nr)[idx] == 1)
        gi = cloud.in_bbox((x0, y0), (x1, y1))
        gi = gi[np.isin(cloud.cls[gi], list(LS.CLS_GROUND))]
        gi = gi[shapely.contains_xy(near, cloud.xyz[gi, 0], cloud.xyz[gi, 1]) &
                ~shapely.contains_xy(fp, cloud.xyz[gi, 0], cloud.xyz[gi, 1])]
        gz = float(np.median(cloud.xyz[np.sort(gi), 2])) if len(gi) >= 5 else None
        out[fid] = measure_building(blds[fid], fp, oth, cloud.xyz[idx], single, prm, gz)
    by = {}
    for r in out.values():
        k = r["verdict"] if r["candidate"] else "not a candidate"
        by[k] = by.get(k, 0) + 1
    summary = {"buildings_small": len(out), "by_verdict": dict(sorted(by.items())),
               "with_cupola": sum(1 for r in out.values() if r.get("cupola") and r["verdict"] != "refused")}
    log(f"pavilion measure: {summary}")
    return {"kind": KIND, "version": VERSION, "frame": rel.frame_digest, "release": rel.dir.name, "shapes": shapes,
            "params": prm, "selection": cloud.selection or {"rule": "ASPRS class 6"},
            "labels": {"roof": "OBSERVED (lidar hip/pyramid model fitted to building returns)",
                       "cupola": "OBSERVED (lidar bump on the ridge)", "sizes": "ESTIMATE (padded extents)"},
            "summary": summary, "buildings": out}


def load_observations(path, rel, blds, shapes_sha256=None):
    """Fail closed: kind, frame, release, shapes sha and every roof digest must match what this build draws."""
    raw = Path(path).read_bytes()
    doc = json.loads(raw)
    if not isinstance(doc, dict) or doc.get("kind") != KIND:
        raise PavilionError(f"{path}: kind is not {KIND}")
    if doc.get("frame") != rel.frame_digest or doc.get("release") != rel.dir.name:
        raise PavilionError(f"{path}: measured on another release or frame")
    sh = (doc.get("shapes") or {}).get("sha256") if isinstance(doc.get("shapes"), dict) else None
    if sh != shapes_sha256:
        raise PavilionError(f"{path}: measured against shapes {sh} but the build draws {shapes_sha256}")
    bad = [fid for fid, r in sorted(doc.get("buildings", {}).items())
           if fid not in blds or r.get("roof_sha256") != RE.roof_digest(blds[fid])]
    if bad:
        raise PavilionError(f"{path}: stale pavilion observations: {bad[:5]} ({len(bad)} buildings)")
    return doc, hashlib.sha256(raw).hexdigest()


def load_facts(path, rel):
    """o3e-pavilion-facts@1 -> ({feature id: {element: value}}, label per fid, sha256). Fail closed."""
    raw = Path(path).read_bytes()
    doc = json.loads(raw)
    if not isinstance(doc, dict) or doc.get("kind") != FACTS_KIND:
        raise PavilionError(f"{path}: kind is not {FACTS_KIND}")
    keys = {}
    for f in rel.features()["features"]:
        for src, key in f.get("external_keys", []) or []:
            if src == "org.osm.overpass":
                keys.setdefault(key, []).append(f["feature_id"])
    facts, labels, missing = {}, {}, 0
    for k, it in enumerate(doc.get("pavilions", [])):
        lab = it.get("label")
        if not isinstance(lab, str) or lab.split(" ")[0] not in ("OBSERVED", "PUBLISHED"):
            raise PavilionError(f"pavilions[{k}]: label must start with OBSERVED or PUBLISHED")
        if not isinstance(it.get("source"), str) or not it["source"]:
            raise PavilionError(f"pavilions[{k}]: source required")
        vals = {}
        for name, v in it.items():
            if name in ("osm", "label", "source", "note"):
                continue
            if name not in ELEMENT_VALUES or v not in ELEMENT_VALUES[name] or \
                    (isinstance(v, bool) != isinstance(ELEMENT_VALUES[name][0], bool)):
                raise PavilionError(f"pavilions[{k}]: {name}={v!r} not allowed")
            vals[name] = v
        fids = keys.get(it.get("osm"), [])
        if not isinstance(it.get("osm"), str):
            raise PavilionError(f"pavilions[{k}]: osm key required")
        if not fids:
            missing += 1
            continue
        for fid in fids:
            facts[fid], labels[fid] = vals, f"{lab}; {it['source']}"
    return facts, labels, missing, hashlib.sha256(raw).hexdigest()


# ======================================================================================================================
# builder geometry: triangle soup per material, each triangle with its own corners (flat shading, explicit normals)
# ======================================================================================================================
class Soup:
    def __init__(self):
        self.parts = {m: [] for m in MATERIALS}
        self.tris = 0

    def poly(self, mat, pts, normal=None):
        """Convex planar polygon (k,3), counter-clockwise seen from its front, fan triangulated."""
        pts = np.asarray(pts, np.float64)
        T = np.array([[0, i, i + 1] for i in range(1, len(pts) - 1)], np.int64)
        tri = pts[T]
        if normal is not None:
            n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
            flip = n @ np.asarray(normal, np.float64) < 0
            tri[flip] = tri[flip][:, ::-1]
        self.parts[mat].append(tri)
        self.tris += len(tri)

    def tri(self, mat, tri):
        tri = np.asarray(tri, np.float64).reshape(-1, 3, 3)
        self.parts[mat].append(tri)
        self.tris += len(tri)

    def arrays(self):
        out = []
        for m in sorted(self.parts):
            if not self.parts[m]:
                continue
            C = np.concatenate(self.parts[m])
            P = C.reshape(-1, 3)
            T = np.arange(len(P)).reshape(-1, 3)
            n = np.cross(C[:, 1] - C[:, 0], C[:, 2] - C[:, 0])
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
            out.append((m, P, T, np.repeat(n, 3, axis=0)))
        return out


class Frame:
    """World <-> pavilion frame: plan (u along the long axis, v across), z absolute."""

    def __init__(self, c, ax):
        self.c, self.ax = np.asarray(c, float), np.asarray(ax, float)
        self.pe = np.array([-self.ax[1], self.ax[0]])

    def w(self, u, v, z):
        p = self.c + self.ax * u + self.pe * v
        return np.array([p[0], p[1], z])


def _side(fr, a, b, k):
    """Wall side k of the rectangle (half sizes a, b): -> (origin uv at s=0, tangent uv, outward uv, length).
    Sides run counter-clockwise seen from above, outward to the right of the tangent."""
    sides = [((-a, -b), (1.0, 0.0), (0.0, -1.0), 2 * a), ((a, -b), (0.0, 1.0), (1.0, 0.0), 2 * b),
             ((a, b), (-1.0, 0.0), (0.0, 1.0), 2 * a), ((-a, b), (0.0, -1.0), (-1.0, 0.0), 2 * b)]
    o, t, n, L = sides[k]
    return np.array(o), np.array(t), np.array(n), L


def _wpt(fr, side, s, w, z):
    o, t, n, _ = side
    q = o + t * s + n * w
    return fr.w(q[0], q[1], z)


def wbox(soup, mat, fr, side, s0, s1, w0, w1, z0, z1, faces="ftlr"):
    """Box on a wall side in wall coordinates (s along, w outward, z up). faces: f front, t top, b bottom, l/r ends."""
    _, t, n, _ = side
    P = lambda s, w, z: _wpt(fr, side, s, w, z)                # noqa: E731
    N3 = lambda d: np.array([*(fr.ax * d[0] + fr.pe * d[1]), 0.0])   # noqa: E731
    if "f" in faces:
        soup.poly(mat, [P(s0, w1, z0), P(s1, w1, z0), P(s1, w1, z1), P(s0, w1, z1)], N3(n))
    if "t" in faces:
        soup.poly(mat, [P(s0, w0, z1), P(s0, w1, z1), P(s1, w1, z1), P(s1, w0, z1)], (0, 0, 1))
    if "b" in faces:
        soup.poly(mat, [P(s0, w0, z0), P(s1, w0, z0), P(s1, w1, z0), P(s0, w1, z0)], (0, 0, -1))
    if "l" in faces:
        soup.poly(mat, [P(s0, w0, z0), P(s0, w1, z0), P(s0, w1, z1), P(s0, w0, z1)], -N3(t))
    if "r" in faces:
        soup.poly(mat, [P(s1, w0, z0), P(s1, w1, z0), P(s1, w1, z1), P(s1, w0, z1)], N3(t))


def bracket(soup, mat, fr, side, s, w0, d, z_low, z_top, t):
    """Curved knee bracket in the vertical plane at s: wall foot (w0, z_low) up to the soffit, out to d, back down
    along a concave quarter-ellipse. Profile fan-triangulated from the wall-top corner (it sees the whole arc)."""
    rx, rz = d - w0 - 0.10, (z_top - 0.10) - z_low
    if rx <= 0.05 or rz <= 0.1:
        return 0
    prof = [(w0, z_top), (d, z_top), (d, z_top - 0.10)]
    for phi in np.radians([75, 60, 45, 30, 15, 0]):
        prof.append((d - rx * math.cos(phi), z_low + rz * math.sin(phi)))
    prof.append((w0, z_low))
    _, tg, n, _ = side
    tg3 = np.array([*(fr.ax * tg[0] + fr.pe * tg[1]), 0.0])
    for sgn in (-1, 1):
        pts = [_wpt(fr, side, s + sgn * t / 2, w, z) for w, z in prof]
        tri = [[pts[0], pts[i], pts[i + 1]] for i in range(1, len(pts) - 1)]
        tri = np.asarray(tri)
        nn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        flip = (nn @ (tg3 * sgn)) < 0
        tri[flip] = tri[flip][:, ::-1]
        soup.tri(mat, tri)
    for i in range(1, len(prof) - 1):                     # the free edges (not against the wall or the soffit)
        (wa, za), (wb, zb) = prof[i], prof[i + 1]
        q = [_wpt(fr, side, s - t / 2, wa, za), _wpt(fr, side, s + t / 2, wa, za),
             _wpt(fr, side, s + t / 2, wb, zb), _wpt(fr, side, s - t / 2, wb, zb)]
        mid_w, mid_z = (wa + wb) / 2, (za + zb) / 2
        # outward: away from the profile's wall-top corner
        c3 = _wpt(fr, side, s, prof[0][0], prof[0][1])
        m3 = _wpt(fr, side, s, mid_w, mid_z)
        soup.poly(mat, q, m3 - c3)
    return 1


# ======================================================================================================================
# builder
# ======================================================================================================================
def is_residential(tag) -> bool:
    return str(tag or "").lower() in RESIDENTIAL


class Pavilions:
    """The one build hook (V1). Decides the pavilion set at construction (`fids`, read by facade/roof skips)."""

    def __init__(self, rel, obs_path, features, facts=None, shapes_sha256=None, log=print, prm=P, g=G):
        self.rel, self.log, self.prm, self.g = rel, log, prm, g
        self.blds = RE.drawn_buildings(rel)
        self.fps = {k: RE._footprint(self.blds[k], prm["simplify_m"]) for k in sorted(self.blds)}
        self.feats = {f["feature_id"]: f for f in features if f["class"] == "building"}
        self.obs, self.obs_sha = load_observations(obs_path, rel, self.blds, shapes_sha256)
        self.facts, self.fact_labels, missing, self.facts_sha = ({}, {}, 0, None) if facts is None else \
            load_facts(facts, rel)
        self.report = {"style": STYLE_VERSION, "observations": {"sha256": self.obs_sha,
                                                               "summary": self.obs.get("summary")},
                       "facts": None if facts is None else {"sha256": self.facts_sha, "osm_keys_absent": missing},
                       "rule": "verdict hip|pyramid (lidar) and OSM building tag not residential; footprint <= "
                               f"{prm['max_m2']:.0f} m2, rectangular, free standing (producer)",
                       "refused": {}, "buildings": {}}
        self.fids = set()
        for fid, r in sorted(self.obs.get("buildings", {}).items()):
            if r.get("verdict") not in ("hip", "pyramid"):
                continue
            tag = dict(self.feats.get(fid, {}).get("attributes", [])).get("osm_building")
            tag = json.loads(tag) if isinstance(tag, str) and tag.startswith('"') else tag
            if is_residential(tag):
                self._refuse("residential OSM building tag")
                continue
            self.fids.add(fid)
        for fid in sorted(set(self.facts) - self.fids):
            self._refuse("fact on a building that is not a pavilion (not applied)")
        self.soup = Soup()

    def _refuse(self, why):
        self.report["refused"][why] = self.report["refused"].get(why, 0) + 1

    def _elements(self, fid, r):
        vals, src = dict(PRIOR), {k: "INFERRED (pavilion class prior)" for k in PRIOR}
        for k, v in self.facts.get(fid, {}).items():
            vals[k], src[k] = v, self.fact_labels[fid]
        if r.get("cupola") is None:
            if vals["cupola"] and src["cupola"].startswith(("OBSERVED", "PUBLISHED")):
                self._refuse("cupola fact without a lidar cupola (not drawn)")
            vals["cupola"], src["cupola"] = False, "OBSERVED (no lidar bump on the ridge)"
        elif vals["cupola"]:
            src["cupola"] = "OBSERVED (lidar bump on the ridge)" + \
                ("" if src["cupola"].startswith("INFERRED") else f"; {src['cupola']}")
        return vals, src

    def build(self):
        for fid in sorted(self.fids):
            r = self.obs["buildings"][fid]
            before = self.soup.tris
            info = self._one(fid, r)
            info["tris"] = self.soup.tris - before
            self.report["buildings"][fid] = info
        self.report["pavilions"] = len(self.report["buildings"])
        self.report["triangles"] = self.soup.tris
        self.report["collision"] = "released collision unchanged (visual only)"
        self.report["materials"] = {m: {"lin_rgb": list(c), "roughness": ro, "metallic": me}
                                    for m, (c, ro, me) in sorted(MATERIALS.items())}
        self.log(f"pavilions: {self.report['pavilions']} tris {self.soup.tris} refused {self.report['refused']}")
        return self.report

    def _one(self, fid, r):
        g, b = self.g, self.blds[fid]
        c, ax, a, bb, _ = rect_frame(self.fps[fid])
        fr = Frame(c, ax)
        vals, src = self._elements(fid, r)
        soup = self.soup
        base = float(b.base)
        ze = float(r["z_eave"])
        s = math.tan(math.radians(float(r["slope_deg"])))
        # A2 (section 6): where the lidar roof plan is wider than the footprint by >= wall_line_min_m the footprint is
        # the wall line and the overhang is OBSERVED; otherwise the footprint was traced from the roof (aerial
        # tracing): the roof outline is the footprint and the walls stand the class-prior overhang inside it
        meas = float(r["overhang_m"])
        if meas >= self.prm["wall_line_min_m"]:
            o = float(np.clip(meas, g["overhang_lo"], g["overhang_hi"]))
            aw, bw, Ao, Bo = a, bb, a + o, bb + o
            o_src = "OBSERVED (lidar roof plan minus the footprint, which is the wall line)"
        else:
            o = float(min(g["overhang_prior"], bb - g["wall_min_half"]))
            if o < g["overhang_lo"]:
                self._refuse("footprint too small for walls under a roof-outline footprint")
                o = max(o, 0.0)
            aw, bw, Ao, Bo = a - o, bb - o, a, bb
            o_src = (f"INFERRED (pavilion class prior {g['overhang_prior']} m; the footprint is the roof outline: "
                     f"lidar plan within {meas:+.2f} m of it)")
        zs = ze - g["fascia_h"]                                # soffit = wall top
        zf = zs - g["frieze_h"]                                # frieze bottom
        zt0 = zf - g["transom_h"]                              # transom bottom
        zb = base + g["base_top"]
        counts = {"walls": 4, "posts": 0, "brackets": 0, "transoms": 0, "shutters": 0, "bays": 0, "cupola": 0}
        per_wall = []
        W, CREAM, STONE, SH, GL = ("o3e_v_pav_white", "o3e_v_pav_brick_cream", "o3e_v_pav_stone_dark",
                                   "o3e_v_pav_shutter", "o3e_v_pav_glass")
        brackets = vals["brackets"] and o >= g["bracket_min_o"]
        for k in range(4):
            side = _side(fr, aw, bw, k)
            L = side[3]
            if vals["plinth"] == "dark_stone":
                wbox(soup, STONE, fr, side, -g["plinth_out"], L + g["plinth_out"], 0.0, g["plinth_out"],
                     base, base + g["plinth_h"])
            bmat = CREAM if vals["base"] == "cream_brick" else W
            wbox(soup, bmat, fr, side, -g["base_out"], L + g["base_out"], 0.0, g["base_out"],
                 base + g["plinth_h"], zb)
            wbox(soup, STONE, fr, side, -g["ledge_out"], L + g["ledge_out"], 0.0, g["ledge_out"], zb,
                 zb + g["ledge_h"], "ftblr")
            wbox(soup, W, fr, side, 0.0, L, 0.0, 0.0, zb + g["ledge_h"], zs, "f")          # wall body
            wbox(soup, W, fr, side, -g["frieze_out"], L + g["frieze_out"], 0.0, g["frieze_out"], zf, zs, "fblr")
            nb = max(1, int(round(L / g["bay_m"])))
            pw = g["post_w"]
            posts = [pw / 2 - g["post_out"]] + [L * i / nb for i in range(1, nb)] + [L - pw / 2 + g["post_out"]]
            for sp in posts:
                wbox(soup, W, fr, side, sp - pw / 2, sp + pw / 2, 0.0, g["post_out"], zb + g["ledge_h"], zf)
                counts["posts"] += 1
            if vals["transom"]:
                wbox(soup, W, fr, side, -g["rail_out"], L + g["rail_out"], 0.0, g["rail_out"], zt0 - g["rail_h"], zt0,
                     "ftblr")
            wall = {"bays": nb, "transoms": 0, "shutters": 0, "brackets": 0}
            for i in range(nb):
                s0, s1 = posts[i] + pw / 2, posts[i + 1] - pw / 2
                if s1 - s0 < 0.4:
                    continue
                counts["bays"] += 1
                if vals["transom"]:
                    self._transom(fr, side, s0 + 0.04, s1 - 0.04, zt0 + 0.04, zf - 0.04)
                    wall["transoms"] += 1
                if vals["shutters"]:
                    self._shutter(fr, side, s0 + 0.06, s1 - 0.06, zb + g["ledge_h"] + 0.04,
                                  (zt0 - g["rail_h"] if vals["transom"] else zf) - 0.08)
                    wall["shutters"] += 1
            if brackets:
                for sp in posts:
                    wall["brackets"] += bracket(soup, W, fr, side, sp, g["post_out"], o - 0.10, zf - g["bracket_drop"],
                                                zs, g["bracket_t"])
            for key in ("transoms", "shutters", "brackets"):
                counts[key] += wall[key]
            per_wall.append(wall)
        if Ao - aw > 1e-3:                                     # fix round (section 6): the released footprint has
            za = max(base, float(r.get("ground_z") or base)) + 0.01   # no ground under it; fill the ring between
            out_c = [fr.w(sx * Ao, sy * Bo, za) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]   # the inset
            in_c = [fr.w(sx * aw, sy * bw, za) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]    # walls and
            for k in range(4):                                                                         # the outline
                j = (k + 1) % 4
                soup.poly(STONE, [out_c[k], out_c[j], in_c[j], in_c[k]], (0, 0, 1))
        roof = self._roof(fr, Ao, Bo, ze, zs, s, aw, bw)
        roof["overhang_source"] = o_src
        roof["walls_half"] = [round(aw, 3), round(bw, 3)]
        cup = None
        if vals["cupola"]:
            cup = self._cupola(fr, r, Ao, Bo, ze, s)
            counts["cupola"] = int(cup is not None)
        return {"label": "pavilion class (DESIGN_PAV1.md 3.2)", "elements": {k: {"value": vals[k], "source": src[k]}
                                                                           for k in sorted(vals)},
                "roof": dict(roof, label="OBSERVED (lidar hip model: eave z, pitch, overhang); footprint as released"),
                "cupola": cup, "counts": counts, "walls": per_wall,
                "inputs": {k: r.get(k) for k in ("verdict", "z_eave", "slope_deg", "z_apex", "overhang_m",
                                                 "registration_m", "z_ridge_obs", "z_eave_obs", "facets")}}

    def _transom(self, fr, side, s0, s1, z0, z1):
        soup, W, GL = self.soup, "o3e_v_pav_white", "o3e_v_pav_glass"
        wbox(soup, GL, fr, side, s0, s1, 0.0, 0.005, z0, z1, "f")
        fw, mw = 0.05, 0.03
        for a0, a1, b0, b1 in ((s0, s1, z0, z0 + fw), (s0, s1, z1 - fw, z1), (s0, s0 + fw, z0, z1), (s1 - fw, s1, z0, z1)):
            wbox(soup, W, fr, side, a0, a1, 0.0, 0.03, b0, b1, "ft")
        for f in (1 / 3, 2 / 3):
            sm = s0 + (s1 - s0) * f
            wbox(soup, W, fr, side, sm - mw / 2, sm + mw / 2, 0.0, 0.02, z0, z1, "f")
        zm = (z0 + z1) / 2
        wbox(soup, W, fr, side, s0, s1, 0.0, 0.02, zm - mw / 2, zm + mw / 2, "ft")

    def _shutter(self, fr, side, s0, s1, z0, z1):
        if z1 - z0 < 0.3:
            return
        soup = self.soup
        wbox(soup, "o3e_v_pav_shutter", fr, side, s0, s1, 0.0, 0.03, z0, z1, "ftlr")
        for f in (0.25, 0.5, 0.75):
            sm = s0 + (s1 - s0) * f
            wbox(soup, "o3e_v_pav_louvre", fr, side, sm - 0.008, sm + 0.008, 0.03, 0.033, z0 + 0.05, z1 - 0.05, "f")

    def _roof(self, fr, Ao, Bo, ze, zs, s, a, bb):
        soup, M, W = self.soup, "o3e_v_pav_metal_roof", "o3e_v_pav_white"
        g = self.g
        h = min(Ao, Bo)
        zr = ze + s * h
        if Ao >= Bo:
            r0, r1 = fr.w(-(Ao - Bo), 0.0, zr), fr.w(Ao - Bo, 0.0, zr)
        else:
            r0, r1 = fr.w(0.0, -(Bo - Ao), zr), fr.w(0.0, Bo - Ao, zr)
        E = {(sx, sy): fr.w(sx * Ao, sy * Bo, ze) for sx in (-1, 1) for sy in (-1, 1)}
        up = (0, 0, 1)
        if Ao >= Bo:
            soup.poly(M, [E[(-1, -1)], E[(1, -1)], r1, r0], up)
            soup.poly(M, [E[(1, 1)], E[(-1, 1)], r0, r1], up)
            soup.poly(M, [E[(1, -1)], E[(1, 1)], r1], up)
            soup.poly(M, [E[(-1, 1)], E[(-1, -1)], r0], up)
        else:
            soup.poly(M, [E[(1, -1)], E[(1, 1)], r1, r0], up)
            soup.poly(M, [E[(-1, 1)], E[(-1, -1)], r0, r1], up)
            soup.poly(M, [E[(-1, -1)], E[(1, -1)], r0], up)
            soup.poly(M, [E[(1, 1)], E[(-1, 1)], r1], up)
        # fascia (outline, z_s..z_e) and flat soffit (outline -> wall rectangle at z_s)
        for k in range(4):
            side_o = _side(fr, Ao, Bo, k)
            wbox(soup, W, fr, side_o, 0.0, side_o[3], 0.0, 0.0, zs, ze + 0.02, "f")
        corners_o = [fr.w(sx * Ao, sy * Bo, zs) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        corners_w = [fr.w(sx * a, sy * bb, zs) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for k in range(4):
            j = (k + 1) % 4
            soup.poly(W, [corners_o[k], corners_o[j], corners_w[j], corners_w[k]], (0, 0, -1))
        # standing seams: raised ribs downslope, stopping at the hip lines or the ridge
        ribs = 0
        for axis, half_t, half_n in (("v", Ao, Bo), ("u", Bo, Ao)):
            n_r = int(2 * half_t / g["seam_m"])
            for sgn in (-1, 1):
                for i in range(n_r):
                    t0 = -half_t + g["seam_m"] * (i + 0.5)
                    dmax = min(half_t - abs(t0), h)          # to the hip line, or to the ridge
                    if dmax < 0.2:
                        continue
                    pts = []
                    for d in (0.0, dmax - 0.03):
                        nrm = sgn * (half_n - d)
                        z = ze + s * d
                        for dt, dz in ((-g["seam_w"] / 2, 0.003), (0.0, g["seam_h"]), (g["seam_w"] / 2, 0.003)):
                            uu, vv = (t0 + dt, nrm) if axis == "v" else (nrm, t0 + dt)
                            pts.append(fr.w(uu, vv, z + dz))
                    p = np.asarray(pts)
                    soup.poly(M, [p[0], p[1], p[4], p[3]], up)
                    soup.poly(M, [p[1], p[2], p[5], p[4]], up)
                    ribs += 1
        # hip and ridge caps
        caps = [(E[(sx, sy)], (r0 if sx < 0 else r1) if Ao >= Bo else (r0 if sy < 0 else r1))
                for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for p, q in caps + ([(r0, r1)] if np.linalg.norm(r1 - r0) > 0.05 else []):
            d = q - p
            L = float(np.linalg.norm(d[:2]))
            if L < 0.05:
                continue
            side_v = np.array([-d[1], d[0], 0.0]) / L * 0.06
            lift = np.array([0.0, 0.0, 0.05])
            soup.poly(M, [p - side_v, q - side_v, q + lift, p + lift], up)
            soup.poly(M, [p + lift, q + lift, q + side_v, p + side_v], up)
        return {"outline_half": [round(Ao, 3), round(Bo, 3)], "overhang_m": round(Ao - a, 3), "z_eave": round(ze, 3),
                "z_soffit": round(zs, 3), "z_apex": round(zr, 3), "slope_deg": round(math.degrees(math.atan(s)), 2),
                "ridge_m": round(2 * abs(Ao - Bo), 3), "planes": 4, "seams": ribs,
                "ridge": [[round(float(x), 3) for x in r0], [round(float(x), 3) for x in r1]]}

    def _cupola(self, fr, r, Ao, Bo, ze, s):
        g, cp, pl = self.g, r["cupola"], r["plan"]
        soup, W, M, LV = self.soup, "o3e_v_pav_white", "o3e_v_pav_metal_roof", "o3e_v_pav_louvre"
        size = float(np.clip(np.mean(cp["size"]), g["cupola_lo"], g["cupola_hi"]))
        cu, cv = float(cp["du"]), float(cp["dv"])            # relative to the lidar roof centre = our roof centre
        body = max(size - 0.2, 0.8)
        hb = body / 2
        uu = [cu - hb, cu + hb]
        vv = [cv - hb, cv + hb]
        if max(abs(cu) + hb, 0) >= Ao - 0.3 or abs(cv) + hb >= Bo - 0.3:
            self._refuse("cupola outside the roof")
            return None
        zroof = [ze + s * float(_hip_m(np.array([x]), np.array([y]), 0, 0, Ao, Bo)[0]) for x in uu for y in vv]
        z0 = min(zroof) - g["embed"]
        ztop = float(cp["z_top"])
        cap = float(np.clip(0.3 * body, 0.3, 0.6))
        zc1 = ztop - cap                                       # cornice top / cap base
        zc0 = zc1 - 0.10
        if zc0 - max(zroof) < 0.4:
            self._refuse("cupola too low above the roof")
            return None
        cf = Frame(fr.w(cu, cv, 0)[:2], fr.ax)
        for k in range(4):
            side = _side(cf, hb, hb, k)
            wbox(soup, W, cf, side, 0.0, side[3], 0.0, 0.0, z0, zc0, "f")
            h = zc0 - max(zroof)
            la, lb = max(zroof) + 0.15 * h, zc0 - 0.12 * h
            w0, w1 = 0.2 * side[3], 0.8 * side[3]
            wbox(soup, LV, cf, side, w0, w1, 0.0, 0.01, la, lb, "f")
            n_sl = 5
            for i in range(n_sl):
                zz = la + (lb - la) * (i + 0.5) / n_sl
                q = [_wpt(cf, side, w0, 0.06, zz - 0.04), _wpt(cf, side, w1, 0.06, zz - 0.04),
                     _wpt(cf, side, w1, 0.015, zz + 0.04), _wpt(cf, side, w0, 0.015, zz + 0.04)]
                n3 = np.array([*(cf.ax * side[2][0] + cf.pe * side[2][1]), 0.6])
                soup.poly(W, q, n3)
            for sp in (0.04, side[3] - 0.04):                 # corner boards
                wbox(soup, W, cf, side, sp - 0.05, sp + 0.05, 0.0, 0.03, z0, zc0, "f")
            wbox(soup, W, cf, side, -0.06, side[3] + 0.06, 0.0, 0.06, zc0, zc1, "fb")
        ch = hb + 0.16
        apex = cf.w(0.0, 0.0, ztop)
        cE = [cf.w(sx * ch, sy * ch, zc1) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for k in range(4):
            soup.poly(M, [cE[k], cE[(k + 1) % 4], apex], (0, 0, 1))
        soup.poly(W, [cE[3], cE[2], cE[1], cE[0]], (0, 0, -1))
        cen = cf.w(0.0, 0.0, 0.0)
        return {"c": [round(float(cen[0]), 3), round(float(cen[1]), 3)], "body_m": round(body, 3),
                "z_base": round(z0, 3), "z_top": round(ztop, 3), "offset_uv": [round(cu, 3), round(cv, 3)],
                "label": "OBSERVED (lidar bump on the ridge: position, top); size ESTIMATE"}

    def arrays(self):
        return self.soup.arrays()

    @staticmethod
    def material_info(name):
        colour, rough, metal = MATERIALS[name]
        return {"colour": list(colour), "roughness": rough, "metallic": metal, "set": None, "wanted_set": None,
                "repeat": (1.0, 1.0), "o3e_id": "procedural.pavilion", "emissive": False, "double_sided": False}


# ======================================================================================================================
# CLI (producer)
# ======================================================================================================================
def main(argv=None):
    import argparse
    from . import lidar_shapes as LS
    from .release import Release
    ap = argparse.ArgumentParser(description="PAV-1 pavilion roof observations (DESIGN_PAV1.md 3.1)")
    ap.add_argument("cmd", choices=("measure",))
    ap.add_argument("--release", required=True)
    ap.add_argument("--points", required=True, help="lidar_shapes frame npz in the release frame")
    ap.add_argument("--building-shapes", default=None)
    ap.add_argument("--building-shapes-sha256", default=None)
    ap.add_argument("--require-bound-shapes", action="store_true",
                    help="ACC-8: refuse every legacy shapes version (@1-@3); the per-building observation binding is always on")
    ap.add_argument("--building-classes", default=None, metavar="C[,C...]",
                    help="clouds without class 6: the LIDAR-1 rule (classes, last-or-only return, 2 m above ground)")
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
    doc = measure(rel, cloud, P, shapes)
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
    from beamng import pavilion as _m
    _m.main()
