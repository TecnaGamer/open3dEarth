"""Daylight look (DEMO-22, opt-in `--daylight`; DESIGN.md 18): sky, sun, haze and ground-material fixes.

ONE owner for everything the flag changes: the three Sky objects (LevelInfo, ScatterSky, TimeOfDay) and the ground
texture sets listed in GROUND. Without the flag nothing here is called and the package is byte-identical.

The sun is placed by the ScatterSky's own `elevation` / `azimuth` (DEMO-24): in game (0.40.6, 2026-12-08) the
TimeOfDay did not move it, and it stayed at the engine defaults 35 / 0. The TimeOfDay describes the same instant.

Evidence labels (details in DESIGN.md 18):
- ScatterSky `elevation` / `azimuth`, degrees: setting them in game moves the sun and shadows (tester, demo23).
  Azimuth is clockwise from +Y (north): LOCAL-MEASURED, a shadow fit on those shots (DESIGN.md 18.1b). That the
  LEVEL FILE values hold at load is not yet seen in game.
- Shaded ground stays strongly blue in game; the warm ambient fields did not change it. No fix is made here.
- TimeOfDay `time` = civil clock of the TimeOfDay's utcOffset as a day fraction with NOON = 0 (0.5 = midnight):
  DEDUCED from the sibling BeamNG.Earth project (its reading of core_celestial in 0.39.4 and its use on 0.40.6). The
  tester's 2026-12-07 sessions are not fully consistent with it (HYPOTHESIS: the game's level-start logic replaced
  the forced time). TIME is chosen so that three candidate sun models agree on a ~45 deg sun (see sun_models()).
- Field names latitude/longitude/year/month/day/utcOffset/dstRule/dayLength, the ScatterSky gradient files and
  colours: copied from the BeamNG.Earth level file (runs on 0.40.6); not verified by us in game.
- Roughness targets and macro-variation amplitudes: ESTIMATES (typical dry outdoor dielectrics), INVENTED patterns.
"""
from __future__ import annotations

import hashlib
import math
import zlib

import numpy as np

from . import level as LV

STYLE = "o3e-daylight@1"
SKY_DATE = (2026, 6, 10)          # a clear early-summer afternoon (INVENTED choice; no weather data behind it)
SOLAR_HOUR = 15.0                 # local MEAN solar time (utcOffset = longitude / 15)
TIME = round((SOLAR_HOUR / 24.0 - 0.5) % 1.0, 6)      # 0.125 with noon = 0
AXIS_TILT = 10.0                  # unchanged from the default sky (only used by the engine's legacy sun path)
FOG_DENSITY = 0.0004              # ESTIMATE: between Italy (2e-4) and Utah (3e-4) / Johnson Valley (1.5e-3)
FOG_HEIGHT_M = 200                # ESTIMATE: official levels use 76-257 m
ENV_MAP = "BNG_Sky_02_cubemap"    # unchanged: the tester saw it resolve (session 3, no missing-map warning)
GRADIENTS = "art/sky_gradients/default/gradient_{}.png"   # engine files named by the BeamNG.Earth level (HYPOTHESIS
#                                                           that 0.40.6 ships them; a missing file only logs)

# texture set -> (roughness mean target, macro tiles N, macro amplitude, AO from colour when the set has none)
# The map keeps its own variation around the target; N x N base tiles go into one texture with a seamless
# low-frequency pattern (wear, stains, dry patches) so the visible repeat grows N times.
GROUND = {
    "asphalt": (0.88, 4, 0.10, True),
    "asphalt_red": (0.86, 4, 0.08, True),
    "concrete": (0.86, 4, 0.07, True),
    "paving_block": (0.84, 4, 0.07, True),
    "grass": (0.92, 4, 0.12, True),
    "soil": (0.92, 1, 0.0, True),
    "sand": (0.92, 1, 0.0, True),
    "shrub_ground": (0.93, 1, 0.0, True),
    "masonry": (0.86, 1, 0.0, True),
    "roof_flat": (0.88, 1, 0.0, True),
}
COLOUR_PX = 2048                  # macro sets: colour + normal texture edge (base tile = COLOUR_PX / N)
DATA_PX = 1024                    # macro sets: roughness + AO edge
ROUGH_MIN = 0.55
AO_MIN = 0.65
GRASS_DRY = np.array([0.62, 0.55, 0.30])   # tint of dry patches (sRGB, INVENTED)


