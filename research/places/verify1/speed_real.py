"""V4 speed + cache evidence: python -I speed_real.py <name:glob>...; verify(B, B') with the empty Delta cold, then with the cache (miss/hit)."""
import glob, sys, time, shutil, tempfile
from pathlib import Path
REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
from compiler.verify import compare as C, release as R
D = "/home/tecnagamer/open3dearth-data/"
SETS = {"fells_pier1": (D + "tmp/e21_fellspoint_place3_pier1_new/releases/*", D + "tmp/e21_fellspoint_place3_pier1_head/releases/*"),
        "rotterdam_slice1": (D + "tmp/e21_rotterdam_slice1_new/releases/*", D + "tmp/e21_rotterdam_slice1_head/releases/*"),
        "rotterdam_10": (D + "out/place2/new_rot/releases/*", "COPY"),
        "fells_window": (D + "terrain1fells/out_b0/releases/*", D + "terrain1fells/out_t5_flat6/releases/*")}
for name in sys.argv[1:]:
    a = glob.glob(SETS[name][0])[0]
    if SETS[name][1] == "COPY":                      # a hard-linked copy of the same release (two directories, identical bytes)
        import os
        b = tempfile.mkdtemp(dir="/home/tecnagamer/open3dearth-data/tmp") + "/" + Path(a).name
        os.mkdir(b)
        for f in os.listdir(a):
            os.link(os.path.join(a, f), os.path.join(b, f))
    else:
        b = glob.glob(SETS[name][1])[0]
    t = time.time(); v = C.verify(a, b); cold = time.time() - t
    print(name, "COLD", v.status, "stats changed", v.stats.get("changed"), "records", v.stats.get("records"), "wall %.1f s (load %.1f)" % (cold, v.load_s), flush=True)
    cd = tempfile.mkdtemp(dir="/tmp")
    t = time.time(); v = C.verify(a, b, cache_dir=cd); miss = time.time() - t
    print(name, "CACHE MISS", v.status, "wall %.1f s" % miss, v.meta["cache"], flush=True)
    t = time.time(); v = C.verify(a, b, cache_dir=cd); hit = time.time() - t
    print(name, "CACHE HIT ", v.status, "wall %.1f s (load %.1f)" % (hit, v.load_s), v.meta["cache"], flush=True)
    shutil.rmtree(cd)
