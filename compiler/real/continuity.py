"""Bridge-end continuity measurement on EMITTED scene meshes (TASK M2-a; measurement only, never changes geometry).

A bridge end is a portion of a deck outline where an approach road ends. Deck = walkable elevated features: classes
bridge_structure / deck_surface, or road / road_verge with bgt_level >= 1. Road = class road at level 0. At each outline
sample point p with outward normal n:
  - the road must cover p + off * n, and the deck must cover p - off * n;
  - the road must NOT cover p - 0.5 * n. A road that continues underneath the deck is a crossing, not an end;
  - when both features carry src_functie, the functie must be equal (the M1 landing rule).
step = z_deck(p - off * n) - z_road(p + off * n), where z is the top surface of the emitted triangles (barycentric, upward
facing, non-vertical). The grade discontinuity is |deck grade - road grade| along n, from the 1 m extensions
p - (off + 1) * n and p + (off + 1) * n (permille).
Consecutive sample points form one end. Each end reports its max |step| and max grade discontinuity. Values are floats
in a report, not decisions (VAL-1 owns validation).
"""
from __future__ import annotations

import numpy as np
import shapely

DECK_CLASSES = ("bridge_structure", "deck_surface")
WALK_LEVEL_CLASSES = ("road", "road_verge", "footway")      # M3-T3: walkable-only class


class TopSurface:
    """Upward-facing, non-vertical triangles of a feature set; z_at(x, y) = max z of the covering triangles."""

    def __init__(self, feats):
        tris, owner = [], []
        for i, f in enumerate(feats):
            if f.lines or not len(f.tris):
                continue
            v, t = f.verts, f.tris
            a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
            nz = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
            m = nz > 1e-9
            tris.append(np.stack([a[m], b[m], c[m]], axis=1))
            owner.append(np.full(int(m.sum()), i))
        self.t = np.concatenate(tris) if tris else np.zeros((0, 3, 3))
        self.owner = np.concatenate(owner) if owner else np.zeros(0, np.int64)
        polys = shapely.polygons(np.concatenate([self.t[:, :, :2], self.t[:, :1, :2]], axis=1)) if len(self.t) else []
        self.tree = shapely.STRtree(polys) if len(self.t) else None

    def z_at(self, x, y):
        x, y = np.atleast_1d(np.asarray(x, np.float64)), np.atleast_1d(np.asarray(y, np.float64))
        z = np.full(x.shape, np.nan)
        if self.tree is None:
            return z
        pi, ti = self.tree.query(shapely.points(x, y), predicate="intersects")
        if not len(pi):
            return z
        T = self.t[ti]
        ax, ay, bx, by, cx, cy = T[:, 0, 0], T[:, 0, 1], T[:, 1, 0], T[:, 1, 1], T[:, 2, 0], T[:, 2, 1]
        d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        px, py = x[pi], y[pi]
        l1 = ((by - cy) * (px - cx) + (cx - bx) * (py - cy)) / d
        l2 = ((cy - ay) * (px - cx) + (ax - cx) * (py - cy)) / d
        zz = l1 * T[:, 0, 2] + l2 * T[:, 1, 2] + (1 - l1 - l2) * T[:, 2, 2]
        out = np.full(x.shape, -np.inf)
        np.maximum.at(out, pi, zz)
        z = np.where(np.isfinite(out), out, np.nan)
        return z


def _is_deck(f) -> bool:
    if f.lines:
        return False
    if f.cls in DECK_CLASSES:
        return True
    return f.cls in WALK_LEVEL_CLASSES and int(f.attrs.get("bgt_level", 0)) >= 1


def _is_road(f) -> bool:
    return (not f.lines) and f.cls in ("road", "footway") and int(f.attrs.get("bgt_level", 0)) == 0


def _fp(f):
    from .scene import _footprint
    return _footprint(f)


