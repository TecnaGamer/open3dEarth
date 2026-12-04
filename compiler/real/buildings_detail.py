"""M3-B detailed buildings: roofs re-meshed from evidence onto the scene footprint (design: DESIGN_M3B.md).

ONE mechanism (replaces the LoD1 flat top for eligible buildings): per block of buildings that share ring vertices, ONE
exact float noding of every footprint ring and every interior roof line (3D BAG LoD2.2 ridges / valleys / steps, or the
OSM roof:shape template) is polygonized. Each face takes one roof plane. Heights live per (face, vertex) in integer mm
and are made admissible for the exact ownership gate by monotone construction rules (every edit recorded):
  * within one building, values closer than T are one value (mean); at a vertex shared by 2+ buildings each building
    has one value (max of its faces there);
  * roof >= ground + T + 1 mm on every ring vertex (no fading step against draped level-0 owners);
  * an interior edge whose two planes cross is equalized to the max at both ends;
  * per owner pair: every shared vertex differs by > T with one sign, or the pair is equalized to the max (identical
    vertices). This is the 2T lattice rule of the LoD1 path generalized to sloped roofs (ADR-reassessment 1a.5).
The shell (roof CDT + exterior walls to the flat base + step walls) is checked closed above its base before it is
used; a block that fails any check keeps the LoD1 path (reported, never silently dropped).

Physical content only: the mesh is the PHYSICAL shell (collision comes from it). Facade detail is carried as
MATERIAL-LEVEL attributes (PROCEDURAL): no window/cornice geometry is emitted (no visual-only channel yet).
"""
from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass, field

import numpy as np
import shapely

from . import meshing
from ..ownership_exact import DEFAULT_POLICY

BD_VERSION = "buildings-detail@1"
_DBG = []                                # diagnosis only (O3E_BD_DEBUG)
STEP_EVIDENCE = {
    "roof-lod22-faces": "INFERS",       # 3D BAG LoD2.2 roof planes re-meshed on the BGT footprint (walls constructed)
    "roof-osm-shape": "INFERS",         # OSM roof:shape template on the oriented box (geometry inferred from a tag)
    "roof-construction-edit": "INFERS", # ground / crossing / owner-pair rules raised a roof vertex
}
T_MM = DEFAULT_POLICY.coincide_mm
VERTICAL_NZ = 0.17                       # |n_z| below this: a wall-like 3D BAG face (not a roof plane)
EXTEND_M = 3.0                           # interior roof lines ending on the 3D BAG outline are extended this far
MAX_ROUNDS = 50
FACADE_BAY_MM = 2400                     # ESTIMATE: window bay spacing of the procedural facade grid (MATERIAL-LEVEL)


@dataclass
class RoofFace:
    poly: object                         # plan polygon
    plane: tuple                         # (a, b, c): z = a x + b y + c (m)
    fid: str


@dataclass
class RoofModel:
    faces: list
    lines: list                          # interior roof lines (shapely LineStrings, plan)
    source: str                          # "3dbag_lod22" | "osm_roof_shape" | "flat"
    clamp: tuple | None = None           # (zlo, zhi) m
    attrs: dict = field(default_factory=dict)


def flat_model(z: float, source="flat") -> RoofModel:
    return RoofModel([RoofFace(None, (0.0, 0.0, float(z)), "flat")], [], source, None, {})


# ---- 3D BAG LoD2.2 ---------------------------------------------------------------------------------------------------
def _plane(P):
    """Newell normal + centroid of a 3D ring -> (a, b, c) with z = a x + b y + c, or None if wall-like."""
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    x1, y1, z1 = np.roll(x, -1), np.roll(y, -1), np.roll(z, -1)
    n = np.array([np.sum((y - y1) * (z + z1)), np.sum((z - z1) * (x + x1)), np.sum((x - x1) * (y + y1))])
    L = float(np.linalg.norm(n))
    if L == 0 or abs(n[2]) < VERTICAL_NZ * L:
        return None
    if n[2] < 0:
        n = -n
    c0 = P.mean(axis=0)
    a, b = -n[0] / n[2], -n[1] / n[2]
    return (float(a), float(b), float(c0[2] - a * c0[0] - b * c0[1]))


def _extend_ends(line, outline, d):
    """Extend a merged roof line at every end lying on the 3D BAG outline (within 5 cm), along its last segment."""
    c = np.asarray(line.coords)[:, :2]
    if len(c) < 2:
        return line
    out = [c]
    for end, prev in ((c[0], c[1]), (c[-1], c[-2])):
        if outline.distance(shapely.Point(end)) <= 0.05:
            v = end - prev
            n = float(np.hypot(*v))
            if n > 0:
                out.append(np.array([end, end + v / n * d]))
    if len(out) == 1:
        return line
    return shapely.union_all([shapely.LineString(s) for s in out])


