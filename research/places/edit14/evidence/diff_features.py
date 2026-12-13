import sys, hashlib, json, os
import numpy as np, pyarrow.ipc as ipc
def load(rel):
    t = ipc.open_file(open(f"{rel}/features.arrow","rb")).read_all().to_pylist()
    out = {}
    for r in t:
        h = hashlib.sha256(); h.update(np.asarray(r["positions"]).tobytes()); h.update(np.asarray(r["triangles"]).tobytes())
        pos = np.asarray(r["positions"]).reshape(-1, 3) if r["positions"] is not None and len(r["positions"]) else np.zeros((0,3))
        out[(r["class"], str(r["external_keys"]))] = (h.hexdigest(), pos)
    return out
def rel(d): 
    p = os.path.join(d, "releases"); return os.path.join(p, sorted(os.listdir(p))[0])
a, b = rel(sys.argv[1]), rel(sys.argv[2])
A, B = load(a), load(b)
print("features", len(A), len(B), "keys equal", set(A)==set(B))
ch = [k for k in A if k in B and A[k][0] != B[k][0]]
from collections import Counter
print("changed by class", Counter(k[0] for k in ch), "of", Counter(k[0] for k in A))
for f in ("visual.glb","collision.o3col","instances.arrow","features.arrow"):
    print(f, "identical" if open(f"{a}/{f}","rb").read()==open(f"{b}/{f}","rb").read() else "differs")
# spatial extent of change: max abs z diff and xy extent of vertices that moved (same vertex count only)
cx, cy = (float(v) for v in sys.argv[3:5]) if len(sys.argv) > 4 else (0, 0)
far = []
for k in ch:
    pa, pb = A[k][1], B[k][1]
    if pa.shape == pb.shape:
        m = np.abs(pa - pb).max(axis=1) > 0
        if m.any():
            d = np.hypot(pa[m,0]-cx, pa[m,1]-cy) if len(sys.argv) > 4 else np.zeros(1)
            far.append((k[0], int(m.sum()), len(pa), float(np.abs(pa-pb).max()), float(d.max())))
    else:
        far.append((k[0], "topo changed", len(pa), len(pb), ""))
for f in sorted(far, key=lambda r: str(r[0]))[:40]: print(f)
