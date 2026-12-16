"""DATA-4 coverage: city boundary (OSM admin relation "Baltimore", from the stage-1 merged OSM file, ODbL) vs the TNM
tile footprints. LPC tiles: 1 km USNG cells from the tile name (18S UJ eee nnn, 100 m digits; all city tiles are in UJ,
easting 300-400 km, northing 4300-4400 km, EPSG:6347 = NAD83(2011) UTM 18N). DEM 1 m tiles: 10 km cells from the name
x<E/10km>y<N/10km of the NW corner. Writes <out>/coverage.json with per-file in/out decisions.
Run: python -I coverage.py <city_osm.json> <tnm_api_dir> <out.json> [buffer_m]
Reads untrusted JSON only."""
import json
import re
import sys
from pathlib import Path

from pyproj import Transformer
from shapely.geometry import LineString, box
from shapely.ops import linemerge, polygonize, transform, unary_union

T = Transformer.from_crs(4326, 6347, always_xy=True)
LPC_RE = re.compile(r"_18suj(\d{3})(\d{3})\.laz$", re.I)
DEM_RE = re.compile(r"USGS_1M_18_x(\d+)y(\d+)_", re.I)


def city_polygon(osm_path):
    d = json.loads(Path(osm_path).read_text())
    cands = [e for e in d["elements"] if e["type"] == "relation" and e.get("tags", {}).get("boundary") == "administrative"
             and e["tags"].get("name") == "Baltimore"]
    out = []
    for r in cands:
        lines = [LineString([(p["lon"], p["lat"]) for p in m["geometry"]]) for m in r["members"]
                 if m["type"] == "way" and m.get("role") in ("outer", "") and m.get("geometry")]
        polys = list(polygonize(linemerge(lines)))
        out.append((r["id"], r["tags"].get("admin_level"), unary_union(polys) if polys else None))
    return out


def main(osm, api, outp, buf=0.0):
    rels = city_polygon(osm)
    for rid, lvl, g in rels:
        print(f"relation {rid} admin_level {lvl} area_km2 "
              f"{transform(T.transform, g).area / 1e6 if g is not None else None}")
    rid, lvl, g = max((r for r in rels if r[2] is not None), key=lambda r: r[2].area)
    city = transform(T.transform, g)
    cb = city.bounds
    print(f"city relation {rid}: {city.area / 1e6:.2f} km2, bounds EPSG:6347 {[round(v) for v in cb]}")
    zone = city.buffer(buf) if buf else city
    res = {"city_relation": rid, "admin_level": lvl, "city_area_km2": city.area / 1e6, "city_bounds_6347": cb,
           "buffer_m": buf, "lpc": {}, "dem1m": {}}
    for tag in ("lpc", "dem1m"):
        items = json.loads((Path(api) / tag / "items.json").read_text())
        for it in items:
            u = it["downloadURL"]
            name = u.rsplit("/", 1)[-1]
            proj = u.split("/Projects/")[1].split("/")[0]
            if tag == "lpc":
                m = LPC_RE.search(name)
                if not m:
                    cell = None
                else:
                    e, n = 300000 + int(m.group(1)) * 100, 4300000 + int(m.group(2)) * 100
                    cell = box(e, n, e + 1000, n + 1000)
            else:
                m = DEM_RE.search(name)
                cell = None if not m else box(int(m.group(1)) * 10000, (int(m.group(2)) - 1) * 10000,
                                              (int(m.group(1)) + 1) * 10000, int(m.group(2)) * 10000)
            bb = it["boundingBox"]
            data_box = transform(T.transform, box(bb["minX"], bb["minY"], bb["maxX"], bb["maxY"]))
            inter = cell.intersection(zone).area if cell is not None else None
            res[tag][name] = {"project": proj, "url": u, "bytes": int(it.get("sizeInBytes") or 0),
                              "publicationDate": it.get("publicationDate"), "lastUpdated": it.get("lastUpdated"),
                              "metaUrl": it.get("metaUrl"), "vendorMetaUrl": it.get("vendorMetaUrl"),
                              "cell_6347": list(cell.bounds) if cell is not None else None,
                              "data_bbox_6347": list(data_box.bounds),
                              "city_overlap_m2": inter, "data_box_city_overlap_m2": data_box.intersection(zone).area}
    # coverage of the city by the MD_4County_D24 cells
    for tag, proj in (("lpc", "MD_4County_D24"), ("dem1m", "MD_4County_D24")):
        sel = [v for v in res[tag].values() if v["project"] == proj and v["city_overlap_m2"]]
        cells = unary_union([box(*v["cell_6347"]) for v in sel])
        gap = city.difference(cells)
        res[f"{tag}_{proj}_select"] = {"files": len(sel), "bytes": sum(v["bytes"] for v in sel),
                                       "city_uncovered_m2": gap.area, "gap_bounds": list(gap.bounds) if not gap.is_empty else None}
        print(f"{tag} {proj}: {len(sel)} files touching the city, {sum(v['bytes'] for v in sel)} B, "
              f"city not covered by their cells {gap.area:.0f} m2")
        # data boxes (actual point extents) vs city
        dcells = unary_union([box(*v["data_bbox_6347"]) for v in sel])
        print(f"   city outside the data bboxes: {city.difference(dcells).area:.0f} m2")
        parts = list(getattr(gap, "geoms", [gap])) if not gap.is_empty else []
        fill = {}
        for n, v in res[tag].items():
            if v["project"] != proj and v["cell_6347"] is not None and box(*v["cell_6347"]).intersects(gap) \
                    and box(*v["cell_6347"]).intersection(gap).area > 0:
                fill.setdefault(v["project"], []).append((n, v["bytes"], box(*v["cell_6347"]).intersection(gap).area))
        res[f"{tag}_{proj}_select"]["gap_parts"] = [
            {"area_m2": p.area, "centroid_6347": [p.centroid.x, p.centroid.y], "bounds": list(p.bounds)} for p in parts]
        res[f"{tag}_{proj}_select"]["gap_fill_candidates"] = fill
        for p in sorted(parts, key=lambda p: -p.area)[:8]:
            print(f"   gap part {p.area:.0f} m2 bounds {[round(c) for c in p.bounds]}")
        for pj, L in fill.items():
            print(f"   gap fill {pj}: {len(L)} files, {sum(b for _, b, _ in L)} B, covers {sum(a for _, _, a in L):.0f} m2")
    res["city_wkt_6347"] = city.wkt
    Path(outp).write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]) if len(sys.argv) > 4 else 0.0)