def load_3dbag_lod22(path) -> dict:
    """3D BAG CityJSON pages -> {bag_id: RoofModel} from the LoD2.2 BuildingPart solid (RoofSurface faces only)."""
    out = {}
    for line in open(path, encoding="utf-8").read().splitlines():
        if not line.strip():
            continue
        page = json.loads(line)
        tr = page["metadata"]["transform"]
        s, t = np.array(tr["scale"], np.float64), np.array(tr["translate"], np.float64)
        for feat in page.get("features", []):
            V = np.asarray(feat["vertices"], np.float64) * s + t
            objs = feat["CityObjects"]
            for oid, o in sorted(objs.items()):
                if o.get("type") != "Building":
                    continue
                a = o.get("attributes", {})
                if a.get("eindregistratie") not in (None, ""):
                    continue
                parts = [c for c in o.get("children", []) if c in objs]
                faces, edges, polys = [], {}, []
                for pid in sorted(parts):
                    for g in objs[pid].get("geometry", []):
                        if g.get("lod") != "2.2" or g.get("type") != "Solid":
                            continue
                        sem = g.get("semantics") or {}
                        vals, surfs = (sem.get("values") or [[]])[0], sem.get("surfaces", [])
                        for i, surf in enumerate(g["boundaries"][0]):
                            if i >= len(vals) or vals[i] is None or surfs[vals[i]].get("type") != "RoofSurface":
                                continue
                            rings = [V[np.asarray(r, np.int64)] for r in surf]
                            pl = _plane(rings[0])
                            if pl is None:
                                continue
                            poly = shapely.make_valid(shapely.Polygon(rings[0][:, :2], [r[:, :2] for r in rings[1:]]))
                            poly = shapely.union_all([q for q in shapely.get_parts(poly) if q.geom_type == "Polygon"])
                            if poly.is_empty or poly.area < 1e-4:
                                continue
                            faces.append(RoofFace(poly, pl, f"{pid}:{i}"))
                            polys.append(poly)
                            for r in rings:
                                q = np.rint(r[:, :2] * 1000).astype(np.int64)
                                for k in range(len(q)):
                                    e = tuple(sorted((tuple(q[k]), tuple(q[(k + 1) % len(q)]))))
                                    if e[0] != e[1]:
                                        edges[e] = edges.get(e, 0) + 1
                if not faces:
                    continue
                outline = shapely.boundary(shapely.union_all(polys))
                inner = [shapely.LineString(np.array(e, np.float64) / 1000.0) for e, n in sorted(edges.items()) if n >= 2]
                lines = []
                if inner:
                    merged = shapely.line_merge(shapely.union_all(inner))
                    lines = [_extend_ends(m, outline, EXTEND_M) for m in shapely.get_parts(merged)]
                zs = [a.get("b3_h_dak_min"), a.get("b3_h_dak_max")]
                clamp = (float(zs[0]), float(zs[1])) if None not in zs else None
                attrs = {"bag3d_part_ids": ",".join(sorted(parts)),
                         "roof_type": str(a.get("b3_dak_type") or "unknown"),
                         "floors": a.get("b3_bouwlagen"),
                         "bag3d_rmse_lod22_mm": None if a.get("b3_rmse_lod22") is None else
                         int(round(float(a["b3_rmse_lod22"]) * 1000)),
                         "bag3d_pw_source": str(a.get("b3_pw_bron") or ""),
                         "bag3d_roof_faces": len(faces)}
                out[oid.rsplit(".", 1)[-1]] = RoofModel(faces, lines, "3dbag_lod22", clamp, attrs)
    return dict(sorted(out.items()))


# ---- OSM roof:shape templates ----------------------------------------------------------------------------------------
OSM_SHAPES = {"gabled": "gabled", "gambrel": "gabled", "hipped": "hipped", "half-hipped": "hipped",
              "mansard": "hipped", "pyramidal": "pyramidal", "skillion": "skillion", "flat": "flat"}
RECT_MIN = 0.80                          # footprint area / oriented box area for a template roof (else flat)


def osm_roof_model(geom, tags: dict, eave: float, ridge: float):
    """RoofModel from an OSM roof:shape on the oriented minimum box, or None (not tagged / not supported / not
    rectangular enough). eave/ridge are absolute heights (m)."""
    shape = OSM_SHAPES.get(str(tags.get("roof:shape", "")).strip())
    if shape is None or shape == "flat" or ridge - eave < 0.3:
        return None
    box = shapely.minimum_rotated_rectangle(geom)
    if box.area <= 0 or geom.area / box.area < RECT_MIN:
        return None
    c = np.asarray(box.exterior.coords)[:4]
    e0, e1 = c[1] - c[0], c[2] - c[1]
    if np.hypot(*e0) < np.hypot(*e1):             # u = long axis
        c = np.roll(c, -1, axis=0)
        e0, e1 = c[1] - c[0], c[2] - c[1]
    Lu, Lv = float(np.hypot(*e0)), float(np.hypot(*e1))
    u, v = e0 / Lu, e1 / Lv
    o = c[0]
    big = 2.0                                      # template overshoot beyond the box (the ring clips it)

    def P(su, sv):                                 # box-local (0..Lu, 0..Lv) -> plan
        return o + u * su + v * sv

    def plane_through(p0, z0, p1, z1, p2, z2):
        A = np.array([[p0[0], p0[1], 1.0], [p1[0], p1[1], 1.0], [p2[0], p2[1], 1.0]])
        return tuple(float(x) for x in np.linalg.solve(A, np.array([z0, z1, z2])))

    def poly(*pts):
        return shapely.Polygon([P(*q) for q in pts])
    h, m = Lv / 2.0, Lu / 2.0
    lo, hi = -big, Lu + big
    faces, lines = [], []
    if shape == "skillion":
        pl = plane_through(P(0, 0), ridge, P(Lu, 0), ridge, P(0, Lv), eave)
        faces = [RoofFace(poly((lo, -big), (hi, -big), (hi, Lv + big), (lo, Lv + big)), pl, "skillion")]
    elif shape == "gabled":
        pa = plane_through(P(0, 0), eave, P(Lu, 0), eave, P(0, h), ridge)
        pb = plane_through(P(0, Lv), eave, P(Lu, Lv), eave, P(0, h), ridge)
        faces = [RoofFace(poly((lo, -big), (hi, -big), (hi, h), (lo, h)), pa, "gable_a"),
                 RoofFace(poly((lo, h), (hi, h), (hi, Lv + big), (lo, Lv + big)), pb, "gable_b")]
        lines = [shapely.LineString([P(lo, h), P(hi, h)])]
    else:                                          # hipped / pyramidal: ridge from (h, h) to (Lu - h, h)
        r0, r1 = (min(h, m), max(Lu - h, m)) if shape == "hipped" else (m, m)
        pa = plane_through(P(0, 0), eave, P(Lu, 0), eave, P(r0, h), ridge)
        pb = plane_through(P(0, Lv), eave, P(Lu, Lv), eave, P(r0, h), ridge)
        pc = plane_through(P(0, 0), eave, P(0, Lv), eave, P(r0, h), ridge)
        pd = plane_through(P(Lu, 0), eave, P(Lu, Lv), eave, P(r1, h), ridge)
        k = big
        faces = [RoofFace(poly((-k, -k), (Lu + k, -k), (r1, h), (r0, h)), pa, "hip_a"),
                 RoofFace(poly((r0, h), (r1, h), (Lu + k, Lv + k), (-k, Lv + k)), pb, "hip_b"),
                 RoofFace(poly((-k, -k), (r0, h), (-k, Lv + k)), pc, "hip_c"),
                 RoofFace(poly((Lu + k, -k), (Lu + k, Lv + k), (r1, h)), pd, "hip_d")]
        segs = [[P(-k, -k), P(r0, h)], [P(-k, Lv + k), P(r0, h)], [P(Lu + k, -k), P(r1, h)], [P(Lu + k, Lv + k), P(r1, h)]]
        if r1 > r0:
            segs.append([P(r0, h), P(r1, h)])
        lines = [shapely.LineString(s) for s in segs]
    return RoofModel(faces, lines, "osm_roof_shape", (min(eave, ridge), max(eave, ridge)),
                     {"roof_template": shape, "roof_rect_permille": int(round(1000 * geom.area / box.area))})


