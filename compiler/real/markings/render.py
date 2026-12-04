"""MARK-1 inspection renders (PIL only, no wireframe): delivered support/context triangles flat-shaded + marking
ribbons from markings.json, top-down orthographic and low perspective views. Read-only on the release and product.

  <venv>/python -I -B -m compiler.real.markings.render --release <build> --markings <markings.json> --out <dir>
      [--context 40] [--views top,low_a,low_b]"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from ... import product_formats as PF
from ...coordinates import LocalFrame
from . import product as PR
from .proto import find_release

COL = {"road": (78, 78, 84), "deck_surface": (95, 95, 100), "tunnel_road": (70, 70, 74), "terrain": (120, 132, 96),
       "building": (186, 176, 162), "bridge_structure": (150, 148, 142), "water": (70, 110, 160)}
PAINT = {"white": (240, 240, 236), "yellow": (238, 196, 30)}


def _ribbons(doc):
    """Marking footprints as 3D quads (left/right offsets of each draped segment) + colour."""
    out = []
    for m in doc["markings"]:
        w = m["width_mm"] / 2000.0
        col = PAINT.get(m["colour_class"], (255, 0, 255))
        for p in m["pieces"]:
            for r in PR.runs_enu(doc, p):
                if len(r) < 2:
                    continue
                if p.get("closed"):
                    out.append((r, col, True))
                    continue
                d = np.diff(r[:, :2], axis=0)
                n = np.c_[-d[:, 1], d[:, 0]] / np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-9)[:, None]
                for k in range(len(d)):
                    a, b = r[k], r[k + 1]
                    o = np.r_[n[k] * w, 0.0]
                    out.append((np.array([a + o, b + o, b - o, a - o]) + [0, 0, 0.003], col, False))
    return out


def render(rel, doc, out, context_m=40.0, views=("top", "low_a", "low_b"), size=(1400, 900)):
    name, dec = PF.find_features(rel)
    frame = LocalFrame.from_record(dec["frame_record"])
    pts = np.concatenate([np.concatenate(PR.runs_enu(doc, p)) for m in doc["markings"] for p in m["pieces"]
                          if p["runs_q"]])
    lo, hi = pts[:, :2].min(0) - context_m, pts[:, :2].max(0) + context_m
    tris, cols = [], []
    for f in dec["features"]:
        c = COL.get(f["class"])
        if c is None:
            continue
        V = frame.ecef_q_to_local(np.asarray(f["positions_q"], np.int64).reshape(-1, 3))
        if not len(V) or (V[:, 0].max() < lo[0] or V[:, 0].min() > hi[0] or V[:, 1].max() < lo[1] or V[:, 1].min() > hi[1]):
            continue
        T = np.asarray(f["triangles"], np.int64).reshape(-1, 3)
        P = V[T]
        keep = ((P[:, :, 0].max(1) >= lo[0]) & (P[:, :, 0].min(1) <= hi[0]) & (P[:, :, 1].max(1) >= lo[1])
                & (P[:, :, 1].min(1) <= hi[1]))
        tris.append(P[keep]); cols += [c] * int(keep.sum())
    P = np.concatenate(tris)
    C = np.array(cols, float)
    nrm = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1), 1e-12)[:, None]
    light = np.array([0.35, 0.45, 0.82]); light /= np.linalg.norm(light)
    shade = 0.55 + 0.45 * np.abs(nrm @ light)
    rib = _ribbons(doc)
    cen = np.r_[0.5 * (lo + hi), np.median(pts[:, 2])]
    # the longest marking's draped polyline drives the close views
    best = max((np.concatenate(PR.runs_enu(doc, p)) for m in doc["markings"] for p in m["pieces"] if p["runs_q"]
                and m["geometry_kind"] == "line"), key=len)
    line = np.concatenate([np.concatenate(PR.runs_enu(doc, p)) for m in doc["markings"] for p in m["pieces"]
                           if p["runs_q"] and m["geometry_kind"] == "line"])
    files = []
    for v in views:
        if v.startswith("top_zoom"):
            c = line[len(line) // 2, :2] if v == "top_zoom" else line[len(line) // 5, :2]
            zlo, zhi = c - np.array([16.0, 10.0]), c + np.array([16.0, 10.0])
        else:
            zlo, zhi = lo, hi
        img = Image.new("RGB", size, (200, 210, 222))
        dr = ImageDraw.Draw(img)
        if v.startswith("top"):
            s = min(size[0] / (zhi[0] - zlo[0]), size[1] / (zhi[1] - zlo[1]))
            proj = lambda X, s=s, zlo=zlo: (np.stack([(X[..., 0] - zlo[0]) * s, size[1] - (X[..., 1] - zlo[1]) * s], -1),
                                            X[..., 2])
            depth = lambda X: X[..., 2].mean(-1)
        elif v.startswith("drive"):
            sq = np.r_[0, np.cumsum(np.hypot(*np.diff(line[:, :2], axis=0).T))]
            i0 = int(np.searchsorted(sq, 0.15 * sq[-1])) if v == "drive_a" else int(np.searchsorted(sq, 0.85 * sq[-1]))
            i1 = int(np.searchsorted(sq, sq[i0] + (35.0 if v == "drive_a" else -35.0)))
            i1 = min(max(i1, 0), len(line) - 1)
            d_ = line[i1] - line[i0]; d_[2] = 0; d_ /= np.linalg.norm(d_)
            side = np.array([-d_[1], d_[0], 0.0])
            eye = line[i0] - 6.0 * d_ + 1.2 * side + np.array([0, 0, 2.2])
            fwd = line[i1] - eye; fwd /= np.linalg.norm(fwd)
            rt = np.cross(fwd, [0, 0, 1]); rt /= np.linalg.norm(rt)
            up = np.cross(rt, fwd)
            f_ = size[0] * 0.7

            def proj(X, eye=eye, fwd=fwd, rt=rt, up=up, f_=f_):
                D = X - eye
                z = D @ fwd
                zc = np.maximum(z, 0.5)
                return np.stack([size[0] / 2 + f_ * (D @ rt) / zc, size[1] / 2 - f_ * (D @ up) / zc], -1), z
            depth = lambda X, eye=eye: -np.linalg.norm(X - eye, axis=-1).mean(-1)
        else:
            ang = np.radians(35 if v == "low_a" else 215)
            span = float(np.hypot(*(hi - lo))) * (0.32 if v == "low_a" else 0.22)
            eye = cen + np.r_[np.cos(ang) * span, np.sin(ang) * span, 0.10 * span + 4.0]
            fwd = cen - eye; fwd /= np.linalg.norm(fwd)
            rt = np.cross(fwd, [0, 0, 1]); rt /= np.linalg.norm(rt)
            up = np.cross(rt, fwd)
            f_ = size[0] * 0.9

            def proj(X):
                D = X - eye
                z = D @ fwd
                zc = np.maximum(z, 0.5)
                return np.stack([size[0] / 2 + f_ * (D @ rt) / zc, size[1] / 2 - f_ * (D @ up) / zc], -1), z
            depth = lambda X: -np.linalg.norm(X - eye, axis=-1).mean(-1)
        items = [(depth(P[i]), P[i], tuple(int(c) for c in C[i] * shade[i])) for i in range(len(P))]
        items += [(depth(q) + (0.002 if not v.startswith("top") else 1e3), q, col) for q, col, _ in rib]
        items.sort(key=lambda it: it[0])
        for _, X, col in items:
            xy, z = proj(X)
            if np.any(z < 0.5) and not v.startswith("top"):
                continue
            dr.polygon([tuple(map(float, p)) for p in xy], fill=col)
        fn = Path(out) / f"{v}.png"
        img.save(fn, optimize=True)
        files.append(str(fn))
    return files


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--release", required=True)
    ap.add_argument("--markings", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--context", type=float, default=40.0)
    ap.add_argument("--views", default="top,low_a,low_b")
    a = ap.parse_args(argv)
    Path(a.out).mkdir(parents=True, exist_ok=True)
    doc = PR.decode(Path(a.markings).read_bytes())
    print(json.dumps(render(find_release(a.release), doc, a.out, a.context, a.views.split(","))))


if __name__ == "__main__":
    main()
