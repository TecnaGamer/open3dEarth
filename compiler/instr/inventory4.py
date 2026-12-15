"""INSTR-4 inventory: what a web site's tiles carry, by level, class and material, with bytes (research/places/instr4).

Reads a built site (read only) and reports, per (level, class, material): vertices, triangles, GLB attribute bytes
(positions 8 B, normals 4 B, uv 8 B per vertex, indices 2 or 4 B), zlib-9 bytes of those attribute streams per
primitive (the share a material has in the zlib-9 tile), and two derivability probes that decide the mechanism:
  flat_normals: share of vertices whose stored normal is within 1 degree of the face normal of every triangle using it;
  uv_affine:    share of vertices whose uv is reproduced (<= 1/2048 repeat) by ONE affine map of (x, z) per connected
                component (a planar texture rule per part).
Facade objects (f/*.o3i.br) are counted from the index. Usage:
  python -I -B -c "import sys; sys.path.insert(0,'<repo>'); from compiler.instr import inventory4 as I; I.main()" <site> <out.json>
"""
from __future__ import annotations

import json
import sys
import zlib
from collections import defaultdict
from pathlib import Path

import numpy as np

CLASSES = (  # (class, material name prefixes after o3e_v_ / o3e_web_base_), first match wins
    ("kerbs", ("road_kerb_step_", "road_edge_")),
    ("roads_surface", ("road_surface_", "asphalt", "concrete", "paving_block", "bike_path", "paved", "pavement")),
    ("markings", ("marking_",)),
    ("roofs", ("roof_", "facade_generic_roof", "massing_roof")),
    ("walls_massing", ("massing_wall",)),
    ("ground_cover", ("soil", "ground", "grass")),
    ("water", ("wf_water", "water")),
    ("waterfront", ("wf_", "quay", "kerb_stone")),
    ("trees", ("tree", "bark")),
    ("furniture", ("ofu_", "furn_")),
    ("pavilions", ("pav_",)),
)


def class_of(mat: str) -> str:
    for pre in ("o3e_v_", "o3e_web_base_"):
        if mat.startswith(pre):
            mat = mat[len(pre):]
            break
    for cls, prefixes in CLASSES:
        if mat.startswith(prefixes):
            return cls
    return "other"


def _components(T, n):
    parent = np.arange(n)

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for a, b, c in T:
        ra, rb, rc = find(a), find(b), find(c)
        parent[rb] = ra
        parent[find(rc)] = ra
    return np.array([find(i) for i in range(n)])


def probes(pos, nrm, uv, T):
    """-> (flat-normal vertex share, affine-uv vertex share) of one primitive (glTF frame: x east, y up, z -north)"""
    flat = None
    if nrm is not None:
        fn = np.cross(pos[T[:, 1]] - pos[T[:, 0]], pos[T[:, 2]] - pos[T[:, 0]])
        ln = np.linalg.norm(fn, axis=1, keepdims=True)
        fn = fn / np.maximum(ln, 1e-12)
        nn = nrm / np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
        ok = np.ones(len(pos), bool)
        for k in range(3):
            c = np.einsum("ij,ij->i", nn[T[:, k]], fn)
            bad = (c < np.cos(np.radians(1.0))) & (ln[:, 0] > 1e-8)
            ok[T[bad, k]] = False
        flat = float(ok.mean())
    aff = None
    if uv is not None:
        comp = _components(T, len(pos))
        good = 0
        for c in np.unique(comp):
            m = comp == c
            A = np.column_stack([pos[m][:, 0], pos[m][:, 2], np.ones(m.sum())])
            sol, *_ = np.linalg.lstsq(A, uv[m], rcond=None)
            err = np.abs(A @ sol - uv[m]).max() if m.sum() else 0
            if err <= 1 / 2048:
                good += int(m.sum())
        aff = good / len(pos)
    return flat, aff


