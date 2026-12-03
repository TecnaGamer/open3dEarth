#!/usr/bin/env python3
"""TOOLS-1: SUMO netconvert (EPL-2.0 OR GPL-2.0+, external process) on the Rotterdam and Bergen OSM slices.
Converts our Overpass JSON (ways with node ids + geometry) to OSM XML, runs netconvert twice per city
(determinism), and counts what the network keeps of bridges/tunnels/layers and elevation. venv python -I."""
import hashlib, json, os, subprocess, sys, xml.sax.saxutils as su
OUT = "/home/tecnagamer/open3dearth-data/build/tools1/sumo"
NC = "/home/tecnagamer/open3dearth-data/envs/sumo/bin/netconvert"
MEAS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "measure.py")
os.makedirs(OUT, exist_ok=True)
rep = {}
for city in ("rotterdam", "bergen"):
    d = json.load(open(f"/home/tecnagamer/open3dearth-data/raw/osm/{city}_slice1/overpass.json"))
    nodes, ways = {}, []
    for e in d["elements"]:
        if e["type"] == "way" and "geometry" in e and "highway" in e.get("tags", {}):
            for nid, g in zip(e["nodes"], e["geometry"]):
                if g: nodes[nid] = (g["lat"], g["lon"])
            ways.append(e)
    osm = f"{OUT}/{city}_highways.osm"
    with open(osm, "w") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<osm version="0.6" generator="o3e-tools1">\n')
        for nid in sorted(nodes):
            f.write(f'<node id="{nid}" version="1" lat="{nodes[nid][0]:.7f}" lon="{nodes[nid][1]:.7f}"/>\n')
        for w in sorted(ways, key=lambda w: w["id"]):
            f.write(f'<way id="{w["id"]}" version="1">' + "".join(f'<nd ref="{n}"/>' for n in w["nodes"]) +
                    "".join(f'<tag k={su.quoteattr(k)} v={su.quoteattr(str(v))}/>' for k, v in sorted(w["tags"].items())) + "</way>\n")
        f.write("</osm>\n")
    r = {"highway_ways": len(ways), "bridge_ways": sum(1 for w in ways if w["tags"].get("bridge") not in (None, "no")),
         "tunnel_ways": sum(1 for w in ways if w["tags"].get("tunnel") not in (None, "no")),
         "layer_tagged": sum(1 for w in ways if "layer" in w["tags"])}
    for rep_i in (1, 2):
        net = f"{OUT}/{city}_r{rep_i}.net.xml"
        cmd = ["nice", "-n", "19", sys.executable, "-I", MEAS, f"{OUT}/{city}_r{rep_i}.measure.json", "--", NC,
               "--osm-files", osm, "-o", net, "--osm.layer-elevation", "6", "--osm.elevation", "true",
               "--geometry.remove", "true", "--junctions.join", "true", "--output.street-names", "true",
               "--no-warnings", "false", "--log", f"{OUT}/{city}_r{rep_i}.log", "--write-license", "false"]
        p = subprocess.run(cmd, capture_output=True, text=True)
        m = json.load(open(f"{OUT}/{city}_r{rep_i}.measure.json"))
        r[f"r{rep_i}"] = {"exit": p.returncode, "wall_s": m["wall_s"], "rss_mb": m["peak_rss_mb_max_child"],
                          "bytes": os.path.getsize(net) if os.path.exists(net) else 0,
                          "sha256": hashlib.sha256(open(net, "rb").read()).hexdigest() if os.path.exists(net) else None}
    net = open(f"{OUT}/{city}_r1.net.xml").read()
    import re
    # drop the header comment (contains netconvert options/paths) before comparing
    strip = lambda s: re.sub(r"<!--.*?-->", "", s, flags=re.S)
    r["identical_ignoring_header_comment"] = strip(net) == strip(open(f"{OUT}/{city}_r2.net.xml").read())
    r["edges"] = len(re.findall(r'<edge id="(?!:)', net))
    shapes3d = re.findall(r'shape="([^"]+)"', net)
    zs = [float(pt.split(",")[2]) for s in shapes3d for pt in s.split() if pt.count(",") == 2]
    r["shape_points_with_z"] = len(zs)
    r["z_values"] = {"min": min(zs), "max": max(zs), "distinct": len(set(zs))} if zs else None
    rep[city] = r
json.dump(rep, open(f"{OUT}/summary.json", "w"), indent=1)
print(json.dumps(rep, indent=1))
