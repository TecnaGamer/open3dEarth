"""DATA-3: synthetic check of merge_osm_tiles.py (run: python -I test_merge_osm_tiles.py). Three tiles:
- way 10 crosses the t0/t1 edge: identical copies in both -> kept once, not a conflict;
- way 11 differs between t0 (old base) and t1 (new base) -> kept from t1, one differing copy recorded;
- node 5 on the shared edge in both tiles; relation 7 in all three tiles;
- a bad sha256 / an incomplete manifest / a tile with a runtime remark must be refused."""
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
MERGE = HERE / "merge_osm_tiles.py"


def way(i, pts, tags=None):
    return {"type": "way", "id": i, "bounds": {}, "nodes": list(range(100 * i, 100 * i + len(pts))),
            "geometry": [{"lat": a, "lon": b} for a, b in pts], "tags": tags or {"highway": "residential"}}


def tile(base, els, remark=None):
    d = {"version": 0.6, "generator": "Overpass API test", "osm3s": {"timestamp_osm_base": base, "copyright": "x"},
         "elements": els}
    if remark:
        d["remark"] = remark
    return json.dumps(d, indent=1).encode()


def build(td, tiles, status="ALL TILES OK", corrupt=None):
    man = {"status": status, "licence": "ODbL", "credit": "(c) OSM", "bbox_wgs84_w_s_e_n": [0, 0, 1, 1], "tiles": {}}
    for n, (base, body) in tiles.items():
        (td / f"{n}.json").write_bytes(body)
        man["tiles"][n] = {"status": "ok", "file": f"{n}.json", "bytes": len(body),
                           "sha256": hashlib.sha256(body).hexdigest() if n != corrupt else "0" * 64,
                           "osm3s": {"timestamp_osm_base": base}}
    (td / "MANIFEST.json").write_text(json.dumps(man))


def run(td):
    out = td / "out" / "m.json"
    out.parent.mkdir(exist_ok=True)
    p = subprocess.run([sys.executable, "-I", str(MERGE), str(td), str(out)], capture_output=True, text=True)
    return p, out


def main():
    rel = {"type": "relation", "id": 7, "members": [{"type": "way", "ref": 10, "role": "outer",
                                                      "geometry": [{"lat": 0.1, "lon": 0.1}]}], "tags": {"type": "route"}}
    n5 = {"type": "node", "id": 5, "lat": 0.5, "lon": 0.5, "tags": {"amenity": "bench"}}
    n6 = {"type": "node", "id": 6, "lat": 0.2, "lon": 0.2, "tags": {"shop": "x"}}
    w10 = way(10, [(0.4, 0.4), (0.6, 0.6)])
    w11_old = way(11, [(0.1, 0.1), (0.2, 0.2)])
    w11_new = way(11, [(0.1, 0.1), (0.2, 0.25)])
    good = {"t0": ("2026-01-01T00:00:00Z", tile("2026-01-01T00:00:00Z", [n5, n6, w10, w11_old, rel])),
            "t1": ("2026-01-01T01:00:00Z", tile("2026-01-01T01:00:00Z", [n5, w10, w11_new, rel])),
            "t2": ("2026-01-01T00:30:00Z", tile("2026-01-01T00:30:00Z", [rel]))}
    fails = []
    with tempfile.TemporaryDirectory() as t:
        td = Path(t)
        build(td, good)
        p, out = run(td)
        if p.returncode:
            fails.append(f"good case failed: {p.stderr[-2000:]}")
        else:
            doc = json.loads(out.read_bytes())
            ids = [(e["type"], e["id"]) for e in doc["elements"]]
            if ids != [("node", 5), ("node", 6), ("way", 10), ("way", 11), ("relation", 7)]:
                fails.append(f"ids/order {ids}")
            w11 = [e for e in doc["elements"] if e["id"] == 11][0]
            if w11["geometry"][1]["lon"] != 0.25:
                fails.append("way 11 not from the newest tile")
            prov = json.loads((out.parent / "m.json.provenance.json").read_text())
            if prov["differing_copies"] != 1 or prov["differing_examples"][0]["element"] != "way/11":
                fails.append(f"differing copies {prov['differing_copies']} {prov['differing_examples']}")
            if prov["duplicate_ids_in_output"] != 0 or prov["elements"] != {"node": 2, "way": 2, "relation": 1}:
                fails.append(f"counts {prov['elements']}")
            if prov["elements_in_tiles"] != {"node": 3, "way": 4, "relation": 3}:
                fails.append(f"in tiles {prov['elements_in_tiles']}")
            if doc["osm3s"]["timestamp_osm_base"] != "2026-01-01T00:00:00Z":
                fails.append("header base")
            if prov.get("peak_rss_mb") is None:
                fails.append("peak rss not recorded")
    for label, kw, tiles in (("bad sha256", {"corrupt": "t1"}, good), ("incomplete", {"status": "RUNNING"}, good),
                             ("remark", {}, dict(good, t2=("2026-01-01T00:30:00Z",
                                                          tile("2026-01-01T00:30:00Z", [rel], remark="runtime error: x"))))):
        with tempfile.TemporaryDirectory() as t:
            td = Path(t)
            build(td, tiles, **kw)
            p, out = run(td)
            if p.returncode == 0 or out.exists():
                fails.append(f"{label}: not refused (rc {p.returncode}, out exists {out.exists()})")
    print("FAIL" if fails else "OK", *fails, sep="\n")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
