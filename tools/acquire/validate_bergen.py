"""DATA-3 validation (run with the venv python -I). Reads untrusted data only via json/zipfile/re/rasterio/shapely."""
import json, zipfile, re, collections, math
import numpy as np, rasterio
from shapely import wkt
from shapely.geometry import box, Polygon
R = "/home/tecnagamer/open3dearth-data/raw"; S = "bergen_slice1"
BBOX = (-31670, 6733100, -30670, 6734100); bb = box(*BBOX)
for nm in ("hoydedata-dtm/%s/dtm_1m.tif", "hoydedata-dom/%s/dom_1m.tif"):
    with rasterio.open(f"{R}/{nm % S}") as r:
        a = r.read(1); ok = np.isfinite(a)
        print(nm % S, "crs", r.crs, "bounds", tuple(r.bounds), "shape", a.shape, "res", r.res, "nodata", r.nodata, "nan", int((~ok).sum()),
              "min/max/mean/std %.2f %.2f %.2f %.2f" % (a[ok].min(), a[ok].max(), a[ok].mean(), a[ok].std()), "share<=0.5m %.3f" % (a[ok] <= 0.5).mean())
        if "dtm" in nm: dtm = a
        else: dom = a
d = dom - dtm; print("DOM-DTM: min %.2f max %.2f share>2m %.3f share<-0.5 %.4f" % (d.min(), d.max(), (d > 2).mean(), (d < -0.5).mean()))
gy, gx = np.gradient(dtm, 1.0); sl = np.degrees(np.arctan(np.hypot(gx, gy))); print("slope deg mean %.1f p95 %.1f max %.1f share>30deg %.3f" % (sl.mean(), np.percentile(sl, 95), sl.max(), (sl > 30).mean()))
def inb(wk):
    try: return wkt.loads(wk).intersects(bb)
    except Exception: return None
for f in ("vegobjekter_60_bru", "vegobjekter_67_tunnellop"):
    d = json.load(open(f"{R}/nvdb/{S}/{f}.json")); ob = d["objekter"]
    ids = [o["id"] for o in ob]; print(f, "n", len(ob), "unique ids", len(set(ids)), "srids", collections.Counter(o["geometri"]["srid"] for o in ob if "geometri" in o))
    for o in ob:
        eg = {e["navn"]: e.get("verdi") for e in o.get("egenskaper", [])}
        g = wkt.loads(o["geometri"]["wkt"]); print("  ", o["id"], eg.get("Navn"), "|", eg.get("Brukategori") or eg.get("Brutus_bruksnummer") or "", "| len %.0f m" % g.length, "| bounds", tuple(round(x) for x in g.bounds), "| intersects bbox", g.intersects(bb), "| start", o["metadata"]["startdato"], "| end", o["metadata"].get("sluttdato"))
d = json.load(open(f"{R}/nvdb/{S}/veglenkesekvenser_segmentert.json")); ob = d["objekter"]
print("vegnett segments", len(ob), "types", collections.Counter(o.get("typeVeg") for o in ob).most_common(6), "srids", collections.Counter(o["geometri"]["srid"] for o in ob if "geometri" in o), "with sluttdato", sum(1 for o in ob if o["metadata"].get("sluttdato")), "keys", sorted(ob[0].keys()))
d = json.load(open(f"{R}/osm/{S}/overpass.json")); el = d["elements"]; c = collections.Counter(e["type"] for e in el)
tg = lambda e: e.get("tags", {})
print("OSM elements", len(el), dict(c), "timestamp", d["osm3s"]["timestamp_osm_base"], "buildings", sum(1 for e in el if "building" in tg(e)), "highway", sum(1 for e in el if "highway" in tg(e)), "bridge", sum(1 for e in el if "bridge" in tg(e)), "tunnel", sum(1 for e in el if "tunnel" in tg(e)), "water(natural=water|coastline|waterway)", sum(1 for e in el if tg(e).get("natural") in ("water", "coastline") or "waterway" in tg(e)), "railway", sum(1 for e in el if "railway" in tg(e)))
print("  OSM named bridges", sorted({tg(e).get("name") for e in el if "bridge" in tg(e) and tg(e).get("name")}), "named tunnels", sorted({tg(e).get("name") for e in el if "tunnel" in tg(e) and tg(e).get("name")}))
z = zipfile.ZipFile(f"{R}/n50/{S}/Basisdata_4601_Bergen_25833_N50Kartdata_GML.zip")
pat = re.compile(r"<app:(\w+) gml:id=\"[^\"]+\">(.*?)</app:\1>", re.S)
for part, want in (("BygningerOgAnlegg", {"Bygning", "KaiBrygge"}), ("Arealdekke", {"Havflate", "Elv", "Innsjo", "InnsjoRegulert", "ElvBekk", "Kystkontur"}), ("Samferdsel", {"Veglenke", "Bane"})):
    txt = z.read(f"Basisdata_4601_Bergen_25833_N50{part}_GML.gml").decode("utf8"); cnt = collections.Counter(); inall = collections.Counter(); hasfields = collections.Counter()
    for m in pat.finditer(txt):
        t = m.group(1); inall[t] += 1
        nums = [float(x) for pl in re.findall(r"<gml:posList[^>]*>([^<]*)<", m.group(2)) for x in pl.split()]
        if not nums: continue
        xs, ys = nums[0::2], nums[1::2]
        if max(xs) >= BBOX[0] and min(xs) <= BBOX[2] and max(ys) >= BBOX[1] and min(ys) <= BBOX[3]: cnt[t] += 1
    print("N50", part, "total", dict(inall.most_common(8)), "| bbox-envelope hits", dict(cnt.most_common()))
