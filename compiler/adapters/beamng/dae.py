"""Collada 1.4.1 writer for BeamNG static tile shapes, and the reader the package check uses (DESIGN.md section 4).

Shape layout (BeamNG export_dae convention): base00 / start01 / {visual nodes "<name>_a2", collision nodes named
"Colmesh-1"} plus detail markers "detail2" and "collision-1" under base00. Z up, metres, CCW front faces.
Visual nodes carry separate POSITION / NORMAL / TEXCOORD index streams; collision nodes POSITION (+ one dummy UV).
"""
from __future__ import annotations

import xml.etree.ElementTree as ET

import numpy as np

from . import mesh as M

NS = "{http://www.collada.org/2005/11/COLLADASchema}"
COLLISION_NODE = "Colmesh-1"
LOD_SUFFIX = "_a2"


def _fmt(a, decimals):
    a = np.asarray(a, np.float64).ravel()
    s = np.char.mod(f"%.{decimals}f", a)
    return " ".join(s.tolist())


def _ints(a):
    return " ".join(map(str, np.asarray(a, np.int64).ravel().tolist()))


def _source(gid, tag, data, decimals, params):
    n = len(data)
    w = len(params)
    acc = "".join(f'<param name="{p}" type="float"/>' for p in params)
    return (f'<source id="{gid}-{tag}"><float_array id="{gid}-{tag}-a" count="{n * w}">{_fmt(data, decimals)}'
            f'</float_array><technique_common><accessor source="#{gid}-{tag}-a" count="{n}" stride="{w}">{acc}'
            f'</accessor></technique_common></source>')


def _geometry(gid, name, material, streams):
    """streams: list of (semantic, data (k,w), decimals, params, idx (m*3,)) ; first is POSITION."""
    srcs, inputs, cols = [], [], []
    for off, (sem, data, dec, params, idx) in enumerate(streams):
        tag = sem.lower()
        srcs.append(_source(gid, tag, data, dec, params))
        if sem == "POSITION":
            inputs.append(f'<input semantic="VERTEX" source="#{gid}-vtx" offset="{off}"/>')
        elif sem == "TEXCOORD":
            inputs.append(f'<input semantic="TEXCOORD" source="#{gid}-{tag}" offset="{off}" set="0"/>')
        else:
            inputs.append(f'<input semantic="{sem}" source="#{gid}-{tag}" offset="{off}"/>')
        cols.append(np.asarray(idx, np.int64))
    p = np.stack(cols, axis=1)
    nt = len(cols[0]) // 3
    return (f'<geometry id="{gid}" name="{name}"><mesh>{"".join(srcs)}'
            f'<vertices id="{gid}-vtx"><input semantic="POSITION" source="#{gid}-position"/></vertices>'
            f'<triangles material="{material}" count="{nt}">{"".join(inputs)}<p>{_ints(p)}</p></triangles>'
            f'</mesh></geometry>')


def _node(nid, name, gid, material):
    return (f'<node id="{nid}" name="{name}" type="NODE"><instance_geometry url="#{gid}"><bind_material>'
            f'<technique_common><instance_material symbol="{material}" target="#{material}"/></technique_common>'
            f'</bind_material></instance_geometry></node>')


