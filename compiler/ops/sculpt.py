"""TERRAIN-1 (design: research/places/edit14/DESIGN.md sections 1, 2.1, 2.4): the `terrain.sculpt` op.

ONE evaluator. The op log is the truth; the height delta is DERIVED here and added to the compile's Field nodes (never to the DEM,
never to source data). Pure functions: no I/O, no compiler import (the schema validates with `check_op`, the compile calls
`evaluate`, `support_polygon`, `refusals`; the released-artefact differ shares `locality_violations`).

Determinism: every height is an integer millimetre, every weight an integer ppm; the only floating operations are IEEE-754
correctly rounded +, -, *, /, sqrt on exactly representable integers (no trig/exp/pow/hypot), so the result is bit-identical on any
IEEE platform. Order: ascending op id (schema.SORT). Later strokes see the result of earlier ones.

The limits below are schema limits of the op (like schema.MAX_RADIUS_MM): they are refused, never clipped. The one TUNABLE of the
feature, the refusal clearance around bridges and tunnels, is the region param `terrain_sculpt_clear_mm` (knob registry)."""
from __future__ import annotations

import numpy as np

MODES = ("offset", "level", "smooth", "ramp")
FIELDS = {"mode", "path", "radius_mm", "hardness_permille", "dz_mm", "z_mm", "passes", "z0_mm", "z1_mm"}
REQUIRED = {"mode", "path", "radius_mm"}
MODE_FIELDS = {"offset": {"dz_mm"}, "level": {"z_mm"}, "smooth": {"passes"}, "ramp": {"z0_mm", "z1_mm"}}
MODE_REQUIRED = {"offset": {"dz_mm"}, "level": {"z_mm"}, "smooth": set(), "ramp": {"z0_mm", "z1_mm"}}
DEFAULT_HARDNESS = 300
MAX_PATH_POINTS = 64
RADIUS_MM = (1000, 100000)
MAX_DZ_MM = 50000
Z_MM = (-500000, 9000000)
MAX_PASSES = 8
MAX_STROKES = 2000
MAX_TOUCHED_NODES = 4_000_000
MAX_EVALUATIONS = 20_000_000
DEFAULT_CELL_MM = 2000                      # the compile's drape_cell_mm default; the static check uses it, the compile re-checks with the real cell
DEFAULT_CLEAR_MM = 20000                    # == the registered default of the region param terrain_sculpt_clear_mm
PPM = 1_000_000
COORD_LIMIT = 1 << 42
GROUND_CLASSES = ("terrain", "road", "footway", "kerb", "road_centerline")      # z-only classes (design 2.4 item 4)
Z_ONLY_TOL_M = 1e-4                         # |dx|, |dy| of a ground vertex: measured max 0.031 mm (design F5); 0.1 mm bound


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _pt(v) -> bool:
    return isinstance(v, list) and len(v) == 2 and all(_is_int(c) and abs(c) < COORD_LIMIT for c in v)


