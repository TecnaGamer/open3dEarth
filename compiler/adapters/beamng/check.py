"""Offline package check (DESIGN.md section 7). Reads ONLY the built package (and the route file written next to it):
references resolve (I5), spawn/cameras exist, and the delivered collision under the route has no gaps and no steps.

Run: <venv python> -I -B compiler/adapters/beamng/check_cli.py <package root> <route.json> [report.json]
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from . import dae as D

STEP_LIMIT_M = 0.03
SAMPLE_STEP_M = 0.05
WHEEL_OFFSETS_M = (-0.8, 0.0, 0.8)
RAY_ABOVE_M = 1.5
RAY_BELOW_M = 3.0
CELL_M = 1.0


class Ground:
    """Vertical ray queries against a triangle soup (world coordinates). Up-facing triangles are the only floor
    (static collision is one-sided, invariant I3); down-facing triangles are tracked to diagnose winding."""

    def __init__(self, tris: np.ndarray, labels=None):
        tris = np.asarray(tris, np.float64).reshape(-1, 3, 3)
        a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
        n = np.cross(b - a, c - a)
        self.tris = tris
        self.nz = n[:, 2]
        self.labels = np.asarray(labels) if labels is not None else np.full(len(tris), "", dtype=object)
        keep = np.abs(self.nz) > 1e-12                      # vertical faces never answer a vertical ray
        self.idx = np.nonzero(keep)[0]
        lo = np.floor(tris[self.idx, :, :2].min(axis=1) / CELL_M).astype(np.int64)
        hi = np.floor(tris[self.idx, :, :2].max(axis=1) / CELL_M).astype(np.int64)
        self.origin = lo.min(axis=0) if len(lo) else np.zeros(2, np.int64)
        self.shape = (hi.max(axis=0) - self.origin + 1) if len(hi) else np.ones(2, np.int64)
        span = hi - lo + 1
        cnt = span[:, 0] * span[:, 1]
        owners = np.repeat(self.idx, cnt)
        local = np.arange(int(cnt.sum())) - np.repeat(np.concatenate([[0], np.cumsum(cnt)[:-1]]), cnt)
        sy = np.repeat(span[:, 1], cnt)
        cx = np.repeat(lo[:, 0], cnt) + local // sy - self.origin[0]
        cy = np.repeat(lo[:, 1], cnt) + local % sy - self.origin[1]
        cells = cx * self.shape[1] + cy
        order = np.argsort(cells, kind="stable")
        self.cell_sorted, self.owner_sorted = cells[order], owners[order]

    def _candidates(self, xy):
        c = np.floor(xy / CELL_M).astype(np.int64) - self.origin
        ok = (c[:, 0] >= 0) & (c[:, 1] >= 0) & (c[:, 0] < self.shape[0]) & (c[:, 1] < self.shape[1])
        key = c[:, 0] * self.shape[1] + c[:, 1]
        lo = np.searchsorted(self.cell_sorted, key, "left")
        hi = np.searchsorted(self.cell_sorted, key, "right")
        hi = np.where(ok, hi, lo)
        cnt = hi - lo
        rows = np.repeat(np.arange(len(xy)), cnt)
        starts = np.repeat(lo - np.concatenate([[0], np.cumsum(cnt)[:-1]]), cnt)
        tri = self.owner_sorted[np.arange(cnt.sum()) + starts]
        return rows, tri

    def heights(self, xy):
        """For each xy: list of (z, triangle index, up?) of all non-vertical triangles containing xy."""
        xy = np.asarray(xy, np.float64).reshape(-1, 2)
        rows, tri = self._candidates(xy)
        P = xy[rows]
        a, b, c = self.tris[tri, 0], self.tris[tri, 1], self.tris[tri, 2]
        v0, v1 = b[:, :2] - a[:, :2], c[:, :2] - a[:, :2]
        w = P - a[:, :2]
        den = v0[:, 0] * v1[:, 1] - v0[:, 1] * v1[:, 0]
        den = np.where(np.abs(den) < 1e-18, np.nan, den)
        s = (w[:, 0] * v1[:, 1] - w[:, 1] * v1[:, 0]) / den
        t = (v0[:, 0] * w[:, 1] - v0[:, 1] * w[:, 0]) / den
        eps = 1e-9
        inside = (s >= -eps) & (t >= -eps) & (s + t <= 1 + eps)
        z = a[:, 2] + s * (b[:, 2] - a[:, 2]) + t * (c[:, 2] - a[:, 2])
        return rows[inside], z[inside], tri[inside]

    def max_z_within(self, poly_xy, z_lo, z_hi, min_nz=0.0, minus=None):
        """Exact highest z of the UP-facing surface (unit normal z > min_nz) over a convex XY polygon: each triangle is clipped to the
                polygon (z is linear on it, so the maximum is at a clipped vertex). A clipped piece wholly above z_hi or
        wholly below z_lo is another level and ignored. minus=(a, b, c): maximise z - (a x + b y + c) instead
        (the levels are still judged on z). -> float, or None if nothing is there."""
        q = np.asarray(poly_xy, np.float64)
        x, y = q[:, 0], q[:, 1]
        if np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)) < 0:
            q = q[::-1]
        lo = np.maximum(np.floor(q.min(axis=0) / CELL_M).astype(np.int64) - self.origin, 0)
        hi = np.minimum(np.floor(q.max(axis=0) / CELL_M).astype(np.int64) - self.origin, self.shape - 1)
        found = set()
        for cx in range(int(lo[0]), int(hi[0]) + 1):
            a = np.searchsorted(self.cell_sorted, cx * self.shape[1] + lo[1], "left")
            b = np.searchsorted(self.cell_sorted, cx * self.shape[1] + hi[1], "right")
            if hi[1] >= lo[1]:
                found.update(self.owner_sorted[a:b].tolist())
        best = None
        idx = np.fromiter(sorted(found), np.int64, len(found))
        T = np.asarray(self.tris)[idx]
        near = ((T[:, :, :2].max(axis=1) >= q.min(axis=0) - 1e-6).all(axis=1) &
                (T[:, :, :2].min(axis=1) <= q.max(axis=0) + 1e-6).all(axis=1) &
                (T[:, :, 2].min(axis=1) <= z_hi) & (T[:, :, 2].max(axis=1) >= z_lo))
        idx, T = idx[near], T[near]
        base = 0.0 if minus is None else float(min(minus[0] * p[0] + minus[1] * p[1] + minus[2] for p in q))
        bound = T[:, :, 2].max(axis=1) - base            # no clipped vertex of a triangle can score above this
        for j in np.argsort(-bound, kind="stable"):
            if best is not None and bound[j] <= best:
                break
            ti, t = idx[j], T[j]
            if self.nz[ti] <= 0 or self.nz[ti] < min_nz * np.linalg.norm(np.cross(t[1] - t[0], t[2] - t[0])):
                continue
            poly = list(t)
            for i in range(len(q)):
                e0, e = q[i], q[(i + 1) % len(q)] - q[i]
                side = [e[0] * (p[1] - e0[1]) - e[1] * (p[0] - e0[0]) for p in poly]
                nxt = []
                for j, p in enumerate(poly):
                    k = (j + 1) % len(poly)
                    if side[j] >= -1e-9:
                        nxt.append(p)
                    if (side[j] < -1e-9) != (side[k] < -1e-9):
                        nxt.append(p + (poly[k] - p) * (side[j] / (side[j] - side[k])))
                poly = nxt
                if not poly:
                    break
            if not poly:
                continue
            zs = [float(p[2]) for p in poly]
            if min(zs) > z_hi or max(zs) < z_lo:
                continue
            if minus is not None:
                zs = [float(p[2] - (minus[0] * p[0] + minus[1] * p[1] + minus[2])) for p in poly]
            if best is None or max(zs) > best:
                best = max(zs)
        return best

    def floor(self, xy, z_ref):
        """Highest UP-facing hit within [z_ref - RAY_BELOW_M, z_ref + RAY_ABOVE_M] per point -> (z or nan, tri or -1,
        down_only flag: a down-facing triangle is there but no up-facing one)."""
        xy = np.asarray(xy, np.float64).reshape(-1, 2)
        z_ref = np.broadcast_to(np.asarray(z_ref, np.float64), (len(xy),))
        rows, z, tri = self.heights(xy)
        win = (z <= z_ref[rows] + RAY_ABOVE_M) & (z >= z_ref[rows] - RAY_BELOW_M)
        rows, z, tri = rows[win], z[win], tri[win]
        up = self.nz[tri] > 0
        out_z = np.full(len(xy), np.nan)
        out_t = np.full(len(xy), -1, np.int64)
        down = np.zeros(len(xy), bool)
        down[rows[~up]] = True
        r, zz, tt = rows[up], z[up], tri[up]
        order = np.lexsort((zz, r))
        r, zz, tt = r[order], zz[order], tt[order]
        last = np.ones(len(r), bool)
        last[:-1] = r[1:] != r[:-1]
        out_z[r[last]] = zz[last]
        out_t[r[last]] = tt[last]
        down &= np.isnan(out_z)
        return out_z, out_t, down


def corridor_filter(tris, path_xy, radius, cell=4.0):
    """Mask of triangles whose XY bounding box touches a cell within `radius` of the path (summed-area test)."""
    tris = np.asarray(tris).reshape(-1, 3, 3)
    p = np.asarray(path_xy, np.float64)[:, :2]
    o = np.floor((p.min(axis=0) - radius - cell) / cell)
    n = (np.floor((p.max(axis=0) + radius + cell) / cell) - o + 1).astype(np.int64)
    occ = np.zeros((n[0] + 1, n[1] + 1), np.int64)
    r = int(np.ceil(radius / cell))
    pc = (np.floor(p / cell) - o).astype(np.int64)
    for dx in range(-r, r + 1):
        for dy in range(-r, r + 1):
            q = pc + (dx, dy)
            q = q[(q[:, 0] >= 0) & (q[:, 1] >= 0) & (q[:, 0] < n[0]) & (q[:, 1] < n[1])]
            occ[q[:, 0] + 1, q[:, 1] + 1] = 1
    sat = occ.cumsum(0).cumsum(1)
    lo = np.clip((np.floor(tris[:, :, :2].min(axis=1) / cell) - o).astype(np.int64), 0, n - 1)
    hi = np.clip((np.floor(tris[:, :, :2].max(axis=1) / cell) - o).astype(np.int64), 0, n - 1)
    out_lo = (tris[:, :, :2].max(axis=1) / cell - o < 0).any(axis=1)
    out_hi = (tris[:, :, :2].min(axis=1) / cell - o > n).any(axis=1)
    tot = sat[hi[:, 0] + 1, hi[:, 1] + 1] - sat[lo[:, 0], hi[:, 1] + 1] - sat[hi[:, 0] + 1, lo[:, 1]] + sat[lo[:, 0], lo[:, 1]]
    return (tot > 0) & ~out_lo & ~out_hi


def sample_line(ground: Ground, pts: np.ndarray, z0: float, chunk=512):
    """Walk a sampled line, each ray referenced to the previous hit (so overhead structures and lower levels are not
    picked up). -> z (n,), tri (n,), down_only (n,)."""
    n = len(pts)
    z = np.full(n, np.nan)
    tri = np.full(n, -1, np.int64)
    down = np.zeros(n, bool)
    ref = z0
    for i in range(0, n, chunk):
        # chunked: reference = last hit before the chunk; within a chunk the reference is refined once
        sl = slice(i, min(n, i + chunk))
        zz, tt, dd = ground.floor(pts[sl, :2], ref)
        ok = ~np.isnan(zz)
        if ok.any():
            # second pass per point: reference = previous valid hit inside the chunk (closer than the chunk start)
            prev = np.where(ok, zz, np.nan)
            idx = np.where(ok, np.arange(len(zz)), -1)
            np.maximum.accumulate(idx, out=idx)
            refs = np.where(idx >= 0, prev[np.maximum(idx, 0)], ref)
            refs = np.concatenate([[ref], refs[:-1]])
            zz, tt, dd = ground.floor(pts[sl, :2], refs)
        z[sl], tri[sl], down[sl] = zz, tt, dd
        okz = ~np.isnan(zz)
        if okz.any():
            ref = float(zz[np.nonzero(okz)[0][-1]])
    return z, tri, down


def route_collision(ground: Ground, route: dict) -> dict:
    """Gap/step report along the route's lane path for each wheel line."""
    from .route import offset_right, resample
    lane = np.asarray(route["lane"], np.float64)
    s = np.asarray(route["s"], np.float64)
    out = {"sample_step_m": SAMPLE_STEP_M, "step_limit_m": STEP_LIMIT_M, "wheel_offsets_m": list(WHEEL_OFFSETS_M),
           "length_m": round(float(s[-1]), 2), "lines": [], "gaps": [], "steps": [], "down_only": 0,
           "non_asphalt_runs": []}
    for off in WHEEL_OFFSETS_M:
        line = offset_right(lane, off)
        pts, ss = resample(line, s, SAMPLE_STEP_M)
        z, tri, down = sample_line(ground, pts, float(lane[0, 2]))
        gap = np.isnan(z)
        lab = np.where(tri >= 0, ground.labels[np.maximum(tri, 0)], "")
        dz = np.diff(z)
        step = np.abs(dz) > STEP_LIMIT_M
        out["lines"].append({"offset_m": off, "samples": int(len(z)), "gaps": int(gap.sum()),
                             "steps": int(np.nansum(step)), "down_only": int(down.sum()),
                             "max_abs_dz_m": round(float(np.nanmax(np.abs(dz))) if np.isfinite(dz).any() else 0.0, 4),
                             "z_min": round(float(np.nanmin(z)), 3) if (~gap).any() else None,
                             "z_max": round(float(np.nanmax(z)), 3) if (~gap).any() else None})
        out["down_only"] += int(down.sum())
        other = np.nonzero((lab != "ASPHALT") & ~gap)[0]          # wheels on a non-asphalt groundType (verge, paving)
        if len(other):
            for r in np.split(other, np.nonzero(np.diff(other) > 1)[0] + 1):
                out["non_asphalt_runs"].append({"offset_m": off, "s_from": round(float(ss[r[0]]), 2),
                                                "s_to": round(float(ss[r[-1]]), 2), "ground_type": str(lab[r[0]]),
                                                "x": round(float(pts[r[0], 0]), 1), "y": round(float(pts[r[0], 1]), 1)})
        for i in np.nonzero(gap)[0]:
            out["gaps"].append({"offset_m": off, "s_m": round(float(ss[i]), 2), "x": round(float(pts[i, 0]), 2),
                                "y": round(float(pts[i, 1]), 2), "down_facing_only": bool(down[i])})
        for i in np.nonzero(step)[0]:
            out["steps"].append({"offset_m": off, "s_m": round(float(ss[i]), 2), "x": round(float(pts[i, 0]), 2),
                                 "y": round(float(pts[i, 1]), 2), "dz_m": round(float(dz[i]), 4),
                                 "from": str(lab[i]), "to": str(lab[i + 1])})
    out["gap_runs"] = _runs(out["gaps"])
    out["pass"] = not out["gaps"] and not out["steps"]
    return out


