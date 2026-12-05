"""PERF-1 analysis: raw JSON / py-spy raw / pstats -> summary JSON + CSV + markdown tables under out/perf1/.
usage: python3 analyze.py   (stdlib only; reads /home/tecnagamer/open3dearth-data/out/perf1)"""
import csv, json, pstats, re, sys
from collections import defaultdict
from pathlib import Path

O = Path("/home/tecnagamer/open3dearth-data/out/perf1")
RAW = O / "raw"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from perf_hooks import SUBSYSTEM_ORDER  # noqa: E402

# ---- py-spy frame -> subsystem (deepest matching frame wins) -----------------------------------------------------
FRAME_SUB = [
    (r"load_bgt|load_nwb|load_3dbag|load_dtm|load_deck_fits|load_nvdb|load_osm|SceneBuilder\.load|declared_inputs|open_input|sha256_file", "ingestion"),
    (r"conform_partition|_partition|partition_levels", "partition"),
    (r"terrain_adaptive|terrain_tin|build_tin|build_ground|_terrain_tiles|prepare_field|refine_lines|refine_cells|build_adaptive_field", "terrain"),
    (r"build_decks|_make_comp|_plan_pier|_pier|_elevated|_abutment|refine_landings|build_piers|build_tunnels|_bore|_portal|scene_refline|refline/|_deck", "bridges"),
    (r"_plan_building|_building|building_cands", "buildings"),
    (r"kerbs\.|build_roads|_road|_nwb|_water|compose|_relations", "roads"),
    (r"instances\.py|assets/", "vegetation_instances"),
    (r"encode_scene|decode_scene", "scene_blob_convert"),
    (r"terms\.py|IdentityLedger|reconcile|load_ledger", "identity_terms"),
    (r"feature_record|parse_feature", "feature_records"),
    (r"ownership_exact", "ownership_gate"),
    (r"features_product|visual_glb|collision_o3col|provenance_doc|product_formats|products_real|materials_doc", "products"),
    (r"commit_generation|atomic_write|purge_tmp|OutputLock", "commit"),
    (r"CAS\.put|store\.py", "store_io"),
    (r"Builder\.run|action_key", "build_dispatch"),
]
FRAME_SUB = [(re.compile(p), s) for p, s in FRAME_SUB]
PRIORITY = {s: i for i, s in enumerate(["ingestion", "scene_blob_convert", "identity_terms", "feature_records",
                                        "ownership_gate", "products", "commit", "store_io", "vegetation_instances",
                                        "partition", "terrain", "bridges", "buildings", "roads", "build_dispatch"])}


def lib_class(frame: str):
    """frame text 'sym (path)' -> category or None for a Python frame"""
    m = re.match(r"^(.*) \((.*)\)$", frame)
    if not m:
        return "native:unknown"
    sym, where = m.groups()
    if re.search(r"\.py(:\d+)?$", where):
        return None
    w = where.lower()
    if "libgeos" in w: return "native:GEOS"
    if "libproj" in w: return "native:PROJ"
    if "libgdal" in w or "rasterio" in w or "libgeotiff" in w: return "native:GDAL/rasterio"
    if "libarrow" in w or "pyarrow" in w or "libparquet" in w: return "native:arrow"
    if "libzstd" in w: return "native:zstd"
    if "openblas" in w or "libscipy_openblas" in w: return "native:BLAS"
    if "shapely" in w: return "native:shapely-C"
    if "numpy" in w: return "native:numpy"
    if "libc.so" in w or "ld-linux" in w or "libm.so" in w or "libstdc++" in w or "libgcc_s" in w: return "native:libc"
    if re.search(r"_json|_decimal|_hashlib|libcrypto|sqlite|_struct|_pickle|zlib", w): return "native:CPython-ext/hash/json"
    if "<frozen" in w or ".c:" in w or w == "?" or w.startswith("<string"): return "interp:CPython"
    if "libpython" in w or w.endswith("/python") or "bin/python" in w or "python3" in w: return "interp:CPython"
    return "native:other(" + where.split("/")[-1][:30] + ")"


def spy_analysis(path: Path):
    tot = 0
    by_sub = defaultdict(lambda: defaultdict(int))
    leaf = defaultdict(int)
    for line in path.read_text().splitlines():
        stack, _, n = line.rpartition(" ")
        n = int(n)
        frames = stack.split(";")
        tot += n
        # leaf category: deepest frame; libc leaf resolved to nearest non-libc native ancestor, else syscall/alloc libc
        cat = None
        for i in range(len(frames) - 1, -1, -1):
            c = lib_class(frames[i])
            if c is None:
                cat = "interp:Python-bytecode" if i == len(frames) - 1 or all(lib_class(x) is None for x in frames[i+1:]) else "interp:Python-bytecode"
                break
            if c != "native:libc":
                cat = c
                break
        if cat is None:
            cat = "native:libc(only)"
        # if the deepest frame is Python the time is interpreter; if leaf was libc under python-only ancestry keep libc
        c_last = lib_class(frames[-1])
        if c_last is None:
            cat = "interp:Python-bytecode"
        elif c_last == "native:libc" and cat == "interp:Python-bytecode":
            cat = "native:libc(only)"
        sub = "other_unlabelled"
        for fr in reversed(frames):
            hit = [s for p, s in FRAME_SUB if p.search(fr)]
            if hit:
                sub = min(hit, key=lambda s: PRIORITY.get(s, 99))
                break
        by_sub[sub][cat] += n
        leaf[cat] += n
    return tot, {k: dict(v) for k, v in by_sub.items()}, dict(leaf)


