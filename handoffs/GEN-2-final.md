# GEN-2 final: pre-registered calibration of the class bay module, mezzanine row, entrances per composition, 2026-12-09

Role: implementer+measurer, CPU only. Model: Claude Opus. Nothing committed; no GPU. `<data>` = the data root. Labels
as in AGENTS.md. Design note and protocol: compiler/adapters/beamng/DESIGN_GEN2.md (sections 1-4 hashed BEFORE fitting
or scoring: `<data>/build/tmp/gen2/prereg.sha256` + snapshot `DESIGN_GEN2_prereg.md`; sections 5-6 added after).
Checkpoints GEN-2-1, GEN-2-2. G6 (lidar_shapes.assess), ownership_exact.py, validate/policy.py, place_evidence.py and
terms files untouched. Private local build (PRIVATE photo facts in the level); nothing private in the repository.

## 1. Protocol (pre-registered, DESIGN_GEN2.md 2)
- FIT = Rotterdam (place), civic/commercial buildings with a measured `bay_m` (DEMO-12 city texture, PRIVATE; not
  build inputs). HELD-OUT = Fells Point (place, hence building): BENCH-1 sides N head / W head / W wing, GEN-1 hand
  reads market hall (way 206041502) and way 337507932. Contamination disclosed (the designer knew the held-out refs).
- k per class = argmin of mean |pitch - bay_m| by simulating `_bay_grid` on the walls of the GEN-1 Rotterdam record;
  a class with < 3 fit buildings keeps the family bay module. Mezzanine, door and composition priors: ESTIMATE,
  fixed before scoring. Bars H1-H6 (held-out), F1-F2 (fit place), primary H1, H2, H5, F1, F2; stop rule.

## 2. Mechanisms (facade.py, opt-in `--facade-scale`, non-domestic classes only)
- `K_FIT` civic 0.78 (fitted, LOCAL-MEASURED), commercial None -> family module (`scale.module: "family"`).
- `mezz_row`: ground storey >= 5.6 m of a multi-storey profile holds a mezzanine row (top 40 %); record
  `floors.mezz_m` and wall `floors.mezz_m`; storey indices unchanged; skipped where observed ground items exist.
- Class doors: height max(2.4, 0.6 x ground row) (<= row - 0.6), width max(1.15, 0.45 x height) (<= bay - 0.6).
- `compositions` + `_comp_doors`: door-candidate walls grouped (facing <= 20 deg, depth <= 3 m, gap <= 3 m);
  nd = round(Lc / 14 m) entrances symmetric about the composition centre (shop walls keep per-unit shop doors).
- `check_layout` validates the new fields; DESIGN.md section 23 pointer.

## 3. Results (LOCAL-MEASURED; `<data>/build/tmp/gen2/score_fells.json`, `score_rot.json`, `fit_k.json`)
| Bar | Result | old path -> GEN-1 -> GEN-2 |
|---|---|---|
| H1 openings ratio 2/3 sides in 0.8-1.25 | FAIL 1/3 | N 6.19 -> 1.31 -> 2.06; W head 4.00 -> 0.80 -> 1.20; W wing 4.08 -> 0.92 -> 1.26 |
| H2 pitch err <= 1.0 m each side | FAIL 0/3 | N -3.47 -> -1.40 -> -1.40; W head -3.67 -> -1.23 -> -1.23; wing -3.94 -> -1.73 -> -1.34 |
| H3 rows exact 2/3 | pass | N 4 -> 2 -> 3 (3); W head 4 -> 2 -> 3 (3); wing 4 -> 2 -> 3 (2, now wrong) |
| H4 north entrances | pass | 4 per facet -> 3 mirrored within 0.52 m, 2.59 x 1.17 m |
| H5 market hall | FAIL | openings 29 -> 15 -> 15 (ref 10); pitch 1.88 -> 3.64 -> 3.64 (ref 5.5) |
| H6 way 337507932 | pass | 36 -> 39 -> 36 (ref 30); pitch err -0.27 -> -0.50 -> -0.27 |
| F1 Rotterdam civic median abs err <= 0.17 | FAIL | 0.172 -> 0.283 -> 0.396 m (in-sample; LOO median 0.56 m) |
| F2 Rotterdam commercial openings +-10 % | pass | 8,755 -> 10,184 -> 8,573 (-2.1 %) |
- Worse than GEN-1: H1 (scored consistently GEN-1 had 2/3 in range; the mezzanine adds a row on the too-short
  13.3 m wall), wing rows, Rotterdam civic pitch. Better: entrances, head rows, wing pitch, commercial density.
