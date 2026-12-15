"""DEMO-10: generated facades for buildings without a photo mesh: the bottom rung of the walls ladder
(docs/DATA_AVAILABILITY.md; adapter DESIGN.md section 15). Opt-in (`run.py build --facades [STYLE_SET]`).

Everything this module draws is INVENTED appearance. It needs only what is nearly everywhere: the released building
walls and roofs (footprint, height, roof/eave geometry), road surfaces (which walls face a street) and the delivered
ground. Release attributes are used when present (floors, usage, construction year); otherwise the choice is
inferred and labelled so in build_report.json. Nothing here is specific to one city: the style is a small table
(STYLE_SETS / FAMILIES) chosen by a parameter.

Invariants (DESIGN.md 15):
- F1 Collision untouched: only visual triangles of building walls are rebuilt; collision.o3col is the authority (I1).
- F2 Walls stay where they were: wall pieces are cut out of the released vertical wall triangles (each piece is mapped
  back through its own source triangle, so released vertices are reproduced exactly); only window, door and shop
  openings are removed from them.
- F3 Nothing crosses a wall or roof edge: an element (opening plus frame, sill, lintel, balcony, awning, band) is
  placed only if its whole extent plus margins lies inside its wall segment's region (exact area test), so a window
  is never cut by a corner, a gable, a roof step or the ground.
- F4 No window into a neighbour: an element is dropped when the point 0.5 m in front of it lies inside any released
  building mass (party walls stay blind), or when the ground outside is above its bottom.
- F5 The lane stays clear: protruding elements (balconies, awnings, cornices) are dropped when they come within the
  lane clearance envelope (check.CLEAR_*); the generated visual geometry is then checked with
  check.route_obstruction (reported, gated by the build). Overhead room: balconies, awnings, oriels, shop fascias,
  string courses and cornices keep their underside CLEAR_ABOVE_GROUND_M above the ground under their whole footprint, all
  through Facades._admit (DEMO-30: one decision on the rounded record and its emitted geometry: headroom, occupancy,
  lane). Parts that start at the ground by design (plinth, door step, kick plate) and the shallow trims of an opening
  (sill, lintel, door head) are not overhead protrusions; door steps and deep kick plates are still decided by
  Facades._ground_parts (road, lane, standing on the ground), whether generated or supplied.
- F6 Deterministic: per-building randomness from sha256("o3e-demo10-facade:" + feature_id); sorted iteration.
"""
from __future__ import annotations

import functools
import hashlib
import math
from collections import defaultdict

import numpy as np

from . import check as CK
from . import spec as SP
from . import facade_tex as FT
from . import mesh as M

STYLE_VERSION = "o3e-facade@1"
WALL_NZ = 0.01                 # |n_z| below this: a wall face
STEEP_NZ = 0.2                 # STEEP_NZ <= n_z < roof_nz: pitched roof -> roof tiles
COS_TOL = math.cos(math.radians(0.5))
MATCH_COS = math.cos(math.radians(1.0))   # a layout wall matches a released segment within 1 deg and PLANE_TOL
PLANE_TOL = 0.03               # m, a triangle joins a wall plane when all its corners are this close
U_GAP = 0.02                   # m, pieces of one plane further apart than this are separate segments
TOP_MARGIN = 0.30              # m, clear wall between an element's top and the wall top (roof edge zone)
SIDE_MARGIN = 0.12             # m, clear wall beside an element's widest part (corner piers)
MASS_PROBE_M = 0.5             # F4 probe distance in front of the wall
STREET_PROBE_M = 24.0          # a road surface within this distance in front: street-facing wall
GROUND_PROBE_M = 0.6
CLEAR_ABOVE_GROUND_M = 2.5     # overhead protrusions: underside at least this high above the ground below (F5)
MODELLED_FLOORS = None         # None: modelled frames on every floor; k: floors >= k get painted frames (LOD option)
LAYOUT_KIND = "o3e-facade-layout@1"
OPENINGS = ("window", "balcony_door", "door", "shop", "shop_door",
            "portal")                                                   # GEN-4 (DESIGN_GEN4.md): multi-bay arch
ELEMENT_TYPES = OPENINGS + ("balcony", "band", "awning", "oriel",       # oriel: DEMO-29
                            "stoop", "shutter", "cornice",             # FAC-FP
                            "column", "balconette", "console")         # GEN-4
COUNT_KEYS = ("windows", "balcony_doors", "doors", "shopfronts", "balconies", "awnings", "cornice_runs", "rejected")
EXTRA_COUNT_KEYS = ("oriels", "arches", "stoops", "shutters",           # reported only when present
                    "wall_grids",                                       # FELLS-6: walls with their own storey grid
                    "portals", "columns", "balconettes", "consoles", "surrounds")     # GEN-4
COUNT_OF = {"window": "windows", "balcony_door": "balcony_doors", "door": "doors", "shop_door": "doors",
            "shop": "shopfronts", "balcony": "balconies", "awning": "awnings", "oriel": "oriels",
            "portal": "portals", "column": "columns", "balconette": "balconettes", "console": "consoles"}
REC_KIND = {"window": "windows", "balcony_door": "balcony_door", "door": "doors", "shop_door": "doors",
            "shop": "shopfronts", "balcony": "balconies", "awning": "awning", "oriel": "oriel",
            "portal": "portal", "column": "column", "balconette": "balconette", "console": "console"}
MIN_BAY_M = 1.5
MIN_WALL_M = 1.6
MIN_ENTRY_WALL_M = 1.0         # FELLS-4: a wall this short is laid out only through an observed wall_layout entry
EAVE_SAME_M = 0.05             # FELLS-6: a wall eave this close to the building eave uses the building's storey grid
GRID_SLACK_M = 0.5             # FELLS-6: ... and so does a wall under whose eave that grid leaves whole storeys with
#                                at most TOP_MARGIN + this much wall above the top storey (floors stay aligned)

YEAR_KEYS = ("construction_year", "year_built", "bouwjaar", "oorspronkelijkbouwjaar", "start_date")
SHOP_WORDS = ("shop", "retail", "winkel", "commercial", "kiosk", "store")
OFFICE_WORDS = ("office", "kantoor")
RESID_WORDS = ("resid", "woon", "house", "apartment", "dwelling", "terrace")

# Building families. win_w: window width as a fraction of the bay. Wall weights may be overridden per style set.
FAMILIES = {
    "masonry_old": dict(walls={"brick_red": 4, "brick_brown": 3, "brick_redbrown": 2, "brick_orange": 1,
                               "brick_purple": 1, "brick_dark": 1, "render_white": 2, "render_cream": 2,
                               "render_ochre": 1, "render_sand": 1},
                        frames={"white": 6, "cream": 2, "dark_green": 1, "brown": 1},
                        layouts={"sash": 2, "casement": 2}, bay=(2.2, 2.9), win_w=(0.40, 0.50), win_h=0.60,
                        ground=(3.4, 4.2), storey=(3.0, 3.6), lintel=0.85, course=0.55, cornice=(0.22, 0.40),
                        sill="stone_light", trim="stone_light", plinth="stone_dark", balcony=0.15,
                        balcony_kind="french", rail="bars", shop=0.5, reveal=0.20, sill_h=0.85, ribbon=0.0),
    "postwar": dict(walls={"brick_tan": 2, "brick_yellow": 1, "brick_red": 3, "brick_brown": 3, "brick_redbrown": 2,
                           "brick_orange": 1, "brick_grey": 1, "render_white": 1, "render_cream": 1,
                           "concrete_light": 1},
                    frames={"white": 4, "alu": 3, "brown": 2, "dark_grey": 1},
                    layouts={"casement": 2, "single": 2}, bay=(2.6, 3.4), win_w=(0.55, 0.75), win_h=0.50,
                    ground=(3.0, 3.8), storey=(2.8, 3.1), lintel=0.0, course=0.1, cornice=(0.08, 0.20),
                    sill="slab", trim="slab", plinth="stone_dark", balcony=0.55, balcony_kind="slab",
                    rail="bars", shop=0.45, reveal=0.12, sill_h=0.9, ribbon=0.25),
    "modern": dict(walls={"render_white": 2, "render_sand": 1, "concrete_light": 1, "brick_grey": 1, "brick_dark": 1,
                          "brick_brown": 3, "brick_redbrown": 1, "brick_red": 1, "brick_tan": 1, "brick_yellow": 1},
                   frames={"dark_grey": 5, "alu": 3, "white": 1},
                   layouts={"single": 3, "casement": 1}, bay=(2.4, 3.2), win_w=(0.70, 0.88), win_h=0.60,
                   ground=(3.6, 4.4), storey=(3.0, 3.4), lintel=0.0, course=0.0, cornice=(0.06, 0.15),
                   sill="metal_dark", trim="metal_dark", plinth="stone_dark", balcony=0.4, balcony_kind="glass",
                   rail="glass", shop=0.5, reveal=0.15, sill_h=0.7, ribbon=0.4),
}
# Style sets: the ONE regional parameter. era: family weights by inferred class; walls: per-family wall overrides.
STYLE_SETS = {
    "temperate_brick": {  # brick-heavy north-west European towns (calibrated by eye on DEMO street photos)
        "era": {"old_low": {"masonry_old": 0.45, "postwar": 0.4, "modern": 0.15},
                "tall": {"masonry_old": 0.05, "postwar": 0.4, "modern": 0.55},
                "other": {"masonry_old": 0.25, "postwar": 0.5, "modern": 0.25}},
        "walls": {}},
    "rendered": {         # rendered (plastered) towns: same families, plaster-heavy walls
        "era": {"old_low": {"masonry_old": 0.5, "postwar": 0.35, "modern": 0.15},
                "tall": {"masonry_old": 0.05, "postwar": 0.45, "modern": 0.5},
                "other": {"masonry_old": 0.3, "postwar": 0.45, "modern": 0.25}},
        "walls": {"masonry_old": {"render_white": 3, "render_cream": 3, "render_ochre": 1, "render_sand": 1,
                                  "brick_brown": 1},
                  "postwar": {"render_white": 3, "render_cream": 2, "render_sand": 1, "concrete_light": 1},
                  "modern": {"render_white": 3, "concrete_light": 2, "render_grey": 1, "brick_grey": 1}}},
}
DEFAULT_STYLE = "temperate_brick"

# FAC-FP (DESIGN.md 15.6): narrow brick rowhouses. A style set may add "families" (overrides of a family), "pool"
# (extra wall colours observed colours may snap to) and "rowhouse" (defaults of the per-house variation). All
# proportions are ESTIMATE; the character follows docs/places/FELLS_POINT.md section 4, partly unsourced.
_ROW_WALLS = {"brick_red": 6, "brick_redbrown": 4, "brick_salmon": 3, "brick_orange": 1, "brick_brown": 2,
              "brick_painted_white": 2, "brick_painted_cream": 1, "brick_painted_grey": 1, "brick_painted_blue": 1,
              "brick_painted_green": 1, "brick_painted_yellow": 1, "brick_painted_red": 1}
# COLOR-2 (--brick-tint-bounds): the same table with fewer salmon and orange facades (all weights doubled, salmon 3, orange 1)
_ROW_WALLS_BOUNDED = {k: (3 if k == "brick_salmon" else 1 if k == "brick_orange" else 2 * v) for k, v in _ROW_WALLS.items()}
STYLE_SETS["midatlantic_rowhouse"] = {
    "era": {"old_low": {"masonry_old": 1.0}, "tall": {"masonry_old": 0.2, "postwar": 0.2, "modern": 0.6},
            "other": {"masonry_old": 0.85, "postwar": 0.1, "modern": 0.05}},
    "walls": {"masonry_old": _ROW_WALLS}, "walls_bounded": {"masonry_old": _ROW_WALLS_BOUNDED},
    "pool": tuple(FT.STYLE_WALL_TYPES),
    "families": {"masonry_old": dict(
        FAMILIES["masonry_old"], frames={"white": 6, "cream": 2, "dark_green": 1, "dark_grey": 1},
        layouts={"sash": 1}, bay=(1.8, 2.3), win_w=(0.42, 0.47), win_h=0.64, ground=(3.6, 4.1), storey=(2.9, 3.3),
        lintel=1.0, course=0.0, cornice=(0.2, 0.34), balcony=0.0, shop=0.12, reveal=0.14, sill_h=0.7),
        # FELLS-2: this style never guesses balconies (the newer families drew them at 0.55 / 0.4); an observed
        # balconies fact still places them
        "postwar": dict(FAMILIES["postwar"], balcony=0.0), "modern": dict(FAMILIES["modern"], balcony=0.0)},
    "lower_ground": True,      # FELLS-4: storeys fit under the eave with a lower ground storey (fit_floors)
    "rowhouse": {"families": ("masonry_old",), "max_upper": 3, "width_m": (3.8, 5.0),
                 "lintels": {"stone": 4, "brownstone": 2, "brick": 2}, "steps": {1: 2, 2: 3, 3: 4, 4: 2},
                 "stoop_material": {"marble": 4, "stone": 1, "brick": 1}, "rail": 0.4, "shutters": 0.35,
                 "shutter_colour": {"dark_green": 3, "black": 3, "red": 1, "blue": 1, "white": 1},
                 "cornice": {"bracketed": 5, "plain": 1},
                 "cornice_colour": {"white": 5, "cream": 3, "brown": 1, "dark_green": 1, "dark_grey": 1},
                 "transom": 0.85},
}
TRIM_COLOURS = tuple(FT.FRAMES) + ("black", "red", "blue")        # shutter and cornice paint
# FELLS-4 (DESIGN.md 15.7): further trim paints (second-tier atlas cells), for observed facts only
TRIM_COLOURS += tuple(s[len("paint_"):] for s in FT.EXTRA2_SOLIDS if s.startswith("paint_"))
KICK_CELLS = {"stone_dark": "solid_stone_dark", "stone_light": "solid_stone_light", "marble_green": "solid_stone_green"}
LINTEL_CELLS = {"stone": ("solid_stone_light", "solid_stone_light"),           # (lintel, sill)
                "brownstone": ("solid_sandstone_red", "solid_sandstone_red"),
                "brick": ("solid_brick_lintel", "solid_stone_light")}
LINTEL_VALUES = tuple(LINTEL_CELLS) + ("none",)                  # none: FELLS-4, no lintel drawn
STOOP_CELLS = {"marble": "solid_stone_light", "stone": "solid_slab", "brick": "solid_brick_lintel"}
CORNICE_KINDS = ("bracketed", "plain", "none")
SHUTTER_KINDS = ("louvred", "panel", "none")
STOOP_RISER = 0.18             # m, nominal rise of one step (ESTIMATE)
STOOP_MAX_RISER = 0.23
STOOP_TREAD = 0.27
STOOP_MAX_STEPS = 6
STOOP_MAX_H = 1.5              # m, door sill above the foot of the steps
STOOP_BASE_TOL = 0.3           # m, a stoop's foot may be this far above the ground under it, no more
STOOP_ROAD_CLEAR_M = 0.1       # m, steps keep at least this far from any road surface
SHUTTER_MAX_DEPTH = 0.1        # m, shutters are shallow trims of an opening (like sills)
GROUND_STANDING = ("stoop", "shutter")        # placed without the overhead rule (see _admit)
TRANSOM_H = 0.38


def trim_cell(colour):
    return ("solid_frame_" if colour in FT.FRAMES else "solid_paint_") + colour


def _ok_houses(v):
    return isinstance(v, dict) and bool(v) and set(v) <= {"width_m", "bays", "colours", "vary"} \
        and ("width_m" not in v or (_num(v["width_m"]) and 2.5 <= v["width_m"] <= 12.0)) \
        and ("bays" not in v or (_is_int(v["bays"]) and 1 <= v["bays"] <= 4)) \
        and isinstance(v.get("vary", True), bool) \
        and ("colours" not in v or (isinstance(v["colours"], list) and 0 < len(v["colours"]) <= 64
                                    and all(_ok_wall(c) for c in v["colours"])))


def _ok_stoop(v):
    return isinstance(v, dict) and set(v) <= {"steps", "material", "rail"} and _is_int(v.get("steps")) \
        and 0 <= v["steps"] <= STOOP_MAX_STEPS and v.get("material", "marble") in STOOP_CELLS \
        and isinstance(v.get("rail", False), bool)


def _ok_cornice(v):
    return isinstance(v, dict) and set(v) <= {"kind", "colour", "frieze"} and v.get("kind") in CORNICE_KINDS \
        and v.get("colour", "white") in TRIM_COLOURS and v.get("frieze", "white") in TRIM_COLOURS


# ---- FELLS-4 (DESIGN.md 15.7): per-wall layout, shopfronts, trim colour, window hoods ------------------------------
WALL_GROUND_KINDS = ("window", "door", "shop", "shop_door")
HOOD_KINDS = ("round", "flat")
HOOD_RISE = (0.25, 0.6)        # m, round hood height bounds (ESTIMATE); flat hood: a 0.16 m cap
MAX_WALL_BAYS = 16


def _frac_list(x, n=None):
    return isinstance(x, list) and 0 < len(x) <= MAX_WALL_BAYS and (n is None or len(x) == n) \
        and all(_num(f) and 0.0 < f < 1.0 for f in x) and all(p < q for p, q in zip(x, x[1:]))


def _ok_wall_entry(v):
    """One wall_layout entry: {facing deg, tol? deg, bays?, at?, ground?, hoods?} (see DESIGN.md 15.7)."""
    if not (isinstance(v, dict) and set(v) <= {"facing", "tol", "len", "bays", "at", "ground", "hoods", "wall"} and
            _num(v.get("facing")) and 0.0 <= v["facing"] < 360.0 and _num(v.get("tol", 30.0)) and
            5.0 <= v.get("tol", 30.0) <= 45.0 and len(v) >= 2):
        return False
    if "bays" in v and not (_is_int(v["bays"]) and 0 <= v["bays"] <= MAX_WALL_BAYS):     # 0: no upper openings
        return False
    if "len" in v and not (_pair(v["len"]) and 0.0 <= v["len"][0] and v["len"][1] <= 500.0):
        return False
    if "wall" in v and not _ok_wall(v["wall"]):
        return False
    if "at" in v and not ("bays" in v and v["bays"] >= 1 and _frac_list(v["at"], v["bays"])):
        return False
    g = v.get("ground")
    if g is not None and not (isinstance(g, list) and len(g) <= MAX_WALL_BAYS and all(
            isinstance(x, dict) and set(x) <= {"kind", "at", "w"} and x.get("kind") in WALL_GROUND_KINDS and
            _num(x.get("at")) and 0.0 < x["at"] < 1.0 and _num(x.get("w", 1.0)) and 0.6 <= x.get("w", 1.0) <= 8.0
            for x in g) and all(p["at"] < q["at"] for p, q in zip(g, g[1:]))):
        return False
    h = v.get("hoods")
    return h is None or (isinstance(h, dict) and set(h) <= {"kind", "floors"} and h.get("kind") in HOOD_KINDS and
                         _ok_floors(h.get("floors"), 1))


def _ok_wall_layout(v):
    return isinstance(v, list) and 0 < len(v) <= 8 and all(_ok_wall_entry(e) for e in v)


def _ok_shopfront(v):
    """{colour, fascia?, kick?, mullions?, transom?, cornice?}: a painted wooden shopfront (modelled frames)."""
    return isinstance(v, dict) and set(v) <= {"colour", "fascia", "kick", "mullions", "transom", "cornice"} \
        and v.get("colour") in TRIM_COLOURS and v.get("fascia", "black") in TRIM_COLOURS \
        and v.get("kick", "stone_dark") in KICK_CELLS and _is_int(v.get("mullions", 0)) \
        and 0 <= v.get("mullions", 0) <= 4 and isinstance(v.get("transom", False), bool) \
        and isinstance(v.get("cornice", False), bool)


def _ok_trim(v):
    return isinstance(v, dict) and set(v) == {"colour"} and v["colour"] in TRIM_COLOURS


def facing_of(n):
    """Compass bearing (deg, 0 = north, clockwise) of a wall's outward horizontal normal (x east, y north)."""
    return math.degrees(math.atan2(float(n[0]), float(n[1]))) % 360.0


def _ok_shutters(v):
    return isinstance(v, dict) and set(v) <= {"kind", "colour", "floors"} and v.get("kind") in SHUTTER_KINDS \
        and v.get("colour", "black") in TRIM_COLOURS and ("floors" not in v or _ok_floors(v["floors"], 0))

MAT_DETAIL = "o3e_v_gen_detail"
MAT_ROOF = "o3e_v_gen_roof_tile"


LIGHT_FRAMES = ("white", "cream", "alu")
OBS_KIND = "o3e-facade-observations@1"
OBS_FACTS = ("wall", "floors", "storey_m", "bay_m", "win_frac", "shop", "frame", "construction_year",
             "windows", "balconies", "course", "awning",      # DEMO-19 (DESIGN.md 15.1)
             "zones",                                         # DEMO-20 (DESIGN.md 15.2)
             "arches", "oriels", "ground_windows",            # DEMO-29 (DESIGN.md 15.4)
             "use",                                           # USE-1 (DESIGN.md 15.5)
             "houses", "stoop", "cornice", "shutters", "lintels", "door_transom",      # FAC-FP (DESIGN.md 15.6)
             "wall_layout", "shopfront", "trim", "group", "win_h",                     # FELLS-4 (DESIGN.md 15.7)
             "order")                                                                  # GEN-4 (DESIGN_GEN4.md)
# USE-1: what a building is used for, in words that fit any city's register or parcel data
USE_CATEGORIES = ("residential", "office", "retail", "commercial", "industrial", "assembly", "lodging", "education",
                  "healthcare", "sport", "other")
SHOP_UNDECIDED_USES = ("assembly", "commercial")              # may or may not have a shopfront: the draw stands
HOMELY_GLASS = {"curtain": "blind", "net": "sky", "net2": "sky2"}   # window dressing of homes -> plain stand-in
BALCONY_KINDS = ("none", "slab", "french")
BALCONY_BAYS = ("all", "ends", "middle", "door")              # middle, door: DEMO-29
FRAME_VALUES = ("light", "dark") + tuple(FT.FRAMES)           # a palette name: DEMO-29
FRAME_VALUES += tuple(s[len("paint_"):] for s in FT.EXTRA2_SOLIDS        # FELLS-4: a second-tier trim paint
                      if s.startswith("paint_") and s[len("paint_"):] not in FRAME_VALUES)
ARCH_KINDS = ("round", "segmental")
ARCH_OPENINGS = ("all", "windows", "doors")
SEGMENTAL_RISE = 0.22          # x opening width (ESTIMATE: segmental heads of the photographed terraces)
ARCH_MAX_RISE = 0.45           # x opening height: the spring stays above the lower 55 % of the opening
ARCH_TRIM_H, ARCH_TRIM_OUT = 0.15, 0.035                      # archivolt band (replaces lintel / door head)
ORIEL_SHAPES = ("box", "canted", "round")
ORIEL_BAYS = ("middle", "first", "last", "ends", "all")
ORIEL_DEPTH = 0.7              # m, default oriel projection (ESTIMATE)
ORIEL_CAP = (0.05, 0.08)       # cap overhang and thickness (m)
ORIEL_REVEAL = 0.08            # window reveal in an oriel face
GROUND_BAND_SILL = 0.35        # m above z0: ground-storey glazing (DEMO-29)
WINDOW_MODES = ("punched", "ribbon", "band")                  # band: DEMO-20 continuous glazing per storey
ZONE_WINDOWS = WINDOW_MODES + ("none",)
WALL_CLASSES = ("brick", "render", "concrete", "glass", "painted")       # painted: FELLS-4, needs an rgb
AWNING_KINDS = FT.AWNINGS + ("white",)                        # white: the existing atlas cell solid_stone_light
BAND_MULLION_W = 0.08                                         # m, mullion bar of a band window (DEMO-20)
AWNING_OBS_DROP = 0.15                                        # m, observed awning top below the ground storey top
DRAWN_AWNING_MAX_LIFT = 0.2                                   # m, a DEMO-19 awning may be mounted this much higher
BAND_CELL_INSET = 0.02                                        # m, band cells are tested this far inside the bay
                                                              # lines: released walls are not exactly vertical at
                                                              # the wall ends (DEMO-20 regression on 02679)
BAND_GLASS = ("sky", "sky2", "dark")                          # plain glass for bands (no curtains/blinds/nets painted
                                                              # at a pane's edges, which repeat per panel)


def _is_int(x):
    return isinstance(x, (int, np.integer)) and not isinstance(x, bool)


def _num(x):
    return isinstance(x, (int, float, np.integer, np.floating)) and not isinstance(x, bool) and math.isfinite(x)


MAX_FLOORS = 200


def _ok_balconies(v):
    return isinstance(v, dict) and v.get("kind") in BALCONY_KINDS \
        and set(v) <= {"kind", "rail", "every_bay", "floors", "bays", "run", "shape", "slab"} \
        and v.get("rail", "glass") in FT.RAILS and isinstance(v.get("every_bay", False), bool) \
        and v.get("bays", "all") in BALCONY_BAYS and isinstance(v.get("run", False), bool) \
        and v.get("shape", "rect") in ("rect", "round") and v.get("slab", "grey") in ("grey", "light") \
        and ("floors" not in v or _ok_floors(v["floors"], 1))


def _ok_floors(fl, lo):
    return isinstance(fl, list) and fl and len(fl) <= MAX_FLOORS and all(_is_int(k) and lo <= k <= MAX_FLOORS
                                                                         for k in fl)


def _ok_arches(v):
    """DEMO-29: {kind round|segmental, floors? [k >= 0], top? bool, openings? all|windows|doors, trim? bool}."""
    return isinstance(v, dict) and v.get("kind") in ARCH_KINDS \
        and set(v) <= {"kind", "floors", "top", "openings", "trim"} \
        and ("floors" not in v or _ok_floors(v["floors"], 0)) and isinstance(v.get("top", False), bool) \
        and v.get("openings", "all") in ARCH_OPENINGS and isinstance(v.get("trim", True), bool)


ORDER_KEYS = ("portal", "columns", "balconettes", "surrounds", "consoles")


def _ok_order(v):
    """GEN-4 (DESIGN_GEN4.md 2.1): {portal?: false | {bays?: 1-9, kind?: round|segmental}, columns?: false |
    {depth_m?: 0.05-1.0, diameter_m?: 0.25-1.2}, balconettes?: bool, surrounds?: aedicule|none, consoles?: bool}."""
    if not (isinstance(v, dict) and v and set(v) <= set(ORDER_KEYS)):
        return False
    p, c = v.get("portal", False), v.get("columns", False)
    ok_p = p is False or p is True or (isinstance(p, dict) and set(p) <= {"bays", "kind"} and
                                       ("bays" not in p or (_is_int(p["bays"]) and 1 <= p["bays"] <= 9)) and
                                       p.get("kind", "round") in ARCH_KINDS)
    ok_c = c is False or c is True or (isinstance(c, dict) and set(c) <= {"depth_m", "diameter_m"} and
                                       ("depth_m" not in c or (_num(c["depth_m"]) and 0.05 <= c["depth_m"] <= 1.0))
                                       and ("diameter_m" not in c or (_num(c["diameter_m"]) and
                                                                      0.25 <= c["diameter_m"] <= 1.2)))
    return ok_p and ok_c and isinstance(v.get("balconettes", False), bool) and \
        v.get("surrounds", "none") in ("aedicule", "none") and isinstance(v.get("consoles", False), bool)


def _ok_oriels(v):
    """DEMO-29: {shape box|canted|round, floors [k >= 1], bays? middle|first|last|ends|all, width_bays? 1-3,
    depth? 0.3-1.2 m, wall? {material, rgb}}."""
    return isinstance(v, dict) and v.get("shape") in ORIEL_SHAPES \
        and set(v) <= {"shape", "floors", "bays", "width_bays", "depth", "wall"} \
        and _ok_floors(v.get("floors"), 1) and v.get("bays", "middle") in ORIEL_BAYS \
        and _is_int(v.get("width_bays", 1)) and 1 <= v.get("width_bays", 1) <= 3 \
        and _num(v.get("depth", ORIEL_DEPTH)) and 0.3 <= v.get("depth", ORIEL_DEPTH) <= 1.2 \
        and ("wall" not in v or _ok_wall(v["wall"]))


def _ok_wall(v):
    return isinstance(v, dict) and set(v) <= {"material", "rgb"} and v.get("material") in WALL_CLASSES + (None,) \
        and (v.get("rgb") is None or (isinstance(v["rgb"], list) and len(v["rgb"]) == 3 and
                                      all(_num(c) and 0 <= c <= 255 for c in v["rgb"]))) \
        and (v.get("material") is not None or v.get("rgb") is not None) \
        and (v.get("material") != "painted" or v.get("rgb") is not None)


def _ok_zone(z):
    return isinstance(z, dict) and set(z) <= {"floors", "wall", "windows", "win_frac", "frame", "balconies"} \
        and _is_int(z.get("floors")) and 1 <= z["floors"] <= MAX_FLOORS and len(z) >= 2 \
        and ("wall" not in z or _ok_wall(z["wall"])) and z.get("windows", "none") in ZONE_WINDOWS \
        and ("win_frac" not in z or (_num(z["win_frac"]) and 0.0 < z["win_frac"] < 1.0)) \
        and z.get("frame", "light") in FRAME_VALUES and ("balconies" not in z or _ok_balconies(z["balconies"]))


def _ok_use(v):
    if not (isinstance(v, dict) and set(v) <= {"main", "also"} and v.get("main") in USE_CATEGORIES):
        return False
    also = v.get("also")
    return "also" not in v or (isinstance(also, list) and bool(also) and all(a in USE_CATEGORIES for a in also)
                               and len(set(also) | {v["main"]}) == len(also) + 1)


def _check_fact_value(fid, name, v):
    """Every fact value is checked on load (fail closed): type, finiteness and a plausible range, so no later
    arithmetic meets NaN, a zero storey height or an absurd count."""
    ok = True
    if name == "construction_year":
        ok = _is_int(v) and 1000 <= v <= 2200
    elif name == "floors":
        ok = _is_int(v) and 1 <= v <= MAX_FLOORS
    elif name == "storey_m":
        ok = _num(v) and 1.0 <= v <= 20.0
    elif name == "bay_m":
        ok = _num(v) and 0.2 <= v <= 200.0
    elif name == "win_frac":
        ok = _num(v) and 0.0 <= v <= 1.0
    elif name == "shop":
        ok = isinstance(v, bool)
    elif name == "frame":
        ok = isinstance(v, str) and v in FRAME_VALUES
    elif name == "wall":
        ok = _ok_wall(v)
    elif name == "windows":
        ok = v in WINDOW_MODES
    elif name == "balconies":
        ok = _ok_balconies(v)
    elif name == "course":
        ok = isinstance(v, bool)
    elif name == "awning":                 # bool: DEMO-19 placement; dict: DEMO-20 observed placement
        ok = isinstance(v, bool) or (isinstance(v, dict) and set(v) <= {"kind", "run"} and
                                     v.get("kind", "white") in AWNING_KINDS and isinstance(v.get("run", False), bool))
    elif name == "zones":
        ok = isinstance(v, dict) and v and set(v) <= {"lower", "upper"} and all(_ok_zone(z) for z in v.values())
    elif name == "arches":
        ok = _ok_arches(v)
    elif name == "oriels":
        ok = _ok_oriels(v)
    elif name == "ground_windows":
        ok = v == "band"
    elif name == "use":
        ok = _ok_use(v)
    elif name == "houses":
        ok = _ok_houses(v)
    elif name == "stoop":
        ok = _ok_stoop(v)
    elif name == "cornice":
        ok = _ok_cornice(v)
    elif name == "shutters":
        ok = _ok_shutters(v)
    elif name == "lintels":
        ok = v in LINTEL_VALUES
    elif name == "door_transom":
        ok = isinstance(v, bool)
    elif name == "wall_layout":
        ok = _ok_wall_layout(v)
    elif name == "shopfront":
        ok = _ok_shopfront(v)
    elif name == "trim":
        ok = _ok_trim(v)
    elif name == "win_h":                  # FELLS-4: upper window height as a fraction of the storey
        ok = _num(v) and 0.3 <= v <= 0.8
    elif name == "group":
        ok = isinstance(v, dict) and set(v) == {"key"} and isinstance(v["key"], str) and 0 < len(v["key"]) <= 200
    elif name == "order":                  # GEN-4
        ok = _ok_order(v)
    if not ok:
        raise ValueError(f"bad value for observed fact {name!r} on {fid}: {v!r}")


def _lab(rgb):
    c = np.asarray(rgb, np.float64) / 255.0
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    xyz = lin @ np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]]).T
    xyz = xyz / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.array([116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])])


def nearest_wall(rgb, material=None, pool=()):
    """Observed wall colour (sRGB albedo estimate) -> the nearest WALL_TYPES entry in CIELAB, within the material
    class when given (bounded palette: the material count does not grow with observations)."""
    if material == "painted":                    # FELLS-4: painted masonry snaps among painted entries only
        names = sorted(FT.PAINTED)
    else:
        names = sorted(n for n in tuple(FT.WALL_TYPES) + tuple(pool)
                       if material is None or FT.ALL_WALLS[n][0] == material) or sorted(FT.WALL_TYPES)
    lab = _lab(rgb)
    return min(names, key=lambda n: (float(np.sum((_lab(FT.ALL_WALLS[n][1]) - lab) ** 2)), n))


OPEN_LICENCE_MARKS = ("Public Domain", "CC0", "CC BY ", "CC BY-SA", "ODbL")
LICENCE_URLS = {"CC BY-SA 4.0": "https://creativecommons.org/licenses/by-sa/4.0/",
                "CC BY 4.0": "https://creativecommons.org/licenses/by/4.0/"}


def _open_source(rec):
    """May this source record or licence text go into an open-only build? Only on positive evidence: a text that
    names an open licence and is not marked PRIVATE / not cleared; a record object only when its licence_class is OPEN
    and its licence text, if it has one, passes the same test (the most restrictive of the two, DEMO-REV3)."""
    if isinstance(rec, dict):
        return rec.get("licence_class") == "OPEN" and (rec.get("licence") is None or
                                                      isinstance(rec["licence"], str) and _open_source(rec["licence"]))
    return isinstance(rec, str) and any(m in rec for m in OPEN_LICENCE_MARKS) \
        and "PRIVATE" not in rec and "NOT cleared" not in rec


def _check_credit(fid, name, f):
    """The optional credit fields of a fact go into the package README: text only (attribution: str or list of str)."""
    at, lic = f.get("attribution"), f.get("licence")
    if not (at is None or isinstance(at, str) or (isinstance(at, list) and all(isinstance(a, str) for a in at))) \
            or not (lic is None or isinstance(lic, str)):
        raise ValueError(f"bad attribution or licence on fact {name!r} of {fid}")


def credit_readme_lines(credits) -> list:
    """README section for report["observations"]["credits"] (DESIGN.md 15.3): who to credit for the applied facts."""
    if not credits:
        return []

    def one(s):                                    # outside text: keep it on one line
        return " ".join(str(s).split())
    lines = ["", "## Observed facade facts: sources and attribution",
             "- These facts, applied in this build, replace made-up facade values on the buildings concerned (per "
             "building in `build_report.json` `facades.buildings[].observed`). Keep this list with the package."]
    attributed = False
    for c in credits:
        lic = one(c["licence"]) if c["licence"] else "no licence field in the facts"
        url = LICENCE_URLS.get(lic)
        lines.append(f"- {one(c['source'])}: {c['facts']} facts; licence class {c['licence_class']}; licence: {lic}"
                     + (f" ({url})" if url else "") + ".")
        who = {}
        for a in c["attribution"]:
            name, sep, ref = one(a).partition(" (")
            who.setdefault(name, []).extend([ref[:-1] if ref.endswith(")") else ref] if sep else [])
        for name, refs in sorted(who.items()):
            lines.append(f"  - {name}" + (f": {'; '.join(sorted(refs))}" if refs else ""))
        attributed = attributed or bool(who) or (c["licence"] or "").startswith("CC")
    if attributed:
        lines.append("- The facts credited to photo creators were read by eye from their photos (visual readings, not "
                     "measurements). No pixels of these photos are included in this package.")
    if any("-SA" in (c["licence"] or "") for c in credits):
        lines.append("- Whether share-alike (CC BY-SA) applies to facts read from the photos, and so to this package, "
                     "is UNRESOLVED.")
    return lines


FACT_KEYS = ("value", "source", "licence_class", "licence", "attribution", "label", "ids", "confidence", "note",
             "method", "replaces")        # DEMO-30: a fact record holds these and nothing else
RELEASE_ID_NAMESPACES = ("wall",)        # ids naming parts of the release itself, not a file source
CLASS_RANK = {"OPEN": 0, "PRIVATE": 1}
PLINTH_MAX_DEPTH_M = 0.05
GROUND_BANDS = ("plinth", "pilaster")        # bands that start at the ground by design (pilaster: FELLS-4 shopfront)


def _source_class(rec):
    """Licence class of a file-level source record: OPEN only on positive evidence (_open_source); anything else
    (PRIVATE, not cleared, no licence, unknown) is not OPEN, so PRIVATE."""
    return "OPEN" if _open_source(rec) else "PRIVATE"


def fact_class(f, sources):
    """DEMO-30: the ONE effective licence class of a fact: the most restrictive of its own licence_class, its licence
    text (when it has one) and every file source it cites (an `ids` entry `<source key>:...`). A cited key that the
    file does not declare (and that is not a release namespace) is unknown, so not OPEN. A fact that cites no file
    source by id has no provenance to check, so it is not OPEN either (the free `source` text is never parsed)."""
    cls = [f["licence_class"]]
    if not any(sep and ns not in RELEASE_ID_NAMESPACES for ns, sep, _ in (i.partition(":") for i in f.get("ids") or ())):
        cls.append("PRIVATE")
    if f.get("licence") is not None:
        cls.append(_source_class(f["licence"]))
    for i in f.get("ids") or ():
        ns, sep, _ = i.partition(":")
        if sep and ns not in RELEASE_ID_NAMESPACES:
            cls.append(_source_class(sources[ns]) if ns in sources else "PRIVATE")
    return max(cls, key=CLASS_RANK.__getitem__)


