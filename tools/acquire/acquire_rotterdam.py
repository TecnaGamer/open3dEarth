#!/usr/bin/env python3
"""DATA-2: acquire one bounded Rotterdam slice (public open data, no accounts/keys).

Idempotent: a file is skipped when it exists and its sha256 matches the provenance JSON.
Rate limited (>= 1 s between requests), generic User-Agent, free-space check first.
Run: nice -n 19 python acquire_rotterdam.py [--root DIR] [--only src1,src2]
Stdlib only. Downloaded content is untrusted data; nothing is executed.
"""
import argparse, hashlib, json, os, shutil, sys, time, urllib.parse, urllib.request, urllib.error
from datetime import datetime, timezone

UA = "open3dearth-research-client"
BBOX = (92300.0, 435400.0, 93300.0, 436400.0)  # EPSG:28992 xmin,ymin,xmax,ymax = 1.0 km2
SLICE = "rotterdam_slice1"
MIN_FREE_BYTES = 150 * 10**9 + 2 * 10**9  # 150 GB reserve + headroom for this job
RATE_S = 1.0
EPSG28992 = "http://www.opengis.net/def/crs/EPSG/0/28992"

LIC = {
    "CC0": ("CC0-1.0", "Creative Commons Zero 1.0", "https://creativecommons.org/publicdomain/zero/1.0/"),
    "CCBY": ("CC-BY-4.0", "Creative Commons Attribution 4.0", "https://creativecommons.org/licenses/by/4.0/"),
    "PDM": ("PDM-1.0", "Public Domain Mark 1.0", "https://creativecommons.org/publicdomain/mark/1.0/"),
    "ODBL": ("ODbL-1.0", "Open Database License 1.0", "https://opendatacommons.org/licenses/odbl/1-0/"),
}
BGT_COLLECTIONS = ["tunneldeel", "overbruggingsdeel", "kunstwerkdeel_vlak", "kunstwerkdeel_lijn", "kunstwerkdeel_punt",
                   "waterdeel", "ondersteunendwaterdeel", "wegdeel", "ondersteunendwegdeel", "onbegroeidterreindeel",
                   "begroeidterreindeel", "pand", "spoor", "overigbouwwerk", "scheiding_vlak"]

STATS = {"requests": 0, "bytes_down": 0, "t0": time.time(), "files": []}
_last = [0.0]

