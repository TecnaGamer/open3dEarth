"""FELLS-5 waterfront and ground details, opt-in `--waterfront <spec.json>` (DESIGN_FELLS5.md).

Everything comes from ONE data file (kind o3e-waterfront@1) that keys its items by OSM id or by WGS 84 position:
paving overrides (handed to road.RoadLook, the one owner of the drawn surface), old rail tracks set in the
carriageway (OSM railway ways, gauge from the tag), lamp posts / bollards / benches / railings (OSM nodes and ways,
then positions read from street photos), stone coping along the released bank wall, and the water look. Nothing here
names a place or holds a coordinate. Every item carries a label (OBSERVED, INFERRED, PUBLISHED, ESTIMATE, ...).

Invariants (DESIGN_FELLS5.md): W1 collision only for objects a car would hit (closed proxies); paving, rails, coping and
water are visual only. W2 nothing inside the lane envelope (per-object clearance, then check.route_obstruction over
everything made here; any hit refuses the build). W3 surfaces stay decided in road.py (overrides only). W4 fail closed
on the spec. W5 keys are OSM ids or WGS 84 positions. W6 deterministic.
"""
from __future__ import annotations

import hashlib
import math
from pathlib import Path

import numpy as np

from . import check as CK
from . import furniture as FU
from . import road as RL
from . import spec as SP

STYLE_VERSION = "o3e-waterfront@1"
SPEC_KIND = "o3e-waterfront@1"
LABELS = ("PUBLISHED", "OBSERVED", "LOCAL-MEASURED", "INFERRED", "DEDUCED", "ESTIMATE", "INVENTED")
LICENCE_CLASSES = ("OPEN", "PRIVATE")
LANE_MARGIN_M = FU.LANE_MARGIN_M
SURFACE_LOOKS = tuple(sorted(RL.LOOK_PERIOD))          # generated looks road.py can draw
RAIL = {"head_m": 0.06, "groove_m": 0.035, "lift_m": 0.012, "step_m": 0.5, "max_dz_m": 0.15,
        "bridge_m": 3.0}                               # ESTIMATES; lift = road.LIFT_KERB_M (flush, no z-fighting)
COPING = {"width_m": 0.45, "face_m": 0.30, "lift_m": 0.015, "out_m": 0.01, "min_wall_m": 0.2}   # ESTIMATES
WATER_PERIOD_M = 8.0                                   # ripple texture repeat (ESTIMATE)
FACE_WATER_M = 8.0                                     # a bench this close to the water faces it (INFERRED rule)

MATS = {"o3e_v_wf_iron": ((0.02, 0.02, 0.02), 0.5, 0.7),          # black painted cast iron
        "o3e_v_wf_lantern_glass": ((0.60, 0.55, 0.42), 0.15, 0.0),
        "o3e_v_wf_rail": ((0.40, 0.38, 0.36), 0.35, 0.9),          # worn rail head
        "o3e_v_wf_groove": ((0.02, 0.02, 0.018), 0.9, 0.0),
        "o3e_v_wf_coping": ((0.30, 0.29, 0.27), 0.75, 0.0),        # granite
        "o3e_v_wf_timber": ((0.20, 0.12, 0.06), 0.8, 0.0)}
WATER_MAT = "o3e_v_wf_water"

# object kinds (INVENTED shapes, ESTIMATE sizes); "r" = plan radius used by the lane gate
KINDS = {"lantern_lamp": {"h": 3.9, "r": 0.2, "collide": "METAL"},
         "bollard": {"r": 0.12, "collide": "METAL"},
         "bench": {"w": 1.8, "d": 0.62, "seat_h": 0.45, "back_h": 0.85, "r": 0.95, "collide": "WOOD"},
         "railing": {"h": 0.9, "post_m": 1.5, "collide": "METAL"}}
POINT_KINDS = ("lantern_lamp", "bollard", "bench")
# measured colours: generated looks, the kerb stone, and released texture sets (the set's file is tinted in the package)
SET_TINTS = ("asphalt",)
COLOUR_KEYS = tuple(RL.VARIED_SCALE) + ("kerb",) + SET_TINTS


class WaterfrontError(ValueError):
    pass


def _label(item, where):
    lab = item.get("label")
    if not isinstance(lab, str) or lab.split(" ")[0].split("/")[0] not in LABELS:
        raise WaterfrontError(f"{where}: label {lab!r} must start with one of {LABELS}")
    return lab


