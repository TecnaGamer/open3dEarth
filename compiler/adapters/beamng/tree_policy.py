"""TREE-1 (DESIGN_TREE1.md): admit only released lidar trees whose existence is credible (opt-in `--tree-policy`).

ONE authority for the admission decision. It returns the same structure as tree_evidence.dropped_trees
({"ids": left-out feature ids, "report": dict}), so the FELLS-1 id set stays the one mechanism that removes a tree's
instance, procedural tree and trunk-proxy collision. Build-time inputs: the release (tree attributes, building
footprints, road surfaces, road centrelines) and, optionally, an o3e-tree-evidence@1 file (OSM natural=tree within
3 m). No city inventory record is read here: the thresholds below were fixed offline on a development half and
checked on a held-out half (DESIGN_TREE1.md 2 and 5).

Appearance of an admitted tree (PROCEDURAL, no species claim): tapered 6-sided trunk + 3 overlapping icosphere
lobes, leaf-on summer green from a 4-entry table chosen by sha256(feature_id). Visual only.
"""
from __future__ import annotations

import hashlib
import math

import numpy as np
import shapely

from . import tree_evidence as TE

POLICIES = ("admit-credible",)
STYLE_VERSION = "o3e-tree1-crown@1"
# R0 (DESIGN_TREE1.md 2 M5): street zone and relocation limit
STREET_ZONE_M = 15.0
MAX_RELOCATED_M = 3.0
# fail-safe refusals (DESIGN_TREE1.md 3.2), independent of credibility
BUILDING_CLEAR_M = 0.3
LANE_CLEAR_M = 1.0                 # beyond check.CLEAR_HALF_W_M from the driven lane path
ROW_R = (4.0, 15.0)
ROW_DEG = 20.0
# Frozen admission rule (DESIGN_TREE1.md 5; rule file sha256 in handoffs/TREE-1-2.md). None = branch B (OSM only).
RULE = None
# leaf-on summer greens (PROCEDURAL, linear RGB-ish factors like the other procedural materials)
# TREE-1 fix round: darker, less saturated (round 1 read pastel against the brick in the software renders)
CROWN_COLOURS = ((0.07, 0.12, 0.03), (0.09, 0.14, 0.04), (0.06, 0.10, 0.03), (0.10, 0.13, 0.05))
LOBE_JITTER = (0.85, 1.12)         # per-vertex radial factor: ragged silhouette instead of a smooth ball
CROWN_MATERIALS = tuple(f"o3e_v_tree1_crown_{k}" for k in range(len(CROWN_COLOURS)))
TRI_CAP = 300


def _attrs(f):
    return {k: v for k, v in f["attributes"]}


def _local(rel, q):
    return rel.frame.ecef_q_to_local(np.asarray(q, np.int64).reshape(-1, 3))


def _surface_union(rel, feats, classes):
    polys = []
    for f in feats:
        if f["class"] not in classes or not len(f["triangles"]):
            continue
        P = _local(rel, f["positions_q"])[:, :2]
        T = np.asarray(f["triangles"], np.int64).reshape(-1, 3)
        tri = shapely.polygons(P[T])
        tri = tri[shapely.area(tri) > 1e-6]
        if len(tri):
            polys.append(shapely.union_all(tri))
    return polys


