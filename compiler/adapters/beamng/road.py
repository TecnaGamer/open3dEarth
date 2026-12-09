"""Road and ground look at driver height (ROAD-1, opt-in `--road-look [STYLE]`; docs/ROAD_LOOK.md, DESIGN.md 21).

ONE owner for: kerb bands, kerb faces and gutter bands along carriageway edges (one atlas material per style and
carriageway set, ROAD-2); paving UV direction; lane-arrow symbols; carriageway surfaces the release records only as
"paved" (OSM surface=sett / bricks -> sett or brick look, ROAD-2); the drawn material of walk and cycle surfaces and of
unclassified ground (FELLS-2, DESIGN_FELLS2.md: one decision per feature or ground triangle, a material swap, never a
second copy). Everything is VISUAL ONLY (collision stays as released, invariant I1). Without the flag nothing here runs.

Where a kerb is comes from the released surfaces: boundary edges of the carriageway (up-facing triangles of class
`road`), classified by the released surface just outside (NEIGHBOUR_RULES). What it looks like comes from ONE style
table (STYLES), chosen by the release's lane-table country (COUNTRY_STYLE) or by name. Nothing names a city.

Labels: kerb widths, stone lengths, gutter widths, albedos, face thresholds: ESTIMATES. Grime, stone tint, granite
speckle: INVENTED. Kerb positions: DEDUCED from released surfaces.
"""
from __future__ import annotations

import hashlib
import math
import zlib
from collections import Counter, defaultdict

import numpy as np

from . import check as CK
from . import level as LV

STYLE_VERSION = "o3e-road-look@1"
CORRIDOR_M = 120.0               # carriageway edges within this distance of the route lane
SEAM_PROBE_M = 0.05              # carriageway found this far outward -> a seam between road features, not an edge
PROBES_M = (0.10, 0.30)          # neighbour surface probes outward of the edge
PROBE_DZ_M = 0.5                 # a neighbour surface must lie within this height of the edge
SEAM_DZ_M = 0.3
FACE_MIN_DZ_M = 0.03             # neighbour higher by more -> a visual kerb face fills the released step (ESTIMATE)
FACE_MAX_DZ_M = 0.30             # higher than this is a wall or quay, not a kerb (ESTIMATE)
LIFT_KERB_M = 0.012              # above the delivered collision floor (markings 0.02, covers 0.015, rails 0.025)
LIFT_GUTTER_M = 0.008
FLOOR_NUDGE_M = 0.01             # floor samples of a band's edge-side vertices are taken this far into the band
MAX_SEG_M = 0.5                  # strip vertex spacing (draping)
SIMPLIFY_M = 0.01                # Douglas-Peucker tolerance on the released edge polyline
MIN_CHAIN_M = 1.0
MITRE_MAX = 2.0
PX_PER_M = 256                   # texel density of the generated bands (the daylight asphalt has 256 px/m)
CARRIAGEWAY_CLASSES = ("road",)
# a `road` feature whose OSM highway is one of these is a walk/cycle surface beside the carriageway (generic profile
# releases put footways in class `road`; BGT releases have class `footway` and no osm_highway)
WALK_HIGHWAYS = ("footway", "path", "steps", "pedestrian", "cycleway", "bridleway", "corridor")
# carriageway surface the release palette lacks: release attribute value -> overlay look (ROAD-2)
SURFACE_ATTR = "osm_surface"
SURFACE_LOOKS = {"sett": "sett", "cobblestone": "sett", "unhewn_cobblestone": "sett", "bricks": "brick", "brick": "brick"}
SETT = {"period_m": 2.0, "courses": 13, "block_m": (0.20, 0.30), "joint_m": 0.012, "albedo": 0.20}   # ESTIMATES
BRICK_REPEAT_M = 1.6             # paving_brick_red: 8 brick lengths per repeat, 0.2 m bricks (ESTIMATE from the image)
DATUM_COUNTRY = {"NAD83(2011)": "US"}
# edge atlas rows (v up): kerb [0, .25), kerb edge padding [.25, .5), gutter [.5, .75), gutter edge padding [.75, 1)
ATLAS_V = {"kerb": (0.0, 0.25), "gutter": (0.5, 0.75)}   # fallback country from the release frame's horizontal datum
PAVING_SETS = ("paving_block", "paving_brick_red", "open_paving")
GRIME_SETS = ("asphalt", "asphalt_red", "concrete")    # stochastic: a band of the same grain has no visible seam
PAVING_ELONGATION = 3.0          # principal-axis fallback only for features at least this elongated

# (feature class, o3e material or None = any) -> kind. First match wins; no match = "none" (counted, not guessed).
NEIGHBOUR_RULES = (
    ("road", None, "none"),
    ("footway", None, "kerb"),
    ("road_verge", None, "kerb"),
    ("terrain", "o3e.mat.paving_block", "kerb"),
    ("terrain", "o3e.mat.open_paving", "kerb"),
    ("terrain", "o3e.mat.grass", "kerb"),
    ("terrain", "o3e.mat.soil", "kerb"),
    ("terrain", "o3e.mat.shrub_ground", "kerb"),
    ("terrain", "o3e.mat.sand", "kerb"),
)

# Styles (ESTIMATES: NL trottoirband ~13-15 cm top, 1 m stones; US cast curb with control joints and a gutter pan;
# granite curbs of historic US streets, stones of mixed length). Albedo = target mean linear luminance.
STYLES = {
    "concrete_kerb": {"kerb": {"kind": "concrete", "top_w": 0.15, "stones_m": (1.0, 1.0, 1.0, 1.0), "albedo": 0.30},
                      "gutter": {"kind": "grime", "w": 0.25}},
    "concrete_curb_gutter": {"kerb": {"kind": "concrete", "top_w": 0.15, "stones_m": (3.0,), "albedo": 0.32},
                             "gutter": {"kind": "pan", "w": 0.5, "joint_m": 3.0, "albedo": 0.30}},
    "granite_curb": {"kerb": {"kind": "granite", "top_w": 0.15, "stones_m": (1.2, 1.8, 1.4, 1.6), "albedo": 0.22},
                     "gutter": {"kind": "grime", "w": 0.25}},
}
COUNTRY_STYLE = {"NL": "concrete_kerb", "BE": "concrete_kerb", "DE": "concrete_kerb", "US": "concrete_curb_gutter"}
DEFAULT_STYLE = "concrete_kerb"
ROUGH_TARGET = {"concrete": 0.85, "granite": 0.72, "pan": 0.86}
# FELLS-2: a gutter tile is fitted to a whole number of repeats per kerb period; its grain may be scaled by at most
# this fraction (stochastic asphalt or concrete grain; ESTIMATE that the scale change is not visible)
GUTTER_STRETCH_MAX = 0.15

# ---- surfaces (FELLS-2, DESIGN_FELLS2.md): ONE decision per released walk/carriageway feature and per triangle of
# unclassified ground. Visual only. Keys are release attributes and the country (lane tables, else frame datum).
RED_CYCLE_COUNTRIES = ("NL",)    # red cycle-path asphalt (o3e.mat.asphalt_red) is kept only here
UNCLASSIFIED_GROUND = "ground"   # terrain attribute `material` of DTM ground no source classified (scene_no)
# OSM surface of a walk or cycle way -> (kind, name): "look" = generated here, "palette" = released o3e material
WALK_SURFACE = {"concrete": ("country", "concrete"), "concrete:plates": ("country", "concrete"),
                "concrete:lanes": ("country", "concrete"), "asphalt": ("palette", "o3e.mat.asphalt"),
                "paving_stones": ("palette", "o3e.mat.paving_block"), "wood": ("look", "boards")}
# per country (ESTIMATES, INFERRED when applied): concrete walk look; surface of an untagged walk way; surface of
# unclassified ground in a built-up area. A country absent here keeps the released materials.
COUNTRY_GROUND = {"US": {"concrete": ("look", "sidewalk"), "walk_default": ("look", "sidewalk"),
                         "ground": ("look", "sidewalk")}}
URBAN_WIN_M = 120.0              # built-up test window (square, centred on the ground triangle; about two blocks)
URBAN_MIN = 0.5                  # share of the window's land under buildings or released road/walk surfaces (ESTIMATE)
# FELLS-8: unclassified ground is decided per POCKET (a connected piece of it between released features), so no
# surface edge is invented inside a pocket on the triangle grid (the 4 m nearest-walk raster drew stair-stepped teeth).
NEAR_WALK_M = 4.0                # ground continues a walk surface this far from that walk (ESTIMATE: sidewalk width)
POCKET_DOMINANT = 2.0 / 3.0      # a walk surface holding this share of a pocket's walk border covers the pocket (ESTIMATE)
BORDER_PROBE_M = 0.2             # probe beyond a ground boundary edge for the feature it borders
BORDER_DZ_M = 1.0                # height window of that probe (kerbs, small steps)
SPLIT_STEP_M = 0.25              # border sampling of the nearest-border split of a mixed pocket
SPLIT_EPS_M = 0.001              # samples this far either side of a change of the bordering feature
ANGLE_M = 20.0                  # pattern direction: the nearest road/walk feature within this distance
GRID_M = 1.0                     # raster of the ground decision
INHERIT = {("look", "sidewalk"), ("look", "sett"), ("look", "brick"), ("palette", "o3e.mat.paving_block"),
           ("palette", "o3e.mat.concrete"), ("palette", "o3e.mat.open_paving")}   # surfaces ground may continue
SIDEWALK = {"slab_m": 1.524, "joint_m": 0.006, "albedo": 0.36}   # 5 ft US panels, tooled joints (ESTIMATES)
BOARDS = {"board_m": 0.14, "gap_m": 0.008, "period_m": 2.24, "albedo": 0.16}   # ESTIMATES
LOOK_PERIOD = {"sett": SETT["period_m"], "brick": BRICK_REPEAT_M, "sidewalk": 2 * SIDEWALK["slab_m"],
               "boards": BOARDS["period_m"]}
# FELLS-5: a look whose colour a data file measured is drawn "varied": one texture covers this many base periods per
# axis (2048 px), with patches, per-stone/panel tone and micro relief, so large areas are not one flat repeat
VARIED_SCALE = {"sett": 4, "brick": 4, "sidewalk": 2}


def country_of(rel):
    """-> (country code or None, how): the release lane tables' majority country, else the frame's datum."""
    mk = getattr(rel, "markings", None) or {}
    cnt = Counter(t.get("country") for t in mk.get("lane_tables", []) or [] if isinstance(t, dict) and t.get("country"))
    if cnt:
        return sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0]))[0][0], "release lane tables"
    try:
        datum = rel.collision["header"]["frame_record"]["crs"]["horizontal_datum"]
    except (AttributeError, KeyError, TypeError):
        datum = None
    if datum in DATUM_COUNTRY:
        return DATUM_COUNTRY[datum], f"release frame datum {datum}"
    return None, "no country in the release"


def resolve_style(rel, name):
    """-> (style name, how chosen). name None/'auto': from the release lane tables' majority country."""
    if name not in (None, "auto"):
        if name not in STYLES:
            raise ValueError(f"--road-look: unknown style {name!r} (known: {sorted(STYLES)})")
        return name, "flag"
    c, how = country_of(rel)
    if c is None:
        return DEFAULT_STYLE, "default (no country in the release)"
    return COUNTRY_STYLE.get(c, DEFAULT_STYLE), f"country {c} ({how})"


def walk_feature(cls, attrs) -> bool:
    """A walk/cycle surface beside the carriageway: class footway, or class road with a walk OSM highway."""
    return cls == "footway" or (cls in CARRIAGEWAY_CLASSES and attrs.get("osm_highway") in WALK_HIGHWAYS)


def feature_surface(cls, attrs, material, country):
    """THE surface decision for one released road/footway feature -> None (as released) or
    (kind, name, label, rule) with kind "look" (generated here) or "palette" (released o3e material)."""
    if cls not in CARRIAGEWAY_CLASSES + ("footway",):
        return None
    s = attrs.get(SURFACE_ATTR)
    if s in SURFACE_LOOKS:
        return ("look", SURFACE_LOOKS[s], "OBSERVED surface tag", f"{SURFACE_ATTR}={s}")
    walk = walk_feature(cls, attrs)
    red = material == "o3e.mat.asphalt_red" and country is not None and country not in RED_CYCLE_COUNTRIES
    if not (walk or red):
        return None
    cg = COUNTRY_GROUND.get(country, {})
    out = None
    if s in WALK_SURFACE:
        kind, name = WALK_SURFACE[s]
        if kind == "country":
            kind, name = cg.get(name, ("palette", "o3e.mat.concrete"))
        out = (kind, name, "OBSERVED surface tag", f"{SURFACE_ATTR}={s}")
    elif walk and "walk_default" in cg:
        out = cg["walk_default"] + ("INFERRED", f"untagged walk surface ({s or 'no tag'}): country {country} default")
    elif red:
        out = ("palette", "o3e.mat.asphalt", "INFERRED",
               f"red cycle asphalt is kept only in {'/'.join(RED_CYCLE_COUNTRIES)} (country {country})")
    if out is not None and out[0] == "palette" and out[1] == material:
        return None                                   # the released material already says this
    return out


def _rule(cls, mat):
    for c, m, kind in NEIGHBOUR_RULES:
        if c == cls and (m is None or m == mat):
            return kind
    return "none"


# ---- geometry helpers ------------------------------------------------------------------------------------------------
def boundary_edges(C):
    """C (m,3,3) up-facing triangles, counter-clockwise from above. -> (P0, P1, a, b, tri): directed boundary edges
    (used by one triangle), the interior on the LEFT of P0 -> P1; a, b vertex ids (exact positions, mm keys)."""
    m = len(C)
    if m == 0:
        z = np.zeros((0, 3))
        return z, z, np.zeros(0, np.int64), np.zeros(0, np.int64), np.zeros(0, np.int64)
    key = np.round(C.reshape(-1, 3) * 1000.0).astype(np.int64)
    _, vid = np.unique(key, axis=0, return_inverse=True)
    vid = vid.ravel().reshape(m, 3)
    a = vid[:, [0, 1, 2]].ravel()
    b = vid[:, [1, 2, 0]].ravel()
    und = np.minimum(a, b) * (int(vid.max()) + 1) + np.maximum(a, b)
    _, inv, cnt = np.unique(und, return_inverse=True, return_counts=True)
    once = (cnt[inv.ravel()] == 1) & (a != b)
    ti = np.repeat(np.arange(m), 3)[once]
    k = np.tile([0, 1, 2], m)[once]
    return C[ti, k], C[ti, (k + 1) % 3], a[once], b[once], ti


def _nearest_hit(ground, xy, zref, max_dz):
    """Per point: (z, triangle) of the hit nearest in height to zref within max_dz, else (nan, -1)."""
    z_out = np.full(len(xy), np.nan)
    t_out = np.full(len(xy), -1, np.int64)
    if len(xy) == 0 or len(ground.idx) == 0:
        return z_out, t_out
    rows, z, tri = ground.heights(xy)
    dz = np.abs(z - zref[rows])
    ok = dz <= max_dz
    rows, z, tri, dz = rows[ok], z[ok], tri[ok], dz[ok]
    order = np.lexsort((tri, dz, rows))
    rows, z, tri = rows[order], z[order], tri[order]
    first = np.ones(len(rows), bool)
    first[1:] = rows[1:] != rows[:-1]
    z_out[rows[first]] = z[first]
    t_out[rows[first]] = tri[first]
    return z_out, t_out


def chains(a, b):
    """Directed edges (a[i] -> b[i]) -> list of edge-index lists, each a walk; starts first at edges with no
    incoming edge, then the remaining cycles. Deterministic (edge order)."""
    out_e = defaultdict(list)
    has_in = set(b.tolist())
    for i, v in enumerate(a.tolist()):
        out_e[v].append(i)
    used = np.zeros(len(a), bool)
    res = []
    order = [i for i in range(len(a)) if int(a[i]) not in has_in] + list(range(len(a)))
    for i0 in order:
        if used[i0]:
            continue
        walk, i = [], i0
        while i is not None and not used[i]:
            used[i] = True
            walk.append(i)
            nxt = [j for j in out_e[int(b[i])] if not used[j]]
            i = nxt[0] if nxt else None
        res.append(walk)
    return res