def load_spec(path) -> dict:
    p = Path(path)
    raw = SP.read_bytes(p)
    doc = SP.parse(raw, p.name)
    if doc.get("kind") != SPEC_KIND:
        raise WaterfrontError(f"{p.name}: kind {doc.get('kind')!r}, want {SPEC_KIND}")
    if doc.get("licence_class") not in LICENCE_CLASSES:
        raise WaterfrontError(f"{p.name}: licence_class must be one of {LICENCE_CLASSES}")
    data = {}
    for name, src in sorted(doc.get("sources", {}).items()):
        if src.get("format") != "osm-overpass-json":
            raise WaterfrontError(f"source {name}: unknown format {src.get('format')!r}")
        f = Path(src["path"])
        f = f if f.is_absolute() else p.parent / f
        if not f.is_file():
            raise WaterfrontError(f"source {name}: {f.name} missing")
        b = SP.read_bytes(f, SP.MAX_SOURCE_BYTES)
        if hashlib.sha256(b).hexdigest() != src.get("sha256"):
            raise WaterfrontError(f"source {name}: sha256 mismatch")
        data[name] = SP.parse(b, f"source {name}")
    for k, it in enumerate(doc.get("surfaces", [])):
        _label(it, f"surfaces[{k}]")
        if it.get("look") not in SURFACE_LOOKS:
            raise WaterfrontError(f"surfaces[{k}]: look {it.get('look')!r} not in {SURFACE_LOOKS}")
        if sum(x in it for x in ("osm", "osm_area", "polygon_lonlat")) != 1:
            raise WaterfrontError(f"surfaces[{k}]: exactly one of osm, osm_area, polygon_lonlat")
        if "polygon_lonlat" in it and len(it["polygon_lonlat"]) < 3:
            raise WaterfrontError(f"surfaces[{k}]: polygon needs 3 or more vertices")
    for sec in ("points", "rows", "lines"):
        for k, it in enumerate(doc.get(sec, [])):
            _label(it, f"{sec}[{k}]")
            kinds = ("bollard", "railing") if sec == "lines" else POINT_KINDS
            if it.get("kind") not in kinds:
                raise WaterfrontError(f"{sec}[{k}]: kind {it.get('kind')!r} not in {kinds}")
            if sec == "points" and sum(x in it for x in ("osm_rule", "lonlat")) != 1:
                raise WaterfrontError(f"points[{k}]: exactly one of osm_rule, lonlat")
    for look, it in sorted(doc.get("surface_colours", {}).items()):
        _label(it, f"surface_colours.{look}")
        if look not in COLOUR_KEYS:
            raise WaterfrontError(f"surface_colours: {look!r} not in {COLOUR_KEYS}")
        c = it.get("lin_rgb")
        if not (isinstance(c, list) and len(c) == 3 and all(isinstance(v, (int, float)) and 0.01 <= v <= 0.9
                                                             for v in c)):
            raise WaterfrontError(f"surface_colours.{look}: lin_rgb must be 3 linear albedos in 0.01..0.9")
    for sec in ("rails", "coping", "water"):
        if sec in doc:
            _label(doc[sec], sec)
    if doc.get("water") and doc["water"].get("look") != "harbour":
        raise WaterfrontError("water: look must be 'harbour'")
    doc["_data"] = data
    doc["_digest"] = hashlib.sha256(raw).hexdigest()
    return doc


# ---- small geometry helpers --------------------------------------------------------------------------------------------
def _poly_contains(poly, xy):
    return RL._in_poly(poly, np.asarray(xy, np.float64).reshape(-1, 2))


def _top_z(g, xy):
    """Highest surface z of Ground g at each xy (nan where none)."""
    z = np.full(len(xy), np.nan)
    if g is None or not len(xy):
        return z
    rows, zz, _ = g.heights(np.asarray(xy, np.float64).reshape(-1, 2))
    if len(rows):
        np.fmax.at(z, rows, zz)
    return z


def _strip(A, B, za, zb):
    """Up-facing quad strip between polylines A and B (n,2) at heights za, zb (n,)."""
    n = len(A)
    P = np.concatenate([np.column_stack([A, za]), np.column_stack([B, zb])])
    i = np.arange(n - 1)
    T = np.concatenate([np.stack([i, i + 1, n + i + 1], 1), np.stack([i, n + i + 1, n + i], 1)])
    C = P[T]
    flip = np.cross(C[:, 1] - C[:, 0], C[:, 2] - C[:, 0])[:, 2] < 0
    T[flip] = T[flip][:, ::-1]
    return P, T, np.tile([0.0, 0.0, 1.0], (len(P), 1))