# ---- block mesher ------------------------------------------------------------------------------------------------------
@dataclass
class Item:
    key: str
    geom: object                          # footprint (scene ring; plan m)
    base: float                           # flat base (m)
    model: RoofModel
    ground: object                        # vectorised (x, y) -> ground height on the ring (m)


@dataclass
class BuildingMesh:
    verts: np.ndarray
    tris: np.ndarray
    stats: dict


def _face_plane(model: RoofModel, rep):
    """Plane of the evidence face containing rep, else the nearest one (extension). Returns (plane, covered)."""
    best, bd = None, None
    for f in model.faces:
        if f.poly is None:
            return f.plane, True
        if shapely.contains_xy(f.poly, rep[0], rep[1]):
            return f.plane, True
        d = f.poly.distance(shapely.Point(rep))
        if bd is None or d < bd:
            best, bd = f.plane, d
    return best, False


def _cluster(vals, T):
    """Sorted integer mm values -> list of (members, value): gaps <= T join one cluster, value = rounded mean."""
    out, cur = [], [vals[0]]
    for z in vals[1:]:
        if z - cur[-1] <= T:
            cur.append(z)
        else:
            out.append(cur)
            cur = [z]
    out.append(cur)
    return [(c, int(round(sum(c) / len(c)))) for c in out]


RING_CLEAR_M = 0.25                      # interior roof lines keep this distance from the footprint ring


def ring_clear_lines(lines, geom, d=RING_CLEAR_M):
    """Interior roof lines clipped to the footprint and kept >= d from its ring, except a straight connector of
    length ~d from every cut end to the ring (snapped to an existing ring vertex within d). LOCAL-MEASURED (rot_d1):
    lines running within cm of the ring made thin faces whose step walls / near-vertical triangles lay within T of
    the neighbour's party wall, same-facing (gate DOUBLE_OWNERSHIP steep, building/building)."""
    if not lines:
        return []
    ring = shapely.boundary(geom)
    L = shapely.intersection(shapely.union_all(np.array(lines, dtype=object)), geom)
    L = shapely.difference(L, shapely.buffer(ring, d, quad_segs=4))
    out = []
    rv = shapely.get_coordinates(ring)
    for q in shapely.get_parts(L):
        if q.geom_type not in ("LineString", "LinearRing") or q.length < 1e-6:
            continue
        out.append(q)
        c = np.asarray(q.coords)[:, :2]
        for e in (c[0], c[-1]):
            pe = shapely.Point(e)
            if ring.distance(pe) > d * 1.01:
                continue                                   # a true interior end: polygonize drops danglers
            k = int(np.argmin(np.hypot(rv[:, 0] - e[0], rv[:, 1] - e[1])))
            if np.hypot(*(rv[k] - e)) <= 2 * d:
                tgt = rv[k]
            else:
                tgt = np.asarray(shapely.get_coordinates(ring.interpolate(ring.project(pe))))[0]
            if np.hypot(*(tgt - e)) > 1e-9:
                out.append(shapely.LineString([e, tgt]))
    return out


class BlockFail(ValueError):
    def __init__(self, msg, idx=None):
        super().__init__(msg)
        self.idx = idx                    # item index to demote to a flat top (None: the block falls back)


BLEND_W_M = 0.20                         # transition band width beside an internal roof step (min)
BLEND_SLOPE = 0.05                       # band width >= this x step height (keeps band triangles off "vertical")


