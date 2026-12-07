"""Hook: replace whole buildings by externally produced meshes (DEMO-4) - visual AND collision together.

Contract expected from the producer (`<out>/demo4/index.json`; DESIGN.md section 10):
  {"frame": "<sha256 frame digest of the release>",
   "buildings": {"<feature_id>": {"glb": "<path relative to index.json>"}, ...}}
Each GLB is in the release's local frame with the release's glTF axes (x, y, z) = ENU (e, u, -n), metres. Primitives
may carry TEXCOORD_0 and a baseColorTexture (embedded PNG/JPEG); they are kept as given. The replaced feature's
visual node and its collision surface are dropped; the GLB triangles become both its visual and its collision
(groundType of the dropped surface). This is a DECLARED exception to invariant I1 for listed features only.
Not used for the first DEMO-2 package.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .release import ReleaseError, accessor, gl_to_enu, read_glb


def load_index(index_path, frame_digest) -> dict:
    p = Path(index_path)
    doc = json.loads(p.read_text())
    if doc.get("frame") != frame_digest:
        raise ReleaseError(f"{p}: frame {doc.get('frame')} differs from the release frame {frame_digest}")
    out = {}
    for fid, rec in sorted(doc.get("buildings", {}).items()):
        g = (p.parent / rec["glb"]).resolve()
        if not g.is_file():
            raise ReleaseError(f"{p}: {fid}: {rec['glb']} missing")
        out[fid] = g
    return out


def meshes(glb_path):
    """Yield dict(material, colour (r,g,b) linear, image (bytes, mime) or None, P (n,3) ENU, T (m,3), N or None,
    UV (n,2) or None) per triangle primitive, node transforms ignored only if absent (non-identity -> error)."""
    g, b = read_glb(glb_path)
    for node in g.get("nodes", []):
        if any(k in node for k in ("matrix", "rotation", "scale", "translation")):
            raise ReleaseError(f"{glb_path}: node transforms are not supported (bake them into positions)")
    for mi, mesh in enumerate(g.get("meshes", [])):
        for pi, prim in enumerate(mesh["primitives"]):
            if prim.get("mode", 4) != 4:
                continue
            P = gl_to_enu(accessor(g, b, prim["attributes"]["POSITION"]))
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
                image = (b[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]], img.get("mimeType", ""))
            if UV is not None:
                UV = np.stack([UV[:, 0], 1.0 - UV[:, 1]], axis=1)   # glTF v down -> Collada v up
            yield {"material": f"{Path(glb_path).stem}_{mi}_{pi}", "colour": colour, "image": image,
                   "roughness": pbr.get("roughnessFactor", 0.8), "metallic": pbr.get("metallicFactor", 0.0),
                   "P": P, "T": T, "N": N, "UV": UV}
