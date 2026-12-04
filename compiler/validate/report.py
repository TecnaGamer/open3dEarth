"""Structured results, profiling and the verdict cache (VAL-1)."""
from __future__ import annotations

import hashlib
import json
import os
import resource
import time
from pathlib import Path

import numpy as np

PASS, FAIL, NOT_CHECKED = "PASS", "FAIL", "NOT_CHECKED"
MAX_FINDINGS = 200                     # per subcheck in the JSON; counts are always complete


def code_digest() -> str:
    """sha256 over every compiler/validate/*.py (name + bytes), sorted: the validator implementation identity."""
    h = hashlib.sha256()
    for p in sorted(Path(__file__).resolve().parent.glob("*.py")):
        h.update(p.name.encode() + b"\0" + p.read_bytes() + b"\0")
    return "sha256:" + h.hexdigest()


def library_identity() -> dict:
    import shapely
    return {"numpy": np.__version__, "shapely": shapely.__version__, "geos": shapely.geos_version_string}


def runtime_identity() -> dict:
    """Interpreter + every runtime library a check result can depend on (decoders, CRS) (M2-R2-08)."""
    import platform
    import sys
    r = dict(library_identity(), python=sys.version.split()[0], implementation=platform.python_implementation(),
             byteorder=sys.byteorder)
    for mod, attr in (("pyarrow", "__version__"), ("pyproj", "__version__")):
        try:
            m = __import__(mod)
            r[mod] = getattr(m, attr)
            if mod == "pyproj":
                r["proj"] = m.proj_version_str
        except Exception as e:                       # absence is part of the identity
            r[mod] = f"unavailable: {type(e).__name__}"
    return r


def shared_code_digest() -> dict:
    """sha256 of every compiler module the validator imports OUTSIDE compiler/validate (decoders, frame, workspace),
    found by following relative imports transitively from compiler/validate/*.py (M2-R2-08)."""
    import re
    vdir = Path(__file__).resolve().parent
    root = vdir.parent                                         # compiler/
    pat = re.compile(r"^\s*from\s+(\.+)([\w.]*)\s+import\s+([\w, ()]+)", re.M)
    seen, todo, out = set(), sorted(vdir.glob("*.py")), {}
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen.add(p)
        if p.parent != vdir:
            out[str(p.relative_to(root.parent))] = "sha256:" + hashlib.sha256(p.read_bytes()).hexdigest()
        for dots, mod, names in pat.findall(p.read_text()):
            base = p.parent
            for _ in range(len(dots) - 1):
                base = base.parent
            cands = []
            if mod:
                cands.append(base.joinpath(*mod.split(".")).with_suffix(".py"))
            else:
                cands += [base / (n.strip(" ()").split()[0] + ".py") for n in names.split(",") if n.strip(" ()")]
            for c in cands:
                c = c.resolve()
                if c.is_file() and root in c.parents and c not in seen:
                    todo.append(c)
    return dict(sorted(out.items()))


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        f = float(o)
        if f != f or f in (float("inf"), float("-inf")):
            return str(f)
        return f
    if isinstance(o, np.ndarray):
        return _jsonable(o.tolist())
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def sub(sid: str, status: str, measured=None, findings=None, reason=None, policy=None) -> dict:
    findings = findings or []
    r = {"id": sid, "status": status, "n_findings": len(findings), "measured": measured or {},
         "findings": findings[:MAX_FINDINGS]}
    if len(findings) > MAX_FINDINGS:
        r["findings_truncated"] = True
    if reason:
        r["reason"] = reason
    if policy:
        r["policy"] = policy
    return r


def aggregate(subs: list) -> str:
    st = [s["status"] for s in subs]
    if FAIL in st:
        return FAIL
    if st and all(s == NOT_CHECKED for s in st):
        return NOT_CHECKED
    return PASS


def finding(fids, **values) -> dict:
    fids = [fids] if isinstance(fids, str) else list(fids)
    return {"feature_ids": fids, **values}


def loc(x, y, z=None):
    return [round(float(x), 3), round(float(y), 3)] + ([round(float(z), 3)] if z is not None else [])


def _rss_kib() -> int:
    try:
        with open("/proc/self/statm") as f:
            return int(f.read().split()[1]) * (os.sysconf("SC_PAGE_SIZE") // 1024)
    except OSError:
        return -1


class Profile:
    def __enter__(self):
        self.t0, self.c0, self.r0 = time.perf_counter(), time.process_time(), _rss_kib()
        return self

    def __exit__(self, *a):
        self.record = {"wall_s": round(time.perf_counter() - self.t0, 3),
                       "cpu_s": round(time.process_time() - self.c0, 3),
                       "rss_kib_before": self.r0, "rss_kib_after": _rss_kib(),
                       "peak_rss_kib_process": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        return False


def cache_key(check_id: str, check_version: str, policy_record: dict, digests: dict, code: str, deps=None) -> str:
    """deps: everything else the verdict depends on (shared decoder code, runtime, raw sources) (M2-R2-08)."""
    body = json.dumps({"check": check_id, "version": check_version, "policy": policy_record, "artifacts": digests,
                       "code": code, "libraries": library_identity(), "deps": deps or {}}, sort_keys=True,
                      separators=(",", ":"))
    return "sha256:" + hashlib.sha256(body.encode()).hexdigest()


def cache_get(cache_dir, key: str):
    if cache_dir is None:
        return None
    p = Path(cache_dir) / (key.split(":")[1] + ".json")
    try:
        d = json.loads(p.read_bytes())
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict) or d.get("key") != key or "result" not in d:
        return None
    return d["result"]


def cache_put(cache_dir, key: str, result: dict):
    if cache_dir is None:
        return
    d = Path(cache_dir)
    d.mkdir(parents=True, exist_ok=True)
    p = d / (key.split(":")[1] + ".json")
    tmp = d / f".{p.name}.{os.getpid()}.tmp"
    tmp.write_bytes(json.dumps({"key": key, "result": result}, sort_keys=True).encode())
    os.replace(tmp, p)


def jsonable(o):
    return _jsonable(o)