def mesh_block(items: list, steps: str = "blend", _strips=None, _probe=False) -> dict:
    """items -> {index: BuildingMesh}. Raises BlockFail when the block cannot be made admissible / closed.
    steps: "blend" (default): every internal step edge gets a transition band on its lower side (width
    max(0.20 m, 0.05 x step), steep but not vertical); "demote": a building whose roof keeps an internal vertical
    step (two height clusters at one vertex) raises BlockFail(idx) (also applied after blending); "walls": steps are
    closed by vertical step walls. LOCAL-MEASURED (ber_d1): at a
    step the two up-facing roof edges share plan xy at different z; in the shipped quanta the up axis is tilted
    (<= ~3.5e-4 rad) and rounding moves them apart, so their projections overlap by um-mm slivers, which
    validate.geometry self_overlap_2p5d reports (floor 1e-6 m2)."""
    T = T_MM
    if steps == "blend" and _strips is None and not _probe:
        st = mesh_block(items, steps, _probe=True)
        return mesh_block(items, "demote", _strips=st)
    # 1. one exact float arrangement of every ring + every interior roof line clipped to its own footprint
    lines = []
    for i, it in enumerate(items):
        lines.extend(shapely.get_parts(shapely.boundary(it.geom)))
        if it.model.source == "3dbag_lod22":
            lines.extend(ring_clear_lines(it.model.lines, it.geom))
        else:                                       # template lines cross the ring transversally (box geometry)
            for ln in it.model.lines:
                lines.extend(q for q in shapely.get_parts(shapely.intersection(ln, it.geom))
                             if q.geom_type in ("LineString", "MultiLineString") and q.length > 1e-6)
        for sp in (_strips or {}).get(i, []):
            lines.extend(q for q in shapely.get_parts(shapely.boundary(sp)) if not q.is_empty)
    noded = shapely.union_all(np.array(lines, dtype=object))
    faces = shapely.get_parts(shapely.polygonize(shapely.get_parts(noded)))
    faces = faces[shapely.area(faces) > 0]
    faces = shapely.orient_polygons(faces)
    reps = shapely.get_coordinates(shapely.point_on_surface(faces))
    order = np.lexsort((reps[:, 1], reps[:, 0]))
    faces, reps = faces[order], reps[order]
    owner = np.full(len(faces), -1)
    for i, it in enumerate(items):
        m = shapely.contains_xy(it.geom, reps[:, 0], reps[:, 1])
        owner[m & (owner < 0)] = i
    area_by = np.zeros(len(items))
    for i in range(len(items)):
        area_by[i] = float(shapely.area(faces[owner == i]).sum()) if np.any(owner == i) else 0.0
    for i, it in enumerate(items):
        if abs(area_by[i] - it.geom.area) > max(1e-6, 1e-9 * it.geom.area):
            raise BlockFail(f"{it.key}: arrangement faces do not partition the footprint "
                            f"({area_by[i]:.6f} vs {it.geom.area:.6f} m2)")
    # 2. vertices (exact float xy), face rings, plane z per (face, vertex) in integer mm
    vid, xy = {}, []

    def vix(p):
        k = (float(p[0]), float(p[1]))
        j = vid.get(k)
        if j is None:
            j = vid[k] = len(xy)
            xy.append(k)
        return j
    F = []                                       # (item, rings [[vids]], plane, covered)
    uncovered = np.zeros(len(items))
    blend = []
    strip_u = {i: shapely.union_all(np.array(v, dtype=object)) for i, v in (_strips or {}).items() if v}
    for fi in np.flatnonzero(owner >= 0):
        it = items[owner[fi]]
        su = strip_u.get(int(owner[fi]))
        blend.append(su is not None and bool(shapely.contains_xy(su, reps[fi][0], reps[fi][1])))
        pl, cov = _face_plane(it.model, reps[fi])
        if not cov:
            uncovered[owner[fi]] += faces[fi].area
        rings = [[vix(p) for p in np.asarray(r.coords)[:-1]] for r in [faces[fi].exterior, *faces[fi].interiors]]
        F.append((int(owner[fi]), rings, pl, cov, faces[fi]))
    XY = np.asarray(xy, np.float64)
    z0 = {}                                       # (face, v) -> source mm (before construction rules)
    for f, (i, rings, pl, cov, _) in enumerate(F):
        clamp = items[i].model.clamp
        for r in rings:
            for v in r:
                z = pl[0] * XY[v, 0] + pl[1] * XY[v, 1] + pl[2]
                if clamp is not None:
                    z = min(max(z, clamp[0]), clamp[1])
                z0[(f, v)] = int(round(z * 1000.0))
    if any(blend):                                # band faces: each vertex takes the highest non-band plane there
        nb = {}
        for f, (i, rings, *_r) in enumerate(F):
            if not blend[f]:
                for r in rings:
                    for v in r:
                        nb[(i, v)] = max(nb.get((i, v), -10 ** 12), z0[(f, v)])
        for f, (i, rings, *_r) in enumerate(F):
            if blend[f]:
                for r in rings:
                    for v in r:
                        if (i, v) in nb:
                            z0[(f, v)] = nb[(i, v)]
    # directed edges -> face; item of each vertex
    dedge = {}
    vitems = {}
    for f, (i, rings, *_r) in enumerate(F):
        for r in rings:
            for k in range(len(r)):
                a, b = r[k], r[(k + 1) % len(r)]
                if (a, b) in dedge:
                    raise BlockFail("duplicate directed edge")
                dedge[(a, b)] = f
                vitems.setdefault(a, set()).add(i)
    if _probe:
        return _strips_from(items, F, z0, dedge, XY, T)
    # 3. clusters: per (item, v) a list of cluster values; face -> cluster index
    fv = {}                                       # (item, v) -> list of faces
    for (f, v) in z0:
        fv.setdefault((F[f][0], v), []).append(f)
    cl_val, cl_of = {}, {}                        # (item, v) -> [values]; (face, v) -> cluster index
    for (i, v), fs in sorted(fv.items()):
        fs = sorted(fs)
        vals = sorted(z0[(f, v)] for f in fs)
        if len(vitems[v]) > 1:
            cs = [(vals, max(vals))]
        else:
            cs = _cluster(vals, T)
        cl_val[(i, v)] = [c[1] for c in cs]
        for f in fs:
            z = z0[(f, v)]
            cl_of[(f, v)] = next(k for k, (mem, _) in enumerate(cs) if mem[0] <= z <= mem[-1])

    def zf(f, v):
        return cl_val[(F[f][0], v)][cl_of[(f, v)]]

    def raise_to(i, v, k, z):
        vals = cl_val[(i, v)]
        if z <= vals[k]:
            return False
        vals[k] = z
        # re-merge clusters that came within T (value = max), keep face -> cluster mapping
        idx = sorted(range(len(vals)), key=lambda j: vals[j])
        groups, cur = [], [idx[0]]
        for j in idx[1:]:
            if vals[j] - vals[cur[-1]] <= T:
                cur.append(j)
            else:
                groups.append(cur)
                cur = [j]
        groups.append(cur)
        if len(groups) < len(vals):
            newv = [max(vals[j] for j in g) for g in groups]
            remap = {j: gi for gi, g in enumerate(groups) for j in g}
            cl_val[(i, v)] = newv
            for f in fv[(i, v)]:
                cl_of[(f, v)] = remap[cl_of[(f, v)]]
        return True
    # exterior (ring) vertices per item, ground floor per vertex (mm)
    ring_v = {}
    for (a, b), f in dedge.items():
        g = dedge.get((b, a))
        if g is None or F[g][0] != F[f][0]:
            ring_v.setdefault(F[f][0], set()).update((a, b))
    gmin = {}
    for i, vs in ring_v.items():
        vs = sorted(vs)
        g = items[i].ground(XY[vs, 0], XY[vs, 1])
        for v, gz in zip(vs, g):
            gmin[(i, v)] = int(math.ceil(float(gz) * 1000.0 - 1e-9)) + T + 1
    shared = {}                                   # item pair -> sorted shared vertices
    for v, its in vitems.items():
        its = sorted(its)
        for x in range(len(its)):
            for y in range(x + 1, len(its)):
                shared.setdefault((its[x], its[y]), []).append(v)
    counts = {"ground": 0, "crossing": 0, "pair": 0}
    for rnd in range(MAX_ROUNDS):
        changed = False
        for (i, v), need in sorted(gmin.items()):
            for k in range(len(cl_val[(i, v)])):
                if k < len(cl_val[(i, v)]) and cl_val[(i, v)][k] < need:
                    raise_to(i, v, k, need)
                    counts["ground"] += 1
                    changed = True
        for (a, b), f in sorted(dedge.items()):
            g = dedge.get((b, a))
            if g is None or F[g][0] != F[f][0] or f > g:
                continue
            da, db = zf(f, a) - zf(g, a), zf(f, b) - zf(g, b)
            if da * db < 0:
                i = F[f][0]
                for v in (a, b):
                    top = max(zf(f, v), zf(g, v))
                    raise_to(i, v, cl_of[(f, v)], top)
                    raise_to(i, v, cl_of[(g, v)], top)
                counts["crossing"] += 1
                changed = True
        for (p, q), vs in sorted(shared.items()):
            d = [cl_val[(p, v)][0] - cl_val[(q, v)][0] for v in vs]
            if all(x == 0 for x in d) or all(x > T for x in d) or all(x < -T for x in d):
                continue
            # cheapest monotone resolution (total raise): equalize to the max, or lift one owner > T above the other
            zp = [cl_val[(p, v)][0] for v in vs]
            zq = [cl_val[(q, v)][0] for v in vs]
            c_eq = sum(max(a, b) * 2 - a - b for a, b in zip(zp, zq))
            c_p = sum(max(0, b + T + 1 - a) for a, b in zip(zp, zq))
            c_q = sum(max(0, a + T + 1 - b) for a, b in zip(zp, zq))
            best = min((c_eq, 0), (c_p, 1), (c_q, 2))[1]
            for v, a, b in zip(vs, zp, zq):
                if best == 0:
                    raise_to(p, v, 0, max(a, b))
                    raise_to(q, v, 0, max(a, b))
                elif best == 1:
                    raise_to(p, v, 0, max(a, b + T + 1))
                else:
                    raise_to(q, v, 0, max(b, a + T + 1))
            counts["pair"] += 1
            changed = True
        if not changed:
            break
    else:
        raise BlockFail("construction rules did not converge")
    if steps == "demote":
        for (i, v), vals in sorted(cl_val.items()):
            if len(vals) > 1 and items[i].model.source != "flat_demoted":
                fs = sorted(fv[(i, v)])
                raise BlockFail(f"{items[i].key}: internal roof step at a vertex ({len(vals)} heights) "
                                f"[{XY[v, 0]:.3f},{XY[v, 1]:.3f} {vals} faces {[(f, blend[f], z0[(f, v)]) for f in fs]}"
                                f" ring {v in ring_v.get(i, ())}]", i)
    # 4. column levels per vertex over the whole block
    levels = {}
    for (i, v), vals in cl_val.items():
        levels.setdefault(v, set()).update(vals)
    for i, vs in ring_v.items():
        b = int(round(items[i].base * 1000.0))
        for v in vs:
            levels.setdefault(v, set()).add(b)
    levels = {v: sorted(s) for v, s in levels.items()}

    def column(v, lo, hi):
        return [lo] + [z for z in levels[v] if lo < z < hi] + [hi] if hi > lo else [lo]
    # 5. per item: roof CDT + walls
    out = {}
    tri_faces = {}
    for f, (i, rings, pl, cov, poly) in enumerate(F):
        tri_faces.setdefault(i, []).append(f)
    for i, it in enumerate(items):
        base_mm = int(round(it.base * 1000.0))
        V, Tt, vmap = [], [], {}

        def vi(v, z_mm):
            k = (v, z_mm)
            j = vmap.get(k)
            if j is None:
                j = vmap[k] = len(V)
                V.append((XY[v, 0], XY[v, 1], z_mm / 1000.0))
            return j
        fl = tri_faces.get(i, [])
        cdt = shapely.constrained_delaunay_triangles(shapely.normalize(np.array([F[f][4] for f in fl], dtype=object))) \
            if fl else []      # normalized rings: the CDT of co-circular points does not depend on the ring start
        for f, tri in zip(fl, cdt):
            parts = shapely.get_parts(tri)
            for tg in parts:
                c = np.asarray(tg.exterior.coords)[:3]
                ids = []
                for p in c:
                    v = vid.get((float(p[0]), float(p[1])))
                    if v is None:
                        raise BlockFail("CDT moved a vertex")
                    ids.append(v)
                cr = (c[1, 0] - c[0, 0]) * (c[2, 1] - c[0, 1]) - (c[1, 1] - c[0, 1]) * (c[2, 0] - c[0, 0])
                if cr == 0:
                    continue
                if cr < 0:
                    ids = [ids[0], ids[2], ids[1]]
                tz = [zf(f, v) for v in ids]
                P3 = np.column_stack([XY[ids], np.asarray(tz, np.float64) / 1000.0])
                n3 = np.cross(P3[1] - P3[0], P3[2] - P3[0])
                if abs(n3[2]) < VERTICAL_NZ * np.linalg.norm(n3) and not blend[f]:
                    # no evidence plane is this steep (planes need |n_z| >= 0.17): an edit made it; LOCAL-MEASURED
                    # (rot_d2): such near-vertical roof slivers lie within T of the neighbour's party wall, same-facing
                    raise BlockFail(f"{it.key}: construction edit made a near-vertical roof triangle", i)
                Tt.append([vi(v, z) for v, z in zip(ids, tz)])
        for f in fl:
            for r in F[f][1]:
                for k in range(len(r)):
                    a, b = r[k], r[(k + 1) % len(r)]
                    g = dedge.get((b, a))
                    if g is not None and F[g][0] == i:
                        ta, tb, ba, bb = zf(f, a), zf(f, b), zf(g, a), zf(g, b)
                        if not (ta >= ba and tb >= bb and (ta > ba or tb > bb)):
                            continue                       # the higher face (or nobody) emits this step wall
                    else:
                        ta, tb, ba, bb = zf(f, a), zf(f, b), base_mm, base_mm
                    ca, cb = column(a, ba, ta), column(b, bb, tb)
                    if len(ca) == 1 and len(cb) == 1:
                        continue
                    wv, wt = meshing._zipper(XY[a], XY[b], ca, cb)
                    ids = [vi(a if k2 < len(ca) else b, int(round(p[2]))) for k2, p in enumerate(wv)]   # columns in mm
                    for t3 in wt:
                        Tt.append([ids[t3[0]], ids[t3[1]], ids[t3[2]]])
        Va, Ta = _canonical(np.asarray(V, np.float64), np.asarray(Tt, np.int64))
        _check_shell(Va, Ta, base_mm / 1000.0, it.key)
        n_e = int(round(sum(abs(cl_val[(i, v)][cl_of[(f, v)]] - z0[(f, v)]) > T // 2 for f in fl
                            for r in F[f][1] for v in r)))
        e_max = max([abs(zf(f, v) - z0[(f, v)]) for f in fl for r in F[f][1] for v in r] or [0])
        out[i] = BuildingMesh(Va, Ta, {
            "roof_pieces": len(fl), "roof_uncovered_mm2": int(round(uncovered[i] * 1e6)),
            "roof_edit_max_mm": int(e_max), "roof_edit_vertices": n_e,
            "roof_rule_counts": f"ground:{counts['ground']};crossing:{counts['crossing']};pair:{counts['pair']}",
            "roof_mm": int(max(z for (_, z) in vmap)) if vmap else base_mm, "rounds": rnd + 1})
    return out


