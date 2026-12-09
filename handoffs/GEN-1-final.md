# GEN-1 final: scale class, storey profiles and class bay module (opt-in `--facade-scale`), 2026-12-09

Role: designer+implementer, CPU only. Model: Claude Opus. Nothing committed; no GPU; nothing copied to ~/bnge-tests.
`<data>` = the data root. Labels as in AGENTS.md. Design note (written before the code):
compiler/adapters/beamng/DESIGN_GEN1.md; pointer DESIGN.md 15.9. Checkpoints GEN-1-1..3. Gate G6
(lidar_shapes.py assess), ownership_exact.py and validate/policy.py untouched. Private local build (PRIVATE photo
facts in the level); nothing private in the repository.

## 1. Mechanism (opt-in; DESIGN_GEN1.md)
- ONE class per building, `scale_class` (domestic / civic / commercial) from the released mass footprint (projected
  up-facing area, read once in `Facades.__init__`), family after the year fact, use evidence (observed `use`, release
  `usage`, release `osm_building`), `houses` fact. `domestic` (residential evidence, houses, or footprint < 800 m2,
  or large post-1940 of unknown use) is the old path, byte-identical. civic = large pre-1940 masonry; commercial =
  large post-1940 with known non-residential use. All thresholds/weights ESTIMATE, fixed before scoring.
- (B) Storeys: `fit_profile` (ground weight 1.25 civic / 1.3 commercial, attic 0.8 from 4 storeys in civic). An
  observed or release storey count is taken when its storey lies inside the class bounds (civic 2.8-7.5 m,
  commercial 3.0-5.0 m, down to 2.6 m for an observed count), also where the old 2.6-4.2 m fit refused it (it is
  then credited); else the count nearest the target (release `facade_storey_mm`, observed `storey_m`, else class
  target). Every storey consumer reads the lines through `storey_z` / `storey_rows` / `storey_of` (old expressions
  without a profile); per-wall own eaves (FELLS-6) refit the profile (`_wall_plan_scale`, `profile_fits`). Windows
  take `win_h` x their own storey height (ground too).
- (A) Bays: `_bay_grid` is the one bay decision: civic/commercial bay = k x the wall plan's standard storey,
  k 0.7-0.9 entered at the drawn bay's position in the family range (no new random draw), odd count on walls of 3+
  modules, equal bays (mirrored), doors mirrored about the wall centre (`sym_doors`); observed `bay_m` and
  `wall_layout` win.
- Record `floors.profile`, `scale {class, k, bay_m?}`, per-wall `floors.profile`; report `scale`, `floors.profile`,
  `summary.by_scale` (only with the flag); `check_layout` validates them. run.py/build.py `--facade-scale`.

## 2. Tests and identity (LOCAL-MEASURED)
- compiler/tests/test_gen1.py 14 OK (`<data>/build/tmp/gen1/tests_gen1.txt`). Fail-first: HEAD tree 13 of 13 fail
  (6 errors incl. 3 setUpClass, `failfirst_base.txt`); the footprint test also fails on the pre-fix variant
  (`failfirst_prefix.txt`). Regression OK: demo10, demo12, demo19, demo20, demo28, demo29, demo30, facfp, fells4,
  fells6, use1, gen1 on the final code (`tests_final.txt`, 12 of 12 modules OK). Full suite not run.
- Rotterdam demo35 flag set without the flag vs FELLS-8 `rot_new`: `diff -rq` EMPTY, on the first code and again on
  the final code (`<data>/build/tmp/gen1/ident_rot.txt`). With the flag: 337 of 337 domestic layouts identical; 7 civic + 10 commercial.
- Fells with the flag vs PIER-1 package: 1,168 of 1,168 domestic layouts identical; 7 civic + 4 commercial changed.
- `tools/check_public_text.py` clean on every file I wrote.

