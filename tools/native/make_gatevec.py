"""RUST-2: write gate pair vectors (inputs + Python-gate results) for native/o3e-core/examples/gatevec.rs.
usage: python -I -B make_gatevec.py out.bin [--release <dir>] [--n-real N]   (adversarial + optional real-data pairs)"""
import argparse, struct, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from compiler import ownership_exact as OX  # noqa: E402

ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--release"); ap.add_argument("--n-real", type=int, default=200000)
a = ap.parse_args()
rng = np.random.default_rng(20261204)
VL = 2 ** 45
t_v = OX.DEFAULT_POLICY.t_v
num, den = OX.DEFAULT_POLICY.alpha_sin2
def tris(k, span, off):
    o = rng.integers(-off, off + 1, size=(k, 1, 3)); return np.clip(o + rng.integers(-span, span + 1, size=(k, 3, 3)), -VL + 1, VL - 1).astype(np.int64)
As, Bs = [], []
for span, off in [(2**8, 2**30), (2**20, 2**30), (2**30, 2**20), (2**13, 2**42)]:
    A = tris(20000, span, off)
    for B in (tris(20000, span, off), A.copy(), A + np.array([0, 0, t_v]), A - np.array([0, 0, t_v]), A + np.array([0, 0, t_v + 1]),
              A[:, [1, 2, 0]] + np.array([0, 0, 3]), np.stack([A[:, 0], A[:, 1], 2 * A[:, 0] - A[:, 2]], 1)):
        As.append(A); Bs.append(np.clip(B, -VL + 1, VL - 1).astype(np.int64))
if a.release:
    sys.path.insert(0, str(Path(__file__).resolve().parent)); import rust2_gate as G
    claims, xs, frame = G.load(Path(a.release))
    claims = sorted(claims, key=lambda c: c.owner)
    origin = np.asarray(frame.origin_q, np.int64); M = OX.frame_matrix(frame)
    T = np.concatenate([OX._to_v(c, origin, M) for c in claims]); own = np.concatenate([np.full(len(c.triangles), k) for k, c in enumerate(claims)])
    flat = OX._filtered(lambda ns, T: OX._expr_flat(ns, T, *OX.DEFAULT_POLICY.theta_f_cos2), len(T), T)[0] >= 0
    fi = np.flatnonzero(flat); TF = T[fi]
    pairs = OX._box_pairs(TF[:, :, :2].min(1).astype(float), TF[:, :, :2].max(1).astype(float), own[fi])
    pairs = pairs[rng.choice(len(pairs), min(a.n_real, len(pairs)), replace=False)]
    As.append(TF[pairs[:, 0]]); Bs.append(TF[pairs[:, 1]])
A = np.concatenate(As); B = np.concatenate(Bs)
A, okA = OX._ccw(A, {}, "x"); B, okB = OX._ccw(B, {}, "x"); k = okA & okB; A, B = A[k], B[k]
exp = OX._classify(A, B, t_v, {})[0].astype(np.int8)
# steep: random + (real) pairs, python route
SA, SB = A[: len(A) // 3].copy(), B[: len(B) // 3].copy()
SA[::2] = tris(len(SA[::2]), 2**16, 2**20); SB[::3] = SA[::3]
g = OX._filtered(lambda ns, X, Y: OX._expr_pair_steep(ns, X, Y, num, den), len(SA), SA, SB)
par = (g[0] >= 0) & (g[1] != 0); ax = np.where(g[1] > 0, g[2] >= 0, g[3] >= 0)
sexp = np.stack([par, g[1], ax], 1).astype(np.int8)
with open(a.out, "wb") as f:
    f.write(b"GV1\0" + struct.pack("<QqqqQ", len(A), t_v, num, den, len(SA)))
    f.write(np.ascontiguousarray(A, "<i8").tobytes() + np.ascontiguousarray(B, "<i8").tobytes())
    f.write(exp.tobytes() + b"\0" * (-len(exp) % 8))
    f.write(np.ascontiguousarray(SA, "<i8").tobytes() + np.ascontiguousarray(SB, "<i8").tobytes() + sexp.tobytes())
print("pairs", len(A), "classes", np.bincount(exp, minlength=4).tolist(), "steep", len(SA), "par", int(par.sum()))
