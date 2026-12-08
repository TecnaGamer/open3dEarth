# DEMO-19 final: facades read by eye from street photos (observer+implementer, opus)

## Result
- New observation file `<data>/derived/demo19_facade_obs_2026-12-07/facade_observations.json`.
  - sha256 81bf94d9f7aec10101f2eefe62a7ebaef3e40e5af8eaeb0a42d7fea60893ce7e (also in `.sha256` next to it).
  - Written by `<data>/demo19/scripts/make_obs.py`.
  - It merges the DEMO-12 file unchanged: 354 BAG years (OPEN) and 110 city-texture bay_m (PRIVATE). The source
    sha256 is recorded in `merged_from`.
  - It adds 57 photo facts on 12 buildings. Each fact is OPEN and CC BY-SA 4.0, with `ids` (`mapillary:<id>`),
    `attribution` (creator and capture date per image), `label` "visual reading by eye ... not a measurement",
    `method`, `confidence` and a `note`.
  - With `--facade-observations-open-only` it loads as 354 buildings and 411 OPEN facts; the 110 PRIVATE facts are
    dropped as before.
- Built `<data>/out/demo19` (level `o3e_rotterdam_demo19`, with zip). Flags are the demo17 set with this file
  (log `<data>/out/demo19_build.log`).
  - References OK, route passes, facade lane clearance passes (75 candidates, 0 hits).
  - `run.py check --obstruction` passes (`<data>/out/demo19_check.log`). LOCAL-MEASURED
  - Only the 12 observed buildings changed in `facades.buildings`; the other 342 are equal to demo17. LOCAL-MEASURED
- The demo19 build source is HEAD 3cd9b50 plus the two DEMO-19 code files, built from `git archive`. DEMO-18's work
  is not in it.

## Buildings and identification
All identification is DEDUCED by eye. No pose recovery was used. The Mapillary positions were measured 3-12 m off
along the rows, which agrees with DEMO-16. Cues used:
- the order of facades along the street against the footprint order (`frontage.py`);
- neighbours and the hotel sign;
- roof outline;
- frontage widths.

| Building (vis. rank) | Read by eye | Main images |
|---|---|---|
| 02364 (5) | Hotel at the corner of Willemskade and Willemsplein. Slate-blue spandrels, white ribbon windows, 8 floors, cafe ground floor with awnings, no balconies | 1866239744198542, 632544996512621 |
| 02363 (16) | Ochre brick, punched windows, white frames | 632544996512621, 1107111904566585 |
| 02480 (11) | Cream-yellow (render?), balconies in some bays | 1371922077442384, 623217953433261 |
| 02477 (12) | Orange-brown brick, balcony bands | 1371922077442384, 623217953433261 |
| 02481 (14) | Cream, balconies with yellow awnings | 623217953433261, 621606617625752 |
| 02479 (10) | Cream-white corner, dark restaurant ground floor with awnings (2019/2020 photos) | 173189154705868 |
| 02679 (3) | Tower with light orange-brown balcony bands, glass rails, glazed ground floor | 2943083989196371, 3865591583555297 |
| 02551 (2) | Light grey stone, dark ribbon windows, restaurant ground floor | 1359203431827121 |
| 02469 (1) | Charcoal brick, dark frames, glazed ground floor | 2615376562187516 |
| 02614 (4) | Red-brown brick, 7 floors, white string courses, restaurant ground floor with awnings | 795707834700037 |
| 02516 (7) | White render, wrought-iron balconies (2015 photo only) | 939467780134769 |
| 02585 (13) | White render, mouldings, wrought-iron balconies at the corner | 1150890181991615, 1461881690820767 |

**Order-based identifications.** 02480, 02477 and 02481 rest on counting facades between two anchors: the hotel and
the lower corner building. There are 4 facades between them, and there are 4 footprints. The facade widths agree only
roughly. I would call this confident, not certain.

**Left out (not sure which building, or not readable):**
- 02349: the panoramas pass under its cantilever, and its neighbour, the 02673 podium, looks similar;
- 02673, 02352, 02695, 02384, 02476 and 02387: no clear view, or not looked at.

**No photos** at route metres 190-270 and 650-750. 02516 relies on a 2015 photo.

## Format extension (opt-in, narrow)
Changes:
- `facade.py`:
  - `OBS_FACTS` gains `windows` (punched | ribbon), `balconies` ({kind none|slab|french, rail?, every_bay?}),
    `course` (bool) and `awning` (bool);
  - `_check_fact_value` fails closed on bad values;
  - an `_observe` block sets these plan values and makes no random draw;
  - `_layout_balcony` uses the observed kind when there is one.
- `facade_tex.py`: observed-only palette entries `brick_charcoal` and `render_blue`, plus `OBSERVED_ONLY` (they are
  never in a family table or the class fallback).