## 3. Level (LOCAL-MEASURED)
`<data>/out/gen1/`: `o3e_fellspoint_7.zip` (sha256 840133319a5fde17...), PIER-1 release 342b8ba8..., PIER-1 shapes,
FELLS-6 facts, PIER-1 flags + `--facade-scale`. 25 tiles, 2,181,181 visual / 438,320 collision tris (PIER-1
2,280,651 visual). `check --obstruction`: exit 0, pass; route obstruction 0 hits of 6,488 candidates; 3 wheel lines 0
gaps 0 steps; facade lane clearance pass; `check --zip` ok. Facades: windows 30,758 -> 29,071, arches 359 -> 178;
observed floors credited 165 -> 168 (counts the class bounds accept: the benchmark building, 0543, 0599).

## 4. Acceptance (bars from DESIGN_GEN1.md 7, set before scoring; not lowered)
Benchmark building (prior only; no fact added; its observed floors 2 is a FELLS-3 photo reading): profile 7.19 +
5.76 m (13.3 m released wall; the head house is about 20 m real, G6 unchanged).
| Side (BENCH-1 ref) | openings / ref old -> new | rows old -> new (ref) | pitch longest wall old -> new (ref) |
|---|---|---|---|
| N head (16) | 6.19 -> 1.31 | 4 -> 2 (3) | 1.73 -> 3.80 (5.2) |
| W head (15) | 3.47 -> 0.67 | 4 -> 2 (3) | 1.83 -> 4.27 (5.5) |
| W wing (about 50) | 4.24 -> 0.96 | 4 -> 2 (2 + dormers) | 1.81 -> 4.02 (5.5-6) |
| E head / E wing (DEDUCED refs) | 3.73 -> 0.80 / 4.32 -> 0.92 | 4 -> 2 | 1.85 -> 4.95 / 1.79 -> 4.20 |
- M7 within 0.8-1.25 on 1 of 3 read sides (bar 2 of 3): NOT MET (N 1.31, W head 0.67 just outside).
- M8 median bay error -1.2 to -1.7 m on read sides (bar <= 1.0 m): NOT MET; was -3.4 to -4.2 m.
- M6 rows 2 on read sides (bar 2 or 3): met; exact on W wing only (head needs 3: ground + mezzanine + main floor).
Held-out (not used to set the prior):
- Rotterdam civic with a measured `bay_m` (city texture, PRIVATE, not an input): |pitch - bay_m| old -> new: 0.14 ->
  0.40, 0.25 -> 0.25, 0.15 -> 0.31, 0.19 -> 0.09 m; median 0.17 -> 0.28 m. Bar "not worse in median": NOT MET
  (k x fitted storey about 2.2-2.6 m vs measured 2.4-3.0 m). One more building measures 12.8 m (an outlier reading,
  excluded; generated 2.6 -> 2.9 m).
- Rotterdam commercial (10 offices/industrial, no reference): openings 8,755 -> 10,184 (+16 %), pitch about 2.5-3.1
  -> 1.6-2.7 m: denser than before; for offices this is likely WORSE (HYPOTHESIS, not checked against images).
- Fells hand reads (one reader, by eye, ESTIMATE): market hall (OSM way 206041502, civic, 1 storey observed): long
  side openings 29 -> 15 vs about 9-11 read, pitch 1.88 -> 3.64 vs about 5-6 m, rows 1 = 1 (better, still dense).
  Way 337507932 (commercial, two facades in one footprint): street side 36 -> 39 vs about 30 read, pitch 2.93 ->
  2.70 vs about 3.2 m, rows 3 = 3 (slightly WORSE).
- Fells per class openings: civic 7 buildings 2,538 -> 972; commercial 4 buildings 846 -> 725 (one parking garage
  97 -> 122 on one side: 5 storeys of 2.86 m from its OSM levels tag); domestic 29,909 = 29,909.

