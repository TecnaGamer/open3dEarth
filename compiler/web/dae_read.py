"""Read the adapter's own DAE subset (compiler/adapters/beamng/dae.py writes it). Same rules as tools/beamng/web_view.py
read_tile (VIEW-1), copied here so that the compiler package does not import from tools/: one <triangles> block per
geometry, VERTEX/NORMAL/TEXCOORD inputs; anything else fails closed. Collision geometry (o3e_col_*) is skipped: a browser
needs no collision."""
from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

NS = "{http://www.collada.org/2005/11/COLLADASchema}"


def read_visual(path: Path) -> dict:
    """-> {material: [(pos (v,3), nrm (v,3), uv (v,2), idx (m*3,))]}, positions tile-relative level metres (x east,
    y north, z up)."""
    root = ET.parse(path).getroot()
    geoms = {}
    for g in root.iter(f"{NS}geometry"):
        mesh = g.find(f"{NS}mesh")
        src = {}
        for s in mesh.findall(f"{NS}source"):
            stride = int(s.find(f"{NS}technique_common/{NS}accessor").get("stride"))
            text = s.find(f"{NS}float_array").text or ""
            src["#" + s.get("id")] = np.array(text.split(), np.float64).reshape(-1, stride)
        vtx = mesh.find(f"{NS}vertices")
        tri = mesh.findall(f"{NS}triangles")
        if len(tri) != 1:
            raise ValueError(f"{path.name}: geometry is not one <triangles> block")
        inputs = {i.get("semantic"): (int(i.get("offset")), i.get("source")) for i in tri[0].findall(f"{NS}input")}
        stride = max(o for o, _ in inputs.values()) + 1
        p = np.array((tri[0].find(f"{NS}p").text or "").split(), np.int64).reshape(-1, stride)
        if len(p) != 3 * int(tri[0].get("count")) or (len(p) and p.min() < 0):
            raise ValueError(f"{path.name}: index list does not match its count")
        src["#" + vtx.get("id")] = src[vtx.find(f"{NS}input").get("source")]
        geoms["#" + g.get("id")] = (src, inputs, p)
    visual = {}
    for nd in root.iter(f"{NS}node"):
        ig = nd.find(f"{NS}instance_geometry")
        if ig is None:
            continue
        src, inputs, p = geoms[ig.get("url")]
        mat = ig.find(f".//{NS}instance_material").get("target").lstrip("#")
        if not len(p) or mat.startswith("o3e_col_"):
            continue
        if not {"VERTEX", "NORMAL", "TEXCOORD"} <= set(inputs):
            raise ValueError(f"{path.name}: visual geometry without normals or texture coordinates")
        tup, idx = np.unique(p, axis=0, return_inverse=True)
        off, s = inputs["VERTEX"]
        pos = src[s][tup[:, off]]
        nrm = src[inputs["NORMAL"][1]][tup[:, inputs["NORMAL"][0]]]
        uv = src[inputs["TEXCOORD"][1]][tup[:, inputs["TEXCOORD"][0]]]
        visual.setdefault(mat, []).append((pos, nrm, uv, idx.ravel()))
    return visual


def level_to_gl(p: np.ndarray) -> np.ndarray:
    """level (x east, y north, z up) -> glTF (east, up, -north)"""
    p = np.asarray(p, np.float64)
    return np.stack([p[:, 0], p[:, 2], -p[:, 1]], axis=1)
