"""EDIT-25/27: the shareable PACKAGE of a release, BUILT from a closed projection and scanned as a whole (research/places/edit25/DESIGN.md,
research/places/edit27/GUARANTEE.md).

WHAT THE PACKAGE PROMISES (owner decision, EDIT-27): it contains NO denied identifier and NO private record's content (every string, number
and byte is built from decoded, allowlisted, typed values). Its input digests are PUBLIC-PROJECTION digests (a function of the package's
own features only) and its observation ids are derived AFTER projection. It does NOT promise that its geometry is independent of private
inputs: a road, bridge or terrain feature that merely passes near or through a private zone, or that was fitted from a source line that
extends beyond the window (whole-line retention of NVDB), is allowed, and its shape may depend on records that are not in the package.
Nothing here claims independence of the geometry from private data; GUARANTEE.md lists what remains dependent.

A package holds exactly three files and nothing else:
  manifest.json   o3e.package/1: an ALLOWLISTED projection with PINNED values (compiler, builders, digests, input labels).
  features.arrow  regenerated CANONICALLY from decoded records: per-feature-class ATTRIBUTE ALLOWLISTS with typed values, typed external keys,
                  observation ids derived from the projected record. Unknown attributes and failing values are DROPPED by the builder and
                  REFUSED by the scanner.
  visual.glb      REGENERATED from approved geometry/rendering fields only (positions, indices, materials, node identity), normals recomputed,
                  no unused accessors; the scanner requires the canonical bytes.
Every string is scanned after NFKC + removal of format/control characters + full Unicode case folding; the denylist is folded identically.
Identifiers of the OSM shape (way/N, node/N, relation/N) appear only as typed external keys of features in the package."""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
import re
import secrets
import shutil
import struct
import math
import unicodedata
from pathlib import Path

from .. import COMPILER_VERSION, canon
from .. import product_formats as pf
from . import safeio
from .ui import privacy

PACKAGE_SCHEMA, PACKAGE_VERSION = "o3e.package", 1
FILES = ("manifest.json", "features.arrow", "visual.glb")
MANIFEST_KEYS = {"schema", "schema_version", "region", "bbox_mm", "crs_epsg", "vertical_epsg", "profile", "frame", "compiler", "builders",
                 "inputs", "products"}
INPUT_KEYS = {"name", "source_id", "licence_id", "digest"}
# values pinned by the package (EDIT-27 5): never copied from a release
PKG_COMPILER = COMPILER_VERSION
PKG_BUILDERS = {"features": "features-arrow@2", "visual": "o3e-package-glb@1"}
GLB_GENERATOR = "open3dearth package " + PKG_BUILDERS["visual"]
DIGEST_RE = re.compile(r"sha256:[0-9a-f]{64}\Z")
LICENCE_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9.+_-]{0,60}\Z")
SOURCE_ID_RE = re.compile(r"[a-z0-9][a-z0-9._-]{0,60}\Z")
INPUT_NAME_RE = re.compile(r"[a-z0-9][a-z0-9_.-]{0,40}\Z")
CAP = 1 << 31
ANY_ID = re.compile(r"(?:way|node|relation)/[0-9]+")
DIGIT_RUN = re.compile(r"[0-9]{6,}")
NAME_RE = re.compile(r"(?:[^\W_]|[ .,;'\u2019&()+:/#\u2013\u2014\u00d7-]){0,80}\Z")
TOK_RE = re.compile(r"(?:[^\W_]|[_.+:()=;,>~|/' \"%@-]){0,240}\Z")
COLOR_RE = re.compile(r"#[0-9a-f]{6}\Z")
HEX_RE = re.compile(r"sha256:[0-9a-f]{64}\Z")
HEXLIKE_RE = re.compile(r"(?:sha256:|obs-)?[0-9a-f]{32,}\Z")
SAFE_TEXT = TOK_RE

