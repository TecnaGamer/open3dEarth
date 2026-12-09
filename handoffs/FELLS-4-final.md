# FELLS-4 final: facade expressiveness, facts carried to PLACE-3, level o3e_fellspoint_3, 2026-12-08

Role: implementer and observer. Model: Claude Opus. Nothing committed. `<data>` = the data root. Labels as in
AGENTS.md. Photos and all photo facts stay in `<data>` (PRIVATE class). Design note: `compiler/adapters/beamng/DESIGN.md` 15.7 (and 15.6 changed).

## 1. Facade expressiveness from street photos (goal 1)
- A corner building was read from nearby photos (kept private in `<data>`; not described here) and used to test what the
  generator could not express; the new opt-in facts are listed in section 3. Photos, crops and the per-building facts
  stay under `<data>` (PRIVATE class).
- Generator limits still open (DEDUCED from side-by-side comparison): no canted corner entrance; a lower rear section of
  a wall is not expressible (released wall top is flat); upper sashes are plain glass; wall keeps a brick texture where
  the real wall is smooth paint; storey proportions are fitted, not measured; street trees are dropped (`--drop-trees all`).

## 2. Facts on the PLACE-3 release (goal 2)
- Evidence regenerated for the PLACE-3 release with `tools/beamng/place_evidence.py facades` (north Real Property
  pages merged into one work file; Maryland parcels cover only the old box): 1,161 buildings.
- FELLS-3 photo facts carried by OSM way identity, checked by footprint overlap in a common frame (old release frame
  -> ECEF -> new frame): 25 of 25 buildings, 133 of 133 facts, footprint IoU min 0.857, median 1.0 (LOCAL-MEASURED).
  Each carried fact notes the old feature and IoU. Script `<data>/build/tmp/fells4/s9_carry.py`.
- Further neighbouring buildings were read as well (medium confidence, low-sun colours).
- Merged file: `<data>/derived/fells4_2026-12-08/facade_observations.json` (frame of release fb6b5cc0...).
  Script `s7_merge.py` (later layers win per fact; the replaced value and source kept in the note).

## 3. Code changes (files)
- `compiler/adapters/beamng/facade.py` (DESIGN.md 15.7, 15.6 changed):
  - Coordinator defect: one footprint is one building. Houses only on a `houses` fact (before: every matching
    building of the row style was split). New fact `group {key}`: footprints of one property record share one
    appearance seed.
  - `fit_floors` gap (FELLS-3 residual): with style key `lower_ground` (only `midatlantic_rowhouse`) the ground storey
    may shrink to 3.2 m so whole storeys fit; observed `floors` counts are fitted the same way, no longer refused.
  - New facts: `wall_layout` (per wall by facing/length: bays 0-16, bay centres, explicit ground items, hoods, own
    wall), `shopfront`, `trim`, `win_h`, `group`; `wall.material: painted`; `frame` takes trim paints;
    `lintels: none`; `cornice.frieze`. New record fields: `hood` (window), `frame` (shop, shop_door), `frieze`
    (cornice), band role `pilaster`. All checked on load / in `check_layout`, fail closed.
- `compiler/adapters/beamng/facade_tex.py`: observed-only painted wall entries (`OBSERVED_PAINT`, class `PAINTED`);
  second-tier atlas cells (`EXTRA2_*`, painted only when used).
- `tools/beamng/place_evidence.py`: writes `group` facts (two or more footprints mostly on one lot); parcel ids use
  BLOCKLOT when the layer has no PIN (the north layer gave empty `PIN ` ids before).
- Tests: new `compiler/tests/test_fells4.py` (15); `compiler/tests/test_facfp.py` fixture now supplies the `houses`
  fact its row tests need (the rule changed; the assertions are unchanged).
- New route file `compiler/adapters/beamng/routes/fellspoint_fells4.json`; DESIGN.md 15.6/15.7; this handoff.
- Not touched: build.py, road.py, run.py, furniture (FELLS-5 is editing them; its work was uncommitted, so the level
  was built on a snapshot: git HEAD plus only my files, `<data>/build/tmp/fells4/buildtree`).

