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

BD_VERSION = "buildings-detail@2"              # Bergen (M3-B rung, unchanged)
BD_VERSION_NL = "buildings-detail@3"           # Rotterdam continuous pass: M3-B3 ramp field + refinement
_DBG = []                                # diagnosis only (O3E_BD_DEBUG)
STEP_EVIDENCE = {
    "roof-lod22-faces": "INFERS",       # 3D BAG LoD2.2 roof planes re-meshed on the BGT footprint (walls constructed)
    "roof-osm-shape": "INFERS",         # OSM roof:shape template on the oriented box (geometry inferred from a tag)
    "roof-construction-edit": "INFERS", # ground / crossing / owner-pair rules raised a roof vertex
    "roof-step-band": "INFERS",         # M3-B2: a roof step / large raise replaced by one steep ramp on shared nodes
}
T_MM = DEFAULT_POLICY.coincide_mm
VERTICAL_NZ = 0.17                       # |n_z| below this: a wall-like 3D BAG face (not a roof plane)
EXTEND_M = 3.0                           # interior roof lines ending on the 3D BAG outline are extended this far
MAX_ROUNDS = 200                         # M3-B2: monotone raise-only rules always converge; more vertices need more rounds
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
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    for line in text.splitlines():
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


def _num_deg(s):
    try:
        return float(str(s).strip().replace(",", ".")) % 360.0
    except ValueError:
        return None


def _frame_override(geom, tags: dict, shape: str):
    """EDIT-12 (ext only): oriented box frame (o, u, v, Lu, Lv) for an explicit roof:direction / roof:orientation, else None
    (the minimum-box long-axis default). gabled/hipped: u = ridge direction; skillion: v = DOWNSLOPE direction (eave side at
    v = Lv). roof:direction is the OSM slope direction, so a ridge runs 90 deg off it; roof:orientation=across turns the ridge
    across the long side. Pure function of (geom, tags)."""
    d = _num_deg(tags.get("roof:direction", ""))
    across = str(tags.get("roof:orientation", "")).strip() == "across"
    if d is None and not across:
        return None
    if d is not None:
        a = math.radians(d if shape == "skillion" else d + 90.0)
        if shape == "skillion":
            v = np.array([math.sin(a), math.cos(a)])
            u = np.array([v[1], -v[0]])
        else:
            u = np.array([math.sin(a), math.cos(a)])
            v = np.array([-u[1], u[0]])
    else:
        box = shapely.minimum_rotated_rectangle(geom)
        c = np.asarray(box.exterior.coords)[:4]
        e0, e1 = c[1] - c[0], c[2] - c[1]
        if np.hypot(*e0) < np.hypot(*e1):
            e0, e1 = e1, e0
        long_ax = e0 / np.hypot(*e0)
        u, v = np.array([-long_ax[1], long_ax[0]]), long_ax          # ridge across the long side
        if shape == "skillion":
            u, v = v, u
    xy = np.asarray(geom.exterior.coords)[:, :2] if geom.geom_type == "Polygon" else np.concatenate(meshing.rings_of(geom))
    pu, pv = xy @ u, xy @ v
    u0, v0 = float(pu.min()), float(pv.min())
    Lu, Lv = float(pu.max() - u0), float(pv.max() - v0)
    if Lu <= 0 or Lv <= 0:
        return None
    if shape == "hipped" and Lu < Lv:                # a hip ridge runs along the long side of its box: the direction only turns the box
        u, v, Lu, Lv = v, u, Lv, Lu
    return u * u0 + v * v0, u, v, Lu, Lv


def osm_roof_model(geom, tags: dict, eave: float, ridge: float, ext: bool = False):
    """RoofModel from an OSM roof:shape on the oriented minimum box, or None (not tagged / not supported / not
    rectangular enough). eave/ridge are absolute heights (m). ext (EDIT-12, region param roof_shapes): honour
    roof:direction / roof:orientation; without it the legacy minimum-box frame (Bergen outputs unchanged)."""
    shape = OSM_SHAPES.get(str(tags.get("roof:shape", "")).strip())
    if shape is None or shape == "flat" or ridge - eave < 0.3:
        return None
    fr = _frame_override(geom, tags, shape) if ext else None
    box = shapely.minimum_rotated_rectangle(geom) if fr is None else None
    area = box.area if fr is None else fr[3] * fr[4]
    if area <= 0 or geom.area / area < RECT_MIN:
        return None
    if fr is not None:
        o, u, v, Lu, Lv = fr
    else:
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
        # a hip whose ridge would be shorter than 0.5 m is a pyramid: the near-zero ridge makes needle triangles that flip
        # in the shipped quanta (LOCAL-MEASURED EDIT-12: 177 of 368 Fells hips failed the shell check before this rule)
        # (ext only: without the roof_shapes param the legacy hip ridge is kept bit for bit; EDIT-15 8)
        r0, r1 = (min(h, m), max(Lu - h, m)) if shape == "hipped" and not (ext and Lu - Lv < 0.5) else (m, m)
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
                     dict({"roof_template": shape, "roof_rect_permille": int(round(1000 * geom.area / area))},
                          **({"roof_eave_mm": int(round(eave * 1000))} if ext else {})))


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
            return f.plane, True, f.fid
        if shapely.contains_xy(f.poly, rep[0], rep[1]):
            return f.plane, True, f.fid
        d = f.poly.distance(shapely.Point(rep))
        if bd is None or d < bd:
            best, bd = f, d
    return best.plane, False, best.fid


