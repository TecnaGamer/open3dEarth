"""DETAIL-2: detail on a DELIVERED parent triangle mesh (sloped, crowned, any single sheet), tiles keyed on their parent
input, and a recessed cover as a real partition of the parent. Opt-in, not wired into any pipeline. See
compiler/real/DESIGN_DETAIL1.md (DETAIL-2). Integer quanta throughout; exact predicates use Python ints."""
from __future__ import annotations

import hashlib
import struct
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import build as B
from . import model as M

LMAX2 = 2 * (1 << 13) ** 2          # refined plan edge <= diagonal of a 62.5 mm square
ON_EPS = 131                        # q (1 mm): a vertex this close to the recess circle is ON it
MARGIN = B.CELL                     # a detail's influence stays this far inside the parent perimeter
RECESS_GAP = 1 << 14                # 125 mm clear between a recess circle and any other detail (ring stays undisplaced)
BUCKET = 1 << 17
KINDS = ("visual", "collision")


def _orient(a, b, c) -> int:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _plane_z(tri, x, y) -> int:
    """z of the triangle's plane at (x, y), rounded once: floor(v + 1/2)."""
    a, b, c = tri
    area = _orient(a, b, c)
    p = (x, y)
    w0, w1 = _orient(p, b, c), _orient(a, p, c)
    num = w0 * a[2] + w1 * b[2] + (area - w0 - w1) * c[2]
    return (2 * num + area) // (2 * area)


def _digest_tris(tris) -> str:
    return hashlib.sha256(np.asarray(tris, "<i8").reshape(-1, 9).tobytes()).hexdigest()


