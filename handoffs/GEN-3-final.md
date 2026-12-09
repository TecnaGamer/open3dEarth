# GEN-3 final: bay width from evidence, one bay grid per facade composition (opt-in), 2026-12-09

Role: designer+implementer, CPU only. Model: Claude Opus. Nothing committed; no GPU. `<data>` = the data root. Labels
as in AGENTS.md. Design note + pre-registration: compiler/adapters/beamng/DESIGN_GEN3.md (sections 1-5 hashed BEFORE
any place run or scoring: sha256 2b092feff91e929c... in `<data>/build/tmp/gen3/prereg.sha256`, snapshot
`DESIGN_GEN3_prereg.md`; sections 6-7 added after). Checkpoints GEN-3-1, GEN-3-2. Not touched: lidar_shapes.assess
(G6), ownership_exact.py, validate/policy.py, build.py, run.py, roof_elements.py, DESIGN.md, the scorecard.
Private local build (PRIVATE photo facts in the Fells level and in the Rotterdam fold builds); nothing private in the
repository.

## 1. Outcome: STOP RULE APPLIED (every primary bar failed; nothing tuned after scoring)
| Bar | Result | old path -> GEN-1 -> GEN-3 |
|---|---|---|
| H1 benchmark openings 2/3 sides in 0.8-1.25 | FAIL 0/3 | N 6.19 -> 1.31 -> 2.88; W head 4.00 -> 0.80 -> 2.00; W wing 4.08 -> 0.92 -> 2.04 |
| H2 benchmark pitch err <= 1.0 m | FAIL 0/3 | N -3.47 -> -1.40 -> -3.45; W head -3.67 -> -1.23 -> -3.71; wing -3.94 -> -1.73 -> -3.96 |
| H5 market hall | FAIL | 29 -> 15 -> 29 openings (ref 10); pitch 1.88 -> 3.64 -> 1.88 (ref 5.5) |
| R1 Rotterdam held-out civic (2 folds by building) | FAIL | median abs err 0.172 -> 0.283 -> 0.233 m (n 4) |
| M12 north head symmetry <= 0.3 m | FAIL | 7.10 -> 7.98 -> 14.11 m (grid mirrored; released pavilion facets 5.7 vs 4.9 m: one bay and one door lose their mirror) |
| secondary: H3 fail (rows 2/2/2 as GEN-1), H4 fail (2 doors), H6 fail (1.30), R2 pass (commercial +0.05 %), S1 not met (prior 0.671 vs draw 0.658 m, n 50, paired CI [0, 0]) | | |
Why (DESIGN_GEN3.md 7): Fells has 0 non-domestic bay facts, so the prior cannot fire and the fallback (family draw,
as the task ordered) restores rowhouse density on every civic building (Fells civic openings 972 -> 1,600; old
2,538); Rotterdam has 5 non-domestic facts (one a 12.8 m non-bay reading), fold A's pool fell below the n >= 3 rule;
lidar wall returns are too sparse for periodicity (median 0.065 points/m2 on 2,868 walls). Proposal: no automatic
estimator beats observed facts here; invest in observed per-wall facts (window-column counts on registered street
images or textures, blind-checked); keep the composition grid only as an opt-in geometry rule with GEN-1's module
until then; the fallback choice (family draw vs GEN-1 module) is a user decision per place.

## 2. Mechanism (facade.py; opt-in `Facades(bays="evidence")`, needs the scale class; non-domestic only)
- `bay_prior` (pure): median bay of the same class and family among the observed samples of the run, own sample
  excluded, n >= PRIOR_MIN_N = 3, no pooling across classes; carries n, quartiles, stratum, licence classes, sources.
