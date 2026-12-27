"""BNEPACK-1: measured building shapes (lidar_shapes.py) as a small building pack for BeamNG.Earth.

BeamNG.Earth keeps its own map footprints and draws a building as stacked parts, each a hole-free outline with a bottom,
a top and one flat or sloped roof plane. This exporter turns every CORRECTED shell of a shapes file into such parts:
one per roof plane, holes over higher roofs filled (the higher roof stands on it), holes over lower ones (light wells)
cut open. Buildings the lidar did not correct are not in the pack: BeamNG.Earth keeps what it draws today.

Exchange rules
  - Position: WGS 84 lon/lat, the exact inverse of the mapping the release used for its OSM outlines (furniture.georef),
    so a record lands on the same map outline it was measured on.
  - Height: metres above the building's own base. No absolute height leaves this file: BeamNG.Earth uses sea-level
    elevations where this project uses ellipsoidal heights (about 33 m apart in Baltimore, ESTIMATE).
  - Only geometry is written: outline, heights, roof planes. No ids, keys, attributes, years, addresses or gate reasons.
  - Outlines come from the released footprints, so their source's terms travel with the pack. Only buildings whose
    every external key is of an allowed source are exported (default: OpenStreetMap, ODbL-1.0); the rest are counted.

Every building is checked before it is written: the parts, evaluated as BeamNG.Earth draws them, against the shell's own
roof on a sample grid (P below). A building the parts do not reproduce is left out and counted, never approximated.

Labels: heights OBSERVED (lidar), planes INFERRED (as in the shapes file), the parts DEDUCED from the shell.

CLI:  python -m beamng.bne_pack --release REL --shapes building_shapes.json --out NEW_DIR --credit "..."
(compiler/adapters and the repository root on sys.path; run as a file it sets them itself). OUT must be outside the
repository: a pack is compiled geographic data. Nothing is uploaded. Reader: BeamNG.Earth server/o3eshapes.py.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import sys
from pathlib import Path

import numpy as np

KIND = "o3e-bne-shapes@1"
FORMAT = 1
ZOOM = 14                       # BeamNG.Earth's map cells (web-mercator z/x/y)
DEG = 1e-7                      # coordinate quantum, degrees (about 1.1 cm)
ALLOWED_SOURCES = ("org.osm.",)
WGS84_A, WGS84_E2 = 6378137.0, 6.69437999014e-3

# Fixed before any real result was looked at; ESTIMATES. Never tune them to make a building pass.
P = {
    "wall_deg": 80.0,           # an up-facing triangle steeper than this is a wall, not roof
    "plane_tol_m": 0.03,        # triangles join a roof plane when every corner is within this of it
    "simplify_m": 0.02,         # collinear corners dropped
    "hole_fill_m2": 1.0,        # a hole smaller than this is filled whatever is under it
    "hole_drop_m": 0.05,        # a roof inside a hole counts as higher when no corner is this far under the outer plane
    "min_part_m2": 4.0,         # the reader's own limit (buildings.PART_MIN_M2): smaller parts are not drawn
    "flat_rise_m": 0.25,        # a plane rising less than this over its part is drawn flat at its middle
    "min_wall_m": 2.5,          # the reader's lowest wall under a sloped roof; less: drawn flat
    "max_sloped_corners": 48,   # the reader's limit for a sloped roof over its own outline (buildings.HF_MAX_VERTS)
    "max_parts": 64,
    "sample_m": 0.5,
    # acceptance, parts against the shell's roof
    "A_min_cover": 0.97, "A_max_mae_m": 0.15, "A_max_p95_m": 0.50,
}


class PackError(ValueError):
    pass


# ---- roof planes of a shell ------------------------------------------------------------------------------------------
def _plane_fit(q):
    """Least-squares z = a x + b y + c of points q (n, 3), solved about their centre."""
    m = q.mean(axis=0)
    s, *_ = np.linalg.lstsq(np.c_[q[:, :2] - m[:2], np.ones(len(q))], q[:, 2] - m[2], rcond=None)
    return np.array([s[0], s[1], s[2] + m[2] - s[0] * m[0] - s[1] * m[1]])


def _z(pl, xy):
    xy = np.asarray(xy, np.float64)
    return pl[0] * xy[..., 0] + pl[1] * xy[..., 1] + pl[2]


def roof_faces(V, T, prm=P):
    """[(plane (a, b, c), polygon)] of a closed shell's roof: its up-facing triangles grown into planes over shared
    edges, largest triangle first (ties by index), each group's plan outline split into single polygons."""
    import shapely
    V, T = np.asarray(V, np.float64), np.asarray(T, np.int64)
    C = V[T]
    n = np.cross(C[:, 1] - C[:, 0], C[:, 2] - C[:, 0])
    ln = np.linalg.norm(n, axis=1)
    up = np.flatnonzero((ln > 1e-9) & (n[:, 2] > ln * math.cos(math.radians(prm["wall_deg"]))))
    if not len(up):
        raise PackError("no roof")
    key = {}                                            # (corners by position: a shell may repeat a vertex)
    vid = np.array([key.setdefault(tuple(np.round(v, 3)), len(key)) for v in V.tolist()])
    edges = {}
    for t in up.tolist():
        a = vid[T[t]]
        for i in range(3):
            edges.setdefault((min(a[i], a[i - 1]), max(a[i], a[i - 1])), []).append(t)
    near = {t: set() for t in up.tolist()}
    for ts in edges.values():
        for t in ts:
            near[t].update(ts)
    left = set(up.tolist())
    out = []
    for seed in sorted(left, key=lambda t: (-n[t, 2], t)):
        if seed not in left:
            continue
        pl = np.array([-n[seed, 0], -n[seed, 1], float(n[seed] @ C[seed, 0])]) / n[seed, 2]
        group, todo = [], [seed]
        left.discard(seed)
        while todo:
            t = todo.pop()
            group.append(t)
            for u in sorted(near[t] & left):
                if np.abs(_z(pl, C[u][:, :2]) - C[u][:, 2]).max() <= prm["plane_tol_m"]:
                    left.discard(u)
                    todo.append(u)
        g = shapely.union_all([shapely.Polygon(C[t][:, :2]) for t in sorted(group)], grid_size=1e-3)
        pts = C[sorted(group)].reshape(-1, 3)
        fit = _plane_fit(pts)
        if np.abs(_z(fit, pts[:, :2]) - pts[:, 2]).max() <= prm["plane_tol_m"]:
            pl = fit
        out += [(pl, p) for p in _polygons(g)]
    return out


