#!/usr/bin/env python3
"""M3-V2: bounded street-furniture / tree acquisition (public, no account; coordinator-approved 2026-12-03, <= 15 MB).

(a) BGT point/plus objects for the Rotterdam slice bbox (PDOK BGT OGC API, CC0): vegetatieobject_{punt,vlak,lijn}, paal,
    straatmeubilair, bord, mast (mast: catenary / lighting masts; explains AHN pole candidates on carriageways).
(b) OSM nodes (Overpass, ODbL, LOCAL-ONLY per org.osm terms record) for both slice bboxes:
    natural=tree, highway=street_lamp, amenity=bench, traffic_sign=*, highway=traffic_signals|stop|give_way, power=pole,
    man_made=utility_pole|mast|flagpole.
Each source goes into its OWN NEW EMPTY directory (raw/bgt-m3v2/<slice>/, raw/osm-m3v2/<slice>/); refuses a non-empty dir
unless every file there is a cached, sha-matching earlier result of this script. Rate >= 1 s. Stdlib + pyproj (bbox only).
Downloaded content is untrusted data; nothing is executed. Run: nice -n 19 <venv>/bin/python -I acquire_m3v2.py
"""
import argparse, hashlib, json, os, shutil, sys, time, urllib.parse, urllib.request, urllib.error
from datetime import datetime, timezone

UA = "open3dearth-research-client"
RATE_S = 1.0
MIN_FREE_BYTES = 150 * 10**9 + 10**9
MAX_TOTAL_BYTES = 15 * 10**6
NL_BBOX = (92300.0, 435400.0, 93300.0, 436400.0)          # EPSG:28992 (acquire_rotterdam.BBOX)
NO_BBOX = (-31670.0, 6733100.0, -30670.0, 6734100.0)     # EPSG:25833 (acquire_bergen.BBOX)
EPSG28992 = "http://www.opengis.net/def/crs/EPSG/0/28992"
BGT = ["vegetatieobject_punt", "vegetatieobject_vlak", "vegetatieobject_lijn", "paal", "straatmeubilair", "bord", "mast"]
OSM_SEL = ['node["natural"="tree"]', 'node["highway"="street_lamp"]', 'node["amenity"="bench"]', 'node["traffic_sign"]',
           'node["highway"~"^(traffic_signals|stop|give_way)$"]', 'node["power"="pole"]',
           'node["man_made"~"^(utility_pole|mast|flagpole)$"]']
STATS = {"requests": 0, "bytes_down": 0, "t0": time.time(), "files": []}
_last = [0.0]

def utcnow(): return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def sha256(b): return hashlib.sha256(b).hexdigest()

