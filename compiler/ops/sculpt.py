"""TERRAIN-1 + TERRAIN-3 (design: research/places/edit14/DESIGN.md sections 1, 2.1, 2.4): the `terrain.sculpt` op.

ONE evaluator. The op log is the truth; the height delta is DERIVED here and added to the compile's Field nodes (never to the DEM,
never to source data). Pure functions: no I/O, no compiler import (the schema validates with `check_op`, the compile calls
`evaluate`, `support_polygon`, `refusals`; the released-artefact differ shares `locality_violations`).

Determinism: every height is an integer millimetre, every weight an integer ppm; the only floating operations are IEEE-754
correctly rounded +, -, *, /, sqrt on exactly representable integers (no trig/exp/pow/hypot), so the result is bit-identical on any
IEEE platform. Order: ascending op id (schema.SORT). Later strokes see the result of earlier ones.

The limits below are schema limits of the op (like schema.MAX_RADIUS_MM): they are refused, never clipped. The one TUNABLE of the
feature, the refusal clearance around bridges and tunnels, is the region param `terrain_sculpt_clear_mm` (knob registry)."""
from __future__ import annotations

import math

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
MAX_GRID_NODES = 50_000_000                 # the region's node grid itself (checked before any array is allocated)
MAX_EXTENT_MM = 1 << 25                     # per axis extent of one stroke's path (33.5 km): with radius <= 100 m every integer product below stays < 2^53
DEFAULT_CELL_MM = 2000                      # the compile's drape_cell_mm default; the static check uses it, the compile re-checks with the real cell
DEFAULT_CLEAR_MM = 20000                    # == the registered default of the region param terrain_sculpt_clear_mm
PPM = 1_000_000
COORD_LIMIT = 1 << 36                       # absolute |coordinate| (mm); only DIFFERENCES enter products (extent bound above)
GROUND_CLASSES = ("terrain", "road", "footway", "kerb", "road_centerline")      # z-only classes (design 2.4 item 4)
Z_ONLY_TOL_M = 1e-4                         # |dx|, |dy| of a ground vertex: measured max 0.031 mm (design F5); 0.1 mm bound


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _pt(v) -> bool:
    return isinstance(v, list) and len(v) == 2 and all(_is_int(c) and abs(c) < COORD_LIMIT for c in v)


def check_op(op: dict) -> list:
    """schema-level problems of one terrain.sculpt op: [(code, message)]. Pure; never raises on a malformed value."""
    out = []
    mode = op.get("mode")
    if not (isinstance(mode, str) and mode in MODES):              # type guard first: a list / dict mode must be OPS_BAD_VALUE, never a TypeError
        out.append(("OPS_BAD_VALUE", f"mode must be one of {MODES}"))
        mode = None
    unk = sorted(k for k in op if isinstance(k, str) and k in FIELDS - {"mode", "path", "radius_mm"} and k not in MODE_FIELDS.get(mode, set())
                 and k != "hardness_permille")
    for k in unk:
        out.append(("OPS_UNKNOWN_FIELD", f"field {k!r} does not apply to mode {mode!r}"))
    for k in sorted(MODE_REQUIRED.get(mode, set())):
        if k not in op:
            out.append(("OPS_BAD_VALUE", f"terrain.sculpt mode {mode} requires {k}"))
    p = op.get("path")
    if not (isinstance(p, list) and 1 <= len(p) <= MAX_PATH_POINTS and all(_pt(q) for q in p)):
        out.append(("OPS_BAD_VALUE", f"path must be 1..{MAX_PATH_POINTS} integer [x_mm, y_mm] points"))
    elif max(max(q[k] for q in p) - min(q[k] for q in p) for k in (0, 1)) > MAX_EXTENT_MM:
        out.append(("OPS_BAD_VALUE", f"the path extent must not exceed {MAX_EXTENT_MM} mm per axis"))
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
# Arithmetic contract (TERRAIN-3). Every quantity is an integer. Stroke coordinates are bounded (COORD_LIMIT) and a stroke's path extent
# is bounded (MAX_EXTENT_MM = 2^25 mm), the radius is <= 2^17 mm, so every difference |p - a|, |v| of the distance and ramp formulas is
# < 2^26 and every product (px*vx + py*vy, cross, den) is < 2^53: int64 never overflows AND every product is exactly representable as
# float64. The two places that need a division / square root (the distance in micrometres, the ramp height) are computed as
# float estimates and then CORRECTED to the exact integer result with Python integers wherever the estimate is not provably on one side
# of an integer boundary (|frac - boundary| < 1e-6, a float64 estimate error is < 1e-7 there). So the integer outputs are the exact floor
# of the real-number formulas, not "whatever the float gave", on every IEEE platform and in any other language.
_UM = 1000                                   # distance unit: micrometre (1 mm = 1000 um)
_AMBIG = 1e-6


