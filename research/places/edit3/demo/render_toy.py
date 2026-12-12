"""Software top-down render (numpy + zlib PNG, no plotting library) of the toy region before/after the edit layer, from
the release feature records: buildings red (brighter = taller), trees green. Toy data only.
Usage (repo root): python -B research/places/edit3/demo/render_toy.py <before build dir> <after build dir> <out png>"""
import struct
import sys
import zlib
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from compiler import product_formats as pf, workspace   # noqa: E402

W = 480


def load(out):
    return pf.read_feature_records(workspace.release_dir(Path(out), workspace.read_current(Path(out))))


def png(path, img):
    h, w, _ = img.shape
    raw = b"".join(b"\x00" + img[y].tobytes() for y in range(h))
    def ch(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d))
    Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                           + ch(b"IDAT", zlib.compress(raw, 9)) + ch(b"IEND", b""))


def main(b, a, out):
    recs = [load(b), load(a)]
    ter = np.vstack([np.asarray(r["positions_q"]).reshape(-1, 3) for r in recs[0] if r["class"] == "terrain"]).astype(float)
    c = ter.mean(0)
    vt = np.linalg.svd(ter - c, full_matrices=False)[2]
    pr = (ter - c) @ vt[:2].T
    lo, hi = pr.min(0), pr.max(0)
    sc = (W - 1) / (hi - lo).max()
    panels = []
    for r in recs:
        im = np.full((W, W, 3), 235, np.uint8)
        for f in sorted(r, key=lambda f: f["class"] != "building"):
            if f["class"] not in ("building", "tree"):
                continue
            p = (np.asarray(f["positions_q"]).reshape(-1, 3).astype(float) - c) @ vt[:2].T
            x0, y0 = ((p.min(0) - lo) * sc).astype(int)
            x1, y1 = ((p.max(0) - lo) * sc).astype(int)
            if f["class"] == "building":
                im[y0:y1 + 1, x0:x1 + 1] = (200, 60, 60)
                im[y0:y1 + 1, [x0, x1]] = 0
                im[[y0, y1], x0:x1 + 1] = 0
            else:
                im[y0:y1 + 1, x0:x1 + 1] = (40, 150, 60)
        panels.append(im)
    png(out, np.concatenate([panels[0], np.zeros((W, 6, 3), np.uint8), panels[1]], axis=1))


if __name__ == "__main__":
    main(*sys.argv[1:4])
