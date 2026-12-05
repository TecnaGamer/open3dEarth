"""PERF-1 scratch inputs: derived region configs (crop for scaling, +instances) and a data root with ONE changed input.
usage: make_inputs.py configs <out_regions_dir>      -> *_tin_{q25,q50}.json (cropped bbox), *_inst.json
       make_inputs.py modroot <region.json> <input_name> <dest_root> <drop1|touch>
No source file is modified in place: the changed input is a copy (+ sidecar with the new sha256) in <dest_root>;
every other entry is a symlink to the real data root."""
import hashlib, json, os, sys
from pathlib import Path
REAL = Path("/home/tecnagamer/open3dearth-data")
REG = Path("/home/tecnagamer/Documents/open3dearth/compiler/real/regions")
M3V2 = REAL / "out/m3v2/regions"


def mirror(replace_rels, dest):
    """dest = symlink mirror of REAL except the files in replace_rels (+ their sidecars), whose dirs are real dirs."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    keep_real = set()
    for rel in replace_rels:
        rel = Path(rel)
        for i in range(1, len(rel.parts)):
            keep_real.add(Path(*rel.parts[:i]))
    skip = {str(r) for r in replace_rels} | {str(r) + ".provenance.json" for r in replace_rels}

    def walk(rel):
        real, dst = REAL / rel, dest / rel
        dst.mkdir(parents=True, exist_ok=True)
        for e in sorted(real.iterdir()):
            r = rel / e.name
            if str(r) in skip:
                continue
            if r in keep_real:
                walk(r)
            elif not (dst / e.name).exists():
                os.symlink(e, dst / e.name)
    walk(Path("."))


def crop_tif(src, dst, bbox_m):
    import rasterio
    from rasterio.windows import from_bounds
    with rasterio.open(src) as ds:
        x0, y0, x1, y1 = bbox_m
        w = from_bounds(x0, y0, x1, y1, ds.transform).round_offsets().round_lengths()
        a = ds.read(window=w)
        prof = ds.profile
        prof.update(width=a.shape[2], height=a.shape[1], transform=ds.window_transform(w))
        assert abs(prof["transform"].c - x0) < 1e-6 and abs(prof["transform"].f - y1) < 1e-6, (prof["transform"], bbox_m)
        with rasterio.open(dst, "w", **prof) as out:
            out.write(a)


def make_crop(reg, side_m, tag, outd):
    """Centre crop of the slice to side_m x side_m metres (integer-metre aligned). Writes region JSON + data root with
    cropped rasters (the loaders require raster origin == bbox corner); all vector inputs are filtered by bbox."""
    base = json.loads((REG / f"{reg}_slice1_tin.json").read_bytes())
    key = "bbox_mm" if "bbox_mm" in base else "bbox_rd_mm"
    b = base[key]
    cx, cy = (b[0] + b[2]) // 2000, (b[1] + b[3]) // 2000
    half = side_m // 2
    nb_m = [cx - half, cy - half, cx + half, cy + half]
    c = json.loads(json.dumps(base))
    c[key] = [v * 1000 for v in nb_m]
    c.pop("viewer", None)
    tifs = [v["path"] for v in c["inputs"].values() if v["path"].endswith(".tif")]
    root = Path(outd) / f"data_crop_{reg}_{tag}"
    if root.exists():
        import shutil
        shutil.rmtree(root)
    mirror(tifs, root)
    for rel in tifs:
        dst = root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        crop_tif(REAL / rel, dst, nb_m)
        sc = json.loads((REAL / (rel + ".provenance.json")).read_bytes())
        data = dst.read_bytes()
        sc["sha256"] = hashlib.sha256(data).hexdigest()
        sc["bytes"] = len(data)
        (root / (rel + ".provenance.json")).write_text(json.dumps(sc, indent=1))
    (Path(outd) / f"{reg}_tin_{tag}.json").write_text(json.dumps(c, indent=1))


def configs(outd):
    outd = Path(outd); outd.mkdir(parents=True, exist_ok=True)
    for reg in ("rotterdam", "bergen"):
        make_crop(reg, 500, "a25", outd)      # 0.5 km x 0.5 km = 25 % of the 1 km^2 slice
        make_crop(reg, 700, "a50", outd)      # 0.7 x 0.7 = 49 %
        base = json.loads((REG / f"{reg}_slice1_tin.json").read_bytes())
        m = json.loads((M3V2 / f"{reg}_slice1.json").read_bytes())
        inst = json.loads(json.dumps(base))
        inst["inputs"].update({k: v for k, v in m["inputs"].items() if k not in base["inputs"]})
        for k, v in m["params"].items():
            if k.startswith("instances"):
                inst["params"][k] = v
        (outd / f"{reg}_tin_inst.json").write_text(json.dumps(inst, indent=1))


def dryrun(frozen, outd):
    """Dry parse of every derived config with the FROZEN code: open_input on all inputs + SceneBuilder.load()."""
    import subprocess
    code = (
        "import sys,json;sys.path.insert(0,sys.argv[1]);from pathlib import Path\n"
        "from compiler.real import pipeline_real as P\n"
        "r=P.load_region(sys.argv[2]);root=Path(sys.argv[3])\n"
        "P.declared_inputs(r,root)\n"
        "b=(P.scene_no.NorwaySceneBuilder if P.profile(r)=='no' else P.scene.SceneBuilder)(r,root);b.load()\n"
        "print('OK',r['name'],list(P.region_bbox_mm(r)))\n")
    bad = 0
    for cfg in sorted(Path(outd).glob("*_tin_*.json")):
        reg = cfg.name.split("_")[0]
        tag = cfg.stem.split("_tin_")[1]
        root = Path(outd) / f"data_crop_{reg}_{tag}" if tag in ("a25", "a50") else REAL
        r = subprocess.run([sys.executable, "-B", "-c", code.replace("\\n", "\n"), frozen, str(cfg), str(root)],
                           capture_output=True, text=True, env={**os.environ, "PYTHONPATH": frozen})
        print(cfg.name, "->", (r.stdout.strip() or r.stderr.strip().splitlines()[-1]))
        bad += r.returncode != 0
    return bad


def modroot(region_json, name, dest, how):
    region = json.loads(Path(region_json).read_bytes())
    rel = Path(region["inputs"][name]["path"])
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    # symlink mirror: walk the real tree only along the path of the changed file, symlink everything else
    cur_real, cur_dst = REAL, dest
    for part in rel.parts[:-1]:
        for e in sorted(cur_real.iterdir()):
            if e.name != part and not (cur_dst / e.name).exists():
                os.symlink(e, cur_dst / e.name)
        cur_real, cur_dst = cur_real / part, cur_dst / part
        cur_dst.mkdir(exist_ok=True)
    for e in sorted(cur_real.iterdir()):
        if e.name not in (rel.name, rel.name + ".provenance.json") and not (cur_dst / e.name).exists():
            os.symlink(e, cur_dst / e.name)
    raw = (REAL / rel).read_bytes()
    if how == "touch":
        new = raw + b"\n"
        note = "content-identical (trailing newline): digest changes, no observation changes"
    else:
        d = json.loads(raw)
        lst = d["features"] if "features" in d else d["elements"]
        idx = [i for i, f in enumerate(lst) if ("properties" in f or (f.get("type") == "way" and "building" in f.get("tags", {})))]
        victim = idx[len(idx) // 2]
        gone = lst.pop(victim)
        new = json.dumps(d, separators=(",", ":")).encode()
        note = f"dropped element #{victim} ({gone.get('id') or gone.get('properties', {}).get('lokaal_id')})"
    (cur_dst / rel.name).write_bytes(new)
    sc = json.loads((REAL / (str(rel) + ".provenance.json")).read_bytes())
    sc["sha256"] = hashlib.sha256(new).hexdigest()
    sc["bytes"] = len(new)
    (cur_dst / (rel.name + ".provenance.json")).write_text(json.dumps(sc, indent=1))
    (dest / "MODIFIED.txt").write_text(f"{rel}: {note}\n")
    print(note)


if __name__ == "__main__":
    if sys.argv[1] == "configs":
        configs(sys.argv[2])
    elif sys.argv[1] == "dryrun":
        sys.exit(dryrun(sys.argv[2], sys.argv[3]))
    else:
        modroot(*sys.argv[2:6])
