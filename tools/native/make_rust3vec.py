"""RUST-3: write cross-platform vectors for native/o3e-core/examples/rust3vec.rs from the PYTHON gate (format R3V2):
(1) classify_full: CCW pairs (adversarial + sliver/ill-conditioned + optional real release sample) with Python class, lo, hi,
    stats and the Python-derived exact-reporting mask (native_bridge.expected_report_mask; RUST-3b);
(2) box_pairs: box sets (random incl. degenerate/huge/touching + optional real mixed 3-D boxes) with Python pair lists.
usage: python -I -B make_rust3vec.py out.bin [--release <dir>] [--n-real N]
R3V2 layout (little-endian): "R3V2", n u64, t_v i64, n_box_sets u64, A (n,3,3) i64, B (n,3,3) i64, class i8[n] (pad 8),
lo f64[n], hi f64[n], orient_fallbacks u64, height_fallbacks u64, mask u8[n] (pad 8), then per box set:
m u64, dim u64, k u64, lo f64[m*dim], hi f64[m*dim], owner i64[m], pairs i64[k*2]."""
import argparse
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from compiler import native_bridge as NB, ownership_exact as OX  # noqa: E402

VL = 2 ** 45


def _le(x, t):
    return np.ascontiguousarray(x, t).tobytes()


def write_vectors(path, A, B, boxes, t_v, _tamper=None):
    """Orient A/B CCW (dropping zero-area pairs), evaluate the PYTHON reference and write an R3V2 file.
    _tamper (tests only): deliberately wrong expectation of one kind, to prove the runner fails on it."""
    A, okA = OX._ccw(np.asarray(A, np.int64), {}, "x")
    B, okB = OX._ccw(np.asarray(B, np.int64), {}, "x")
    k = okA & okB
    A, B = A[k], B[k]
    s = {}
    cls, lo, hi, idx, o = OX._classify(A, B, t_v, s)
    mask = NB.expected_report_mask(A, B, idx, o).astype(np.uint8)
    cls, lo, hi = cls.copy(), lo.copy(), hi.copy()
    of, hf = s.get("orient_fallbacks", 0), s.get("height_fallbacks", 0)
    nz = np.flatnonzero((cls != 0) & (mask == 0))
    if _tamper == "cls":
        cls[nz[0]] = 1 + cls[nz[0]] % 3
    elif _tamper == "mask":
        mask[nz[0]] = 1
    elif _tamper == "lo":
        lo[nz[0]] = np.nextafter(lo[nz[0]], np.inf)
    elif _tamper == "stats":
        hf += 1
    with open(path, "wb") as f:
        f.write(b"R3V2" + struct.pack("<QqQ", len(A), t_v, len(boxes)))
        f.write(_le(A, "<i8") + _le(B, "<i8") + _le(cls, "i1") + b"\0" * (-len(cls) % 8) + _le(lo, "<f8") + _le(hi, "<f8"))
        f.write(struct.pack("<QQ", of, hf))
        f.write(_le(mask, "u1") + b"\0" * (-len(mask) % 8))
        for bi, (lo_, hi_, ow) in enumerate(boxes):
            ref = OX._box_pairs(lo_, hi_, ow)
            if _tamper == "box" and bi == 0:
                ref = ref[1:]
            f.write(struct.pack("<QQQ", len(ow), lo_.shape[1], len(ref)))
            f.write(_le(lo_, "<f8") + _le(hi_, "<f8") + _le(ow, "<i8") + _le(ref, "<i8"))
    return {"pairs": int(len(A)), "classes": np.bincount(cls, minlength=4).tolist(), "box_sets": len(boxes),
            "stats": s, "report_exact": int(mask.sum())}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--release")
    ap.add_argument("--n-real", type=int, default=150000)
    a = ap.parse_args()
    rng = np.random.default_rng(20261206)
    t_v = OX.DEFAULT_POLICY.t_v

    def tris(k, span, off):
        o = rng.integers(-off, off + 1, size=(k, 1, 3))
        return np.clip(o + rng.integers(-span, span + 1, size=(k, 3, 3)), -VL + 1, VL - 1).astype(np.int64)
    As, Bs = [], []
    for span, off in [(2**8, 2**30), (2**20, 2**30), (2**30, 2**20), (2**13, 2**42), (3, 2**44)]:
        A = tris(15000, span, off)
        for B in (tris(15000, span, off), A.copy(), A + [0, 0, t_v], A - [0, 0, t_v], A + [0, 0, t_v + 1],
                  A[:, [1, 2, 0]] + [0, 0, 3], np.stack([A[:, 0], A[:, 1], 2 * A[:, 0] - A[:, 2]], 1), A + [1, 0, 0],
                  A + [0, 0, 2**20]):
            As.append(A)
            Bs.append(np.clip(B, -VL + 1, VL - 1).astype(np.int64))
    for L in (2**24, 2**38):                                           # slivers (reporting-bound fallback rows)
        n = 20000
        p0 = rng.integers(-2**30, 2**30, size=(n, 1, 3))
        d = rng.integers(-L, L, size=(n, 1, 3))
        d[:, :, 2] //= 64
        A = np.concatenate([p0, p0 + d, p0 + 2 * d + rng.integers(-2, 3, size=(n, 1, 3))], 1).astype(np.int64)
        B = A + rng.integers(-3, 4, size=A.shape)
        B[:, :, 2] += rng.integers(-2**12, 2**12, size=(n, 1))
        As.append(A)
        Bs.append(B)
    boxes = []
    for dim in (2, 3):
        for span, wmax, n in ((60, 8, 3000), (2000, 900, 3000), (10, 10, 2000), (1 << 40, 1 << 38, 3000)):
            lo = rng.integers(0, span, size=(n, dim)).astype(np.float64)
            w = rng.integers(0, wmax + 1, size=(n, dim)).astype(np.float64)
            w[rng.random(n) < .3] = 0
            w[rng.random(n) < .02] *= 50
            boxes.append((lo, lo + w, rng.integers(0, 12, size=n).astype(np.int64)))
    if a.release:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import rust2_gate as G
        claims, xs, frame = G.load(Path(a.release))
        claims = sorted(claims, key=lambda c: c.owner)
        origin = np.asarray(frame.origin_q, np.int64)
        M = OX.frame_matrix(frame)
        T = np.concatenate([OX._to_v(c, origin, M) for c in claims])
        own = np.concatenate([np.full(len(c.triangles), k) for k, c in enumerate(claims)])
        flat = OX._filtered(lambda ns, T: OX._expr_flat(ns, T, *OX.DEFAULT_POLICY.theta_f_cos2), len(T), T)[0] >= 0
        fi = np.flatnonzero(flat)
        TF = T[fi]
        pairs = OX._box_pairs(TF[:, :, :2].min(1).astype(float), TF[:, :, :2].max(1).astype(float), own[fi])
        pairs = pairs[rng.choice(len(pairs), min(a.n_real, len(pairs)), replace=False)]
        As.append(TF[pairs[:, 0]])
        Bs.append(TF[pairs[:, 1]])
        near = OX.mixed_phase_mask(T, flat, OX.DEFAULT_POLICY, {})
        si = np.flatnonzero(near)
        TS = T[si]
        boxes.append((TS.min(1).astype(float) - t_v, TS.max(1).astype(float) + t_v, own[si].astype(np.int64)))
    info = write_vectors(a.out, np.concatenate(As), np.concatenate(Bs), boxes, t_v)
    print(info)


if __name__ == "__main__":
    main()