def _face_planes(model: RoofModel, reps):
    """Vectorized _face_plane over many representative points (identical results: the first evidence face, in model
    order, containing the point; else the nearest face, the first one on ties)."""
    n = len(reps)
    if any(f.poly is None for f in model.faces):
        f = next(f for f in model.faces if f.poly is None)
        k = model.faces.index(f)
        if k == 0:
            return [(f.plane, True, f.fid)] * n
    res = [None] * n
    todo = np.arange(n)
    for f in model.faces:
        if not len(todo):
            break
        if f.poly is None:
            for j in todo.tolist():
                res[j] = (f.plane, True, f.fid)
            todo = todo[:0]
            break
        m = shapely.contains_xy(f.poly, reps[todo, 0], reps[todo, 1])
        for j in todo[m].tolist():
            res[j] = (f.plane, True, f.fid)
        todo = todo[~m]
    if len(todo):
        pts = shapely.points(reps[todo])
        D = np.stack([shapely.distance(f.poly, pts) for f in model.faces], 1)
        best = np.argmin(D, axis=1)                   # first minimum, as the strict < of _face_plane
        for j, k in zip(todo.tolist(), best.tolist()):
            f = model.faces[k]
            res[j] = (f.plane, False, f.fid)
    return res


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
BLEND_SLOPE = 0.09                       # band width >= this x step height (>= 1 / SLOPE_MAX: the ramp fits the band)
BLEND_SLOPE_NL = 1.001 / 12.0               # M3-B3 continuous-pass bands: width = the ramp field's cone foot (rise / SLOPE_MAX)
BLEND_PASSES = 2                         # M3-B2: probe passes that add band curves (accuracy of the ramps only)
TILT_MAX = 1.0e-3                        # rad, bound on validation-up vs plumb (M3-B LM <= ~3.5e-4; x3 margin)
SLOPE_MAX = 12.0                         # continuous pass: roof edge rise / run cap (85.2 deg; evidence planes <= 5.8)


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
    if steps == "blend_m3b" and _strips is None and not _probe:      # M3-B single raw-plane probe (fallback rung)
        st = mesh_block(items, steps, _probe="m3b")
        return mesh_block(items, "demote", _strips=st)
    if steps == "blend" and _strips is None and not _probe:
        # M3-B2 (DESIGN_M3B2.md): ONE height per (building, vertex) in the final pass ("continuous"), so no vertex of a
        # building can carry a vertical step by construction. A probe pass with the per-vertex height CLUSTERS of
        # M3-B finds the step lines / step vertices / large raises after the construction rules; their band curves
        # (offset lines, disk caps) are noded in so the ramp that replaces each step stays narrow (accuracy only:
        # validity does not depend on the bands). One refinement probe adds bands for steps created by the curves.
        strips = {}
        for _ in range(BLEND_PASSES):
            st = mesh_block(items, steps, _strips=strips, _probe=True)
            if not st:
                break
            for i, polys in st.items():
                strips.setdefault(i, []).extend(polys)
        return mesh_block(items, "continuous", _strips=strips)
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
    curves = [c for i in range(len(items)) for _reg, sl in (_strips or {}).get(i, []) for c in sl]
    if curves:
        # raw band curves are noded transversally, but a curve passing within mm of an existing vertex (or of another
        # curve's vertex) makes a needle triangle that flips in the shipped quanta (LOCAL-MEASURED rot n2: 21
        # down-facing roof triangles, 5040 needles < 1 mm). Curves are snapped (vertices and segments) to every
        # base-arrangement vertex and every curve vertex within SNAP_M first.
        base = shapely.union_all(np.array(lines, dtype=object))
        ref = shapely.multipoints(np.concatenate([shapely.get_coordinates(base)] +
                                                 [shapely.get_coordinates(c) for c in curves]))
        curves = [q for q in shapely.snap(np.array(curves, dtype=object), ref, SNAP_M) if not q.is_empty]
        rings = shapely.union_all([shapely.boundary(it.geom) for it in items])
        noded = _merge_close(shapely.union_all(np.array(lines + curves, dtype=object)), shapely.get_coordinates(base),
                             rings)
    else:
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
    part_area = {}                               # item -> {evidence face id (stable part key): plan area m2}
    uncovered = np.zeros(len(items))
    blend = []
    strip_u = {i: shapely.union_all(np.array([r for r, _ in v], dtype=object)) for i, v in (_strips or {}).items() if v}
    fplane = {}                                  # M3-B3 (speed only): one vectorized _face_plane per item
    for i, it in enumerate(items):
        ix = np.flatnonzero(owner == i)
        if len(ix):
            fplane.update(zip(ix.tolist(), _face_planes(it.model, reps[ix])))
    for fi in np.flatnonzero(owner >= 0):
        it = items[owner[fi]]
        su = strip_u.get(int(owner[fi]))
        blend.append(su is not None and bool(shapely.contains_xy(su, reps[fi][0], reps[fi][1])))
        pl, cov, pfid = fplane[int(fi)]
        part_area.setdefault(int(owner[fi]), {})
        pa = part_area[int(owner[fi])]
        pa[pfid] = pa.get(pfid, 0.0) + float(faces[fi].area)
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
    XY_ = XY
    z0raw = dict(z0)                              # evidence values before the band overwrite (M3-B3 step detection)
    if any(blend):                                # band faces: each vertex takes the highest non-band plane there
        nb = {}
        for f, (i, rings, *_r) in enumerate(F):
            if not blend[f]:
                for r in rings:
                    for v in r:
                        nb[(i, v)] = max(nb.get((i, v), -10 ** 12), z0[(f, v)])
        bb = {}                                    # band-only vertices: one value (max of the band planes there)
        for f, (i, rings, *_r) in enumerate(F):
            if blend[f]:
                for r in rings:
                    for v in r:
                        bb[(i, v)] = max(bb.get((i, v), -10 ** 12), z0[(f, v)])
        # band-only vertices (e.g. where a curve of another band crosses it): the max of the band planes there; the
        # slope rule of the continuous pass then raises them onto the ramp (no near-vertical triangle)
        for f, (i, rings, *_r) in enumerate(F):
            if blend[f]:
                for r in rings:
                    for v in r:
                        z0[(f, v)] = nb.get((i, v), bb[(i, v)])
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
    if _probe == "m3b":
        return {i: [(r, [q for q in shapely.get_parts(shapely.boundary(r)) if not q.is_empty]) for r in rs]
                for i, rs in _strips_from(items, F, z0, dedge, XY, T).items()}
    # roof triangulation (plan only, before heights): CDT per face, no Steiner points
    cdtf = {f: [] for f in range(len(F))}
    if F:
        cdt = shapely.constrained_delaunay_triangles(shapely.normalize(np.array([x[4] for x in F], dtype=object)))
        for f, tri in enumerate(cdt):      # normalized rings: the CDT of co-circular points does not depend on the ring start
            for tg in shapely.get_parts(tri):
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
                    ids, cr = [ids[0], ids[2], ids[1]], -cr
                cdtf[f].append((ids, cr))
    # 3. clusters: per (item, v) a list of cluster values; face -> cluster index
    fv = {}                                       # (item, v) -> list of faces
    for (f, v) in z0:
        fv.setdefault((F[f][0], v), []).append(f)
    cl_val, cl_of = {}, {}                        # (item, v) -> [values]; (face, v) -> cluster index
    for (i, v), fs in sorted(fv.items()):
        fs = sorted(fs)
        vals = sorted(z0[(f, v)] for f in fs)
        if len(vitems[v]) > 1 or steps == "continuous":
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
    counts = {"ground": 0, "crossing": 0, "pair": 0, "slope": 0}
    ring_e = {}                                   # locked (ring / party) edges per building, sorted
    for (a, b), f in sorted(dedge.items()):
        g = dedge.get((b, a))
        if g is None or F[g][0] != F[f][0]:
            ring_e.setdefault(F[f][0], []).append((a, b))
    env = _RampField(F, z0, XY, sorted(cl_val), {k: max(v) for k, v in cl_val.items()}, ring_e, z0raw) \
        if steps == "continuous" and F else None

    SL = None
    if env is not None:
        # M3-B3 sliver rule: base-CDT triangles thinner than REFINE_DMIN_M (Steiner refinement cannot reach them) must
        # not be steeper than SLIVER_GRAD (88.6 deg; the validators class > 89 deg as vertical: LM a4 had 95 such
        # triangles in 41 roofs -> new void edges). Same form as the M3-B2 slope rule, but only on these slivers
        # and at 40 instead of 12, so it acts on mm-cm slivers only (no chain across a roof: LM spike metric).
        idx = {k: n for n, k in enumerate(env.keys)}
        rows = []
        for f, tl in sorted(cdtf.items()):
            i = F[f][0]
            for ids, cr in tl:
                alt, tt = [], []
                for k in range(3):
                    p0, p1, p2 = XY[ids[k]], XY[ids[(k + 1) % 3]], XY[ids[(k + 2) % 3]]
                    e = p2 - p1
                    L2 = float(e @ e)
                    alt.append(cr / max(math.sqrt(L2), 1e-12))
                    tt.append(min(1.0, max(0.0, float((p0 - p1) @ e) / max(L2, 1e-24))))
                if min(alt) < REFINE_DMIN_M:
                    rows.append(([idx[(i, v)] for v in ids], alt, tt))
        if rows:
            TI = np.array([r[0] for r in rows], np.int64)
            SL = (TI, TI[:, [1, 2, 0]], TI[:, [2, 0, 1]], SLIVER_GRAD * 1000.0 * np.array([r[1] for r in rows]),
                  np.array([r[2] for r in rows]))

    def slope_relax():
        """M3-B3 ramp rule (DESIGN_M3B2.md, M3-B3): every vertex is raised to the S-Lipschitz upper envelope of its
        building's evidence surface (segment cones of every face edge with its face values) and of the current vertex
        heights (point cones of the construction rules' raises). Raise-only, monotone, idempotent per call; a raise
        is always justified by a source within raise / SLOPE_MAX in plan, so it cannot chain across a roof (it
        replaces the M3-B2 per-CDT-triangle slope rule, which chained raises through slivers)."""
        cur = np.array([cl_val[k][0] for k in env.keys], np.float64)
        new = env.relax(cur)
        if SL is not None:
            new = _sliver_relax(new, *SL)
        ch = np.flatnonzero(new > cur)
        for n in ch:
            raise_to(env.keys[n][0], env.keys[n][1], 0, int(new[n]))
        return len(ch)
    tri_at = {}                                   # (building, vertex) -> incident roof triangles (face, ids)
    for f, tl in cdtf.items():
        for ids, _cr in tl:
            for v in ids:
                tri_at.setdefault((F[f][0], v), []).append((f, ids))
    force_eq = set()

    def _grad_at(i, v):
        """Steepest plan gradient (rise / run) of the roof triangles of building i at vertex v (current heights)."""
        gm = 0.0
        for f, ids in tri_at.get((i, v), ()):
            P = np.column_stack([XY[ids], np.array([zf(f, x) for x in ids], np.float64) / 1000.0])
            n = np.cross(P[1] - P[0], P[2] - P[0])
            if n[2] != 0:
                gm = max(gm, float(np.hypot(n[0], n[1]) / abs(n[2])))
            else:
                gm = max(gm, 1e9)
        return gm
    for rnd in range(MAX_ROUNDS):
        changed = False
        if env is not None:                       # ramp rule (continuous)
            nch = slope_relax()
            counts["slope"] += nch
            changed = nch > 0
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
            if all(x == 0 for x in d):
                continue
            stacked = all(x > T for x in d) or all(x < -T for x in d)
            if (p, q) not in force_eq:
                # M3-B2 (LOCAL-MEASURED, rot n1 gate): where a roof triangle touching the shared vertices is steep
                # (S class for the gate, judged along a HORIZONTAL axis), a vertical separation dz only separates the
                # two owners by dz / gradient horizontally. Stacking is admissible only if every shared vertex
                # differs by more than (T + STEEP_MARGIN_MM) x the steepest incident gradient; else equalize (sticky).
                g = max(_grad_at(p, v) for v in vs)
                g = max(g, max(_grad_at(q, v) for v in vs))
                if g > STEEP_GRAD and not (stacked and min(abs(x) for x in d) > (T + STEEP_MARGIN_MM) * g):
                    force_eq.add((p, q))
            if stacked and (p, q) not in force_eq:
                continue
            # cheapest monotone resolution (total raise): equalize to the max, or lift one owner > T above the other
            zp = [cl_val[(p, v)][0] for v in vs]
            zq = [cl_val[(q, v)][0] for v in vs]
            c_eq = sum(max(a, b) * 2 - a - b for a, b in zip(zp, zq))
            c_p = sum(max(0, b + T + 1 - a) for a, b in zip(zp, zq))
            c_q = sum(max(0, a + T + 1 - b) for a, b in zip(zp, zq))
            best = 0 if (p, q) in force_eq else min((c_eq, 0), (c_p, 1), (c_q, 2))[1]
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
    if _probe:
        return _strips_post(items, F, zf, cl_val, fv, dedge, XY, T, z0, blend)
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
    zst = {}
    nxy = len(XY)
    if env is not None:
        # M3-B3: Steiner refinement of roof triangles whose linear surface departs from the ramp field (heights at
        # arrangement vertices are final and never change here; Steiner points lie strictly inside faces)
        zv = np.array([cl_val[k][0] for k in env.keys], np.float64)
        cdtf, XY, zst = _refine_roofs(F, cdtf, XY, zf, env, zv, items)

    def zt(f, v):
        return zst[v] if v >= nxy else zf(f, v)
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
        for f in fl:
            for ids, cr in cdtf[f]:
                tz = [zt(f, v) for v in ids]
                P3 = np.column_stack([XY[ids], np.asarray(tz, np.float64) / 1000.0])
                n3 = np.cross(P3[1] - P3[0], P3[2] - P3[0])
                zr = max(tz) - min(tz)
                if steps == "continuous" and it.model.source not in ("flat", "flat_demoted"):
                    Lm = max(np.hypot(*(XY[ids[1]] - XY[ids[0]])), np.hypot(*(XY[ids[2]] - XY[ids[1]])),
                             np.hypot(*(XY[ids[0]] - XY[ids[2]])))
                    if abs(cr) / Lm < NEEDLE_M:
                        # a plan needle can flip in the shipped quanta (LOCAL-MEASURED rot n3: 20 down-facing roof
                        # triangles in bands, n4: 4 more next to band curves, all plan altitude < 7 um): fail closed
                        raise BlockFail(f"{it.key}: needle roof triangle (plan altitude {abs(cr) / Lm * 1e6:.1f} um)", i)
                if steps == "continuous" and it.model.source not in ("flat", "flat_demoted") and \
                        n3[2] < VERT_SIN * np.linalg.norm(n3):
                    raise BlockFail(f"{it.key}: near-vertical roof triangle (n_z {n3[2] / np.linalg.norm(n3):.4f})", i)
                if steps == "continuous" and zr > T:
                    # tilt safety (DESIGN_M3B2): the validation up axis differs from the plumb line by <= TILT_MAX;
                    # a vertex closer to its opposite edge (plan) than TILT_MAX x its height offset from that edge
                    # could cross it in the shipped quanta (self-overlap). Near-parallel steep contact with another
                    # owner is judged per block by steep_conflicts (float re-implementation of the gate rule).
                    # vertex k must stay on its side of the opposite edge: altitude_k > TILT_MAX x max rise to it
                    alt, need = np.inf, 0.0
                    for k3 in range(3):
                        p0, p1, p2 = XY[ids[k3]], XY[ids[(k3 + 1) % 3]], XY[ids[(k3 + 2) % 3]]
                        e = p2 - p1
                        L2 = max(float(e @ e), 1e-24)
                        t3 = min(1.0, max(0.0, float((p0 - p1) @ e) / L2))
                        dzf = abs(tz[k3] - ((1.0 - t3) * tz[(k3 + 1) % 3] + t3 * tz[(k3 + 2) % 3])) / 1000.0
                        hk = abs(cr) / math.sqrt(L2)
                        nk = TILT_MAX * dzf      # the slope rule keeps dzf <= 12 alt: only a rule failure trips this
                        if hk - nk < alt - need:
                            alt, need = hk, nk
                    if alt < need:      # near-parallel steep contact with a neighbour: steep_conflicts (block level)
                        raise BlockFail(f"{it.key}: ramp triangle too steep / too thin for the tilt"
                                        f" [z {tz} alt {alt:.4f} m xy {XY[ids[0]].round(2)}"
                                        f" ring {[v in ring_v.get(i, ()) for v in ids]} shared {[len(vitems.get(v, ())) for v in ids]}]", i)
                elif steps != "continuous" and abs(n3[2]) < VERTICAL_NZ * np.linalg.norm(n3) and not blend[f] and \
                        any(zf(f, v) != z0[(f, v)] for v in ids):
                    # no evidence plane is this steep (planes need |n_z| >= 0.17): an edit made it; LOCAL-MEASURED
                    # (rot_d2): such near-vertical roof slivers lie within T of the neighbour's party wall, same-facing
                    raise BlockFail(f"{it.key}: construction edit made a near-vertical roof triangle"
                                    f" [{it.model.source} z {tz} src {[z0[(f, v)] for v in ids]} xy {XY[ids[0]].round(2)}"
                                    f" ring {[v in ring_v.get(i, ()) for v in ids]} shared {[len(vitems.get(v, ())) for v in ids]}]", i)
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
            "roof_band_mm2": int(round(sum(F[f][4].area for f in fl if blend[f]) * 1e6)),
            "roof_part_ids": ";".join(sorted(part_area.get(i, {}))),
            "roof_part_areas_dm2": ";".join(str(int(round(part_area[i][k] * 100))) for k in sorted(part_area.get(i, {}))),
            "roof_edit_max_mm": int(e_max), "roof_edit_vertices": n_e,
            "roof_rule_counts": f"ground:{counts['ground']};crossing:{counts['crossing']};pair:{counts['pair']};slope:{counts['slope']}",
            "roof_mm": int(max(z for (_, z) in vmap)) if vmap else base_mm, "rounds": rnd + 1})
    bad = steep_conflicts(items, out)
    if bad:
        # fail closed: demote the detailed building of the first conflicting owner pair (deterministic order)
        i, j, why = bad[0]
        k = next((x for x in (j, i) if items[x].model.source not in ("flat", "flat_demoted")), None)
        raise BlockFail(f"{items[k if k is not None else i].key}: steep roof surface within T of a neighbour's, same-"
                        f"facing ({why})", k)
    return out