def bridge_end_steps(features, sample_m: float = 1.0, off_m: float = 0.05, region_bbox=None, landing_points=None,
                     elevated_points=None) -> dict:
    """landing_points: optional [[x, y, ...]] of scene-detected landings; an end within 1.5 m of one is a 'landing'
    end (the population for which the step must vanish), others are lateral/elevated adjacencies (reported).
    elevated_points: optional [[x, y, ...]] of outline stations the scene classified as elevated ends (PC-1 rule:
    observed deck > 1 m from the road). M2-b: the scene's stations are 0.5 m apart, so a 1 m sample within 0.6 m of a
    landing station can sit ON an elevated-end station. A sample is 'at a landing' only if its nearest classified
    station is a landing station (within 0.6 m); samples whose nearest station is an elevated end are reported
    separately (landing_run_end_samples), never dropped silently."""
    decks = [f for f in features if _is_deck(f)]
    roads = [f for f in features if _is_road(f)]
    if not decks or not roads:
        return {"ends": [], "n_ends": 0, "max_abs_step_mm": None}
    dfp = np.array([_fp(f) for f in decks], dtype=object)
    rfp = np.array([_fp(f) for f in roads], dtype=object)
    shapely.prepare(rfp)
    shapely.prepare(dfp)
    du = shapely.union_all(dfp)
    deck_top, road_top = TopSurface(decks), TopSurface(roads)
    rtree, dtree = shapely.STRtree(rfp), shapely.STRtree(dfp)
    box = shapely.box(*region_bbox) if region_bbox is not None else None
    ends = []
    for poly in shapely.get_parts(du):
        for ring in [poly.exterior, *poly.interiors]:
            line = shapely.segmentize(shapely.LineString(ring.coords), sample_m)
            p = np.asarray(line.coords)[:-1, :2]
            if len(p) < 3:
                continue
            tg = np.roll(p, -1, axis=0) - np.roll(p, 1, axis=0)
            n = np.stack([tg[:, 1], -tg[:, 0]], 1)
            ln = np.hypot(n[:, 0], n[:, 1])
            ln[ln == 0] = 1
            n /= ln[:, None]
            flip = shapely.contains_xy(poly, p[:, 0] + 0.2 * n[:, 0], p[:, 1] + 0.2 * n[:, 1])
            n[flip] *= -1                                     # outward
            pin, pout, pdeep = p - off_m * n, p + off_m * n, p - 0.5 * n
            ok = np.zeros(len(p), bool)
            ri_of = np.full(len(p), -1)
            ai, bi = rtree.query(shapely.points(pout), predicate="intersects")
            di_of = np.full(len(p), -1)
            ci, ei = dtree.query(shapely.points(pin), predicate="intersects")
            di_of[ci] = ei
            for a, b in zip(ai, bi):
                if shapely.contains_xy(rfp[b], pdeep[a, 0], pdeep[a, 1]):
                    continue                                  # road continues underneath: crossing, not an end
                d = di_of[a]
                if d < 0:
                    continue
                fr, fd = roads[b].attrs.get("src_functie"), decks[d].attrs.get("src_functie")
                if fr and fd and fr != fd:
                    continue
                ok[a] = True
                ri_of[a] = b
            if not ok.any():
                continue
            zd = deck_top.z_at(pin[:, 0], pin[:, 1])
            zr = road_top.z_at(pout[:, 0], pout[:, 1])
            zd2 = deck_top.z_at(pin[:, 0] - n[:, 0], pin[:, 1] - n[:, 1])
            zr2 = road_top.z_at(pout[:, 0] + n[:, 0], pout[:, 1] + n[:, 1])
            step = zd - zr
            grade_d = zd - zd2                                # rise per metre going outward on the deck
            grade_r = zr2 - zr                                # rise per metre going outward on the road
            gdis = np.abs(grade_r - grade_d)
            # runs of consecutive ok points (cyclic)
            idx = np.flatnonzero(ok)
            runs, cur = [], [idx[0]]
            for k in idx[1:]:
                if k - cur[-1] <= 2:
                    cur.append(k)
                else:
                    runs.append(cur)
                    cur = [k]
            runs.append(cur)
            if len(runs) > 1 and runs[0][0] == 0 and runs[-1][-1] >= len(p) - 2:
                runs[0] = runs.pop() + runs[0]
            for r in runs:
                r = np.asarray(r)
                s = step[r]
                if not np.isfinite(s).any():
                    continue
                c = p[r].mean(axis=0)
                rec = {"x": round(float(c[0]), 1), "y": round(float(c[1]), 1), "n": int(len(r)),
                       "max_abs_step_mm": int(round(float(np.nanmax(np.abs(s))) * 1000)),
                       "median_step_mm": int(round(float(np.nanmedian(s)) * 1000)),
                       "max_grade_discontinuity_permille": int(round(float(np.nanmax(gdis[r])) * 1000))
                       if np.isfinite(gdis[r]).any() else None,
                       "deck": f"{decks[int(di_of[r[0]])].cls}:{decks[int(di_of[r[0]])].key}",
                       "road": roads[int(ri_of[r[0]])].key,
                       "deck_z_mm": int(round(float(np.nanmedian(zd[r])) * 1000)) if np.isfinite(zd[r]).any() else None}
                if landing_points is not None and len(landing_points):
                    lp = np.asarray(landing_points, np.float64)[:, :2]
                    dd = np.hypot(p[r][:, None, 0] - lp[None, :, 0], p[r][:, None, 1] - lp[None, :, 1])
                    rec["landing"] = int(bool((dd.min() if dd.size else 9e9) <= 1.5))
                    near = dd.min(axis=1) <= 0.6 if dd.size else np.zeros(len(r), bool)   # samples AT landings
                    if elevated_points is not None and len(elevated_points) and dd.size:
                        ep = np.asarray(elevated_points, np.float64)[:, :2]
                        de = np.hypot(p[r][:, None, 0] - ep[None, :, 0], p[r][:, None, 1] - ep[None, :, 1]).min(axis=1)
                        run_end = near & (de < dd.min(axis=1))
                        near = near & ~run_end
                        se = s[run_end]
                        rec["landing_run_end_samples"] = int(run_end.sum())
                        rec["landing_run_end_max_abs_step_mm"] = int(round(float(np.nanmax(np.abs(se))) * 1000)) \
                            if len(se) and np.isfinite(se).any() else None
                    sl = s[near]
                    rec["landing_pts_max_abs_step_mm"] = int(round(float(np.nanmax(np.abs(sl))) * 1000)) \
                        if len(sl) and np.isfinite(sl).any() else None
                if box is not None:
                    rec["near_region_edge"] = int(bool(shapely.distance(shapely.Point(c), box.boundary) < 3.0))
                ends.append(rec)
    ends.sort(key=lambda e: (e["x"], e["y"]))
    vals = [e["max_abs_step_mm"] for e in ends]
    lv = [e["landing_pts_max_abs_step_mm"] for e in ends if e.get("landing") and e.get("landing_pts_max_abs_step_mm") is not None]
    return {"ends": ends, "n_ends": len(ends), "max_abs_step_mm": max(vals) if vals else None,
            "ends_step_over_50mm": sum(v > 50 for v in vals), "n_landing_ends": len(lv),
            "landing_max_abs_step_mm": max(lv) if lv else None, "landing_ends_step_over_50mm": sum(v > 50 for v in lv),
            "landing_run_end_max_abs_step_mm": max((e["landing_run_end_max_abs_step_mm"] for e in ends
                                                    if e.get("landing_run_end_max_abs_step_mm") is not None), default=None),
            "sample_m": sample_m, "off_m": off_m}