## 5. Looked at (flat-colour software renders, NOT the game; `<data>/build/tmp/gen1/render_gen1/`, side by side
with BENCH-1 renders and photos: `<data>/build/tmp/gen1/img/compare_bench1.png`)
- North front: reads as a two-storey civic hall: tall ground windows, a row of round-arched main-floor windows at
  about 4 m, string course at the storey line, instead of a 4-storey rowhouse grid. Pavilion facets each get their
  own bays (uneven spacing at the facet joints) and the 4 front facets each get a small 2.4 m door that looks tiny in
  a 7 m storey; no portal arch, columns, pediment, attic; the wall is 13.3 m not 20 m.
- West wing: wider bays, 2 rows; still brick, 13.3 m, flat roof (real: 8 m buff masonry, pitched dormered roof).

## 6. Still wrong / next
1. Bay module k (0.7-0.9 x storey) is too small on both the benchmark and the Rotterdam measured buildings; commercial
   bays came out denser than the family draw. Suggested next step (not done, would be tuned on what is now seen):
   a floor at the family bay for commercial, k about 0.9-1.0 for civic, re-scored on a fresh held-out set.
2. No mezzanine row inside a tall ground storey; ground windows of 4 m slots; doors not scaled to the storey.
3. Composition is per released facet: pavilion jogs break the rhythm; doors on every street facet (BENCH-1 item 4).
4. Massing (G6) still holds the head house at 13.3 m and the wing at 13.3 m; materials/parts one per footprint.
5. Rotterdam large civic are few (7) and only 4 have a usable measurement; Fells photos cover few large buildings
   (two read). The 800 m2 threshold and the class rule are unvalidated beyond that; year-only placeholders (1900/
   1920) decide the civic family in Fells.

## 7. Commands (repository root; D=<data>; script `$D/build/tmp/gen1/run_gen1.sh`, heavy steps under
`flock -w 1800 /tmp/o3e-heavy.lock nice -n 19 timeout 5400 prlimit --as=8000000000`, 2 threads, `python -I -B`)
```
$D/build/tmp/gen1/run_gen1.sh build check zipcheck   # Fells level o3e_fellspoint_7 into $D/out/gen1
$D/build/tmp/gen1/run_gen1.sh rot_ident rot_scale    # Rotterdam demo35 without (diff vs fells8_ident) / with the flag
$D/envs/py/bin/python -I -B $D/build/tmp/gen1/eval_layouts.py $D/out/pier1/beamng/facade_layouts.json \
  $D/out/gen1/facade_layouts.json $D/out/gen1/build_report.json $D/build/tmp/gen1/eval_fells.json
$D/envs/py/bin/python -I -B $D/build/tmp/gen1/eval_rot.py $D/out/fells8_ident/rot_new/facade_layouts.json \
  $D/out/gen1_ident/rot_scale/facade_layouts.json $D/out/gen1_ident/rot_scale/build_report.json
$D/bench1/scripts/py.sh $D/bench1/scripts/b1_layout.py $D/out/gen1/facade_layouts.json   # -> layout_gen1.json
$D/bench1/scripts/py.sh $D/bench1/scripts/b1_render.py $D/out/gen1 $D/build/tmp/gen1/render_gen1   # under the lock
$D/envs/py/bin/python -I -B $D/build/tmp/gen1/photos_for.py way/<id> <max m> <min m>   # held-out photo search
O3E_TEST_TMP=$D/build/tmp nice -n 19 $D/envs/py/bin/python -I -B -m unittest discover -s compiler/tests -t . \
  -p test_gen1.py
```
Evidence: `$D/build/tmp/gen1/` (ev_fells.json, ev_rot.json, eval_fells.json, eval_rot.txt, b1_layout_gen1.txt,
img/ photo crops (CC BY-SA, keep out of the repo) and compare_bench1.png). Identity outputs `$D/out/gen1_ident/`
(deletable).

## 8. Files (uncommitted)
New: compiler/adapters/beamng/DESIGN_GEN1.md, compiler/tests/test_gen1.py, handoffs/GEN-1-{1,2,3,final}.md.
Modified: compiler/adapters/beamng/facade.py, build.py, run.py, DESIGN.md (15.9).
