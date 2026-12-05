"""Polygon meshing helpers (shapely/GEOS + numpy; no per-vertex Python loops).

All functions take RD-metre 2D shapely geometry and return (verts (n,3) float64 RD/NAP metres, tris (m,3) int64).
Triangulation: GEOS constrained Delaunay (shapely.constrained_delaunay_triangles), which honours holes.
Vertices are welded on a 1 mm lattice and emitted in sorted order, so output is independent of GEOS part order.

Conformity (ADR-reassessment 1a.5, construction obligation of the exact ownership gate): a level's surfaces are meshed
from ONE planar arrangement (conform_partition): every candidate boundary, every field grid line and the region ring
are noded together by GEOS snap-rounding on the 1 mm lattice and polygonized. Each face gets exactly one owner (lowest
precedence rank whose polygon covers most of the face, then checked against the source: check_owner_preservation),
so ownership is a partition by construction, and two faces that
share an edge share its exact vertex sequence, so their triangulations conform (no T-junctions, no rounding slivers).
"""
from __future__ import annotations

import numpy as np
import shapely

from .indexed import intersects_pairs

MESH_VERSION = "mesh@3"             # @3 (M1-fix): area-majority membership + fail-closed owner-preservation check
WELD_MM = 1.0
OWNER_EPS_MM = 2.0                  # declared owner-displacement bound of the 1 mm snap rounding (>= sqrt(2)/2 mm)


class OwnershipTransfer(ValueError):
    """A conformed face is owned contrary to the precedence-resolved source geometry by more than OWNER_EPS_MM."""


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


def grid_lines(bbox, cell: float):
    """Field grid lines x0 + i*cell, y0 + j*cell inside the region box (exact multiples on the 1 mm lattice)."""
    x0, y0, x1, y1 = bbox
    nx, ny = int(round((x1 - x0) / cell)), int(round((y1 - y0) / cell))
    xs, ys = x0 + np.arange(1, nx) * cell, y0 + np.arange(1, ny) * cell
    v = shapely.linestrings(np.stack([np.stack([xs, np.full(len(xs), y0)], 1), np.stack([xs, np.full(len(xs), y1)], 1)], 1))
    h = shapely.linestrings(np.stack([np.stack([np.full(len(ys), x0), ys], 1), np.stack([np.full(len(ys), x1), ys], 1)], 1))
    return np.concatenate([v, h])


def conform_partition(geoms, bbox, cell: float = 0.0, layers=(), extra_lines=()):
    """geoms: candidate polygons in precedence order (index = rank, lower wins). Returns (owner per face (-1 =
    unowned), faces) of ONE snap-rounded (1 mm) arrangement of all boundaries + grid lines (cell > 0) + the region
    ring, restricted to the region box. Every face lies inside one grid cell when cell > 0.
    extra_lines: further linework noded into the arrangement without owning anything (M2-a: elevated deck outlines in
    the level-0 arrangement, so no level-0 face straddles a deck outline)."""
    box = shapely.box(*bbox)
    geoms = np.asarray(geoms, dtype=object)
    lines = [shapely.boundary(box)]
    if len(geoms):
        lines.extend(shapely.get_parts(shapely.boundary(shapely.intersection(geoms, box))))
    for lay in layers:                    # further polygon layers (e.g. tunnel floors) share the SAME arrangement
        if len(lay):
            lines.extend(shapely.get_parts(shapely.boundary(shapely.intersection(np.asarray(lay, dtype=object), box))))
    ex = [g for g in extra_lines if g is not None and not g.is_empty]
    if ex:      # PERF-2: one vectorised call; same elementwise GEOS ops and part order as the former per-line loop
        parts = shapely.get_parts(shapely.intersection(np.asarray(ex, dtype=object), box))
        tid = shapely.get_type_id(parts)      # 1 LineString, 2 LinearRing, 5 MultiLineString
        lines.extend(parts[(tid == 1) | (tid == 2) | (tid == 5)])
    if cell > 0:
        lines.extend(grid_lines(bbox, cell))
    lines = np.array([g for g in lines if g is not None and not g.is_empty], dtype=object)
    noded = shapely.union_all(lines, grid_size=WELD_MM / 1000.0)
    faces = shapely.get_parts(shapely.polygonize(shapely.get_parts(noded)))
    faces = faces[shapely.area(faces) > 0]
    reps = shapely.point_on_surface(faces)
    inside = shapely.contains_xy(box, shapely.get_coordinates(reps)[:, 0], shapely.get_coordinates(reps)[:, 1])
    faces, reps = faces[inside], reps[inside]
    owner = _membership(geoms, faces)
    check_owner_preservation(geoms, owner, faces, bbox)
    order = np.lexsort((shapely.get_coordinates(reps)[:, 1], shapely.get_coordinates(reps)[:, 0]))
    if not layers:
        return owner[order], faces[order]
    lay_own = []
    for lay in layers:
        lay = np.asarray(lay, dtype=object)
        lo = _membership(lay, faces)
        check_owner_preservation(lay, lo, faces, bbox, coverage=False)
        lay_own.append(lo[order])
    return owner[order], faces[order], lay_own


