#!/usr/bin/env python3
"""TOOLS-1: current BGT layers (same lifecycle rule as compiler/real/sources.is_current_bgt) intersecting the
3dfier window, written as GeoJSON for 3dfier; plus the 3dfier YAML config. Run with venv python -I."""
import json, os
from shapely.geometry import shape, box, mapping
SRC = "/home/tecnagamer/open3dearth-data/raw/bgt/rotterdam_slice1"
OUT = "/home/tecnagamer/open3dearth-data/build/tools1/3dfier"
LAZ = "/home/tecnagamer/open3dearth-data/cache/tools1/dl-ahn4t-37HN1_08/37HN1_08.LAZ"
WIN = box(92300, 435400, 93000, 436250)
LAYERS = {"Water": ["waterdeel"], "Terrain": ["onbegroeidterreindeel"], "Road": ["wegdeel", "ondersteunendwegdeel", "spoor"],
          "Building": ["pand"], "Forest": ["begroeidterreindeel"], "Separation": ["scheiding_vlak", "kunstwerkdeel_vlak", "overigbouwwerk"],
          "Bridge/Overpass": ["overbruggingsdeel"]}
counts = {}
for cls, names in LAYERS.items():
    for n in names:
        d = json.load(open(f"{SRC}/{n}.geojson")); fs = []
        for f in d["features"]:
            p = f["properties"]
            if p.get("eind_registratie") or p.get("termination_date") or p.get("status") not in ("bestaand",): continue
            g = shape(f["geometry"])
            if not g.intersects(WIN): continue
            fs.append({"type": "Feature", "properties": {"lokaal_id": p["lokaal_id"], "rh": int(p.get("relatieve_hoogteligging") or 0)}, "geometry": mapping(g)})
        json.dump({"type": "FeatureCollection", "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:EPSG::28992"}}, "features": fs}, open(f"{OUT}/in/{n}.geojson", "w"))
        counts[n] = len(fs)
cfg = ["input_polygons:"]
for cls, names in LAYERS.items():
    cfg += ["  - datasets:"] + [f"      - {OUT}/in/{n}.geojson" for n in names] + ["    uniqueid: lokaal_id", f"    lifting: {cls}", "    height_field: rh"]
    if cls == "Bridge/Overpass": cfg.append("    handle_multiple_heights: true")
cfg += """lifting_options:
  Building:
    roof:
      height: percentile-90
      use_LAS_classes: [6]
    ground:
      height: percentile-10
      use_LAS_classes: [2, 9]
    lod: 1
    floor: true
    inner_walls: true
    triangulate: true
  Terrain:
    simplification: 0
    simplification_tinsimp: 0.1
    use_LAS_classes: [2, 9]
  Forest:
    simplification: 0
    simplification_tinsimp: 0.1
    use_LAS_classes: [2, 9]
  Water:
    height: percentile-10
    use_LAS_classes: [2, 9]
  Road:
    height: percentile-50
    use_LAS_classes: [2, 26]
    filter_outliers: true
    flatten: true
  Separation:
    height: percentile-80
    use_LAS_classes: [2, 26]
  Bridge/Overpass:
    height: percentile-50
    use_LAS_classes: [26]
    flatten: true
input_elevation:
  - datasets:
      - LAZPATH
    omit_LAS_classes: [1]
    thinning: 0
options:
  building_radius_vertex_elevation: 3.0
  radius_vertex_elevation: 1.0
  threshold_jump_edges: 0.5
  threshold_bridge_jump_edges: 0.5
""".replace("LAZPATH", LAZ).splitlines()
open(f"{OUT}/config.yml", "w").write("\n".join(cfg) + "\n")
print(counts)
