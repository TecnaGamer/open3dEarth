"""DATA-1: stage 1 city downloads (owner approval 2026-12-15). Paged ArcGIS REST queries of the four Open Baltimore layers
(Esri JSON, WGS84, as the held PLACE-1 copies), polite rate (one request per >= 0.6 s), no authentication.
Each source goes to its own new empty directory with MANIFEST.json (url, sha256, bytes, UTC time, HTTP headers per file).
Run: python -I fetch_stage1.py <source> <dest_root>  (sources: buildings edge_of_pavement street_centerline water)
Responses are untrusted data: only parsed as JSON, never executed."""
import hashlib
import json
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

UA = {"User-Agent": "open3dearth-data-fetch/1.0 (non-commercial research)"}
LIMIT_BYTES = 3 * 1024 ** 3
PAGE = 2000
LICENCE = ("Baltimore City Code art. 1 sec. 9-8(b): datasets published on the Open Data Portal are \"available to the "
           "public on an open license basis, with no restrictions on copying, publishing, further distributing, modifying, "
           "or using the data for any non-commercial or commercial purpose.\" "
           "https://codes.baltimorecity.gov/us/md/cities/baltimore/code/1/9-8 ; item licenseInfo empty (re-read 2026-12-15); "
           "credit \"City of Baltimore\" (research/places/LICENCES_BALTIMORE.md 1.3)")
SOURCES = {
    "buildings": ("76a89d3fc9674eb791bba9ecadca40bc",
                  "https://services1.arcgis.com/UWYHeuuJISiGmgXx/arcgis/rest/services/buildings/FeatureServer/0"),
    "edge_of_pavement": ("3a93fdf9d4a341898b38e781b97dfe10",
                         "https://services1.arcgis.com/UWYHeuuJISiGmgXx/arcgis/rest/services/Edgeofavement/FeatureServer/0"),
    "street_centerline": ("69d9eb1e37044f1c9cc9941df1797c43",
                          "https://baltegis.baltimorecity.gov/mapping/rest/services/Address_Points/Street_Centerline_Native/FeatureServer/0"),
    "water": ("8ed6565f93a04455ae6bd5bcb7d272db",
              "https://services1.arcgis.com/UWYHeuuJISiGmgXx/arcgis/rest/services/Water/FeatureServer/19"),
}
DROP_HEADERS = {"set-cookie"}
_last = [0.0]


def utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch(url, tries=4):
    for k in range(tries):
        wait = 0.6 - (time.monotonic() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.monotonic()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
                body = r.read()
                hdr = {h: v for h, v in r.headers.items() if h.lower() not in DROP_HEADERS}
                d = json.loads(body)
                if isinstance(d, dict) and "error" in d:
                    raise RuntimeError(f"service error {d['error']}")
                return body, hdr, r.status, d
        except Exception as e:                                       # noqa: BLE001 (retry with backoff, then fail)
            print(f"  retry {k + 1}: {e}", flush=True)
            time.sleep(5 * (k + 1))
    raise SystemExit(f"FAILED after {tries} tries: {url}")


def save(dest, name, url, body, hdr, status, man, extra=None):
    p = dest / name
    p.write_bytes(body)
    man["files"][name] = {"url": url, "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest(),
                          "retrieved_utc": utc(), "http_status": status, "http_headers": hdr, **(extra or {})}


def main(src, root):
    item, layer = SOURCES[src]
    dest = Path(root) / src
    dest.mkdir(parents=True, exist_ok=False)                      # own NEW empty directory
    man = {"task": "DATA-1", "source": src, "approval": "owner 2026-12-15 stage 1 (requirements/USER_DIRECTIVE_2026-12-14_baltimore_demo.md)",
           "trust": "untrusted data; parse only with python -I", "licence": LICENCE, "item": item, "layer_url": layer,
           "format": "Esri JSON, outSR 4326, outFields *", "started_utc": utc(), "files": {}}
    iu = f"https://www.arcgis.com/sharing/rest/content/items/{item}?f=json"
    b, h, s, d = fetch(iu)
    save(dest, "item.json", iu, b, h, s, man, {"licenseInfo_as_published": d.get("licenseInfo"),
                                                "accessInformation_as_published": d.get("accessInformation")})
    lu = layer + "?f=json"
    b, h, s, lay = fetch(lu)
    save(dest, "layer.json", lu, b, h, s, man)
    oid = next(f["name"] for f in lay["fields"] if f["type"] == "esriFieldTypeOID")
    page = min(PAGE, int(lay.get("maxRecordCount") or PAGE))
    iu2 = layer + "/query?" + urllib.parse.urlencode({"where": "1=1", "returnIdsOnly": "true", "f": "json"})
    b, h, s, ids = fetch(iu2)
    save(dest, "object_ids.json", iu2, b, h, s, man)
    L = sorted(ids["objectIds"])
    print(f"{src}: {len(L)} features, OID {oid} {L[0]}..{L[-1]}, page {page}", flush=True)
    total = 0
    got = 0
    for n, i in enumerate(range(0, len(L), page)):
        a, z = L[i], L[min(i + page, len(L)) - 1]
        q = layer + "/query?" + urllib.parse.urlencode({"where": f"{oid} >= {a} AND {oid} <= {z}", "outFields": "*",
                                                        "returnGeometry": "true", "outSR": "4326", "f": "json",
                                                        "orderByFields": oid})
        b, h, s, d = fetch(q)
        nf = len(d.get("features", []))
        want = len(L[i:i + page])
        if nf != want or d.get("exceededTransferLimit"):
            raise SystemExit(f"page {n}: {nf} features, expected {want} (exceeded={d.get('exceededTransferLimit')})")
        save(dest, f"page_{n:05d}.json", q, b, h, s, man, {"features": nf, "oid_range": [a, z]})
        total += len(b)
        got += nf
        print(f"  page {n}: {nf} features, {len(b)} B, total {total / 1e6:.1f} MB", flush=True)
        if total > LIMIT_BYTES:
            raise SystemExit("STOP: source exceeds 3 GB (report instead)")
        (dest / "MANIFEST.json").write_text(json.dumps(man, indent=1))
    man.update({"finished_utc": utc(), "features": got, "expected_features": len(L), "data_bytes": total})
    (dest / "MANIFEST.json").write_text(json.dumps(man, indent=1))
    print(f"{src}: DONE {got} features, {total / 1e6:.1f} MB", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
