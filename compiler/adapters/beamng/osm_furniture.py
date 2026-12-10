"""FURN-1 OSM street furniture, opt-in `--osm-furniture <spec.json>` (DESIGN_FURN1.md).

ONE mechanism: tagged OSM point nodes within the street corridor of the route become small procedural meshes
(street lamp, bench, waste basket, bicycle stands / bike post, bollard, post box, hydrant, planter, picnic table)
standing on the delivered floor (the release's collision surface: lidar/DEM terrain, roads, walks), with one closed
box collision proxy each (the DEMO-13 / FELLS-5 convention: every point object a car would hit collides).

Ownership (DESIGN_FURN1.md 2.2): one owner per object. The release's own instances, DEMO-13 `--furniture` and FELLS-5
`--waterfront` come first; this module is the lowest rung and builds only what none of them claims:
  - an OSM node another owner's rule claims (built or refused there) is refused here (`owned_by_<owner>`);
  - a node of the same family within DEDUP_M of an object another owner built is refused (`duplicate_of_<owner>`).

Invariants (DESIGN_FURN1.md 1):
  FU1 nothing inside a building footprint (centre or plan corner under a released building roof);
  FU2 nothing on a carriageway surface (centre or plan corner), except a bollard tagged as closing it to motor
      vehicles; nothing in the lane envelope (per-object clearance, then check.route_obstruction over all of it);
  FU3 base on the floor: the base is the lowest floor under the plan (never floating) and the floor under the plan
      spans <= FLOOR_TOL_M (else refused);
  FU4 collision only the declared per-object proxy (10 triangles a box); released collision untouched;
  FU5 fail closed on the spec (kind, sha256, JSON only); deterministic (sorted iteration, no randomness);
  FU6 without the option nothing here runs (build.py constructs nothing).
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np

from . import check as CK
from . import furniture as FU
from . import road as RL
from . import spec as SP
from . import trees as TR
from . import waterfront as WF

STYLE_VERSION = "o3e-osm-furniture@1"
SPEC_KIND = "o3e-osm-furniture@1"
CORRIDOR_M = FU.CORRIDOR_M          # 60 m from the route lane (DEMO-13 convention)
LANE_MARGIN_M = FU.LANE_MARGIN_M    # 0.3 m beyond check.CLEAR_HALF_W_M
DEDUP_M = FU.DEDUP_M                # 2.0 m: same family from another owner = the same object
SELF_DUP_M = 0.5                    # two OSM nodes of one family this close = one object (lowest id kept)
FLOOR_TOL_M = 0.2                   # floor span allowed under one object's plan
RAMP_CLEAR_M = 0.9                  # keep-clear radius around lowered-kerb / crossing nodes (ESTIMATE half ramp width)
BUILDING_Z_M = 0.3                  # a building triangle this far above the floor = a roof over the point
BOX_COLLISION_TRIS = 10             # one closed box proxy: 4 sides x 2 + top 2

# flat procedural colours (linear albedo, roughness, metallic); INVENTED appearance
MATS = {"o3e_v_ofu_iron": ((0.02, 0.02, 0.02), 0.5, 0.7),          # black painted iron
        "o3e_v_ofu_glass": ((0.60, 0.55, 0.42), 0.15, 0.0),        # lantern glass (not emissive: no lights)
        "o3e_v_ofu_timber": ((0.20, 0.12, 0.06), 0.8, 0.0),
        "o3e_v_ofu_green": ((0.025, 0.07, 0.045), 0.6, 0.2),       # dark green
        "o3e_v_ofu_blue": ((0.02, 0.05, 0.18), 0.5, 0.2),          # US collection box blue (ESTIMATE)
        "o3e_v_ofu_red": ((0.35, 0.03, 0.02), 0.6, 0.1),           # brick red
        "o3e_v_ofu_stone": ((0.30, 0.29, 0.27), 0.75, 0.0),
        "o3e_v_ofu_soil": ((0.05, 0.035, 0.02), 0.95, 0.0)}
WF_MATS = {"o3e_v_wf_iron": "o3e_v_ofu_iron", "o3e_v_wf_lantern_glass": "o3e_v_ofu_glass",
           "o3e_v_wf_timber": "o3e_v_ofu_timber"}

# kind -> plan (w along the road, d towards it), collision groundType, per-object visual triangle cap, priority
KINDS = {
    "street_lamp": {"plan": (0.32, 0.32), "collide": "METAL", "max_tris": 250},
    "bench": {"plan": (1.8, 0.62), "collide": "WOOD", "max_tris": 100},
    "picnic_table": {"plan": (0.9, 0.9), "collide": "WOOD", "max_tris": 60},
    "planter": {"plan": (1.2, 0.6), "collide": "WOOD", "max_tris": 30},
    "bike_stands": {"plan": (0.8, 0.7), "collide": "METAL", "max_tris": 220},   # w per hoop
    "post_box": {"plan": (0.5, 0.5), "collide": "METAL", "max_tris": 40},
    "waste_basket": {"plan": (0.5, 0.5), "collide": "METAL", "max_tris": 60},
    "hydrant": {"plan": (0.3, 0.3), "collide": "METAL", "max_tris": 70},
    "bike_post": {"plan": (0.2, 0.2), "collide": "METAL", "max_tris": 40},
    "bollard": {"plan": (0.2, 0.2), "collide": "METAL", "max_tris": 40},
}
ORDER = tuple(KINDS)                # placement priority (larger first: a later object may not stand inside it)
MAX_HOOPS = 6
# family of each kind, and how other owners' kinds map onto it
OTHER_FAMILY = {"furniture": {"bollard": "bollard", "bin": "waste_basket", "bike_stands": "bike_stands",
                              "post_box": "post_box", "hydrant": "hydrant", "picnic_table": "picnic_table"},
                "waterfront": {"lantern_lamp": "street_lamp", "bollard": "bollard", "bench": "bench"},
                "release": {"streetlight": "street_lamp", "bench": "bench"}}
FAMILY = {k: ("bike_stands" if k == "bike_post" else k) for k in KINDS}
LAMP_MOUNTS = (None, "straight_mast", "post_top")
MOTOR_CLOSED = (("motor_vehicle", "no"), ("access", "no"), ("vehicle", "no"))
LABELS = {"positions": "PUBLISHED (OSM node, ODbL)", "kinds": "from the OSM tags through the FURN-1 table",
          "lamp_style": "post-top lantern: OSM lamp_mount where tagged (straight_mast / post_top), else INFERRED "
                        "(the style OBSERVED on the FELLS-5 waterfront front and the owner references)",
          "shapes": "INVENTED (procedural); sizes ESTIMATES; colours INVENTED flat colours",
          "orientation": "OSM direction tag where present, else DEDUCED (front towards the nearest carriageway)"}


class OsmFurnitureError(ValueError):
    pass


def load_spec(path) -> dict:
    p = Path(path)
    raw = SP.read_bytes(p)
    doc = SP.parse(raw, p.name)
    if doc.get("kind") != SPEC_KIND:
        raise OsmFurnitureError(f"{p.name}: kind {doc.get('kind')!r}, want {SPEC_KIND}")
    srcs = doc.get("sources")
    if not isinstance(srcs, dict) or not srcs:
        raise OsmFurnitureError(f"{p.name}: no sources")
    data = {}
    for name, src in sorted(srcs.items()):
        if src.get("format") != "osm-overpass-json":
            raise OsmFurnitureError(f"source {name}: unknown format {src.get('format')!r}")
        f = Path(src["path"])
        f = f if f.is_absolute() else p.parent / f
        if not f.is_file():
            raise OsmFurnitureError(f"source {name}: {f.name} missing")
        b = SP.read_bytes(f, SP.MAX_SOURCE_BYTES)
        if hashlib.sha256(b).hexdigest() != src.get("sha256"):
            raise OsmFurnitureError(f"source {name}: sha256 mismatch")
        data[name] = SP.parse(b, f"source {name}")
    c = doc.get("corridor_m", CORRIDOR_M)
    if not isinstance(c, (int, float)) or not 0 < c <= 500:
        raise OsmFurnitureError(f"{p.name}: corridor_m {c!r} not in (0, 500]")
    doc["_data"] = data
    doc["_digest"] = hashlib.sha256(raw).hexdigest()
    return doc


def classify(tags):
    """OSM tags -> (kind or None, reason or None). reason names why a furniture-like node is not drawn."""
    t = tags
    if t.get("indoor") == "yes" or t.get("location") in ("indoor", "underground"):
        return None, "indoor"
    if t.get("highway") == "street_lamp":
        m = t.get("lamp_mount")
        return ("street_lamp", None) if m in LAMP_MOUNTS else (None, f"lamp_mount={m}")
    if t.get("amenity") == "bench":
        return "bench", None
    if t.get("amenity") == "waste_basket":
        return "waste_basket", None
    if t.get("amenity") == "bicycle_parking":
        bp = t.get("bicycle_parking")
        if bp in (None, "stands"):
            return "bike_stands", None
        if bp == "bollard":
            return "bike_post", None
        return None, f"bicycle_parking={bp}"
    if t.get("barrier") == "bollard":
        return "bollard", None
    if t.get("amenity") == "post_box":
        return "post_box", None
    if t.get("emergency") == "fire_hydrant":
        ht = t.get("fire_hydrant:type")
        return ("hydrant", None) if ht in (None, "pillar") else (None, f"fire_hydrant:type={ht}")
    if t.get("man_made") == "planter" or t.get("amenity") == "planter":
        return "planter", None
    if t.get("leisure") == "picnic_table":
        return "picnic_table", None
    return None, None


def plan_wd(kind, props):
    w, d = KINDS[kind]["plan"]
    if kind == "bike_stands":
        w = w * props.get("hoops", 1)
    return w, d


def plan_corners(kind, c, u, props):
    ex, ey = FU._frame2(u)
    w, d = plan_wd(kind, props)
    return np.array([c + ex * sx * w / 2 + ey * sy * d / 2 for sx in (-1, 1) for sy in (-1, 1)])


def _remap(vis):
    return {WF_MATS.get(m, m): parts for m, parts in vis.items()}


def shape(kind, c, u, z0, props):
    """-> (visual {material: [(P, T, N)]}, collision tris (k,3,3)): one closed box proxy over the plan."""
    ex, ey = FU._frame2(u)
    vis = {}
    add = lambda m, p: vis.setdefault(m, []).append(p)
    h = None
    if kind == "street_lamp":
        v, _ = WF.lantern(c, z0)                        # FELLS-5 lantern post (one shape for the level)
        vis = _remap(v)
        h = WF.KINDS["lantern_lamp"]["h"]
    elif kind == "bench":
        v, _ = WF.bench(c, u, z0, props.get("backrest", True))
        vis = _remap(v)
        h = WF.KINDS["bench"]["back_h"] if props.get("backrest", True) else WF.KINDS["bench"]["seat_h"]
    elif kind == "waste_basket":
        add("o3e_v_ofu_green", FU.cylinder(c, 0.24, z0, z0 + 0.9, 10, top=False))
        add("o3e_v_ofu_iron", FU.cylinder(c, 0.26, z0 + 0.9, z0 + 0.98, 10))
        h = 0.98
    elif kind == "bike_stands":
        n = props.get("hoops", 1)
        for i in range(n):
            q = c + ex * (i - (n - 1) / 2) * KINDS[kind]["plan"][0]
            a, b = q - ey * 0.3, q + ey * 0.3
            for p in (a, b):
                add("o3e_v_ofu_iron", TR._tube([p[0], p[1], z0], [p[0], p[1], z0 + 0.85], 0.025, 0.025, 6, 1.0)[:3])
            add("o3e_v_ofu_iron", TR._tube([a[0], a[1], z0 + 0.85], [b[0], b[1], z0 + 0.85], 0.025, 0.025, 6, 1.0)[:3])
        h = 0.85
    elif kind in ("bollard", "bike_post"):
        add("o3e_v_ofu_iron", FU.cylinder(c, 0.09, z0, z0 + 0.85, 8, top=False))
        add("o3e_v_ofu_iron", FU.cylinder(c, 0.1, z0 + 0.85, z0 + 0.95, 8))
        h = 0.95
    elif kind == "post_box":
        add("o3e_v_ofu_blue", FU.box(c, ex, ey, 0.46, 0.46, z0 + 0.12, z0 + 1.05))
        add("o3e_v_ofu_blue", FU.box(c, ex, ey, 0.42, 0.42, z0 + 1.05, z0 + 1.15))
        for sx in (-1, 1):
            add("o3e_v_ofu_blue", FU.box(c + ex * sx * 0.18, ex, ey, 0.05, 0.4, z0, z0 + 0.12, top=False))
        h = 1.15
    elif kind == "hydrant":
        add("o3e_v_ofu_red", FU.cylinder(c, 0.11, z0, z0 + 0.6, 10, top=False))
        add("o3e_v_ofu_red", FU.cylinder(c, 0.13, z0 + 0.6, z0 + 0.7, 10))
        add("o3e_v_ofu_red", FU.box(c, ex, ey, 0.3, 0.08, z0 + 0.38, z0 + 0.46))
        h = 0.7
    elif kind == "planter":
        add("o3e_v_ofu_timber", FU.box(c, ex, ey, 1.2, 0.6, z0, z0 + 0.5, top=False))
        add("o3e_v_ofu_soil", FU.box(c, ex, ey, 1.12, 0.52, z0 + 0.4, z0 + 0.45, top=True)[0:3])
        h = 0.5
    elif kind == "picnic_table":
        m = "o3e_v_ofu_stone" if props.get("material") in ("stone", "concrete") else "o3e_v_ofu_timber"
        add(m, FU.box(c, ex, ey, 0.25, 0.25, z0, z0 + 0.7, top=False))
        add(m, FU.box(c, ex, ey, 0.9, 0.9, z0 + 0.7, z0 + 0.76))
        h = 0.76
    else:
        raise OsmFurnitureError(f"unknown kind {kind}")
    w, d = plan_wd(kind, props)
    col = FU._tris(*FU.box(c, ex, ey, w, d, z0, z0 + h)[:2])
    return vis, col


def tri_count(vis):
    return int(sum(len(T) for parts in vis.values() for (P, T, N) in parts))


# ---- other owners --------------------------------------------------------------------------------------------------
def other_claims(rel, furniture=None, furniture_report=None, waterfront=None, waterfront_report=None):
    """-> (claimed {node key: owner}, objects [(owner, family, xy)]) of the release instances, DEMO-13 furniture and
    FELLS-5 waterfront (whichever are present). A claimed key is one another owner's rule takes (built or not)."""
    claimed, objs = {}, []
    rows = [r for r in rel.instances["rows"] if r["class"] in OTHER_FAMILY["release"]]
    if rows:
        a = rel.frame.ecef_q_to_local(np.array([r["anchor_q"] for r in rows], np.int64))
        objs += [("release", OTHER_FAMILY["release"][r["class"]], p[:2]) for r, p in zip(rows, a)]
    if furniture is not None:
        for p in furniture.points:
            if p["rung"] == "osm" and p["kind"] in OTHER_FAMILY["furniture"]:
                claimed.setdefault(p["key"], "furniture")
        for o in (furniture_report or {}).get("objects", []):
            if o["kind"] in OTHER_FAMILY["furniture"]:
                objs.append(("furniture", OTHER_FAMILY["furniture"][o["kind"]], np.asarray(o["xy"], float)))
    if waterfront is not None:
        for it in waterfront.spec.get("points", []):
            if "osm_rule" not in it or it.get("kind") not in OTHER_FAMILY["waterfront"]:
                continue
            for key in sorted(waterfront.osm_nodes):
                tags, xy = waterfront.osm_nodes[key]
                if FU._match(it["osm_rule"], tags) and waterfront._in_scope(xy[None, :])[0]:
                    claimed.setdefault(key, "waterfront")
        for o in (waterfront_report or {}).get("objects", []):
            if o.get("kind") in OTHER_FAMILY["waterfront"] and "xy" in o:
                objs.append(("waterfront", OTHER_FAMILY["waterfront"][o["kind"]], np.asarray(o["xy"], float)))
    return claimed, objs