def _polygons(g):
    import shapely
    return [p for p in shapely.get_parts(g) if p.geom_type == "Polygon" and p.area > 1e-6] if not g.is_empty else []


def _cut_holes(p, depth=0):
    """p as hole-free polygons: cut through its largest hole's middle, across the hole's shorter way."""
    import shapely
    if not p.interiors:
        return [p]
    if depth > 16:
        raise PackError("too many holes")
    h = max((shapely.Polygon(r) for r in p.interiors), key=lambda q: (q.area, q.bounds))
    x0, y0, x1, y1 = p.bounds
    hx0, hy0, hx1, hy1 = h.bounds
    if hx1 - hx0 <= hy1 - hy0:
        c = (hx0 + hx1) / 2
        halves = shapely.box(x0 - 1, y0 - 1, c, y1 + 1), shapely.box(c, y0 - 1, x1 + 1, y1 + 1)
    else:
        c = (hy0 + hy1) / 2
        halves = shapely.box(x0 - 1, y0 - 1, x1 + 1, c), shapely.box(x0 - 1, c, x1 + 1, y1 + 1)
    return [r for b in halves for q in _polygons(p.intersection(b)) for r in _cut_holes(q, depth + 1)]


def _ring(poly):
    r = np.asarray(poly.exterior.coords, np.float64)[:-1, :2]
    a = np.sum(r[:, 0] * np.roll(r[:, 1], -1) - np.roll(r[:, 0], -1) * r[:, 1])
    r = r if a > 0 else r[::-1]
    return np.roll(r, -int(np.lexsort((r[:, 1], r[:, 0]))[0]), axis=0)      # (one starting corner: same bytes)