def tree_features(rel, evidence_doc=None) -> dict:
    """{feature_id: dict(x, y, h, cd, reloc, d_bldg, d_cl, on_road, cl_dir, row, osm)} from the release only (and the
    optional OSM evidence). Distances in metres, release ENU frame."""
    feats = rel.features()["features"]
    rows = {r["feature_id"]: r for r in rel.instances["rows"] if r["class"] == "tree"}
    trees = [f for f in feats if f["class"] == "tree" and f["feature_id"] in rows]
    if not trees:
        return {}
    xy = _local(rel, [rows[f["feature_id"]]["anchor_q"] for f in trees])[:, :2]
    pts = shapely.points(xy)
    bl = _surface_union(rel, feats, {"building"})
    rd = _surface_union(rel, feats, {"road"})
    d_b = np.full(len(trees), 1e9)
    if bl:
        tb = shapely.STRtree(bl)
        _, d = tb.query_nearest(pts, return_distance=True, all_matches=False)
        d_b = np.asarray(d, float)
    on_road = np.zeros(len(trees), bool)
    if rd:
        tr = shapely.STRtree(rd)
        hit = tr.query(pts, predicate="intersects")
        on_road[np.unique(hit[0])] = True
    segs = []
    for f in feats:
        if f["class"] == "road_centerline" and not len(f["triangles"]):
            c = _local(rel, f["positions_q"])[:, :2]
            segs += [(a, b) for a, b in zip(c[:-1], c[1:]) if np.hypot(*(b - a)) > 1e-3]
    d_c = np.full(len(trees), 1e9)
    cdir = np.zeros((len(trees), 2))
    if segs:
        A = np.array([s[0] for s in segs])
        B = np.array([s[1] for s in segs])
        AB = B - A
        L2 = (AB ** 2).sum(1)
        for i, p in enumerate(xy):
            t = np.clip(((p - A) * AB).sum(1) / L2, 0, 1)
            d = np.hypot(*(A + AB * t[:, None] - p).T)
            k = int(np.argmin(d))
            d_c[i] = d[k]
            cdir[i] = AB[k] / math.sqrt(L2[k])
    cos_t = math.cos(math.radians(ROW_DEG))
    row = np.zeros(len(trees), np.int64)
    for i in range(len(trees)):
        v = xy - xy[i]
        d = np.hypot(*v.T)
        m = (d >= ROW_R[0]) & (d <= ROW_R[1])
        if m.any() and d_c[i] < 1e8:
            c = np.abs((v[m] @ cdir[i]) / d[m])
            row[i] = int((c >= cos_t).sum())
    osm = set((evidence_doc or {}).get("confirmed", {}))
    out = {}
    for i, f in enumerate(trees):
        a = _attrs(f)
        out[f["feature_id"]] = dict(
            x=float(xy[i, 0]), y=float(xy[i, 1]), h=a.get("height_mm", 0) / 1000.0,
            cd=a.get("crown_diameter_mm", 0) / 1000.0, reloc=a.get("relocated_mm", 0) / 1000.0,
            d_bldg=float(d_b[i]), d_cl=float(d_c[i]), on_road=bool(on_road[i]), row=int(row[i]),
            osm=f["feature_id"] in osm)
    return out


def r0(t) -> bool:
    return t["d_cl"] <= STREET_ZONE_M and t["reloc"] <= MAX_RELOCATED_M


def rule_ok(t, rule) -> bool:
    """Frozen conjunction (keys: h_min, cd_min, d_bldg_min, row_min). A missing key = no condition."""
    return (t["h"] >= rule.get("h_min", -1) and t["cd"] >= rule.get("cd_min", -1)
            and t["d_bldg"] >= rule.get("d_bldg_min", -1) and t["row"] >= rule.get("row_min", 0))


def classify(t, rule=RULE) -> str:
    """'osm' | 'rule' | 'below' (no admitted class)."""
    if not r0(t):
        return "below"
    if t["osm"]:
        return "osm"
    if rule is not None and rule_ok(t, rule):
        return "rule"
    return "below"


def _lane_dist(xy, lane):
    if lane is None or len(lane) < 2:
        return np.full(len(xy), 1e9)
    ls = shapely.linestrings(np.asarray(lane, float)[:, :2])
    return shapely.distance(shapely.points(xy), ls)


def refusal(t, lane_d, half_w) -> str | None:
    if t["d_bldg"] <= BUILDING_CLEAR_M:
        return "building"
    if t["on_road"]:
        return "carriageway"
    if lane_d <= half_w + LANE_CLEAR_M:
        return "lane"
    return None


