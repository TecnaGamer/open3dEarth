"""M3-V compile-time adapter: vegetation.json (derived, pinned input kind veg_obs) + the scene's shipped ground ->
instance FEATURES (trees, poles, streetlights), and the derivation of the instance table from feature records.

Region switches: params.instances (this wrapper), params.instances_procedural_lamps (PROCEDURAL streetlights along
carriageways). The base builders are not modified (same pattern as scene_refline). Design: compiler/real/DESIGN_M3V.md.

One authority per instance: a feature whose geometry is ONLY its PHYSICAL collision proxy (open 8-sided prism + top
cap, region CRS metres -> int64 ECEF quanta by the compile's encode_scene) and whose attributes carry semantics,
per-property evidence, the procedural seed, the asset reference and the exact ground anchor (ECEF quanta, same
converter as the compile). The instance table (instances.arrow) is derived from these records only.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np

from ...observations import Kind
from . import library

INSTANCES_VERSION = "m3v-instances@2"
STEP_EVIDENCE = {
    "vegetation-sidecar": "PRESERVES",   # derived observation document read as data (positions, CHM heights, crowns)
    "instance-ground": "INFERS",         # anchor z = shipped level-0 ground surface at (x, y)
    "instance-relocate": "INFERS",       # anchor moved off a carriageway (treetop over road, trunk beside it)
    "trunk-proxy": "INFERS",             # collision prism: allometric trunk diameter / proxy height (ESTIMATE)
    "pole-type-rule": "INFERS",          # pole candidate near a carriageway -> streetlight
    "procedural-lamp": "PROCEDURAL",     # streetlight placed by a spacing rule along carriageways (no observation)
    # M3-V2 (registry objects, assets/furniture.py)
    "furniture-points": "PRESERVES",     # BGT / OSM point objects read as data (position, type, tags)
    "furniture-merge": "INFERS",         # registry object and AHN detection matched by distance = the same object
    "furniture-default": "PROCEDURAL",   # a geometry dimension (height / bench line) is a placeholder default
}
CLASSES = ("tree", "pole", "streetlight", "sign", "bench")
# M3-V2 constants (ESTIMATE unless stated; no source on disk)
TREE_MATCH_MM = (2000, 4000)  # registry trunk <-> AHN treetop: max(2 m, min(crown radius, 4 m))
POLE_MATCH_MM = 2000          # registry pole <-> AHN pole top (a lamp head sits up to ~1.5 m off the post)
REG_MATCH_MM = 2000           # BGT <-> OSM same class (LOCAL-MEASURED: BGT boom -> OSM tree median 0.49 m, 72 % <= 1.5 m)
DEFAULT_TREE_MM = (6000, 4000)            # PROCEDURAL height / crown of a registry tree with no AHN match or tag
DEFAULT_POLE_H_MM = {"lichtmast": 8000, "street_lamp": 8000, "flagpole": 7000, "utility_pole": 9000}
SIGN_POST_MM = (80, 2800)                 # PROCEDURAL sign post diameter / height (generic 76 mm tube, 2.2 m + plate)
BENCH_LEN_MM = 1800                       # PROCEDURAL bench length (VISUAL-ONLY line feature, no collision)
SIGN_PLATE_MM = 600                       # PROCEDURAL sign plate width (VISUAL-ONLY line feature, no collision)
PROXY_GAP_MM = 100                        # min clear gap between two PHYSICAL proxies (> exact-gate T = 50 mm)
BENCH_H_MM = 850                          # PROCEDURAL bench height incl. backrest (= asset nominal height)
GROUND = {"terrain", "road", "road_verge", "water", "ground_unclassified", "footway"}      # M3-T3: footway
EXCLUDE = {"building", "structure", "deck_surface", "bridge_structure", "bridge_pier", "bridge_abutment", "bank_wall",
           "tunnel_portal"}             # underground classes (tunnel_bore/tunnel_road, level < 0) never exclude
CARRIAGEWAY = {"asphalt", "bike_path", "transit_lane", "parking", "rail_bed"}
SINK_MM = 500                 # proxy base below the anchor (slopes up to ~70 deg over a 0.17 m radius stay closed)
EDGE_MARGIN_MM = 2000
CLEAR_MM = 300                # trunk surface to building/structure/deck footprint clearance
# KERB-2: min plan gap between a PHYSICAL proxy and a kerb wall (class "kerb", vertical quads with no plan area, so the
# footprint hit test in Ground.excluded can never see them). The exact gate needs > T = 50 mm between steep faces; the
# proxy-proxy precedent PROXY_GAP_MM is reused (a representation limit, not a semantic clearance).
KERB_CLEAR_MM = PROXY_GAP_MM
RELOCATABLE = ("on_carriageway", "near_kerb")    # site reasons that try a nearby site before dropping
RELOC_MAX_MM = 3000
RELOC_STEP_MM = 500
POLE_DIAMETER_MM = 160        # ESTIMATE (BNE citylamps collision post 0.28 m wide; generic steel mast 0.13-0.2 m)
LIGHT_ROAD_DIST_MM = 6000
LIGHT_H = (4000, 14000)
LAMP_SPACING_MM = 30000       # BNE furniture.py EU secondary/tertiary 30 m (algorithmic reference)
LAMP_MIN_SEP_MM = 25000
LAMP_OFFSET_MM = 1000         # BNE LAMP_CURB_M 0.5 + pole radius + margin
LAMP_HEIGHT_MM = 9000         # BNE citylamps catalogue 9.0 m (ESTIMATE)


def existence_kind(profile: str) -> Kind:
    """Evidence of a detected object's existence: OBSERVED only where the point cloud is classified (nl: AHN class 1
    minus buildings); a surface model without classes (no: DOM; generic: unclassified lidar returns) is a shape rule."""
    return Kind.OBSERVED if profile == "nl" else Kind.INFERRED


def enabled(region: dict) -> bool:
    return bool(region.get("params", {}).get("instances"))


def evidence_str(ev: dict) -> str:
    """Per-property evidence as one canonical attribute string 'prop=LABEL;...' (attributes are int or str only)."""
    return ";".join(f"{k}={ev[k]}" for k in sorted(ev))


def parse_evidence(s: str) -> dict:
    return dict(p.split("=", 1) for p in s.split(";")) if s else {}


def seed_of(key: str) -> int:
    return int(hashlib.sha256(key.encode()).hexdigest()[:8], 16)


def trunk_diameter_mm(h_mm: int, crown_mm: int) -> int:
    """ESTIMATE (allometric placeholder, no species): clamp(0.012 h + 0.02 crown, 120, 1000) mm."""
    return int(min(max(round(0.012 * h_mm + 0.02 * crown_mm), 120), 1000))


def proxy_height_mm(h_mm: int) -> int:
    """ESTIMATE: clear trunk to about 0.4 h, 2..6 m (vehicles/pedestrians collide with the stem, not the crown)."""
    return int(min(max(round(0.4 * h_mm), 2000), 6000))


def crown_form(h_mm: int, crown_mm: int) -> str:
    r = crown_mm / max(h_mm, 1)
    return "columnar" if r < 0.35 else ("spreading" if r > 0.8 else "round")


def prism_xyz(x, y, z0, z1, r, n=8):
    """Open n-gon prism walls + top cap (outward / upward facing), region CRS metres."""
    ang = [2 * math.pi * k / n for k in range(n)]
    ring = [(x + r * math.cos(a), y + r * math.sin(a)) for a in ang]
    v = np.array([(a, b, z0) for a, b in ring] + [(a, b, z1) for a, b in ring] + [(x, y, z1)], np.float64)
    t = []
    for k in range(n):
        a, b = k, (k + 1) % n
        t += [(a, b, n + b), (a, n + b, n + a)]
    t += [(n + k, n + (k + 1) % n, 2 * n) for k in range(n)]
    return v, np.array(t, np.int64)


# ---- shipped-ground index ------------------------------------------------------------------------------------------
class Ground:
    def __init__(self, feats):
        self.g, self.x = [], []
        for i, f in enumerate(feats):
            if getattr(f, "lines", False) or not len(f.tris):
                continue
            lv = f.attrs.get("bgt_level", f.attrs.get("level", 0))
            try:
                lv = int(lv)
            except (TypeError, ValueError):
                lv = 0
            v = np.asarray(f.verts, np.float64)
            t = np.asarray(f.tris, np.int64).reshape(-1, 3)
            rec = (i, v[t], v[:, 0].min(), v[:, 1].min(), v[:, 0].max(), v[:, 1].max(), f)
            if f.cls in GROUND and lv == 0:
                self.g.append(rec)
            elif f.cls in EXCLUDE or (f.cls in GROUND and lv > 0):
                self.x.append(rec)
        self.gb = np.array([r[2:6] for r in self.g]) if self.g else np.zeros((0, 4))
        self.xb = np.array([r[2:6] for r in self.x]) if self.x else np.zeros((0, 4))
        # KERB-2: kerb walls as plan segments (each vertical triangle -> its longest plan edge); empty without kerbs
        segs = []
        for f in feats:
            if f.cls != "kerb" or getattr(f, "lines", False) or not len(f.tris):
                continue
            tri = np.asarray(f.verts, np.float64)[np.asarray(f.tris, np.int64).reshape(-1, 3)][:, :, :2]
            e = np.stack([tri[:, [0, 1]], tri[:, [0, 2]], tri[:, [1, 2]]], axis=1)          # (m, 3 edges, 2, 2)
            k = np.argmax(np.hypot(*(e[:, :, 0] - e[:, :, 1]).transpose(2, 0, 1)), axis=1)
            segs.append(e[np.arange(len(e)), k])
        self.kerb_tree = None
        if segs:
            import shapely
            self.kerb_tree = shapely.STRtree(shapely.linestrings(np.concatenate(segs)))

    def near_kerb(self, px, py, d):
        """True if a kerb wall's plan segment lies within d of (px, py) (exact distance, not a ring sample)."""
        if self.kerb_tree is None:
            return False
        import shapely
        return len(self.kerb_tree.query(shapely.Point(px, py), predicate="dwithin", distance=d)) > 0

    @staticmethod
    def _hit(tri, px, py):
        a, b, c = tri[:, 0, :2], tri[:, 1, :2], tri[:, 2, :2]
        d = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
        ok = np.abs(d) > 1e-12
        d = np.where(ok, d, 1.0)
        l1 = ((b[:, 1] - c[:, 1]) * (px - c[:, 0]) + (c[:, 0] - b[:, 0]) * (py - c[:, 1])) / d
        l2 = ((c[:, 1] - a[:, 1]) * (px - c[:, 0]) + (a[:, 0] - c[:, 0]) * (py - c[:, 1])) / d
        l3 = 1 - l1 - l2
        m = ok & (l1 >= -1e-9) & (l2 >= -1e-9) & (l3 >= -1e-9)
        k = np.flatnonzero(m)
        if not len(k):
            return None
        k = k[0]
        return float(l1[k] * tri[k, 0, 2] + l2[k] * tri[k, 1, 2] + l3[k] * tri[k, 2, 2])

    def ground(self, px, py):
        """(feature, z) of the first level-0 ground feature (scene order) containing (px, py), else (None, None)."""
        if not len(self.gb):
            return None, None
        c = np.flatnonzero((self.gb[:, 0] <= px) & (self.gb[:, 2] >= px) & (self.gb[:, 1] <= py) & (self.gb[:, 3] >= py))
        for j in c:
            z = self._hit(self.g[j][1], px, py)
            if z is not None:
                return self.g[j][6], z
        return None, None

    def excluded(self, px, py):
        if not len(self.xb):
            return None
        c = np.flatnonzero((self.xb[:, 0] <= px) & (self.xb[:, 2] >= px) & (self.xb[:, 1] <= py) & (self.xb[:, 3] >= py))
        for j in c:
            if self._hit(self.x[j][1], px, py) is not None:
                return self.x[j][6].cls
        return None