def parts_of(V, T, base, prm=P):
    """The parts of one shell, bottom to top: [{"ring" (k, 2) open, counter-clockwise, "bot", "top" m above base, "rise"
    m (0: flat), "down" unit vector down the slope or None}]."""
    import shapely
    faces = roof_faces(V, T, prm)
    solid = []                                          # (plane, hole-filled polygon) and what stands in each hole
    bottoms = [0.0] * len(faces)
    for i, (pl, poly) in enumerate(faces):
        keep = []
        for r in poly.interiors:
            h = shapely.Polygon(r)
            inside = [j for j, (_q, o) in enumerate(faces) if j != i and h.contains(o.representative_point())]
            covered = sum(shapely.Polygon(faces[j][1].exterior).intersection(h).area for j in inside)
            higher = all((_z(faces[j][0], c) - _z(pl, c)).min() >= -prm["hole_drop_m"]
                         for j in inside for c in [np.asarray(faces[j][1].exterior.coords)[:, :2]])
            if h.area >= prm["hole_fill_m2"] and not (inside and higher and covered >= 0.98 * h.area):
                keep.append(r)
                continue
            for j in inside:                            # (stands on this roof: the highest one under it wins)
                c = np.asarray(faces[j][1].exterior.coords)[:, :2]
                bottoms[j] = max(bottoms[j], float(_z(pl, c).min()) - base)
        solid.append((pl, shapely.Polygon(poly.exterior, keep)))
    parts = []
    for (pl, poly), bot in zip(solid, bottoms):
        for q in _cut_holes(poly):
            for s in _polygons(shapely.simplify(q, prm["simplify_m"])):
                if s.area < prm["min_part_m2"]:
                    continue
                r = _ring(s)
                z = _z(pl, r) - base
                lo, hi = float(z.min()), float(z.max())
                g = float(np.hypot(pl[0], pl[1]))
                c = s.centroid
                if hi - lo < prm["flat_rise_m"] or lo - bot < prm["min_wall_m"] or len(r) > prm["max_sloped_corners"]:
                    lo = hi = float(_z(pl, np.array([c.x, c.y]))) - base
                if hi - bot < 0.1:
                    continue
                parts.append({"ring": r, "bot": bot, "top": hi, "rise": hi - lo,
                              "down": None if hi == lo else np.array([-pl[0], -pl[1]]) / g})
    if not parts or len(parts) > prm["max_parts"]:
        raise PackError("no parts" if not parts else "too many parts")
    return sorted(parts, key=lambda p: (p["bot"], p["top"], p["ring"][0].tolist()))


def parts_surface(parts, xy):
    """The parts' roof height (m above base) at xy, as the reader draws it: a sloped part rises by "rise" against "down"
    over its own outline's extent that way. nan outside every part."""
    import shapely
    out = np.full(len(xy), np.nan)
    for p in parts:
        m = shapely.contains_xy(shapely.Polygon(p["ring"]), xy[:, 0], xy[:, 1])
        z = np.full(int(m.sum()), p["top"])
        if p["down"] is not None:
            t = -(p["ring"] @ p["down"])
            z = p["top"] - p["rise"] * (t.max() + xy[m] @ p["down"]) / max(float(t.max() - t.min()), 0.5)
        out[m] = np.fmax(out[m], z)
    return out


def check(parts, V, T, base, prm=P):
    """{"cover", "mae_m", "p95_m", "ok"} of the parts against the shell's own roof on a grid over its plan."""
    import shapely
    from . import lidar_shapes as LS
    V, T = np.asarray(V, np.float64), np.asarray(T, np.int64)
    x0, y0 = V[:, :2].min(axis=0)
    x1, y1 = V[:, :2].max(axis=0)
    s = prm["sample_m"]
    gx, gy = np.meshgrid(np.arange(x0 + s / 2, x1, s), np.arange(y0 + s / 2, y1, s))
    xy = np.c_[gx.ravel(), gy.ravel()]
    foot = shapely.union_all([p for _pl, p in roof_faces(V, T, prm)]).buffer(-0.05)      # (not the wall line itself)
    xy = xy[shapely.contains_xy(foot, xy[:, 0], xy[:, 1])]
    if not len(xy):
        return {"cover": 0.0, "mae_m": None, "p95_m": None, "ok": False}
    ref = LS._mesh_surface(V, T)(xy) - base
    got = parts_surface(parts, xy)
    m = np.isfinite(ref) & np.isfinite(got)
    cover = float(m.sum() / max(int(np.isfinite(ref).sum()), 1))
    if not m.any():
        return {"cover": cover, "mae_m": None, "p95_m": None, "ok": False}
    e = np.abs(got[m] - ref[m])
    mae, p95 = float(e.mean()), float(np.percentile(e, 95))
    return {"cover": cover, "mae_m": mae, "p95_m": p95,
            "ok": cover >= prm["A_min_cover"] and mae <= prm["A_max_mae_m"] and p95 <= prm["A_max_p95_m"]}


