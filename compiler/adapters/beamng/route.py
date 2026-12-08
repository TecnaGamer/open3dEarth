"""Demo route: resolved from road-centreline features of a release by source IDs only (design: DESIGN.md section 3).

The repository holds a route FILE of NWB wegvak IDs and camera stations as arc-length fractions; coordinates are
resolved from the release at build time and written only into the package (never committed).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from . import spec as SP

JOIN_TOL_M = 1.0                 # consecutive segments must meet within this (else the route file is wrong)
LANE_RAMP_M = 8.0                # half-window of the lane-offset ramp at a one-way/two-way change
EYE_HEIGHT_M = 1.2               # driver eye above the collision surface (ESTIMATE for a passenger car)


class RouteError(ValueError):
    pass


def _attrs(f):
    return {k: v for k, v in f["attributes"]}


def centerlines(features, frame):
    """{nwb_id: dict(feature_id, name, beg, end, dir, bst, deck_permille, xyz (n,3) ENU)} for road_centerline
    features (line features: no triangles)."""
    out = {}
    for f in features:
        if f["class"] != "road_centerline" or len(f["triangles"]):
            continue
        keys = [k for s, k in f["external_keys"] if s == "nl.nwb.wegvakken"]
        if not keys:
            continue
        a = _attrs(f)
        xyz = frame.ecef_q_to_local(np.asarray(f["positions_q"], np.int64).reshape(-1, 3))
        kid = keys[0] if a.get("part", 0) == 0 else f"{keys[0]}#{a.get('part')}"
        out[kid] = {"feature_id": f["feature_id"], "name": a.get("src_stt_naam", ""), "beg": a.get("src_jte_id_beg"),
                    "end": a.get("src_jte_id_end"), "dir": a.get("src_rijrichtng", ""),
                    "bst": a.get("src_bst_code", ""), "deck_permille": a.get("over_deck_permille", 0), "xyz": xyz}
    return out


def resolve(spec: dict, cl: dict) -> dict:
    """Join the route's segments end to end. spec: {"segments": [nwb ids in driving order], "lane_offset_m",
    "cameras": [fractions]}. Returns {"centre" (n,3), "lane" (n,3) right-lane path, "s" (n,), "segments": [...]}."""
    missing = [sid for sid in spec["segments"] if sid not in cl]
    if missing:
        raise RouteError(f"route segments not in release: {missing}")
    pts, used, offs = [], [], []
    for i, sid in enumerate(spec["segments"]):
        if sid not in cl:
            raise RouteError(f"route segment {sid} not in release")
        p = cl[sid]["xyz"]
        if pts:
            end = pts[-1][-1]
            d0, d1 = np.hypot(*(p[0, :2] - end[:2])), np.hypot(*(p[-1, :2] - end[:2]))
            if min(d0, d1) > JOIN_TOL_M:
                raise RouteError(f"segment {sid} does not join the previous one ({min(d0, d1):.2f} m)")
            if d1 < d0:
                p = p[::-1]
            p = p[1:]
        elif len(spec["segments"]) > 1:
            q = cl[spec["segments"][1]]["xyz"]
            if min(np.hypot(*(p[0, :2] - q[0, :2])), np.hypot(*(p[0, :2] - q[-1, :2]))) < \
                    min(np.hypot(*(p[-1, :2] - q[0, :2])), np.hypot(*(p[-1, :2] - q[-1, :2]))):
                p = p[::-1]
        if spec.get("reverse_first") and not pts:
            p = p[::-1]
        pts.append(p)
        # two-way carriageway (NWB rijrichting B): drive the right lane; one-way (H/T): drive the centre line
        offs.append(np.full(len(p), float(spec["lane_offset_m"]) if cl[sid]["dir"] == "B" else 0.0))
        used.append({"nwb": sid, "name": cl[sid]["name"], "dir": cl[sid]["dir"], "bst": cl[sid]["bst"]})
    c = np.concatenate(pts)
    off = np.concatenate(offs)
    keep = np.concatenate([[True], np.hypot(*np.diff(c[:, :2], axis=0).T) > 1e-6])
    c, off = c[keep], off[keep]
    sc = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(c[:, :2], axis=0).T))])
    # densify to <= 1 m so the offset ramps (+-LANE_RAMP_M moving average) stay smooth through segment changes
    n = max(2, int(np.ceil(sc[-1] / 1.0)) + 1)
    ss = np.unique(np.concatenate([sc, np.linspace(0.0, sc[-1], n)]))
    c = np.stack([np.interp(ss, sc, c[:, k]) for k in range(3)], axis=1)
    off = np.interp(ss, sc, off)
    sm = np.array([off[(ss >= x - LANE_RAMP_M) & (ss <= x + LANE_RAMP_M)].mean() for x in ss])
    lane = offset_right(c, sm)
    s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(lane[:, :2], axis=0).T))])
    return {"centre": c, "lane": lane, "s": s, "segments": used}


def offset_right(c, off):
    """Offset a polyline to the right (of travel) by off metres (scalar or per vertex) in XY (per-vertex averaged
    direction, no miter)."""
    off = np.broadcast_to(np.asarray(off, np.float64), (len(c),))
    if not np.any(off) or len(c) < 2:
        return c.copy()
    d = np.diff(c[:, :2], axis=0)
    d = d / np.maximum(np.linalg.norm(d, axis=1)[:, None], 1e-12)
    t = np.vstack([d[:1], d[:-1] + d[1:], d[-1:]])
    t = t / np.maximum(np.linalg.norm(t, axis=1)[:, None], 1e-12)
    right = np.stack([t[:, 1], -t[:, 0]], axis=1)
    out = c.copy()
    out[:, :2] += right * off[:, None]
    return out


def resample(path, s, step):
    """Points every `step` metres of XY arc length along path (n,3) with cumulative arc s -> (m,3), (m,)."""
    n = max(2, int(math.floor(s[-1] / step)) + 1)
    ss = np.linspace(0.0, s[-1], n)
    out = np.stack([np.interp(ss, s, path[:, k]) for k in range(3)], axis=1)
    return out, ss


def heading_at(path, s, si, span=3.0):
    """Unit XY direction of travel at arc length si (chord over +-span m)."""
    a = np.array([np.interp(max(si - span, 0.0), s, path[:, k]) for k in range(2)])
    b = np.array([np.interp(min(si + span, s[-1]), s, path[:, k]) for k in range(2)])
    d = b - a
    n = float(np.hypot(*d))
    if n < 1e-9:
        raise RouteError("degenerate route heading")
    return d / n


def load_spec(path) -> dict:
    spec = SP.parse(SP.read_bytes(path), Path(path).name)
    for k in ("level_route_id", "segments", "lane_offset_m", "cameras"):
        if k not in spec:
            raise RouteError(f"route file lacks {k}")
    if len(spec["cameras"]) != 10 or not all(0.0 <= float(x) <= 1.0 for x in spec["cameras"]):
        raise RouteError("route file must give exactly 10 camera fractions in [0, 1]")
    return spec


def search(cl: dict, min_len=400.0, max_len=800.0, bst=("RB",), max_deck=0, must_names=(), score=None):
    """All simple paths over centreline segments (junction graph from NWB junction IDs) within [min_len, max_len]
    metres; returns [(score, length, [ids])] best first. Tool for choosing the route file (not used at build)."""
    adj = {}
    lens = {}
    for k, v in cl.items():
        if v["bst"] not in bst or v["deck_permille"] > max_deck:
            continue
        lens[k] = float(np.hypot(*np.diff(v["xyz"][:, :2], axis=0).T).sum())
        for a, b in ((v["beg"], v["end"]), (v["end"], v["beg"])):
            adj.setdefault(a, []).append((k, b))
    out = []

    def dfs(node, path, seen_nodes, length):
        if min_len <= length <= max_len and (not must_names or all(any(cl[p]["name"] == n for p in path)
                                                                 for n in must_names)):
            out.append(((score(path) if score else 0.0), length, list(path)))
        if length >= max_len:
            return
        for k, nxt in adj.get(node, []):
            if k in path or nxt in seen_nodes:
                continue
            path.append(k)
            seen_nodes.add(nxt)
            dfs(nxt, path, seen_nodes, length + lens[k])
            seen_nodes.discard(nxt)
            path.pop()

    for start in sorted(adj):
        dfs(start, [], {start}, 0.0)
    out.sort(key=lambda r: (-r[0], r[1], r[2]))
    return out