def seg_cone(P, A, B, zA, zB, S=None):
    """max over q on segment AB of (z(q) - S |Pq|), z linear from zA to zB (all metres; vectorized over rows). The
    maximand is concave in the segment parameter, so its maximum is the clipped stationary point."""
    S = SLOPE_MAX if S is None else S
    d = B - A
    L = np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-12)
    u = d / L[:, None]
    w = P - A
    t0 = w[:, 0] * u[:, 0] + w[:, 1] * u[:, 1]
    h = np.abs(w[:, 0] * u[:, 1] - w[:, 1] * u[:, 0])
    g = (zB - zA) / L
    gs = np.clip(g, -S * (1 - 1e-9), S * (1 - 1e-9))
    t = np.clip(t0 + h * gs / np.sqrt(S * S - gs * gs), 0.0, L)
    return zA + g * t - S * np.hypot(h, t - t0)


def _near(tree_pts, A, B, r):
    """(source index, point index) candidate pairs: points of the STRtree within the box of segment AB grown by r
    (a cheap superset of dwithin; cones are evaluated exactly afterwards)."""
    lo, hi = np.minimum(A, B) - r[:, None], np.maximum(A, B) + r[:, None]
    return tree_pts.query(shapely.box(lo[:, 0], lo[:, 1], hi[:, 0], hi[:, 1]))


def _cones(P, zlb, A, B, zA, zB, qs, qp):
    """Segment cones (mm) for candidate pairs (segment qs, point qp), skipping pairs whose cone cannot exceed the
    point's lower bound zlb (mm): an upper bound uses the distance to the segment's bounding box (speed only)."""
    lo, hi = np.minimum(A[qs], B[qs]), np.maximum(A[qs], B[qs])
    X = P[qp]
    dx = np.maximum(0.0, np.maximum(lo[:, 0] - X[:, 0], X[:, 0] - hi[:, 0]))
    dy = np.maximum(0.0, np.maximum(lo[:, 1] - X[:, 1], X[:, 1] - hi[:, 1]))
    ub = (np.maximum(zA[qs], zB[qs]) - SLOPE_MAX * np.hypot(dx, dy)) * 1000.0
    k = ub > zlb[qp]
    qs, qp = qs[k], qp[k]
    return qp, seg_cone(P[qp], A[qs], B[qs], zA[qs], zB[qs]) * 1000.0


