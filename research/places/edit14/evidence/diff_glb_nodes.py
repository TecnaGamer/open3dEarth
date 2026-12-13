import sys, os, json, struct, hashlib
import numpy as np
def rel(d):
    p = os.path.join(d, "releases"); return os.path.join(p, sorted(os.listdir(p))[0])
def nodes(path):
    b = open(path, "rb").read()
    l = struct.unpack("<I", b[12:16])[0]; j = json.loads(b[20:20+l])
    off = 20 + l; bl = struct.unpack("<I", b[off:off+4])[0]; bin_ = b[off+8:off+8+bl]
    out = {}
    def acc(i):
        a = j["accessors"][i]; bv = j["bufferViews"][a["bufferView"]]
        dt = {5126: np.float32, 5125: np.uint32, 5123: np.uint16}[a["componentType"]]
        n = a["count"] * {"VEC3": 3, "SCALAR": 1, "VEC2": 2}[a["type"]]
        return np.frombuffer(bin_, dt, n, bv.get("byteOffset", 0) + a.get("byteOffset", 0))
    for nd in j["nodes"]:
        if "mesh" not in nd: continue
        h = hashlib.sha256(); pos = None
        for p in j["meshes"][nd["mesh"]]["primitives"]:
            for k, v in sorted(p["attributes"].items()):
                a = acc(v); h.update(k.encode()); h.update(a.tobytes())
                if k == "POSITION": pos = a.reshape(-1, 3)
            (h.update(acc(p["indices"]).tobytes()) if "indices" in p else None); h.update(str(p.get("material")).encode())
        h.update(json.dumps(j["materials"][j["meshes"][nd["mesh"]]["primitives"][0]["material"]], sort_keys=True).encode()) if j.get("materials") else None
        out[(nd["extras"]["class"], nd["extras"]["key"])] = (h.hexdigest(), pos, sorted(j["meshes"][nd["mesh"]]["primitives"][0]["attributes"]))
    return out, j.get("nodes")[0], j["accessors"][0]
A, _, _ = nodes(rel(sys.argv[1]) + "/visual.glb"); B, _, _ = nodes(rel(sys.argv[2]) + "/visual.glb")
from collections import Counter
ch = [k for k in A if k in B and A[k][0] != B[k][0]]
print("nodes", len(A), len(B), "attrs", set(map(tuple, (v[2] for v in A.values()))))
print("glb changed by class", dict(Counter(k[0] for k in ch)), "of", dict(Counter(k[0] for k in A)))
if len(sys.argv) > 3:
    cx, cy = float(sys.argv[3]), float(sys.argv[4])   # local frame x,z?? print extents of changed vertices
    for k in ch:
        pa, pb = A[k][1], B[k][1]
        if pa is not None and pa.shape == pb.shape:
            m = np.abs(pa - pb).max(axis=1) > 0
            print(k[0], k[1][:40], "moved verts", int(m.sum()), "of", len(pa), "max dy %.3f" % np.abs(pa-pb).max(), "bbox moved x[%.1f,%.1f] z[%.1f,%.1f]" % (pa[m,0].min(), pa[m,0].max(), pa[m,2].min(), pa[m,2].max()))
        else: print(k, "TOPO changed")