def _membership(geoms, faces):
    """Owner per face = lowest rank whose (raw) source polygon covers MORE THAN HALF of the face's area; -1 if none.

    Why area, not a representative point (M1-R02): every face is bounded by snap-rounded images of source boundaries
    (each within sqrt(2)/2 mm of its source), and no image crosses a face. So inside a face the precedence-resolved
    source owner is uniform except within that displacement band and inside collapsed sub-mm rings. A single interior
    point can land in exactly such a collapsed ring (a 0.2 mm hole stole a 10,000 m^2 face) or in a band where the
    per-polygon snapping differs from the shared arrangement; the area majority is decided by the uniform interior.
    Cost: prepared `covers` for every candidate pair, an overlay only for faces cut by a source boundary."""
    owner = np.full(len(faces), -1, np.int64)
    if not len(geoms) or not len(faces):
        return owner
    geoms = np.asarray(geoms, dtype=object)
    fi, gi = intersects_pairs(geoms, faces)     # PERF-2: same pair set as STRtree(geoms).query(faces, "intersects")
    if not len(fi):
        return owner
    shapely.prepare(geoms)
    frac = np.ones(len(fi))
    cut = ~shapely.covers(geoms[gi], faces[fi])
    if cut.any():
        frac[cut] = shapely.area(shapely.intersection(faces[fi[cut]], geoms[gi[cut]])) / shapely.area(faces[fi[cut]])
    m = frac > 0.5
    fi, gi = fi[m], gi[m]
    o = np.lexsort((gi, fi))
    fi, gi = fi[o], gi[o]
    first = np.ones(len(fi), bool)
    first[1:] = fi[1:] != fi[:-1]
    owner[fi[first]] = gi[first]
    return owner


def check_owner_preservation(geoms, owner, faces, bbox, eps_mm: float = OWNER_EPS_MM, coverage: bool = True):
    """Fail-closed source-fidelity check of a conformed partition against the precedence-resolved source geometry
    (raw, unsnapped). With eps = eps_mm:
      (coverage) the faces tile the (snapped) region box (area sum; faces are disjoint by polygonization);
      (gain)     a face owned by i lies inside buffer(geom_i, eps);
      (rank)     no face owned by i (or unowned, i = -1) meets erode(geom_j, eps) for any j < i (or any j).
    Together: every point of the region is owned by an owner whose precedence-resolved source lies within ~eps, so
    rounding can move ownership only within an eps band of a source boundary, never transfer a face. Raises
    OwnershipTransfer listing the first offending faces."""
    geoms = np.asarray(geoms, dtype=object)
    owner = np.asarray(owner, np.int64)
    eps = eps_mm / 1000.0
    problems = []
    if coverage:
        box = shapely.set_precision(shapely.box(*bbox), WELD_MM / 1000.0)     # the region ring is snapped too
        tot = float(shapely.area(faces).sum()) if len(faces) else 0.0
        if abs(tot - box.area) > 1e-9 * box.area + 1e-12 * len(faces):
            problems.append(f"faces cover {tot!r} m^2 of the {box.area!r} m^2 region")
    if len(geoms) and len(faces):
        m = np.flatnonzero(owner >= 0)
        if len(m):
            grow = shapely.buffer(geoms, eps)
            shapely.prepare(grow)
            bad = m[~shapely.covers(grow[owner[m]], faces[m])]
            problems += [f"face {int(f)} owned by {int(owner[f])} extends > {eps_mm} mm outside its source"
                         for f in bad[:5]]
        shrink = shapely.buffer(geoms, -eps)
        live = np.flatnonzero(~shapely.is_empty(shrink))
        if len(live):
            fi, gj = intersects_pairs(shrink[live], faces)      # PERF-2: same pair set, large geometries prepared
            gj = live[gj]
            o = owner[fi]
            bad = (o < 0) | (gj < o)
            if bad.any():       # failure path: reproduce the original pair order so the message lists the same faces
                fi, gj = shapely.STRtree(shrink[live]).query(faces, predicate="intersects")
                gj = live[gj]
                o = owner[fi]
                bad = (o < 0) | (gj < o)
            problems += [f"face {int(f)} owned by {int(owner[f])} lies inside higher-precedence source {int(j)}"
                         for f, j in list(zip(fi[bad], gj[bad]))[:5]]
    if problems:
        raise OwnershipTransfer("owner preservation failed: " + "; ".join(problems))