# ---- per-feature-class ATTRIBUTE ALLOWLISTS (EDIT-27 2) -----------------------------------------------------------------------------------
# A package carries ONLY these attributes, with a typed value. Keys that name source records (coastline_ways, corridor_v1,
# removed_on_structures, nvdb_portal_structures, bag3d_part_ids, nvdb_bru, nvdb_bru_members, nvdb_bridge, nvdb_brutusnummer, refline_site,
# refline_owner, detect_key, sources, src_jte_id_beg/end, src_bag_pnd, osm_ref_bygningsnr, deck_fit_group, part_lineage, roof_part_ids)
# are on no list. Derived from every release product compiled so far (union of attribute keys per class); a class that is not listed here
# is refused. A NEW compiler attribute is dropped until it is added here.
_CLASS_ATTR_TEXT = {
    "bank_wall": "bgt_level level material shore_surface_max_mm z_rule",
    "bench": "anchor_qx anchor_qy anchor_qz asset asset_id content_class evidence height_mm height_source level line_length_mm match_mm material registry_type seed type_class visual yaw_mdeg",
    "bridge_abutment": "bgt_level length_mm level material nvdb_name refline_kind refline_lane_count refline_plan_dev_mm s_mm width_rule z_rule",
    "bridge_pier": "base_mm bgt_level centreline_length_mm declared_longest_span_mm level material n_spans refline_bearing_shift_mm shift_mm spacing_mm src_bronhouder src_type_overbruggingsdeel support_count_basis support_rule top_mm trimmed_mm2 z_displacement_mm z_edits z_rule z_source_mm",
    "bridge_structure": "bgt_level clipped_by_region deck_at_grade_cells deck_clamp_max_mm deck_fit_influence_permille deck_fit_mad_mm deck_fit_n_inlier deck_fit_n_points deck_fit_rmse_inlier_mm deck_fit_robust_sd_mm deck_fit_status deck_ground_landings deck_landing_corr_max_mm deck_landings deck_lower_deck_push_max_mm deck_obs_max_dev_mm deck_plateau_mm deck_thickness_mm deck_z_edit_max_mm deck_z_fit_code_permille deck_z_observed_permille deck_z_source elevated_area_mm2 lateral_nodes level material nvdb_bredde_mm nvdb_bru_kategori nvdb_byggeaar nvdb_byggverkstype nvdb_lengde_mm nvdb_lengste_spenn_mm nvdb_materialtype nvdb_name nvdb_status refline_inserted_corners refline_kind refline_lane_count refline_plan_dev_mm s_range_mm slab_runs slab_s_ranges_mm src_bronhouder src_overbrugging_is_beweegbaar src_type src_type_overbruggingsdeel stations surface_model thickness_max_mm thickness_min_mm trimmed_mm2 underside_triangles width_mm width_rule z_rule",
    "building": "bag3d_h_dak_70p_mm bag3d_h_dak_max_mm bag3d_h_maaiveld_mm bag3d_rmse_lod22_mm bag3d_roof_faces base_mm base_rule bgt_level building_faces_to_ground_mm2 building_split_parts cmp_dom_minus_dtm_p90_mm cmp_note content_class detail_version emissive_kind emissive_regions facade_bay_mm facade_channel facade_content_class facade_kind facade_model facade_storey_mm floors floors_kind footprint_clean_move_mm height_prov level lidar_cells lidar_roof_cover_permille lidar_roof_p10_mm lidar_roof_p90_mm lod material material_prov material_roof material_walls osm_addr_housenumber osm_addr_street osm_building osm_building_levels osm_building_material osm_height osm_name osm_roof_angle osm_roof_levels osm_roof_shape roof_band_mm2 roof_colour roof_content_class roof_eave_mm roof_edit_max_mm roof_edit_vertices roof_fallback roof_height_rule roof_material_class roof_material_kind roof_mm roof_part_areas_dm2 roof_pieces roof_rect_permille roof_rule_counts roof_shape_prov roof_slope_raise_mm roof_template roof_type roof_type_kind roof_uncovered_mm2 rounds shore_surface_max_mm src_bronhouder tint_roof_srgb tint_walls_srgb trimmed_mm2 usage usage_kind wall_content_class z_displacement_mm z_edits z_rule z_source_mm",
    "deck_surface": "bgt_level clipped_by_region deck_at_grade_cells deck_clamp_max_mm deck_fit_influence_permille deck_fit_mad_mm deck_fit_n_inlier deck_fit_n_points deck_fit_rmse_inlier_mm deck_fit_robust_sd_mm deck_fit_status deck_ground_landings deck_landing_corr_max_mm deck_landings deck_lower_deck_push_max_mm deck_obs_max_dev_mm deck_plateau_mm deck_z_fit_code_permille deck_z_observed_permille deck_z_source material src_bronhouder src_fysiek_voorkomen surface_model trimmed_mm2 z_rule",
    "footway": "bgt_level clipped_by_region deck_at_grade_cells deck_clamp_max_mm deck_fit_influence_permille deck_fit_mad_mm deck_fit_n_inlier deck_fit_n_points deck_fit_rmse_inlier_mm deck_fit_robust_sd_mm deck_fit_status deck_ground_landings deck_landing_corr_max_mm deck_landings deck_lower_deck_push_max_mm deck_obs_max_dev_mm deck_plateau_mm deck_z_fit_code_permille deck_z_observed_permille deck_z_source kerb_raise_max_mm kerb_raised_vertex_permille level material material_rule osm_highway osm_kerb osm_name osm_oneway osm_surface osm_width ramp_evidence ramp_run_mm ramp_sites ramp_width_mm refline_conform_max_mm refline_cut_mm2 shading shore_surface_max_mm src_adresse src_bronhouder src_detaljniva src_felt src_functie src_fysiek_voorkomen src_lanes src_segment_type src_type_veg src_vegsystemreferanse surface_model trimmed_mm2 width_evidence width_mm width_rule z_inferred_permille z_rule z_shore_lift_max_mm",
    "ground_unclassified": "class_note material parts shading z_inferred_permille z_rule z_shore_lift_max_mm",
    "kerb": "bgt_level collision kerb_group_has_observed_steps kerb_h_max_mm kerb_h_mm kerb_h_p50_mm kerb_h_rule kerb_height_floored kerb_height_observed kerb_inferred_length_mm kerb_length_mm kerb_observed_length_mm kerb_observed_support_permille kerb_rule level material shore_surface_max_mm wedge_tri_count wedge_tri_from wedge_tri_sig z_rule",
    "pole": "anchor_qx anchor_qy anchor_qz asset asset_id content_class evidence height_mm height_source level match_mm material proxy_diameter_mm proxy_height_mm registry_type road_distance_mm seed type_class visual yaw_mdeg",
    "road": "bgt_level bore_offset_mm clipped_by_region cut_len_mm deck_at_grade_cells deck_clamp_max_mm deck_fit_influence_permille deck_fit_mad_mm deck_fit_n_inlier deck_fit_n_points deck_fit_rmse_inlier_mm deck_fit_robust_sd_mm deck_fit_status deck_ground_landings deck_landing_corr_max_mm deck_landings deck_lower_deck_push_max_mm deck_obs_max_dev_mm deck_plateau_mm deck_z_fit_code_permille deck_z_observed_permille deck_z_source height_rule kerb_h_mm kerb_h_rule lateral_nodes level material material_rule material_surface nvdb_name osm_highway osm_lanes osm_name osm_oneway osm_parking_both osm_parking_lane_both osm_service osm_surface osm_width refline_carved_cells refline_conform_max_mm refline_cut_mm2 refline_inserted_corners refline_kind refline_lane_count refline_plan_dev_mm s_range_mm shading shore_surface_max_mm src_adresse src_bronhouder src_detaljniva src_felt src_functie src_fysiek_voorkomen src_lanes src_segment_type src_type_veg src_vegsystemreferanse src_z_sentinel stations surface_model tint_surface_srgb trimmed_mm2 width_evidence width_mm width_rule z_inferred_permille z_rule z_shore_lift_max_mm",
    "road_centerline": "material osm_highway osm_lanes osm_name osm_oneway osm_parking_both osm_parking_lane_both osm_service osm_surface osm_width over_deck_permille part shore_surface_max_mm src_alt_naam src_bst_code src_geobron_nm src_rel_hoogte src_rijrichtng src_stt_naam src_wegbehsrt width_evidence width_mm width_rule z_rule",
    "road_verge": "bgt_level clipped_by_region deck_at_grade_cells deck_clamp_max_mm deck_fit_influence_permille deck_fit_mad_mm deck_fit_n_inlier deck_fit_n_points deck_fit_rmse_inlier_mm deck_fit_robust_sd_mm deck_fit_status deck_ground_landings deck_landing_corr_max_mm deck_landings deck_lower_deck_push_max_mm deck_obs_max_dev_mm deck_plateau_mm deck_z_fit_code_permille deck_z_observed_permille deck_z_source material shading src_bronhouder src_functie src_fysiek_voorkomen surface_model trimmed_mm2 z_inferred_permille z_rule z_shore_lift_max_mm",
    "sign": "anchor_qx anchor_qy anchor_qz asset asset_id content_class evidence height_mm height_source level line_length_mm match_mm material registry_type seed type_class visual yaw_mdeg",
    "streetlight": "anchor_qx anchor_qy anchor_qz asset asset_id content_class evidence height_mm height_source level match_mm material proxy_diameter_mm proxy_height_mm registry_type road_distance_mm rule seed type_class visual yaw_mdeg",
    "structure": "bgt_level clipped_by_region deck_at_grade_cells deck_clamp_max_mm deck_fit_influence_permille deck_fit_mad_mm deck_fit_n_inlier deck_fit_n_points deck_fit_rmse_inlier_mm deck_fit_robust_sd_mm deck_fit_status deck_ground_landings deck_landing_corr_max_mm deck_landings deck_lower_deck_push_max_mm deck_obs_max_dev_mm deck_plateau_mm deck_z_fit_code_permille deck_z_observed_permille deck_z_source material src_bronhouder src_plus_type src_type surface_model surface_model_reason trimmed_mm2 z_inferred_permille z_rule z_shore_lift_max_mm",
    "terrain": "bgt_level class_note kerb_raise_max_mm kerb_raised_vertex_permille level material parts refline_conform_max_mm refline_cut_mm2 shading shore_surface_max_mm src_bronhouder src_fysiek_voorkomen tint_surface_srgb trimmed_mm2 z_inferred_permille z_rule z_shore_lift_max_mm",
    "tree": "anchor_qx anchor_qy anchor_qz asset asset_id content_class crown_diameter_mm crown_form evidence height_mm height_source leaf_type level match_mm material proxy_diameter_mm proxy_height_mm registry_type relocated_mm seasonal_trait seed species_class trunk_diameter_mm visual yaw_mdeg",
    "tunnel_bore": "bore_offset_mm clear_height_mm height_rule level material nvdb_name run_m width_mm width_rule z_rule",
    "tunnel_portal": "bore_offset_mm cut_len_mm height_rule level material nvdb_name trimmed_mm2 width_rule z_rule",
    "tunnel_road": "bore_offset_mm clear_height_mm height_rule level material nvdb_name run_m width_mm width_rule z_rule",
    "water": "bgt_level level material osm_water pond_below_max_ring_mm pond_below_min_ring_mm refline_conform_max_mm refline_cut_mm2 src_bronhouder src_plus_type src_type trimmed_mm2 water_level_mm z_rule",}
