"""Build the detail-bearing parent surface per tile, the placements, validation, incremental diff, and gate claims.
ONE mechanism: a parent surface (lattice of cells) + an ordered list of detail records. Each record contributes
(a) a displacement spec (model.Pothole.disp), (b) a triangle label (sub-feature id) resolved per triangle, (c) placements.
Visual and collision meshes are two resolutions of the SAME spec; neither is derived from the other."""
from __future__ import annotations

import hashlib
import struct
from dataclasses import dataclass, field

import numpy as np

from . import model as M

CELL = 1 << 15                 # 250 mm coarse cell
TILE_CELLS = 16                # 4 m tile
TILE = CELL * TILE_CELLS
RATIO = {"visual": 4, "collision": 4}      # collision 2 was measured too coarse (25 mm error at 80 mm depth)


@dataclass
class Scene:
    parent_id: str
    ntx: int
    nty: int
    z0_q: int = 0
    potholes: list = field(default_factory=list)
    placements: list = field(default_factory=list)
    parent_evidence: str = "DERIVED"

    def extent(self):
        return self.ntx * TILE, self.nty * TILE


# ---- validation -------------------------------------------------------------------------------------------------------
def validate_records(sc) -> list:
    """Checks that do not depend on the parent's shape (shared with detail/parent.py)."""
    errs = []
    ids = {}
    for d in list(sc.potholes) + list(sc.placements):
        ids.setdefault(d.id, []).append(d)
        if d.parent_id != sc.parent_id:
            errs.append(("UNKNOWN_PARENT", d.id))
        ev = d.evidence
        if set(ev) != set(M.PROPS) or any(v not in M.EVIDENCE for v in ev.values()):
            errs.append(("EVIDENCE_MISSING", d.id))
            continue
        if "OBSERVED" in ev.values():
            src = d.source
            if not src or not all(k in src for k in ("dataset", "version", "resolution_mm")):
                errs.append(("OBSERVED_WITHOUT_SOURCE", d.id))
            elif isinstance(d, M.Pothole) and src["resolution_mm"] > d.depth_mm:
                errs.append(("OBSERVED_BELOW_RESOLUTION", d.id))
    for i, ds in ids.items():
        if len(ds) > 1:
            errs.append(("DUPLICATE_DETAIL_ID", i))
    for p in sc.potholes:
        if not (0 < p.floor_radius_mm < p.radius_mm and p.depth_mm > 0 and p.rim_width_mm > 0 and p.rim_height_mm >= 0):
            errs.append(("PARAM_RANGE", p.id))
    for a in sc.placements:
        if a.asset_id not in M.ASSETS:
            errs.append(("UNKNOWN_ASSET", a.id))
        elif (a.recess_mm > 0) != (M.ASSETS[a.asset_id]["collision"] == "OWN_SURFACE") or a.recess_mm < 0:
            errs.append(("RECESS_DEPTH", a.id))
    # conflicts: pothole vs pothole influence discs, asset footprint vs pothole influence disc
    discs = [(p.id, *p.centre_q(), p.influence_q()) for p in sc.potholes]
    for a in sc.placements:
        if a.asset_id in M.ASSETS:
            discs.append((a.id, M.mm_to_q(a.s_mm), M.mm_to_q(a.t_mm), a.footprint_q()))
    for i in range(len(discs)):
        for j in range(i + 1, len(discs)):
            (ia, xa, ya, ra), (ib, xb, yb, rb) = discs[i], discs[j]
            if (xa - xb) ** 2 + (ya - yb) ** 2 < (ra + rb) ** 2:
                errs.append(("DETAIL_CONFLICT", tuple(sorted((ia, ib)))))
    return errs


def validate_scene(sc: Scene) -> list:
    errs = validate_records(sc)
    W, Hh = sc.extent()
    for p in sc.potholes:
        x0, y0, x1, y1 = p.bbox_q()
        if x0 < CELL or y0 < CELL or x1 > W - CELL or y1 > Hh - CELL:
            errs.append(("OUT_OF_PARENT", p.id))
    for a in sc.placements:
        if a.asset_id in M.ASSETS and M.ASSETS[a.asset_id]["collision"] == "OWN_SURFACE":
            errs.append(("RECESS_UNSUPPORTED", a.id))          # the flat lattice cannot cut the parent: use parent.py
    return errs