def _mat(f):
    return str(f.attrs.get("material", ""))


def _ring(x, y, r, n=8):
    return [(x, y)] + [(x + r * math.cos(2 * math.pi * k / n), y + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def _site(G, x, y, r_m, allow_carriageway=False, physical=True):
    """(ground feature, z, reason) for a trunk of radius r_m at (x, y); reason None = admissible. KERB-2: a PHYSICAL
    proxy closer than KERB_CLEAR_MM to a kerb wall is "near_kerb" (relocatable like "on_carriageway")."""
    for px, py in _ring(x, y, r_m + CLEAR_MM / 1000.0):
        ex = G.excluded(px, py)
        if ex:
            return None, None, "on_or_near_" + ex
    gf, z = G.ground(x, y)
    if gf is None:
        return None, None, "no_level0_ground"
    if gf.cls == "water" or _mat(gf) == "water":
        return None, None, "on_water"
    if _mat(gf) in CARRIAGEWAY and not allow_carriageway:
        return gf, z, "on_carriageway"
    if physical and G.near_kerb(x, y, r_m + KERB_CLEAR_MM / 1000.0):
        return gf, z, "near_kerb"
    return gf, z, None


# ---- the scene post-process ----------------------------------------------------------------------------------------
def apply(builder, feats, rels, report, data_root):
    from .. import pipeline_real as PR
    from .. import sources
    from ..scene import SceneFeature
    import shapely
    from shapely.geometry import Point, Polygon
    from shapely.ops import nearest_points
    region = builder.region
    params = region["params"]
    data_root = Path(data_root)
    conv = PR.make_converter(region)
    inp = sources.open_input("veg_obs", region["inputs"]["veg_obs"], data_root)
    doc = json.loads(inp.path.read_bytes())
    if doc.get("schema") != "o3e.vegetation_obs" or doc.get("schema_version") not in (1, 2):
        raise ValueError("veg_obs: not an o3e.vegetation_obs v1/v2 document")
    if doc.get("region") != region["name"]:
        raise ValueError(f"veg_obs: document region {doc.get('region')} != {region['name']}")
    if getattr(builder, "_ops", None) is not None:        # EDIT-3: ops layer merged at the detection boundary (default-off)
        doc = builder._ops.patch_veg(doc)
    keys = [t["key"] for t in doc["trees"]]
    if len(set(keys)) != len(keys):
        raise ValueError("veg_obs: duplicate detection key")
    prof = region.get("profile", "nl")
    bb = PR.region_bbox_mm(region)
    G = Ground(feats)
    lib = library.library()
    cw_polys = []
    for f in feats:
        if f.cls == "road" and _mat(f) in CARRIAGEWAY and not getattr(f, "lines", False) and len(f.tris):
            lv = f.attrs.get("bgt_level", f.attrs.get("level", 0))
            if int(lv) == 0:
                v = np.asarray(f.verts)[:, :2]
                t = np.asarray(f.tris, np.int64).reshape(-1, 3)
                cw_polys.append((f, shapely.union_all(shapely.polygons(v[t]))))
    cw = shapely.union_all([p for _, p in cw_polys]) if cw_polys else None
    if cw is not None:
        shapely.prepare(cw)
    rep = {"version": INSTANCES_VERSION, "source": doc["source"], "detected": dict(doc["stats"]),
           "dropped": {}, "relocated": 0, "emitted": {}, "veg_obs_sha256": inp.digest}
    out = []
    existence = existence_kind(prof)                               # DOM has no classes: existence by shape rule
    anchors = []
    registry, consumed = [], set()
    if params.get("instances_furniture"):
        registry, consumed, rep["furniture"], finputs = build_registry(region, data_root, doc, bb)

    def drop(reason):
        rep["dropped"][reason] = rep["dropped"].get(reason, 0) + 1

    proxies = {}                       # (cell) -> [(x, y, r_m, cls)]: PHYSICAL proxies emitted so far

    def emit(cls, key, x, y, zg, prov, kind, assertions, attrs, diam_mm, proxy_mm, asset, line_yaw_mdeg=None,
             line_mm=BENCH_LEN_MM):
        if line_yaw_mdeg is None:      # exclusive ownership between instance proxies (the exact gate would refuse it)
            r = diam_mm / 2000.0
            ci, cj = int(math.floor(x / 5.0)), int(math.floor(y / 5.0))
            for di in (-1, 0, 1):
                for dj in (-1, 0, 1):
                    for (ox, oy, orr, ocls) in proxies.get((ci + di, cj + dj), ()):
                        if (x - ox) ** 2 + (y - oy) ** 2 < (r + orr + PROXY_GAP_MM / 1000.0) ** 2:
                            drop(f"{cls}_proxy_conflict_{ocls}")
                            return False
            proxies.setdefault((ci, cj), []).append((x, y, r, cls))
        aq = conv.to_ecef_q(np.array([[x, y, zg]]))[0]
        aid = lib[asset][0]
        ev = attrs.pop("evidence")
        if line_yaw_mdeg is None:      # PHYSICAL: the collision proxy is the feature geometry
            v, t = prism_xyz(x, y, zg - SINK_MM / 1000.0, zg + proxy_mm / 1000.0, diam_mm / 2000.0)
            phys = dict(content_class="PHYSICAL", proxy_height_mm=int(proxy_mm), proxy_diameter_mm=int(diam_mm))
        else:                          # VISUAL-ONLY (bench): a 2-vertex line on the ground, anchor = midpoint, no collision
            a = math.radians(line_yaw_mdeg / 1000.0)
            hx, hy = line_mm / 2000.0 * math.cos(a), line_mm / 2000.0 * math.sin(a)
            v, t = np.array([(x - hx, y - hy, zg), (x + hx, y + hy, zg)], np.float64), np.zeros((0, 3), np.int64)
            phys = dict(content_class="VISUAL-ONLY", line_length_mm=int(line_mm))
        attrs = dict(attrs, asset=asset, asset_id=aid, anchor_qx=int(aq[0]), anchor_qy=int(aq[1]), anchor_qz=int(aq[2]),
                     evidence=evidence_str(ev), material=("bark" if cls == "tree" else "metal"),
                     visual="instanced:VISUAL-ONLY", level=0, **phys)
        out.append(SceneFeature(prov.source_id, key, cls, kind, v, t, attrs, prov, lines=line_yaw_mdeg is not None,
                                assertions=tuple(sorted(assertions))))
        anchors.append((x, y))
        rep["emitted"][cls] = rep["emitted"].get(cls, 0) + 1
        return True

    # registry objects FIRST: an observed lamp / pole / tree wins a proxy conflict over a detection-only candidate
    chm = ChmGrid(doc["chm_grid"]) if doc.get("chm_grid") else None
    for c in registry:
        _emit_registry(c, inp, finputs, region, G, cw, bb, emit, drop, rep, chm)

    for t in doc["trees"]:
        if t["key"] in consumed:       # matched to a registry object: emitted once, by the registry pass below
            continue
        x, y = t["x_mm"] / 1000.0, t["y_mm"] / 1000.0
        if not (bb[0] + EDGE_MARGIN_MM <= t["x_mm"] <= bb[2] - EDGE_MARGIN_MM
                and bb[1] + EDGE_MARGIN_MM <= t["y_mm"] <= bb[3] - EDGE_MARGIN_MM):
            drop("bbox_edge")
            continue
        h = int(t["height_mm"])
        seed = seed_of(region["name"] + ":" + t["key"])
        if t["class"] == "pole":
            gf, zg, why = _site(G, x, y, POLE_DIAMETER_MM / 2000.0)
            if why:
                drop("pole_" + why)
                continue
            dist = cw.distance(Point(x, y)) * 1000 if cw is not None else 1e12
            is_light = dist <= LIGHT_ROAD_DIST_MM and LIGHT_H[0] <= h <= LIGHT_H[1]
            steps = ("instance-ground@1", "trunk-proxy@1") + (("pole-type-rule@1",) if is_light else ())
            prov = inp.provenance(steps=steps)
            yaw = 0
            if is_light and cw is not None:
                p = nearest_points(cw, Point(x, y))[0]
                yaw = int(round(math.degrees(math.atan2(p.y - y, p.x - x)) * 1000)) % 360000
            cls = "streetlight" if is_light else "pole"
            ev = {"position": "OBSERVED", "height": "OBSERVED", "existence": "OBSERVED",
                  "type_class": "INFERRED" if is_light else "UNKNOWN", "yaw": "INFERRED" if is_light else "PROCEDURAL",
                  "diameter": "INFERRED"}
            emit(cls, "pole:" + t["key"], x, y, zg, prov, Kind.INFERRED,
                 [("footprint", Kind.OBSERVED), ("height", Kind.OBSERVED), ("surface", Kind.INFERRED),
                  ("width", Kind.INFERRED)],
                 {"height_mm": h, "type_class": "streetlight" if is_light else "pole_unknown", "seed": seed,
                  "yaw_mdeg": yaw if is_light else seed % 360000, "evidence": ev, "detect_key": t["key"],
                  "road_distance_mm": int(min(dist, 10 ** 9))},
                 POLE_DIAMETER_MM, h, "streetlight_eu" if is_light else "pole_generic")
            continue
        crown = int(t["crown_diameter_mm"])
        dbh = trunk_diameter_mm(h, crown)
        gf, zg, why = _site(G, x, y, dbh / 2000.0)
        moved = 0
        if why in RELOCATABLE:
            best = None
            rmax = min(RELOC_MAX_MM, crown // 2)
            for rr in range(RELOC_STEP_MM, rmax + 1, RELOC_STEP_MM):
                for k in range(16):
                    a = 2 * math.pi * k / 16
                    nx_, ny_ = x + rr / 1000.0 * math.cos(a), y + rr / 1000.0 * math.sin(a)
                    g2, z2, w2 = _site(G, nx_, ny_, dbh / 2000.0)
                    if w2 is None:
                        best = (nx_, ny_, g2, z2, rr)
                        break
                if best:
                    break
            if best is None:
                drop(f"tree_{why}_no_site")
                continue
            x, y, gf, zg, moved = best[0], best[1], best[2], best[3], best[4]
            rep["relocated"] += 1
        elif why:
            drop("tree_" + why)
            continue
        steps = ("instance-ground@1",) + (("instance-relocate@1",) if moved else ()) + ("trunk-proxy@1",)
        prov = inp.provenance(steps=steps)
        if "_ops" in t:                                    # EDIT-3: tree added or edited by an ops layer
            prov = builder._ops.tree_prov(t, prov, steps)
        form = crown_form(h, crown)
        ev = {"existence": existence.value, "position": "INFERRED" if moved else "OBSERVED", "height": "OBSERVED",
              "crown_diameter": "OBSERVED", "crown_form": "INFERRED", "trunk_diameter": "INFERRED",
              "species_class": "UNKNOWN", "leaf_type": "UNKNOWN", "seasonal_trait": "UNKNOWN", "yaw": "PROCEDURAL",
              "seed": "PROCEDURAL"}
        emit("tree", "tree:" + t["key"], x, y, zg, prov, Kind.INFERRED,
             [("footprint", Kind.INFERRED if (moved or existence != Kind.OBSERVED) else Kind.OBSERVED),
              ("height", Kind.OBSERVED), ("surface", Kind.INFERRED), ("width", Kind.INFERRED)],
             {"height_mm": h, "crown_diameter_mm": crown, "trunk_diameter_mm": dbh, "crown_form": form,
              "species_class": "unknown", "leaf_type": "unknown", "seasonal_trait": "unknown", "seed": seed,
              "yaw_mdeg": seed % 360000, "evidence": ev, "detect_key": t["key"], "relocated_mm": moved},
             dbh, proxy_height_mm(h), "tree_broadleaf_" + form)

    if params.get("instances_procedural_lamps") and cw_polys:
        taken = [(a, b) for a, b in anchors]
        lamps = 0
        for f, poly in sorted(cw_polys, key=lambda p: (p[0].source_id, p[0].key)):
            for ring in [g.exterior for g in shapely.get_parts(poly) if isinstance(g, Polygon)]:
                L = ring.length
                n = int(L * 1000 // LAMP_SPACING_MM)
                for k in range(n):
                    s = (k + 0.5) * LAMP_SPACING_MM / 1000.0
                    p0, p1 = ring.interpolate(s), ring.interpolate(min(s + 0.5, L))
                    dx, dy = p1.x - p0.x, p1.y - p0.y
                    nn = math.hypot(dx, dy) or 1.0
                    nxv, nyv = dy / nn, -dx / nn
                    if poly.contains(Point(p0.x + 0.1 * nxv, p0.y + 0.1 * nyv)):
                        nxv, nyv = -nxv, -nyv
                    x, y = p0.x + LAMP_OFFSET_MM / 1000.0 * nxv, p0.y + LAMP_OFFSET_MM / 1000.0 * nyv
                    if any((x - a) ** 2 + (y - b) ** 2 < (LAMP_MIN_SEP_MM / 1000.0) ** 2 for a, b in taken
                           if abs(x - a) < 30 and abs(y - b) < 30):
                        drop("lamp_spacing")
                        continue
                    if not (bb[0] + EDGE_MARGIN_MM <= x * 1000 <= bb[2] - EDGE_MARGIN_MM
                            and bb[1] + EDGE_MARGIN_MM <= y * 1000 <= bb[3] - EDGE_MARGIN_MM):
                        drop("lamp_bbox_edge")
                        continue
                    gf, zg, why = _site(G, x, y, POLE_DIAMETER_MM / 2000.0)
                    if why:
                        drop("lamp_" + why)
                        continue
                    key = f"lamp:{f.source_id}:{f.key}:{k}"
                    seed = seed_of(region["name"] + ":" + key)
                    yaw = int(round(math.degrees(math.atan2(-nyv, -nxv)) * 1000)) % 360000
                    prov = f.prov.with_step("procedural-lamp@1")
                    ev = {"existence": "PROCEDURAL", "position": "PROCEDURAL", "height": "PROCEDURAL",
                          "type_class": "PROCEDURAL", "yaw": "PROCEDURAL", "diameter": "INFERRED"}
                    ok = emit("streetlight", key, x, y, zg, prov, Kind.PROCEDURAL,
                         [("footprint", Kind.PROCEDURAL), ("height", Kind.PROCEDURAL), ("surface", Kind.INFERRED),
                          ("width", Kind.INFERRED)],
                         {"height_mm": LAMP_HEIGHT_MM, "type_class": "streetlight", "seed": seed, "yaw_mdeg": yaw,
                          "evidence": ev, "rule": f"spacing {LAMP_SPACING_MM} mm along carriageway edge, offset "
                                                  f"{LAMP_OFFSET_MM} mm (BNE furniture.py EU table)"},
                         POLE_DIAMETER_MM, LAMP_HEIGHT_MM, "streetlight_eu")
                    taken.append((x, y))
                    lamps += int(ok)
        rep["procedural_lamps"] = lamps
    feats = list(feats) + out
    report = dict(report, instances=rep)
    counts, kinds = {}, {}
    for f in feats:
        counts[f.cls] = counts.get(f.cls, 0) + 1
        kinds[f.kind.value] = kinds.get(f.kind.value, 0) + 1
    report["feature_counts"] = dict(sorted(counts.items()))
    report["kind_counts"] = dict(sorted(kinds.items()))
    return feats, rels, report


# ---- M3-V2: registry objects (BGT / OSM) merged with AHN detections ---------------------------------------------------
def build_registry(region, data_root, doc, bb):
    """-> (candidates, consumed AHN keys, report, {input name: InputFile}). One candidate per real object:
    BGT <-> OSM matched per class (REG_MATCH_MM), then registry trees <-> AHN trees and registry poles/lamps <-> AHN
    pole candidates (greedy, deterministic). Canonical source key precedence: BGT lokaal_id > OSM node > AHN key."""
    from .. import sources
    from ..geodesy import Wgs84ToRegion
    from . import furniture as F
    finputs, objs, rep = {}, [], {"version": F.FURNITURE_VERSION, "inputs": {}}
    epsg = int(region.get("crs_epsg", 28992))
    to_region = None
    for name, spec in sorted(region["inputs"].items()):
        if spec.get("kind") != "furn_obs":
            continue
        fi = sources.open_input(name, spec, data_root)
        finputs[name] = fi
        if fi.source_id.startswith("nl.bgt."):
            o, r = F.load_bgt(name, fi.source_id, fi.path.read_bytes(), bb)
        elif fi.source_id.startswith("org.osm."):
            to_region = to_region or Wgs84ToRegion(epsg)
            o, r = F.load_osm(name, fi.source_id, fi.path.read_bytes(), bb, to_region)
        else:
            raise ValueError(f"furn_obs input {name}: unsupported source {fi.source_id}")
        objs += o
        rep["inputs"][name] = r
    bgt = [o for o in objs if o.source_id.startswith("nl.bgt.")]
    osm = [o for o in objs if o.source_id.startswith("org.osm.")]
    cands = []
    for cls in CLASSES:
        b = [o for o in bgt if o.cls == cls]
        s = [o for o in osm if o.cls == cls]
        pairs = F.greedy_match([(o.source_id + ":" + o.key, o.x_mm, o.y_mm) for o in b],
                               [(o.source_id + ":" + o.key, o.x_mm, o.y_mm) for o in s],
                               lambda i, j: REG_MATCH_MM if b[i].type_class == s[j].type_class or cls != "pole" else -1,
                               REG_MATCH_MM)
        ms = {j: i for i, j, _ in pairs}
        mb = {i: j for i, j, _ in pairs}
        cands += [{"cls": cls, "primary": o, "support": [s[mb[i]]] if i in mb else [], "det": None, "det_d": -1}
                  for i, o in enumerate(b)]
        cands += [{"cls": cls, "primary": o, "support": [], "det": None, "det_d": -1}
                  for j, o in enumerate(s) if j not in ms]
        rep.setdefault("bgt_osm_matched", {})[cls] = len(pairs)
    consumed = set()
    for kind, classes, radius in (("tree", ("tree",), None), ("pole", ("streetlight", "pole"), POLE_MATCH_MM)):
        rc = [c for c in cands if c["cls"] in classes]
        det = [t for t in doc["trees"] if t["class"] == kind]
        if radius is None:
            rfun = lambda i, j: max(TREE_MATCH_MM[0], min(int(det[j]["crown_diameter_mm"]) // 2, TREE_MATCH_MM[1]))
            rmax = TREE_MATCH_MM[1]
        else:
            rfun, rmax = radius, None
        pairs = F.greedy_match([(c["primary"].source_id + ":" + c["primary"].key, c["primary"].x_mm, c["primary"].y_mm)
                                for c in rc], [(t["key"], t["x_mm"], t["y_mm"]) for t in det], rfun, rmax)
        for i, j, d in pairs:
            rc[i]["det"], rc[i]["det_d"] = det[j], d
            consumed.add(det[j]["key"])
        rep.setdefault("ahn_matched", {})[kind] = {"registry": len(rc), "detections": len(det), "matched": len(pairs)}
    cands.sort(key=lambda c: (c["cls"], c["primary"].source_id, c["primary"].key))
    rep["candidates"] = {cls: sum(c["cls"] == cls for c in cands) for cls in CLASSES}
    return cands, consumed, rep, finputs


def _combined_prov(primary, extras, steps):
    """Primary input provenance + every contributing input's terms (licence = SPDX AND of the referenced records,
    computed exactly as the terms gate does)."""
    from ...observations import Provenance
    from .. import sources
    base = primary.provenance(steps=steps)
    if not extras:
        return base
    ex = [e.provenance() for e in extras]
    terms = tuple(sorted(set(base.terms).union(*(e.terms for e in ex))))
    reg = sources.terms_registry()
    lic = " AND ".join(sorted({reg.records[t]["licence_id"] for t in terms}))
    att = " | ".join(sorted({base.attribution} | {e.attribution for e in ex}))
    contrib = ",".join(sorted({e.source_id + "@" + e.source_version.split("; ")[-1][:19] for e in ex}))
    return Provenance(base.source_id, base.source_version, base.vintage, base.retrieved, lic, att,
                      base.processing + (f"contrib:{contrib}@1",), terms)


class ChmGrid:
    """vegetation_obs v2 chm_grid (canopy.chm_grid): 1 m max CHM, uint16 cm, 65535 = no data."""
    def __init__(self, g):
        import base64
        import zlib
        self.g = g
        self.a = np.frombuffer(zlib.decompress(base64.b64decode(g["data"])), "<u2").reshape(g["ny"], g["nx"])

    def max_within(self, x_mm, y_mm, r_mm):
        """(max CHM mm within r of (x, y), any data) over cells whose centre is within r (no data cells ignored)."""
        g, res = self.g, self.g["res_mm"]
        c0, c1 = (x_mm - r_mm - g["x0_mm"]) // res, (x_mm + r_mm - g["x0_mm"]) // res
        r0, r1 = (g["y1_mm"] - y_mm - r_mm) // res, (g["y1_mm"] - y_mm + r_mm) // res
        best, seen = -1, False
        for r in range(max(r0, 0), min(r1, g["ny"] - 1) + 1):
            for c in range(max(c0, 0), min(c1, g["nx"] - 1) + 1):
                cx, cy = g["x0_mm"] + c * res + res // 2, g["y1_mm"] - r * res - res // 2
                if (cx - x_mm) ** 2 + (cy - y_mm) ** 2 > r_mm * r_mm:
                    continue
                v = int(self.a[r, c])
                if v == 65535:
                    continue
                seen = True
                best = max(best, v * 10)
        return best, seen


CHM_SAMPLE_MM = {"tree": 1500, "streetlight": 1000, "pole": 1000}   # ESTIMATE: trunk-to-top offset radius
CHM_MIN_MM = {"tree": 1500, "streetlight": 3000, "pole": 3000}      # below this the CHM does not see the object


def _emit_registry(c, veg_inp, finputs, region, G, cw, bb, emit, drop, rep, chm=None):
    from ...observations import meet
    from shapely.geometry import Point
    from shapely.ops import nearest_points
    cls, p, det = c["cls"], c["primary"], c["det"]
    osm = next((o for o in [p] + c["support"] if o.source_id.startswith("org.osm.")), None)
    if not (bb[0] + EDGE_MARGIN_MM <= p.x_mm <= bb[2] - EDGE_MARGIN_MM
            and bb[1] + EDGE_MARGIN_MM <= p.y_mm <= bb[3] - EDGE_MARGIN_MM):
        drop(f"registry_{cls}_bbox_edge")
        return
    x, y = p.x_mm / 1000.0, p.y_mm / 1000.0
    h_ev, h, h_src = "OBSERVED", None, ""
    if det is not None:
        h, h_src = int(det["height_mm"]), "detection"
    elif osm is not None and osm.prop("height_mm"):
        h, h_src = int(osm.prop("height_mm")), "osm_tag"
    elif chm is not None and cls in CHM_SAMPLE_MM:
        v, seen = chm.max_within(p.x_mm, p.y_mm, CHM_SAMPLE_MM[cls])
        if seen and v >= CHM_MIN_MM[cls]:
            h, h_src = v, "chm_max_r%d" % CHM_SAMPLE_MM[cls]
        elif seen and cls == "tree":
            # the registry says a tree exists; the CHM bounds it below CHM_MIN (sapling, or felled after the survey).
            # LOCAL-MEASURED (Bergen intermediate build): a 6 m default here had mean error +5.2 m -> clamp instead
            h, h_ev, h_src = CHM_MIN_MM[cls], "INFERRED", "chm_below_min_clamped"
        rep.setdefault("chm_sampled", {}).setdefault(cls, {"observed": 0, "below_min": 0, "no_data": 0})[
            "observed" if h_src.startswith("chm_max") else ("below_min" if seen else "no_data")] += 1
    crown = None
    if cls == "tree":
        if det is not None:
            crown = int(det["crown_diameter_mm"])
        elif osm is not None and osm.prop("crown_diameter_mm"):
            crown = int(osm.prop("crown_diameter_mm"))
        crown_ev = "OBSERVED" if crown else "PROCEDURAL"
        if h is None:
            h, h_ev, h_src = DEFAULT_TREE_MM[0], "PROCEDURAL", "default"
        if not crown and h_src.startswith("chm"):
            crown, crown_ev = int(min(max(0.6 * h, 1500), 8000)), "INFERRED"   # ESTIMATE allometry from observed h
        crown = crown or DEFAULT_TREE_MM[1]
        r_mm = trunk_diameter_mm(h, crown)
    elif cls in ("streetlight", "pole"):
        if h is None:
            h, h_ev, h_src = DEFAULT_POLE_H_MM.get(p.type_class, 8000), "PROCEDURAL", "default"
        r_mm = POLE_DIAMETER_MM
    elif cls == "sign":
        if h is None:
            h, h_ev = SIGN_POST_MM[1], "PROCEDURAL"
        r_mm = SIGN_POST_MM[0]
    else:                                # bench
        h, h_ev, r_mm = BENCH_H_MM, "PROCEDURAL", 600
    physical = cls in ("tree", "streetlight", "pole")       # sign / bench are VISUAL-ONLY line features
    gf, zg, why = _site(G, x, y, r_mm / 2000.0, physical=physical)
    moved = 0
    if why in RELOCATABLE:
        best = None
        for rr in range(RELOC_STEP_MM, RELOC_MAX_MM + 1, RELOC_STEP_MM):
            for k in range(16):
                a = 2 * math.pi * k / 16
                nx_, ny_ = x + rr / 1000.0 * math.cos(a), y + rr / 1000.0 * math.sin(a)
                g2, z2, w2 = _site(G, nx_, ny_, r_mm / 2000.0, physical=physical)
                if w2 is None:
                    best = (nx_, ny_, g2, z2, rr)
                    break
            if best:
                break
        if best is None:
            drop(f"registry_{cls}_{why}_no_site")
            return
        x, y, gf, zg, moved = best
        rep["relocated"] += 1
    elif why:
        drop(f"registry_{cls}_{why}")
        return
    contributors = [o for o in c["support"]]
    extras = [finputs[o.inp] for o in contributors if o.inp != p.inp]
    sampled = h_src.startswith("chm")
    if det is not None or sampled:
        extras.append(veg_inp)
    steps = ["instance-ground@1"] + (["furniture-merge@1"] if (det is not None or sampled) else []) + \
            (["instance-relocate@1"] if moved else []) + ([] if cls in ("bench", "sign") else ["trunk-proxy@1"])
    pos_ev = "INFERRED" if moved else "OBSERVED"
    geo_default = h_ev == "PROCEDURAL" or cls in ("bench", "sign") or (cls == "tree" and crown_ev == "PROCEDURAL")
    if geo_default:
        steps.append("furniture-default@1")
    prov = _combined_prov(finputs[p.inp], extras, tuple(steps))
    srcs = sorted([f"{o.source_id}:{o.key}" for o in [p] + contributors] +
                  ([f"{veg_inp.source_id}:{det['key']}"] if det is not None else []))
    seed = seed_of(region["name"] + ":" + p.source_id + ":" + p.key)
    common = {"height_mm": h, "seed": seed, "sources": "|".join(srcs), "match_mm": int(c["det_d"]),
              "registry_type": p.type_class, "height_source": h_src or "default"}
    if det is not None:
        common["detect_key"] = det["key"]
    assertions = [("footprint", Kind(pos_ev)), ("height", Kind(h_ev)), ("surface", Kind.INFERRED)]
    if cls == "tree":
        lt = (osm.prop("leaf_type") if osm else None) or ""
        lc = (osm.prop("leaf_cycle") if osm else None) or ""
        sp = (osm.prop("species") or osm.prop("genus") or osm.prop("species:nl")) if osm else None
        form = "conical" if lt == "needleleaved" else crown_form(h, crown)
        asset = "tree_conifer" if lt == "needleleaved" else "tree_broadleaf_" + form
        dbh = trunk_diameter_mm(h, crown)
        ev = {"existence": "OBSERVED", "position": pos_ev, "height": h_ev, "crown_diameter": crown_ev,
              "crown_form": "INFERRED", "trunk_diameter": "INFERRED", "species_class": "OBSERVED" if sp else "UNKNOWN",
              "leaf_type": "OBSERVED" if lt else "UNKNOWN", "seasonal_trait": "OBSERVED" if lc else "UNKNOWN",
              "yaw": "PROCEDURAL", "seed": "PROCEDURAL"}
        assertions.append(("width", Kind.PROCEDURAL if crown_ev == "PROCEDURAL" else Kind.INFERRED))
        emit("tree", p.key, x, y, zg, prov, meet(k for _, k in assertions), assertions,
             dict(common, crown_diameter_mm=crown, trunk_diameter_mm=dbh, crown_form=form,
                  species_class=str(sp or "unknown"), leaf_type=lt or "unknown",
                  seasonal_trait={"deciduous": "deciduous", "evergreen": "evergreen"}.get(lc, "unknown"),
                  yaw_mdeg=seed % 360000, evidence=ev, relocated_mm=moved),
             dbh, proxy_height_mm(h), asset)
        return
    yaw, yaw_ev = seed % 360000, "PROCEDURAL"
    if cls == "bench" and p.prop("direction_mdeg") is not None:
        yaw, yaw_ev = (180000 - int(p.prop("direction_mdeg"))) % 360000, "OBSERVED"   # compass facing -> asset yaw
    elif cls in ("streetlight", "sign") and cw is not None and cw.distance(Point(x, y)) <= LIGHT_ROAD_DIST_MM / 1000:
        q = nearest_points(cw, Point(x, y))[0]
        yaw, yaw_ev = int(round(math.degrees(math.atan2(q.y - y, q.x - x)) * 1000)) % 360000, "INFERRED"
    if cls == "bench":
        ev = {"existence": "OBSERVED", "position": pos_ev, "height": "PROCEDURAL", "type_class": "OBSERVED",
              "yaw": yaw_ev, "length": "PROCEDURAL"}
        assertions.append(("width", Kind.PROCEDURAL))
        emit("bench", p.key, x, y, zg, prov, meet(k for _, k in assertions), assertions,
             dict(common, type_class="bench", yaw_mdeg=yaw, evidence=ev), 0, 0, "bench_generic", line_yaw_mdeg=yaw)
        return
    if cls == "sign":                  # VISUAL-ONLY (often mounted on a lamp post: BGT wegwijzer); plate line across yaw
        ev = {"existence": "OBSERVED", "position": pos_ev, "height": h_ev, "type_class": "OBSERVED",
              "yaw": yaw_ev, "length": "PROCEDURAL"}
        assertions.append(("width", Kind.PROCEDURAL))
        emit("sign", p.key, x, y, zg, prov, meet(k for _, k in assertions), assertions,
             dict(common, type_class=p.type_class, yaw_mdeg=yaw, evidence=ev), 0, 0, "sign_post",
             line_yaw_mdeg=(yaw + 90000) % 360000, line_mm=SIGN_PLATE_MM)
        return
    ev = {"existence": "OBSERVED", "position": pos_ev, "height": h_ev, "type_class": "OBSERVED", "yaw": yaw_ev,
          "diameter": "INFERRED"}
    assertions.append(("width", Kind.INFERRED))
    asset = {"streetlight": "streetlight_eu", "pole": "pole_generic"}[cls]
    type_class = {"streetlight": "streetlight"}.get(cls, p.type_class)
    emit(cls, p.key, x, y, zg, prov, meet(k for _, k in assertions), assertions,
         dict(common, type_class=type_class, yaw_mdeg=yaw, evidence=ev), r_mm, h, asset)


def wrap(base_cls, data_root):
    class InstanceBuilder(base_cls):
        def run(self):
            feats, rels, report = super().run()
            if not enabled(self.region):
                return feats, rels, report
            return apply(self, feats, rels, report, data_root)
    InstanceBuilder.__name__ = "Instances" + base_cls.__name__
    return InstanceBuilder


# ---- instance table rows from feature records (the ONLY derivation; validators recompute it) ------------------------
def _attrs(f):
    return {k: v for k, v in f["attributes"]}


def instance_rows(features: list) -> list:
    lib = {a: r for _, (a, r, _) in library.library().items()}
    rows = []
    for f in sorted(features, key=lambda f: f["feature_id"]):
        a = _attrs(f)
        if "asset_id" not in a:
            continue
        rec = lib.get(a["asset_id"])
        if rec is None:
            raise ValueError(f"{f['feature_id']}: asset {a['asset_id']} not in the library")
        h = int(a["height_mm"])
        if rec["kind"] == "tree":
            w = int(a["crown_diameter_mm"]) * 1_000_000 // rec["nominal_width_mm"]
        else:
            w = 1_000_000
        rows.append({"feature_id": f["feature_id"], "class": f["class"], "asset_id": a["asset_id"],
                     "anchor_q": [int(a["anchor_qx"]), int(a["anchor_qy"]), int(a["anchor_qz"])], "yaw_mdeg": int(a["yaw_mdeg"]),
                     "scale_ppm": [w, w, h * 1_000_000 // rec["nominal_height_mm"]], "height_mm": h,
                     "crown_diameter_mm": int(a.get("crown_diameter_mm", 0)), "seed": int(a["seed"]),
                     "kind": f["kind"], "visual": "VISUAL-ONLY",
                     "collision": "feature-proxy" if a.get("content_class") == "PHYSICAL" else "none"})
    return rows