CLEAR_HALF_W_M = 1.1          # car half width 0.95 m + margin, either side of the lane path (DEMO-9)
CLEAR_LO_M = 0.25             # above the lane floor: kerbs (~0.12 m) are the floor check's business, not this one
CLEAR_HI_M = 2.3              # car/van roof + margin; overhead wires and bridges are higher
CLEAR_STEP_M = 0.1            # triangle sampling pitch
CLEAR_LANE_STEP_M = 0.25


def route_obstruction(tris, labels, ground: Ground, route: dict) -> dict:
    """Collision triangles inside the vehicle envelope along the lane path: |lateral| <= CLEAR_HALF_W_M and
    CLEAR_LO_M..CLEAR_HI_M above the delivered floor under the lane (nearest lane sample). Every triangle is sampled
    on a barycentric grid of pitch <= CLEAR_STEP_M (vertices included), so thin poles and large walls are both found."""
    from .route import resample
    lane = np.asarray(route["lane"], np.float64)
    s = np.asarray(route["s"], np.float64)
    L, ss = resample(lane, s, CLEAR_LANE_STEP_M)
    zf, _, _ = sample_line(ground, L, float(lane[0, 2]))
    ok = np.isfinite(zf)
    zf = np.interp(np.arange(len(zf)), np.nonzero(ok)[0], zf[ok]) if ok.any() else L[:, 2]
    out = {"half_width_m": CLEAR_HALF_W_M, "z_from_m": CLEAR_LO_M, "z_to_m": CLEAR_HI_M, "hits": [], "pass": True}
    tris = np.asarray(tris, np.float64).reshape(-1, 3, 3)
    cand = np.nonzero(corridor_filter(tris, L, CLEAR_HALF_W_M + 0.5, cell=1.0))[0]
    if not len(cand):
        out["candidates"] = 0
        return out
    # coarse prefilter: triangle z range against the floor near its centroid (ground/kerb triangles drop out here)
    _, k = _nearest(tris[cand].mean(axis=1)[:, :2], L[:, :2])
    zt = tris[cand][:, :, 2]
    cand = cand[(zt.max(axis=1) >= zf[k] + CLEAR_LO_M - 0.3) & (zt.min(axis=1) <= zf[k] + CLEAR_HI_M + 0.3)]
    out["candidates"] = int(len(cand))
    hits = []
    for ti in cand:
        a, b, c = tris[ti]
        e = max(np.linalg.norm(b - a), np.linalg.norm(c - a), np.linalg.norm(c - b))
        n = int(min(max(np.ceil(e / CLEAR_STEP_M), 1), 400))
        i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1))
        m = (i + j) <= n
        u, v = i[m] / n, j[m] / n
        P = a + u[:, None] * (b - a) + v[:, None] * (c - a)
        lo, hi = tris[ti, :, :2].min(axis=0) - 3.0, tris[ti, :, :2].max(axis=0) + 3.0
        near = np.nonzero(np.all((L[:, :2] >= lo) & (L[:, :2] <= hi), axis=1))[0]
        if not len(near):
            continue
        d, kk = _nearest(P[:, :2], L[near, :2])
        kk = near[kk]
        h = P[:, 2] - zf[kk]
        inside = (d <= CLEAR_HALF_W_M) & (h >= CLEAR_LO_M) & (h <= CLEAR_HI_M) & (kk > 0) & (kk < len(L) - 1)
        if inside.any():
            q = int(np.nonzero(inside)[0][np.argmin(d[inside])])
            hits.append({"s_m": round(float(ss[kk[q]]), 2), "x": round(float(P[q, 0]), 2), "y": round(float(P[q, 1]), 2),
                         "lateral_m": round(float(d[q]), 3), "above_floor_m": round(float(h[q]), 3),
                         "ground_type": str(labels[ti]) if labels is not None else ""})
    hits.sort(key=lambda h: (h["s_m"], h["x"], h["y"]))
    out["hits"] = hits
    out["pass"] = not hits
    return out


