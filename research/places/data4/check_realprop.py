"""DATA-4: verify the real-property download: sha256 of every file vs MANIFEST.json, feature count vs the id list, unique
ids, excluded personal fields absent, WGS84, geometry present, YEAR_BUILD / STRUCTAREA fill. Prints a summary only (no
personal values). Run: python -I check_realprop.py <realprop_dir>"""
import hashlib
import json
import sys
from pathlib import Path


def main(d):
    d = Path(d)
    man = json.loads((d / "MANIFEST.json").read_text())
    bad = [n for n, v in man["files"].items() if hashlib.sha256((d / n).read_bytes()).hexdigest() != v["sha256"]]
    ids = set()
    n = nogeom = yb = sa = 0
    wkids = set()
    years = []
    leak = set()
    excl = set(man["excluded_fields"])
    for p in sorted(d.glob("page_*.json")):
        j = json.loads(p.read_text())
        wkids.add((j.get("spatialReference") or {}).get("latestWkid") or (j.get("spatialReference") or {}).get("wkid"))
        for f in j["features"]:
            a = f["attributes"]
            leak |= excl & set(a)
            ids.add(a["OBJECTID"])
            n += 1
            if not (f.get("geometry") or {}).get("rings"):
                nogeom += 1
            y = a.get("YEAR_BUILD")
            if y and y > 0:
                yb += 1
                years.append(y)
            if a.get("STRUCTAREA"):
                sa += 1
    years.sort()
    q = (lambda k: years[int(k * (len(years) - 1))]) if years else (lambda k: None)
    print(json.dumps({"sha256_mismatches": bad, "files": len(man["files"]), "features": n, "unique_ids": len(ids),
                      "expected": man.get("expected_features"), "excluded_fields_present": sorted(leak),
                      "wkids": sorted(map(str, wkids)), "no_geometry": nogeom, "year_build_gt0": yb,
                      "year_build_quantiles_0_5_50_95_100": [q(0), q(0.05), q(0.5), q(0.95), q(1)],
                      "structarea_nonzero": sa, "data_bytes": man.get("data_bytes")}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
