#!/usr/bin/env python3
"""TOOLS-1: current BAG pand footprints fully inside (LAZ sub-tile 37HN1_08 extent minus 20 m) AND the Rotterdam slice bbox.
Writes GeoJSON (EPSG:28992) for roofer/3dfier. Run with venv python -I."""
import json, sys
from shapely.geometry import shape, box, mapping
src = "/home/tecnagamer/open3dearth-data/raw/bag/rotterdam_slice1/pand.geojson"
out = sys.argv[1]
win = box(92300, 435400, 93000, 436250)
keep = {"Pand in gebruik", "Pand in gebruik (niet ingemeten)", "Verbouwing pand"}
d = json.load(open(src)); feats = []
for f in d["features"]:
    p = f["properties"]
    if p["status"] not in keep: continue
    g = shape(f["geometry"])
    if not win.contains(g): continue
    feats.append({"type": "Feature", "properties": {"identificatie": p["identificatie"], "bouwjaar": p.get("bouwjaar"), "status": p["status"]}, "geometry": mapping(g)})
feats.sort(key=lambda f: f["properties"]["identificatie"])
json.dump({"type": "FeatureCollection", "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:EPSG::28992"}}, "features": feats}, open(out, "w"))
print(len(feats), "footprints ->", out)
