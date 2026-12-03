#!/usr/bin/env python3
"""TOOLS-1: summarise 3dfier CityJSON output (types, counts, Z of the Erasmusbrug deck object, vertices). venv python -I."""
import json, sys
import numpy as np
d = json.load(open(sys.argv[1]))
V = np.array(d["vertices"], dtype=float)
if "transform" in d:
    V = V * d["transform"]["scale"] + d["transform"]["translate"]
types = {}
for oid, co in d["CityObjects"].items():
    types[co["type"]] = types.get(co["type"], 0) + 1
rep = {"objects": len(d["CityObjects"]), "types": types, "vertices": len(V), "version": d.get("version")}
def idx(x, acc):
    if isinstance(x, int): acc.append(x)
    else:
        for y in x: idx(y, acc)
    return acc
for oid, co in d["CityObjects"].items():
    if "b2198ab1ce7e49a88b975e911f4af626" in oid or "16fd01700fe80" in oid:
        z = V[idx([g["boundaries"] for g in co.get("geometry", [])], [])][:, 2]
        rep.setdefault("bridge_objects", {})[oid] = {"type": co["type"], "geom_types": [g["type"] for g in co.get("geometry", [])], "lod": [g.get("lod") for g in co.get("geometry", [])],
            "z_min": round(float(z.min()), 2), "z_p50": round(float(np.median(z)), 2), "z_max": round(float(z.max()), 2), "n_vertices_refs": int(len(z))}
bz = []
for oid, co in d["CityObjects"].items():
    if co["type"] == "Building":
        z = V[idx([g["boundaries"] for g in co.get("geometry", [])], [])][:, 2]
        if len(z): bz.append(z.max() - z.min())
rep["building_height_range_m"] = {"n": len(bz), "median": round(float(np.median(bz)), 2), "max": round(float(np.max(bz)), 2)} if bz else None
print(json.dumps(rep, indent=1))
