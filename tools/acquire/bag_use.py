#!/usr/bin/env python3
"""USE-1: building use from the Dutch building register (BAG) as `use` facts for the facade generator
(compiler/adapters/beamng/DESIGN.md 15.5). Two steps, so the second is reproducible offline:

  fetch  --bbox xmin,ymin,xmax,ymax --out <new empty dir>     BAG pand + verblijfsobject (PDOK OGC API v2, public,
         EPSG:28992, no account), one provenance file per download (URL, date, licence, sha256).
  merge  --release <release dir> --bag <fetch dir> --out <new file> [--base <observations.json>]
         joins units to buildings (release attribute src_bag_pnd = pand identificatie) and writes an
         o3e-facade-observations@1 file: the base file unchanged plus one `use` fact per building with known use.

Only this producer knows the Dutch words (USE_NL); the fact carries place-independent categories.
`main` is "residential" when homes hold at least half the unit floor area, else the largest other use (DEDUCED rule);
`also` lists every other use present. A pand without a standing unit, or with a listed unit that was not downloaded,
gets no fact (insufficient evidence).
Downloaded content is untrusted data: bounded, strictly checked, nothing is executed. Stdlib only for fetch.
Run: nice -n 19 <python> -I -B tools/acquire/bag_use.py ...
"""
import argparse
import hashlib
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

API = "https://api.pdok.nl/kadaster/bag/ogc/v2/collections/"
EPSG28992 = "http://www.opengis.net/def/crs/EPSG/0/28992"
USER_AGENT = "geodata-client"
MAX_PAGES, MAX_PAGE_BYTES, MAX_FILE_BYTES, RATE_S = 40, 8 * 10**6, 60 * 10**6, 1.0
UNIT_MARGIN_M = 200.0        # units are points: a building on the edge of the box has some of them outside it
LICENCE = {"licence_id": "PDM-1.0", "licence_name": "Public Domain Mark 1.0",
           "licence_url": "https://creativecommons.org/publicdomain/mark/1.0/",
           "attribution": "BAG, Kadaster via PDOK (Public Domain Mark 1.0)"}
USE_NL = {"woonfunctie": "residential", "kantoorfunctie": "office", "winkelfunctie": "retail",
          "industriefunctie": "industrial", "bijeenkomstfunctie": "assembly", "logiesfunctie": "lodging",
          "onderwijsfunctie": "education", "gezondheidszorgfunctie": "healthcare", "sportfunctie": "sport",
          "celfunctie": "other", "overige gebruiksfunctie": "other"}
# unit statuses that stand for a unit that exists; every other status (formed but not built, withdrawn, ...) is skipped
STANDING = ("Verblijfsobject in gebruik", "Verblijfsobject in gebruik (niet ingemeten)", "Verbouwing verblijfsobject",
            "Verblijfsobject buiten gebruik")
PAND_ID = re.compile(r"[0-9]{16}\Z")
SOURCE_KEY = "bagvbo"


def _get(url):
    if not url.startswith(API):
        raise ValueError(f"refusing a URL outside the BAG API: {url[:200]!r}")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/geo+json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        if not r.geturl().startswith(API):
            raise ValueError("redirected outside the BAG API")
        body = r.read(MAX_PAGE_BYTES + 1)
    if len(body) > MAX_PAGE_BYTES:
        raise ValueError("page too large")
    return body


def fetch(bbox, out: Path):
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise ValueError(f"{out} is not empty: every download goes into its own new directory")
    for coll, margin in (("pand", 0.0), ("verblijfsobject", UNIT_MARGIN_M)):
        query_box = (bbox[0] - margin, bbox[1] - margin, bbox[2] + margin, bbox[3] + margin)
        box = ",".join(f"{v:.1f}" for v in query_box)
        first = url = API + coll + "/items?" + urllib.parse.urlencode(
            {"f": "json", "limit": 1000, "bbox": box, "bbox-crs": EPSG28992, "crs": EPSG28992}, safe=",:/")
        feats, urls, total = [], [], 0
        while url:
            if len(urls) >= MAX_PAGES:
                raise ValueError("too many pages")
            time.sleep(RATE_S)
            body = _get(url)
            total += len(body)
            if total > MAX_FILE_BYTES:
                raise ValueError("download too large")
            page = json.loads(body)
            urls.append(url)
            feats.extend(page["features"])
            url = next((li.get("href") for li in page.get("links", []) if li.get("rel") == "next"), None)
        data = json.dumps({"type": "FeatureCollection", "features": feats}, sort_keys=True,
                          separators=(",", ":")).encode()
        (out / f"{coll}.geojson").write_bytes(data)
        prov = {"file": f"{coll}.geojson", "source_urls_or_queries": [first], "pages": len(urls),
                "retrieval_time_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(), **LICENCE, "source_version": "BAG OGC API v2 current",
                "bbox_epsg28992": list(query_box), "task": "USE-1", "note": f"merged pages; {len(feats)} features"}
        (out / f"{coll}.geojson.provenance.json").write_text(json.dumps(prov, indent=1))
        print(f"{coll}: {len(feats)} features, {len(data)} bytes, {len(urls)} pages")


