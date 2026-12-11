#!/usr/bin/env python3
"""CV-8: deterministic roof / pavement colour FACTS from clean aerial pixels near known geometry.

Pre-registration: research/places/cv8/PREREG.md (parameters in section 2 are fixed there; change = amendment).
Method follows BeamNG.Earth (roofs: median of clean cells inside the footprint inset 1 m; roads: median of clean pavement
cells under the road mask, markings / shadow / greenery / saturated cells rejected). No pixel leaves this tool: the output is a
canonical JSON of integer quantised colours (steps of 0.02, 0..50) + integer clean area, sha256 pinned. No random state.

Run with the project python that has numpy, PIL, shapely (<data>/envs/py/bin/python):
  colour_facts.py --place fells --source md   --out out/cv8/facts/fells_md.json
  colour_facts.py --place fells --source naip --out out/cv8/facts/fells_naip.json
  colour_facts.py --place rotterdam --source pdok --out out/cv8/facts/rot_pdok.json
The exclusion zone (privacy) is read from --exclude-wkt (+ --exclude-buffer m); features touching it get no fact.
"""
import argparse, hashlib, json, os, sys
import numpy as np
import shapely
from PIL import Image, ImageDraw

SCHEMA = "o3e_colour_facts_v1"
DATA = os.environ.get("O3E_DATA", os.path.expanduser("~/open3dearth-data"))
STEP = 0.02
P = dict(  # ESTIMATES from the BeamNG.Earth description, not tuned (PREREG section 2)
    roof_inset_m=1.0, roof_min_area_m2=6.0, roof_min_building_m2=25.0, roof_y_min=40.0, roof_gi_max=8.0,
    road_erode_m=1.0, road_y_min=30.0, road_gi_max=8.0, road_chroma_max=45.0, road_lo=0.6, road_hi=1.5,
    road_min_area_m2=6.0, road_min_len_m=15.0, walk_half_m=0.9, walk_min_len_m=10.0, walk_min_len_bld_m=1.0,
    bld_clear_road_m=3.0, bld_clear_walk_m=1.0,
)
HALF = {"primary": 6.0, "secondary": 5.0, "tertiary": 4.0, "tertiary_link": 4.0, "residential": 3.5, "unclassified": 3.5}
WALKS = ("footway", "path", "cycleway", "pedestrian")


# ---------------------------------------------------------------- raster
class Raster:
    """rgb: (ny, nx, 3) float32 cell colours (cast limited); row 0 = north edge y1; cell centres at x0+(c+.5)*cell."""
    def __init__(self, rgb, x0, y1, cell, name):
        self.rgb, self.x0, self.y1, self.cell, self.name = rgb, x0, y1, cell, name
        self.ny, self.nx = rgb.shape[:2]

    def covers(self, geom):
        """True when geom's bounding box lies inside the raster extent (features cut by the image edge are not eligible)."""
        x0, y0, x1, y1 = geom.bounds
        return x0 >= self.x0 and x1 <= self.x0 + self.nx * self.cell and y0 >= self.y1 - self.ny * self.cell and y1 <= self.y1

    def cells(self, geom):
        """cell centres (cx, cy) and colours inside geom (centre-sample, PIL polygon fill)."""
        if geom is None or geom.is_empty:
            return np.zeros(0), np.zeros(0), np.zeros((0, 3), np.float32)
        x0, y0, x1, y1 = geom.bounds
        c0 = int(np.floor((x0 - self.x0) / self.cell)) - 1; c1 = int(np.ceil((x1 - self.x0) / self.cell)) + 1
        r0 = int(np.floor((self.y1 - y1) / self.cell)) - 1; r1 = int(np.ceil((self.y1 - y0) / self.cell)) + 1
        c0, r0, c1, r1 = max(c0, 0), max(r0, 0), min(c1, self.nx), min(r1, self.ny)
        if c1 <= c0 or r1 <= r0:
            return np.zeros(0), np.zeros(0), np.zeros((0, 3), np.float32)
        im = Image.new("L", (c1 - c0, r1 - r0), 0); d = ImageDraw.Draw(im)
        tx = lambda xy: [((x - self.x0) / self.cell - c0, (self.y1 - y) / self.cell - r0) for x, y in xy]
        for p in shapely.get_parts(geom):
            if p.geom_type != "Polygon" or p.is_empty:
                continue
            d.polygon(tx(p.exterior.coords), fill=1)
            for h in p.interiors:
                d.polygon(tx(h.coords), fill=0)
        rr, cc = np.nonzero(np.asarray(im, bool))
        rr += r0; cc += c0
        return (self.x0 + (cc + 0.5) * self.cell, self.y1 - (rr + 0.5) * self.cell, self.rgb[rr, cc])