KERB_WALL_CELL_M = 0.1            # FELLS-6: plan cell for "a released curb wall is here" (+-1 cell: ~0.1-0.2 m)
# FELLS-7: released curb walls (class `kerb`) are drawn with ONE stepped-kerb material (face rows + base-shadow rows of
# one atlas). Face shading relative to the kerb top stone, base grime, top arris light: INVENTED look; widths ESTIMATES.
KERB_FACE = {"shade": 0.72, "base_dark": 0.55, "base_frac": 0.35, "top_frac": 0.10, "top_light": 1.30,
             "ref_h_m": 0.15, "rows": 64}
KERB_ARRIS_LIGHT = 1.25           # kerb top band, road-side arris, where the release has curb walls (was 0.8 dark)
SHADOW_W_M = 0.06                 # dark silt / contact-shadow strip on the carriageway at the foot of a curb wall
WALL_UV_SNAP_M = 0.3              # a wall vertex this close to a kerb line takes the line's arc length as u
ATLAS_STEP = {"face": (0.0, 0.25), "shadow": (0.5, 0.75)}   # rows of the stepped-kerb atlas (as ATLAS_V)


def _wall_cells(C):
    """FELLS-6: plan cells (KERB_WALL_CELL_M, dilated by one) covered by the base lines of released vertical curb
    wall triangles C (m,3,3) -> set of (i, j)."""
    out = set()
    for t in C:
        a, b = t[np.argsort(t[:, 2], kind="stable")[:2], :2]       # the two lowest corners: the wall's base line
        L = float(np.hypot(*(b - a)))
        if L < 1e-9:                                                # a sliver standing on one corner: its top line
            a, b = t[np.argsort(-t[:, 2], kind="stable")[:2], :2]
            L = float(np.hypot(*(b - a)))
        k = max(1, int(math.ceil(L / (0.5 * KERB_WALL_CELL_M))))
        pts = a + (b - a) * np.linspace(0.0, 1.0, k + 1)[:, None]
        for i, j in np.floor(pts / KERB_WALL_CELL_M).astype(np.int64):
            for di in (-1, 0, 1):
                for dj in (-1, 0, 1):
                    out.add((int(i) + di, int(j) + dj))
    return out


def _near_cells(cells, xy):
    """FELLS-6: True where a point lies in a released curb wall cell."""
    ij = np.floor(np.asarray(xy, np.float64) / KERB_WALL_CELL_M).astype(np.int64)
    return np.array([(int(i), int(j)) in cells for i, j in ij], bool)


def _wall_z(C):
    """FELLS-7: {plan key (mm): (lowest z, highest z)} over the vertices of released curb wall triangles C (m,3,3).
    A curb wall is vertical: its base and top corners share plan positions."""
    V = np.asarray(C, np.float64).reshape(-1, 3)
    if not len(V):
        return {}
    key = np.round(V[:, :2] * 1000.0).astype(np.int64)
    u, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.ravel()
    lo = np.full(len(u), np.inf)
    hi = np.full(len(u), -np.inf)
    np.minimum.at(lo, inv, V[:, 2])
    np.maximum.at(hi, inv, V[:, 2])
    return {(int(a), int(b)): (float(l), float(h)) for (a, b), l, h in zip(u, lo, hi)}


def simplify(X, tol=SIMPLIFY_M):
    """Douglas-Peucker in XY (keeps first and last). X (n,3) -> (k,3)."""
    n = len(X)
    if n <= 2:
        return X
    keep = np.zeros(n, bool)
    keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        i, j = stack.pop()
        if j <= i + 1:
            continue
        p, q = X[i, :2], X[j, :2]
        d = q - p
        L = float(np.hypot(*d))
        seg = X[i + 1:j, :2] - p
        dist = np.abs(seg[:, 0] * d[1] - seg[:, 1] * d[0]) / L if L > 1e-12 else np.hypot(seg[:, 0], seg[:, 1])
        k = int(np.argmax(dist))
        if dist[k] > tol:
            keep[i + 1 + k] = True
            stack += [(i, i + 1 + k), (i + 1 + k, j)]
    return X[keep]


def densify(X, step=MAX_SEG_M):
    out = [X[:1]]
    for p, q in zip(X[:-1], X[1:]):
        k = max(1, int(math.ceil(float(np.hypot(*(q[:2] - p[:2]))) / step)))
        t = (np.arange(1, k + 1) / k)[:, None]
        out.append(p + (q - p) * t)
    return np.concatenate(out)


def right_normals(X):
    """Per-vertex unit right normals (mitred, clamped) of an XY polyline, and the arc length."""
    d = np.diff(X[:, :2], axis=0)
    L = np.hypot(d[:, 0], d[:, 1])
    d = d / np.maximum(L, 1e-12)[:, None]
    ns = np.stack([d[:, 1], -d[:, 0]], axis=1)
    nv = np.vstack([ns[:1], ns[:-1] + ns[1:], ns[-1:]])
    nl = np.hypot(nv[:, 0], nv[:, 1])
    bad = nl < 1e-9
    nv[bad] = np.vstack([ns[:1], ns])[bad]
    nv = nv / np.maximum(np.hypot(nv[:, 0], nv[:, 1]), 1e-12)[:, None]
    ref = np.vstack([ns[:1], ns])
    cosv = np.maximum((nv * ref).sum(axis=1), 1.0 / MITRE_MAX)
    return nv / cosv[:, None], np.concatenate([[0.0], np.cumsum(L)])


def triangulate(poly):
    """Ear clipping of a simple polygon (n,2+) -> (k,3) indices into poly, counter-clockwise. A polygon that is not
    simple, has non-finite coordinates or fewer than 3 distinct points raises ValueError (fail closed)."""
    P = np.asarray(poly, np.float64)
    if not np.isfinite(P).all():
        raise ValueError("symbol outline has non-finite coordinates")
    xy = P[:, :2]
    idx = [0]
    for i in range(1, len(xy)):
        if np.hypot(*(xy[i] - xy[idx[-1]])) > 1e-6:
            idx.append(i)
    if len(idx) > 1 and np.hypot(*(xy[idx[-1]] - xy[idx[0]])) <= 1e-6:
        idx.pop()
    n = len(idx)
    if n < 3:
        raise ValueError("symbol outline has fewer than 3 distinct points")
    q = xy[idx]
    area2 = float(np.dot(q[:, 0], np.roll(q[:, 1], -1)) - np.dot(q[:, 1], np.roll(q[:, 0], -1)))
    if abs(area2) < 1e-9:
        raise ValueError("symbol outline has no area")
    for i in range(n):                                  # simple: no two non-adjacent edges intersect
        for j in range(i + 1, n):
            if j == i + 1 or (i == 0 and j == n - 1):
                continue
            if _seg_cross(q[i], q[(i + 1) % n], q[j], q[(j + 1) % n]):
                raise ValueError("symbol outline is not simple (self-intersecting)")
    ring = list(range(n)) if area2 > 0 else list(range(n))[::-1]
    tris = []
    guard = 0
    while len(ring) > 3:
        guard += 1
        if guard > 10 * n * n:
            raise ValueError("symbol outline could not be triangulated")
        for k in range(len(ring)):
            i0, i1, i2 = ring[k - 1], ring[k], ring[(k + 1) % len(ring)]
            a, b, c = q[i0], q[i1], q[i2]
            if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) <= 1e-12:
                continue                                 # reflex or degenerate corner
            if any(_in_tri(q[j], a, b, c) for j in ring if j not in (i0, i1, i2)):
                continue
            tris.append((idx[i0], idx[i1], idx[i2]))
            ring.pop(k)
            break
        else:
            raise ValueError("symbol outline could not be triangulated")
    tris.append((idx[ring[0]], idx[ring[1]], idx[ring[2]]))
    return np.array(tris, np.int64)


def _orient(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _seg_cross(p1, p2, p3, p4):
    d1, d2 = _orient(p3, p4, p1), _orient(p3, p4, p2)
    d3, d4 = _orient(p1, p2, p3), _orient(p1, p2, p4)
    return ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and min(abs(d1), abs(d2), abs(d3), abs(d4)) > 1e-12


def _in_tri(p, a, b, c):
    return _orient(a, b, p) >= -1e-12 and _orient(b, c, p) >= -1e-12 and _orient(c, a, p) >= -1e-12


def long_axis(C, elongation=PAVING_ELONGATION):
    """Direction (radians) of the major principal axis of triangles C (m,3,3), area-exact second moment, or None when
    the shape is less elongated than `elongation` (ratio of axis lengths)."""
    C = np.asarray(C, np.float64)[:, :, :2]
    cen = C.mean(axis=1)
    e1, e2 = C[:, 1] - C[:, 0], C[:, 2] - C[:, 0]
    w = 0.5 * np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0])
    if w.sum() <= 0:
        return None
    mu = (cen * w[:, None]).sum(axis=0) / w.sum()
    X, G = C - mu, cen - mu                             # A/12 (sum v v' + 9 g g') per triangle
    S = np.einsum("tki,tkj->tij", X, X) + 9.0 * np.einsum("ti,tj->tij", G, G)
    cov = (S * (w / 12.0)[:, None, None]).sum(axis=0) / w.sum()
    ev, evec = np.linalg.eigh(cov)
    if ev[0] > 0 and ev[1] / ev[0] >= elongation ** 2 or ev[0] <= 0 < ev[1]:
        return math.atan2(evec[1, 1], evec[0, 1])
    return None


def _box_mean(num, den, w):
    """Per cell: sum(num) / sum(den) over the (2w+1)^2 window (clipped at the raster edge); 0 where den is empty."""
    def box(a):
        s = np.pad(a.astype(np.int64), ((1, 0), (1, 0))).cumsum(0).cumsum(1)
        nx, ny = a.shape
        i0 = np.clip(np.arange(nx) - w, 0, nx)
        i1 = np.clip(np.arange(nx) + w + 1, 0, nx)
        j0 = np.clip(np.arange(ny) - w, 0, ny)
        j1 = np.clip(np.arange(ny) + w + 1, 0, ny)
        return s[i1][:, j1] - s[i0][:, j1] - s[i1][:, j0] + s[i0][:, j0]
    d = box(den)
    return np.where(d > 0, box(num & den) / np.maximum(d, 1), 0.0)


def _nearest_label(lab, r_cells):
    """Per cell: the label (>= 0) of the nearest labelled cell within r_cells (ties: fixed offset order), else -1."""
    r = int(math.floor(r_cells))
    offs = sorted((dx * dx + dy * dy, dx, dy) for dx in range(-r, r + 1) for dy in range(-r, r + 1)
                  if dx * dx + dy * dy <= r_cells * r_cells)
    nx, ny = lab.shape
    out = np.full(lab.shape, -1, np.int64)
    P = np.pad(lab, r, constant_values=-1)
    for _, dx, dy in offs:
        sh = P[r + dx:r + dx + nx, r + dy:r + dy + ny]
        take = (out < 0) & (sh >= 0)
        out[take] = sh[take]
        if (out >= 0).all():
            break
    return out