# ---- the parent: one conforming sheet ---------------------------------------------------------------------------------
class ParentMesh:
    def __init__(self, verts, tris):
        pts = [tuple(int(c) for c in v) for v in verts]
        out, errs = [], []
        for t in tris:
            p = [pts[int(i)] for i in t]
            if _orient(*p) <= 0:
                errs.append(("NOT_ONE_SHEET", "inverted, vertical or degenerate triangle"))
                continue
            k = p.index(min(p))
            out.append(tuple(p[k:] + p[:k]))
        self.tris = sorted(out)                                   # canonical order: coordinates only
        xy = {}
        for t in self.tris:
            for v in t:
                if xy.setdefault(v[:2], v[2]) != v[2]:
                    errs.append(("NOT_ONE_SHEET", "two heights at one (x, y)"))
        self._grid = {}
        for i, t in enumerate(self.tris):
            for k in _buckets(t):
                self._grid.setdefault(k, []).append(i)
        if not errs:
            errs = self._check_sheet()
        if errs:
            raise ValueError(sorted(set(errs)))
        self.digest = _digest_tris(self.tris)
        edges = {(t[i], t[(i + 1) % 3]) for t in self.tris for i in range(3)}
        self.boundary = sorted((a, b) for a, b in edges if (b, a) not in edges)

    def _check_sheet(self):
        errs, seen = [], set()
        directed = {}
        for t in self.tris:
            for i in range(3):
                e = (t[i], t[(i + 1) % 3])
                directed[e] = directed.get(e, 0) + 1
        if any(n > 1 for n in directed.values()):
            errs.append(("NOT_ONE_SHEET", "edge used twice in one direction"))
        for ids in self._grid.values():
            for n, i in enumerate(ids):
                for j in ids[n + 1:]:
                    if (i, j) in seen:
                        continue
                    seen.add((i, j))
                    A, Bt = self.tris[i], self.tris[j]
                    sep = any(all(_orient(X[k], X[(k + 1) % 3], v) <= 0 for v in Y)
                              for X, Y in ((A, Bt), (Bt, A)) for k in range(3))
                    if not sep:
                        errs.append(("NOT_ONE_SHEET", "triangles overlap in plan"))
                    for X, Y in ((A, Bt), (Bt, A)):
                        for k in range(3):
                            a, b = X[k], X[(k + 1) % 3]
                            for v in Y:
                                if v[:2] not in (a[:2], b[:2]) and _orient(a, b, v) == 0 and \
                                        min(a[:2], b[:2]) < v[:2] < max(a[:2], b[:2]):
                                    errs.append(("NON_CONFORMING", "vertex inside another triangle's edge"))
        return errs

    def z(self, x: int, y: int):
        """THE sampler P(x, y): the lowest canonical delivered triangle containing (x, y); None outside."""
        p = (x, y)
        for i in self._grid.get((x // BUCKET, y // BUCKET), ()):
            t = self.tris[i]
            if all(_orient(t[k], t[(k + 1) % 3], p) >= 0 for k in range(3)):
                return _plane_z(t, x, y)
        return None


def _buckets(t):
    xs, ys = [v[0] for v in t], [v[1] for v in t]
    for i in range(min(xs) // BUCKET, max(xs) // BUCKET + 1):
        for j in range(min(ys) // BUCKET, max(ys) // BUCKET + 1):
            yield i, j


@dataclass
class ParentScene:
    parent_id: str
    parent: ParentMesh
    potholes: list
    placements: list


def _recessed(a: M.Placement) -> bool:
    return a.asset_id in M.ASSETS and M.ASSETS[a.asset_id]["collision"] == "OWN_SURFACE"


def validate_parent_scene(sc: ParentScene) -> list:
    errs = B.validate_records(sc)
    if errs:
        return errs
    discs = [(p.id, p.centre_q(), p.influence_q()) for p in sc.potholes]
    discs += [(a.id, (M.mm_to_q(a.s_mm), M.mm_to_q(a.t_mm)), a.footprint_q()) for a in sc.placements]
    cut = {a.id for a in sc.placements if _recessed(a)}
    for i, (ia, ca, ra) in enumerate(discs):
        for ib, cb, rb in discs[i + 1:]:
            if (ia in cut or ib in cut) and (ca[0] - cb[0]) ** 2 + (ca[1] - cb[1]) ** 2 < (ra + rb + RECESS_GAP) ** 2:
                errs.append(("DETAIL_CONFLICT", tuple(sorted((ia, ib)))))
    for did, (cx, cy), r in discs:
        if sc.parent.z(cx, cy) is None:
            errs.append(("ORPHANED", did))
            continue
        need = (r + MARGIN) ** 2
        for a, b in sc.parent.boundary:
            dx, dy, px, py = b[0] - a[0], b[1] - a[1], cx - a[0], cy - a[1]
            L2, d = dx * dx + dy * dy, px * dx + py * dy
            if d <= 0:
                close = px * px + py * py < need
            elif d >= L2:
                close = (cx - b[0]) ** 2 + (cy - b[1]) ** 2 < need
            else:
                close = (px * dy - py * dx) ** 2 < need * L2
            if close:
                errs.append(("OUT_OF_PARENT", did))
                break
    return errs


# ---- refinement: longest-edge bisection of the parent's own triangles ---------------------------------------------------
def _ekey(a, b):
    lo, hi = (a, b) if a < b else (b, a)
    return ((hi[0] - lo[0]) ** 2 + (hi[1] - lo[1]) ** 2, lo, hi)


def _longest(t, fixed):
    """Longest SPLITTABLE edge of t (parent boundary edges are never split), or None."""
    return max((_ekey(t[i], t[(i + 1) % 3]) for i in range(3) if (t[i], t[(i + 1) % 3]) not in fixed), default=None)


def _hits(t, box) -> bool:
    """Exact closed intersection of a CCW triangle with an axis-aligned box (separating axes)."""
    x0, y0, x1, y1 = box
    xs, ys = [v[0] for v in t], [v[1] for v in t]
    if min(xs) > x1 or max(xs) < x0 or min(ys) > y1 or max(ys) < y0:
        return False
    return not any(all(_orient(t[i], t[(i + 1) % 3], c) < 0 for c in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)))
                   for i in range(3))


def refine(parent: ParentMesh, boxes: list) -> list:
    """[(tri, origin index)] : triangles touching a box get plan edges <= sqrt(LMAX2) (parent boundary edges excepted).
    Conforming by construction; the parent perimeter is returned unchanged."""
    tris, edges = {}, {}
    n = 0
    fixed = set(parent.boundary)

    def add(t, o):
        nonlocal n
        tris[n] = (t, o)
        for i in range(3):
            edges.setdefault(frozenset((t[i], t[(i + 1) % 3])), set()).add(n)
        n += 1
        return n - 1

    def drop(i):
        t, _ = tris.pop(i)
        for k in range(3):
            edges[frozenset((t[k], t[(k + 1) % 3]))].discard(i)

    def on_edge(t):
        return any((t[i], t[(i + 1) % 3]) in fixed for i in range(3))

    def wants(t):
        if max(_ekey(t[i], t[(i + 1) % 3])[0] for i in range(3)) <= LMAX2 or not any(_hits(t, b) for b in boxes):
            return False
        e = _longest(t, fixed)
        if e is not None and e[0] > LMAX2:
            return True
        if any(_ekey(a, b)[0] > 4 * LMAX2 for a, b in zip(t, t[1:] + t[:1])):      # only a boundary edge is long
            raise ValueError([("REFINE_STUCK", f"no interior edge to split in {t}")])
        return False

    todo = [i for i in [add(t, o) for o, t in enumerate(parent.tris)] if wants(tris[i][0])]
    while todo:
        i = todo.pop()
        while i in tris:
            j = i                                                   # walk to a terminal edge
            while True:
                _, lo, hi = _longest(tris[j][0], fixed)
                inc = edges[frozenset((lo, hi))]
                other = [k for k in inc if k != j and not on_edge(tris[k][0]) and
                         _longest(tris[k][0], fixed)[1:] != (lo, hi)]      # never propagate into a boundary triangle
                if not other:
                    break
                j = other[0]
            inc = sorted(inc)
            origin = min(tris[k][1] for k in inc)
            mx, my = (lo[0] + hi[0] + 1) // 2, (lo[1] + hi[1] + 1) // 2
            m = (mx, my, _plane_z(parent.tris[origin], mx, my))
            for k in inc:
                t, o = tris[k]
                drop(k)
                for s in range(3):
                    if {t[s], t[(s + 1) % 3]} == {lo, hi}:
                        a, b, c = t[s], t[(s + 1) % 3], t[(s + 2) % 3]
                        break
                for child in ((a, m, c), (m, b, c)):
                    if _orient(*child) <= 0:
                        raise ValueError([("REFINE_DEGENERATE", str(child))])
                    new = add(child, o)
                    if wants(child):
                        todo.append(new)
    return [tris[i] for i in sorted(tris)]


# ---- recess cut -------------------------------------------------------------------------------------------------------
def _side(v, c, r) -> int:
    d2 = (v[0] - c[0]) ** 2 + (v[1] - c[1]) ** 2
    return -1 if d2 < (r - ON_EPS) ** 2 else (1 if d2 > (r + ON_EPS) ** 2 else 0)


def _crossing(a, b, c, r):
    """The point of segment ab (one end inside, one outside) on the circle; depends on the unordered edge only."""
    lo, hi = (a, b) if a < b else (b, a)
    one = 1 << 30
    in_lo = (lo[0] - c[0]) ** 2 + (lo[1] - c[1]) ** 2 < r * r
    t0, t1 = 0, one
    while t1 - t0 > 1:
        t = (t0 + t1) // 2
        x = (lo[0] - c[0]) * one + (hi[0] - lo[0]) * t
        y = (lo[1] - c[1]) * one + (hi[1] - lo[1]) * t
        if (x * x + y * y < (r * one) ** 2) == in_lo:
            t0 = t
        else:
            t1 = t
    return tuple(lo[i] + ((hi[i] - lo[i]) * t0 + one // 2) // one for i in range(3))


def cut_disc(base: list, c, r):
    """Partition [(tri, origin)] by the circle: (outside list, inside list). Planes of the parent are preserved."""
    out, ins = [], []
    for t, o in base:
        s = [_side(v, c, r) for v in t]
        if -1 not in s:
            if any(s):
                out.append((t, o))
            else:
                g = (sum(v[0] for v in t) // 3, sum(v[1] for v in t) // 3)
                (ins if _side(g, c, r) <= 0 else out).append((t, o))
            continue
        if 1 not in s:
            ins.append((t, o))
            continue
        po, pi = [], []
        for i in range(3):
            a, b = t[i], t[(i + 1) % 3]
            if s[i] >= 0:
                po.append(a)
            if s[i] <= 0:
                pi.append(a)
            if s[i] * s[(i + 1) % 3] < 0:
                x = _crossing(a, b, c, r)
                po.append(x)
                pi.append(x)
        for poly, dst in ((po, out), (pi, ins)):
            k = poly.index(min(poly))
            poly = poly[k:] + poly[:k]
            for i in range(1, len(poly) - 1):
                child = (poly[0], poly[i], poly[i + 1])
                if _orient(*child) <= 0:
                    raise ValueError([("RECESS_DEGENERATE", str(child))])
                dst.append((child, o))
    return out, ins


def _ring(ins: list) -> list:
    """Closed outline of the cut region as an ordered vertex loop (counter-clockwise); refuses anything else."""
    edges = {(t[i], t[(i + 1) % 3]) for t, _ in ins for i in range(3)}
    nxt = {}
    for a, b in edges:
        if (b, a) not in edges:
            if a in nxt:
                raise ValueError([("RECESS_RING_INVALID", "pinched outline")])
            nxt[a] = b
    if not nxt:
        raise ValueError([("RECESS_RING_INVALID", "empty")])
    loop = [min(nxt)]
    while nxt.get(loop[-1]) not in (None, loop[0]):
        loop.append(nxt[loop[-1]])
    if len(loop) != len(nxt):
        raise ValueError([("RECESS_RING_INVALID", "not one closed loop")])
    return loop


def _instance(ins: list, depth_q: int) -> dict:
    """The cover's own surface: lowered floor (parallel to the parent) plus the vertical wall ring facing inwards."""
    low = lambda v: (v[0], v[1], v[2] - depth_q)                                    # noqa: E731
    floor = sorted(tuple(low(v) for v in t) for t, _ in ins)
    ring = _ring(ins)
    wall = []
    for i, a in enumerate(ring):
        b = ring[(i + 1) % len(ring)]
        wall += [(low(a), b, low(b)), (low(a), a, b)]
    return {"floor": np.asarray(floor, np.int64), "wall": np.asarray(wall, np.int64), "ring": np.asarray(ring, np.int64)}


def instance_triangles(inst: dict) -> np.ndarray:
    return np.concatenate([inst["floor"], inst["wall"]])


# ---- tiles: pure function of TileInput --------------------------------------------------------------------------------
@dataclass(frozen=True)
class TileInput:
    kind: str
    tile: tuple
    parent_id: str
    parent_local: str                # digest of the delivered parent triangles this tile descends from
    base: np.ndarray                 # (k, 3, 3) refined (and cut) parent triangles, canonical order
    potholes: tuple                  # those whose bbox touches the base, sorted by id


@lru_cache(maxsize=1)
def _code_digest() -> str:
    here = Path(__file__).resolve().parent
    return hashlib.sha256(b"".join((here / n).read_bytes() for n in ("model.py", "build.py", "parent.py"))).hexdigest()


def tile_key(ti: TileInput) -> str:
    h = hashlib.sha256(M.canon({"code": _code_digest(), "kind": ti.kind, "tile": list(ti.tile), "parent": ti.parent_id,
                                "parent_local": ti.parent_local, "potholes": [p.record() for p in ti.potholes]}))
    h.update(ti.base.astype("<i8").tobytes())
    return h.hexdigest()


def emit_tile(ti: TileInput):
    """-> (bytes, verts, tris, labels). Reads nothing but ti."""
    verts, index, tris, labels = [], {}, [], []
    sc = B.Scene(ti.parent_id, 0, 0, 0, list(ti.potholes), [])        # z0 = 0: surface_z gives the pure displacement
    for t in ti.base.tolist():
        ids = []
        for x, y, z in t:
            if (x, y) not in index:
                index[(x, y)] = len(verts)
                verts.append((x, y, z + B.surface_z(sc, x, y)[0]))
            ids.append(index[(x, y)])
        tris.append(ids)
        labels.append(B.surface_z(sc, sum(v[0] for v in t) // 3, sum(v[1] for v in t) // 3)[1])
    v, t = np.asarray(verts, np.int64).reshape(-1, 3), np.asarray(tris, np.int64).reshape(-1, 3)
    head = {"tile": list(ti.tile), "kind": ti.kind, "parent": ti.parent_id, "parent_local": ti.parent_local,
            "nv": len(v), "nt": len(t)}
    body = struct.pack("<8s", b"O3ETILE2") + M.canon(head) + b"\n" + v.astype("<i8").tobytes() + t.astype("<u4").tobytes()
    if ti.kind == "visual":
        table = sorted({l for l in labels if l})
        body += np.asarray([table.index(l) + 1 if l else 0 for l in labels], "<u2").tobytes()
        body += M.canon({"labels": table, "materials": {l: B._material_of(sc, l) for l in table}, "base": "asphalt"})
    return body, v, t, labels


# ---- product ----------------------------------------------------------------------------------------------------------
@dataclass
class ParentProduct:
    scene: ParentScene
    tiles: dict                      # (tx, ty) -> {kind: bytes}
    meshes: dict                     # (tx, ty, kind) -> (verts, tris, labels)
    keys: dict                       # (tx, ty, kind) -> TileInput digest
    parent_local: dict               # (tx, ty) -> digest
    instances: dict                  # recessed instance id -> {"floor", "wall", "ring"}
    details: dict
    digests: dict
    reused: set                      # tile keys taken from `previous` (not part of the product identity)

    def digest(self) -> str:
        return hashlib.sha256(M.canon(self.digests)).hexdigest()


def build(sc: ParentScene, previous: ParentProduct | None = None) -> ParentProduct:
    errs = validate_parent_scene(sc)
    if errs:
        raise ValueError(errs)
    sc = ParentScene(sc.parent_id, sc.parent, sorted(sc.potholes, key=lambda p: p.id),
                     sorted(sc.placements, key=lambda a: a.id))
    boxes = [p.bbox_q() for p in sc.potholes]
    for a in filter(_recessed, sc.placements):
        x, y, r = M.mm_to_q(a.s_mm), M.mm_to_q(a.t_mm), a.footprint_q() + ON_EPS
        boxes.append((x - r, y - r, x + r, y + r))
    base = refine(sc.parent, boxes)
    instances = {}
    for a in filter(_recessed, sc.placements):
        base, ins = cut_disc(base, (M.mm_to_q(a.s_mm), M.mm_to_q(a.t_mm)), a.footprint_q())
        instances[a.id] = _instance(ins, M.mm_to_q(a.recess_mm))
    per = {}
    for t, o in base:
        per.setdefault((sum(v[0] for v in t) // 3 // B.TILE, sum(v[1] for v in t) // 3 // B.TILE), []).append((t, o))
    tiles, meshes, keys, local, digests, reused = {}, {}, {}, {}, {}, set()
    for tk in sorted(per):
        items = sorted(per[tk])
        arr = np.asarray([t for t, _ in items], np.int64)
        local[tk] = _digest_tris([sc.parent.tris[o] for o in sorted({o for _, o in items})])
        lo, hi = arr.reshape(-1, 3).min(axis=0), arr.reshape(-1, 3).max(axis=0)
        near = tuple(p for p in sc.potholes
                     if p.bbox_q()[0] <= hi[0] and p.bbox_q()[2] >= lo[0] and p.bbox_q()[1] <= hi[1] and p.bbox_q()[3] >= lo[1])
        tiles[tk] = {}
        for kind in KINDS:
            ti = TileInput(kind, tk, sc.parent_id, local[tk], arr, near)
            k = (*tk, kind)
            keys[k] = tile_key(ti)
            if previous is not None and previous.keys.get(k) == keys[k]:
                tiles[tk][kind], meshes[k] = previous.tiles[tk][kind], previous.meshes[k]
                reused.add(k)
            else:
                body, v, t, labels = emit_tile(ti)
                tiles[tk][kind], meshes[k] = body, (v, t, labels)
            digests[f"tile:{tk[0]},{tk[1]}:{kind}"] = hashlib.sha256(tiles[tk][kind]).hexdigest()
    details = {p.id: M.canon(dict(p.record(), parent_rev=sc.parent.digest)) for p in sc.potholes}
    for a in sc.placements:
        rec = _placement_record(sc, a, meshes, instances)
        details[a.id] = M.canon(rec)
    for i, b in details.items():
        digests["detail:" + i] = hashlib.sha256(b).hexdigest()
    return ParentProduct(sc, tiles, meshes, keys, local, instances, details, digests, reused)


def _placement_record(sc, a: M.Placement, meshes, instances) -> dict:
    x, y = M.mm_to_q(a.s_mm), M.mm_to_q(a.t_mm)
    asset = M.ASSETS[a.asset_id]
    depth = M.mm_to_q(a.recess_mm)
    rec = {"instance_id": a.id, "asset_id": a.asset_id, "asset_digest": M.asset_digest(a.asset_id),
           "parent": {"feature_id": a.parent_id, "key": a.key, "s_mm": a.s_mm, "t_mm": a.t_mm,
                      "tile": [x // B.TILE, y // B.TILE]},
           "parent_rev": sc.parent.digest,
           "transform": {"t_q": [x, y, sc.parent.z(x, y) - depth], "yaw_mdeg": a.yaw_mdeg, "scale_ppm": 1_000_000,
                         "align": "SURFACE_NORMAL"},
           "evidence": dict(a.evidence), "basis": a.basis, "source": a.source,
           "content_class": asset["content"], "collision": asset["collision"]}
    if a.id in instances:
        rec["recess_mm"] = a.recess_mm
        rec["geometry_digest"] = _digest_tris(instance_triangles(instances[a.id]))
    return rec


# ---- queries, gate, checks --------------------------------------------------------------------------------------------
def ray(prod: ParentProduct, x: int, y: int, kind="collision", instances=True):
    """Topmost height of the delivered surfaces at (x, y): parent tiles, plus recessed instance floors."""
    best = None
    soups = [(v, t) for (_, _, k), (v, t, _l) in prod.meshes.items() if k == kind]
    if instances:
        for inst in prod.instances.values():
            f = inst["floor"]
            soups.append((f.reshape(-1, 3), np.arange(3 * len(f)).reshape(-1, 3)))
    for v, t in soups:
        if len(v) and v[:, 0].min() <= x <= v[:, 0].max() and v[:, 1].min() <= y <= v[:, 1].max():
            z = B.ray_z(v, t, x, y)
            if z is not None and (best is None or z > best):
                best = z
    return best


def collision_errors(prod: ParentProduct, p: M.Pothole, step_q=1 << 11) -> list:
    """Vertical-ray samples over the pothole footprint: delivered collision minus (parent sampler + displacement)."""
    cx, cy = p.centre_q()
    R = p.influence_q()
    tris = np.concatenate([v[t] for (_, _, k), (v, t, _l) in prod.meshes.items() if k == "collision"])
    lo, hi = tris[:, :, :2].min(axis=1), tris[:, :, :2].max(axis=1)
    tris = tris[np.all((hi >= (cx - R, cy - R)) & (lo <= (cx + R, cy + R)), axis=1)]
    soup, idx = tris.reshape(-1, 3), np.arange(3 * len(tris)).reshape(-1, 3)
    out = []
    for x in range(cx - R, cx + R + 1, step_q):
        for y in range(cy - R, cy + R + 1, step_q):
            z = B.ray_z(soup, idx, x, y)
            out.append(None if z is None else z - (prod.scene.parent.z(x, y) + p.disp(x, y)[0]))
    return out


def preservation_error_q(prod: ParentProduct) -> float:
    """Max |delivered - parent| in q: vertices outside every pothole influence disc, and centroids of triangles that
    touch no pothole bbox."""
    pots = [(p.centre_q(), p.influence_q(), p.bbox_q()) for p in prod.scene.potholes]
    worst = 0.0
    for v, t, _ in prod.meshes.values():
        pts = [(x, y, z) for x, y, z in v.tolist()
               if all((x - c[0]) ** 2 + (y - c[1]) ** 2 > r * r for c, r, _b in pots)]
        for tri in v[t].tolist():
            xs, ys = [q[0] for q in tri], [q[1] for q in tri]
            if all(min(xs) > b[2] or max(xs) < b[0] or min(ys) > b[3] or max(ys) < b[1] for _c, _r, b in pots):
                pts.append((sum(xs) // 3, sum(ys) // 3, sum(q[2] for q in tri) / 3))
        for x, y, z in pts:
            ref = prod.scene.parent.z(x, y)
            if ref is not None:
                worst = max(worst, abs(float(z) - ref))
    return worst


def claims(prod: ParentProduct, kind="visual") -> list:
    """Exact-gate claims: the parent (with any holes) first, then one claim per recessed instance."""
    from compiler.tests import fixtures_rca as F
    road = np.concatenate([v[t] for (_, _, k), (v, t, _l) in sorted(prod.meshes.items()) if k == kind])
    out = [F.claim_q(prod.scene.parent_id, "road", road)]
    out += [F.claim_q(i, "road_furniture", instance_triangles(inst)) for i, inst in sorted(prod.instances.items())]
    return out