def place(rel) -> tuple:
    """(latitude, longitude) of the release frame origin, degrees, 4 decimals (~10 m: enough for the sun)."""
    from compiler.coordinates import Q, ecef_to_geodetic
    lat, lon, _ = (float(v) for v in ecef_to_geodetic(np.array([float(v) * Q for v in rel.frame.origin_q])))
    return round(lat, 4), round(lon, 4)


def sun_position(lat: float, lon: float) -> tuple:
    """(elevation, azimuth) of the sun on SKY_DATE at SOLAR_HOUR local mean solar time, degrees."""
    return solar_position(*SKY_DATE, SOLAR_HOUR - lon / 15.0, lat, lon)


def sky_objects(lat: float, lon: float) -> list:
    """The Sky group objects (same names and persistentIds as level.scene_tree's default sky)."""
    y, mo, d = SKY_DATE
    el, az = sun_position(lat, lon)
    return [
        {"name": "theLevelInfo", "class": "LevelInfo", "persistentId": LV.pid("LevelInfo"), "__parent": "Sky",
         "canvasClearColor": "black", "fogDensity": FOG_DENSITY, "fogAtmosphereHeight": FOG_HEIGHT_M,
         "gravity": -9.81, "visibleDistance": 3000, "globalEnviromentMap": ENV_MAP},
        {"name": "sunsky", "class": "ScatterSky", "persistentId": LV.pid("ScatterSky"), "__parent": "Sky",
         "position": [0, 0, 50], "elevation": el, "azimuth": az, "skyBrightness": 40, "sunScale": [1, 0.94, 0.86, 1],
         "ambientScale": [1, 0.894118, 0.780392, 1], "colorize": [0.219608, 0.34902, 0.607843, 1],
         "fogScale": [0.396078, 0.666667, 1, 1], "mieScattering": 0.00043,
         "nightColor": [0, 0, 0, 1], "nightFogColor": [0, 0, 0, 1],
         "ambientScaleGradientFile": GRADIENTS.format("ambient"),
         "colorizeGradientFile": GRADIENTS.format("colorize"),
         "fogScaleGradientFile": GRADIENTS.format("fog"),
         "nightFogGradientFile": GRADIENTS.format("fog"),
         "nightGradientFile": GRADIENTS.format("ambient"),
         "sunScaleGradientFile": GRADIENTS.format("sunscale")},
        {"name": "tod", "class": "TimeOfDay", "persistentId": LV.pid("TimeOfDay"), "__parent": "Sky",
         "position": [0, 0, 50], "axisTilt": AXIS_TILT, "play": False, "dayLength": 86400,
         "startTime": TIME, "time": TIME, "latitude": lat, "longitude": lon, "year": y, "month": mo, "day": d,
         "utcOffset": round(lon / 15.0, 4), "dstRule": "none"}]


def solar_position(y, mo, d, hours_utc, lat, lon) -> tuple:
    """(elevation, azimuth clockwise from north) in degrees; NOAA low-precision formulas (~1 deg)."""
    import datetime as dt
    n = (dt.datetime(y, mo, d) - dt.datetime(2000, 1, 1, 12)).total_seconds() / 86400.0 + hours_utc / 24.0
    g = math.radians((357.529 + 0.98560028 * n) % 360)
    q = (280.459 + 0.98564736 * n) % 360
    lam = math.radians((q + 1.915 * math.sin(g) + 0.020 * math.sin(2 * g)) % 360)
    eps = math.radians(23.439 - 0.00000036 * n)
    ra = math.atan2(math.cos(eps) * math.sin(lam), math.cos(lam))
    dec = math.asin(math.sin(eps) * math.sin(lam))
    gmst = (18.697374558 + 24.06570982441908 * n) % 24
    ha = math.radians(gmst * 15 + lon - math.degrees(ra))
    la = math.radians(lat)
    el = math.asin(math.sin(la) * math.sin(dec) + math.cos(la) * math.cos(dec) * math.cos(ha))
    az = math.atan2(-math.sin(ha), math.tan(dec) * math.cos(la) - math.sin(la) * math.cos(ha))
    return round(math.degrees(el), 1), round(math.degrees(az) % 360, 1)


