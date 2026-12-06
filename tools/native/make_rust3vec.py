"""RUST-3: write cross-platform vectors for native/o3e-core/examples/rust3vec.rs from the PYTHON gate:
(1) classify_full: CCW pairs (adversarial + sliver/ill-conditioned + optional real release sample) with Python class, lo, hi;
(2) box_pairs: box sets (random incl. degenerate/huge/touching + optional real mixed 3-D boxes) with Python pair lists.
usage: python -I -B make_rust3vec.py out.bin [--release <dir>] [--n-real N]"""
import argparse, struct, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from compiler import ownership_exact as OX  # noqa: E402

ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--release"); ap.add_argument("--n-real", type=int, default=150000)
a = ap.parse_args()
rng = np.random.default_rng(20261206)
VL, t_v = 2 ** 45, OX.DEFAULT_POLICY.t_v
def tris(k, span, off):
    o = rng.integers(-off, off + 1, size=(k, 1, 3)); return np.clip(o + rng.integers(-span, span + 1, size=(k, 3, 3)), -VL + 1, VL - 1).astype(np.int64)
As, Bs = [], []
for span, off in [(2**8, 2**30), (2**20, 2**30), (2**30, 2**20), (2**13, 2**42), (3, 2**44)]:
    A = tris(15000, span, off)
    for B in (tris(15000, span, off), A.copy(), A + [0, 0, t_v], A - [0, 0, t_v], A + [0, 0, t_v + 1], A[:, [1, 2, 0]] + [0, 0, 3],
              np.stack([A[:, 0], A[:, 1], 2 * A[:, 0] - A[:, 2]], 1), A + [1, 0, 0], A + [0, 0, 2**20]):
        As.append(A); Bs.append(np.clip(B, -VL + 1, VL - 1).astype(np.int64))
for L in (2**24, 2**38):                                           # slivers (reporting-bound fallback rows)
    n = 20000; p0 = rng.integers(-2**30, 2**30, size=(n, 1, 3)); d = rng.integers(-L, L, size=(n, 1, 3)); d[:, :, 2] //= 64
    A = np.concatenate([p0, p0 + d, p0 + 2 * d + rng.integers(-2, 3, size=(n, 1, 3))], 1).astype(np.int64)
    B = A + rng.integers(-3, 4, size=A.shape); B[:, :, 2] += rng.integers(-2**12, 2**12, size=(n, 1)); As.append(A); Bs.append(B)
boxes = []
for dim in (2, 3):
    for span, wmax, n in ((60, 8, 3000), (2000, 900, 3000), (10, 10, 2000), (1 << 40, 1 << 38, 3000)):
        lo = rng.integers(0, span, size=(n, dim)).astype(np.float64); w = rng.integers(0, wmax + 1, size=(n, dim)).astype(np.float64)
        w[rng.random(n) < .3] = 0; w[rng.random(n) < .02] *= 50
        boxes.append((lo, lo + w, rng.integers(0, 12, size=n).astype(np.int64)))
if a.release:
    sys.path.insert(0, str(Path(__file__).resolve().parent)); import rust2_gate as G
    claims, xs, frame = G.load(Path(a.release)); claims = sorted(claims, key=lambda c: c.owner)
    origin = np.asarray(frame.origin_q, np.int64); M = OX.frame_matrix(frame)
    T = np.concatenate([OX._to_v(c, origin, M) for c in claims]); own = np.concatenate([np.full(len(c.triangles), k) for k, c in enumerate(claims)])
    flat = OX._filtered(lambda ns, T: OX._expr_flat(ns, T, *OX.DEFAULT_POLICY.theta_f_cos2), len(T), T)[0] >= 0
    fi = np.flatnonzero(flat); TF = T[fi]
    pairs = OX._box_pairs(TF[:, :, :2].min(1).astype(float), TF[:, :, :2].max(1).astype(float), own[fi])
    pairs = pairs[rng.choice(len(pairs), min(a.n_real, len(pairs)), replace=False)]
    As.append(TF[pairs[:, 0]]); Bs.append(TF[pairs[:, 1]])
    near = OX.mixed_phase_mask(T, flat, OX.DEFAULT_POLICY, {}); si = np.flatnonzero(near); TS = T[si]
    boxes.append((TS.min(1).astype(float) - t_v, TS.max(1).astype(float) + t_v, own[si].astype(np.int64)))
A = np.concatenate(As); B = np.concatenate(Bs)
A, okA = OX._ccw(A, {}, "x"); B, okB = OX._ccw(B, {}, "x"); k = okA & okB; A, B = A[k], B[k]
s = {}; cls, lo, hi, idx, _ = OX._classify(A, B, t_v, s)
le = lambda x, t: np.ascontiguousarray(x, t).tobytes()
with open(a.out, "wb") as f:
    f.write(b"R3V1" + struct.pack("<QqQ", len(A), t_v, len(boxes)))
    f.write(le(A, "<i8") + le(B, "<i8") + le(cls, "i1") + b"\0" * (-len(cls) % 8) + le(lo, "<f8") + le(hi, "<f8"))
    f.write(struct.pack("<QQ", s.get("orient_fallbacks", 0), s.get("height_fallbacks", 0)))
    for lo_, hi_, ow in boxes:
        ref = OX._box_pairs(lo_, hi_, ow)
        f.write(struct.pack("<QQQ", len(ow), lo_.shape[1], len(ref))); f.write(le(lo_, "<f8") + le(hi_, "<f8") + le(ow, "<i8") + le(ref, "<i8"))
print("pairs", len(A), "classes", np.bincount(cls, minlength=4).tolist(), "box sets", len(boxes), "stats", s)