# ---- release frame -> lon / lat ----------------------------------------------------------------------------------------
def inverse(forward, lon0, lat0):
    """The inverse of forward(lon, lat) -> (n, 2) metres (furniture.georef's), by Newton steps from (lon0, lat0)."""
    def back(xy):
        xy = np.asarray(xy, np.float64).reshape(-1, 2)
        lon, lat = np.full(len(xy), float(lon0)), np.full(len(xy), float(lat0))
        h = 1e-5
        for _ in range(12):
            f = forward(lon, lat)
            d = xy - f
            if np.abs(d).max(initial=0.0) < 1e-3:
                return lon, lat
            jx, jy = (forward(lon + h, lat) - f) / h, (forward(lon, lat + h) - f) / h
            det = jx[:, 0] * jy[:, 1] - jy[:, 0] * jx[:, 1]
            lon = lon + (d[:, 0] * jy[:, 1] - jy[:, 0] * d[:, 1]) / det
            lat = lat + (jx[:, 0] * d[:, 1] - d[:, 0] * jx[:, 1]) / det
        raise PackError("release frame could not be inverted to lon/lat")
    return back


def frame_lonlat(frame):
    """Approximate (lon, lat) of a release frame's origin: the start of inverse()."""
    from compiler import coordinates as CO
    x, y, z = (float(v) * CO.Q for v in frame.origin_q)
    return math.degrees(math.atan2(y, x)), math.degrees(math.atan2(z, math.hypot(x, y) * (1.0 - WGS84_E2)))


def _metres_per_deg(lat):
    s = math.sin(math.radians(lat))
    w = math.sqrt(1.0 - WGS84_E2 * s * s)
    k = math.pi / 180.0
    return WGS84_A * math.cos(math.radians(lat)) / w * k, WGS84_A * (1.0 - WGS84_E2) / w ** 3 * k


def cell_of(lon, lat):
    n = 1 << ZOOM
    y = (0.5 - math.asinh(math.tan(math.radians(lat))) / (2 * math.pi)) * n
    return int((lon / 360.0 + 0.5) * n), int(y)


def record(parts, to_lonlat):
    """One building's record: integer lat/lon (1e-7 degree) and centimetres."""
    import shapely
    # (the reader joins a record to the map outline its point stands in, of about its area)
    foot = shapely.union_all([shapely.Polygon(p["ring"]).buffer(0.03, join_style="mitre") for p in parts])
    pt = max(_polygons(foot), key=lambda q: q.area).representative_point()
    lon, lat = to_lonlat([[pt.x, pt.y]])
    plat, plon = int(round(lat[0] / DEG)), int(round(lon[0] / DEG))
    me, mn = _metres_per_deg(float(lat[0]))
    out = []
    for p in parts:
        lo, la = to_lonlat(p["ring"])
        q = np.c_[np.rint(la / DEG).astype(np.int64) - plat, np.rint(lo / DEG).astype(np.int64) - plon]
        d = 0
        if p["down"] is not None:                       # (true north: through lon / lat, not the frame's own axes)
            c = p["ring"].mean(axis=0)
            lo2, la2 = to_lonlat(np.stack([c, c + 100.0 * p["down"]]))
            d = int(round(math.degrees(math.atan2((lo2[1] - lo2[0]) * me, (la2[1] - la2[0]) * mn)) * 100.0)) % 36000
        out.append({"q": q, "bot": int(round(p["bot"] * 100)), "top": int(round(p["top"] * 100)),
                    "rise": int(round(p["rise"] * 100)), "dir": d})
    return {"pt": (plat, plon), "area": float(foot.area), "parts": out, "cell": cell_of(plon * DEG, plat * DEG)}


# ---- shards ------------------------------------------------------------------------------------------------------------
def encode(recs):
    """The arrays of one cell's records (reader: o3eshapes.decode)."""
    ps = [p for r in recs for p in r["parts"]]
    return {"pt": np.array([r["pt"] for r in recs], np.int32).reshape(-1, 2),
            "area": np.array([r["area"] for r in recs], np.float32),
            "nparts": np.array([len(r["parts"]) for r in recs], np.uint16),
            "bot": np.array([p["bot"] for p in ps], np.int32), "top": np.array([p["top"] for p in ps], np.int32),
            "rise": np.array([p["rise"] for p in ps], np.int32), "dir": np.array([p["dir"] for p in ps], np.uint16),
            "pnv": np.array([len(p["q"]) for p in ps], np.uint16),
            "xy": np.concatenate([p["q"] for p in ps]).astype(np.int32)}


def shard_bytes(recs):
    b = io.BytesIO()
    np.savez_compressed(b, **encode(recs))
    return b.getvalue()


def _allowed(keys, sources):
    return bool(keys) and all(any(str(k[0]).startswith(s) for s in sources) for k in keys)


