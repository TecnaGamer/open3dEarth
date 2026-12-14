import sys, json, time, subprocess
from pathlib import Path
REPO = Path("/home/tecnagamer/Documents/open3dearth"); sys.path.insert(0, str(REPO))
from compiler.real import pipeline_real as PR
from compiler.verify import recipe as RP, compare as CO
name, tag = sys.argv[1], sys.argv[2]
D = Path("/home/tecnagamer/open3dearth-data")
T = {}
def timed(mod, fn, key):
    real = getattr(mod, fn)
    def w(*a, **k):
        t = time.time()
        try:
            return real(*a, **k)
        finally:
            T[key] = T.get(key, 0) + time.time() - t
    setattr(mod, fn, w)
timed(RP, "build_baseline", "baseline_compile"); timed(CO, "verify", "verify")
out = D / "verify9fells" / f"out_{tag}"
t = time.time()
try:
    r = PR.compile_region(D / "terrain1" / f"{name}.region.json", out, D)
    print(name, tag, "COMMITTED wall %.1f" % (time.time() - t), {k: round(v, 1) for k, v in T.items()})
    m = json.loads((Path(r["release_dir"]) / "manifest.json").read_bytes())
    print(json.dumps(m.get("verification"), sort_keys=True))
except Exception as e:
    print(name, tag, "REFUSED", type(e).__name__, getattr(e, "code", ""), str(e)[:300], "wall %.1f" % (time.time() - t), {k: round(v, 1) for k, v in T.items()})
print("verify_ws_MB", subprocess.run(["du", "-sm", str(out) + ".verify"], capture_output=True, text=True).stdout.split()[:1])