def _strips_from(items, F, z0, dedge, XY, T):
    """Transition bands: per building, the internal step edges (two faces of the same building differing by > T at
    an end, the same one higher at both ends) taken in the LOWER face's ring direction (its interior on the left),
    merged, single-sided buffered to the left by max(BLEND_W_M, BLEND_SLOPE x step) and clipped to that face."""
    segs = {}
    for (a, b), g in dedge.items():
        f = dedge.get((b, a))
        if f is None or F[f][0] != F[g][0]:
            continue
        da, db = z0[(f, a)] - z0[(g, a)], z0[(f, b)] - z0[(g, b)]
        if da >= 0 and db >= 0 and max(da, db) > T:
            segs.setdefault((F[g][0], g), []).append((shapely.LineString([XY[a], XY[b]]), max(da, db)))
    out = {}
    for (i, g), sl in sorted(segs.items()):
        w = max(BLEND_W_M, BLEND_SLOPE * max(d for _, d in sl) / 1000.0)
        merged = shapely.line_merge(shapely.union_all([l for l, _ in sl]), directed=True)
        band = shapely.union_all([shapely.buffer(m, w, single_sided=True, cap_style="flat", join_style="mitre")
                                  for m in shapely.get_parts(merged)])
        band = shapely.intersection(band, F[g][4])
        band = shapely.union_all([q for q in shapely.get_parts(band) if q.geom_type == "Polygon" and q.area > 1e-4])
        if not band.is_empty:
            out.setdefault(i, []).append(band)
    return out