def read_prims(glb: bytes):
    """-> [(mat, pos (n,3) glTF metres, nrm or None, uv or None, T, attr bytes)] (closed WEB-1 subset, as gltf.read_tile)"""
    from compiler.web import gltf
    _, doc, binary = gltf.split(glb)
    node = doc["nodes"][0]
    t, s = np.asarray(node["translation"]), np.asarray(node["scale"])
    accs, views, mats = doc["accessors"], doc["bufferViews"], doc["materials"]

    def data(i):
        a = accs[i]
        v = views[a["bufferView"]]
        dt = np.dtype(gltf._COMP[a["componentType"]])
        w = gltf._WIDTH[a["type"]]
        stride = v.get("byteStride") or dt.itemsize * w
        raw = np.frombuffer(binary, np.uint8, count=v["byteLength"], offset=v.get("byteOffset", 0))
        rows = np.lib.stride_tricks.as_strided(raw, shape=(a["count"], dt.itemsize * w), strides=(stride, 1))
        return np.ascontiguousarray(rows).view(dt).reshape(a["count"], w), raw.tobytes()

    out = []
    for pr in doc["meshes"][0]["primitives"]:
        at = pr["attributes"]
        p, pb = data(at["POSITION"])
        pos = p.astype(np.float64) * s + t
        nrm = uv = None
        blobs = [pb]
        if "NORMAL" in at:
            n8, nb = data(at["NORMAL"])
            nrm = n8.astype(np.float64) / 127.0
            blobs.append(nb)
        if "TEXCOORD_0" in at:
            uv, ub = data(at["TEXCOORD_0"])
            uv = uv.astype(np.float64)
            blobs.append(ub)
        ix, ib = data(pr["indices"])
        blobs.append(ib)
        out.append((mats[pr["material"]]["name"], pos, nrm, uv, ix.reshape(-1, 3).astype(np.int64), blobs))
    return out


def inventory(site: Path, with_probes=True) -> dict:
    site = Path(site)
    area = next(p for p in (site / "tiles").iterdir() if p.is_dir())
    build = json.loads((area / "latest.json").read_text())["build"]
    base = area / build
    index = json.loads((base / "index.json").read_text())
    rows = defaultdict(lambda: {"tiles": 0, "verts": 0, "tris": 0, "attr_bytes": 0, "zlib_bytes": 0,
                                "flat_v": 0.0, "aff_v": 0.0, "has_nrm": False, "has_uv": False})
    tile_bytes = {0: 0, 1: 0, 2: 0}
    fac = {"objects": 0, "bytes": 0, "raw": 0}
    for n in index["nodes"]:
        lvl = n["lvl"]
        z = (base / n["file"]).read_bytes()
        tile_bytes[lvl] += len(z)
        if "fac" in n:
            fac["objects"] += 1
            fac["bytes"] += n["fac"]["bytes"]
            fac["raw"] += n["fac"]["raw"]
        for mat, pos, nrm, uv, T, blobs in read_prims(zlib.decompress(z)):
            r = rows[(lvl, class_of(mat), mat)]
            r["tiles"] += 1
            r["verts"] += len(pos)
            r["tris"] += len(T)
            r["attr_bytes"] += sum(len(b) for b in blobs)
            r["zlib_bytes"] += sum(len(zlib.compress(b, 9)) for b in blobs)
            r["has_nrm"] |= nrm is not None
            r["has_uv"] |= uv is not None
            if with_probes:
                fl, af = probes(pos, nrm, uv, T)
                r["flat_v"] += (fl or 0.0) * len(pos)
                r["aff_v"] += (af or 0.0) * len(pos)
    out = []
    for (lvl, cls, mat), r in sorted(rows.items()):
        r = dict(r)
        r["flat_share"] = round(r.pop("flat_v") / r["verts"], 4) if r["has_nrm"] else None
        r["uv_affine_share"] = round(r.pop("aff_v") / r["verts"], 4) if r["has_uv"] else None
        r.pop("flat_v", None)
        r.pop("aff_v", None)
        out.append({"lvl": lvl, "class": cls, "mat": mat, **r})
    by_class = defaultdict(lambda: {"tris": 0, "zlib_bytes": 0, "attr_bytes": 0})
    for r in out:
        b = by_class[f"L{r['lvl']} {r['class']}"]
        for k in b:
            b[k] += r[k]
    return {"site": str(site), "build": build, "tile_bytes_zlib": tile_bytes, "facade_objects": fac,
            "by_class": dict(sorted(by_class.items())), "rows": out}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    res = inventory(Path(argv[0]), with_probes="--no-probes" not in argv)
    Path(argv[1]).write_text(json.dumps(res, indent=1))
    for k, v in res["by_class"].items():
        print(f"{k:28s} tris {v['tris']:9d}  zlib {v['zlib_bytes']:10d}  attr {v['attr_bytes']:10d}")
    print("tile bytes", res["tile_bytes_zlib"], "facade objects", res["facade_objects"])


if __name__ == "__main__":
    main()
