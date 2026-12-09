"""FELLS-1: look at a built BeamNG package without the game (software point-splat z-buffer; NOT the game's renderer).

  $PY -I -B tools/beamng/render_package.py --out <build out dir> --dest <png dir> [--top-m 0.25] [--cams all|1,4]
        [--px 1280x800] [--fov 65]

Reads <out>/package/levels/<level>/art/o3e/tiles/*.dae (visual nodes only: collision materials o3e_col_* skipped),
main.materials.json (flat colour: baseColorFactor, or the mean of the baseColorMap texture in the package) and
<out>/cameras.json + route.json. Writes top.png (orthographic, route in red) and cam01..cam10.png (driver eye views).
Approximate by construction: no textures, no alpha test (leaf cards are solid), Lambert light from a fixed sun.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import sys
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters")]
from beamng import dae as D  # noqa: E402

SUN = np.array([0.35, -0.45, 0.82])
SUN = SUN / np.linalg.norm(SUN)
SKY = (170, 196, 230)


def _srgb(lin):
    lin = np.clip(np.asarray(lin, np.float64), 0, 1)
    return np.where(lin <= 0.0031308, 12.92 * lin, 1.055 * lin ** (1 / 2.4) - 0.055)


def load(out: Path):
    lvl = next((out / "package" / "levels").iterdir())
    mats = json.loads((lvl / "art/o3e/main.materials.json").read_text())
    pkg = out / "package"
    colour = {}
    for name, m in mats.items():
        st = m["Stages"][0]
        if "baseColorMap" in st:
            p = pkg / st["baseColorMap"].lstrip("/")
            try:
                im = np.asarray(Image.open(p).convert("RGB").resize((16, 16)), np.float64) / 255.0
                colour[name] = im.reshape(-1, 3).mean(axis=0)
            except OSError:
                colour[name] = np.array([1.0, 0.0, 1.0])
        else:
            colour[name] = _srgb(st["baseColorFactor"][:3])
    tris, cols = [], []
    for f in sorted((lvl / "art/o3e/tiles").glob("*.dae")):
        name = f.stem
        tx, ty = (int(v.replace("m", "-")) for v in name.split("_")[1:3])
        off = np.array([tx * 128.0, ty * 128.0, 0.0])
        for nd in D.read_dae(f)["nodes"]:
            mat = nd["material"] or ""
            if mat.startswith("o3e_col_") or not len(nd["tris"]):
                continue
            tris.append(nd["tris"] + off)
            cols.append(np.tile(colour.get(mat, np.array([1.0, 0.0, 1.0])), (len(nd["tris"]), 1)))
    return lvl, np.concatenate(tris), np.concatenate(cols)


def _shade(tris, cols):
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    n = n / np.maximum(np.linalg.norm(n, axis=1)[:, None], 1e-12)
    lam = np.abs(n @ SUN)
    return np.clip(cols * (0.45 + 0.6 * lam)[:, None], 0, 1)


def _splat(S, Z, C, W, H, max_pts=6_000_000):
    """S (m,3,2) screen xy of triangles, Z (m,3) depth (smaller = nearer), C (m,3) colour -> image (z-buffer)."""
    edge = np.max(np.linalg.norm(S - np.roll(S, 1, axis=1), axis=2), axis=1)
    k = np.clip(np.ceil(edge * 1.5).astype(np.int64) + 1, 2, 600)     # lattice steps per edge: < 1 px apart
    zbuf = np.full(W * H, np.inf)
    cbuf = np.zeros((W * H, 3))
    order = np.argsort(k)
    i = 0
    while i < len(order):
        kk = k[order[i]]
        j = np.searchsorted(k[order], kk, side="right")
        sel = order[i:j]
        a, b = np.meshgrid(np.arange(kk + 1), np.arange(kk + 1))
        m = (a + b) <= kk
        u, v = a[m] / kk, b[m] / kk                     # barycentric lattice
        step = max(1, max_pts // len(u))
        for s0 in range(0, len(sel), step):
            ss = sel[s0:s0 + step]
            P = S[ss]
            x = P[:, 0, 0:1] + u * (P[:, 1, 0:1] - P[:, 0, 0:1]) + v * (P[:, 2, 0:1] - P[:, 0, 0:1])
            y = P[:, 0, 1:2] + u * (P[:, 1, 1:2] - P[:, 0, 1:2]) + v * (P[:, 2, 1:2] - P[:, 0, 1:2])
            z = Z[ss, 0:1] + u * (Z[ss, 1:2] - Z[ss, 0:1]) + v * (Z[ss, 2:3] - Z[ss, 0:1])
            xi, yi = np.floor(x).astype(np.int64).ravel(), np.floor(y).astype(np.int64).ravel()
            zz = z.ravel()
            cc = np.repeat(C[ss], len(u), axis=0)
            ok = (xi >= 0) & (xi < W) & (yi >= 0) & (yi < H)
            pix = yi[ok] * W + xi[ok]
            zz, cc = zz[ok], cc[ok]
            o = np.lexsort((zz, pix))
            pix, zz, cc = pix[o], zz[o], cc[o]
            first = np.concatenate([[True], pix[1:] != pix[:-1]]) if len(pix) else np.zeros(0, bool)
            pix, zz, cc = pix[first], zz[first], cc[first]
            better = zz < zbuf[pix]
            zbuf[pix[better]] = zz[better]
            cbuf[pix[better]] = cc[better]
        i = j
    img = np.where(np.isinf(zbuf)[:, None], np.array(SKY) / 255.0, cbuf)
    return (np.clip(img, 0, 1) * 255).astype(np.uint8).reshape(H, W, 3)


def top(tris, cols, lane, path, m_px):
    lo, hi = tris[:, :, :2].reshape(-1, 2).min(axis=0), tris[:, :, :2].reshape(-1, 2).max(axis=0)
    W, H = int((hi[0] - lo[0]) / m_px) + 1, int((hi[1] - lo[1]) / m_px) + 1
    S = np.stack([(tris[:, :, 0] - lo[0]) / m_px, (hi[1] - tris[:, :, 1]) / m_px], axis=2)
    img = Image.fromarray(_splat(S, -tris[:, :, 2], _shade(tris, cols), W, H))
    dr = ImageDraw.Draw(img)
    dr.line([((x - lo[0]) / m_px, (hi[1] - y) / m_px) for x, y in lane[:, :2]], fill=(230, 30, 30), width=2)
    img.save(path)
    return lo, hi


def view(tris, cols, eye, fwd, path, W, H, fov_deg, near=0.3, far=400.0):
    f = np.array([fwd[0], fwd[1], 0.0])
    f /= np.linalg.norm(f)
    r = np.array([f[1], -f[0], 0.0])
    u = np.cross(r, f)
    rel = tris - eye
    d = rel @ f
    keep = (d.min(axis=1) > near) & (d.min(axis=1) < far)
    rel, d, C = rel[keep], d[keep], _shade(tris[keep], cols[keep])
    fl = (W / 2) / np.tan(np.radians(fov_deg) / 2)
    sx = W / 2 + fl * (rel @ r) / d
    sy = H / 2 - fl * (rel @ u) / d
    S = np.stack([sx, sy], axis=2)
    vis = (S[:, :, 0].max(axis=1) > -W) & (S[:, :, 0].min(axis=1) < 2 * W) & (S[:, :, 1].max(axis=1) > -H) & \
          (S[:, :, 1].min(axis=1) < 2 * H)
    Image.fromarray(_splat(S[vis], d[vis], C[vis], W, H)).save(path)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--dest", required=True)
    ap.add_argument("--top-m", type=float, default=0.25)
    ap.add_argument("--cams", default="all")
    ap.add_argument("--px", default="1280x800")
    ap.add_argument("--fov", type=float, default=65.0)
    ap.add_argument("--extra", default=None, help="JSON list of {name, eye [x,y,z], fwd [x,y]} extra views")
    a = ap.parse_args(argv)
    out, dest = Path(a.out), Path(a.dest)
    dest.mkdir(parents=True, exist_ok=True)
    lvl, tris, cols = load(out)
    route = json.loads((out / "route.json").read_text())
    lane = np.asarray(route["lane"])
    print(f"{len(tris)} visual triangles")
    if a.top_m > 0:
        top(tris, cols, lane, dest / "top.png", a.top_m)
    W, H = (int(v) for v in a.px.split("x"))
    cams = json.loads((out / "cameras.json").read_text())["cameras"]
    want = None if a.cams == "all" else {int(c) for c in a.cams.split(",") if c}
    for i, c in enumerate(cams):
        if want is not None and i + 1 not in want:
            continue
        view(tris, cols, np.array(c["position"]), c["direction"], dest / f"{c['name']}.png", W, H, a.fov)
    for e in json.loads(a.extra) if a.extra else []:
        view(tris, cols, np.array(e["eye"], float), e["fwd"], dest / f"{e['name']}.png", W, H, a.fov)


if __name__ == "__main__":
    main()
