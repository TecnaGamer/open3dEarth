"""TERRAIN-1 scratch driver: build a region + terrain.sculpt layer under a data root and print the compile commands.
usage: python -B drive.py <data_root> <region.json> <name> <ops-json-list>   (writes <data_root>/terrain1/<name>.*)"""
import json, sys
from pathlib import Path
REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
from compiler.ops import api, cli

def make(data_root, region_path, name, strokes, flag="ops"):
    D = Path(data_root); W = D / "terrain1"; W.mkdir(parents=True, exist_ok=True)
    base = json.loads(Path(region_path).read_text())
    if flag:
        base["params"]["terrain_sculpt"] = flag
    lay = W / f"{name}.ops.jsonl"
    if lay.exists(): lay.unlink()
    api.new_layer(lay, name.replace("_", "-")[:30], base["name"], "2026-12-13", ["tester"])
    A = {"author": "tester", "author_class": "owner", "confidence": "inferred", "intent": "test"}
    ops = [dict(A, id=f"t{i:04d}", op="terrain.sculpt", **s) for i, s in enumerate(strokes)]
    api.append_ops(lay, ops, None, None, base)
    new, side, _ = cli.pin_region(base, lay, D)
    Path(str(lay) + ".provenance.json").write_text(json.dumps(side, sort_keys=True))
    rp = W / f"{name}.region.json"
    rp.write_text(json.dumps(new, sort_keys=True, indent=1))
    (W / f"{name}.flagoff.region.json").write_text(json.dumps({**{k: v for k, v in json.loads(Path(region_path).read_text()).items()}}, sort_keys=True, indent=1))
    return rp

if __name__ == "__main__":
    print(make(sys.argv[1], sys.argv[2], sys.argv[3], json.loads(sys.argv[4])))
