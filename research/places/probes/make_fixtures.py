#!/usr/bin/env python3
"""PROBE-1: write the synthetic result fixtures for read_results.py (stdlib only, deterministic).

    python3 -I research/places/probes/make_fixtures.py [OUT] [--all]   (default OUT: fixtures/ next to this file)

Roots written (each is a stand-in for ~/bnge-tests/o3e-probes); pass/ and fail/ always, the b1_* and other
special roots only with --all (the unit test writes those to a temporary folder):
  pass/          every probe present and passing (b9: INFO)
  fail/          every probe present, each with ONE deliberate failure that the reader must flag (b9: INVALID)
  b1_rebuild/    B-1 frame times fine but one rebuild log line in test2          -> FAIL (H2)
  b1_paced/      B-1 main rate too slow, paced variant fine                      -> PASS (H1-PACED)
  b1_noisy/      B-1 oracle p99 spread 3 ms                                      -> INVALID
  b1_blind/      B-1 rebuild control shows no log line                           -> INVALID
  b1_fewops/     B-1 test1 window has 450 creates                                -> INVALID
  ctrl_nohitch/  B-1 passing data but the 131k DAE control peaks at 40 ms        -> INVALID
  env_missing/   B-1 passing data but env.json lacks "gpu"                       -> INVALID
All numbers are invented. They exercise the reader; they say nothing about the game.
"""
from __future__ import annotations

import csv
import json
import math
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENV = {"probe": "", "date_utc": "2026-12-15T00:00:00Z", "game_version": "fixture", "os": "fixture",
       "cpu": "fixture", "gpu": "fixture", "gpu_driver": "fixture", "renderer": "Vulkan", "ram_gb": 32,
       "resolution": "1920x1080", "vsync": "off", "fps_limit": "off", "graphics_preset": "fixture",
       "bne_commit": "fixture", "level": "smallgrid", "vehicle": "etk800", "load1_start": 1.0,
       "tester": "fixture"}
FRAME_COLS = ["frame", "t_s", "wall_ms", "in_window", "op", "op_ms"]
EVENT_COLS = ["run", "rebuild_log_lines", "static_collision_lines", "lua_reload_calls", "rss_start_mb",
              "rss_end_mb"]


class Lcg:
    def __init__(self, seed):
        self.x = seed % 2 ** 32

    def u(self):
        self.x = (1664525 * self.x + 1013904223) % 2 ** 32
        return self.x / 2 ** 32