def _nearest(pts, ref, chunk=2048):
    d = np.empty(len(pts))
    idx = np.empty(len(pts), np.int64)
    for i in range(0, len(pts), chunk):
        q = pts[i:i + chunk]
        dd = ((q[:, None, :] - ref[None, :, :]) ** 2).sum(axis=2)
        k = dd.argmin(axis=1)
        idx[i:i + chunk] = k
        d[i:i + chunk] = np.sqrt(dd[np.arange(len(q)), k])
    return d, idx


def _runs(gaps):
    """Collapse per-sample gaps into runs per wheel line: [{offset_m, s_from, s_to, n}]."""
    runs = []
    for g in gaps:
        if runs and runs[-1]["offset_m"] == g["offset_m"] and g["s_m"] - runs[-1]["s_to"] <= SAMPLE_STEP_M * 1.5:
            runs[-1]["s_to"], runs[-1]["n"] = g["s_m"], runs[-1]["n"] + 1
        else:
            runs.append({"offset_m": g["offset_m"], "s_from": g["s_m"], "s_to": g["s_m"], "n": 1,
                         "x": g["x"], "y": g["y"]})
    return runs


# ---- package references ---------------------------------------------------------------------------------------------
def _ndjson(path):
    return [json.loads(l) for l in Path(path).read_text().splitlines() if l.strip()]