# ---- lattice ----------------------------------------------------------------------------------------------------------
def refined_cells(sc: Scene) -> set:
    out = set()
    for p in sc.potholes:
        x0, y0, x1, y1 = p.bbox_q()
        for ci in range(x0 // CELL, (x1 - 1) // CELL + 1):
            for cj in range(y0 // CELL, (y1 - 1) // CELL + 1):
                out.add((ci, cj))
    return out


def affected_tiles(sc_potholes, sc: Scene) -> set:
    """Tiles whose bytes may depend on these potholes: bbox expanded by one cell (transition cells)."""
    out = set()
    for p in sc_potholes:
        x0, y0, x1, y1 = p.bbox_q()
        for tx in range((x0 - CELL) // TILE, (x1 + CELL - 1) // TILE + 1):
            for ty in range((y0 - CELL) // TILE, (y1 + CELL - 1) // TILE + 1):
                out.add((tx, ty))
    return out


def surface_z(sc: Scene, x: int, y: int):
    """THE SPEC: authoritative height and label at (x, y) q."""
    z, lab = sc.z0_q, None
    for p in sc.potholes:
        dz, reg = p.disp(x, y)
        if reg:
            z += dz
            lab = M.sub_id(p.id, reg)
    return z, lab


def _build_tile(sc: Scene, tx: int, ty: int, ratio: int, R: set):
    verts, index = [], {}

    def V(x, y):
        k = (x, y)
        if k not in index:
            index[k] = len(verts)
            verts.append((x, y, surface_z(sc, x, y)[0]))
        return index[k]

    tris = []
    ncx, ncy = sc.ntx * TILE_CELLS, sc.nty * TILE_CELLS
    for ci in range(tx * TILE_CELLS, (tx + 1) * TILE_CELLS):
        for cj in range(ty * TILE_CELLS, (ty + 1) * TILE_CELLS):
            x0, y0 = ci * CELL, cj * CELL
            me = (ci, cj) in R
            nb = lambda a, b: (a, b) in R                                   # noqa: E731
            k = [ratio if (me or nb(ci, cj - 1)) else 1, ratio if (me or nb(ci + 1, cj)) else 1,
                 ratio if (me or nb(ci, cj + 1)) else 1, ratio if (me or nb(ci - 1, cj)) else 1]   # S E N W
            if me:
                st = CELL // ratio
                for a in range(ratio):
                    for b in range(ratio):
                        p00, p10 = V(x0 + a * st, y0 + b * st), V(x0 + (a + 1) * st, y0 + b * st)
                        p11, p01 = V(x0 + (a + 1) * st, y0 + (b + 1) * st), V(x0 + a * st, y0 + (b + 1) * st)
                        tris += [(p00, p10, p11), (p00, p11, p01)]
            elif max(k) == 1:
                p00, p10, p11, p01 = V(x0, y0), V(x0 + CELL, y0), V(x0 + CELL, y0 + CELL), V(x0, y0 + CELL)
                tris += [(p00, p10, p11), (p00, p11, p01)]
            else:
                poly = [(x0 + CELL * i // k[0], y0) for i in range(k[0])]
                poly += [(x0 + CELL, y0 + CELL * i // k[1]) for i in range(k[1])]
                poly += [(x0 + CELL - CELL * i // k[2], y0 + CELL) for i in range(k[2])]
                poly += [(x0, y0 + CELL - CELL * i // k[3]) for i in range(k[3])]
                c = V(x0 + CELL // 2, y0 + CELL // 2)
                ids = [V(*p) for p in poly]
                tris += [(c, ids[i], ids[(i + 1) % len(ids)]) for i in range(len(ids))]
    labels = []
    for a, b, c in tris:
        cx = (verts[a][0] + verts[b][0] + verts[c][0]) // 3
        cy = (verts[a][1] + verts[b][1] + verts[c][1]) // 3
        labels.append(surface_z(sc, cx, cy)[1])
    return np.asarray(verts, np.int64), np.asarray(tris, np.int64), labels


def _material_of(sc: Scene, label):
    if label is None:
        return "asphalt"
    for p in sc.potholes:
        if label.startswith(p.id + M.SUB_SEP):
            return p.record()["materials"][label.split(M.SUB_SEP, 1)[1]]
    raise KeyError(label)


def tile_bytes(sc: Scene, tx: int, ty: int, kind: str, R: set):
    v, t, labels = _build_tile(sc, tx, ty, RATIO[kind], R)
    table = sorted({l for l in labels if l})
    head = {"tile": [tx, ty], "kind": kind, "parent": sc.parent_id, "nv": len(v), "nt": len(t)}
    body = struct.pack("<8s", b"O3ETILE1") + M.canon(head) + b"\n" + v.astype("<i8").tobytes() + t.astype("<u4").tobytes()
    if kind == "visual":
        ix = np.asarray([table.index(l) + 1 if l else 0 for l in labels], "<u2")
        mats = {l: _material_of(sc, l) for l in table}
        body += ix.tobytes() + M.canon({"labels": table, "materials": mats, "base": "asphalt"})
    return body, v, t, labels


# ---- product ----------------------------------------------------------------------------------------------------------
@dataclass
class Product:
    scene: Scene
    tiles: dict              # (tx, ty) -> {"visual": bytes, "collision": bytes}
    meshes: dict             # (tx, ty, kind) -> (verts, tris, labels)
    details: dict            # detail_id -> canonical record bytes
    digests: dict            # "tile:tx,ty:kind" | "detail:id" -> sha256 hex

    def digest(self) -> str:
        return hashlib.sha256(M.canon(self.digests)).hexdigest()


def build(sc: Scene) -> Product:
    errs = validate_scene(sc)
    if errs:
        raise ValueError(errs)
    sc = Scene(sc.parent_id, sc.ntx, sc.nty, sc.z0_q, sorted(sc.potholes, key=lambda p: p.id),
               sorted(sc.placements, key=lambda a: a.id), sc.parent_evidence)
    R = refined_cells(sc)
    tiles, meshes, digests = {}, {}, {}
    for tx in range(sc.ntx):
        for ty in range(sc.nty):
            tiles[(tx, ty)] = {}
            for kind in ("visual", "collision"):
                b, v, t, l = tile_bytes(sc, tx, ty, kind, R)
                tiles[(tx, ty)][kind] = b
                meshes[(tx, ty, kind)] = (v, t, l)
                digests[f"tile:{tx},{ty}:{kind}"] = hashlib.sha256(b).hexdigest()
    details = {}
    for p in sc.potholes:
        details[p.id] = M.canon(p.record())
    for a in sc.placements:
        details[a.id] = M.canon(placement_record(sc, a, meshes))
    for i, b in details.items():
        digests["detail:" + i] = hashlib.sha256(b).hexdigest()
    return Product(sc, tiles, meshes, details, digests)


def surface_height_from_mesh(meshes, x: int, y: int, kind="collision"):
    """Height of the DELIVERED mesh at (x, y): vertical ray against the tile triangles (integer barycentrics)."""
    tx, ty = x // TILE, y // TILE
    v, t, _ = meshes[(tx, ty, kind)]
    return ray_z(v, t, x, y)


def ray_z(v, t, x, y):
    A, B, C = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    near = (np.minimum(np.minimum(A[:, 0], B[:, 0]), C[:, 0]) <= x) & (np.maximum(np.maximum(A[:, 0], B[:, 0]), C[:, 0]) >= x) & \
           (np.minimum(np.minimum(A[:, 1], B[:, 1]), C[:, 1]) <= y) & (np.maximum(np.maximum(A[:, 1], B[:, 1]), C[:, 1]) >= y)
    for i in np.flatnonzero(near):
        a, b, c = A[i], B[i], C[i]
        area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        w0 = (b[0] - x) * (c[1] - y) - (b[1] - y) * (c[0] - x)
        w1 = (c[0] - x) * (a[1] - y) - (c[1] - y) * (a[0] - x)
        w2 = area - w0 - w1
        if area > 0 and w0 >= 0 and w1 >= 0 and w2 >= 0:
            return (int(w0) * int(a[2]) + int(w1) * int(b[2]) + int(w2) * int(c[2])) / int(area)
    return None


def placement_record(sc: Scene, a: M.Placement, meshes) -> dict:
    x, y = M.mm_to_q(a.s_mm), M.mm_to_q(a.t_mm)
    z = surface_height_from_mesh(meshes, x, y, "visual")
    zq = int(round(z))
    return {"instance_id": a.id, "asset_id": a.asset_id, "asset_digest": M.asset_digest(a.asset_id),
            "parent": {"feature_id": a.parent_id, "key": a.key, "s_mm": a.s_mm, "t_mm": a.t_mm,
                       "tile": [x // TILE, y // TILE]},
            "transform": {"t_q": [x, y, zq], "yaw_mdeg": a.yaw_mdeg, "scale_ppm": 1_000_000, "align": "SURFACE_NORMAL"},
            "evidence": dict(a.evidence), "basis": a.basis, "source": a.source,
            "content_class": M.ASSETS[a.asset_id]["content"], "collision": M.ASSETS[a.asset_id]["collision"]}


def diff(a: Product, b: Product) -> dict:
    ks = set(a.digests) | set(b.digests)
    ch = sorted(k for k in ks if a.digests.get(k) != b.digests.get(k))
    return {"changed": ch, "changed_tiles": sorted({tuple(map(int, k.split(":")[1].split(","))) for k in ch if k.startswith("tile:")}),
            "changed_details": sorted(k[7:] for k in ch if k.startswith("detail:"))}


# ---- gate + collision checks ----------------------------------------------------------------------------------------------
def claim(prod: Product, kind="visual", owner=None):
    from compiler.ownership_exact import Claim
    from compiler.tests import fixtures_rca as F
    V = np.concatenate([prod.meshes[(k[0], k[1], kind)][0] for k in sorted({(a, b) for a, b, _ in prod.meshes})])
    T = np.concatenate([prod.meshes[(k[0], k[1], kind)][1] + off for k, off in _offsets(prod, kind)])
    return F.claim_q(owner or prod.scene.parent_id, "road", V[T])


def _offsets(prod, kind):
    off, out = 0, []
    for k in sorted({(a, b) for a, b, _ in prod.meshes}):
        out.append((k, off))
        off += len(prod.meshes[(k[0], k[1], kind)][0])
    return out


def gate(claims):
    from compiler.ownership_exact import validate
    from compiler.tests import fixtures_rca as F
    return validate(claims, [], F.FRAME)


def collision_depth_error(prod: Product, p: M.Pothole, step_q=1 << 11, kind="collision", mesh_scene=None):
    """Vertical-ray samples over the pothole footprint vs the analytic spec: list of (r_q, error_q)."""
    sc = mesh_scene or prod.scene
    cx, cy = p.centre_q()
    R = p.influence_q()
    errs = []
    for x in range(cx - R, cx + R + 1, step_q):
        for y in range(cy - R, cy + R + 1, step_q):
            z = surface_height_from_mesh(prod.meshes, x, y, kind)
            if z is None:
                errs.append((None, None))
                continue
            errs.append((((x - cx) ** 2 + (y - cy) ** 2) ** 0.5, z - surface_z(prod.scene, x, y)[0]))
    return errs


def check_placement(prod: Product, rec: dict, tol_q: int = 131) -> list:
    """Placement is on the delivered surface (tol ~1 mm) and bound to an existing parent / known asset digest."""
    errs = []
    x, y, z = rec["transform"]["t_q"]
    zs = surface_height_from_mesh(prod.meshes, x, y, "visual")
    if zs is None or abs(zs - z) > tol_q:
        errs.append("FLOATING_OR_BURIED")
    if rec["parent"]["feature_id"] != prod.scene.parent_id:
        errs.append("UNKNOWN_PARENT")
    if rec["asset_id"] not in M.ASSETS or M.asset_digest(rec["asset_id"]) != rec["asset_digest"]:
        errs.append("ASSET_DIGEST_MISMATCH")
    return errs


def _pseudo(dx, dy):
    from fractions import Fraction
    d = abs(dx) + abs(dy)
    f = Fraction(abs(dy), d) if d else Fraction(0)
    return (0 if dx >= 0 <= dy else 1 if dx < 0 <= dy else 2 if dx < 0 else 3, f if dx >= 0 <= dy or (dx < 0 and dy < 0) else 1 - f)


def material_boundary(prod: Product, p: M.Pothole) -> list:
    """Edges between triangles of different resolved material inside the detail's footprint, with stable ids
    detail_id/edge/<k>, k = ordinal around the centre (exact pseudo-angle order)."""
    mat = {}
    for (tx, ty, kind), (v, t, labels) in prod.meshes.items():
        if kind != "visual":
            continue
        for tri, lab in zip(t, labels):
            m = _material_of(prod.scene, lab)
            for i in range(3):
                a, b = tuple(int(c) for c in v[tri[i]][:2]), tuple(int(c) for c in v[tri[(i + 1) % 3]][:2])
                mat.setdefault((min(a, b), max(a, b)), set()).add(m)
    cx, cy = p.centre_q()
    R = p.influence_q()
    edges = []
    for (a, b), ms in mat.items():
        if len(ms) > 1 and abs(a[0] - cx) <= R and abs(a[1] - cy) <= R:
            edges.append((a, b))
    edges.sort(key=lambda e: (_pseudo(e[0][0] + e[1][0] - 2 * cx, e[0][1] + e[1][1] - 2 * cy), e))
    return [{"id": f"{p.id}/edge/{k}", "a": a, "b": b} for k, (a, b) in enumerate(edges)]