def feat(rgb):
    R, G, B = rgb[:, 0], rgb[:, 1], rgb[:, 2]
    return 0.299 * R + 0.587 * G + 0.114 * B, G - np.maximum(R, B), rgb.max(1) - rgb.min(1)


def median_rgb(rgb):
    return [int(np.floor(np.median(rgb[:, k]) + 0.5)) for k in range(3)]


def quant(v):
    return [int(np.floor(c / 255.0 / STEP + 0.5)) for c in v]


def dequant(q):
    return [int(np.floor(c * STEP * 255.0 + 0.5)) for c in q]


def keep_roof(rgb, p=P):
    Y, gi, _ = feat(rgb)
    return (Y >= p["roof_y_min"]) & (gi < p["roof_gi_max"])


def keep_road(rgb, p=P):
    if len(rgb) == 0:
        return np.zeros(0, bool)
    Y, gi, ch = feat(rgb)
    k1 = (Y >= p["road_y_min"]) & (gi < p["road_gi_max"]) & (ch <= p["road_chroma_max"])
    if not k1.any():
        return k1
    m = np.median(Y[k1])
    return k1 & (Y >= p["road_lo"] * m) & (Y <= p["road_hi"] * m)


def fact(rgb, keep, cell, min_area):
    """rgb cells -> (colour int triple, clean area m2) or None."""
    if len(rgb) == 0:
        return None
    k = keep(rgb)
    area = k.sum() * cell * cell
    if area < min_area:
        return None
    return median_rgb(rgb[k]), area


def parity(cx, cy):
    """independent pixel halves: 1 m checkerboard on absolute map coordinates."""
    return ((np.floor(cx).astype(np.int64) + np.floor(cy).astype(np.int64)) & 1).astype(bool)


def sample(raster, geom, kind, p=P, half=None, min_area=None):
    """kind 'roof' | 'road'. half None | 0 | 1 selects a checkerboard half BEFORE any filter. -> (rgb3, area) or None"""
    cx, cy, rgb = raster.cells(geom)
    if half is not None:
        s = parity(cx, cy) == bool(half); rgb = rgb[s]
    keep = (lambda a: keep_roof(a, p)) if kind == "roof" else (lambda a: keep_road(a, p))
    ma = min_area if min_area is not None else p["roof_min_area_m2" if kind == "roof" else "road_min_area_m2"]
    return fact(rgb, keep, raster.cell, ma)


# ---------------------------------------------------------------- places
def _canon_float(x):
    return round(float(x), 3)


def load_md():
    n = 7500; M = np.zeros((n, n, 3), np.uint8)
    for r in range(5):
        for c in range(5):
            im = np.asarray(Image.open(f"{DATA}/raw/ortho_fellspoint_2026-12-08/r{r}_c{c}.jpg").convert("RGB"))
            M[(4 - r) * 1500:(5 - r) * 1500, c * 1500:(c + 1) * 1500] = im
    a = M.reshape(1500, 5, 1500, 5, 3).astype(np.float32).mean((1, 3))
    return Raster(a, 362310.0, 4350160.0, 0.4, "md_imap_3in_2025")


def load_naip(cast_g=4.0):
    im = Image.open(f"{DATA}/raw/naip_fellspoint_2026-12-11/naip_fells_utm18.tif")
    a = np.asarray(im).astype(np.float32)
    rgb = a[..., :3].copy(); rgb[..., 1] = np.clip(rgb[..., 1] - cast_g, 0, 255)
    rgb[(a[..., :3].max(-1) == 0)] = 0           # no-data (the 4th band is NIR, not alpha) = dropped by the shadow rule
    return Raster(rgb, 362309.91512041056, 4349860.0, 0.30003947887879184, "naip_2023-05-25")


def load_pdok():
    n = 12500; M = np.zeros((n, n, 3), np.uint8)
    for r in range(5):
        for c in range(5):
            im = np.asarray(Image.open(f"{DATA}/raw/ortho_rotterdam/tiles/r{r}_c{c}.jpg").convert("RGB"))
            M[r * 2500:(r + 1) * 2500, c * 2500:(c + 1) * 2500] = im
    a = M.reshape(2500, 5, 2500, 5, 3).astype(np.float32).mean((1, 3))
    return Raster(a, 92300.0, 436400.0, 0.4, "pdok_luchtfoto_2025")