def sun_models(lat, lon, t=TIME, tilt=AXIS_TILT) -> dict:
    """Sun elevation (deg) for `time` t under the candidate engine models (all ESTIMATES of the engine, DEDUCED)."""
    hours = (t + 0.5) % 1.0 * 24.0                                       # noon = 0
    el, az = solar_position(*SKY_DATE, hours - lon / 15.0, lat, lon)
    return {"celestial_noon0": {"elevation_deg": el, "azimuth_deg": az, "local_mean_solar": round(hours, 3)},
            "torque_simplified_noon0": {"elevation_deg": round(math.degrees(math.asin(
                math.cos(math.radians(tilt)) * math.cos(2 * math.pi * t))), 1)},
            "torque_azimuth_override": {"elevation_deg": round(t * 360.0, 1)},
            "if_midnight0_instead": {"local_hour": round(t * 24.0, 2),
                                     "elevation_deg": solar_position(*SKY_DATE, t * 24.0 - lon / 15.0, lat, lon)[0]}}


class Textures:
    """TextureSets view for the daylight look: GROUND macro sets report their enlarged repeat (UVs follow), every
    other set (facades, roofs, trees) is passed through unchanged."""

    def __init__(self, tex):
        self._tex = tex

    def __getattr__(self, k):
        return getattr(self._tex, k)

    def get(self, name):
        s = self._tex.get(name)
        if s is None or name not in GROUND or GROUND[name][1] == 1 or not s["repeat_m"]:
            return s
        n = GROUND[name][1]
        return dict(s, repeat_m=tuple(float(r) * n for r in s["repeat_m"]))


def remapped(set_name) -> bool:
    return set_name in GROUND


def _seed(name) -> int:
    return zlib.crc32(("o3e-daylight:" + name).encode())


def macro_field(px, name, k_max=6, modes=10) -> np.ndarray:
    """Seamless (periodic over the texture) low-frequency field in [-1, 1]; deterministic per set name."""
    rng = np.random.default_rng(_seed(name))
    u = np.arange(px, dtype=np.float64) / px * 2 * np.pi
    U, V = np.meshgrid(u, u)
    f = np.zeros((px, px))
    for _ in range(modes):
        kx, ky = int(rng.integers(-k_max, k_max + 1)), int(rng.integers(1, k_max + 1))
        a = 1.0 / math.hypot(kx, ky)
        f += a * np.cos(kx * U + ky * V + rng.uniform(0, 2 * np.pi))
    f -= f.mean()
    return f / max(np.abs(f).max(), 1e-9)


def _resize(im, px):
    from PIL import Image
    return im if im.size == (px, px) else im.resize((px, px), Image.LANCZOS)


def _tile(a, n):
    return np.tile(a, (n, n) + (1,) * (a.ndim - 2))