CLASS_ATTRS = {c: frozenset(t.split()) for c, t in _CLASS_ATTR_TEXT.items()}
INT_KEYS = frozenset("""
    anchor_qx anchor_qy anchor_qz bag3d_h_dak_70p_mm bag3d_h_dak_max_mm bag3d_h_maaiveld_mm bag3d_rmse_lod22_mm 
    bag3d_roof_faces base_mm bgt_level bore_offset_mm building_faces_to_ground_mm2 building_split_parts 
    centreline_length_mm clear_height_mm clipped_by_region cmp_dom_minus_dtm_p90_mm crown_diameter_mm cut_len_mm 
    deck_at_grade_cells deck_clamp_max_mm deck_fit_influence_permille deck_fit_mad_mm deck_fit_n_inlier deck_fit_n_points 
    deck_fit_rmse_inlier_mm deck_fit_robust_sd_mm deck_ground_landings deck_landing_corr_max_mm deck_landings 
    deck_lower_deck_push_max_mm deck_obs_max_dev_mm deck_plateau_mm deck_thickness_mm deck_z_edit_max_mm 
    deck_z_fit_code_permille deck_z_observed_permille declared_longest_span_mm elevated_area_mm2 facade_bay_mm 
    facade_storey_mm floors footprint_clean_move_mm height_mm kerb_group_has_observed_steps kerb_h_max_mm kerb_h_mm 
    kerb_h_p50_mm kerb_height_floored kerb_height_observed kerb_inferred_length_mm kerb_length_mm kerb_observed_length_mm 
    kerb_observed_support_permille kerb_raise_max_mm kerb_raised_vertex_permille lateral_nodes length_mm level lidar_cells 
    lidar_roof_cover_permille lidar_roof_p10_mm lidar_roof_p90_mm line_length_mm match_mm n_spans nvdb_bredde_mm 
    nvdb_lengde_mm nvdb_lengste_spenn_mm over_deck_permille part parts pond_below_max_ring_mm pond_below_min_ring_mm 
    proxy_diameter_mm proxy_height_mm ramp_run_mm ramp_sites ramp_width_mm refline_bearing_shift_mm refline_carved_cells 
    refline_conform_max_mm refline_cut_mm2 refline_inserted_corners refline_lane_count refline_plan_dev_mm relocated_mm 
    road_distance_mm roof_band_mm2 roof_eave_mm roof_edit_max_mm roof_edit_vertices roof_mm roof_pieces roof_rect_permille 
    roof_slope_raise_mm roof_uncovered_mm2 rounds s_mm seed shift_mm shore_surface_max_mm slab_runs spacing_mm src_lanes 
    src_z_sentinel stations thickness_max_mm thickness_min_mm top_mm trimmed_mm2 trunk_diameter_mm underside_triangles 
    water_level_mm wedge_tri_count wedge_tri_from wedge_tri_sig width_mm yaw_mdeg z_displacement_mm z_inferred_permille 
    z_shore_lift_max_mm z_source_mm""".split())
NAME_KEYS = frozenset({"osm_name", "osm_addr_street", "osm_addr_housenumber", "nvdb_name", "src_adresse", "src_alt_naam", "src_stt_naam",
                       "src_vegsystemreferanse", "src_geobron_nm", "species_class"})
COLOR_KEYS = frozenset({"tint_roof_srgb", "tint_walls_srgb", "tint_surface_srgb", "roof_colour"})
HEX_KEYS = frozenset({"asset_id"})

# ---- typed external keys (EDIT-27 2): (source_id, key) must match the registry; unknown sources are refused ----------------------------------
_OSMK = r"(?:way|node|relation)/[0-9]{1,12}(?:#[a-z0-9_.-]{1,40}){0,3}"
_COAST = r"coastline-sea:[a-z0-9_]{1,60}(?:#[a-z0-9_.-]{1,40}){0,3}"
_NVDB = r"[a-z0-9]{1,16}(?:-[0-9]{1,6}){0,2}(?:#[a-z0-9_.:-]{1,48}){0,3}"
_TILE = r"terrain-tile:E-?[0-9]{1,8}N-?[0-9]{1,8}(?:#[a-z0-9_.-]{1,24}){0,2}"
_TREE = r"(?:tree|pole):r[0-9]{1,6}c[0-9]{1,6}"
_BGT = r"[A-Z][0-9]{4}\.[0-9a-f]{32}(?:#[a-z0-9_.-]{1,24}){0,2}"
_DERIVED = r"[a-z0-9_-]{1,40}:[a-z0-9_]{1,60}(?:#[a-z0-9_.-]{1,24}){0,2}"
_LAMP = r"lamp:no\.nvdb\.[a-z]{1,12}:[a-z0-9._#-]{1,80}:[0-9]{1,4}"
_OPS = r"[a-z0-9_.:/-]{1,60}"
EXTERNAL_KEY_SHAPES = {
    "org.osm.overpass": f"{_OSMK}|{_COAST}", "org.osm.furniture": _OSMK, "syn-toy-osm": _OSMK,
    "no.nvdb.vegnett": f"{_NVDB}|{_LAMP}", "no.nvdb.bru": f"{_NVDB}|{_LAMP}", "no.nvdb.tunnellop": _NVDB, "nl.nwb.wegvakken": _NVDB,
    "no.hoydedata.dtm1": _TILE, "us.usgs.3dep.dem1m": _TILE, "syn-toy-dem": _TILE,
    "no.hoydedata.canopy": _TREE, "us.usgs.3dep.canopy": _TREE, "syn-toy-veg": _TREE, "nl.ahn4.canopy": _TREE,
    "o3e.derived": _DERIVED, "local.ops.toy": _OPS,
}
for _s in ("begroeidterreindeel", "bord", "kunstwerkdeel_vlak", "onbegroeidterreindeel", "ondersteunendwegdeel", "overbruggingsdeel",
           "overigbouwwerk", "paal", "pand", "scheiding_vlak", "vegetatieobject_punt", "waterdeel", "wegdeel"):
    EXTERNAL_KEY_SHAPES["nl.bgt." + _s] = _BGT
EXTERNAL_KEY_RES = {s: re.compile("(?:" + r + ")") for s, r in EXTERNAL_KEY_SHAPES.items()}  # grouped; always used with fullmatch
KIND_RE = re.compile(r"[A-Za-z0-9_.-]{1,40}\Z")
FEATURE_ID_RE = re.compile(r"f-[a-z0-9_-]{1,24}-[0-9]{1,12}\Z")


class Refused(privacy.PrivacyError):
    """the package cannot be built or does not pass the scan; the message is fixed text (never data)"""