def _isqrt_um(n_num: np.ndarray, n_den: np.ndarray) -> np.ndarray:
    """exact floor(sqrt(n_num / n_den) * 1000) for non-negative int64 arrays (n_den >= 1), n_num < 2^53, n_den < 2^53."""
    nf, df = n_num.astype(np.float64), n_den.astype(np.float64)
    x = np.sqrt(nf * 1e6 / df)                            # estimate in micrometres: relative error < 1e-15
    k = np.floor(x)
    fr = x - k
    amb = (fr < _AMBIG) | (fr > 1.0 - _AMBIG)
    out = k.astype(np.int64)
    if amb.any():
        idx = np.nonzero(amb.ravel())[0]
        nn, dd = n_num.ravel(), n_den.ravel()
        flat = out.ravel()
        for t in idx:
            flat[t] = math.isqrt((int(nn[t]) * 1_000_000) // int(dd[t]))
        out = flat.reshape(out.shape)
    return out


def _fdiv_round(a: int, b: np.ndarray, c: np.ndarray) -> np.ndarray:
    """exact floor((2*a*b + c) / (2*c)) = round-half-up(a*b/c) for int a, int64 arrays 0 <= b <= c < 2^53 (c >= 1)."""
    bf, cf = b.astype(np.float64), c.astype(np.float64)
    y = a * bf / cf + 0.5
    k = np.floor(y)
    fr = y - k
    out = k.astype(np.int64)
    amb = (fr < _AMBIG) | (fr > 1.0 - _AMBIG)
    if amb.any():
        flat, bb, cc = out.ravel(), b.ravel(), c.ravel()
        for t in np.nonzero(amb.ravel())[0]:
            flat[t] = (2 * int(a) * int(bb[t]) + int(cc[t])) // (2 * int(cc[t]))
        out = flat.reshape(out.shape)
    return out


def _weight_ppm(dq_um, r_mm: int, h_pm: int):
    """integer ppm weight of INTEGER distances dq (micrometres): 1 inside hardness*r, smoothstep 3u^2-2u^3 to 0 at r. Pure int64."""
    r_um = r_mm * _UM
    inner_um = r_mm * h_pm                                  # r_mm * h/1000 mm = r_mm*h um
    span = r_mm * (1000 - h_pm)                             # (r - inner) in um
    w = np.zeros(dq_um.shape, np.int64)
    w[dq_um <= inner_um] = PPM
    mid = (dq_um > inner_um) & (dq_um < r_um)
    if mid.any():
        u = ((r_um - dq_um[mid]) * PPM) // span
        u = np.clip(u, 0, PPM)
        w[mid] = (3 * u * u * PPM - 2 * u * u * u) // (PPM * PPM)
    return w


def _distance_um(X, Y, path):
    """exact integer distance in micrometres (floor) of integer node coordinates (mm) to the polyline `path` (a capsule axis); one value
    per node, so the result does not depend on how many mouse samples made the path"""
    best = None
    pts = [(int(a), int(b)) for a, b in path]
    segs = list(zip(pts[:-1], pts[1:])) or [(pts[0], pts[0])]
    one = np.int64(1)
    for (ax, ay), (bx, by) in segs:
        px, py = X - ax, Y - ay
        vx, vy = bx - ax, by - ay
        den = vx * vx + vy * vy
        d0 = _isqrt_um(px * px + py * py, np.broadcast_to(one, px.shape))
        if den == 0:
            d = d0
        else:
            num = px * vx + py * vy
            qx, qy = X - bx, Y - by
            dm = _isqrt_um(qx * qx + qy * qy, np.broadcast_to(one, px.shape))
            cross = px * vy - py * vx
            dl = _line_um(cross, den, px.shape)
            d = np.where(num <= 0, d0, np.where(num >= den, dm, dl))
        best = d if best is None else np.minimum(best, d)
    return best


def _line_um(cross, den: int, shape):
    """exact floor(|cross| / sqrt(den) * 1000): |cross| < 2^53 so cross^2 is formed in float for the estimate only; the exact value is
    isqrt(cross^2 * 10^6 // den) on the (rare) ambiguous nodes"""
    c = np.abs(cross).astype(np.float64)
    x = c * 1000.0 / math.sqrt(float(den))
    k = np.floor(x)
    fr = x - k
    out = k.astype(np.int64)
    amb = (fr < _AMBIG) | (fr > 1.0 - _AMBIG)
    if amb.any():
        flat, cc = out.ravel(), np.abs(cross).ravel()
        for t in np.nonzero(amb.ravel())[0]:
            flat[t] = math.isqrt((int(cc[t]) ** 2 * 1_000_000) // den)
        out = flat.reshape(out.shape)
    return out


def _cdiv(a: int, b: int) -> int:
    return -((-a) // b)


def plan_windows(ops: list, x0_mm: int, y0_mm: int, cell_mm: int, nx: int, ny: int, check_budget: bool = True) -> list:
    """The ONE place windows and budgets are computed, in Python integers, BEFORE any array exists. -> [(op, i0, i1, j0, j1, passes)] in
    evaluation order (ascending id). Raises ValueError("OUT_OF_REGION") or ValueError("BUDGET: ...") (the caller maps them to ops codes).
    The whole set is checked together (aggregate touched nodes / evaluations / strokes / grid size), so no per-stroke trial is needed."""
    if nx * ny > MAX_GRID_NODES:
        raise ValueError(f"BUDGET: node grid {nx} x {ny} exceeds {MAX_GRID_NODES} nodes")
    if len(ops) > MAX_STROKES:
        raise ValueError(f"BUDGET: {len(ops)} strokes > {MAX_STROKES}")
    out, touched, evals = [], 0, 0
    for op in sorted(ops, key=lambda o: str(o["id"]).encode("utf-8", "surrogatepass")):
        if check_op(op):
            raise ValueError("BUDGET: a stroke is not valid (numeric bounds)")
        r = int(op["radius_mm"])
        xs, ys = [q[0] for q in op["path"]], [q[1] for q in op["path"]]
        i0 = _cdiv(min(xs) - r - x0_mm, cell_mm)
        i1 = (max(xs) + r - x0_mm) // cell_mm
        j0 = _cdiv(min(ys) - r - y0_mm, cell_mm)
        j1 = (max(ys) + r - y0_mm) // cell_mm
        if i0 < 1 or j0 < 1 or i1 > nx - 2 or j1 > ny - 2:
            raise ValueError("OUT_OF_REGION")
        wi, wj = i1 - i0 + 1, j1 - j0 + 1
        passes = int(op.get("passes", 1)) if op["mode"] == "smooth" else 1
        touched += wi * wj
        evals += wi * wj * (len(op["path"]) + passes)
        if check_budget and (touched > MAX_TOUCHED_NODES or evals > MAX_EVALUATIONS):
            raise ValueError(f"BUDGET: {touched} nodes / {evals} evaluations")
        out.append((op, i0, i1, j0, j1, passes))
    return out


def evaluate(ops: list, z, x0_mm: int, y0_mm: int, cell_mm: int):
    """ops (validated terrain.sculpt dicts, any order) over the base field heights z (ny, nx) metres, row 0 = south, node (j, i) at
    (x0 + i*cell, y0 + j*cell). -> (delta_mm int64 (ny, nx), stats). `stats` = {"touched_nodes", "evaluations", "per_op": {id: {...}}}.
    Raises ValueError("OUT_OF_REGION"/"BUDGET: ...") which the caller maps to OPS_OUTSIDE_REGION / OPS_BAD_VALUE. Windows and budgets are
    validated for the whole set first (plan_windows); every later array is a window (smooth: window + a 1-node halo), never the grid."""
    ny, nx = z.shape
    plan = plan_windows(ops, x0_mm, y0_mm, cell_mm, nx, ny)
    delta = np.zeros((ny, nx), np.int64)
    touched = evals = 0
    per = {}
    for op, i0, i1, j0, j1, passes in plan:
        r, h = int(op["radius_mm"]), int(op.get("hardness_permille", DEFAULT_HARDNESS))
        wi, wj = i1 - i0 + 1, j1 - j0 + 1
        touched += wi * wj
        evals += wi * wj * (len(op["path"]) + passes)
        X = (x0_mm + np.arange(i0, i1 + 1, dtype=np.int64) * cell_mm)[None, :] + np.zeros((wj, 1), np.int64)
        Y = (y0_mm + np.arange(j0, j1 + 1, dtype=np.int64) * cell_mm)[:, None] + np.zeros((1, wi), np.int64)
        w = _weight_ppm(_distance_um(X, Y, op["path"]), r, h)
        sl = (slice(j0, j1 + 1), slice(i0, i1 + 1))
        hs = (slice(j0 - 1, j1 + 2), slice(i0 - 1, i1 + 2))              # window + 1-node halo (plan_windows guarantees it is inside the grid)
        zh = np.rint(np.asarray(z[hs], np.float64) * 1000.0).astype(np.int64)
        inner = (slice(1, wj + 1), slice(1, wi + 1))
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
                den = vx * vx + vy * vy
                num = np.clip((X - ax) * vx + (Y - ay) * vy, 0, den)
                zt = int(op["z0_mm"]) + _fdiv_round(int(op["z1_mm"]) - int(op["z0_mm"]), num, np.broadcast_to(np.int64(den), num.shape)) \
                    if int(op["z1_mm"]) >= int(op["z0_mm"]) else \
                    int(op["z0_mm"]) - _fdiv_round(int(op["z0_mm"]) - int(op["z1_mm"]), num, np.broadcast_to(np.int64(den), num.shape))
            cur = zh[inner] + delta[sl]
            delta[sl] += ((zt - cur) * w) // PPM
        else:                                                           # smooth: `passes` Jacobi passes toward the 3x3 mean (window + halo only)
            for _ in range(passes):
                cur = zh + delta[hs]
                s9 = np.zeros((wj, wi), np.int64)
                for dj in (-1, 0, 1):
                    for di in (-1, 0, 1):
                        s9 += cur[1 + dj: wj + 1 + dj, 1 + di: wi + 1 + di]
                delta[sl] += (((s9 // 9) - cur[inner]) * w) // PPM
        per[op["id"]] = {"nodes_window": wi * wj, "nodes_changed": int(np.count_nonzero(delta[sl] != before)),
                         "max_abs_dz_mm": int(np.abs(delta[sl] - before).max()) if delta[sl].size else 0}
    return delta, {"touched_nodes": touched, "evaluations": evals, "per_op": per,
                   "nodes_changed": int(np.count_nonzero(delta)), "max_abs_delta_mm": int(np.abs(delta).max()) if delta.size else 0}


# ---- geometry of the support, refusals ---------------------------------------------------------------------------------------
QUAD_SEGS = 16
_CIRC = (1.0 + 1e-9) / math.cos(math.pi / (4 * QUAD_SEGS))       # circumscribing factor of a QUAD_SEGS polygon approximation of a circle


def _stroke_radius_mm(op: dict, cell_mm: int) -> int:
    return int(op["radius_mm"]) + (int(op.get("passes", 1)) * cell_mm if op["mode"] == "smooth" else 0)


def support_polygon(ops: list, cell_mm: int = DEFAULT_CELL_MM, outer: bool = False):
    """union of the stroke capsules, each buffered by radius + smooth passes, in region METRES (shapely). Empty if no ops.
    outer=False: the polygon is INSCRIBED in the true capsule (the allowed set must never be larger than the truth);
    outer=True: CIRCUMSCRIBED (a refusal zone must never be smaller than the truth)."""
    import shapely
    geoms = []
    for op in ops:
        pts = [(p[0] / 1000.0, p[1] / 1000.0) for p in op["path"]]
        line = shapely.Point(pts[0]) if len(pts) == 1 else shapely.LineString(pts)
        rad = _stroke_radius_mm(op, cell_mm) / 1000.0
        geoms.append(line.buffer(rad * _CIRC if outer else rad, quad_segs=QUAD_SEGS))
    return shapely.union_all(geoms) if geoms else shapely.Polygon()


def locality_margin_m(cell_mm: int = DEFAULT_CELL_MM, extra_mm: int = 0) -> float:
    """design 2.4 item 2: m = sqrt(2) * cell + 1 m (a draped triangle reads nodes of its cell: one cell diagonal beyond the support), PLUS
    `extra_mm` = the reach of ground readers that look further than their own cell. LOCAL-MEASURED (Fells window, TERRAIN-1): with kerbs on, a
    terrain vertex 4.24 m beyond a 15 m stroke moved by 0.07 mm: kerb_osm 'deficit' offsets read ground_z at the NEAREST KERB POINT, up to
    kerb_band + kerb_blend (4.5 m) from the vertex. That is a dependency of the code, so the margin includes it (terrain.sculpt_reach_mm)."""
    return 1.4142135623730951 * cell_mm / 1000.0 + 1.0 + extra_mm / 1000.0


def margin_mm_up(cell_mm: int = DEFAULT_CELL_MM, extra_mm: int = 0) -> int:
    """the margin in integer millimetres, rounded UP (sqrt(2) rounded up to 1.414214)"""
    return (1_414_214 * cell_mm + 999_999) // 1_000_000 + 1000 + int(extra_mm) + 1


def private_box_mm(op: dict, cell_mm: int = DEFAULT_CELL_MM, extra_mm: int = 0) -> tuple:
    """integer box (region mm) that contains the stroke's support plus the locality margin, rounded OUTWARD (a bounding box of the
    capsule: a superset). The ONE input of every private-zone test (compile, ops check --region, the editor's layer check); nothing about
    a zone, a rule or a place is returned or logged by the caller."""
    xs, ys = [int(q[0]) for q in op["path"]], [int(q[1]) for q in op["path"]]
    m = _stroke_radius_mm(op, cell_mm) + margin_mm_up(cell_mm, extra_mm)
    return min(xs) - m, min(ys) - m, max(xs) + m, max(ys) + m


GENERIC_REFUSAL = "this operation cannot be applied here"


def refusals(ops: list, structure_geoms=(), clear_mm: int = DEFAULT_CLEAR_MM, private=None, cell_mm: int = DEFAULT_CELL_MM,
             extra_mm: int = 0, coverage_mm=None) -> list:
    """problems [{"code": "OPS_TERRAIN_REFUSED", "op", "message"}] for strokes that must not run: the support (plus the cell margin) is
    within `clear_mm` of a bridge, tunnel or covered way (`structure_geoms`: shapely geometries in region metres, UNCLIPPED), the box that
    holds the support + margin + clearance is not inside `coverage_mm` (the area over which the structure query is complete; outside it
    nothing is known, so the stroke is refused), or `private(x0, y0, x1, y1)` (integer region mm, rounded outward) says it meets a denied
    zone. The private message is GENERIC (privacy rule: never says which rule or where). Fail closed: nothing here repairs or shrinks a
    stroke. Distances are tested against CIRCUMSCRIBED supports with 1 mm of slack."""
    import shapely
    out = []
    near = shapely.union_all([g for g in structure_geoms]) if len(structure_geoms) else None
    if near is not None and near.is_empty:
        near = None
    if near is not None:
        shapely.prepare(near)
    m = locality_margin_m(cell_mm, extra_mm)
    for op in ops:
        if private is not None and private(*private_box_mm(op, cell_mm, extra_mm)):
            out.append({"code": "OPS_TERRAIN_REFUSED", "op": op["id"], "message": GENERIC_REFUSAL})
            continue
        if coverage_mm is not None:
            x0, y0, x1, y1 = private_box_mm(op, cell_mm, extra_mm)
            c = int(clear_mm)
            if x0 - c < coverage_mm[0] or y0 - c < coverage_mm[1] or x1 + c > coverage_mm[2] or y1 + c > coverage_mm[3]:
                out.append({"code": "OPS_TERRAIN_REFUSED", "op": op["id"],
                            "message": f"the structure survey (bridges, tunnels, covered ways, rail) does not cover {clear_mm / 1000:g} m around the "
                                       "stroke; sculpting where it is unknown whether a structure is near is refused"})
                continue
        if near is not None:
            sp = support_polygon([op], cell_mm, outer=True)
            if shapely.distance(near, sp) <= clear_mm / 1000.0 + m + 0.001:
                out.append({"code": "OPS_TERRAIN_REFUSED", "op": op["id"],
                            "message": f"the stroke reaches within {clear_mm / 1000:g} m of a bridge, tunnel or covered way; sculpting near "
                                       "structures is refused (their clearance was not measured)"})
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


def wall_pairs(items) -> set:
    """pairs of features that share a WALL: a horizontal triangle edge (two distinct points on the micrometre lattice) that belongs to both
    footprints. items: iterable of (key, xy (n, 2) metres, triangles (m, 3)). Evidence from the BASELINE build only; coincident single
    vertices do not count. -> {(key_a, key_b)} with key_a < key_b"""
    edges = {}
    for k, xy, tris in items:
        xy, t = np.asarray(xy, np.float64).reshape(-1, 2), np.asarray(tris, np.int64).reshape(-1, 3)
        if not len(t) or not len(xy):
            continue
        lat = np.round(xy * 1e6).astype(np.int64)
        for i, j in ((0, 1), (1, 2), (2, 0)):
            for u, v in zip(map(tuple, lat[t[:, i]]), map(tuple, lat[t[:, j]])):
                if u != v:
                    edges.setdefault((min(u, v), max(u, v)), set()).add(k)
    out = set()
    for ks in edges.values():
        ks = sorted(ks)
        out.update((ks[i], ks[j]) for i in range(len(ks)) for j in range(i + 1, len(ks)))
    return out


def locality_violations(deltas: list, support, margin_m: float, ground=GROUND_CLASSES, coupled=("building",), pairs=None, shown_m=None) -> list:
    """Invariant L (design 2.4): every changed feature lies in the allowed set. -> [{"code", "feature": (cls, key), "message"}], [] = holds.
      * a feature present in only one build is a violation (the sculpt never adds or removes a feature);
      * GROUND classes: every MOVED vertex (both endpoints, every artefact) must lie within `margin_m` of the support (vertex level: a long road
        cannot hide a far change); the test is strict (a vertex ON the boundary is refused);
      * other classes: the feature's nearest vertex must lie within `margin_m` of the support (dependency policy: such a feature reads the
        ground under its footprint), or the feature is a `coupled` class (building) that shares a WALL with a changed `coupled` feature that is
        within the margin. `pairs` is the baseline's wall evidence ({((cls, key), (cls, key))} sorted pairs, release_diff.wall_pairs); without
        it no hop is allowed.
    Nothing is inferred: a changed feature outside the allowed set is seen directly and refused."""
    import shapely
    out = []
    shown = margin_m if shown_m is None else shown_m                  # the margin named in messages (the support may already be buffered)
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
                            "message": f"{d.cls} {d.key} changed {int((~ok).sum())} vertices beyond {shown:.2f} m of the sculpted area "
                                       f"({', '.join(d.artefacts) or 'geometry'})"})
        else:
            inside[(d.cls, d.key)] = bool(within(d.all_xy).any())
    seeds = {k for k, v in inside.items() if v and k[0] in coupled}
    nbr = {}
    for a, b in (pairs or ()):
        nbr.setdefault(a, set()).add(b)
        nbr.setdefault(b, set()).add(a)
    for d in changed:
        k = (d.cls, d.key)
        if d.present_a != d.present_b or d.cls in ground or inside.get(k, True):
            continue
        if d.cls in coupled and any(n in seeds for n in nbr.get(k, ())):
            continue
        out.append({"code": "OPS_TERRAIN_NEIGHBOUR_CHANGED", "feature": k,
                    "message": f"{d.cls} {d.key} changed ({', '.join(d.artefacts) or 'geometry'}) but lies beyond {shown:.2f} m "
                               "of the sculpted area and shares no wall with a changed neighbour"})
    return sorted(out, key=lambda v: (v["feature"][0], str(v["feature"][1])))