def _canonical(V, T):
    """Order-independent mesh: vertices sorted (x, y, z), each triangle rotated to start at its smallest index
    (orientation kept), triangles sorted."""
    o = np.lexsort((V[:, 2], V[:, 1], V[:, 0]))
    inv = np.empty(len(o), np.int64)
    inv[o] = np.arange(len(o))
    T = inv[T]
    r = np.argmin(T, axis=1)
    T = np.stack([T[np.arange(len(T)), r], T[np.arange(len(T)), (r + 1) % 3], T[np.arange(len(T)), (r + 2) % 3]], 1)
    T = T[np.lexsort((T[:, 2], T[:, 1], T[:, 0]))]
    return V[o], T


def _check_shell(V, T, base, key):
    """Fail closed: every edge above the base is shared by exactly two triangles with opposite orientation, no
    zero-area triangle, roof triangles face up (2.5D, by CDT)."""
    if not len(T):
        raise BlockFail(f"{key}: empty mesh")
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    n = np.cross(b - a, c - a)
    if np.any(np.linalg.norm(n, axis=1) == 0):
        raise BlockFail(f"{key}: zero-area triangle")
    e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    und = np.sort(e, axis=1)
    sign = np.where(e[:, 0] < e[:, 1], 1, -1)
    u, inv, cnt = np.unique(und, axis=0, return_inverse=True, return_counts=True)
    ssum = np.zeros(len(u), np.int64)
    np.add.at(ssum, inv.ravel(), sign)
    zb = np.maximum(V[u[:, 0], 2], V[u[:, 1], 2]) - base
    bad = ((cnt != 2) | (ssum != 0)) & (zb > 1e-6)
    bnd_base = (cnt == 1) & (zb <= 1e-6)
    if np.any(bad) or np.any(cnt > 2):
        raise BlockFail(f"{key}: shell open/non-manifold above base ({int(bad.sum())} edges)")
    if not np.any(bnd_base):
        raise BlockFail(f"{key}: no base ring")


