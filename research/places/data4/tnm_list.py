"""DATA-4: list USGS 3DEP products over the Baltimore City bbox with the TNM Access API (public, no key).
Saves every raw API page (untrusted JSON, parsed only) and a flat items.json per dataset into <out_dir>/<tag>/.
Run: python -I tnm_list.py <out_dir>        (out_dir must not exist yet; nothing is executed from responses)."""
import hashlib
import json
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

UA = {"User-Agent": "open3dearth-fetch"}
API = "https://tnmaccess.nationalmap.gov/api/v1/products"
BBOX = "-76.72423,39.18302,-76.51674,39.3841"          # DATA-1 city bbox (research/places/data2/NOTES.md section 1)
DATASETS = {"lpc": "Lidar Point Cloud (LPC)", "dem1m": "Digital Elevation Model (DEM) 1 meter"}
PAGE = 500


def utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def get(url, tries=3):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                b = r.read()
                return b, json.loads(b)
        except Exception as e:                                       # noqa: BLE001
            print(f"  retry {k + 1}: {e}", flush=True)
            time.sleep(5 * (k + 1))
    raise SystemExit(f"FAILED after {tries} tries: {url}")


def main(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    log = {"task": "DATA-4", "api": API, "bbox_wgs84": BBOX, "trust": "untrusted data; parse only with python -I",
           "started_utc": utc(), "datasets": {}}
    for tag, ds in DATASETS.items():
        d = out / tag
        d.mkdir()
        items, off, total = [], 0, None
        while True:
            q = API + "?" + urllib.parse.urlencode({"datasets": ds, "bbox": BBOX, "max": PAGE, "offset": off,
                                                     "outputFormat": "JSON"})
            b, j = get(q)
            (d / f"page_{off:06d}.json").write_bytes(b)
            if j.get("errors"):
                print(f"{tag}: API errors {j['errors']}", flush=True)
            total = j.get("total")
            got = j.get("items") or []
            items += got
            print(f"{tag}: offset {off} got {len(got)} total {total} sha256 {hashlib.sha256(b).hexdigest()[:12]}",
                  flush=True)
            off += len(got)
            if not got or off >= (total or 0):
                break
            time.sleep(1.0)
        (d / "items.json").write_text(json.dumps(items, indent=0))
        log["datasets"][tag] = {"dataset": ds, "api_total": total, "items": len(items)}
    log["finished_utc"] = utc()
    (out / "list_log.json").write_text(json.dumps(log, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