# ---- the look -------------------------------------------------------------------------------------------------------
class RoadLook:
    """Built once per package. `paving_uv` is asked during the visual pass; `strips` after the collision is known;
    `symbols` with the markings; `write_maps` per generated material."""

    def __init__(self, rel, tex, lane, skip=(), style=None, daylight=False, log=print, overrides=None):
        self.rel, self.tex, self.daylight, self.log = rel, tex, daylight, log
        # FELLS-5 (--waterfront): surface decisions from a data file, applied here BEFORE the rules below (W3);
        # {"features": {feature_id: decision}, "ground": [(polygon (m,2), decision)]}; None = no overrides
        self.overrides = overrides
        # FELLS-5: measured surface colours (linear RGB albedo) per look and for the kerb stone; {} = as before
        self.colours = dict((overrides or {}).get("colours") or {})
        self.look_scale = {k: VARIED_SCALE[k] for k in self.colours if k in VARIED_SCALE}
        self.style_name, self.style_how = resolve_style(rel, style)
        self.style = STYLES[self.style_name]
        if "kerb" in self.colours:                       # FELLS-5: measured kerb stone colour (a copy of the style)
            self.style = dict(self.style, kerb=dict(self.style["kerb"], rgb=list(self.colours["kerb"])))
        self.lane = np.asarray(lane, np.float64)
        self.mats = {}                                   # BeamNG material name -> generation recipe
        self.report = {"style": STYLE_VERSION, "style_name": self.style_name, "style_chosen_by": self.style_how,
                       "corridor_m": CORRIDOR_M,
                       "labels": {"kerb_positions": "DEDUCED (boundary of the released carriageway surface)",
                                  "kerb_and_gutter_sizes": "ESTIMATE (style table)",
                                  "grime_tint_speckle": "INVENTED (seeded)",
                                  "collision": "unchanged (visual only)"}}
        car, other, other_lab, other_fid = [], [], [], []
        self.car_set = []                                # per carriageway triangle: texture set of its material
        feat_tris = defaultdict(list)                    # paving feature -> up triangles (corridor)
        attrs = {f["feature_id"]: dict(f.get("attributes", [])) for f in rel.features()["features"]
                 if f["class"] in CARRIAGEWAY_CLASSES + ("footway", "terrain")}
        items, kerb_walls = [], []
        for vm in rel.visual_meshes(skip):
            P, T = vm["P"], vm["T"]
            if not len(T):
                continue
            Ct = P[T]
            n = np.cross(Ct[:, 1] - Ct[:, 0], Ct[:, 2] - Ct[:, 0])
            ln = np.linalg.norm(n, axis=1)
            up = n[:, 2] > 0.5 * np.maximum(ln, 1e-18)
            if vm["class"] == "kerb":                    # FELLS-6: released curb walls (KERB-1) are drawn as released
                kerb_walls.append(Ct[np.abs(n[:, 2]) < 0.1 * np.maximum(ln, 1e-18)])
            if up.any():
                items.append((Ct[up], vm))
        # ONE corridor test over all triangles (the per-mesh call repeated the path rasterisation for every mesh)
        allC = np.concatenate([c for c, _ in items]) if items else np.zeros((0, 3, 3))
        inside = CK.corridor_filter(allC, self.lane, CORRIDOR_M + 2.0) if len(allC) else np.zeros(0, bool)
        offs = np.cumsum([0] + [len(c) for c, _ in items])
        for k, (Ct, vm) in enumerate(items):
            Ct = Ct[inside[offs[k]:offs[k + 1]]]
            if not len(Ct):
                continue
            a = attrs.get(vm["feature_id"], {})
            walk = vm["class"] in CARRIAGEWAY_CLASSES and a.get("osm_highway") in WALK_HIGHWAYS
            if vm["class"] in CARRIAGEWAY_CLASSES and not walk:
                car.append(Ct)
                look = SURFACE_LOOKS.get(a.get(SURFACE_ATTR))
                self.car_set += [look or LV.material_key(vm["material"], True)[1]] * len(Ct)
            else:
                other.append(Ct)
                other_lab += [f"{'footway' if walk else vm['class']}|{vm['material']}"] * len(Ct)
                other_fid += [vm["feature_id"]] * len(Ct)
                if LV.material_key(vm["material"], True)[1] in PAVING_SETS:
                    feat_tris[vm["feature_id"]].append(Ct)
        self.car = np.concatenate(car) if car else np.zeros((0, 3, 3))
        self.car_set = np.array(self.car_set, dtype=object)
        oth = np.concatenate(other) if other else np.zeros((0, 3, 3))
        self.other_lab = np.array(other_lab, dtype=object)
        self.other_fid = np.array(other_fid, dtype=object)
        self.g_car = CK.Ground(self.car)
        self.g_oth = CK.Ground(oth)
        self.kerb_cells = _wall_cells(np.concatenate(kerb_walls)) if kerb_walls else None
        # FELLS-7: per plan point of a released curb wall, its base and top height (v of the face texture)
        self.kerb_wall_z = _wall_z(np.concatenate(kerb_walls)) if kerb_walls else None
        self._lines = None                               # kerb chain polylines, built once (strips and wall UVs)
        self._wall_stats = Counter()
        self._classify()
        self.paving_angle = self._paving_angles(feat_tris)
        self.report["paving"] = {"features_aligned": len(self.paving_angle),
                                 "by_kerb": sum(1 for v in self._angle_src.values() if v == "kerb"),
                                 "by_axis": sum(1 for v in self._angle_src.values() if v == "axis"),
                                 "label": "DEDUCED direction (adjoining kerb or the feature's own long axis)"}
        self._init_surfaces(items, attrs)

    # ---- edges ------------------------------------------------------------------------------------------------------
    def _classify(self):
        P0, P1, a, b, ti = boundary_edges(self.car)
        d = P1[:, :2] - P0[:, :2]
        L = np.hypot(d[:, 0], d[:, 1])
        ok = L > 1e-4
        P0, P1, a, b, ti, d, L = P0[ok], P1[ok], a[ok], b[ok], ti[ok], d[ok], L[ok]
        right = np.stack([d[:, 1], -d[:, 0]], axis=1) / L[:, None]
        mid = (P0 + P1) / 2.0
        zs, _ = _nearest_hit(self.g_car, mid[:, :2] + right * SEAM_PROBE_M, mid[:, 2], SEAM_DZ_M)
        seam = np.isfinite(zs)
        zn = np.full(len(mid), np.nan)
        tn = np.full(len(mid), -1, np.int64)
        for pr in PROBES_M:
            todo = ~seam & ~np.isfinite(zn)
            if not todo.any():
                break
            z, t = _nearest_hit(self.g_oth, mid[todo, :2] + right[todo] * pr, mid[todo, 2], PROBE_DZ_M)
            zn[todo], tn[todo] = z, t
        lab = np.array([self.other_lab[t] if t >= 0 else "" for t in tn], dtype=object)
        dz = zn - mid[:, 2]
        kind = np.array(["seam" if s else (_rule(*l.split("|", 1)) if l else "none")
                         for s, l in zip(seam, lab)], dtype=object)
        if self.overrides is not None and self.overrides["ground"]:
            # FELLS-5: unclassified ground a data file declares to be the carriageway's own surface (e.g. setts up to a
            # building front) continues it: no kerb there (the release has no step either)
            probe = mid[:, :2] + right * PROBES_M[0]
            terr = np.array([l.startswith("terrain|") for l in lab], bool)
            cset = np.array([str(self.car_set[t]) for t in ti], dtype=object)
            for poly, d in self.overrides["ground"]:
                same = (kind == "kerb") & terr & (cset == d[1]) & _in_poly(poly, probe)
                kind[same] = "override_seam"
        wall = (kind == "kerb") & (dz > FACE_MAX_DZ_M)
        lower = (kind == "kerb") & (dz < -FACE_MIN_DZ_M)
        stats = defaultdict(float)
        for k, l, ln, w, lo in zip(kind, lab, L, wall, lower):
            key = "seam_between_road_features" if k == "seam" else \
                "continues as the same surface (data file), no kerb" if k == "override_seam" else (l or "no_surface")
            key += " (higher: wall/quay, no kerb)" if w else " (lower than the road, no kerb)" if lo else ""
            stats[key] += float(ln)
        self.report["edges_m"] = {k: round(v, 1) for k, v in sorted(stats.items())}
        keep = (kind == "kerb") & ~wall & ~lower
        self.edges = {"P0": P0[keep], "P1": P1[keep], "a": a[keep], "b": b[keep], "ti": ti[keep], "dz": dz[keep],
                      "fid": np.array([self.other_fid[t] for t in tn[keep]], dtype=object)}

    def _paving_angles(self, feat_tris):
        self._angle_src = {}
        acc = defaultdict(lambda: np.zeros(2))
        e = self.edges
        d = e["P1"][:, :2] - e["P0"][:, :2]
        L = np.hypot(d[:, 0], d[:, 1])
        ang = np.arctan2(d[:, 1], d[:, 0])
        for f, l, t in zip(e["fid"], L, ang):
            if f in feat_tris:
                acc[f] += l * np.array([math.cos(2 * t), math.sin(2 * t)])
        out = {}
        for f in sorted(feat_tris):
            v = acc.get(f)
            if v is not None and np.hypot(*v) > 1e-6:
                out[f] = 0.5 * math.atan2(v[1], v[0])
                self._angle_src[f] = "kerb"
                continue
            t = long_axis(np.concatenate(feat_tris[f]))
            if t is not None:
                out[f] = t
                self._angle_src[f] = "axis"
        return {f: round(t % math.pi, 6) for f, t in out.items()}

    def paving_uv(self, feature_id, mat_info, P, T):
        """(n,2) per-vertex UVs rotated to the feature's paving direction, or None (world-axis UVs as before)."""
        th = self.paving_angle.get(feature_id)
        if th is None or mat_info.get("set") not in PAVING_SETS:
            return None
        c, s = math.cos(th), math.sin(th)
        rep = mat_info["repeat"]
        return np.stack([(P[:, 0] * c + P[:, 1] * s) / rep[0], (-P[:, 0] * s + P[:, 1] * c) / rep[1]], axis=1)

    # ---- strips -----------------------------------------------------------------------------------------------------
    def _chain_lines(self):
        """The kerb chains, once: [(walk, X (densified polyline) or None when too short, nv, s, length)]."""
        if self._lines is None:
            e = self.edges
            out = []
            for walk in chains(e["a"], e["b"]):
                X = np.concatenate([e["P0"][walk], e["P1"][walk[-1:]]])
                length = float(np.hypot(*np.diff(X[:, :2], axis=0).T).sum())
                if length < MIN_CHAIN_M:
                    out.append((walk, None, None, None, length))
                    continue
                X = densify(simplify(X))
                nv, s = right_normals(X)
                out.append((walk, X, nv, s, length))
            self._lines = out
        return self._lines

    def strips(self, ground):
        """ground: CK.Ground of the delivered collision near the route. -> {material: (P, T, None, UV)}."""
        e = self.edges
        ks, gs = self.style["kerb"], self.style["gutter"]
        Lk = float(sum(ks["stones_m"]))
        per_chain = []                                   # (gutter set or None, length, [geometry parts])
        step_parts = []                                  # FELLS-7: base-shadow strips at released curb walls
        st = Counter()
        for walk, X, nv, s, length in self._chain_lines():
            if X is None:
                st["chains_too_short"] += 1
                continue
            sets = Counter()
            for i in walk:
                sets[self.car_set[e["ti"][i]]] += 1
            car_set = sorted(sets.items(), key=lambda kv: (-kv[1], str(kv[0])))[0][0]
            zk_in = self._floor(ground, X, nv, FLOOR_NUDGE_M)
            zk_out = self._floor(ground, X, nv, ks["top_w"])
            zg_in = self._floor(ground, X, nv, -FLOOR_NUDGE_M)
            parts = []
            # one atlas per (style, gutter set): v 0-0.25 kerb, 0.5-0.75 gutter (ATLAS_V); u period = the kerb's
            kerb = self._band(X, nv, 0.0, ks["top_w"], zk_in, zk_out, LIFT_KERB_M, s / Lk, ATLAS_V["kerb"])
            if kerb is not None:
                parts.append(kerb)
                st["kerb_m"] += length
            dzv = zk_in - zg_in
            own = _near_cells(self.kerb_cells, X[:, :2]) if self.kerb_cells is not None else None
            if own is not None and own.any():            # FELLS-6: the release has a curb wall here: no second face
                q = np.nonzero(own[:-1] & own[1:])[0]     # in the same place (coplanar faces flicker)
                st["face_released_kerb_m"] += float(np.hypot(*(X[q + 1, :2] - X[q, :2]).T).sum())
                dzv = np.where(own, np.nan, dzv)
            face = self._face(X, nv, zg_in, zk_in, dzv, s / Lk)
            if face is not None:
                parts.append(face[0])
                st["face_m"] += face[1]
            # FELLS-7: at a released curb wall a dark strip (silt, contact shadow) lies on the carriageway at its foot;
            # the gutter band then starts where the strip ends (no two bands in one place)
            stepped = own is not None and own.any()
            if stepped:
                zs = self._floor(ground, X, nv, -SHADOW_W_M)
                sh = self._band(X, nv, 0.0, -SHADOW_W_M, np.where(own, zg_in, np.nan), np.where(own, zs, np.nan),
                                LIFT_GUTTER_M, s / Lk, ATLAS_STEP["shadow"])
                if sh is not None:
                    step_parts.append(sh)
                    st["shadow_m"] += float(np.hypot(*(X[q + 1, :2] - X[q, :2]).T).sum())
            # no gutter band on a patterned carriageway (setts, bricks, blocks): its joints would break at the band
            gset = None if car_set not in GRIME_SETS else ("pan" if gs["kind"] == "pan" else car_set)
            if gset is not None:
                zg_out = self._floor(ground, X, nv, -gs["w"])
                if stepped:
                    a0 = np.where(own, -SHADOW_W_M, 0.0)
                    v0 = np.where(own, ATLAS_V["gutter"][0] + (ATLAS_V["gutter"][1] - ATLAS_V["gutter"][0])
                                  * SHADOW_W_M / gs["w"], ATLAS_V["gutter"][0])
                    g = self._band(X, nv, a0, -gs["w"], np.where(own, zs, zg_in), zg_out, LIFT_GUTTER_M, s / Lk,
                                   (v0, ATLAS_V["gutter"][1]))
                else:
                    g = self._band(X, nv, 0.0, -gs["w"], zg_in, zg_out, LIFT_GUTTER_M, s / Lk, ATLAS_V["gutter"])
                if g is not None:
                    parts.append(g)
                    st["gutter_m"] += length
            else:
                st["gutter_skipped_patterned_m"] += length
            st["chains"] += 1
            if parts:
                per_chain.append((gset, length, parts))
        by_len = Counter()
        for gset, length, _ in per_chain:
            if gset is not None:
                by_len[gset] += length
        default = sorted(by_len.items(), key=lambda kv: (-kv[1], kv[0]))[0][0] if by_len else "none"
        acc = defaultdict(list)
        for gset, _, parts in per_chain:                # kerb-only chains share the dominant atlas
            acc[self._edge_material(gset or default, Lk)] += parts
        if step_parts:                                  # FELLS-7: the stepped-kerb atlas (walls drawn in the visual pass)
            acc[self.look_material("kerb_step")] += step_parts
        out = {}
        for name in sorted(acc):
            parts = acc[name]
            o = np.cumsum([0] + [len(p[0]) for p in parts])[:-1]
            out[name] = (np.concatenate([p[0] for p in parts]), np.concatenate([p[1] + k for p, k in zip(parts, o)]),
                         None, np.concatenate([p[2] for p in parts]))
        self.report["strips"] = {k: (round(v, 1) if isinstance(v, float) else v) for k, v in sorted(st.items())}
        self.report["strip_tris"] = {k: int(len(v[1])) for k, v in out.items()}
        return out

    @staticmethod
    def _floor(ground, X, nv, off):
        z, _, _ = ground.floor(X[:, :2] + nv * off, X[:, 2])
        z[np.abs(z - X[:, 2]) > PROBE_DZ_M] = np.nan
        return z

    @staticmethod
    def _band(X, nv, a, b, za, zb, lift, u, v):
        """Ribbon between lateral offsets a and b (right positive; a scalar or per vertex); z per side; quads with all
        4 corners on a floor. v = (v at a, v at b), each a scalar or per vertex."""
        n = len(X)
        A = np.column_stack([X[:, :2] + nv * (a if np.ndim(a) == 0 else np.asarray(a)[:, None]), za + lift])
        B = np.column_stack([X[:, :2] + nv * b, zb + lift])
        ok = np.isfinite(za) & np.isfinite(zb)
        q = np.nonzero(ok[:-1] & ok[1:])[0]
        if not len(q):
            return None
        P = np.concatenate([A, B])
        P[~np.isfinite(P)] = 0.0
        UV = np.concatenate([np.column_stack([u, np.broadcast_to(v[0], (n,))]),
                             np.column_stack([u, np.broadcast_to(v[1], (n,))])])
        T = np.concatenate([np.stack([q, q + 1, n + q + 1], axis=1), np.stack([q, n + q + 1, n + q], axis=1)])
        Pc = P[T]
        nz = np.cross(Pc[:, 1] - Pc[:, 0], Pc[:, 2] - Pc[:, 0])[:, 2]
        T[nz < 0] = T[nz < 0][:, ::-1]                  # up-facing whatever the side
        return P, T, UV

    @staticmethod
    def _face(X, nv, zb, zt, dz, u):
        """Vertical kerb face where the released neighbour is higher (FACE_MIN..FACE_MAX), facing the road (left)."""
        n = len(X)
        ok = np.isfinite(dz) & (dz >= FACE_MIN_DZ_M) & (dz <= FACE_MAX_DZ_M)
        q = np.nonzero(ok[:-1] & ok[1:])[0]
        if not len(q):
            return None
        Bt = np.column_stack([X[:, :2], np.where(ok, zb, 0.0)])
        Tp = np.column_stack([X[:, :2], np.where(ok, zt + LIFT_KERB_M, 0.0)])
        P = np.concatenate([Bt, Tp])
        T = np.concatenate([np.stack([q, q + 1, n + q + 1], axis=1), np.stack([q, n + q + 1, n + q], axis=1)])
        Pc = P[T]
        nrm = np.cross(Pc[:, 1] - Pc[:, 0], Pc[:, 2] - Pc[:, 0])[:, :2]
        left = -nv[T[:, 0] % n]
        flip = (nrm * left).sum(axis=1) < 0
        T[flip] = T[flip][:, ::-1]
        vv = np.concatenate([np.zeros(n), np.full(n, 0.25 * ATLAS_V["kerb"][1])])   # the road-side quarter of the kerb
        UV = np.column_stack([np.concatenate([u, u]), vv])
        m = float(np.hypot(*(X[q + 1, :2] - X[q, :2]).T).sum())
        return (P, T, UV), m

    def _edge_material(self, gset, Lk):
        """Atlas material of the kerb (+ gutter of `gset`: a grime set, "pan" or "none")."""
        ks, gs = self.style["kerb"], self.style["gutter"]
        name = f"o3e_v_road_edge_{self.style_name}_{gset}"
        if name in self.mats:
            return name
        kerb = {**ks, "kind": "kerb", "stone": ks["kind"]}
        if getattr(self, "kerb_cells", None) is not None:   # FELLS-7: a real step: its top edge catches the light
            kerb["arris"] = "light"
        if gset == "none":
            gut = None
        elif gset == "pan":
            gut = {**gs, "kind": "pan", "u_m": gs["joint_m"]}
        else:
            s = self.tex.get(gset)
            gut = {**gs, "kind": "grime", "set": gset,
                   "u_m": float(s["repeat_m"][0]) if s and s.get("repeat_m") else 2.0}
        if gut is not None:
            # whole gutter repeats per kerb period (one atlas); a non-multiple period is fitted by scaling the gutter
            # grain, within GUTTER_STRETCH_MAX (FELLS-2: granite stones sum to 6.0 m, a 1.1 m asphalt set)
            reps = max(1, int(round(Lk / gut["u_m"])))
            stretch = Lk / reps / gut["u_m"]
            if abs(stretch - 1.0) > GUTTER_STRETCH_MAX:
                raise ValueError(f"road style {self.style_name}: kerb period {Lk} m does not fit the gutter period "
                                 f"{gut['u_m']} m (scale {stretch:.3f} beyond {GUTTER_STRETCH_MAX})")
            gut["repeats"] = reps
            if abs(stretch - 1.0) > 1e-6:
                self.report.setdefault("gutter_grain_scaled", {})[name] = round(stretch, 4)
        self.mats[name] = {"kind": "edge", "kerb": kerb, "gutter": gut, "u_m": Lk}
        return name

    # ---- surfaces (FELLS-2) -----------------------------------------------------------------------------------------
    def _init_surfaces(self, items, attrs):
        """Feature decisions for every released road/footway feature (all of the release, not only the corridor:
        a material swap adds no triangles) and the ground raster when the country has a ground rule."""
        self.country, self.country_how = country_of(self.rel)
        self.surf = {}                                   # feature -> decision
        self.surf_angle = {}                             # feature -> pattern direction (radians)
        self.surf_stats = defaultdict(lambda: {"features": set(), "tris": 0, "area_m2": 0.0})
        self._cls, self._mat = {}, {}
        self._terrain_attr = {f: a.get("material") for f, a in attrs.items()}
        up = defaultdict(list)
        ground_up = []
        for Ct, vm in items:
            fid = vm["feature_id"]
            a = attrs.get(fid, {})
            if vm["class"] in CARRIAGEWAY_CLASSES + ("footway",):
                up[fid].append(Ct)
                if fid not in self.surf:
                    self._cls[fid], self._mat[fid] = vm["class"], vm["material"]
                    d = feature_surface(vm["class"], a, vm["material"], self.country)
                    if d is not None and d[0] == "palette" and d[1] not in (getattr(self.rel, "material_defs", None)
                                                                             or {}):
                        miss = self.report.setdefault("surfaces_kept_palette_missing", {})
                        miss[d[1]] = miss.get(d[1], 0) + 1
                        d = None                         # the release palette lacks it: drawn as released
                    if self.overrides is not None and fid in self.overrides["features"]:
                        d = self.overrides["features"][fid]
                    self.surf[fid] = d
            elif vm["class"] == "terrain" and a.get("material") == UNCLASSIFIED_GROUND:
                ground_up.append(Ct)
        for fid in sorted(up):
            th = long_axis(np.concatenate(up[fid]), 1.5)
            self.surf_angle[fid] = 0.0 if th is None else th
        self.ground = None
        rule = COUNTRY_GROUND.get(self.country, {}).get("ground")
        if rule is not None and ground_up:
            gC = np.concatenate(ground_up)
            self.ground = self._ground_raster(items, attrs, gC, rule)
            self._ground_pockets(gC)

    def _ground_raster(self, items, attrs, gC, rule):
        """Raster (GRID_M) over the unclassified ground: built-up share in URBAN_WIN_M, nearest road/walk feature for
        the pattern direction of override ground (ANGLE_M). Also keeps, for the pockets (FELLS-8), the up triangles of
        every decided road/walk feature with their feature index and which of them ground may continue."""
        cen = gC.mean(axis=1)[:, :2]
        pad = URBAN_WIN_M / 2 + GRID_M
        o = np.floor((cen.min(axis=0) - pad) / GRID_M) * GRID_M
        n = (np.ceil((cen.max(axis=0) + pad - o) / GRID_M)).astype(np.int64) + 1
        gx, gy = np.meshgrid(o[0] + (np.arange(n[0]) + 0.5) * GRID_M, o[1] + (np.arange(n[1]) + 0.5) * GRID_M,
                             indexing="ij")
        xy = np.column_stack([gx.ravel(), gy.ravel()])
        fids = sorted(self.surf)
        fidx = {f: i for i, f in enumerate(fids)}
        built_C, road_C, road_lab, land_C = [], [], [], []
        for Ct, vm in items:
            c = vm["class"]
            if c == "building":
                built_C.append(Ct)
            elif vm["feature_id"] in fidx:
                road_C.append(Ct)
                road_lab += [fidx[vm["feature_id"]]] * len(Ct)
            elif c != "water":
                land_C.append(Ct)

        def cover(Cs):
            m = np.zeros(len(xy), bool)
            if Cs:
                rows, _, _ = CK.Ground(np.concatenate(Cs)).heights(xy)
                m[rows] = True
            return m.reshape(n)
        built = cover(built_C)
        lab = np.full(len(xy), -1, np.int64)
        if road_C:
            g = CK.Ground(np.concatenate(road_C))
            rows, _, tri = g.heights(xy)
            order = np.lexsort((tri, rows))                # deterministic: lowest triangle index per point
            rows, tri = rows[order], tri[order]
            first = np.ones(len(rows), bool)
            first[1:] = rows[1:] != rows[:-1]
            lab[rows[first]] = np.asarray(road_lab, np.int64)[tri[first]]
        lab = lab.reshape(n)
        road = lab >= 0
        land = built | road | cover(land_C)
        w = int(round(URBAN_WIN_M / GRID_M / 2))
        share = _box_mean(built | road, land, w)
        inherit = np.array([self._effective(f) in INHERIT and walk_feature(*self._cls_attrs(f, attrs)) for f in fids]
                           + [False])
        near_any = _nearest_label(lab, ANGLE_M / GRID_M)
        return {"o": o, "n": n, "share": share, "any": near_any, "fids": fids, "rule": rule, "inherit": inherit,
                "road_C": np.concatenate(road_C) if road_C else np.zeros((0, 3, 3)),
                "road_lab": np.asarray(road_lab, np.int64)}

    def _ground_pockets(self, gC):
        """FELLS-8: the ground decision per pocket of unclassified ground (triangles joined by shared plan edges;
        released features, buildings and water bound it). The pocket's border is probed every SPLIT_STEP_M for the
        feature beyond (change points refined to 1e-6 m).
        - built-up (area-weighted share of its triangles >= URBAN_MIN in URBAN_WIN_M) or it stays as released;
        - a walk surface ground may continue (INHERIT) holding >= POCKET_DOMINANT of the walk border is the pocket's
          ONLY walk surface: the other walks on its border do not grow into it;
        - no such surface: each bordering walk surface takes the ground nearest to its border (Voronoi of the border
          samples: straight lines where the walks are straight);
        - a walk surface reaches NEAR_WALK_M from its own border (as FELLS-2); beyond, and in pockets without a walk
          border, the country default. Where that surface IS the default nothing is cut.
        Region outlines cut the ground triangles exactly (`_cut_along`), so every edge between two drawn ground
        surfaces is a released feature edge, a data polygon outline, a split line or the reach line, never a
        triangle-grid staircase. Pattern direction: the longest bordering feature of that surface (any road/walk
        feature for the country default)."""
        import shapely
        G = self.ground
        n = len(gC)
        q = np.round(gC[:, :, :2] * 1000.0).astype(np.int64).reshape(-1, 2)
        _, vid = np.unique(q, axis=0, return_inverse=True)
        vid = vid.reshape(-1, 3)
        E = np.concatenate([vid[:, [0, 1]], vid[:, [1, 2]], vid[:, [2, 0]]])
        opp = np.concatenate([vid[:, 2], vid[:, 0], vid[:, 1]])
        Es = np.sort(E, axis=1)
        tri_of = np.tile(np.arange(n), 3)
        key = Es[:, 0] * (int(vid.max()) + 1 if n else 1) + Es[:, 1]
        order = np.argsort(key, kind="stable")
        ks = key[order]
        par = np.arange(n)

        def find(x):
            while par[x] != x:
                par[x] = par[par[x]]
                x = par[x]
            return x
        same = np.nonzero(ks[1:] == ks[:-1])[0]
        for a, b in zip(tri_of[order[same]].tolist(), tri_of[order[same + 1]].tolist()):
            ra, rb = find(a), find(b)
            if ra != rb:
                par[max(ra, rb)] = min(ra, rb)
        root = np.array([find(i) for i in range(n)], np.int64)
        _, pid = np.unique(root, return_inverse=True)     # pocket ids 0.. in order of their lowest triangle
        npk = int(pid.max()) + 1 if n else 0
        # border edges (used once) -> the feature just beyond, at the edge's height
        _, inv = np.unique(key, return_inverse=True)
        once = np.bincount(inv)[inv] == 1
        e_tri = tri_of[once]
        k_in = np.concatenate([np.zeros(n, np.int64), np.ones(n, np.int64), np.full(n, 2, np.int64)])[once]
        A = gC[e_tri, k_in]
        B = gC[e_tri, (k_in + 1) % 3]
        O = gC[e_tri, (k_in + 2) % 3]
        d = B[:, :2] - A[:, :2]
        L = np.hypot(d[:, 0], d[:, 1])
        ok = L > 1e-6
        e_tri, A, B, O, d, L = e_tri[ok], A[ok], B[ok], O[ok], d[ok], L[ok]
        nrm = np.stack([d[:, 1], -d[:, 0]], axis=1) / L[:, None]
        mid = (A + B) / 2.0
        flip = np.einsum("ij,ij->i", O[:, :2] - mid[:, :2], nrm) > 0
        nrm[flip] *= -1.0                                  # outward: away from the triangle's own third corner
        g_road = CK.Ground(G["road_C"]) if len(G["road_C"]) else None

        def probe(e, t):                                   # feature index just beyond edge e at parameter t, or -1
            if g_road is None:
                return np.full(len(e), -1, np.int64)
            P3 = A[e] + np.asarray(t)[:, None] * (B[e] - A[e])
            _, hit = _nearest_hit(g_road, P3[:, :2] + nrm[e] * BORDER_PROBE_M, P3[:, 2], BORDER_DZ_M)
            return np.where(hit >= 0, G["road_lab"][np.maximum(hit, 0)], -1) if len(hit) else np.zeros(0, np.int64)
        # every border edge in sub-segments of <= SPLIT_STEP_M, each probed at its middle
        m = np.maximum(1, np.ceil(L / SPLIT_STEP_M).astype(np.int64))
        se = np.repeat(np.arange(len(L)), m)
        s0 = np.cumsum(m) - m
        tm = (np.arange(int(m.sum())) - s0[se] + 0.5) / m[se]
        feat = probe(se, tm)
        slen = (L / m)[se]
        s_pk = pid[e_tri][se]
        order = np.argsort(s_pk, kind="stable")
        bounds = np.searchsorted(s_pk[order], np.arange(npk + 1))
        # built-up share per pocket (area-weighted), from the raster at the triangle centroids
        e1, e2 = gC[:, 1, :2] - gC[:, 0, :2], gC[:, 2, :2] - gC[:, 0, :2]
        area = 0.5 * np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0])
        ij = np.clip(np.floor((gC.mean(axis=1)[:, :2] - G["o"]) / GRID_M).astype(np.int64), 0, G["n"] - 1)
        urb = (G["share"][ij[:, 0], ij[:, 1]] >= URBAN_MIN).astype(np.float64)
        a_pk = np.bincount(pid, area, npk)
        urban = np.bincount(pid, area * urb, npk) >= 0.5 * a_pk
        fids, inherit = G["fids"], G["inherit"]
        nb = int(math.ceil(math.log2(SPLIT_STEP_M / 1e-6)))

        def runs_of(mine):
            """[(edge, t0, t1, feature)] along every border edge of one pocket; where the feature beyond changes, the
            change point is found to 1e-6 m (bisection on the probe)."""
            edges = np.unique(se[mine]).tolist()
            ce, cj, cf = [], [], []
            for e in edges:
                le = feat[s0[e]:s0[e] + m[e]]
                for j in np.nonzero(le[1:] != le[:-1])[0].tolist():
                    ce.append(e)
                    cj.append(j)
                    cf.append(le[j])
            cut = {}
            if ce:
                ce_, cj_, cf_ = np.array(ce), np.array(cj), np.array(cf)
                lo, hi = (cj_ + 0.5) / m[ce_], (cj_ + 1.5) / m[ce_]
                for _ in range(nb):
                    mt = 0.5 * (lo + hi)
                    same = probe(ce_, mt) == cf_
                    lo, hi = np.where(same, mt, lo), np.where(same, hi, mt)
                for e, j, t in zip(ce, cj, (0.5 * (lo + hi)).tolist()):
                    cut[(e, j)] = t
            out = []
            for e in edges:
                le = feat[s0[e]:s0[e] + m[e]]
                ch = np.nonzero(le[1:] != le[:-1])[0].tolist()
                ts = [0.0] + [cut[(e, j)] for j in ch] + [1.0]
                fs = [int(le[0])] + [int(le[j + 1]) for j in ch]
                out += [(e, t0, t1, f) for t0, t1, f in zip(ts[:-1], ts[1:], fs)]
            return out

        def reach(rs):                                     # ground within NEAR_WALK_M of these border runs
            segs = shapely.linestrings(np.stack([A[[r[0] for r in rs], :2] + np.array([r[1] for r in rs])[:, None]
                                                 * d[[r[0] for r in rs]],
                                                 A[[r[0] for r in rs], :2] + np.array([r[2] for r in rs])[:, None]
                                                 * d[[r[0] for r in rs]]], axis=1))
            return shapely.buffer(shapely.union_all(segs), NEAR_WALK_M)

        dec, regions = [], []
        kinds = Counter()
        rule = tuple(G["rule"])
        for p in range(npk):
            if not urban[p]:
                dec.append(None)
                kinds["not built-up (as released)"] += 1
                continue
            mine = order[bounds[p]:bounds[p + 1]]
            sel = mine[feat[mine] >= 0]
            any_len, walk_len = defaultdict(float), defaultdict(lambda: defaultdict(float))
            fu, fi = np.unique(feat[sel], return_inverse=True)
            for f, ln in zip(fu.tolist(), np.bincount(fi, slen[sel], len(fu)).tolist()):
                any_len[f] += ln
                if inherit[f]:
                    walk_len[self._effective(fids[f])][f] += ln
            csrc = fids[min(any_len, key=lambda f: (-any_len[f], f))] if any_len else ""
            if not walk_len:
                dec.append(("country", rule, csrc, csrc))
                kinds["country default (no walk border)"] += 1
                continue
            tot = {s: sum(v.values()) for s, v in walk_len.items()}
            best = min(tot, key=lambda s: (-tot[s], str(s)))
            src_of = {s: fids[min(v, key=lambda f: (-v[f], f))] for s, v in walk_len.items()}
            dominant = tot[best] >= POCKET_DOMINANT * sum(tot.values()) - 1e-9
            if dominant and tuple(best) == rule:           # the continued surface is the default: nothing to cut
                dec.append(("walk", best, src_of[best], csrc))
                kinds["one walk surface"] += 1
                continue
            rs = [r for r in runs_of(mine) if r[3] >= 0 and inherit[r[3]]]
            poly = shapely.union_all(shapely.polygons(gC[pid == p][:, :, :2]))
            if dominant:                                   # the surface within NEAR_WALK_M of its border, else default
                rb = [r for r in rs if self._effective(fids[r[3]]) == best]
                g = shapely.intersection(reach(rb), poly)
                dec.append(("reach", best, src_of[best], csrc))
                if not g.is_empty:
                    regions.append((g, p, best, src_of[best]))
                kinds["one walk surface (within reach)"] += 1
                continue
            # mixed walk border: the nearest border point decides (Voronoi of the border samples; at a change of the
            # feature beyond, samples sit +-SPLIT_EPS_M from the change point, so the line leaves the border exactly
            # there); each surface within NEAR_WALK_M of its own border, the rest the default
            surfs = sorted(tot, key=str)
            pts, lab = [], []
            for e, t0, t1, f in rs:
                lr = (t1 - t0) * L[e]
                if lr > 2.0 * SPLIT_EPS_M:
                    k = max(1, int(math.ceil(lr / SPLIT_STEP_M)))
                    tt = np.linspace(t0 + SPLIT_EPS_M / L[e], t1 - SPLIT_EPS_M / L[e], k + 1)
                else:
                    tt = np.array([0.5 * (t0 + t1)])
                pts.append(A[e, :2] + tt[:, None] * d[e])
                lab += [surfs.index(self._effective(fids[f]))] * len(tt)
            pts = np.concatenate(pts)
            lab = np.asarray(lab, np.int64)
            _, first = np.unique(np.round(pts * 1e6).astype(np.int64), axis=0, return_index=True)
            first = np.sort(first)
            pts, lab = pts[first], lab[first]
            cells = shapely.get_parts(shapely.voronoi_polygons(
                shapely.multipoints(pts), extend_to=shapely.buffer(shapely.envelope(poly), 1.0), ordered=True))
            if len(cells) != len(pts):                     # GEOS merged points: the dominant surface, within reach
                rb = [r for r in rs if self._effective(fids[r[3]]) == best]
                g = shapely.intersection(reach(rb), poly)
                dec.append(("reach", best, src_of[best], csrc))
                if not g.is_empty:
                    regions.append((g, p, best, src_of[best]))
                kinds["one walk surface (split failed)"] += 1
                continue
            for k, s_ in enumerate(surfs):
                rb = [r for r in rs if self._effective(fids[r[3]]) == s_]
                g = shapely.intersection(shapely.intersection(shapely.union_all(cells[lab == k]), poly), reach(rb))
                if not g.is_empty:
                    regions.append((g, p, s_, src_of[s_]))
            dec.append(("split", best, src_of[best], csrc))
            kinds["split among walk surfaces"] += 1
        self._pk = {"ground": CK.Ground(gC), "id": pid, "dec": dec, "regions": regions}
        self.report["ground_pockets"] = {
            "pockets": npk, "by_decision": dict(sorted(kinds.items())), "split_regions": len(regions),
            "rule": "decided per connected piece of unclassified ground (DEDUCED from the released mesh): the "
                    f"walk surface with >= {POCKET_DOMINANT:.2f} of its walk border (ESTIMATE), else each bordering "
                    f"walk surface by nearest border point; within {NEAR_WALK_M:.0f} m of that border, cut exactly; "
                    "the country default beyond; INFERRED"}

    def _cls_attrs(self, fid, attrs):
        return self._cls.get(fid, "road"), attrs.get(fid, {})

    def _effective(self, fid):
        """The surface a feature is drawn with: its decision or ("palette", released material)."""
        d = self.surf.get(fid)
        return (d[0], d[1]) if d is not None else ("palette", self._mat.get(fid))

    def surface_look(self, feature_id):
        """The generated look ("sett", "brick", "sidewalk", "boards") a released feature is drawn with, else None."""
        d = self.surf.get(feature_id)
        return d[1] if d is not None and d[0] == "look" else None

    def surface_parts(self, fid, cls, material, P, T, N):
        """Up-facing triangles T of one released feature -> [(decision or None, P, T, N, UV or None)]. None = as
        released (the caller's own path, UVs included). Collision is never touched."""
        if cls == "terrain" and (self.ground is not None or (self.overrides is not None and self.overrides["ground"])) \
                and len(T) and self._terrain_attr.get(fid) == UNCLASSIFIED_GROUND:
            return self._ground_parts(fid, P, T, N)
        d = self.surf.get(fid) if cls in CARRIAGEWAY_CLASSES + ("footway",) else None
        if d is None or not len(T):
            return [(None, P, T, N, None)]
        self._count(d, fid, P, T)
        return [(d, P, T, N, self._look_uv(d, P, self.surf_angle.get(fid, 0.0)))]

    def _ground_parts(self, fid, P, T, N):
        G = self.ground
        if self.overrides is not None and self.overrides["ground"]:
            # FELLS-7: triangles the outline of an override polygon crosses are cut along it, so the drawn edge follows
            # the polygon (whole triangles by centroid gave a stair-stepped edge)
            P, T, N = self._split_at_polygons(P, T, N)
        pk = getattr(self, "_pk", None) if G is not None else None
        if pk is not None and pk["regions"]:
            # FELLS-8: pockets split among walk surfaces are cut exactly along the split lines
            P, T, N = self._cut_along(P, T, N, "pocket", [g for g, *_ in pk["regions"]], "ground_pocket_cut")
        C = P[T]
        cen = C.mean(axis=1)
        groups = defaultdict(list)                        # (surface, pattern source feature, how) -> triangles
        ovr = np.full(len(C), -1, np.int64)               # FELLS-5: first override polygon holding the centroid
        if self.overrides is not None:
            for k in range(len(self.overrides["ground"]) - 1, -1, -1):
                ovr[_in_poly(self.overrides["ground"][k][0], cen[:, :2])] = k
        pid = np.full(len(C), -1, np.int64)
        reg = np.full(len(C), -1, np.int64)
        if pk is not None:                                # the pocket of each (piece of a) ground triangle
            _, t = _nearest_hit(pk["ground"], cen[:, :2], cen[:, 2], 0.05)
            pid[t >= 0] = pk["id"][t[t >= 0]]
            if pk["regions"]:
                import shapely
                for r, (g, p, _s, _src) in enumerate(pk["regions"]):
                    on = np.nonzero((pid == p) & (reg < 0))[0]
                    if len(on):
                        reg[on[shapely.contains_xy(g, cen[on, 0], cen[on, 1])]] = r
            self.report["ground_pockets"]["tris_without_pocket"] = \
                self.report["ground_pockets"].get("tris_without_pocket", 0) + int((pid < 0).sum())
        how_one = (f"continues the walk surface bordering its pocket (>= {POCKET_DOMINANT:.2f} of the walk border), "
                   f"within {NEAR_WALK_M:.0f} m")
        how_split = f"continues the nearest walk surface on the border of its pocket, within {NEAR_WALK_M:.0f} m"
        how_cty = f"country {self.country} default"
        for i in range(len(C)):
            if ovr[i] >= 0:
                d = self.overrides["ground"][ovr[i]][1]
                groups[((d[0], d[1]), f"override:{ovr[i]}", d[3])].append(i)
                continue
            dp = pk["dec"][pid[i]] if pid[i] >= 0 else None
            if G is None or dp is None:                   # no rule, not built-up, or no pocket (counted)
                groups[None].append(i)
            elif dp[0] == "country":
                groups[(tuple(dp[1]), dp[2], how_cty)].append(i)
            elif dp[0] == "walk":                         # one surface, the same as the default: the whole pocket
                groups[(tuple(dp[1]), dp[2], how_one)].append(i)
            elif reg[i] >= 0:                             # within reach of its walk border (exact cut)
                _g, _p, s, src = pk["regions"][reg[i]]
                groups[(tuple(s), src, how_one if dp[0] == "reach" else how_split)].append(i)
            else:                                         # beyond reach: the country default
                groups[(tuple(G["rule"]), dp[3], how_cty)].append(i)
        out = []
        for k in sorted(groups, key=lambda k: (k is not None, str(k))):
            sel = np.array(groups[k], np.int64)
            if k is None:
                out.append((None, P, T[sel], N, None))
                continue
            (kind, name), src, how = k
            if src.startswith("override:"):           # FELLS-5: the data file's decision, its own label
                d = self.overrides["ground"][int(src.split(":")[1])][1]
                Ts = T[np.array(groups[k], np.int64)]
                Pf = P[Ts].reshape(-1, 3)
                Nf = N[Ts].reshape(-1, 3) if N is not None else None
                Tf = np.arange(len(Pf)).reshape(-1, 3)
                self._count(d, fid, Pf, Tf)
                out.append((d, Pf, Tf, Nf, self._look_uv(d, Pf, self._override_angle(Pf))))
                continue
            d = (kind, name, "INFERRED",
                 f"unclassified ground in a built-up area (share >= {URBAN_MIN} in {URBAN_WIN_M:.0f} m): {how}")
            Ts = T[sel]
            Pf = P[Ts].reshape(-1, 3)                     # own vertices: the pattern direction may differ per triangle
            Nf = N[Ts].reshape(-1, 3) if N is not None else None
            Tf = np.arange(len(Pf)).reshape(-1, 3)
            self._count(d, fid, Pf, Tf)
            out.append((d, Pf, Tf, Nf, self._look_uv(d, Pf, self.surf_angle.get(src, 0.0) if src else 0.0)))
        return out

    def _split_at_polygons(self, P, T, N):
        """FELLS-7: (P, T, N) with every triangle the outline of an override ground polygon crosses replaced by the
        triangulated pieces it is cut into (pieces of each polygon, first polygon wins, and the rest). New corners lie
        on the original triangle's plane (z and normal interpolated), so the surface is unchanged; a cut edge on a
        shared triangle edge is the same point from both sides (no T-junction). Triangles the outline misses are kept
        as they are. Counted in report `ground_polygon_cut`."""
        import shapely
        if not len(T):
            return P, T, N
        if getattr(self, "_ovr_geo", None) is None:
            polys = []
            for poly, _ in self.overrides["ground"]:
                g = shapely.Polygon(np.asarray(poly, np.float64)[:, :2])
                polys.append(g if g.is_valid else shapely.make_valid(g))
            eff, seen = [], None
            for g in polys:                              # first polygon wins (as the centroid rule in _ground_parts)
                eff.append(g if seen is None else shapely.difference(g, seen))
                seen = g if seen is None else shapely.union(seen, g)
            self._ovr_geo = eff
        return self._cut_along(P, T, N, "override", self._ovr_geo, "ground_polygon_cut")

    def _cut_along(self, P, T, N, tag, eff, stat_key):
        """(P, T, N) with every triangle that the outline of a region in `eff` (disjoint plan polygons) crosses
        replaced by the triangulated pieces it is cut into: one piece set per region it meets, and the rest. A triangle
        that meets no region, or lies within the one region it meets, is kept as it is. New corners lie on the original
        triangle's plane (z and normal interpolated), so the surface is unchanged. FELLS-7 (override polygons) and
        FELLS-8 (split lines of mixed ground pockets). Counted in report `stat_key`."""
        import shapely
        if not len(T) or not len(eff):
            return P, T, N
        cache = self.__dict__.setdefault("_cut_cache", {})
        if tag not in cache:
            arr = np.empty(len(eff), dtype=object)
            arr[:] = list(eff)
            cache[tag] = (arr, shapely.STRtree(arr))
        arr, tree = cache[tag]
        C = P[T]
        tris = shapely.polygons(C[:, :, :2])
        ti, gi = tree.query(tris, predicate="intersects")
        n_hit = np.bincount(ti, minlength=len(T))
        n_in = np.bincount(ti, weights=shapely.within(tris[ti], arr[gi]).astype(np.float64), minlength=len(T))
        cross = np.nonzero((n_hit > 0) & ~((n_hit == 1) & (n_in > 0.5)))[0]
        if not len(cross):
            return P, T, N
        order = np.argsort(ti, kind="stable")
        ti, gi = ti[order], gi[order]
        lo, hi = np.searchsorted(ti, cross, "left"), np.searchsorted(ti, cross, "right")
        newP, newN, newT = [], [], []
        nP = len(P)
        for i, a0, a1 in zip(cross.tolist(), lo.tolist(), hi.tolist()):
            t3 = C[i]
            a, b, c = t3[:, :2]
            den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if abs(den) < 1e-12:                         # no plan area: keep it whole
                newT.append(T[i][None, :])
                continue
            cand = arr[gi[a0:a1]]
            pieces = [shapely.intersection(tris[i], g) for g in cand] + \
                [shapely.difference(tris[i], shapely.union_all(cand))]
            for pc in pieces:
                for part in shapely.get_parts(pc):
                    if part.geom_type != "Polygon" or part.area < 1e-10:
                        continue
                    for tri in shapely.get_parts(shapely.constrained_delaunay_triangles(part)):
                        if tri.area < 1e-10:
                            continue
                        xy = np.asarray(tri.exterior.coords)[:3]
                        if _orient(*xy) < 0:
                            xy = xy[::-1]
                        l1 = ((b[1] - c[1]) * (xy[:, 0] - c[0]) + (c[0] - b[0]) * (xy[:, 1] - c[1])) / den
                        l2 = ((c[1] - a[1]) * (xy[:, 0] - c[0]) + (a[0] - c[0]) * (xy[:, 1] - c[1])) / den
                        w = np.column_stack([l1, l2, 1.0 - l1 - l2])
                        newP.append(np.column_stack([xy, w @ t3[:, 2]]))
                        if N is not None:
                            nn = w @ N[T[i]]
                            newN.append(nn / np.maximum(np.linalg.norm(nn, axis=1), 1e-12)[:, None])
                        newT.append((nP + 3 * (len(newP) - 1) + np.arange(3))[None, :])
        keep = np.ones(len(T), bool)
        keep[cross] = False
        st = self.report.setdefault(stat_key, {"triangles_cut": 0, "pieces": 0})
        st["triangles_cut"] += int(len(cross))
        st["pieces"] += int(len(newP))
        P2 = np.concatenate([P] + newP) if newP else P
        N2 = (np.concatenate([N] + newN) if newN else N) if N is not None else None
        T2 = np.concatenate([T[keep]] + newT) if newT else T[keep]
        return P2, T2.astype(T.dtype), N2

    def _override_angle(self, P):
        """Pattern direction of override ground: the nearest road/walk feature's direction (as the country rule) where
        the ground raster exists, else world axes."""
        G = self.ground
        if G is None or not len(P):
            return 0.0
        c = P.reshape(-1, 3, 3).mean(axis=(0, 1))[:2]
        ij = np.clip(np.floor((c - G["o"]) / GRID_M).astype(np.int64), 0, G["n"] - 1)
        a = G["any"][ij[0], ij[1]]
        return self.surf_angle.get(G["fids"][a], 0.0) if a >= 0 else 0.0

    def _look_uv(self, d, P, th):
        if d[0] != "look":
            return None
        per = self._period(d[1])
        c, s = math.cos(th), math.sin(th)
        return np.stack([(P[:, 0] * c + P[:, 1] * s) / per, (-P[:, 0] * s + P[:, 1] * c) / per], axis=1)

    def _count(self, d, fid, P, T):
        C = P[T]
        st = self.surf_stats[(d[1], d[2], d[3])]
        st["features"].add(fid)
        st["tris"] += len(T)
        st["area_m2"] += float(0.5 * np.abs(np.cross(C[:, 1] - C[:, 0], C[:, 2] - C[:, 0])[:, 2]).sum())

    def _period(self, look):
        k = getattr(self, "look_scale", {}).get(look)
        return LOOK_PERIOD[look] if k is None else LOOK_PERIOD[look] * k

    def look_material(self, look):
        if look == "kerb_step":                          # FELLS-7: curb wall faces + base shadow, one atlas per style
            ks = self.style["kerb"]
            name = f"o3e_v_road_kerb_step_{self.style_name}"
            self.mats.setdefault(name, {"kind": "kerb_step", "kerb": {**ks, "stone": ks["kind"]},
                                        "u_m": float(sum(ks["stones_m"]))})
            return name
        name = f"o3e_v_road_surface_{look}"
        self.mats.setdefault(name, {"kind": look, "u_m": self._period(look)})
        return name

    # ---- released curb walls (FELLS-7) --------------------------------------------------------------------------------
    def wall_parts(self, fid, cls, P, T, N):
        """Non-up triangles T of one released feature -> [(decision or None, P, T, N, UV or None)]. Vertical triangles
        of a released curb wall (class `kerb`) are drawn with the stepped-kerb material: u = arc length along the kerb
        line the wall stands on (the top band's u, so the stone joints line up), else along the wall itself; v = height
        over the wall (0 at its base, 1 at its top). A swap of the released triangles: collision never changes."""
        if cls != "kerb" or self.kerb_wall_z is None or not len(T):
            return [(None, P, T, N, None)]
        C = P[T]
        n = np.cross(C[:, 1] - C[:, 0], C[:, 2] - C[:, 0])
        vert = np.abs(n[:, 2]) < 0.1 * np.maximum(np.linalg.norm(n, axis=1), 1e-18)
        out = []
        if (~vert).any():
            out.append((None, P, T[~vert], N, None))
        if not vert.any():
            return out
        Tv = T[vert]
        Cv = P[Tv]
        V = Cv.reshape(-1, 3)
        key = np.round(V[:, :2] * 1000.0).astype(np.int64)
        lohi = np.array([self.kerb_wall_z.get((int(a), int(b)), (z, z)) for (a, b), z in zip(key, V[:, 2])])
        h = lohi[:, 1] - lohi[:, 0]
        vn = np.where(h > 1e-3, np.clip((V[:, 2] - lohi[:, 0]) / np.maximum(h, 1e-9), 0.0, 1.0), 0.0)
        Lk = float(sum(self.style["kerb"]["stones_m"]))
        u = self._wall_u(Cv) / Lk
        q = KERB_FACE["rows"]
        v0, v1 = ATLAS_STEP["face"]
        v = v0 + (v1 - v0) * (0.5 / q + (1.0 - 1.0 / q) * vn)        # half a texel inside the face rows
        Nf = N[Tv].reshape(-1, 3) if N is not None else None
        d = ("look", "kerb_step", "INVENTED look on a released curb wall",
             "released class kerb (vertical); collision unchanged")
        out.append((d, V, np.arange(len(V)).reshape(-1, 3), Nf, np.column_stack([u, v])))
        self._wall_stats["tris"] += int(len(Tv))
        return out

    def _wall_u(self, Cv):
        """Per corner of vertical wall triangles Cv (m,3,3): metres along. A triangle whose three corners lie within
        WALL_UV_SNAP_M of ONE kerb chain, with an arc-length span that matches its own length, takes the chain's arc
        length (as the kerb top band); any other triangle is measured along its own base direction."""
        import shapely
        m = len(Cv)
        xy = Cv[:, :, :2].reshape(-1, 2)
        lines = [(k, X) for k, (_, X, _, _, _) in enumerate(self._chain_lines()) if X is not None]
        cid = np.full(len(xy), -1, np.int64)
        s = np.zeros(len(xy))
        if lines:
            geoms = np.empty(len(lines), dtype=object)       # chains of different vertex counts
            geoms[:] = [shapely.LineString(X[:, :2]) for _, X in lines]
            tree = shapely.STRtree(geoms)
            pts = shapely.points(xy)
            hit = tree.query_nearest(pts, max_distance=WALL_UV_SNAP_M, all_matches=False)
            cid[hit[0]] = hit[1]
            s[hit[0]] = shapely.line_locate_point(geoms[hit[1]], pts[hit[0]])
        cid, s = cid.reshape(m, 3), s.reshape(m, 3)
        # own length: the largest plan distance between two corners
        d = np.stack([np.hypot(*(Cv[:, i, :2] - Cv[:, j, :2]).T) for i, j in ((0, 1), (1, 2), (2, 0))], axis=1)
        ext = d.max(axis=1)
        span = s.max(axis=1) - s.min(axis=1)
        ok = (cid[:, 0] >= 0) & (cid[:, 0] == cid[:, 1]) & (cid[:, 1] == cid[:, 2]) \
            & (np.abs(span - ext) <= 0.02 + 0.05 * ext)
        k = np.argmax(d, axis=1)                         # direction of the longest plan edge
        a = Cv[np.arange(m), k, :2]
        b = Cv[np.arange(m), (k + 1) % 3, :2]
        t = (b - a) / np.maximum(np.hypot(*(b - a).T), 1e-12)[:, None]
        t = np.where((t[:, :1] < 0) | ((t[:, :1] == 0) & (t[:, 1:] < 0)), -t, t)   # one sense per direction
        own = (Cv[:, :, :2] * t[:, None, :]).sum(axis=2)
        self._wall_stats["tris_u_from_kerb_line"] += int(ok.sum())
        self._wall_stats["tris_u_along_wall"] += int((~ok).sum())
        return np.where(ok[:, None], s, own).ravel()

    def walls_report(self):
        if self._wall_stats:
            self.report["kerb_walls"] = dict(sorted(self._wall_stats.items()),
                                             material=f"o3e_v_road_kerb_step_{self.style_name}",
                                             label="released curb walls (class kerb), drawn with the stepped-kerb "
                                                   "look: face shading, base grime and arris INVENTED; heights and "
                                                   "positions as released (collision unchanged)")

    def surfaces_report(self):
        """Into self.report["surfaces"] (only when a decision was applied: an untouched release reports nothing)."""
        if not self.surf_stats:
            return
        rows = [{"surface": k[0], "label": k[1], "rule": k[2], "features": len(v["features"]), "tris": v["tris"],
                 "area_m2": round(v["area_m2"], 1)} for k, v in sorted(self.surf_stats.items())]
        self.report["surfaces"] = {
            "country": self.country, "country_from": self.country_how, "decisions": rows,
            "labels": {"surface_tag": "OBSERVED (OSM surface on the released feature)",
                       "untagged_walk_and_ground": "INFERRED (country default; built-up share; the walk surface "
                                                   "bordering the ground pocket)",
                       "pattern_sizes_colours": "ESTIMATE / INVENTED", "collision": "unchanged (visual only)"},
            "constants": {"urban_window_m": URBAN_WIN_M, "urban_min_share": URBAN_MIN,
                          "pocket_dominant_share": round(POCKET_DOMINANT, 4), "near_walk_m": NEAR_WALK_M,
                          "grid_m": GRID_M}}

    # ---- markings ---------------------------------------------------------------------------------------------------
    def symbols(self, lift):
        """[(colour class, P (n,3), T (k,3))] for every released closed symbol (lane arrows), lifted like lines."""
        out, dist, raised = [], [], 0
        for mid, colour, poly in self.rel.marking_symbols():
            T = triangulate(poly)
            P = np.asarray(poly, np.float64) + np.array([0.0, 0.0, lift])
            # the outline is draped at its vertices only: keep the interior `lift` above the released carriageway
            C = P[T]
            S = np.concatenate([C.mean(axis=1), (C + np.roll(C, -1, axis=1)).reshape(-1, 3) / 2.0])
            z, _ = _nearest_hit(self.g_car, S[:, :2], S[:, 2] - lift, 0.3)
            deficit = np.nanmax(np.concatenate([[0.0], z + lift - S[:, 2]]))
            if deficit > 0:
                P = P + np.array([0.0, 0.0, deficit])
                raised += 1
            dist.append(float(np.hypot(*(self.lane[:, :2] - P[:, :2].mean(axis=0)).T).min()) if len(self.lane) else 0.0)
            out.append((colour, P, T))
        self.report["symbols"] = {"drawn": len(out), "raised_to_clear_surface": raised,
                                  "nearest_to_route_lane_m": round(min(dist), 1) if dist else None,
                                  "label": "released marking symbols (markings.json geometry_kind symbol)"}
        return out

    # ---- materials --------------------------------------------------------------------------------------------------
    def material_info(self, name):
        r = self.mats[name]
        rough = 1.0 if (self.daylight or r["kind"] != "grime") else self._road_roughness(r["set"])   # atlas: baked
        return {"colour": [0.3, 0.3, 0.3], "roughness": rough, "metallic": 0.0, "set": None, "wanted_set": None,
                "repeat": (1.0, 1.0), "o3e_id": "procedural.road", "emissive": False, "double_sided": False,
                "road": True}

    def _road_roughness(self, set_name):
        o3e = {"asphalt": "o3e.mat.asphalt", "asphalt_red": "o3e.mat.asphalt_red", "concrete": "o3e.mat.concrete"}
        d = self.rel.material_defs.get(o3e.get(set_name, ""))
        return d["pbr"]["roughness_permille"] / 1000.0 if d else 0.9

    def write_maps(self, name, out_dir, pkg_dir) -> dict:
        r = self.mats[name]
        out_dir.mkdir(parents=True, exist_ok=True)
        if r["kind"] == "edge":
            g = r.get("gutter")
            if g is not None and g.get("set") in getattr(self, "colours", {}):      # FELLS-5: measured road colour
                r = dict(r, gutter=dict(g, tint=list(self.colours[g["set"]])))
            maps = edge_maps(self.tex, r, name, self.daylight, self._road_roughness)
        elif r["kind"] == "kerb_step":                   # FELLS-7
            maps = kerb_step_maps(self.tex, r["kerb"], name)
        elif r["kind"] in VARIED_SCALE and r["kind"] in getattr(self, "colours", {}):     # FELLS-5
            maps = varied_maps(self.tex, name, r["kind"], self.colours[r["kind"]])
        elif r["kind"] == "sett":
            maps = sett_maps(name)
        elif r["kind"] == "brick":
            maps = brick_maps(self.tex, name)
        elif r["kind"] == "sidewalk":
            maps = sidewalk_maps(self.tex, name)
        elif r["kind"] == "boards":
            maps = boards_maps(name)
        elif r["kind"] == "kerb":
            maps = kerb_maps(self.tex, r, name)
        elif r["kind"] == "pan":
            maps = pan_maps(self.tex, r, name)
        else:
            maps = grime_maps(self.tex, r, name, self.daylight)
        out, info = {}, {}
        for field in sorted(k for k in maps if not k.startswith("_")):
            arr, mode, suffix = maps[field]
            fn = f"{name}{suffix}"
            _save(arr, out_dir / fn, mode)
            out[field] = f"{pkg_dir}/{fn}"
            info[field] = hashlib.sha256((out_dir / fn).read_bytes()).hexdigest()[:16]
        self.report.setdefault("textures", {})[name] = {"source": maps["_source"], "sha256": info,
                                                       "px": list(maps["baseColorMap"][0].shape[1::-1])}
        return out