def utcnow():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def http_get(url, data=None, retries=3):
    for a in range(retries):
        wait = RATE_S - (time.time() - _last[0])
        if wait > 0: time.sleep(wait)
        _last[0] = time.time()
        req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Accept": "*/*"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                body = r.read(); STATS["requests"] += 1; STATS["bytes_down"] += len(body)
                return body, dict(r.headers)
        except (urllib.error.URLError, TimeoutError) as e:
            if a == retries - 1: raise
            time.sleep(5 * (a + 1))

def sha256(b): return hashlib.sha256(b).hexdigest()

def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""): h.update(c)
    return h.hexdigest()

def cached(path):
    pv = path + ".provenance.json"
    if os.path.exists(path) and os.path.exists(pv):
        try:
            if json.load(open(pv))["sha256"] == sha256_file(path): return True
        except Exception: pass
    return False

def write(outdir, name, body, queries, lic, attribution, version, note=""):
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, name)
    with open(path, "wb") as f: f.write(body)
    lid, lname, lurl = LIC[lic]
    prov = {"file": name, "source_urls_or_queries": queries, "retrieval_time_utc": utcnow(), "bytes": len(body),
            "sha256": sha256(body), "licence_id": lid, "licence_name": lname, "licence_url": lurl,
            "attribution": attribution, "source_version": version, "bbox_epsg28992": BBOX, "task": "DATA-2", "note": note}
    json.dump(prov, open(path + ".provenance.json", "w"), indent=1)
    STATS["files"].append({"path": path, "bytes": len(body), "sha256": prov["sha256"]})
    print("wrote", path, len(body))

def q(base, **kw): return base + "?" + urllib.parse.urlencode(kw, safe=",:/")

def paged_geojson(url):
    """Follow rel=next; return merged FeatureCollection bytes + list of page URLs + last meta."""
    feats, pages = [], []
    while url:
        body, _ = http_get(url); pages.append(url)
        d = json.loads(body); feats += d.get("features", [])
        url = next((l["href"] for l in d.get("links", []) if l.get("rel") == "next"), None)
        if url and not d.get("features"): break
    fc = {"type": "FeatureCollection", "crs_epsg": 28992, "features": feats}
    return json.dumps(fc).encode(), pages

def ogc_collection(src, base, coll, lic, attr, version, extra=None):
    out = f"{ROOT}/raw/{src}/{SLICE}"
    name = f"{coll}.geojson"
    if cached(os.path.join(out, name)): print("cached", src, coll); return
    kw = dict(f="json", limit=1000, bbox=",".join(map(str, BBOX)), **{"bbox-crs": EPSG28992, "crs": EPSG28992})
    kw.update(extra or {})
    body, pages = paged_geojson(q(f"{base}/collections/{coll}/items", **kw))
    write(out, name, body, pages, lic, attr, version, f"merged pages; {len(json.loads(body)['features'])} features")

def get_ahn_dtm():
    out = f"{ROOT}/raw/ahn4-dtm/{SLICE}"; name = "dtm_05m.tif"
    if cached(os.path.join(out, name)): print("cached dtm"); return
    x0, y0, x1, y1 = BBOX
    base = "https://service.pdok.nl/rws/ahn/wcs/v1_0"
    url = base + "?" + urllib.parse.urlencode([("SERVICE", "WCS"), ("VERSION", "2.0.1"), ("REQUEST", "GetCoverage"),
        ("COVERAGEID", "dtm_05m"), ("FORMAT", "image/tiff"), ("SUBSET", f"x({x0},{x1})"), ("SUBSET", f"y({y0},{y1})")], safe="(),")
    body, hdr = http_get(url)
    if body[:4] not in (b"II*\x00", b"MM\x00*"): raise RuntimeError("WCS did not return GeoTIFF: " + body[:300].decode("utf8", "replace"))
    write(out, name, body, [url], "CC0", "Actueel Hoogtebestand Nederland (AHN) DTM 0.5 m, Rijkswaterstaat via PDOK WCS",
          "AHN4 per DATA-1 catalogue record (current service; flown 2020-2022); exact vintage not reported by WCS", "GeoTIFF, heights m NAP")

def get_ahn_pointcloud_size():
    """Size check only (HEAD); whole 6.25x5 km LAZ tiles are ~8 GB: skipped per task rule (> 1 GB)."""
    out = f"{ROOT}/raw/ahn4-laz/{SLICE}"; os.makedirs(out, exist_ok=True); res = {}
    for t in ["37EN1", "37EN2", "37EZ1", "37EZ2"]:
        u = f"https://basisdata.nl/hwh-ahn/ahn4/01_LAZ/C_{t}.LAZ"
        req = urllib.request.Request(u, method="HEAD", headers={"User-Agent": UA}); time.sleep(RATE_S)
        try:
            with urllib.request.urlopen(req, timeout=60) as r: res[t] = int(r.headers.get("Content-Length", -1))
        except Exception as e: res[t] = f"error {e}"
    json.dump({"decision": "SKIPPED: whole-tile LAZ > 1 GB limit", "head_content_length_bytes": res, "checked_utc": utcnow(),
               "licence_id": "CC0-1.0 (AHN4 per DATA-1)"}, open(out + "/SKIPPED.json", "w"), indent=1)
    print("AHN LAZ tile sizes", res)

def get_3dbag():
    out = f"{ROOT}/raw/3dbag/{SLICE}"; name = "pand_pages.jsonl"
    if cached(os.path.join(out, name)): print("cached 3dbag"); return
    url = q("https://api.3dbag.nl/collections/pand/items", bbox=",".join(map(str, BBOX)), limit=100)
    lines, pages, seen = [], [], set()
    while url and url not in seen:
        seen.add(url); body, _ = http_get(url); pages.append(url); d = json.loads(body)
        lines.append(json.dumps(d)); nf = len(d.get("features", []))
        url = next((l["href"] for l in d.get("links", []) if l.get("rel") == "next"), None)
        if nf == 0: break
    meta = json.loads(lines[0]).get("numberMatched")
    write(out, name, ("\n".join(lines) + "\n").encode(), pages, "CCBY",
          "Contains 3D BAG data, TU Delft 3D geoinformation / Kadaster / 3DBAG (CC BY 4.0), https://3dbag.nl", "3D BAG via api.3dbag.nl (version in file metadata/ not reported by API)",
          f"one JSON page per line; numberMatched={meta}")

def get_osm():
    from pyproj import Transformer  # only for bbox reprojection
    t = Transformer.from_crs(28992, 4326, always_xy=True)
    x0, y0, x1, y1 = BBOX; xs, ys = zip(*[t.transform(x, y) for x in (x0, x1) for y in (y0, y1)])
    s, w, n, e = min(ys), min(xs), max(ys), max(xs); bb = f"{s:.6f},{w:.6f},{n:.6f},{e:.6f}"
    ql = f'[out:json][timeout:60];(way["building"]({bb});way["highway"]({bb});way["bridge"]({bb});way["tunnel"]({bb});way["waterway"]({bb});way["natural"="water"]({bb});relation["natural"="water"]({bb}););out body geom;'
    out = f"{ROOT}/raw/osm/{SLICE}"; name = "overpass.json"
    if cached(os.path.join(out, name)): print("cached osm"); return
    body = None
    for ep in ["https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]:
        try:
            body, _ = http_get(ep, data=urllib.parse.urlencode({"data": ql}).encode()); break
        except Exception as ex: print("overpass endpoint failed", ep, ex); time.sleep(10)
    if body is None: print("OSM FAILED on all endpoints"); return
    write(out, name, body, ["POST " + ep + " data=" + ql], "ODBL",
          "(c) OpenStreetMap contributors, ODbL 1.0, https://www.openstreetmap.org/copyright",
          json.loads(body).get("osm3s", {}).get("timestamp_osm_base", "unknown"), "comparison source only; bbox WGS84 " + bb)

def main():
    global ROOT
    ap = argparse.ArgumentParser(); ap.add_argument("--root", default="/home/tecnagamer/open3dearth-data"); ap.add_argument("--only", default="")
    a = ap.parse_args(); ROOT = a.root; only = set(filter(None, a.only.split(",")))
    free = shutil.disk_usage(ROOT).free
    if free < MIN_FREE_BYTES: sys.exit(f"free space {free} < required {MIN_FREE_BYTES}")
    on = lambda k: not only or k in only
    if on("ahn"): get_ahn_dtm(); get_ahn_pointcloud_size()
    if on("bgt"):
        for c in BGT_COLLECTIONS:
            ogc_collection("bgt", "https://api.pdok.nl/kadaster/bgt/ogc/v1", c, "CC0", "BGT, Kadaster / PDOK (CC0 1.0)", "BGT OGC API current state (no version reported); features not filtered by registration end date")
    if on("nwb"):
        for c in ["wegvakken", "hectopunten"]:
            ogc_collection("nwb", "https://api.pdok.nl/rws/nationaal-wegenbestand-wegen/ogc/v1", c, "CC0", "NWB Wegen, Rijkswaterstaat via PDOK (CC0 1.0)", "NWB OGC API current (no version reported)")
    if on("bag"): ogc_collection("bag", "https://api.pdok.nl/kadaster/bag/ogc/v2", "pand", "PDM", "BAG, Kadaster via PDOK (Public Domain Mark 1.0)", "BAG OGC API v2 current")
    if on("3dbag"): get_3dbag()
    if on("osm"): get_osm()
    STATS["elapsed_s"] = round(time.time() - STATS["t0"], 1)
    os.makedirs(f"{ROOT}/logs", exist_ok=True)
    json.dump(STATS, open(f"{ROOT}/logs/acquire_rotterdam_{int(time.time())}.json", "w"), indent=1)
    print("requests", STATS["requests"], "bytes_down", STATS["bytes_down"], "elapsed_s", STATS["elapsed_s"])

if __name__ == "__main__": main()