def cprofile_analysis(path: Path):
    p = pstats.Stats(str(path))
    cat = defaultdict(float)
    fn_rows = []
    for (fn, ln, name), (cc, nc, tt, ct, _) in p.stats.items():
        if fn == "~":
            c = "builtin"
        elif "site-packages/shapely" in fn: c = "wrapper:shapely(GEOS)"
        elif "site-packages/numpy" in fn: c = "wrapper:numpy"
        elif "site-packages/pyproj" in fn: c = "wrapper:pyproj(PROJ)"
        elif "site-packages/rasterio" in fn: c = "wrapper:rasterio(GDAL)"
        elif "site-packages/pyarrow" in fn: c = "wrapper:pyarrow"
        elif "site-packages" in fn: c = "py:other-site-packages"
        elif "/perf1/frozen/compiler" in fn: c = "py:compiler"
        else: c = "py:stdlib"
        if c == "builtin":
            if re.search(r"numpy|ndarray|ufunc|_multiarray|fromiter|_unique|array", name): c = "builtin:numpy"
            elif re.search(r"fsync|posix\.|write|read|open|stat|rename|replace", name): c = "builtin:os/io"
            elif re.search(r"shapely\.lib|STRtree|geos", name): c = "builtin:shapely-C"
            elif re.search(r"json|hashlib|struct|zlib|_sha", name): c = "builtin:json/hash/struct"
            else: c = "builtin:other(CPython)"
        cat[c] += tt
        fn_rows.append((tt, ct, nc, f"{fn.split('/')[-1]}:{ln}({name})"))
    fn_rows.sort(reverse=True)
    return {"total_s": sum(cat.values()), "by_category_tottime_s": dict(sorted(cat.items(), key=lambda x: -x[1])),
            "top_functions": [{"tottime_s": round(a, 3), "cumtime_s": round(b, 3), "calls": c, "fn": d} for a, b, c, d in fn_rows[:40]]}


def main():
    summ = {"runs": {}}
    for f in sorted(RAW.glob("*.json")):
        if f.name.endswith("validate_report.json"):
            continue
        d = json.loads(f.read_text())
        row = {k: d.get(k) for k in ("tag", "cmd", "mode", "rc", "wall_s", "cpu_s", "user_s", "sys_s", "ru_maxrss_kib",
                                     "majflt", "minflt", "inblock", "oublock", "nvcsw", "loadavg_before", "loadavg_after")}
        cr = d.get("cli_result") or {}
        for k in ("executed", "skipped", "executed_names", "features", "release_bytes", "file_bytes", "status"):
            if k in cr:
                row[k] = cr[k]
        if "hooks" in d:
            h = d["hooks"]
            row["hooks"] = {"subsystems": h["subsystems"], "labels": {k: {kk: vv for kk, vv in v.items()} for k, v in h["labels"].items()},
                            "gc": h["gc"]["time_s"], "unresolved": h["unresolved_targets"]}
        if "tracemalloc_peak_bytes" in d:
            row["tracemalloc"] = {"peak": d["tracemalloc_peak_bytes"], "live_end": d["tracemalloc_live_at_end_bytes"],
                                  "top_live": d["tracemalloc_live_at_end_top"][:12],
                                  "stage_peak_net": {k: [v.get("tm_peak_bytes"), v.get("tm_net_bytes")] for k, v in d["hooks"]["labels"].items() if "tm_peak_bytes" in v} if "hooks" in d else {}}
        summ["runs"][d["tag"]] = row
    summ["spy"] = {}
    for f in sorted((O / "spy").glob("*.raw")):
        tot, bs, leaf = spy_analysis(f)
        summ["spy"][f.stem] = {"samples": tot, "by_subsystem": bs, "leaf": leaf}
    summ["cprofile"] = {f.stem: cprofile_analysis(f) for f in sorted((O / "prof").glob("*.pstats"))}
    (O / "summary.json").write_text(json.dumps(summ, indent=1, default=str))
    # CSV: per-subsystem table from hooks runs
    with open(O / "subsystems.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["tag", "subsystem", "wall_s", "cpu_s", "rss_peak_mb", "calls"])
        for tag, r in summ["runs"].items():
            for s, v in (r.get("hooks") or {}).get("subsystems", {}).items():
                w.writerow([tag, s, round(v["wall_s"], 3), round(v["cpu_s"], 3), round(v["rss_peak"] / 1e6), v["calls"]])
    with open(O / "runs.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["tag", "cmd", "mode", "rc", "wall_s", "cpu_s", "user_s", "sys_s", "maxrss_mb", "executed", "skipped", "load_before", "load_after"])
        for tag, r in summ["runs"].items():
            w.writerow([tag, r["cmd"], r["mode"], r["rc"], round(r["wall_s"], 2), round(r["cpu_s"], 2), round(r["user_s"], 2),
                        round(r["sys_s"], 2), round(r["ru_maxrss_kib"] / 1024), r.get("executed"), r.get("skipped"),
                        r["loadavg_before"][0], r["loadavg_after"][0]])
    print("wrote", O / "summary.json")


if __name__ == "__main__":
    main()
