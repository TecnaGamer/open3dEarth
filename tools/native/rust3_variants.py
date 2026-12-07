"""RUST-3: attribution of the accelerated-gate gain: python | box-only | classify-only | both (one process per variant,
one repetition; run it several times for variance). Equality to the release ownership.json is checked for every variant.
usage: python -I -B tools/native/rust3_variants.py --release <dir> --variant python|box|classify|both [--out f.json]"""
import argparse, json, os, resource, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2])); sys.path.insert(0, str(Path(__file__).resolve().parent))
from compiler import canon, native_bridge as NB, ownership_exact as OX  # noqa: E402
import rust2_gate as G  # noqa: E402

ap = argparse.ArgumentParser(); ap.add_argument("--release", required=True)
ap.add_argument("--variant", choices=["python", "box", "classify", "both"], required=True); ap.add_argument("--out")
a = ap.parse_args()
rel = Path(a.release); claims, xs, frame = G.load(rel); ref = (rel / "ownership.json").read_bytes()
lib, why = NB.load_library(); assert lib, why
acc = NB._Accel(lib, 1, False)
kernels = {}                                   # bound per call (RUST-3b): the ownership_exact module is never patched
if a.variant in ("box", "both"):
    kernels["_box_pairs"] = acc.box_pairs
if a.variant in ("classify", "both"):
    kernels["_classify"] = acc.classify
run = NB._bound_validate(kernels)
load0 = os.getloadavg()[0]; t0, c0 = time.perf_counter(), os.times()
rep = run(claims, xs, frame)
w, c1 = time.perf_counter() - t0, os.times()
r = {"release": rel.parent.parent.name, "variant": a.variant, "wall_s": round(w, 3), "user_s": round(c1.user - c0.user, 3),
     "sys_s": round(c1.system - c0.system, 3), "rss_peak_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
     "load_start": load0, "load_end": os.getloadavg()[0], "equals_release": canon.canonical_bytes(rep) == ref, "native_s": round(acc.rec["native_s"], 3)}
print(json.dumps(r, sort_keys=True))
if a.out: Path(a.out).write_text(json.dumps(r, sort_keys=True) + "\n")
