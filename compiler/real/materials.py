"""M3-V: engine-independent material table (o3e.materials v1) + per-feature material assignment with its rule.

Ownership: THIS module owns material semantics (id, semantic class, PBR metal/rough factors, physical-property classes)
and the mapping from the scene's `material` attribute (set by scene.py / scene_no.py from source classes) to a material
id. products_real.PALETTE / PHYSICS stay the visual/collision builders' flat lookups; a consistency test keeps them
aligned with this table. Values are classes, not coefficients: no numeric friction/permeability is sourced (BNE uses
BeamNG groundmodels by name, not reusable), so numeric fields are null with the reason.

Conventions (recorded in every materials.json):
  PBR       glTF 2.0 metallic-roughness; base colour linear factors from sRGB; no textures shipped (MATERIAL-LEVEL detail
            is a later texture binding keyed by material id; CC0 sets such as ambientCG/Poly Haven fit by class).
  UV0       world-space planar: u = east / tile_m, v = north / tile_m (ground, roads), or u = along-wall / tile_m,
            v = up / tile_m (vertical); triplanar-ready. Computed by consumers from positions, NOT stored per vertex.
  UV1       reserved (lightmap / detail atlas); not emitted.
  normals   visual-only (products_real crease normals, M3-T); authority has none. Tangents: MikkTSpace by the consumer.
  content   PHYSICAL surfaces carry physics_class; VISUAL-ONLY assets (foliage) carry physics_class null.
"""
from __future__ import annotations

from .. import canon

MATERIALS_VERSION = "o3e-materials@1"
SCHEMA = "o3e.materials"
SCHEMA_VERSION = 1

# id -> (semantic class, sRGB base colour, roughness permille, metallic permille, physics_class, permeability, drainage,
#        friction_class, uv tile_m mm)
_T = {
    "asphalt":          ("road_surface", (62, 62, 68), 900, 0, "asphalt", "impermeable", "surface_runoff", "paved", 4000),
    "asphalt_red":      ("road_surface", (158, 72, 62), 900, 0, "asphalt", "impermeable", "surface_runoff", "paved", 4000),
    "paving_block":     ("paving", (170, 165, 155), 850, 0, "paving", "semi_permeable", "joint_infiltration", "paved", 2000),
    "open_paving":      ("paving", (142, 137, 122), 900, 0, "paving", "permeable", "infiltration", "paved_rough", 2000),
    "ballast_gravel":   ("gravel", (118, 108, 98), 950, 0, "gravel", "permeable", "infiltration", "loose", 2000),
    "grass":            ("vegetated_ground", (96, 142, 70), 950, 0, "grass", "permeable", "infiltration", "vegetated", 4000),
    "shrub_ground":     ("vegetated_ground", (62, 112, 56), 970, 0, "grass", "permeable", "infiltration", "vegetated", 4000),
    "soil":             ("bare_ground", (152, 137, 112), 950, 0, "soil", "permeable", "infiltration", "loose", 4000),
    "sand":             ("bare_ground", (212, 197, 152), 950, 0, "sand", "permeable", "infiltration", "loose", 4000),
    "water":            ("water", (52, 96, 146), 50, 0, "water_surface", "water", "open_water", "water", 8000),
    "concrete":         ("built_surface", (182, 178, 170), 800, 0, "concrete", "impermeable", "surface_runoff", "paved", 4000),
    "masonry":          ("built_surface", (132, 126, 120), 850, 0, "concrete", "impermeable", "surface_runoff", "paved", 2000),
    "facade_generic":   ("building", (208, 198, 182), 800, 0, "concrete", "impermeable", "roof_drain", "paved", 3000),
    "road_marking":     ("marking", (255, 216, 0), 600, 0, None, None, None, None, 1000),
    "bark":             ("vegetation_part", (92, 70, 52), 950, 0, "wood", None, None, None, 1000),
    "foliage":          ("vegetation_part", (58, 104, 50), 900, 0, None, None, None, None, 1000),
    "steel_galvanized": ("street_furniture", (150, 154, 158), 450, 1000, "metal", None, None, None, 1000),
    "lamp_emissive":    ("street_furniture", (255, 236, 190), 300, 0, None, None, None, None, 1000),
    "timber":           ("street_furniture", (128, 96, 64), 850, 0, "wood", None, None, None, 1000),      # M3-V2 bench
    "sign_face":        ("street_furniture", (226, 228, 230), 400, 0, "metal", None, None, None, 1000),   # M3-V2 sign
}

