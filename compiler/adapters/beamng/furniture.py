"""DEMO-13 street furniture and painted details, opt-in `--furniture <spec.json>` (DESIGN.md section 16).

Positions and object types come from open vector data only, through ONE table (`OSM_POINT_RULES`, `OSM_LINE_RULES`,
`BGT_POINT_RULES`, `BGT_LINE_RULES` -> `KINDS`), so the same code serves any OSM area; nothing here is specific to one
city. The Dutch BGT (large-scale topography, CC0) is an optional better rung: where both name the same kind of object
within `DEDUP_M`, the BGT record wins. Shapes are procedural and INVENTED (dimensions are ESTIMATES); positions are
the data's; orientation is the OSM `direction` tag when present, else DEDUCED (front towards the nearest released
road surface).

Invariants (DESIGN.md 16):
  F13-1 Paint is visual only (zebra crossings, manhole covers): flat pieces draped on the delivered collision floor,
        lifted like the release markings; no collision, so paint cannot make a bump.
  F13-2 Collision only for objects a car would hit (`KINDS[...]["collide"]`): closed outward-facing proxies (sides +
        top) added under a declared groundType; never inside the lane envelope: objects closer to the lane path than
        `check.CLEAR_HALF_W_M + LANE_MARGIN_M` + their own radius are not built (counted), and the build then runs
        `check.route_obstruction` on everything this module made and refuses the package on any hit.
  F13-3 Fail closed on inputs: spec kind, every source sha256, parsed as JSON only.
  F13-4 Deterministic: sorted iteration, no randomness.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import numpy as np

from . import check as CK
from . import spec as SP
from . import trees as TR

STYLE_VERSION = "o3e-furniture@1"
SPEC_KIND = "o3e-street-furniture@1"
CORRIDOR_M = 60.0                  # objects are built within this distance of the route lane
PAINT_LIFT_M = 0.02                # = build.MARKING_LIFT_M (release lane markings)
COVER_LIFT_M = 0.015               # manhole covers sit under the paint
LANE_MARGIN_M = 0.3                # extra clearance beyond check.CLEAR_HALF_W_M for anything this module builds
DEDUP_M = 2.0                      # same kind from OSM and BGT within this distance = one object (BGT wins)
MAX_PAINT_DZ_M = 0.15              # a paint piece is not draped across a larger floor jump (kerb, deck edge)
LINE_STEP_M = 0.5
LINE_MAX_DZ_M = 0.4                # a fence/wall is split where the floor jumps more than this between samples
ROAD_WALK_M = 15.0                 # zebra: walk across the carriageway at most this far each side of the node
ZEBRA = {"length_m": 3.0, "stripe_m": 0.5, "gap_m": 0.5, "inset_m": 0.25}   # ESTIMATE (stripes along the road)
ROAD_HIGHWAYS = ("motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential",
                 "living_street", "service", "road", "busway", "motorway_link", "trunk_link", "primary_link",
                 "secondary_link", "tertiary_link")

# visual materials: name -> (linear colour, roughness, metallic). Flat colours; INVENTED appearance.
MATS = {"o3e_v_furn_paint": ((0.80, 0.80, 0.78), 0.6, 0.0),
        "o3e_v_furn_iron": ((0.035, 0.035, 0.035), 0.55, 0.6),
        "o3e_v_furn_dark": ((0.05, 0.055, 0.06), 0.55, 0.4),
        "o3e_v_furn_steel": ((0.30, 0.31, 0.32), 0.45, 0.8),
        "o3e_v_furn_green": ((0.025, 0.07, 0.045), 0.6, 0.2),
        "o3e_v_furn_grey": ((0.22, 0.23, 0.23), 0.7, 0.1),
        "o3e_v_furn_white": ((0.62, 0.63, 0.62), 0.5, 0.0),
        "o3e_v_furn_orange": ((0.85, 0.28, 0.02), 0.5, 0.0),
        "o3e_v_furn_red": ((0.55, 0.03, 0.02), 0.5, 0.0),
        "o3e_v_furn_glass": ((0.04, 0.06, 0.07), 0.08, 0.6),
        "o3e_v_furn_timber": ((0.22, 0.13, 0.06), 0.8, 0.0),
        "o3e_v_furn_brick": ((0.22, 0.09, 0.05), 0.85, 0.0)}

# object kinds: shape, size (w along the road, d towards it, h), materials, collision groundType (None = visual only).
KINDS = {
    "bollard": {"shape": "post", "r": 0.08, "h": 0.9, "mat": "o3e_v_furn_dark", "collide": "METAL"},
    "bin": {"shape": "bin", "r": 0.24, "h": 0.95, "mat": "o3e_v_furn_green", "collide": "METAL"},
    "container_inlet": {"shape": "box", "w": 0.7, "d": 0.7, "h": 1.25, "mat": "o3e_v_furn_grey",
                        "top": "o3e_v_furn_dark", "collide": "METAL"},
    "cabinet": {"shape": "box", "w": 0.9, "d": 0.4, "h": 1.25, "mat": "o3e_v_furn_grey", "collide": "METAL"},
    "post_box": {"shape": "box", "w": 0.45, "d": 0.4, "h": 1.1, "mat": "o3e_v_furn_orange", "collide": "METAL"},
    "ev_charger": {"shape": "box", "w": 0.4, "d": 0.25, "h": 1.45, "mat": "o3e_v_furn_white",
                   "top": "o3e_v_furn_dark", "collide": "METAL"},
    "ticket_machine": {"shape": "box", "w": 0.45, "d": 0.35, "h": 1.55, "mat": "o3e_v_furn_grey",
                       "top": "o3e_v_furn_dark", "collide": "METAL"},
    "bike_locker": {"shape": "box", "w": 2.0, "d": 1.25, "h": 1.35, "mat": "o3e_v_furn_green", "collide": "METAL"},
    "ad_column": {"shape": "column", "r": 0.6, "h": 3.0, "mat": "o3e_v_furn_white", "top": "o3e_v_furn_dark",
                  "collide": "METAL"},
    "shelter": {"shape": "shelter", "w": 4.0, "d": 1.5, "h": 2.5, "mat": "o3e_v_furn_steel",
                "glass": "o3e_v_furn_glass", "collide": "METAL"},
    "stop_pole": {"shape": "sign_pole", "r": 0.04, "h": 2.8, "mat": "o3e_v_furn_steel", "collide": "METAL"},
    "bike_stands": {"shape": "hoops", "w": 0.75, "h": 0.8, "mat": "o3e_v_furn_steel", "collide": "METAL"},
    "picnic_table": {"shape": "box", "w": 1.8, "d": 1.5, "h": 0.75, "mat": "o3e_v_furn_timber", "collide": "WOOD"},
    "hydrant": {"shape": "post", "r": 0.11, "h": 0.75, "mat": "o3e_v_furn_red", "collide": "METAL"},
    "drinking_water": {"shape": "post", "r": 0.12, "h": 1.0, "mat": "o3e_v_furn_dark", "collide": "METAL"},
    "manhole": {"shape": "disc", "r": 0.3, "mat": "o3e_v_furn_iron", "collide": None},
    "fence": {"shape": "fence", "h": 1.1, "mat": "o3e_v_furn_dark", "collide": "METAL"},
    "wall": {"shape": "wall", "h": 1.0, "t": 0.25, "mat": "o3e_v_furn_brick", "collide": "ASPHALT"},
}

# first matching rule wins; a tag value None means "key present, any value"
OSM_POINT_RULES = [
    ({"barrier": "bollard"}, "bollard"),
    ({"amenity": "waste_basket"}, "bin"),
    ({"amenity": "recycling", "recycling_type": "container"}, "container_inlet"),
    ({"amenity": "recycling", "recycling_type": "underground"}, "container_inlet"),
    ({"amenity": "waste_disposal"}, "container_inlet"),
    ({"man_made": "street_cabinet"}, "cabinet"),
    ({"amenity": "post_box"}, "post_box"),
    ({"amenity": "charging_station"}, "ev_charger"),
    ({"amenity": "vending_machine", "vending": "parking_tickets"}, "ticket_machine"),
    ({"amenity": "parking_meter"}, "ticket_machine"),
    ({"advertising": "column"}, "ad_column"),
    ({"amenity": "bicycle_parking", "bicycle_parking": "stands"}, "bike_stands"),
    ({"amenity": "bicycle_parking", "bicycle_parking": "ground_slots"}, "bike_stands"),
    ({"amenity": "bicycle_parking", "bicycle_parking": "lockers"}, "bike_locker"),
    ({"amenity": "bicycle_parking", "bicycle_parking": None}, None),          # other designs: not guessed
    ({"amenity": "bicycle_parking"}, "bike_stands"),                            # untyped: the common design
    ({"amenity": "shelter"}, "shelter"),
    ({"public_transport": "platform", "shelter": "yes"}, "shelter"),
    ({"highway": "bus_stop", "shelter": "yes"}, "shelter"),
    ({"highway": "bus_stop"}, "stop_pole"),
    ({"leisure": "picnic_table"}, "picnic_table"),
    ({"emergency": "fire_hydrant", "fire_hydrant:type": "pillar"}, "hydrant"),
    ({"amenity": "drinking_water"}, "drinking_water"),
]
OSM_LINE_RULES = [({"barrier": "fence"}, "fence"), ({"barrier": "guard_rail"}, "fence"),
                  ({"barrier": "wall"}, "wall")]
OSM_CROSSING_MARKINGS = {"zebra"}  # crossing:markings values (or crossing=zebra) drawn as a zebra
# BGT (IMGeo plus_type; NL only): (collection, plus_type or None for any) -> kind
BGT_POINT_RULES = {("bak", "afvalbak"): "bin", ("bak", "container"): "container_inlet", ("kast", None): "cabinet",
                   ("straatmeubilair", "fietsenkluis"): "bike_locker", ("straatmeubilair", "abri"): "shelter",
                   ("straatmeubilair", "betaalautomaat"): "ticket_machine",
                   ("straatmeubilair", "reclamezuil"): "ad_column", ("straatmeubilair", "bolder"): "bollard",
                   ("straatmeubilair", "fietsenrek"): "bike_stands", ("straatmeubilair", "brievenbus"): "post_box",
                   ("put", None): "manhole"}
BGT_LINE_RULES = {("scheiding_lijn", "hek"): "fence", ("scheiding_lijn", "muur"): "wall"}
LABELS = {"positions": "PUBLISHED (OSM, ODbL / BGT, CC0) open-data points and lines",
          "types": "from the source tag / BGT type through the furniture table",
          "shapes": "INVENTED (procedural); sizes are ESTIMATES",
          "orientation": "OSM direction tag where present, else DEDUCED (front towards the nearest released road)",
          "zebra_width": "DEDUCED (carriageway extent of the released road surface at the crossing node)",
          "zebra_pattern": "ESTIMATE (stripe 0.5 m, gap 0.5 m, 3 m along the road)"}


class FurnitureError(ValueError):
    pass


# ---- spec + sources --------------------------------------------------------------------------------------------------
def load_spec(path) -> dict:
    p = Path(path)
    raw = SP.read_bytes(p)
    doc = SP.parse(raw, p.name)
    if doc.get("kind") != SPEC_KIND:
        raise FurnitureError(f"{p.name}: kind {doc.get('kind')!r}, want {SPEC_KIND}")
    data = {}
    for name, src in sorted(doc.get("sources", {}).items()):
        if src.get("format") not in ("osm-overpass-json", "bgt-geojson"):
            raise FurnitureError(f"source {name}: unknown format {src.get('format')!r}")
        f = Path(src["path"])
        f = f if f.is_absolute() else p.parent / f
        if not f.is_file():
            raise FurnitureError(f"source {name}: {f.name} missing")
        b = SP.read_bytes(f, SP.MAX_SOURCE_BYTES)
        if hashlib.sha256(b).hexdigest() != src.get("sha256"):
            raise FurnitureError(f"source {name}: sha256 mismatch")
        data[name] = SP.parse(b, f"source {name}")
    doc["_data"] = data
    doc["_digest"] = hashlib.sha256(raw).hexdigest()
    return doc


def georef(rel):
    """(region-CRS 2D -> level, WGS 84 lon/lat -> level, horizontal EPSG, label) from the release's own coordinate
    record (fails closed if this machine's geodesy authority does not reproduce it). Any region CRS."""
    from compiler import canon
    from compiler.real import geodesy as G
    import pyproj
    man = json.loads((rel.dir / "manifest.json").read_text())
    rec = man.get("config", {}).get("coordinate_conversion")
    if not rec:
        raise FurnitureError("release manifest lacks config.coordinate_conversion")
    cv = G.Converter(rec["profile"])
    if canon.digest_obj(cv.record) != canon.digest_obj(rec):
        raise FurnitureError("this machine's geodesy record differs from the release's coordinate_conversion record")
    crs = pyproj.CRS(str(rec["source_crs"]).split(" ")[0])
    horiz = crs.sub_crs_list[0] if crs.is_compound else crs
    epsg = horiz.to_epsg()
    to_reg = G.Wgs84ToRegion(epsg)
    frame = rel.frame

    def region(x, y):
        x, y = np.asarray(x, np.float64), np.asarray(y, np.float64)
        return frame.ecef_q_to_local(cv.to_ecef_q(np.stack([x, y, np.zeros(len(x))], axis=1)))[:, :2]

    def wgs(lon, lat):
        return region(*to_reg(lon, lat))

    return region, wgs, epsg, f"{rec['profile']} record {canon.hex_of(canon.digest_obj(rec))[:16]}; OSM: {to_reg.record['label']}"


def _match(rule, tags):
    return all((k in tags) if v is None else tags.get(k) == v for k, v in rule.items())


def osm_kind(tags, rules=OSM_POINT_RULES):
    for rule, kind in rules:
        if _match(rule, tags):
            return kind, rule
    return None, None


def _metres(v):
    m = re.fullmatch(r"\s*([0-9]+(?:\.[0-9]+)?)\s*(m)?\s*", str(v)) if v is not None else None
    return float(m.group(1)) if m else None


def _bgt_current(feats):
    """Current BGT records (eind_registratie null, status bestaand when present), one per lokaal_id (latest)."""
    best = {}
    for f in feats:
        p = f.get("properties") or {}
        if p.get("eind_registratie") is not None or p.get("status", "bestaand") != "bestaand":
            continue
        k = p.get("lokaal_id") or json.dumps(f.get("geometry"), sort_keys=True)
        key = (str(p.get("tijdstip_registratie") or ""), str(p.get("version") or ""))
        if k not in best or key > best[k][0]:
            best[k] = (key, f)
    return [best[k][1] for k in sorted(best)]


# ---- geometry builders: each returns {material: [(P, T, N)]} visual and a list of collision tris (k,3,3) -----------
def _frame2(yaw_u):
    """Object axes from the front direction u (unit 2D, towards the road): ex along the road, ey = u."""
    u = np.asarray(yaw_u, np.float64)
    return np.array([u[1], -u[0]]), u


def box(c, ex, ey, w, d, z0, z1, top=True):
    """Box centred at c (2D) with axes ex (w) and ey (d), z0..z1. -> (P, T, N) visual sides + top (outward faces) and
    collision tris (sides + top, outward winding)."""
    ex, ey = np.asarray(ex, float), np.asarray(ey, float)
    hw, hd = w / 2.0, d / 2.0
    corners = [c - ex * hw - ey * hd, c + ex * hw - ey * hd, c + ex * hw + ey * hd, c - ex * hw + ey * hd]   # CCW
    P, T, N = [], [], []
    for i in range(4):
        a, b = corners[i], corners[(i + 1) % 4]
        n2 = np.array([b[1] - a[1], -(b[0] - a[0])])
        n2 = n2 / max(np.linalg.norm(n2), 1e-12)
        k = len(P)
        P += [[a[0], a[1], z0], [b[0], b[1], z0], [b[0], b[1], z1], [a[0], a[1], z1]]
        N += [[n2[0], n2[1], 0.0]] * 4
        T += [[k, k + 1, k + 2], [k, k + 2, k + 3]]
    if top:
        k = len(P)
        P += [[q[0], q[1], z1] for q in corners]
        N += [[0.0, 0.0, 1.0]] * 4
        T += [[k, k + 1, k + 2], [k, k + 2, k + 3]]
    P, T, N = np.array(P), np.array(T, np.int64), np.array(N)
    return P, T, N


def cylinder(c, r, z0, z1, sides=12, top=True):
    ang = np.linspace(0.0, 2 * np.pi, sides, endpoint=False)
    ring = np.stack([np.cos(ang), np.sin(ang)], axis=1)
    P, T, N = [], [], []
    for i in range(sides):
        j = (i + 1) % sides
        a, b = c + r * ring[i], c + r * ring[j]
        k = len(P)
        P += [[a[0], a[1], z0], [b[0], b[1], z0], [b[0], b[1], z1], [a[0], a[1], z1]]
        ni, nj = [ring[i][0], ring[i][1], 0.0], [ring[j][0], ring[j][1], 0.0]
        N += [ni, nj, nj, ni]
        T += [[k, k + 1, k + 2], [k, k + 2, k + 3]]
    if top:
        k = len(P)
        P += [[c[0], c[1], z1]] + [[c[0] + r * q[0], c[1] + r * q[1], z1] for q in ring]
        N += [[0.0, 0.0, 1.0]] * (sides + 1)
        T += [[k, k + 1 + i, k + 1 + (i + 1) % sides] for i in range(sides)]
    return np.array(P), np.array(T, np.int64), np.array(N)


def disc(c, r, zfun, lift, sides=16):
    """Flat disc draped on the floor: zfun(xy (n,2)) -> z (n,) or nan."""
    ang = np.linspace(0.0, 2 * np.pi, sides, endpoint=False)
    xy = np.concatenate([[c], c + r * np.stack([np.cos(ang), np.sin(ang)], axis=1)])
    z = zfun(xy)
    if not np.isfinite(z).all() or np.ptp(z) > MAX_PAINT_DZ_M:
        return None
    P = np.column_stack([xy, z + lift])
    T = np.array([[0, 1 + i, 1 + (i + 1) % sides] for i in range(sides)], np.int64)
    return P, T, np.tile([0.0, 0.0, 1.0], (len(P), 1))


def quad_strip(A, B, zfun, lift):
    """Flat strip between two parallel 2D polylines A, B (same length) draped on the floor; None if a jump."""
    xy = np.concatenate([A, B])
    z = zfun(xy)
    if not np.isfinite(z).all() or np.ptp(z) > MAX_PAINT_DZ_M:
        return None
    n = len(A)
    P = np.column_stack([xy, z + lift])
    i = np.arange(n - 1)
    T = np.concatenate([np.stack([i, i + 1, n + i], axis=1), np.stack([n + i, i + 1, n + i + 1], axis=1)])
    a, b, c = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
    flip = np.cross(b - a, c - a)[:, 2] < 0
    T[flip] = T[flip][:, ::-1]
    return P, T, np.tile([0.0, 0.0, 1.0], (len(P), 1))


def _tris(P, T):
    return P[T]


def _merge(parts):
    parts = [p for p in parts if p is not None and len(p[1])]
    if not parts:
        return None
    o = np.cumsum([0] + [len(p[0]) for p in parts])[:-1]
    return (np.concatenate([p[0] for p in parts]), np.concatenate([p[1] + k for p, k in zip(parts, o)]),
            np.concatenate([p[2] for p in parts]))


def point_object(kind, c, u, z0, props=None):
    """-> (visual {material: [(P, T, N)]}, collision tris (k,3,3) or empty). c 2D, u unit front (towards road)."""
    K = KINDS[kind]
    ex, ey = _frame2(u)
    vis, colp = {}, []
    add = lambda m, part: vis.setdefault(m, []).append(part)
    sh = K["shape"]
    if sh == "post":
        p = cylinder(c, K["r"], z0, z0 + K["h"], 10)
        add(K["mat"], p)
        colp.append(_tris(*box(c, ex, ey, 2 * K["r"], 2 * K["r"], z0, z0 + K["h"])[:2]))
    elif sh == "bin":
        add(K["mat"], cylinder(c, K["r"], z0 + 0.25, z0 + K["h"], 12))
        add("o3e_v_furn_dark", cylinder(c, 0.05, z0, z0 + 0.25, 6, top=False))
        colp.append(_tris(*box(c, ex, ey, 2 * K["r"], 2 * K["r"], z0, z0 + K["h"])[:2]))
    elif sh == "box":
        h = K["h"]
        p = box(c, ex, ey, K["w"], K["d"], z0, z0 + h, top="top" not in K)
        add(K["mat"], p)
        if "top" in K:
            add(K["top"], box(c, ex, ey, K["w"] + 0.04, K["d"] + 0.04, z0 + h, z0 + h + 0.05))
        colp.append(_tris(*box(c, ex, ey, K["w"], K["d"], z0, z0 + h + (0.05 if "top" in K else 0.0))[:2]))
    elif sh == "column":
        add(K["mat"], cylinder(c, K["r"], z0, z0 + K["h"], 20, top=False))
        add(K["top"], cylinder(c, K["r"] + 0.08, z0 + K["h"], z0 + K["h"] + 0.25, 20))
        colp.append(_tris(*box(c, ex, ey, 2 * K["r"], 2 * K["r"], z0, z0 + K["h"] + 0.25)[:2]))
    elif sh == "sign_pole":
        add(K["mat"], cylinder(c, K["r"], z0, z0 + K["h"], 8))
        add("o3e_v_furn_white", box(c + ey * 0.06, ex, ey, 0.45, 0.03, z0 + K["h"] - 0.75, z0 + K["h"]))
        colp.append(_tris(*box(c, ex, ey, 2 * K["r"], 2 * K["r"], z0, z0 + K["h"])[:2]))
    elif sh == "shelter":
        w, d, h = K["w"], K["d"], K["h"]
        for sx in (-1, 1):
            for sy in (-1, 1):
                q = c + ex * sx * (w / 2 - 0.05) + ey * sy * (d / 2 - 0.05)
                add(K["mat"], box(q, ex, ey, 0.08, 0.08, z0, z0 + h))
        add(K["mat"], box(c, ex, ey, w + 0.2, d + 0.2, z0 + h, z0 + h + 0.12))                        # roof
        back = c - ey * (d / 2 - 0.05)
        add(K["glass"], box(back, ex, ey, w - 0.1, 0.02, z0 + 0.1, z0 + h - 0.05, top=False))         # back glass
        for sx in (-1, 1):                                                                              # side glass
            add(K["glass"], box(c + ex * sx * (w / 2 - 0.05), ex, ey, 0.02, d - 0.1, z0 + 0.1, z0 + h - 0.05,
                                top=False))
        add("o3e_v_furn_timber", box(back + ey * 0.3, ex, ey, w * 0.6, 0.35, z0 + 0.42, z0 + 0.47))      # bench
        colp.append(_tris(*box(back, ex, ey, w, 0.1, z0, z0 + h)[:2]))
        for sx in (-1, 1):
            colp.append(_tris(*box(c + ex * sx * (w / 2 - 0.05), ex, ey, 0.1, d, z0, z0 + h)[:2]))
    elif sh == "hoops":
        n = int((props or {}).get("count", 5))
        for i in range(n):
            q = c + ex * (i - (n - 1) / 2) * K["w"]
            a, b = q - ey * 0.35, q + ey * 0.35
            for p0, p1 in ((a, a), (b, b)):
                add(K["mat"], TR._tube([p0[0], p0[1], z0], [p1[0], p1[1], z0 + K["h"]], 0.025, 0.025, 6, 1.0)[:3])
            add(K["mat"], TR._tube([a[0], a[1], z0 + K["h"]], [b[0], b[1], z0 + K["h"]], 0.025, 0.025, 6, 1.0)[:3])
        colp.append(_tris(*box(c, ex, ey, n * K["w"], 0.75, z0, z0 + K["h"])[:2]))
    elif sh == "disc":
        raise FurnitureError("disc kinds are paint (built by Furniture.paint)")
    else:
        raise FurnitureError(f"unknown shape {sh}")
    col = np.concatenate(colp) if (colp and K["collide"]) else np.zeros((0, 3, 3))
    return vis, col


def line_object(kind, C, z, h=None):
    """Fence or wall along a 2D polyline C (n,2) with floor z (n,). -> (visual dict, collision tris)."""
    K = KINDS[kind]
    h = h or K["h"]
    vis, colp = {}, []
    add = lambda m, part: vis.setdefault(m, []).append(part)
    for i in range(len(C) - 1):
        a, b = C[i], C[i + 1]
        L = float(np.linalg.norm(b - a))
        if L < 1e-3:
            continue
        ex = (b - a) / L
        ey = np.array([-ex[1], ex[0]])
        m = (a + b) / 2
        zlo, zhi = min(z[i], z[i + 1]), max(z[i], z[i + 1])
        if kind == "wall":
            add(K["mat"], box(m, ex, ey, L + 0.02, K["t"], zlo - 0.1, zhi + h))
            colp.append(_tris(*box(m, ex, ey, L, K["t"], zlo - 0.1, zhi + h)[:2]))
            continue
        for zz in (zhi + h - 0.04, zlo + 0.12):                                    # top and bottom rails
            add(K["mat"], box(m, ex, ey, L, 0.04, zz, zz + 0.04))
        nb = max(1, int(L / 0.15))
        for k in range(nb):                                                          # bars (two crossed quads)
            q = a + ex * (k + 0.5) * L / nb
            zq = z[i] + (z[i + 1] - z[i]) * (k + 0.5) / nb
            for e in (ex, ey):
                P = np.array([[*(q - e * 0.008), zq], [*(q + e * 0.008), zq], [*(q + e * 0.008), zq + h],
                              [*(q - e * 0.008), zq + h]])
                nn = np.array([-e[1], e[0], 0.0])
                add(K["mat"], (np.concatenate([P, P]), np.array([[0, 1, 2], [0, 2, 3], [4, 6, 5], [4, 7, 6]]),
                               np.concatenate([np.tile(nn, (4, 1)), np.tile(-nn, (4, 1))])))
        add(K["mat"], box(a, ex, ey, 0.06, 0.06, z[i] - 0.05, z[i] + h + 0.02))        # post at each vertex
        colp.append(_tris(*box(m, ex, ey, L, 0.06, zlo, zhi + h)[:2]))
    if len(C):
        add(K["mat"], box(C[-1], np.array([1.0, 0.0]), np.array([0.0, 1.0]), 0.06, 0.06, z[-1] - 0.05,
                          z[-1] + h + 0.02))
    col = np.concatenate(colp) if (colp and K["collide"]) else np.zeros((0, 3, 3))
    return vis, col


def resample2(P, step):
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    if s[-1] < 1e-6:
        return P[:1].copy()
    n = max(2, int(np.ceil(s[-1] / step)) + 1)
    ss = np.linspace(0.0, s[-1], n)
    return np.stack([np.interp(ss, s, P[:, 0]), np.interp(ss, s, P[:, 1])], axis=1)


# ---- the builder -----------------------------------------------------------------------------------------------------
class Furniture:
    def __init__(self, rel, spec_path, lane, s, log=print):
        self.rel = rel
        self.spec = load_spec(spec_path)
        self.lane = np.asarray(lane, np.float64)
        self.s = np.asarray(s, np.float64)
        self.log = log
        self.corridor = float(self.spec.get("corridor_m", CORRIDOR_M))
        self.region, self.wgs, self.epsg, label = georef(rel)
        self.report = {"style": STYLE_VERSION, "spec_sha256": self.spec["_digest"], "georef": label,
                       "labels": LABELS, "corridor_m": self.corridor,
                       "sources": {k: {f: v[f] for f in ("format", "collection", "sha256", "licence", "attribution")
                                       if f in v} for k, v in sorted(self.spec.get("sources", {}).items())}}
        self.points, self.lines, self.crossings, self.road_ways = [], [], [], []      # see _read_*
        self.rules_hit = {}
        for name, src in sorted(self.spec.get("sources", {}).items()):
            d = self.spec["_data"][name]
            if src["format"] == "osm-overpass-json":
                self._read_osm(name, d)
            elif self.epsg != 28992:
                self.report.setdefault("skipped_sources", []).append(f"{name}: BGT needs an RD New release")
            else:
                self._read_bgt(name, src.get("collection", ""), d)
        self.report["rules_hit"] = dict(sorted(self.rules_hit.items()))

    def _hit(self, key):
        self.rules_hit[key] = self.rules_hit.get(key, 0) + 1

    def _read_osm(self, name, d):
        els = sorted(d.get("elements", []), key=lambda e: (e.get("type", ""), int(e.get("id", 0))))
        nodes = [e for e in els if e.get("type") == "node" and e.get("tags")]
        if nodes:
            xy = self.wgs([e["lon"] for e in nodes], [e["lat"] for e in nodes])
            for e, p in zip(nodes, xy):
                t = e["tags"]
                if t.get("highway") == "crossing" or t.get("railway") == "crossing":
                    mk = t.get("crossing:markings") or ("zebra" if t.get("crossing") == "zebra" else None)
                    if t.get("highway") == "crossing" and mk in OSM_CROSSING_MARKINGS:
                        self.crossings.append({"src": name, "key": f"node/{e['id']}", "xy": p, "marking": mk,
                                               "lonlat": (e["lon"], e["lat"])})
                        self._hit(f"osm:highway=crossing+{mk}->zebra")
                    continue
                kind, rule = osm_kind(t)
                if kind is None:
                    if rule is not None:
                        self._hit("osm:" + ",".join(f"{k}={v or '*'}" for k, v in rule.items()) + "->not drawn")
                    continue
                self._hit("osm:" + ",".join(f"{k}={v or '*'}" for k, v in rule.items()) + "->" + kind)
                props = {}
                dr = _metres(t.get("direction"))
                if dr is not None and dr < 360:
                    props["direction_deg"] = dr
                cap = _metres(t.get("capacity"))
                if kind == "bike_stands":
                    props["count"] = int(min(10, max(1, (cap or 10) // 2)))
                self.points.append({"src": name, "rung": "osm", "key": f"node/{e['id']}", "kind": kind, "xy": p,
                                    "props": props})
        for e in els:
            if e.get("type") != "way" or not e.get("tags") or not e.get("geometry"):
                continue
            t = e["tags"]
            g = [q for q in e["geometry"] if q]
            if len(g) < 2:
                continue
            ll = np.array([(q["lon"], q["lat"]) for q in g])
            if t.get("highway") in ROAD_HIGHWAYS:
                self.road_ways.append((ll, self.wgs(ll[:, 0], ll[:, 1])))
            kind, rule = osm_kind(t, OSM_LINE_RULES)
            if kind is None:
                continue
            self._hit("osm-way:" + ",".join(f"{k}={v}" for k, v in rule.items()) + "->" + kind)
            self.lines.append({"src": name, "rung": "osm", "key": f"way/{e['id']}", "kind": kind,
                               "xy": self.wgs(ll[:, 0], ll[:, 1]), "h": _metres(t.get("height"))})

    def _read_bgt(self, name, coll, d):
        for f in _bgt_current(d.get("features", [])):
            p = f.get("properties") or {}
            g = f.get("geometry") or {}
            typ = p.get("plus_type") or p.get("type")
            kind = BGT_POINT_RULES.get((coll, typ), BGT_POINT_RULES.get((coll, None)))
            lkind = BGT_LINE_RULES.get((coll, typ))
            key = str(p.get("lokaal_id"))
            if kind and g.get("type") == "Point":
                c = np.asarray(g["coordinates"], np.float64)[:2]
                self._hit(f"bgt:{coll}/{typ}->{kind}")
                self.points.append({"src": name, "rung": "bgt", "key": key, "kind": kind,
                                    "xy": self.region([c[0]], [c[1]])[0], "props": {}})
            elif lkind and g.get("type") in ("LineString", "MultiLineString"):
                parts = [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]
                self._hit(f"bgt:{coll}/{typ}->{lkind}")
                for k, c in enumerate(parts):
                    a = np.asarray(c, np.float64)[:, :2]
                    if len(a) >= 2:
                        self.lines.append({"src": name, "rung": "bgt", "key": f"{key}#{k}", "kind": lkind,
                                           "xy": self.region(a[:, 0], a[:, 1]), "h": None})
            elif typ is not None:
                self._hit(f"bgt:{coll}/{typ}->not in table")

    # ---- build -------------------------------------------------------------------------------------------------------
    def build(self, col, col_mats):
        """Add visual and collision geometry to the collector `col` (build.Collector, after the released collision is
        in it); `col_mats` is build.py's collision material name -> groundType dict. -> report."""
        from .level import collision_material_name
        from .route import resample
        rel = self.rel
        L, _ = resample(self.lane, self.s, CK.CLEAR_LANE_STEP_M)
        allc = np.concatenate([np.concatenate(v) for v in col.collision.values()])
        ground = CK.Ground(allc[CK.corridor_filter(allc, self.lane, self.corridor + 10.0)])
        road_t, bld_t, road_asph = [], [], []
        for vm in rel.visual_meshes():
            if vm["class"] in ("road", "building"):
                tri = vm["P"][vm["T"]]
                (road_t if vm["class"] == "road" else bld_t).append(tri)
                if vm["class"] == "road":
                    road_asph.append(np.full(len(tri), vm["material"] == "o3e.mat.asphalt"))
        road = CK.Ground(np.concatenate(road_t)) if road_t else None
        asph = np.concatenate(road_asph) if road_asph else np.zeros(0, bool)
        bld = CK.Ground(np.concatenate(bld_t)) if bld_t else None
        road_v = np.unique(np.round(np.concatenate(road_t).reshape(-1, 3)[:, :2], 2), axis=0) if road_t else \
            np.zeros((0, 2))
        clear = CK.CLEAR_HALF_W_M + LANE_MARGIN_M

        def lane_d(xy):
            d, k = CK._nearest(np.asarray(xy, float).reshape(-1, 2), L[:, :2])
            return d, L[k, 2]

        def floor(xy, zr):
            return ground.floor(np.asarray(xy, float).reshape(-1, 2), zr)[0]

        st = {}
        cnt = lambda kind, what: st.setdefault(kind, {}).__setitem__(what, st.get(kind, {}).get(what, 0) + 1)
        vis, colt = {}, {}

        def emit(v, c, kind):
            for m, parts in v.items():
                vis.setdefault(m, []).extend(parts)
            if len(c):
                gt = KINDS[kind]["collide"]
                colt.setdefault(gt, []).append(c)

        # points: corridor, dedupe (BGT rung wins), floor, building, carriageway, lane envelope
        pts = [p for p in self.points if lane_d(p["xy"])[0][0] <= self.corridor]
        pts.sort(key=lambda p: (p["kind"], 0 if p["rung"] == "bgt" else 1, p["src"], p["key"]))
        kept = []
        for p in pts:
            if any(q["kind"] == p["kind"] and q["rung"] != p["rung"] and np.linalg.norm(q["xy"] - p["xy"]) <= DEDUP_M
                   for q in kept):
                cnt(p["kind"], "duplicate_of_better_rung")
                continue
            kept.append(p)
        built = []
        for p in kept:
            kind, K, c = p["kind"], KINDS[p["kind"]], p["xy"]
            d, zr = lane_d(c)
            z = floor(c, zr[0])[0]
            if not np.isfinite(z):
                cnt(kind, "no_floor")
                continue
            if bld is not None:
                rows, zb, _ = bld.heights(c[None, :])
                if (zb > z + 0.3).any():
                    cnt(kind, "under_building")
                    continue
            if kind == "manhole":
                part = disc(c, K["r"], lambda xy: floor(xy, z), COVER_LIFT_M)
                if part is None:
                    cnt(kind, "floor_jump")
                    continue
                vis.setdefault(K["mat"], []).append(part)
                cnt(kind, "built")
                continue
            rad = 0.5 * float(np.hypot(K.get("w", 2 * K.get("r", 0.2)), K.get("d", 2 * K.get("r", 0.2))))
            if kind == "bike_stands":
                rad = 0.5 * float(np.hypot(p["props"].get("count", 5) * K["w"], 0.75))
            if d[0] < clear + rad:
                cnt(kind, "lane_envelope")
                continue
            if K["collide"] and road is not None:
                _, _, tri = road.heights(c[None, :])
                if len(tri) and asph[tri].any():
                    cnt(kind, "on_asphalt_carriageway")
                    continue
            if "direction_deg" in p["props"]:
                a = np.radians(p["props"]["direction_deg"])
                u = np.array([np.sin(a), np.cos(a)])
            elif len(road_v):
                dv, kv = CK._nearest(c[None, :], road_v)
                u = (road_v[kv[0]] - c) / max(dv[0], 1e-6) if dv[0] > 1e-3 else np.array([0.0, 1.0])
            else:
                u = np.array([0.0, 1.0])
            v, cc = point_object(kind, c, u, z, p["props"])
            emit(v, cc, kind)
            built.append({"kind": kind, "key": p["key"], "rung": p["rung"], "xy": [round(float(c[0]), 2),
                                                                                     round(float(c[1]), 2)],
                          "z": round(float(z), 3), "lane_dist_m": round(float(d[0]), 2)})
            cnt(kind, "built")
        # zebra crossings (paint)
        zebras = self._zebras(road, floor, lane_d, cnt)
        for part in zebras:
            vis.setdefault("o3e_v_furn_paint", []).append(part)
        # lines: corridor, clip the lane envelope, drape, split at jumps
        for ln in sorted(self.lines, key=lambda l: (l["kind"], l["rung"], l["src"], l["key"])):
            kind = ln["kind"]
            C = resample2(ln["xy"], LINE_STEP_M)
            d, zr = lane_d(C)
            ok = (d <= self.corridor) & (d >= clear + KINDS[kind].get("t", 0.06))
            if not ok.any():
                cnt(kind, "outside_corridor" if (d > self.corridor).all() else "lane_envelope")
                continue
            z, _, _ = CK.sample_line(ground, np.column_stack([C, np.zeros(len(C))]), float(zr[np.argmax(ok)]))
            if bld is not None:
                rows, zb, _ = bld.heights(C)
                under = np.zeros(len(C), bool)
                under[rows[zb > np.nan_to_num(z[rows], nan=-1e9) + 0.3]] = True
                ok &= ~under
            ok &= np.isfinite(z)
            jump = np.abs(np.diff(np.where(np.isfinite(z), z, 0.0))) > LINE_MAX_DZ_M
            idx = np.nonzero(ok)[0]
            pieces = 0
            for run in np.split(idx, np.nonzero((np.diff(idx) > 1) | jump[idx[:-1]])[0] + 1) if len(idx) else []:
                if len(run) < 2:
                    continue
                v, cc = line_object(kind, C[run], z[run], ln["h"])
                emit(v, cc, kind)
                pieces += 1
            cnt(kind, "built" if pieces else "no_floor")
            if pieces:
                cnt(kind, "pieces_" + ln["rung"])
        # gate: nothing this module made may enter the lane envelope (F13-2)
        vtris = [np.asarray(P)[np.asarray(T)] for parts in vis.values() for (P, T, N) in parts]
        ctris = [c for v in colt.values() for c in v]
        allt = np.concatenate(vtris + ctris) if (vtris or ctris) else np.zeros((0, 3, 3))
        g1 = CK.Ground(allc[CK.corridor_filter(allc, self.lane, 12.0)])
        ob = CK.route_obstruction(allt, None, g1, {"lane": self.lane, "s": self.s})
        self.report["lane_clearance"] = {k: v for k, v in ob.items() if k != "hits"}
        self.report["lane_clearance"]["hits"] = ob["hits"][:20]
        if not ob["pass"]:
            raise FurnitureError(f"furniture geometry inside the lane envelope: {ob['hits'][:3]}")
        for m in sorted(vis):
            merged = _merge(vis[m])
            colour, rough, metal = MATS[m]
            col.mat_info[m] = {"colour": list(colour), "roughness": rough, "metallic": metal, "set": None,
                               "wanted_set": None, "repeat": (1.0, 1.0), "o3e_id": "procedural.furniture",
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
        self.report["zebra_stripes"] = len(zebras)
        self.report["collision_tris"] = ncol
        self.report["visual_tris"] = int(sum(len(t) for t in vtris))
        self.report["objects"] = built
        self.log(f"furniture: {self.report['counts']}")
        return self.report

    def _zebras(self, road, floor, lane_d, cnt):
        out = []
        if road is None:
            return out
        Z = dict(ZEBRA, **self.spec.get("zebra", {}))
        for cr in sorted(self.crossings, key=lambda c: (c["src"], c["key"])):
            p = cr["xy"]
            if lane_d(p)[0][0] > self.corridor:
                continue
            t = None
            for ll, xy in self.road_ways:
                hit = np.nonzero(np.abs(ll - np.asarray(cr["lonlat"])).max(axis=1) < 1e-9)[0]
                if len(hit):
                    i = int(hit[0])
                    a, b = xy[max(i - 1, 0)], xy[min(i + 1, len(xy) - 1)]
                    if np.linalg.norm(b - a) > 1e-6:
                        t = (b - a) / np.linalg.norm(b - a)
                        break
            if t is None:
                cnt("zebra", "no_road_way")
                continue
            n = np.array([-t[1], t[0]])
            steps = np.arange(0.0, ROAD_WALK_M + 1e-9, 0.1)
            ext = []
            for sg in (1.0, -1.0):
                q = p + np.outer(sg * steps, n)
                rows, _, _ = road.heights(q)
                inside = np.zeros(len(q), bool)
                inside[rows] = True
                if not inside[0]:
                    ext = None
                    break
                k = int(np.argmin(inside)) if not inside.all() else len(q)
                ext.append(steps[k - 1])
            if ext is None:
                cnt("zebra", "node_not_on_road_surface")
                continue
            lo, hi = -ext[1] + Z["inset_m"], ext[0] - Z["inset_m"]
            W = hi - lo
            pitch = Z["stripe_m"] + Z["gap_m"]
            k = int((W + Z["gap_m"]) // pitch)
            if k < 2:
                cnt("zebra", "road_too_narrow")
                continue
            start = lo + (W - (k * pitch - Z["gap_m"])) / 2
            zr = lane_d(p)[1][0]
            z0 = floor(p, zr)[0]
            if not np.isfinite(z0):
                cnt("zebra", "no_floor")
                continue
            along = np.linspace(-Z["length_m"] / 2, Z["length_m"] / 2, int(np.ceil(Z["length_m"] / 0.5)) + 1)
            made = 0
            for j in range(k):
                o0 = start + j * pitch
                A = p + np.outer(along, t) + n * o0
                B = p + np.outer(along, t) + n * (o0 + Z["stripe_m"])
                part = quad_strip(A, B, lambda xy: floor(xy, z0), PAINT_LIFT_M)
                if part is not None:
                    out.append(part)
                    made += 1
            cnt("zebra", "built" if made else "floor_jump")
        return out


def readme_lines(r) -> list:
    built = {k: v.get("built", 0) for k, v in r.get("counts", {}).items() if v.get("built")}
    lc = r.get("lane_clearance", {})
    return ["", "## Street furniture and painted crossings (DEMO-13, opt-in `--furniture`): INVENTED SHAPES",
            "- Positions and types from open data: OpenStreetMap (c) OpenStreetMap contributors, ODbL 1.0; and where "
            "declared the Dutch BGT (Kadaster / PDOK, CC0 1.0). Mapped through one tag/type table "
            "(compiler/adapters/beamng/furniture.py); shapes are procedural (INVENTED), sizes ESTIMATES; orientation "
            "from the OSM direction tag, else towards the nearest road (DEDUCED).",
            f"- Drawn: {', '.join(f'{k} {v}' for k, v in sorted(built.items())) or 'nothing'}; "
            f"{r.get('zebra_stripes', 0)} zebra stripes (crossing width from the released road surface, DEDUCED).",
            "- Paint (zebras, manhole covers) is visual only and cannot make a bump. Collision proxies only for "
            f"objects a car would hit ({r.get('collision_tris', 0)} triangles); none inside the lane envelope "
            f"(check: {'pass' if lc.get('pass') else 'FAIL'}).",
            "- Not drawn: anything the table does not name (counts per rule in build_report.json "
            "`furniture.rules_hit`), objects under a building or with no floor, and objects too close to the lane."]
