# DEMO-27 final: more facades read by eye along the Rotterdam route (observer, opus)

Checkpoint: handoffs/DEMO-27-1.md. Nothing committed. No code changed. All identifications and readings are DEDUCED
by eye from the Mapillary photos (CC BY-SA 4.0). No city-model texture was used.

## Result
- **Observation file** `<data>/derived/demo27_facade_obs_2026-12-08/facade_observations.json`
  - sha256 9f3852024d95aa4d01c57b37d01e412aee2ca33217c96068e4beacd27138bb5e
  - Written by `<data>/demo27/scripts/make_obs.py`.
  - It is the demo20 file (sha recorded in `merged_from`) plus 49 new OPEN photo facts on 11 buildings, and 1 replaced
    fact (02480 wall; the old value is kept in `replaces`).
  - DEMO-19/20 labelling is kept on every fact: ids, attribution (creator and date), "visual reading by eye ... not a
    measurement", method, confidence and note.
  - Open-only, it loads with the real loader as 354 buildings and 467 OPEN facts, with 110 PRIVATE dropped.
- **Package** `<data>/out/demo27` (level `o3e_rotterdam_demo27`, zip sha256 aec89f8183f903b0...).
  - Built with the exact demo26 command line, only the observation file, level and out dir changed. Source: HEAD
    201c633, clean tree. Log: `out/demo27_build.log`.
  - References OK, route passes, facade lane clearance 70 candidates / 0 hits.
  - `run.py check --obstruction` passes (`out/demo27_check.log`). LOCAL-MEASURED
  - Exactly the 12 observed buildings differ from demo26 in `facades.buildings`; the other 342 are equal. LOCAL-MEASURED

## (a) New buildings (11) and one correction
Each was identified from its neighbours in order between two anchors, from corners and from heights/frontage widths.
Mapillary positions are metres off, so position alone was not used.

| Building | Read by eye | Conf. (identity) | Main images |
|---|---|---|---|
| 02695 | Red-brown brick, white cornice and surrounds, punched windows, no shop. It is the only brick facade between two white corner buildings (02585, 02384) | high | 135088375265897, 1138887656585576, 294869438888790 |
| 02384 | Cream-white render with mouldings, corner building. Ornamental balcony on floor 1, no shop | high | 465733071426165, 165017872198737 |
| 02390, 02373, 02514, 02515, 02592 | One continuous red-brown brick terrace on the south side of the tram street, between the white 02585 and the white 02516. White frames, punched windows, arched ground floor, no shops. The two end buildings are medium confidence, because the brick/white boundary is read at the footprint line | high (middle), medium (02390, 02592) | 459652265292704, 364209745002203, 1461881690820767, 299205455011568, 1425548377777698 |
| 02619 | Red-brown brick, white render ground storey (lower zone), dark frames, classical cornice | high | 939467780134769, 733687793974190, 315777073235462 |
| 02620 | Two-storey glass curtain-wall pavilion (the only 10 m building in the row): glass wall, band, dark frames | high | 733687793974190, 939467780134769 |
| 02618 | Red-brown brick with a white oriel, restaurant ground floor with black awnings | medium | 315777073235462, 364209745002203 |
| 02476 | Red-brown brick, rounded corner with bays, cream string courses, light frames, no balconies on the quay side, no shop | high | 340544884169875, 2300969143372445, 244419160769659 |
| 02480 (correction) | Wall is yellow-ochre **brick** (coursing visible), replacing DEMO-19's low-confidence "render" | high | 819675092280685, 623217953433261 |

**Fewer than the 15-25 asked for.**
- Photo coverage (LOCAL-MEASURED, `<data>/demo27/scripts/cover.py`): there are no photos at route s 200-280 or
  s 640-750, and only sparse 2015 photos at s 100-200.
- Left out for no view: the s 200-265 rows (02389, 02590, 02388, 02591, 02408, 02519, 02518; 02387, 02475, 02478,
  02482).
- Left out as not sure which building it is:
  - 02349 and 02673: the panos run under the cantilevers, and far views are ambiguous;
  - 02352: a brick part and a clad block, boundary unknown;
  - 02615 and 02617: boundary with 02614 unknown, and no frontal photo;
  - 02593 and 02513: narrow slivers;
  - 02540: only a 2008 photo with a bad heading;
  - 02374, 02686, 02378, 02616: off-route, or the camera offset is ambiguous.

## (b) Blind re-identification of 5 already-read buildings
I had already read the DEMO-19 table, because the brief asked for DEMO-19-final first. So I gave this part to a
separate agent (TASK DEMO-27-B, opus) and barred it from every earlier conclusion: handoffs, observation files,
demo19/demo20 work dirs and renders. It reported that it saw none.

