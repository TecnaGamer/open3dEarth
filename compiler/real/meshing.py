"""Polygon meshing helpers (shapely/GEOS + numpy; no per-vertex Python loops).

All functions take RD-metre 2D shapely geometry and return (verts (n,3) float64 RD/NAP metres, tris (m,3) int64).
Triangulation: GEOS constrained Delaunay (shapely.constrained_delaunay_triangles), which honours holes.
Vertices are welded on a 1 mm lattice and emitted in sorted order, so output is independent of GEOS part order.
"""
from __future__ import annotations

import numpy as np
import shapely

MESH_VERSION = "mesh@1"
WELD_MM = 1.0


def _tri_coords(geoms) -> np.ndarray:
    """Array of polygonal geometries -> (m,3,2) triangle corner coordinates (CDT per geometry)."""
    geoms = [g for g in np.atleast_1d(geoms) if g is not None and not g.is_empty and g.area > 0]
    if not geoms:
        return np.zeros((0, 3, 2))
    cdt = shapely.constrained_delaunay_triangles(np.array(geoms, dtype=object))
    parts = shapely.get_parts(cdt)
    parts = parts[shapely.get_type_id(parts) == 3]
    parts = parts[shapely.area(parts) > 1e-10]
    if not len(parts):
        return np.zeros((0, 3, 2))
    rings = shapely.get_exterior_ring(parts)
    n = shapely.get_num_coordinates(rings)
    if not np.all(n == 4):
        raise ValueError("CDT produced a non-triangle")
    return shapely.get_coordinates(rings).reshape(-1, 4, 2)[:, :3, :]


def weld(tri_xy: np.ndarray):
    """(m,3,2) -> (verts2d (n,2), tris (m,3)); welding on a 1 mm lattice, sorted vertex order, CCW triangles."""
    if not len(tri_xy):
        return np.zeros((0, 2)), np.zeros((0, 3), np.int64)
    q = np.rint(tri_xy.reshape(-1, 2) * (1000.0 / WELD_MM)).astype(np.int64)
    uniq, inv = np.unique(q, axis=0, return_inverse=True)
    tris = inv.reshape(-1, 3).astype(np.int64)
    v = uniq.astype(np.float64) * (WELD_MM / 1000.0)
    a, b, c = v[tris[:, 0]], v[tris[:, 1]], v[tris[:, 2]]
    cross = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    keep = cross != 0
    tris = tris[keep]
    cw = cross[keep] < 0
    tris[cw] = tris[cw][:, [0, 2, 1]]
    order = np.lexsort((tris[:, 2], tris[:, 1], tris[:, 0]))
    return v, tris[order]


def grid_pieces(poly, x0: float, y0: float, cell: float):
    """Split a polygon by the global field grid. Returns array of polygonal pieces (cells fully inside are boxes)."""
    minx, miny, maxx, maxy = poly.bounds
    i0, i1 = int(np.floor((minx - x0) / cell)), int(np.ceil((maxx - x0) / cell))
    j0, j1 = int(np.floor((miny - y0) / cell)), int(np.ceil((maxy - y0) / cell))
    ii, jj = np.meshgrid(np.arange(i0, i1), np.arange(j0, j1))
    ii, jj = ii.ravel(), jj.ravel()
    boxes = shapely.box(x0 + ii * cell, y0 + jj * cell, x0 + (ii + 1) * cell, y0 + (jj + 1) * cell)
    shapely.prepare(poly)
    inside = shapely.contains_properly(poly, boxes)
    cand = boxes[~inside & shapely.intersects(poly, boxes)]
    cut = shapely.intersection(cand, poly)
    cut = cut[~shapely.is_empty(cut)]
    return boxes[inside], cut


