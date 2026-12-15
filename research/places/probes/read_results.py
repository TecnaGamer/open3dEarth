#!/usr/bin/env python3
"""PROBE-1 result reader: pass/fail per BeamNG probe against the thresholds of PROBE_SPECS.txt.

Stdlib only; reads CSV/JSON written by the BeamNG.Earth session; writes nothing.

    python3 -I research/places/probes/read_results.py [ROOT] [--probe b1,b4x] [--json] [--strict]

ROOT defaults to ~/bnge-tests/o3e-probes. Status per probe: PASS | FAIL | INFO | INVALID | MISSING (spec 2.11).
Thresholds live in TH below; they mirror PROBE_SPECS.txt and were fixed before any run. Do not relax them after
seeing results.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import statistics
import sys
from pathlib import Path

PROBES = ["b1", "b2", "b3", "b4", "b4x", "b5", "b6", "b7", "b8", "b9", "c1"]

ENV_KEYS = ["probe", "date_utc", "game_version", "os", "cpu", "gpu", "gpu_driver", "renderer", "ram_gb",
            "resolution", "vsync", "fps_limit", "graphics_preset", "bne_commit", "level", "vehicle",
            "load1_start", "tester"]
FRAME_COLS = ["frame", "t_s", "wall_ms", "in_window", "op", "op_ms"]
EVENT_COLS = ["run", "rebuild_log_lines", "static_collision_lines", "lua_reload_calls", "rss_start_mb",
              "rss_end_mb"]

TH = {
    "ctrl_dae_min_ms": 100.0, "ctrl_dae_after": 5,
    "ctrl_busy_min_ms": 55.0, "ctrl_busy_after": 2,
    "hitch_ms": 33.0,
    # B-1
    "b1_d99_ms": 3.0, "b1_oracle_spread_ms": 2.0, "b1_ops_each": 500, "b1_ctrl_rebuild_min_ms": 50.0,
    "b1_reps": 3,
    # B-2
    "b2_load_s": 10.0, "b2_ram_mb": 1536.0, "b2_city_blocks": 16, "b2_tri_tol": 0.01, "b2_block_tris": 1036800,
    # B-3
    "b3_cost_ms": 3.0, "b3_min_tris": 8192, "b3_lin_lo": 7.39, "b3_lin_hi": 13.73, "b3_min_rows": 10,
    # B-4
    "b4_import_s": 10.0, "b4_ram_mb": 1024.0, "b4_d99_ms": 1.0,
    # B-4x
    "b4x_rest_m": 0.3, "b4x_getheight_m": 0.05,
    # B-5
    "b5_creep_mm": 5.0, "b5_zstd_add_mm": 1.0, "b5_mult": 1.5, "b5_add_mm": 0.5, "b5_city_m": 10000.0,
    # B-6
    "b6_ratio": 0.5, "b6_cells_needed": 2, "b6_mount_mismatch": 0.30, "b6_rf_ratio": 2.0, "b6_speed_tol": 1.0,
    "b6_speed_share": 0.90, "b6_min_reps": 3,
    # B-7
    "b7_load_s": 10.0, "b7_ram_mb": 1536.0, "b7_tri_tol": 0.01, "b7_drive_warn_ms": 2.0, "b7_tris": 6000000,
    # B-8
    "b8_climb_m": 1.0, "b8_damage_tol": 0.25, "b8_d99_ms": 2.0, "b8_min_reps": 10,
    # B-9
    "b9_box_ratio": 0.5,
    # C-1
    "c1_walls_us": 250.0, "c1_full_us": 100.0, "c1_rtf": 0.98, "c1_steps_share": 0.9, "c1_min_reps": 2,
}

B4X_POINTS = ["c", "e1", "e4", "e8", "n1", "n4", "n8", "w1", "w4", "w8", "s1", "s4", "s8",
              "sw", "se", "nw", "ne", "out"]


class Invalid(Exception):
    """Data cannot support a verdict (missing file/column, failed control, too few repeats)."""


# ---------------------------------------------------------------- helpers

def pctl(vals, q):
    """Nearest-rank percentile (spec 2.3): sorted ascending, 1-based index ceil(q * n)."""
    if not vals:
        raise Invalid("empty sample for a percentile")
    s = sorted(vals)
    k = max(1, math.ceil(q * len(s)))
    return s[k - 1]


def med(vals):
    if not vals:
        raise Invalid("empty sample for a median")
    return statistics.median(vals)


def num(row, key, path, allow_empty=False):
    v = row.get(key)
    if v is None:
        raise Invalid(f"{path.name}: column {key} missing")
    v = v.strip()
    if v == "":
        if allow_empty:
            return None
        raise Invalid(f"{path.name}: empty {key}")
    try:
        return float(v)
    except ValueError as e:
        raise Invalid(f"{path.name}: {key}={v!r} is not a number") from e


def read_csv(path: Path, cols):
    if not path.is_file():
        raise Invalid(f"missing file {path.name}")
    with path.open(newline="", encoding="utf-8") as fh:
        rd = csv.DictReader(fh)
        hdr = rd.fieldnames or []
        if hdr[:len(cols)] != cols:
            raise Invalid(f"{path.name}: header {hdr[:len(cols)]} != {cols}")
        return list(rd)


def frames(path: Path):
    """Return (window wall times, all rows as dicts with floats)."""
    rows = read_csv(path, FRAME_COLS)
    out = []
    for r in rows:
        out.append({"frame": int(num(r, "frame", path)), "wall": num(r, "wall_ms", path),
                    "win": int(num(r, "in_window", path)), "op": (r.get("op") or "").strip(),
                    "op_ms": num(r, "op_ms", path, allow_empty=True)})
    win = [r["wall"] for r in out if r["win"] == 1]
    if not win:
        raise Invalid(f"{path.name}: no frames with in_window=1")
    return win, out


def fstats(win):
    return {"p50": pctl(win, 0.50), "p99": pctl(win, 0.99), "max": max(win),
            "n33": sum(1 for w in win if w > TH["hitch_ms"]), "n": len(win)}


def events(d: Path):
    p = d / "events.csv"
    rows = read_csv(p, EVENT_COLS)
    ev = {}
    for r in rows:
        run = r["run"].strip()
        reb = sum((num(r, k, p, allow_empty=True) or 0.0)
                  for k in ("rebuild_log_lines", "static_collision_lines", "lua_reload_calls"))
        ev[run] = {"rebuilds": reb, "log_lines": (num(r, "rebuild_log_lines", p, True) or 0.0)
                   + (num(r, "static_collision_lines", p, True) or 0.0)}
    return ev


def hitch_after(rows, op, n_after):
    idx = [i for i, r in enumerate(rows) if r["op"] == op]
    if not idx:
        raise Invalid(f"no frame with op={op}")
    i = idx[0]
    return max(r["wall"] for r in rows[i:i + 1 + n_after])


def check_env(d: Path, res):
    p = d / "env.json"
    if not p.is_file():
        raise Invalid("missing env.json")
    try:
        env = json.loads(p.read_text(encoding="utf-8"))
    except (ValueError, UnicodeDecodeError) as e:
        raise Invalid(f"env.json unreadable: {e}") from e
    if not isinstance(env, dict):
        raise Invalid("env.json is not an object")
    miss = [k for k in ENV_KEYS if k not in env]
    if miss:
        raise Invalid(f"env.json missing keys {miss}")
    if env.get("deviation"):
        res["reasons"].append(f"DEVIATION recorded: {env['deviation']}")
    res["metrics"]["game_version"] = env.get("game_version")
    return env


def check_controls(d: Path, res):
    _, rows = frames(d / "ctrl_dae.csv")
    dae = hitch_after(rows, "control", TH["ctrl_dae_after"])
    _, rows = frames(d / "ctrl_busy.csv")
    busy = hitch_after(rows, "busy", TH["ctrl_busy_after"])
    res["metrics"]["ctrl_dae_ms"] = dae
    res["metrics"]["ctrl_busy_ms"] = busy
    if busy < TH["ctrl_busy_min_ms"]:
        raise Invalid(f"ctrl_busy max {busy:.1f} ms < {TH['ctrl_busy_min_ms']} ms: frame capture misses hitches")
    if dae < TH["ctrl_dae_min_ms"]:
        raise Invalid(f"ctrl_dae max {dae:.1f} ms < {TH['ctrl_dae_min_ms']} ms: the 131k DAE control did not hitch")


def pair(d: Path, ev, oracle, test):
    ow, _ = frames(d / f"{oracle}.csv")
    tw, trows = frames(d / f"{test}.csv")
    o, t = fstats(ow), fstats(tw)
    if test not in ev:
        raise Invalid(f"events.csv has no row for {test}")
    return {"d99": t["p99"] - o["p99"], "x33": t["n33"] - o["n33"], "o": o, "t": t,
            "rebuilds": ev[test]["rebuilds"], "rows": trows}


def stream_rule(prs, d99_max):
    bad = []
    for name, p in prs:
        if p["d99"] > d99_max:
            bad.append(f"{name}: added p99 {p['d99']:.2f} ms > {d99_max}")
        if p["x33"] > 0:
            bad.append(f"{name}: {p['x33']} more frames > 33 ms than its oracle")
        if p["rebuilds"] > 0:
            bad.append(f"{name}: {int(p['rebuilds'])} collision rebuild events")
    return bad


def rows_of(d: Path, name, cols):
    p = d / name
    return p, read_csv(p, cols)


# ---------------------------------------------------------------- probes

def eval_b1(d, res):
    ev = events(d)
    m = res["metrics"]
    # positive control of the rebuild detector
    _, rr = frames(d / "ctrl_rebuild.csv")
    cr = hitch_after(rr, "reload", 5)
    m["ctrl_rebuild_ms"] = cr
    if "ctrl_rebuild" not in ev or ev["ctrl_rebuild"]["log_lines"] < 1:
        raise Invalid("ctrl_rebuild shows no rebuild log line: the rebuild detector is blind")
    if cr < TH["b1_ctrl_rebuild_min_ms"]:
        raise Invalid(f"ctrl_rebuild max {cr:.1f} ms < {TH['b1_ctrl_rebuild_min_ms']} ms")
    prs = []
    for i in range(1, TH["b1_reps"] + 1):
        p = pair(d, ev, f"oracle{i}", f"test{i}")
        ops = [r["op"] for r in p["rows"] if r["win"] == 1]
        nc, nd = ops.count("create"), ops.count("delete")
        if nc < TH["b1_ops_each"] or nd < TH["b1_ops_each"]:
            raise Invalid(f"test{i}: window has {nc} creates / {nd} deletes, need {TH['b1_ops_each']} each")
        prs.append((f"pair{i}", p))
    o99 = [p["o"]["p99"] for _, p in prs]
    m["oracle_p99"] = o99
    m["d99"] = [round(p["d99"], 3) for _, p in prs]
    m["x33"] = [p["x33"] for _, p in prs]
    if max(o99) - min(o99) > TH["b1_oracle_spread_ms"]:
        raise Invalid(f"oracle p99 spread {max(o99) - min(o99):.2f} ms > {TH['b1_oracle_spread_ms']}: noisy machine")
    rebuilds = sum(p["rebuilds"] for _, p in prs)
    if (d / "drive_test1.csv").is_file():
        dp = pair(d, ev, "drive_oracle1", "drive_test1")
        m["drive_d99"] = round(dp["d99"], 3)
        rebuilds += dp["rebuilds"]
    m["test_rebuilds"] = rebuilds
    if rebuilds > 0:
        res.update(status="FAIL", decision="H2")
        res["reasons"].append(f"{int(rebuilds)} collision rebuild events during test runs (render-only create/delete)")
        return
    bad = stream_rule(prs, TH["b1_d99_ms"])
    if not bad:
        res.update(status="PASS", decision="H1")
        return
    res["reasons"].extend(bad)
    if (d / "paced1.csv").is_file():
        pp = pair(d, ev, "poracle1", "paced1")
        ops = [r["op"] for r in pp["rows"] if r["win"] == 1]
        if ops.count("create") < TH["b1_ops_each"] or ops.count("delete") < TH["b1_ops_each"]:
            raise Invalid("paced1: too few ops in the window")
        m["paced_d99"] = round(pp["d99"], 3)
        pbad = stream_rule([("paced", pp)], TH["b1_d99_ms"])
        if not pbad:
            res.update(status="PASS", decision="H1-PACED")
            res["reasons"].append("main rate fails, 10 ops/s passes: pace render tiles at <= 10 ops/s")
            return
        res["reasons"].extend(pbad)
        res.update(status="FAIL", decision="H2")
        return
    res.update(status="FAIL", decision="H2-UNLESS-PACED")
    res["reasons"].append("run the paced variant (poracle1, paced1) before deciding H2")


def eval_b2(d, res):
    cols = ["blocks", "rep", "expected_tris", "spawn_s", "reload_ms", "log_static_s", "log_tris", "log_memory_mb",
            "rss_before_mb", "rss_after_mb", "rest_ok"]
    p, rows = rows_of(d, "load.csv", cols)
    base = [r for r in rows if num(r, "blocks", p) == 0]
    if not base:
        raise Invalid("load.csv: no baseline row (blocks=0)")
    base_tris = num(base[0], "log_tris", p)
    by = {}
    for r in rows:
        s = int(num(r, "blocks", p))
        if s == 0:
            continue
        exp = num(r, "expected_tris", p)
        if exp != s * TH["b2_block_tris"]:
            raise Invalid(f"blocks={s}: expected_tris {exp} != {s * TH['b2_block_tris']}")
        if num(r, "rest_ok", p) != 1:
            raise Invalid(f"blocks={s}: rest_ok != 1 (collision not working)")
        got = num(r, "log_tris", p) - base_tris
        if abs(got - exp) > TH["b2_tri_tol"] * exp:
            raise Invalid(f"blocks={s}: log tris {got:.0f} not within 1 % of {exp:.0f}")
        by.setdefault(s, []).append((num(r, "spawn_s", p) + num(r, "reload_ms", p) / 1000.0,
                                     num(r, "rss_after_mb", p) - num(r, "rss_before_mb", p)))
    for s in (1, 4, 16, 64):
        if len(by.get(s, [])) < 2:
            raise Invalid(f"blocks={s}: fewer than 2 reps")
    fits, m = [], res["metrics"]
    for s in sorted(by):
        load = med([a for a, _ in by[s]])
        ram = med([b for _, b in by[s]])
        m[f"S{s}"] = {"load_s": round(load, 3), "ram_mb": round(ram, 1)}
        if load <= TH["b2_load_s"] and ram <= TH["b2_ram_mb"]:
            fits.append(s)
    mt = {s: s * TH["b2_block_tris"] / 1e6 for s in by}
    lo, hi = min(by), max(by)
    if hi > lo:
        m["s_per_Mtri"] = round((m[f"S{hi}"]["load_s"] - m[f"S{lo}"]["load_s"]) / (mt[hi] - mt[lo]), 4)
        m["MB_per_Mtri"] = round((m[f"S{hi}"]["ram_mb"] - m[f"S{lo}"]["ram_mb"]) / (mt[hi] - mt[lo]), 2)
    budget = max([s for s in fits if all(t in fits for t in by if t <= s)], default=0)
    m["budget_blocks"] = budget
    m["budget_Mtri"] = round(budget * TH["b2_block_tris"] / 1e6, 2)
    if budget >= TH["b2_city_blocks"]:
        res.update(status="PASS", decision=f"WHOLE-CITY (budget {budget} blocks)")
    else:
        res.update(status="FAIL", decision=f"DISTRICT (budget {budget} blocks)")
        res["reasons"].append(f"only {budget} blocks fit <= {TH['b2_load_s']} s and <= {TH['b2_ram_mb']} MB")


def eval_b3(d, res):
    cols = ["tris", "mats", "textured", "rep", "import_ms", "next_frame_ms", "base_frame_ms"]
    p, rows = rows_of(d, "imports.csv", cols)
    cells = {}
    for r in rows:
        k = (int(num(r, "tris", p)), int(num(r, "mats", p)), int(num(r, "textured", p)))
        imp = num(r, "import_ms", p)
        cost = imp + max(0.0, num(r, "next_frame_ms", p) - num(r, "base_frame_ms", p))
        cells.setdefault(k, []).append((imp, cost))
    sizes = [2048, 8192, 32768, 86528]
    for n in sizes:
        for mm in (1, 10, 90):
            for t in (0, 1):
                if len(cells.get((n, mm, t), [])) < TH["b3_min_rows"]:
                    raise Invalid(f"cell tris={n} mats={mm} textured={t}: fewer than {TH['b3_min_rows']} rows")
    m = res["metrics"]
    r = med([a for a, _ in cells[(86528, 1, 0)]]) / med([a for a, _ in cells[(8192, 1, 0)]])
    m["ratio_86k_8k"] = round(r, 3)
    m["linearity"] = "LINEAR" if TH["b3_lin_lo"] <= r <= TH["b3_lin_hi"] else (
        "SUBLINEAR" if r < TH["b3_lin_lo"] else "SUPERLINEAR")
    p95 = {n: pctl([c for _, c in cells[(n, 10, 1)]], 0.95) for n in sizes}
    m["p95_cost_m10_tex"] = {n: round(v, 3) for n, v in p95.items()}
    ok = [n for n in sizes if p95[n] <= TH["b3_cost_ms"]]
    gran = max([n for n in ok if all(s in ok for s in sizes if s <= n)], default=0)
    m["granularity_tris"] = gran
    if gran >= TH["b3_min_tris"]:
        res.update(status="PASS", decision=f"shapes up to {gran} triangles ({m['linearity']})")
    else:
        res.update(status="FAIL", decision=f"shapes must be < 8192 triangles (fits: {gran}; {m['linearity']})")
        res["reasons"].append(f"p95 cost at 8192 tris, 10 textured materials = {p95[8192]:.2f} ms > {TH['b3_cost_ms']}")


def eval_b4(d, res):
    cols = ["px", "m_per_px", "rep", "import_s", "reload_ms", "rss_before_mb", "rss_after_mb", "log_static_s",
            "ok_centre"]
    p, rows = rows_of(d, "terrain.csv", cols)
    by = {}
    for r in rows:
        by.setdefault(int(num(r, "px", p)), []).append(r)
    for px in (1024, 8192):
        if len(by.get(px, [])) < 2:
            raise Invalid(f"terrain.csv: fewer than 2 rows for px={px}")
    if any(num(r, "ok_centre", p) != 1 for r in by[1024]):
        raise Invalid("small block (1024) did not hold the car: setup broken")
    big = by[8192]
    m = res["metrics"]
    imp = med([num(r, "import_s", p) for r in big])
    ram = med([num(r, "rss_after_mb", p) - num(r, "rss_before_mb", p) for r in big])
    m.update(import_s=round(imp, 3), ram_mb=round(ram, 1))
    bad = []
    if imp > TH["b4_import_s"]:
        bad.append(f"import {imp:.2f} s > {TH['b4_import_s']}")
    if ram > TH["b4_ram_mb"]:
        bad.append(f"RAM +{ram:.0f} MB > {TH['b4_ram_mb']}")
    if any(num(r, "ok_centre", p) != 1 for r in big):
        bad.append("big block failed to hold the car at its centre")
    ev = events(d)
    prs = [(f"drive{i}", pair(d, ev, f"drive_small{i}", f"drive_big{i}")) for i in (1, 2)]
    m["drive_d99"] = [round(q["d99"], 3) for _, q in prs]
    bad += stream_rule(prs, TH["b4_d99_ms"])
    if bad:
        res.update(status="FAIL", decision="TRIANGLE-OR-DISTRICT ground")
        res["reasons"].extend(bad)
    else:
        res.update(status="PASS", decision="HEIGHTFIELD ground (also needs B-4x PASS)")


def eval_b4x(d, res):
    cols = ["point_id", "x_m", "y_m", "dist_m", "rep", "surface_m", "getheight_m", "ray_hit_z_m", "ref_z_m",
            "rest_offset_m", "fell"]
    p, rows = rows_of(d, "points.csv", cols)
    by = {}
    for r in rows:
        by.setdefault(r["point_id"].strip(), []).append(r)
    miss = [q for q in B4X_POINTS if q not in by]
    if miss:
        raise Invalid(f"points missing: {miss}")
    if any(num(r, "fell", p) != 1 for r in by["out"]):
        raise Invalid("negative control 'out' did not fall: fall detector broken")
    c = by["c"]
    gh = num(c[0], "getheight_m", p)
    if abs(gh - num(c[0], "surface_m", p)) > TH["b4x_getheight_m"]:
        raise Invalid(f"getHeight at centre {gh} differs from the formula: import wrong")
    ref = med([num(r, "rest_offset_m", p) for r in c])
    bad, worst_ok = [], {}
    for q, rs in by.items():
        if q == "out":
            continue
        for r in rs:
            dist = num(r, "dist_m", p)
            off = num(r, "rest_offset_m", p)
            good = num(r, "fell", p) == 0 and abs(off - ref) <= TH["b4x_rest_m"]
            worst_ok[dist] = worst_ok.get(dist, True) and good
            if not good:
                bad.append(f"{q} rep {r['rep']}: fell={r['fell']} offset {off - ref:+.2f} m at {dist:.0f} m")
    radius = 0.0
    for dist in sorted(worst_ok):
        if not worst_ok[dist]:
            break
        radius = dist
    res["metrics"].update(reference_offset_m=round(ref, 3), usable_radius_m=radius)
    if bad:
        res.update(status="FAIL", decision=f"NOT ONE BLOCK (usable radius {radius:.0f} m)")
        res["reasons"].extend(bad[:8])
    else:
        res.update(status="PASS", decision="ONE BLOCK collides over its full extent")


def eval_b5(d, res):
    cols = ["offset_m", "rep", "park_z_std_mm", "park_creep_mm", "drive_d2z_p99_mm", "cam_d2_p99_mm"]
    p, rows = rows_of(d, "jitter.csv", cols)
    by = {}
    for r in rows:
        by.setdefault(num(r, "offset_m", p), []).append(r)
    offs = [0.0, 2000.0, 5000.0, 10000.0, 16000.0]
    for o in offs:
        if len(by.get(o, [])) < 2:
            raise Invalid(f"offset {o:.0f}: fewer than 2 reps")

    def medcol(o, k):
        v = [num(r, k, p, allow_empty=True) for r in by[o]]
        v = [x for x in v if x is not None]
        return med(v) if v else None

    base = {k: medcol(0.0, k) for k in cols[2:]}
    if base["cam_d2_p99_mm"] is None:
        res["reasons"].append("camera column empty: judged on the other three")
    passes, m = {}, res["metrics"]
    for o in offs:
        v = {k: medcol(o, k) for k in cols[2:]}
        bad = []
        if v["park_creep_mm"] > TH["b5_creep_mm"]:
            bad.append("creep")
        if v["park_z_std_mm"] > base["park_z_std_mm"] + TH["b5_zstd_add_mm"]:
            bad.append("z std")
        if v["drive_d2z_p99_mm"] > TH["b5_mult"] * base["drive_d2z_p99_mm"] + TH["b5_add_mm"]:
            bad.append("drive d2z")
        if base["cam_d2_p99_mm"] is not None and v["cam_d2_p99_mm"] is not None and \
                v["cam_d2_p99_mm"] > TH["b5_mult"] * base["cam_d2_p99_mm"] + TH["b5_add_mm"]:
            bad.append("camera")
        passes[o] = not bad
        if bad:
            res["reasons"].append(f"offset {o:.0f} m fails: {', '.join(bad)}")
    lim = 0.0
    for o in offs:
        if not passes[o]:
            break
        lim = o
    m["largest_clean_offset_m"] = lim
    if all(passes[o] for o in offs if o <= TH["b5_city_m"]):
        res.update(status="PASS", decision=f"static level OK to {lim:.0f} m (all of Baltimore)")
    else:
        res.update(status="FAIL", decision=f"DISTRICT: clean only to {lim:.0f} m")


def eval_b6(d, res):
    cols = ["variant", "angle_deg", "speed_mps", "rep", "contact_speed_mps", "mounted", "peak_vacc_mps2",
            "peak_wheel_force_n", "score"]
    p, rows = rows_of(d, "kerb.csv", cols)
    by = {}
    for r in rows:
        k = (r["variant"].strip(), num(r, "angle_deg", p), num(r, "speed_mps", p))
        by.setdefault(k, {})[int(num(r, "rep", p))] = r
    cells = [(a, v) for a in (15.0, 45.0) for v in (5.0, 10.0)]
    for var in ("H", "R", "F"):
        for a, v in cells:
            if len(by.get((var, a, v), {})) < TH["b6_min_reps"]:
                raise Invalid(f"variant {var} angle {a:.0f} speed {v:.0f}: fewer than {TH['b6_min_reps']} reps")
    good = sum(1 for r in rows if abs(num(r, "contact_speed_mps", p) - num(r, "speed_mps", p)) <= TH["b6_speed_tol"])
    if good < TH["b6_speed_share"] * len(rows):
        raise Invalid(f"only {good}/{len(rows)} runs hit the contact speed within 1 m/s")
    soft, mism, npair = 0, 0, 0
    m = res["metrics"]
    for a, v in cells:
        mv = {var: med([num(r, "peak_vacc_mps2", p) for r in by[(var, a, v)].values()]) for var in "HRF"}
        if mv["R"] < TH["b6_rf_ratio"] * mv["F"]:
            raise Invalid(f"cell {a:.0f}/{v:.0f}: ribbon kerb not distinguishable from flat (setup or sensor)")
        m[f"a{a:.0f}_v{v:.0f}"] = {k: round(x, 2) for k, x in mv.items()}
        if mv["H"] < TH["b6_ratio"] * mv["R"]:
            soft += 1
        for rep, rh in by[("H", a, v)].items():
            rr = by[("R", a, v)].get(rep)
            if rr is None:
                continue
            npair += 1
            mism += num(rh, "mounted", p) != num(rr, "mounted", p)
    share = mism / npair if npair else 0.0
    m.update(soft_cells=soft, mount_mismatch=round(share, 3))
    if soft >= TH["b6_cells_needed"] or share >= TH["b6_mount_mismatch"]:
        res.update(status="FAIL", decision="RIBBONS-NEEDED (kerbs as load-time triangles)")
        res["reasons"].append(f"{soft} of 4 cells feel soft; mount mismatch {share:.0%}")
    else:
        res.update(status="PASS", decision="HEIGHTFIELD-KERBS-OK")


def eval_b7(d, res):
    cols = ["layout", "rep", "objects", "expected_tris", "spawn_s", "reload_ms", "log_static_s", "log_tris",
            "log_memory_mb", "rss_before_mb", "rss_after_mb", "wall_ray_hits"]
    p, rows = rows_of(d, "load.csv", cols)
    by = {}
    for r in rows:
        by.setdefault(r["layout"].strip(), []).append(r)
    if not by.get("empty"):
        raise Invalid("load.csv: no 'empty' row")
    if len(by.get("merged", [])) < 2:
        raise Invalid("load.csv: fewer than 2 'merged' reps")
    base = num(by["empty"][0], "log_tris", p)
    for r in by["merged"]:
        exp = num(r, "expected_tris", p)
        if exp != TH["b7_tris"]:
            raise Invalid(f"merged expected_tris {exp} != {TH['b7_tris']}")
        got = num(r, "log_tris", p) - base
        if abs(got - exp) > TH["b7_tri_tol"] * exp:
            raise Invalid(f"merged rep {r['rep']}: log tris {got:.0f} not within 1 % of {exp:.0f}")
        if num(r, "wall_ray_hits", p) != 3:
            raise Invalid(f"merged rep {r['rep']}: wall_ray_hits != 3 (walls not collidable or wrong winding)")
    mg = by["merged"]
    load = med([num(r, "spawn_s", p) + num(r, "reload_ms", p) / 1000 for r in mg])
    ram = med([num(r, "rss_after_mb", p) - num(r, "rss_before_mb", p) for r in mg])
    m = res["metrics"]
    m.update(load_s=round(load, 3), ram_mb=round(ram, 1))
    if by.get("unmerged_subset") and by.get("merged_subset"):
        um = med([num(r, "spawn_s", p) + num(r, "reload_ms", p) / 1000 for r in by["unmerged_subset"]])
        ms = med([num(r, "spawn_s", p) + num(r, "reload_ms", p) / 1000 for r in by["merged_subset"]])
        m["unmerged_over_merged"] = round(um / ms, 2) if ms > 0 else None
    ev = events(d)
    prs = [(f"drive{i}", pair(d, ev, f"drive_oracle{i}", f"drive_prisms{i}")) for i in (1, 2)]
    m["drive_d99"] = [round(q["d99"], 3) for _, q in prs]
    if max(m["drive_d99"]) > TH["b7_drive_warn_ms"]:
        res["reasons"].append(f"WARN: driving beside prisms adds p99 {max(m['drive_d99']):.2f} ms (information)")
    bad = []
    if load > TH["b7_load_s"]:
        bad.append(f"load {load:.2f} s > {TH['b7_load_s']}")
    if ram > TH["b7_ram_mb"]:
        bad.append(f"RAM +{ram:.0f} MB > {TH['b7_ram_mb']}")
    if bad:
        res.update(status="FAIL", decision="DECIMATE-OR-DISTRICT")
        res["reasons"].extend(bad)
    else:
        res.update(status="PASS", decision="B-TRI: all buildings as load-time prisms")


def eval_b8(d, res):
    cols = ["variant", "angle_deg", "speed_mps", "rep", "contact_speed_mps", "max_ref_x_m", "max_climb_m",
            "tunneled", "damage"]
    p, rows = rows_of(d, "runs.csv", cols)
    by = {}
    for r in rows:
        by.setdefault((r["variant"].strip(), num(r, "angle_deg", p), num(r, "speed_mps", p)), []).append(r)
    cells = [(a, v) for a in (0.0, 30.0) for v in (15.0, 30.0)]
    for var in ("stamp1", "stamp2", "box"):
        for a, v in cells:
            if len(by.get((var, a, v), [])) < TH["b8_min_reps"]:
                raise Invalid(f"{var} angle {a:.0f} speed {v:.0f}: fewer than {TH['b8_min_reps']} reps")
    for a, v in cells:
        if any(num(r, "tunneled", p) != 0 for r in by[("box", a, v)]):
            raise Invalid("the box control tunneled: setup broken")
    m, wall_ok = res["metrics"], {}
    for var, cell in (("stamp1", 1.0), ("stamp2", 2.0)):
        bad = []
        for a, v in cells:
            box = by[("box", a, v)]
            bx = med([num(r, "max_ref_x_m", p) for r in box])
            rs = by[(var, a, v)]
            pen = max(num(r, "max_ref_x_m", p) - bx for r in rs)
            climb = max(num(r, "max_climb_m", p) for r in rs)
            tun = sum(num(r, "tunneled", p) for r in rs)
            if pen > cell:
                bad.append(f"{var} {a:.0f}/{v:.0f}: penetration {pen:.2f} m > {cell} m")
            if climb > TH["b8_climb_m"]:
                bad.append(f"{var} {a:.0f}/{v:.0f}: climbs {climb:.2f} m")
            if tun:
                bad.append(f"{var} {a:.0f}/{v:.0f}: {int(tun)} tunneled")
            bd = med([num(r, "damage", p) for r in box])
            if bd > 0:
                sd = med([num(r, "damage", p) for r in rs])
                if abs(sd / bd - 1) > TH["b8_damage_tol"]:
                    bad.append(f"{var} {a:.0f}/{v:.0f}: damage ratio {sd / bd:.2f}")
            elif var == "stamp1" and (a, v) == cells[0]:
                res["reasons"].append("box damage median is 0: damage rule skipped")
        wall_ok[var] = not bad
        res["reasons"].extend(bad[:4])
    ev = events(d)
    s20 = [(f"20k{i}", pair(d, ev, f"soracle{i}", f"stamp20k{i}")) for i in (1, 2)]
    s5 = [(f"5k{i}", pair(d, ev, f"soracle{i + 2}", f"stamp5k{i}")) for i in (1, 2)]
    b20, b5 = stream_rule(s20, TH["b8_d99_ms"]), stream_rule(s5, TH["b8_d99_ms"])
    m.update(wall_stamp1=wall_ok["stamp1"], wall_stamp2=wall_ok["stamp2"], stream20k=not b20, stream5k=not b5,
             d99_20k=[round(q["d99"], 3) for _, q in s20], d99_5k=[round(q["d99"], 3) for _, q in s5])
    wall = "1 m" if wall_ok["stamp1"] else ("2 m" if wall_ok["stamp2"] else None)
    rate = "20k" if not b20 else ("5k" if not b5 else None)
    if b20:
        res["reasons"].extend(b20)
    if wall and rate:
        res.update(status="PASS", decision=f"B-STAMP usable: walls at {wall} cells, stream {rate} samples/frame")
    else:
        if not rate:
            res["reasons"].extend(b5)
        res.update(status="FAIL", decision=f"B-STAMP rejected (wall: {wall or 'no'}; stream: {rate or 'no'})")


def eval_b9(d, res):
    cols = ["collision_type", "ray_hit", "car_stops", "n_objects", "reload_ms", "log_tris", "log_memory_mb"]
    p, rows = rows_of(d, "types.csv", cols)
    by = {r["collision_type"].strip(): r for r in rows}
    mesh = by.get("Collision Mesh") or by.get("Visible Mesh")
    if mesh is None:
        raise Invalid("no 'Collision Mesh' or 'Visible Mesh' row")
    if num(mesh, "ray_hit", p) != 1 or num(mesh, "car_stops", p) != 1:
        raise Invalid(f"mesh row {mesh['collision_type']} does not collide: detectors or setup broken")
    if "None" not in by or num(by["None"], "ray_hit", p) != 0:
        raise Invalid("row 'None' missing or collidable: ray detector broken")
    ref = num(mesh, "reload_ms", p)
    cand = [t for t, r in by.items() if num(r, "ray_hit", p) == 1 and num(r, "car_stops", p) == 1
            and num(r, "reload_ms", p) < TH["b9_box_ratio"] * ref]
    res["metrics"].update(types=sorted(by), mesh_reload_ms=ref, box_candidates=cand)
    res.update(status="INFO", decision=("BOX-CANDIDATE: " + ", ".join(cand)) if cand else "no cheaper primitive")


def eval_c1(d, res):
    cols = ["n_nodes", "rep", "steps", "loop_us_mean", "loop_us_p99", "phys_dt_s", "rtf"]
    p, rows = rows_of(d, "steps.csv", cols)
    by = {}
    for r in rows:
        dt = num(r, "phys_dt_s", p)
        if num(r, "steps", p) < TH["c1_steps_share"] * 60.0 / dt:
            raise Invalid(f"N={r['n_nodes']} rep {r['rep']}: too few physics steps for 60 s")
        by.setdefault(int(num(r, "n_nodes", p)), []).append(r)
    for n in (0, 50, 150, 600):
        if len(by.get(n, [])) < TH["c1_min_reps"]:
            raise Invalid(f"N={n}: fewer than {TH['c1_min_reps']} reps")
    rtf0 = med([num(r, "rtf", p) for r in by[0]])
    if rtf0 < TH["c1_rtf"]:
        raise Invalid(f"real-time factor {rtf0:.3f} at N=0 < {TH['c1_rtf']}: machine too loaded")
    mu = {n: med([num(r, "loop_us_mean", p) for r in by[n]]) for n in (0, 50, 150, 600)}
    m = res["metrics"]
    m.update(loop_us={n: round(v, 2) for n, v in mu.items()}, phys_dt_s=num(by[0][0], "phys_dt_s", p))
    m["c_full"] = "CLOSED" if mu[150] > TH["c1_full_us"] else "not closed by C-1"
    rp = d / "response.csv"
    if rp.is_file():
        rr = read_csv(rp, ["step_offset", "vz_mps"])
        vz = {int(num(r, "step_offset", rp)): num(r, "vz_mps", rp) for r in rr}
        lag = next((k for k in sorted(vz) if k >= 0 and -1 in vz and abs(vz[k] - vz[-1]) > 0.02), None)
        m["response_lag_steps"] = lag
    if mu[600] <= TH["c1_walls_us"]:
        res.update(status="PASS", decision=f"C-walls alive ({mu[600]:.0f} us at N=600); C-full {m['c_full']}")
    else:
        res.update(status="FAIL", decision=f"C-walls dead ({mu[600]:.0f} us at N=600 > {TH['c1_walls_us']}); "
                                           f"C-full {m['c_full']}")


EVAL = {"b1": eval_b1, "b2": eval_b2, "b3": eval_b3, "b4": eval_b4, "b4x": eval_b4x, "b5": eval_b5,
        "b6": eval_b6, "b7": eval_b7, "b8": eval_b8, "b9": eval_b9, "c1": eval_c1}


def evaluate(root: Path, probe: str):
    res = {"probe": probe, "status": "", "decision": "", "reasons": [], "metrics": {}}
    d = root / probe
    if not d.is_dir():
        res.update(status="MISSING", decision="no folder")
        return res
    try:
        check_env(d, res)
        check_controls(d, res)
        EVAL[probe](d, res)
    except Invalid as e:
        res.update(status="INVALID", decision="no verdict")
        res["reasons"].insert(0, str(e))
    if not (d / "NOTE.md").is_file():
        res["reasons"].append("NOTE.md missing")
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("root", nargs="?", default=os.path.expanduser("~/bnge-tests/o3e-probes"))
    ap.add_argument("--probe", default=",".join(PROBES))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true", help="exit 1 if any probe is FAIL or INVALID")
    a = ap.parse_args(argv)
    root = Path(a.root)
    want = [p.strip() for p in a.probe.split(",") if p.strip()]
    unknown = [p for p in want if p not in EVAL]
    if unknown:
        ap.error(f"unknown probe(s) {unknown}; known {PROBES}")
    out = [evaluate(root, p) for p in want]
    if a.json:
        print(json.dumps(out, indent=1, default=str))
    else:
        for r in out:
            print(f"{r['probe']:<4} {r['status']:<8} {r['decision']}")
            for why in r["reasons"]:
                print(f"       - {why}")
        st = {r["probe"]: r["status"] for r in out}
        if "b4" in st and "b4x" in st:
            city = st["b4"] == "PASS" and st["b4x"] == "PASS"
            print(f"city ground as ONE heightfield block: {'yes' if city else 'not shown'} (B-4 and B-4x)")
    if a.strict and any(r["status"] in ("FAIL", "INVALID") for r in out):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
