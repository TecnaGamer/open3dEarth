"""DATA-2: merge the Overpass tile responses (fetch_osm_tiles.py) into ONE city OSM document by element id.
Ways / relations crossing tile edges come in several tiles: kept once. Copies of one element that differ (an OSM edit between
two tile requests) are counted and the copy from the tile with the newest osm_base is kept. Output keeps the Overpass JSON
shape the region files have (version, generator, osm3s, elements; node, way, relation order, ids ascending), compact.
Run: python -I merge_osm_tiles.py <tiles_dir> <out_json>   (tiles are untrusted data: parsed as JSON only)"""
import hashlib
import json
import resource
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ORDER = {"node": 0, "way": 1, "relation": 2}
PROBE = {"node": 119215, "way": 457161, "relation": 3885}      # DATA-1 count probe 2026-12-15T13:23Z (whole bbox)


def main(tdir, out):
    tdir, out = Path(tdir), Path(out)
    man = json.loads((tdir / "MANIFEST.json").read_text())
    if man.get("status") != "ALL TILES OK":
        raise SystemExit(f"tiles not complete: {man.get('status')}")
    ok = sorted(((t["osm3s"] or {}).get("timestamp_osm_base", ""), n) for n, t in man["tiles"].items()
                if t["status"] == "ok")
    keep, src, conflicts, seen = {}, {}, [], Counter()
    head = None
    for base, name in ok:                                         # oldest base first: a newer copy replaces an older one
        t = man["tiles"][name]
        body = (tdir / t["file"]).read_bytes()
        if hashlib.sha256(body).hexdigest() != t["sha256"]:
            raise SystemExit(f"{name}: sha256 mismatch")
        d = json.loads(body)
        if d.get("remark"):                                       # Overpass runtime error/timeout: the tile is truncated
            raise SystemExit(f"{name}: Overpass remark {d['remark'][:200]!r}")
        if head is None:
            head = {"version": d.get("version"), "generator": d.get("generator")}
        for e in d["elements"]:
            k = (ORDER[e["type"]], int(e["id"]))
            s = json.dumps(e, separators=(",", ":"), ensure_ascii=False)
            seen[e["type"]] += 1
            if k in keep and keep[k] != s:
                conflicts.append({"element": f"{e['type']}/{e['id']}", "tiles": [src[k], name]})
            keep[k] = s
            src[k] = name
        del d, body
    bases = [b for b, _ in ok]
    hdr = dict(head, osm3s={"timestamp_osm_base": min(bases),
                            "copyright": "The data included in this document is from www.openstreetmap.org. "
                                         "The data is made available under ODbL."})
    tmp = out.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(json.dumps(hdr, separators=(",", ":"))[:-1] + ',"elements":[')
        for i, k in enumerate(sorted(keep)):
            f.write(("," if i else "") + keep[k])
        f.write("]}")
    n_keep = len(keep)
    del keep, src                                                 # free the strings before the re-read
    tmp.replace(out)
    # re-read and check (the written file, not the in-memory state)
    doc = json.loads(out.read_bytes())
    types = Counter(e["type"] for e in doc["elements"])
    ids = Counter((e["type"], e["id"]) for e in doc["elements"])
    dup = sum(1 for v in ids.values() if v > 1)
    tagged_nodes = sum(1 for e in doc["elements"] if e["type"] == "node" and e.get("tags"))
    lons = [e["lon"] for e in doc["elements"] if e["type"] == "node"]
    lats = [e["lat"] for e in doc["elements"] if e["type"] == "node"]
    no_geom = sum(1 for e in doc["elements"] if e["type"] == "way" and not e.get("geometry"))
    no_nodes = sum(1 for e in doc["elements"] if e["type"] == "way" and not e.get("nodes"))
    raw = out.read_bytes()
    rep = {"task": "DATA-2", "file": out.name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
           "merged_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "tiles": len(ok), "tile_bytes_total": sum(man["tiles"][n]["bytes"] for _, n in ok),
           "osm_base_min_max": [min(bases), max(bases)], "elements_in_tiles": dict(seen), "elements": dict(types),
           "duplicate_ids_in_output": dup, "differing_copies": len(conflicts), "differing_examples": conflicts[:20],
           "tagged_nodes": tagged_nodes, "ways_without_geometry": no_geom, "ways_without_node_list": no_nodes,
           "node_bbox_wgs84": [min(lons), min(lats), max(lons), max(lats)] if lons else None,
           "bbox_wgs84_w_s_e_n": man["bbox_wgs84_w_s_e_n"],
           "count_probe_DATA1": PROBE,
           "vs_probe_pct": {t: round(100.0 * (types.get(t, 0) - PROBE[t]) / PROBE[t], 2) for t in PROBE},
           "source": f"{len(ok)} Overpass tile responses in downloads/city-stage1/osm_tiles/ (MANIFEST.json there: URL, "
                     "query, UTC, bytes, sha256 per tile)",
           "licence": man["licence"], "credit": man["credit"],
           "attribution": "(c) OpenStreetMap contributors, ODbL 1.0, https://www.openstreetmap.org/copyright",
           "trust": "untrusted data; parse only with python -I",
           "elements_kept_before_write": n_keep,
           "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)}
    (out.parent / (out.name + ".provenance.json")).write_text(json.dumps(rep, indent=1))
    print(json.dumps({k: v for k, v in rep.items() if k != "differing_examples"}, indent=1))
    if dup:
        raise SystemExit("duplicate element ids in the output")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