- Fells per class openings (old -> GEN-1 -> GEN-2): civic 2,538 -> 972 -> 1,057; commercial 846 -> 725 -> 709.
- GEN-1 numbers rescored with `score_gen2.py` (reproduces BENCH-1 old counts exactly; GEN-1's own W head/W wing
  counts were 10/48, mine 12/46: wall-assignment difference).
- STOP RULE APPLIED: primary bars H1, H2, H5, F1 fail; nothing tuned after scoring. Root-cause reassessment:
  DESIGN_GEN2.md 6. Summary: class x storey does not predict the bay module (ratios 0.70-1.1 across buildings; with
  the true module equal bays would be within 0.02-0.11 m, post-hoc); grids live on released facets (a 19 m facet
  gives 3.80 m bays for any k 0.70-0.78); M7 is dominated by massing/parts (13.3 m vs 20 m head; wing is a separate
  mass); data n = 4 fit / 2 held-out civic, metric fragile (2-3 qualifying walls per Rotterdam building). Proposed
  next: module as measured per-wall quantity with family fallback (A), one bay grid per composition (B), regional
  prior from all measured walls held out by place (C); score M7 only after massing/parts.

## 4. Invariants and tests (LOCAL-MEASURED)
- compiler/tests/test_gen2.py 12 OK; test_gen1 two assertions updated for the mezzanine row (14 OK). Fail-first:
  HEAD tree 8 errors (missing names, `failfirst_head.txt`); behavioural (HEAD + shimmed GEN-2 constants) 5 of 9
  integration tests fail (`failfirst_head_shim.txt`); the 4 passing are preservation invariants.
- Regression OK: demo10, demo12, demo19, demo20, demo28, demo29, demo30, facfp, fells4, fells6, use1, gen1, gen2
  (`tests_regress.txt`). Full suite not run.
- Rotterdam demo35 without the flag vs FELLS-8 `rot_new`: `diff -rq` EMPTY (`ident_rot.txt`). With the flag: 337/337
  domestic identical. Fells with the flag: 1,168/1,168 domestic identical to PIER-1.
- `tools/check_public_text.py` clean on every repository file I wrote.

## 5. Level (LOCAL-MEASURED)
`<data>/out/gen2/o3e_fellspoint_9.zip`: PIER-1 release 342b8ba8..., PIER-1 shapes, FELLS-6 facts, PIER-1 flags +
`--facade-scale` (as GEN-1 section 7). 25 tiles, 2,184,047 visual / 438,320 collision tris. `check --obstruction` exit
0, pass: obstruction 0 hits of 6,488 candidates; 3 wheel lines 0 gaps 0 steps; facade lane clearance pass (0 hits of
10); `check --zip` exit 0. Windows 29,071 (GEN-1) -> 29,146, doors 1,977 -> 1,971, 8 mezzanine windows skipped.
Caveat: the working tree held ROOF-1's uncommitted opt-in `--roof-elements` edits to build.py/run.py (made 16:44,
before my build; flag not passed). The no-flag Rotterdam identity on the same tree is byte-identical.

## 6. Looked at
Flat-colour software renders (NOT the game), `<data>/build/tmp/gen2/render_gen2/`, compared with the GEN-1 renders and
the BENCH-1 photos in `<data>/build/tmp/gen1/img/compare_bench1.png`.
- North front (v1): now three tiers like the photo (tall ground windows, a square mezzanine row, round-arched main
  floor) and three doors on the pavilion/centre axes instead of four scattered ones. Still unlike the real front: the
  mezzanine row runs across every bay (real: only in the pavilion bays, the centre has a 5-bay portal arch), the bays
  are uniform with uneven spacing at the facet joints, doors (2.6 m) still look small in a 7.2 m storey, no
  columns/pediment/attic, and the wall is 13.3 m, not about 20 m.