def _resolve(pkg: Path, ref: str) -> Path:
    return pkg / ref.lstrip("/")


def check_package(pkg, route_file=None, load_collision=True, obstruction=False) -> dict:
    """pkg: the package root (holds levels/<name>/). -> report dict with "errors" (empty = references OK).
    obstruction=True (DEMO-9, opt-in so earlier reports stay byte-identical) also gates on route_obstruction."""
    pkg = Path(pkg)
    errors, notes = [], []
    levels = sorted(p for p in (pkg / "levels").iterdir() if p.is_dir()) if (pkg / "levels").is_dir() else []
    if len(levels) != 1:
        return {"errors": [f"expected exactly one level under {pkg}/levels, found {len(levels)}"], "pass": False}
    lvl = levels[0]
    info_p = lvl / "info.json"
    if not info_p.is_file():
        errors.append("info.json missing")
        info = {}
    else:
        info = json.loads(info_p.read_text())
    for pv in info.get("previews", []):
        if not (lvl / pv).is_file():
            errors.append(f"preview {pv} missing")
    # materials
    mats = {}
    for mf in sorted(lvl.rglob("*.materials.json")):
        for k, m in json.loads(mf.read_text()).items():
            if m.get("class") != "Material":
                continue
            if m.get("mapTo") in mats:
                errors.append(f"material mapTo {m.get('mapTo')} defined twice")
            mats[m.get("mapTo")] = m
            for st in m.get("Stages", []):
                for f, v in st.items():
                    if f.endswith("Map") and isinstance(v, str) and not _resolve(pkg, v).is_file():
                        errors.append(f"material {k}: {f} {v} missing")
    # scene tree
    objs = []
    for it in sorted((lvl / "main").rglob("items.level.json")):
        objs += _ndjson(it)
    names = {o.get("name") for o in objs}
    parents = {o.get("__parent") for o in objs if o.get("__parent")}
    groups = {o.get("name") for o in objs if o.get("class") == "SimGroup"}
    for p in sorted(parents - groups):
        errors.append(f"__parent {p} is not a SimGroup")
    sp = info.get("defaultSpawnPointName")
    spawns = [o for o in objs if o.get("class") == "SpawnSphere"]
    if not sp or sp not in {o.get("name") for o in spawns}:
        errors.append(f"default spawn point {sp!r} not in scene")
    cams = [o for o in objs if o.get("class") == "CameraBookmark"]
    if len(cams) != 10:
        errors.append(f"{len(cams)} camera bookmarks (want 10)")
    statics = [o for o in objs if o.get("class") == "TSStatic"]
    col_tris, col_labels, stats = [], [], {"tsstatics": len(statics), "dae_bytes_max": 0, "max_tuples": 0,
                                           "collision_tris": 0, "visual_tris": 0, "materials": len(mats)}
    for o in statics:
        shp = _resolve(pkg, o.get("shapeName", ""))
        if not shp.is_file():
            errors.append(f"TSStatic {o.get('name')}: shape {o.get('shapeName')} missing")
            continue
        stats["dae_bytes_max"] = max(stats["dae_bytes_max"], shp.stat().st_size)
        if not load_collision:
            continue
        d = D.read_dae(shp)
        if d["up_axis"] != "Z_UP":
            errors.append(f"{shp.name}: up_axis {d['up_axis']}")
        if o.get("rotationMatrix") not in (None, [1, 0, 0, 0, 1, 0, 0, 0, 1]) or o.get("scale") not in (None, [1, 1, 1]):
            errors.append(f"TSStatic {o.get('name')}: rotation/scale not supported by this check")
        pos = np.array(o.get("position", [0, 0, 0]), np.float64)
        for nd in d["nodes"]:
            stats["max_tuples"] = max(stats["max_tuples"], nd["tuples"])
            if nd["material"] not in mats:
                errors.append(f"{shp.name}: node {nd['name']} material {nd['material']} has no Material (mapTo)")
            if not nd["symbol_bound"]:
                errors.append(f"{shp.name}: node {nd['name']} material symbol not bound")
            if nd["name"] == D.COLLISION_NODE:
                stats["collision_tris"] += len(nd["tris"])
                if o.get("collisionType") == "Collision Mesh":
                    col_tris.append(nd["tris"] + pos)
                    gt = mats.get(nd["material"], {}).get("groundType", "")
                    col_labels.append(np.full(len(nd["tris"]), gt, dtype=object))
            else:
                stats["visual_tris"] += len(nd["tris"])
    if stats["max_tuples"] > 65532:
        errors.append(f"a geometry has {stats['max_tuples']} vertex tuples (> 65532)")
    rep = {"level": lvl.name, "errors": errors, "notes": notes, "stats": stats,
           "spawn": next((o for o in spawns if o.get("name") == sp), None), "cameras": len(cams)}
    if route_file and load_collision:
        route = json.loads(Path(route_file).read_text())
        if col_tris:
            allt, alll = np.concatenate(col_tris), np.concatenate(col_labels)
            keep = corridor_filter(allt, np.asarray(route["lane"]), 8.0)
            ground = Ground(allt[keep], alll[keep])
            rep["route"] = route_collision(ground, route)
            if obstruction:
                ob = route_obstruction(allt, alll, ground, route)
                rep["route"]["obstruction"] = ob
                rep["route"]["pass"] = rep["route"]["pass"] and ob["pass"]
        else:
            errors.append("no collision meshes in the package")
    rep["references_ok"] = not errors
    rep["pass"] = rep["references_ok"] and rep.get("route", {}).get("pass", route_file is None)
    return rep