SOURCES = {
    "md": dict(load=load_md, place="fells", date="2025", licence="MD iMAP: acknowledge the State of Maryland in the metadata",
               acknowledgement="Contains data from the State of Maryland (MD iMAP three-inch imagery)", cast_g=0),
    "naip": dict(load=load_naip, place="fells", date="2023-05-25", licence="public domain (USDA NAIP)",
                 acknowledgement="USDA NAIP, public domain", cast_g=4),
    "pdok": dict(load=load_pdok, place="rotterdam", date="2025", licence="CC BY 4.0",
                 acknowledgement="Luchtfoto 2025: Beeldmateriaal.nl, CC BY 4.0", cast_g=0),
}


class Geometry:
    """buildings {key: Polygon}; carriageways {key: dict(line|poly, half, cls)}; walks {key: dict(line|poly, cls)}; carr_full/bu_*/walk_all unions"""
    pass


def load_exclusion(path, buf):
    return shapely.buffer(shapely.from_wkt(open(path).read()), buf)


def fells_geometry():
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from compiler.real.sources_no import LonLatToRegion
    conv = LonLatToRegion(6347)
    els = {}
    for f in ("osm_fellspoint_2026-12-08", "osm_fellspoint_north_2026-12-08"):
        for e in json.load(open(f"{DATA}/raw/{f}/overpass.json"))["elements"]:
            els[(e["type"], e["id"])] = e
    nd = {k[1]: e for k, e in els.items() if k[0] == "node"}
    g = Geometry(); g.buildings, g.carr, g.walks = {}, {}, {}
    for (t, i), w in sorted(els.items()):
        if t != "way":
            continue
        tg = w.get("tags") or {}
        pts = conv([{"lon": nd[n]["lon"], "lat": nd[n]["lat"]} for n in w["nodes"] if n in nd])
        if len(pts) < 2:
            continue
        if "building" in tg and len(pts) >= 4 and w["nodes"][0] == w["nodes"][-1]:
            pg = shapely.Polygon(pts)
            if pg.is_valid and pg.area > 4:
                g.buildings[f"way/{i}"] = pg
        elif tg.get("highway") in HALF and tg.get("tunnel") not in ("yes", "culvert"):
            g.carr[f"way/{i}"] = dict(line=shapely.LineString(pts), half=HALF[tg["highway"]], cls=tg["highway"],
                                      surface=tg.get("surface", "untagged"))
        elif tg.get("highway") in WALKS and tg.get("tunnel") not in ("yes",):
            g.walks[f"way/{i}"] = dict(line=shapely.LineString(pts), cls=tg.get("surface", "untagged"), hw=tg["highway"])
    g.bu_all = shapely.union_all(list(g.buildings.values()))
    g.carr_full = shapely.union_all([c["line"].buffer(c["half"]) for c in g.carr.values()])
    g.walk_all = shapely.union_all([w["line"].buffer(P["walk_half_m"]) for w in g.walks.values()])
    g.bu_road = shapely.buffer(g.bu_all, P["bld_clear_road_m"]); g.bu_walk = shapely.buffer(g.bu_all, P["bld_clear_walk_m"])
    g.kind = "osm"
    return g


def rotterdam_geometry():
    def L(path): return json.load(open(f"{DATA}/raw/{path}"))["features"]
    def cur(fs): return [f for f in fs if f["properties"].get("eind_registratie") is None and f["properties"].get("status", "bestaand") == "bestaand"]
    g = Geometry(); g.buildings, g.carr, g.walks = {}, {}, {}
    bag = [f for f in L("bag/rotterdam_slice1/pand.geojson") if f["properties"]["status"] in ("Pand in gebruik", "Verbouwing pand")]
    for f in bag:
        pg = shapely.geometry.shape(f["geometry"])
        if pg.is_valid and pg.area > 4:
            g.buildings[f"pand/{f['properties'].get('identificatie', f['properties'].get('lokaal_id', ''))}"] = pg
    for f in cur(L("bgt/rotterdam_slice1/wegdeel.geojson")):
        p = f["properties"]
        if p["relatieve_hoogteligging"] != 0:
            continue
        fn = p["functie"]; pg = shapely.geometry.shape(f["geometry"])
        if not pg.is_valid or pg.is_empty:
            continue
        k = f"wegdeel/{p['lokaal_id']}"
        if fn.startswith("rijbaan"):
            g.carr[k] = dict(poly=pg, cls=fn, surface=p["fysiek_voorkomen"])
        elif fn == "voetpad":
            g.walks[k] = dict(poly=pg, cls=p["fysiek_voorkomen"])
    g.kind = "bgt"
    return g