class _RampField:
    """M3-B3: the ONE ramp-height mechanism of the continuous pass. Per building, the smallest SLOPE_MAX-Lipschitz
    (plan, Euclidean) function above (a) its evidence surface, given by the segment cones of every face edge with that
    face's values at its ends (z0), and (b) the current vertex heights (point cones; they carry the ground / owner-pair
    raises). Sources and targets never cross buildings. Integer mm in and out; rounding to nearest (no 1 mm creep)."""

    def __init__(self, F, z0, XY, keys, zinit, ring=None, z0raw=None):
        self.keys = keys
        self.XY = XY
        n = len(keys)
        self.B = np.array([k[0] for k in keys], np.int64)
        self.P = XY[np.array([k[1] for k in keys], np.int64)]
        idx = {k: j for j, k in enumerate(keys)}
        self.idx = idx
        z = np.array([zinit[k] for k in keys], np.float64)
        self.zmin = {}
        for b in np.unique(self.B):
            self.zmin[int(b)] = float(z[self.B == b].min())
        # evidence sources: only the UPPER side of a step (an edge whose twin face of the same building has an evidence
        # value lower by > T at an end). Any other face edge cannot raise anything: planes are <= 5.8-Lipschitz < SLOPE_MAX, an edge
        # at the twin's height adds nothing beyond the twin's own plane, and ring edges have no face of this building
        # across (cones never reach across the outside).
        de = {}
        for f, (i, rings, *_r) in enumerate(F):
            for r in rings:
                for k in range(len(r)):
                    de[(r[k], r[(k + 1) % len(r)])] = f
        segs = {}
        for (a, c), f in sorted(de.items()):
            g = de.get((c, a))
            if g is None or F[g][0] != F[f][0]:
                continue
            # raw evidence (plane) values only: a band face's vertex values are constructions, and their linear
            # interpolation along an edge is not evidence (LM: tee fixture +0.2 m above the ramp target)
            zr = z0 if z0raw is None else z0raw
            if zr[(f, a)] > zr[(g, a)] + T_MM or zr[(f, c)] > zr[(g, c)] + T_MM:
                segs.setdefault(F[f][0], []).append((a, c, zr[(f, a)], zr[(f, c)]))
        self.segs = {i: (XY[np.array([s[0] for s in sl])], XY[np.array([s[1] for s in sl])],
                         np.array([s[2] for s in sl], np.float64) / 1000.0, np.array([s[3] for s in sl], np.float64) / 1000.0)
                     for i, sl in segs.items()}
        self.zseg = np.full(n, -np.inf)
        for i, (A, Bp, zA, zB) in self.segs.items():
            m = np.flatnonzero(self.B == i)
            if not len(m):
                continue
            reach = (np.maximum(zA, zB) - self.zmin[i] / 1000.0) / SLOPE_MAX
            ok = reach > 0
            if not np.any(ok):
                continue
            qs, qp = _near(shapely.STRtree(shapely.points(self.P[m])), A[ok], Bp[ok], reach[ok] + 1e-6)
            if len(qs):
                so = np.flatnonzero(ok)[qs]
                qp, val = _cones(self.P[m], z[m], A, Bp, zA, zB, so, qp)
                np.maximum.at(self.zseg, m[qp], val)
        self.zev = np.maximum(z, np.rint(self.zseg))       # evidence value of each vertex (incl. its segment cones)
        self.trees = {int(b): (np.flatnonzero(self.B == b), shapely.STRtree(shapely.points(self.P[self.B == b])))
                      for b in np.unique(self.B)}
        # locked edges (footprint ring / party edges: shared with walls, neighbours and the gate, never split): their
        # CURRENT linear heights are sources too, so the roof next to a ring edge tilted by a rule raise follows it
        # within SLOPE_MAX instead of leaving a near-vertical sliver along the edge
        self.ring = {}
        for i, es in sorted((ring or {}).items()):
            ia = np.array([idx[(i, a)] for a, _c in es], np.int64)
            ic = np.array([idx[(i, c)] for _a, c in es], np.int64)
            self.ring[i] = (ia, ic)

    def _ring_cones(self, b, z, P, out, reach_extra=0.0):
        """max into out (indexed like P) of the cones of building b's ring edges having a raised endpoint."""
        if b not in self.ring:
            return
        ia, ic = self.ring[b]
        up = (z[ia] > self.zev[ia]) | (z[ic] > self.zev[ic])
        if not np.any(up):
            return
        ia, ic = ia[up], ic[up]
        zA, zB = z[ia] / 1000.0, z[ic] / 1000.0
        reach = (np.maximum(zA, zB) - self.zmin[b] / 1000.0) / SLOPE_MAX + 1e-6 + reach_extra
        qs, qp = _near(shapely.STRtree(shapely.points(P)), self.P[ia], self.P[ic], reach)
        if len(qs):
            qp, val = _cones(P, out, self.P[ia], self.P[ic], zA, zB, qs, qp)
            np.maximum.at(out, qp, np.rint(val))

    def relax(self, z):
        """One exact envelope pass. Point cones are needed only from vertices raised ABOVE the evidence field (by the
        ground / owner-pair rules): a vertex whose value is a cone value of the field adds nothing (the field is
        SLOPE_MAX-Lipschitz). Returns the raised heights (mm, float holding integers)."""
        e = np.maximum(z, self.zev)
        src = np.flatnonzero(z > self.zev)
        for b in np.unique(self.B[src]):
            m, tree = self.trees[int(b)]
            s = src[self.B[src] == b]
            r = (z[s] - self.zmin[int(b)]) / 1000.0 / SLOPE_MAX + 1e-6
            qs, qv = _near(tree, self.P[s], self.P[s], r)
            if len(qs):
                d = np.hypot(self.P[s][qs, 0] - self.P[m][qv, 0], self.P[s][qs, 1] - self.P[m][qv, 1]) * 1000.0
                np.maximum.at(e, m[qv], np.rint(z[s][qs] - SLOPE_MAX * d))
        for b in np.unique(self.B[src]):
            m = self.trees[int(b)][0]
            sub = e[m].copy()
            self._ring_cones(int(b), z, self.P[m], sub)
            e[m] = sub
        return np.maximum(e, z)

    def at(self, b, P, zface, zv):
        """Field value (mm, rounded) at plan points P of building b on a face with values zface (mm): the face value,
        the segment cones and the point cones of the final vertex heights zv (indexed like keys)."""
        out = np.asarray(zface, np.float64).copy()
        m = np.flatnonzero(self.B == b)
        P = np.asarray(P, np.float64)
        tree = shapely.STRtree(shapely.points(P))
        zlo = min(self.zmin[b], float(out.min()) if len(out) else self.zmin[b])
        if b in self.segs:
            A, Bp, zA, zB = self.segs[b]
            r = np.maximum((np.maximum(zA, zB) - zlo / 1000.0) / SLOPE_MAX, 0.0) + 1e-6
            qs, qp = _near(tree, A, Bp, r)
            if len(qp):
                qp, val = _cones(P, out, A, Bp, zA, zB, qs, qp)
                np.maximum.at(out, qp, val)
        s = m[zv[m] > self.zev[m]]                        # rule-raised sources only (see relax)
        if len(s):
            r = np.maximum((zv[s] - zlo) / 1000.0 / SLOPE_MAX, 0.0) + 1e-6
            qv, qp = _near(tree, self.P[s], self.P[s], r)
            if len(qp):
                d = np.hypot(P[qp, 0] - self.P[s][qv, 0], P[qp, 1] - self.P[s][qv, 1]) * 1000.0
                np.maximum.at(out, qp, zv[s][qv] - SLOPE_MAX * d)
        self._ring_cones(b, zv, np.asarray(P, np.float64), out)
        return np.rint(out)


SLIVER_GRAD = 40.0                        # ~88.6 deg: cap on unrefinable slivers (validators: > 89 deg = vertical)
VERT_SIN = 0.0183252                      # sin 1.05 deg: a delivered roof triangle closer to vertical demotes (fail closed;
                                          # the validators class n_z <= sin 1 deg as vertical)


def _sliver_relax(z, TI, J1, J2, TA, TT):
    """|z_k - z_foot_k| <= SLIVER_GRAD x altitude_k on the given sliver triangles (raise-only Jacobi to a fixed point;
    a low vertex is raised, else both ends of the opposite edge)."""
    for _ in range(100000):
        zk, z1, z2 = z[TI], z[J1], z[J2]
        zfoot = (1.0 - TT) * z1 + TT * z2
        nz = z.copy()
        np.maximum.at(nz, TI.ravel(), np.ceil(zfoot - TA - 1e-9).ravel())
        up = np.ceil(zk - TA - 1e-9)
        np.maximum.at(nz, J1.ravel(), up.ravel())
        np.maximum.at(nz, J2.ravel(), up.ravel())
        if np.array_equal(nz, z):
            return z
        z = nz
    return z


REFINE_ERR_MM = 250                       # refine a roof triangle whose centroid departs from the ramp field by more
REFINE_REL = 0.02                         # than max(REFINE_ERR_MM, REFINE_REL x its own rise) (a straight band ramp: ~0)
REFINE_DMIN_M = 0.05                      # Steiner points keep this plan distance from face edges and vertices
REFINE_ROUNDS = 8
REFINE_MAX_PER_FACE = 4000


def _incircle(a, b, c, p):
    """> 0 when p lies inside the circumcircle of the ccw triangle abc (coordinates relative to p)."""
    ax, ay, bx, by, cx, cy = a[0] - p[0], a[1] - p[1], b[0] - p[0], b[1] - p[1], c[0] - p[0], c[1] - p[1]
    return ((ax * ax + ay * ay) * (bx * cy - cx * by) - (bx * bx + by * by) * (ax * cy - cx * ay) +
            (cx * cx + cy * cy) * (ax * by - bx * ay))