def drape_faces(faces, z_fn):
    """Triangulate conforming faces (CDT per face, no Steiner points) and lift with z_fn(x, y)."""
    v2, tris = weld(_tri_coords(faces))
    z = z_fn(v2[:, 0], v2[:, 1]) if len(v2) else np.zeros(0)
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


def lattice_key(x, y):
    return np.rint(np.asarray(x) * (1000.0 / WELD_MM)).astype(np.int64), np.rint(np.asarray(y) * (1000.0 / WELD_MM)).astype(np.int64)


def _zipper(a2, b2, za, zb):
    """Triangles between two vertical columns (a2 with sorted levels za, b2 with zb), oriented like the quad
    (a_bot, b_bot, b_top), (a_bot, b_top, a_top). Every level of either column is a vertex: no T-junction on the
    shared vertical edge with a neighbouring wall that uses those levels."""
    va = [(a2[0], a2[1], z) for z in za]
    vb = [(b2[0], b2[1], z) for z in zb]
    tris, i, j = [], 0, 0
    while i < len(za) - 1 or j < len(zb) - 1:
        if j < len(zb) - 1 and (i == len(za) - 1 or zb[j + 1] <= za[i + 1]):
            tris.append((("a", i), ("b", j), ("b", j + 1)))
            j += 1
        else:
            tris.append((("a", i), ("b", j), ("a", i + 1)))
            i += 1
    verts = va + vb
    idx = {("a", k): k for k in range(len(va))}
    idx.update({("b", k): len(va) + k for k in range(len(vb))})
    return np.array(verts, np.float64), np.array([[idx[t[0]], idx[t[1]], idx[t[2]]] for t in tris], np.int64)


def walls(geom, z_top_fn, z_bot_fn, max_seg: float = 0.0, rings=None, levels=None):
    """Vertical quads along every ring edge (or along `rings`, a list of (k,2) polylines) between z_bot_fn(x,y) and
    z_top_fn(x,y) (both vectorised). Edges where top <= bottom are dropped. Returns verts3d, tris.
    levels: optional {lattice key (ix, iy): sorted z levels}: each wall column is split at every listed level strictly
    inside its own [bottom, top], so collinear walls of different owners meeting at a vertical edge conform."""
    vs, ts, base = [], [], 0
    if rings is None:                     # exterior CCW, holes CW: every wall faces out of its solid (party walls of
        geom = shapely.orient_polygons(geom)          # adjacent buildings are then opposite-facing, not coincident)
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
        if levels is not None:
            ka, kb = np.stack(lattice_key(a[:, 0], a[:, 1]), 1), np.stack(lattice_key(b[:, 0], b[:, 1]), 1)
            for k in range(n):
                cols = []
                for key, lo, hi in ((tuple(ka[k]), za_b[k], za_t[k]), (tuple(kb[k]), zb_b[k], zb_t[k])):
                    ex = [z for z in levels.get(key, ()) if lo < z < hi]
                    cols.append(sorted({float(lo), float(hi), *ex}))
                vv, tt = _zipper(a[k], b[k], cols[0], cols[1])
                vs.append(vv)
                ts.append(tt + base)
                base += len(vv)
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
