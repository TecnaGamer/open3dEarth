"""Offline run preparation. Run with python -I. See handoffs/CITY-4-design.md."""
import argparse
from collections import Counter
from datetime import date
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import xml.etree.ElementTree as ET

import numpy as np
import rasterio

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compiler import terms
from compiler.web import chunks, city, diskbudget, manifest
from compiler.web.city import coverage
from tools import city_mosaic as m

# LOCAL-MEASURED. The two CITY-2 receipts. Reject even a single transposed proof product.
PROOF_PRODUCTS = {
    "f160bd9d789f1e6a25575ac0942e4c966037468ebae4b4fbed083073cd4a2c17",
    "a8611d56d759a042a5462ed82e6425980846e0c186d613429564f9634e429713",
    "607bc32034724adb1f006a1de79fffb6ead1b1c199a1cecda51c0cb99ce2612a",
    "4f4d26e74b3327906601dbf80856b7a7c1504a6a93022cdc3ab34d91659a52f4",
    "62746fdccbdacd682955d6e3afca79620bd01629227a83b1285d7febd17fbc69",
    "3e648a7ff33bdf77b1a0b59762b56ae7f3ca5b7f9d64379c47cc3652394a2016",
    "01feeaa2caedbb827626aa3eefdd01a9925b29999bd3b175151191b86c281ab5",
    "0001e7d4b8695025868e8d04c7a5e0ddcdbb407e6fc80c53901c981a599fdec7",
}
# LOCAL-MEASURED. manifest.digest(plan.json["code"]) from the completed CITY-2 run.
PRODUCER_CODE = "32ac779f614e852ce6100288e495ec04ccdf096a0d095c8cef3e54e1ef1cfb6a"
SIGNOFF = city.REPO / "reviews/CITY-4-terms.json"
FRAME = [352000000, 4339000000, 368500000, 4360000000]
COUNTS = {"dem1m": 5, "lidar": 277}
PARENTS = {"dtm": "us.usgs.3dep@3", "lidar_surface": "us.usgs.3dep@3", "shore_obs": "us.usgs.3dep-shore@1"}


def reject_proof(products):
    if PROOF_PRODUCTS.intersection(products.values()):
        raise ValueError("CITY-2 proof products cannot be registered")


def read(path):
    return manifest.loads(path.read_bytes())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def dem_stats(path, box):
    empty, missing = [], 0
    with rasterio.open(path) as ds:
        for rect in m.blocks(box):
            a = ds.read(1, window=m.window_in(rect, box))
            if not np.isfinite(a).all():
                raise ValueError("nonfinite DEM")
            missing += int((a == m.ND).sum())
            if (a == m.ND).all():
                empty.append(rect)
    return dict(empty_blocks=empty, missing=missing)


def evidence(root, groups):
    """Only recorded catalogue URLs. Do not infer a transfer route or a retrieval date."""
    catalogue = read(root / "derived/data4_2026-12-16/coverage_buf0.json")
    statements, urls = Counter(), {}
    for kind, tiles in groups.items():
        for tile in tiles:
            item = catalogue["lpc" if kind == "lidar" else kind][tile.path.name]
            url = item["url"]
            if (item["project"] != m.SURVEY or item["bytes"] != tile.path.stat().st_size
                    or not url.startswith("https://") or not url.endswith("/" + tile.path.name)):
                raise ValueError("wrong DATA-4 catalogue entry")
            urls[tile.path.name] = url
            xml = ET.parse(tile.path.with_suffix(".xml"))
            fields = tuple(tuple(" ".join("".join(e.itertext()).split()) for e in xml.findall(".//" + tag))
                           for tag in ("accconst", "useconst"))
            if any(not v or not all(v) for v in fields):
                raise ValueError("missing XML access or use constraints")
            statements[kind, *fields] += 1
    doc = read(root / "downloads/city-stage1/osm_tiles/MANIFEST.json")
    tiles = [v for v in doc["tiles"].values() if v["status"] == "ok"]
    if (doc["status"] != "ALL TILES OK" or len(tiles) != read(m.side(root / m.OSM))["tiles"]
            or not tiles or any(not t["url"].startswith("https://") for t in tiles)):
        raise ValueError("missing OSM acquisition evidence")
    return dict(catalogue=urls, osm_urls=sorted({t["url"] for t in tiles}),
                constraints=[dict(kind=k, access=a, use=u, tiles=n) for (k, a, u), n in sorted(statements.items())])