def pack(shells, keys, to_lonlat, sources=ALLOWED_SOURCES, prm=P):
    """({(x, y): [records]}, report) of {feature_id: (V, T, ...)}; keys: {feature_id: external_keys}."""
    cells, skipped, errs = {}, {}, []
    for fid in sorted(shells):
        V, T = shells[fid][:2]
        why = None
        if not _allowed(keys.get(fid) or [], sources):
            why = "outline source not allowed"
        else:
            base = float(np.asarray(V)[:, 2].min())
            try:
                parts = parts_of(V, T, base, prm)
                c = check(parts, V, T, base, prm)
                if not c["ok"]:
                    why = "parts do not reproduce the shell"
            except PackError as e:
                why = str(e)
        if why:
            skipped[why] = skipped.get(why, 0) + 1
            continue
        r = record(parts, to_lonlat)
        errs.append((c["mae_m"], c["p95_m"], len(parts), sum(p["rise"] > 0 for p in parts)))
        cells.setdefault(r["cell"], []).append(r)
    e = np.array(errs, np.float64).reshape(-1, 4)
    rep = {"shells": len(shells), "exported": len(errs), "skipped": dict(sorted(skipped.items()))}
    if len(e):
        rep.update({"parts": int(e[:, 2].sum()), "sloped_parts": int(e[:, 3].sum()),
                    "median_mae_m": round(float(np.median(e[:, 0])), 3), "max_p95_m": round(float(e[:, 1].max()), 3)})
    return cells, rep


def write(out, cells, rep, shapes_sha, credit, sources=ALLOWED_SOURCES, prm=P):
    """Write the shards, then manifest.json last (a folder without one is not a pack). OUT must be new or empty."""
    out = Path(out).resolve()
    repo = Path(__file__).resolve().parents[3]
    if out == repo or repo in out.parents:
        raise PackError("OUT is inside the repository: a pack is compiled geographic data, keep it outside")
    if not cells:
        raise PackError(f"nothing to export: {rep}")
    if not str(credit or "").strip():
        raise PackError("a pack needs its credit line")
    if out.exists() and any(out.iterdir()):
        raise PackError(f"{out} is not empty")
    table = {}
    for (x, y) in sorted(cells):
        b = shard_bytes(cells[(x, y)])
        d = out / str(ZOOM) / str(x)
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{y}.npz").write_bytes(b)
        table[f"{ZOOM}/{x}/{y}"] = {"buildings": len(cells[(x, y)]), "bytes": len(b),
                                    "sha256": hashlib.sha256(b).hexdigest()}
    doc = {"kind": KIND, "format": FORMAT, "built": shapes_sha[:12], "shapes_sha256": shapes_sha, "credit": credit.strip(),
           "outline_sources": sorted(sources), "coordinates": "WGS 84 lat/lon, 1e-7 degree",
           "heights": "cm above the building's own base", "params": prm, "report": rep, "cells": table}
    raw = (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode()
    (out / "manifest.json").write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser(prog="bne_pack", description="measured building shapes -> BeamNG.Earth building pack")
    ap.add_argument("--release", required=True)
    ap.add_argument("--shapes", required=True, help="building_shapes.json written by lidar_shapes.py run")
    ap.add_argument("--sha256", default=None, help="expected sha256 of the shapes file")
    ap.add_argument("--out", required=True, help="new or empty folder outside the repository")
    ap.add_argument("--credit", required=True, help="credit line of the lidar and outline sources")
    a = ap.parse_args(argv)
    from . import furniture, lidar_shapes as LS
    from .release import Release
    rel = Release(a.release)
    sha = hashlib.sha256(Path(a.shapes).read_bytes()).hexdigest()
    if a.sha256 and a.sha256 != sha:
        raise PackError("the shapes file is not the expected one")
    shells = LS.load_shapes(a.shapes, rel, sha)
    keys = {k: v[0] for k, v in LS.building_identity(rel).items()}
    _region, wgs, _epsg, label = furniture.georef(rel)
    cells, rep = pack(shells, keys, inverse(wgs, *frame_lonlat(rel.frame)))
    man = write(a.out, cells, rep, sha, a.credit)
    print(json.dumps({"manifest_sha256": man, "cells": len(cells), "georef": label, **rep}))


if __name__ == "__main__":
    if __package__ in (None, ""):
        for _p in (str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[3])):
            sys.path.insert(0, _p)
        from beamng import bne_pack as _m
        _m.main()
    else:
        main()
