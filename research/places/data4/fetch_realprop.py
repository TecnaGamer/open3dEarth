"""DATA-4: Baltimore City Real Property Information (Open Baltimore item 64110b108565433d8da40dd0e422064e), paged ArcGIS
REST query by OBJECTID (the DATA-1 fetch_stage1.py pattern: Esri JSON, outSR 4326, 2000 per page, >= 0.6 s between requests,
no authentication). Data minimisation: every field EXCEPT the personal owner / mailing fields (EXCLUDE). Writes into ONE new
empty directory: item.json, layer.json, object_ids.json, page_*.json, MANIFEST.json (url, bytes, sha256, UTC, headers),
MANIFEST.sha256, fetch_log.txt. Responses are untrusted data: only parsed as JSON, never executed.
Run: python -I fetch_realprop.py <dest_dir>"""
import hashlib
import json
import shutil
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

UA = {"User-Agent": "open3dearth-fetch"}
ITEM = "64110b108565433d8da40dd0e422064e"
LAYER = "https://baltegis.baltimorecity.gov/mapping/rest/services/CityView/RealProperty_OB/FeatureServer/0"
EXCLUDE = {"OWNER_1", "OWNER_2", "OWNER_3", "OWNER_ABBR", "MAILTOADD"}
CAP = 1_500_000_000
FLOOR = 100 * 1024 ** 3
PAGE = 2000
DROP_HEADERS = {"set-cookie"}
_last = [0.0]


def utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main(root):
    dest = Path(root)
    dest.mkdir(parents=True, exist_ok=False)
    logf = open(dest / "fetch_log.txt", "a")

    def say(s):
        print(s, flush=True)
        logf.write(f"{utc()} {s}\n")
        logf.flush()

    def fetch(url, tries=3):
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
            except Exception as e:                                   # noqa: BLE001
                say(f"  retry {k + 1}: {e}")
                time.sleep(5 * (k + 1))
        say(f"STOP: failed {tries} times: {url}")
        raise SystemExit(4)

    man = {"task": "DATA-4", "source": "realprop", "item": ITEM, "layer_url": LAYER,
           "approval": "owner 2026-12-16 stage 2 (requirements/USER_DIRECTIVE_2026-12-16_build_city.md)",
           "trust": "untrusted data; parse only with python -I", "format": "Esri JSON, outSR 4326",
           "excluded_fields": sorted(EXCLUDE), "started_utc": utc(), "files": {}}
    shalines = []

    def save(name, url, body, hdr, status, extra=None):
        (dest / name).write_bytes(body)
        h = hashlib.sha256(body).hexdigest()
        shalines.append(f"{h}  {name}\n")
        man["files"][name] = {"url": url, "bytes": len(body), "sha256": h, "retrieved_utc": utc(),
                              "http_status": status, "http_headers": hdr, **(extra or {})}

    iu = f"https://www.arcgis.com/sharing/rest/content/items/{ITEM}?f=json"
    b, h, s, d = fetch(iu)
    save("item.json", iu, b, h, s, {"licenseInfo_as_published": d.get("licenseInfo"),
                                    "accessInformation_as_published": d.get("accessInformation")})
    man["licence_as_published"] = d.get("licenseInfo")
    lu = LAYER + "?f=json"
    b, h, s, lay = fetch(lu)
    save("layer.json", lu, b, h, s)
    oid = next(f["name"] for f in lay["fields"] if f["type"] == "esriFieldTypeOID")
    fields = [f["name"] for f in lay["fields"] if f["name"] not in EXCLUDE]
    man["fields"] = fields
    page = min(PAGE, int(lay.get("maxRecordCount") or PAGE))
    qu = LAYER + "/query?" + urllib.parse.urlencode({"where": "1=1", "returnIdsOnly": "true", "f": "json"})
    b, h, s, ids = fetch(qu)
    save("object_ids.json", qu, b, h, s)
    L = sorted(ids["objectIds"])
    say(f"realprop: {len(L)} features, OID {oid} {L[0]}..{L[-1]}, page {page}, {len(fields)} fields "
        f"(excluded {sorted(EXCLUDE)})")
    total = got = 0
    for n, i in enumerate(range(0, len(L), page)):
        a, z = L[i], L[min(i + page, len(L)) - 1]
        q = LAYER + "/query?" + urllib.parse.urlencode({"where": f"{oid} >= {a} AND {oid} <= {z}",
                                                        "outFields": ",".join(fields), "returnGeometry": "true",
                                                        "outSR": "4326", "f": "json", "orderByFields": oid})
        b, h, s, d = fetch(q)
        feats = d.get("features", [])
        want = len(L[i:i + page])
        if len(feats) != want or d.get("exceededTransferLimit"):
            say(f"STOP: page {n}: {len(feats)} features, expected {want} (exceeded={d.get('exceededTransferLimit')})")
            raise SystemExit(5)
        leak = EXCLUDE & set(feats[0]["attributes"]) if feats else set()
        if leak:
            say(f"STOP: excluded fields returned {leak}")
            raise SystemExit(6)
        save(f"page_{n:05d}.json", q, b, h, s, {"features": len(feats), "oid_range": [a, z]})
        total += len(b)
        got += len(feats)
        if n % 10 == 0:
            say(f"  page {n}: {len(feats)} features, {len(b)} B, total {total / 1e6:.1f} MB")
        if total > CAP:
            say("STOP: source exceeds 1.5 GB cap")
            raise SystemExit(2)
        if shutil.disk_usage("/home").free < FLOOR:
            say("STOP: /home free under 100 GB")
            raise SystemExit(3)
        (dest / "MANIFEST.json").write_text(json.dumps(man, indent=1))
    man.update({"finished_utc": utc(), "features": got, "expected_features": len(L), "data_bytes": total})
    (dest / "MANIFEST.json").write_text(json.dumps(man, indent=1))
    (dest / "MANIFEST.sha256").write_text("".join(shalines))
    say(f"realprop: DONE {got} features, {total} B")


if __name__ == "__main__":
    main(sys.argv[1])