def _fail_closed(check):
    """Untrusted records: a value of the wrong type (e.g. unhashable) is the same ValueError as any other defect."""
    @functools.wraps(check)
    def run(*a):
        try:
            return check(*a)
        except (TypeError, KeyError, AttributeError) as ex:
            raise ValueError(f"malformed record: {ex}") from ex
    return run


@_fail_closed
def _check_fact_record(fid, name, f):
    """One fact record (fail closed): known keys only, and the type of every field read later (source and label
    text, licence_class, licence and attribution text, ids a list of text) besides the value itself."""
    if not isinstance(f, dict) or not set(f) <= set(FACT_KEYS):
        raise ValueError(f"bad fact record {name!r} on {fid}")
    if name not in OBS_FACTS:
        raise ValueError(f"unknown observed fact {name!r} on {fid}")
    if not (isinstance(f.get("source"), str) and f["source"].strip()) or f.get("licence_class") not in CLASS_RANK:
        raise ValueError(f"fact {name!r} on {fid} lacks a source text or licence class")
    if not isinstance(f.get("label", ""), str) or \
            not (f.get("ids") is None or (isinstance(f["ids"], list) and all(isinstance(i, str) for i in f["ids"]))):
        raise ValueError(f"bad label or ids on fact {name!r} of {fid}")
    _check_fact_value(fid, name, f.get("value"))
    _check_credit(fid, name, f)


def load_observations(src, frame_digest, open_only=False):
    """Read an o3e-facade-observations@1 file (path or dict) -> ({feature id: {fact: record}}, report).
    Fails closed on a wrong kind, a different release frame, or any malformed building, fact or source record (one
    schema: every field read later). Every kept fact carries its effective licence class (fact_class); open_only
    drops every fact whose effective class is not OPEN (decision AB: city-texture facts)."""
    from pathlib import Path
    doc = SP.parse(SP.read_bytes(src), Path(src).name) if not isinstance(src, dict) else src
    if not isinstance(doc, dict) or doc.get("kind") != OBS_KIND:
        raise ValueError(f"not an {OBS_KIND} file")
    if doc.get("frame") != frame_digest:
        raise ValueError(f"observations are for release frame {doc.get('frame')!r}, not {frame_digest!r}")
    out, dropped, kept = {}, 0, defaultdict(int)
    buildings, sources = doc.get("buildings", {}), doc.get("sources", {})
    if not isinstance(buildings, dict) or not isinstance(sources, dict) or \
            not all(isinstance(v, (str, dict)) for v in sources.values()):
        raise ValueError("buildings and sources must be objects (source records text or objects)")
    for fid, b in sorted(buildings.items()):
        facts = {}
        if not isinstance(b, dict) or not isinstance(b.get("facts", {}), dict) or not set(b) <= {"facts", "bag_id"}:
            raise ValueError(f"bad building record {fid}")
        for name, f in sorted(b.get("facts", {}).items()):
            _check_fact_record(fid, name, f)
            cls = fact_class(f, sources)
            if cls != f["licence_class"]:
                f = dict(f, licence_class=cls)
            if open_only and cls != "OPEN":
                dropped += 1
                continue
            facts[name] = f
            kept[cls] += 1
        if facts:
            out[fid] = facts
    rep = {"file_kind": OBS_KIND, "open_only": bool(open_only), "buildings": len(out),
           "facts_kept": dict(sorted(kept.items())), "private_facts_dropped": dropped,
           "sources": {k: v for k, v in sources.items() if not open_only or _open_source(v)}}
    return out, rep


def wall_mat(name):
    return "o3e_v_gen_wall_" + name


def _rng(fid):
    h = hashlib.sha256(("o3e-demo10-facade:" + str(fid)).encode()).digest()
    return np.random.Generator(np.random.PCG64(int.from_bytes(h[:8], "little")))


def _house_rng(key, h):
    """FAC-FP: one house's own seed, so its variation never moves another building's or house's draws."""
    d = hashlib.sha256(f"o3e-facfp-house:{key}:{h}".encode()).digest()
    return np.random.Generator(np.random.PCG64(int.from_bytes(d[:8], "little")))


# ---- WEB-3 opt-in stable seed (research/places/web3/DESIGN_NOTES.md A3; flag --facade-stable-seed, default off) ---------
SEED_RULE = "stable-key@1"
SEED_ANCHOR_M = 1.0            # fallback anchor grid (ECEF metres)