def drape(poly, field, z_fn=None):
    """Triangulate a polygon on the field grid; z = z_fn(x, y) (default field.sample). Returns verts3d, tris."""
    full, cut = grid_pieces(poly, field.x0, field.y0, field.cell)
    parts = []
    if len(full):
        c = shapely.get_coordinates(full).reshape(-1, 5, 2)          # box ring: (maxx,miny),(maxx,maxy),(minx,maxy),(minx,miny)
        parts.append(np.stack([c[:, 3], c[:, 0], c[:, 1]], axis=1))
        parts.append(np.stack([c[:, 3], c[:, 1], c[:, 2]], axis=1))
    if len(cut):
        parts.append(_tri_coords(cut))
    v2, tris = weld(np.concatenate(parts) if parts else np.zeros((0, 3, 2)))
    z = (z_fn or field.sample)(v2[:, 0], v2[:, 1]) if len(v2) else np.zeros(0)
    return np.column_stack([v2, z]), tris


def flat(poly, z: float):
    v2, tris = weld(_tri_coords([poly]))
    return np.column_stack([v2, np.full(len(v2), float(z))]), tris


def rings_of(geom):
    """All rings (exterior + interiors) of a polygonal geometry, as (k,2) arrays (closed: first == last)."""
    out = []
    for p in shapely.get_parts(geom):
        if p.geom_type != "Polygon" or p.is_empty:
            continue
        out.append(np.asarray(p.exterior.coords)[:, :2])
        out.extend(np.asarray(r.coords)[:, :2] for r in p.interiors)
    return out


def lines_of(geom):
    """All LineString coordinate arrays of a (multi)linear or mixed geometry (points/polygons ignored)."""
    out = []
    for p in shapely.get_parts(shapely.line_merge(shapely.union_all(
            [g for g in shapely.get_parts(geom) if g.geom_type in ("LineString", "LinearRing", "MultiLineString")]
    ))) if not geom.is_empty else []:
        if p.geom_type in ("LineString", "LinearRing") and len(p.coords) >= 2:
            out.append(np.asarray(p.coords)[:, :2])
    return out


def walls(geom, z_top_fn, z_bot_fn, max_seg: float = 0.0, rings=None):
    """Vertical quads along every ring edge (or along `rings`, a list of (k,2) polylines) between z_bot_fn(x,y) and
    z_top_fn(x,y) (both vectorised). Edges where top <= bottom are dropped. Returns verts3d, tris."""
    vs, ts, base = [], [], 0
    for r in (rings if rings is not None else rings_of(geom)):
        if max_seg > 0:
            r = np.asarray(shapely.segmentize(shapely.linestrings(r), max_seg).coords)[:, :2]
        a, b = r[:-1], r[1:]
        if not len(a):
            continue
        za_t, zb_t = z_top_fn(a[:, 0], a[:, 1]), z_top_fn(b[:, 0], b[:, 1])
        za_b, zb_b = z_bot_fn(a[:, 0], a[:, 1]), z_bot_fn(b[:, 0], b[:, 1])
        keep = (np.maximum(za_t - za_b, zb_t - zb_b) > 1e-3) & (np.hypot(*(b - a).T) > 1e-4)
        a, b, za_t, zb_t, za_b, zb_b = a[keep], b[keep], za_t[keep], zb_t[keep], za_b[keep], zb_b[keep]
        n = len(a)
        if not n:
            continue
        v = np.empty((n, 4, 3))
        v[:, 0, :2], v[:, 1, :2], v[:, 2, :2], v[:, 3, :2] = a, b, b, a
        v[:, 0, 2], v[:, 1, 2], v[:, 2, 2], v[:, 3, 2] = za_b, zb_b, zb_t, za_t
        idx = base + np.arange(n)[:, None] * 4
        ts.append(np.concatenate([idx + [0, 1, 2], idx + [0, 2, 3]]))
        vs.append(v.reshape(-1, 3))
        base += 4 * n
    if not vs:
        return np.zeros((0, 3)), np.zeros((0, 3), np.int64)
    return np.concatenate(vs), np.concatenate(ts).astype(np.int64)


def merge(*meshes):
    vs, ts, base = [], [], 0
    for v, t in meshes:
        if len(t):
            vs.append(v)
            ts.append(t + base)
            base += len(v)
    if not vs:
        return np.zeros((0, 3)), np.zeros((0, 3), np.int64)
    return np.concatenate(vs), np.concatenate(ts)