def lantern(c, z0):
    """Cast-iron lantern lamp post: plinth, shaft, collar, four-sided glass lantern, cap, finial (INVENTED shape)."""
    ex, ey = np.array([1.0, 0.0]), np.array([0.0, 1.0])
    H = KINDS["lantern_lamp"]["h"]
    iron = [FU.cylinder(c, 0.16, z0, z0 + 0.55, 12), FU.cylinder(c, 0.10, z0 + 0.55, z0 + 0.75, 10),
            FU.cylinder(c, 0.06, z0 + 0.75, z0 + H - 0.80, 10), FU.cylinder(c, 0.09, z0 + H - 0.80, z0 + H - 0.70, 10),
            FU.box(c, ex, ey, 0.24, 0.24, z0 + H - 0.70, z0 + H - 0.64),
            FU.box(c, ex, ey, 0.46, 0.46, z0 + H - 0.20, z0 + H - 0.14),
            FU.cylinder(c, 0.16, z0 + H - 0.14, z0 + H - 0.06, 8), FU.cylinder(c, 0.025, z0 + H - 0.06, z0 + H, 6)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            iron.append(FU.box(c + ex * sx * 0.17 + ey * sy * 0.17, ex, ey, 0.025, 0.025, z0 + H - 0.64, z0 + H - 0.20))
    glass = [FU.box(c, ex, ey, 0.34, 0.34, z0 + H - 0.64, z0 + H - 0.20, top=False)]
    vis = {"o3e_v_wf_iron": iron, "o3e_v_wf_lantern_glass": glass}
    col = FU._tris(*FU.box(c, ex, ey, 0.32, 0.32, z0, z0 + H)[:2])
    return vis, col


def bench(c, u, z0, backrest):
    """Timber slat bench on black iron end frames; u = the way the sitter faces (INVENTED shape, ESTIMATE sizes)."""
    K = KINDS["bench"]
    ex, ey = FU._frame2(u)                                 # ex along the bench, ey = u (front)
    w, d, sh = K["w"], K["d"], K["seat_h"]
    timber = [FU.box(c + ey * o, ex, ey, w, 0.12, z0 + sh - 0.04, z0 + sh) for o in (-0.2, -0.05, 0.1, 0.25)]
    iron = []
    for sx in (-1, 1):
        q = c + ex * sx * (w / 2 - 0.15)
        iron.append(FU.box(q, ex, ey, 0.05, d - 0.05, z0, z0 + sh - 0.04))
        if backrest:
            iron.append(FU.box(q - ey * (d / 2 - 0.04), ex, ey, 0.05, 0.05, z0 + sh, z0 + K["back_h"]))
    top = sh
    if backrest:
        back = c - ey * (d / 2 - 0.04)
        timber += [FU.box(back, ex, ey, w, 0.03, z0 + z, z0 + z + 0.1) for z in (0.55, 0.7)]
        top = K["back_h"]
    col = FU._tris(*FU.box(c, ex, ey, w, d, z0, z0 + top)[:2])
    return {"o3e_v_wf_timber": timber, "o3e_v_wf_iron": iron}, col


def railing(C, z):
    """Low metal railing along polyline C (n,2), floor z (n,): posts every post_m, top and middle rail."""
    K = KINDS["railing"]
    h = K["h"]
    vis, colp = [], []
    for i in range(len(C) - 1):
        a, b = C[i], C[i + 1]
        L = float(np.linalg.norm(b - a))
        if L < 1e-3:
            continue
        ex = (b - a) / L
        ey = np.array([-ex[1], ex[0]])
        m = (a + b) / 2
        zlo, zhi = min(z[i], z[i + 1]), max(z[i], z[i + 1])
        for zz in (zhi + h - 0.05, zlo + 0.45):
            vis.append(FU.box(m, ex, ey, L, 0.05, zz, zz + 0.05))
        n = max(1, int(math.ceil(L / K["post_m"])))
        for k in range(n):
            q = a + ex * k * L / n
            zq = z[i] + (z[i + 1] - z[i]) * k / n
            vis.append(FU.box(q, ex, ey, 0.05, 0.05, zq - 0.05, zq + h))
        colp.append(FU._tris(*FU.box(m, ex, ey, L, 0.06, zlo, zhi + h)[:2]))
    if len(C):
        vis.append(FU.box(C[-1], np.array([1.0, 0.0]), np.array([0.0, 1.0]), 0.05, 0.05, z[-1] - 0.05, z[-1] + h))
    return {"o3e_v_wf_iron": vis}, (np.concatenate(colp) if colp else np.zeros((0, 3, 3)))


# ---- the builder -------------------------------------------------------------------------------------------------------
class Waterfront:
    def __init__(self, rel, spec_path, lane, s, log=print):
        self.rel, self.log = rel, log
        self.spec = load_spec(spec_path)
        self.lane = np.asarray(lane, np.float64)
        self.s = np.asarray(s, np.float64)
        self.region, self.wgs, self.epsg, label = FU.georef(rel)
        sp = self.spec
        self.report = {"style": STYLE_VERSION, "spec_sha256": sp["_digest"], "licence_class": sp["licence_class"],
                       "attribution": sp.get("attribution", []), "georef": label,
                       "labels": {"shapes": "INVENTED (procedural); sizes ESTIMATES",
                                  "items": "per item in the data file (counts below by label)",
                                  "collision": "closed proxies for lamp posts, bollards, benches and railings only; "
                                               "paving, rails, coping and water are visual only"},
                       "sources": {k: {f: v[f] for f in ("sha256", "licence", "attribution") if f in v}
                                   for k, v in sorted(sp.get("sources", {}).items())}}
        self.counts = {}
        feats = rel.features()["features"]
        self.by_key = {}                                   # "way/123" -> [(feature_id, class, attrs)]
        for f in feats:
            for src, key in f.get("external_keys", []) or []:
                if src == "org.osm.overpass":
                    self.by_key.setdefault(key, []).append((f["feature_id"], f["class"], dict(f.get("attributes", []))))
        self.osm_nodes, self.osm_ways = {}, {}             # "node/1" -> (tags, xy); "way/1" -> (tags, xy (n,2))
        for name in sorted(sp["_data"]):
            for e in sorted(sp["_data"][name].get("elements", []), key=lambda e: (e.get("type", ""), int(e.get("id", 0)))):
                if e.get("type") == "node" and e.get("tags") and "lon" in e:
                    self.osm_nodes[f"node/{e['id']}"] = (e["tags"], self.wgs([e["lon"]], [e["lat"]])[0])
                elif e.get("type") == "way" and e.get("geometry"):
                    g = [q for q in e["geometry"] if q]
                    if len(g) >= 2:
                        self.osm_ways[f"way/{e['id']}"] = (e.get("tags", {}), self.wgs([q["lon"] for q in g],
                                                                                         [q["lat"] for q in g]))
        sc = sp.get("scope_lonlat")
        self.scope = self._ll(sc) if sc else None

    # ---- helpers ----------------------------------------------------------------------------------------------------
    def _ll(self, pts):
        a = np.asarray(pts, np.float64).reshape(-1, 2)
        return self.wgs(a[:, 0], a[:, 1])

    def _cnt(self, sec, what, n=1):
        d = self.counts.setdefault(sec, {})
        d[what] = d.get(what, 0) + n

    def _in_scope(self, xy):
        return np.ones(len(xy), bool) if self.scope is None else _poly_contains(self.scope, xy)

    @property
    def has_surfaces(self):
        return bool(self.spec.get("surfaces") or self.spec.get("surface_colours"))

    # ---- surfaces: overrides for road.RoadLook (the owner of the decision) ------------------------------------------
    def surface_overrides(self) -> dict:
        """-> {"features": {feature_id: decision}, "ground": [(polygon (m,2) level xy, decision)]}; a decision is
        road.py's (kind, name, label, rule) tuple."""
        feats, ground = {}, []
        for k, it in enumerate(self.spec.get("surfaces", [])):
            d = ("look", it["look"], it["label"], f"waterfront file surfaces[{k}]: {it.get('note', '')}".rstrip(": "))
            if "osm" in it:
                hits = self.by_key.get(it["osm"], [])
                if not hits:
                    self._cnt("surfaces", "osm_key_absent_in_release")
                    continue
                for fid, cls, attrs in hits:
                    if not RL.walk_feature(cls, attrs):
                        raise WaterfrontError(f"surfaces[{k}]: {it['osm']} is a {cls} "
                                              f"({attrs.get('osm_highway')}), not a walk surface")
                    feats[fid] = d
                    self._cnt("surfaces", "features")
            else:
                if "osm_area" in it:
                    w = self.osm_ways.get(it["osm_area"])
                    if w is None:
                        self._cnt("surfaces", "osm_area_absent_in_source")
                        continue
                    poly = w[1]
                else:
                    poly = self._ll(it["polygon_lonlat"])
                ground.append((poly, d))
                self._cnt("surfaces", "ground_polygons")
        colours = {k: list(v["lin_rgb"]) for k, v in sorted(self.spec.get("surface_colours", {}).items())}
        if colours:
            self.report["surface_colours"] = {k: {"lin_rgb": v["lin_rgb"], "label": v["label"]}
                                              for k, v in sorted(self.spec["surface_colours"].items())}
        return {"features": feats, "ground": ground, "colours": colours}

    # ---- water ------------------------------------------------------------------------------------------------------
    def takes_water(self, cls) -> bool:
        return cls == "water" and bool(self.spec.get("water"))

    def add_water(self, col, P, T, N):
        if not len(T):
            return
        if WATER_MAT not in col.mat_info:
            col.mat_info[WATER_MAT] = {"colour": [0.5, 0.5, 0.5], "roughness": 1.0, "metallic": 0.0, "set": None,
                                       "wanted_set": None, "repeat": (1.0, 1.0), "o3e_id": "procedural.waterfront",
                                       "emissive": False, "double_sided": False, "waterfront": True}
        UV = P[:, :2] / WATER_PERIOD_M
        col.add_visual(WATER_MAT, P, T, N, UV)
        self._cnt("water", "tris", int(len(T)))

    def tint_set(self, set_name, maps, pkg_root):
        """FELLS-5: a released texture set with a measured colour (SET_TINTS): rewrite its baseColorMap in the package
        so the mean linear colour is the measured one (the gutter band uses the same factor, road.py)."""
        rgb = (self.spec.get("surface_colours", {}).get(set_name) or {}).get("lin_rgb")
        if set_name not in SET_TINTS or rgb is None or not maps or "baseColorMap" not in maps:
            return
        from PIL import Image
        p = Path(pkg_root) / maps["baseColorMap"].lstrip("/")
        im = Image.open(p)
        mode, fmt = im.mode, im.format
        a = np.asarray(im.convert("RGB"), np.float64) / 255.0
        lin = RL._match_mean(RL._lin(a), rgb)
        out = Image.fromarray(np.clip(RL._srgb(lin) * 255 + 0.5, 0, 255).astype(np.uint8), "RGB")
        if mode == "RGBA":
            out.putalpha(im.getchannel("A"))
        out.save(p, format=fmt or "PNG", **({"quality": 95} if (fmt or "").upper() == "JPEG" else {}))
        self.report.setdefault("set_tints", {})[set_name] = {"lin_rgb": list(rgb), "file": p.name,
                                                           "was_lin_mean": RL._lin(a).reshape(-1, 3).mean(0).round(4).tolist()}

    def write_maps(self, name, out_dir, pkg_dir) -> dict:
        out_dir.mkdir(parents=True, exist_ok=True)
        maps = water_maps(name)
        out, info = {}, {}
        for field in sorted(k for k in maps if not k.startswith("_")):
            arr, mode, suffix = maps[field]
            fn = f"{name}{suffix}"
            RL._save(arr, out_dir / fn, mode)
            out[field] = f"{pkg_dir}/{fn}"
            info[field] = hashlib.sha256((out_dir / fn).read_bytes()).hexdigest()[:16]
        self.report.setdefault("textures", {})[name] = {"source": maps["_source"], "sha256": info}
        return out

    # ---- build: objects, rails, coping ------------------------------------------------------------------------------
    def build(self, col, col_mats, skip_keys=()):
        from .level import collision_material_name
        rel, sp = self.rel, self.spec
        allc = np.concatenate([np.concatenate(v) for v in col.collision.values()])
        ground = CK.Ground(allc)
        env = CK.LaneEnvelope(self.lane, self.s, None)
        road_t, walk_t, bld_t, water_t, bank = [], [], [], [], []
        attrs = {}
        for v in self.by_key.values():
            for fid, cls, a in v:
                attrs[fid] = a
        for vm in rel.visual_meshes(rel.instance_feature_ids()):
            C = vm["P"][vm["T"]]
            if vm["class"] == "bank_wall":
                bank.append(C)
                continue
            n = np.cross(C[:, 1] - C[:, 0], C[:, 2] - C[:, 0])
            up = n[:, 2] > 0.5 * np.maximum(np.linalg.norm(n, axis=1), 1e-18)
            if vm["class"] == "road":
                (walk_t if RL.walk_feature("road", attrs.get(vm["feature_id"], {})) else road_t).append(C[up])
            elif vm["class"] == "footway":
                walk_t.append(C[up])
            elif vm["class"] == "building":
                bld_t.append(C)
            elif vm["class"] == "water":
                water_t.append(C[up])
        g_road = CK.Ground(np.concatenate(road_t)) if road_t else None
        g_bld = CK.Ground(np.concatenate(bld_t)) if bld_t else None
        g_water = CK.Ground(np.concatenate(water_t)) if water_t else None
        clear = CK.CLEAR_HALF_W_M + LANE_MARGIN_M
        vis, colt, built = {}, {}, []

        def emit(v, c, gt):
            for m, parts in v.items():
                vis.setdefault(m, []).extend(parts)
            if len(c) and gt:
                colt.setdefault(gt, []).append(c)

        def floor(xy):
            xy = np.asarray(xy, np.float64).reshape(-1, 2)
            _, zr = env.distance(xy)[:2]
            return ground.floor(xy, np.asarray(zr, np.float64))[0]

        def place(kind, c, item, key, props=None, sec="points"):
            K = KINDS[kind]
            c = np.asarray(c, np.float64)
            tag = f"{sec}:{kind}"
            if key in skip_keys:
                self._cnt(tag, "built_by_furniture")
                return
            d = float(env.distance(c[None, :])[0][0])
            z = float(floor(c)[0])
            if not np.isfinite(z):
                self._cnt(tag, "no_floor")
                return
            if g_bld is not None:
                rows, zb, _ = g_bld.heights(c[None, :])
                if (zb > z + 0.3).any():
                    self._cnt(tag, "under_building")
                    return
            if d < clear + K["r"]:
                self._cnt(tag, "lane_envelope")
                return
            if kind == "lantern_lamp":
                v, cc = lantern(c, z)
            elif kind == "bollard":
                v, cc = FU.point_object("bollard", c, np.array([0.0, 1.0]), z)
            else:
                u, how = self._bench_front(c, g_water, g_road, props or {})
                v, cc = bench(c, u, z, (props or {}).get("backrest", True))
            emit(v, cc, K["collide"])
            built.append({"kind": kind, "key": key, "label": item["label"], "xy": [round(float(c[0]), 2),
                          round(float(c[1]), 2)], "z": round(z, 3), "lane_dist_m": round(d, 2)})
            self._cnt(tag, "built")
            self._cnt("by_label", f"{kind}: {item['label'].split(' ')[0]}")

        # points from OSM rules (inside the scope) and from positions
        for k, it in enumerate(sp.get("points", [])):
            if "osm_rule" in it:
                for key in sorted(self.osm_nodes):
                    tags, xy = self.osm_nodes[key]
                    if not FU._match(it["osm_rule"], tags) or not self._in_scope(xy[None, :])[0]:
                        continue
                    props = {"backrest": tags.get("backrest", "yes") != "no", "direction": tags.get("direction")}
                    place(it["kind"], xy, it, key, props)
            else:
                place(it["kind"], self._ll([it["lonlat"]])[0], it, f"points[{k}]", it.get("props"))
        # rows along an OSM way, offset to one side by the released road half width + kerb offset
        for k, it in enumerate(sp.get("rows", [])):
            w = self.osm_ways.get(it["along_osm_way"])
            rel_f = self.by_key.get(it["along_osm_way"], [])
            if w is None or not rel_f:
                self._cnt(f"rows:{it['kind']}", "way_absent")
                continue
            width = max(float(a.get("width_mm", 0)) for _, _, a in rel_f) / 1000.0
            C = w[1]
            seg = np.linalg.norm(np.diff(C, axis=0), axis=1)
            sc = np.concatenate([[0.0], np.cumsum(seg)])
            a0 = float(it.get("from_m", 0.0))
            a1 = float(it.get("to_m", sc[-1]))
            a1 = sc[-1] + a1 if a1 < 0 else min(a1, sc[-1])
            sgn = 1.0 if it["side"] == "left" else -1.0
            if it["side"] not in ("left", "right"):
                raise WaterfrontError(f"rows[{k}]: side must be left or right")
            off = width / 2 + float(it["kerb_offset_m"])
            for j, a in enumerate(np.arange(a0, a1 + 1e-6, float(it["spacing_m"]))):
                i = int(np.clip(np.searchsorted(sc, a, "right") - 1, 0, len(seg) - 1))
                t = (C[i + 1] - C[i]) / max(seg[i], 1e-9)
                p = C[i] + t * (a - sc[i]) + sgn * off * np.array([-t[1], t[0]])
                place(it["kind"], p, it, f"rows[{k}]#{j}", it.get("props"), "rows")
        # lines: OSM barrier rows (bollards by spacing) and railings
        for k, it in enumerate(sp.get("lines", [])):
            lines = []
            if "osm_rule" in it:
                for key in sorted(self.osm_ways):
                    tags, xy = self.osm_ways[key]
                    if FU._match(it["osm_rule"], tags) and self._in_scope(xy).any():
                        lines.append((key, xy))
            else:
                lines.append((f"lines[{k}]", self._ll(it["lonlat_line"])))
            for key, xy in lines:
                if it["kind"] == "bollard":
                    sp_m = float(it["spacing_m"])
                    seg = np.linalg.norm(np.diff(xy, axis=0), axis=1)
                    n = max(1, int(round(seg.sum() / sp_m)))
                    pts = FU.resample2(xy, seg.sum() / n) if seg.sum() > 1e-6 else xy[:1]
                    for j, p in enumerate(pts):
                        place("bollard", p, it, f"{key}#{j}", None, "lines")
                    continue
                C = FU.resample2(xy, 0.5)
                z = floor(C)
                d = env.distance(C)[0]
                ok = np.isfinite(z) & (d >= clear + 0.06)
                if g_bld is not None:
                    rows, zb, _ = g_bld.heights(C)
                    under = np.zeros(len(C), bool)
                    under[rows[zb > np.nan_to_num(z[rows], nan=-1e9) + 0.3]] = True
                    ok &= ~under
                idx = np.nonzero(ok)[0]
                made = 0
                for run in np.split(idx, np.nonzero(np.diff(idx) > 1)[0] + 1) if len(idx) else []:
                    if len(run) >= 2:
                        v, cc = railing(C[run], z[run])
                        emit(v, cc, KINDS["railing"]["collide"])
                        made += 1
                self._cnt("lines:railing", "built" if made else "no_floor_or_lane")
                if made:
                    built.append({"kind": "railing", "key": key, "label": it["label"],
                                  "length_m": round(float(np.linalg.norm(np.diff(xy, axis=0), axis=1).sum()), 2)})
        # rails set in the carriageway
        if sp.get("rails"):
            self._rails(sp["rails"], g_road, vis)
        # coping along the released bank wall
        if sp.get("coping") and bank:
            self._coping(np.concatenate(bank), g_water, ground, vis)
        # gate (W2)
        vtris = [np.asarray(P)[np.asarray(T)] for parts in vis.values() for (P, T, N) in parts]
        ctris = [c for v in colt.values() for c in v]
        allt = np.concatenate(vtris + ctris) if (vtris or ctris) else np.zeros((0, 3, 3))
        g1 = CK.Ground(allc[CK.corridor_filter(allc, self.lane, 12.0)])
        ob = CK.route_obstruction(allt, None, g1, {"lane": self.lane, "s": self.s})
        self.report["lane_clearance"] = {k: v for k, v in ob.items() if k != "hits"}
        self.report["lane_clearance"]["hits"] = ob["hits"][:20]
        if not ob["pass"]:
            raise WaterfrontError(f"waterfront geometry inside the lane envelope: {ob['hits'][:3]}")
        for m in sorted(vis):
            merged = FU._merge(vis[m])
            if merged is None:
                continue
            colour, rough, metal = MATS[m] if m in MATS else FU.MATS[m]     # bollards: furniture.py's shape
            col.mat_info[m] = {"colour": list(colour), "roughness": rough, "metallic": metal, "set": None,
                               "wanted_set": None, "repeat": (1.0, 1.0), "o3e_id": "procedural.waterfront",
                               "emissive": False, "double_sided": False}
            col.add_visual(m, *merged)
        ncol = 0
        for gt in sorted(colt):
            name = collision_material_name(gt)
            col_mats[name] = gt
            tris = np.concatenate(colt[gt])
            col.add_collision(name, tris)
            ncol += len(tris)
        self.report["counts"] = {k: dict(sorted(v.items())) for k, v in sorted(self.counts.items())}
        self.report["collision_tris"] = ncol
        self.report["visual_tris"] = int(sum(len(t) for t in vtris))
        self.report["objects"] = built
        self.log(f"waterfront: {self.report['counts']}")
        return self.report

    def _bench_front(self, c, g_water, g_road, props):
        """Facing: the OSM direction tag; else the nearest water within FACE_WATER_M (INFERRED); else the nearest
        released carriageway (DEDUCED, as furniture.py)."""
        dr = FU._metres(props.get("direction"))
        if dr is not None and dr < 360:
            a = math.radians(dr)
            return np.array([math.sin(a), math.cos(a)]), "direction tag"
        ang = np.radians(np.arange(0, 360, 10))
        dirs = np.stack([np.sin(ang), np.cos(ang)], axis=1)
        for g, lim, how in ((g_water, FACE_WATER_M, "water"), (g_road, 20.0, "road")):
            if g is None:
                continue
            for r in np.arange(0.5, lim + 1e-6, 0.5):
                hit = np.isfinite(_top_z(g, c + dirs * r))
                if hit.any():
                    v = dirs[hit].sum(axis=0)
                    return v / max(np.linalg.norm(v), 1e-9), how
        return np.array([0.0, 1.0]), "default"

    def _rails(self, it, g_road, vis):
        st = {"ways": 0, "no_gauge": 0, "rail_m": 0.0, "samples_off_carriageway": 0}
        R = dict(RAIL, **{k: v for k, v in it.items() if k in RAIL})
        for key in sorted(self.osm_ways):
            tags, xy = self.osm_ways[key]
            if not any(FU._match(r, tags) for r in it["osm_rules"]):
                continue
            g = FU._metres(tags.get("gauge"))
            if g is None:
                st["no_gauge"] += 1                      # never guessed
                continue
            g2 = g / 2000.0
            C = FU.resample2(xy, R["step_m"])
            if not self._in_scope(C).any():
                continue
            st["ways"] += 1
            d = np.diff(C, axis=0)
            d = d / np.maximum(np.linalg.norm(d, axis=1)[:, None], 1e-12)
            t = np.vstack([d[:1], d[:-1] + d[1:], d[-1:]])
            t = t / np.maximum(np.linalg.norm(t, axis=1)[:, None], 1e-12)
            nrm = np.stack([-t[:, 1], t[:, 0]], axis=1)
            for sg in (1.0, -1.0):
                for a, b, mat in ((g2, g2 + R["head_m"], "o3e_v_wf_rail"),
                                  (g2 - R["groove_m"], g2, "o3e_v_wf_groove")):
                    A, B = C + nrm * sg * a, C + nrm * sg * b
                    za, zb = _top_z(g_road, A), _top_z(g_road, B)
                    ok = np.isfinite(za) & np.isfinite(zb) & self._in_scope(C)
                    if mat == "o3e_v_wf_rail":
                        st["samples_off_carriageway"] += int((~ok).sum())
                    jump = np.abs(np.diff(np.where(ok, za, 0.0))) > R["max_dz_m"]
                    seg_ok = ok[:-1] & ok[1:] & ~jump
                    idx = np.nonzero(seg_ok)[0]
                    for run in np.split(idx, np.nonzero(np.diff(idx) > 1)[0] + 1) if len(idx) else []:
                        if not len(run):
                            continue
                        r = np.concatenate([run, [run[-1] + 1]])
                        vis.setdefault(mat, []).append(_strip(A[r], B[r], za[r] + R["lift_m"], zb[r] + R["lift_m"]))
                        if mat == "o3e_v_wf_rail" and sg > 0:
                            st["rail_m"] += float(np.linalg.norm(np.diff(C[r], axis=0), axis=1).sum())
        st["rail_m"] = round(st["rail_m"], 1)
        st["label"] = it["label"]
        self.report["rails"] = st

    def _coping(self, B, g_water, ground, vis):
        """Granite coping along the top edge of the released bank wall (inside the scope): a band on the land side,
        flush with the ground, and a face over the top of the wall on the water side. Visual only."""
        Cp = COPING
        st = {"segments": 0, "length_m": 0.0, "no_water_side": 0}
        zmin = B[:, :, 2].min(axis=1)
        top = B[:, :, 2] > zmin[:, None] + Cp["min_wall_m"]
        segs = {}
        for tri, tp in zip(B, top):
            if tp.sum() != 2:
                continue
            p, q = tri[tp]
            key = tuple(sorted([tuple(np.round(p, 3)), tuple(np.round(q, 3))]))
            segs[key] = (np.array(key[0]), np.array(key[1]), float(min(tri[:, 2])))
        band, face = [], []
        for key in sorted(segs):
            p, q, zb = segs[key]
            m = (p[:2] + q[:2]) / 2
            L = float(np.linalg.norm(q[:2] - p[:2]))
            if L < 0.05 or not self._in_scope(m[None, :])[0]:
                continue
            e = (q[:2] - p[:2]) / L
            n = np.array([-e[1], e[0]])
            wl = np.isfinite(_top_z(g_water, (m + n * 0.6)[None, :]))[0]
            wr = np.isfinite(_top_z(g_water, (m - n * 0.6)[None, :]))[0]
            if wl == wr:
                st["no_water_side"] += 1
                continue
            w = n if wl else -n                              # towards the water
            zt = np.array([p[2], q[2]])
            A = np.stack([p[:2], q[:2]])
            Bp = A - w * Cp["width_m"]
            zl = ground.floor(Bp, zt)[0]
            zl = np.where(np.isfinite(zl) & (np.abs(zl - zt) < 0.3), zl, zt)
            band.append(_strip(A + w * Cp["out_m"], Bp, zt + Cp["lift_m"], zl + Cp["lift_m"]))
            Fo = A + w * Cp["out_m"]
            P = np.array([[*Fo[0], zt[0] + Cp["lift_m"]], [*Fo[1], zt[1] + Cp["lift_m"]],
                          [*Fo[1], max(zt[1] - Cp["face_m"], zb)], [*Fo[0], max(zt[0] - Cp["face_m"], zb)]])
            T = np.array([[0, 1, 2], [0, 2, 3]])
            nn = np.cross(P[1] - P[0], P[2] - P[0])
            if float(nn[:2] @ w) < 0:
                T = T[:, ::-1]
            face.append((P, T, np.tile([w[0], w[1], 0.0], (4, 1))))
            st["segments"] += 1
            st["length_m"] += L
        vis.setdefault("o3e_v_wf_coping", []).extend(band + face)
        st["length_m"] = round(st["length_m"], 1)
        st["label"] = self.spec["coping"]["label"]
        self.report["coping"] = st


def water_maps(name):
    """Harbour water: dark green-grey body colour, low roughness, a tileable ripple normal map (sum of periodic
    waves). Colour INFERRED (estuary water), ripples INVENTED, sizes ESTIMATES."""
    n = 512
    per = WATER_PERIOD_M
    rng = np.random.default_rng(RL._seed(name, "water"))
    u = (np.arange(n) + 0.5) / n
    U, V = np.meshgrid(u, u)                            # [v, u]
    h = np.zeros((n, n))
    for _ in range(24):
        kx, ky = rng.integers(-12, 13, size=2)
        if kx == 0 and ky == 0:
            continue
        k = math.hypot(kx, ky)
        h += (1.0 / k ** 1.2) * np.sin(2 * np.pi * (kx * U + ky * V) + rng.uniform(0, 2 * np.pi))
    h /= np.abs(h).max()
    ppm = n / per
    gy, gx = np.gradient(h * 0.015 * ppm)
    N = np.stack([-gx, -gy, np.ones_like(h)], axis=2)
    N /= np.linalg.norm(N, axis=2, keepdims=True)
    N = N * 0.5 + 0.5
    N[..., 1] = 1.0 - N[..., 1]                          # OpenGL -> package convention (as road.py)
    tint = 1.0 + 0.08 * h
    lin = np.stack([0.018 * tint, 0.030 * tint, 0.028 * tint], axis=2)
    R = np.clip(0.07 + 0.03 * h, 0.03, 0.2)
    return RL._pack(lin, R, N, None, "procedural harbour water (INVENTED ripples, INFERRED colour)")


def readme_lines(r) -> list:
    c = r.get("counts", {})
    built = {k.split(":", 1)[1]: 0 for k in c if ":" in k and k != "by_label"}
    for k, v in c.items():
        if ":" in k:
            built[k.split(":", 1)[1]] = built.get(k.split(":", 1)[1], 0) + v.get("built", 0)
    lc = r.get("lane_clearance", {})
    rails, cop = r.get("rails", {}), r.get("coping", {})
    lines = ["", "## Waterfront details (FELLS-5, opt-in `--waterfront`): INVENTED SHAPES",
             f"- From one data file (sha256 {r['spec_sha256'][:16]}..., licence class {r['licence_class']}): positions "
             "from OpenStreetMap ((c) OpenStreetMap contributors, ODbL 1.0) first, then from street photos read by "
             "eye; each item is labelled OBSERVED or INFERRED in `build_report.json` `waterfront.objects`.",
             f"- Drawn: {', '.join(f'{k} {v}' for k, v in sorted(built.items()) if v) or 'nothing'}; old rail "
             f"tracks {rails.get('rail_m', 0)} m (flush, visual only); stone coping {cop.get('length_m', 0)} m along "
             "the quay wall (visual only); harbour water look (visual only; the water is still not collidable).",
             f"- Collision proxies only for lamp posts, bollards, benches and railings ({r.get('collision_tris', 0)} "
             f"triangles); none inside the lane envelope (check: {'pass' if lc.get('pass') else 'FAIL'})."]
    for a in r.get("attribution", []):
        lines.append(f"- Credit: {a}")
    return lines
