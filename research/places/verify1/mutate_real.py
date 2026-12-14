"""run the mutation harness on a real release: python -B mutate_real.py <release dir> <scratch dir> [fuzz_n]"""
import json, sys, time
from pathlib import Path
REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
from compiler.verify import mutations as M, release as R
base, work = Path(sys.argv[1]), Path(sys.argv[2])
t = time.time()
r0 = R.load_release(base)
names = set(sys.argv[4].split(',')) if len(sys.argv) > 4 else None
res = M.run(base, work, base_release=r0, names=names)
for r in res:
    print(("MISS " if r.get("ok") is False else "ok   " if r.get("ok") else "skip "), r["name"], r["status"], r.get("codes", ""), r.get("first", r.get("reason", ""))[:100])
print("mutants", len([r for r in res if r["status"] != "SKIP"]), "misses", [r["name"] for r in res if r.get("ok") is False], "skipped", [r["name"] for r in res if r["status"] == "SKIP"], "wall %.0f s" % (time.time() - t))
n = int(sys.argv[3]) if len(sys.argv) > 3 else 0
for p in sorted(r0.products if n else []):
    fz = M.fuzz(base, work, p, n, base_release=r0)
    acc = [x for x in fz if x[1] == "ACCEPT"]
    print("fuzz", p, len(fz), "accepted", acc, "status", sorted({(x[1], tuple(x[2])) for x in fz}))
