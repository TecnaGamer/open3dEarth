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

INSTANCES_VERSION = "m3v-instances@1"
STEP_EVIDENCE = {
    "vegetation-sidecar": "PRESERVES",   # derived observation document read as data (positions, CHM heights, crowns)
    "instance-ground": "INFERS",         # anchor z = shipped level-0 ground surface at (x, y)
    "instance-relocate": "INFERS",       # anchor moved off a carriageway (treetop over road, trunk beside it)
    "trunk-proxy": "INFERS",             # collision prism: allometric trunk diameter / proxy height (ESTIMATE)
    "pole-type-rule": "INFERS",          # pole candidate near a carriageway -> streetlight
    "procedural-lamp": "PROCEDURAL",     # streetlight placed by a spacing rule along carriageways (no observation)
}
CLASSES = ("tree", "pole", "streetlight")
GROUND = {"terrain", "road", "road_verge", "water", "ground_unclassified"}
EXCLUDE = {"building", "structure", "deck_surface", "bridge_structure", "bridge_pier", "bridge_abutment", "bank_wall",
           "tunnel_portal"}             # underground classes (tunnel_bore/tunnel_road, level < 0) never exclude
CARRIAGEWAY = {"asphalt", "bike_path", "transit_lane", "parking", "rail_bed"}
SINK_MM = 500                 # proxy base below the anchor (slopes up to ~70 deg over a 0.17 m radius stay closed)
EDGE_MARGIN_MM = 2000
CLEAR_MM = 300                # trunk surface to building/structure/deck footprint clearance
RELOC_MAX_MM = 3000
RELOC_STEP_MM = 500
POLE_DIAMETER_MM = 160        # ESTIMATE (BNE citylamps collision post 0.28 m wide; generic steel mast 0.13-0.2 m)
LIGHT_ROAD_DIST_MM = 6000
LIGHT_H = (4000, 14000)
LAMP_SPACING_MM = 30000       # BNE furniture.py EU secondary/tertiary 30 m (algorithmic reference)
LAMP_MIN_SEP_MM = 25000
LAMP_OFFSET_MM = 1000         # BNE LAMP_CURB_M 0.5 + pole radius + margin
LAMP_HEIGHT_MM = 9000         # BNE citylamps catalogue 9.0 m (ESTIMATE)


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


def _site(G, x, y, r_m, allow_carriageway=False):
    """(ground feature, z, reason) for a trunk of radius r_m at (x, y); reason None = admissible."""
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
    if doc.get("schema") != "o3e.vegetation_obs" or doc.get("schema_version") != 1:
        raise ValueError("veg_obs: not an o3e.vegetation_obs v1 document")
    if doc.get("region") != region["name"]:
        raise ValueError(f"veg_obs: document region {doc.get('region')} != {region['name']}")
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
    existence = Kind.INFERRED if prof == "no" else Kind.OBSERVED   # DOM has no classes: existence by shape rule
    anchors = []

    def drop(reason):
        rep["dropped"][reason] = rep["dropped"].get(reason, 0) + 1

    def emit(cls, key, x, y, zg, prov, kind, assertions, attrs, diam_mm, proxy_mm, asset):
        aq = conv.to_ecef_q(np.array([[x, y, zg]]))[0]
        v, t = prism_xyz(x, y, zg - SINK_MM / 1000.0, zg + proxy_mm / 1000.0, diam_mm / 2000.0)
        aid = lib[asset][0]
        ev = attrs.pop("evidence")
        attrs = dict(attrs, asset=asset, asset_id=aid, anchor_qx=int(aq[0]), anchor_qy=int(aq[1]), anchor_qz=int(aq[2]),
                     evidence=evidence_str(ev), material=(
            "bark" if cls == "tree" else "metal"), content_class="PHYSICAL", visual="instanced:VISUAL-ONLY",
            proxy_height_mm=int(proxy_mm), proxy_diameter_mm=int(diam_mm), level=0)
        out.append(SceneFeature(prov.source_id, key, cls, kind, v, t, attrs, prov, assertions=tuple(sorted(assertions))))
        anchors.append((x, y))
        rep["emitted"][cls] = rep["emitted"].get(cls, 0) + 1

    for t in doc["trees"]:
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
        if why == "on_carriageway":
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
                drop("tree_on_carriageway_no_site")
                continue
            x, y, gf, zg, moved = best[0], best[1], best[2], best[3], best[4]
            rep["relocated"] += 1
        elif why:
            drop("tree_" + why)
            continue
        steps = ("instance-ground@1",) + (("instance-relocate@1",) if moved else ()) + ("trunk-proxy@1",)
        prov = inp.provenance(steps=steps)
        form = crown_form(h, crown)
        ev = {"existence": existence.value, "position": "INFERRED" if moved else "OBSERVED", "height": "OBSERVED",
              "crown_diameter": "OBSERVED", "crown_form": "INFERRED", "trunk_diameter": "INFERRED",
              "species_class": "UNKNOWN", "seasonal_trait": "UNKNOWN", "yaw": "PROCEDURAL", "seed": "PROCEDURAL"}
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
                    emit("streetlight", key, x, y, zg, prov, Kind.PROCEDURAL,
                         [("footprint", Kind.PROCEDURAL), ("height", Kind.PROCEDURAL), ("surface", Kind.INFERRED),
                          ("width", Kind.INFERRED)],
                         {"height_mm": LAMP_HEIGHT_MM, "type_class": "streetlight", "seed": seed, "yaw_mdeg": yaw,
                          "evidence": ev, "rule": f"spacing {LAMP_SPACING_MM} mm along carriageway edge, offset "
                                                  f"{LAMP_OFFSET_MM} mm (BNE furniture.py EU table)"},
                         POLE_DIAMETER_MM, LAMP_HEIGHT_MM, "streetlight_eu")
                    taken.append((x, y))
                    lamps += 1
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
                     "kind": f["kind"], "visual": "VISUAL-ONLY", "collision": "feature-proxy"})
    return rows
