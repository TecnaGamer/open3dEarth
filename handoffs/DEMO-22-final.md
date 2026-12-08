# DEMO-22 final: daylight look (sky, sun, haze, ground materials); opt-in `--daylight`

## Result
- **Flag** (opt-in): `run.py build ... --daylight`.
- **New module:** `compiler/adapters/beamng/look.py`.
- **Small hooks:**
  - `level.scene_tree(sky=None)`;
  - `build.build(daylight=False)`;
  - `run.py --daylight`.
- **Docs:** DESIGN.md section 18 (appended; DEMO-20's uncommitted edits in that file are untouched).
- **Tests:** `compiler/tests/test_demo22.py`, 9 tests.
- **Not touched:** facade.py, facade_tex.py, routes, any game, user folder or test machine.
- **Byte identity, LOCAL-MEASURED:**
  - Setup: the demo19 flag set at HEAD e584831 (with DEMO-21's new route on both sides), level o3e_rotterdam_demo22, no flag.
  - Compared: `git archive HEAD` against HEAD + the four DEMO-22 files.
  - Result: 181 files, `diff -rq` empty, sha256 lists equal.
  - Location: `<data>/build/demo22_bytes/` (`chain.log`, `diff.txt`, `head.sha256`, `new.sha256`).
- **Build, LOCAL-MEASURED:** `<data>/out/demo22` (level `o3e_rotterdam_demo22`, zip 275 MB; demo19 was 265 MB).
  - Flags: the demo19 set plus `--daylight`.
  - Source: HEAD + the DEMO-22 files, not the working tree, so DEMO-20's in-progress facade edits are NOT in it.
  - References OK. Route passes: 0 gaps, 0 steps.
  - `run.py check --obstruction` passes. Logs: `<data>/out/demo22_build.log`, `demo22_check.log`.
- **Tests, LOCAL-MEASURED:**
  - test_demo22 9/9 OK; test_demo2, 7 and 9 OK.
  - Fail-first: on HEAD, test_demo22 errors (no look module): `<data>/build/demo22_bytes/failfirst/head.log`.
  - Invalid-fixture test: a removed generated AO map is caught by check.py.
- **After the build,** look.py changed only in two README sentences (comparison wording). The same text was put into
  `out/demo22/README.md` by hand. A rebuild would differ only there. The tests were rerun after the change: OK.

## TimeOfDay: what is really going on (evidence labels)
- **Evidence source:** the BeamNG.Earth project (the user's own; read-only, nothing copied). It read
  `core/celestial.lua` on 0.39.4 and is maintained and tested on 0.40.6.
  - `TimeOfDay.time` is the civil clock of `utcOffset` as a day fraction with **noon = 0, 0.5 = midnight**.
  - The sun, moon and stars come from TimeOfDay `latitude`, `longitude`, `year`, `month`, `day` and `utcOffset`.
  - The BeamNG MCP tool text "0.5 = noon" is wrong.
  - At level start, `core_environment setState(init_env)` and "freeroam's start time" change the time within
    about 20 s.
  - Label: DEDUCED for us. We read no game file and ran no game.
- **What it means for the tester's readings:**
  - The 0.85 read at load is 08:24 (morning), NOT dusk. The tester's "dusk" label follows the wrong MCP text.
  - Forcing 0.5 means midnight under this convention. Yet the shots are bright day. That is a contradiction.
  - HYPOTHESIS that fits all the readings: the game's level-start logic replaced the forced value inside the ~20 s
    window. The tester read 0.5 back right after the set, then the start logic ran. So the shots show the game's
    own start time.
  - Not verified.
- **Why our 0.1 read as 0.85:** probably the same start logic (HYPOTHESIS). A data-only level cannot stop it; the
  package contains no Lua.
- **Choice:** `time` 0.125, `utcOffset` = longitude / 15 (15:00 local mean solar), date 2026-06-10.
  - The place (51.9081 N, 4.4833 E) comes from the release frame origin.
  - The candidate sun models agree (DEDUCED, `build_report.json` `daylight.sun_models`):
    - celestial with noon = 0: 45.1 deg, azimuth 247.5;
    - Torque simplified: 44.1 deg;
    - Torque azimuthOverride: 45.0 deg.
  - Only a midnight = 0 convention gives night (-5 deg). One constant flips it: `look.TIME`.
- **README section A** gives the tester a protocol that settles this in one session:
  - read back at +5 s and +30 s without touching anything;
  - then set 0 / 0.25 / 0.5 / 0.75, reading back and taking a screenshot each.

## Top three flat-look causes (from the shots plus LOCAL-MEASURED texture statistics) and what was done
1. **Glossy ground.** Roughness map means:

   | Set | Mean |
   |---|---|
   | asphalt | 0.53 |
   | grass | 0.26 |
   | concrete | 0.52 |
   | paving | 0.62 |
   | shrub_ground | 0.46 |

   These are multiplied by a factor of 0.8-0.95. The shots show:
   - blue-grey asphalt;
   - grainy sun glare;
   - soil mounds and asphalt washed out white in cam08 (a forward sheen).

   A sector query on the release showed those white blobs are soil, asphalt and paving, NOT water.

   Done: the maps are remapped around ESTIMATE targets (asphalt 0.88, grass 0.92, others 0.84-0.93). Each map keeps
   its own variation, with a floor of 0.55, and `roughnessFactor` is 1.0.
2. **Lighting environment.**
   - The ScatterSky had only 2 fields: no stock gradients, colorize, ambient or night colours.
   - Haze was thin (fog 2e-4, height 300 m); official levels use 2e-4 to 1.5e-3 with heights of 76-257 m.
   - The time was uncertain.

   Done:
   - TimeOfDay with place, date and clock;
   - ScatterSky fields of a working 0.40.6 level (BNE);
   - fog 4e-4 with a 200 m height;
   - black night colours.

   Labels:
   - field names: PUBLISHED-by-artefact in BNE's level, not verified by us in game;
   - gradient file paths: HYPOTHESIS that 0.40.6 ships them.

   The environment map stays `BNG_Sky_02_cubemap`: verified loading by the tester. A level CubemapData needs field
   verification first.
3. **No large-scale variation and missing AO.** Every ground set repeats every 1-2.4 m, and asphalt, concrete and
   roof_flat had no AO map.

   Done:
   - For asphalt, asphalt_red, concrete, paving_block and grass, 4 x 4 base tiles are baked into one 2048 px texture.
     A seamless, seeded, low-frequency pattern (INVENTED) gives brightness ±7-12%, plus dry patches on grass and
     ±0.04 roughness.
   - UV repeat x4 (8-10 m). Texel density is halved: asphalt 256 px/m.
   - Procedural cavity AO from the colour where a set had none.

   The v1.5 `detailMap` was NOT used: its colour space and centring are unverified, and a wrong guess shifts the whole
   road.

Previews of the generated asphalt and grass were looked at:
- asphalt: subtle blotches;
- grass: dry patches very subtle;
- no seams.

Seen only offline, not in game.

## Facade-material proposals for DEMO-20 (not implemented here; files owned by DEMO-20)
From the demo19 package materials (LOCAL-MEASURED) and the shots:
- `o3e_v_gen_wall_render_*` and `wall_concrete*`: there is no normalMap and no roughnessMap. Proposed:
  - a subtle procedural stucco or panel normal;
  - a roughness map at 0.85-0.95;
  - an AO map.
- Brick walls: they share `wall_brick_nm` but have no roughness or AO map. Proposed: mortar AO and roughness from the
  same layout, with the mortar recessed and darker.
- Window glass, `facade_detail` atlas: glass reads flat dark grey in cam08.
  - The roughness of the glass texels is about 0.12, and metallic is 0.
  - Glass reflects only the generic env cubemap.
  - Proposed:
    - glass roughness about 0.03-0.06;
    - a darker base with per-window variation (blinds or interior), via atlas cells;
    - window reveals, i.e. an inset or AO band, so the windows do not read as painted on.
- Weathering: ground-floor grime and streaks below the sills. The BNE materials use a `vertColor` stage field, which
  exists but is unverified for our DAE writer. Alternatively, a second atlas cell.
- One wall material per building is a known limit (DEMO-19). It is out of scope here.

## Not done / residuals
- Nothing seen in game, so all look claims are expectations.
- The level-start time override can defeat the daylight-at-load goal no matter what the level says (HYPOTHESIS);
  README A tests this.
- The texture count and size grow: zip +10 MB against demo19. The 2048 px colour and normal maps add GPU memory
  (ESTIMATE about +50 MiB uncompressed).
- In the flag-on path, shrub_ground's colour PNG differs from the default path even with no macro tiling
  (cause not investigated; probably the resize/convert order). This only happens with the flag on.
- Water, markings, trees and furniture are unchanged.

## Shared PC
- Settings: nice 19, OMP threads 2, prlimit 8 GB, builds under `flock /tmp/o3e-heavy.lock`.
- Chain: 01:48-02:31 EST.
- Script: session scratchpad `demo22_chain.sh`.

## Files
- Repo (uncommitted):
  - `compiler/adapters/beamng/{look.py (new), level.py, build.py, run.py, DESIGN.md (section 18 appended)}`;
  - `compiler/tests/test_demo22.py`;
  - `handoffs/DEMO-22-{1,2,final}.md`.
- Data: `out/demo22*`, `build/demo22_bytes/`.