**Identity agrees on 5/5** (02480, 02477, 02481, 02614, 02516).

Readings that agree:
- 02477: salmon/coral brick with balcony bands;
- 02481: cream with rounded balconies and awnings;
- 02614: dark red-brown brick, string courses, rounded corner, café with awnings;
- 02516: white render, cast-iron balconies at the entrance and corner.

Disagreements (the earlier reading is the file's):
- 02480: brick vs render. I checked it myself and corrected it (above).
- 02481: beige brick vs render (low). Not changed: I could not confirm it at the distance I had.
- Frames: dark vs light on 02477 and 02516. These are blind-agent HYPOTHESIS, not changed.
- The blind agent adds detail the file does not express: 02614's dome, grouped windows and dark green frames, and
  02477's light stone plinth.

Caveat: the blind agent is the same model family and used the same photos. Agreement is not independent evidence
(AGENTS rule 4).

## Renders compared with the photos
LOCAL-MEASURED by eye. Files: `<data>/out/demo27/renders/cmp_*.jpg`, made by `demo27/scripts/compare.py`. Each shows
photo | demo20 file | demo27 file; the generator runs in-process on the shipped shells; walls are flat colours; the
camera is at the Mapillary position, so it is metres off. Not seen in game.

**Closer:**
- 02695: white -> red brick. The street now reads white | red | white, as in the photo.
- The tram-street terrace: a mix of purple, red and white brick with invented shopfronts -> one uniform red-brown
  terrace with no shops.
- 02620: red brick with shopfronts -> a grey glass pavilion.
- 02619: white ground storey under brick, as in the photo.
- 02618: render_cream -> brick, with 3 black awnings.
- 02476: invented shopfronts removed.
- 02384: a balcony row on floor 1.

**Not matching:**
- 02384's balconies are drawn per bay as dark slabs; the photo shows one light continuous ornamental balcony.
- 02620 is fitted as one 6.5 m storey. Band glazing applies only to upper storeys, so it shows as flat glass wall
  with a few ground windows and no mullion grid.
- 02480 render_ochre -> brick_yellow is nearly the same flat colour; any difference will be in the brick texture.
- Rounded corners, bays and oriels, arched windows and pediments are not drawn (see below).

## Not expressible in the current format (building counts are from this task plus the blind check)
1. A single balcony or a balcony in one bay only (e.g. over the entrance): 02695, at least 2 of the terrace, 02516.
   **3-5 buildings.** `bays` is only all|ends.
2. A continuous balcony along one storey with punched windows: 02384. **1 building.** Runs exist only with band
   windows.
3. Oriels, bay windows and rounded projecting balconies: 02618, 02476, 02480, 02481. **4 buildings.**
4. Arched window and door heads: 02695, 02384, the 5 terrace buildings, 02476, 02619. **9 buildings.**
5. Pediment or gable top: 02619. **1 building.**
6. Frame colour: only light/dark, and dark is drawn at random among brown, dark grey and dark green.
   - 02619 is black in the photo and 02620 is grey aluminium; both got brown.
   - **2 buildings** (3 with 02614's dark green).
7. A glazed single-storey or tall-ground-storey building: band and mullions apply to upper storeys only (02620).
   **1 building.**

## Defect found (reporting only; no code changed)
`build_report.json` `facades.buildings[fid].wall` and `.frame` disagree with the drawn wall in `facade_layouts.json`
and the geometry.
- Count: **188 of 354** buildings in every build from demo19 to demo26, and 184 in demo27. LOCAL-MEASURED
- **Cause** (DEDUCED from `facade.py` `_observe`): when an observed `construction_year` changes the family, `P["wall"]`
  and `P["frame"]` are drawn again. `P["info"]["wall"]` and `["frame"]` still hold the discarded first draw. Only an
  observed `wall` fact updates `info`.
- **Check:** for 02695 the report said brick_redbrown, but the layout and the in-process render were render_white.
- The geometry and the layout file are correct; only the report is stale.
- Effect here: before/after statements must use `facade_layouts.json`, as this file does. Suggest a small fix task:
  set `info` after the family change.

## Shared PC and files
- **How jobs ran:** build, check and renders each ran under flock with a timeout, nice 19, 2 threads and prlimit 8 GB.
  The blind agent ran its sheets with nice and 2 threads.
- **Files:**
  - `<data>/demo27/` (scripts, work, blind/work; 20 MB; photo pixels only here and in `out/demo27/renders`);
  - `derived/demo27_facade_obs_2026-12-08/`;
  - `out/demo27*`.
- **Open item:** the Mapillary attribution in the package README is still not added; the CC BY-SA question is as in
  DEMO-19/20.
