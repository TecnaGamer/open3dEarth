"""Synthetic toy region for the ops tests and the demo (no real data, no real place): a flat sloped DEM, a few OSM-style
buildings and a road, a vegetation sidecar with a few trees. Generic profile, synthetic source ids (terms record
o3e.synthetic-fixture). Deterministic: the same call writes the same bytes.

make_toy(root) -> path of the region JSON; inputs live under <root>/toy/ (data root = root)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

X0, Y0, SIZE = 400000, 4400000, 300          # region CRS metres (EPSG:6347, UTM 18N), 300 m x 300 m, arbitrary open ground
EPSG = 6347
BUILDINGS = {                                # key -> (x0, y0, x1, y1) metres relative to (X0, Y0); a row with 3 m gaps
    "way/101": (40, 100, 52, 114), "way/102": (55, 100, 67, 114), "way/103": (70, 100, 82, 114),
    "way/104": (150, 160, 166, 176), "way/105": (200, 60, 210, 70)}
HEIGHT_TAGS = {"way/101": "9", "way/102": "9", "way/103": "9", "way/104": "12", "way/105": "4"}
TREES = {"r10c20": (30000, 60000, 9000, 6000), "r10c24": (33000, 62000, 8000, 5000), "r30c60": (80000, 170000, 11000, 7000),
         "r40c40": (120000, 200000, 7000, 4500), "r50c70": (220000, 230000, 10000, 6000)}   # key -> (x, y mm rel., h, crown)


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _sidecar(path: Path, **kw):
    d = {"licence_id": "CC0-1.0", "attribution": "synthetic toy data (Open3DEarth tests)", "sha256": sha(path.read_bytes()),
         "retrieval_time_utc": "2026-12-12T00:00:00Z", "source_version": "toy-1",
         "url": "https://example.invalid/toy"}
    d.update(kw)
    Path(str(path) + ".provenance.json").write_text(json.dumps(d, sort_keys=True, indent=1))


def make_toy(root, name: str = "o3e_toy", osm_extra=(), osm_drop=()) -> Path:
    import pyproj
    import rasterio
    from rasterio.transform import from_origin
    root = Path(root)
    d = root / "toy" / name
    d.mkdir(parents=True, exist_ok=True)
    # DEM: 1 m cells, EPSG:26918 as the file states (relabelled to NAD83(2011) by declaration, as the real DEM is)
    n = SIZE
    xs = np.arange(n) + 0.5
    z = (10.0 + 0.002 * xs[None, :] + 0.001 * xs[::-1][:, None]).astype(np.float32)
    dem = d / "dem.tif"
    with rasterio.open(dem, "w", driver="GTiff", height=n, width=n, count=1, dtype="float32", crs="EPSG:26918",
                       transform=from_origin(X0, Y0 + SIZE, 1.0, 1.0), nodata=-9999.0) as ds:
        ds.write(z, 1)
    _sidecar(dem)
    to_ll = pyproj.Transformer.from_crs(f"EPSG:{EPSG}", "EPSG:4326", always_xy=True)

    def ring(b):
        pts = [(X0 + b[0], Y0 + b[1]), (X0 + b[2], Y0 + b[1]), (X0 + b[2], Y0 + b[3]), (X0 + b[0], Y0 + b[3]), (X0 + b[0], Y0 + b[1])]
        out = []
        for x, y in pts:
            lon, lat = to_ll.transform(x, y)
            out.append({"lat": round(lat, 9), "lon": round(lon, 9)})
        return out
    els = []
    for k, b in sorted(BUILDINGS.items()):
        if k in osm_drop:
            continue
        els.append({"type": "way", "id": int(k.split("/")[1]), "tags": {"building": "house", "height": HEIGHT_TAGS[k]}, "geometry": ring(b)})
    for k, b in osm_extra:
        els.append({"type": "way", "id": int(k.split("/")[1]), "tags": {"building": "house", "height": "6"}, "geometry": ring(b)})
    road = []
    for x, y in ((X0 + 2, Y0 + 40), (X0 + SIZE - 2, Y0 + 40)):
        lon, lat = to_ll.transform(x, y)
        road.append({"lat": round(lat, 9), "lon": round(lon, 9)})
    els.append({"type": "way", "id": 900, "tags": {"highway": "residential", "name": "Toy Lane"}, "geometry": road})
    osm = d / "overpass.json"
    osm.write_text(json.dumps({"version": 0.6, "elements": els}, sort_keys=True, indent=0))
    # TERRAIN-5: the acquisition record DECLARES its (synthetic) query: every node, way and relation of a box that contains the region (ops/coverage.py
    # derives the structure coverage from this record; a sidecar without it proves nothing and every sculpt stroke is refused)
    ll = [to_ll.transform(X0 + dx, Y0 + dy) for dx in (-150, SIZE + 150) for dy in (-150, SIZE + 150)]
    w_, e_ = min(p[0] for p in ll), max(p[0] for p in ll)
    s_, n_ = min(p[1] for p in ll), max(p[1] for p in ll)
    bb = f"({s_:.6f},{w_:.6f},{n_:.6f},{e_:.6f})"
    q = f"POST https://overpass-api.de/api/interpreter data=[out:json][timeout:25];(node{bb};way{bb};relation{bb};);out body geom;"
    _sidecar(osm, licence_id="CC0-1.0", source_urls_or_queries=[q])
    veg = d / "vegetation.json"
    veg.write_text(json.dumps({"schema": "o3e.vegetation_obs", "schema_version": 2, "region": name, "source": "synthetic toy trees",
                               "stats": {"trees": len(TREES), "poles": 0}, "producer": "toy@1",
                               "trees": [{"key": k, "class": "tree", "x_mm": X0 * 1000 + v[0], "y_mm": Y0 * 1000 + v[1],
                                          "centroid_mm": [X0 * 1000 + v[0], Y0 * 1000 + v[1]], "height_mm": v[2],
                                          "crown_diameter_mm": v[3], "crown_area_mm2": 25000000, "rough_mm": 500}
                                         for k, v in sorted(TREES.items())]}, sort_keys=True, indent=0))
    _sidecar(veg)
    ds_, vs = sha(dem.read_bytes()), sha(veg.read_bytes())
    decl = {"survey": "TOY_SURVEY", "crs_epsg": EPSG, "vertical_epsg": 5703, "geoid": "GEOID18",
            "basis": "Synthetic toy raster; labels declared for the test only."}
    region = {"name": name, "profile": "generic", "crs_epsg": EPSG, "vertical_epsg": 5703,
              "bbox_mm": [X0 * 1000, Y0 * 1000, (X0 + SIZE) * 1000, (Y0 + SIZE) * 1000], "survey": "TOY_SURVEY",
              "source_declarations": {},
              "inputs": {"dtm": {"path": f"toy/{name}/dem.tif", "source_id": "syn-toy-dem", "kind": "dem",
                                 "declaration": dict(decl, sha256=ds_, file_crs_epsg=26918)},
                         "osm": {"path": f"toy/{name}/overpass.json", "source_id": "syn-toy-osm", "kind": "osm"},
                         "veg_obs": {"path": f"toy/{name}/vegetation.json", "source_id": "syn-toy-veg", "kind": "veg_obs",
                                     "sha256": vs, "declaration": dict(decl, sha256=vs)}},
              "params": _params()}
    rp = root / "toy" / f"{name}.region.json"
    rp.write_text(json.dumps(region, sort_keys=True, indent=1))
    return rp


def _params() -> dict:
    base = Path(__file__).resolve().parents[1] / "real" / "regions" / "fellspoint_place3_ground16r.json"
    p = json.loads(base.read_bytes())["params"]
    for k in ("kerbs_osm", "shore_surface", "ramp_merge", "walkable_class"):
        p.pop(k, None)
    for k in [k for k in p if k.startswith(("kerb_", "ramp_", "shore_"))]:
        p.pop(k)
    p["instances"] = True
    p["footprint_min_half_width_mm"] = 0         # toy: no clean-up, so gate tests can use exact gaps
    return p


def toy_ops(region_name: str = "o3e_toy", extra=(), layer: str = "toy") -> bytes:
    """Canonical bytes of the toy edit set (every Milestone A op class): raise way/101 to 15 m, give way/102 four levels, tint
    way/103's roof, add a tree, edit a tree, delete a tree, review-mark an area, one note. No footprint is changed."""
    from . import schema as S
    x = lambda m: m * 1000
    A = {"author": "tester", "author_class": "owner", "confidence": "observed"}
    ops = [dict(A, id="b-h101", op="building.set", target={"key": "way/101"}, set={"height_mm": 15000}, intent="correct"),
           dict(A, id="b-lv102", op="building.set", target={"key": "way/102"}, set={"levels": 4}, intent="enrich"),
           dict(A, id="b-rc103", op="building.set", target={"key": "way/103"}, set={"roof_colour": "#aa5522"}, intent="style"),
           dict(A, id="t-add1", op="tree.add", at=[x(100), x(100)], set={"height_mm": 9000, "crown_diameter_mm": 6000}),
           dict(A, id="t-set1", op="tree.set", target={"key": "r30c60", "fp": [X0 * 1000 + 80000, Y0 * 1000 + 170000]},
                set={"height_mm": 14000}, confidence="inferred"),
           dict(A, id="t-del1", op="tree.delete", target={"key": "r40c40"}),
           dict(A, id="r-mark", op="review-mark", area={"bbox": [(X0 + 30) * 1000, (Y0 + 90) * 1000, (X0 + 100) * 1000, (Y0 + 130) * 1000]},
                intent="test"),
           dict(A, id="n-1", op="note", text="toy edit set")] + list(extra)
    for o in ops:
        for k, v in list(o.items()):
            pass
    hdr = {"schema": S.OPS_SCHEMA, "schema_version": 1, "layer": layer, "region": region_name, "coords": "region_mm",
           "created": "2026-12-12", "terms": S.TERMS_REF, "authors": ["tester"]}
    # region_mm coords are absolute region millimetres
    for o in ops:
        if "geom" in o:
            o["geom"] = {"ring": [[X0 * 1000 + a, Y0 * 1000 + b] for a, b in o["geom"]["ring"]]}
        if "at" in o:
            o["at"] = [X0 * 1000 + o["at"][0], Y0 * 1000 + o["at"][1]]
    return S.canonical_bytes(S.Document(hdr, ops))