- NW oblique (v2) and west wing (v4): the wing repeats the head's three tiers with arched windows along about 90 m;
  the real wing is a lower, light-coloured mass with two window rows and dormers. The mezzanine row reads as a
  chequer of dark patches at grazing angles (the GEN-1 wing render shows the same pattern; likely the splat renderer,
  not checked in game). This is the "wing got worse" of section 3 made visible.

## 7. Commands (repository root; D=<data>; heavy steps under `flock -w 1800 /tmp/o3e-heavy.lock nice -n 19 timeout
5400 prlimit --as=8000000000`, 2 threads, `python -I -B`, O3E_TEST_TMP=$D/build/tmp)
```
$D/envs/py/bin/python -I -B $D/build/tmp/gen2/fit_k.py $D/out/gen1_ident/rot_scale/facade_layouts.json \
  $D/out/gen1_ident/rot_scale/build_report.json $D/build/tmp/gen1/ev_rot.json $D/build/tmp/gen2/fit_k.json
$D/build/tmp/gen2/run_gen2.sh build check zipcheck rot_ident rot_scale   # Fells o3e_fellspoint_9 -> $D/out/gen2;
                                       # Rotterdam no-flag -> $D/out/gen2_ident/rot_new (diff), flag -> rot_scale
$D/envs/py/bin/python -I -B $D/build/tmp/gen2/score_gen2.py fells $D/out/pier1/beamng/facade_layouts.json \
  $D/out/gen1/facade_layouts.json $D/out/gen2/facade_layouts.json $D/build/tmp/gen2/score_fells.json
$D/envs/py/bin/python -I -B $D/build/tmp/gen2/score_gen2.py rot $D/out/fells8_ident/rot_new/facade_layouts.json \
  $D/out/gen1_ident/rot_scale/facade_layouts.json $D/out/gen2_ident/rot_scale/facade_layouts.json \
  $D/out/gen2_ident/rot_scale/build_report.json $D/build/tmp/gen2/score_rot.json
$D/envs/py/bin/python -I -B $D/build/tmp/gen2/diag_posthoc.py <same 3 args as fit_k without the output>  # post-hoc
$D/envs/py/bin/python -I -B $D/build/tmp/gen1/eval_layouts.py $D/out/pier1/beamng/facade_layouts.json \
  $D/out/gen2/facade_layouts.json $D/out/gen2/build_report.json $D/build/tmp/gen2/eval_fells.json
$D/bench1/scripts/py.sh $D/bench1/scripts/b1_layout.py $D/out/gen2/facade_layouts.json
$D/bench1/scripts/py.sh $D/bench1/scripts/b1_render.py $D/out/gen2 $D/build/tmp/gen2/render_gen2   # under the lock
O3E_TEST_TMP=$D/build/tmp nice -n 19 $D/envs/py/bin/python -I -B -m unittest discover -s compiler/tests -t . \
  -p 'test_gen[12].py'
$D/envs/py/bin/python -I -B $D/build/tmp/gen2/shim_run.py   # run inside $D/build/tmp/gen2/head_tree (fail-first)
```
Evidence: `$D/build/tmp/gen2/`. Identity outputs `$D/out/gen2_ident/` (deletable).

## 8. Open questions
- K_FIT civic 0.78 is a scalar fitted on 4 PRIVATE-class measurements and is now in public code: whether a fitted
  summary of PRIVATE facts may be published needs a coordinator/user decision (not assumed).
- Whether to keep the mezzanine row given H1 got worse (it is right on the head rows and wrong on the wing until
  parts exist); whether to keep the fitted k at all (the old family module scores better in Rotterdam).

## 9. Files (uncommitted)
New: compiler/adapters/beamng/DESIGN_GEN2.md, compiler/tests/test_gen2.py, handoffs/GEN-2-{1,2,final}.md.
Modified: compiler/adapters/beamng/facade.py, compiler/tests/test_gen1.py, compiler/adapters/beamng/DESIGN.md (23).