def _in_poly(poly, xy):
    """Even-odd point-in-polygon, poly (m,2), xy (n,2) -> bool (n,)."""
    x, y = xy[:, 0], xy[:, 1]
    inside = np.zeros(len(xy), bool)
    q = np.asarray(poly, np.float64)
    for i in range(len(q)):
        (x1, y1), (x2, y2) = q[i], q[(i + 1) % len(q)]
        c = (y1 > y) != (y2 > y)
        with np.errstate(divide="ignore", invalid="ignore"):
            xc = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
        inside ^= c & (x < xc)
    return inside


# ---- textures (arrays are built with row 0 = v 0 and flipped on save: Collada v is up, image row 0 is v = 1) --------
def _seed(*parts) -> int:
    return zlib.crc32(("o3e-road:" + ":".join(parts)).encode())


def _lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _srgb(c):
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def _load(tex, set_name, kind, px, mode):
    """The set's map resized to px x px (one repeat), float [0,1], or None if the set or the map is absent."""
    from PIL import Image
    s = tex.get(set_name) if tex is not None else None
    if not s or kind not in s["files"]:
        return None
    im = Image.open(s["files"][kind]).convert(mode)
    if im.size != (px, px):
        im = im.resize((px, px), Image.LANCZOS)
    return np.asarray(im, np.float64) / 255.0