def _load_checked(d: Path, coll: str):
    """The features of one fetched file; its sha256 must be the one in its provenance record."""
    data = (d / f"{coll}.geojson").read_bytes()
    if len(data) > MAX_FILE_BYTES:
        raise ValueError(f"{coll}: file too large")
    prov = json.loads((d / f"{coll}.geojson.provenance.json").read_text())
    if hashlib.sha256(data).hexdigest() != prov.get("sha256"):
        raise ValueError(f"{coll}: sha256 differs from the provenance record")
    feats = json.loads(data).get("features")
    if not isinstance(feats, list) or not all(isinstance(f, dict) and isinstance(f.get("properties"), dict)
                                              for f in feats):
        raise ValueError(f"{coll}: not a feature collection")
    return feats, prov


def _unit_mark(doel, area, refs) -> str:
    """Order-free text of a unit's use words, floor area and pands (also for malformed values)."""
    words = doel.split(",") if isinstance(doel, str) else doel
    if isinstance(words, list):
        words = sorted(str(w).strip() for w in words) or None
    return repr((words or None, area, sorted(map(str, refs)) if isinstance(refs, list) else refs))


def pand_uses(pands, units):
    """-> ({pand identificatie: {category: unit floor area}}, counters). Strict: an unknown use word or a malformed
    identifier, area or reference stops the run; units that do not stand are skipped and counted; a pand that lists a
    unit missing from `units` is left out (its main use cannot be told from a part)."""
    by_item, stats = {}, Counter()
    for f in pands:
        pid = f["properties"].get("identificatie")
        if not (isinstance(pid, str) and PAND_ID.match(pid) and isinstance(f.get("id"), str)):
            raise ValueError(f"bad pand record {pid!r}")
        if by_item.setdefault(f["id"], pid) != pid:
            raise ValueError(f"conflicting pand records for item {f['id']}")
    out, seen = defaultdict(lambda: defaultdict(float)), {}
    for f in units:
        p = f["properties"]
        uid, status, doel = p.get("identificatie"), p.get("status"), p.get("gebruiksdoel")
        area, refs = p.get("oppervlakte"), p.get("pand.href")
        if not (isinstance(uid, str) and PAND_ID.match(uid) and isinstance(status, str)):
            raise ValueError(f"bad unit record {uid!r}")
        if status not in STANDING:
            stats["unit_skipped: " + status] += 1
            continue
        # a unit can repeat across pages; repeats must agree on everything the result is computed from
        mark = _unit_mark(doel, area, refs)
        if uid in seen:
            if seen[uid] != mark:
                raise ValueError(f"conflicting records for unit {uid}: {seen[uid]} and {mark}")
            stats["unit_repeated"] += 1
            continue
        seen[uid] = mark
        words = doel.split(",") if isinstance(doel, str) else doel
        if not words:
            stats["unit_without_use"] += 1
            continue
        if not (isinstance(words, list) and all(isinstance(w, str) and w.strip() in USE_NL for w in words)):
            raise ValueError(f"unknown use {doel!r} on unit {uid}")
        if not (area is None or type(area) is int and 0 <= area <= 10**6):
            raise ValueError(f"bad floor area {area!r} on unit {uid}")
        if not (isinstance(refs, list) and refs and all(isinstance(r, str) for r in refs)):
            raise ValueError(f"unit {uid} names no pand")
        cats = sorted({USE_NL[w.strip()] for w in words})
        stats["unit_used"] += 1
        for ref in refs:
            pid = by_item.get(ref.rsplit("/", 1)[-1])
            if pid is None:                                 # a pand outside the box
                stats["unit_pand_outside_box"] += 1
                continue
            for c in cats:                                  # BAG's 1 m2 / missing area still counts as present
                out[pid][c] += max(area or 1, 1) / (len(cats) * len(refs))
    fetched = {f.get("id") for f in units}
    for f in pands:
        refs = f["properties"].get("verblijfsobject.href") or []
        if not (isinstance(refs, list) and all(isinstance(r, str) for r in refs)):
            raise ValueError("bad unit list on a pand")
        if any(r.rsplit("/", 1)[-1] not in fetched for r in refs):
            stats["pand_units_not_all_fetched"] += 1
            out.pop(f["properties"]["identificatie"], None)
    return out, stats