def _orient(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _too_steep(pu, pw, pq, zu, zw, zq):
    """True when the triangle (u, w, q) (plan points, heights mm) is steeper than SLIVER_GRAD."""
    e1x, e1y, e2x, e2y = pw[0] - pu[0], pw[1] - pu[1], pq[0] - pu[0], pq[1] - pu[1]
    h1, h2 = (zw - zu) / 1000.0, (zq - zu) / 1000.0
    cz = e1x * e2y - e1y * e2x
    gx, gy = h1 * e2y - h2 * e1y, h2 * e1x - h1 * e2x
    return math.hypot(gx, gy) > SLIVER_GRAD * abs(cz)


class _FaceTin:
    """Constrained Delaunay triangulation of ONE roof face (its CDT from shapely), refined by Bowyer-Watson insertion
    of interior Steiner points. Face edges are constraints (no neighbour across them inside this structure), so a
    cavity never crosses them; arrangement vertices and edges never change."""

    def __init__(self, tris, pts):
        self.pts = pts                            # shared list: global vertex id -> (x, y)
        self.T, self.E = {}, {}
        self.next = 0
        for ids in tris:
            self._add(tuple(ids))

    def _add(self, t):
        tid = self.next
        self.next += 1
        self.T[tid] = t
        for k in range(3):
            self.E[(t[k], t[(k + 1) % 3])] = tid
        return tid

    def _drop(self, tid):
        t = self.T.pop(tid)
        for k in range(3):
            del self.E[(t[k], t[(k + 1) % 3])]

    def locate(self, tid, p):
        P = self.pts
        for _ in range(4 * len(self.T) + 8):
            t = self.T[tid]
            for k in range(3):
                a, b = t[k], t[(k + 1) % 3]
                if _orient(P[a], P[b], p) < 0:
                    nb = self.E.get((b, a))
                    if nb is None:
                        return self._brute(p)
                    tid = nb
                    break
            else:
                return tid
        return self._brute(p)

    def _brute(self, p):
        P = self.pts
        for tid in sorted(self.T):
            a, b, c = self.T[tid]
            if _orient(P[a], P[b], p) >= 0 and _orient(P[b], P[c], p) >= 0 and _orient(P[c], P[a], p) >= 0:
                return tid
        return None

    def plan_split(self, a, c, q, zq=None, hz=None):
        """Cavity plan for vertex q on this face's boundary edge a->c (Bowyer-Watson, never crossing face edges):
        (cavity, new triangles) or None when a new triangle would not be ccw / would come closer than REFINE_DMIN_M."""
        P = self.pts
        p = P[q]
        t0 = self.E.get((a, c))
        if t0 is None:
            return None
        cav, stack = {t0}, [t0]
        while stack:
            t = self.T[stack.pop()]
            for k in range(3):
                nb = self.E.get((t[(k + 1) % 3], t[k]))
                if nb is not None and nb not in cav:
                    x, y, z = self.T[nb]
                    if _incircle(P[x], P[y], P[z], p) > 0:
                        cav.add(nb)
                        stack.append(nb)
        new = []
        for tid in sorted(cav):
            t = self.T[tid]
            for k in range(3):
                u, w = t[k], t[(k + 1) % 3]
                if (u, w) == (a, c) or self.E.get((w, u)) in cav:
                    continue
                L = math.sqrt((P[w][0] - P[u][0]) ** 2 + (P[w][1] - P[u][1]) ** 2)
                if _orient(P[u], P[w], p) < 0.25 * REFINE_DMIN_M * L:
                    return None
                if (P[u][0] - p[0]) ** 2 + (P[u][1] - p[1]) ** 2 < REFINE_DMIN_M ** 2:
                    return None
                if hz is not None and _too_steep(P[u], P[w], p, hz(u), hz(w), zq):
                    return None                   # never create a near-vertical triangle (M3-B3, LM a5)
                new.append((u, w, q))
        return sorted(cav), new

    def apply(self, plan):
        cav, new = plan
        for tid in cav:
            self._drop(tid)
        return [self._add(t) for t in new]

    def insert(self, q, seed, zq=None, hz=None):
        """Insert vertex q (already in pts) starting the walk at triangle seed. Returns the new triangle ids, or None
        (nothing changed) when q is not strictly inside the face or a new triangle would not be ccw."""
        P = self.pts
        p = P[q]
        t0 = self.locate(seed, p) if seed in self.T else self._brute(p)
        if t0 is None:
            return None
        cav, stack = {t0}, [t0]
        while stack:
            t = self.T[stack.pop()]
            for k in range(3):
                nb = self.E.get((t[(k + 1) % 3], t[k]))
                if nb is not None and nb not in cav:
                    a, b, c = self.T[nb]
                    if _incircle(P[a], P[b], P[c], p) > 0:
                        cav.add(nb)
                        stack.append(nb)
        bnd = []
        for tid in sorted(cav):
            t = self.T[tid]
            for k in range(3):
                u, w = t[k], t[(k + 1) % 3]
                if self.E.get((w, u)) not in cav:
                    bnd.append((u, w))
        for u, w in bnd:
            L2 = (P[w][0] - P[u][0]) ** 2 + (P[w][1] - P[u][1]) ** 2
            if _orient(P[u], P[w], p) <= 1e-9 * L2:   # p on / behind a cavity edge: refuse (no needle, no flip)
                return None
            if (P[u][0] - p[0]) ** 2 + (P[u][1] - p[1]) ** 2 < REFINE_DMIN_M ** 2:
                return None
            # every new triangle keeps a plan altitude >= REFINE_DMIN_M / 4 from p to its cavity edge (no needles)
            if _orient(P[u], P[w], p) < 0.25 * REFINE_DMIN_M * math.sqrt(L2):
                return None
            if hz is not None and _too_steep(P[u], P[w], p, hz(u), hz(w), zq):
                return None                       # never create a near-vertical triangle (M3-B3, LM a5)
        for tid in sorted(cav):
            self._drop(tid)
        return [self._add((u, w, q)) for u, w in bnd]


def _refine_roofs(F, cdtf, XY, zf, env, zv, items):
    """M3-B3 sliver / flood-free roof triangulation: per building, every roof triangle whose centroid departs from the
    ramp field by more than max(REFINE_ERR_MM, REFINE_REL x its rise) gets a Steiner point (its circumcentre when
    that lies inside the face, clear of the face edges' diametral circles; else its centroid), Bowyer-Watson in the
    face's constrained triangulation. Steiner heights = the ramp field at the point (never above the evidence
    envelope + rule raises). Points keep REFINE_DMIN_M from face edges and vertices (no needles). Returns
    (cdtf, XY, {steiner vertex id: z mm})."""
    pts = [tuple(p) for p in XY.tolist()]
    zst = {}
    out = {}
    byb = {}
    for f in range(len(F)):
        byb.setdefault(F[f][0], []).append(f)
    for b in sorted(byb):
        it = items[b]
        clamp = it.model.clamp
        fl = byb[b]
        tins = {f: _FaceTin([ids for ids, _cr in cdtf[f]], pts) for f in fl}
        bnd = {}
        for f in fl:
            poly = F[f][4]
            segs = []
            for r in [poly.exterior, *poly.interiors]:
                c = np.asarray(r.coords)[:, :2]
                segs.append(np.column_stack([c[:-1], c[1:]]))
            bnd[f] = (np.concatenate(segs), shapely.boundary(poly))
        nins = {f: 0 for f in fl}
        eface = {}                              # directed face-boundary edge -> face (this building only)
        fedges = {f: set() for f in fl}
        for f in fl:
            for (u, w) in tins[f].E:
                if (w, u) not in tins[f].E:
                    eface[(u, w)] = f
                    fedges[f].add((u, w))

        def hz(f, v):
            return zst[v] if v in zst else zf(f, v)

        def face_z(f, P):
            a, bb, c = F[f][2]
            z = a * P[:, 0] + bb * P[:, 1] + c
            if clamp is not None:
                z = np.clip(z, clamp[0], clamp[1])
            return z * 1000.0
        todo = {f: sorted(tins[f].T) for f in fl}
        for _rnd in range(REFINE_ROUNDS):
            cand = []                               # (f, tid, centroid)
            for f in fl:
                T = tins[f].T
                for tid in todo[f]:
                    if tid in T:
                        cand.append((f, tid))
            if not cand:
                break
            tri = [tins[f].T[tid] for f, tid in cand]
            Pm = np.array([[pts[v] for v in t] for t in tri], np.float64)
            H = np.array([[hz(f, v) for v in t] for (f, _), t in zip(cand, tri)], np.float64)
            C = Pm.mean(1)
            fz = np.concatenate([face_z(f, C[k:k + 1]) for k, (f, _) in enumerate(cand)])
            Z = env.at(b, C, fz, zv)
            err = np.abs(H.mean(1) - Z)
            bad = err > np.maximum(REFINE_ERR_MM, REFINE_REL * (H.max(1) - H.min(1)))
            # over-steep (beyond the field's slope by 50 %): a sliver interpolating across non-planar heights
            e1, e2 = Pm[:, 1] - Pm[:, 0], Pm[:, 2] - Pm[:, 0]
            h1, h2 = (H[:, 1] - H[:, 0]) / 1000.0, (H[:, 2] - H[:, 0]) / 1000.0
            cz = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
            gx, gy = (h1 * e2[:, 1] - h2 * e1[:, 1]), (h2 * e1[:, 0] - h1 * e2[:, 0])
            bad |= np.hypot(gx, gy) > 1.5 * SLOPE_MAX * np.abs(cz)
            if not np.any(bad):
                break
            picks, splits = [], []
            todo = {f: [] for f in fl}

            for k in np.flatnonzero(bad):
                f, tid = cand[k]
                if nins[f] >= REFINE_MAX_PER_FACE:
                    continue
                a, bq, c = Pm[k]
                d = 2.0 * _orient(a, bq, c)
                if d == 0:
                    continue
                ba, ca = bq - a, c - a
                cc = a + np.array([ca[1] * (ba @ ba) - ba[1] * (ca @ ca), ba[0] * (ca @ ca) - ca[0] * (ba @ ba)]) / d
                _S, bl = bnd[f]
                Ef = sorted(fedges[f])
                EU = np.array([pts[u] for u, _w in Ef], np.float64)
                EW = np.array([pts[w] for _u, w in Ef], np.float64)
                mid = 0.5 * (EU + EW)
                rad2 = 0.25 * ((EW - EU) ** 2).sum(1)
                p = None
                enc = ((mid - cc) ** 2).sum(1) < rad2
                if np.any(enc):
                    # Ruppert: an encroached INTERIOR edge of this building (twin face of the same building) is split
                    # at its midpoint in both faces; ring / party edges are locked
                    for j in np.flatnonzero(enc).tolist():
                        u, w = Ef[j]
                        if (w, u) in eface and 4 * rad2[j] >= (4 * REFINE_DMIN_M) ** 2:
                            splits.append((f, (u, w), (float(mid[j, 0]), float(mid[j, 1]))))
                            break
                if shapely.contains_xy(F[f][4], cc[0], cc[1]) and not np.any(enc) and \
                        shapely.distance(bl, shapely.Point(cc)) >= REFINE_DMIN_M:
                    p = cc
                elif shapely.distance(bl, shapely.Point(C[k])) >= REFINE_DMIN_M:
                    p = C[k]
                if p is not None:
                    picks.append((f, tid, (float(p[0]), float(p[1]))))
            # edge splits first (deterministic order), both faces atomically
            if splits:
                Ps = np.array([q for _f, _e, q in splits], np.float64)
                fzs = []
                for k2, (f, (u, w), q) in enumerate(splits):
                    g = eface[(w, u)]
                    fzs.append(max(face_z(f, Ps[k2:k2 + 1])[0], face_z(g, Ps[k2:k2 + 1])[0]))
                Zs = env.at(b, Ps, np.array(fzs), zv)
                for (f, (u, w), q), z in zip(splits, Zs):
                    g = eface.get((w, u))
                    if g is None or (u, w) not in eface or nins[f] >= REFINE_MAX_PER_FACE:
                        continue                    # already split this round
                    pts.append(q)
                    vq = len(pts) - 1
                    pf = tins[f].plan_split(u, w, vq, int(z), lambda v, f=f: hz(f, v))
                    pg = tins[g].plan_split(w, u, vq, int(z), lambda v, g=g: hz(g, v))
                    if pf is None or pg is None:
                        pts.pop()
                        continue
                    todo[f].extend(tins[f].apply(pf))
                    todo[g].extend(tins[g].apply(pg))
                    for (x, y), h in (((u, w), f), ((w, u), g)):
                        del eface[(x, y)]
                        fedges[h].discard((x, y))
                        eface[(x, vq)] = h
                        eface[(vq, y)] = h
                        fedges[h].update(((x, vq), (vq, y)))
                    zst[vq] = int(z)
                    nins[f] += 1
                    nins[g] += 1
            if not picks:
                if splits:
                    for f in fl:
                        todo[f] = sorted(set(todo[f]))
                    continue
                break
            Pp = np.array([q for _f, _t, q in picks], np.float64)
            fz = np.concatenate([face_z(f, Pp[k:k + 1]) for k, (f, _t, _q) in enumerate(picks)])
            Zp = env.at(b, Pp, fz, zv)
            for (f, tid, q), z in zip(picks, Zp):
                tin = tins[f]
                if tid not in tin.T:
                    continue
                near = [v for t in (tin.T[tid],) for v in t]
                if min((pts[v][0] - q[0]) ** 2 + (pts[v][1] - q[1]) ** 2 for v in near) < REFINE_DMIN_M ** 2:
                    continue
                pts.append(q)
                vq = len(pts) - 1
                new = tin.insert(vq, tid, int(z), lambda v, f=f: hz(f, v))
                if new is None:
                    pts.pop()
                    continue
                zst[vq] = int(z)
                nins[f] += 1
                todo[f].extend(new)
            for f in fl:
                todo[f] = sorted(set(todo[f]))
        for f in fl:
            T = tins[f].T
            lst = []
            for tid in sorted(T):
                t = T[tid]
                cr = _orient(pts[t[0]], pts[t[1]], pts[t[2]])
                if cr > 0:
                    lst.append((list(t), cr))
            out[f] = lst
    return out, np.asarray(pts, np.float64), zst


STEEP_MARGIN_MM = 10                      # float self-check margin over the gate's T (the gate itself is exact)
NEEDLE_M = 2.0e-5                         # detailed roof triangles thinner than this in plan demote the building (~3 quanta)
MERGE_M = 0.002                           # curve-made vertices merge onto a vertex within this (needle removal)
SNAP_M = 0.005                            # band curves snap to existing / curve vertices within this (no needles)
STEEP_GRAD = 1.5                          # plan gradient above which a roof triangle is (near) the gate's S class (1.73)


def steep_conflicts(items, out) -> list:
    """Float self-check of the exact gate's steep rule between the buildings of one block: S-class triangles
    (more than 60 deg from up, cos^2 = 1/4 as the gate) of two owners, same-facing and near-parallel (sin^2 <=
    1/1024 + margin), whose projections along the dominant horizontal axis of the normal sum overlap with a gap
    <= T + STEEP_MARGIN_MM anywhere on the overlap (or a sign change). LOCAL-MEASURED (rot n1): two owners' steep
    roof planes split by a party edge and stacked by the pair rule (dz = T + 1) are within T along the horizontal
    axis, i.e. DOUBLE_OWNERSHIP steep. Returns [(i, j, description)]."""
    S = {}
    for i, bm in out.items():
        V, T = bm.verts, bm.tris
        a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
        n = np.cross(b - a, c - a)
        nn = np.linalg.norm(n, axis=1)
        m = (n[:, 2] ** 2 < 0.30 * nn ** 2) & (nn > 0)     # S class plus F triangles near the 60 deg boundary (S x F)
        S[i] = (np.stack([a[m], b[m], c[m]], 1), n[m] / nn[m, None])
    keys = sorted(out)
    lim = (T_MM + STEEP_MARGIN_MM) / 1000.0
    res = []
    for x, i in enumerate(keys):
        for j in keys[x + 1:]:
            if shapely.distance(items[i].geom, items[j].geom) > 0.1:
                continue
            Pa, Ua = S[i]
            Pb, Ub = S[j]
            if not len(Pa) or not len(Pb):
                continue
            ba = shapely.box(Pa[:, :, 0].min(1) - lim, Pa[:, :, 1].min(1) - lim, Pa[:, :, 0].max(1) + lim, Pa[:, :, 1].max(1) + lim)
            bb = shapely.box(Pb[:, :, 0].min(1), Pb[:, :, 1].min(1), Pb[:, :, 0].max(1), Pb[:, :, 1].max(1))
            qa, qb = shapely.STRtree(bb).query(ba, predicate="intersects")
            for ia, ib in zip(qa.tolist(), qb.tolist()):
                u, w = Ua[ia], Ub[ib]
                if u @ w <= 0 or float(np.sum(np.cross(u, w) ** 2)) > 1.0 / 1024 * 1.2 or \
                        (u[2] ** 2 >= 0.25 and w[2] ** 2 >= 0.25):
                    continue                    # F x F is the vertical stacked rule (pair rule), not this one
                zl = (min(Pa[ia, :, 2].min(), Pb[ib, :, 2].min()), max(Pa[ia, :, 2].max(), Pb[ib, :, 2].max()))
                if Pa[ia, :, 2].max() < Pb[ib, :, 2].min() - lim or Pb[ib, :, 2].max() < Pa[ia, :, 2].min() - lim:
                    continue
                sm = u + w
                ax = 0 if abs(sm[0]) >= abs(sm[1]) else 1
                keep = [1 - ax, 2]
                A2, B2 = shapely.Polygon(Pa[ia][:, keep]), shapely.Polygon(Pb[ib][:, keep])
                if A2.area <= 0 or B2.area <= 0:
                    continue
                ov = shapely.intersection(A2, B2)
                if ov.is_empty or ov.area <= 1e-10:
                    continue
                pts = shapely.get_coordinates(ov)

                def coord(P, nrm):              # the axis coordinate of the triangle's plane at (other, z)
                    return P[0, ax] - (nrm[1 - ax] * (pts[:, 0] - P[0, 1 - ax]) + nrm[2] * (pts[:, 1] - P[0, 2])) / nrm[ax]
                if abs(u[ax]) < 1e-9 or abs(w[ax]) < 1e-9:
                    continue
                d = coord(Pa[ia], u) - coord(Pb[ib], w)
                if np.any(np.abs(d) <= lim) or (d.min() < 0 < d.max()):
                    res.append((i, j, f"overlap {ov.area:.2e} m2 gap {np.abs(d).min() * 1000:.0f} mm at "
                                      f"{np.round(Pa[ia].mean(0), 2).tolist()} zl {zl[0]:.2f}"))
                    break
            if res:
                return res
    return res


def _merge_close(noded, base_xy, rings, d=None):
    """Needle removal on the noded arrangement (M3-B2): every vertex created by band curves (not a vertex of the base
    arrangement of rings and roof lines, which stay exact) that lies within MERGE_M of another vertex is moved onto
    it (a base vertex if one is in reach, else the lexicographically smallest); zero-length segments are dropped
    and the result is re-noded. Intersections of curves with each other and with base lines are not covered by
    snapping, and two of them within micrometres make plan needles that flip in the shipped quanta."""
    d = MERGE_M if d is None else d
    segs = []
    for g in shapely.get_parts(noded):
        c = shapely.get_coordinates(g)
        segs.extend(zip(map(tuple, c[:-1]), map(tuple, c[1:])))
    pts = sorted({p for sg in segs for p in sg})
    base = {(float(x), float(y)) for x, y in base_xy}
    P = np.array(pts, np.float64)
    # a curve vertex ON a footprint ring may only move onto a base vertex (along its own ring segment, so the ring that
    # is shared exactly with ground and neighbours keeps its shape); never onto another curve vertex
    pinned = {pts[k] for k in np.flatnonzero(shapely.dwithin(rings, shapely.points(P), 1e-9))} - base
    rsegs = []                                  # ring segments: a pinned vertex may also merge with another pinned
    for g in shapely.get_parts(rings):          # vertex on the SAME ring segment (both stay on that straight line)
        c = shapely.get_coordinates(g)
        rsegs.extend(shapely.LineString([c[k], c[k + 1]]) for k in range(len(c) - 1))
    seg_of = {}
    if pinned and rsegs:
        pl = sorted(pinned)
        idx = shapely.STRtree(rsegs).nearest(shapely.points(np.array(pl, np.float64)))
        seg_of = dict(zip(pl, np.asarray(idx).tolist()))
    tree = shapely.STRtree(shapely.points(P))
    qa, qb = tree.query(shapely.points(P), predicate="dwithin", distance=d)
    rep = list(range(len(pts)))

    def find(x):
        while rep[x] != x:
            rep[x] = rep[rep[x]]
            x = rep[x]
        return x
    for a, b in zip(qa.tolist(), qb.tolist()):
        if a >= b or (pts[a] in base and pts[b] in base):
            continue
        if pts[a] in pinned and pts[b] in pinned and seg_of[pts[a]] != seg_of[pts[b]]:
            continue
        ra, rb = find(a), find(b)
        if ra == rb:
            continue
        ka, kb = (pts[ra] not in base, pts[ra]), (pts[rb] not in base, pts[rb])
        if ka <= kb:
            rep[rb] = ra
        else:
            rep[ra] = rb
    groups = {}
    for k in range(len(pts)):
        groups.setdefault(find(k), []).append(k)
    target = {}
    for r, g in groups.items():
        bs = [pts[k] for k in g if pts[k] in base]
        ps = [pts[k] for k in g if pts[k] in pinned]
        if len(bs) > 1 or (not bs and len({seg_of[q] for q in ps}) > 1):   # invalid group: keep it unmerged
            for k in g:
                target[pts[k]] = pts[k]
            continue
        t = bs[0] if bs else (min(ps) if ps else min(pts[k] for k in g))
        for k in g:
            target[pts[k]] = t
    if all(target[p] == p for p in pts):
        return noded
    out = sorted({tuple(sorted((target[a], target[b]))) for a, b in segs if target[a] != target[b]})
    return shapely.union_all(shapely.linestrings(np.array(out, np.float64)))


def _strips_post(items, F, zf, cl_val, fv, dedge, XY, T, z0, blend):
    """Transition bands from the CONSTRUCTED heights (M3-B2). Per building:
      * every internal step edge (two faces of this building, the same one >= at both ends, > T at one end), in the
        LOWER face's ring direction: band region = single-sided buffer into the lower face, width
        max(BLEND_W_M, BLEND_SLOPE x step); curve = the offset line + its two end caps;
      * every step vertex (two height clusters at one vertex): region = a disk of the same width rule intersected
        with every face of this building that is below the top cluster there; curve = the disk boundary. The disk is
        the cap: after re-noding no lower face touches the step vertex, so band vertices take the top value there
        and the lower face's value on the band's outer boundary (one height per vertex; the step becomes ONE steep
        surface on shared nodes, owned by this building: no wall pair, no vertical step);
      * every vertex where a construction rule raised a NON-band face by more than T (ground / owner-pair rules at a
        party edge, e.g. equalized to a taller neighbour): the same disk on every face of this building there, so the
        raise is absorbed by a steep band instead of a near-vertical sliver of an evidence face.
    Curves are fed raw (clipped to the footprint) to the next arrangement and cross existing edges transversally;
    regions only classify faces (representative point). Returns {item: [(region, [curves])]} ({} when nothing to do)."""
    out = {}

    def add(i, region, curves):
        region = shapely.intersection(region, items[i].geom)
        if region.is_empty or region.area <= 1e-4:
            return
        cs = []
        for c in curves:
            c = shapely.intersection(c, items[i].geom)
            cs.extend(q for q in shapely.get_parts(c) if q.geom_type in ("LineString", "LinearRing") and q.length > 1e-6)
        out.setdefault(i, []).append((region, cs))
    segs = {}
    for (a, b), g in dedge.items():
        f = dedge.get((b, a))
        if f is None or F[f][0] != F[g][0] or items[F[g][0]].model.source == "flat_demoted":
            continue
        da, db = zf(f, a) - zf(g, a), zf(f, b) - zf(g, b)
        if da >= 0 and db >= 0 and max(da, db) > T:
            segs.setdefault((F[g][0], g), []).append((shapely.LineString([XY[a], XY[b]]), max(da, db)))
    for (i, g), sl in sorted(segs.items()):
        w = max(BLEND_W_M, BLEND_SLOPE_NL * max(d for _, d in sl) / 1000.0)
        merged = shapely.line_merge(shapely.union_all([l for l, _ in sl]), directed=True)
        for m in shapely.get_parts(merged):
            band = shapely.buffer(m, w, single_sided=True, cap_style="flat", join_style="mitre")
            off = shapely.offset_curve(m, w, join_style="mitre")
            c = np.asarray(m.coords)
            curves = [off]
            if not m.is_ring and not off.is_empty and off.geom_type == "LineString":
                oc = np.asarray(off.coords)
                curves += [shapely.LineString([c[0], oc[0]]), shapely.LineString([c[-1], oc[-1]])]
            add(i, shapely.intersection(band, F[g][4]), curves)
    disks = {}
    for (i, v), vals in cl_val.items():
        if len(vals) < 2 or items[i].model.source == "flat_demoted":
            continue
        top = max(vals)
        w = max(BLEND_W_M, BLEND_SLOPE_NL * (top - min(vals)) / 1000.0)
        low = [f for f in fv[(i, v)] if zf(f, v) < top]
        disks.setdefault((i, v), [0.0, set()])
        disks[(i, v)][0] = max(disks[(i, v)][0], w)
        disks[(i, v)][1].update(low)
    raised = {}
    for (f, v), z in sorted(z0.items()):
        e = zf(f, v) - z
        if not blend[f] and e > T:
            raised[(f, v)] = e
    rsegs = {}                                  # raised ring edges: a strip along the ring (no sliver at the ring)
    on_ring = set()
    for (a, b), f in dedge.items():
        g = dedge.get((b, a))
        if g is not None and F[g][0] == F[f][0]:
            continue
        e = max(raised.get((f, a), 0), raised.get((f, b), 0))
        if e > T:
            rsegs.setdefault((F[f][0], f), []).append((shapely.LineString([XY[a], XY[b]]), e))
            on_ring.update(((f, a), (f, b)))
    for (i, f), sl in sorted(rsegs.items()):
        w = max(BLEND_W_M, BLEND_SLOPE_NL * max(d for _, d in sl) / 1000.0)
        merged = shapely.line_merge(shapely.union_all([l for l, _ in sl]), directed=True)
        for m in shapely.get_parts(merged):
            band = shapely.buffer(m, w, single_sided=True, cap_style="flat", join_style="mitre")
            off = shapely.offset_curve(m, w, join_style="mitre")
            c = np.asarray(m.coords)
            curves = [off]
            if not m.is_ring and not off.is_empty and off.geom_type == "LineString":
                oc = np.asarray(off.coords)
                curves += [shapely.LineString([c[0], oc[0]]), shapely.LineString([c[-1], oc[-1]])]
            add(i, shapely.intersection(band, F[f][4]), curves)
    for (f, v), e in sorted(raised.items()):
        if (f, v) in on_ring:
            continue
        i = F[f][0]
        disks.setdefault((i, v), [0.0, set()])
        disks[(i, v)][0] = max(disks[(i, v)][0], BLEND_W_M, BLEND_SLOPE_NL * e / 1000.0)
        disks[(i, v)][1].update(fv[(i, v)])
    for (i, v), (w, fs) in sorted(disks.items()):
        # M3-B3: the octagon circumscribes the ramp field's cone foot (its edge midpoints at w, not w cos(pi/8))
        disk = shapely.Point(XY[v]).buffer(w / math.cos(math.pi / 8), quad_segs=2)
        reg = shapely.union_all([shapely.intersection(disk, F[f][4]) for f in sorted(fs)])
        add(i, reg, [shapely.boundary(disk)])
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


def semantics_nl(model: RoofModel | None, base: float, roof_mm: int, st: dict | None = None, height_kind="OBSERVED",
                 replaced: str | None = None) -> dict:
    """Living-world semantics with one kind per property (OBSERVED / INFERRED / PROCEDURAL / UNKNOWN) and, per
    M3-B2, a lower-case property-level provenance for roof_shape / height / material and a content class per
    component (roof, walls: PHYSICAL = carried by the shell and collision; facade detail: VISUAL-ONLY)."""
    a = model.attrs if model is not None and model.source == "3dbag_lod22" else {}
    st = st or {}
    floors = a.get("floors")
    out = {"usage": "unknown", "usage_kind": "UNKNOWN",                       # BAG gebruiksdoel not ingested
           "roof_type": a.get("roof_type", "unknown"), "roof_type_kind": "OBSERVED" if a else "UNKNOWN",
           "roof_material_class": "unknown", "roof_material_kind": "UNKNOWN",
           "content_class": "PHYSICAL", "roof_content_class": "PHYSICAL", "wall_content_class": "PHYSICAL"}
    out.update(_shape_prov(model, st, replaced), height_prov=height_kind.lower(), material_prov="unknown")
    if isinstance(floors, int) and floors > 0:
        out.update(floors=floors, floors_kind="INFERRED")                    # 3D BAG estimate from height
    out.update(_facade(base, roof_mm, floors if isinstance(floors, int) and floors > 0 else None))
    for k in ("bag3d_part_ids", "bag3d_rmse_lod22_mm", "bag3d_pw_source", "bag3d_roof_faces"):
        if a.get(k) is not None:
            out[k] = a[k]
    return out


def _shape_prov(model, st, replaced):
    """roof_shape_prov: observed (evidence faces, no construction edit, no band, covered), inferred (evidence or a
    tag with constructed parts: bands, edits, extension, template), unknown (flat default without evidence).
    part_lineage: the pand (feature key) stays the authoritative object; its parts are the evidence faces (stable
    external keys in roof_part_ids) and every replaced part names its replacement and reason."""
    if model is None:
        if replaced:
            return {"roof_shape_prov": "inferred", "part_lineage": f"replaced:flat_lod1_top;reason:{replaced}"}
        return {"roof_shape_prov": "unknown", "part_lineage": "none:no_roof_evidence;flat_default"}
    edits = st.get("roof_edit_vertices", 0) or st.get("roof_band_mm2", 0) or st.get("roof_uncovered_mm2", 0)
    kind = "inferred" if (edits or model.source != "3dbag_lod22") else "observed"
    rs = []
    if st.get("roof_band_mm2", 0):
        rs.append("step_or_raise_ramp_band")
    if st.get("roof_uncovered_mm2", 0):
        rs.append("uncovered_extension")
    if st.get("roof_edit_vertices", 0):
        rs.append("construction_edit")
    return {"roof_shape_prov": kind,
            "part_lineage": f"parts:{model.source};replacements:{','.join(rs) if rs else 'none'}"}


def _facade(base, roof_mm, floors):
    h = roof_mm - int(round(base * 1000.0))
    n = floors if floors else max(1, int(h // 3000))
    return {"facade_model": "window_grid@1", "facade_kind": "PROCEDURAL", "facade_content_class": "VISUAL-ONLY",
            "facade_channel": "MATERIAL-LEVEL", "facade_storey_mm": int(h // n) if n else h, "facade_bay_mm": FACADE_BAY_MM,
            "emissive_regions": "window_grid_placeholder", "emissive_kind": "PROCEDURAL"}


def mesh_block_demoting(items, mods, flat_top, steps="blend"):
    """mesh_block; a building whose edited roof became near-vertical is demoted to its flat LoD1 top (on the 2T
    lattice, admissible against every flat neighbour) and the block is re-meshed. Returns (result, demoted keys)."""
    demoted = []
    while True:
        try:
            return mesh_block(items, steps), demoted
        except BlockFail as e:
            i = e.idx
            if i is None or mods[i] is None:
                raise
            items[i] = Item(items[i].key, items[i].geom, items[i].base, flat_model(flat_top[i], "flat_demoted"),
                            items[i].ground)
            mods[i] = None
            demoted.append((items[i].key, str(e).split(": ", 1)[-1].split(" (")[0].split(" [")[0]))
            if os.environ.get("O3E_BD_DEBUG"):
                _DBG.append(str(e)[:400])


def mesh_block_ladder(items, mods, flat_top, rungs=("blend", "blend_m3b")):
    """Fail-closed ladder per block: M3-B2 constructed-height bands -> M3-B raw-plane bands -> None (LoD1 path).
    items / mods are updated in place with the demotions of the rung that succeeded."""
    it0, md0, why = list(items), list(mods), ""
    for rung in rungs:
        items[:], mods[:] = list(it0), list(md0)
        try:
            res, dem = mesh_block_demoting(items, mods, flat_top, rung)
            return res, dem, rung, why
        except BlockFail as e:
            why = (why + " | " if why else "") + f"{rung}: {e}"
            if os.environ.get("O3E_BD_DEBUG"):
                _DBG.append("BLOCK " + why[:300])
    items[:], mods[:] = it0, md0
    return None, [], None, why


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
    out, rep = {}, {"version": BD_VERSION_NL, "blocks": 0, "buildings": 0, "excluded_blocks_touching_protected": len(excluded),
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
        orig = list(mods)
        res, dem, rung, why = mesh_block_ladder(items, mods, [plans[id(cand[j])]["top"] for j in g])
        if res is None:
            rep["failed_blocks"].append({"keys": [it.key for it in items][:5], "n": len(items), "why": why[:160]})
            continue
        rep.setdefault("rungs", {})[rung] = rep.setdefault("rungs", {}).get(rung, 0) + 1
        rep["blocks"] += 1
        rep["demoted_to_flat"] = rep.get("demoted_to_flat", 0) + len(dem)
        for _k, why in dem:
            rep.setdefault("demote_reasons", {})[why] = rep.setdefault("demote_reasons", {}).get(why, 0) + 1
        whys = dict(dem)
        for k, j in enumerate(g):
            out[id(cand[j])] = (res[k], mods[k], orig[k], whys.get(items[k].key))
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
    bm, model, orig, why = detail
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
    if st["roof_band_mm2"]:
        steps += ("roof-step-band@1",)
    attrs.update(material="building", z_rule=rule, base_mm=int(round(plan["base"] * 1000)), roof_mm=roof_mm,
                 lod="LoD2.2 roof from 3D BAG faces on the BGT footprint" if model is not None else
                 (f"LoD1-like flat top (demoted: {why})" if orig is not None
                  else "LoD1-like flat top (no 3D BAG LoD2.2 match) in a detailed block"),
                 detail_version=BD_VERSION_NL, **st)
    covered = model is not None and st["roof_uncovered_mm2"] <= 0.05 * p.geom.area * 1e6
    hk = Kind.OBSERVED if (covered and st["roof_edit_vertices"] == 0 and st["roof_band_mm2"] == 0) else Kind.INFERRED
    replaced = None if (model is not None or orig is None) else (why or "demoted")
    attrs.update(semantics_nl(orig if model is not None else None, plan["base"], roof_mm, st,
                              hk.name, replaced))
    if model is None and orig is not None:
        attrs.update({k: v for k, v in semantics_nl(orig, plan["base"], roof_mm).items()
                      if k.startswith("bag3d_") or k in ("roof_type", "roof_type_kind", "floors", "floors_kind")})
    fpk = scene.footprint_kind(p)
    asr = (("footprint", fpk), ("height", hk), ("surface", Kind.INFERRED))
    scene._add(scene.inputs[p.inp].source_id, r.key, "building", meet(k for _, k in asr), bm.verts, bm.tris, attrs,
               combine_prov(scene.prov(p.inp, r), extra, steps), assertions=asr)


# ---- Bergen (OSM) -------------------------------------------------------------------------------------------------------
ROOF_EDIT_TAG = "o3e:roof_edit"           # EDIT-12: marker tag written by the ops merge (never exported as an attribute)
ROOF_PITCH_DEG = 30.0                    # ESTIMATE: default pitch when OSM gives no roof:height / roof:levels


def _osm_num(s):
    import re
    m = re.match(r"^\s*([0-9]+(?:[.,][0-9]+)?)\s*(m)?\s*$", str(s or ""))
    return float(m.group(1).replace(",", ".")) if m else None


def osm_eave_ridge(tags, base, geom, plan, P, ext: bool = False):
    """(eave, ridge, rule) for a roof:shape template. height = top (ridge); building:levels = walls (eave);
    roof:height, roof:levels x storey or the default pitch over the half width give the roof rise (INFERRED).
    ext (EDIT-12, param roof_shapes): roof:angle (pitch) is read after roof:levels, the run follows an explicit roof:direction frame,
    and a lidar-derived LoD1 top is the RIDGE (the cloud already contains the roof), never the eave."""
    box = shapely.minimum_rotated_rectangle(geom)
    c = np.asarray(box.exterior.coords)[:4]
    half = 0.5 * float(min(np.hypot(*(c[1] - c[0])), np.hypot(*(c[2] - c[1]))))
    shape = OSM_SHAPES.get(str(tags.get("roof:shape", "")).strip(), "flat")
    run = half if shape in ("gabled", "hipped", "pyramidal") else 2 * half
    fr = _frame_override(geom, tags, shape) if ext else None
    if fr is not None and shape in ("gabled", "hipped", "skillion"):
        run = fr[4] / 2.0 if shape != "skillion" else fr[4]
    storey = P["storey_height_mm"] / 1000.0
    rh, rrule = _osm_num(tags.get("roof:height")), "roof_height_tag"
    if rh is None and _osm_num(tags.get("roof:levels")) is not None:
        rh, rrule = _osm_num(tags.get("roof:levels")) * storey, "roof_levels_x_storey"
    if ext and (rh is None or rh <= 0) and _osm_num(tags.get("roof:angle")) is not None:
        ang = min(max(_osm_num(tags.get("roof:angle")), 1.0), 60.0)
        rh, rrule = run * math.tan(math.radians(ang)), "roof_angle_tag"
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
    elif ext and str(plan.get("rule", "")).startswith("lidar_roof"):
        ridge = plan["roof"]
        eave = max(base + 2.0, ridge - rh)
        rule = "lidar_top_ridge"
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
    mode = scene.P.get("roof_shapes")              # EDIT-12: "tags" (every roof:shape tag) | "ops" (only roofs set by an op) | absent
    legacy = scene.P.get("building_detail") == "osm_roof_shape"
    edited = frozenset(getattr(scene, "roof_edit_keys", ()))   # EDIT-15 9: the roofs an op sets, from the merge PLAN (never a tag of the source)
    if mode == "ops" and not legacy:                # ops only: an untargeted building is never part of a detailed block (never remeshed)
        cand = [p for p in cand if p.rec.key in edited]
        blocks, excluded = blocks_of([p.geom for p in cand], _ring_keys(prot))
        rep["excluded_blocks_touching_protected"] = len(excluded)
    for g in blocks:
        items, mods = [], []
        for j in g:
            p = cand[j]
            pl = plans[id(p)]
            tg = p.rec.data.tags
            ext = mode == "tags" or (mode == "ops" and p.rec.key in edited)
            m, why = None, None
            if "roof:shape" in tg and (mode != "ops" or legacy or p.rec.key in edited):
                eave, ridge, rule = osm_eave_ridge(tg, pl["base"], p.geom, pl, scene.P, ext)
                gmax = scene.ring_ground_max(p.geom)
                lift = max(0.0, gmax + min_above - eave)
                m = osm_roof_model(p.geom, tg, eave + lift, ridge + lift, ext)
                if m is not None:
                    m.attrs.update(roof_height_rule=rule, roof_slope_raise_mm=int(round(lift * 1000)))
                else:
                    why = "flat_or_not_rectangular"
                    if ext and OSM_SHAPES.get(str(tg.get("roof:shape", "")).strip()) not in (None, "flat"):
                        scene._roof_fallback = getattr(scene, "_roof_fallback", {})
                        scene._roof_fallback[p.rec.key] = why if ridge + lift - eave - lift >= 0.3 else "rise_below_0.3m"
                    elif ext and OSM_SHAPES.get(str(tg.get("roof:shape", "")).strip()) is None:
                        scene._roof_fallback = getattr(scene, "_roof_fallback", {})
                        scene._roof_fallback[p.rec.key] = "shape_unsupported"
            if why:
                rep["no_template_reason"][why] = rep["no_template_reason"].get(why, 0) + 1
            mods.append(m)
            items.append(Item(p.rec.key, p.geom, pl["base"], m if m is not None else flat_model(pl["roof"]),
                              _ground_fn(scene, p.geom)))
        if all(m is None for m in mods):
            continue
        # Bergen keeps the M3-B rung: OSM templates have no roof steps and no OSM building:part exists locally
        # (DESIGN_M3B2), so its delivered roofs stay as M3-B made them
        res, dem, rung, why = mesh_block_ladder(items, mods, [plans[id(cand[j])]["roof"] for j in g], ("blend_m3b",))
        if res is None:
            rep["failed_blocks"].append({"keys": [it.key for it in items][:5], "n": len(items), "why": why[:160]})
            continue
        rep.setdefault("rungs", {})[rung] = rep.setdefault("rungs", {}).get(rung, 0) + 1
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
    if st.get("roof_band_mm2"):
        steps.append("roof-step-band@1")
    attrs.update({f"osm_{k.replace(':', '_')}": val for k, val in sorted(tg.items())
                  if k in ("building", "height", "building:levels", "name", "ref:bygningsnr", "roof:shape",
                           "roof:height", "roof:levels", "roof:material", "building:material")})
    if scene.P.get("roof_shapes") == "tags" or (scene.P.get("roof_shapes") == "ops" and b.key in getattr(scene, "roof_edit_keys", ())):
        # EDIT-12 (flag off: attributes byte-identical to M3-B); EDIT-15: in "ops" mode only the roofs an op sets
        attrs.update({f"osm_{k.replace(':', '_')}": val for k, val in sorted(tg.items())
                      if k in ("roof:angle", "roof:direction", "roof:orientation")})
        fb = getattr(scene, "_roof_fallback", {}).get(b.key)
        if fb and model is None:
            attrs["roof_fallback"] = fb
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
           "roof_material_kind": "OBSERVED" if "roof:material" in tg else "UNKNOWN", "content_class": "PHYSICAL",
           "roof_content_class": "PHYSICAL", "wall_content_class": "PHYSICAL",
           # property-level provenance (M3-B2): the template SHAPE is inferred from an observed tag; flat untagged
           # roofs have no shape evidence; height follows the height assertion; material only from roof:material
           "roof_shape_prov": "inferred" if model is not None else ("observed" if tg.get("roof:shape") == "flat"
                                                                    else "unknown"),
           "height_prov": (Kind.INFERRED if model is not None else plan["kind"]).name.lower(),
           "material_prov": "observed" if "roof:material" in tg else "unknown",
           "part_lineage": "parts:none_in_source(osm building:part absent locally)"}
    if lv:
        sem.update(floors=int(lv), floors_kind="OBSERVED")
    sem.update(_facade(plan["base"], roof_mm, int(lv) if lv else None))
    attrs.update(sem)
    asr = (("footprint", scene.footprint_kind(p)), ("height", Kind.INFERRED if model is not None else plan["kind"]),
           ("surface", Kind.INFERRED))
    scene._add(None, b.key, "building", meet(k for _, k in asr), bm.verts, bm.tris, attrs,
               combine_prov(scene.osm_prov(), [scene.dtm_prov], tuple(steps)), assertions=asr)