def tile_dae(visual, collision, colours) -> tuple:
    """visual: [(material, P (m,3,3) tile-relative, N (m,3,3), UV (m,3,2))]; collision: [(material, P (m,3,3))];
    colours: {material: (r, g, b) linear} for the Collada effect (BeamNG uses its own Material by name).
    -> (xml text, stats dict)."""
    geoms, nodes = [], []
    stats = {"visual_tris": 0, "collision_tris": 0, "geometries": 0, "max_tuples": 0}
    k = 0
    used = []
    for mat, P, N, UV in visual:
        m = len(P)
        pu, pi = M.dedup(P.reshape(-1, 3), M.POS_DECIMALS)
        nu, ni = M.dedup(N.reshape(-1, 3), M.NRM_DECIMALS)
        uu, ui = M.dedup(UV.reshape(-1, 2), M.UV_DECIMALS)
        idx = np.stack([pi, ni, ui], axis=1).reshape(m, 3, 3)
        for part in M.split_by_tuples(idx):
            sub = idx[part]
            streams = []
            for col, data, dec, params, sem in ((0, pu, M.POS_DECIMALS, "XYZ", "POSITION"),
                                                (1, nu, M.NRM_DECIMALS, "XYZ", "NORMAL"),
                                                (2, uu, M.UV_DECIMALS, "ST", "TEXCOORD")):
                used_rows, local = np.unique(sub[:, :, col].ravel(), return_inverse=True)
                streams.append((sem, data[used_rows], dec, list(params), local.ravel()))
            gid = f"g{k}"
            geoms.append(_geometry(gid, f"{mat}_p{k}", mat, streams))
            nodes.append(_node(f"n{k}", f"{mat}_p{k}{LOD_SUFFIX}", gid, mat))
            stats["visual_tris"] += len(part)
            stats["max_tuples"] = max(stats["max_tuples"], len(np.unique(sub.reshape(-1, 3), axis=0)))
            k += 1
        used.append(mat)
    for mat, P in collision:
        m = len(P)
        pu, pi = M.dedup(P.reshape(-1, 3), M.POS_DECIMALS)
        idx = pi.reshape(m, 3, 1)
        for part in M.split_by_tuples(idx):
            sub = idx[part]
            used_rows, local = np.unique(sub.ravel(), return_inverse=True)
            streams = [("POSITION", pu[used_rows], M.POS_DECIMALS, list("XYZ"), local.ravel()),
                       ("TEXCOORD", np.zeros((1, 2)), 1, list("ST"), np.zeros(len(local.ravel()), np.int64))]
            gid = f"g{k}"
            geoms.append(_geometry(gid, f"col_{mat}_p{k}", mat, streams))
            nodes.append(_node(f"c{k}", COLLISION_NODE, gid, mat))
            stats["collision_tris"] += len(part)
            stats["max_tuples"] = max(stats["max_tuples"], len(used_rows))
            k += 1
        used.append(mat)
    stats["geometries"] = k
    mats = sorted(set(used))
    effects = "".join(
        f'<effect id="{m}-fx"><profile_COMMON><technique sid="common"><lambert><diffuse><color>'
        f'{_fmt(list(colours.get(m, (0.5, 0.5, 0.5))) + [1.0], 4)}</color></diffuse></lambert></technique>'
        f'</profile_COMMON></effect>' for m in mats)
    materials = "".join(f'<material id="{m}" name="{m}"><instance_effect url="#{m}-fx"/></material>' for m in mats)
    xml = ('<?xml version="1.0" encoding="utf-8"?>\n'
           '<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">\n'
           '<asset><contributor><authoring_tool>open3dearth beamng adapter (DEMO-2)</authoring_tool></contributor>'
           '<unit name="meter" meter="1"/><up_axis>Z_UP</up_axis></asset>\n'
           f'<library_effects>{effects}</library_effects>\n<library_materials>{materials}</library_materials>\n'
           f'<library_geometries>\n' + "\n".join(geoms) + '\n</library_geometries>\n'
           '<library_visual_scenes><visual_scene id="scene" name="scene">'
           '<node id="base00" name="base00" type="NODE"><node id="start01" name="start01" type="NODE">'
           + "".join(nodes) +
           '</node><node id="detail2" name="detail2" type="NODE"/>'
           '<node id="collision-1" name="collision-1" type="NODE"/></node>'
           '</visual_scene></library_visual_scenes>\n<scene><instance_visual_scene url="#scene"/></scene>\n'
           '</COLLADA>\n')
    return xml, stats


# ---- reader (package check) -----------------------------------------------------------------------------------------
def read_dae(path):
    """-> {"up_axis", "materials": set(ids), "nodes": [{"name", "material", "tris" (m,3,3) float64}]}.
    Reads only what this writer emits (triangles, offset-indexed inputs); anything else fails closed."""
    root = ET.parse(path).getroot()
    up = root.find(f"{NS}asset/{NS}up_axis")
    mats = {m.get("id") for m in root.iter(f"{NS}material")}
    geoms = {}
    for g in root.iter(f"{NS}geometry"):
        mesh = g.find(f"{NS}mesh")
        srcs = {}
        for s in mesh.findall(f"{NS}source"):
            fa = s.find(f"{NS}float_array")
            acc = s.find(f"{NS}technique_common/{NS}accessor")
            arr = np.array(fa.text.split(), np.float64) if fa.text else np.zeros(0)
            srcs["#" + s.get("id")] = arr.reshape(-1, int(acc.get("stride")))
        vtx = mesh.find(f"{NS}vertices")
        vpos = srcs[vtx.find(f"{NS}input").get("source")]
        tri = mesh.find(f"{NS}triangles")
        if tri is None or len(mesh.findall(f"{NS}triangles")) != 1:
            raise ValueError(f"{path}: geometry {g.get('id')} is not one <triangles> block")
        inputs = tri.findall(f"{NS}input")
        stride = max(int(i.get("offset")) for i in inputs) + 1
        voff = [int(i.get("offset")) for i in inputs if i.get("semantic") == "VERTEX"][0]
        p = np.array(tri.find(f"{NS}p").text.split(), np.int64).reshape(-1, stride)
        n = int(tri.get("count"))
        if len(p) != 3 * n:
            raise ValueError(f"{path}: geometry {g.get('id')} index count != 3 * count")
        vi = p[:, voff]
        if len(vi) and vi.max() >= len(vpos):
            raise ValueError(f"{path}: geometry {g.get('id')} index out of range")
        geoms["#" + g.get("id")] = (vpos[vi].reshape(n, 3, 3), tri.get("material"), len(np.unique(p, axis=0)))
    nodes = []
    for nd in root.iter(f"{NS}node"):
        ig = nd.find(f"{NS}instance_geometry")
        if ig is None:
            continue
        tris, sym, tuples = geoms[ig.get("url")]
        im = ig.find(f".//{NS}instance_material")
        target = im.get("target").lstrip("#") if im is not None else None
        nodes.append({"name": nd.get("name"), "material": target, "symbol": sym,
                      "symbol_bound": im is not None and im.get("symbol") == sym, "tris": tris, "tuples": tuples})
    return {"up_axis": up.text if up is not None else None, "materials": mats, "nodes": nodes}
