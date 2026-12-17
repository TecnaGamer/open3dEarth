"""Offline CITY-4 diagnostic. One store with all registered owners, never a partial city run."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import sys
import time

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from compiler.web import chunks, city, diskbudget, facades, manifest, store, stream
from compiler.web.city import coverage
from compiler.web.zone import Zone


def select(plan, name):
    if not plan or name in plan["active_without_dem"]:
        raise city.CityError(f"{name} requires registered coverage with usable DEM")
    for k, c in enumerate(plan["active"]):
        if c["name"] == name:
            return k
    raise city.CityError(f"{name} is not an active city chunk")


def run_one(work, root, repo, plan, k, region, crop, flags, deny, budget):
    rows, outside = plan["active"], plan["outside_city"]
    c = rows[k]
    cd = work / c["name"]
    cd.mkdir()
    reg = cd / "region.json"
    reg.write_bytes((json.dumps(crop, indent=1) + "\n").encode())
    stats = {}

    def step(tag, *args):
        budget.check(diskbudget.MIN_JOB)
        stats[tag] = {}
        seconds = chunks.run_cmd([sys.executable, "-IB", *map(str, args)], repo, cd / (tag+".log"),
                                 stats=stats[tag])
        stats[tag]["seconds"] = seconds

    step("compile", "compiler", "compile-region", "--region", reg, "--out", cd / "compile", "--data-root", root)
    rel, = (cd / "compile/releases").iterdir()
    route = chunks.make_route(rel, crop, c["core"], cd / "route.json")
    build, truth = cd / "build", cd / "truth"
    step("adapter", "compiler/instr/facade_dump.py", "--continue", truth, "build",
         "--release", rel, "--out", build, "--route", route, *flags)
    budget.check(diskbudget.MIN_JOB)
    fp = facades.Plan(truth, build, rel, print)
    owned = chunks.owned_buildings(rows, k, region, rel, outside_city=outside)
    report = json.loads((build / "build_report.json").read_bytes())
    owned = chunks.facade_owners(owned, report, fp.fps, rows, region)
    used = chunks.facade_used_mats(truth, set(owned))
    data = chunks.convert(rows, k, region, crop, rel, build, work / "texcache",
                          facades=fp, extra_mats=sorted(used), outside_city=outside)
    data["attribution"] = chunks.attribution(repo, sys.executable, rel, reg, root, build, cd, {}, flags)
    objects = chunks.facade_objects(fp, owned, rel, deny, cd, chunks.frame_gl(region, crop))
    path = work / (c["name"]+".o3cs")
    digest = store.write_store(path, stream.sections_from_owned(data, fp.mats, used, objects), check=budget.check)
    result = store.Store(path)
    for section in result.names():
        result.get(section)
    if result.get("meta")["chunk"] != c["name"] or chunks.sha256_file(path) != digest:
        raise city.CityError("smoke store mismatch")
    return dict(stats, chunk=c["name"], sha256=digest, sections=len(result.names()), size=path.stat().st_size,
                release=rel.name, buildings=len(owned), facade_objects=len(objects), triangles=data["kept_tris"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=city.DEFAULT)
    parser.add_argument("--region", type=Path, required=True)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--chunk", default="c+26+2")
    a = parser.parse_args()
    start = time.monotonic()
    root, work = a.data_root.resolve(), a.work.resolve()
    if not sys.flags.isolated or work.parent != root / "derived":
        parser.error("use python -I and a fresh work directory directly under derived")
    cfg = city.load_config(a.config)
    plan = coverage.registered(cfg, a.region, root, building=True)
    k = select(plan, a.chunk)
    c = plan["active"][k]
    raw = a.region.read_bytes()
    if hashlib.sha256(raw).hexdigest() != c["city3_region"] or not cfg["flags"]["facade_truth"]:
        parser.error("stale city region or facade truth disabled")
    region = manifest.loads(raw)
    budget = diskbudget.DiskBudget(work)
    budget.check(diskbudget.MIN_JOB)
    work.mkdir()
    cuts = chunks.osm_precrop(region, [c], root, work / "osm", cfg["osm_margin_m"], budget=budget)
    inputs = (work / "inputs").relative_to(root).as_posix()
    crop, products = chunks.chunk_region(region, c, root, inputs, chunks.load_osm_doc(cuts[a.chunk]))
    chunks.verify_crops(region, c, crop, root)
    repo = chunks.scratch_repo(work, products)
    flags = chunks.chunk_flags(chunks.chunk_safe_flags(root, cfg["flags"]["stable_seed"]), crop, root)
    _, frame = chunks.region_frame(region)
    _, deny = Zone.load(root / "private/denylist.json", region, frame.digest)
    result = run_one(work, root, repo, plan, k, region, crop, flags, deny, budget)
    print(json.dumps(dict(result, wall_s=time.monotonic()-start,
                          peak_kib=max(resource.getrusage(w).ru_maxrss for w in (0, -1)))))


if __name__ == "__main__":
    main()