- `DESIGN.md` 15.1: one paragraph.

Checks:
- **Tests:** `compiler/tests/test_demo19.py`, 9 tests. test_demo10 (25), test_demo12 (13) and test_demo19 pass.
  LOCAL-MEASURED
- **Fail-first:** the new tests run against HEAD give 8 of 9 failing (`<data>/build/demo19_bytes/failfirst_head.log`).
  The bad-value test also passes on HEAD, because HEAD refuses unknown facts.
- **Byte identity:** the full demo17 flag set (with the demo12 file) was built twice: HEAD vs HEAD + DEMO-19 files.
  177 files, `diff -rq` empty (`<data>/build/demo19_bytes/`). LOCAL-MEASURED
- **Palette fix:** `brick_charcoal` was first slightly blue, which failed the DEMO-12 chroma test. It is now neutral
  (66, 66, 66). The test was not changed.

## Renders, compared with the photos honestly (LOCAL-MEASURED by eye)
Renders are in `<data>/out/demo19/renders/cmp_<image>_<bearing>.jpg`, made by `<data>/demo19/scripts/compare.py`.
- Each one shows the photo, then before (demo12 facts = demo17), then after (demo19).
- They are the facade generator run in-process on the shipped shells.
- The wall uses its flat palette colour; window, frame and balcony parts take their atlas colour.
- The camera is at the Mapillary position, so the framing is metres off.
- Not seen in game.

**Clearly closer:**
- Willemskade row (02481, 02477, 02480, 02363, 02364):
  - before: dark brown, grey and white, at random;
  - after: cream, orange-brown with balcony bands, cream-yellow with some balconies, ochre, and a blue hotel with
    a shop ground floor.
  - The sequence now reads like the photo.
- 02469: charcoal instead of red-brown.
- 02551: light grey instead of red-brown.
- 02614: red-brown with string courses instead of dark brown.
- 02516 and 02585: white render with French balconies instead of red brick.
- 02679 tower: tan with balcony bands instead of red.

**Not matched (honest):**
- Ribbon windows are wide windows per bay (bay minus 0.36 m) with mullions, not continuous bands. On 02551 they still
  read as a punched grid, because its bays are narrow (no OPEN bay fact). This is a generator limit.
- Some facts are recorded but have no effect in the geometry:
  - 02614 awning=True gives 0 awnings (dropped by the generator's own checks);
  - 02364 gets 2 awnings, where the photo has striped awnings across the frontage.
- Palette quantisation:
  - 02477 reads as more saturated orange than the photo (brick_orange);
  - 02551 maps to `concrete`, a little darker than read.
- Not expressible, because there is one wall material per building and these buildings mix materials:
  - the 02363 white top floors;
  - the 02551 glazed top floors;
  - the 02679 black podium with yellow V-columns;
  - the 02469 podium bands against punched windows in its towers.
- Released shapes:
  - 02679 and 02469 stay flat 92 m and 100 m boxes, so the gap between the 02469 towers is filled.
  - 02679 with balconies on every bay and ribbon windows becomes 1265 balcony doors and 1 window, from floor 1 up.
    The real podium has none.
- Balconies drawn but not observed (02479 has 42) remain.
- 02585: French balconies appear on many windows; the photo shows them only at the corner, so this is over-applied.
- Colour readings are by eye from photos taken over different years and lights:
  - 02364 was pale grey in 2020 and blue in 2025; the latest is used.

## Caveats
- One annotator, who also wrote the code. Nothing was scored against an independent reference, so these are
  readings, not measurements.
- Whether CC BY-SA share-alike reaches derived facts is unresolved (research/demo-16-photo-poses.md section 10).
  The facts are marked OPEN with attribution. The package README attribution for Mapillary was NOT added.
  Coordinator decision needed.
- Photo pixels exist only in `<data>/demo19/work` and `<data>/out/demo19/renders`. None are in the repo or the
  package.

## Shared PC
- nice 19, 2 threads, prlimit --as 8 GB.
- Builds and renders ran under flock. The chain took 23:04-23:23.
- Did not touch lidar_shapes.py, test_demo14.py or out/demo18.

## Files
- Repo (uncommitted): `compiler/adapters/beamng/facade.py`, `facade_tex.py`, `DESIGN.md`,
  `compiler/tests/test_demo19.py`, `handoffs/DEMO-19-{1,2,3,final}.md`.
- Data root:
  - `demo19/scripts/{sheets,planmap,frontage,make_obs,compare}.py`;
  - `demo19/work/{sheets,views,views2,planmap.png}`;
  - `derived/demo19_facade_obs_2026-12-07/`;
  - `out/demo19*`;
  - `build/demo19_bytes/`.
- Chain script: the session scratchpad, `demo19_chain.sh`.