# scene `material` attribute -> material id (rule = DEDUCED from the source class that set the attribute)
FROM_SCENE = {"asphalt": "asphalt", "bike_path": "asphalt_red", "transit_lane": "asphalt", "parking": "asphalt",
              "pavement": "paving_block", "paved": "paving_block", "paved_open": "open_paving", "rail_bed": "ballast_gravel",
              "verge": "soil", "verge_grass": "grass", "grass": "grass", "vegetation": "shrub_ground", "sand": "sand",
              "yard": "soil", "bare": "soil", "ground": "soil", "water": "water", "quay": "concrete",
              "building": "facade_generic", "concrete": "concrete", "wall": "masonry", "structure": "concrete",
              "tunnel_lining": "concrete", "kerb_stone": "concrete", "centerline": "road_marking", "bark": "bark", "metal": "steel_galvanized"}
# feature class -> default when the feature has no material attribute (rule = DEFAULT, weaker than DEDUCED)
CLASS_DEFAULT = {"building": "facade_generic", "road": "asphalt", "terrain": "soil", "water": "water",
                 "road_centerline": "road_marking", "bridge_structure": "concrete", "bridge_pier": "concrete",
                 "bridge_abutment": "concrete", "bank_wall": "masonry", "structure": "concrete",
                 "tunnel_bore": "concrete", "tunnel_portal": "concrete", "tunnel_road": "asphalt",
                 "deck_surface": "asphalt", "road_verge": "soil", "ground_unclassified": "soil",
                 "footway": "paving_block", "kerb": "concrete"}        # M3-T3 classes


def _lin(c):
    v = c / 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def table() -> list:
    out = []
    for mid in sorted(_T):
        sem, rgb, rough, metal, phys, perm, drain, fric, tile = _T[mid]
        out.append({"id": "o3e.mat." + mid, "semantic_class": sem, "srgb": list(rgb),
                    "pbr": {"base_color_factor_ppm": [int(round(_lin(c) * 1e6)) for c in rgb] + [1000000],
                            "roughness_permille": rough, "metallic_permille": metal},
                    "physics_class": phys, "permeability_class": perm, "drainage_class": drain,
                    "friction_class": fric, "friction_coefficient": None, "infiltration_rate": None,
                    "uv_tile_mm": tile})
    return out


def assign(feature_class: str, material_attr: str):
    """(material_id, rule, evidence) for one feature. Unknown material strings fail loudly (no silent default)."""
    if material_attr:
        if material_attr not in FROM_SCENE:
            raise KeyError(f"material attribute {material_attr!r} has no material table entry")
        return "o3e.mat." + FROM_SCENE[material_attr], f"attr:material={material_attr}", "DEDUCED"
    if feature_class in CLASS_DEFAULT:
        return "o3e.mat." + CLASS_DEFAULT[feature_class], f"class:{feature_class}", "DEFAULT"
    return None, f"class:{feature_class}", "UNKNOWN"


def materials_doc(features: list) -> bytes:
    """materials.json: the table + one assignment per feature (sorted by feature_id). features = parsed records."""
    rows = []
    for f in sorted(features, key=lambda f: f["feature_id"]):
        mat = ""
        for k, v in f["attributes"]:
            if k == "material":
                mat = v
        mid, rule, ev = assign(f["class"], mat)
        rows.append([f["feature_id"], mid, rule, ev])
    doc = {"schema": SCHEMA, "schema_version": SCHEMA_VERSION, "builder": MATERIALS_VERSION,
           "conventions": {"pbr": "glTF 2.0 metallic-roughness; factors linear, ppm/permille integers",
                           "uv0": "world-space planar, tile = uv_tile_mm; computed by consumer (triplanar-ready)",
                           "uv1": "reserved (lightmap/detail); not emitted",
                           "normals": "visual-only (crease normals in visual.glb); tangents MikkTSpace by consumer",
                           "coefficients": "null = not sourced; classes only"},
           "materials": table(), "assignment_columns": ["feature_id", "material_id", "rule", "evidence"],
           "assignments": rows}
    return canon.canonical_bytes(doc)