- `Facades._bay_pool` (samples: `bay_m` facts, else wall_layout length/bays; class/family without a draw; after the
  loader's licence filter), `_bay_evidence` (observed bay_m > [periodicity slot, no producer] > prior > family draw),
  `_comp_plan` + `comp_grid` + `compositions` (GEN-2 grouping rule): one odd, centred bay grid per composition,
  bays dropped at jogs where the window does not fit, entrances `sym_doors` on the composition grid.
- Record `scale.bays`, `compositions`; report `scale.bays`, `summary.by_bay_source`, `bay_prior`; `check_layout`
  validates them (`_ok_bays`). Buildings with band/ground-band/balcony-run/oriel keep a per-wall grid (counted
  `skipped.comp_grid_uniform_consumer`).
- CLI wiring NOT done (build.py/run.py are ROOF-1's this round). Proposed patch: run.py `b.add_argument(
  "--facade-bays", choices=["evidence"], default=None)` and pass `facade_bays=a.facade_bays`; build.py parameter
  `facade_bays=None`, `if facade_bays and not facade_scale: raise ValueError("--facade-bays needs --facade-scale")`,
  and `bays=facade_bays` in the `FA.Facades(...)` call. My builds used the driver `<data>/build/tmp/gen3/build_gen3.py`
  (wraps `Facades.__init__` with `bays="evidence"`, then `run.main` unchanged).

## 3. Tests and identity (LOCAL-MEASURED)
- compiler/tests/test_gen3.py 9 OK; on a HEAD archive 3 setUpClass errors, 0 of 9 run (`failfirst_head.txt`; the
  failure is the missing mode, not a behavioural shim).
- Regression OK: gen1, demo10, demo12, demo19, demo20, demo28, demo29, demo30, facfp, fells4, fells6, use1
  (`tests_regress.txt`; demo30 failed once because my helper sat under `check_layout`'s `@_fail_closed`; fixed and
  rerun OK). Full suite not run.
- Domestic identical with the mode: Fells 1,168/1,168 vs GEN-1; Rotterdam open-only 337/337.
- Rotterdam demo35 without flags vs FELLS-8 `rot_new`: `diff -rq` EMPTY (`ident_rot.txt`). Rotterdam
  `--facade-scale` alone vs GEN-1 `gen1_ident/rot_scale`: `diff -rq` EMPTY (`ident_rot_scale.txt`).

## 4. Level (LOCAL-MEASURED)
`<data>/out/gen3/o3e_fellspoint_11.zip` (sha256 2cd6e774ee563a19...): PIER-1 release 342b8ba8..., PIER-1 shapes,
FELLS-6 facts, PIER-1 flags + `--facade-scale` + the evidence mode. 25 tiles, 2,237,713 visual / 438,320 collision
tris. `check --obstruction` exit 0, pass: 0 hits of 6,488 candidates, 3 wheel lines 0 gaps 0 steps (max |dz| 0.0213
m); `check --zip` exit 0. Facades: windows 29,676, doors 1,968; by_bay_source: family draw 11 (all non-domestic).
Caveat: built on a working tree that also holds ROOF-1's opt-in build.py/run.py edits (flag not passed).

## 5. Looked at (flat-colour software renders, NOT the game; `<data>/build/tmp/gen3/render_gen3/`, vs
`<data>/build/tmp/gen1/img/compare_bench1.png`)
- North front: one continuous rhythm across the pavilion joints and a centred grid (GEN-1 had per-facet spacing
  jumps), but 22 narrow 1.8 m bays per row where the photo shows 9 wide bays with a portal arch; 2 doors visible.
- NW oblique / wing: a long, uniform row of narrow arched windows, mill-like; worse than GEN-1's wider bays and
  still unlike the real low, light, dormered wing.

## 6. Commands (repository root; D=<data>; heavy steps under `flock -w 1800 /tmp/o3e-heavy.lock nice -n 19 timeout
5400 prlimit --as=8000000000`, 2 threads, `python -I -B`, O3E_TEST_TMP=$D/build/tmp)
```
$D/envs/py/bin/python -I -B $D/build/tmp/gen3/wall_density.py $D/out/gen1/facade_layouts.json   # lidar feasibility
$D/envs/py/bin/python -I -B $D/build/tmp/gen3/make_folds.py $D/derived/use1_facade_obs_2026-12-08/facade_observations.json \
  $D/out/gen1_ident/rot_scale/build_report.json $D/build/tmp/gen3                               # folds.json, facts_fold{A,B}.json
$D/build/tmp/gen3/run_gen3.sh build check zipcheck rot_foldA rot_foldB rot_g3 rot_ident rot_scale_ident
$D/envs/py/bin/python -I -B $D/build/tmp/gen3/score_gen3.py fells $D/out/pier1/beamng/facade_layouts.json \
  $D/out/gen1/facade_layouts.json $D/out/gen3/facade_layouts.json $D/out/gen3/build_report.json $D/build/tmp/gen3/score_fells.json
I=$D/out/gen3_ident; $D/envs/py/bin/python -I -B $D/build/tmp/gen3/score_gen3.py rot \
  $D/out/fells8_ident/rot_new/facade_layouts.json $D/out/gen1_ident/rot_scale/facade_layouts.json \
  $I/rot_foldA/facade_layouts.json $I/rot_foldB/facade_layouts.json $D/build/tmp/gen3/folds.json \
  $I/rot_foldA/build_report.json $I/rot_foldB/build_report.json $I/rot_g3/facade_layouts.json \
  $I/rot_g3/build_report.json $D/build/tmp/gen3/score_rot.json
$D/envs/py/bin/python -I -B $D/build/tmp/gen3/score_gen3.py s1 $D/out/fells8_ident/rot_new/facade_layouts.json \
  $D/out/gen1_ident/rot_scale/build_report.json $D/derived/use1_facade_obs_2026-12-08/facade_observations.json \
  $D/build/tmp/gen3/score_s1.json
$D/bench1/scripts/py.sh $D/bench1/scripts/b1_render.py $D/out/gen3 $D/build/tmp/gen3/render_gen3   # under the lock
O3E_TEST_TMP=$D/build/tmp nice -n 19 $D/envs/py/bin/python -I -B -m unittest discover -s compiler/tests -t . -p test_gen3.py
```
Evidence: `$D/build/tmp/gen3/`. Rotterdam outputs `$D/out/gen3_ident/` (deletable; the fold builds hold PRIVATE facts).

## 7. Open questions for the coordinator/user
- Whether to keep the opt-in code at all (proposal B keeps only the composition grid); whether the fallback is the
  family draw or GEN-1's module (place-dependent; DESIGN_GEN3.md 7 C).
- Whether to fund a per-wall window-column fact producer (proposal A); it is the only route the data supports.
- DESIGN.md pointer for GEN-3 not added (DESIGN.md is in ROOF-1's commit); add one line pointing to DESIGN_GEN3.md.

## 8. Files (uncommitted)
New: compiler/adapters/beamng/DESIGN_GEN3.md, compiler/tests/test_gen3.py, handoffs/GEN-3-{1,2,final}.md.
Modified: compiler/adapters/beamng/facade.py.