def use_value(areas):
    """{category: floor area} -> the fact value {"main", "also"?} (module docstring)."""
    total = sum(areas.values())
    if areas.get("residential", 0.0) >= 0.5 * total:
        main = "residential"
    else:
        main = min((c for c in areas if c != "residential"), key=lambda c: (-areas[c], c))
    also = sorted(c for c in areas if c != main)
    return {"main": main, **({"also": also} if also else {})}


def merge(release: Path, bag: Path, out: Path, base: Path | None):
    root = Path(__file__).resolve().parents[2]
    sys.path[:0] = [str(root), str(root / "compiler" / "adapters")]
    from beamng import facade as FA
    from beamng.release import Release
    if out.exists():
        raise ValueError(f"{out} exists: existing observation files are never modified")
    pands, _ = _load_checked(bag, "pand")
    units, prov = _load_checked(bag, "verblijfsobject")
    uses, stats = pand_uses(pands, units)
    rel = Release(release)
    doc = json.loads(base.read_text()) if base else \
        {"kind": FA.OBS_KIND, "frame": rel.frame_digest, "sources": {}, "buildings": {}}
    FA.load_observations(doc, rel.frame_digest)             # the base must be valid for this release
    if SOURCE_KEY in doc.setdefault("sources", {}):
        raise ValueError(f"base file already has a source {SOURCE_KEY!r}")
    day = prov["retrieval_time_utc"][:10]
    doc["sources"][SOURCE_KEY] = f"BAG verblijfsobject gebruiksdoel (Kadaster via PDOK, Public Domain Mark 1.0), " \
                                 f"retrieved {day}, sha256 {prov['sha256']}"
    mains, n_bld, no_id, no_units = Counter(), 0, 0, 0
    for f in sorted(rel.features()["features"], key=lambda f: f["feature_id"]):
        if f["class"] != "building":
            continue
        n_bld += 1
        pid = dict(f.get("attributes", [])).get("src_bag_pnd")
        pid = str(pid).rsplit(".", 1)[-1].removeprefix("BAG_") if pid is not None else None
        if pid is None or not PAND_ID.match(pid):
            no_id += 1
            continue
        if pid not in uses:
            no_units += 1
            continue
        value = use_value(uses[pid])
        b = doc["buildings"].setdefault(f["feature_id"], {"bag_id": pid, "facts": {}})
        if b.get("bag_id", pid) != pid or "use" in b.get("facts", {}):
            raise ValueError(f"base record of {f['feature_id']} has another bag_id or already a use fact")
        b.setdefault("facts", {})["use"] = {
            "value": value, "source": "BAG verblijfsobject gebruiksdoel (register)", "licence_class": "OPEN",
            "licence": LICENCE["licence_name"], "attribution": LICENCE["attribution"],
            "label": "OBSERVED (register value); main use DEDUCED from unit floor areas",
            "ids": [f"{SOURCE_KEY}:{pid}"]}
        mains[value["main"]] += 1
    FA.load_observations(doc, rel.frame_digest)             # what we write loads
    out.parent.mkdir(parents=True, exist_ok=True)
    data = (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode()
    with open(out, "xb") as fh:
        fh.write(data)
    digest = hashlib.sha256(data).hexdigest()
    out.with_name(out.name + ".sha256").write_text(f"{digest}  {out.name}\n")
    print(f"buildings {n_bld}: use fact on {sum(mains.values())}, no complete standing units {no_units}, no pand id {no_id}")
    print("main use:", dict(mains.most_common()))
    print("units:", dict(sorted(stats.items())))
    print("sha256", digest)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--bbox", required=True, help="EPSG:28992 xmin,ymin,xmax,ymax")
    f.add_argument("--out", required=True, type=Path)
    m = sub.add_parser("merge")
    m.add_argument("--release", required=True, type=Path)
    m.add_argument("--bag", required=True, type=Path)
    m.add_argument("--out", required=True, type=Path)
    m.add_argument("--base", type=Path, default=None)
    a = ap.parse_args(argv)
    if a.cmd == "fetch":
        bbox = tuple(float(v) for v in a.bbox.split(","))
        if len(bbox) != 4 or not (0 < bbox[2] - bbox[0] <= 3000 and 0 < bbox[3] - bbox[1] <= 3000):
            raise ValueError("bbox must be four numbers, at most 3 km per side")
        fetch(bbox, a.out)
    else:
        merge(a.release, a.bag, a.out, a.base)


if __name__ == "__main__":
    main()