def check_op(op: dict) -> list:
    """schema-level problems of one terrain.sculpt op: [(code, message)]. Pure; never raises on a malformed value."""
    out = []
    unk = sorted(k for k in op if k in FIELDS - {"mode", "path", "radius_mm"} and k not in MODE_FIELDS.get(op.get("mode"), set())
                 and k != "hardness_permille")
    mode = op.get("mode")
    if mode not in MODES:
        out.append(("OPS_BAD_VALUE", f"mode must be one of {MODES}"))
        mode = None
    for k in unk:
        out.append(("OPS_UNKNOWN_FIELD", f"field {k!r} does not apply to mode {mode!r}"))
    for k in sorted(MODE_REQUIRED.get(mode, set())):
        if k not in op:
            out.append(("OPS_BAD_VALUE", f"terrain.sculpt mode {mode} requires {k}"))
    p = op.get("path")
    if not (isinstance(p, list) and 1 <= len(p) <= MAX_PATH_POINTS and all(_pt(q) for q in p)):
        out.append(("OPS_BAD_VALUE", f"path must be 1..{MAX_PATH_POINTS} integer [x_mm, y_mm] points"))
    elif mode == "ramp" and not (len(p) == 2 and p[0] != p[1]):
        out.append(("OPS_BAD_VALUE", "ramp path must be exactly two distinct points A and B"))
    r = op.get("radius_mm")
    if not (_is_int(r) and RADIUS_MM[0] <= r <= RADIUS_MM[1]):
        out.append(("OPS_BAD_VALUE", f"radius_mm must be an integer in {RADIUS_MM}"))
    h = op.get("hardness_permille", DEFAULT_HARDNESS)
    if not (_is_int(h) and 0 <= h <= 1000):
        out.append(("OPS_BAD_VALUE", "hardness_permille must be an integer 0..1000"))
    if "dz_mm" in op and not (_is_int(op["dz_mm"]) and abs(op["dz_mm"]) <= MAX_DZ_MM):
        out.append(("OPS_BAD_VALUE", f"dz_mm must be an integer, |dz| <= {MAX_DZ_MM}"))
    for k in ("z_mm", "z0_mm", "z1_mm"):
        if k in op and not (_is_int(op[k]) and Z_MM[0] <= op[k] <= Z_MM[1]):
            out.append(("OPS_BAD_VALUE", f"{k} must be an integer height in {Z_MM} (absolute, region vertical datum)"))
    if "passes" in op and not (_is_int(op["passes"]) and 1 <= op["passes"] <= MAX_PASSES):
        out.append(("OPS_BAD_VALUE", f"passes must be an integer 1..{MAX_PASSES}"))
    return out


def reach_mm(op: dict, cell_mm: int = DEFAULT_CELL_MM) -> int:
    """how far from the path a node can change or be read: radius + the smooth passes + the two safety cells of the region check"""
    return int(op["radius_mm"]) + (int(op.get("passes", 1)) * cell_mm if op.get("mode") == "smooth" else 0) + 2 * cell_mm


def outside_region(op: dict, bbox_mm, cell_mm: int = DEFAULT_CELL_MM) -> bool:
    """True if the support of the stroke (path +- reach) leaves the region box (design 1.2: refused, never clipped)"""
    xs, ys = [q[0] for q in op["path"]], [q[1] for q in op["path"]]
    m = reach_mm(op, cell_mm)
    return min(xs) - m < bbox_mm[0] or min(ys) - m < bbox_mm[1] or max(xs) + m > bbox_mm[2] or max(ys) + m > bbox_mm[3]


# ---- evaluator ---------------------------------------------------------------------------------------------------------------
def _weight_ppm(d, r_mm: int, h_pm: int):
    """integer ppm weight of float64 distances d (mm): 1 inside hardness*r, smoothstep 3u^2-2u^3 to 0 at r (int64 arithmetic)"""
    inner = r_mm * h_pm / 1000.0
    span = r_mm * (1000 - h_pm)
    w = np.zeros(d.shape, np.int64)
    w[d <= inner] = PPM
    mid = (d > inner) & (d < r_mm)
    if mid.any():
        u = np.floor((r_mm - d[mid]) * 1e9 / span).astype(np.int64)
        u = np.clip(u, 0, PPM)
        w[mid] = (3 * u * u * PPM - 2 * u * u * u) // (PPM * PPM)
    return w


def _distance_mm(X, Y, path):
    """float64 distance (mm) of integer node coordinates to the polyline `path` (a capsule axis); one value per node, so the result
    does not depend on how many mouse samples made the path"""
    best = None
    pts = [(int(a), int(b)) for a, b in path]
    segs = list(zip(pts[:-1], pts[1:])) or [(pts[0], pts[0])]
    for (ax, ay), (bx, by) in segs:
        px, py = X - ax, Y - ay
        vx, vy = bx - ax, by - ay
        den = vx * vx + vy * vy
        if den == 0:
            d = np.sqrt((px * px + py * py).astype(np.float64))
        else:
            num = px * vx + py * vy
            cross = np.abs(px * vy - py * vx).astype(np.float64)
            dm = np.sqrt(((X - bx) ** 2 + (Y - by) ** 2).astype(np.float64))
            d0 = np.sqrt((px * px + py * py).astype(np.float64))
            dl = cross / np.sqrt(float(den))
            d = np.where(num <= 0, d0, np.where(num >= den, dm, dl))
        best = d if best is None else np.minimum(best, d)
    return best


