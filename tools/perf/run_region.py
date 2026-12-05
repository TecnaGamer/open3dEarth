"""PERF-1 single-process measurement driver (one measurement per process; modes never mixed).

usage: PYTHONPATH=<frozen dir> python -B run_region.py --code <frozen dir> --cmd compile|validate|package|verify
           --mode plain|hooks|cprofile|tracemalloc --tag NAME --raw <dir> [--region R --out O --data-root D]
           [--release REL] [--level N] [--check-list a,b]

Writes <raw>/<tag>.json (wall, cpu user/sys, ru_maxrss, per-mode data) and prints one line. `plain` and `hooks` are
the timing modes; `cprofile` and `tracemalloc` distort time and are used only for attribution / allocation data.
"""
from __future__ import annotations

import argparse
import gc
import json
import os
import resource
import sys
import time
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--code", required=True)
ap.add_argument("--cmd", default="compile")
ap.add_argument("--mode", default="plain")
ap.add_argument("--tag", required=True)
ap.add_argument("--raw", required=True)
ap.add_argument("--region")
ap.add_argument("--out")
ap.add_argument("--data-root", default="/home/tecnagamer/open3dearth-data")
ap.add_argument("--release")
ap.add_argument("--level", type=int, default=19)
ap.add_argument("--checks", default="")
ap.add_argument("--prof-dir", default="")
a = ap.parse_args()

sys.path.insert(0, a.code)
sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("PYTHONHASHSEED", "0")

from compiler import cli                                     # noqa: E402  (frozen code, not the working tree)
import compiler                                              # noqa: E402

assert str(Path(compiler.__file__).resolve()).startswith(str(Path(a.code).resolve())), compiler.__file__

raw = Path(a.raw)
raw.mkdir(parents=True, exist_ok=True)
res = {"tag": a.tag, "cmd": a.cmd, "mode": a.mode, "region": a.region, "code": a.code,
       "env": {k: os.environ.get(k) for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")},
       "loadavg_before": os.getloadavg(), "t_start_unix": time.time()}

if a.cmd == "compile":
    argv = ["compile-region", "--region", a.region, "--out", a.out, "--data-root", a.data_root]
elif a.cmd == "verify":
    argv = ["verify-region", "--region", a.region, "--out", a.out, "--data-root", a.data_root]
elif a.cmd == "validate":
    argv = ["validate", "--release", a.release, "--out", str(raw / f"{a.tag}.validate_report.json"), "--no-cache"]
    if a.checks:
        argv += ["--checks", a.checks]
elif a.cmd == "package":
    argv = ["package", "--release", a.release, "--out", a.out, "--level", str(a.level)]
elif a.cmd == "unpack":
    argv = ["package", "--release", a.release, "--out", a.out, "--unpack"]
else:
    raise SystemExit("bad cmd")

rec = None
prof = None
gc_t = {"t": 0.0, "n": 0, "t0": 0.0}


def gc_cb(phase, info):
    if phase == "start":
        gc_t["t0"] = time.perf_counter()
    else:
        gc_t["t"] += time.perf_counter() - gc_t["t0"]
        gc_t["n"] += 1


if a.mode == "hooks":
    import perf_hooks
    rec = perf_hooks.Recorder()
    perf_hooks.install(rec)
    gc.callbacks.append(gc_cb)
    rec.start()
elif a.mode == "cprofile":
    import cProfile
    prof = cProfile.Profile()
elif a.mode == "tracemalloc":
    import tracemalloc
    import perf_hooks

    class TMRecorder(perf_hooks.Recorder):
        """stage-wise traced peak / net growth (tracemalloc sees Python objects and numpy buffers, NOT GEOS/PROJ/GDAL
        heap): reset_peak on enter, record peak on exit; charged to the label that is on top."""
        def enter(self, label):
            cur, _ = tracemalloc.get_traced_memory()
            tracemalloc.reset_peak()
            self._tm = getattr(self, "_tm", [])
            self._tm.append((label, cur))
            super().enter(label)

        def exit(self):
            cur, peak = tracemalloc.get_traced_memory()
            label, c0 = self._tm.pop()
            r = self._row(label)
            r["tm_peak_bytes"] = max(r.get("tm_peak_bytes", 0), peak)
            r["tm_net_bytes"] = r.get("tm_net_bytes", 0) + (cur - c0)
            super().exit()
            tracemalloc.reset_peak()
    rec = TMRecorder()
    perf_hooks.install(rec)
    tracemalloc.start(1)

t0w, t0c = time.perf_counter(), time.process_time()
ru0 = resource.getrusage(resource.RUSAGE_SELF)
stdout_cap = None
import io, contextlib                                       # noqa: E402
buf = io.StringIO()
if prof:
    prof.enable()
with contextlib.redirect_stdout(buf):
    rc = cli.main(argv)
if prof:
    prof.disable()
t1w, t1c = time.perf_counter(), time.process_time()
ru1 = resource.getrusage(resource.RUSAGE_SELF)
res.update({"rc": rc, "wall_s": t1w - t0w, "cpu_s": t1c - t0c,
            "user_s": ru1.ru_utime - ru0.ru_utime, "sys_s": ru1.ru_stime - ru0.ru_stime,
            "ru_maxrss_kib": ru1.ru_maxrss, "children_maxrss_kib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
            "minflt": ru1.ru_minflt - ru0.ru_minflt, "majflt": ru1.ru_majflt - ru0.ru_majflt,
            "inblock": ru1.ru_inblock - ru0.ru_inblock, "oublock": ru1.ru_oublock - ru0.ru_oublock,
            "nvcsw": ru1.ru_nvcsw - ru0.ru_nvcsw, "nivcsw": ru1.ru_nivcsw - ru0.ru_nivcsw,
            "loadavg_after": os.getloadavg()})
out_text = buf.getvalue().strip()
try:
    res["cli_result"] = json.loads(out_text.splitlines()[-1]) if out_text else None
    if isinstance(res["cli_result"], dict):
        res["cli_result"].pop("errors", None)
except ValueError:
    res["cli_stdout_tail"] = out_text[-2000:]
if rec:
    d = rec.finish()
    d["gc"] = {"collections": gc_t["n"], "time_s": gc_t["t"], "stats": gc.get_stats()}
    res["hooks"] = d
if prof:
    pdir = Path(a.prof_dir or raw)
    pdir.mkdir(parents=True, exist_ok=True)
    prof.dump_stats(str(pdir / f"{a.tag}.pstats"))
if a.mode == "tracemalloc":
    import tracemalloc
    res["tracemalloc_peak_bytes"] = tracemalloc.get_traced_memory()[1]
    snap = tracemalloc.take_snapshot()
    top = snap.statistics("lineno")[:25]
    res["tracemalloc_live_at_end_top"] = [{"where": str(s.traceback[0]), "bytes": s.size, "blocks": s.count} for s in top]
    res["tracemalloc_live_at_end_bytes"] = sum(s.size for s in snap.statistics("filename"))
(raw / f"{a.tag}.json").write_text(json.dumps(res, indent=1, default=str))
print(json.dumps({k: res[k] for k in ("tag", "rc", "wall_s", "cpu_s", "ru_maxrss_kib")}))
sys.exit(0 if rc == 0 else rc)
