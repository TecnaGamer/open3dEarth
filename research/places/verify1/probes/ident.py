import sys, json, hashlib
from pathlib import Path
tree, region, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
sys.path.insert(0, str(tree))
from compiler.real import pipeline_real as PR
D = Path("/home/tecnagamer/open3dearth-data")
rp = tree / "compiler/real/regions" / region
r = PR.compile_region(rp, out, D)
rel = Path(r["release_dir"])
m = json.loads((rel / "manifest.json").read_bytes())
res = {n: hashlib.sha256((rel / n).read_bytes()).hexdigest() for n in sorted(m["products"])}
res["__ledger"] = hashlib.sha256((rel / "ledger.json").read_bytes()).hexdigest()
(out.parent / (out.name + ".digests.json")).write_text(json.dumps(res, sort_keys=True, indent=1))
print(region, tree.name, "ok", len(res))