def _noise(shape, seed, scale_px=1):
    rng = np.random.default_rng(seed)
    a = rng.random((max(1, shape[0] // scale_px + 1), max(1, shape[1] // scale_px + 1)))
    if scale_px > 1:
        a = np.kron(a, np.ones((scale_px, scale_px)))
    return a[:shape[0], :shape[1]]


def _periodic_u(nu, nv, seed, k_max=4, modes=6):
    """Low-frequency field periodic along u (seamless repeat), in [-1, 1]."""
    rng = np.random.default_rng(seed)
    u = np.arange(nu) / nu * 2 * np.pi
    v = np.arange(nv) / max(nv, 1)
    U, V = np.meshgrid(u, v)
    f = np.zeros((nv, nu))
    for _ in range(modes):
        k = int(rng.integers(1, k_max + 1))
        f += np.cos(k * U + rng.uniform(0, 2 * np.pi)) * (1 + 0.5 * np.cos(2 * np.pi * V * rng.uniform(0, 2)))
    return f / max(np.abs(f).max(), 1e-9)


def _to_albedo(rgb, target, desat):
    lin = _lin(rgb)
    lum = lin @ np.array([0.2126, 0.7152, 0.0722])
    grey = lum[..., None] * np.ones(3)
    lin = lin * (1 - desat) + grey * desat
    return lin * (target / max(float(lum.mean()), 1e-6))


def _normal_from(tex, set_name, ny, nx, src_px, rows_from=None):
    """Tangent-space normal map in the package convention (as level.write_textures: green flipped for OpenGL
    sources), tiled from the set; flat if absent."""
    n = _load(tex, set_name, "normal", src_px, "RGB")
    if n is None:
        out = np.zeros((ny, nx, 3))
        out[..., 0] = out[..., 1] = 0.5
        out[..., 2] = 1.0
        return out
    if "OpenGL" in getattr(tex, "normal_convention", ""):
        n = n.copy()
        n[..., 1] = 1.0 - n[..., 1]
    return n


def _sample(src, ys, xs):
    return src[np.mod(ys, src.shape[0])[:, None], np.mod(xs, src.shape[1])[None, :]]


def kerb_maps(tex, r, name):
    stones = list(r["stones_m"])
    L = float(sum(stones))
    nx = _pow2(L * PX_PER_M, 2048)
    ny = 64
    ppm_u, ppm_v = nx / L, ny / r["top_w"]
    src_px = PX_PER_M                                   # the kerb_stone set read as 1 m per repeat (ESTIMATE)
    col = _load(tex, "kerb_stone", "color", src_px, "RGB")
    rough = _load(tex, "kerb_stone", "roughness", src_px, "L")
    source = "CC0 kerb_stone set (manifest sha256 checked)" if col is not None else "procedural (kerb_stone absent)"
    if col is None:
        g = 0.55 + 0.15 * _noise((src_px, src_px), _seed(name, "c"), 2)
        col = np.repeat(g[..., None], 3, axis=2)
    if rough is None:
        rough = 0.8 + 0.1 * _noise((src_px, src_px), _seed(name, "r"), 2)
    nrm = _normal_from(tex, "kerb_stone", ny, nx, src_px)
    um = (np.arange(nx) + 0.5) / ppm_u                  # metres along
    vm = (np.arange(ny) + 0.5) / ppm_v                  # metres across (0 = road side)
    edges = np.concatenate([[0.0], np.cumsum(stones)])
    stone = np.clip(np.searchsorted(edges, um, side="right") - 1, 0, len(stones) - 1)
    rng = np.random.default_rng(_seed(name, "stones"))
    offs = rng.integers(0, src_px, size=(len(stones), 2))
    tint = 1.0 + rng.uniform(-0.05, 0.05, size=len(stones))
    ys = (vm * src_px).astype(np.int64)
    C = np.zeros((ny, nx, 3))
    R = np.zeros((ny, nx))
    N = np.zeros((ny, nx, 3))
    for k in range(len(stones)):
        cols = np.nonzero(stone == k)[0]
        xs = (um[cols] * src_px).astype(np.int64) + offs[k, 0]
        C[:, cols] = _sample(col, ys + offs[k, 1], xs) * tint[k]
        R[:, cols] = _sample(rough, ys + offs[k, 1], xs)
        N[:, cols] = _sample(nrm, ys + offs[k, 1], xs) if nrm.shape[:2] == (src_px, src_px) else nrm[:, cols]
    lin = _to_albedo(np.clip(C, 0, 1), r["albedo"], 0.6)
    if r["stone"] == "granite":                          # salt-and-pepper speckle (INVENTED), 2-4 mm grains
        sp = _noise((ny, nx), _seed(name, "speckle"), 1)
        lin = lin * np.where(sp < 0.14, 0.35, np.where(sp > 0.92, 1.6, 1.0))[..., None]
    if r.get("rgb") is not None:                         # FELLS-5: measured kerb stone colour (mean matched)
        lin = _match_mean(lin, r["rgb"])
    # joints: 5 mm gap, 1 cm shoulder; road-side arris 1.5 cm darker; grime towards the road
    dj = np.min(np.abs(um[:, None] - edges[None, :]), axis=1)
    jf = np.where(dj < 0.0025, 0.45, np.where(dj < 0.0125, 0.85 + 0.15 * (dj - 0.0025) / 0.01, 1.0))
    arris = KERB_ARRIS_LIGHT if r.get("arris") == "light" else 0.8     # FELLS-7: light arris on a real step
    vf = np.where(vm < 0.015, arris, 1.0) * (1.0 - 0.12 * np.clip(1.0 - vm / r["top_w"], 0, 1) ** 3)
    grime = 1.0 - 0.05 * _periodic_u(nx, ny, _seed(name, "grime"))
    lin = lin * jf[None, :, None] * vf[:, None, None] * grime[..., None]
    target = ROUGH_TARGET[r["stone"]]
    R = np.clip(target + (R - R.mean()) + np.where(dj < 0.0025, 0.08, 0.0)[None, :], 0.55, 1.0)
    # joint grooves in the normal map: slope across u only (red channel), so the v orientation cannot invert them
    gx = np.zeros(nx)
    gx[(dj >= 0.0025) & (dj < 0.0125)] = 0.25
    side = np.sign(um - edges[np.argmin(np.abs(um[:, None] - edges[None, :]), axis=1)])
    N = N.copy()
    N[..., 0] = np.clip(N[..., 0] - side[None, :] * gx[None, :], 0, 1)
    return _pack(lin, R, N, None, source)


def grime_maps(tex, r, name, daylight):
    """Gutter band of the carriageway's own set: same grain and texel density, darker and silted towards the kerb,
    exactly the set's colour at the inner edge (v = 1)."""
    from . import look as LK
    set_name = r["set"]
    s = tex.get(set_name) if tex is not None else None
    u_m = r["u_m"]
    nx = _pow2(u_m * PX_PER_M, 1024)
    ny = _pow2(r["w"] * PX_PER_M, 256)
    col = _load(tex, set_name, "color", nx, "RGB")
    source = f"CC0 {set_name} set (manifest sha256 checked)" if col is not None else f"procedural ({set_name} absent)"
    if col is None:
        g = 0.35 + 0.1 * _noise((nx, nx), _seed(name, "c"), 1)
        col = np.repeat(g[..., None], 3, axis=2)
    C = col[:ny]
    rough = _load(tex, set_name, "roughness", nx, "L")
    R = rough[:ny] if rough is not None else np.full((ny, nx), 0.9)
    if daylight and set_name in LK.GROUND:
        R = LK.GROUND[set_name][0] + (R - (rough.mean() if rough is not None else 0.9))
    nrm = _normal_from(tex, set_name, ny, nx, nx)
    N = nrm[:ny] if nrm.shape[0] >= ny and nrm.shape[1] == nx else nrm
    t = 1.0 - (np.arange(ny) + 0.5) / ny               # 1 at the kerb (v = 0), 0 at the inner edge
    prof = np.clip(t / 0.75, 0, 1) ** 1.5              # the last quarter towards the road is exactly the set
    blot = 0.5 + 0.5 * _periodic_u(nx, ny, _seed(name, "blot"))
    dark = 1.0 - (0.30 + 0.12 * blot) * prof[:, None]
    silt = np.array([0.42, 0.38, 0.31])
    w = (0.35 * prof[:, None] * blot)[..., None]
    lin = _lin(C) * dark[..., None]
    if r.get("tint") is not None:                       # FELLS-5: the set as tinted in the package (same factor)
        lin = lin * (np.asarray(r["tint"], np.float64) / np.maximum(_lin(C).reshape(-1, 3).mean(axis=0), 1e-6))
    lin = lin * (1 - w) + _lin(silt) * lin.mean(axis=2, keepdims=True) / _lin(silt).mean() * w
    R = np.clip(R - 0.08 * prof[:, None], LK.ROUGH_MIN if daylight else 0.0, 1.0)
    ao = None
    if daylight and set_name in LK.GROUND and not (s and "ao" in s["files"]):
        lum = _srgb(lin).mean(axis=2)
        from PIL import Image, ImageFilter
        l8 = Image.fromarray(np.clip(lum * 255, 0, 255).astype(np.uint8), "L")
        lb = np.asarray(l8.filter(ImageFilter.GaussianBlur(3)), np.float64) / 255.0
        ao = np.clip(1.0 - 2.5 * np.clip(lb - lum, 0, None), LK.AO_MIN, 1.0)
    elif s and "ao" in s["files"]:
        a = _load(tex, set_name, "ao", nx, "L")
        ao = a[:ny] if a is not None else None
    return _pack(lin, R, N, ao, source)


def pan_maps(tex, r, name):
    """Concrete gutter pan (cast, tooled joints every joint_m)."""
    nx = _pow2(r["joint_m"] * PX_PER_M, 1024)
    ny = _pow2(r["w"] * PX_PER_M, 256)
    src_px = PX_PER_M * 2                              # the concrete set read as 2 m per repeat (ESTIMATE)
    col = _load(tex, "concrete", "color", src_px, "RGB")
    source = "CC0 concrete set (manifest sha256 checked)" if col is not None else "procedural (concrete absent)"
    if col is None:
        g = 0.6 + 0.1 * _noise((src_px, src_px), _seed(name, "c"), 2)
        col = np.repeat(g[..., None], 3, axis=2)
    rough = _load(tex, "concrete", "roughness", src_px, "L")
    um = (np.arange(nx) + 0.5) / nx * r["joint_m"]
    vm = (np.arange(ny) + 0.5) / ny * r["w"]
    xs = (um * PX_PER_M).astype(np.int64)             # src_px covers 2 m: PX_PER_M px per metre
    ys = (vm * PX_PER_M).astype(np.int64)
    C = _sample(col, ys, xs)
    R = _sample(rough, ys, xs) if rough is not None else np.full((ny, nx), 0.86)
    lin = _to_albedo(C, r["albedo"], 0.7)
    dj = np.minimum(um, r["joint_m"] - um)
    lin = lin * np.where(dj < 0.003, 0.5, 1.0)[None, :, None]
    t = np.clip(1.0 - vm / r["w"], 0, 1)
    lin = lin * (1.0 - 0.25 * t[:, None] ** 2 * (0.6 + 0.4 * _periodic_u(nx, ny, _seed(name, "g"))))[..., None]
    R = np.clip(ROUGH_TARGET["pan"] + (R - R.mean()), 0.55, 1.0)
    nrm = _normal_from(tex, "concrete", ny, nx, src_px)
    N = _sample(nrm, ys, xs) if nrm.shape[:2] == (src_px, src_px) else nrm
    return _pack(lin, R, N, None, source)


def edge_maps(tex, r, name, daylight, road_roughness):
    """Kerb + gutter atlas (ATLAS_V): one material per style and carriageway set halves the draw calls of the edge."""
    from PIL import Image
    k = kerb_maps(tex, r["kerb"], name + "_k")
    g = None
    if r["gutter"] is not None:
        gr = r["gutter"]
        g = pan_maps(tex, gr, name + "_g") if gr["kind"] == "pan" else grime_maps(tex, gr, name + "_g", daylight)
    W = k["baseColorMap"][0].shape[1]
    q = max(k["baseColorMap"][0].shape[0], g["baseColorMap"][0].shape[0] if g else 0)
    reps = r["gutter"].get("repeats", int(round(r["u_m"] / r["gutter"]["u_m"]))) if g else 1

    def fit(a, mode, rows, tile=1):
        if tile > 1:
            a = np.concatenate([a] * tile, axis=1)
        im = Image.fromarray(np.ascontiguousarray(a), mode)
        return np.asarray(im.resize((W, rows), Image.LANCZOS) if im.size != (W, rows) else im)

    def stack(field, mode, fill):
        kk = fit(k[field][0], mode, q) if field in k else np.full((q, W) + (() if mode == "L" else (3,)), fill,
                                                                 np.uint8)
        if g is not None and field in g:
            gg = fit(g[field][0], mode, q, reps)
        elif g is not None:
            gg = np.full_like(kk, fill)
        else:
            gg = kk[:1].repeat(q, axis=0)             # no gutter: the kerb's outer edge colour
        if field == "roughnessMap" and g is not None and r["gutter"]["kind"] == "grime" and not daylight:
            gg = np.clip(gg * road_roughness(r["gutter"]["set"]) + 0.5, 0, 255).astype(np.uint8)
        # image rows top -> bottom = v 1 -> 0 (packed arrays are already flipped: row 0 = the band's v = 1)
        return (np.concatenate([gg[:1].repeat(q, axis=0), gg, kk[:1].repeat(q, axis=0), kk]), mode, "")

    out = {"baseColorMap": stack("baseColorMap", "RGB", 128)[:2] + ("_b.color.png",),
           "roughnessMap": stack("roughnessMap", "L", 230)[:2] + ("_r.data.png",),
           "normalMap": stack("normalMap", "RGB", 128)[:2] + ("_nm.normal.png",),
           "_source": k["_source"] + ("; " + g["_source"] if g else "")}
    if g is not None and "ambientOcclusionMap" in g:
        out["ambientOcclusionMap"] = stack("ambientOcclusionMap", "L", 255)[:2] + ("_ao.data.png",)
    if out["normalMap"][0].ndim == 3:
        nm = out["normalMap"][0].copy()
        if "normalMap" not in k:
            nm[: 2 * q, :, 2] = 255
        out["normalMap"] = (nm,) + out["normalMap"][1:]
    return out


def kerb_step_maps(tex, r, name):
    """FELLS-7 stepped-kerb atlas (ATLAS_STEP): rows v 0-0.25 the vertical face of a curb stone (v 0 = foot, 1 = top),
    v 0.5-0.75 the dark strip on the carriageway at its foot (v 0.5 = at the wall). The face uses the kerb stone of the
    top band (same set, stones, joints and measured colour), shaded darker (a vertical face sees half the sky), grimier
    towards the foot, with a light worn arris at the top: the step must read from the driver's seat. All INVENTED."""
    stones = list(r["stones_m"])
    L = float(sum(stones))
    nx = _pow2(L * PX_PER_M, 2048)
    q = KERB_FACE["rows"]
    src_px = PX_PER_M
    col = _load(tex, "kerb_stone", "color", src_px, "RGB")
    rough = _load(tex, "kerb_stone", "roughness", src_px, "L")
    source = "CC0 kerb_stone set (manifest sha256 checked)" if col is not None else "procedural (kerb_stone absent)"
    if col is None:
        g = 0.55 + 0.15 * _noise((src_px, src_px), _seed(name, "c"), 2)
        col = np.repeat(g[..., None], 3, axis=2)
    if rough is None:
        rough = 0.8 + 0.1 * _noise((src_px, src_px), _seed(name, "r"), 2)
    nrm = _normal_from(tex, "kerb_stone", q, nx, src_px)
    um = (np.arange(nx) + 0.5) / nx * L                 # metres along
    hn = (np.arange(q) + 0.5) / q                       # 0 at the foot, 1 at the top
    edges = np.concatenate([[0.0], np.cumsum(stones)])
    stone = np.clip(np.searchsorted(edges, um, side="right") - 1, 0, len(stones) - 1)
    rng = np.random.default_rng(_seed(name, "stones"))
    offs = rng.integers(0, src_px, size=(len(stones), 2))
    tint = 1.0 + rng.uniform(-0.05, 0.05, size=len(stones))
    ys = (hn * KERB_FACE["ref_h_m"] * src_px).astype(np.int64)
    C = np.zeros((q, nx, 3))
    R = np.zeros((q, nx))
    N = np.zeros((q, nx, 3))
    for k in range(len(stones)):
        cols = np.nonzero(stone == k)[0]
        xs = (um[cols] * src_px).astype(np.int64) + offs[k, 0]
        C[:, cols] = _sample(col, ys + offs[k, 1], xs) * tint[k]
        R[:, cols] = _sample(rough, ys + offs[k, 1], xs)
        N[:, cols] = _sample(nrm, ys + offs[k, 1], xs) if nrm.shape[:2] == (src_px, src_px) else nrm[:, cols]
    lin = _to_albedo(np.clip(C, 0, 1), r["albedo"], 0.6)
    if r["stone"] == "granite":
        sp = _noise((q, nx), _seed(name, "speckle"), 1)
        lin = lin * np.where(sp < 0.14, 0.35, np.where(sp > 0.92, 1.6, 1.0))[..., None]
    if r.get("rgb") is not None:
        lin = _match_mean(lin, r["rgb"])
    f = KERB_FACE
    prof = f["shade"] * (f["base_dark"] + (1.0 - f["base_dark"]) * np.clip(hn / f["base_frac"], 0, 1) ** 0.7)
    prof = np.where(hn > 1.0 - f["top_frac"], f["top_light"], prof)
    dj = np.min(np.abs(um[:, None] - edges[None, :]), axis=1)
    jf = np.where(dj < 0.0025, 0.45, np.where(dj < 0.0125, 0.85 + 0.15 * (dj - 0.0025) / 0.01, 1.0))
    face = np.clip(lin * prof[:, None, None] * jf[None, :, None], 0, 1)
    Rf = np.clip(ROUGH_TARGET[r["stone"]] + (R - R.mean()) + 0.06 * (1.0 - hn)[:, None]
                 + np.where(dj < 0.0025, 0.08, 0.0)[None, :], 0.55, 1.0)
    # the strip at the foot: silt and contact shadow, darkest against the wall (v 0), noisy, fully opaque
    t = (np.arange(q) + 0.5) / q                        # 0 at the wall, 1 at the strip's road edge
    silt = _lin(np.array([0.42, 0.38, 0.31]))
    lum = (0.025 + 0.035 * t ** 0.8)[:, None] * (1.0 + 0.25 * (_noise((q, nx), _seed(name, "silt"), 2) - 0.5))
    shadow = silt[None, None, :] / float(silt @ np.array([0.2126, 0.7152, 0.0722])) * lum[..., None]
    Rs = np.full((q, nx), 0.95)
    flat = np.zeros((q, nx, 3))
    flat[..., 0] = flat[..., 1] = 0.5
    flat[..., 2] = 1.0
    fp = _pack(face, Rf, N, None, source)
    sp_ = _pack(shadow, Rs, flat, None, "")

    def stack(field):                                   # image rows top -> bottom = v 1 -> 0 (as edge_maps)
        kk, gg = fp[field][0], sp_[field][0]
        return np.concatenate([gg[:1].repeat(q, axis=0), gg, kk[:1].repeat(q, axis=0), kk])

    return {"baseColorMap": (stack("baseColorMap"), "RGB", "_b.color.png"),
            "roughnessMap": (stack("roughnessMap"), "L", "_r.data.png"),
            "normalMap": (stack("normalMap"), "RGB", "_nm.normal.png"),
            "_source": source + "; face shading, foot grime, arris and foot strip procedural (INVENTED)"}


def sett_maps(name):
    """Granite setts (Belgian block), procedural: courses across the road (u along the road), blocks of mixed length,
    dark sanded joints, rounded worn tops, speckled grain. All sizes ESTIMATES, look INVENTED."""
    n = 1024
    per = SETT["period_m"]
    ppm = n / per
    rng = np.random.default_rng(_seed(name, "sett"))
    um = (np.arange(n) + 0.5) / ppm                     # along the road
    vm = (np.arange(n) + 0.5) / ppm                     # across the road
    cw = per / SETT["courses"]
    ci = np.minimum((um / cw).astype(np.int64), SETT["courses"] - 1)
    du = np.minimum(um - ci * cw, (ci + 1) * cw - um)  # distance to the course joint
    block = np.zeros((n, n), np.int64)                  # [v, u]
    dv = np.zeros((n, n))
    for c in range(SETT["courses"]):
        L = rng.uniform(*SETT["block_m"], size=12)
        L = L[: max(1, int(np.searchsorted(np.cumsum(L), per)))]
        L = L * per / L.sum()
        edges = np.concatenate([[0.0], np.cumsum(L)])
        off = rng.uniform(0, per)
        vv = np.mod(vm - off, per)
        b = np.clip(np.searchsorted(edges, vv, side="right") - 1, 0, len(L) - 1)
        d = np.minimum(vv - edges[b], edges[b + 1] - vv)
        cols = np.nonzero(ci == c)[0]
        block[:, cols] = (c * 100 + b)[:, None]
        dv[:, cols] = d[:, None]
    dist = np.minimum(dv, du[None, :])                  # to the nearest joint
    jh = SETT["joint_m"] / 2
    h = np.clip((dist - jh) / 0.025, 0, 1) ** 0.5      # rounded top, 0 in the joint
    tint = 1.0 + rng.uniform(-0.12, 0.12, size=block.max() + 1)
    warm = rng.uniform(-0.04, 0.04, size=block.max() + 1)
    sp = _noise((n, n), _seed(name, "speckle"), 1)
    grain = 1.0 + 0.25 * (_noise((n, n), _seed(name, "grain"), 2) - 0.5)
    base = SETT["albedo"] * tint[block] * grain * np.where(sp < 0.12, 0.4, np.where(sp > 0.93, 1.7, 1.0))
    lin = np.stack([base * (1 + warm[block]), base, base * (1 - warm[block])], axis=2)
    joint = (dist < jh)[..., None]
    lin = np.where(joint, np.array([0.036, 0.033, 0.028]), lin * (0.75 + 0.25 * h)[..., None])
    R = np.where(dist < jh, 0.95, 0.80 - 0.12 * h * (0.5 + 0.5 * _periodic_u(n, n, _seed(name, "wear"))))
    gy, gx = np.gradient(h * 0.012 * ppm)               # height in metres per pixel x ppm -> slope
    N = np.stack([-gx, -gy, np.ones_like(h)], axis=2)
    N /= np.linalg.norm(N, axis=2, keepdims=True)
    N = N * 0.5 + 0.5
    N[..., 1] = 1.0 - N[..., 1]                         # OpenGL -> package convention (as level.write_textures)
    ao = 0.55 + 0.45 * h
    return _pack(lin, R, N, ao, "procedural granite setts (INVENTED pattern, ESTIMATE sizes)")


def brick_maps(tex, name):
    """Clay brick pavers from the CC0 paving_brick_red set (BRICK_REPEAT_M per repeat), matte; procedural if absent."""
    n = 1024
    col = _load(tex, "paving_brick_red", "color", n, "RGB")
    if col is None:
        g = _noise((n, n), _seed(name, "c"), 8)
        col = np.stack([0.45 + 0.1 * g, 0.22 + 0.05 * g, 0.16 + 0.04 * g], axis=2)
        source = "procedural (paving_brick_red absent)"
    else:
        source = "CC0 paving_brick_red set (manifest sha256 checked)"
    rough = _load(tex, "paving_brick_red", "roughness", n, "L")
    R = np.clip(0.86 + (rough - rough.mean()), 0.55, 1.0) if rough is not None else np.full((n, n), 0.86)
    nrm = _normal_from(tex, "paving_brick_red", n, n, n)
    ao = _load(tex, "paving_brick_red", "ao", n, "L")
    # loaded maps are image-ordered (row 0 = v 1); _pack flips, so flip back first
    return _pack(_lin(np.flipud(col)), np.flipud(R), np.flipud(nrm), None if ao is None else np.flipud(ao), source)


def sidewalk_maps(tex, name):
    """Cast concrete sidewalk panels (US): 2 x 2 panels per repeat, tooled joints, a slight tint per panel. Grain from
    the CC0 concrete set, procedural if absent. Sizes ESTIMATES, tint INVENTED."""
    n = 1024
    per = LOOK_PERIOD["sidewalk"]
    slab = SIDEWALK["slab_m"]
    col = _load(tex, "concrete", "color", n, "RGB")
    source = "CC0 concrete set (manifest sha256 checked)" if col is not None else "procedural (concrete absent)"
    if col is None:
        g = 0.6 + 0.08 * _noise((n, n), _seed(name, "c"), 4)
        col = np.repeat(g[..., None], 3, axis=2)
    else:
        col = np.flipud(col)                             # image-ordered -> row 0 = v 0
    rough = _load(tex, "concrete", "roughness", n, "L")
    um = (np.arange(n) + 0.5) / n * per
    rng = np.random.default_rng(_seed(name, "panels"))
    tint = 1.0 + rng.uniform(-0.06, 0.06, size=(2, 2))
    pi = np.minimum((um / slab).astype(np.int64), 1)
    lin = _to_albedo(col, SIDEWALK["albedo"], 0.8) * tint[pi[:, None], pi[None, :]][..., None]
    d = np.minimum(np.mod(um, slab), slab - np.mod(um, slab))          # to the nearest joint, per axis
    dj = np.minimum(d[:, None], d[None, :])
    jh = SIDEWALK["joint_m"] / 2
    lin = lin * np.where(dj < jh, 0.3, np.where(dj < jh + 0.01, 0.88, 1.0))[..., None]   # dirt in the joints
    R = np.clip(0.85 + ((np.flipud(rough) - rough.mean()) if rough is not None else 0.0), 0.55, 1.0) \
        * np.ones((n, n))
    gy, gx = np.gradient(np.clip((dj - jh) / 0.01, 0, 1) * 0.004 * n / per)
    N = np.stack([-gx, -gy, np.ones_like(dj)], axis=2)
    N /= np.linalg.norm(N, axis=2, keepdims=True)
    N = N * 0.5 + 0.5
    N[..., 1] = 1.0 - N[..., 1]                         # OpenGL -> package convention (as level.write_textures)
    return _pack(lin, R, N, None, source + "; panel joints procedural (ESTIMATE sizes)")


def _match_mean(lin, rgb):
    """Scale each channel so the texture's mean linear colour is the measured albedo `rgb` (FELLS-5)."""
    m = lin.reshape(-1, 3).mean(axis=0)
    return np.clip(lin * (np.asarray(rgb, np.float64) / np.maximum(m, 1e-6)), 0.0, 1.0)


def _periodic2(n, seed, k_lo, k_hi, modes, p=1.0):
    """Smooth field periodic in both axes over n x n (seamless tile), in [-1, 1]; wave numbers k_lo..k_hi per tile,
    amplitude ~ k**-p."""
    rng = np.random.default_rng(seed)
    t = np.arange(n) / n * 2 * np.pi
    f = np.zeros((n, n))
    for _ in range(modes):
        kx, ky = (int(v) for v in rng.integers(-k_hi, k_hi + 1, size=2))
        k = math.hypot(kx, ky)
        if k < k_lo or k > k_hi:
            continue
        f += k ** -p * np.cos(kx * t[None, :] + ky * t[:, None] + rng.uniform(0, 2 * np.pi))
    return f / max(np.abs(f).max(), 1e-9)


def _relief_normal(hm, ppm):
    """Height (metres) -> tangent normal map in the package convention (as sett_maps)."""
    gy, gx = np.gradient(hm * ppm)
    N = np.stack([-gx, -gy, np.ones_like(hm)], axis=2)
    N /= np.linalg.norm(N, axis=2, keepdims=True)
    N = N * 0.5 + 0.5
    N[..., 1] = 1.0 - N[..., 1]
    return N


def varied_maps(tex, name, kind, rgb):
    """FELLS-5 surfaces with a measured colour: one 2048 px texture over VARIED_SCALE base periods per axis, so the
    pattern does not repeat every block; per-stone / per-panel tone, low-frequency patches (wear, dirt, repairs),
    joints, micro relief in the normal map; the mean colour matched to the measured albedo. Sizes ESTIMATES, variation
    INVENTED, mean colour LOCAL-MEASURED (data file)."""
    n = 2048
    k = VARIED_SCALE[kind]
    per = LOOK_PERIOD[kind] * k
    ppm = n / per
    patches = 1.0 + 0.10 * _periodic2(n, _seed(name, "patch"), 1, 6, 40) \
        + 0.04 * _periodic2(n, _seed(name, "patch2"), 6, 24, 60)
    micro = _periodic2(n, _seed(name, "micro"), 60, 200, 160, 0.5)
    if kind == "sett":
        rng = np.random.default_rng(_seed(name, "sett"))
        courses = SETT["courses"] * k
        um = (np.arange(n) + 0.5) / ppm
        cw = per / courses
        ci = np.minimum((um / cw).astype(np.int64), courses - 1)
        du = np.minimum(um - ci * cw, (ci + 1) * cw - um)
        block = np.zeros((n, n), np.int64)
        dv = np.zeros((n, n))
        for c in range(courses):
            L = rng.uniform(*SETT["block_m"], size=64)
            L = L[: max(1, int(np.searchsorted(np.cumsum(L), per)))]
            L = L * per / L.sum()
            edges = np.concatenate([[0.0], np.cumsum(L)])
            vv = np.mod(um - rng.uniform(0, per), per)
            b = np.clip(np.searchsorted(edges, vv, side="right") - 1, 0, len(L) - 1)
            cols = np.nonzero(ci == c)[0]
            block[:, cols] = (c * 1000 + b)[:, None]
            dv[:, cols] = np.minimum(vv - edges[b], edges[b + 1] - vv)[:, None]
        dist = np.minimum(dv, du[None, :])
        jh = SETT["joint_m"] / 2
        dome = np.clip((dist - jh) / 0.04, 0, 1) ** 0.6           # domed, worn tops
        tone = 1.0 + rng.uniform(-0.18, 0.18, size=block.max() + 1)  # per stone
        warm = rng.uniform(-0.05, 0.05, size=block.max() + 1)
        sp = _noise((n, n), _seed(name, "speckle"), 1)
        base = tone[block] * np.where(sp < 0.10, 0.5, np.where(sp > 0.94, 1.5, 1.0)) * patches
        lin = np.stack([base * (1 + warm[block]), base, base * (1 - warm[block])], axis=2)
        joint = dist < jh
        lin = np.where(joint[..., None], 0.15, lin * (0.7 + 0.3 * dome)[..., None])
        hm = 0.014 * dome + 0.0015 * micro * (dist > jh)
        R = np.where(joint, 0.95, 0.78 - 0.14 * dome * (0.5 + 0.5 * _periodic2(n, _seed(name, "wear"), 1, 4, 20)))
        ao = 0.5 + 0.5 * dome
        source = "procedural granite setts, varied (INVENTED pattern, ESTIMATE sizes, measured mean colour)"
    elif kind == "sidewalk":
        slab = SIDEWALK["slab_m"]
        col = _load(tex, "concrete", "color", n, "RGB")
        source = ("CC0 concrete set (manifest sha256 checked)" if col is not None else "procedural (concrete absent)") \
            + "; panels varied (ESTIMATE sizes, measured mean colour)"
        if col is None:
            g = 0.6 + 0.08 * _noise((n, n), _seed(name, "c"), 4)
            col = np.repeat(g[..., None], 3, axis=2)
        else:
            col = np.flipud(col)
        um = (np.arange(n) + 0.5) / ppm
        m = int(round(per / slab))
        pi = np.minimum((um / slab).astype(np.int64), m - 1)
        rng = np.random.default_rng(_seed(name, "panels"))
        tint = 1.0 + rng.uniform(-0.10, 0.10, size=(m, m))
        lin = _lin(col) * (tint[pi[:, None], pi[None, :]] * patches)[..., None]
        d = np.minimum(np.mod(um, slab), slab - np.mod(um, slab))
        dj = np.minimum(d[:, None], d[None, :])
        jh = SIDEWALK["joint_m"] / 2
        lin = lin * np.where(dj < jh, 0.35, np.where(dj < jh + 0.012, 0.85, 1.0))[..., None]
        hm = 0.004 * np.clip((dj - jh) / 0.012, 0, 1) + 0.0012 * micro
        rough = _load(tex, "concrete", "roughness", n, "L")
        R = np.clip(0.86 + ((np.flipud(rough) - rough.mean()) if rough is not None else 0.0) - 0.05 * (patches - 1),
                    0.55, 1.0) * np.ones((n, n))
        ao = None
    elif kind == "brick":
        sub = n // k
        col = _load(tex, "paving_brick_red", "color", sub, "RGB")
        source = ("CC0 paving_brick_red set (manifest sha256 checked)" if col is not None else
                  "procedural (paving_brick_red absent)") + "; tiled and varied (measured mean colour)"
        if col is None:
            g = _noise((sub, sub), _seed(name, "c"), 8)
            col = np.stack([0.45 + 0.1 * g, 0.22 + 0.05 * g, 0.16 + 0.04 * g], axis=2)
        col = np.tile(np.flipud(col), (k, k, 1))
        lum = _lin(col) @ np.array([0.2126, 0.7152, 0.0722])
        lin = _lin(col) * patches[..., None]
        rough = _load(tex, "paving_brick_red", "roughness", sub, "L")
        R = np.clip(0.86 + (np.tile(np.flipud(rough), (k, k)) - rough.mean()) if rough is not None else
                    np.full((n, n), 0.86), 0.55, 1.0)
        nrm = _normal_from(tex, "paving_brick_red", sub, sub, sub)
        hm = 0.0008 * micro + 0.003 * np.clip(lum / max(float(lum.mean()), 1e-6), 0, 1.5)   # mortar sits lower
        Nb = np.tile(np.flipud(nrm), (k, k, 1)) if nrm.shape[:2] == (sub, sub) else None
        ao = None
    else:
        raise ValueError(f"no varied look {kind}")
    lin = _match_mean(lin, rgb)
    N = _relief_normal(hm, ppm)
    if kind == "brick" and Nb is not None:                  # the set's own relief plus the micro relief
        N = np.clip(Nb + (N - np.array([0.5, 0.5, 1.0])), 0, 1)
    return _pack(lin, R, N, ao, source)


def boards_maps(name):
    """Weathered timber decking, procedural: boards across the walk (u along it), gaps, a tint per board.
    Sizes ESTIMATES, look INVENTED."""
    n = 1024
    per = BOARDS["period_m"]
    um = (np.arange(n) + 0.5) / n * per
    k = np.minimum((um / BOARDS["board_m"]).astype(np.int64), int(round(per / BOARDS["board_m"])) - 1)
    rng = np.random.default_rng(_seed(name, "boards"))
    tint = 1.0 + rng.uniform(-0.18, 0.18, size=k.max() + 1)
    d = np.minimum(np.mod(um, BOARDS["board_m"]), BOARDS["board_m"] - np.mod(um, BOARDS["board_m"]))
    gap = d < BOARDS["gap_m"] / 2
    grain = 1.0 + 0.2 * (_noise((n, n), _seed(name, "grain"), 1) - 0.5)
    grain = (grain + np.roll(grain, 1, 0) + np.roll(grain, 2, 0) + np.roll(grain, 3, 0)) / 4   # streaks along v
    base = BOARDS["albedo"] * tint[k][None, :] * grain
    lin = np.stack([base * 1.12, base, base * 0.85], axis=2)
    lin = np.where(gap[None, :, None], 0.02, lin)
    R = np.where(gap[None, :], 0.95, 0.8) * np.ones((n, n))
    N = np.zeros((n, n, 3))
    N[..., 0] = N[..., 1] = 0.5
    N[..., 2] = 1.0
    return _pack(lin, R, N, None, "procedural timber boards (INVENTED pattern, ESTIMATE sizes)")


def _pow2(x, cap):
    p = 16
    while p < x and p < cap:
        p *= 2
    return p


def _pack(lin, R, N, ao, source):
    out = {"baseColorMap": (np.flipud(np.clip(_srgb(lin) * 255 + 0.5, 0, 255).astype(np.uint8)), "RGB",
                            "_b.color.png"),
           "roughnessMap": (np.flipud(np.clip(R * 255 + 0.5, 0, 255).astype(np.uint8)), "L", "_r.data.png"),
           "normalMap": (np.flipud(np.clip(N * 255 + 0.5, 0, 255).astype(np.uint8)), "RGB", "_nm.normal.png"),
           "_source": source}
    if ao is not None:
        out["ambientOcclusionMap"] = (np.flipud(np.clip(ao * 255 + 0.5, 0, 255).astype(np.uint8)), "L",
                                      "_ao.data.png")
    return out


def _save(a, path, mode):
    from PIL import Image
    Image.fromarray(np.ascontiguousarray(a), mode).save(path, format="PNG", optimize=False, compress_level=6)


def readme_lines(r) -> list:
    st = r.get("strips", {})
    kw = r.get("kerb_walls")
    if kw:                                               # FELLS-7: the release has real curb steps (class kerb)
        felt = (f"The kerb step is REAL: the release has curb walls (class `kerb`, {kw.get('tris', 0)} wall triangles "
                "here), in the collision too, so the step can be felt. The road look only draws them: a stone face "
                "(darker than the top, grimier at the foot), a light top edge, and a dark strip on the road at the "
                f"foot ({st.get('shadow_m', 0)} m near the route); a road-look face is drawn only where the release "
                f"has a step but no curb wall ({st.get('face_m', 0)} m).")
        faces = f"kerb faces {st.get('face_m', 0)} m (only where the release has a step without a released curb wall)"
    else:
        felt = ("Everything is visual only: the kerbs cannot be felt (the release has no kerb step here, so none is "
                "invented in the collision).")
        faces = f"kerb faces {st.get('face_m', 0)} m (only where the release has a step)"
    return ["", f"## Road look (ROAD-1, opt-in `--road-look`): style `{r['style_name']}` ({r['style_chosen_by']})",
            f"- Kerb bands {st.get('kerb_m', 0)} m, {faces}, gutter bands {st.get('gutter_m', 0)} m, along carriageway "
            f"edges within {r['corridor_m']:.0f} m of "
            "the route that meet a footway, verge or paving. Positions DEDUCED from the released surfaces; sizes are "
            "ESTIMATES; tint, grime and speckle are INVENTED. " + felt,
            f"- Paving laid along the kerb: {r.get('paving', {}).get('features_aligned', 0)} paving features turned to "
            "their kerb (or long axis).",
            f"- Lane arrows from the release: {r.get('symbols', {}).get('drawn', 0)}.",
            "- Textures are made from the CC0 sets (kerb_stone = ambientCG Concrete046, the road's own asphalt set, "
            "concrete) or procedurally; see `build_report.json` `road_look.textures`.",
            "- Please look at: does the edge of the road read as a kerb and gutter from the driver's seat; any "
            "flicker (z-fighting) at the kerb or under markings; a visible line along the inner edge of the gutter."] \
        + _surface_readme(r.get("surfaces"))


def _surface_readme(s) -> list:
    if not s:
        return []
    by = defaultdict(lambda: [0, 0.0])
    for d in s["decisions"]:
        by[(d["surface"], d["label"])][0] += d["features"]
        by[(d["surface"], d["label"])][1] += d["area_m2"]
    parts = "; ".join(f"{k[0]} ({k[1]}) {v[1]:.0f} m2" for k, v in sorted(by.items()))
    return [f"- Surfaces drawn instead of the released material (country {s['country']}, from the "
            f"{s['country_from']}): {parts}. OBSERVED = the OSM surface tag of that way; INFERRED = untagged walk "
            "ways and unclassified ground in a built-up area (a country default, or the walk surface bordering that "
            "piece of ground: one surface per piece between released features, split by nearest walk only where "
            "no surface holds "
            f"{s['constants']['pocket_dominant_share']:.0%} of its walk border, reaching "
            f"{s['constants']['near_walk_m']:.0f} m from that walk). Grass only where the release maps "
            "it. Visual only: the ground type you feel is the released one."]
