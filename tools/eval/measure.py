#!/usr/bin/env python3
"""TOOLS-1: run a command, record wall time, peak RSS of the largest child (ru_maxrss), exit code.
Usage: measure.py <json_out> -- cmd args...   (stdout/stderr pass through). Stdlib only."""
import json, os, resource, subprocess, sys, time
out = sys.argv[1]; assert sys.argv[2] == "--"; cmd = sys.argv[3:]
t0 = time.monotonic(); p = subprocess.run(cmd); dt = time.monotonic() - t0
ru = resource.getrusage(resource.RUSAGE_CHILDREN)
rec = {"cmd": cmd, "exit": p.returncode, "wall_s": round(dt, 3), "user_s": round(ru.ru_utime, 2),
       "sys_s": round(ru.ru_stime, 2), "peak_rss_mb_max_child": round(ru.ru_maxrss / 1024, 1)}
with open(out, "w") as f: json.dump(rec, f, indent=1)
print("MEASURE", json.dumps(rec), file=sys.stderr); sys.exit(p.returncode)