def http_get(url, data=None, retries=3):
    for a in range(retries):
        wait = RATE_S - (time.time() - _last[0])
        if wait > 0: time.sleep(wait)
        _last[0] = time.time()
        req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Accept": "*/*"})
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                body = r.read(); STATS["requests"] += 1; STATS["bytes_down"] += len(body)
                if STATS["bytes_down"] > MAX_TOTAL_BYTES: raise SystemExit("approved 15 MB budget exceeded; stop")
                return body, dict(r.headers)
        except (urllib.error.URLError, TimeoutError):
            if a == retries - 1: raise
            time.sleep(5 * (a + 1))

def cached(path):
    pv = path + ".provenance.json"
    if os.path.exists(path) and os.path.exists(pv):
        try: return json.load(open(pv))["sha256"] == hashlib.sha256(open(path, "rb").read()).hexdigest()
        except Exception: return False
    return False

def fresh_dir(d):
    os.makedirs(d, exist_ok=True)
    for f in os.listdir(d):
        if f.endswith(".provenance.json"): continue
        if not cached(os.path.join(d, f)): raise SystemExit(f"{d} not empty (unknown file {f}); refuse to mix downloads")
    return d

def write(outdir, name, body, queries, lic, attribution, version, bbox_key, bbox, note=""):
    path = os.path.join(outdir, name)
    with open(path, "wb") as f: f.write(body)
    prov = {"file": name, "source_urls_or_queries": queries, "retrieval_time_utc": utcnow(), "bytes": len(body),
            "sha256": sha256(body), "licence_id": lic[0], "licence_url": lic[1], "attribution": attribution,
            "source_version": version, bbox_key: bbox, "task": "M3-V2", "note": note}
    json.dump(prov, open(path + ".provenance.json", "w"), indent=1)
    STATS["files"].append({"path": path, "bytes": len(body), "sha256": prov["sha256"]})
    print("wrote", path, len(body))

def bgt(root):
    out = fresh_dir(f"{root}/raw/bgt-m3v2/rotterdam_slice1")
    for coll in BGT:
        name = f"{coll}.geojson"
        if cached(os.path.join(out, name)): print("cached", coll); continue
        kw = dict(f="json", limit=1000, bbox=",".join(map(str, NL_BBOX)), **{"bbox-crs": EPSG28992, "crs": EPSG28992})
        url = "https://api.pdok.nl/kadaster/bgt/ogc/v1/collections/%s/items?%s" % (coll, urllib.parse.urlencode(kw, safe=",:/"))
        feats, pages = [], []
        while url:
            body, _ = http_get(url); pages.append(url); d = json.loads(body); feats += d.get("features", [])
            url = next((l["href"] for l in d.get("links", []) if l.get("rel") == "next"), None)
            if url and not d.get("features"): break
        fc = json.dumps({"type": "FeatureCollection", "crs_epsg": 28992, "features": feats}).encode()
        write(out, name, fc, pages, ("CC0-1.0", "https://creativecommons.org/publicdomain/zero/1.0/"),
              "BGT, Kadaster / PDOK (CC0 1.0)", "BGT OGC API v1 current state (no version reported); not filtered by end date",
              "bbox_epsg28992", NL_BBOX, f"merged pages; {len(feats)} features")

def osm(root, slice_, bbox, epsg):
    from pyproj import Transformer
    t = Transformer.from_crs(epsg, 4326, always_xy=True)
    x0, y0, x1, y1 = bbox; xs, ys = zip(*[t.transform(x, y) for x in (x0, x1) for y in (y0, y1)])
    bb = f"{min(ys):.6f},{min(xs):.6f},{max(ys):.6f},{max(xs):.6f}"
    out = fresh_dir(f"{root}/raw/osm-m3v2/{slice_}"); name = "furniture_nodes.json"
    if cached(os.path.join(out, name)): print("cached osm", slice_); return
    ql = "[out:json][timeout:60];(" + "".join(f"{s}({bb});" for s in OSM_SEL) + ");out meta;"
    body = ep = None
    for ep in ["https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter"]:
        try: body, _ = http_get(ep, data=urllib.parse.urlencode({"data": ql}).encode()); break
        except Exception as ex: print("overpass endpoint failed", ep, ex); time.sleep(10)
    if body is None: print("OSM FAILED", slice_); return
    write(out, name, body, ["POST " + ep + " data=" + ql], ("ODbL-1.0", "https://opendatacommons.org/licenses/odbl/1-0/"),
          "(c) OpenStreetMap contributors, ODbL 1.0, https://www.openstreetmap.org/copyright",
          json.loads(body).get("osm3s", {}).get("timestamp_osm_base", "unknown"), f"bbox_epsg{epsg}", bbox,
          "LOCAL-ONLY (org.osm decision OPEN); bbox WGS84 " + bb)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--root", default="/home/tecnagamer/open3dearth-data"); ap.add_argument("--only", default="")
    a = ap.parse_args(); only = set(filter(None, a.only.split(",")))
    if shutil.disk_usage(a.root).free < MIN_FREE_BYTES: sys.exit("free space below reserve")
    on = lambda k: not only or k in only
    if on("bgt"): bgt(a.root)
    if on("osm"): osm(a.root, "rotterdam_slice1", NL_BBOX, 28992); osm(a.root, "bergen_slice1", NO_BBOX, 25833)
    STATS["elapsed_s"] = round(time.time() - STATS["t0"], 1)
    os.makedirs(f"{a.root}/logs", exist_ok=True)
    json.dump(STATS, open(f"{a.root}/logs/acquire_m3v2_{int(time.time())}.json", "w"), indent=1)
    print("requests", STATS["requests"], "bytes_down", STATS["bytes_down"], "elapsed_s", STATS["elapsed_s"])

if __name__ == "__main__": main()