def building_ok(geom, excl, raster):
    if geom.area < P["roof_min_building_m2"] or geom.intersects(excl) or not raster.covers(geom):
        return False
    return True


def road_mask(g, item, kind, dx=0.0, dy=0.0):
    """carriageway or sidewalk mask polygon (shift in map metres). None when not eligible."""
    if g.kind == "osm":
        ln = shapely.transform(item["line"], lambda a: a + np.array([dx, dy])) if (dx or dy) else item["line"]
        if kind == "road":
            m = ln.buffer(max(item["half"] - P["road_erode_m"], 0.1))
            return shapely.difference(shapely.difference(m, g.bu_road), g.walk_all)
        m = ln.buffer(P["walk_half_m"])
        return shapely.difference(shapely.difference(m, g.carr_full), g.bu_walk)
    pg = shapely.transform(item["poly"], lambda a: a + np.array([dx, dy])) if (dx or dy) else item["poly"]
    return shapely.buffer(pg, -P["road_erode_m"])


def eligible_length(g, item, kind):
    if g.kind == "osm":
        return item["line"].length >= (P["road_min_len_m"] if kind == "road" else P["walk_min_len_m"])
    return item["poly"].area >= 30.0


def build_facts(raster, g, excl, src_id, extra=None):
    doc = {"schema": SCHEMA, "place": SOURCES[src_id]["place"],
           "source": {"id": raster.name, "date": SOURCES[src_id]["date"], "cell_m": _canon_float(raster.cell),
                      "cast_g": SOURCES[src_id]["cast_g"], "licence": SOURCES[src_id]["licence"],
                      "acknowledgement": SOURCES[src_id]["acknowledgement"]},
           "params": {k: _canon_float(v) for k, v in sorted(P.items())}, "quant_step": STEP,
           "roof": {}, "road": {}, "sidewalk": {}, "class": {"road": {}, "sidewalk": {}}, "counts": {}}
    elig_b = 0
    for k, pg in sorted(g.buildings.items()):
        if not building_ok(pg, excl, raster):
            continue
        elig_b += 1
        r = sample(raster, shapely.buffer(pg, -P["roof_inset_m"]), "roof")
        if r:
            doc["roof"][k] = quant(r[0]) + [int(round(r[1]))]
    per = {"road": {}, "sidewalk": {}}; elig = {"road": 0, "sidewalk": 0}
    for kind, items in (("road", g.carr), ("sidewalk", g.walks)):
        for k, it in sorted(items.items()):
            geo = it["line"] if "line" in it else it["poly"]
            if geo.intersects(excl) or not eligible_length(g, it, kind) or not raster.covers(geo):
                continue
            elig[kind] += 1
            m = road_mask(g, it, kind)
            r = sample(raster, m, "road")
            if r:
                doc[kind][k] = quant(r[0]) + [int(round(r[1]))]
                per[kind].setdefault(it["cls"], []).append(r[0])
    for kind in per:
        for c, v in sorted(per[kind].items()):
            doc["class"][kind][c] = quant(median_rgb(np.array(v, float))) + [len(v)]
    doc["counts"] = {"buildings_eligible": elig_b, "buildings_with_fact": len(doc["roof"]),
                     "road_eligible": elig["road"], "road_with_fact": len(doc["road"]),
                     "sidewalk_eligible": elig["sidewalk"], "sidewalk_with_fact": len(doc["sidewalk"])}
    if extra:
        doc.update(extra)
    return doc


def canonical(doc):
    return (json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--place", required=True, choices=["fells", "rotterdam"])
    ap.add_argument("--source", required=True, choices=list(SOURCES))
    ap.add_argument("--out", required=True)
    ap.add_argument("--exclude-wkt", default=f"{DATA}/build/tmp/cv2/private_mask_utm.wkt")
    ap.add_argument("--exclude-buffer", type=float, default=20.0)
    a = ap.parse_args(argv)
    if SOURCES[a.source]["place"] != a.place:
        ap.error("source does not belong to that place")
    if a.place == "fells":
        excl = load_exclusion(a.exclude_wkt, a.exclude_buffer); g = fells_geometry()
    else:
        excl = shapely.Polygon(); g = rotterdam_geometry()
    raster = SOURCES[a.source]["load"]()
    doc = build_facts(raster, g, excl, a.source)
    b = canonical(doc)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    open(a.out, "wb").write(b)
    sha = hashlib.sha256(b).hexdigest()
    open(a.out + ".sha256", "w").write(f"{sha}  {os.path.basename(a.out)}\n")
    print(a.out, sha, json.dumps(doc["counts"]))


if __name__ == "__main__":
    main()