# ---- the builder ---------------------------------------------------------------------------------------------------
class OsmFurniture:
    def __init__(self, rel, spec_path, lane, s, log=print):
        self.rel, self.log = rel, log
        self.spec = load_spec(spec_path)
        self.lane = np.asarray(lane, np.float64)
        self.s = np.asarray(s, np.float64)
        self.corridor = float(self.spec.get("corridor_m", CORRIDOR_M))
        self.region, self.wgs, self.epsg, label = FU.georef(rel)
        self.report = {"style": STYLE_VERSION, "spec_sha256": self.spec["_digest"], "georef": label,
                       "labels": LABELS, "corridor_m": self.corridor,
                       "sources": {k: {f: v[f] for f in ("sha256", "licence", "attribution") if f in v}
                                   for k, v in sorted(self.spec["sources"].items())}}
        self.nodes, self.ramps, self.rules_hit = [], [], {}
        seen = set()
        for name in sorted(self.spec["_data"]):
            els = sorted((e for e in self.spec["_data"][name].get("elements", [])
                          if e.get("type") == "node" and e.get("tags") and "lon" in e), key=lambda e: int(e["id"]))
            if not els:
                continue
            xy = self.wgs([e["lon"] for e in els], [e["lat"] for e in els])
            for e, p in zip(els, xy):
                key, t = f"node/{e['id']}", e["tags"]
                if key in seen:
                    continue
                seen.add(key)
                if t.get("kerb") in ("lowered", "flush") or t.get("highway") == "crossing":
                    self.ramps.append(p)
                kind, why = classify(t)
                if kind is None:
                    if why:
                        self._hit(f"not drawn: {why}")
                    continue
                self._hit(kind)
                props = {}
                dr = FU._metres(t.get("direction"))
                if dr is not None and dr < 360:
                    props["direction_deg"] = dr
                if kind == "bench":
                    props["backrest"] = t.get("backrest") != "no"
                if kind == "bike_stands":
                    cap = FU._metres(t.get("capacity"))
                    props["hoops"] = int(min(MAX_HOOPS, max(1, (cap or 2) // 2)))
                if kind == "picnic_table" and t.get("material"):
                    props["material"] = str(t["material"])
                if kind == "bollard" and any(t.get(k) == v for k, v in MOTOR_CLOSED):
                    props["closes_carriageway"] = True
                self.nodes.append({"key": key, "kind": kind, "xy": p, "props": props, "src": name})
        self.report["rules_hit"] = dict(sorted(self.rules_hit.items()))
        self.ramps = np.array(self.ramps).reshape(-1, 2)

    def _hit(self, k):
        self.rules_hit[k] = self.rules_hit.get(k, 0) + 1

    def build(self, col, col_mats, claims=({}, [])):
        """Add visual + proxy collision to the collector (after the released collision and the other furniture
        owners are in it). claims = other_claims(...). -> report."""
        from .level import NO_COLLISION_PHYSICS, collision_material_name
        rel = self.rel
        claimed, others = claims
        V, T, phys, _ = rel.collision_soup()             # the delivered floor (not other options' proxies)
        keep = ~np.isin(phys, list(NO_COLLISION_PHYSICS))
        floor_g = CK.Ground(V[T[keep]])
        attrs = {f["feature_id"]: dict(f.get("attributes", []) or []) for f in rel.features()["features"]}
        road_t, bld_t = [], []
        for vm in rel.visual_meshes(rel.instance_feature_ids()):
            C = vm["P"][vm["T"]]
            if vm["class"] == "building":
                bld_t.append(C)
            elif vm["class"] in RL.CARRIAGEWAY_CLASSES and not RL.walk_feature(vm["class"],
                                                                                attrs.get(vm["feature_id"], {})):
                n = np.cross(C[:, 1] - C[:, 0], C[:, 2] - C[:, 0])
                road_t.append(C[n[:, 2] > 0.5 * np.maximum(np.linalg.norm(n, axis=1), 1e-18)])
        g_bld = CK.Ground(np.concatenate(bld_t)) if bld_t else None
        g_road = CK.Ground(np.concatenate(road_t)) if road_t else None
        road_v = np.unique(np.round(np.concatenate(road_t).reshape(-1, 3)[:, :2], 2), axis=0) if road_t else \
            np.zeros((0, 2))
        env = CK.LaneEnvelope(self.lane, self.s, None)
        clear = CK.CLEAR_HALF_W_M + LANE_MARGIN_M
        st, vis, colt, built, placed, dropped, cur = {}, {}, {}, [], [], [], [None]

        def cnt(kind, what):
            st.setdefault(kind, {})[what] = st.get(kind, {}).get(what, 0) + 1
            if what not in ("built", "outside_corridor"):           # every refusal, by node, for review
                dropped.append({"key": cur[0], "kind": kind, "reason": what})

        others = [(o, f, np.asarray(p, float)) for o, f, p in others]
        nodes = sorted(self.nodes, key=lambda n: (ORDER.index(n["kind"]), int(n["key"].split("/")[1])))
        for nd in nodes:
            kind, c, props, key = nd["kind"], nd["xy"], nd["props"], nd["key"]
            cur[0] = key
            fam = FAMILY[kind]
            d, zr, _ = env.distance(c[None, :])
            if d[0] > self.corridor:
                cnt(kind, "outside_corridor")
                continue
            if key in claimed:
                cnt(kind, f"owned_by_{claimed[key]}")
                continue
            dup = [o for o, f, p in others if f == fam and np.linalg.norm(p - c) <= DEDUP_M]
            if dup:
                cnt(kind, f"duplicate_of_{sorted(dup)[0]}")
                continue
            if any(q["family"] == fam and np.linalg.norm(q["xy"] - c) <= SELF_DUP_M for q in placed):
                cnt(kind, "duplicate_node")
                continue
            if "direction_deg" in props:
                a = np.radians(props["direction_deg"])
                u = np.array([np.sin(a), np.cos(a)])
            elif len(road_v):
                dv, kv = CK._nearest(c[None, :], road_v)
                u = (road_v[kv[0]] - c) / max(dv[0], 1e-6) if dv[0] > 1e-3 else np.array([0.0, 1.0])
            else:
                u = np.array([0.0, 1.0])
            pc = plan_corners(kind, c, u, props)
            samples = np.vstack([c[None, :], pc])
            zs = floor_g.floor(samples, zr[0])[0]
            if g_bld is not None:
                rows, zb, _ = g_bld.heights(samples)
                zref = np.where(np.isfinite(zs), zs, zr[0])
                roof = np.zeros(len(samples), bool)
                roof[rows[zb > zref[rows] + BUILDING_Z_M]] = True
                if roof[0]:
                    cnt(kind, "inside_building")
                    continue
                if roof.any():
                    cnt(kind, "overlaps_building")
                    continue
            if not np.isfinite(zs[0]):
                anyz = len(floor_g.heights(c[None, :])[0]) > 0
                cnt(kind, "no_floor" if anyz else "outside_release")
                continue
            if not np.isfinite(zs).all() or np.ptp(zs) > FLOOR_TOL_M:
                cnt(kind, "floor_step")
                continue
            z0 = float(zs.min())
            if g_road is not None and not props.get("closes_carriageway"):
                rows, zz, _ = g_road.heights(samples)
                if (np.abs(zz - z0) < 1.0).any():
                    cnt(kind, "on_carriageway")
                    continue
            if kind != "bollard" and len(self.ramps) and \
                    np.min(np.linalg.norm(self.ramps - c, axis=1)) < RAMP_CLEAR_M:
                cnt(kind, "ramp_keepclear")
                continue
            w, dd = plan_wd(kind, props)
            rad = 0.5 * float(np.hypot(w, dd))
            if d[0] < clear + rad:
                cnt(kind, "lane_envelope")
                continue
            if any(np.linalg.norm(q["xy"] - c) < max(q["rad"], rad) for q in placed):
                cnt(kind, "overlaps_object")
                continue
            v, cc = shape(kind, c, u, z0, props)
            n_t = tri_count(v)
            if n_t > KINDS[kind]["max_tris"] or len(cc) != BOX_COLLISION_TRIS:
                raise OsmFurnitureError(f"{kind}: {n_t} triangles > cap {KINDS[kind]['max_tris']} (design error)")
            for m, parts in v.items():
                vis.setdefault(m, []).extend(parts)
            colt.setdefault(KINDS[kind]["collide"], []).append(cc)
            placed.append({"family": fam, "xy": c, "rad": rad})
            built.append({"kind": kind, "key": key, "xy": [round(float(c[0]), 3), round(float(c[1]), 3)],
                          "z": round(z0, 3), "floor_span_m": round(float(np.ptp(zs)), 3),
                          "lane_dist_m": round(float(d[0]), 2), "yaw_u": [round(float(u[0]), 4), round(float(u[1]), 4)],
                          "plan_m": [round(w, 3), round(dd, 3)], "tris": n_t,
                          "style": ("post-top lantern" if kind == "street_lamp" else kind)})
            cnt(kind, "built")
        # gate (FU2): nothing made here may enter the lane envelope
        vtris = [np.asarray(P)[np.asarray(T)] for parts in vis.values() for (P, T, N) in parts]
        ctris = [c for v in colt.values() for c in v]
        allt = np.concatenate(vtris + ctris) if (vtris or ctris) else np.zeros((0, 3, 3))
        allc = np.concatenate([np.concatenate(v) for v in col.collision.values()])
        g1 = CK.Ground(allc[CK.corridor_filter(allc, self.lane, 12.0)])
        ob = CK.route_obstruction(allt, None, g1, {"lane": self.lane, "s": self.s})
        self.report["lane_clearance"] = {k: v for k, v in ob.items() if k != "hits"}
        self.report["lane_clearance"]["hits"] = ob["hits"][:20]
        if not ob["pass"]:
            raise OsmFurnitureError(f"osm furniture inside the lane envelope: {ob['hits'][:3]}")
        for m in sorted(vis):
            merged = FU._merge(vis[m])
            colour, rough, metal = MATS[m]
            col.mat_info[m] = {"colour": list(colour), "roughness": rough, "metallic": metal, "set": None,
                               "wanted_set": None, "repeat": (1.0, 1.0), "o3e_id": "procedural.osm_furniture",
                               "emissive": False, "double_sided": False}
            col.add_visual(m, *merged)
        ncol = 0
        for gt in sorted(colt):
            name = collision_material_name(gt)
            col_mats[name] = gt
            tris = np.concatenate(colt[gt])
            col.add_collision(name, tris)
            ncol += len(tris)
        self.report["counts"] = {k: dict(sorted(v.items())) for k, v in sorted(st.items())}
        self.report["collision_tris"] = ncol
        self.report["visual_tris"] = int(sum(len(t) for t in vtris))
        self.report["objects"] = built
        self.report["dropped"] = dropped
        self.log(f"osm furniture: {self.report['counts']}")
        return self.report


def readme_lines(r) -> list:
    built = {k: v.get("built", 0) for k, v in r.get("counts", {}).items() if v.get("built")}
    lc = r.get("lane_clearance", {})
    return ["", "## OSM street furniture (FURN-1, opt-in `--osm-furniture`): INVENTED SHAPES",
            "- Positions and types from OpenStreetMap (c) OpenStreetMap contributors, ODbL 1.0, through one tag table "
            "(compiler/adapters/beamng/osm_furniture.py); shapes procedural (INVENTED), sizes ESTIMATES, flat colours; "
            "street lamps are post-top lanterns (lamp_mount tag, else INFERRED); no lights.",
            f"- Drawn: {', '.join(f'{k} {v}' for k, v in sorted(built.items())) or 'nothing'}; objects another owner "
            "(release, --furniture, --waterfront) claims are left to it.",
            f"- One collision box per object ({r.get('collision_tris', 0)} triangles); none inside the lane envelope "
            f"(check: {'pass' if lc.get('pass') else 'FAIL'}); nothing inside buildings or on the carriageway."]