## 4. Level (goal 3, LOCAL-MEASURED; private local build, PRIVATE facts included)
- `<data>/out/fells4/`: `o3e_fellspoint_3.zip` (118 MB), package/, route.json, cameras.json, build and check
  reports, facade_layouts.json. Command: `<data>/build/tmp/fells4/build.sh` (granite_curb, midatlantic_rowhouse,
  daylight, `--drop-trees all`, facts file of section 2).
- Route 942 m on the north street westbound, then the whole FELLS-1 Broadway and Thames route; one-way legality checked by the route resolver.
- Build exit 0; 25 tiles, 2.31 M visual and 344 k collision triangles; facade lane clearance pass (22 candidates,
  0 hits); `run.py check --obstruction` exit 0: references OK, 3 wheel lines 0 gaps 0 steps, obstruction 0 hits of
  5,995 candidates (`<data>/out/fells4_check.txt`, `check_report.json`).
- Facades: 1,179 buildings; 2,069 facts applied (1,586 OPEN, 483 PRIVATE); 26 buildings split into houses (all by a
  `houses` fact), 325 in property groups.

## 5. Evidence and tests (LOCAL-MEASURED)
- Fail-first: `test_fells4` on a `git archive HEAD` tree: 3 failures and 5 errors of 9 runnable
  (`<data>/build/tmp/fells4/failfirst_head.txt`); on the working tree 15 OK.
- Working tree OK: test_facfp 17, demo10 25, demo12 13, demo19 9, demo20 15, demo23 21, demo28 6, demo29 19, demo30
  18, use1 14, fells1 11, fells2 9, fells4 15 (`tests1.txt`; demo29 first failed on `frame: black` being accepted:
  the frame values now add only the new second-tier paints, as DEMO-29 decided for black).
- House split on PLACE-3, whole release, evidence facts (`s8_count.py`, HEAD tree vs working tree): before 1,025 of
  1,179 buildings split into 2,956 houses; after 9 into 40 (only `houses` facts). Tall-ground-floor fallback 352 -> 101.
- Rotterdam identity: demo35 flag set (as FELLS-2 section 4) built with the git HEAD tree and with HEAD plus my
  files (final code, hashes `ident_code_final.sha256`): `diff -rq` over 189 output files empty, both builds exit 0
  (`<data>/build/tmp/fells4/ident.sh`, `ident_diff.txt`; outputs `<data>/out/fells4_ident`, 1.1 GB, deletable).
- Browser view: `<data>/viewer/o3e_fellspoint_3/index.html` (56 MB), spots `route start`, `waterfront west`,
  `waterfront east`; screenshots `<data>/derived/fells4_2026-12-08/screens{,2}/`, no console errors. Command:
  VIEW-1 section 2 with `--out <data>/out/fells4`, the PLACE-3 release and the spots in `webview2.log`'s command
  (`<data>/build/tmp/fells4/`).
- The level was built with facade.py before two later edits (a guard for `bays: 0` without ground items, and frame
  values limited to the new paints); neither path is used by this facts file (all frames are white or royal_blue).
  Final code = build tree used for the Rotterdam A/B.

## 6. Residuals
- One reader, by eye; the newest clear photos are from 2020 (2023 views blocked by a tree). Colours are ESTIMATE
  albedo from sunlit and overcast samples. Window columns of the long wall are measured on one near-frontal view.
- Section 1 limits remain.
- `group` keys follow Real Property lots (DEDUCED; a lot holding a house and a rear shed gives them one appearance).
  place_evidence has no unit test for `group` (tested through the facade side only).
- Uncommitted FELLS-5 edits were left out of the level; nothing of FELLS-5 is in it.
- Whether share-alike reaches facts read from CC BY-SA photos is unresolved (as FELLS-3). The level is local only.
- Work files: `<data>/build/tmp/fells4/` (crops from CC BY-SA photos: keep out of the repo; deletable after review).