def centreline_end_steps(features, decks, max_gap_m: float = 3.0, off_m: float = 0.05) -> dict:
    """Bridge ends along structure centrelines (Bergen: NVDB Bru lines). decks: [(key, centreline LineString, deck
    footprint)]. At each point where the centreline leaves the deck footprint: z_deck = top surface just inside, then the
    first walkable level-0 road surface along the outward centreline within max_gap_m: gap_m = distance to it, step =
    z_deck - z_road. No road within max_gap_m -> the end is reported as 'no_road' (a gap or an elevated end)."""
    dk = [f for f in features if (not f.lines) and f.cls == "bridge_structure"]
    rd = [f for f in features if (not f.lines) and f.cls in ("road", "footway") and not int(f.attrs.get("level", 0))]
    deck_top, road_top = TopSurface(dk), TopSurface(rd)
    ends = []
    for key, line, geom in decks:
        bnd = shapely.boundary(geom)
        hits = shapely.get_parts(shapely.intersection(line, bnd))
        for h in hits:
            if h.geom_type != "Point":
                continue
            s = shapely.line_locate_point(line, h)
            a = shapely.line_interpolate_point(line, max(s - 0.5, 0.0))
            b = shapely.line_interpolate_point(line, min(s + 0.5, line.length))
            u = np.array([b.x - a.x, b.y - a.y])
            if np.hypot(*u) == 0:
                continue
            u /= np.hypot(*u)
            if shapely.contains_xy(geom, h.x + 0.2 * u[0], h.y + 0.2 * u[1]):
                u = -u                                            # outward
            zd = deck_top.z_at(h.x - off_m * u[0], h.y - off_m * u[1])[0]
            ks = np.arange(off_m, max_gap_m + 1e-9, 0.05)
            zr = road_top.z_at(h.x + ks * u[0], h.y + ks * u[1])
            ok = np.isfinite(zr)
            rec = {"deck": key, "x": round(float(h.x), 1), "y": round(float(h.y), 1),
                   "deck_z_mm": int(round(float(zd) * 1000)) if np.isfinite(zd) else None}
            if ok.any() and np.isfinite(zd):
                k = int(np.flatnonzero(ok)[0])
                rec.update(gap_mm=int(round(float(ks[k] - off_m) * 1000)),
                           step_mm=int(round(float(zd - zr[k]) * 1000)))
            else:
                rec.update(gap_mm=None, step_mm=None, no_road=1)
            ends.append(rec)
    st = [abs(e["step_mm"]) for e in ends if e.get("step_mm") is not None]
    return {"ends": ends, "n_ends": len(ends), "n_with_road": len(st), "max_abs_step_mm": max(st) if st else None,
            "median_abs_step_mm": int(np.median(st)) if st else None,
            "max_gap_mm": max((e["gap_mm"] for e in ends if e.get("gap_mm") is not None), default=None)}
