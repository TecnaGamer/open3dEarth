#!/usr/bin/env python3
"""DATA-3: acquire one bounded Bergen slice (public open data, no accounts/keys/registration).

Slice: Nygard / Nygardstunnelen / Floyfjell, central Bergen. BBOX in EPSG:25833 (see DATA-3.md).
Idempotent: a file is skipped when it exists and its sha256 matches its provenance JSON.
Rate limited (>= 1 s between requests), generic UA + X-Client, free-space check first.
Run: nice -n 19 <venv>/bin/python -I acquire_bergen.py [--root DIR] [--only dtm,dom,nvdb,osm,n50]
Stdlib only, except pyproj for the OSM bbox reprojection. Downloaded content is untrusted data; nothing is executed.
"""
import argparse, hashlib, json, os, shutil, sys, time, urllib.parse, urllib.request, urllib.error
from datetime import datetime, timezone

CLIENT = "open3dearth-research-client"
BBOX = (-31670.0, 6733100.0, -30670.0, 6734100.0)  # EPSG:25833 xmin,ymin,xmax,ymax = 1.0 km2
SLICE = "bergen_slice1"
MIN_FREE_BYTES = 150 * 10**9 + 2 * 10**9
RATE_S = 1.0
LIC = {
    "CCBY": ("CC-BY-4.0", "Creative Commons Attribution 4.0", "https://creativecommons.org/licenses/by/4.0/"),
    "NLOD": ("NLOD-2.0", "Norwegian Licence for Open Government Data 2.0", "https://data.norge.no/nlod/en/2.0"),
    "ODBL": ("ODbL-1.0", "Open Database License 1.0", "https://opendatacommons.org/licenses/odbl/1-0/"),
    "KV_NOCOND": ("CC-BY-4.0 (dataset, per DATA-1 4a); service record: INSPIRE noConditionsApply",
                  "Kartverket Hoydedata; service metadata states no conditions apply, dataset records state CC BY 4.0",
                  "https://creativecommons.org/licenses/by/4.0/"),
}
STATS = {"requests": 0, "bytes_down": 0, "t0": time.time(), "files": []}
_last = [0.0]
def utcnow(): return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def http_get(url, data=None, retries=3, headers=None):
    for a in range(retries):
        wait = RATE_S - (time.time() - _last[0])
        if wait > 0: time.sleep(wait)
        _last[0] = time.time()
        h = {"User-Agent": CLIENT, "X-Client": CLIENT, "Accept": "*/*"}; h.update(headers or {})
        req = urllib.request.Request(url, data=data, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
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

def write(src, name, body, queries, lic, attribution, version, note=""):
    outdir = f"{ROOT}/raw/{src}/{SLICE}"; os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, name)
    with open(path, "wb") as f: f.write(body)
    lid, lname, lurl = LIC[lic]
    prov = {"file": name, "source_urls_or_queries": queries, "retrieval_time_utc": utcnow(), "bytes": len(body),
            "sha256": sha256(body), "licence_id": lid, "licence_name": lname, "licence_url": lurl,
            "attribution": attribution, "source_version": version, "bbox_epsg25833": BBOX, "task": "DATA-3", "note": note}
    json.dump(prov, open(path + ".provenance.json", "w"), indent=1, ensure_ascii=False)
    STATS["files"].append({"path": path, "bytes": len(body), "sha256": prov["sha256"]})
    print("wrote", path, len(body))

def is_cached(src, name):
    if cached(f"{ROOT}/raw/{src}/{SLICE}/{name}"): print("cached", src, name); return True
    return False

BB = ",".join(str(int(v)) for v in BBOX)

def get_wcs(src, cov, name, what):
    if is_cached(src, name): return
    url = ("https://wcs.geonorge.no/skwms1/wcs.hoyde-%s-nhm-25833?" % src.split("-")[1]) + urllib.parse.urlencode(
        [("SERVICE", "WCS"), ("VERSION", "1.0.0"), ("REQUEST", "GetCoverage"), ("COVERAGE", cov), ("CRS", "EPSG:25833"),
         ("BBOX", BB), ("WIDTH", 1000), ("HEIGHT", 1000), ("FORMAT", "GeoTIFF")], safe=",:")
    body, _ = http_get(url)
    if body[:4] not in (b"II*\x00", b"MM\x00*"): raise RuntimeError("WCS did not return GeoTIFF: " + body[:300].decode("utf8", "replace"))
    write(src, name, body, [url], "KV_NOCOND", "Kartverket, Nasjonal hoydemodell (Hoydedata), CC BY 4.0 per dataset records",
          "Kartverket WCS wcs.hoyde-%s-nhm-25833, coverage %s; acquisition project/year not reported by WCS (national mosaic)" % (src.split("-")[1], cov),
          what + "; WCS 1.0.0 (2.0.1 GetCoverage returns HTTP 400 on this ArcGIS server); 1000x1000 at 1 m, float32, no nodata value")

def nvdb_pages(url):
    objs, pages = [], []
    while url:
        body, _ = http_get(url); pages.append(url); d = json.loads(body)
        objs += d.get("objekter", [])
        nxt = (d.get("metadata") or {}).get("neste"); url = nxt["href"] if nxt and d.get("objekter") else None
    return objs, pages