def dropped_trees(rel, policy, evidence=None, lane=None, half_w=1.1, rule=RULE) -> dict:
    """-> {"ids": left-out ids, "report": dict, "admitted": {fid: class}, "features": {...}} (FELLS-1 shape + extras)."""
    if policy not in POLICIES:
        raise ValueError(f"unknown tree policy {policy!r} (one of {POLICIES})")
    doc = None
    if evidence is not None:              # same fail-closed loader as FELLS-1 (frame, kind, ids)
        conf = TE.dropped_trees(rel, "unconfirmed", evidence)
        doc = {"confirmed": {f: 1 for f in TE._tree_ids(rel) - conf["ids"]}}
    feats = tree_features(rel, doc)
    ids = sorted(feats)
    xy = np.array([[feats[f]["x"], feats[f]["y"]] for f in ids]) if ids else np.zeros((0, 2))
    ld = _lane_dist(xy, lane)
    admitted, refused, by = {}, {}, {}
    for f, d in zip(ids, ld):
        c = classify(feats[f], rule)
        if c == "below":
            by["below"] = by.get("below", 0) + 1
            continue
        why = refusal(feats[f], float(d), half_w)
        if why:
            refused[f] = why
            by[f"refused_{why}"] = by.get(f"refused_{why}", 0) + 1
            continue
        admitted[f] = c
        by[c] = by.get(c, 0) + 1
    released = TE._tree_ids(rel)
    gone = released - set(admitted)
    rule_txt = ("street zone (<= %.0f m from a road centreline, relocated <= %.0f m) and %s" % (
        STREET_ZONE_M, MAX_RELOCATED_M, "OSM natural=tree within 3 m" if rule is None else
        "OSM natural=tree within 3 m, or the frozen lidar rule %s" % sorted(rule.items())))
    rep = {"mode": f"policy {policy}", "released": len(released), "kept": len(admitted), "left_out": len(gone),
           "rule": rule_txt + "; never inside/near a building, on a carriageway or near the driven lane",
           "by_class": dict(sorted(by.items())), "branch": "A (lidar rule)" if rule is not None else
           "B (OSM-confirmed only: no lidar-only rule met its development bar, DESIGN_TREE1.md 5)"}
    return {"ids": gone, "report": rep, "admitted": admitted, "features": feats}


# ---- appearance --------------------------------------------------------------------------------------------------
def _icosphere():
    t = (1 + 5 ** 0.5) / 2
    v = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t),
         (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    f = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6),
         (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10),
         (8, 6, 7), (9, 8, 1)]
    v = [np.array(p, float) / np.linalg.norm(p) for p in v]
    mid = {}

    def m(a, b):
        k = (min(a, b), max(a, b))
        if k not in mid:
            p = v[a] + v[b]
            v.append(p / np.linalg.norm(p))
            mid[k] = len(v) - 1
        return mid[k]
    f2 = []
    for a, b, c in f:
        ab, bc, ca = m(a, b), m(b, c), m(c, a)
        f2 += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
    return np.array(v), np.array(f2, np.int64)


_ICO = _icosphere()


def _rng(fid):
    return np.random.default_rng(int.from_bytes(hashlib.sha256(("o3e-tree1:" + fid).encode()).digest()[:8], "little"))


def tree_mesh(fid, anchor, h, cd):
    """-> (colour index, trunk (P, T, N), crown (P, T, N)) in release ENU. h, cd in metres (released values)."""
    rng = _rng(fid)
    h = max(h, 3.0)
    r = float(np.clip(cd / 2, 1.0, 0.45 * h))
    zc0 = max(0.45 * h, h - 2 * r * 0.9)            # crown bottom
    rv = (h - zc0) / 2
    zc = zc0 + rv
    # trunk: 6 sides, tapered, from 0.3 m below the anchor into the crown centre
    rt = float(np.clip(0.03 * h, 0.08, 0.3))
    ang = np.linspace(0, 2 * np.pi, 7)[:-1]
    ring = np.stack([np.cos(ang), np.sin(ang), np.zeros(6)], 1)
    P = np.concatenate([ring * rt + [0, 0, -0.3], ring * rt * 0.5 + [0, 0, zc]])
    T = np.array([[k, (k + 1) % 6, 6 + (k + 1) % 6] for k in range(6)] + [[k, 6 + (k + 1) % 6, 6 + k] for k in range(6)])
    trunk = (P + anchor, T, np.concatenate([ring, ring]))
    # crown: 3 lobes (central + two offset), each a 1x-subdivided icosphere (80 triangles)
    v, f = _ICO
    Ps, Ts, Ns, o = [], [], [], 0
    lobes = [((0.0, 0.0, 0.0), 1.0)]
    a0 = rng.uniform(0, 2 * np.pi)
    for k in range(2):
        a = a0 + k * np.pi + rng.uniform(-0.5, 0.5)
        lobes.append(((0.45 * r * np.cos(a), 0.45 * r * np.sin(a), rng.uniform(-0.25, 0.1) * rv), 0.7))
    for (dx, dy, dz), s in lobes:
        rr = np.array([r * s, r * s, rv * s]) * rng.uniform(0.92, 1.05, 3)
        cz = min(zc + dz, h - LOBE_JITTER[1] * rr[2])   # no lobe above the released height
        jit = rng.uniform(*LOBE_JITTER, len(v))[:, None]
        Ps.append(v * jit * rr + [dx, dy, cz])
        Ns.append(v / rr)                            # ellipsoid gradient at v * rr
        Ts.append(f + o)
        o += len(v)
    N = np.concatenate(Ns)
    N = N / np.linalg.norm(N, axis=1, keepdims=True)
    crown = (np.concatenate(Ps) + anchor, np.concatenate(Ts), N)
    ci = int.from_bytes(hashlib.sha256(("o3e-tree1-colour:" + fid).encode()).digest()[:4], "little") % len(
        CROWN_COLOURS)
    return ci, trunk, crown


