"""Orchestration (VAL-1): resolve + hash the release, per-check cache lookup, lazy scene load, profiling, report."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from . import bridge_records, clearance, closure, connectivity, continuity, coverage, fidelity, geometry, ground, landing
from . import markings
from .artifacts import IntegrityError, artifact_digests, load_scene, resolve_release
from .policy import DEFAULT_POLICY
from .report import (FAIL, OVERALL_FAIL, PASS, Profile, aggregate, exit_code, overall, cache_get, cache_key, cache_put, code_digest,
                     jsonable, library_identity, runtime_identity, shared_code_digest)

SOURCE_CHECKS = ("source_fidelity", "landing_crosscheck")     # read raw sources and/or PROJ grids outside the release


def source_identity(rel) -> dict:
    """Availability + sha256 of every raw file and PROJ grid a source-reading check opens (M2-R2-08: a warm cache must
    not return a verdict for sources that were removed, altered or restored after it was computed)."""
    from . import sources as S
    try:
        man = json.loads((Path(rel) / "manifest.json").read_bytes())
    except (OSError, ValueError) as e:
        return {"manifest": f"unreadable: {e}"}
    region = man.get("region")
    root = S.data_root()
    out = {"region": region, "data_root": str(root), "files": {}, "grids": {}}
    for name, relp in sorted(S.REGIONS.get(region, {}).get("files", {}).items()):
        p = root / relp
        out["files"][name] = S.sha256(p) if p.is_file() else "missing"
    for g in S.GRID_DIRS:
        d = root / g
        out["grids"][g] = {q.name: S.sha256(q) for q in sorted(d.glob("*")) if q.is_file()} if d.is_dir() else "missing"
    return out

SUITE_VERSION = "o3e-validate@1"
CHECKS = {m.CHECK_ID: m for m in (geometry, coverage, continuity, clearance, ground, connectivity, closure, fidelity,
                                    landing, markings, bridge_records)}


def run_check(mod, scene, policy) -> dict:
    with Profile() as pr:
        subs = mod.run(scene, policy)
    return {"check": mod.CHECK_ID, "check_version": mod.CHECK_VERSION, "status": aggregate(subs),
            "policy": policy.subset(*mod.POLICY_FIELDS), "subchecks": subs, "profile": pr.record}


def validate_release(release, checks=None, policy=DEFAULT_POLICY, cache_dir=None, kind="standard") -> dict:
    t0 = time.perf_counter()
    checks = list(checks or CHECKS)
    unknown = [c for c in checks if c not in CHECKS]
    if unknown:
        raise ValueError(f"unknown checks {unknown}; known: {sorted(CHECKS)}")
    code = code_digest()
    shared, runtime = shared_code_digest(), runtime_identity()
    base = {"schema": "o3e.validation_report", "schema_version": 1, "suite": SUITE_VERSION, "validator_code": code,
            "shared_code": shared, "runtime": runtime, "libraries": library_identity(), "policy": policy.to_record()}
    try:
        rel = resolve_release(release)
        with Profile() as ph:
            digests = artifact_digests(rel)
    except (IntegrityError, OSError, ValueError) as e:
        base.update({"status": FAIL, "overall_state": OVERALL_FAIL, "overall": {"state": OVERALL_FAIL,
                     "release_kind": kind, "failed_checks": ["integrity"]}, "integrity": {"status": FAIL, "error": str(e)}, "checks": []})
        return base
    base.update({"release_dir": str(rel), "artifacts": digests,
                 "integrity": {"status": PASS, "profile": ph.record}})
    scene, load_profile = None, None
    results = []
    src_id = source_identity(rel) if any(c in SOURCE_CHECKS for c in checks) else None
    for cid in checks:
        mod = CHECKS[cid]
        # effective policy = the WHOLE policy record (a check may read class lists or shared fields beyond its own)
        deps = {"shared_code": shared, "runtime": runtime, "sources": src_id if cid in SOURCE_CHECKS else None}
        key = cache_key(cid, mod.CHECK_VERSION, policy.to_record(), digests, code, deps)
        hit = cache_get(cache_dir, key)
        if hit is not None:
            hit = dict(hit, cache="HIT", cache_key=key)
            results.append(hit)
            continue
        if scene is None:
            with Profile() as pl:
                scene = load_scene(rel, digests)
            load_profile = pl.record
        r = jsonable(run_check(mod, scene, policy))
        r.update({"cache": "MISS", "cache_key": key})
        cache_put(cache_dir, key, {k: v for k, v in r.items() if k not in ("cache", "cache_key")})
        results.append(r)
    base.update({"region": scene.meta.get("region") if scene else None, "load_profile": load_profile,
                 "frame_decoder": scene.meta.get("frame_decoder") if scene else None,
                 "checks": results, "status": aggregate([{"status": r["status"]} for r in results]),
                 "overall": (ov := overall(results, list(CHECKS), kind)), "overall_state": ov["state"],
                 "wall_s": round(time.perf_counter() - t0, 3)})
    return base


def summary(rep: dict) -> str:
    out = [f"validation {rep.get('suite')} | release {rep.get('release_dir')} | status {rep.get('status')} | overall {rep.get('overall_state')}"]
    if rep.get("integrity", {}).get("status") != PASS:
        out.append(f"  INTEGRITY FAIL: {rep['integrity'].get('error')}")
        return "\n".join(out)
    for c in rep["checks"]:
        pf = c.get("profile", {})
        out.append(f"  {c['check']:<15} {c['status']:<12} {pf.get('wall_s', '?')} s  rss {pf.get('rss_kib_after', '?')} KiB"
                   f"  [{c.get('cache')}]")
        for s in c["subchecks"]:
            meas = ", ".join(f"{k}={_short(v)}" for k, v in list(s.get("measured", {}).items())[:6])
            out.append(f"    - {s['id']:<26} {s['status']:<12} {meas}")
    return "\n".join(out)


def _short(v):
    if isinstance(v, float):
        return f"{v:.3f}"
    if isinstance(v, (list, dict)):
        s = json.dumps(v)
        return s if len(s) < 60 else s[:57] + "..."
    return str(v)


def main_cli(args) -> int:
    cache = None if args.no_cache else (args.cache_dir or str(Path(args.out).resolve().parent / "validate-cache"))
    checks = [c for c in (args.checks or "").replace(",", " ").split() if c] or None
    try:
        rep = validate_release(args.release, checks, DEFAULT_POLICY, cache, getattr(args, "release_kind", "standard"))
    except ValueError as e:
        print(json.dumps({"status": "ERROR", "detail": str(e)}))
        return 2
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(f".{out.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(rep, sort_keys=True, indent=1))
    os.replace(tmp, out)
    text = summary(rep)
    if args.summary:
        Path(args.summary).write_text(text + "\n")
    print(text)
    if rep.get("integrity", {}).get("status") != PASS:
        return 4
    return exit_code(rep["overall_state"], getattr(args, "allow_incomplete", False))