def inspect(receipt):
    """Reconstruct the writer's declarations and receipt without modifying producer files."""
    receipt = Path(receipt).absolute()
    record = read(receipt)
    reject_proof(record["products"])
    folder = receipt.parent
    root = folder.parents[1]
    cfg = city.load_config()
    expected = m.frame(cfg, "city")
    if (receipt != (root / cfg["region_json"]).with_name("receipt.json")
            or expected["bbox_mm"] != FRAME
            or expected["name"] != "baltimore_city"):
        raise ValueError("wrong CITY-2 path or frame")
    pdal = root / "envs/pdal/.pixi/envs/default/bin/pdal"
    recorded = read(folder / "plan.json")
    if manifest.digest(recorded["code"]) != PRODUCER_CODE:
        raise ValueError("wrong CITY-2 producer code")
    # The receipt binds historical code. Reconstruct every other identity field.
    plan = m.encode(dict(m.identity(expected, pdal, cfg), code=recorded["code"]))
    if (folder / "plan.json").read_bytes() != plan or record["plan"] != digest(plan):
        raise ValueError("wrong or stale production plan")
    m.check_file(folder / "region.json", record["region"])
    region = read(folder / "region.json")
    products = {k: v["sha256"] for k, v in region["inputs"].items()}
    if products != record["products"] or set(products) != set(m.FILES):
        raise ValueError("receipt products differ from region")
    sides = {fn: m.sha(m.side(folder / fn)) for fn in m.FILES.values()}
    if record["sidecars"] != sides:
        raise ValueError("receipt sidecar mismatch")
    m.check_file(m.side(root / m.OSM), m.OSM_SIDE)
    osm = read(m.side(root / m.OSM))
    osm.update(file=m.FILES["osm"], licence_id="ODbL-1.0", source_version="..".join(osm["osm_base_min_max"]))
    if digest(m.encode(osm)) != sides[m.FILES["osm"]]:
        raise ValueError("wrong city OSM evidence")
    box = tuple(v // 1000 for v in expected["bbox_mm"])
    groups = {k: m.inventory(root, k, box) for k in m.PINS}
    counts = {k: len(v) for k, v in groups.items()}
    if counts != COUNTS:
        raise ValueError("incomplete city inventory")
    # Reuse the one declaration writer against private links to fixed product names.
    with tempfile.TemporaryDirectory() as tmp:
        stage = (Path(tmp) / cfg["region_json"]).parent
        stage.mkdir(parents=True)
        for fn in m.FILES.values():
            (stage / fn).symlink_to(folder / fn)
        m.declare(expected, stage, Path(tmp), root, groups, record["plan"], diskbudget.DiskBudget(tmp))
        if (m.encode(expected) != (folder / "region.json").read_bytes()
                or any(m.sha(m.side(stage / m.FILES[k])) != sides[m.FILES[k]] for k in PARENTS)):
            raise ValueError("CITY-2 declarations or upstream evidence mismatch")
    m.verify(region, root)
    obs = read(folder / m.FILES["shore_obs"])
    if obs["inputs"] != {"osm_sha256": products["osm"], "laz_manifest_sha256": m.PINS["lidar"]}:
        raise ValueError("shore observation input mismatch")
    check = dict(plan=digest(plan), region=digest(m.encode(expected)), products=products, sources=counts,
                 sidecars=sides, dem=dem_stats(folder / m.FILES["dtm"], box),
                 band=len(obs["band"]["cells"]), accepted=sum(p["accepted"] for p in obs["piers"]))
    if receipt.read_bytes() != m.encode(check):
        raise ValueError("receipt mismatch")
    review = dict(receipt=digest(m.encode(check)), registry=m.sha(terms.REGISTRY_PATH), **evidence(root, groups))
    return root, region, obs, groups, review


def write_registry(stage, region, pin, reviewed, budget):
    reject_proof({k: v["sha256"] for k, v in region["inputs"].items()})
    doc = read(terms.REGISTRY_PATH)
    before = terms.TermsRegistry.load()
    for key, tid in PARENTS.items():
        spec = region["inputs"][key]
        sid, sha = spec["source_id"], spec["sha256"]
        if before.terms_for_source(sid) != (tid,):
            raise ValueError("unexpected city terms coverage")
        rec, = [r for r in doc["records"] if f"{r['terms_id']}@{r['version']}" == tid]
        if any(("city3_region" in p and p["city3_region"] != pin) or p["sha256"] == sha
               for p in rec["products"]):
            raise ValueError("conflicting city registration")
        if not any(p.get("city3_region") for p in rec["products"]):
            rec["note"] = ("CITY-3 isolated run. Original scope below applies to the earlier entries. "
                           "Additional checksummed city products carry their own evidence. " + rec["note"])
            rec["evidence"].append(dict(label="PUBLISHED", ref="DATA-4 paired XML accconst and useconst, "
                                        f"see CITY-3 review.json sha256 {reviewed}"))
        kind = "1 m DEM" if key == "dtm" else "LPC"
        selector = " OSM is the geometry selector." if key == "shore_obs" else ""
        rec["products"].append(dict(source_id=sid, sha256=sha, label="DEDUCED", city3_region=pin,
            product=f"CITY-2 {m.FILES[key]} from MD_4County_D24 {kind}.{selector}",
            basis=f"DEDUCED from the reviewed DATA-4 XML constraints and CITY-2 modification notes. "
                  f"Review sha256 {reviewed}."))
    raw = (json.dumps(doc, indent=1, ensure_ascii=False) + "\n").encode()
    (stage / "snapshots").mkdir()
    chunks.atomic_write(stage / "snapshots" / (digest(raw) + ".json"), raw, budget=budget)
    chunks.atomic_write(stage / "registry.json", raw, budget=budget)
    registry = terms.TermsRegistry.load(stage / "registry.json")
    for key, spec in region["inputs"].items():
        registry.check_product(spec["source_id"], spec["sha256"], key)


def clone(src, dst, sha, budget):
    budget.check(1 << 20, path=dst.parent)
    with src.open("rb") as inp, dst.open("xb") as out:
        fcntl.ioctl(out.fileno(), fcntl.FICLONE, inp.fileno())
        os.fsync(out.fileno())
    m.check_file(dst, sha)


def signoff(reviewed):
    """Require an independent, recorded human decision. Never create it here."""
    if SIGNOFF.is_symlink() or not SIGNOFF.is_file():
        raise ValueError("missing review sign-off under reviews/")
    note = read(SIGNOFF)
    if (not isinstance(note, dict) or note.get("review_sha256") != reviewed
            or note.get("decision") != "ACCEPT" or not isinstance(note.get("reader"), str)
            or not note["reader"].strip()):
        raise ValueError("invalid or stale review sign-off")
    try:
        if date.fromisoformat(note["date"]).isoformat() != note["date"]:
            raise ValueError
    except (KeyError, ValueError, TypeError) as exc:
        raise ValueError("invalid review sign-off date") from exc
    return note


def prepare(bundle, reviewed):
    root, region, obs, groups, review = bundle
    if reviewed != digest(m.encode(review)) or review["registry"] != m.sha(terms.REGISTRY_PATH):
        raise ValueError("missing or stale terms review digest")
    approval = signoff(reviewed)
    dest = root / coverage.VIEW
    if dest.exists():
        raise ValueError("city view already exists, keep the registered view immutable")
    cfg = city.load_config()
    receipt = (root / cfg["region_json"]).with_name("receipt.json")
    raw_receipt = receipt.read_bytes()
    if digest(raw_receipt) != review["receipt"]:
        raise ValueError("receipt changed during registration")
    sides = manifest.loads(raw_receipt)["sidecars"]
    budget = diskbudget.DiskBudget(dest, guard_bytes=256 << 20)
    budget.check(1 << 20)
    grid, polygon, sources = coverage.planning_inputs(cfg, region, root)
    snapped = chunks.snap_edges(region, grid, root)
    plan = coverage.partition(region, root, snapped, obs, polygon, margin=cfg["osm_margin_m"])
    plan["sources"] = sources
    coverage.check_budget(cfg, plan["active"])
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".city3-") as tmp:
        stage = Path(tmp)
        files = {}

        def write(rel, value):
            raw = m.encode(value)
            chunks.atomic_write(stage / rel, raw, budget=budget)
            files[rel] = digest(raw)

        write("review.json", review)
        write("signoff.json", approval)
        write("coverage.json", plan)
        raw = stage / "raw"
        raw.mkdir()
        registry = terms.TermsRegistry.load()
        for kind, tiles in groups.items():
            rec = registry.records[PARENTS["dtm" if kind == "dem1m" else "lidar_surface"]]
            for tile in tiles:
                name = tile.path.name
                clone(tile.path, raw / name, tile.digest, budget)
                write(f"raw/{name}.provenance.json", dict(sha256=tile.digest, xml_sha256=tile.xml,
                      label="DEDUCED", review_sha256=reviewed,
                      basis=f"DEDUCED from {rec['terms_id']}@{rec['version']} and reviewed DATA-4 constraints.",
                      licence_id=rec["licence_id"], attribution=rec["attribution"], source_version=m.SURVEY,
                      url=review["catalogue"][name], note="DATA-4 catalogue URL. Retrieval route not inferred."))
        from compiler.city_release import ABSENCE
        view = dict(region, inputs={}, params=dict(region["params"], city_m3v_absence=ABSENCE))
        for key, fn in m.FILES.items():
            spec = region["inputs"][key]
            src = root / spec["path"]
            clone(src, stage / fn, spec["sha256"], budget)
            side = m.side(src).read_bytes()
            if digest(side) != sides[fn]:
                raise ValueError("changed CITY-2 sidecar")
            meta = manifest.loads(side)
            if key == "osm":
                meta["source_urls_or_queries"] = review["osm_urls"]
            else:
                for leaf in meta["inputs"].values():
                    leaf["path"] = str(coverage.VIEW / "raw" / Path(leaf["path"]).name)
                if key == "shore_obs":
                    meta["axes"]["osm"]["path"] = str(coverage.VIEW / m.FILES["osm"])
            write(fn + ".provenance.json", meta)
            view["inputs"][key] = dict(spec, path=str(coverage.VIEW / fn))
        view["city3"] = dict(files=files, grid=manifest.digest(grid), margin=cfg["osm_margin_m"])
        coverage.check_release(view)
        raw_region = m.encode(view)
        write_registry(stage, view, digest(raw_region), reviewed, budget)
        chunks.atomic_write(stage / "region.json", raw_region, budget=budget)
        if (review["registry"] != m.sha(terms.REGISTRY_PATH) or review["receipt"] != m.sha(receipt)
                or approval != signoff(reviewed) or m.sha(root / coverage.DENSITY) != coverage.DENSITY_SHA
                or m.sha(root / coverage.OSM) != coverage.OSM_SHA):
            raise ValueError("registration evidence changed during preparation")
        # Competing complete directories cannot replace one another (ENOTEMPTY).
        stage.rename(dest)
        fd = os.open(dest.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    return dict(region=str(coverage.VIEW / "region.json"), registry=m.sha(dest / "registry.json"),
                active=len(plan["active"]), water_only=len(plan["water_only"]), void=len(plan["void"]), outside_city=len(plan["outside_city"]),
                no_terrain=len(plan["no_terrain"]), active_without_dem=plan["active_without_dem"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--reviewed", help="confirm the displayed evidence supports the existing terms, by review SHA256")
    args = parser.parse_args()
    if not sys.flags.isolated:
        parser.error("use python -I")
    try:
        with rasterio.Env(GDAL_CACHEMAX=128 << 20, GDAL_NUM_THREADS="1"):
            bundle = inspect(args.receipt)
            if args.reviewed is None:
                review = bundle[-1]
                print(json.dumps(dict(review=review, review_sha256=digest(m.encode(review))), indent=2))
            else:
                print(json.dumps(prepare(bundle, args.reviewed)))
    except (KeyError, TypeError, ValueError, OSError, ET.ParseError, diskbudget.DiskFloor) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
