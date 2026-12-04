"""Render-only composite (NOT a release product): visual.glb + instanced assets as glTF nodes sharing asset meshes
(plain glTF node instancing; each instance = one node with TRS referencing the asset mesh). Independent of compiler/.
usage: compose.py <release dir> <out dir>   -> out dir holds symlinks to the release files + composite visual.glb
"""
import json
import struct
import sys
from pathlib import Path

import numpy as np
import pyarrow as pa


def read_glb(b):
    n, _ = struct.unpack_from("<I4s", b, 12)
    js = json.loads(b[20:20 + n])
    off = 20 + n
    m, _ = struct.unpack_from("<I4s", b, off)
    return js, b[off + 8:off + 8 + m]


def pad(b, f):
    return b + f * ((4 - len(b) % 4) % 4)


def main(rel, out):
    rel, out = Path(rel).resolve(), Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    for p in rel.iterdir():
        q = out / p.name
        if q.exists() or q.is_symlink():
            q.unlink()
        if p.name != "visual.glb":
            q.symlink_to(p)
    vj, vb = read_glb((rel / "visual.glb").read_bytes())
    aj, ab = read_glb((rel / "assets.glb").read_bytes())
    tab = pa.ipc.open_file(pa.py_buffer((rel / "instances.arrow").read_bytes())).read_all()
    meta = {k.decode(): v.decode() for k, v in tab.schema.metadata.items()}
    fr = json.loads(meta["o3e.frame_record"])
    basis = np.array([float.fromhex(x) for x in fr["basis_hex"]]).reshape(3, 3)
    qexp = fr["crs"]["quantum_exp"]
    rows = tab.to_pylist()
    vb = pad(vb, b"\0")
    base = len(vb)
    nv, na, nm, nmat = len(vj["bufferViews"]), len(vj["accessors"]), len(vj["meshes"]), len(vj["materials"])
    for v in aj["bufferViews"]:
        vj["bufferViews"].append(dict(v, byteOffset=v["byteOffset"] + base))
    for a in aj["accessors"]:
        vj["accessors"].append(dict(a, bufferView=a["bufferView"] + nv))
    vj["materials"] += aj["materials"]
    mesh_of = {}
    for node in aj["nodes"]:
        m = aj["meshes"][node["mesh"]]
        prims = [dict(p, attributes={k: i + na for k, i in p["attributes"].items()}, indices=p["indices"] + na,
                      material=p["material"] + nmat) for p in m["primitives"]]
        vj["meshes"].append({"name": m["name"], "primitives": prims})
        mesh_of[node["name"]] = len(vj["meshes"]) - 1
    root = vj["scenes"][0]["nodes"]
    for r in rows:
        d = np.array(r["anchor"], np.float64) * 2.0 ** qexp
        enu = basis @ d
        yaw = np.radians(r["yaw_mdeg"] / 1000.0)
        sx, sy, sz = (s / 1e6 for s in r["scale_ppm"])
        vj["nodes"].append({"name": "inst:" + r["feature_id"], "mesh": mesh_of[r["asset_id"]],
                            "translation": [float(enu[0]), float(enu[2]), float(-enu[1])],
                            "rotation": [0.0, float(np.sin(yaw / 2)), 0.0, float(np.cos(yaw / 2))],
                            "scale": [sx, sz, sy], "extras": {"feature_id": r["feature_id"], "class": r["class"]}})
        root.append(len(vj["nodes"]) - 1)
    binary = vb + ab
    vj["buffers"] = [{"byteLength": len(binary)}]
    js = pad(json.dumps(vj, separators=(",", ":")).encode(), b" ")
    binary = pad(binary, b"\0")
    total = 12 + 8 + len(js) + 8 + len(binary)
    (out / "visual.glb").write_bytes(struct.pack("<4sII", b"glTF", 2, total) + struct.pack("<I4s", len(js), b"JSON")
                                     + js + struct.pack("<I4s", len(binary), b"BIN\x00") + binary)
    print(f"composite: {len(rows)} instance nodes, {len(aj['nodes'])} asset meshes")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
