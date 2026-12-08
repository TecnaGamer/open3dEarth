"""BeamNG level files: materials (visual + collision groundTypes), textures, scene tree, info.json (DESIGN.md 3-4).

MATERIAL_MAP is the ONE place mapping open3dearth material ids to texture sets (DEMO-3, raw/materials/<name>/) and
to BeamNG groundTypes. Missing sets fall back to the release's flat PBR factors; nothing here blocks on textures.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from pathlib import Path

import numpy as np

LEVEL_NS = uuid.UUID("6f3e0b7c-5d1e-4c39-9b0a-0de302000002")      # uuid5 namespace: persistentIds are deterministic

# o3e material id -> (texture set for steep faces / walls, texture set for up-facing faces). None = flat colour.
# Up/steep split only matters for buildings (roof vs facade); other materials use the same set for both.
MATERIAL_MAP = {
    "o3e.mat.asphalt": ("asphalt", "asphalt"),
    "o3e.mat.asphalt_red": ("asphalt_red", "asphalt_red"),
    "o3e.mat.ballast_gravel": ("ballast_gravel", "ballast_gravel"),
    "o3e.mat.bark": ("bark", "bark"),
    "o3e.mat.concrete": ("concrete", "concrete"),
    "o3e.mat.facade_generic": ("facade_window", "roof_flat"),
    "o3e.mat.foliage": ("foliage", "foliage"),
    "o3e.mat.grass": ("grass", "grass"),
    "o3e.mat.masonry": ("masonry", "masonry"),
    "o3e.mat.open_paving": ("open_paving", "open_paving"),
    "o3e.mat.paving_block": ("paving_block", "paving_block"),
    "o3e.mat.sand": ("sand", "sand"),
    "o3e.mat.shrub_ground": ("shrub_ground", "shrub_ground"),
    "o3e.mat.soil": ("soil", "soil"),
    "o3e.mat.timber": ("bark", "bark"),
    "o3e.mat.steel_galvanized": (None, None),
    "o3e.mat.lamp_emissive": (None, None),
    "o3e.mat.sign_face": (None, None),
    "o3e.mat.road_marking": (None, None),
    "o3e.mat.water": (None, None),
}
ROOF_NZ = 0.7                     # building faces with n_z >= this use the "up" set (roof)

# o3col physics_material -> BeamNG groundType (names from the game's art/groundmodels.json, 0.40.6). DEDUCED choices.
GROUND_TYPE = {"asphalt": "ASPHALT", "paving": "COBBLESTONE", "concrete": "ASPHALT", "grass": "GRASS", "soil": "DIRT",
               "sand": "SAND", "gravel": "GRAVEL", "metal": "METAL", "wood": "WOOD", "unknown": "ASPHALT"}
NO_COLLISION_PHYSICS = {"water_surface"}           # invariant I4

MAP_SUFFIX = {"color": ("_b.color.png", "baseColorMap"), "normal": ("_nm.normal.png", "normalMap"),
              "roughness": ("_r.data.png", "roughnessMap"), "ao": ("_ao.data.png", "ambientOcclusionMap")}
TEXTURE_PX = 1024                 # textures are resized to this edge (package size; ESTIMATE adequate at street level)
MARKING_COLOURS = {"white": (0.80, 0.80, 0.78), "yellow": (0.85, 0.62, 0.05)}


def pid(name: str) -> str:
    return str(uuid.uuid5(LEVEL_NS, name))


def visual_material_name(key: str) -> str:
    return "o3e_v_" + key.replace("o3e.mat.", "").replace(".", "_")


def collision_material_name(ground_type: str) -> str:
    return "o3e_col_" + ground_type.lower()


class TextureSets:
    """DEMO-3 texture sets: manifest-checked (sha256) files under raw/materials/<name>/. Absent or failing sets are
    recorded and fall back to flat colour."""

    def __init__(self, root):
        self.root = Path(root) if root else None
        self.sets, self.problems = {}, []
        self.extra_files = {}             # (set, kind) -> (path, manifest sha256) for kinds outside MAP_SUFFIX; NOT
        #                                   verified here (callers verify), so the default package is unchanged
        man = self.root / "manifest.json" if self.root else None
        if not man or not man.is_file():
            self.problems.append(f"no texture manifest at {man}")
            return
        doc = json.loads(man.read_text())
        for m in doc.get("materials", []):
            files, ok = {}, True
            for kind, rec in sorted(m.get("files", {}).items()):
                if kind not in MAP_SUFFIX:
                    self.extra_files[(m["name"], kind)] = (self.root / rec["file"], rec.get("sha256"))
                    continue
                p = self.root / rec["file"]
                if not p.is_file():
                    self.problems.append(f"{m['name']}: missing {rec['file']}")
                    ok = False
                    continue
                if hashlib.sha256(p.read_bytes()).hexdigest() != rec.get("sha256"):
                    self.problems.append(f"{m['name']}: sha256 mismatch for {rec['file']}")
                    ok = False
                    continue
                files[kind] = p
            if ok and "color" in files:
                rep = m.get("repeat_size_m") or m.get("repeat_size_estimate_m")
                self.sets[m["name"]] = {"files": files, "repeat_m": tuple(rep) if rep else None,
                                        "licence": m.get("licence"), "source_page": m.get("source_page"),
                                        "asset_id": m.get("asset_id")}
        self.normal_convention = doc.get("normal_convention", "")

    def get(self, name):
        return self.sets.get(name) if name else None


def material_key(o3e_id: str, up: bool) -> tuple:
    """(key used for the BeamNG material, texture set name or None) for one face orientation of one o3e material."""
    walls, ups = MATERIAL_MAP.get(o3e_id, (None, None))
    if walls != ups:
        return (f"{o3e_id}.{'roof' if up else 'wall'}", ups if up else walls)
    return (o3e_id, walls)


def write_textures(tex: TextureSets, set_name: str, out_dir: Path, rel_dir: str) -> dict:
    """Convert one set to PNG (TEXTURE_PX, normal green flipped for a DirectX-convention consumer: HYPOTHESIS that
    BeamNG expects DirectX normals) -> {stage field: package path}."""
    from PIL import Image
    s = tex.get(set_name)
    out = {}
    out_dir.mkdir(parents=True, exist_ok=True)
    for kind, path in sorted(s["files"].items()):
        suffix, field = MAP_SUFFIX[kind]
        im = Image.open(path)
        im = im.convert("RGB") if kind in ("color", "normal") else im.convert("L")
        if max(im.size) > TEXTURE_PX:
            im = im.resize((TEXTURE_PX, TEXTURE_PX), Image.LANCZOS)
        if kind == "normal" and "OpenGL" in tex.normal_convention:
            a = np.asarray(im).copy()
            a[:, :, 1] = 255 - a[:, :, 1]
            im = Image.fromarray(a)
        name = f"{set_name}{suffix}"
        im.save(out_dir / name, format="PNG", optimize=False, compress_level=6)
        out[field] = f"{rel_dir}/{name}"
    return out


def material_json(name, colour_linear, roughness, metallic, maps=None, ground_type=None, double_sided=False,
                  emissive=False, alpha_ref=None) -> dict:
    st = {"baseColorFactor": [round(float(c), 6) for c in colour_linear] + [1.0],
          "roughnessFactor": round(float(roughness), 4), "metallicFactor": round(float(metallic), 4)}
    if maps:
        st.update(maps)
        st["baseColorFactor"] = [1.0, 1.0, 1.0, 1.0]
    if emissive:
        st["emissive"] = True
    m = {"name": name, "mapTo": name, "class": "Material", "persistentId": pid("mat:" + name),
         "Stages": [st, {}, {}, {}], "version": 1.5, "materialTag0": "beamng", "materialTag1": "open3dearth"}
    if double_sided:
        m["doubleSided"] = True
    if alpha_ref is not None:          # DEMO-7 leaf cards. HYPOTHESIS: Material-level alphaTest/alphaRef (Torque3D
        m["alphaTest"] = True          # field names, 0..255), alpha from the baseColorMap alpha channel; unverified
        m["alphaRef"] = int(alpha_ref)  # in game
    if ground_type:
        m["groundType"] = ground_type
    return m


def ndjson(objs) -> str:
    return "".join(json.dumps(o, sort_keys=False, separators=(",", ":")) + "\n" for o in objs)


def rot_rows(fwd, up=(0.0, 0.0, 1.0)):
    """BeamNG rotationMatrix (rows = object X, Y, Z axes) for an object whose +Y looks along fwd."""
    y = np.asarray(fwd, np.float64)
    y = y / np.linalg.norm(y)
    x = np.cross(y, np.asarray(up, np.float64))
    x = x / np.linalg.norm(x)
    z = np.cross(x, y)
    return [round(float(v), 6) for v in np.concatenate([x, y, z])]


def scene_tree(level: str, tiles: list, spawn: dict, cameras: list, sky: list | None = None) -> dict:
    """{relative path: text} of main/**/items.level.json. tiles: [{"name", "shape", "position"}]. sky: the Sky group
    objects (DEMO-22 `--daylight`, look.sky_objects); None = the default sky below."""
    groups = ["Sky", "PlayerDropPoints", "CameraBookmarks", "O3E_Tiles"]
    files = {"main/items.level.json": ndjson([{"name": "MissionGroup", "class": "SimGroup",
                                               "persistentId": pid("MissionGroup"), "enabled": "1"}]),
             "main/MissionGroup/items.level.json": ndjson(
                 [{"name": g, "class": "SimGroup", "persistentId": pid("group:" + g), "__parent": "MissionGroup"}
                  for g in groups])}
    files["main/MissionGroup/Sky/items.level.json"] = ndjson(sky if sky is not None else [
        {"name": "theLevelInfo", "class": "LevelInfo", "persistentId": pid("LevelInfo"), "__parent": "Sky",
         "canvasClearColor": "black", "fogDensity": 0.0002, "fogAtmosphereHeight": 300, "gravity": -9.81,
         "visibleDistance": 3000, "globalEnviromentMap": "BNG_Sky_02_cubemap"},
        {"name": "sunsky", "class": "ScatterSky", "persistentId": pid("ScatterSky"), "__parent": "Sky",
         "position": [0, 0, 50], "skyBrightness": 40, "sunScale": [1, 0.95, 0.88, 1]},
        {"name": "tod", "class": "TimeOfDay", "persistentId": pid("TimeOfDay"), "__parent": "Sky",
         "position": [0, 0, 50], "axisTilt": 10, "play": False, "startTime": 0.1, "time": 0.1}])
    files["main/MissionGroup/PlayerDropPoints/items.level.json"] = ndjson([
        {"name": spawn["name"], "class": "SpawnSphere", "persistentId": pid("spawn:" + spawn["name"]),
         "__parent": "PlayerDropPoints", "position": spawn["position"], "rotationMatrix": spawn["rotationMatrix"],
         "dataBlock": "SpawnSphereMarker", "radius": 1, "enabled": "1"}])
    files["main/MissionGroup/CameraBookmarks/items.level.json"] = ndjson([
        {"name": c["name"], "internalName": c["name"], "class": "CameraBookmark", "persistentId": pid("cam:" + c["name"]),
         "__parent": "CameraBookmarks", "position": c["position"], "rotationMatrix": c["rotationMatrix"],
         "dataBlock": "CameraBookmarkMarker"} for c in cameras])
    files["main/MissionGroup/O3E_Tiles/items.level.json"] = ndjson([
        {"name": t["name"], "class": "TSStatic", "persistentId": pid("tile:" + t["name"]), "__parent": "O3E_Tiles",
         "position": t["position"], "shapeName": t["shape"], "collisionType": "Collision Mesh"} for t in tiles])
    return files


def info_json(level: str, spawn_name: str, size_m: int, preview: str | None) -> str:
    info = {"title": "Open3DEarth Rotterdam street demo (DEMO-2)",
            "description": "Generated by the open3dearth BeamNG adapter from a compiled Rotterdam slice. Local test "
                           "build; not for distribution (see README next to the package).",
            "previews": [preview] if preview else [], "size": [size_m, size_m], "authors": "open3dearth (generated)",
            "defaultSpawnPointName": spawn_name,
            "spawnPoints": [{"translationId": "Route start", "objectname": spawn_name}],
            "supportsTraffic": False}
    return json.dumps(info, indent=2) + "\n"