def write_textures(tex, set_name, out_dir, rel_dir) -> tuple:
    """Like level.write_textures, for one GROUND set: (stage maps, info). Other sets go to level.write_textures."""
    from PIL import Image, ImageFilter
    if set_name not in GROUND:
        return LV.write_textures(tex, set_name, out_dir, rel_dir), None
    target, n, amp, want_ao = GROUND[set_name]
    s = tex.get(set_name)
    if not s["repeat_m"]:              # no repeat -> UVs come from the material's uv_tile_mm: do not macro-tile
        n = 1
    files = s["files"]
    out_dir.mkdir(parents=True, exist_ok=True)
    cpx = COLOUR_PX if n > 1 else LV.TEXTURE_PX
    dpx = DATA_PX if n > 1 else LV.TEXTURE_PX
    field_c = macro_field(cpx, set_name) if n > 1 else None
    field_d = macro_field(dpx, set_name) if n > 1 else None
    info = {"macro_tiles": n, "amplitude": amp}
    out = {}

    def base(kind, px, mode):
        im = Image.open(files[kind]).convert(mode)
        return np.asarray(_resize(im, px // n)).astype(np.float64)

    # colour: base tiles x macro brightness (and a dry tint for grass)
    c = _tile(base("color", cpx, "RGB"), n) / 255.0
    if n > 1:
        if set_name == "grass":
            w = np.clip(field_c, 0, 1)[:, :, None] * amp * 3.0
            c = c * (1 - w) + GRASS_DRY * w * (c.mean(axis=2, keepdims=True) / GRASS_DRY.mean())
        else:
            c = c * (1.0 + amp * field_c)[:, :, None]
    lum = c.mean(axis=2)
    _save(np.clip(c * 255.0 + 0.5, 0, 255).astype(np.uint8), out_dir / f"{set_name}_b.color.png", "RGB")
    out["baseColorMap"] = f"{rel_dir}/{set_name}_b.color.png"
    # normal: tiled, green flipped exactly like level.write_textures
    if "normal" in files:
        a = _tile(base("normal", cpx, "RGB"), n)
        if "OpenGL" in tex.normal_convention:
            a[:, :, 1] = 255 - a[:, :, 1]
        _save(a.astype(np.uint8), out_dir / f"{set_name}_nm.normal.png", "RGB")
        out["normalMap"] = f"{rel_dir}/{set_name}_nm.normal.png"
    # roughness: own variation kept, mean moved to the target, worn areas a little smoother
    if "roughness" in files:
        r = _tile(base("roughness", dpx, "L"), n) / 255.0
        r_in = float(r.mean())
        r = target + (r - r_in)
        if n > 1:
            r = r + 0.04 * field_d
    else:
        r_in, r = None, np.full((dpx, dpx), target)
    r = np.clip(r, ROUGH_MIN, 1.0)
    info["roughness_mean"] = {"before": None if r_in is None else round(r_in, 4), "after": round(float(r.mean()), 4)}
    _save(np.clip(r * 255.0 + 0.5, 0, 255).astype(np.uint8), out_dir / f"{set_name}_r.data.png", "L")
    out["roughnessMap"] = f"{rel_dir}/{set_name}_r.data.png"
    # AO: the set's own map, else a cavity term from the colour (darker than its 3 px neighbourhood = crevice)
    if "ao" in files:
        ao = _tile(base("ao", dpx, "L"), n) / 255.0
        info["ao"] = "set"
    elif want_ao:
        l8 = Image.fromarray(np.clip(lum * 255.0, 0, 255).astype(np.uint8), "L")
        l8 = _resize(l8, dpx)
        lb = np.asarray(l8.filter(ImageFilter.GaussianBlur(3)), np.float64) / 255.0
        ao = 1.0 - 2.5 * np.clip(lb - np.asarray(l8, np.float64) / 255.0, 0, None)
        info["ao"] = "procedural cavity from colour"
    else:
        ao = None
    if ao is not None:
        ao = np.clip(ao, AO_MIN, 1.0)
        info["ao_mean"] = round(float(ao.mean()), 4)
        _save(np.clip(ao * 255.0 + 0.5, 0, 255).astype(np.uint8), out_dir / f"{set_name}_ao.data.png", "L")
        out["ambientOcclusionMap"] = f"{rel_dir}/{set_name}_ao.data.png"
    info["px"] = {"colour": cpx, "data": dpx}
    info["sha256"] = {k: hashlib.sha256((out_dir / v.rsplit("/", 1)[1]).read_bytes()).hexdigest()[:16]
                      for k, v in sorted(out.items())}
    return out, info


def _save(a, path, mode):
    from PIL import Image
    Image.fromarray(a, mode).save(path, format="PNG", optimize=False, compress_level=6)


def report(lat, lon, sets_info) -> dict:
    y, mo, d = SKY_DATE
    el, az = sun_position(lat, lon)
    return {"style": STYLE, "sun": {"elevation_deg": el, "azimuth_deg": az}, "place": {"latitude": lat, "longitude": lon, "source": "release frame origin"},
            "date": f"{y:04d}-{mo:02d}-{d:02d}", "time": TIME, "utcOffset": round(lon / 15.0, 4),
            "clock": f"{SOLAR_HOUR:.0f}:00 local mean solar time (noon = 0 convention, DEDUCED)",
            "sun_models": sun_models(lat, lon), "fog": {"density": FOG_DENSITY, "height_m": FOG_HEIGHT_M},
            "env_map": ENV_MAP, "ground_sets": sets_info,
            "labels": "sun azimuth clockwise from +Y (shadow fit on in-game shots), time convention DEDUCED (sibling project), field names "
                      "copied from a working 0.40.6 level (not verified by us), roughness/fog values ESTIMATES, "
                      "macro patterns INVENTED"}


def readme_lines(rep, cams) -> list:
    sun = rep["sun"]
    el, az = sun["elevation_deg"], sun["azimuth_deg"]
    by = {cm["name"]: cm for cm in cams}
    pick = [x for x in ("o3e_cam03", "o3e_cam04", "o3e_cam06", "o3e_cam08") if x in by]
    lines = ["", "## Daylight look (DEMO-22, opt-in `--daylight`): what to compare",
             "Compare against shots of a build WITHOUT this flag (demo9 shots in the last report, or a demo21 "
             "build); camera poses moved a little with the DEMO-21 route, so compare views, not pixels.",
             "",
             "### A. Where the sun is (DEMO-24; most important, do these before setting anything)",
             "In demo23 the sun stayed at the engine defaults (ScatterSky elevation 35, azimuth 0) whatever "
             "TimeOfDay `time` said; setting `sunsky` by hand moved it (session 6b). This build writes the same "
             f"sun into the level file: `elevation` = {el}, `azimuth` = {az} (15:00 local mean solar time, "
             f"{rep['date']}). Do NOT set time or sky fields before steps 1-3.",
             "1. At +5 s and +30 s after 'Level loaded', read `sunsky` `elevation` and `azimuth`. "
             f"Expected {el} / {az} both times. 35 / 0 = the file values were not applied; other values = "
             "something else drives the sun (report them).",
             "2. At the same moments read `tostring(core_celestial ~= nil)`, and if it exists "
             "`core_celestial.isEnabled and core_celestial.isEnabled()` (read only; do not load or enable it). "
             "Also TimeOfDay `time` and `startTime`.",
             "3. Screenshot cam03 at +30 s (or when textures have finished importing). Expected: the same shadow "
             "layout as demo23 `o3e_cam03` taken with the hand-set sun.",
             "",
             "### B. Blue shade (open problem; the build does not change it)",
             "1. Read the same fixed bottom-centre road crop as in session 6b, same cameras, after cooking has "
             "finished. Session 6b: cam04 34,52,80; cam06 37,55,85; cam08 50,73,108; sunlit cam03 167,163,159. "
             "Expected: about the same (this checks that the file sun reproduces the hand-set one).",
             "2. Then, live, one change at a time (read the old value first, setField, postApply, wait for the "
             "exposure to settle ~5 s, read the cam04, cam06, cam08 and cam03 crops, note the sky colour, restore):",
             "   a. `sunsky` `colorize` = `0.5 0.5 0.5 1` and `colorizeGradientFile` = empty;",
             "   b. `sunsky` `ambientScale` = `1 0.6 0.4 1` and `ambientScaleGradientFile` = empty;",
             "   c. `sunsky` `atmoMieScattering` x20 and `atmoMieExtinction` x40 (report the old numbers);",
             "   d. `sunsky` `skyBrightness` = 20, then 80;",
             "   e. `theLevelInfo` `globalEnviromentMap` = `BNG_Sky_01_cubemap`.",
             "   Report which of them makes the shaded road less blue without spoiling the sunlit road or the sky.",
             "",
             "### C. Look",
             "- Asphalt and pavements: before, blue-grey and glossy with a grainy sun sheen and white sheen on "
             "the soil mounds (demo9 cam08). Expected now: neutral grey, matte (roughness about 0.86-0.92), no "
             "grainy glare; faint large blotches (wear/stains) every few metres instead of a uniform 2 m repeat.",
             "- Grass verges: before glossy (roughness 0.26). Expected: matte with some drier yellowish patches.",
             f"- Distance: light haze (fog {rep['fog']['density']}, height {rep['fog']['height_m']} m): far towers "
             "slightly paler than near ones; the level edge less visible. Too foggy or no haze: say which.",
             "- Night colours set to black (only matters if it is night).",
             f"- Cameras to compare first: {', '.join(pick)} (route cameras of this build).",
             "- Anything black, pink, mirror-like, very dark or overexposed: screenshot + camera. Missing sky "
             "gradient files would show as a log warning naming `art/sky_gradients/default/...`; please copy it.",
             "- Not changed by this flag: facades and window glass (other work package), trees, furniture, "
             "water, markings."]
    return lines