# ---- region integration -------------------------------------------------------------------------------------------------
def blocks_of(geoms: list, protected_keys) -> tuple:
    """Union-find of footprints sharing a lattice vertex. Returns (blocks [list of indices], excluded block count)."""
    keys = []
    for g in geoms:
        ring = np.concatenate(meshing.rings_of(g))
        kx, ky = meshing.lattice_key(ring[:, 0], ring[:, 1])
        keys.append(set(zip(kx.tolist(), ky.tolist())))
    parent = list(range(len(geoms)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    by_key = {}
    for i, ks in enumerate(keys):
        for k in ks:
            j = by_key.setdefault(k, i)
            if j != i:
                ri, rj = find(i), find(j)
                if ri != rj:
                    parent[max(ri, rj)] = min(ri, rj)
    groups = {}
    for i in range(len(geoms)):
        groups.setdefault(find(i), []).append(i)
    blocks, excluded = [], []
    for r in sorted(groups):
        g = groups[r]
        if any(k in protected_keys for i in g for k in keys[i]):
            excluded.append(g)
        else:
            blocks.append(g)
    return blocks, excluded


def _ring_keys(geoms):
    out = set()
    for g in geoms:
        for r in meshing.rings_of(g):
            kx, ky = meshing.lattice_key(r[:, 0], r[:, 1])
            out.update(zip(kx.tolist(), ky.tolist()))
    return out


def semantics_nl(model: RoofModel | None, base: float, roof_mm: int) -> dict:
    """Living-world semantics with one kind per property (OBSERVED / INFERRED / PROCEDURAL / UNKNOWN)."""
    a = model.attrs if model is not None and model.source == "3dbag_lod22" else {}
    floors = a.get("floors")
    out = {"usage": "unknown", "usage_kind": "UNKNOWN",                       # BAG gebruiksdoel not ingested
           "roof_type": a.get("roof_type", "unknown"), "roof_type_kind": "OBSERVED" if a else "UNKNOWN",
           "roof_material_class": "unknown", "roof_material_kind": "UNKNOWN",
           "content_class": "PHYSICAL"}
    if isinstance(floors, int) and floors > 0:
        out.update(floors=floors, floors_kind="INFERRED")                    # 3D BAG estimate from height
    out.update(_facade(base, roof_mm, floors if isinstance(floors, int) and floors > 0 else None))
    for k in ("bag3d_part_ids", "bag3d_rmse_lod22_mm", "bag3d_pw_source", "bag3d_roof_faces"):
        if a.get(k) is not None:
            out[k] = a[k]
    return out


def _facade(base, roof_mm, floors):
    h = roof_mm - int(round(base * 1000.0))
    n = floors if floors else max(1, int(h // 3000))
    return {"facade_model": "window_grid@1", "facade_kind": "PROCEDURAL", "facade_content_class": "MATERIAL-LEVEL",
            "facade_storey_mm": int(h // n) if n else h, "facade_bay_mm": FACADE_BAY_MM,
            "emissive_regions": "window_grid_placeholder", "emissive_kind": "PROCEDURAL"}


def mesh_block_demoting(items, mods, flat_top):
    """mesh_block; a building whose edited roof became near-vertical is demoted to its flat LoD1 top (on the 2T
    lattice, admissible against every flat neighbour) and the block is re-meshed. Returns (result, demoted keys)."""
    demoted = []
    while True:
        try:
            return mesh_block(items), demoted
        except BlockFail as e:
            i = e.idx
            if i is None or mods[i] is None:
                raise
            items[i] = Item(items[i].key, items[i].geom, items[i].base, flat_model(flat_top[i], "flat_demoted"),
                            items[i].ground)
            mods[i] = None
            demoted.append((items[i].key, str(e).split(": ", 1)[-1].split(" (")[0]))
            if os.environ.get("O3E_BD_DEBUG"):
                _DBG.append(str(e)[:400])


def plan_scene_nl(scene, L0, plans) -> dict:
    """Rotterdam: {id(p): (BuildingMesh, RoofModel | None)} for eligible blocks; report in scene.report['building_detail']."""
    path = scene.inputs["3dbag_pand"].path
    models = load_3dbag_lod22(path)
    cand, prot = [], []
    for p in L0:
        if p.inp == "bgt_pand":
            pl = plans.get(id(p))
            if pl is None or "parts" in pl or scene.deck_ceiling(p.geom) is not None:
                prot.append(p.geom)
            else:
                cand.append(p)
        elif p.inp == "bgt_overbruggingsdeel":
            prot.append(p.geom)
    blocks, excluded = blocks_of([p.geom for p in cand], _ring_keys(prot))
    out, rep = {}, {"version": BD_VERSION, "blocks": 0, "buildings": 0, "excluded_blocks_touching_protected": len(excluded),
                    "excluded_buildings": sum(len(g) for g in excluded), "failed_blocks": [], "lod22": 0, "flat": 0}
    for g in blocks:
        items, mods = [], []
        for j in g:
            p = cand[j]
            pl = plans[id(p)]
            bag = p.rec.props.get("bag_pnd", "")
            m = models.get(bag) if bag else None
            mods.append(m)
            items.append(Item(p.rec.key, p.geom, pl["base"], m if m is not None else flat_model(pl["top"]),
                              _ground_fn(scene, p.geom)))
        try:
            orig = list(mods)
            res, dem = mesh_block_demoting(items, mods, [plans[id(cand[j])]["top"] for j in g])
        except BlockFail as e:
            rep["failed_blocks"].append({"keys": [it.key for it in items][:5], "n": len(items), "why": str(e)[:160]})
            continue
        rep["blocks"] += 1
        rep["demoted_to_flat"] = rep.get("demoted_to_flat", 0) + len(dem)
        for _k, why in dem:
            rep.setdefault("demote_reasons", {})[why] = rep.setdefault("demote_reasons", {}).get(why, 0) + 1
        for k, j in enumerate(g):
            out[id(cand[j])] = (res[k], mods[k], orig[k])
            rep["buildings"] += 1
            rep["lod22" if mods[k] is not None else "flat"] += 1
    scene.report["building_detail"] = rep
    return out


def _ground_fn(scene, geom):
    wet = not scene.water_union.is_empty and shapely.intersects(scene.water_union, geom.buffer(0.01))

    def g(x, y):
        z = scene.ground_z(np.asarray(x, np.float64), np.asarray(y, np.float64))
        return np.maximum(z, scene.wl) if wet else z
    return g


def wall_levels(detail: dict) -> dict:
    """Lattice key -> levels of every detailed building vertex (so LoD1 walls sharing a key would conform)."""
    lv = {}
    for bm, *_m in detail.values():
        kx, ky = meshing.lattice_key(bm.verts[:, 0], bm.verts[:, 1])
        for k, z in zip(zip(kx.tolist(), ky.tolist()), bm.verts[:, 2].tolist()):
            lv.setdefault(k, set()).add(z)
    return lv


def emit_nl(scene, p, attrs, dtm_prov, plan, detail):
    """Emit one detailed Rotterdam building (feature key = BGT key, as the LoD1 path)."""
    from .scene import combine_prov
    from ..observations import Kind, meet
    bm, model, orig = detail
    r = p.rec
    st = dict(bm.stats)
    roof_mm = st.pop("roof_mm")
    extra = [dtm_prov]
    h = plan.get("h")
    if h is not None:
        attrs.update(bag3d_h_maaiveld_mm=h.h_ground_mm, bag3d_h_dak_70p_mm=h.h_roof70_mm, bag3d_h_dak_max_mm=h.h_roofmax_mm)
    steps = ()
    if model is not None:
        extra.append(scene.inputs["3dbag_pand"].provenance(steps=("roof-lod22-faces@1",)))
        steps = ("roof-lod22-faces@1",)
        rule = "3dbag_lod22_roof_faces"
    else:
        steps = ("extrude-lod1@1",)
        rule = plan["rule"] + ("+detail_flat_demoted" if orig is not None else "+detail_block_flat")
    if st["roof_edit_vertices"]:
        steps += ("roof-construction-edit@1",)
    attrs.update(material="building", z_rule=rule, base_mm=int(round(plan["base"] * 1000)), roof_mm=roof_mm,
                 lod="LoD2.2 roof from 3D BAG faces on the BGT footprint" if model is not None else
                 ("LoD1-like flat top (demoted: its LoD2.2 roof needed a near-vertical edit)" if orig is not None
                  else "LoD1-like flat top (no 3D BAG LoD2.2 match) in a detailed block"),
                 detail_version=BD_VERSION, **st)
    attrs.update(semantics_nl(orig, plan["base"], roof_mm))
    covered = model is not None and st["roof_uncovered_mm2"] <= 0.05 * p.geom.area * 1e6
    hk = Kind.OBSERVED if (covered and st["roof_edit_vertices"] == 0) else Kind.INFERRED
    fpk = scene.footprint_kind(p)
    asr = (("footprint", fpk), ("height", hk), ("surface", Kind.INFERRED))
    scene._add(scene.inputs[p.inp].source_id, r.key, "building", meet(k for _, k in asr), bm.verts, bm.tris, attrs,
               combine_prov(scene.prov(p.inp, r), extra, steps), assertions=asr)


# ---- Bergen (OSM) -------------------------------------------------------------------------------------------------------
ROOF_PITCH_DEG = 30.0                    # ESTIMATE: default pitch when OSM gives no roof:height / roof:levels


def _osm_num(s):
    import re
    m = re.match(r"^\s*([0-9]+(?:[.,][0-9]+)?)\s*(m)?\s*$", str(s or ""))
    return float(m.group(1).replace(",", ".")) if m else None


def osm_eave_ridge(tags, base, geom, plan, P):
    """(eave, ridge, rule) for a roof:shape template. height = top (ridge); building:levels = walls (eave);
    roof:height, roof:levels x storey or the default pitch over the half width give the roof rise (INFERRED)."""
    box = shapely.minimum_rotated_rectangle(geom)
    c = np.asarray(box.exterior.coords)[:4]
    half = 0.5 * float(min(np.hypot(*(c[1] - c[0])), np.hypot(*(c[2] - c[1]))))
    shape = OSM_SHAPES.get(str(tags.get("roof:shape", "")).strip(), "flat")
    run = half if shape in ("gabled", "hipped", "pyramidal") else 2 * half
    storey = P["storey_height_mm"] / 1000.0
    rh, rrule = _osm_num(tags.get("roof:height")), "roof_height_tag"
    if rh is None and _osm_num(tags.get("roof:levels")) is not None:
        rh, rrule = _osm_num(tags.get("roof:levels")) * storey, "roof_levels_x_storey"
    if rh is None or rh <= 0:
        rh, rrule = run * math.tan(math.radians(ROOF_PITCH_DEG)), "default_pitch_30deg"
    h, lv = _osm_num(tags.get("height")), _osm_num(tags.get("building:levels"))
    if h is not None and h > 0:
        ridge = base + h
        eave = max(base + 2.0, ridge - rh)
        rule = "osm_height_tag_ridge"
    elif lv is not None and lv > 0:
        eave = base + lv * storey
        ridge = eave + rh
        rule = "osm_levels_eave"
    else:
        eave = plan["roof"]
        ridge = eave + rh
        rule = "lod1_top_eave"
    return eave, ridge, f"{rule}+{rrule}"


def plan_scene_no(scene, L0, plans) -> dict:
    """Bergen: blocks with >= 1 OSM roof:shape template building; other blocks keep LoD1 (no fabricated roofs)."""
    cand, prot = [], []
    for p in L0:
        if p.inp == "building":
            pl = plans.get(id(p))
            if pl is None or "deck_clamp" in pl.get("rule", "") or scene.deck_ceiling(p.geom) is not None:
                prot.append(p.geom)
            else:
                cand.append(p)
        elif p.inp in ("pier", "tunnel_cut"):
            prot.append(p.geom)
    blocks, excluded = blocks_of([p.geom for p in cand], _ring_keys(prot))
    out = {}
    rep = {"version": BD_VERSION, "blocks": 0, "buildings": 0, "template": 0, "flat_in_block": 0,
           "excluded_blocks_touching_protected": len(excluded), "failed_blocks": [], "no_template_reason": {}}
    min_above = scene.P["min_roof_above_ground_mm"] / 1000.0
    for g in blocks:
        items, mods = [], []
        for j in g:
            p = cand[j]
            pl = plans[id(p)]
            tg = p.rec.data.tags
            m, why = None, None
            if "roof:shape" in tg:
                eave, ridge, rule = osm_eave_ridge(tg, pl["base"], p.geom, pl, scene.P)
                gmax = scene.ring_ground_max(p.geom)
                lift = max(0.0, gmax + min_above - eave)
                m = osm_roof_model(p.geom, tg, eave + lift, ridge + lift)
                if m is not None:
                    m.attrs.update(roof_height_rule=rule, roof_slope_raise_mm=int(round(lift * 1000)))
                else:
                    why = "flat_or_not_rectangular"
            if why:
                rep["no_template_reason"][why] = rep["no_template_reason"].get(why, 0) + 1
            mods.append(m)
            items.append(Item(p.rec.key, p.geom, pl["base"], m if m is not None else flat_model(pl["roof"]),
                              _ground_fn(scene, p.geom)))
        if all(m is None for m in mods):
            continue
        try:
            res, dem = mesh_block_demoting(items, mods, [plans[id(cand[j])]["roof"] for j in g])
        except BlockFail as e:
            rep["failed_blocks"].append({"keys": [it.key for it in items][:5], "n": len(items), "why": str(e)[:160]})
            continue
        rep["blocks"] += 1
        rep["demoted_to_flat"] = rep.get("demoted_to_flat", 0) + len(dem)
        for _k, why in dem:
            rep.setdefault("demote_reasons", {})[why] = rep.setdefault("demote_reasons", {}).get(why, 0) + 1
        for k, j in enumerate(g):
            out[id(cand[j])] = (res[k], mods[k])
            rep["buildings"] += 1
            rep["template" if mods[k] is not None else "flat_in_block"] += 1
    scene.report["building_detail"] = rep
    return out


def emit_no(scene, p, attrs, plan, detail):
    """Emit one detailed Bergen building (feature key = OSM key, as the LoD1 path)."""
    from .scene import combine_prov
    from ..observations import Kind, meet
    bm, model = detail
    b = p.rec.data
    tg = b.tags
    st = dict(bm.stats)
    roof_mm = st.pop("roof_mm")
    steps = list(plan["steps"])
    if model is not None:
        steps.append("roof-osm-shape@1")
    if st["roof_edit_vertices"]:
        steps.append("roof-construction-edit@1")
    attrs.update({f"osm_{k.replace(':', '_')}": val for k, val in sorted(tg.items())
                  if k in ("building", "height", "building:levels", "name", "ref:bygningsnr", "roof:shape",
                           "roof:height", "roof:levels", "roof:material", "building:material")})
    attrs.update(material="building", base_mm=int(round(plan["base"] * 1000)), roof_mm=roof_mm,
                 z_rule=(plan["rule"] + "+osm_roof_shape_template") if model is not None else plan["rule"] + "+detail_block_flat",
                 lod="LoD2-like OSM roof:shape template on the oriented box" if model is not None else
                 "LoD1-like flat top in a detailed block", detail_version=BD_VERSION, **plan["edit"], **st)
    if model is not None:
        attrs.update({k: v for k, v in model.attrs.items() if v is not None})
    lv = _osm_num(tg.get("building:levels"))
    sem = {"usage": str(tg.get("building", "yes")), "usage_kind": "OBSERVED",
           "roof_type": str(tg.get("roof:shape", "unknown")), "roof_type_kind": "OBSERVED" if "roof:shape" in tg else "UNKNOWN",
           "roof_material_class": str(tg.get("roof:material", "unknown")),
           "roof_material_kind": "OBSERVED" if "roof:material" in tg else "UNKNOWN", "content_class": "PHYSICAL"}
    if lv:
        sem.update(floors=int(lv), floors_kind="OBSERVED")
    sem.update(_facade(plan["base"], roof_mm, int(lv) if lv else None))
    attrs.update(sem)
    asr = (("footprint", scene.footprint_kind(p)), ("height", Kind.INFERRED if model is not None else plan["kind"]),
           ("surface", Kind.INFERRED))
    scene._add(None, b.key, "building", meet(k for _, k in asr), bm.verts, bm.tris, attrs,
               combine_prov(scene.osm_prov(), [scene.dtm_prov], tuple(steps)), assertions=asr)