def write_csv(path: Path, cols, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(cols)
        for r in rows:
            w.writerow([f"{v:.3f}" if isinstance(v, float) else v for v in r])


def frames(path: Path, seed, n_win, base=8.0, jit=0.6, warm=10, tail=5, op=None):
    """op(k) -> (op name, op_ms, extra wall ms) for window frame k, or None."""
    g, rows, t = Lcg(seed), [], 0.0
    for f in range(warm + n_win + tail):
        k = f - warm
        wall = base + jit * (g.u() - 0.5) * 2
        name, op_ms, win = "", "", 0
        if 0 <= k < n_win:
            win = 1
            if op:
                o = op(k)
                if o:
                    name, op_ms, extra = o
                    wall += extra
        t += wall / 1000
        rows.append([f, t, wall, win, name, op_ms])
    write_csv(path, FRAME_COLS, rows)


def common(d: Path, probe, ev, dae_ms=420.0, drop_env=None):
    d.mkdir(parents=True, exist_ok=True)
    env = dict(ENV, probe=probe)
    if drop_env:
        env.pop(drop_env)
    (d / "env.json").write_text(json.dumps(env, indent=1) + "\n", encoding="utf-8")
    (d / "NOTE.md").write_text(f"# {probe} result note\n- Synthetic fixture (PROBE-1); not a game result.\n",
                               encoding="utf-8")
    frames(d / "ctrl_dae.csv", 11, 40, op=lambda k: ("control", dae_ms - 9, dae_ms - 8) if k == 20 else None)
    frames(d / "ctrl_busy.csv", 12, 40, op=lambda k: ("busy", 60.0, 53.0) if k == 20 else None)
    ev += [["ctrl_dae", 0, 0, 0, 3000.0, 3010.0], ["ctrl_busy", 0, 0, 0, 3010.0, 3010.0]]


def ev_write(d, ev):
    write_csv(d / "events.csv", EVENT_COLS, ev)


# ---------------------------------------------------------------- per probe

def b1(d, mode="pass"):
    ev = []
    common(d, "b1", ev, dae_ms=40.0 if mode == "ctrl_nohitch" else 420.0,
           drop_env="gpu" if mode == "env_missing" else None)
    frames(d / "ctrl_rebuild.csv", 13, 40, op=lambda k: ("reload", 150.0, 152.0) if k == 20 else None)
    ev.append(["ctrl_rebuild", 0 if mode == "blind" else 1, 0 if mode == "blind" else 1, 1, 3000.0, 3002.0])
    slow = mode in ("fail", "paced")
    add = 5.0 if slow else 0.4

    def ops(k):
        return ("create", add, add) if k % 2 else ("delete", 0.1, 0.1)

    for i in (1, 2, 3):
        base = 11.0 if (mode == "noisy" and i == 3) else 8.0
        frames(d / f"oracle{i}.csv", 100 + i, 1000, base=base)
        n = 900 if (mode == "fewops" and i == 1) else 1000
        frames(d / f"test{i}.csv", 200 + i, n, op=ops)
        reb = 1 if (mode == "rebuild" and i == 2) else 0
        ev += [[f"oracle{i}", 0, 0, 0, 3000.0, 3000.0], [f"test{i}", reb, 0, "", 3000.0, 3005.0]]
    if mode == "paced":
        frames(d / "poracle1.csv", 301, 1000)
        frames(d / "paced1.csv", 302, 1000, op=lambda k: ("create", 0.5, 0.5) if k % 2 else ("delete", 0.1, 0.1))
        ev += [["poracle1", 0, 0, 0, 3000.0, 3000.0], ["paced1", 0, 0, 0, 3000.0, 3001.0]]
    ev_write(d, ev)


def b2(d, mode="pass"):
    ev = []
    common(d, "b2", ev)
    ev_write(d, ev)
    mb_per = 120.0 if mode == "fail" else 38.0
    rows = [[0, 1, 0, 0.01, 1.0, 0.001, 1200, 2.0, 3000.0, 3001.0, ""]]
    g = Lcg(21)
    for s in (1, 4, 16, 64):
        for rep in (1, 2, 3):
            mt = s * 1.0368
            load = 0.3 + 0.12 * mt + 0.05 * g.u()
            rows.append([s, rep, s * 1036800, load * 0.4, load * 600.0, load * 0.5, 1200 + s * 1036800,
                         mt * 22.0, 3000.0, 3000.0 + 50 + mb_per * mt, 1])
    write_csv(d / "load.csv", ["blocks", "rep", "expected_tris", "spawn_s", "reload_ms", "log_static_s",
                               "log_tris", "log_memory_mb", "rss_before_mb", "rss_after_mb", "rest_ok"], rows)


def b3(d, mode="pass"):
    ev = []
    common(d, "b3", ev)
    ev_write(d, ev)
    per_k = 0.40 if mode == "fail" else 0.18
    g, rows = Lcg(31), []
    for n in (2048, 8192, 32768, 86528):
        for m in (1, 10, 90):
            for t in (0, 1):
                for rep in range(10):
                    imp = 0.2 + per_k * n / 1000 + 0.005 * m + 0.6 * t + 0.2 * (g.u() - 0.5)
                    rows.append([n, m, t, rep, imp, 8.0 + 0.2 + 0.1 * g.u(), 8.0])
    write_csv(d / "imports.csv", ["tris", "mats", "textured", "rep", "import_ms", "next_frame_ms",
                                  "base_frame_ms"], rows)


def b4(d, mode="pass"):
    ev = []
    common(d, "b4", ev)
    ram = 1400.0 if mode == "fail" else 600.0
    rows = [[1024, 2, r, 0.05, 1.6, 3000.0, 3020.0, 0.002, 1] for r in (1, 2)]
    rows += [[8192, 2, r, 3.4 + 0.1 * r, 30.0, 3000.0, 3000.0 + ram, 0.03, 1] for r in (1, 2, 3)]
    write_csv(d / "terrain.csv", ["px", "m_per_px", "rep", "import_s", "reload_ms", "rss_before_mb",
                                  "rss_after_mb", "log_static_s", "ok_centre"], rows)
    for i in (1, 2):
        frames(d / f"drive_small{i}.csv", 400 + i, 300)
        frames(d / f"drive_big{i}.csv", 410 + i, 300, base=8.3)
        ev += [[f"drive_small{i}", 0, 0, 0, 3000.0, 3000.0], [f"drive_big{i}", 0, 0, 0, 3600.0, 3600.0]]
    ev_write(d, ev)


B4X = [("c", 8192, 8192)]
for _dn, (_dx, _dy) in {"e": (1, 0), "n": (0, 1), "w": (-1, 0), "s": (0, -1)}.items():
    for _km in (1, 4, 8):
        B4X.append((f"{_dn}{_km}", 8192 + _dx * 1000 * _km, 8192 + _dy * 1000 * _km))
B4X += [("sw", 150, 150), ("se", 16230, 150), ("nw", 150, 16230), ("ne", 16230, 16230), ("out", -50, 8192)]


def b4x(d, mode="pass"):
    ev = []
    common(d, "b4x", ev)
    ev_write(d, ev)
    rows = []
    for pid, x, y in B4X:
        dist = math.hypot(x - 8192, y - 8192)
        surf = 0.0 if pid == "out" else 50 + 10 * math.sin(2 * math.pi * x / 1000) * math.sin(2 * math.pi * y / 1000)
        for rep in (1, 2):
            fell = 1 if pid == "out" or (mode == "fail" and dist >= 4000) else 0
            off = 0.55 + 0.01 * rep
            ref = surf + off if not fell else surf - 30.0
            rows.append([pid, x, y, round(dist, 1), rep, round(surf, 4), round(surf, 4),
                         "" if fell else round(surf, 4), round(ref, 4), round(ref - surf, 4), fell])
    write_csv(d / "points.csv", ["point_id", "x_m", "y_m", "dist_m", "rep", "surface_m", "getheight_m",
                                 "ray_hit_z_m", "ref_z_m", "rest_offset_m", "fell"], rows)


def b5(d, mode="pass"):
    ev = []
    common(d, "b5", ev)
    ev_write(d, ev)
    rows = []
    for off in (0, 2000, 5000, 10000, 16000):
        for rep in (1, 2, 3):
            creep = 9.0 if (mode == "fail" and off >= 10000) else 0.4
            rows.append([off, rep, 0.3 + 0.02 * rep, creep, 1.2 + 0.05 * rep, 0.8 + 0.05 * rep])
    write_csv(d / "jitter.csv", ["offset_m", "rep", "park_z_std_mm", "park_creep_mm", "drive_d2z_p99_mm",
                                 "cam_d2_p99_mm"], rows)


def b6(d, mode="pass"):
    ev = []
    common(d, "b6", ev)
    ev_write(d, ev)
    h_share = 0.3 if mode == "fail" else 0.8
    rows, g = [], Lcg(61)
    for var, acc in (("H", 20.0 * h_share), ("R", 20.0), ("F", 2.0)):
        for a in (15, 45):
            for v in (5, 10):
                for rep in range(1, 6):
                    mounted = 1 if var != "F" and a == 45 else 0
                    rows.append([var, a, v, rep, v + 0.3 * (g.u() - 0.5), mounted, acc * v / 5 + g.u(), "", ""])
    write_csv(d / "kerb.csv", ["variant", "angle_deg", "speed_mps", "rep", "contact_speed_mps", "mounted",
                               "peak_vacc_mps2", "peak_wheel_force_n", "score"], rows)


def b7(d, mode="pass"):
    ev = []
    common(d, "b7", ev)
    ram = 2100.0 if mode == "fail" else 900.0
    rows = [["empty", 1, 0, 0, 0.0, 1.0, 0.001, 1200, 2.0, 3000.0, 3001.0, ""]]
    for rep in (1, 2, 3):
        rows.append(["merged", rep, 256, 6000000, 1.5, 2600.0 + 10 * rep, 2.4, 6001200, 260.0, 3000.0,
                     3000.0 + ram, 3])
        rows.append(["merged_subset", rep, 4, 94536, 0.05, 40.0, 0.04, 95736, 5.0, 3000.0, 3015.0, 3])
        rows.append(["unmerged_subset", rep, 3939, 94536, 2.5, 300.0, 0.3, 95736, 9.0, 3000.0, 3080.0, 3])
    write_csv(d / "load.csv", ["layout", "rep", "objects", "expected_tris", "spawn_s", "reload_ms", "log_static_s",
                               "log_tris", "log_memory_mb", "rss_before_mb", "rss_after_mb", "wall_ray_hits"], rows)
    for i in (1, 2):
        frames(d / f"drive_oracle{i}.csv", 700 + i, 300)
        frames(d / f"drive_prisms{i}.csv", 710 + i, 300, base=8.5)
        ev += [[f"drive_oracle{i}", 0, 0, 0, 3000.0, 3000.0], [f"drive_prisms{i}", 0, 0, 0, 3900.0, 3900.0]]
    ev_write(d, ev)


def b8(d, mode="pass"):
    ev = []
    common(d, "b8", ev)
    rows, g = [], Lcg(81)
    for var, x, climb in (("stamp1", 498.5, 0.3), ("stamp2", 499.0, 0.4), ("box", 498.0, 0.1)):
        if mode == "fail" and var != "box":
            climb = 2.5
        for a in (0, 30):
            for v in (15, 30):
                for rep in range(1, 11):
                    rows.append([var, a, v, rep, v + 0.2 * (g.u() - 0.5), x + 0.1 * g.u(), climb, 0,
                                 1000.0 * v / 15 * (1 + 0.1 * (g.u() - 0.5))])
    write_csv(d / "runs.csv", ["variant", "angle_deg", "speed_mps", "rep", "contact_speed_mps", "max_ref_x_m",
                               "max_climb_m", "tunneled", "damage"], rows)
    stamp = lambda add: (lambda k: ("stamp", add, add))  # noqa: E731
    for i in (1, 2, 3, 4):
        frames(d / f"soracle{i}.csv", 800 + i, 300)
        ev.append([f"soracle{i}", 0, 0, 0, 3000.0, 3000.0])
    for i in (1, 2):
        frames(d / f"stamp20k{i}.csv", 810 + i, 300, op=stamp(4.0))
        frames(d / f"stamp5k{i}.csv", 820 + i, 300, op=stamp(1.0))
        ev += [[f"stamp20k{i}", 0, 0, 0, 3000.0, 3000.0], [f"stamp5k{i}", 0, 0, 0, 3000.0, 3000.0]]
    ev_write(d, ev)


def b9(d, mode="pass"):
    ev = []
    common(d, "b9", ev)
    ev_write(d, ev)
    mesh_hit = 0 if mode == "fail" else 1
    rows = [["Collision Mesh", mesh_hit, mesh_hit, 10000, 900.0, 121200, 40.0],
            ["Visible Mesh", 1, 1, 10000, 950.0, 121200, 41.0],
            ["None", 0, 0, 10000, 20.0, 1200, 2.0],
            ["Bounding Box", 1, 1, 10000, 200.0, 1200, 6.0]]
    write_csv(d / "types.csv", ["collision_type", "ray_hit", "car_stops", "n_objects", "reload_ms", "log_tris",
                                "log_memory_mb"], rows)


def c1(d, mode="pass"):
    ev = []
    common(d, "c1", ev)
    ev_write(d, ev)
    us = {0: 1.0, 50: 12.0, 150: 35.0, 600: 140.0}
    if mode == "fail":
        us = {0: 1.0, 50: 40.0, 150: 110.0, 600: 420.0}
    rows = []
    for rep in (1, 2, 3):
        for n in (0, 50, 150, 600):
            rows.append([n, rep, 120000, us[n] * (1 + 0.01 * rep), us[n] * 1.6, 0.0005, 0.999])
    write_csv(d / "steps.csv", ["n_nodes", "rep", "steps", "loop_us_mean", "loop_us_p99", "phys_dt_s", "rtf"], rows)
    write_csv(d / "response.csv", ["step_offset", "vz_mps"],
              [[k, 0.0 if k < 1 else 0.31] for k in range(-2, 6)])


ALL = {"b1": b1, "b2": b2, "b3": b3, "b4": b4, "b4x": b4x, "b5": b5, "b6": b6, "b7": b7, "b8": b8, "b9": b9,
       "c1": c1}
B1_SPECIAL = {"b1_rebuild": "rebuild", "b1_paced": "paced", "b1_noisy": "noisy", "b1_blind": "blind",
              "b1_fewops": "fewops", "ctrl_nohitch": "ctrl_nohitch", "env_missing": "env_missing"}


def build(out: Path, specials=False):
    known = {"pass", "fail", *B1_SPECIAL}
    if out.exists():
        extra = [p.name for p in out.iterdir() if p.name not in known]
        if extra:
            raise SystemExit(f"refusing to clear {out}: it holds {extra} (not fixture roots)")
        shutil.rmtree(out)
    for mode in ("pass", "fail"):
        for name, fn in ALL.items():
            fn(out / mode / name, mode)
    if specials:
        for root, mode in B1_SPECIAL.items():
            b1(out / root / "b1", mode)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--all"]
    build(Path(args[0]) if args else HERE / "fixtures", specials="--all" in sys.argv[1:])
