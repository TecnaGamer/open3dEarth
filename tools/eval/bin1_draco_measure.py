"""BIN-1: Draco size of the visual mesh, per feature (one Draco mesh per glTF node, like KHR_draco_mesh_compression).
Measurement only; runs in the eval-only venv (DracoPy 2.2.0, Apache-2.0) - never imported by the compiler.
Usage: nice -n 19 envs/bin1-eval/bin/python -I -B tools/eval/bin1_draco_measure.py <visual.glb> <out.json>
Quantization error bound per feature = max extent / (2^bits - 1) / 2 (Draco quantizes over the mesh bounding cube)."""
import json
import struct
import sys
import time

import DracoPy
import numpy as np


def parse(b):
    jl = struct.unpack_from("<I", b, 12)[0]
    js = json.loads(b[20:20 + jl])
    o = 20 + jl
    bl = struct.unpack_from("<I", b, o)[0]
    binary = b[o + 8:o + 8 + bl]
    acc, views = js["accessors"], js["bufferViews"]

    def read(i, dt, w):
        a, v = acc[i], views[acc[i]["bufferView"]]
        return np.frombuffer(binary, dt, a["count"] * (3 if a["type"] == "VEC3" else 1), v["byteOffset"]).reshape(-1, w)
    for node in js["nodes"]:
        prim = js["meshes"][node["mesh"]]["primitives"][0]
        if prim.get("mode", 4) != 4:
            continue
        yield read(prim["attributes"]["POSITION"], "<f4", 3), read(prim["indices"], "<u4", 3)


def main():
    b = open(sys.argv[1], "rb").read()
    meshes = list(parse(b))
    res = {"dracopy": DracoPy.__version__ if hasattr(DracoPy, "__version__") else "2.2.0", "meshes": len(meshes),
           "plain_bytes_tri_meshes": int(sum(p.nbytes + t.nbytes for p, t in meshes))}
    for bits in (14, 16, 20):
        t0 = time.perf_counter()
        tot, worst = 0, 0.0
        for p, t in meshes:
            enc = DracoPy.encode(p, faces=t, quantization_bits=bits, compression_level=7)
            tot += len(enc)
            ext = float((p.max(axis=0) - p.min(axis=0)).max()) if len(p) else 0.0
            worst = max(worst, ext / (2 ** bits - 1) / 2)
        res[f"q{bits}"] = {"bytes": tot, "enc_s": round(time.perf_counter() - t0, 2), "max_err_bound_m": worst}
        print(bits, res[f"q{bits}"], flush=True)
    # same bound for gltfpack per-mesh quantization (-vp bits)
    res["mesh_extent_max_m"] = max(float((p.max(axis=0) - p.min(axis=0)).max()) for p, _ in meshes)
    json.dump(res, open(sys.argv[2], "w"), indent=1)


main()