def meshes(rel, admitted, skip=frozenset()):
    """Yield (fid, colour index, trunk, crown) for admitted trees not drawn by another style; anchors are the released
    ones (z = shipped ground at the trunk)."""
    rows = {r["feature_id"]: r for r in rel.instances["rows"] if r["class"] == "tree"}
    for fid in sorted(admitted):
        if fid in skip:
            continue
        r = rows[fid]
        a = _local(rel, r["anchor_q"])[0]
        yield (fid, *tree_mesh(fid, a, r["height_mm"] / 1000.0, r["crown_diameter_mm"] / 1000.0))


def draw(col, rel, admitted, made_trees, added_visual, bark_material) -> dict:
    """Add the admitted trees' visuals (PROCEDURAL crowns + trunk) to the collector; mark them drawn (made_trees) so
    the released instance is not drawn too. Trees already drawn by another style (`--trees`, pollards) are left."""
    for k, c in enumerate(CROWN_COLOURS):
        col.mat_info.setdefault(CROWN_MATERIALS[k], {
            "colour": list(c), "roughness": 0.85, "metallic": 0.0, "set": None, "wanted_set": None,
            "repeat": (1.0, 1.0), "o3e_id": "procedural.tree1_crown", "emissive": False, "double_sided": False})
    acc = {"trunk": []} | {m: [] for m in CROWN_MATERIALS}
    st = {"trees": 0, "max_tris": 0, "tris": 0, "style": STYLE_VERSION, "appearance": "PROCEDURAL (generic leaf-on "
          "deciduous crown, colour table); position, height and crown width from the release"}
    for fid, ci, trunk, crown in meshes(rel, admitted, skip=frozenset(made_trees)):
        n = len(trunk[1]) + len(crown[1])
        if n > TRI_CAP:
            raise ValueError(f"tree {fid}: {n} triangles > cap {TRI_CAP}")
        acc["trunk"].append(trunk)
        acc[CROWN_MATERIALS[ci]].append(crown)
        made_trees.add(fid)
        st["trees"] += 1
        st["tris"] += n
        st["max_tris"] = max(st["max_tris"], n)
    for k, parts in acc.items():
        if not parts:
            continue
        o = np.cumsum([0] + [len(p[0]) for p in parts])[:-1]
        P = np.concatenate([p[0] for p in parts])
        T = np.concatenate([p[1] + oo for p, oo in zip(parts, o)])
        N = np.concatenate([p[2] for p in parts])
        col.add_visual(bark_material if k == "trunk" else k, P, T, N)
        added_visual.append(P[T])
    return st


def readme_lines(rep, look) -> list:
    out = TE.readme_lines(rep)
    out[1] = "## Released trees: only credible ones kept (TREE-1, opt-in `--tree-policy`)"
    out += [f"- Branch {rep['branch']}; classes {rep['by_class']}.",
            f"- Kept trees are drawn as PROCEDURAL leaf-on crowns ({STYLE_VERSION}, {look.get('trees', 0)} trees, "
            f"max {look.get('max_tris', 0)} triangles per tree): generic deciduous shape and colour from a 4-entry "
            "table; no species claim. Height and crown width are the lidar values (leaf-off flight). Collision is "
            "the released trunk proxy."]
    return out
