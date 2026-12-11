"""Shared loaders for the ACC-1b measurement scripts (read-only; no compiler edit). Run with python -I -B."""
import os
import json, sys
from pathlib import Path
ROOT = Path(os.path.expanduser("~/Documents/open3dearth"))
DATA = Path(os.path.expanduser("~/open3dearth-data"))
for p in (str(ROOT), str(ROOT / "compiler" / "adapters"), str(ROOT / "tools" / "eval")):
    if p not in sys.path:
        sys.path.insert(0, p)
import numpy as np
import scorecard as S

REL = DATA / "out/ground16/compile/releases/88c56ad732c99d16fadd500e36601c9681cfa1363e0708349d91499450df3525"
BUILD = DATA / "out/ground16/build"
SHAPES = DATA / "derived/ground16_2026-12-11/ids/building_shapes.json"
FRAME = DATA / "derived/lidar1_2026-12-08/work/frame.npz"
PRIV = DATA / "build/tmp/acc1/privzone.json"      # PRIVATE zone (data root only)
WORK = DATA / "build/tmp/acc1"


def private_zone():
    z = json.load(open(PRIV))
    return np.array(z["centres_level_xy"], float), 45.0   # list8.py uses 40 m; 45 m here


def in_private(x, y):
    c, r = private_zone()
    x, y = np.asarray(x, float), np.asarray(y, float)
    m = np.zeros(np.shape(x), bool)
    for cx, cy in c:
        m |= np.hypot(x - cx, y - cy) <= r
    return m


def load_release():
    return S.ReleaseView(REL)


def expected_tris(rv):
    rep = json.load(open(BUILD / "build_report.json"))
    rep["released_trees"] = {"mode": "none"}
    etri, ecls, efid, corrected, notes = S.expected_collision(rv, rep, SHAPES)
    return etri, ecls, efid, corrected