class PublishedUncertain(Refused):
    """the verified package IS at the destination (the no-replace rename happened); only the final directory fsync failed, so durability
    across a power loss is uncertain. Reported separately from a refusal (EDIT-27 4)."""


# ---- the text rule: NFKC + full case fold, applied identically to the denylist and to every scanned string -------------------------------
def fold(s: str) -> str:
    s = unicodedata.normalize("NFKC", str(s))
    s = "".join(c for c in s if unicodedata.category(c) not in ("Cf", "Cc") or c in "\n\t ")
    return unicodedata.normalize("NFKC", s.casefold())


def _squash(f: str) -> str:
    return re.sub(r"\s+", "", f)


_OSM_FORM = re.compile(r"(?:way|node|relation)/([0-9]+)\Z")


class FoldedDenylist(privacy.Denylist):
    """the pinned denylist with the ONE folding text rule of this module (key, text and decoded-object tests). privacy.check_glb takes it
    as `deny`, so the GLB is scanned by the same rule. EDIT-27 2: a denied key of the OSM shape (way/N) is found as a SUBSTRING of the
    folded text and of the whitespace-squashed text (way/424242suffix, way/42<newline>4242), and its bare number (6+ digits) is found as
    a digit run in any string and as an integer value (424242)."""

    @classmethod
    def of(cls, d):
        return d if isinstance(d, cls) else cls(d.keys, d.discs, d.polys, d.crs)

    def _forms(self):
        out = set()
        for k in self.keys:
            out.add(fold(k))
            out.add(fold(k[5:]) if k.startswith("tree:") else fold("tree:" + k))
        return {f for f in out if f}

    def _prep(self):
        c = self.__dict__.get("_prep_cache")
        if c is None:
            forms = self._forms()
            osm = {f for f in forms if _OSM_FORM.match(f)}
            nums = {_OSM_FORM.match(f).group(1) for f in osm}
            nums = {n for n in nums if len(n) >= 6}
            rest = sorted(forms - osm, key=len, reverse=True)
            rx = re.compile("(?<![a-z0-9_])(?:" + "|".join(re.escape(k) for k in rest) + ")(?![a-z0-9_])") if rest else None
            nrx = re.compile("(?<![0-9])(?:" + "|".join(sorted(re.escape(n) for n in nums)) + ")(?![0-9])") if nums else None
            c = self.__dict__["_prep_cache"] = (rx, tuple(sorted(osm)), nrx, frozenset(nums))
        return c

    def token_re(self):
        return self._prep()[0]

    def key_denied(self, key: str) -> bool:
        return fold(key) in self._forms()

    def _str_denied(self, s: str, numeric=False) -> bool:
        rx, osm, nrx, _ = self._prep()
        f = fold(s)
        if rx is not None and rx.search(f):
            return True
        if osm or nrx is not None:
            sq = _squash(f)
            if any(o in f or o in sq for o in osm):
                return True
            # the bare number is looked for only where a number can be a record id (attribute and key values of a feature): never in JSON
            # structure (offsets, counts) or digests, where a 6-digit coincidence would refuse an honest package
            if numeric and nrx is not None and not HEXLIKE_RE.match(f) and (nrx.search(f) or nrx.search(sq)):
                return True
        return False

    def text_denied(self, text) -> bool:
        if not self._forms():
            return False
        if isinstance(text, (bytes, bytearray)):
            raw = bytes(text)
            text = raw.decode("utf-8", "replace")
            if "\\" in text:
                try:
                    if self.obj_denied(json.loads(raw)):
                        return True
                except (ValueError, RecursionError):
                    pass
        return self._str_denied(text)

    def obj_denied(self, obj, depth=0, numeric=False) -> bool:
        """`numeric=True` (attribute and key values of a feature): a bare denied number is also found as a digit run and as an integer value"""
        if not self._forms():
            return False
        if depth > 64:
            return True
        if isinstance(obj, str):
            return self._str_denied(obj, numeric)
        if isinstance(obj, bool):
            return False
        if isinstance(obj, int):
            return numeric and str(abs(obj)) in self._prep()[3]
        if isinstance(obj, dict):
            return any(self.obj_denied(k, depth + 1, numeric) or self.obj_denied(v, depth + 1, numeric) for k, v in obj.items())
        if isinstance(obj, (list, tuple)):
            return any(self.obj_denied(v, depth + 1, numeric) for v in obj)
        return False


def _strings(obj, depth=0):
    if depth > 64:
        raise Refused("the package has absurd nesting")
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from _strings(k, depth + 1)
            yield from _strings(v, depth + 1)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from _strings(v, depth + 1)


