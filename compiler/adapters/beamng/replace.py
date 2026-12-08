"""Hook: replace whole buildings by externally produced meshes (DEMO-4) - visual AND collision together.

Contract = the producer's index (appearance_rdam.py, `<out>/demo4/index.json`; DESIGN.md section 10):
  {"frame_digest": "<sha256 frame digest of the release>",
   "groups": [{"file": "<GLB path relative to index.json>", "sha256": "<hex of the GLB>", "usable": bool,
               "feature_ids": ["<feature_id>", ...]}, ...]}
Only groups with `usable` exactly true are used. Each GLB is in the release's local frame with the release's glTF
axes (x, y, z) = ENU (e, u, -n), metres; a node may carry a translation (nothing else). Primitives may carry
TEXCOORD_0 and a baseColorTexture (embedded PNG/JPEG). The visual node and collision surface of EVERY feature of a
group are dropped; the group's GLB triangles become both its visual and its collision. This is a DECLARED exception
to invariant I1 for listed features only.
"""
from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path

import numpy as np

from . import spec as SP
from .release import ReleaseError, accessor, gl_to_enu, read_glb


def load_index(index_path, frame_digest) -> list:
    """-> [(feature_ids tuple, GLB path)] for the usable groups, in file order of their GLB names."""
    p = Path(index_path)
    doc = SP.parse(SP.read_bytes(p), p.name)
    if doc.get("frame_digest") != frame_digest:
        raise ReleaseError(f"{p}: frame {doc.get('frame_digest')} differs from the release frame {frame_digest}")
    if not isinstance(doc.get("groups"), list):
        raise ReleaseError(f"{p}: no group list")
    out, seen = [], set()
    for rec in sorted(doc["groups"], key=lambda r: r["file"]):
        if rec.get("usable") is not True:
            continue
        g = (p.parent / rec["file"]).resolve()
        if not g.is_file():
            raise ReleaseError(f"{p}: {rec['file']} missing")
        if hashlib.sha256(g.read_bytes()).hexdigest() != rec.get("sha256"):
            raise ReleaseError(f"{p}: {rec['file']} differs from its recorded sha256")
        fids = tuple(rec.get("feature_ids") or ())
        if not fids or seen & set(fids):
            raise ReleaseError(f"{p}: {rec['file']}: empty or repeated feature ids")
        seen |= set(fids)
        out.append((fids, g))
    return out


def cookable_png(data, cap=None):
    """Re-encode an atlas as a PNG with power-of-two sides (UVs are normalised, so they stay valid). The game's texture
    cooker takes `.color.png` and treats it as sRGB; the `.color.jpg` atlases of the first facade package were not
    cooked and rendered washed out in game (cause DEDUCED: read as linear data)."""
    from PIL import Image
    im = Image.open(io.BytesIO(data))
    if cap is None:          # large buildings have large atlases: 1024 would blur them four times, so they keep 2048
        cap = 2048 if max(im.size) > 2048 else 1024
    size = tuple(min(cap, 1 << max(2, round(np.log2(n)))) for n in im.size)
    out = io.BytesIO()
    im.convert("RGB").resize(size, Image.LANCZOS).save(out, "PNG", compress_level=6)
    return out.getvalue(), "image/png"


def meshes(glb_path):
    """Yield dict(material, colour (r,g,b) linear, image (bytes, mime) or None, P (n,3) ENU, T (m,3), N or None,
    UV (n,2) or None) per triangle primitive. A node translation is applied; any other node transform is an error."""
    g, b = read_glb(glb_path)
    shift = {}
    for node in g.get("nodes", []):
        if any(k in node for k in ("matrix", "rotation", "scale", "children")):
            raise ReleaseError(f"{glb_path}: only node translations are supported")
        if "mesh" in node:
            if node["mesh"] in shift:
                raise ReleaseError(f"{glb_path}: a mesh is used by two nodes")
            shift[node["mesh"]] = gl_to_enu(np.array([node.get("translation", [0.0, 0.0, 0.0])], float))[0]
    for mi, mesh in enumerate(g.get("meshes", [])):
        for pi, prim in enumerate(mesh["primitives"]):
            if prim.get("mode", 4) != 4:
                continue
            P = gl_to_enu(accessor(g, b, prim["attributes"]["POSITION"])) + shift.get(mi, 0.0)
            T = accessor(g, b, prim["indices"]).reshape(-1, 3) if "indices" in prim else \
                np.arange(len(P)).reshape(-1, 3)
            N = gl_to_enu(accessor(g, b, prim["attributes"]["NORMAL"])) if "NORMAL" in prim["attributes"] else None
            UV = accessor(g, b, prim["attributes"]["TEXCOORD_0"]) if "TEXCOORD_0" in prim["attributes"] else None
            mat = g["materials"][prim["material"]] if "material" in prim else {}
            pbr = mat.get("pbrMetallicRoughness", {})
            colour = tuple(pbr.get("baseColorFactor", [0.6, 0.6, 0.6, 1.0])[:3])
            image = None
            if "baseColorTexture" in pbr:
                img = g["images"][g["textures"][pbr["baseColorTexture"]["index"]]["source"]]
                v = g["bufferViews"][img["bufferView"]]
                image = cookable_png(b[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]])
            if UV is not None:
                UV = np.stack([UV[:, 0], 1.0 - UV[:, 1]], axis=1)   # glTF v down -> Collada v up
            yield {"material": f"{Path(glb_path).stem}_{mi}_{pi}", "colour": colour, "image": image,
                   "roughness": pbr.get("roughnessFactor", 0.8), "metallic": pbr.get("metallicFactor", 0.0),
                   "P": P, "T": T, "N": N, "UV": UV}