def seed_keys(features) -> tuple:
    """-> ({feature id: stable seed key} of every released building, number of fallback keys). Key = "building|" + the
    sorted external keys; a building without a key, or sharing its key string with another released building, gets
    "#" + its ECEF anchor (mean of its integer ECEF quanta floored to SEED_ANCHOR_M): no feature id, no region frame."""
    from compiler.coordinates import Q
    base, anchor = {}, {}
    for f in features:
        if f.get("class") != "building":
            continue
        fid = f["feature_id"]
        base[fid] = "building|" + "|".join(sorted(f"{s}:{k}" for s, k in (f.get("external_keys") or [])))
        q = f.get("positions_q")
        q = np.asarray([] if q is None else q, np.int64).reshape(-1, 3)
        if len(q):
            m = q.sum(axis=0) // len(q)                   # exact integer mean (floored), quanta
            step = int(round(SEED_ANCHOR_M / Q))
            anchor[fid] = ",".join(str(int(v) // step) for v in m)
        else:
            anchor[fid] = "none"
    count = defaultdict(int)
    for k in base.values():
        count[k] += 1
    out, fb = {}, 0
    for fid, k in base.items():
        if k == "building|" or count[k] > 1:
            out[fid] = f"{k}#{anchor[fid]}"
            fb += 1
        else:
            out[fid] = k
    return out, fb


def ecef_wall_key(frame, seg) -> str:
    """a wall segment as frame-free numbers: the mean of its released vertices in ECEF, floored to SEED_ANCHOR_M. The
    vertices are the same physical points in any frame (float32 noise ~1e-5 m), so the key is the same for any chunk grid,
    and an edit of one wall changes only that wall's key (FAC-FP: no other wall's or house's draws move)."""
    from compiler.coordinates import Q
    B = np.asarray(frame.basis, np.float64)                  # rows E, N, U as ECEF unit vectors
    o = np.asarray(frame.origin_q, np.float64) * Q
    V = np.asarray(seg.src, np.float64).reshape(-1, 3)
    m = o + V.mean(axis=0) @ B
    return ",".join(str(int(math.floor(v / SEED_ANCHOR_M))) for v in m)


def _pick(rng, weights):
    keys = sorted(weights)
    p = np.array([float(weights[k]) for k in keys])
    return keys[int(rng.choice(len(keys), p=p / p.sum()))]


# ---- 2D geometry -------------------------------------------------------------------------------------------------------
def _clip(poly, axis, val, keep_ge):
    out = []
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        ia = a[axis] >= val if keep_ge else a[axis] <= val
        ib = b[axis] >= val if keep_ge else b[axis] <= val
        if ia:
            out.append(a)
        if ia != ib:
            t = (val - a[axis]) / (b[axis] - a[axis])
            out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
    return out


def _area(poly):
    s = 0.0
    for i in range(len(poly)):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % len(poly)]
        s += x0 * y1 - x1 * y0
    return 0.5 * s


def _clip_rect(poly, u0, u1, v0, v1):
    for axis, val, ge in ((0, u0, True), (0, u1, False), (1, v0, True), (1, v1, False)):
        if len(poly) < 3:
            return []
        poly = _clip(poly, axis, val, ge)
    return poly if len(poly) >= 3 else []


def _line_hits(tri, axis, val):
    """Interval of the other coordinate where the line {axis = val} crosses the triangle, or None."""
    o = 1 - axis
    pts = []
    for i in range(3):
        a, b = tri[i], tri[(i + 1) % 3]
        da, db = a[axis] - val, b[axis] - val
        if da == 0.0:
            pts.append(a[o])
        if (da < 0 < db) or (db < 0 < da):
            t = da / (da - db)
            pts.append(a[o] + t * (b[o] - a[o]))
    return (min(pts), max(pts)) if pts else None


def _merge(iv, tol=1e-4):
    iv = sorted(iv)
    out = []
    for a, b in iv:
        if out and a <= out[-1][1] + tol:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [tuple(x) for x in out]


class Region:
    """Union of a wall segment's triangles in its (u, v) plane (u along the wall to the viewer's right, v = z)."""

    def __init__(self, tri2):
        t = np.asarray(tri2, np.float64).reshape(-1, 3, 2)
        a = (t[:, 1, 0] - t[:, 0, 0]) * (t[:, 2, 1] - t[:, 0, 1]) - (t[:, 2, 0] - t[:, 0, 0]) * (t[:, 1, 1] - t[:, 0, 1])
        t[a < 0] = t[a < 0][:, ::-1]
        keep = np.abs(a) > 1e-9
        self.t = t[keep]
        self.lo, self.hi = self.t.min(axis=1), self.t.max(axis=1)
        self.tl = [tuple(map(tuple, x)) for x in self.t]
        self.u0, self.v0 = self.lo.min(axis=0) if len(self.t) else (0.0, 0.0)
        self.u1, self.v1 = self.hi.max(axis=0) if len(self.t) else (0.0, 0.0)

    def contains(self, pts, eps=1e-7):
        pts = np.asarray(pts, np.float64).reshape(-1, 2)
        a, b, c = self.t[:, 0][None], self.t[:, 1][None], self.t[:, 2][None]
        p = pts[:, None, :]

        def side(p0, p1):
            return (p1[..., 0] - p0[..., 0]) * (p[..., 1] - p0[..., 1]) - (p1[..., 1] - p0[..., 1]) * (p[..., 0] - p0[..., 0])
        return ((side(a, b) >= -eps) & (side(b, c) >= -eps) & (side(c, a) >= -eps)).any(axis=1)

    def rect_inside(self, u0, u1, v0, v1):
        """Exact: the rectangle lies inside the union (area of rect & triangles == rect area; non-overlapping
        triangles of one mesh), and its corners and a 5 x 5 grid are inside (guards against overlaps)."""
        if u1 <= u0 or v1 <= v0:
            return False
        A = (u1 - u0) * (v1 - v0)
        cand = np.nonzero((self.lo[:, 0] < u1) & (self.hi[:, 0] > u0) & (self.lo[:, 1] < v1) & (self.hi[:, 1] > v0))[0]
        s = 0.0
        for i in cand:
            p = _clip_rect(list(self.tl[i]), u0, u1, v0, v1)
            if p:
                s += _area(p)
        if abs(s - A) > 1e-6 * max(A, 1.0):
            return False
        g = np.linspace(0.0, 1.0, 5)
        uu, vv = np.meshgrid(u0 + (u1 - u0) * (0.001 + 0.998 * g), v0 + (v1 - v0) * (0.001 + 0.998 * g))
        return bool(self.contains(np.stack([uu.ravel(), vv.ravel()], axis=1)).all())

    def vline(self, u):
        cand = np.nonzero((self.lo[:, 0] <= u) & (self.hi[:, 0] >= u))[0]
        iv = [h for i in cand for h in [_line_hits(self.tl[i], 0, u)] if h]
        return _merge(iv)

    def hline(self, v):
        cand = np.nonzero((self.lo[:, 1] <= v) & (self.hi[:, 1] >= v))[0]
        iv = [h for i in cand for h in [_line_hits(self.tl[i], 1, v)] if h]
        return _merge(iv)

    def band_spans(self, v0, v1, min_len=0.3):
        """u intervals where the whole band v0..v1 is inside the region (each verified exactly)."""
        if v1 <= v0:
            return []
        sets = [self.hline(v) for v in (v0 + 1e-4, 0.5 * (v0 + v1), v1 - 1e-4)]
        cur = sets[0]
        for s in sets[1:]:
            cur = [(max(a, c), min(b, d)) for a, b in cur for c, d in s if min(b, d) > max(a, c)]
        return [(a, b) for a, b in cur if b - a >= min_len and self.rect_inside(a, b, v0, v1)]

    def top_runs(self, step=0.25, tol=0.01, min_len=1.0):
        """Horizontal runs of the region's top edge: [(u0, u1, v_top)]."""
        n = max(2, int(math.ceil((self.u1 - self.u0) / step)) + 1)
        us = np.linspace(self.u0 + 1e-3, self.u1 - 1e-3, n)
        tops = []
        for u in us:
            iv = self.vline(u)
            tops.append(max(b for _, b in iv) if iv else np.nan)
        runs, start = [], 0
        for i in range(1, n + 1):
            if i == n or not (abs(tops[i] - tops[start]) < tol):
                if np.isfinite(tops[start]) and us[i - 1] - us[start] >= min_len:
                    runs.append((float(us[start]), float(us[i - 1]), float(tops[start])))
                start = i
        return runs


class Segment:
    """One planar wall piece: origin o (xy), right r (xy), outward normal n (xy); region in (u, v)."""

    def __init__(self, n, d, tris3):
        self.n = np.asarray(n, np.float64)
        self.r = np.array([-n[1], n[0]])
        self.o = self.n * d
        self.d = float(d)
        self.phase = 0.0                                          # texture offset along u (_chain_phase)
        src = np.array(tris3, np.float64).reshape(-1, 3, 3)       # released triangles
        U = (src[:, :, :2] - self.o) @ self.r
        t2 = np.stack([U, src[:, :, 2]], axis=2)
        a = (t2[:, 1, 0] - t2[:, 0, 0]) * (t2[:, 2, 1] - t2[:, 0, 1]) - \
            (t2[:, 2, 0] - t2[:, 0, 0]) * (t2[:, 1, 1] - t2[:, 0, 1])
        flip = a < 0
        t2[flip], src[flip] = t2[flip][:, ::-1], src[flip][:, ::-1]
        keep = np.abs(a) > 1e-9
        self.src, self.tri2 = src[keep], t2[keep]               # aligned: region triangle i <-> source triangle i
        self.region = Region(self.tri2)
        self._aff = {}
        self.u0, self.u1 = float(U.min()), float(U.max())
        self.v0, self.v1 = float(self.src[:, :, 2].min()), float(self.src[:, :, 2].max())
        self.length = self.u1 - self.u0

    def world(self, u, v, w):
        return (self.o[0] + u * self.r[0] + w * self.n[0], self.o[1] + u * self.r[1] + w * self.n[1], v)

    def world_n(self, a, b, c):                                   # local (r, z, n) direction -> world
        return (a * self.r[0] + c * self.n[0], a * self.r[1] + c * self.n[1], b)


def _affine(seg, ti):
    """(3,3) A with xyz = A @ (u, v, 1) on source triangle ti (released corners reproduced exactly)."""
    if ti not in seg._aff:
        uv = np.c_[seg.tri2[ti], np.ones(3)]
        seg._aff[ti] = np.linalg.solve(uv, seg.src[ti]).T
    return seg._aff[ti]


def _opening(e):
    return (e["u"][0], e["u"][1], e["v"][0], e["v"][1])


def _runs(flags):
    """[(i0, i1)] inclusive index ranges of consecutive True values."""
    out, i, n = [], 0, len(flags)
    while i < n:
        if flags[i]:
            j = i
            while j + 1 < n and flags[j + 1]:
                j += 1
            out.append((i, j))
            i = j + 1
        else:
            i += 1
    return out


def _zone_mat(zones, v, wtype):
    """DEMO-20: the wall material at height v (first storey zone containing it, else the building's)."""
    for z in zones or ():
        if z["v"][0] <= v < z["v"][1]:
            return z["material"]
    return wtype


def _span_mat(spans, u, wtype):
    """FAC-FP: the wall material at position u along the wall (the span containing it, else the building's)."""
    for s in spans or ():
        if s["u"][0] <= u < s["u"][1]:
            return s["material"]
    return wtype


def _rounded(x):
    """JSON-able copy with floats rounded to 0.1 mm (the builder always works from this form)."""
    if isinstance(x, dict):
        return {k: _rounded(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_rounded(v) for v in x]
    if isinstance(x, (bool, np.bool_)):
        return bool(x)
    if isinstance(x, (int, np.integer)):
        return int(x)
    if isinstance(x, (float, np.floating)):
        return round(float(x), 4)
    return x


def _matches(seg, wall):
    n = np.asarray(wall["plane"]["n"], np.float64)
    return bool(n @ seg.n > MATCH_COS and abs(float(wall["plane"]["d"]) - seg.d) < PLANE_TOL and
                wall["u"][0] < seg.u1 and wall["u"][1] > seg.u0)


def _pair(x, strict=True):
    return isinstance(x, list) and len(x) == 2 and all(_num(c) for c in x) and (x[1] > x[0] if strict else True)


def _trim(t, out_pos=True, splay=False):
    """sill / lintel / door head / step / kick: {material, h, over, out}; a lintel may splay (flat jack arch)."""
    keys = {"material", "h", "over", "out"} | ({"splay"} if splay else set())
    if splay and isinstance(t, dict) and "splay" in t and not (_num(t["splay"]) and 0 <= t["splay"] <= 0.2):
        return False
    return isinstance(t, dict) and set(t) <= keys and t.get("material") in FT.CELLS \
        and _num(t.get("h")) and 0 < t["h"] <= 1.0 and _num(t.get("over")) and 0 <= t["over"] <= 1.0 \
        and _num(t.get("out")) and (0 < t["out"] if out_pos else 0 <= t["out"]) and t["out"] <= 1.0


def _frame_ok(fr, e):
    if not isinstance(fr, dict) or fr.get("style") not in ("modelled", "painted"):
        return False
    if fr["style"] == "painted":
        return set(fr) == {"style"}
    ms = fr.get("mullions")
    return set(fr) <= {"style", "material", "width", "depth", "sides", "mullion", "transom", "mullions"} \
        and fr.get("material") in FT.CELLS and _num(fr.get("width", 0.065)) and 0 < fr.get("width", 0.065) <= 0.3 \
        and _num(fr.get("depth", 0.06)) and 0 < fr.get("depth", 0.06) <= e["depth"] \
        and isinstance(fr.get("sides", True), bool) and isinstance(fr.get("mullion", False), bool) \
        and (fr.get("transom") is None or (_num(fr["transom"]) and 0 < fr["transom"] < 1)) \
        and (ms is None or (isinstance(ms, list) and all(_num(m) for m in ms) and ms == sorted(ms) and
                            all(e["u"][0] + BAND_MULLION_W < m < e["u"][1] - BAND_MULLION_W for m in ms)))


ELEMENT_KEYS = {           # DEMO-30: every field the builder reads, per element type (anything else is refused)
    "window": {"frame", "glass", "sill", "lintel", "arch", "hood", "surround"},       # surround: GEN-4
    "portal": {"arch", "ring", "glass", "frame"}, "column": {"material", "gap", "base", "cap"},       # GEN-4
    "balconette": {"material", "spacing"}, "console": {"material"},
    "balcony_door": {"frame", "glass", "sill", "lintel", "arch"},
    "door": {"material", "head", "step", "arch", "transom"}, "shop": {"material", "kick", "frame"},
    "shop_door": {"material", "kick", "frame"},
    "stoop": {"steps", "material", "rail"}, "shutter": {"material", "style"},
    "cornice": {"material", "brackets", "dentils", "frieze"},
    "balcony": {"kind", "rail", "rail_h", "material", "shape"},
    "oriel": {"shape", "material", "windows", "frame", "glass", "cap"},
    "band": {"role", "material", "faces"}, "awning": {"valance", "material"}}
BALCONY_RECORD_KINDS = ("slab", "french", "glass")        # observed kinds and the families' (glass: modern)


def _check_element(e):
    """One layout element record (fail closed): its type, the type and range of every field the builder reads, and
    the DEMO-29 shapes (an opening's arch, a balcony's plan, an oriel's body)."""
    t = e.get("type") if isinstance(e, dict) else None
    if t not in ELEMENT_TYPES:
        raise ValueError(f"unknown element type {t!r}")
    if not (set(e) <= {"type", "u", "v", "depth"} | ELEMENT_KEYS[t] and _pair(e.get("u")) and _pair(e.get("v"))
            and _num(e.get("depth")) and 0 < e["depth"] <= 2.0):
        raise ValueError(f"degenerate or malformed element {e}")
    (a, c), (v0, v1) = e["u"], e["v"]
    ok = True
    if t in ("window", "balcony_door"):
        ok = _frame_ok(e.get("frame"), e) and e.get("glass") in FT.CELLS and \
            (e.get("sill") is None or _trim(e["sill"])) and \
            (e.get("lintel") is None or _trim(e["lintel"], splay=True))
        hd = e.get("hood")
        if hd is not None:                                    # FELLS-4 window hood
            ok = ok and isinstance(hd, dict) and set(hd) == {"kind", "rise", "out", "material", "oculus"} and \
                hd["kind"] in HOOD_KINDS and _num(hd["rise"]) and 0.1 <= hd["rise"] <= HOOD_RISE[1] and \
                _num(hd["out"]) and 0 < hd["out"] <= 0.1 and hd["material"] in FT.CELLS and \
                (hd["oculus"] is None or hd["oculus"] in FT.CELLS) and not e.get("arch") and not e.get("lintel")
    elif t == "door":
        ok = e.get("material") in FT.CELLS and all(e.get(k) is None or _trim(e[k]) for k in ("head", "step"))
        tr = e.get("transom")
        if tr is not None:
            ok = ok and isinstance(tr, dict) and set(tr) == {"h", "material", "glass"} and _num(tr["h"]) and \
                0.1 <= tr["h"] <= min(0.8, v1 - v0 - 1.0) and tr["material"] in FT.CELLS and \
                tr["glass"] in FT.CELLS and not e.get("arch")
    elif t == "stoop":
        ok = e.get("material") in FT.CELLS and e.get("rail") in (None, *FT.CELLS) and _is_int(e.get("steps")) and \
            1 <= e["steps"] <= STOOP_MAX_STEPS and v1 - v0 <= STOOP_MAX_H + 1e-3 and \
            (v1 - v0) / e["steps"] <= STOOP_MAX_RISER + 0.1 and c - a <= 3.0
    elif t == "shutter":
        ok = e.get("material") in FT.CELLS and e.get("style") in ("louvred", "panel") and \
            e["depth"] <= SHUTTER_MAX_DEPTH and c - a <= 1.5 and v1 - v0 <= 3.5
    elif t == "cornice":
        br = e.get("brackets")
        ok = e.get("material") in FT.CELLS and e["depth"] <= 0.6 and v1 - v0 <= 1.0 and \
            isinstance(e.get("dentils", False), bool) and e.get("frieze", e["material"]) in FT.CELLS and \
            (br is None or (isinstance(br, dict) and set(br) == {"spacing", "width"} and _num(br["spacing"]) and
                            0.25 <= br["spacing"] <= 5.0 and _num(br["width"]) and 0.04 <= br["width"] <= 0.3))
    elif t in ("shop", "shop_door"):
        ok = e.get("material") in FT.CELLS and (e.get("kick") is None or _trim(e["kick"])) and \
            (e.get("frame") is None or (_frame_ok(e["frame"], e) and e["frame"]["style"] == "modelled"))
    elif t == "balcony":
        ok = e.get("kind", "slab") in BALCONY_RECORD_KINDS and e.get("rail") in FT.CELLS and \
            e.get("material") in FT.CELLS and _num(e.get("rail_h", 1.05)) and 0 < e.get("rail_h", 1.05) <= 2.0 and \
            e.get("shape", "rect") in ("rect", "round")
    elif t == "band":
        f = e.get("faces", "ftblr")
        ok = isinstance(e.get("role"), str) and e.get("material") in FT.CELLS and isinstance(f, str) and \
            0 < len(f) and set(f) <= set("ftblr") and len(set(f)) == len(f) and \
            (e["role"] not in GROUND_BANDS or e["depth"] <= PLINTH_MAX_DEPTH_M)   # exempt from placement: a trim
    elif t == "awning":
        ok = e.get("material") in FT.CELLS and _num(e.get("valance", 0.2)) and 0 <= e.get("valance", 0.2) <= 1.0
    elif t == "portal":                                       # GEN-4: multi-bay arch, glazed, voussoir ring
        rg, fr = e.get("ring"), e.get("frame")
        ok = isinstance(e.get("arch"), dict) and e["depth"] <= 1.0 and e.get("glass") in FT.CELLS and \
            isinstance(rg, dict) and set(rg) == {"material", "h", "out", "n"} and rg["material"] in FT.CELLS and \
            _num(rg["h"]) and 0.1 <= rg["h"] <= 1.0 and _num(rg["out"]) and 0 < rg["out"] <= 0.2 and \
            _is_int(rg["n"]) and 5 <= rg["n"] <= 61 and rg["n"] % 2 == 1 and \
            isinstance(fr, dict) and set(fr) == {"material", "width", "mullions", "transoms"} and \
            fr["material"] in FT.CELLS and _num(fr["width"]) and 0.03 <= fr["width"] <= 0.2 and \
            isinstance(fr["mullions"], list) and all(_num(m) and a < m < c for m in fr["mullions"]) and \
            isinstance(fr["transoms"], list) and all(_num(x) and v0 < x < v1 for x in fr["transoms"])
    elif t == "column":                                       # GEN-4: free-standing round column
        ok = e.get("material") in FT.CELLS and _num(e.get("gap")) and 0 <= e["gap"] <= 1.0 and \
            0.2 <= c - a <= 1.4 and abs(e["depth"] - e["gap"] - (c - a)) <= 2e-3 and v1 - v0 <= 16.0 and \
            all(_num(e.get(k)) and 0.05 <= e[k] <= 1.0 for k in ("base", "cap")) and \
            e["base"] + e["cap"] < v1 - v0 - 0.5
    elif t == "balconette":                                   # GEN-4: iron rail and balusters at a sill
        ok = e.get("material") in FT.CELLS and _num(e.get("spacing")) and 0.06 <= e["spacing"] <= 0.5 and \
            e["depth"] <= 0.5 and v1 - v0 <= 1.5 and c - a <= 6.0
    elif t == "console":                                      # GEN-4: stone bracket under a cornice
        ok = e.get("material") in FT.CELLS and e["depth"] <= 1.0 and v1 - v0 <= 1.5 and c - a <= 1.0
    if not ok:
        raise ValueError(f"bad {t} record {e}")
    sr = e.get("surround")
    if sr is not None and not (t == "window" and isinstance(sr, dict) and
                               set(sr) == {"material", "w", "out", "head", "ped"} and sr["material"] in FT.CELLS and
                               _num(sr["w"]) and 0.05 <= sr["w"] <= 0.5 and _num(sr["out"]) and
                               0.01 <= sr["out"] <= 0.2 and _num(sr["head"]) and 0.05 <= sr["head"] <= 0.8 and
                               _num(sr["ped"]) and 0 <= sr["ped"] <= 1.0 and not e.get("lintel") and
                               not e.get("hood")):
        raise ValueError(f"bad surround {sr}")
    ar = e.get("arch")
    if ar is not None:
        tr = ar.get("trim") if isinstance(ar, dict) else None
        ky = ar.get("key") if isinstance(ar, dict) else None
        if not (t in OPENINGS and isinstance(ar, dict) and set(ar) <= {"rise", "trim", "key"} and
                _num(ar.get("rise")) and
                0.0 < ar["rise"] <= 0.5 * (c - a) + 1e-4 and ar["rise"] < v1 - v0 and
                (tr is None or (isinstance(tr, dict) and set(tr) <= {"material", "h", "out"} and
                                tr.get("material") in FT.CELLS and _num(tr.get("h")) and
                                0 < tr["h"] <= 0.5 and _num(tr.get("out")) and 0 < tr["out"] <= 0.2)) and
                (ky is None or (isinstance(ky, dict) and set(ky) == {"material", "w", "h", "out"} and
                                ky["material"] in FT.CELLS and all(_num(ky[k]) for k in ("w", "h", "out")) and
                                0.05 <= ky["w"] <= 1.5 and 0.05 <= ky["h"] <= 1.5 and 0 < ky["out"] <= 0.3))):
            raise ValueError(f"bad arch {ar} for element u {e['u']} v {e['v']}")
    if t == "portal" and not e["arch"].get("rise"):
        raise ValueError(f"portal without an arch {e}")
    if t == "oriel":
        ws = e.get("windows")
        d = e.get("depth")
        if not (e.get("shape") in ORIEL_SHAPES and e.get("material") in FT.ALL_WALLS and d <= 1.5 and
                all(e.get(k) in FT.CELLS for k in ("frame", "glass", "cap")) and isinstance(ws, list) and
                all(_pair(w) and v0 <= w[0] < w[1] <= v1 for w in ws) and
                # a canted front keeps 0.6 m (as laid out); else the cap and soffit fold over (DEMO-30)
                (e["shape"] != "canted" or (c - a) - 2.0 * d >= 0.6 - 1e-3)):
            raise ValueError(f"bad oriel {e}")


@_fail_closed
def check_layout(rec):
    """Fail closed on a malformed layout record: ONE schema for generated and supplied records (DEMO-30), covering
    the type and range of every field the builder reads (kind, wall material, floors, walls and their planes, every
    element, storey zones)."""
    if not isinstance(rec, dict) or rec.get("kind") != LAYOUT_KIND:
        raise ValueError(f"not an {LAYOUT_KIND} record: {rec.get('kind') if isinstance(rec, dict) else rec!r}")
    if rec.get("wall_material") not in FT.ALL_WALLS:
        raise ValueError(f"layout {rec.get('feature_id')}: unknown wall material {rec.get('wall_material')!r}")
    fl = rec.get("floors")
    if isinstance(fl, dict) and "profile" in fl:          # GEN-1: storey heights, a record of the plan (not read)
        pr = fl["profile"]
        if not (isinstance(pr, list) and pr and all(_num(h) and 0.0 < h < 50.0 for h in pr)):
            raise ValueError(f"layout {rec.get('feature_id')}: bad floors profile {pr!r}")
        fl = {k: v for k, v in fl.items() if k != "profile"}
    sc = rec.get("scale")
    if sc is not None and not (isinstance(sc, dict) and sc.get("class") in SCALE_CLASSES and _num(sc.get("k")) and
                               set(sc) <= {"class", "k", "bay_m"} and ("bay_m" not in sc or _num(sc["bay_m"]))):
        raise ValueError(f"layout {rec.get('feature_id')}: bad scale {sc!r}")
    if not (isinstance(fl, dict) and _num(fl.get("z0")) and all(_num(v) for v in fl.values())) or \
            not isinstance(rec.get("source", ""), str) or not isinstance(rec.get("walls", []), list):
        raise ValueError("layout floors (z0), source or walls malformed")
    for w in rec.get("walls", []):
        pl = w.get("plane") if isinstance(w, dict) else None
        if not (isinstance(pl, dict) and _pair(pl.get("n"), False) and _num(pl.get("d")) and
                abs(math.hypot(*pl["n"]) - 1.0) < 1e-3 and _pair(w.get("u"), False) and
                isinstance(w.get("elements", []), list)):
            raise ValueError(f"bad layout wall {w if not isinstance(w, dict) else {k: w[k] for k in w if k != 'elements'}}")
        for e in w.get("elements", []):
            _check_element(e)
        wf = w.get("floors")                   # FELLS-6: a wall's own storey grid (a record of the fit, not read)
        if wf is not None and not (isinstance(wf, dict) and set(wf) - {"profile"} == {"eave", "ground_m",
                                                                                      "storey_m", "upper", "source"}
                                   and (not isinstance(wf, dict) or "profile" not in wf or
                                        isinstance(wf["profile"], list) and all(_num(h) for h in wf["profile"])) and
                                   all(_num(wf[k]) for k in ("eave", "ground_m", "storey_m", "upper")) and
                                   isinstance(wf["source"], str)):
            raise ValueError(f"bad wall floors {wf}")
        sp = w.get("spans")                    # FAC-FP: per-house wall material along u, disjoint and in order
        if sp is not None:
            if not (isinstance(sp, list) and all(isinstance(s, dict) and set(s) == {"u", "material"} and
                                                 _pair(s["u"]) and s["material"] in FT.ALL_WALLS for s in sp) and
                    all(p["u"][1] <= q["u"][0] + 1e-4 for p, q in zip(sp, sp[1:]))):
                raise ValueError(f"bad wall spans {sp}")
    zs = rec.get("wall_zones") or []
    if not isinstance(zs, list):
        raise ValueError("wall_zones must be a list")
    for z in zs:
        if not (isinstance(z, dict) and z.get("material") in FT.ALL_WALLS and _pair(z.get("v"))):
            raise ValueError(f"bad wall zone {z}")


def wall_segments(C):
    """C (m,3,3) vertical wall triangles -> [Segment], planes grown from the largest triangles (deterministic)."""
    C = np.asarray(C, np.float64).reshape(-1, 3, 3)
    if not len(C):
        return []
    fn = np.cross(C[:, 1] - C[:, 0], C[:, 2] - C[:, 0])
    area = 0.5 * np.linalg.norm(fn, axis=1)
    nh = fn[:, :2] / np.maximum(np.linalg.norm(fn[:, :2], axis=1), 1e-12)[:, None]
    cen = C.mean(axis=1)
    left = np.ones(len(C), bool)
    segs = []
    for i in np.argsort(-area, kind="stable"):
        if not left[i]:
            continue
        n = nh[i]
        d0 = float(n @ cen[i, :2])
        cand = np.nonzero(left)[0]
        dist = np.abs(C[cand][:, :, :2] @ n - d0).max(axis=1)
        same = cand[(nh[cand] @ n > COS_TOL) & (dist < PLANE_TOL)]
        if not len(same):
            same = np.array([i])
        left[same] = False
        r = np.array([-n[1], n[0]])
        U = (C[same][:, :, :2] - n * d0) @ r
        lo, hi = U.min(axis=1), U.max(axis=1)
        order = np.argsort(lo, kind="stable")
        comps, cur, end = [], [order[0]], hi[order[0]]
        for j in order[1:]:
            if lo[j] <= end + U_GAP:
                cur.append(j)
                end = max(end, hi[j])
            else:
                comps.append(cur)
                cur, end = [j], hi[j]
        comps.append(cur)
        for cidx in comps:
            segs.append(Segment(n, d0, C[same][cidx]))
    _chain_phase(segs)
    return segs


def _chain_phase(segs, tol=0.1):
    """Set seg.phase so the wall texture runs on around the outline: where one segment ends (u1) and another starts
    (u0) at the same plan point, u + phase is equal on both (DEMO-33). Without it every facet of a curved wall or
    column sampled its own strip of the texture, which read as vertical streaks. A closed outline keeps one seam."""
    ends = [[s.o + u * s.r for u in (s.u0, s.u1)] for s in segs]

    def meets(i, j):                                          # segment j starts where segment i ends
        a, b = segs[i], segs[j]
        return np.hypot(*(ends[i][1] - ends[j][0])) <= tol and min(a.v1, b.v1) > max(a.v0, b.v0)
    done = [False] * len(segs)
    for first in range(len(segs)):
        if done[first]:
            continue
        done[first] = True
        todo = [first]
        while todo:
            i = todo.pop()
            for j in range(len(segs)):
                if done[j]:
                    continue
                if meets(i, j):
                    segs[j].phase = segs[i].phase + segs[i].u1 - segs[j].u0
                elif meets(j, i):
                    segs[j].phase = segs[i].phase + segs[i].u0 - segs[j].u1
                else:
                    continue
                done[j] = True
                todo.append(j)


def eave_of(segs):
    """Length-weighted median of the wall tops sampled every 0.5 m along these segments (the eave the storey grid is
    fitted to), or None without any wall. For a whole building it is the building eave (DEMO-10); for one segment,
    that wall's own eave (FELLS-6)."""
    tops = []
    for s in segs:
        for u in np.linspace(s.u0 + 0.05, s.u1 - 0.05, max(2, int(s.length / 0.5))):
            iv = s.region.vline(u)
            if iv:
                tops.append((max(b for _, b in iv), s.length))
    if not tops:
        return None
    tops.sort()
    w = np.cumsum([t[1] for t in tops])
    return tops[int(np.searchsorted(w, 0.5 * w[-1]))][0]


def grid_fits(e, z0, g, s):
    """FELLS-6: does the storey grid (z0, ground storey g, storey s) leave whole storeys under eave e, with between
    TOP_MARGIN (less a rounding allowance) and TOP_MARGIN + GRID_SLACK_M of wall above the top storey?"""
    r = e - z0 - g
    lo = TOP_MARGIN - EAVE_SAME_M
    if r < lo:
        return False
    n = int((r - lo) // s) if s > 0 else 0
    return r - n * s <= TOP_MARGIN + GRID_SLACK_M


def _bay_widths(centres, u0, u1, bay):
    """FELLS-4: bay widths for observed (unevenly spaced) bay centres: the building's bay, or less where the room to
    the neighbours (or twice the room to the wall ends) is smaller."""
    out = []
    for i, c in enumerate(centres):
        room = [bay, 2.0 * (c - u0), 2.0 * (u1 - c)]
        if i:
            room.append(c - centres[i - 1])
        if i + 1 < len(centres):
            room.append(centres[i + 1] - c)
        out.append(max(0.0, min(room)))
    return out


def fit_floors(height, g, s_target, n_floors=None, lower=False):
    """-> (ground storey g, upper storey s, number of upper storeys, source) so that g + n * s + TOP_MARGIN fills
    the eave height (windows of the top floor end below the roof edge)."""
    if height < g + 0.8:
        return max(2.4, min(g, height - 0.3)), 3.0, 0, "fitted: single storey"
    avail = height - g - TOP_MARGIN
    if n_floors and n_floors >= 2:
        s = avail / (n_floors - 1)
        if 2.6 <= s <= 4.2:
            return g, s, n_floors - 1, "release attribute floors"
        low = _lower_ground(height, g, s_target, [n_floors - 1]) if lower else None   # FELLS-4: the count fits
        if low is not None:                                             # a lower ground storey (no longer refused)
            return low[0], low[1], low[2], "release attribute floors"
    n = max(1, int(round(avail / s_target)))
    s = avail / n
    while s < 2.6 and n > 1:
        n -= 1
        s = avail / n
    while s > 4.2:
        n += 1
        s = avail / n
    if s < 2.6:                     # too low for one more storey: a tall ground floor instead
        low = _lower_ground(height, g, s_target, range(1, 8)) if lower else None
        if low is not None:         # FELLS-4: a lower ground storey lets whole storeys fit (DESIGN.md 15.7)
            return low[0], low[1], low[2], "fitted to eave height (lower ground storey)"
        return g + avail, 3.0, 0, "fitted: tall ground floor"
    return g, s, n, "fitted to eave height"


GROUND_MIN_M = 3.2              # m, lowest ground storey the fit may shrink to (shop openings need 1.8 m + trims)


def _lower_ground(height, g, s_target, counts):
    """FELLS-4: when the drawn ground storey g leaves no whole number of 2.6-4.2 m storeys under the eave, the ground
    storey may shrink (not below GROUND_MIN_M): -> (g', s, n) for the count n in `counts` whose storey s is nearest
    s_target, with g' = height - TOP_MARGIN - n s in [GROUND_MIN_M, g]; None if none fits. Before, such buildings got
    one ground storey as tall as the whole wall (FELLS-3: 9 m shop openings on 3-storey rowhouses)."""
    best = None
    for n in counts:
        lo = (height - TOP_MARGIN - g) / n                   # storey height with the drawn ground storey
        hi = (height - TOP_MARGIN - GROUND_MIN_M) / n         # ... with the lowest ground storey
        if hi < 2.6 or lo > 4.2:
            continue
        s = float(np.clip(s_target, max(lo, 2.6), min(hi, 4.2)))
        key = (abs(s - s_target), n)
        if best is None or key < best[0]:
            best = (key, height - TOP_MARGIN - n * s, s, n)
    return None if best is None else best[1:]


# ---- GEN-1 (DESIGN_GEN1.md): building scale class, storey profiles, class bay module (opt-in --facade-scale) ------
SCALE_CLASSES = ("domestic", "civic", "commercial")
LARGE_M2 = 800.0                # m2 footprint from which a non-residential building is "large" (ESTIMATE)
NONRES_USES = ("office", "retail", "commercial", "industrial", "assembly", "lodging", "education", "healthcare", "sport")
RES_OSM = ("house", "terrace", "apartments", "residential", "detached", "semidetached_house", "dormitory", "bungalow",
           "houseboat", "cabin")
NONRES_OSM = ("retail", "commercial", "office", "industrial", "warehouse", "school", "church", "cathedral", "chapel",
              "hotel", "civic", "public", "hospital", "university", "college", "train_station", "transportation",
              "kindergarten", "government", "supermarket", "manufacture", "parking", "parking_garage", "sports_hall",
              "museum", "fire_station", "kiosk")
# Storey weights (ground, attic from n storeys), bounds and target of the standard storey, bay = k x storey (ESTIMATE)
PROFILES = {"civic": dict(ground=1.25, attic=0.8, attic_from=4, bounds=(2.8, 7.5), target=4.4, k=(0.7, 0.9)),
            "commercial": dict(ground=1.3, attic=1.0, attic_from=10 ** 6, bounds=(3.0, 5.0), target=3.7, k=(0.7, 0.9))}
# GEN-4 (DESIGN_GEN4.md): civic order vocabulary. Class priors (INFERRED) and proportions, all ESTIMATE.
ORDER_PRIOR = {"civic": {"portal": True, "columns": True, "balconettes": True, "surrounds": "aedicule",
                         "consoles": True},
               "commercial": {}}                    # nothing by prior: an observed order fact can enable any element
ORDER_MIN_FRONT_M = 12.0       # the order front: a street-facing wall at least this long with >= 3 bays
ORDER_CHAIN_COS = math.cos(math.radians(10.0))     # composition chain: walls parallel to the front within 10 deg,
ORDER_CHAIN_D_M, ORDER_CHAIN_GAP_M = 3.0, 1.5      # planes within 3 m, joined along the front with gaps <= 1.5 m
ORDER_PAVILION_M = 0.3         # a chain wall whose plane stands this far in front of the order front: a pavilion
ORDER_PAIR_D_M = 0.6           # mirrored pair: planes within this of each other
ORDER_BAND = (0.14, 0.16, 0.30)                    # storey-1 sill band: below / above the storey line, depth (m)
PORTAL_MIN_G = 4.5             # m, ground storey needed for a portal
PORTAL_SPRING_M = 2.6          # m above the floor: lowest spring (and the infill's door transom)
PORTAL_MIN_RATIO = 0.25        # rise / span below this: try fewer bays
PORTAL_DEPTH = 0.45            # m reveal of the portal
PORTAL_VOUSSOIR_M = 0.55       # m of arc per voussoir
PORTAL_MULLION_M = 1.3         # m, mullion spacing of the glazed infill
ORDER_STOREY_MIN = 4.0         # m, storey 1 height needed for a column order
ORDER_COL_MAX_H = 14.0         # m, tallest column
ORDER_COL_HD = 9.0             # column height / diameter
ORDER_COL_D = (0.35, 0.9)      # m, diameter bounds
ORDER_GAP_D = 0.3              # clear gap wall face to column face, x diameter (prior)
ORDER_ENT = (0.12, 0.45, 1.0)  # entablature height: x column height, clipped to [0.45, 1.0] m
ORDER_WIN_GAP = 0.27           # m, order window crown under the entablature (keystone fits)
BALCONETTE = (1.0, 0.26, 0.12)                     # rail top above the band, depth, baluster spacing (m)
IRON_CELL = "solid_paint_black"
STONE_CELL = "solid_stone_light"
VOUSSOIR_CELL = "solid_brick_lintel"


def scale_class(area, fam, use_main=None, usage="", osm_building=None, houses=False):
    """GEN-1: -> (class, reason). One class per building (DESIGN_GEN1.md I1); `domestic` is the old path."""
    usage = str(usage or "").lower()
    ob = str(osm_building or "").lower()
    if houses:
        return "domestic", "observed houses fact"
    if use_main == "residential" or (use_main is None and any(w in usage for w in RESID_WORDS)) or \
            (use_main is None and ob in RES_OSM):
        return "domestic", "residential use"
    if area < LARGE_M2:
        return "domestic", f"footprint {area:.0f} m2 < {LARGE_M2:.0f} m2"
    nonres = use_main in NONRES_USES or (use_main is None and (any(w in usage for w in SHOP_WORDS + OFFICE_WORDS)
                                                               or ob in NONRES_OSM))
    if fam == "masonry_old":
        return "civic", f"footprint {area:.0f} m2, pre-1940 masonry family" + (", non-residential use" if nonres else
                                                                               ", use unknown")
    if nonres:
        return "commercial", f"footprint {area:.0f} m2, {fam} family, non-residential use"
    return "domestic", f"footprint {area:.0f} m2, {fam} family, use unknown"


def profile_weights(cls, n):
    """GEN-1: storey height weights of an n-storey profile (ground first)."""
    W = PROFILES[cls]
    w = [W["ground"]] + [1.0] * (n - 1)
    if n >= W["attic_from"]:
        w[-1] = W["attic"]
    return w


def fit_profile(height, cls, s_target, n_obs=None):
    """GEN-1: -> (storey heights [h0, ...], standard storey s, source) filling height - TOP_MARGIN, or None. An
    observed count is taken when its standard storey lies inside the class bounds; else the count whose standard
    storey is nearest the target (inside the bounds). An observed count is also taken down to the domestic 2.6 m
    storey, so a count the old fit accepted is never dropped by the class profile."""
    lo, hi = PROFILES[cls]["bounds"]
    avail = height - TOP_MARGIN
    if avail < lo:
        return None
    if n_obs is not None and 1 <= n_obs <= MAX_FLOORS:
        w = profile_weights(cls, n_obs)
        s = avail / sum(w)
        if min(lo, 2.6) <= s <= hi:
            return [x * s for x in w], s, "observed count"
    best = None
    for n in range(1, MAX_FLOORS + 1):
        w = profile_weights(cls, n)
        s = avail / sum(w)
        if s < lo:
            break
        if s <= hi and (best is None or abs(s - s_target) < best[0]):
            best = (abs(s - s_target), w, s)
    if best is None:
        return None
    return [x * best[2] for x in best[1]], best[2], "fitted to eave height"


def storey_z(B, k):
    """GEN-1 (DESIGN_GEN1.md I2): bottom of storey k of plan B. Without a profile exactly the old grid."""
    pr = B.get("profile")
    if pr is None:
        return B["z0"] if k == 0 else B["z0"] + B["g"] + (k - 1) * B["s"]
    if k <= len(pr):
        return B["z0"] + float(sum(pr[:k]))
    return B["z0"] + float(sum(pr)) + (k - len(pr)) * B["s"]


def storey_rows(B, top):
    """[(k, bottom, top)] of the storeys laid out under a wall top `top` (a storey is laid out while its bottom is
    1.5 m under the top): the one storey loop of walls and houses."""
    z0, g, s = B["z0"], B["g"], B["s"]
    floors = [(0, z0, z0 + g)]
    k = 1
    if B.get("profile") is None:
        while z0 + g + (k - 1) * s + 1.5 < top:
            floors.append((k, z0 + g + (k - 1) * s, z0 + g + k * s))
            k += 1
        return floors
    floors = [(0, z0, storey_z(B, 1))]
    while storey_z(B, k) + 1.5 < top:
        floors.append((k, storey_z(B, k), storey_z(B, k + 1)))
        k += 1
    return floors


def storey_of(B, v):
    """Index of the storey holding height v (old grid: the old expression)."""
    z0, g, s = B["z0"], B["g"], B["s"]
    if B.get("profile") is None:
        return 0 if v < z0 + g else 1 + int((v - z0 - g) // s)
    k = 0
    while storey_z(B, k + 1) <= v and k < 10 ** 4:
        k += 1
    return k


def profile_fits(e, B):
    """GEN-1: grid_fits for a profile: some storey line k >= 1 leaves TOP_MARGIN .. TOP_MARGIN + GRID_SLACK_M of wall
    under eave e."""
    lo = TOP_MARGIN - EAVE_SAME_M
    k = 1
    while True:
        r = e - storey_z(B, k)
        if r < lo:
            return False
        if r <= TOP_MARGIN + GRID_SLACK_M:
            return True
        k += 1


def odd_bays(L, target):
    """GEN-1: bay count for a wall of length L and bay target: round(L / target), made odd (a centre axis) when the
    wall holds three or more targets: the odd neighbour whose bay is nearer the target, ties to fewer."""
    nb = max(1, int(round(L / target)))
    if L >= 3.0 * target and nb % 2 == 0:
        nb = min((nb - 1, nb + 1), key=lambda n: (abs(L / n - target), n))
    return nb


def sym_doors(nb, nd):
    """GEN-1: nd door bays of nb placed mirrored about the wall centre (the centre bay for an odd count)."""
    nd = max(1, min(nd, nb))
    out = set()
    for j in range(nd // 2):
        i = int(math.floor((j + 0.5) * nb / nd))
        out |= {i, nb - 1 - i}
    if nd % 2:
        out.add(nb // 2)
    return out


# ---- mesh output -----------------------------------------------------------------------------------------------------
class Out:
    """Per-material flat lists; every quad/polygon has its own vertices (flat normals)."""

    def __init__(self):
        self.m = defaultdict(lambda: {"P": [], "N": [], "UV": [], "T": []})

    def tris(self):
        return sum(len(v["T"]) for v in self.m.values())

    def mark(self):
        return {k: len(v["P"]) for k, v in self.m.items()}

    def since(self, mark):
        pts = [v["P"][mark.get(k, 0):] for k, v in sorted(self.m.items())]
        return np.asarray([p for x in pts for p in x], np.float64).reshape(-1, 3)

    def quad(self, mat, seg, pts, nrm, uv, two_sided=False):
        """pts: 4 local (u, v, w) corners in order around the quad; nrm: local (r, z, n) normal; the winding is
        made counter-clockwise seen from nrm (invariant I3)."""
        (u0, v0, w0), (u1, v1, w1), (u2, v2, w2) = pts[0], pts[1], pts[2]
        e1, e2 = (u1 - u0, v1 - v0, w1 - w0), (u2 - u0, v2 - v0, w2 - w0)
        cr = (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0])
        if cr[0] * nrm[0] + cr[1] * nrm[1] + cr[2] * nrm[2] < 0:
            pts, uv = pts[::-1], uv[::-1]
        self._emit(mat, seg, pts, nrm, uv)
        if two_sided:
            self._emit(mat, seg, pts[::-1], tuple(-x for x in nrm), uv[::-1])

    def _emit(self, mat, seg, pts, nrm, uv):
        d = self.m[mat]
        b = len(d["P"])
        for p in pts:
            d["P"].append(seg.world(*p))
        nw = seg.world_n(*nrm)
        d["N"].extend([nw] * len(pts))
        d["UV"].extend(uv)
        for k in range(1, len(pts) - 1):
            d["T"].append((b, b + k, b + k + 1))

    def box(self, mat, seg, u0, u1, v0, v1, w0, w1, faces="ftblr", uv=None):
        """Axis-aligned box in the wall frame; faces from front, top, bottom, left, right."""
        uv = uv or [(0, 0), (1, 0), (1, 1), (0, 1)]
        if "f" in faces:
            self.quad(mat, seg, [(u0, v0, w1), (u1, v0, w1), (u1, v1, w1), (u0, v1, w1)], (0, 0, 1), uv)
        if "t" in faces:
            self.quad(mat, seg, [(u0, v1, w1), (u1, v1, w1), (u1, v1, w0), (u0, v1, w0)], (0, 1, 0), uv)
        if "b" in faces:
            self.quad(mat, seg, [(u0, v0, w0), (u1, v0, w0), (u1, v0, w1), (u0, v0, w1)], (0, -1, 0), uv)
        if "l" in faces:
            self.quad(mat, seg, [(u0, v0, w0), (u0, v0, w1), (u0, v1, w1), (u0, v1, w0)], (-1, 0, 0), uv)
        if "r" in faces:
            self.quad(mat, seg, [(u1, v0, w1), (u1, v0, w0), (u1, v1, w0), (u1, v1, w1)], (1, 0, 0), uv)

    def soup(self, mat, P, T, N, UV):
        d = self.m[mat]
        b = len(d["P"])
        d["P"].extend(map(tuple, P))
        d["N"].extend(map(tuple, N))
        d["UV"].extend(map(tuple, UV))
        d["T"].extend(map(tuple, T + b))

    def arrays(self):
        for mat in sorted(self.m):
            d = self.m[mat]
            if d["T"]:
                yield mat, (np.asarray(d["P"], np.float64), np.asarray(d["T"], np.int64),
                            np.asarray(d["N"], np.float64), np.asarray(d["UV"], np.float64))


def _cell(name):
    s0, t0, s1, t1 = FT.cell_uv(name)
    return [(s0, t0), (s1, t0), (s1, t1), (s0, t1)]


def _cell_map(name, a, c, v0, v1, pts):
    """UV of local (u, v, ...) points stretched over a cell's rectangle (the cell spans [a, c] x [v0, v1])."""
    s0, t0, s1, t1 = FT.cell_uv(name)
    return [(s0 + (p[0] - a) / (c - a) * (s1 - s0), t0 + (p[1] - v0) / (v1 - v0) * (t1 - t0)) for p in pts]


# ---- DEMO-29 shapes: arches and plan outlines (DESIGN.md 15.4) -----------------------------------------------------------
def _arch_geom(a, c, v1, rise):
    """Circle through the springs (a, v1 - rise), (c, v1 - rise) and the crown (uc, v1) -> (uc, cy, R, vs, angles
    left spring -> right spring, an even count so the crown is a vertex)."""
    h, uc = 0.5 * (c - a), 0.5 * (a + c)
    R = (h * h + rise * rise) / (2.0 * rise)
    cy, vs = v1 - R, v1 - rise
    ta = math.atan2(vs - cy, h)
    nh = max(2, int(math.ceil((0.5 * math.pi - ta) / (math.pi / 12) - 1e-9)))
    th = [math.pi - ta - (math.pi - 2 * ta) * i / (2 * nh) for i in range(2 * nh + 1)]
    return uc, cy, R, vs, th


def _arc(uc, cy, R, th):
    return [(uc + R * math.cos(t), cy + R * math.sin(t)) for t in th]


def _spandrels(e):
    """The two wall pieces between an arch and its bounding rectangle's top corners, counter-clockwise in (u, v),
    fanned from the corner."""
    (a, c), (v0, v1) = e["u"], e["v"]
    uc, cy, R, vs, th = _arch_geom(a, c, v1, e["arch"]["rise"])
    P = _arc(uc, cy, R, th)
    m = len(P) // 2
    return [[(a, v1)] + P[:m + 1], [(c, v1)] + P[m:]]


def _arch_outline(a, c, v0, v1, rise):
    """Opening outline: bottom corners then the arch from the right spring to the left one (convex, CCW)."""
    uc, cy, R, vs, th = _arch_geom(a, c, v1, rise)
    return [(a, v0), (c, v0)] + _arc(uc, cy, R, th)[::-1]


def _plan_pts(u0, u1, d, shape, n=8):
    """Plan outline (u, w) of an oriel or round balcony from the wall at u0 out and back to the wall at u1."""
    if shape == "box":
        return [(u0, 0.0), (u0, d), (u1, d), (u1, 0.0)]
    if shape == "canted":
        return [(u0, 0.0), (u0 + d, d), (u1 - d, d), (u1, 0.0)]
    uc, h = 0.5 * (u0 + u1), 0.5 * (u1 - u0)
    return [(uc - h * math.cos(math.pi * i / n), d * math.sin(math.pi * i / n)) for i in range(n + 1)]


def _edges(plan):
    """[(p, tangent, outward normal, length)] of a plan outline (normal in (u, w): to the right of the walk)."""
    out = []
    for p, q in zip(plan[:-1], plan[1:]):
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        if L < 1e-6:
            continue
        t = ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
        out.append((p, t, (-t[1], t[0]), L))
    return out


# ---- lane guard (F5) ---------------------------------------------------------------------------------------------------
LANE_GUARD_MARGIN = (0.15, 0.1, 0.1)       # m: wider, lower start and higher top than check.CLEAR_* (as since DEMO-10)


class LaneGuard:
    """F5 before placement: THE lane envelope (check.LaneEnvelope: exact distance to the lane polyline) widened by
    LANE_GUARD_MARGIN, asked about an element's emitted triangles (DEMO-30; it was a few points per element against
    lane samples 0.25 m apart)."""

    def __init__(self, lane, lane_s, ground, lo=None):
        dw, dlo, dhi = LANE_GUARD_MARGIN
        self.env = None if lane is None else CK.LaneEnvelope(lane, lane_s, ground, CK.CLEAR_HALF_W_M + dw,
                                                             CK.CLEAR_LO_M - dlo if lo is None else lo,
                                                             CK.CLEAR_HI_M + dhi)

    def hits(self, geom):
        """geom: (k,3,3) world triangles, or (k,3) points -> True if any of it is inside the widened envelope."""
        if self.env is None:
            return False
        X = np.asarray(geom, np.float64)
        if not X.size:
            return False
        if X.ndim == 2:
            X = np.repeat(X.reshape(-1, 3)[:, None, :], 3, axis=1)
        return self.env.any_hit(X)


class _Scratch(Out):
    """DEMO-30: geometry only. The builder's own emission of one element (Facades._emit) is kept as world triangles
    and wall-frame (u, v, w) points, so every placement decision is taken on the geometry as it will be emitted."""

    def __init__(self):
        super().__init__()
        self.W, self.loc = [], []

    def _emit(self, mat, seg, pts, nrm, uv):
        Wp = [seg.world(*p) for p in pts]
        self.W.extend((Wp[0], Wp[k], Wp[k + 1]) for k in range(1, len(pts) - 1))
        self.loc.extend(pts)

    def soup(self, *a):
        raise ValueError("an element emits quads only")


OCCUPYING = ("oriel", "balcony", "awning", "stoop", "shutter", "column", "balconette")   # bodies that nothing else may enter (bands may pass under or behind
#                                              balconies and awnings, as string courses do; nothing enters an oriel)
PROTRUDING = ("oriel", "balcony", "awning", "band", "stoop", "shutter", "cornice", "column", "balconette", "console")       # band role plinth starts at the ground by design (exempt)


def _overlap(a, b, tol=1e-4):
    return all(min(a[2 * i + 1], b[2 * i + 1]) - max(a[2 * i], b[2 * i]) > tol for i in range(3))


def _footprint(P, eps=1e-6):
    """Convex hull (counter-clockwise) of planar points (monotone chain). A degenerate hull (collinear points: the
    footprint of vertical faces) becomes a rectangle eps around the segment between its two ends, so clipping
    against it keeps the segment and nothing beyond its ends."""
    pts = sorted(set(map(tuple, np.asarray(P, np.float64).reshape(-1, 2).tolist())))

    def half(seq):
        h = []
        for p in seq:
            while len(h) >= 2 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - \
                    (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(p)
        return h
    hull = np.asarray(half(pts)[:-1] + half(pts[::-1])[:-1], np.float64) if len(pts) >= 3 else np.asarray(pts)
    if len(hull) >= 3 and abs(_area([tuple(x) for x in hull])) > 1e-12:
        return hull
    p, q = np.asarray(pts[0], np.float64), np.asarray(pts[-1], np.float64)
    L = float(np.linalg.norm(q - p))
    t = (q - p) / L if L > 0 else np.array([1.0, 0.0])
    m = np.array([-t[1], t[0]])
    return np.array([p - eps * t - eps * m, q + eps * t - eps * m, q + eps * t + eps * m, p - eps * t + eps * m])


# ---- the generator -----------------------------------------------------------------------------------------------------
class Facades:
    """Walk-along helper for build.py: take() keeps a building's roofs on the normal path and collects its walls;
    generate() draws the facades; arrays() hands per-material meshes to the collector."""

    def __init__(self, rel, features, tex, lane=None, lane_s=None, style_set=DEFAULT_STYLE, roof_nz=0.7,
                 log=print, observations=None, open_only=False, scale=False, matlib=None, order=False, roof_colour=None,
                 stable_seed=False):
        if style_set not in STYLE_SETS:
            raise ValueError(f"unknown facade style set {style_set!r}; known: {sorted(STYLE_SETS)}")
        self.style_name, self.style = style_set, STYLE_SETS[style_set]
        self.tex, self.roof_nz, self.log = tex, roof_nz, log
        self.roof_colour = roof_colour       # CV-9: roof_colour.RoofColour or None (the facts' flat roof colour)
        bld = {f["feature_id"]: f for f in features if f["class"] == "building"}
        self.attrs = {fid: {k: v for k, v in f.get("attributes", [])} for fid, f in bld.items()}
        # DEMO-12 (DESIGN.md 15.1): observed facts per building; None = the DEMO-10 path, untouched
        self.obs, self.obs_report = (None, None) if observations is None else \
            load_observations(observations, rel.frame_digest, open_only)
        self.credits = {}                # DEMO-28: (source, licence, class) of the facts actually applied
        self.scale = bool(scale)         # GEN-1 (DESIGN_GEN1.md): scale class, storey profile, class bay module
        self.order = bool(order)         # GEN-4 (DESIGN_GEN4.md): civic order vocabulary (needs scale)
        if self.order and not self.scale:
            raise ValueError("the facade order (GEN-4) needs the scale class (GEN-1)")
        self.roof_area = defaultdict(float)   # GEN-1: projected area of the released up-facing triangles (footprint)
        mass, road = [], []
        for vm in rel.visual_meshes():
            if vm["class"] not in ("building", "road") or not len(vm["T"]):
                continue
            fn, _ = M.face_normals(vm["P"], vm["T"])
            if vm["class"] == "building":
                mass.append(vm["P"][vm["T"][fn[:, 2] >= WALL_NZ]])
                if self.scale:      # GEN-1: footprint = projected area of the released mass's up-facing faces (the
                    tri = mass[-1]  # whole release, whatever later takes the roofs: ortho drape, photo meshes)
                    e1, e2 = tri[:, 1, :2] - tri[:, 0, :2], tri[:, 2, :2] - tri[:, 0, :2]
                    self.roof_area[vm["feature_id"]] += float(0.5 * np.abs(e1[:, 0] * e2[:, 1] -
                                                                           e1[:, 1] * e2[:, 0]).sum())
            else:
                road.append(vm["P"][vm["T"][fn[:, 2] >= 0.7]])
        self.mass = CK.Ground(np.concatenate(mass)) if mass and sum(map(len, mass)) else None
        self.road = CK.Ground(np.concatenate(road)) if road and sum(map(len, road)) else None
        V, T, phys, fid = rel.collision_soup()
        keep = ~np.isin(fid, list(bld)) & (phys != "water_surface")
        tris = V[T[keep]]
        nz = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])[:, 2]
        self.ground = CK.Ground(tris[nz > 0]) if (nz > 0).any() else None
        self.guard = LaneGuard(lane, lane_s, self.ground)
        self._lane, self._ground_guard = (lane, lane_s), None
        self.walls, self.rest_wall, self.rest_roof = defaultdict(list), defaultdict(list), defaultdict(list)
        # TEX-1 (DESIGN_TEX1.md): the shared CC0 material library names the materials; None = the plain Out
        self.matlib = matlib
        if matlib is not None and matlib.bounds and "walls_bounded" in self.style:   # COLOR-2: bounded weights variant
            self.style = {**self.style, "walls": self.style["walls_bounded"]}
        self.out = Out() if matlib is None else matlib.make_out()
        if matlib is not None:
            matlib.attach(self.obs, self.style.get("pool", ()))
        self.layouts = {}                    # feature id -> o3e-facade-layout@1 record (what the builder drew)
        self.areas = defaultdict(lambda: [0.0, 0.0])   # feature id -> [wall pieces m2, openings m2] (F2 check)
        self.elements = []                   # (feature id, kind, u0, u1, v0, v1, w0, w1, o, r, n): emitted extents
        self._fid = None
        self.report = {"style_version": STYLE_VERSION, "style_set": style_set, "buildings": {},
                       "appearance": "INVENTED (procedural, seeded by building id): wall material and colour, "
                                     "window/door/shop layout, frames, sills, lintels, balconies, awnings, cornices",
                       "skipped": defaultdict(int)}
        if self.obs_report is not None:
            self.report["observations"] = self.obs_report
        # WEB-3 (opt-in): seeds from the building's stable source key and a frame-free wall plane, not the feature id
        self.seed, self._seed_frame = None, None
        if stable_seed:
            self.seed, fb = seed_keys(features)
            self._seed_frame = rel.frame
            self.report["seed"] = {"rule": SEED_RULE, "fallback": fb}
            self.report["appearance"] = self.report["appearance"].replace("seeded by building id",
                                                                          "seeded by the building's stable source key")
            if matlib is not None:
                matlib.seed_of = dict(self.seed)

    def _seed(self, fid):
        """the key every per-building draw is seeded by: the feature id (default) or the stable key (WEB-3 flag)"""
        return fid if self.seed is None else self.seed.get(fid, fid)

    # -- collection -------------------------------------------------------------------------------------------------
    def take(self, vm, T):
        """-> the triangles of a released building primitive that stay on the normal path (roofs, n_z >= roof_nz)."""
        P = vm["P"]
        if not len(T):
            return T
        fn, _ = M.face_normals(P, T)
        nz = fn[:, 2]
        fid = vm["feature_id"]
        wall = np.abs(nz) < WALL_NZ
        steep = (nz >= STEEP_NZ) & (nz < self.roof_nz)
        other = ~wall & ~steep & (nz < self.roof_nz)
        self.walls[fid].append(P[T[wall]])
        self.rest_roof[fid].append(P[T[steep]])
        self.rest_wall[fid].append(P[T[other]])
        return T[nz >= self.roof_nz]

    # -- probes -----------------------------------------------------------------------------------------------------
    def _mass_top(self, xyz):
        """True where a released building mass covers the point (a roof above it at that xy)."""
        xyz = np.asarray(xyz, np.float64).reshape(-1, 3)
        if self.mass is None:
            return np.zeros(len(xyz), bool)
        rows, z, _ = self.mass.heights(xyz[:, :2])
        out = np.zeros(len(xyz), bool)
        out[rows[z > xyz[rows, 2]]] = True
        return out

    def _ground_at(self, xy, z_ref):
        if self.ground is None:
            return np.full(len(xy), np.nan)
        z, _, _ = self.ground.floor(np.asarray(xy, np.float64).reshape(-1, 2), z_ref)
        return z

    # -- placement (DESIGN.md F5, F7): the one decision for protruding elements -----------------------------------
    def _geometry(self, seg, e):
        """The builder's own emission of element record e -> ((k,3,3) world triangles, (m,3) wall-frame points)."""
        sc = _Scratch()
        keep = self.__dict__.get("out")
        self.out = sc
        try:
            self._emit(seg, e, None)
        finally:
            if keep is None:
                del self.out
            else:
                self.out = keep
        return np.asarray(sc.W, np.float64).reshape(-1, 3, 3), np.asarray(sc.loc, np.float64).reshape(-1, 3)

    def _headroom(self, X, z_ref, need=CLEAR_ABOVE_GROUND_M):
        """Least height of emitted geometry X (k,3,3) above the ground below it: exact per triangle (its own plane over
        its own footprint; a vertical triangle at its lowest z over its footprint line) against every up-facing surface
        no steeper than 60 degrees (narrow raised strips count; near-vertical mesh faces are not ground). Surfaces
        wholly more than CLEAR_ABOVE_GROUND_M above the element's top are other levels; those below it are ground even
        when the element would be buried in them. Without any ground under it, the ground is taken at z_ref.
        Exact whenever the result is below `need`; otherwise any value >= need. z_ref is taken as the layout record
        stores it (0.1 mm), so a record decides the same when it is laid out and when it is supplied."""
        z_ref = round(float(z_ref), 4)
        zmin = float(X[:, :, 2].min())
        if self.ground is None:
            return zmin - z_ref
        z_lo, z_hi = z_ref - CK.RAY_BELOW_M, float(X[:, :, 2].max()) + CLEAR_ABOVE_GROUND_M
        G = self.ground.max_z_within(_footprint(X[:, :, :2]), z_lo, z_hi, 0.5)
        if G is None:
            return zmin - z_ref
        tmin = X[:, :, 2].min(axis=1)
        best = None
        for i in np.argsort(tmin, kind="stable"):
            bound = float(tmin[i]) - G                  # no ground under triangle i is higher than G
            if bound >= min(need if best is None else best, need):
                return bound if best is None else min(best, bound)
            t = X[i]
            n = np.cross(t[1] - t[0], t[2] - t[0])
            if np.linalg.norm(n) < 1e-12:               # no area: its edges belong to other triangles
                continue
            if abs(n[2]) > 1e-6 * np.linalg.norm(n):    # its plane over its footprint
                v = self.ground.max_z_within(t[:, :2], z_lo, z_hi, 0.5,
                                             (-n[0] / n[2], -n[1] / n[2], float(n @ t[0]) / n[2]))
            else:                                       # vertical: its lowest z along its footprint line
                v = self.ground.max_z_within(_footprint(t[:, :2]), z_lo, z_hi, 0.5, (0.0, 0.0, float(tmin[i])))
            if v is not None and (best is None or -v < best):
                best = -v
        return best if best is not None else zmin - z_ref

    def _behind_oriel(self, k, a, c):
        """Does the u interval [a, c] of storey k lie (partly) behind an oriel admitted on this wall?"""
        return any(k0 <= k <= k1 and a < u1 + 0.15 and c > u0 - 0.15
                   for u0, u1, k0, k1 in self.__dict__.get("_ori", ()))

    def _admit(self, seg, e, z_ref, register=True, probe=None):
        """THE placement decision for a protruding element (oriel, balcony, awning, band; DESIGN.md 15 F5/F7), taken
        on the record as it will be stored (rounded) and the geometry the builder emits from it:
        headroom (_headroom >= CLEAR_ABOVE_GROUND_M), occupancy (its wall-frame box must not enter an oriel, nor,
        for an oriel/balcony/awning, any admitted oriel/balcony/awning body of this wall: these all start at the wall,
        so their boxes overlap only where the bodies meet), optional F4 probe points, then the lane guard.
        -> (rounded record, None) or (None, reason: low | occupied | blind | lane)."""
        e = _rounded(e)
        X, loc = self._geometry(seg, e)
        t = e["type"]
        if t in GROUND_STANDING:              # FAC-FP: no overhead rule; off the road, a stoop standing on ground
            why = self._ground_standing(seg, e, X, loc, z_ref)
            if why:
                return None, why
        elif self._headroom(X, z_ref) < CLEAR_ABOVE_GROUND_M:
            return None, "low"
        box = (loc[:, 0].min(), loc[:, 0].max(), loc[:, 1].min(), loc[:, 1].max(), loc[:, 2].min(), loc[:, 2].max())
        occ = self.__dict__.setdefault("_occ", [])
        if any(_overlap(box, ob) for kind, ob in occ if kind == "oriel" or e["type"] in OCCUPYING):
            return None, "occupied"
        if probe is not None and not self._free(seg, probe):
            return None, "blind"
        if self.guard.hits(X):
            return None, "lane"
        if register and e["type"] in OCCUPYING:
            occ.append((e["type"], box))
        return e, None

    def _ground_standing(self, seg, e, X, loc, z_ref):
        """FAC-FP part of the placement decision for elements that are at ground level by design (stoop) or are
        shallow opening trims (shutter): the plan footprint, widened by STOOP_ROAD_CLEAR_M, touches no road surface;
        nothing is inside the lane envelope reaching down to below the lane floor; and a stoop stands on the ground
        (so the missing overhead rule cannot be used to hang a solid body in the air). -> reason or None."""
        (a, c), (v0, v1) = e["u"], e["v"]
        w = float(loc[:, 2].max()) + STOOP_ROAD_CLEAR_M
        plan = np.array([seg.world(u, 0.0, d)[:2] for u, d in ((a - STOOP_ROAD_CLEAR_M, 0.02),
                                                              (c + STOOP_ROAD_CLEAR_M, 0.02),
                                                              (c + STOOP_ROAD_CLEAR_M, w),
                                                              (a - STOOP_ROAD_CLEAR_M, w))])
        if self.road is not None and self.road.max_z_within(plan, z_ref - 4.0, z_ref + 4.0) is not None:
            return "road"
        if e["type"] in ("stoop", "step"):
            pts = [seg.world(u, 0.0, d)[:2] for u in (a, 0.5 * (a + c), c) for d in (0.05, e["depth"])]
            g = self._ground_at(pts, v1)
            g = g[np.isfinite(g)]
            lowest = float(g.min()) if len(g) else z_ref
            if v0 > lowest + STOOP_BASE_TOL or (e["type"] == "stoop" and v1 > lowest + STOOP_MAX_H + 0.2):
                return "floating"
        if self._lane[0] is not None:
            if self._ground_guard is None:
                self._ground_guard = LaneGuard(*self._lane, self.ground, lo=-1.0)
            if self._ground_guard.hits(X):
                return "lane"
        return None

    def _clear_spans(self, seg, spans, make, z_ref, step=0.5, min_len=0.3):
        """Bands and signs: each u span's record make(a, b) as it is when _admit takes it, else the parts of it that
        it takes (in pieces of at most `step`). Cut or dropped spans are counted (skipped band_low, lane_guard,
        band_occupied). -> admitted records."""
        out = []
        sk = self.report["skipped"]
        for a, b in spans:
            e, why = self._admit(seg, make(a, b), z_ref)
            if e is not None:
                out.append(e)
                continue
            sk[{"low": "band_low", "lane": "lane_guard"}.get(why, "band_" + why)] += 1
            us = [float(u) for u in np.linspace(a, b, max(1, int(math.ceil((b - a) / step))) + 1)]
            got = [self._admit(seg, make(c, d), z_ref)[0] for c, d in zip(us, us[1:])]
            for i, j in _runs([g is not None for g in got]):
                if us[j + 1] - us[i] < min_len:
                    continue
                e = got[i] if i == j else self._admit(seg, make(us[i], us[j + 1]), z_ref)[0]
                if e is not None:
                    out.append(e)
                else:                                   # the merged run is not taken: its pieces are
                    out.extend(got[i:j + 1])
        return out

    def _street(self, seg, z_ref):
        """Distance (m) to the nearest road surface in front of the wall, or None."""
        if self.road is None:
            return None
        us = seg.u0 + seg.length * np.array([0.2, 0.5, 0.8])
        ds = np.arange(1.0, STREET_PROBE_M + 0.1, 1.0)
        pts = np.array([seg.world(u, 0.0, d)[:2] for d in ds for u in us])
        rows, z, _ = self.road.heights(pts)
        rows = rows[np.abs(z - z_ref) < 4.0]
        if not len(rows):
            return None
        return float(ds[rows // len(us)].min())

    # -- generation -------------------------------------------------------------------------------------------------
    def generate(self, layouts=None):
        """Lay out (or take the supplied `layouts` {feature id: o3e-facade-layout@1 record}) and build every
        collected building."""
        layouts = layouts or {}
        for fid in sorted(self.walls):
            C = np.concatenate(self.walls[fid]) if self.walls[fid] else np.zeros((0, 3, 3))
            before = self.out.tris()
            info = self._building(fid, C, layouts.get(fid))
            info["tris"] = self.out.tris() - before
            self.report["buildings"][fid] = info
        rep = self.report
        b = rep["buildings"].values()
        if self.style.get("rowhouse"):
            rep["appearance"] += ", per-house wall colour, stoops, shutters, bracketed cornices"
        extra = tuple(k for k in EXTRA_COUNT_KEYS if any(k in x for x in b))     # DEMO-29: only when present
        rep["summary"] = {k: int(sum(x.get(k, 0) for x in b)) for k in
                          COUNT_KEYS + ("tris",) + extra}
        rep["summary"]["buildings"] = len(rep["buildings"])
        for key in ("family", "wall", "use") + (("scale",) if self.scale else ()):
            c = defaultdict(int)
            for x in b:
                v = x.get(key, "layout record")             # GEN-1 scale: absent on supplied layout records
                c[v["value"] if isinstance(v, dict) else v] += 1
            rep["summary"]["by_" + key] = dict(sorted(c.items()))
        rep["skipped"] = dict(sorted(rep["skipped"].items()))
        if self.obs is not None:
            rep["observations"]["credits"] = [
                {"source": s, "licence": lic or None, "licence_class": cls, "facts": c["facts"],
                 "attribution": sorted(c["attribution"])}
                for (s, lic, cls), c in sorted(self.credits.items())]
            by_fact, by_lic, priv = defaultdict(int), defaultdict(int), 0
            for x in b:
                o = x.get("observed") or {}
                for k, v in o.items():
                    by_fact[k] += 1
                    by_lic[v["licence_class"]] += 1
                priv += any(v["licence_class"] == "PRIVATE" for v in o.values())
            rep["summary"]["observed"] = {"buildings_with_observed_facts": sum(bool(x.get("observed")) for x in b),
                                          "buildings_with_private_facts": priv, "by_fact": dict(sorted(by_fact.items())),
                                          "by_licence_class": dict(sorted(by_lic.items()))}
        return rep

    def _family(self, fam):
        return self.style.get("families", {}).get(fam) or FAMILIES[fam]

    def _plan(self, fid, segs, base, rng):
        a = self.attrs.get(fid, {})
        eave = eave_of(segs)
        if eave is None:
            eave = base + 3.0
        street = {}
        for i, s in enumerate(segs):
            street[i] = self._street(s, base) if s.length >= MIN_WALL_M else None
        gz = []
        for i, s in enumerate(segs):
            if street[i] is not None or not any(v is not None for v in street.values()):
                us = np.linspace(s.u0, s.u1, max(2, int(s.length / 2.0)))
                gz.extend(self._ground_at([s.world(u, 0, GROUND_PROBE_M)[:2] for u in us], base).tolist())
        gz = np.asarray(gz, np.float64)
        gz = gz[np.isfinite(gz)]
        z0 = max(base, float(np.median(gz))) if len(gz) else base
        height = eave - z0
        year = next((a[k] for k in YEAR_KEYS if k in a), None)
        roof = str(a.get("roof_type", "unknown"))
        if year is not None:
            try:
                y = int(str(year)[:4])
                fam, fam_src = ("masonry_old" if y < 1940 else "postwar" if y < 1975 else "modern"), \
                    f"release attribute construction year {y}"
            except ValueError:
                year = None
        if year is None:
            cls = "old_low" if (roof == "slanted" and height <= 20.0) else "tall" if height > 28.0 else "other"
            fam = _pick(rng, self.style["era"][cls])
            fam_src = f"INFERRED (no construction year): era class {cls} from roof form '{roof}' and height " \
                      f"{height:.1f} m, weighted draw"
        F = self._family(fam)
        walls = self.style["walls"].get(fam) or F["walls"]
        usage = str(a.get("usage", "unknown")).lower()
        if any(w in usage for w in SHOP_WORDS):
            shop, use_src = True, "release attribute usage"
        elif any(w in usage for w in RESID_WORDS + OFFICE_WORDS):
            shop, use_src = rng.random() < 0.15, "release attribute usage (corner shop drawn)"
        else:
            shop = rng.random() < F["shop"] and height >= 6.0
            use_src = "INFERRED (usage unknown): shop ground floor on street-facing walls, weighted draw"
        g = rng.uniform(*F["ground"]) + (0.4 if shop else 0.0)
        nf = a.get("floors")
        try:
            nf = int(nf) if nf is not None else None
        except (TypeError, ValueError):
            nf = None
        st = a.get("facade_storey_mm")
        s_t = float(st) / 1000.0 if isinstance(st, (int, float)) and 2600 <= st <= 4200 else rng.uniform(*F["storey"])
        fit_in = (g, s_t, nf)                       # FELLS-6: the same fit, per wall, where a wall has its own eave
        g, s, n_up, fsrc = fit_floors(height, g, s_t, nf, self.style.get("lower_ground", False))
        if fsrc == "release attribute floors" and str(a.get("floors_kind", "")).upper():
            fsrc += f" ({str(a.get('floors_kind')).upper()})"
        P = dict(F=F, fam=fam, z0=z0, base=base, eave=eave, g=g, s=s, n_up=n_up, street=street, fit_in=fit_in,
                 wall=_pick(rng, walls), frame=_pick(rng, F["frames"]), layout=_pick(rng, F["layouts"]),
                 bay=rng.uniform(*F["bay"]), win_frac=rng.uniform(*F["win_w"]), ribbon=rng.random() < F["ribbon"],
                 balcony=rng.random() < F["balcony"] and n_up >= 1, bal_alt=rng.random() < 0.5,
                 shop=shop, awning=rng.random() < 0.5,
                 rail=F["rail"] if rng.random() < 0.5 else FT.RAILS[int(rng.integers(len(FT.RAILS)))], fascia=FT.FASCIAS[int(rng.integers(len(FT.FASCIAS)))],
                 awning_kind=FT.AWNINGS[int(rng.integers(len(FT.AWNINGS)))],
                 door=FT.DOORS[int(rng.integers(len(FT.DOORS) - 1))] if fam != "modern" else "glass_alu",
                 glass=[FT.BARE_GLASS[int(k)] for k in rng.choice(len(FT.BARE_GLASS), 2, replace=False)],
                 shop_cell=f"shop_{int(rng.integers(FT.SHOPS))}", lintel=rng.random() < F["lintel"],
                 course=rng.random() < F["course"], cornice=rng.uniform(*F["cornice"]))
        if not any(v is not None for v in street.values()) and segs:
            P["front"] = int(np.argmax([s.length for s in segs]))
        else:
            P["front"] = None
        P["info"] = {"rung": "generated", "family": {"value": fam, "source": fam_src},
                     "wall": None, "frame": None,          # set below, from the final plan
                     "use": {"value": "shop ground floor" if shop else "no shop", "source": use_src},
                     "floors": {"value": n_up + 1, "ground_m": round(g, 2), "storey_m": round(s, 2), "source": fsrc},
                     "eave_m": round(height, 2)}
        if self.obs is not None and self.obs.get(fid):
            self._observe(P, self.obs[fid], height, rng)
        if self.scale:                                  # GEN-1: after every draw and observation, no new draw
            self._scale_plan(fid, P, a, height)
        # DEMO-28: one writer, after every draw and observation; the layout is made from these same plan values
        P["info"].update(wall=P["wall"], frame=P["frame"])
        return P

    def _observe(self, P, facts, height, rng):
        """DEMO-12 (DESIGN.md 15.1): replace drawn values with observed facts (each passed its gate in the
        observation step); record what was used. Runs after every DEMO-10 draw, so unobserved values stay as drawn."""
        used = {}

        def credit(name):
            self._credit_fact(facts[name])

        def take(name, value):
            credit(name)
            f = facts[name]
            used[name] = {"value": value, "source": f["source"], "licence_class": f["licence_class"],
                          "label": f.get("label", "OBSERVED")}
            if f.get("ids"):
                used[name]["ids"] = f["ids"]
        info = P["info"]
        if "construction_year" in facts:
            y = int(facts["construction_year"]["value"])
            fam = "masonry_old" if y < 1940 else "postwar" if y < 1975 else "modern"
            if fam != P["fam"]:                      # family follows the year; its own draws come from the family
                F = self._family(fam)
                P.update(F=F, fam=fam, layout=_pick(rng, F["layouts"]), bay=rng.uniform(*F["bay"]),
                         win_frac=rng.uniform(*F["win_w"]), ribbon=rng.random() < F["ribbon"],
                         balcony=rng.random() < F["balcony"] and P["n_up"] >= 1, lintel=rng.random() < F["lintel"],
                         course=rng.random() < F["course"], cornice=rng.uniform(*F["cornice"]),
                         wall=_pick(rng, self.style["walls"].get(fam) or F["walls"]),
                         frame=_pick(rng, F["frames"]))
                if fam == "modern":
                    P["door"] = "glass_alu"
            take("construction_year", y)
            info["family"] = {"value": fam, "source": f"{facts['construction_year']['source']}: year {y}"}
        if "use" in facts:             # after the family redraw, before every fact that describes what is seen
            v = facts["use"]["value"]
            shop_as_drawn = self._use_plan(P, v)
            take("use", dict(sorted(v.items())))
            info["use"] = {"value": "shop ground floor" if P["shop"] else "no shop",
                           "source": facts["use"]["source"] + ("; ground floor as drawn" if shop_as_drawn else "")}
        if "shop" in facts:
            P["shop"] = bool(facts["shop"]["value"])
            take("shop", P["shop"])
            info["use"] = {"value": "shop ground floor" if P["shop"] else "no shop",
                           "source": facts["shop"]["source"]}
        if "floors" in facts or "storey_m" in facts:
            n = int(facts["floors"]["value"]) if "floors" in facts else None
            st = float(facts["storey_m"]["value"]) if "storey_m" in facts else P["s"]
            g_in, s_in, _ = P["fit_in"]                # FELLS-6: per-wall fits start from the drawn ground storey
            P["fit_in"] = (g_in, float(facts["storey_m"]["value"]) if "storey_m" in facts else s_in, n)
            g, s, n_up, src = fit_floors(height, P["g"], st, n, self.style.get("lower_ground", False))
            if n is not None and src == "release attribute floors":     # the observed count fits the eave
                take("floors", n)
            if "storey_m" in facts and n is None:
                take("storey_m", round(s, 2))
            elif "storey_m" in facts and "floors" not in used:       # count did not fit: the height still steered
                credit("storey_m")
            P.update(g=g, s=s, n_up=n_up)
            P["balcony"] = P["balcony"] and n_up >= 1
            info["floors"] = {"value": n_up + 1, "ground_m": round(g, 2), "storey_m": round(s, 2),
                              "source": (facts["floors"]["source"] if "floors" in used else src)}
        if "bay_m" in facts:
            P["bay"] = float(facts["bay_m"]["value"])
            take("bay_m", P["bay"])
        if "win_frac" in facts:
            P["win_frac"] = float(np.clip(facts["win_frac"]["value"], 0.3, 0.9))
            take("win_frac", P["win_frac"])
        if "win_h" in facts:                                      # FELLS-4: no draw
            P["F"] = dict(P["F"], win_h=float(facts["win_h"]["value"]))
            take("win_h", P["F"]["win_h"])
        if "wall" in facts:
            v = facts["wall"]["value"]
            mat = v.get("material")
            if v.get("rgb") is not None:                 # a colour: nearest palette entry within the class
                P["wall"] = nearest_wall(v["rgb"], mat, self.style.get("pool", ()))
            else:                                        # a class only: the family's own weights within that class
                table = self.style["walls"].get(P["fam"]) or P["F"]["walls"]
                opts = {k: w for k, w in table.items() if FT.ALL_WALLS[k][0] == mat} or \
                    {k: 1 for k, t in FT.WALL_TYPES.items() if t[0] == mat and k not in FT.OBSERVED_ONLY}
                if not opts:
                    raise ValueError(f"observed wall material {mat!r} has no palette entry")
                P["wall"] = _pick(rng, opts)
            take("wall", {"rgb": [round(float(c), 1) for c in v["rgb"]] if v.get("rgb") is not None else None,
                          "material": mat, "palette": P["wall"]})
        if "frame" in facts:
            want = facts["frame"]["value"]
            if want not in ("light", "dark"):            # DEMO-29: a palette name (FELLS-4: or a paint), no draw
                P["frame"] = want
            else:
                opts = {k: w for k, w in P["F"]["frames"].items() if (k in LIGHT_FRAMES) == (want == "light")}
                P["frame"] = _pick(rng, opts or ({"white": 1} if want == "light" else {"dark_grey": 1}))
            take("frame", want)
        # DEMO-19 (DESIGN.md 15.1): arrangement facts read from street photos; no random draw happens here, so a
        # file without them gives exactly the DEMO-12 plan
        if "windows" in facts:
            P["ribbon"] = facts["windows"]["value"] == "ribbon"
            if facts["windows"]["value"] == "band":               # DEMO-20 (DESIGN.md 15.2)
                P["band"] = True
            take("windows", facts["windows"]["value"])
        if "balconies" in facts:
            v = facts["balconies"]["value"]
            P.update(self._balcony_plan(v, P["n_up"]))
            take("balconies", dict(sorted(v.items())))
        for name in ("course", "awning"):
            if name in facts:
                v = facts[name]["value"]
                P[name] = bool(v) if not isinstance(v, dict) else True
                if isinstance(v, dict):                           # DEMO-20 observed awning placement
                    P["awning_obs"] = {"run": bool(v.get("run", False))}
                    if "kind" in v:
                        P["awning_kind"] = v["kind"]
                take(name, P[name] if not isinstance(v, dict) else dict(sorted(v.items())))
        if "zones" in facts:                                      # DEMO-20: after floors are final
            P["zones"], info["zones"] = self._zones_plan(P, facts["zones"]["value"])
            take("zones", facts["zones"]["value"])
        # DEMO-29 (DESIGN.md 15.4): shapes with depth; plan values only, no random draw
        if "arches" in facts:
            v = facts["arches"]["value"]
            P["arches"] = {"kind": v["kind"], "floors": set(v["floors"]) if "floors" in v else None,
                           "top": bool(v.get("top", False)), "openings": v.get("openings", "all"),
                           "trim": bool(v.get("trim", True))}
            take("arches", dict(sorted(v.items())))
        if "oriels" in facts:
            v = facts["oriels"]["value"]
            P["oriel"] = {"shape": v["shape"], "floors": sorted(set(v["floors"])), "bays": v.get("bays", "middle"),
                          "width_bays": int(v.get("width_bays", 1)), "depth": float(v.get("depth", ORIEL_DEPTH)),
                          "material": self._zone_wall(P, v["wall"]) if "wall" in v else None}
            take("oriels", dict(sorted(v.items())))
        if "ground_windows" in facts:
            P["ground_band"] = facts["ground_windows"]["value"] == "band"
            take("ground_windows", facts["ground_windows"]["value"])
        # FAC-FP (DESIGN.md 15.6): plan values only, no random draw
        if "houses" in facts:
            v = facts["houses"]["value"]
            P["houses_obs"] = v
            take("houses", dict(sorted(v.items())))
        if "stoop" in facts:
            v = facts["stoop"]["value"]
            P["stoop"] = None if v["steps"] == 0 else {"steps": v["steps"], "rail": bool(v.get("rail", False)),
                                                       "material": STOOP_CELLS[v.get("material", "marble")]}
            take("stoop", dict(sorted(v.items())))
        if "cornice" in facts:
            v = facts["cornice"]["value"]
            P["cornice_kind"] = v["kind"]
            if "colour" in v:
                P["cornice_cell"] = trim_cell(v["colour"])
            if "frieze" in v:                                     # FELLS-4: a frieze board of its own colour
                P["frieze_cell"] = trim_cell(v["frieze"])
            take("cornice", dict(sorted(v.items())))
        if "shutters" in facts:
            v = facts["shutters"]["value"]
            P["shutters"] = None if v["kind"] == "none" else {
                "style": v["kind"], "material": trim_cell(v.get("colour", "black")),
                "floors": set(v["floors"]) if "floors" in v else None}
            take("shutters", dict(sorted(v.items())))
        if "lintels" in facts:
            v = facts["lintels"]["value"]
            P.update(self._lintel_plan(v) if v != "none" else {"lintel": False, "no_lintel": True})
            take("lintels", v)
        if "door_transom" in facts:
            P["transom"] = facts["door_transom"]["value"]
            take("door_transom", P["transom"])
        # FELLS-4 (DESIGN.md 15.7): plan values only, no random draw
        if "trim" in facts:
            c = trim_cell(facts["trim"]["value"]["colour"])
            P.update(sill_cell=c, trim_cell=c)
            if P.get("lintel"):
                P["lintel_cell"] = c
            take("trim", dict(facts["trim"]["value"]))
        if "shopfront" in facts:
            P["shopfront"] = dict(facts["shopfront"]["value"])
            take("shopfront", dict(sorted(P["shopfront"].items())))
        if "wall_layout" in facts:
            P["wall_layout"] = facts["wall_layout"]["value"]
            take("wall_layout", P["wall_layout"])
        if "group" in facts:                                      # applied in _building (the seed); recorded here
            take("group", dict(facts["group"]["value"]))
        info["observed"] = used

    def _credit_fact(self, f):
        """DEMO-28: count an applied fact under its source, licence and class (one writer of the credits)."""
        c = self.credits.setdefault((f["source"], f.get("licence") or "", f["licence_class"]),
                                    {"facts": 0, "attribution": set()})
        c["facts"] += 1
        at = f.get("attribution") or []
        c["attribution"].update([at] if isinstance(at, str) else at)

    def _scale_plan(self, fid, P, a, height):
        """GEN-1 (DESIGN_GEN1.md): the building's scale class and, for a non-domestic class, its storey profile and
        bay module. Plan values only, no random draw: the class ranges are entered at the drawn values' positions
        in the family ranges. Observed facts win: an observed floors count (also one the domestic storey bounds
        refused) and storey_m steer the profile, bay_m replaces the class module, wall_layout bays stay per wall."""
        facts = (self.obs or {}).get(fid) or {}
        info = P["info"]
        use = facts.get("use", {}).get("value", {}).get("main") if "use" in facts else None
        cls, why = scale_class(self.roof_area.get(fid, 0.0), P["fam"], use, a.get("usage", ""),
                               a.get("osm_building"), "houses" in facts)
        info["scale"] = {"value": cls, "source": "INFERRED: " + why}
        if cls == "domestic":
            return
        W, F = PROFILES[cls], P["F"]

        def pos(x, rng_):                               # position of a drawn value in its family range, 0..1
            return float(np.clip((x - rng_[0]) / (rng_[1] - rng_[0]), 0.0, 1.0)) if rng_[1] > rng_[0] else 0.5
        t_s = pos(P["fit_in"][1], F["storey"])
        k = W["k"][0] + (W["k"][1] - W["k"][0]) * pos(P["bay"], F["bay"])
        st = a.get("facade_storey_mm")
        if "storey_m" in facts:
            s_t, s_src = float(facts["storey_m"]["value"]), "observed storey_m"
        elif isinstance(st, (int, float)) and 2600 <= st <= 7500:
            s_t, s_src = float(st) / 1000.0, "release attribute facade_storey_mm"
        else:
            s_t, s_src = W["target"] * (0.9 + 0.2 * t_s), f"class {cls} target (ESTIMATE)"
        s_t = float(np.clip(s_t, *W["bounds"]))
        n_obs, n_src = None, None
        if "floors" in facts:
            n_obs, n_src = int(facts["floors"]["value"]), facts["floors"]["source"]
        else:
            try:
                n_obs = int(a["floors"]) if a.get("floors") is not None else None
                n_src = "release attribute floors"
            except (TypeError, ValueError):
                n_obs = None
        fit = fit_profile(height, cls, s_t, n_obs)
        bay_obs = float(facts["bay_m"]["value"]) if "bay_m" in facts else None
        P["scale"] = {"class": cls, "k": k, "bay_obs": bay_obs, "fit": (s_t, n_obs)}
        if fit is None:                                  # too low for the class profile: the old grid stands
            return
        prof, s, src = fit
        if src == "observed count":
            src = n_src
            if "floors" in facts and "floors" not in info.get("observed", {}):   # the class bounds accept the count
                f = facts["floors"]
                self._credit_fact(f)
                info["observed"]["floors"] = {"value": n_obs, "source": f["source"],
                                              "licence_class": f["licence_class"],
                                              "label": f.get("label", "OBSERVED")}
                if f.get("ids"):
                    info["observed"]["floors"]["ids"] = f["ids"]
        P.update(g=prof[0], s=s, n_up=len(prof) - 1, profile=prof)
        P["balcony"] = P["balcony"] and P["n_up"] >= 1
        if "balconies" in facts:                         # plan values that depend on the storey count
            P.update(self._balcony_plan(facts["balconies"]["value"], P["n_up"]))
        if "zones" in facts:
            P["zones"], info["zones"] = self._zones_plan(P, facts["zones"]["value"])
        info["floors"] = {"value": len(prof), "ground_m": round(prof[0], 2), "storey_m": round(s, 2),
                          "profile": [round(h, 2) for h in prof],
                          "source": f"{src}; storey profile of class {cls} (INFERRED weights), storey target "
                                    f"{s_t:.2f} m from {s_src}"}

    @staticmethod
    def _use_plan(P, v):
        """USE-1 (DESIGN.md 15.5): plan values of a use fact, no random draw. -> whether the shop draw stands.
        A retail unit means a shop floor; assembly or unspecified commercial leave the draw; anything else means no
        shop. When the main use is not residential: no guessed balconies, no home curtains and (for newer buildings
        that are not sheds) a glazed entrance door. Facts about what is seen are applied afterwards and win."""
        uses = {v["main"], *v.get("also", ())}
        as_drawn = False
        if "retail" in uses:
            P["shop"] = True
        elif uses.isdisjoint(SHOP_UNDECIDED_USES):
            P["shop"] = False
        else:
            as_drawn = True
        if v["main"] != "residential":
            P.update(balcony=False, nonres=True, glass=[HOMELY_GLASS.get(g, g) for g in P["glass"]])
            if P["fam"] != "masonry_old" and v["main"] not in ("industrial", "other"):
                P["door"] = "glass_alu"
        return as_drawn

    @staticmethod
    def _balcony_plan(v, n_up):
        """Plan values of a balconies fact (DEMO-19 keys; DEMO-20 floors/bays). No random draw."""
        out = {"balcony": v["kind"] != "none" and n_up >= 1}
        if v["kind"] != "none":
            out["balcony_kind"] = v["kind"]
            if "rail" in v:
                out["rail"] = v["rail"]
            if "every_bay" in v:
                out["bal_alt"] = not v["every_bay"]
            if "floors" in v:
                out["bal_floors"] = sorted(set(v["floors"]))
            if v.get("bays", "all") != "all":
                out["bal_bays"] = v["bays"]
            if v.get("run"):                                    # DEMO-29: one slab run along a punched storey
                out["bal_run"] = True
                if "every_bay" not in v:
                    out["bal_alt"] = False
            if v.get("shape", "rect") != "rect":
                out["bal_shape"] = v["shape"]
            if v.get("slab", "grey") != "grey":
                out["bal_slab"] = "solid_stone_light"
        return out

    def _zone_wall(self, P, v):
        """Observed zone wall -> palette name, without a random draw (rgb: nearest within the class; class only: the
        family's heaviest entry of that class, else the first non-observed-only entry of the class)."""
        mat = v.get("material")
        if v.get("rgb") is not None:
            return nearest_wall(v["rgb"], mat, self.style.get("pool", ()))
        table = self.style["walls"].get(P["fam"]) or P["F"]["walls"]
        opts = sorted((-w, k) for k, w in table.items() if FT.ALL_WALLS[k][0] == mat)
        if opts:
            return opts[0][1]
        names = sorted(k for k, t in FT.WALL_TYPES.items() if t[0] == mat and k not in FT.OBSERVED_ONLY) or \
            sorted(k for k, t in FT.WALL_TYPES.items() if t[0] == mat)
        return names[0]

    def _zones_plan(self, P, zv):
        """DEMO-20 (DESIGN.md 15.2): storey zones. lower: storeys k < floors; upper: storeys whose bottom is at or above
        z0 + g + (n_up - floors) * s (tower storeys above the eave included); lower wins where they overlap.
        -> ({name: {"ovr": plan overrides, "material": wall name or None, ...}}, report info)."""
        z0, g, s, n_up = P["z0"], P["g"], P["s"], P["n_up"]
        out, info = {}, {}
        nL = int(zv["lower"]["floors"]) if "lower" in zv else 0
        for name in ("lower", "upper"):
            if name not in zv:
                continue
            z = zv[name]
            ovr = {}
            if "windows" in z:
                ovr.update(ribbon=z["windows"] == "ribbon", band=z["windows"] == "band", nowin=z["windows"] == "none")
            if "win_frac" in z:
                ovr["win_frac"] = float(np.clip(z["win_frac"], 0.3, 0.9))
            if "frame" in z:
                ovr["frame"] = z["frame"] if z["frame"] not in ("light", "dark") else "white" \
                    if z["frame"] == "light" else "dark_grey"
            if "balconies" in z:
                ovr.update(self._balcony_plan(z["balconies"], n_up))
                if z["balconies"]["kind"] == "none":
                    ovr["bal_floors"] = None
            mat = self._zone_wall(P, z["wall"]) if "wall" in z else None
            if name == "lower":
                k0, k1 = 0, nL
                zlo, zhi = None, storey_z(P, nL)                 # None: below everything
            else:
                k0 = max(nL, n_up + 1 - int(z["floors"]))
                zlo, zhi = storey_z(P, k0) if k0 >= 1 else None, None
                k1 = None
            out[name] = {"ovr": ovr, "material": mat, "k0": k0, "k1": k1, "zlo": zlo, "zhi": zhi}
            info[name] = {"storeys_from": k0, "storeys_to": (k1 - 1) if k1 is not None else "top",
                          "wall": mat, **{k: v for k, v in sorted(ovr.items()) if k in ("frame", "win_frac")},
                          "windows": z.get("windows", "as building")}
        return out, info

    def _zone_plan(self, B, k):
        """The plan for storey k: the building plan overridden by its zone (cached per zone)."""
        zs = B["zones"]
        name = "lower" if "lower" in zs and k < zs["lower"]["k1"] else \
            "upper" if "upper" in zs and k >= zs["upper"]["k0"] else None
        if name is None:
            return B
        cache = B.setdefault("_zplans", {})
        if name not in cache:
            cache[name] = dict(B, **zs[name]["ovr"])
        return cache[name]

    def _wall_zones(self, B, segs):
        """Record field wall_zones [{v: [lo, hi], material}] for zones with their own wall (padded 1 m past the
        walls, so rounding never leaves a sliver outside)."""
        zs = B.get("zones") or {}
        lo_all = min((sg.v0 for sg in segs), default=B["z0"]) - 1.0
        hi_all = max((sg.v1 for sg in segs), default=B["eave"]) + 1.0
        out = []
        lower_top = None
        if "lower" in zs:
            lower_top = zs["lower"]["zhi"]
            if zs["lower"]["material"]:
                out.append({"v": [lo_all, lower_top], "material": zs["lower"]["material"]})
        if "upper" in zs and zs["upper"]["material"]:
            lo = zs["upper"]["zlo"] if zs["upper"]["zlo"] is not None else lo_all
            if lower_top is not None:
                lo = max(lo, lower_top)
            if hi_all > lo:
                out.append({"v": [lo, hi_all], "material": zs["upper"]["material"]})
        return out

    def _rec(self, seg, kind, mark):
        """Record the emitted extent of one element in its wall frame (tests check it against the walls, F3)."""
        X = self.out.since(mark)
        if not len(X):
            return
        u = (X[:, :2] - seg.o) @ seg.r
        w = (X[:, :2] - seg.o) @ seg.n
        self.elements.append((self._fid, kind, float(u.min()), float(u.max()), float(X[:, 2].min()),
                              float(X[:, 2].max()), float(w.min()), float(w.max()), seg.o.copy(), seg.r.copy(),
                              seg.n.copy()))

    # -- per building: LAYOUT (decisions, a JSON-able record) then BUILD (mesh from the record only) ----------------
    def _building(self, fid, C, layout=None):
        self._fid = fid
        segs = wall_segments(C)
        if layout is None:
            grp = (self.obs or {}).get(fid, {}).get("group")       # FELLS-4: one appearance for one property
            rng = _rng(grp["value"]["key"] if grp else self._seed(fid))
            base = float(C[:, :, 2].min()) if len(C) else 0.0
            B = self._plan(fid, segs, base, rng)
            layout = self._layout(fid, segs, B, rng)
            check_layout(layout)                         # DEMO-30: generated records pass the same schema
            info = B["info"]
            supplied = False
        else:
            check_layout(layout)
            src = layout.get("source", "supplied layout")
            info = {"rung": "layout record", "family": {"value": "from layout", "source": src},
                    "wall": layout["wall_material"], "use": {"value": "from layout", "source": src}}
            supplied = True
        self.layouts[fid] = layout
        if self.matlib is not None:                     # TEX-1: the library's evidence for this building
            self.out.begin(fid, layout, info)
        info.update(self._build(segs, layout, supplied))
        wm = wall_mat(layout["wall_material"])
        rc = self.roof_colour
        for mat, soup, rep in ((wm, self.rest_wall[fid], FT.ALL_WALLS[layout["wall_material"]][3]),
                               (MAT_ROOF, self.rest_roof[fid], (2.9, 2.9))):
            Cs = np.concatenate(soup) if soup else np.zeros((0, 3, 3))
            if not len(Cs):
                continue
            if mat == MAT_ROOF and rc is not None and rc.has(fid):   # CV-9: steep roofs of a building with a colour fact
                mat = rc.name(fid)
                rc.mark(fid, "steep", len(Cs))
            P = Cs.reshape(-1, 3)
            T = np.arange(len(P)).reshape(-1, 3)
            fn, _ = M.face_normals(P, T)
            self.out.soup(mat, P, T, np.repeat(fn, 3, axis=0), M.corner_uvs(P, T, rep).reshape(-1, 2))
        if self.matlib is not None:
            self.out.end()
        return info

    def _free(self, seg, pts_local):
        """F4: no building mass at the probe points (local u, v, w)."""
        W = np.array([seg.world(*p) for p in pts_local])
        return not self._mass_top(W).any()

    def _fits(self, seg, u0, u1, v0, v1):
        return seg.region.rect_inside(u0 - SIDE_MARGIN, u1 + SIDE_MARGIN, v0, v1 + TOP_MARGIN)

    def _layout(self, fid, segs, B, rng):
        rec = {"kind": LAYOUT_KIND, "feature_id": fid,
               "source": ("INVENTED (procedural, seeded by building id; " if self.seed is None else
                          "INVENTED (procedural, seeded by the building's stable source key; ") + STYLE_VERSION + ")",
               "wall_material": B["wall"],
               "floors": {"z0": B["z0"], "ground_m": B["g"], "storey_m": B["s"], "upper": B["n_up"]},
               "walls": []}
        if B.get("profile") is not None:                 # GEN-1: unequal storeys (a record of the plan, not read)
            rec["floors"]["profile"] = list(B["profile"])
        if B.get("scale"):
            sc = B["scale"]
            rec["scale"] = {"class": sc["class"], "k": sc["k"]}
            if sc["bay_obs"] is not None:
                rec["scale"]["bay_m"] = sc["bay_obs"]
        if self.order and B.get("scale"):                # GEN-4: the one order decision (O1); non-domestic only
            self._order_plan(fid, segs, B)
        if B["info"].get("observed"):                     # DEMO-12: which decisions were observed, from what
            rec["source"] += "; OBSERVED facts replace drawn values: " + ", ".join(sorted(B["info"]["observed"]))
            rec["observed"] = B["info"]["observed"]
        if B.get("zones"):                                # DEMO-20: storey zones with their own wall material
            wz = self._wall_zones(B, segs)
            if wz:
                rec["wall_zones"] = wz
        if B.get("oriel"):                                # DEMO-29: oriels on the main facade only: the street-
            st = [i for i, d in B["street"].items() if d is not None]     # facing wall nearest a road (then longest)
            B["oriel_wall"] = min(st, key=lambda i: (B["street"][i], -segs[i].length, i)) if st else B["front"]
        house_walls = self._house_walls(segs, B)
        if B.get("wall_layout"):                          # FELLS-4: an observed wall layout is not split into houses
            house_walls = {i for i in house_walls if self._wall_entry(B, segs[i]) is None}
        for i, seg in enumerate(segs):
            spans = None
            Bp = Bw = self._wall_plan(seg, B)              # FELLS-6: B itself unless this wall has its own eave
            if B.get("order") and i in B["order"]["roles"]:  # GEN-4: this wall's role in the composition
                Bw = dict(Bp, order_role=B["order"]["roles"][i])
            if i in house_walls:
                els, spans = self._layout_houses(fid, seg, i, Bw, rng)
            else:
                els = self._layout_wall(seg, i, Bw, rng)
                E = self._wall_entry(B, seg) if B.get("wall_layout") else None
                if E is not None and "wall" in E:          # FELLS-4: this wall's own observed wall (one span)
                    spans = [{"u": [seg.u0, seg.u1], "material": self._zone_wall(B, E["wall"])}]
            rec["walls"].append({"plane": {"n": [float(seg.n[0]), float(seg.n[1])], "d": seg.d},
                                 "u": [seg.u0, seg.u1], "elements": els})
            if spans:
                rec["walls"][-1]["spans"] = spans
            if Bp is not B:                                # FELLS-6: what this wall's storeys were fitted to
                rec["walls"][-1]["floors"] = dict(Bw["wall_grid"])
                B["info"]["wall_grids"] = B["info"].get("wall_grids", 0) + 1
        rec = _rounded(rec)
        for w, seg in zip(rec["walls"], segs):           # unit normal: keep it precise (metres are at 0.1 mm)
            w["plane"]["n"] = [round(float(seg.n[0]), 7), round(float(seg.n[1]), 7)]
        return rec

    # -- GEN-4 (DESIGN_GEN4.md): civic order vocabulary --------------------------------------------------------------
    def _order_plan(self, fid, segs, B):
        """GEN-4 (O1): the one order decision of a non-domestic building: the element set (observed `order` fact
        over the class prior), the order front (longest street-facing wall >= ORDER_MIN_FRONT_M with >= 3 bays), its
        composition chain (parallel walls joined along it), pavilions, ends, the axis and mirrored bay grids of
        paired chain walls (from their own GEN-1 grids; no bay estimation). No random draw. Writes B["order"] and
        info["order"]; leaves B untouched when nothing applies (the GEN-1 path)."""
        info = B["info"]
        cls = B["scale"]["class"]
        facts = (self.obs or {}).get(fid) or {}
        want = dict(ORDER_PRIOR.get(cls, {}))
        fv = facts["order"]["value"] if "order" in facts else None
        if fv is not None:
            want.update(fv)
        on = {k: v for k, v in want.items() if v not in (False, None, "none")}
        if not on:
            return
        cand = [i for i, sg in enumerate(segs) if sg.length >= ORDER_MIN_FRONT_M and
                (B["street"].get(i) is not None or B["front"] == i)]
        if not cand:
            info["order"] = {"value": None, "source": f"not applied: no street front of >= {ORDER_MIN_FRONT_M:.0f} m"}
            return
        iO = min(cand, key=lambda i: (-segs[i].length, B["street"].get(i) if B["street"].get(i) is not None
                                      else 1e9, i))
        O = segs[iO]
        nO, rO, dO = O.n, O.r, O.d

        def grid(j):
            sg = segs[j]
            E = self._wall_entry(B, sg) if B.get("wall_layout") and sg.length >= MIN_ENTRY_WALL_M else None
            return self._bay_grid(sg, self._wall_plan(sg, B), E), E
        (nb, _, cs, ws), E_O = grid(iO)
        if nb < 3:
            info["order"] = {"value": None, "source": f"not applied: the front holds {nb} bays (< 3)"}
            return
        near = {}
        for j, sg in enumerate(segs):
            if j == iO or float(sg.n @ nO) < ORDER_CHAIN_COS:
                continue
            p0, p1 = (np.asarray(sg.world(u, 0.0, 0.0)[:2]) for u in (sg.u0, sg.u1))
            off = 0.5 * float((p0 + p1) @ nO) - dO
            if abs(off) <= ORDER_CHAIN_D_M:
                near[j] = tuple(sorted((float(p0 @ rO), float(p1 @ rO)))) + (off,)
        chain, lo, hi = {iO: (O.u0, O.u1, 0.0)}, O.u0, O.u1
        grew = True
        while grew:
            grew = False
            for j, (ua, ub, off) in sorted(near.items()):
                if j not in chain and ua <= hi + ORDER_CHAIN_GAP_M and ub >= lo - ORDER_CHAIN_GAP_M:
                    chain[j], lo, hi, grew = (ua, ub, off), min(lo, ua), max(hi, ub), True
        axis = 0.5 * (O.u0 + O.u1)
        pav = sorted(j for j, (ua, ub, off) in chain.items()
                     if j != iO and off >= ORDER_PAVILION_M and segs[j].length >= MIN_WALL_M)
        pav_bays = {0, nb - 1} if not pav and nb >= 7 else set()
        order_bays = [i for i in range(nb) if i not in pav_bays]
        bays = {}
        if cls == "civic" or fv is not None:          # mirrored composition about the axis
            grids = {}
            for j in chain:
                if j == iO or segs[j].length < MIN_WALL_M:
                    continue
                g, Ej = grid(j)
                if Ej is None or not ("bays" in Ej or "at" in Ej):      # an observed wall layout stands
                    grids[j] = g
            cen = {j: 0.5 * (chain[j][0] + chain[j][1]) for j in grids}
            used = set()
            for j in sorted((j for j in grids if cen[j] > axis + 1e-6), key=lambda j: (cen[j], j)):
                m = 2.0 * axis - cen[j]
                ks = [k for k in grids if k not in used and cen[k] < axis - 1e-6 and
                      abs(cen[k] - m) <= 0.5 * min(segs[k].length, segs[j].length) and
                      abs(chain[k][2] - chain[j][2]) <= ORDER_PAIR_D_M]
                if not ks:
                    continue
                k = min(ks, key=lambda k: (abs(cen[k] - m), k))
                used |= {j, k}
                (nk, _, ck, wk), (nj, _, _, _) = grids[k], grids[j]
                n = min(nk, nj)
                if n == 0:
                    continue
                if nk != n:
                    bk = segs[k].length / n
                    ck, wk = [segs[k].u0 + (i + 0.5) * bk for i in range(n)], [bk] * n
                sk, sj = segs[k], segs[j]
                pr = []
                for c_, w_ in zip(ck, wk):
                    um = 2.0 * axis - float(np.asarray(sk.world(c_, 0.0, 0.0)[:2]) @ rO)
                    u = float((rO * um + nO * (dO + chain[j][2])) @ sj.r)
                    w = min(w_, 2.0 * (c_ - sk.u0), 2.0 * (sk.u1 - c_), 2.0 * (u - sj.u0), 2.0 * (sj.u1 - u))
                    if w >= MIN_BAY_M - 1e-9:
                        pr.append((c_, u, w))
                if pr:
                    bays[k] = (len(pr), float(np.mean([p[2] for p in pr])), [p[0] for p in pr], [p[2] for p in pr])
                    pr.sort(key=lambda p: p[1])
                    bays[j] = (len(pr), float(np.mean([p[2] for p in pr])), [p[1] for p in pr], [p[2] for p in pr])
        ends = ()
        if on.get("consoles"):
            ends = ((min(chain, key=lambda j: (chain[j][0], j)), "left"),
                    (max(chain, key=lambda j: (chain[j][1], -j)), "right"))
        roles = {}
        sur = None
        if on.get("surrounds") == "aedicule":
            sur = {"material": B.get("trim_cell", "solid_" + B["F"]["trim"]), "w": 0.16, "out": 0.07, "head": 0.28}
        for j in sorted(chain):
            r = {"kind": "front" if j == iO else "pavilion" if j in pav else "chain"}
            if j in bays:
                r["bays"] = bays[j]
            if j in pav and sur:
                r["surround"] = sur
            r["consoles"] = tuple(side for jj, side in ends if jj == j)
            roles[j] = r
        p = on.get("portal")
        npt = None
        if p:
            npt = p["bays"] if isinstance(p, dict) and "bays" in p else \
                min((n for n in range(1, nb + 1) if n % 2 == nb % 2), key=lambda n: (abs(n - 0.5 * nb), -n))
            if nb >= 5:
                npt = min(npt, nb - 2)
            npt = min(npt, len(order_bays))
        c = on.get("columns")
        roles[iO].update(portal=npt, portal_kind=p.get("kind", "round") if isinstance(p, dict) else "round",
                         columns=bool(c), diameter=c.get("diameter_m") if isinstance(c, dict) else None,
                         depth=c.get("depth_m") if isinstance(c, dict) else None,
                         balconettes=bool(on.get("balconettes")), order_bays=order_bays, pav_bays=pav_bays,
                         surround=sur if pav_bays else None)
        B["order"] = {"roles": roles, "front": iO, "axis": axis}
        src = f"INFERRED: {cls} class prior (DESIGN_GEN4.md 2.2)"
        if fv is not None:
            f = facts["order"]
            self._credit_fact(f)
            info.setdefault("observed", {})["order"] = {"value": dict(sorted(fv.items())), "source": f["source"],
                                                        "licence_class": f["licence_class"],
                                                        "label": f.get("label", "OBSERVED")}
            if f.get("ids"):
                info["observed"]["order"]["ids"] = f["ids"]
            src = f"OBSERVED: {f['source']}" + (f"; unobserved elements from the {cls} class prior"
                                                 if ORDER_PRIOR.get(cls) else "")
        info["order"] = {"value": dict(sorted((k, v if not isinstance(v, dict) else dict(sorted(v.items())))
                                              for k, v in on.items())),
                         "front_m": round(O.length, 2), "chain_walls": len(chain), "pavilion_walls": len(pav),
                         "mirrored_walls": len(bays), "source": src}

    def _order_geom(self, seg, B, ro, floors, centres, widths):
        """GEN-4: heights of the order on the front wall: the storey-1 sill band, the entablature under the building
        cornice, the column height (columns only when storey 1 >= ORDER_STOREY_MIN and 2.5 m <= height <=
        ORDER_COL_MAX_H) and the tall order window (v0, top, arch kind). -> dict or None (no storey 1)."""
        if B["n_up"] < 1 or len(floors) < 2:
            return None
        _, z1lo, z1hi = floors[1]
        if z1hi - z1lo < 3.0:
            return None
        zk = storey_z(B, 1)
        band = (zk - ORDER_BAND[0], zk + ORDER_BAND[1])
        ob = ro["order_bays"]
        sa, sb = centres[ob[0]] - 0.5 * widths[ob[0]], centres[ob[-1]] + 0.5 * widths[ob[-1]]
        tops = [max(t for _, t in iv) for iv in (seg.region.vline(u) for u in np.linspace(sa + 0.05, sb - 0.05, 9))
                if iv]
        if not tops:
            return None
        top = min(tops)
        ck = B.get("cornice_kind")
        ent_v1 = top - (TOP_MARGIN if ck == "none" else 0.42 if ck == "bracketed" else
                        (0.4 if B["cornice"] >= 0.2 else 0.22))
        E = float(np.clip(ORDER_ENT[0] * (ent_v1 - band[1]), ORDER_ENT[1], ORDER_ENT[2]))
        ent_v0 = ent_v1 - E
        cols = ro.get("columns") and z1hi - z1lo >= ORDER_STOREY_MIN and 2.5 <= ent_v0 - band[1] <= ORDER_COL_MAX_H
        A = B.get("arches")
        win_top = min(z1hi - 0.65, ent_v0 - ORDER_WIN_GAP) if cols else z1hi - 0.65
        win = {"v0": band[1] + 0.1, "v1": win_top, "arch": A["kind"] if A else "round"}
        return {"band": band, "ent": (ent_v0, ent_v1), "cols": bool(cols),
                "win": win if win_top - win["v0"] >= 1.5 else None}

    def _order_bay_plan(self, B, ro, og, i, kind):
        """GEN-4: the plan of one storey-1 bay of a composition wall: a tall arched order window on the front's order
        bays, an aedicule surround on pavilion bays and pavilion walls. -> (plan, kind)."""
        if ro["kind"] == "front" and og is not None and og["win"] is not None and i in ro["order_bays"]:
            return dict(B, order_win=og["win"]), "window"
        sur = ro.get("surround") if (ro["kind"] == "pavilion" or i in ro.get("pav_bays", ())) else None
        if sur is not None and kind == "window":
            return dict(B, surround=sur), kind
        return B, kind

    def _layout_portal(self, seg, B, ro, centres, widths, floors):
        """GEN-4: one arch over the N central bays of the front's ground storey (DESIGN_GEN4.md 2.4): springs >=
        PORTAL_SPRING_M above the floor, ring top under the storey-1 band, N reduced by 2 while the rise is below
        PORTAL_MIN_RATIO x span. Region (F3 with the ring), F4 probes, ground and lane (ring, keystone) checks.
        -> (record, set of bays) or None (counted)."""
        sk = self.report["skipped"]
        _, zlo, zhi = floors[0]
        if zhi - zlo < PORTAL_MIN_G:
            sk["order_portal_low"] += 1
            return None
        top_lim = storey_z(B, 1) - ORDER_BAND[0] - 0.1 if B["n_up"] >= 1 else seg.v1 - TOP_MARGIN - 0.45
        nb, N = len(centres), ro["portal"]
        got = None
        while N >= 1:
            if (nb - N) % 2:
                N -= 1
                continue
            i0 = (nb - N) // 2
            A_, C_ = centres[i0] - 0.5 * widths[i0], centres[i0 + N - 1] + 0.5 * widths[i0 + N - 1]
            h = float(np.clip(0.06 * (C_ - A_), 0.35, 0.7))
            a, c = A_ + h + 0.15, C_ - h - 0.15
            S = c - a
            v1 = top_lim - h - 0.06
            rise = min(0.5 * S, v1 - (zlo + PORTAL_SPRING_M))
            if ro.get("portal_kind") == "segmental":
                rise = min(rise, 0.3 * S)
            if S >= 2.0 and rise >= PORTAL_MIN_RATIO * S:
                got = (i0, N, a, c, h, v1, rise)
                break
            N -= 2
        if got is None:
            sk["order_portal_span"] += 1
            return None
        i0, N, a, c, h, v1, rise = got
        v0, uc, S = zlo, 0.5 * (a + c), c - a
        if not self._fits(seg, a - h, c + h, v0, v1 + h + 0.06):
            sk["order_portal_fit"] += 1
            return None
        if not self._free(seg, [(u, v0 + 1.2, MASS_PROBE_M) for u in (a + 0.1, uc, c - 0.1)] +
                          [(uc, v1, MASS_PROBE_M)]):
            sk["order_portal_blind"] += 1
            return None
        gz = self._ground_at([seg.world(u, 0, GROUND_PROBE_M)[:2] for u in (a + 0.3, uc, c - 0.3)], v0)
        if np.any(np.isfinite(gz) & (gz > v0 + 0.25)):
            sk["order_portal_below_ground"] += 1
            return None
        _, cy, R, vs, _ = _arch_geom(a, c, v1, rise)
        ang = math.pi - 2.0 * math.atan2(vs - cy, 0.5 * S)
        n = max(9, int(round((R + 0.5 * h) * ang / PORTAL_VOUSSOIR_M)))
        n = min(n + 1 - n % 2, 61)
        m = max(1, int(round(S / PORTAL_MULLION_M)))
        trans = [x for x in sorted({round(v0 + PORTAL_SPRING_M, 4), round(vs, 4)}) if v0 + 0.3 < x < v1 - 0.3]
        if len(trans) == 2 and trans[1] - trans[0] < 0.3:
            trans = trans[:1]
        e = {"type": "portal", "u": [a, c], "v": [v0, v1], "depth": PORTAL_DEPTH,
             "arch": {"rise": rise, "trim": None,
                      "key": {"material": B.get("trim_cell", "solid_" + B["F"]["trim"]),
                              "w": float(np.clip(0.04 * S, 0.35, 0.7)), "h": h + 0.12, "out": 0.12}},
             "ring": {"material": VOUSSOIR_CELL, "h": h, "out": 0.06, "n": n},
             "glass": "bare_" + next((g for g in B["glass"] if g in BAND_GLASS), "sky2"),
             "frame": {"material": trim_cell(B["frame"]), "width": 0.09, "mullions": [a + S * j / m for j in range(1, m)],
                       "transoms": trans}}
        e = _rounded(e)
        X, _ = self._geometry(seg, e)                 # the proud ring and keystone (the reveal needs a wall type)
        if self.guard.hits(X):
            sk["order_portal_lane"] += 1
            return None
        return e, set(range(i0, i0 + N))

    def _layout_columns(self, seg, B, ro, og, centres, widths, row):
        """GEN-4: free-standing columns at the bay lines of the front's order bays, the stylobate band under them and
        the three entablature bands over them. All or nothing (O5): every record must pass the region test, F4 and
        _admit (headroom, occupancy, lane); then the columns are registered as occupying bodies.
        -> (records, (span u0, u1) of the stylobate) or ([], None) (counted)."""
        sk = self.report["skipped"]
        ob = sorted(ro["order_bays"])
        lines = [centres[ob[0]] - 0.5 * widths[ob[0]]]
        lines += [0.5 * (centres[i] + 0.5 * widths[i] + centres[j] - 0.5 * widths[j]) for i, j in zip(ob, ob[1:])]
        lines.append(centres[ob[-1]] + 0.5 * widths[ob[-1]])
        b0, b1 = og["band"]
        ent_v0, ent_v1 = og["ent"]
        H = ent_v0 - b1
        spans = []                                    # every storey-1 window with its archivolt / surround
        for e in row:
            ext = ARCH_TRIM_H + 0.02 if e.get("arch") else 0.1
            if e.get("surround"):
                ext = max(ext, 0.08 + e["surround"]["w"] + 0.07)
            spans.append((e["u"][0] - ext, e["u"][1] + ext))

        def room(u):
            if any(x0 < u < x1 for x0, x1 in spans):
                return 0.0
            return min([abs(u - x) for sp in spans for x in sp] or [1e9])
        D = ro.get("diameter") or float(np.clip(H / ORDER_COL_HD, *ORDER_COL_D))
        clear = min([room(u) for u in lines[1:-1]] or [1e9])
        D = min(D, (clear - 0.05) / 0.65)
        # fix round (DESIGN_GEN4.md 5): an end column fits between the wall end (or the window beyond it) and the
        # first order window; all columns take the smaller diameter when that keeps both ends (>= 0.8 D), else
        # both ends go and the order stays mirrored
        lim_l = max([seg.u0 + SIDE_MARGIN] + [x1 + 0.05 for x0, x1 in spans if x1 <= lines[0] + 1e-6])
        lim_r = min([seg.u1 - SIDE_MARGIN] + [x0 - 0.05 for x0, x1 in spans if x0 >= lines[-1] - 1e-6])
        in_l = min([x0 - 0.05 for x0, x1 in spans if x0 >= lines[0] - 1e-6] or [lines[0] + D])
        in_r = max([x1 + 0.05 for x0, x1 in spans if x1 <= lines[-1] + 1e-6] or [lines[-1] - D])
        d_end = min(in_l - lim_l, lim_r - in_r) / 1.3
        if d_end >= 0.8 * D:
            D = min(D, d_end)
            lines[0] = min(max(lines[0], lim_l + 0.65 * D), in_l - 0.65 * D)
            lines[-1] = max(min(lines[-1], lim_r - 0.65 * D), in_r + 0.65 * D)
        else:
            lines = lines[1:-1]
        if D < 0.25 or len(lines) < 2:
            sk["order_columns_narrow"] += 1
            return [], None
        gap = ro.get("depth") or ORDER_GAP_D * D
        front = gap + D
        cell = B.get("trim_cell", "solid_" + B["F"]["trim"])
        cols = [{"type": "column", "u": [u - 0.5 * D, u + 0.5 * D], "v": [b1, ent_v0], "depth": front,
                 "material": cell, "gap": gap, "base": float(np.clip(0.06 * H, 0.25, 0.6)),
                 "cap": float(np.clip(0.07 * H, 0.3, 0.7))} for u in lines]
        sa, sb = lines[0] - 0.65 * D - 0.1, lines[-1] + 0.65 * D + 0.1
        E = ent_v1 - ent_v0

        def band(role, v0, v1, depth):
            return {"type": "band", "role": role, "u": [sa, sb], "v": [v0, v1], "depth": depth, "material": cell,
                    "faces": "ftblr"}
        bands = [band("stylobate", b0, b1, front + 0.05),
                 band("entablature", ent_v0, ent_v0 + 0.35 * E, front + 0.02),
                 band("entablature", ent_v0 + 0.35 * E, ent_v0 + 0.75 * E, front),
                 band("entablature", ent_v0 + 0.75 * E, ent_v1, front + 0.12)]
        reg = seg.region
        if not (reg.rect_inside(sa, sb, b0, b1) and reg.rect_inside(sa, sb, ent_v0, ent_v1) and
                all(reg.rect_inside(u - 0.65 * D - 0.02, u + 0.65 * D + 0.02, b1, ent_v0) for u in lines)):
            sk["order_columns_fit"] += 1
            return [], None
        probes = [(u, b1 + 0.5 * H, front + 0.3) for u in lines] + \
            [(u, v, front + 0.25) for u in (sa + 0.05, 0.5 * (sa + sb), sb - 0.05) for v in (b0 + 0.02, ent_v1 - 0.02)]
        if not self._free(seg, probes):
            sk["order_columns_blind"] += 1
            return [], None
        for e in cols + bands:
            if self._admit(seg, e, B["z0"], register=False)[1] is not None:
                sk["order_columns_admit"] += 1
                return [], None
        out = [self._admit(seg, e, B["z0"])[0] for e in cols] + [self._admit(seg, e, B["z0"])[0] for e in bands]
        if any(e is None for e in out):               # cannot happen (same decision as above); fail closed
            raise ValueError("GEN-4: column order admitted inconsistently")
        return out, (sa, sb)

    def _layout_balconettes(self, seg, B, wins, supports):
        """GEN-4: an iron balconette at each order window, standing on an admitted sill band or stylobate piece that
        covers it and is deep enough (O5); region test and _admit. -> records."""
        sk = self.report["skipped"]
        top_h, dep, sp = BALCONETTE
        sup = [(e["u"][0], e["u"][1], e["v"][1], e["depth"]) for e in supports
               if e["type"] == "band" and e.get("role") in ("course", "stylobate")]
        out = []
        for w in wins:
            a, c = w["u"][0] - 0.1, w["u"][1] + 0.1
            vb = w["v"][0] - 0.1
            s = [x for x in sup if x[0] <= a + 1e-3 and x[1] >= c - 1e-3 and x[3] >= dep + 0.02 and
                 abs(x[2] - vb) < 0.02]
            if not s or not seg.region.rect_inside(a, c, vb, vb + top_h):
                sk["balconette_unsupported"] += 1
                continue
            e, why = self._admit(seg, {"type": "balconette", "u": [a, c], "v": [s[0][2], s[0][2] + top_h],
                                       "depth": dep, "material": IRON_CELL, "spacing": sp}, B["z0"])
            if e is None:
                sk["balconette_" + why] += 1
            else:
                out.append(e)
        return out

    def _layout_consoles(self, seg, B, ro, els):
        """GEN-4: a stone console under the building cornice at the outer end of a composition end wall, only under an
        admitted cornice piece reaching that end (O5). -> records."""
        out = []
        for side in ro.get("consoles", ()):
            u_end = seg.u1 if side == "right" else seg.u0
            cs = [e for e in els if (e["type"] == "band" and e.get("role") == "cornice" or e["type"] == "cornice")
                  and e["u"][0] <= u_end + 0.3 and e["u"][1] >= u_end - 0.3 and e["depth"] >= 0.17]
            if not cs:
                self.report["skipped"]["console_no_cornice"] += 1
                continue
            cb, dp = cs[0]["v"][0], min(cs[0]["depth"] - 0.02, 0.6)
            a, c = (u_end - 0.35, u_end - 0.05) if side == "right" else (u_end + 0.05, u_end + 0.35)
            if not seg.region.rect_inside(a, c, cb - 0.75, cb):
                self.report["skipped"]["console_fit"] += 1
                continue
            e, why = self._admit(seg, {"type": "console", "u": [a, c], "v": [cb - 0.75, cb], "depth": dp,
                                       "material": B.get("trim_cell", "solid_" + B["F"]["trim"])}, B["z0"])
            if e is None:
                self.report["skipped"]["console_" + why] += 1
            else:
                out.append(e)
        return out

    def _wall_plan(self, seg, B):
        """FELLS-6 (DESIGN.md 15.8): the plan a wall's storeys are laid out with. One storey grid per building was
        fitted to the building eave (the length-weighted median wall top). With shaped roofs (lidar shells, stepped
        masses, gables) walls have their own eaves: a low rear wing pulled the grid of the main front down (a tall
        ground storey, rows lost), a tall front stretched the grid of a low wing. Rule, one owner: a wall keeps the
        building grid when its own eave (eave_of the wall) equals the building eave (within EAVE_SAME_M) or when the
        building grid has fitted upper storeys and leaves whole storeys under it (grid_fits: floors stay aligned
        around the building); otherwise
        the wall's storeys are fitted to its own eave with the building's own fit inputs (drawn ground storey,
        storey target, release or observed storey count, lower-ground rule). Everything else in the plan (family,
        materials, draws) stays the building's. Released LoD1 boxes have one eave: B itself, unchanged output.
        -> B, or a copy with this wall's g, s, n_up and a `wall_grid` record."""
        e = eave_of([seg])
        if B.get("scale"):                                  # GEN-1: the class profile, refitted to this wall
            return self._wall_plan_scale(seg, B, e)
        if e is None or abs(e - B["eave"]) <= EAVE_SAME_M or \
                B["n_up"] >= 1 and grid_fits(e, B["z0"], B["g"], B["s"]):   # a fallback grid (one tall storey,
            return B                                                        # nominal s) is not extended
        g0, s_t, n = B["fit_in"]
        g, s, n_up, src = fit_floors(e - B["z0"], g0, s_t, n, self.style.get("lower_ground", False))
        Bw = dict(B, g=g, s=s, n_up=n_up, balcony=B["balcony"] and n_up >= 1,
                  wall_grid={"eave": e, "ground_m": g, "storey_m": s, "upper": n_up, "source": src})
        Bw.pop("_zplans", None)                             # zone plans are cached per plan: not the building's
        return Bw

    def _wall_plan_scale(self, seg, B, e):
        """GEN-1: _wall_plan for a non-domestic class: keep the building's storeys when this wall's eave is the
        building eave or whole storeys of the building profile fit under it (profile_fits); else refit the class
        profile to this wall's eave with the building's inputs (the old fit when the wall is too low for it)."""
        has_prof = B.get("profile") is not None
        if e is None or abs(e - B["eave"]) <= EAVE_SAME_M or B["n_up"] >= 1 and (
                profile_fits(e, B) if has_prof else grid_fits(e, B["z0"], B["g"], B["s"])):
            return B
        s_t, n = B["scale"]["fit"]
        fit = fit_profile(e - B["z0"], B["scale"]["class"], s_t, n)
        if fit is not None:
            prof, s, src = fit
            g, n_up = prof[0], len(prof) - 1
            grid = {"eave": e, "ground_m": g, "storey_m": s, "upper": n_up, "source": src, "profile": list(prof)}
        else:
            g0, s_t0, n0 = B["fit_in"]
            g, s, n_up, src = fit_floors(e - B["z0"], g0, s_t0, n0, self.style.get("lower_ground", False))
            prof = None
            grid = {"eave": e, "ground_m": g, "storey_m": s, "upper": n_up, "source": src}
        Bw = dict(B, g=g, s=s, n_up=n_up, profile=prof, balcony=B["balcony"] and n_up >= 1, wall_grid=grid)
        Bw.pop("_zplans", None)
        return Bw

    def _bay_grid(self, seg, B, E):
        """-> (nb, b, centres, widths) of a wall: the one bay decision (DESIGN_GEN1.md I3). Old path unchanged; a
        non-domestic class (GEN-1) takes the bay module k x the wall plan's storey (or the observed bay_m), an odd
        count on walls of three or more modules, equal bays (mirrored about the wall centre). wall_layout wins."""
        L = seg.length
        ro = B.get("order_role")
        if ro is not None and ro.get("bays") is not None:     # GEN-4: a mirrored pair's bays (from GEN-1 grids)
            return ro["bays"]
        sc = B.get("scale")
        if sc:
            target = sc["bay_obs"] or sc["k"] * (B["s"] if B["n_up"] >= 1 else B["g"])
            nb = odd_bays(L, max(target, MIN_BAY_M))
        else:
            nb = max(1, int(round(L / B["bay"])))
        b = L / nb
        if b < MIN_BAY_M:
            nb = max(1, int(L // MIN_BAY_M))
            b = L / nb
        if E is not None and "bays" in E:
            nb = E["bays"] if "at" in E or E["bays"] == 0 else max(1, min(E["bays"], int(L // MIN_BAY_M)))
            b = L / max(nb, 1)
        centres = [seg.u0 + f * L for f in E["at"]] if E is not None and "at" in E else \
            [seg.u0 + (i + 0.5) * b for i in range(nb)]
        widths = [b] * nb if E is None or "at" not in E else _bay_widths(centres, seg.u0, seg.u1, B["bay"])
        return nb, b, centres, widths

    def _layout_wall(self, seg, si, B, rng):
        F = B["F"]
        els, holes = [], []
        L = seg.length
        street = B["street"].get(si)
        is_front = street is not None or B["front"] == si
        z0, g, s = B["z0"], B["g"], B["s"]
        sk = self.report["skipped"]
        self._occ, self._ori = [], []                  # DEMO-30: this wall's admitted bodies and oriel spans
        E = self._wall_entry(B, seg) if L >= MIN_ENTRY_WALL_M else None    # FELLS-4 observed layout of this wall
        ro = B.get("order_role")                       # GEN-4 role in the composition (None: the GEN-1 path)
        order_wins, relief, stylo, row1 = [], [], None, []
        if L >= MIN_WALL_M or E is not None:
            nb, b, centres, widths = self._bay_grid(seg, B, E)
            floors = storey_rows(B, seg.v1)                 # GEN-1: the one storey loop (old grid without profile)
            shop = B["shop"] and street is not None and L >= 3.0
            ground = E.get("ground") if E is not None else None     # FELLS-4: observed ground storey items
            if ground is not None:
                shop = any(x["kind"] in ("shop", "shop_door") for x in ground)
            elif nb == 0:                                  # FELLS-4 bays 0 and no ground items: a blind wall
                shop = False
            door_bays, shop_door, shop_holes = set(), None, []
            if ground is not None:
                pass                                       # no draw: the observed items stand
            elif shop:
                shop_door = int(rng.integers(nb))
                if L > 9.0:
                    door_bays.add(0 if shop_door != 0 else nb - 1)
            elif is_front:
                nd = max(1, int(round(L / 14.0)))
                door_bays = {min(nb - 1, int((j + 0.5) * nb / nd)) for j in range(nd)} if not B.get("scale") \
                    else sym_doors(nb, nd)                 # GEN-1: doors mirrored about the wall centre
            portal_bays, og = set(), None
            if ro is not None and ro["kind"] == "front":   # GEN-4: the order front's heights, then its portal
                og = self._order_geom(seg, B, ro, floors, centres, widths)
                made = self._layout_portal(seg, B, ro, centres, widths, floors) if ro.get("portal") else None
                if made is not None:
                    els.append(made[0])
                    holes.append(_opening(made[0]))
                    portal_bays = made[1]
                    door_bays = set()                      # the portal is the entrance
                    if shop_door in portal_bays:
                        shop_door = None
            zones = B.get("zones")                         # DEMO-20 storey zones (None: the DEMO-19 path)
            bal_any = B["balcony"] or bool(zones and any(z["ovr"].get("balcony") for z in zones.values()))
            bal_rows = bal_any and (street is not None or rng.random() < 0.4)
            doors = sorted(door_bays) if not shop else sorted(door_bays | ({shop_door} if shop_door is not None
                                                                           else set()))
            if B.get("oriel") and si == B.get("oriel_wall"):  # DEMO-29 oriels on the main facade (first: every
                els.extend(self._layout_oriels(seg, nb, b, floors, B))   # later placement on this wall sees them)
            for k, zlo, zhi in floors:
                Bk = self._zone_plan(B, k) if zones else B
                if k == 0 and Bk.get("ground_band"):       # DEMO-29 continuous glazing of the ground storey
                    made = self._layout_band(seg, 0, nb, b, zlo, zhi, Bk, False)
                    els.extend(made)
                    holes.extend(_opening(e) for e in made if e["type"] in OPENINGS)
                    continue
                if k >= 1 and Bk.get("band"):              # DEMO-20 continuous glazing for this storey
                    made = self._layout_band(seg, k, nb, b, zlo, zhi, Bk, bal_rows, doors)
                    els.extend(made)
                    holes.extend(_opening(e) for e in made if e["type"] in OPENINGS)
                    continue
                bal_ok = bal_rows and zlo - z0 >= CLEAR_ABOVE_GROUND_M + 0.2 and Bk["balcony"]
                if k >= 1 and bal_ok and Bk.get("bal_run"):  # DEMO-29: a slab run along this punched storey
                    els.extend(self._layout_balcony_runs(seg, k, nb, b, zlo, Bk, doors))
                    bal_ok = False
                if k == 0 and ground is not None:          # FELLS-4: the observed ground storey items
                    for x in ground:
                        made = self._layout_ground_item(seg, x, zlo, zhi, Bk, rng, len(floors) - 1)
                        if made:
                            els.extend(made)
                            holes.extend(_opening(e) for e in made if e["type"] in OPENINGS)
                            shop_holes.extend(_opening(e) for e in made if e["type"] in ("shop", "shop_door"))
                        else:
                            sk[x["kind"]] += 1
                    continue
                Bh = self._hood_plan(Bk, E, k)             # FELLS-4 window hoods on this wall and storey
                for i in range(nb):
                    uc, bi = centres[i], widths[i]
                    if k == 0 and i in portal_bays:            # GEN-4: under the portal arch
                        continue
                    if k >= 1 and self._behind_oriel(k, uc - 0.5 * bi + 0.3, uc + 0.5 * bi - 0.3):
                        continue
                    if k == 0:
                        kind = "door" if i in door_bays else ("shop_door" if i == shop_door else "shop") if shop \
                            else "window"
                    else:
                        kind = "window"
                        if bal_ok and (not Bk["bal_alt"] or i % 2 == 0 or Bk.get("bal_bays") in ("middle", "door")) \
                                and self._bal_here(Bk, k, i, nb, doors):
                            kind = "balcony"
                    if kind == "window" and Bk.get("nowin"):
                        continue
                    Bi = Bh
                    if ro is not None and k == 1:              # GEN-4: order window or aedicule surround
                        Bi, kind = self._order_bay_plan(Bh, ro, og, i, kind)
                    made = self._layout_element(seg, kind, k, uc, bi, zlo, zhi, Bi, rng, len(floors) - 1)
                    if made:
                        els.extend(made)
                        holes.extend(_opening(e) for e in made if e["type"] in OPENINGS)
                        if Bi is not Bh and Bi.get("order_win") and made[0]["type"] == "window":
                            order_wins.append(made[0])
                        if ro is not None and k == 1:
                            row1.extend(e for e in made if e["type"] == "window")
                    else:
                        sk[kind] += 1
            if og is not None and og["cols"] and order_wins:   # GEN-4: columns, stylobate, entablature (O5)
                relief, stylo = self._layout_columns(seg, B, ro, og, centres, widths, row1)
            if shop:                                       # FELLS-4: over the observed shop openings only
                els.extend(self._layout_shop_trims(seg, B, holes if ground is None else shop_holes))
            if B.get("shutters"):                          # FAC-FP: after every opening of the wall is known
                els.extend(self._layout_shutters(seg, els, holes, B, seg.u0, seg.u1))
        if ro is None:
            els.extend(self._layout_bands(seg, B, holes))
            return els
        bands = self._layout_bands(seg, dict(B, order_band={"skip": stylo}), holes)    # GEN-4: storey-1 sill band
        els.extend(bands)
        els.extend(relief)
        els.extend(self._layout_balconettes(seg, B, order_wins, bands + relief) if ro.get("balconettes") else [])
        els.extend(self._layout_consoles(seg, B, ro, bands))
        return els

    @staticmethod
    def _wall_entry(B, seg):
        """FELLS-4: the wall_layout entry whose facing matches this wall's outward normal within its tol (nearest
        first), or None."""
        W = B.get("wall_layout")
        if not W:
            return None
        f = facing_of(seg.n)
        best = None
        for j, E in enumerate(W):
            d = abs((f - float(E["facing"]) + 180.0) % 360.0 - 180.0)
            if "len" in E and not E["len"][0] <= seg.length <= E["len"][1]:
                continue
            if d <= float(E.get("tol", 30.0)) and (best is None or (d, j) < best[0]):
                best = ((d, j), E)
        return None if best is None else best[1]

    @staticmethod
    def _hood_plan(B, E, k):
        """FELLS-4: the plan for windows of storey k on a wall with an observed hoods entry (else B itself)."""
        h = (E or {}).get("hoods")
        if h is None or k not in h["floors"]:
            return B
        return dict(B, hood=h["kind"])

    @staticmethod
    def _shopfront_fields(sf, kind, a, c, v0, z0):
        """FELLS-4: record fields of a shop window or shop door in an observed painted shopfront: a modelled frame in
        the paint (mullions evenly over a window, a transom bar), plain glass in the door, a kick panel from the
        glass down to the ground (a shallow trim, 3 cm)."""
        cell = trim_cell(sf["colour"])
        n = int(sf.get("mullions", 0)) if kind == "shop" else 0
        ms = [a + (c - a) * (j + 1) / (n + 1) for j in range(n)] if c - a > 0.6 * (n + 1) else []
        fr = {"style": "modelled", "material": cell, "width": 0.09, "depth": 0.07, "sides": True,
              "mullion": False, "transom": 0.8 if sf.get("transom") else None}
        if ms:
            fr["mullions"] = ms
        out = {"frame": fr}
        if kind == "shop_door":
            out["material"] = "bare_dark"
        if v0 - z0 > 0.1:
            out["kick"] = {"material": KICK_CELLS[sf.get("kick", "stone_dark")], "h": round(v0 - z0 - 0.02, 4),
                           "over": 0.0, "out": 0.03}
        return out

    def _layout_ground_item(self, seg, x, zlo, zhi, B, rng, top_k):
        """FELLS-4: one observed ground-storey item {kind, at, w?} at u0 + at * L with its own width; every placement
        check of the generated kind applies (_layout_element)."""
        uc = seg.u0 + x["at"] * seg.length
        kind = x["kind"]
        if "w" not in x:
            return self._layout_element(seg, kind, 0, uc, min(seg.length, 2.4), zlo, zhi, B, rng, top_k)
        w = float(x["w"])
        b = w + (0.36 if kind in ("shop", "shop_door") else 0.6)
        Bx = dict(B, win_frac=1.0) if kind == "window" else B
        if kind == "door":
            Bx = dict(B, door_w=w)
        if kind == "shop_door":
            Bx = dict(B, shop_door_w=w)
        return self._layout_element(seg, kind, 0, uc, b, zlo, zhi, Bx, rng, top_k)

    @staticmethod
    def _arch_here(B, k, kind, top_k):
        """DEMO-29: the arches fact for an opening of this kind on storey k, or None."""
        A = B.get("arches")
        if A is None or kind not in ("window", "balcony", "door"):
            return None
        if A["openings"] == "windows" and kind == "door" or A["openings"] == "doors" and kind != "door":
            return None
        if A["floors"] is not None and k not in A["floors"] and not (A["top"] and k == top_k):
            return None
        if A["floors"] is None and A["top"] and k != top_k:
            return None
        return A

    @staticmethod
    def _arch_rec(A, a, c, v0, v1, trim):
        """Record field of an arched opening: rise from the kind, capped by the opening height; None when the spring
        would fall below the lower 55 % of the opening."""
        w = c - a
        rise = min(0.5 * w if A["kind"] == "round" else SEGMENTAL_RISE * w, ARCH_MAX_RISE * (v1 - v0))
        if rise < 0.05:
            return None
        t = None
        if A["trim"] and trim:
            t = {"material": trim, "h": ARCH_TRIM_H, "out": ARCH_TRIM_OUT}
        return {"rise": rise, "trim": t}

    def _layout_element(self, seg, kind, k, uc, b, zlo, zhi, B, rng, top_k=None):
        """-> [element records] for one bay of one floor, or None. All checks (F3, F4, F5) happen here."""
        F = B["F"]
        z0 = B["z0"]
        A = self._arch_here(B, k, kind, top_k)                  # DEMO-29 (None: the DEMO-20 path)
        if kind in ("shop", "shop_door"):
            w = b - 0.36 if kind == "shop" else min(b - 0.36, B.get("shop_door_w", 1.5))
            v0 = z0 + (0.45 if kind == "shop" else 0.02)
            v1 = zhi - 0.85
            if w < 0.8 or v1 - v0 < 1.8:
                return None
            if not self._fits(seg, uc - w / 2, uc + w / 2, v0, v1 + 0.6):
                return None
            if not self._free(seg, [(uc, 0.5 * (v0 + v1), MASS_PROBE_M)]):
                return None
            e = {"type": kind, "u": [uc - w / 2, uc + w / 2], "v": [v0, v1], "depth": 0.12,
                 "material": B["shop_cell"] if kind == "shop" else "door_glass_alu"}
            if kind == "shop":
                e["kick"] = {"material": "solid_stone_dark", "h": 0.05, "over": 0.02, "out": 0.03}
            sf = B.get("shopfront")
            if sf is not None:                          # FELLS-4: painted wooden shopfront, modelled frame
                e.update(self._shopfront_fields(sf, kind, uc - w / 2, uc + w / 2, v0, z0))
            return [e]
        if kind == "door" and (B.get("stoop") or B.get("transom")):
            made = self._layout_row_door(seg, uc, b, zlo, zhi, B, A)
            if made:
                return made                                    # else the plain door below
        if kind == "door":
            w = min(B.get("door_w", 1.15), b - 0.6)
            v0 = zlo
            v1 = zlo + min(2.4, zhi - zlo - 0.6)
            if A is not None:                                    # DEMO-29: the arch sits on a 2.4 m door if room
                v1 = zlo + min(2.4 + (0.5 * w if A["kind"] == "round" else SEGMENTAL_RISE * w),
                               zhi - zlo - 0.6 - ARCH_TRIM_H)
            if w < 0.8 or v1 - v0 < 2.0:
                return None
            gz = self._ground_at([seg.world(uc, 0, GROUND_PROBE_M)[:2]], v0)[0]
            if np.isfinite(gz) and gz > v0 + 0.25:
                self.report["skipped"]["door_below_ground"] += 1
                return None
            ext = (max(0.1, ARCH_TRIM_H), ARCH_TRIM_H + 0.02) if A is not None else (0.1, 0.15)
            if not self._fits(seg, uc - w / 2 - ext[0], uc + w / 2 + ext[0], v0, v1 + ext[1]):
                return None
            if not self._free(seg, [(uc, v0 + 1.2, MASS_PROBE_M)]):
                return None
            e = {"type": "door", "u": [uc - w / 2, uc + w / 2], "v": [v0, v1], "depth": 0.25,
                 "material": "door_" + B["door"],
                 "head": {"material": B.get("trim_cell", "solid_" + F["trim"]), "h": 0.12, "over": 0.1, "out": 0.04},
                 "step": {"material": "solid_stone_light", "h": 0.03, "over": 0.05, "out": 0.25}}
            arch = self._arch_rec(A, uc - w / 2, uc + w / 2, v0, v1, "solid_" + F["trim"]) if A is not None else None
            if arch is not None:
                e["arch"], e["head"] = arch, None
            return [self._ground_parts(seg, e)]
        # windows and balconies
        upper = k >= 1
        if kind == "balcony":
            w = min(max(0.95, B["win_frac"] * b), b - 0.6)
            v0, v1 = zlo + 0.05, zlo + min(2.3, zhi - zlo - 0.55)
        else:
            w = (b - 0.36) if B["ribbon"] and upper else min(max(0.6, B["win_frac"] * b), b - 0.6)
            prof = B.get("profile") is not None              # GEN-1: windows follow their own storey height
            if k == 0:
                v0 = zlo + max(F["sill_h"], 0.9) + B.get("raise", 0.0)
                v1 = min(v0 + (max(F["win_h"] * 3.0 + 0.2, F["win_h"] * (zhi - zlo)) if prof else
                               F["win_h"] * 3.0 + 0.2), zhi - 0.45)
            else:
                v0 = zlo + F["sill_h"]
                v1 = min(v0 + F["win_h"] * (zhi - zlo if prof else B["s"]), zhi - 0.4)
        ow = B.get("order_win") if kind == "window" and k >= 1 else None    # GEN-4: tall arched order window
        if ow is not None:
            v0, v1 = ow["v0"], ow["v1"]
            if A is None:
                A = {"kind": ow["arch"], "floors": None, "top": False, "openings": "windows", "trim": True}
        hood = None
        if B.get("hood") and kind == "window" and ow is None:   # FELLS-4: a hood over the window, under the
            rise = float(np.clip(0.5 * w + 0.1, *HOOD_RISE)) if B["hood"] == "round" else 0.16   # next storey
            v1 = min(v1, zhi - 0.12 - rise - 0.04)
            hood = {"kind": B["hood"], "rise": rise, "out": 0.04,
                    "material": B.get("trim_cell", "solid_" + F["trim"]),
                    "oculus": trim_cell(B["frame"]) if B["hood"] == "round" else None}
        if w < 0.5 or v1 - v0 < 0.8:
            return None
        a, c = uc - w / 2, uc + w / 2
        modelled = MODELLED_FLOORS is None or k < MODELLED_FLOORS
        lintel = B["lintel"]
        top_ext = 0.24 if lintel else 0.04
        side_ext = 0.08
        splay = B.get("splay", 0.0) if lintel else 0.0
        if lintel and "lintel_cell" in B:                        # FAC-FP: room for a wider or splayed lintel
            side_ext = max(side_ext, 0.1 + splay)
        if A is not None and A["trim"]:                          # DEMO-29: room for the archivolt
            top_ext, side_ext = max(top_ext, ARCH_TRIM_H + 0.02), max(side_ext, ARCH_TRIM_H)
        if hood is not None:                                     # FELLS-4: room for the hood
            top_ext, side_ext = max(top_ext, hood["rise"] + 0.04), max(side_ext, 0.12)
        if ow is not None:                                       # GEN-4: room for the keystone
            top_ext = max(top_ext, ARCH_TRIM_H + 0.12)
        sr = B.get("surround") if kind == "window" and k >= 1 else None     # GEN-4: aedicule surround
        if sr is not None:
            sr = dict(sr, ped=0.27 * (0.5 * w + 0.08 + sr["w"] + 0.05))      # low pediment, about 15 deg
            top_ext = max(top_ext, (ARCH_TRIM_H + 0.02 if A is not None and A["trim"] else 0.0) + sr["head"] +
                          sr["ped"] + 0.04)
            side_ext = max(side_ext, 0.08 + sr["w"] + 0.06)
        if not self._fits(seg, a - side_ext, c + side_ext, v0 - 0.1, v1 + top_ext):
            return None
        probes = [(a + 0.05, 0.5 * (v0 + v1), MASS_PROBE_M), (c - 0.05, 0.5 * (v0 + v1), MASS_PROBE_M),
                  (uc, v1 + top_ext, MASS_PROBE_M), (a - 0.05, v0 - 0.12, MASS_PROBE_M),
                  (c + 0.05, v0 - 0.12, MASS_PROBE_M)]
        if not self._free(seg, probes):
            self.report["skipped"]["blind_wall"] += 1
            return None
        if k == 0:
            gz = self._ground_at([seg.world(uc, 0, GROUND_PROBE_M)[:2]], zlo)[0]
            if np.isfinite(gz) and gz > v0 - 0.15:
                self.report["skipped"]["window_below_ground"] += 1
                return None
        bal = self._layout_balcony(seg, uc, b, zlo, B) if kind == "balcony" else None
        if kind == "balcony" and bal is None:
            kind = "window"
            v0 = zlo + F["sill_h"]
            v1 = min(v0 + F["win_h"] * (zhi - zlo if B.get("profile") is not None else B["s"]), zhi - 0.4)
        door = bal is not None
        lay = B["layout"]
        if modelled:
            near = k < 2                            # floors 0-1: frame 6 cm proud with closed sides
            frame = {"style": "modelled", "material": trim_cell(B["frame"]), "width": 0.065,
                     "depth": 0.06 if near else 0.03, "sides": near,
                     "mullion": bool((lay == "casement" or c - a > 1.4) and not door),
                     "transom": None if door else (0.5 if lay == "sash" else 0.72)}
            glass = "bare_" + B["glass"][int(rng.integers(2))]
        else:
            frame = {"style": "painted"}
            pf = B["frame"] if B["frame"] in FT.FRAMES else "white"     # FELLS-4 paints: no painted-frame cell
            glass = f"glass_{pf}_{lay}_{0 if B.get('nonres') else int(rng.integers(2))}"
        if ow is not None and frame.get("style") == "modelled":   # GEN-4 fix round: ring 3 cm proud, no inner sides
            frame = dict(frame, sides=False, depth=0.03)
        e = {"type": "balcony_door" if door else "window", "u": [a, c], "v": [v0, v1],
             "depth": F["reveal"] if modelled else 0.10, "frame": frame, "glass": glass,
             "sill": None if door else {"material": B.get("sill_cell", "solid_" + F["sill"]), "h": 0.07,
                                        "over": 0.06, "out": 0.06},
             "lintel": {"material": B.get("lintel_cell", "solid_" + F["trim"]), "h": 0.22, "over": 0.1,
                        "out": 0.05 if "lintel_cell" in B else 0.025} if lintel else None}
        if splay:
            e["lintel"].update(over=0.02, splay=splay)
        if A is not None:                                        # DEMO-29: arched head, archivolt for the lintel
            arch = self._arch_rec(A, a, c, v0, v1, "solid_" + F["trim"])
            if arch is not None:
                e["arch"], e["lintel"] = arch, None
                if ow is not None and e["type"] == "window" and arch.get("trim"):     # GEN-4: keystone
                    arch["key"] = {"material": B.get("trim_cell", "solid_" + F["trim"]), "w": 0.24,
                                   "h": ARCH_TRIM_H + 0.10, "out": ARCH_TRIM_OUT + 0.035}
        if hood is not None and not e.get("arch") and e["type"] == "window":
            e["hood"], e["lintel"] = hood, None
        if sr is not None and e["type"] == "window":            # GEN-4: aedicule (replaces the lintel)
            e["surround"], e["lintel"] = sr, None
        return [e, bal] if bal is not None else [e]

    @staticmethod
    def _bal_here(B, k, i, nb, doors=()):
        """DEMO-20 balcony limits: observed storeys (`floors`) and bays (`ends`: first and last bay of the wall).
        DEMO-29: `middle` (the centre bay, or the two centre bays of an even count), `door` (the bays of this wall's
        ground-floor doors: a single balcony over an entrance)."""
        fl = B.get("bal_floors")
        if fl is not None and k not in fl:
            return False
        bays = B.get("bal_bays", "all")
        if bays == "middle":
            return i in ((nb - 1) // 2, nb // 2)
        if bays == "door":
            return i in doors
        return bays != "ends" or i in (0, nb - 1)

    def _layout_band(self, seg, k, nb, b, zlo, zhi, B, bal_rows, doors=()):
        """DEMO-20 (DESIGN.md 15.2): one storey of continuous glazing. Every bay cell gets the per-window checks
        (F3 region with the top margin, F4 mass probes); neighbouring accepted cells merge into one opening whose ends
        keep the side margins, with a mullion at every bay line (and mid-bay when a bay is wider than 1.8 m). With
        balconies, slab balconies run along the same storey, built from per-cell balcony checks (F3, F4, clearance
        above the ground, lane guard). No random draw."""
        F = B["F"]
        z0 = B["z0"]
        sk = self.report["skipped"]
        v0 = zlo + F["sill_h"]
        v1 = min(v0 + F["win_h"] * (zhi - zlo if B.get("profile") is not None else B["s"]), zhi - 0.4)
        if k == 0:                                    # DEMO-29 ground-storey glazing (ground_windows: band)
            v0, v1 = zlo + GROUND_BAND_SILL, zhi - 0.45
        out = []
        if v1 - v0 < 0.8:
            sk["band"] += 1
            return out
        top_ext = 0.04
        ok = []
        p = BAND_CELL_INSET
        for i in range(nb):
            a, c = seg.u0 + i * b, seg.u0 + (i + 1) * b
            if k >= 1 and self._behind_oriel(k, a + 0.3, c - 0.3):   # DEMO-30: as punched windows
                ok.append(False)
                continue
            good = seg.region.rect_inside(a + p, c - p, v0 - 0.1, v1 + top_ext + TOP_MARGIN)
            if good and k == 0:                       # F4: not below the ground outside
                gz = self._ground_at([seg.world(0.5 * (a + c), 0, GROUND_PROBE_M)[:2]], zlo)[0]
                if np.isfinite(gz) and gz > v0 - 0.15:
                    sk["window_below_ground"] += 1
                    good = False
            if good:
                um, vm = 0.5 * (a + c), 0.5 * (v0 + v1)
                good = self._free(seg, [(a + 0.05, vm, MASS_PROBE_M), (c - 0.05, vm, MASS_PROBE_M),
                                        (um, v1 + top_ext, MASS_PROBE_M), (um, v0 - 0.12, MASS_PROBE_M)])
                if not good:
                    sk["blind_wall"] += 1
            ok.append(good)
        edge = SIDE_MARGIN + 0.08 + p                 # the opening's margins end p inside the outer bay lines
        near = k < 2
        runs = []
        for i0, i1 in _runs(ok):                      # each run is verified whole (the cell tests leave the 2p strips
            A, C = seg.u0 + i0 * b, seg.u0 + (i1 + 1) * b       # at inner bay lines unchecked); else cell by cell
            if self._fits(seg, A + edge - 0.08, C - edge + 0.08, v0 - 0.1, v1 + top_ext):
                runs.append((i0, i1))
            else:
                runs.extend((i, i) for i in range(i0, i1 + 1))
        for i0, i1 in runs:
            A, C = seg.u0 + i0 * b, seg.u0 + (i1 + 1) * b
            wa, wc = A + edge, C - edge
            if wc - wa < 0.5 or not self._fits(seg, wa - 0.08, wc + 0.08, v0 - 0.1, v1 + top_ext):
                sk["band"] += 1
                continue
            ms = [seg.u0 + j * b for j in range(i0 + 1, i1 + 1)]
            if b > 1.8:
                ms += [seg.u0 + (j + 0.5) * b for j in range(i0, i1 + 1)]
            ms = sorted(m for m in ms if wa + 0.3 < m < wc - 0.3)
            frame = {"style": "modelled", "material": trim_cell(B["frame"]), "width": 0.065,
                     "depth": 0.06 if near else 0.03, "sides": near, "mullion": False, "transom": None,
                     "mullions": ms}
            if k == 0 and v1 - v0 > 3.2:              # DEMO-29: a tall glazed ground storey gets a transom
                frame["transom"] = 0.5
            out.append({"type": "window", "u": [wa, wc], "v": [v0, v1], "depth": F["reveal"], "frame": frame,
                        "glass": "bare_" + next((g for g in B["glass"] if g in BAND_GLASS), "sky2"),
                        "sill": {"material": "solid_" + F["sill"], "h": 0.07, "over": 0.06, "out": 0.06},
                        "lintel": None})
        if bal_rows and B["balcony"] and zlo - z0 >= CLEAR_ABOVE_GROUND_M + 0.2:
            out.extend(self._layout_balcony_runs(seg, k, nb, b, zlo, B, doors))
        return out

    def _layout_balcony_runs(self, seg, k, nb, b, zlo, B, doors=()):
        """Balconies along a band storey (DEMO-20) or, with `run`, a punched storey (DEMO-29): slab balconies merge
        over neighbouring accepted cells (0.15 m in from the run ends); French balconies stay one per cell. Cells
        behind an oriel of this wall are not used. Each cell (as a full-width slab) and each merged run (as drawn)
        goes through _admit; a run it refuses falls back to one balcony per cell."""
        kind = B.get("balcony_kind") or B["F"]["balcony_kind"]
        want = [(not B["bal_alt"] or i % 2 == 0 or B.get("bal_bays") in ("middle", "door")) and
                self._bal_here(B, k, i, nb, doors) and
                not self._behind_oriel(k, seg.u0 + i * b, seg.u0 + (i + 1) * b) for i in range(nb)]
        if kind == "french":
            out = []
            for i in range(nb):
                if want[i]:
                    e = self._layout_balcony(seg, seg.u0 + (i + 0.5) * b, b, zlo, B)
                    if e is not None:
                        out.append(e)
            return out
        depth = 1.2
        sk = self.report["skipped"]

        def rec(u0, u1, shaped=True):
            e = {"type": "balcony", "u": [u0, u1], "v": [zlo - 0.2, zlo], "depth": depth, "kind": kind,
                 "rail": "rail_" + B["rail"], "rail_h": 1.05, "material": B.get("bal_slab") or "solid_slab"}
            if shaped and B.get("bal_shape"):                   # DEMO-29 round plan
                e["shape"] = B["bal_shape"]
            return e
        ok = []
        for i in range(nb):
            if not want[i]:
                ok.append(False)
                continue
            a, c = seg.u0 + i * b, seg.u0 + (i + 1) * b
            uc = 0.5 * (a + c)
            good = seg.region.rect_inside(a + 0.1, c - 0.1, zlo - 0.25, zlo + 2.5) and \
                self._free(seg, [(a + 0.05, zlo + 0.5, depth + 0.1), (c - 0.05, zlo + 0.5, depth + 0.1),
                                 (uc, zlo + 0.5, depth + 0.1)])
            if good:
                _, why = self._admit(seg, rec(a, c, False), B["z0"], register=False)
                if why is not None:
                    sk[{"low": "balcony_low", "lane": "lane_guard"}.get(why, "balcony_" + why)] += 1
                    good = False
            ok.append(good)
        out = []
        runs = []
        for i0, i1 in _runs(ok):                      # verify each run whole (cells were tested 0.1 m inside)
            if seg.region.rect_inside(seg.u0 + i0 * b + 0.1, seg.u0 + (i1 + 1) * b - 0.1, zlo - 0.25, zlo + 2.5):
                runs.append((i0, i1))
            else:
                runs.extend((i, i) for i in range(i0, i1 + 1))
        for i0, i1 in runs:
            e, why = self._admit(seg, rec(seg.u0 + i0 * b + 0.15, seg.u0 + (i1 + 1) * b - 0.15), B["z0"])
            if e is not None:
                out.append(e)
                continue
            for i in range(i0, i1 + 1):
                e, why = self._admit(seg, rec(seg.u0 + i * b + 0.15, seg.u0 + (i + 1) * b - 0.15), B["z0"])
                if e is not None:
                    out.append(e)
                else:
                    sk[{"low": "balcony_low", "lane": "lane_guard"}.get(why, "balcony_" + why)] += 1
        return out

    def _layout_balcony(self, seg, uc, b, zlo, B):
        F = B["F"]
        kind = B.get("balcony_kind") or F["balcony_kind"]       # DEMO-19: observed kind, else the family's
        depth = 0.25 if kind == "french" else 1.2
        bw = min(b - 0.3, 3.4) if kind != "french" else min(b - 0.6, 1.6)
        u0, u1 = uc - bw / 2, uc + bw / 2
        if not seg.region.rect_inside(u0 - 0.05, u1 + 0.05, zlo - 0.25, zlo + 2.5):
            return None
        probe = [(u0 + 0.05, zlo + 0.5, depth + 0.1), (u1 - 0.05, zlo + 0.5, depth + 0.1),
                 (uc, zlo + 0.5, depth + 0.1)]
        if not self._free(seg, probe):
            return None
        e = {"type": "balcony", "u": [u0, u1], "v": [zlo - (0.12 if kind == "french" else 0.2), zlo],
             "depth": depth, "kind": kind, "rail": "rail_" + B["rail"], "rail_h": 1.05 if kind != "french" else 0.93,
             "material": "solid_" + (F["trim"] if kind == "french" else "slab")}
        if B.get("bal_slab"):                                   # DEMO-29 observed light slab
            e["material"] = B["bal_slab"]
        if B.get("bal_shape") and kind != "french":             # DEMO-29 round plan
            e["shape"] = B["bal_shape"]
        e, why = self._admit(seg, e, B["z0"])                   # DEMO-30: occupancy, headroom, lane
        if why is not None:
            self.report["skipped"][{"low": "balcony_low", "lane": "lane_guard"}.get(why, "balcony_" + why)] += 1
        return e

    def _layout_oriels(self, seg, nb, b, floors, B):
        """DEMO-29 (DESIGN.md 15.4): oriels / bay windows on bay groups of a street-facing wall, over the observed
        storeys. The body hangs from the floor of its lowest storey to just under the top of its highest one. F3
        (body and cap inside the wall region with margins), F4 (no building mass in front), F5 (underside clear of the
        ground under the emitted body) and the lane guard through _admit; drops are counted. Admitted oriels are this
        wall's bodies (_occ) and spans (_ori, whose wall windows are left out). -> elements."""
        O, F, z0 = B["oriel"], B["F"], B["z0"]
        sk = self.report["skipped"]
        have = {k: (zlo, zhi) for k, zlo, zhi in floors if k >= 1}
        ks = [k for k in O["floors"] if k in have]
        if not ks:
            return []
        k0, k1 = min(ks), max(ks)
        if any(k not in have for k in range(k0, k1 + 1)):
            return []
        wb = min(O["width_bays"], nb)
        groups = {"first": [0], "last": [nb - wb], "middle": [(nb - wb) // 2], "ends": sorted({0, nb - wb}),
                  "all": list(range(0, nb - wb + 1, wb))}[O["bays"]]
        vb, vt = have[k0][0], have[k1][1] - 0.05
        co, ct = ORIEL_CAP
        out = []
        for i0 in groups:
            u0, u1 = seg.u0 + i0 * b + 0.25, seg.u0 + (i0 + wb) * b - 0.25
            d = O["depth"]
            if O["shape"] == "canted":
                d = min(d, (u1 - u0 - 0.6) / 2)
            if u1 - u0 < 1.2 or d < 0.3 or vt - vb < 2.0:
                sk["oriel_fit"] += 1
                continue
            if not seg.region.rect_inside(u0 - co - SIDE_MARGIN, u1 + co + SIDE_MARGIN, vb - 0.05, vt + ct + TOP_MARGIN):
                sk["oriel_fit"] += 1
                continue
            uc = 0.5 * (u0 + u1)
            probes = [(u, v, d + co + 0.1) for u in (u0 + 0.05, uc, u1 - 0.05) for v in (vb + 0.5, vt - 0.3)]
            if not self._free(seg, probes):
                sk["blind_wall"] += 1
                continue
            wins = []
            for k in range(k0, k1 + 1):
                zlo, zhi = have[k]
                a = zlo + F["sill_h"]
                sh = zhi - zlo if B.get("profile") is not None else B["s"]     # GEN-1: own storey height
                c = min(a + F["win_h"] * sh, zhi - 0.4, vt - 0.25)
                if c - a >= 0.8 and a >= vb + 0.2:
                    wins.append([a, c])
            e, why = self._admit(seg, {"type": "oriel", "u": [u0, u1], "v": [vb, vt], "depth": d,
                                       "shape": O["shape"], "material": O["material"] or B["wall"], "windows": wins,
                                       "frame": trim_cell(B["frame"]),
                                       "glass": "bare_" + next((g for g in B["glass"] if g in BAND_GLASS), "sky2"),
                                       "cap": "solid_" + F["trim"]}, z0)
            if e is None:
                sk[{"low": "oriel_low", "lane": "lane_guard"}.get(why, "oriel_" + why)] += 1
                continue
            out.append(e)
            self.__dict__.setdefault("_ori", []).append((e["u"][0], e["u"][1], k0, k1))
        return out

    def _layout_shop_trims(self, seg, B, holes):
        """Fascia (sign band) over the shopfront run and awnings over shop windows (visual only)."""
        z0, g = B["z0"], B["g"]
        top = z0 + g
        v0, v1 = top - 0.75, top - 0.2
        sh = [h for h in holes if h[2] < z0 + 0.5 and h[3] > z0 + 2.0]
        out = []
        if not sh:
            return out
        a, c = min(h[0] for h in sh) - 0.1, max(h[1] for h in sh) + 0.1
        sf = B.get("shopfront")
        if sf is not None:                                # FELLS-4: the painted shopfront's own pieces
            a, c = max(seg.u0, a - 0.15), min(seg.u1, c + 0.15)
            out.extend(self._shopfront_parts(seg, B, sf, sh, a, c, v0, v1))
        fascia = "fascia_" + B["fascia"] if sf is None else \
            ("fascia_" + sf["fascia"] if sf.get("fascia") in FT.FASCIAS else trim_cell(sf.get("fascia", sf["colour"])))
        if seg.region.rect_inside(a, c, v0, v1 + 0.05) and self._free(seg, [(0.5 * (a + c), v0, 0.3)]):
            out.extend(self._clear_spans(seg, [(a, c)], lambda ua, ub: {
                "type": "band", "role": "fascia", "u": [ua, ub], "v": [v0, v1], "depth": 0.08,
                "material": fascia, "faces": "ftblr"}, z0))
        if not B["awning"]:
            return out
        if B.get("awning_obs") is not None:              # DEMO-20 observed placement (the bool fact keeps DEMO-19's)
            return out + self._layout_awnings_obs(seg, B, sh)
        for (u0, u1, h0, h1) in sh:
            if h1 - h0 < 2.5 or u1 - u0 < 1.2:
                continue
            ytop, ybot, depth = v0 - 0.05, v0 - 0.55, 1.2
            e = _rounded({"type": "awning", "u": [u0 - 0.05, u1 + 0.05], "v": [ybot, ytop], "depth": depth,
                          "valance": 0.2, "material": "awning_" + B["awning_kind"]})
            lift = CLEAR_ABOVE_GROUND_M - self._headroom(self._geometry(seg, e)[0], z0)
            if lift > DRAWN_AWNING_MAX_LIFT:
                self.report["skipped"]["awning_low"] += 1
                continue
            if lift > 0:                                # mounted higher, so the full rule holds on the stored
                for bump in (0.0, 1e-4):                # (0.1 mm) values: one grid step more if rounding took it
                    e2 = dict(e, v=[round(x + lift + 1e-6 + bump, 4) for x in e["v"]])
                    if self._headroom(self._geometry(seg, e2)[0], z0) >= CLEAR_ABOVE_GROUND_M:
                        break
                e = e2
            e, why = self._admit(seg, e, z0, probe=[(u0, e["v"][0], depth + 0.1), (u1, e["v"][0], depth + 0.1)])
            if e is None:
                if why != "blind":
                    self.report["skipped"][{"low": "awning_low", "lane": "lane_guard"}.get(why, "awning_" + why)] += 1
                continue
            if lift > 0:
                self.report["skipped"]["awning_raised"] += 1
            out.append(e)
        return out

    def _shopfront_parts(self, seg, B, sf, sh, a, c, v0, v1):
        """FELLS-4: pilasters (the paint between and beside the shop openings, from the ground to the fascia: a 4 cm
        board, like a plinth not an overhead protrusion; lane-guarded) and, when observed, a small bracketed cornice
        on the fascia (an overhead protrusion: _admit through _layout_cornice)."""
        z0 = B["z0"]
        cell = trim_cell(sf["colour"])
        out = []
        cut = sorted((h[0] - 0.01, h[1] + 0.01) for h in sh)
        pieces, cur = [], a
        for p, q in cut:
            if p > cur + 0.05:
                pieces.append((cur, p))
            cur = max(cur, q)
        if c > cur + 0.05:
            pieces.append((cur, c))
        lo = max(seg.region.v0, z0)
        for p, q in pieces:
            for x, y in seg.region.band_spans(lo, v0, min_len=0.05):
                x, y = max(p, x), min(q, y)
                if y - x < 0.05:
                    continue
                e = _rounded({"type": "band", "role": "pilaster", "u": [x, y], "v": [lo, v0], "depth": 0.04,
                              "material": cell, "faces": "ftlr"})
                if not self.guard.hits(self._geometry(seg, e)[0]):
                    out.append(e)
                else:
                    self.report["skipped"]["lane_guard"] += 1
        if sf.get("cornice"):
            fz = trim_cell(sf.get("fascia", sf["colour"]))
            out.extend(self._layout_cornice(seg, a, c, v1 + 0.24, 0.0, 0.24, 0.2, cell, [], z0, True, fz))
        return out

    def _layout_awnings_obs(self, seg, B, sh):
        """DEMO-20 (DESIGN.md 15.2): awnings observed on the ground floor, mounted just under the ground storey top
        (AWNING_OBS_DROP), sloping 0.5 m over 1.2 m with a 0.2 m valance, over each shop window (>= 1.2 m wide) or,
        with `run`, over each run of shop openings less than 1 m apart. The lowest point must be at least
        CLEAR_ABOVE_GROUND_M above the ground outside (DESIGN.md F5); F4 mass probes and the lane guard as for every
        protruding element. Drops are counted (skipped awning_low / awning_wall / blind_wall / lane_guard)."""
        z0, g = B["z0"], B["g"]
        sk = self.report["skipped"]
        ytop = z0 + g - AWNING_OBS_DROP
        ybot, depth, val = ytop - 0.5, 1.2, 0.2
        spans = sorted((h[0], h[1]) for h in sh)
        if B["awning_obs"]["run"]:
            merged = []
            for a, c in spans:
                if merged and a - merged[-1][1] < 1.0:
                    merged[-1][1] = max(merged[-1][1], c)
                else:
                    merged.append([a, c])
            spans = [tuple(x) for x in merged]
        else:
            spans = [(a, c) for a, c in spans if c - a >= 1.2]
        kind = B["awning_kind"]
        mat = "solid_stone_light" if kind == "white" else "awning_" + kind
        out = []
        for a, c in spans:
            a, c = a - 0.05, c + 0.05
            if not seg.region.rect_inside(a, c, ytop - 0.6, ytop + 0.05):
                sk["awning_wall"] += 1
                continue
            e, why = self._admit(seg, {"type": "awning", "u": [a, c], "v": [ybot, ytop], "depth": depth,
                                       "valance": val, "material": mat}, z0,
                                 probe=[(u, ybot, depth + 0.1) for u in (a, 0.5 * (a + c), c)])
            if e is None:
                sk[{"low": "awning_low", "lane": "lane_guard", "blind": "blind_wall"}.get(why, "awning_" + why)] += 1
                continue
            out.append(e)
        return out

    def _free_spans(self, seg, spans, v0, v1, w, step=0.25, min_len=0.3):
        """F4 for bands: the parts of each u span whose probes (every <= step m, at the band's bottom and top, w in
        front) are not inside a building mass; blocked samples are cut out with a margin of one step."""
        out = []
        for a, b in spans:
            n = max(2, int(math.ceil((b - a) / step)) + 1)
            us = np.linspace(a, b, n)
            pts = [seg.world(u, v, w) for u in us for v in (v0 + 0.01, v1 - 0.01)]
            free = ~self._mass_top(pts).reshape(n, 2).any(axis=1)
            i = 0
            while i < n:
                if not free[i]:
                    i += 1
                    continue
                j = i
                while j + 1 < n and free[j + 1]:
                    j += 1
                lo = us[i] if i == 0 else us[i] + 1e-3          # a blocked neighbour sample: stop at this sample
                hi = us[j] if j == n - 1 else us[j] - 1e-3
                if hi - lo >= min_len:
                    out.append((float(lo), float(hi)))
                i = j + 1
        return out

    def _layout_bands(self, seg, B, holes):
        F = B["F"]
        z0 = B["z0"]
        out = []

        def minus_holes(spans, v0, v1):
            cut = sorted((h[0] - 0.02, h[1] + 0.02) for h in holes if h[2] < v1 and h[3] > v0)
            res = []
            for a, b in spans:
                cur = a
                for c, d in cut:
                    if d <= cur or c >= b:
                        continue
                    if c > cur:
                        res.append((cur, c))
                    cur = max(cur, d)
                if b > cur:
                    res.append((cur, b))
            return [(a, b) for a, b in res if b - a >= 0.3]

        def band(role, a, b, v0, v1, depth, mat, faces):
            return {"type": "band", "role": role, "u": [a, b], "v": [v0, v1], "depth": depth, "material": mat,
                    "faces": faces}
        modern = F is FAMILIES["modern"] or \
            F is (getattr(self, "style", None) or {}).get("families", {}).get("modern")    # a style set's override
        pv0, pv1 = max(seg.region.v0, B["base"]), z0 + (0.35 if modern else 0.55)
        for a, b in self._free_spans(seg, minus_holes(seg.region.band_spans(pv0, pv1), pv0, pv1), pv0, pv1, 0.3):
            out.append(band("plinth", a, b, pv0, pv1, 0.03, "solid_" + F["plinth"], "ftlr"))   # starts at the
            #                                                          ground by design: not an overhead protrusion
        ob = B.get("order_band")                        # GEN-4: a composition wall's storey-1 sill band
        ks = list(range(1, B["n_up"] + 1)) if B["course"] else []
        if ob is not None and B["n_up"] >= 1 and 1 not in ks:
            ks = [1] + ks
        for k in ks:
            zk = storey_z(B, k)                         # GEN-1: the one storey-line function
            v0, v1, dep = zk - 0.14, zk + 0.02, 0.04
            if ob is not None and k == 1:
                v0, v1, dep = zk - ORDER_BAND[0], zk + ORDER_BAND[1], ORDER_BAND[2]
            spans = self._free_spans(seg, minus_holes(seg.region.band_spans(v0, v1), v0, v1), v0, v1, 0.3)
            if ob is not None and k == 1 and ob.get("skip"):          # the stylobate takes the column span
                s0, s1 = ob["skip"]
                spans = [(x, y) for a, b in spans for x, y in ((a, min(b, s0)), (max(a, s1), b)) if y - x >= 0.3]
            out.extend(self._clear_spans(seg, spans, lambda a, b: band(
                "course", a, b, v0, v1, dep, "solid_" + F["trim"], "ftblr"), z0))
        p = B["cornice"]
        ch = 0.4 if p >= 0.2 else 0.22
        kind = B.get("cornice_kind")                    # FAC-FP (None: the older plain band)
        cell = B.get("cornice_cell", "solid_" + (F["trim"] if p < 0.2 else "stone_light"))
        if kind == "none":
            return out
        if kind == "bracketed":
            for a, b, top in seg.region.top_runs():
                if top - z0 < 2.5:
                    continue
                heads = [h[3] for h in holes if h[0] < b and h[1] > a and h[3] < top]     # clear of the lintels
                ch = float(np.clip(top - max(heads, default=top - 1.0) - 0.26, 0.16, 0.42))
                out.extend(self._layout_cornice(seg, a, b, top, 0.0, ch, max(p, 0.26), cell, holes, z0, True,
                                                B.get("frieze_cell")))
            return out
        for a, b, top in seg.region.top_runs():
            if top - z0 < 2.5:
                continue
            v0 = top - ch
            spans = self._free_spans(seg, minus_holes(seg.region.band_spans(v0, top - 1e-3, min_len=0.8), v0, top),
                                     v0, top, p + 0.1)
            out.extend(self._clear_spans(seg, spans, lambda a, b: band(
                "cornice", a, b, v0, top, p, cell, "ftblr"), z0))
        return out

    # -- FAC-FP (DESIGN.md 15.6): rowhouses, stoops, shutters, cornices -------------------------------------------
    @staticmethod
    def _lintel_plan(kind):
        lintel, sill = LINTEL_CELLS[kind]
        return {"lintel": True, "lintel_cell": lintel, "sill_cell": sill, "splay": 0.1 if kind == "brick" else 0.0}

    def _house_walls(self, segs, B):
        """The walls that are split into houses: with a `houses` fact or a rowhouse style set (matching family, low
        building, not a non-residential building without a shop), the street-facing walls (else the front) within
        45 degrees of the longest of them. Flanks and backs keep the ordinary layout."""
        obs = B.get("houses_obs")
        if obs is None:                 # FELLS-4: one footprint is one building unless a houses fact says otherwise
            return set()                # (an observation, or two or more property lots inside the footprint)
        cand = [i for i, s in enumerate(segs) if s.length >= 3.0 and (B["street"].get(i) is not None
                                                                      or B["front"] == i)]
        if not cand:
            return set()
        ref = segs[max(cand, key=lambda i: (segs[i].length, -i))].n
        return {i for i in cand if float(segs[i].n @ ref) > math.cos(math.radians(45.0))}

    def _house_plan(self, B, rng, index):
        """One house's plan: the building plan with the style set's drawn variation (from the house's own seed), and
        every observed fact (already in B) kept."""
        obs = B.get("houses_obs") or {}
        R = self.style.get("rowhouse")
        used = set(B["info"].get("observed") or ())
        H = dict(B)
        H.pop("_zplans", None)
        wall = B["wall"]
        if R is None:                       # a `houses` fact under another style set: its walls and bays only
            vary = False
        else:
            vary = obs.get("vary", True)
        if vary:
            F = B["F"]
            table = self.style["walls"].get(B["fam"]) or F["walls"]
            if "wall" not in used:
                wall = _pick(rng, table)
            if "frame" not in used:
                H["frame"] = _pick(rng, F["frames"])
            H["door"] = FT.DOORS[int(rng.integers(len(FT.DOORS) - 1))]
            glass = [FT.BARE_GLASS[int(k)] for k in rng.choice(len(FT.BARE_GLASS), 2, replace=False)]
            H["glass"] = [HOMELY_GLASS.get(g, g) for g in glass] if B.get("nonres") else glass
            H["F"] = dict(F, sill_h=F["sill_h"] + rng.uniform(-0.06, 0.06),
                          win_h=F["win_h"] + rng.uniform(-0.03, 0.03))
            lint = _pick(rng, R["lintels"])
            stoop = {"steps": _pick(rng, R["steps"]), "material": STOOP_CELLS[_pick(rng, R["stoop_material"])],
                     "rail": bool(rng.random() < R["rail"])}
            has_sh = rng.random() < R["shutters"]
            sh = {"style": "louvred" if rng.random() < 0.6 else "panel",
                  "material": trim_cell(_pick(rng, R["shutter_colour"])), "floors": None}
            ck, cc = _pick(rng, R["cornice"]), trim_cell(_pick(rng, R["cornice_colour"]))
            transom = bool(rng.random() < R["transom"])
            if "lintels" not in used:
                H.update(self._lintel_plan(lint))
            H.setdefault("stoop", stoop)
            H.setdefault("shutters", sh if has_sh else None)
            H.setdefault("cornice_kind", ck)
            H.setdefault("cornice_cell", cc)
            H.setdefault("transom", transom)
            H["cornice_h"], H["cornice_drop"] = float(rng.uniform(0.3, 0.56)), float(rng.uniform(0.0, 0.16))
            H["cornice"] = float(rng.uniform(*F["cornice"]))
        if obs.get("colours"):
            c = obs["colours"][index % len(obs["colours"])]
            wall = self._zone_wall(B, c)
        H["raise"] = H["stoop"]["steps"] * STOOP_RISER if H.get("stoop") and not B["shop"] else 0.0
        return H, wall

    def _layout_houses(self, fid, seg, si, B, rng):
        """A street wall as a row of narrow houses -> (elements, wall material spans). Storeys that are observed as
        continuous glazing, and observed oriels, are laid out over the whole wall as before."""
        obs = B.get("houses_obs") or {}
        R = self.style.get("rowhouse") or {}
        z0, g, s = B["z0"], B["g"], B["s"]
        L = seg.length
        sk = self.report["skipped"]
        self._occ, self._ori = [], []
        nums = [float(seg.n[0]), float(seg.n[1]), float(seg.d)]
        key = f"{fid}:{nums[0]:.2f},{nums[1]:.2f},{nums[2]:.1f}" if self.seed is None else \
            f"{self._seed(fid)}:{ecef_wall_key(self._seed_frame, seg)}"                   # WEB-3: frame-free house key
        width = float(obs.get("width_m") or _house_rng(key, "w").uniform(*R.get("width_m", (4.0, 5.0))))
        nh = max(1, int(round(L / width)))
        hw = L / nh
        floors = storey_rows(B, seg.v1)                   # GEN-1: the one storey loop
        shop = B["shop"] and B["street"].get(si) is not None and L >= 3.0
        zones = B.get("zones")
        els, holes, spans, houses = [], [], [], []
        prev = None
        for h in range(nh):
            hr = _house_rng(key, h)
            H, wall = self._house_plan(B, hr, h)
            if wall == prev and "colours" not in obs and obs.get("vary", True) and R and \
                    "wall" not in (B["info"].get("observed") or ()):
                table = {k: w for k, w in (self.style["walls"].get(B["fam"]) or B["F"]["walls"]).items() if k != prev}
                wall = _pick(hr, table)
            prev = wall
            u0, u1 = seg.u0 + h * hw, seg.u0 + (h + 1) * hw
            spans.append({"u": [u0, u1], "material": wall})
            nb = int(obs.get("bays") or (2 if hw < 5.2 else 3))
            nb = max(1, min(nb, int(hw // MIN_BAY_M)))
            door_bay = 0 if hr.random() < 0.5 else nb - 1
            houses.append((H, u0, u1, nb, door_bay, hr))
        B["info"]["houses"] = B["info"].get("houses", 0) + nh
        nbt = sum(x[3] for x in houses)
        if B.get("oriel") and si == B.get("oriel_wall"):
            els.extend(self._layout_oriels(seg, nbt, L / nbt, floors, B))
        whole = set()
        for k, zlo, zhi in floors:                          # observed continuous glazing: whole-wall storeys
            Bk = self._zone_plan(B, k) if zones else B
            if (k == 0 and Bk.get("ground_band")) or (k >= 1 and Bk.get("band")):
                made = self._layout_band(seg, k, nbt, L / nbt, zlo, zhi, Bk, False if k == 0 else Bk["balcony"], ())
                els.extend(made)
                holes.extend(_opening(e) for e in made if e["type"] in OPENINGS)
                whole.add(k)
        for H, u0, u1, nb, door_bay, hr in houses:
            b = (u1 - u0) / nb
            mine = []
            for k, zlo, zhi in floors:
                if k in whole:
                    continue
                Hk = self._zone_plan(H, k) if zones else H
                for i in range(nb):
                    uc = u0 + (i + 0.5) * b
                    if k >= 1 and self._behind_oriel(k, uc - 0.5 * b + 0.3, uc + 0.5 * b - 0.3):
                        continue
                    kind = "window"
                    if k == 0 and shop:
                        kind = "shop_door" if i == door_bay else "shop"
                    elif k == 0 and i == door_bay:
                        kind = "door"
                    elif k >= 1 and Hk["balcony"] and zlo - z0 >= CLEAR_ABOVE_GROUND_M + 0.2 \
                            and self._bal_here(Hk, k, i, nb, (door_bay,)):
                        kind = "balcony"
                    if kind == "window" and Hk.get("nowin"):
                        continue
                    made = self._layout_element(seg, kind, k, uc, b, zlo, zhi, Hk, hr, len(floors) - 1)
                    if made is None and kind == "window" and k == 0 and Hk.get("raise"):
                        made = self._layout_element(seg, kind, k, uc, b, zlo, zhi, dict(Hk, **{"raise": 0.0}), hr,
                                                    len(floors) - 1)
                    if not made:
                        sk[kind] += 1
                        continue
                    mine.extend(made)
                    door = next((e for e in made if e["type"] == "door"), None)
                    if door is not None and door["v"][0] - zlo >= 0.5:      # raised floor: cellar windows
                        for j in range(nb):
                            if j != i:
                                mine.extend(self._layout_cellar(seg, u0 + (j + 0.5) * b, b, zlo, door["v"][0], H))
            els.extend(mine)
            holes.extend(_opening(e) for e in mine if e["type"] in OPENINGS)
        for H, u0, u1, nb, door_bay, hr in houses:
            own = [e for e in els if e["type"] == "window" and u0 <= 0.5 * (e["u"][0] + e["u"][1]) < u1]
            if H.get("shutters"):
                els.extend(self._layout_shutters(seg, own, holes, H, u0, u1))
        if shop:
            els.extend(self._layout_shop_trims(seg, B, holes))
        els.extend(self._layout_bands(seg, dict(B, course=B["course"], cornice_kind="none"), holes))   # plinth
        for H, u0, u1, nb, door_bay, hr in houses:
            els.extend(self._house_cornice(seg, H, u0, u1, els, holes))
        return els, spans

    def _house_cornice(self, seg, H, u0, u1, els, holes):
        z0 = H["z0"]
        kind = H.get("cornice_kind") or "plain"
        if kind == "none":
            return []
        out = []
        cell = H.get("cornice_cell", "solid_stone_light")
        for a, b, top in seg.region.top_runs():
            a, b = max(a, u0 + 0.03), min(b, u1 - 0.03)
            if b - a < 0.6 or top - z0 < 2.5:
                continue
            heads = [e["v"][1] + (e["lintel"]["h"] if e.get("lintel") else 0.0) for e in els
                     if e["type"] in ("window", "balcony_door") and a < e["u"][1] and b > e["u"][0]
                     and e["v"][1] < top]
            drop = H.get("cornice_drop", 0.0)
            room = top - (max(heads) if heads else top - 1.0) - 0.02
            ch = min(H.get("cornice_h", 0.42), room - drop)
            if ch < 0.2:
                drop, ch = 0.0, max(0.16, min(H.get("cornice_h", 0.42), room))
            out.extend(self._layout_cornice(seg, a, b, top, drop, ch, max(H["cornice"], 0.22), cell, holes, z0,
                                            kind == "bracketed", H.get("frieze_cell")))
        return out

    def _layout_cornice(self, seg, a, b, top, drop, ch, depth, cell, holes, z0, bracketed, frieze=None):
        """A cornice on the flat wall top over [a, b]: bracketed (frieze, brackets, dentils, crown) or a plain
        moulded band; its top `drop` below the wall top. Placement as every protrusion (cut back by _clear_spans)."""
        v1 = top - drop - 1e-3
        v0 = v1 - ch
        if any(h[0] < b and h[1] > a and h[2] < v1 and h[3] > v0 for h in holes):
            return []
        spans = [(x, y) for x, y in seg.region.band_spans(v0, v1, min_len=0.6)]
        spans = [(max(a, x), min(b, y)) for x, y in spans if min(b, y) - max(a, x) >= 0.6]
        spans = self._free_spans(seg, spans, v0, v1, depth + 0.1)

        def make(x, y):
            e = {"type": "cornice", "u": [x, y], "v": [v0, v1], "depth": depth, "material": cell,
                 "brackets": {"spacing": 0.9, "width": 0.11} if bracketed else None, "dentils": bracketed}
            if frieze:                                  # FELLS-4: observed frieze colour (no key otherwise)
                e["frieze"] = frieze
            return e
        return self._clear_spans(seg, spans, make, z0)

    def _layout_row_door(self, seg, uc, b, zlo, zhi, B, A):
        """A door with a stoop (raised sill, steps down to the ground) and/or a transom light. -> [door, stoop?] or
        None (the caller then lays out the plain door). Steps that the placement decision refuses (road, lane,
        occupied) are tried with fewer risers, and finally left out."""
        F = B["F"]
        w = min(1.1, b - 0.6)
        if w < 0.8:
            return None
        a, c = uc - w / 2, uc + w / 2
        st = B.get("stoop")
        gz = float(self._ground_at([seg.world(uc, 0, GROUND_PROBE_M)[:2]], zlo)[0])
        if not np.isfinite(gz):
            gz = zlo
        tries = list(range(st["steps"], 0, -1)) if st else []
        for n in tries + [0]:
            if n:
                depth = n * STOOP_TREAD
                su = [a - 0.08, c + 0.08]
                pts = [seg.world(u, 0.0, d)[:2] for u in (su[0], uc, su[1]) for d in (0.05, depth)]
                g = self._ground_at(pts, zlo)
                g = g[np.isfinite(g)]
                foot = float(g.min()) if len(g) else gz
                v0 = max(gz, foot) + n * STOOP_RISER
                if v0 - foot > STOOP_MAX_H:
                    continue
                count = max(n, int(math.ceil((v0 - foot) / STOOP_MAX_RISER - 1e-6)))
                if count > STOOP_MAX_STEPS:
                    continue
            else:
                v0 = zlo
                if gz > v0 + 0.25:
                    return None
            th = TRANSOM_H if B.get("transom") and A is None else 0.0
            v1 = min(v0 + 2.2 + th, zhi - 0.4)
            if v1 - th - v0 < 1.95:
                th = 0.0
                v1 = min(v0 + 2.2, zhi - 0.4)
            if v0 < seg.region.v0 - 0.002 or v1 - v0 < 1.95 \
                    or not self._fits(seg, a - 0.1, c + 0.1, max(v0, seg.region.v0), v1 + 0.15):
                continue
            if not self._free(seg, [(uc, v0 + 1.2, MASS_PROBE_M)]):
                return None
            head = B.get("lintel_cell", B.get("trim_cell", "solid_" + F["trim"]))
            e = {"type": "door", "u": [a, c], "v": [v0, v1], "depth": 0.25, "material": "door_" + B["door"],
                 "head": {"material": head, "h": 0.14, "over": 0.1, "out": 0.05},
                 "step": None if n else {"material": "solid_stone_light", "h": 0.03, "over": 0.05, "out": 0.25}}
            e = self._ground_parts(seg, e)
            arch = self._arch_rec(A, a, c, v0, v1, head) if A is not None else None
            if arch is not None:
                e["arch"], e["head"] = arch, None
            if th:
                e["transom"] = {"h": th, "material": trim_cell(B["frame"]), "glass": "bare_dark"}
            if not n:
                return [e]
            stoop, why = self._admit(seg, {"type": "stoop", "u": su, "v": [foot - 0.02, v0], "depth": depth,
                                           "steps": count, "material": st["material"],
                                           "rail": "solid_metal_dark" if st["rail"] else None}, zlo,
                                     probe=[(su[0], v0 + 0.2, depth + 0.1), (su[1], v0 + 0.2, depth + 0.1)])
            if stoop is not None:
                return [e, stoop]
            self.report["skipped"]["stoop_" + why] += 1
        return None

    def _ground_parts(self, seg, e):
        """THE placement decision for the solid parts an opening has at ground level (door step; a shop kick plate
        deeper than a shallow trim), for generated and supplied records alike, on the rounded record and the part as
        it is emitted (F5: off the road, outside the ground-level lane envelope; a step also stands on the ground).
        A refused step is left out; a refused kick plate becomes a shallow one (it closes the reveal). -> record."""
        key = "step" if e["type"] == "door" else "kick" if e["type"] in ("shop", "shop_door") else None
        t = e.get(key) if key else None
        if not t or (key == "kick" and t["out"] <= SHUTTER_MAX_DEPTH):
            return e
        r = _rounded(e)
        t = r[key]
        (a, c), (v0, _) = r["u"], r["v"]
        a, c = a - t["over"], c + t["over"]
        v = [v0, v0 + t["h"]] if key == "step" else [v0 - t["h"], v0]
        sc = _Scratch()
        sc.box(MAT_DETAIL, seg, a, c, v[0], v[1], -r["depth"], t["out"], "ftlr", _cell(t["material"]))
        why = self._ground_standing(seg, {"type": key, "u": [a, c], "v": v, "depth": t["out"]},
                                    np.asarray(sc.W, np.float64).reshape(-1, 3, 3),
                                    np.asarray(sc.loc, np.float64).reshape(-1, 3), v0)
        if why is None:
            return e
        self.report["skipped"][f"door_{key}_{why}"] += 1
        return dict(e, **{key: None if key == "step" else dict(e[key], out=0.03)})

    def _layout_cellar(self, seg, uc, b, zlo, sill, B):
        """A small basement window between the ground and the raised floor."""
        w = min(0.7, b - 0.7)
        gz = float(self._ground_at([seg.world(uc, 0, GROUND_PROBE_M)[:2]], zlo)[0])
        v0 = (gz if np.isfinite(gz) else zlo) + 0.1
        v1 = sill - 0.1
        a, c = uc - w / 2, uc + w / 2
        if w < 0.4 or v1 - v0 < 0.28 or not self._fits(seg, a, c, max(v0, seg.region.v0), v1 - 0.2) \
                or not seg.region.rect_inside(a, c, v0, v1) or not self._free(seg, [(uc, v1, MASS_PROBE_M)]):
            return []
        v1 = min(v1, v0 + 0.5)
        return [{"type": "window", "u": [a, c], "v": [v0, v1], "depth": 0.12, "glass": "bare_dark",
                 "frame": {"style": "modelled", "material": trim_cell(B["frame"]), "width": 0.05,
                           "depth": 0.04, "sides": False, "mullion": True, "transom": None},
                 "sill": None, "lintel": {"material": B.get("lintel_cell", "solid_" + B["F"]["trim"]), "h": 0.1,
                                          "over": 0.06, "out": 0.03}}]

    def _layout_shutters(self, seg, els, holes, B, u_lo, u_hi):
        """A pair of open leaves beside each window of the chosen storeys. Both or neither: each leaf must lie on the
        wall inside [u_lo, u_hi], cover no opening, and pass the placement decision."""
        S = B["shutters"]
        z0, g, s = B["z0"], B["g"], B["s"]
        out = []
        for e in [e for e in els if e["type"] == "window" and not e.get("arch")]:
            (a, c), (v0, v1) = e["u"], e["v"]
            k = storey_of(B, v0)
            if v1 - v0 < 0.8 or (S["floors"] is not None and k not in S["floors"]):
                continue
            w = 0.47 * (c - a)
            leaves = [(a - 0.015 - w, a - 0.015), (c + 0.015, c + 0.015 + w)]
            if any(x < u_lo + 0.005 or y > u_hi - 0.005 or not seg.region.rect_inside(x - 0.01, y + 0.01, v0, v1 + 0.02)
                   or any(h[0] < y and h[1] > x and h[2] < v1 and h[3] > v0 for h in holes) for x, y in leaves):
                self.report["skipped"]["shutter_fit"] += 1
                continue
            got = [self._admit(seg, {"type": "shutter", "u": [x, y], "v": [v0, v1], "depth": 0.06,
                                     "material": S["material"], "style": S["style"]}, z0, register=False,
                               probe=[(x, 0.5 * (v0 + v1), MASS_PROBE_M), (y, 0.5 * (v0 + v1), MASS_PROBE_M)])
                   for x, y in leaves]
            if any(g_[0] is None for g_ in got):
                self.report["skipped"]["shutter_" + next(g_[1] for g_ in got if g_[0] is None)] += 1
                continue
            for g_, _ in got:
                self._occ.append(("shutter", (g_["u"][0], g_["u"][1], v0, v1, 0.0, g_["depth"])))
                out.append(g_)
        return out

    def _jack_arch(self, seg, a, c, v0, v1, out, splay, material):
        """Flat (jack) arch lintel: a slab whose ends lean outwards, wider at the top."""
        o, uv = self.out, _cell(material)
        o.quad(MAT_DETAIL, seg, [(a, v0, out), (c, v0, out), (c + splay, v1, out), (a - splay, v1, out)], (0, 0, 1), uv)
        o.quad(MAT_DETAIL, seg, [(a - splay, v1, out), (c + splay, v1, out), (c + splay, v1, 0.0),
                                 (a - splay, v1, 0.0)], (0, 1, 0), uv)
        h = v1 - v0
        n = math.hypot(h, splay)
        o.quad(MAT_DETAIL, seg, [(a, v0, 0.0), (a, v0, out), (a - splay, v1, out), (a - splay, v1, 0.0)],
               (-h / n, -splay / n, 0.0), uv)
        o.quad(MAT_DETAIL, seg, [(c, v0, out), (c, v0, 0.0), (c + splay, v1, 0.0), (c + splay, v1, out)],
               (h / n, -splay / n, 0.0), uv)

    def _stoop(self, seg, e):
        """Solid steps: one slab per riser, the lowest reaching furthest out; optional iron handrails."""
        o = self.out
        (a, c), (v0, v1) = e["u"], e["v"]
        n, depth = e["steps"], e["depth"]
        r, t = (v1 - v0) / n, depth / n
        uv = _cell(e["material"])
        for i in range(n):
            o.box(MAT_DETAIL, seg, a, c, v0 + i * r, v0 + (i + 1) * r, 0.0, depth - i * t, "ftlr", uv)
        if e.get("rail"):
            ruv = _cell(e["rail"])
            h = 0.9
            for u in (a + 0.02, c - 0.06):
                for w, base in ((depth - 0.5 * t, v0 + r), (0.04, v1)):
                    o.box(MAT_DETAIL, seg, u, u + 0.04, base, base + h, w - 0.02, w + 0.02, "ftlr", ruv)
                lo, hi = (depth - 0.5 * t, v0 + r + h), (0.04, v1 + h)          # sloped handrail: top and sides
                for du, nrm in ((0.0, (-1, 0, 0)), (0.04, (1, 0, 0))):
                    o.quad(MAT_DETAIL, seg, [(u + du, lo[1] - 0.05, lo[0]), (u + du, lo[1], lo[0]),
                                             (u + du, hi[1], hi[0]), (u + du, hi[1] - 0.05, hi[0])], nrm, ruv)
                o.quad(MAT_DETAIL, seg, [(u, lo[1], lo[0]), (u + 0.04, lo[1], lo[0]), (u + 0.04, hi[1], hi[0]),
                                         (u, hi[1], hi[0])], (0, 1, 0), ruv)

    def _shutter(self, seg, e):
        """One open shutter leaf: a thin board with a raised rim, then louvre slats or two raised panels."""
        o = self.out
        (a, c), (v0, v1) = e["u"], e["v"]
        d, uv = e["depth"], _cell(e["material"])
        base = 0.45 * d
        o.box(MAT_DETAIL, seg, a, c, v0, v1, 0.0, base, "ftblr", uv)
        rim = min(0.06, 0.18 * (c - a))
        for u0, u1 in ((a, a + rim), (c - rim, c)):
            o.box(MAT_DETAIL, seg, u0, u1, v0, v1, base, d, "flr", uv)
        vm = v0 + 0.46 * (v1 - v0)
        for y0, y1 in ((v0, v0 + rim), (vm - rim / 2, vm + rim / 2), (v1 - rim, v1)):
            o.box(MAT_DETAIL, seg, a + rim, c - rim, y0, y1, base, d, "ftb", uv)
        for y0, y1 in ((v0 + rim, vm - rim / 2), (vm + rim / 2, v1 - rim)):
            if e["style"] == "panel":
                o.box(MAT_DETAIL, seg, a + 1.7 * rim, c - 1.7 * rim, y0 + 0.7 * rim, y1 - 0.7 * rim, base,
                      base + 0.6 * (d - base), "ftblr", uv)
                continue
            n = max(2, int((y1 - y0) / 0.11))
            p = (y1 - y0) / n
            for i in range(n):                                  # a slat leaning out at its lower edge
                lo, hi = y0 + i * p + 0.015, y0 + (i + 1) * p
                ny, nz = d - base, hi - lo
                k = math.hypot(ny, nz)
                o.quad(MAT_DETAIL, seg, [(a + rim, lo, d), (c - rim, lo, d), (c - rim, hi, base), (a + rim, hi, base)],
                       (0.0, ny / k, nz / k), uv)
                o.quad(MAT_DETAIL, seg, [(a + rim, lo, base), (c - rim, lo, base), (c - rim, lo, d), (a + rim, lo, d)],
                       (0.0, -1.0, 0.0), uv)

    def _cornice(self, seg, e):
        """Wood cornice: a frieze board, brackets (side profile: a tall foot curving out under the crown), optional
        dentils, and a two-step crown reaching the full depth."""
        o = self.out
        (a, c), (v0, v1) = e["u"], e["v"]
        d, uv = e["depth"], _cell(e["material"])
        ch = v1 - v0
        crown = min(0.13, 0.35 * ch)
        under = v1 - crown
        o.box(MAT_DETAIL, seg, a, c, v0, under, 0.0, 0.035, "fblr", _cell(e.get("frieze", e["material"])))
        o.box(MAT_DETAIL, seg, a, c, v0, v0 + 0.035, 0.035, 0.06, "ftblr", uv)             # lower moulding
        o.box(MAT_DETAIL, seg, a, c, under, under + 0.45 * crown, 0.0, 0.8 * d, "fblr", uv)
        o.box(MAT_DETAIL, seg, a, c, under + 0.45 * crown, v1, 0.0, d, "ftblr", uv)
        br = e.get("brackets")
        if not br:
            return
        bw = br["width"]
        n = max(1, int(round((c - a - bw) / br["spacing"])))
        starts = [a + i * (c - a - bw) / n for i in range(n + 1)] if c - a > bw else []
        bd = 0.72 * d
        low = v0 + 0.01
        prof = [(low, 0.035), (low, 0.08), (low + 0.5 * (under - low), 0.4 * bd),
                (under - 0.1 * (under - low), bd), (under, bd), (under, 0.035)]       # (v, w), convex outline
        for x in starts:
            for u, nu in ((x, -1.0), (x + bw, 1.0)):
                o.quad(MAT_DETAIL, seg, [(u, v, w) for v, w in (prof[0], prof[1], prof[4], prof[5])], (nu, 0, 0), uv)
                o.quad(MAT_DETAIL, seg, [(u, v, w) for v, w in (prof[1], prof[2], prof[3], prof[4])], (nu, 0, 0), uv)
            for (va, wa), (vb, wb) in zip(prof[1:4], prof[2:5]):
                k = math.hypot(vb - va, wb - wa)
                o.quad(MAT_DETAIL, seg, [(x, va, wa), (x + bw, va, wa), (x + bw, vb, wb), (x, vb, wb)],
                       (0.0, -(wb - wa) / k, (vb - va) / k), uv)
        if e.get("dentils"):
            for x0, x1 in zip(starts[:-1], starts[1:]):
                gap0, gap1 = x0 + bw + 0.05, x1 - 0.05
                m = int((gap1 - gap0 + 0.07) / 0.16)
                for j in range(m):
                    u = gap0 + 0.5 * (gap1 - gap0 - (m * 0.16 - 0.07)) + j * 0.16
                    o.box(MAT_DETAIL, seg, u, u + 0.09, under - 0.08, under, 0.035, 0.1, "fblr", uv)

    # -- builder: mesh from a layout record only ------------------------------------------------------------------------
    def _build(self, segs, layout, supplied=False):
        """Emit one building from its layout record. Each record wall is matched to a released wall segment by its
        plane (normal within 0.5 deg, offset within PLANE_TOL) and u range; elements whose extent is not inside the
        segment's region are rejected (counted), so a supplied (e.g. photo-derived) layout cannot cut a wall open.
        DEMO-30: a supplied layout's protruding elements go through the same placement decision as generated ones
        (_admit: occupancy, headroom, lane; oriels first), and its openings behind an admitted oriel are rejected."""
        counts = dict.fromkeys(COUNT_KEYS, 0)
        wtype = layout["wall_material"]
        if wtype not in FT.ALL_WALLS:
            raise ValueError(f"layout {layout.get('feature_id')}: unknown wall material {wtype!r}")
        zones = layout.get("wall_zones") or None          # DEMO-20 storey zones (None: the DEMO-19 builder)
        targets, foreign = defaultdict(list), defaultdict(list)
        spans = defaultdict(list)                          # FAC-FP per-house wall material (empty: as before)
        for w in layout.get("walls", []):
            cand = [i for i, sg in enumerate(segs) if _matches(sg, w)]
            for sp in w.get("spans") or ():
                um = 0.5 * (sp["u"][0] + sp["u"][1])
                cs = [i for i in cand if segs[i].u0 - 1e-6 <= um <= segs[i].u1 + 1e-6]
                if cs:
                    spans[min(cs, key=lambda i: (abs(segs[i].d - float(w["plane"]["d"])), i))].append(sp)
            for e in w["elements"]:
                uc = 0.5 * (e["u"][0] + e["u"][1])
                cs = [i for i in cand if segs[i].u0 - 1e-6 <= uc <= segs[i].u1 + 1e-6]
                if not cs:
                    counts["rejected"] += 1
                    continue
                best = min(cs, key=lambda i: (abs(segs[i].d - float(w["plane"]["d"])), i))
                targets[best].append(e)
                if e["type"] in OPENINGS:              # near-coplanar released slivers must not cover the opening
                    for i in cand:
                        if i != best:
                            foreign[i].append(e)
        z_ref = float(layout["floors"]["z0"])
        for si, seg in enumerate(segs):
            holes, fills = [], []
            todo = targets[si]
            if supplied:                                 # DEMO-30: the one placement decision, as when laid out
                self._occ, oris, kept = [], [], []
                todo = sorted(todo, key=lambda e: e["type"] != "oriel")
                for e in todo:
                    if e["type"] in OPENINGS + ("oriel",) and not seg.region.rect_inside(
                            e["u"][0] + 1e-3, e["u"][1] - 1e-3, e["v"][0] + 1e-3, e["v"][1] - 1e-3):
                        counts["rejected"] += 1             # F3 first, as below: a rejected oriel occupies nothing
                        continue
                    if e["type"] in PROTRUDING and e.get("role") not in GROUND_BANDS:
                        e, why = self._admit(seg, e, z_ref)
                        if e is None:
                            counts["rejected"] += 1
                            continue
                        if e["type"] == "oriel":
                            oris.append((e["u"][0], e["u"][1], e["v"][0], e["v"][1]))
                    elif e["type"] in OPENINGS and any(a < u1 + 0.15 and c > u0 - 0.15 and v0 < v1_ and v1 > v0_
                                                       for u0, u1, v0_, v1_ in oris
                                                       for (a, c), (v0, v1) in [(e["u"], e["v"])]):
                        counts["rejected"] += 1
                        continue
                    kept.append(self._ground_parts(seg, e))
                todo = kept
            for e in todo:
                op = e["type"] in OPENINGS
                if (op or e["type"] == "oriel") and \
                        not seg.region.rect_inside(e["u"][0] + 1e-3, e["u"][1] - 1e-3, e["v"][0] + 1e-3,
                                                   e["v"][1] - 1e-3):     # 1 mm: the record is rounded
                    counts["rejected"] += 1
                    continue
                mk = self.out.mark()
                wt = _span_mat(spans[si], 0.5 * (e["u"][0] + e["u"][1]), wtype) if spans.get(si) else wtype
                self._emit(seg, e, _zone_mat(zones, 0.5 * (e["v"][0] + e["v"][1]), wt) if zones else wt)
                self._rec(seg, REC_KIND.get(e["type"], e.get("role", e["type"])), mk)
                key = COUNT_OF.get(e["type"]) or ("cornice_runs" if e.get("role") == "cornice" or
                                                  e["type"] == "cornice" else None)
                if key:
                    counts[key] = counts.get(key, 0) + 1
                if e["type"] in ("stoop", "shutter"):
                    counts[e["type"] + "s"] = counts.get(e["type"] + "s", 0) + 1
                if e.get("surround"):                    # GEN-4
                    counts["surrounds"] = counts.get("surrounds", 0) + 1
                if op:
                    holes.append(_opening(e))
                    if e.get("arch"):                    # DEMO-29: the spandrels above the arch stay wall
                        fills.extend(_spandrels(e))
                        counts["arches"] = counts.get("arches", 0) + 1
            extra = [_opening(e) for e in foreign[si]]
            self._wall_pieces(seg, holes, wtype, extra, zones, fills, spans.get(si))
        return counts

    def _emit(self, seg, e, wtype):
        o, t = self.out, e["type"]
        (a, c), (v0, v1) = e["u"], e["v"]
        ar = e.get("arch")                                         # DEMO-29 arched head (None: as before)
        if t in ("window", "balcony_door"):
            D = e["depth"]
            self._reveals(seg, a, c, v0, v1, D, wtype, sill=e.get("sill") is not None, arch=ar)
            if e["frame"]["style"] == "modelled":
                self._frame(seg, a, c, v0, v1, D, e["frame"], e["glass"], arch=ar)
            elif ar:
                pts = [(u, v, -D) for u, v in _arch_outline(a, c, v0, v1, ar["rise"])]
                o.quad(MAT_DETAIL, seg, pts, (0, 0, 1), _cell_map(e["glass"], a, c, v0, v1, pts))
            else:
                o.quad(MAT_DETAIL, seg, [(a, v0, -D), (c, v0, -D), (c, v1, -D), (a, v1, -D)], (0, 0, 1),
                       _cell(e["glass"]))
            s = e.get("sill")
            if s:
                o.box(MAT_DETAIL, seg, a - s["over"], c + s["over"], v0 - s["h"], v0, -D, s["out"], "ftblr",
                      _cell(s["material"]))
            li = e.get("lintel")
            if li and li.get("splay"):
                self._jack_arch(seg, a - li["over"], c + li["over"], v1, v1 + li["h"], li["out"], li["splay"],
                                li["material"])
            elif li:
                o.box(MAT_DETAIL, seg, a - li["over"], c + li["over"], v1, v1 + li["h"], 0.0, li["out"], "fblr",
                      _cell(li["material"]))
            if ar and ar.get("trim"):
                self._archivolt(seg, a, c, v1, ar["rise"], ar["trim"])
            if ar and ar.get("key"):                               # GEN-4
                self._keystone(seg, 0.5 * (a + c), v1, ar["key"])
            if e.get("surround"):                                  # GEN-4
                self._surround(seg, a, c, v0, v1, ar, e["surround"])
            if e.get("hood"):
                self._hood(seg, a, c, v1, e["hood"])
        elif t == "door":
            D = e["depth"]
            self._reveals(seg, a, c, v0, v1, D, wtype, sill=False, arch=ar)
            if ar:
                pts = [(u, v, -D) for u, v in _arch_outline(a, c, v0, v1, ar["rise"])]
                o.quad(MAT_DETAIL, seg, pts, (0, 0, 1), _cell_map(e["material"], a, c, v0, v1, pts))
                if ar.get("trim"):
                    self._archivolt(seg, a, c, v1, ar["rise"], ar["trim"])
            elif e.get("transom"):                             # FAC-FP: a glazed light over the door leaf
                tr = e["transom"]
                vt = v1 - tr["h"]
                o.quad(MAT_DETAIL, seg, [(a, v0, -D), (c, v0, -D), (c, vt, -D), (a, vt, -D)], (0, 0, 1),
                       _cell(e["material"]))
                o.quad(MAT_DETAIL, seg, [(a, vt, -D), (c, vt, -D), (c, v1, -D), (a, v1, -D)], (0, 0, 1),
                       _cell(tr["glass"]))
                o.box(MAT_DETAIL, seg, a, c, vt - 0.04, vt + 0.04, -D, -D + 0.07, "ftb", _cell(tr["material"]))
                um = 0.5 * (a + c)
                o.box(MAT_DETAIL, seg, um - 0.025, um + 0.025, vt + 0.04, v1, -D, -D + 0.04, "flr",
                      _cell(tr["material"]))
            else:
                o.quad(MAT_DETAIL, seg, [(a, v0, -D), (c, v0, -D), (c, v1, -D), (a, v1, -D)], (0, 0, 1),
                       _cell(e["material"]))
            h = e.get("head")
            if h:
                o.box(MAT_DETAIL, seg, a - h["over"], c + h["over"], v1, v1 + h["h"], 0.0, h["out"], "ftblr",
                      _cell(h["material"]))
            st = e.get("step")
            if st:
                o.box(MAT_DETAIL, seg, a - st["over"], c + st["over"], v0, v0 + st["h"], -D, st["out"], "ftlr",
                      _cell(st["material"]))
        elif t in ("shop", "shop_door"):
            D = e["depth"]
            k = e.get("kick")
            self._reveals(seg, a, c, v0, v1, D, wtype, sill=k is not None)
            if e.get("frame"):                                   # FELLS-4 shopfront: modelled frame
                self._frame(seg, a, c, v0, v1, D, e["frame"], e["material"])
            else:
                o.quad(MAT_DETAIL, seg, [(a, v0, -D), (c, v0, -D), (c, v1, -D), (a, v1, -D)], (0, 0, 1),
                       _cell(e["material"]))
            if k:
                o.box(MAT_DETAIL, seg, a - k["over"], c + k["over"], v0 - k["h"], v0, -D, k["out"], "ftlr",
                      _cell(k["material"]))
        elif t == "portal":                                        # GEN-4 (DESIGN_GEN4.md 2.4)
            D = e["depth"]
            if wtype is not None:                                  # (None: _geometry, the proud parts only matter)
                self._reveals(seg, a, c, v0, v1, D, wtype, sill=False, arch=ar)
            self._portal_infill(seg, a, c, v0, v1, D, ar["rise"], e["glass"], e["frame"])
            self._voussoirs(seg, a, c, v1, ar["rise"], e["ring"])
            if ar.get("key"):
                self._keystone(seg, 0.5 * (a + c), v1, ar["key"])
        elif t == "column":
            self._column(seg, e)
        elif t == "balconette":
            self._balconette(seg, e)
        elif t == "console":
            o.box(MAT_DETAIL, seg, a, c, v1 - 0.3 * (v1 - v0), v1, 0.0, e["depth"], "ftblr", _cell(e["material"]))
            o.box(MAT_DETAIL, seg, a + 0.03, c - 0.03, v0, v1 - 0.3 * (v1 - v0), 0.0, 0.55 * e["depth"], "ftblr",
                  _cell(e["material"]))
        elif t == "balcony":
            self._balcony(seg, e)
        elif t == "oriel":
            self._oriel(seg, e)
        elif t == "stoop":
            self._stoop(seg, e)
        elif t == "shutter":
            self._shutter(seg, e)
        elif t == "cornice":
            self._cornice(seg, e)
        elif t == "band":
            o.box(MAT_DETAIL, seg, a, c, v0, v1, 0.0, e["depth"], e.get("faces", "ftblr"), _cell(e["material"]))
        elif t == "awning":
            ybot, ytop, depth, val = v0, v1, e["depth"], e.get("valance", 0.2)
            cell = _cell(e["material"])
            o.quad(MAT_DETAIL, seg, [(a, ybot, depth), (c, ybot, depth), (c, ytop, 0.02), (a, ytop, 0.02)],
                   (0.0, depth, ytop - ybot), cell, two_sided=True)
            o.quad(MAT_DETAIL, seg, [(a, ybot - val, depth), (c, ybot - val, depth), (c, ybot, depth),
                                     (a, ybot, depth)], (0, 0, 1), cell, two_sided=True)
        else:
            raise ValueError(f"unknown facade element type {t!r}")

    def _hood(self, seg, a, c, v1, hd):
        """FELLS-4 window hood on the wall over [a, c] from the window head v1: round = a half-ellipse tympanum
        (0.1 m wider than the opening each side, `rise` high, `out` proud) with a dark oculus disc and a flat cap
        board; flat = a capped board."""
        o = self.out
        cell, out = _cell(hd["material"]), hd["out"]
        a, c = a - 0.1, c + 0.1
        o.box(MAT_DETAIL, seg, a - 0.03, c + 0.03, v1, v1 + 0.06, 0.0, out + 0.02, "ftblr", cell)     # cap board
        if hd["kind"] == "flat":
            o.box(MAT_DETAIL, seg, a, c, v1 + 0.06, v1 + hd["rise"], 0.0, out, "ftblr", cell)
            return
        uc, R, H = 0.5 * (a + c), 0.5 * (c - a), hd["rise"] - 0.06
        base = v1 + 0.06
        P = [(uc + R * math.cos(t), base + H * math.sin(t)) for t in np.linspace(0.0, math.pi, 17)]
        o.quad(MAT_DETAIL, seg, [(u, v, out) for u, v in P], (0, 0, 1), [cell[0]] * len(P))      # tympanum (convex)
        for (pu, pv), (qu, qv) in zip(P[:-1], P[1:]):                                          # its curved edge
            ln = max(math.hypot(qv - pv, pu - qu), 1e-9)
            o.quad(MAT_DETAIL, seg, [(pu, pv, 0.0), (pu, pv, out), (qu, qv, out), (qu, qv, 0.0)],
                   ((qv - pv) / ln, (pu - qu) / ln, 0), cell)
        if hd.get("oculus"):
            r, cy = 0.32 * min(R, H), base + 0.45 * H
            Q = [(uc + r * math.cos(t), cy + r * math.sin(t), out + 0.004) for t in np.linspace(0.0, 2 * math.pi, 17)[:-1]]
            oc = _cell(hd["oculus"])
            o.quad(MAT_DETAIL, seg, Q, (0, 0, 1), [oc[0]] * len(Q))

    def _reveals(self, seg, a, c, v0, v1, D, wtype, sill=True, arch=None):
        wm = wall_mat(wtype)
        ru, rv = FT.ALL_WALLS[wtype][3]

        def uv(pts):
            return [((p[0] - p[2]) / ru, p[1] / rv) for p in pts]
        o = self.out
        if arch:                                                   # DEMO-29: straight sides up to the spring, then
            uc, cy, R, vs, th = _arch_geom(a, c, v1, arch["rise"])  # the curved head (intrados) with full depth
            for pts, n in (([(a, v0, 0), (a, v0, -D), (a, vs, -D), (a, vs, 0)], (1, 0, 0)),
                           ([(c, v0, -D), (c, v0, 0), (c, vs, 0), (c, vs, -D)], (-1, 0, 0))):
                o.quad(wm, seg, pts, n, uv(pts))
            P = _arc(uc, cy, R, th)
            for (pu, pv), (qu, qv) in zip(P[:-1], P[1:]):
                mu, mv = 0.5 * (pu + qu), 0.5 * (pv + qv)
                ln = math.hypot(uc - mu, cy - mv)
                pts = [(pu, pv, 0), (pu, pv, -D), (qu, qv, -D), (qu, qv, 0)]
                o.quad(wm, seg, pts, ((uc - mu) / ln, (cy - mv) / ln, 0), uv(pts))
        else:
            for pts, n in (([(a, v0, 0), (a, v0, -D), (a, v1, -D), (a, v1, 0)], (1, 0, 0)),
                           ([(c, v0, -D), (c, v0, 0), (c, v1, 0), (c, v1, -D)], (-1, 0, 0)),
                           ([(a, v1, 0), (a, v1, -D), (c, v1, -D), (c, v1, 0)], (0, -1, 0))):
                o.quad(wm, seg, pts, n, uv(pts))
        if not sill:
            pts = [(a, v0, -D), (a, v0, 0), (c, v0, 0), (c, v0, -D)]
            o.quad(wm, seg, pts, (0, 1, 0), uv(pts))

    def _frame(self, seg, a, c, v0, v1, D, fr, glass, arch=None):
        """Modelled frame: ring proud of the glass, inner sides, mullion/transom, glass pane behind."""
        if arch:
            return self._frame_arched(seg, a, c, v0, v1, D, fr, glass, arch["rise"])
        o = self.out
        fm = _cell(fr["material"])
        fw, fd = fr.get("width", 0.065), fr.get("depth", 0.06)
        wf = -D + fd
        ms = fr.get("mullions")
        if ms:                                                   # DEMO-20 band window: one glass panel per bay
            edges = [a] + list(ms) + [c]
            for p0, p1 in zip(edges[:-1], edges[1:]):
                o.quad(MAT_DETAIL, seg, [(p0, v0, -D), (p1, v0, -D), (p1, v1, -D), (p0, v1, -D)], (0, 0, 1),
                       _cell(glass))
        else:
            o.quad(MAT_DETAIL, seg, [(a, v0, -D), (c, v0, -D), (c, v1, -D), (a, v1, -D)], (0, 0, 1), _cell(glass))
        ai, ci, v0i, v1i = a + fw, c - fw, v0 + fw, v1 - fw
        for u0, u1, w0, w1 in ((a, ai, v0, v1), (ci, c, v0, v1), (ai, ci, v1i, v1), (ai, ci, v0, v0i)):
            o.quad(MAT_DETAIL, seg, [(u0, w0, wf), (u1, w0, wf), (u1, w1, wf), (u0, w1, wf)], (0, 0, 1), fm)
        if fr.get("sides", True):
            o.quad(MAT_DETAIL, seg, [(ai, v0i, -D), (ai, v0i, wf), (ai, v1i, wf), (ai, v1i, -D)], (1, 0, 0), fm)
            o.quad(MAT_DETAIL, seg, [(ci, v0i, wf), (ci, v0i, -D), (ci, v1i, -D), (ci, v1i, wf)], (-1, 0, 0), fm)
            o.quad(MAT_DETAIL, seg, [(ai, v1i, -D), (ai, v1i, wf), (ci, v1i, wf), (ci, v1i, -D)], (0, -1, 0), fm)
            o.quad(MAT_DETAIL, seg, [(ai, v0i, wf), (ai, v0i, -D), (ci, v0i, -D), (ci, v0i, wf)], (0, 1, 0), fm)
        wm_ = -D + fd * 0.7
        if fr.get("mullion"):
            m = 0.5 * (a + c)
            o.quad(MAT_DETAIL, seg, [(m - 0.03, v0i, wm_), (m + 0.03, v0i, wm_), (m + 0.03, v1i, wm_),
                                     (m - 0.03, v1i, wm_)], (0, 0, 1), fm)
        for m in ms or ():
            h = 0.5 * BAND_MULLION_W
            o.quad(MAT_DETAIL, seg, [(m - h, v0i, wf), (m + h, v0i, wf), (m + h, v1i, wf), (m - h, v1i, wf)], (0, 0, 1),
                   fm)
        if fr.get("transom") is not None:
            t = v0 + (v1 - v0) * fr["transom"]
            o.quad(MAT_DETAIL, seg, [(ai, t - 0.03, wm_), (ci, t - 0.03, wm_), (ci, t + 0.03, wm_),
                                     (ai, t + 0.03, wm_)], (0, 0, 1), fm)

    def _frame_arched(self, seg, a, c, v0, v1, D, fr, glass, rise):
        """DEMO-29: the modelled frame of an arched opening: glass under the whole arch, the ring following the arch
        (outer radius R, inner R - frame width) with closed inner sides, a transom at the spring (fanlight) and the
        mullion below it."""
        o = self.out
        fm = _cell(fr["material"])
        fw, fd = fr.get("width", 0.065), fr.get("depth", 0.06)
        wf = -D + fd
        wm_ = -D + fd * 0.7
        uc, cy, R, vs, th = _arch_geom(a, c, v1, rise)
        pts = [(u, v, -D) for u, v in _arch_outline(a, c, v0, v1, rise)]
        o.quad(MAT_DETAIL, seg, pts, (0, 0, 1), _cell_map(glass, a, c, v0, v1, pts))
        ai, ci, v0i = a + fw, c - fw, v0 + fw
        for u0, u1, w0, w1 in ((a, ai, v0, vs), (ci, c, v0, vs), (ai, ci, v0, v0i)):
            o.quad(MAT_DETAIL, seg, [(u0, w0, wf), (u1, w0, wf), (u1, w1, wf), (u0, w1, wf)], (0, 0, 1), fm)
        P, Q = _arc(uc, cy, R, th), _arc(uc, cy, max(R - fw, 1e-3), th)
        for i in range(len(P) - 1):
            o.quad(MAT_DETAIL, seg, [(P[i][0], P[i][1], wf), (P[i + 1][0], P[i + 1][1], wf),
                                     (Q[i + 1][0], Q[i + 1][1], wf), (Q[i][0], Q[i][1], wf)], (0, 0, 1), fm)
        if fr.get("sides", True):
            o.quad(MAT_DETAIL, seg, [(ai, v0i, -D), (ai, v0i, wf), (ai, vs, wf), (ai, vs, -D)], (1, 0, 0), fm)
            o.quad(MAT_DETAIL, seg, [(ci, v0i, wf), (ci, v0i, -D), (ci, vs, -D), (ci, vs, wf)], (-1, 0, 0), fm)
            o.quad(MAT_DETAIL, seg, [(ai, v0i, wf), (ai, v0i, -D), (ci, v0i, -D), (ci, v0i, wf)], (0, 1, 0), fm)
            for i in range(len(Q) - 1):
                mu, mv = 0.5 * (Q[i][0] + Q[i + 1][0]), 0.5 * (Q[i][1] + Q[i + 1][1])
                ln = max(math.hypot(uc - mu, cy - mv), 1e-9)
                o.quad(MAT_DETAIL, seg, [(Q[i][0], Q[i][1], wf), (Q[i][0], Q[i][1], -D),
                                         (Q[i + 1][0], Q[i + 1][1], -D), (Q[i + 1][0], Q[i + 1][1], wf)],
                       ((uc - mu) / ln, (cy - mv) / ln, 0), fm)
        t = vs if rise >= 0.2 or fr.get("transom") is not None else None
        if t is not None and t - 0.03 > v0i + 0.2:
            o.quad(MAT_DETAIL, seg, [(ai, t - 0.03, wm_), (ci, t - 0.03, wm_), (ci, t + 0.03, wm_),
                                     (ai, t + 0.03, wm_)], (0, 0, 1), fm)
        if fr.get("mullion"):
            m = uc
            top = t if t is not None else vs
            o.quad(MAT_DETAIL, seg, [(m - 0.03, v0i, wm_), (m + 0.03, v0i, wm_), (m + 0.03, top, wm_),
                                     (m - 0.03, top, wm_)], (0, 0, 1), fm)

    def _archivolt(self, seg, a, c, v1, rise, trim):
        """DEMO-29: a band of trim following the arch (the lintel / door head of an arched opening): front face, outer
        (extrados) and inner faces and the two end faces, `out` proud of the wall, `h` wide."""
        o = self.out
        cm = _cell(trim["material"])
        h, out = trim["h"], trim["out"]
        uc, cy, R, vs, th = _arch_geom(a, c, v1, rise)
        P, Q = _arc(uc, cy, R, th), _arc(uc, cy, R + h, th)
        for i in range(len(P) - 1):
            o.quad(MAT_DETAIL, seg, [(P[i][0], P[i][1], out), (P[i + 1][0], P[i + 1][1], out),
                                     (Q[i + 1][0], Q[i + 1][1], out), (Q[i][0], Q[i][1], out)], (0, 0, 1), cm)
            for A_, sgn in ((P, 1.0), (Q, -1.0)):             # intrados faces the centre, extrados away from it
                mu, mv = 0.5 * (A_[i][0] + A_[i + 1][0]), 0.5 * (A_[i][1] + A_[i + 1][1])
                ln = max(math.hypot(uc - mu, cy - mv), 1e-9)
                o.quad(MAT_DETAIL, seg, [(A_[i][0], A_[i][1], 0.0), (A_[i][0], A_[i][1], out),
                                         (A_[i + 1][0], A_[i + 1][1], out), (A_[i + 1][0], A_[i + 1][1], 0.0)],
                       (sgn * (uc - mu) / ln, sgn * (cy - mv) / ln, 0), cm)
        for i, j in ((0, 1), (len(P) - 1, len(P) - 2)):        # end faces at the springs
            du, dv = P[i][0] - P[j][0], P[i][1] - P[j][1]
            ln = max(math.hypot(du, dv), 1e-9)
            o.quad(MAT_DETAIL, seg, [(P[i][0], P[i][1], 0.0), (P[i][0], P[i][1], out), (Q[i][0], Q[i][1], out),
                                     (Q[i][0], Q[i][1], 0.0)], (du / ln, dv / ln, 0), cm)

    # -- GEN-4 builders (DESIGN_GEN4.md 2.4): drawn from the record only ----------------------------------------------
    def _portal_infill(self, seg, a, c, v0, v1, D, rise, glass, fr):
        """GEN-4: the glazed infill of a portal: glass under the whole arch at the reveal's depth, a frame along the
        jambs, sill and arch, mullions up to the arch and transoms across it (chords above the spring)."""
        o = self.out
        fm = _cell(fr["material"])
        fw = fr["width"]
        wf = -D + 0.07
        uc, cy, R, vs, th = _arch_geom(a, c, v1, rise)
        pts = [(u, v, -D) for u, v in _arch_outline(a, c, v0, v1, rise)]
        o.quad(MAT_DETAIL, seg, pts, (0, 0, 1), _cell_map(glass, a, c, v0, v1, pts))
        for u0, u1, w0, w1 in ((a, a + fw, v0, vs), (c - fw, c, v0, vs), (a, c, v0, v0 + fw)):
            o.quad(MAT_DETAIL, seg, [(u0, w0, wf), (u1, w0, wf), (u1, w1, wf), (u0, w1, wf)], (0, 0, 1), fm)
        P, Q = _arc(uc, cy, R, th), _arc(uc, cy, max(R - fw, 1e-3), th)
        for i in range(len(P) - 1):
            o.quad(MAT_DETAIL, seg, [(P[i][0], P[i][1], wf), (P[i + 1][0], P[i + 1][1], wf),
                                     (Q[i + 1][0], Q[i + 1][1], wf), (Q[i][0], Q[i][1], wf)], (0, 0, 1), fm)

        def ytop(u):
            return cy + math.sqrt(max(R * R - (u - uc) ** 2, 0.0)) if u > a and u < c else vs
        for m in fr["mullions"]:
            top = min(ytop(m - 0.5 * fw), ytop(m + 0.5 * fw), v1) - 0.5 * fw
            if top > v0 + fw:
                o.quad(MAT_DETAIL, seg, [(m - 0.5 * fw, v0, wf), (m + 0.5 * fw, v0, wf), (m + 0.5 * fw, top, wf),
                                         (m - 0.5 * fw, top, wf)], (0, 0, 1), fm)
        for t in fr["transoms"]:
            hw = 0.5 * (c - a) if t <= vs else math.sqrt(max(R * R - (t - cy) ** 2, 0.0))
            x0, x1 = max(a, uc - hw) + fw, min(c, uc + hw) - fw
            if x1 - x0 > 0.2:
                o.quad(MAT_DETAIL, seg, [(x0, t - 0.5 * fw, wf), (x1, t - 0.5 * fw, wf), (x1, t + 0.5 * fw, wf),
                                         (x0, t + 0.5 * fw, wf)], (0, 0, 1), fm)

    def _voussoirs(self, seg, a, c, v1, rise, ring):
        """GEN-4: the portal's ring of radiating voussoirs: n blocks between the arch radius R and R + h with 1 cm
        joints, proud by `out` (every other block 2.5 cm more): front, intrados, extrados and both radial faces."""
        o = self.out
        cm = _cell(ring["material"])
        h, n = ring["h"], ring["n"]
        uc, cy, R, vs, th = _arch_geom(a, c, v1, rise)
        t0, t1 = th[0], th[-1]
        jt = 0.005 / (R + 0.5 * h)
        for j in range(n):
            pa = t0 + (t1 - t0) * j / n - (jt if j > 0 else 0.0)
            pb = t0 + (t1 - t0) * (j + 1) / n + (jt if j < n - 1 else 0.0)
            out = ring["out"] + (0.025 if (j - n // 2) % 2 == 0 else 0.0)
            I0, I1 = (uc + R * math.cos(pa), cy + R * math.sin(pa)), (uc + R * math.cos(pb), cy + R * math.sin(pb))
            X0 = (uc + (R + h) * math.cos(pa), cy + (R + h) * math.sin(pa))
            X1 = (uc + (R + h) * math.cos(pb), cy + (R + h) * math.sin(pb))
            o.quad(MAT_DETAIL, seg, [(*I0, out), (*I1, out), (*X1, out), (*X0, out)], (0, 0, 1), cm)
            pm = 0.5 * (pa + pb)
            o.quad(MAT_DETAIL, seg, [(*I0, 0.0), (*I0, out), (*I1, out), (*I1, 0.0)],
                   (-math.cos(pm), -math.sin(pm), 0), cm)
            o.quad(MAT_DETAIL, seg, [(*X0, 0.0), (*X0, out), (*X1, out), (*X1, 0.0)],
                   (math.cos(pm), math.sin(pm), 0), cm)
            o.quad(MAT_DETAIL, seg, [(*I0, 0.0), (*I0, out), (*X0, out), (*X0, 0.0)],
                   (-math.sin(pa), math.cos(pa), 0), cm)
            o.quad(MAT_DETAIL, seg, [(*I1, 0.0), (*I1, out), (*X1, out), (*X1, 0.0)],
                   (math.sin(pb), -math.cos(pb), 0), cm)

    def _keystone(self, seg, uc, v1, key):
        """GEN-4: a keystone block at an arch crown, from 6 cm under the crown up `h`, `out` proud."""
        self.out.box(MAT_DETAIL, seg, uc - 0.5 * key["w"], uc + 0.5 * key["w"], v1 - 0.06, v1 - 0.06 + key["h"],
                     0.0, key["out"], "ftblr", _cell(key["material"]))

    def _surround(self, seg, a, c, v0, v1, ar, sr):
        """GEN-4: an aedicule round a window: two pilasters from the sill up, a head band over the window (and its
        archivolt and keystone) and a low triangular pediment on it."""
        o = self.out
        cm = _cell(sr["material"])
        w, out, hh, ped = sr["w"], sr["out"], sr["head"], sr["ped"]
        base = v1
        if ar and ar.get("trim"):
            base = v1 + ar["trim"]["h"] + 0.02
        if ar and ar.get("key"):
            base = max(base, v1 - 0.06 + ar["key"]["h"] + 0.01)
        la, rc = a - 0.08 - w, c + 0.08 + w
        o.box(MAT_DETAIL, seg, la, a - 0.08, v0 - 0.07, base, 0.0, out, "fblr", cm)
        o.box(MAT_DETAIL, seg, c + 0.08, rc, v0 - 0.07, base, 0.0, out, "fblr", cm)
        L, Rr = la - 0.05, rc + 0.05
        wp = out + 0.03
        o.box(MAT_DETAIL, seg, L, Rr, base, base + hh, 0.0, wp, "ftblr", cm)
        if ped > 0:
            hb, um = base + hh, 0.5 * (L + Rr)
            o.quad(MAT_DETAIL, seg, [(L, hb, wp), (Rr, hb, wp), (um, hb + ped, wp)], (0, 0, 1), cm[:3])
            ln = math.hypot(ped, um - L)
            o.quad(MAT_DETAIL, seg, [(L, hb, 0.0), (L, hb, wp), (um, hb + ped, wp), (um, hb + ped, 0.0)],
                   (-ped / ln, (um - L) / ln, 0), cm)
            o.quad(MAT_DETAIL, seg, [(um, hb + ped, 0.0), (um, hb + ped, wp), (Rr, hb, wp), (Rr, hb, 0.0)],
                   (ped / ln, (Rr - um) / ln, 0), cm)

    def _column(self, seg, e):
        """GEN-4: a free-standing round column `gap` in front of the wall: square plinth, torus, a slightly tapered
        12-sided shaft, a flaring echinus and a square abacus (all closed boxes / frusta)."""
        o = self.out
        (a, c), (vb, vt) = e["u"], e["v"]
        D = c - a
        r, uc = 0.5 * D, 0.5 * (a + c)
        wc = e["gap"] + r
        cm = _cell(e["material"])
        bh, ch = e["base"], e["cap"]
        ang = [2.0 * math.pi * k / 12 for k in range(12)]

        def frustum(r0, r1, z0, z1):
            sl = (r0 - r1) / max(z1 - z0, 1e-6)
            for k in range(12):
                p, q = ang[k], ang[(k + 1) % 12]
                m = 0.5 * (p + q) if k < 11 else p + math.pi / 12
                o.quad(MAT_DETAIL, seg, [(uc + r0 * math.cos(p), z0, wc + r0 * math.sin(p)),
                                         (uc + r0 * math.cos(q), z0, wc + r0 * math.sin(q)),
                                         (uc + r1 * math.cos(q), z1, wc + r1 * math.sin(q)),
                                         (uc + r1 * math.cos(p), z1, wc + r1 * math.sin(p))],
                       (math.cos(m), sl, math.sin(m)), cm)

        def block(hw, z0, z1):
            o.box(MAT_DETAIL, seg, uc - hw, uc + hw, z0, z1, wc - hw, wc + hw, "ftblr", cm)
            o.quad(MAT_DETAIL, seg, [(uc - hw, z0, wc - hw), (uc + hw, z0, wc - hw), (uc + hw, z1, wc - hw),
                                     (uc - hw, z1, wc - hw)], (0, 0, -1), cm)
        block(1.3 * r, vb, vb + 0.45 * bh)
        frustum(1.15 * r, 1.05 * r, vb + 0.45 * bh, vb + bh)
        frustum(r, 0.88 * r, vb + bh, vt - ch)
        frustum(0.88 * r, 1.2 * r, vt - ch, vt - 0.4 * ch)
        block(1.3 * r, vt - 0.4 * ch, vt)

    def _balconette(self, seg, e):
        """GEN-4: a thin iron balconette: top and bottom rails along the front, returns to the wall at both ends and
        balusters about every `spacing` (front face only; fix round: triangle budget)."""
        o = self.out
        (a, c), (vb, vt) = e["u"], e["v"]
        d, cm = e["depth"], _cell(e["material"])
        o.box(MAT_DETAIL, seg, a, c, vt - 0.04, vt, d - 0.045, d, "ftblr", cm)
        o.box(MAT_DETAIL, seg, a, c, vb, vb + 0.035, d - 0.035, d, "ftlr", cm)
        for u0, u1 in ((a, a + 0.03), (c - 0.03, c)):
            o.box(MAT_DETAIL, seg, u0, u1, vt - 0.04, vt, 0.0, d - 0.045, "tblr", cm)
            o.box(MAT_DETAIL, seg, u0, u1, vb + 0.035, vt - 0.04, 0.5 * d - 0.008, 0.5 * d + 0.008, "flr", cm)
        n = max(2, int(round((c - a) / e["spacing"])))
        for j in range(n + 1):
            u = min(max(a + (c - a) * j / n, a + 0.008), c - 0.008)
            o.box(MAT_DETAIL, seg, u - 0.008, u + 0.008, vb + 0.035, vt - 0.04, d - 0.03, d - 0.014, "f", cm)

    def _oriel(self, seg, e):
        """DEMO-29: a closed oriel body in front of the wall: faces in the oriel's wall material with one recessed
        window per face and storey (reveals, glass, frame ring; a round oriel gets a glass band per facet), soffit and
        a cap overhanging by ORIEL_CAP[0]."""
        o = self.out
        (u0, u1), (vb, vt) = e["u"], e["v"]
        d, shape = e["depth"], e["shape"]
        mat = e["material"]
        wm = wall_mat(mat)
        ru, rv = FT.WALL_TYPES[mat][3]
        fm, gl, cap = _cell(e["frame"]), e["glass"], _cell(e["cap"])
        wins = [tuple(w) for w in e.get("windows", [])]
        plan = _plan_pts(u0, u1, d, shape)
        rd = ORIEL_REVEAL

        def at(p, t, n, s, v, inset=0.0):
            return (p[0] + t[0] * s - n[0] * inset, v, p[1] + t[1] * s - n[1] * inset)

        def wall_quad(p, t, n, s0, s1, a, b):
            if s1 - s0 < 1e-4 or b - a < 1e-4:
                return
            pts = [at(p, t, n, s0, a), at(p, t, n, s1, a), at(p, t, n, s1, b), at(p, t, n, s0, b)]
            o.quad(wm, seg, pts, (n[0], 0.0, n[1]), [(s / ru, v / rv) for s, v in ((s0, a), (s1, a), (s1, b), (s0, b))])

        for p, t, n, L in _edges(plan):
            nl = (n[0], 0.0, n[1])
            if shape == "round" or L < 0.7:              # glass band across the facet (round) or a plain face
                s0, s1 = 0.0, L
            else:
                s0 = max(0.15, 0.5 * (L - 1.6))
                s1 = L - s0
            cuts = sorted(wins) if (shape == "round" or L >= 0.7) else []
            vprev = vb
            for a, b in cuts:                            # wall between the windows, full face width
                wall_quad(p, t, n, 0.0, L, vprev, a)
                if s0 > 0:
                    wall_quad(p, t, n, 0.0, s0, a, b)
                    wall_quad(p, t, n, s1, L, a, b)
                vprev = b
                ins = rd if shape != "round" else 0.5 * rd
                g = [at(p, t, n, s0, a, ins), at(p, t, n, s1, a, ins), at(p, t, n, s1, b, ins), at(p, t, n, s0, b, ins)]
                o.quad(MAT_DETAIL, seg, g, nl, _cell(gl))
                for (sa, va), (sb, vb_), rn in (((s0, b), (s1, b), (0.0, -1.0, 0.0)),      # head, faces down
                                                ((s1, a), (s0, a), (0.0, 1.0, 0.0))):      # sill, faces up
                    q = [at(p, t, n, sa, va), at(p, t, n, sb, vb_), at(p, t, n, sb, vb_, ins), at(p, t, n, sa, va, ins)]
                    o.quad(wm, seg, q, rn, [(x[0] / ru, x[1] / rv) for x in q])
                if s0 > 0:                               # side reveals and a frame ring proud of the glass
                    for sx, sgn in ((s0, 1.0), (s1, -1.0)):
                        q = [at(p, t, n, sx, a), at(p, t, n, sx, a, ins), at(p, t, n, sx, b, ins), at(p, t, n, sx, b)]
                        o.quad(wm, seg, q, (sgn * t[0], 0.0, sgn * t[1]), [(x[2] / ru, x[1] / rv) for x in q])
                    fw, wf = 0.05, ins - 0.03
                    for fa, fb, ga, gb in ((s0, s0 + fw, a, b), (s1 - fw, s1, a, b), (s0, s1, a, a + fw),
                                           (s0, s1, b - fw, b)):
                        o.quad(MAT_DETAIL, seg, [at(p, t, n, fa, ga, wf), at(p, t, n, fb, ga, wf),
                                                 at(p, t, n, fb, gb, wf), at(p, t, n, fa, gb, wf)], nl, fm)
                else:                                    # round: a thin bar at each facet edge
                    for fa, fb in ((0.0, min(0.03, L / 4)), (L - min(0.03, L / 4), L)):
                        o.quad(MAT_DETAIL, seg, [at(p, t, n, fa, a, 0.005), at(p, t, n, fb, a, 0.005),
                                                 at(p, t, n, fb, b, 0.005), at(p, t, n, fa, b, 0.005)], nl, fm)
            wall_quad(p, t, n, 0.0, L, vprev, vt)
        soff = [(u, vb, w) for u, w in plan]
        o.quad(wm, seg, soff, (0.0, -1.0, 0.0), [(x[0] / ru, x[2] / rv) for x in soff])
        co, ct = ORIEL_CAP
        cp = _plan_pts(u0 - co, u1 + co, d + co, shape)
        uvc = [cap[0]] * len(cp)
        o.quad(MAT_DETAIL, seg, [(u, vt + ct, w) for u, w in cp], (0.0, 1.0, 0.0), uvc)
        o.quad(MAT_DETAIL, seg, [(u, vt, w) for u, w in cp], (0.0, -1.0, 0.0), uvc)
        for p, t, n, L in _edges(cp):
            o.quad(MAT_DETAIL, seg, [at(p, t, n, 0.0, vt), at(p, t, n, L, vt), at(p, t, n, L, vt + ct),
                                     at(p, t, n, 0.0, vt + ct)], (n[0], 0.0, n[1]), cap)

    def _balcony(self, seg, e):
        (u0, u1), (zb, z) = e["u"], e["v"]
        depth, kind, h = e["depth"], e.get("kind", "slab"), z + e.get("rail_h", 1.05)
        o = self.out
        rail = _cell(e["rail"])
        if e.get("shape") == "round":                              # DEMO-29: half-ellipse slab, curved railing
            plan = _plan_pts(u0, u1, depth, "round")
            sm = _cell(e["material"])
            o.quad(MAT_DETAIL, seg, [(u, z, w) for u, w in plan], (0.0, 1.0, 0.0), [sm[0]] * len(plan))
            o.quad(MAT_DETAIL, seg, [(u, zb, w) for u, w in plan], (0.0, -1.0, 0.0), [sm[0]] * len(plan))
            rp = _plan_pts(u0 + 0.03, u1 - 0.03, depth - 0.03, "round")
            for (p, t, n, L), (rq, rt, rn, RL) in zip(_edges(plan), _edges(rp)):
                o.quad(MAT_DETAIL, seg, [(p[0], zb, p[1]), (p[0] + t[0] * L, zb, p[1] + t[1] * L),
                                         (p[0] + t[0] * L, z, p[1] + t[1] * L), (p[0], z, p[1])],
                       (n[0], 0.0, n[1]), sm)
                o.quad(MAT_DETAIL, seg, [(rq[0], z, rq[1]), (rq[0] + rt[0] * RL, z, rq[1] + rt[1] * RL),
                                         (rq[0] + rt[0] * RL, h, rq[1] + rt[1] * RL), (rq[0], h, rq[1])],
                       (rn[0], 0.0, rn[1]), rail, two_sided=True)
            return
        o.box(MAT_DETAIL, seg, u0, u1, zb, z + (0.02 if kind == "french" else 0.0), 0.0, depth, "ftblr",
              _cell(e["material"]))
        if kind == "french":
            o.quad(MAT_DETAIL, seg, [(u0, z + 0.02, depth - 0.02), (u1, z + 0.02, depth - 0.02),
                                     (u1, h, depth - 0.02), (u0, h, depth - 0.02)], (0, 0, 1), rail, two_sided=True)
            return
        wr = depth - 0.03
        o.quad(MAT_DETAIL, seg, [(u0, z, wr), (u1, z, wr), (u1, h, wr), (u0, h, wr)], (0, 0, 1), rail, two_sided=True)
        o.quad(MAT_DETAIL, seg, [(u0 + 0.03, z, 0.0), (u0 + 0.03, z, wr), (u0 + 0.03, h, wr), (u0 + 0.03, h, 0.0)],
               (-1, 0, 0), rail, two_sided=True)
        o.quad(MAT_DETAIL, seg, [(u1 - 0.03, z, wr), (u1 - 0.03, z, 0.0), (u1 - 0.03, h, 0.0), (u1 - 0.03, h, wr)],
               (1, 0, 0), rail, two_sided=True)

    def _wall_pieces(self, seg, holes, wtype, extra=(), zones=None, fills=(), u_spans=None):
        """F2: the released wall region minus the openings. Per horizontal band (between opening edges) the parts
        where the band is a full rectangle of the region are emitted as rectangles cut at the openings; the rest
        (gables, steps, slanted edges) as the released triangles clipped to the band. Every vertex is mapped through
        a released triangle that contains it, so the wall stays exactly where it was. DEMO-20: with storey zones the
        bands are also split at the zone edges and each band takes its zone's material. FAC-FP: with u spans the
        pieces are further split at the span edges and take the span's material; a storey zone wins over a span."""
        ru, rv = FT.ALL_WALLS[wtype][3]
        wm = wall_mat(wtype)
        reg = seg.region
        own = list(holes)
        holes = own + [h for h in extra if h[0] < reg.u1 and h[1] > reg.u0]   # openings of a coplanar neighbour
        vs = sorted({h[2] for h in holes} | {h[3] for h in holes} | {reg.v0, reg.v1} |
                    ({v for z in zones for v in z["v"]} if zones else set()))
        vs = [v for v in vs if reg.v0 <= v <= reg.v1]
        d = self.out.m[wm]
        nrm = seg.world_n(0, 0, 1)
        acc = self.areas[self._fid]
        acc[1] += sum((h[1] - h[0]) * (h[3] - h[2]) for h in own)
        if fills:                                                 # DEMO-29: spandrels are wall, not opening
            acc[1] -= sum(abs(_area(p)) for p in fills)

        cuts = sorted({float(u) for sp in u_spans for u in sp["u"]}) if u_spans else []

        def emit(poly, A=None):
            nonlocal d, ru, rv
            if not cuts:
                return emit_one(poly, A)
            edges = [-1e9] + cuts + [1e9]
            for u0, u1 in zip(edges, edges[1:]):
                part = _clip(_clip(list(poly), 0, u0, True), 0, u1, False)
                if len(part) < 3 or abs(_area(part)) < 1e-7:
                    continue
                um, vm = (sum(p[i] for p in part) / len(part) for i in (0, 1))
                m = (zones and _zone_mat(zones, vm, None)) or _span_mat(u_spans, um, wtype)
                ru, rv = FT.ALL_WALLS[m][3]
                d = self.out.m[wall_mat(m)]
                emit_one(part, A)

        def emit_one(poly, A=None):
            if len(poly) < 3 or abs(_area(poly)) < 1e-7:
                return
            acc[0] += abs(_area(poly))
            P2 = np.asarray(poly, np.float64)
            if A is None:
                X = self._lift(seg, P2)
            else:
                X = np.c_[P2, np.ones(len(P2))] @ A.T
            b0 = len(d["P"])
            d["P"].extend(map(tuple, X))
            d["N"].extend([nrm] * len(poly))
            d["UV"].extend(((u + seg.phase) / ru, v / rv) for u, v in poly)
            for k in range(1, len(poly) - 1):
                d["T"].append((b0, b0 + k, b0 + k + 1))

        for va, vb in zip(vs[:-1], vs[1:]):
            if vb - va < 1e-6:
                continue
            if zones:                                            # DEMO-20: this band's material
                zt = _zone_mat(zones, 0.5 * (va + vb), wtype)
                ru, rv = FT.ALL_WALLS[zt][3]
                d = self.out.m[wall_mat(zt)]
            hs = [(h[0], h[1]) for h in holes if h[2] <= va + 1e-9 and h[3] >= vb - 1e-9]
            spans = reg.band_spans(va, vb, min_len=1e-3)
            for a, b in spans:                                   # full rectangles minus openings
                cur = a
                for c, e in sorted(hs):
                    if e <= cur or c >= b:
                        continue
                    if c > cur:
                        emit([(cur, va), (c, va), (c, vb), (cur, vb)])
                    cur = max(cur, e)
                if b > cur:
                    emit([(cur, va), (b, va), (b, vb), (cur, vb)])
            excl = _merge(list(spans) + hs, tol=0.0)
            gaps, cur = [], -1e9
            for a, b in excl:
                if a > cur:
                    gaps.append((cur, a))
                cur = max(cur, b)
            gaps.append((cur, 1e9))
            cand = np.nonzero((reg.lo[:, 1] < vb) & (reg.hi[:, 1] > va))[0]
            for ti in cand:                                       # the rest: released triangles clipped to the band
                poly = _clip(_clip(list(reg.tl[ti]), 1, va, True), 1, vb, False)
                if len(poly) < 3:
                    continue
                A = _affine(seg, ti)
                lo_u, hi_u = min(p[0] for p in poly), max(p[0] for p in poly)
                for g0, g1 in gaps:
                    if g1 <= lo_u or g0 >= hi_u:
                        continue
                    emit(_clip(_clip(poly, 0, g0, True), 0, g1, False), A)
        for poly in fills:                                        # DEMO-29 arch spandrels, lifted like the rest
            zt = _zone_mat(zones, sum(p[1] for p in poly) / len(poly), wtype) if zones else wtype
            ru, rv = FT.ALL_WALLS[zt][3]
            d = self.out.m[wall_mat(zt)]
            emit(poly)

    @classmethod
    def _uses_extra_cells(cls, x, cells=FT.EXTRA_CELLS):
        if isinstance(x, dict):
            return any(cls._uses_extra_cells(v, cells) for v in x.values())
        if isinstance(x, list):
            return any(cls._uses_extra_cells(v, cells) for v in x)
        return isinstance(x, str) and x in cells

    def _lift(self, seg, P2):
        """(k,2) region points -> (k,3) world, through a released triangle containing each point (ideal plane if
        none does, e.g. on an edge within rounding)."""
        X = np.array([seg.world(u, v, 0.0) for u, v in P2])
        t = seg.region.t
        for k, (u, v) in enumerate(P2):
            for ti in np.nonzero((seg.region.lo[:, 0] <= u + 1e-6) & (seg.region.hi[:, 0] >= u - 1e-6) &
                                 (seg.region.lo[:, 1] <= v + 1e-6) & (seg.region.hi[:, 1] >= v - 1e-6))[0]:
                a, b, c = t[ti]
                den = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
                l1 = ((u - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (v - a[1])) / den
                l2 = ((b[0] - a[0]) * (v - a[1]) - (u - a[0]) * (b[1] - a[1])) / den
                if l1 >= -1e-7 and l2 >= -1e-7 and l1 + l2 <= 1 + 1e-7:
                    X[k] = _affine(seg, ti) @ np.array([u, v, 1.0])
                    break
        return X

    # -- textures ---------------------------------------------------------------------------------------------------
    def material_info(self, name):
        if self.roof_colour is not None and self.roof_colour.owns(name):   # CV-9: flat colour, no texture set
            return self.roof_colour.info(name)
        if self.matlib is not None and self.matlib.owns(name):        # TEX-1
            return self.matlib.material_info(name)
        if name == MAT_DETAIL:
            return {"colour": [0.4, 0.4, 0.4], "roughness": 1.0, "metallic": 0.0}
        if name == MAT_ROOF:
            s = self.tex.get("roof_tile_dark")
            return {"colour": [0.12, 0.1, 0.09], "roughness": 0.8, "metallic": 0.0,
                    "set": "roof_tile_dark" if s else None, "repeat": tuple(s["repeat_m"]) if s and s["repeat_m"]
                    else (2.9, 2.9)}
        kind, col, _, rep = FT.ALL_WALLS[name[len("o3e_v_gen_wall_"):]]
        lin = [round((c / 255.0) ** 2.2, 4) for c in col]
        return {"colour": lin, "roughness": 0.3 if kind == "glass" else 0.85 if kind == "concrete" else 0.9,
                "metallic": 0.0}

    def write_maps(self, name, out_dir, pkg_dir):
        """Write the textures of one generated material (shared files once) -> {stage field: package path}."""
        from PIL import Image
        if self.roof_colour is not None and self.roof_colour.owns(name):   # CV-9: flat colour, nothing to write
            return None
        if self.matlib is not None and self.matlib.owns(name):        # TEX-1
            return self.matlib.write_maps(name, out_dir, pkg_dir)
        if name == MAT_ROOF:                        # no CC0 roof tile set: flat colour
            return None
        out_dir.mkdir(parents=True, exist_ok=True)
        if name == MAT_DETAIL:
            extra = self._uses_extra_cells(self.layouts)
            extra2 = self._uses_extra_cells(self.layouts, FT.EXTRA2_CELLS)
            rgb, rough = FT.detail_atlas(extra, extra2)
            Image.fromarray(rgb, "RGB").save(out_dir / "facade_detail_b.color.png", format="PNG", compress_level=6)
            Image.fromarray(rough, "L").save(out_dir / "facade_detail_r.data.png", format="PNG", compress_level=6)
            self.report["atlas"] = {"px": FT.ATLAS_PX, "cells": len(FT.CELLS) - (0 if extra else len(FT.EXTRA_CELLS))
                                    - (0 if extra2 else len(FT.EXTRA2_CELLS)),
                                    "source": "procedural (open3dearth)"}
            return {"baseColorMap": f"{pkg_dir}/facade_detail_b.color.png",
                    "roughnessMap": f"{pkg_dir}/facade_detail_r.data.png"}
        wname = name[len("o3e_v_gen_wall_"):]
        kind = FT.ALL_WALLS[wname][0]
        src = None
        s = self.tex.get("facade_brick") if kind == "brick" else None
        if s:
            src = np.asarray(Image.open(s["files"]["color"]).convert("RGB"), np.float64)
        rgb = FT.wall_texture(wname, src)
        Image.fromarray(rgb, "RGB").save(out_dir / f"wall_{wname}_b.color.png", format="PNG", compress_level=6)
        maps = {"baseColorMap": f"{pkg_dir}/wall_{wname}_b.color.png"}
        wsrc = (s["licence"] + " " + str(s["source_page"]) + " (recoloured)") if s else "procedural (open3dearth)"
        if s and "normal" in s["files"]:
            nm = out_dir / "wall_brick_nm.normal.png"
            if not nm.exists():
                im = Image.open(s["files"]["normal"]).convert("RGB").resize((FT.WALL_PX, FT.WALL_PX), Image.LANCZOS)
                if "OpenGL" in self.tex.normal_convention:
                    a = np.asarray(im).copy()
                    a[:, :, 1] = 255 - a[:, :, 1]
                    im = Image.fromarray(a)
                im.save(nm, format="PNG", compress_level=6)
            maps["normalMap"] = f"{pkg_dir}/{nm.name}"
        self.report.setdefault("wall_textures", {})[wname] = {"px": FT.WALL_PX, "source": wsrc,
                                                               "repeat_m": list(FT.ALL_WALLS[wname][3])}
        return maps