def get_nvdb():
    base = "https://nvdbapiles.atlas.vegvesen.no"
    common = dict(kartutsnitt=BB, srid="EPSG_5973", antall=1000)
    for ty, nm in ((60, "bru"), (67, "tunnellop")):
        name = f"vegobjekter_{ty}_{nm}.json"
        if is_cached("nvdb", name): continue
        u = base + f"/vegobjekter/{ty}?" + urllib.parse.urlencode(dict(common, inkluder="metadata,egenskaper,geometri,lokasjon"), safe=",")
        objs, pages = nvdb_pages(u)
        body = json.dumps({"vegobjekttype": ty, "crs_epsg": 25833, "note": "kartutsnitt returns whole objects intersecting bbox", "objekter": objs}, ensure_ascii=False).encode()
        write("nvdb", name, body, pages, "NLOD", "Contains data from NVDB, Statens vegvesen (NLOD 2.0)", "NVDB Les API v4 live (no version reported)", f"{len(objs)} objects")
    name = "veglenkesekvenser_segmentert.json"
    if not is_cached("nvdb", name):
        u = base + "/vegnett/veglenkesekvenser/segmentert?" + urllib.parse.urlencode(common, safe=",")
        # road network segments (geometry + vegsystemreferanse); page via metadata.neste
        pages, objs = [], []; url = u
        while url:
            body, _ = http_get(url); pages.append(url); d = json.loads(body)
            objs += d.get("objekter", []); nxt = (d.get("metadata") or {}).get("neste")
            url = nxt["href"] if nxt and d.get("objekter") else None
        body = json.dumps({"crs_epsg": 25833, "objekter": objs}, ensure_ascii=False).encode()
        write("nvdb", name, body, pages, "NLOD", "Contains data from NVDB, Statens vegvesen (NLOD 2.0)", "NVDB Les API v4 live (no version reported)", f"{len(objs)} road segments (segmentert)")

def get_osm():
    from pyproj import Transformer
    t = Transformer.from_crs(25833, 4326, always_xy=True)
    x0, y0, x1, y1 = BBOX; xs, ys = zip(*[t.transform(x, y) for x in (x0, x1) for y in (y0, y1)])
    bb = f"{min(ys):.6f},{min(xs):.6f},{max(ys):.6f},{max(xs):.6f}"
    ql = ('[out:json][timeout:90];(' + "".join(f'way{k}({bb});' for k in ['["building"]', '["highway"]', '["bridge"]', '["tunnel"]', '["waterway"]', '["natural"="water"]', '["natural"="coastline"]', '["railway"]', '["man_made"="pier"]'])
          + f'relation["natural"="water"]({bb});relation["building"]({bb});relation["type"="multipolygon"]["bridge"]({bb}););out body geom;')
    name = "overpass.json"
    if is_cached("osm", name): return
    body = None
    for ep in ["https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]:
        try: body, _ = http_get(ep, data=urllib.parse.urlencode({"data": ql}).encode()); break
        except Exception as ex: print("overpass endpoint failed", ep, ex); time.sleep(10)
    if body is None: print("OSM FAILED on all endpoints"); return
    write("osm", name, body, ["POST " + ep + " data=" + ql], "ODBL", "(c) OpenStreetMap contributors, ODbL 1.0, https://www.openstreetmap.org/copyright",
          json.loads(body).get("osm3s", {}).get("timestamp_osm_base", "unknown"), "comparison source; bbox WGS84 (s,w,n,e) " + bb)

def get_n50():
    name = "Basisdata_4601_Bergen_25833_N50Kartdata_GML.zip"
    if is_cached("n50", name): return
    url = "https://nedlasting.geonorge.no/geonorge/Basisdata/N50Kartdata/GML/" + name
    body, hdr = http_get(url)
    if body[:2] != b"PK": raise RuntimeError("N50 not a zip")
    write("n50", name, body, [url], "CCBY", "(c) Kartverket, N50 Kartdata, CC BY 4.0", "Last-Modified " + hdr.get("Last-Modified", "unknown") + "; catalogue uuid ea192681-d039-42ec-b1bc-f3ce04c189ac, DateUpdated 2026-11-28",
          "WHOLE Bergen kommune (4601) GML; this distribution is not clipped to the bbox (clip in validation/compiler); GML zip")

def main():
    global ROOT
    ap = argparse.ArgumentParser(); ap.add_argument("--root", default="/home/tecnagamer/open3dearth-data"); ap.add_argument("--only", default="")
    a = ap.parse_args(); ROOT = a.root; only = set(filter(None, a.only.split(",")))
    free = shutil.disk_usage(ROOT).free
    if free < MIN_FREE_BYTES: sys.exit(f"free space {free} < required {MIN_FREE_BYTES}")
    on = lambda k: not only or k in only
    if on("dtm"): get_wcs("hoydedata-dtm", "nhm_dtm_topo_25833", "dtm_1m.tif", "DTM (terrain, ground-only)")
    if on("dom"): get_wcs("hoydedata-dom", "nhm_dom_topo_25833", "dom_1m.tif", "DOM (surface model incl. buildings/vegetation)")
    if on("nvdb"): get_nvdb()
    if on("osm"): get_osm()
    if on("n50"): get_n50()
    STATS["elapsed_s"] = round(time.time() - STATS["t0"], 1)
    os.makedirs(f"{ROOT}/logs", exist_ok=True)
    json.dump(STATS, open(f"{ROOT}/logs/acquire_bergen_{int(time.time())}.json", "w"), indent=1)
    print("requests", STATS["requests"], "bytes_down", STATS["bytes_down"], "elapsed_s", STATS["elapsed_s"])

if __name__ == "__main__": main()