def _no_dups(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError("duplicate member")
        d[k] = v
    return d


def _read(dirp: Path, name: str) -> bytes:
    try:
        fd = os.open(dirp / name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        return safeio.read_regular_fd(fd, CAP, False)
    except OSError:
        raise Refused("a file of the release or package is missing, unreadable, or not a regular file") from None


# ---- the identifier rule (EDIT-27 2): ONE rule for attribute values, manifest strings and GLB strings -------------------------------------
def id_problem(s: str, digits=True) -> bool:
    """True if the string names a source record: a way/node/relation reference (in any spelling the fold and whitespace removal reveal) or,
    when `digits`, a run of 6+ digits. Applied to every free string of the package other than typed external keys."""
    f = fold(s)
    sq = _squash(f)
    if ANY_ID.search(f) or ANY_ID.search(sq):
        return True
    return bool(digits and (DIGIT_RUN.search(f) or DIGIT_RUN.search(sq)))


RANGE_KEYS = frozenset({"s_range_mm", "slab_s_ranges_mm", "run_m", "roof_part_areas_dm2", "z_edits"})
RANGE_RE = re.compile(r"[a-z_:0-9;,.+-]{0,4000}\Z")


def attr_value_ok(key: str, v) -> bool:
    """the typed value rule of one allowlisted attribute"""
    if key in INT_KEYS:
        return type(v) is int and -(1 << 62) < v < (1 << 62)
    if type(v) is not str:
        return False
    if key in HEX_KEYS:
        return HEX_RE.match(v) is not None
    if key in COLOR_KEYS:
        return COLOR_RE.match(v) is not None
    if key in RANGE_KEYS:
        return RANGE_RE.match(v) is not None and not id_problem(v, digits=False)
    rx = NAME_RE if key in NAME_KEYS else TOK_RE
    return rx.match(v) is not None and not id_problem(v)


def input_label_ok(source_id: str, licence_id: str) -> bool:
    """the source and licence labels of a manifest input are PINNED to the authoritative registries: the source must be covered by exactly one
    terms record and the licence label must be that record's licence_id or one of its reviewed sidecar labels. No release text is trusted."""
    try:
        from ..real import sources
        reg = sources.terms_registry()
        cover = reg.covering(source_id)
        if len(cover) != 1:
            return False
        rec = reg.records[cover[0]]
        return licence_id == rec["licence_id"] or licence_id in rec.get("sidecar_licence_ids", [])
    except Exception:
        return False


def external_key_ok(source, key) -> bool:
    rx = EXTERNAL_KEY_RES.get(source) if isinstance(source, str) else None
    if rx is None or not isinstance(key, str) or rx.fullmatch(key) is None:
        return False
    return not (source.startswith("local.ops") and id_problem(key))


def project_record(r: dict) -> dict:
    """the PUBLIC projection of one decoded feature record: attributes of the class allowlist whose values pass their typed rule (the rest
    is dropped), observation ids derived from the projected record (never from the source observations)."""
    allowed = CLASS_ATTRS.get(r["class"])
    if allowed is None:
        raise Refused("the feature table has a feature class that the package does not know")
    seen, attrs = set(), []
    for k, v in r["attributes"]:
        if k in allowed and k not in seen and attr_value_ok(k, v):
            seen.add(k)
            attrs.append([k, v])
    out = dict(r, attributes=attrs)
    out["observations"] = obs_ids(out)
    return out


def record_digest(r: dict) -> str:
    """digest of a projected record without its observation ids (what an observation id and an input digest are derived from)"""
    return canon.hex_of(canon.digest_obj({k: v for k, v in r.items() if k != "observations"}))


def obs_ids(r: dict) -> list:
    d = record_digest(r)
    return ["obs-" + canon.hex_of(canon.digest_obj({"schema": "o3e.package.observation", "schema_version": 1, "record": d, "i": i}))
            for i in range(len(r["external_keys"]))]


def input_digest(name: str, source_id: str, projected: list) -> str:
    """PUBLIC-PROJECTION digest of an input: a function of the package's own features that cite that source, nothing else. It is NOT a digest
    of the source payload (which would change when a private-side or out-of-window record changes)."""
    items = sorted(record_digest(r) for r in projected if any(s == source_id for s, _ in r["external_keys"]))
    return canon.digest_obj({"schema": "o3e.package.input", "schema_version": 1, "name": name, "source_id": source_id, "features": items})


# ---- Arrow: approved metadata only ------------------------------------------------------------------------------------------------------
def arrow_metadata_problem(data: bytes, frame_record: dict) -> str | None:
    """None if the Arrow IPC file carries EXACTLY the approved schema, schema metadata, field metadata and no batch custom metadata (what
    product_formats.features_arrow writes); else a fixed description. `product_formats` accepts extra metadata (the reader only requires
    the o3e.* keys it knows), so this is the check that closes it."""
    import pyarrow as pa
    try:
        rd = pa.ipc.open_file(pa.py_buffer(data))
        ref = pa.ipc.open_file(pa.py_buffer(pf.features_arrow([], frame_record))).schema
    except (pa.ArrowException, OSError, ValueError):
        return "the feature table is not a readable Arrow file"
    if dict(rd.schema.metadata or {}) != dict(ref.metadata or {}):
        return "the feature table carries schema metadata other than the approved set"
    if not rd.schema.equals(ref, check_metadata=True):
        return "the feature table carries field metadata or a layout other than the approved one"
    for i in range(rd.num_record_batches):
        _, cm = rd.get_batch_with_custom_metadata(i)
        if cm is not None:
            return "the feature table carries batch metadata"
    return None


def _records(parsed: dict) -> list:
    return [json.loads(pf.feature_record_bytes(f)) for f in parsed["features"]]


def canonical_arrow(parsed: dict, project=False) -> bytes:
    """the Arrow bytes regenerated from decoded records; project=True: the public projection (allowlisted attributes, derived observation ids)"""
    recs = _records(parsed)
    if project:
        recs = [project_record(r) for r in recs]
    return pf.features_arrow([canon.canonical_bytes(r) for r in recs], parsed["frame_record"])


# ---- GLB: regenerated from approved fields only (EDIT-27 1) ----------------------------------------------------------------------------
def _split_glb(glb: bytes):
    jn = struct.unpack("<I", glb[12:16])[0]
    return json.loads(glb[20:20 + jn]), glb[28 + jn:]


def exact_bounds_problem(glb: bytes) -> str | None:
    """privacy.check_glb compares declared min/max after narrowing them to float32; here the declared JSON numbers must EQUAL the float64 of
    the float32 vertex extremes bit for bit (the writer emits float(float32)). Structure was already verified by check_glb."""
    import numpy as np
    doc, binary = _split_glb(glb)
    for ac in doc["accessors"]:
        if "min" not in ac and "max" not in ac:
            continue
        v = doc["bufferViews"][ac["bufferView"]]
        pos = np.frombuffer(binary, "<f4", count=ac["count"] * 3, offset=v["byteOffset"]).reshape(-1, 3)
        for k, ext in (("min", pos.min(axis=0)), ("max", pos.max(axis=0))):
            if k not in ac or not np.array_equal(np.asarray(ac[k], dtype=np.float64), ext.astype(np.float64)):
                return "the visual product declares bounds that are not exactly its vertex extremes"
    return None


def _vertex_normals(pos, index_lists):
    """area-weighted vertex normals of ONE mesh from its positions and triangle lists (glTF coordinates), float32. Recomputed: a normal
    buffer of a source is never carried (it is a free-form float channel)."""
    import numpy as np
    p = pos.astype(np.float64)
    acc = np.zeros_like(p)
    for ix in index_lists:
        t = np.asarray(ix, dtype=np.int64).reshape(-1, 3)
        if not len(t):
            continue
        fn = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
        for k in range(3):
            np.add.at(acc, t[:, k], fn)
    ln = np.linalg.norm(acc, axis=1)
    out = np.where((ln > 0)[:, None], acc / np.where(ln > 0, ln, 1.0)[:, None], np.array([0.0, 1.0, 0.0]))
    return out.astype("<f4")


MAT_NAME_RE = re.compile(r"[A-Za-z0-9_.|#:+()=;,>~/' -]{1,120}\Z")


def _num(v, lo=0.0, hi=1.0) -> float:
    if type(v) not in (int, float) or not math.isfinite(v) or not lo <= v <= hi:
        raise Refused("the visual product has a material value of the wrong kind")
    return float(v)


def _typed_material(m: dict) -> dict:
    """ONE material rebuilt from explicitly typed rendering fields: name (vetted string, no source reference), pbrMetallicRoughness
    {baseColorFactor (3-4 numbers in 0..1), metallicFactor, roughnessFactor} and doubleSided. Everything else (extras, nested unknown members,
    textures, any other key) is DROPPED, so a source with such content is not canonical and the scan refuses it."""
    pbr = m["pbrMetallicRoughness"]
    bc = pbr["baseColorFactor"]
    name = m["name"]
    if not (isinstance(name, str) and MAT_NAME_RE.match(name)) or id_problem(name, digits=False) or type(m["doubleSided"]) is not bool \
            or not isinstance(bc, list) or len(bc) not in (3, 4):
        raise Refused("the visual product has a material value of the wrong kind")
    return {"name": name, "doubleSided": m["doubleSided"],
            "pbrMetallicRoughness": {"baseColorFactor": [_num(v) for v in bc], "metallicFactor": _num(pbr["metallicFactor"]),
                                     "roughnessFactor": _num(pbr["roughnessFactor"])}}


def regen_glb(glb: bytes) -> bytes:
    """the CANONICAL visual product of a GLB that passed privacy.check_glb: only approved fields are read (asset frame, materials' colour and
    flags, node identity/extras, per mesh the POSITION array and each primitive's index array, material and mode); NORMAL arrays are
    recomputed, accessors that no primitive uses are omitted, the layout and JSON are the ones written here. Raises Refused if something
    the regeneration needs is absent."""
    import numpy as np
    try:
        doc, binary = _split_glb(glb)
        accs, views = doc["accessors"], doc["bufferViews"]

        def arr(ai, dtype, per):
            ac, v = accs[ai], views[accs[ai]["bufferView"]]
            return np.frombuffer(binary, dtype, count=ac["count"] * per, offset=v["byteOffset"]).reshape(-1, per) if per > 1 \
                else np.frombuffer(binary, dtype, count=ac["count"], offset=v["byteOffset"])
        bins, vw, ao, meshes, nodes = [], [], [], [], []
        off = [0]

        def emit(a, target, typ, comp, bounds):
            raw = a.tobytes()
            vw.append({"buffer": 0, "byteOffset": off[0], "byteLength": len(raw), "target": target})
            ac = {"bufferView": len(vw) - 1, "componentType": comp, "count": int(a.shape[0]), "type": typ}
            if bounds:
                ac["min"], ac["max"] = [float(v) for v in a.min(axis=0)], [float(v) for v in a.max(axis=0)]
            ao.append(ac)
            raw += b"\x00" * (-len(raw) % 4)
            bins.append(raw)
            off[0] += len(raw)
            return len(ao) - 1
        for nd in doc["nodes"]:
            mesh = doc["meshes"][nd["mesh"]]
            prims = mesh["primitives"]
            if len({p["attributes"]["POSITION"] for p in prims}) != 1 or len({"NORMAL" in p["attributes"] for p in prims}) != 1:
                raise Refused("the visual product has primitives that do not share one vertex array")
            pos = np.array(arr(prims[0]["attributes"]["POSITION"], "<f4", 3), dtype="<f4")
            ixs = [np.array(arr(p["indices"], "<u4", 1), dtype="<u4") if p["mode"] == 4 else None for p in prims]
            at = {"POSITION": emit(pos, 34962, "VEC3", 5126, True)}
            if "NORMAL" in prims[0]["attributes"]:
                at["NORMAL"] = emit(_vertex_normals(pos, [i for i in ixs if i is not None]), 34962, "VEC3", 5126, False)
            po = []
            for p, ix in zip(prims, ixs):
                q = {"attributes": dict(at), "material": p["material"], "mode": p["mode"]}
                if ix is not None:
                    q["indices"] = emit(ix, 34963, "SCALAR", 5125, False)
                po.append(q)
            meshes.append({"name": mesh["name"], "primitives": po})
            nodes.append({"name": nd["name"], "mesh": len(meshes) - 1, "extras": nd["extras"]})
        mats = [_typed_material(m) for m in doc["materials"]]
        ex = doc["asset"]["extras"]
        binary2 = b"".join(bins)
        gltf = {"asset": {"version": "2.0", "generator": GLB_GENERATOR,
                          "extras": {k: ex[k] for k in ("o3e_frame", "o3e_axes", "o3e_max_error_mm", "o3e_line_offset_mm")}},
                "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": meshes, "materials": mats,
                "accessors": ao, "bufferViews": vw, "buffers": [{"byteLength": len(binary2)}]}
    except Refused:
        raise
    except Exception:
        raise Refused("the visual product cannot be regenerated from its approved fields") from None
    js = json.dumps(gltf, sort_keys=True, separators=(",", ":")).encode("utf-8")
    js += b" " * (-len(js) % 4)
    return (struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(js) + 8 + len(binary2)) + struct.pack("<I4s", len(js), b"JSON") + js
            + struct.pack("<I4s", len(binary2), b"BIN\x00") + binary2)


def glb_string_problem(glb: bytes) -> bool:
    """the identifier rule on every string of the GLB JSON except the typed external key of a node (checked against the table)"""
    doc, _ = _split_glb(glb)
    for nd in doc["nodes"]:
        ex = dict(nd["extras"])
        ex.pop("key", None)
        if any(id_problem(s, digits=False) for s in _strings({"n": nd["name"], "e": ex})):
            return True
    rest = {k: v for k, v in doc.items() if k not in ("nodes", "accessors", "bufferViews")}
    return any(id_problem(s, digits=False) for s in _strings(rest))


# ---- the scanner ------------------------------------------------------------------------------------------------------------------------------
def _manifest_shape(m, window, non_ops_inputs, files) -> None:
    if not isinstance(m, dict) or set(m) != MANIFEST_KEYS:
        raise Refused("the package manifest is not the closed projection")
    idn = window.ident
    if m["schema"] != PACKAGE_SCHEMA or m["schema_version"] != PACKAGE_VERSION or m["region"] != idn["name"] \
            or m["bbox_mm"] != idn["bbox_mm"] or m["crs_epsg"] != idn["crs_epsg"] or m["vertical_epsg"] != idn["vertical_epsg"] \
            or m["profile"] != idn["profile"] or m["frame"] != {"digest": idn["frame"], "record": json.loads(json.dumps(window.frame.to_record()))}:
        raise Refused("the package is not the package of this window")
    if m["compiler"] != PKG_COMPILER or m["builders"] != PKG_BUILDERS:
        raise Refused("the package manifest names a compiler or builder that is not the pinned one")
    names = []
    for i in m["inputs"] if isinstance(m["inputs"], list) else [None]:
        if not (isinstance(i, dict) and set(i) == INPUT_KEYS and all(isinstance(v, str) for v in i.values())
                and INPUT_NAME_RE.match(i["name"]) and SOURCE_ID_RE.match(i["source_id"]) and i["source_id"] in EXTERNAL_KEY_SHAPES
                and LICENCE_RE.match(i["licence_id"]) and DIGEST_RE.match(i["digest"]) and input_label_ok(i["source_id"], i["licence_id"])):
            raise Refused("the package manifest has an unexpected input record")
        names.append(i["name"])
    if len(set(names)) != len(names) or (non_ops_inputs is not None and not set(names) <= non_ops_inputs):
        raise Refused("the package manifest names an input the region does not have")
    pr = m["products"]
    if not (isinstance(pr, dict) and set(pr) == {"features.arrow", "visual.glb"}):
        raise Refused("the package manifest has an unexpected product list")
    for n, e in pr.items():
        if not (isinstance(e, dict) and set(e) == {"sha256", "size"} and e["sha256"] == hashlib.sha256(files[n]).hexdigest()
                and e["size"] == len(files[n])):
            raise Refused("a product of the package does not match its manifest entry")
    if any(id_problem(s, digits=False) for s in _strings({k: v for k, v in m.items() if k != "frame"})):
        raise Refused("the package manifest names a source record")


def _table_expected(feats):
    table, expected = {}, set()
    for f in feats:
        if len(f["positions_q"]):
            expected.add(f["feature_id"])
        if f["external_keys"]:
            table[f["feature_id"]] = {"class": f["class"], "kind": f["kind"], "source": f["external_keys"][0][0], "key": f["external_keys"][0][1]}
    return table, expected


def scan_package(files: dict, region: dict, deny, window=None, ops_names=None) -> dict:
    """THE package scan. `files` = {name: bytes} of exactly the three package files. Raises Refused; returns {"features": n, "sha256": id}.
    Everything is judged from the package bytes alone (plus the region and the denylist): a package passes or fails on its own."""
    import numpy as np
    deny = FoldedDenylist.of(deny)
    if set(files) != set(FILES):
        raise Refused("a package is exactly manifest.json, features.arrow and visual.glb")
    if not deny.window_clear(region["bbox_mm"]):
        raise Refused("not a public-window package: the region window reaches the private-zone buffer")
    w = window or privacy.Window(region)
    non_ops = {n for n, s in region["inputs"].items() if s.get("kind") != "ops"}
    try:
        manifest = json.loads(files["manifest.json"], object_pairs_hook=_no_dups)
    except ValueError:
        raise Refused("the package manifest is not valid JSON") from None
    _manifest_shape(manifest, w, non_ops, files)
    if deny.text_denied(files["manifest.json"]) or deny.obj_denied(manifest):
        raise Refused("the package contains a denied feature")
    arrow = files["features.arrow"]
    try:
        parsed = pf.read_features_arrow(arrow)
    except Exception:
        raise Refused("the feature table is not a readable o3e.features table") from None
    fr = json.loads(json.dumps(w.frame.to_record()))
    if parsed["frame_record"] != fr:
        raise Refused("the feature table is not in the frame of this window")
    prob = arrow_metadata_problem(arrow, fr)
    if prob:
        raise Refused(prob)
    recs = _records(parsed)
    for r, f in zip(recs, parsed["features"]):
        meta = {k: v for k, v in r.items() if k not in ("positions_q", "triangles", "observations")}     # observation ids are digests we derive
        if not (FEATURE_ID_RE.match(r["feature_id"]) and KIND_RE.match(r["kind"]) and r["class"] in CLASS_ATTRS):
            raise Refused("the feature table has a feature with an unexpected identity, class or kind")
        if not all(isinstance(a, list) and len(a) == 2 and all(isinstance(x, str) and KIND_RE.match(x) for x in a) for a in r["assertions"]):
            raise Refused("the feature table has an unexpected assertion record")
        allowed, seen = CLASS_ATTRS[r["class"]], set()
        for k, v in r["attributes"]:
            if k not in allowed or k in seen or not attr_value_ok(k, v):
                raise Refused("the feature table carries an attribute that its class does not allow, or a value of the wrong kind")
            seen.add(k)
        if not r["external_keys"] or not all(external_key_ok(s, k) for s, k in r["external_keys"]):
            raise Refused("the feature table has an external key that is not of a known source and shape")
        if deny.obj_denied(meta, numeric=True) or any(privacy.key_hit(deny, k) for _, k in r["external_keys"]):
            raise Refused("the package contains a denied feature")
        try:
            local = w.frame.ecef_q_to_local(np.asarray(f["positions_q"], dtype=np.int64))
        except Exception:
            raise Refused("a feature of the package lies outside the window") from None
        if not w.contains_local(local[:, :2]):
            raise Refused("a feature of the package lies outside the region window")
    if len({r["feature_id"] for r in recs}) != len(recs):
        raise Refused("the feature table repeats a feature")
    if canonical_arrow(parsed, True) != arrow:
        raise Refused("the feature table is not in canonical form (observation ids are derived from the projected record)")
    for i in manifest["inputs"]:
        if i["digest"] != input_digest(i["name"], i["source_id"], recs):
            raise Refused("an input digest of the manifest is not the public-projection digest of the package")
    table, expected = _table_expected(parsed["features"])
    glb = files["visual.glb"]
    try:
        privacy.check_glb(glb, table, w, deny, expected)
    except privacy.PrivacyError as e:
        raise Refused(str(e)) from None
    prob = exact_bounds_problem(glb)
    if prob:
        raise Refused(prob)
    # cheap extra (EDIT-29 1, see GUARANTEE 'Threat model'): the ASCII bytes of a denied key (8+ chars) inside the binary chunk
    binary = _split_glb(glb)[1].lower()
    if any(f.isascii() and len(f) >= 8 and f.encode() in binary for f in deny._forms()):
        raise Refused("the package contains a denied feature")
    if glb_string_problem(glb) or regen_glb(glb) != glb:
        raise Refused("the visual product is not the canonical regeneration of its approved fields")
    return {"features": len(recs), "sha256": hashlib.sha256(files["manifest.json"]).hexdigest()}


# ---- the builder ------------------------------------------------------------------------------------------------------------------------------
def build_package(release_dir, region: dict, deny, window=None) -> dict:
    """{name: bytes} of the package of the release in `release_dir` (a compile result of `region`); the output has passed `scan_package`.
    The SOURCE release is not scanned as a whole (it is not shared): it must be the release of this window, carry products that equal their
    manifest digests and approved Arrow metadata; everything shared is rebuilt from decoded records (features.arrow by the public projection,
    visual.glb regenerated from approved fields, manifest values pinned, input digests projected)."""
    deny = FoldedDenylist.of(deny)
    rel = Path(release_dir)
    if not deny.window_clear(region["bbox_mm"]):
        raise Refused("not a public-window release: the region window reaches the private-zone buffer")
    w = window or privacy.Window(region)
    from ..workspace import RELEASE_NAME_RE
    mbytes = _read(rel, "manifest.json")
    m = RELEASE_NAME_RE.fullmatch(rel.name)
    if not m or canon.hex_of(canon.digest_bytes(mbytes)) != m.group(1):
        raise Refused("the release manifest does not match its name")
    try:
        sm = json.loads(mbytes, object_pairs_hook=_no_dups)
        arrow, glb = _read(rel, "features.arrow"), _read(rel, "visual.glb")
        for n, raw in (("features.arrow", arrow), ("visual.glb", glb)):
            if hashlib.sha256(raw).hexdigest() != str(sm["products"][n]["digest"]).split(":")[-1]:
                raise Refused("a product of the release does not match its manifest digest")
        cfg, idn, fr = sm["config"], w.ident, sm.get("frame") or {}
        if sm.get("region") != idn["name"] or list(cfg.get("bbox_mm")) != idn["bbox_mm"] or cfg.get("crs_epsg") != idn["crs_epsg"] \
                or cfg.get("vertical_epsg") != idn["vertical_epsg"] or cfg.get("profile") != idn["profile"] or fr.get("digest") != idn["frame"] \
                or fr.get("record") != json.loads(json.dumps(w.frame.to_record())) or cfg.get("coordinate_conversion") != w.conv.record:
            raise Refused("the release is not the release of this window (name, bbox, CRS, vertical datum, profile or frame differ)")
        ops = {n for n, s in region["inputs"].items() if s.get("kind") == "ops"}
        src_inputs = [{k: i[k] for k in ("name", "source_id", "licence_id")} for i in sm["inputs"] if i["name"] not in ops]
        parsed = pf.read_features_arrow(arrow)
    except Refused:
        raise
    except Exception:
        raise Refused("the release cannot be read (unreadable or unexpected manifest, feature table or key)") from None
    fr = json.loads(json.dumps(w.frame.to_record()))
    if parsed["frame_record"] != fr:
        raise Refused("the feature table is not in the frame of this window")
    prob = arrow_metadata_problem(arrow, fr)
    if prob:
        raise Refused(prob)
    if canonical_arrow(parsed) != arrow:
        raise Refused("the feature table of the release is not in canonical form")
    table, expected = _table_expected(parsed["features"])
    try:                                                     # structure + window + denylist of the SOURCE visual product before it is read
        privacy.check_glb(glb, table, w, deny, expected)
    except privacy.PrivacyError as e:
        raise Refused(str(e)) from None
    projected = [project_record(r) for r in _records(parsed)]
    new_arrow = pf.features_arrow([canon.canonical_bytes(r) for r in projected], fr)
    files = {"features.arrow": new_arrow, "visual.glb": regen_glb(glb)}
    for i in src_inputs:
        if not (all(isinstance(i[k], str) for k in i) and INPUT_NAME_RE.match(i["name"]) and SOURCE_ID_RE.match(i["source_id"])
                and i["source_id"] in EXTERNAL_KEY_SHAPES and LICENCE_RE.match(i["licence_id"])
                and input_label_ok(i["source_id"], i["licence_id"])):
            raise Refused("the release has an input that is not in the public input registry")
    inputs = [dict(i, digest=input_digest(i["name"], i["source_id"], projected)) for i in src_inputs]
    proj = {"schema": PACKAGE_SCHEMA, "schema_version": PACKAGE_VERSION, "region": idn["name"], "bbox_mm": idn["bbox_mm"],
            "crs_epsg": idn["crs_epsg"], "vertical_epsg": idn["vertical_epsg"], "profile": idn["profile"],
            "frame": {"digest": idn["frame"], "record": fr}, "compiler": PKG_COMPILER, "builders": dict(PKG_BUILDERS),
            "inputs": sorted(inputs, key=lambda i: i["name"]),
            "products": {n: {"sha256": hashlib.sha256(files[n]).hexdigest(), "size": len(files[n])} for n in ("features.arrow", "visual.glb")}}
    files["manifest.json"] = json.dumps(proj, sort_keys=True, separators=(",", ":")).encode()
    scan_package(files, region, deny, w)
    return {n: files[n] for n in FILES}


def read_package(path) -> dict:
    p = Path(path)
    try:
        names = set(os.listdir(p))
    except OSError:
        raise Refused("the package directory cannot be read") from None
    if names != set(FILES):
        raise Refused("a package directory holds exactly manifest.json, features.arrow and visual.glb")
    return {n: _read(p, n) for n in FILES}


def verify_package(path, region: dict, deny) -> dict:
    """scan a package directory as it is on disk (a reader's tool; the exporter verifies the STAGED inode before publication instead)"""
    return scan_package(read_package(path), region, deny)


# ---- publication (EDIT-27 4) ------------------------------------------------------------------------------------------------------------
def _renameat2_noreplace(pfd: int, old: str, new: str) -> None:
    """atomic rename of old -> new in the directory pfd that FAILS (FileExistsError) if `new` exists, an empty directory included"""
    import errno
    try:
        fn = ctypes.CDLL(None, use_errno=True).renameat2
    except (OSError, AttributeError):
        raise Refused("this platform cannot publish a package atomically without replacing (renameat2 is unavailable)") from None
    fn.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    fn.restype = ctypes.c_int
    if fn(pfd, os.fsencode(old), pfd, os.fsencode(new), 1) != 0:         # RENAME_NOREPLACE
        e = ctypes.get_errno()
        if e == errno.EEXIST or e == errno.ENOTEMPTY:
            raise FileExistsError(e, "the package destination exists")
        if e in (errno.EINVAL, errno.ENOSYS):
            raise Refused("this file system cannot publish a package atomically without replacing")
        raise OSError(e, os.strerror(e))


def _publish_rename(pfd: int, tmp: str, name: str) -> None:       # a seam for the race tests; the ONLY publication step
    _renameat2_noreplace(pfd, tmp, name)


def _read_staged(tfd: int) -> dict:
    """the files of the staged directory, read THROUGH its descriptor (no pathname is walked again)"""
    lfd = os.open(".", os.O_RDONLY | os.O_DIRECTORY, dir_fd=tfd)         # a FRESH descriptor of the same inode: its directory offset is at 0
    try:
        names = set(os.listdir(lfd))
    finally:
        os.close(lfd)
    if names != set(FILES):
        raise Refused("the staged package does not hold exactly the three files")
    out = {}
    for n in FILES:
        try:
            out[n] = safeio.read_regular_fd(os.open(n, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=tfd), CAP, True)
        except OSError:
            raise Refused("a staged file is missing or not a regular file") from None
    return out


def write_package(files: dict, dest, check=None) -> Path:
    """create the NEW directory `dest` holding the package. The package is STAGED in a private (0700) hidden directory of the same parent;
    the STAGED inode is read back through its descriptor and compared with the intended bytes (and handed to `check`, the scanner);
    the staging name must still be that inode; the final name is created by an atomic NO-REPLACE rename (an empty directory created in the
    meantime is never replaced); the final name must then be that same inode. Cleanup is descriptor-relative and only of the staged inode.
    A failed directory fsync AFTER the rename raises PublishedUncertain (the verified package is in place)."""
    dest = Path(os.path.abspath(dest))
    pfd = safeio.open_dir(dest.parent)
    tfd, tmp, ident, renamed = None, None, None, False
    try:
        safeio._check_name(dest.name)
        try:
            os.stat(dest.name, dir_fd=pfd, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise Refused("the package destination already exists")
        tmp = f".{dest.name}.{secrets.token_hex(8)}.tmp"
        tfd = safeio.mkdir_private(pfd, tmp)
        st = os.fstat(tfd)
        ident = (st.st_dev, st.st_ino)
        for n in FILES:
            safeio.write_in_dir(tfd, n, files[n])
        got = _read_staged(tfd)
        if got != {n: files[n] for n in FILES}:
            raise Refused("the staged package differs from the intended bytes")
        if check is not None:
            check(got)
        cur = os.stat(tmp, dir_fd=pfd, follow_symlinks=False)
        if (cur.st_dev, cur.st_ino) != ident:
            raise Refused("the staging directory was replaced before publication")
        os.fchmod(tfd, 0o755)
        os.fsync(tfd)
        try:
            _publish_rename(pfd, tmp, dest.name)
        except FileExistsError:
            raise Refused("the package destination appeared before publication; nothing was replaced") from None
        renamed = True
        pub = os.stat(dest.name, dir_fd=pfd, follow_symlinks=False)
        if (pub.st_dev, pub.st_ino) != ident:
            raise Refused("the published name is not the verified package (the directory was swapped); it was left untouched")
        try:
            os.fsync(pfd)
        except OSError:
            raise PublishedUncertain("the verified package is published but the directory fsync failed: durability across a power loss is "
                                     "uncertain") from None
    except BaseException:
        if not renamed and tmp is not None and ident is not None:
            try:
                cur = os.stat(tmp, dir_fd=pfd, follow_symlinks=False)
                if (cur.st_dev, cur.st_ino) == ident:               # remove only the inode that WE staged
                    shutil.rmtree(tmp, dir_fd=pfd, ignore_errors=True)
            except OSError:
                pass
        raise
    finally:
        if tfd is not None:
            os.close(tfd)
        os.close(pfd)
    return dest


def export(region_path, build_dir, dest, data_root, denylist_path=None) -> dict:
    """CURRENT release of `build_dir` -> package directory `dest`: build (projection + scan), stage, verify the staged inode, publish with an
    atomic no-replace rename. -> {"package", "sha256" (of the package manifest), "features"}"""
    from ..build import current_release
    region_raw = Path(region_path).read_bytes()
    region = json.loads(region_raw)
    dpath = Path(denylist_path) if denylist_path else Path(data_root) / "private" / "denylist.json"
    deny = FoldedDenylist.of(privacy.Denylist.load(dpath, int(region["crs_epsg"])))
    rel = current_release(build_dir)
    files = build_package(rel, region, deny)
    info = {}

    def check(got):
        info.update(scan_package(got, region, deny))
    out = write_package(files, dest, check)
    return {"package": str(out), **info}