def evaluate(ops: list, z, x0_mm: int, y0_mm: int, cell_mm: int):
    """ops (validated terrain.sculpt dicts, any order) over the base field heights z (ny, nx) metres, row 0 = south, node (j, i) at
    (x0 + i*cell, y0 + j*cell). -> (delta_mm int64 (ny, nx), stats). `stats` = {"touched_nodes", "evaluations", "per_op": {id: {...}}}.
    Raises ValueError("OUT_OF_REGION"/"BUDGET: ...") which the caller maps to OPS_OUTSIDE_REGION / OPS_BAD_VALUE."""
    ny, nx = z.shape
    zmm = np.rint(np.asarray(z, np.float64) * 1000.0).astype(np.int64)
    delta = np.zeros((ny, nx), np.int64)
    touched = evals = 0
    per = {}
    if len(ops) > MAX_STROKES:
        raise ValueError(f"BUDGET: {len(ops)} strokes > {MAX_STROKES}")
    for op in sorted(ops, key=lambda o: str(o["id"]).encode("utf-8", "surrogatepass")):
        r, h = int(op["radius_mm"]), int(op.get("hardness_permille", DEFAULT_HARDNESS))
        xs, ys = [q[0] for q in op["path"]], [q[1] for q in op["path"]]
        i0 = int(np.ceil((min(xs) - r - x0_mm) / cell_mm))
        i1 = int(np.floor((max(xs) + r - x0_mm) / cell_mm))
        j0 = int(np.ceil((min(ys) - r - y0_mm) / cell_mm))
        j1 = int(np.floor((max(ys) + r - y0_mm) / cell_mm))
        if i0 < 1 or j0 < 1 or i1 > nx - 2 or j1 > ny - 2:
            raise ValueError("OUT_OF_REGION")
        wi, wj = i1 - i0 + 1, j1 - j0 + 1
        passes = int(op.get("passes", 1)) if op["mode"] == "smooth" else 1
        touched += wi * wj
        evals += wi * wj * (len(op["path"]) + passes)
        if touched > MAX_TOUCHED_NODES or evals > MAX_EVALUATIONS:
            raise ValueError(f"BUDGET: {touched} nodes / {evals} evaluations")
        X = (x0_mm + np.arange(i0, i1 + 1, dtype=np.int64) * cell_mm)[None, :] + np.zeros((wj, 1), np.int64)
        Y = (y0_mm + np.arange(j0, j1 + 1, dtype=np.int64) * cell_mm)[:, None] + np.zeros((1, wi), np.int64)
        w = _weight_ppm(_distance_mm(X, Y, op["path"]), r, h)
        sl = (slice(j0, j1 + 1), slice(i0, i1 + 1))
        before = delta[sl].copy()
        mode = op["mode"]
        if mode == "offset":
            delta[sl] += (int(op["dz_mm"]) * w) // PPM
        elif mode in ("level", "ramp"):
            if mode == "level":
                zt = np.full(w.shape, int(op["z_mm"]), np.int64)
            else:
                (ax, ay), (bx, by) = op["path"]
                vx, vy = bx - ax, by - ay
                num = (X - ax) * vx + (Y - ay) * vy
                s = np.clip(num.astype(np.float64) / float(vx * vx + vy * vy), 0.0, 1.0)
                zt = np.rint(int(op["z0_mm"]) + (int(op["z1_mm"]) - int(op["z0_mm"])) * s).astype(np.int64)
            cur = zmm[sl] + delta[sl]
            delta[sl] += ((zt - cur) * w) // PPM
        else:                                                           # smooth: `passes` Jacobi passes toward the 3x3 mean
            for _ in range(passes):
                cur = zmm + delta
                s9 = np.zeros((wj, wi), np.int64)
                for dj in (-1, 0, 1):
                    for di in (-1, 0, 1):
                        s9 += cur[j0 + dj: j1 + 1 + dj, i0 + di: i1 + 1 + di]
                delta[sl] += (((s9 // 9) - cur[sl]) * w) // PPM
        per[op["id"]] = {"nodes_window": wi * wj, "nodes_changed": int(np.count_nonzero(delta[sl] != before)),
                         "max_abs_dz_mm": int(np.abs(delta[sl] - before).max()) if delta[sl].size else 0}
    return delta, {"touched_nodes": touched, "evaluations": evals, "per_op": per,
                   "nodes_changed": int(np.count_nonzero(delta)), "max_abs_delta_mm": int(np.abs(delta).max()) if delta.size else 0}


# ---- geometry of the support, refusals ---------------------------------------------------------------------------------------
def support_polygon(ops: list, cell_mm: int = DEFAULT_CELL_MM):
    """union of the stroke capsules, each buffered by radius + smooth passes, in region METRES (shapely). Empty if no ops."""
    import shapely
    geoms = []
    for op in ops:
        pts = [(p[0] / 1000.0, p[1] / 1000.0) for p in op["path"]]
        line = shapely.Point(pts[0]) if len(pts) == 1 else shapely.LineString(pts)
        geoms.append(line.buffer((int(op["radius_mm"]) + (int(op.get("passes", 1)) * cell_mm if op["mode"] == "smooth" else 0)) / 1000.0))
    return shapely.union_all(geoms) if geoms else shapely.Polygon()


def locality_margin_m(cell_mm: int = DEFAULT_CELL_MM, extra_mm: int = 0) -> float:
    """design 2.4 item 2: m = sqrt(2) * cell + 1 m (a draped triangle reads nodes of its cell: one cell diagonal beyond the support), PLUS
    `extra_mm` = the reach of ground readers that look further than their own cell. LOCAL-MEASURED (Fells window, TERRAIN-1): with kerbs on, a
    terrain vertex 4.24 m beyond a 15 m stroke moved by 0.07 mm: kerb_osm 'deficit' offsets read ground_z at the NEAREST KERB POINT, up to
    kerb_band + kerb_blend (4.5 m) from the vertex. That is a dependency of the code, so the margin includes it (terrain.sculpt_reach_mm)."""
    return 1.4142135623730951 * cell_mm / 1000.0 + 1.0 + extra_mm / 1000.0


def refusals(ops: list, structure_geoms=(), clear_mm: int = DEFAULT_CLEAR_MM, private=None, cell_mm: int = DEFAULT_CELL_MM,
             extra_mm: int = 0) -> list:
    """problems [{"code": "OPS_TERRAIN_REFUSED", "op", "message"}] for strokes that must not run: the support (plus the cell margin) is
    within `clear_mm` of a bridge, tunnel or covered way (`structure_geoms`: shapely geometries in region metres), or `private(x0, y0, x1,
    y1)` (region mm, the support box plus the margin) says it meets a denied zone. The private message is GENERIC (privacy rule: never
    says which rule or where). Fail closed: nothing here repairs or shrinks a stroke."""
    import shapely
    out = []
    near = shapely.union_all([g for g in structure_geoms]) if len(structure_geoms) else None
    if near is not None and not near.is_empty:
        near = near.buffer(clear_mm / 1000.0)
        shapely.prepare(near)
    m = locality_margin_m(cell_mm, extra_mm)
    for op in ops:
        sp = support_polygon([op], cell_mm)
        if near is not None and not near.is_empty and shapely.intersects(near, sp.buffer(m)):
            out.append({"code": "OPS_TERRAIN_REFUSED", "op": op["id"],
                        "message": f"the stroke reaches within {clear_mm / 1000:g} m of a bridge, tunnel or covered way; sculpting near "
                                   "structures is refused (their clearance was not measured)"})
            continue
        if private is not None:
            x0, y0, x1, y1 = (int(round(v * 1000)) for v in sp.buffer(m).bounds)
            if private(x0, y0, x1, y1):
                out.append({"code": "OPS_TERRAIN_REFUSED", "op": op["id"], "message": "this operation cannot be applied here"})
    return out


# ---- the locality gate (shared by the scene-level check and the released-artefact differ) -----------------------------------
class FeatureDelta:
    """What differs for ONE feature (class, key) between the layer-free build B0 and the sculpted build B1.
    present_a / present_b: the feature exists in B0 / B1. changed: any compared record differs. topo: vertex count or indices differ.
    moved_xy: (k, 2) horizontal positions (metres, one frame) of the vertices that moved (all vertices when topo or not comparable).
    all_xy: (n, 2) every vertex of B0 and B1. artefacts: names of the artefacts that differ (for the message)."""
    def __init__(self, cls, key, present_a, present_b, changed, topo=False, moved_xy=None, all_xy=None, artefacts=()):
        self.cls, self.key, self.present_a, self.present_b, self.changed, self.topo = cls, key, present_a, present_b, changed, topo
        z2 = np.zeros((0, 2))
        self.moved_xy = z2 if moved_xy is None else np.asarray(moved_xy, np.float64).reshape(-1, 2)
        self.all_xy = z2 if all_xy is None else np.asarray(all_xy, np.float64).reshape(-1, 2)
        self.artefacts = tuple(artefacts)


def locality_violations(deltas: list, support, margin_m: float, ground=GROUND_CLASSES, coupled=("building",)) -> list:
    """Invariant L (design 2.4): every changed feature lies in the allowed set. -> [{"code", "feature": (cls, key), "message"}], [] = holds.
      * a feature present in only one build is a violation (the sculpt never adds or removes a feature);
      * GROUND classes: every MOVED vertex must lie within `margin_m` of the support (vertex level: a long road cannot hide a far change);
      * other classes: the feature's nearest vertex must lie within `margin_m` of the support, or the feature is a `coupled` class (building)
        that shares a lattice vertex (same xy to the micrometre) with a changed `coupled` feature that is within the margin (one hop of the
        wall-level coupling of F3: a stated policy, not a proof).
    Nothing is inferred: a changed feature outside the allowed set is seen directly and refused."""
    import shapely
    out = []
    changed = [d for d in deltas if d.changed or d.present_a != d.present_b]
    if support is None or support.is_empty:
        near_poly = None
    else:
        near_poly = support.buffer(margin_m)
        shapely.prepare(near_poly)

    def within(xy) -> np.ndarray:
        if near_poly is None or not len(xy):
            return np.zeros(len(xy), bool)
        return shapely.contains_xy(near_poly, xy[:, 0], xy[:, 1])

    inside = {}
    for d in changed:
        if d.present_a != d.present_b:
            out.append({"code": "OPS_TERRAIN_NEIGHBOUR_CHANGED", "feature": (d.cls, d.key),
                        "message": f"{d.cls} {d.key} exists in only one of the two builds"})
            continue
        if d.cls in ground:
            xy = d.moved_xy if len(d.moved_xy) else d.all_xy
            ok = within(xy)
            if not ok.all():
                out.append({"code": "OPS_TERRAIN_NEIGHBOUR_CHANGED", "feature": (d.cls, d.key),
                            "message": f"{d.cls} {d.key} changed {int((~ok).sum())} vertices beyond {margin_m:.2f} m of the sculpted area "
                                       f"({', '.join(d.artefacts) or 'geometry'})"})
        else:
            inside[(d.cls, d.key)] = bool(within(d.all_xy).any())
    seeds = {k for k, v in inside.items() if v}
    lat = {}
    for d in changed:
        if (d.cls, d.key) in seeds and d.cls in coupled:
            for p in np.round(d.all_xy * 1e6).astype(np.int64):
                lat.setdefault((int(p[0]), int(p[1])), set()).add((d.cls, d.key))
    for d in changed:
        k = (d.cls, d.key)
        if d.present_a != d.present_b or d.cls in ground or inside.get(k, True):
            continue
        hop = d.cls in coupled and any(any(c in seeds and c != k for c in lat.get((int(p[0]), int(p[1])), ()))
                                       for p in np.round(d.all_xy * 1e6).astype(np.int64))
        if not hop:
            out.append({"code": "OPS_TERRAIN_NEIGHBOUR_CHANGED", "feature": k,
                        "message": f"{d.cls} {d.key} changed ({', '.join(d.artefacts) or 'geometry'}) but lies beyond {margin_m:.2f} m "
                                   "of the sculpted area and shares no wall with a changed neighbour"})
    return sorted(out, key=lambda v: (v["feature"][0], str(v["feature"][1])))
