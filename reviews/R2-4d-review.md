# R2-4d review: real speed gate on the shipped reader (Windows PC run, commit f15f254, plus uncommitted D2 amendment)

- TASK: R2-4d-review. Role: REVIEWER, read-only. Model: Claude Fable 5.2. Date: 2026-12-16.
- Reviewed: `research/places/r2/R2-4d_NOTES.md`, `R2-4d_ANALYSIS_NOTES.md`, `R2-4d_PREP_NOTES.md`, `tools/R2-4d_RUN.md`,
  `tools/analyse_r24d.mjs`, `tools/analyse_r24d2.mjs`, `results_r24d_win/*`, `R2-4_DESIGN.md` 4.3, 4.4, 10.7-10.10,
  `reviews/R2-4d-prep-review.md`, `reviews/R2-4c-2-review.md`, and the 108 raw files in the data root (`r2/results_r24d_win_raw`).
- What I ran (node, one core, niced): my own scripts over the raw JSON, not the reducer. `test_r24d_reduce.py` once.
  No browser, no network, no Windows access. Nothing written except this file.

## Verdict: ACCEPT-WITH-RESIDUALS

The 3.0 ms gate is MET for `bake=1` under the rule that was written down before the window, and my independent
recomputation from the raw files gives the same numbers. No Windows repeat is required by that rule. The margin is thin
and depends on which tiles are counted (findings 1 and 2), so the acceptance is for the gate as defined, not for
"every L2 tile is under 3 ms". Upload warm (`warmup=1`) stays held and opt-in.

## Findings

| # | Severity | Evidence | Finding | Requested action |
|---|---|---|---|---|
| 1 | MEDIUM | raw `r24d_{1,2,3}_30_stream_bake.json` (`prof.units`, `prof.parts`, `prof.main`); `analyse_r24d.mjs:225-229`; `R2-4d_PREP_NOTES.md:21` | LOCAL-MEASURED. The gate population is the 19 L2 tiles first shown during the run. The 6 tiles shown at boot are excluded (pre-registered). Over all 25 L2 tiles the bake build + warm median alone is 2.93 / 3.10 / 3.17 ms per rep (this is the "measured 2.9" quoted in NOTES:42). The notes do not say that this second reading sits on the line. | Record both readings in the notes. Do not change the gate. |
| 2 | MEDIUM | same raw files; `tools/r24d-uv.json` (draws per tile) | LOCAL-MEASURED. The 19 run tiles have a median of 75 draws; the Fells L2 median is 99. For the 8 run tiles with >= 99 draws the bake build + warm median is 3.10 ms (classic 4.62, upload 2.40). For the 11 lighter tiles it is 1.90. DEDUCED: bake alone passes on this route's tile mix, not on a dense tile. | State this limit beside the gate result. It is the main argument for clearing the upload-warm holds. |
| 3 | MEDIUM | `analyse_r24d2.mjs:446-447, 457`; `analyse_r24d.mjs:418`; `reviews/R2-4d-prep-review.md:25`; raw `t.dt` of all 54 flies | The amended dt rule is justified in form but passes with zero margin, and blindness cannot be shown (section 2). `dt max` is a poor per-run statistic. | Keep the amended rule as a coarse guard. Add missed-vsync count and summed excess per run to the report, and use those for any judgement about hitching. |
| 4 | LOW-MEDIUM | raw `t.dt`, 30 m/s streams | LOCAL-MEASURED. Bake does not reduce missed vsyncs. Frames over 16.8 ms at 30 m/s: classic 13 / 14 / 13, bake 16 / 15 / 19, upload 12 / 13 / 15. Summed excess: classic 232 / 248 / 215 ms, bake 315 / 248 / 331 ms, upload 215 / 215 / 248 ms. At 13.9 m/s bake is lower than classic (18 / 17 / 14 against 21 / 20 / 20). Three reps, no consistent direction. | Report it. Do not claim smoother frames from bake. |
| 5 | LOW | `R2-4d_NOTES.md:33`; `R2-4d_RUN.md:100`; `report-D2.json` `summary.upload.bake.showFrames` | The notes give the upload show-frame increase as +0.7 ms. That is against classic. The pre-registered contrast is against bake: p50 0.9 ms, reps 0.6 to 0.9, limit strictly below 1.0, timer step 0.1 ms. Absolute show frame p50 0.9 against a limit of 1.0. It passes by one timer step. | Correct the notes. |
| 6 | LOW | `R2-4d_NOTES.md:58`; raw `r24d_pixel_{classic,bake}.json` | The notes call the classic-to-bake pixel difference "edge-pixel flips". LOCAL-MEASURED: in the marking view 15,545 of 16,150 changed pixels differ by 1 of 255 and are scattered over textured surfaces. Only 120 pixels differ by 17 or more, and 111 of those sit on existing edges (section 5). The attribution is sound, the description is not. | Correct the wording. |
| 7 | LOW-MEDIUM | pixel views in raw `views[*].world`; `R2-4d_RUN.md:104`; `R2-4d_PREP_NOTES.md:31` | The three views are 574 x 203 and taken from 759 m, 150 m and 11 m above ground. None is a street-level facade close-up. The recipe says insufficient facade detail holds visual acceptance. The bake "VISUAL OK" in D2 covers exactness of grouping only. | One facade close-up set on the main PC before a default flip (section 5). |
| 8 | LOW | `R2-4d_ANALYSIS_NOTES.md:19-27`; vendored `three.min.js` r147 (pinned child `r24d/vendor`); `compiler/web/static/view.js:34-41`; `reader.js:614-631` | The 948-triangle explanation is sufficient as DEDUCED and I confirmed its two source facts. It is not measured on GL. Holding upload is correct procedure and costs nothing. | One confirming local run, then fix the fixture, not the assertion (section 3). |
| 9 | LOW | `results_r24d_win/isolation_polls_D.txt:1, 6, 8, 13` | Four of 16 polls show total CPU 71 to 77 % while own is 2 to 3 % and foreign 0.5 to 12 %. About 70 % is unattributed. DEDUCED: probably browser children not counted as "own", but the file cannot show that. Arms are interleaved and rep spread is small, so the comparison is not threatened. | Fix the poll script's accounting before the next window. |
| 10 | LOW | `R2-4d_RUN.md:34, 106`; `results_r24d_win/` | The recipe asks for `RUN_D.md`, a sanitized drive summary, and a record of the actual GL renderer, driver and power plan. None is in the committed folder and no raw result carries a renderer string. Hardware rendering is DEDUCED from frame cost (about 660,000 triangles per steady frame at 60 Hz with a few ms of frame work), not recorded. | Add the sanitized record if it exists on the Windows PC. Capture the renderer string in the result next time. |
| 11 | LOW | `git status` | `analyse_r24d2.mjs`, `r24d2-tools.sha256`, `report-D2.json`, `R2-4d_ANALYSIS_NOTES.md` and 66 added test lines are uncommitted. The D2 pin is not yet in history. | Commit them together with the decision. |
| 12 | INFO | `R2-4_DESIGN.md:578` (D3 in PREP_NOTES:39) | The steady over-draw tolerance was left "awaiting evidence". Setting it now is another rule written after seeing the data. | Say so when it is set, and set it from a stated frame budget, not from the observed 1.68x. |

No identifier leak found (section 7).

## 1. Is the gate met? Independent recomputation

Method (mine, from raw only). For each 30 m/s stream run: sum `build` unit ms per tile; split each `warm` unit over its
tiles by group share; take the run-phase frame where the tile is first shown and charge the positive part of (render
of that frame minus the median render of the next five frames), divided by the number of tiles first shown in that
frame; add the deferred term (ordinary least squares slope of outside-GL ms on vertex-array count with draw count as
covariate, unmasked frames, floored at zero, times non-show vertex arrays per shown tile). p50 is nearest-rank, the
10th of 19 values. I did not reimplement the bootstrap, so I cannot confirm the within-run low and high slopes.

LOCAL-MEASURED (my numbers, ms):

| Rep | classic p50 | bake p50 | upload p50 | bake minus classic | upload minus classic | upload minus bake | tiles over 3.0 (c / b / u of 19) |
|---|---|---|---|---|---|---|---|
| 1 | 4.307 | 2.457 | 1.906 | -1.850 | -2.402 | -0.551 | 15 / 4 / 2 |
| 2 | 3.903 | 2.617 | 1.919 | -1.286 | -1.983 | -0.697 | 15 / 8 / 2 |
| 3 | 3.822 | 2.624 | 1.817 | -1.198 | -2.005 | -0.807 | 14 / 8 / 2 |
| median | 3.90 | 2.62 | 1.91 | -1.29 | -2.01 | -0.70 | |

These equal `report-D.json` and `report-D2.json` to three decimals. The shown tile id sets are identical across the
three arms in every rep. Raw hashes: 108 of 108 match `raw_D_sha256.txt`.

How the pieces are formed:

- Samples: 19 run-first L2 tiles per run. Bake per-tile range 0.2 to 5.3 ms, per-run mean 2.47 / 2.69 / 2.74 ms.
- Paired delta: difference of the two per-rep p50s within the same rep, then the median of three. All three are
  negative; the smallest is -1.20 ms against a rep spread of 0.17 ms (bake) and 0.49 ms (classic).
- "Paired bounds -1.89 .. -1.30" (NOTES:29) are attribution bounds (low with low, high with high), not a statistical
  interval. Same for the cross bounds.
- The deferred term is noisy: 0, 0 and 0.175 ms in the three bake reps. Without it the bake p50s are 2.457 / 2.617 / 2.449.

Does the straddle matter? DEDUCED: no, for acceptance under the written rule.

- The "high" estimate (3.1 ms; my reconstruction without the deferred term gives 3.1 / 2.8 / 3.5 per rep) charges every
  tile the full shared warm unit and the full show-frame excess. It double counts shared work by construction. It is
  an attribution ceiling, not a confidence bound.
- The recipe fixed this before the window: "A high attribution endpoint alone cannot change the measured point
  verdict" (`R2-4d_RUN.md:100`), and design 10.7 took the same reading for the probe (`R2-4_DESIGN.md:576`).
- The repeat trigger is a rep span that includes 3.0. The bake rep span is 2.457 to 2.624. `decision.repeat` is false.
- Independent corroboration: the earlier probe window predicted 2.638 ms for this arm (design 10.7); the real
  implementation measures 2.62 ms. Different harness and day, same PC, so partly independent.
- The profiled harness wraps GL calls, which adds cost. DEDUCED: the absolute bake number is therefore not flattered;
  the saving against classic may be somewhat overstated because classic issues more wrapped calls.

A Windows repeat would not change the decision unless a rep p50 moved by 0.38 ms, more than twice the observed spread.
ESTIMATE: not worth a window. The real uncertainty is not rep noise but tile mix (findings 1 and 2), and a repeat on
the same route cannot address that.

Gate status by arm: classic 3.90 FAILS (expected, it is the control). Bake 2.62 MET. Upload 1.91 MET with wide margin,
including on dense tiles (2.40 ms).

## 2. The dt amendment

Facts, LOCAL-MEASURED from raw `t.dt`:

- Frame intervals are quantised to vsync multiples (16.7, 33.3, 50.0, 66.7 ms). "dt max" is therefore the largest
  number of consecutive missed vsyncs in a run of 670 to 4,060 frames.
- Classic stream dt max: 50.0 / 50.1 / 50.1 at 13.9, 50.0 / 50.0 / 33.4 at 30, 50.0 / 50.0 / 33.4 at 82. The notes are right.
- Even the ORACLE runs, which preload everything, have a 33.3 ms frame in 14 of 27 runs, with 2 to 6 ms of main-thread work in
  that frame. So the absolute 16.8 ms rule fails without any streaming at all. It measured the headless compositor,
  not the reader.
- In the long frames the main-thread work is 3 to 18 ms. Long frames cluster at the same frame indices in all
  three arms (about 461-476 and 1394-1407 at 13.9; 154-166 and 585-606 at 30).
- Bake 13.9 rep 1: one 66.7 ms frame at index 1407 with 9.1 ms of work. Same-rep classic: 50.0 ms at index 1411.
  One extra missed vsync, at the same place on the route.

Judgement:

- Justified. The original rule could not separate arms because the control and the oracle fail it.
- Not invented after the fact. The relative form was offered by the prep reviewer before the window
  (`reviews/R2-4d-prep-review.md:25`), and the tolerance and the comparison were already in the pinned reducer for 82 m/s
  (`analyse_r24d.mjs:418`, strict greater than classic + 16.7). The amendment applies that same expression to all speeds.
  I checked the arithmetic: `66.7 > 50 + 16.7` is false in binary64, so the pinned expression passes this run without
  the new tenths comparison. The amendment also turns the 82 m/s flag into a gate, which is stricter than before.
- Could it have been tuned? The treatment dt values were in the same report as the classic ones, so I cannot verify
  that the choice was made on classic data only. Because dt is quantised, the only possible tolerances are 0, 1, 2
  frames. Zero fails bake, one passes exactly. The chosen value is the smallest that passes. It is also the value
  already written down. Label: the pass is real but has no margin.
- Too lax? As a guard against a gross regression, no. As evidence of equal smoothness, yes: a maximum over thousands of
  frames, three reps, with single events deciding it, says little. Finding 4 gives the counts, and they show no
  improvement from bake at 30 m/s.
- Late frames are 0 in all 54 fly runs (confirmed from `t.late`). That criterion is unaffected.

## 3. The 948 triangles

Evidence chain:

- LOCAL-MEASURED (raw): unculled check, classic / repeat / perDraw / bake 2,252 calls and 2,568,445 triangles; upload
  2,252 calls and 2,567,497. The three culled checks are identical between bake and upload. Pixels identical in all three views.
- DEDUCED, confirmed by me in source: the sky is `SphereGeometry(4000,32,16)` with `renderOrder=-1` and a
  ShaderMaterial (`view.js:34-40`), 960 triangles. `warmRender` under `warmup=1` substitutes a cheap ShaderMaterial
  (`reader.js:614-631`), so no standard material is rendered before the first check. In the vendored r147,
  `render()` calls `this.info.reset()` after the shadow pass, and a standard material looks up its environment
  through the cube-UV cache at program setup. A cache miss runs the PMREM generator, which calls `render()` again.
- Arithmetic: 960 sky triangles lost, 12 blur triangles left, difference 948. One call lost, one left, so calls are equal. Both
  observed numbers match exactly, and the analysis reports no tile, chunk or draw with 948 or 949 triangles.

Sufficient? As an explanation, yes (DEDUCED, strong: two exact numbers, mechanism present in the pinned source, culled
checks and pixels equal). It is not LOCAL-MEASURED: no trace of the nested reset exists in the raw files. I did not
rerun Codex's recording-renderer replay.

Is the hold right? Yes, and it is not over-strict in effect. The triangle equality was a pre-registered assertion; an
unmeasured explanation should not clear it. Upload is opt-in and off by default, so the hold blocks nothing. To clear
it: one run of the pixel fixture on the main PC with `warmup=1`, recording `renderer.info` reset count and render depth
around the first unculled render, or simply repeating the unculled check a second time (prediction: 2,568,445). Then
change the fixture so the environment exists before the check. Do not relax the assertion.

## 4. The old fit formula

Confirmed: a model-validity warning, not a gate failure. LOCAL-MEASURED from `report-D2.json`: 9 classic runs are
rank deficient (objects equal groups in classic, so the columns are collinear), 16 treatment runs disagree by more
than 15 %, 2 upload runs agree; 25 of 27. The fitted object coefficient is negative in all six 30 m/s treatment runs
(-0.06 to -0.34), which shows the model is not identified on 25 tiles. Design row 4d does list "3.5's formula within 15 %", so
`formulaPass` false is a recorded criterion miss; the recipe and prep notes give the measured charge the verdict
(`R2-4d_PREP_NOTES.md:21`). Record it in the design as "formula retired for bake, not refitted". One caution: the
"measured" side of that check is the all-25 median of finding 1.

## 5. Pixels

LOCAL-MEASURED from the raw RGBA (574 x 203, classic against bake):

| View | Changed | Delta 1 | Delta 2-16 | Delta >= 17 | Of those on an existing edge | Largest connected patch |
|---|---|---|---|---|---|---|
| overview | 1,230 | 422 | 376 | 432 | 409 | 8 px |
| east | 4,262 | 3,216 | 620 | 426 | 417 | 10 px |
| marking | 16,150 | 15,545 | 485 | 120 | 111 | 316 px, mean delta 1.9 |

- No alpha change. Mean signed luminance change -0.001 to -0.007 of 255. Least-squares global image shift below 0.003 px.
- In the marking view the 1-step noise covers textured asphalt and paving and is absent on the flat white paint lines.
- Same-layout controls are exact (0 pixels), so grouping and upload warm add nothing. Numeric UV: 0 changed components.

Judgement: the attribution to layout-2 position quantisation is sound (DEDUCED). A lighting or normal change would
show on flat-coloured areas and shift the mean; it does not. A mip level, texture-array or UV change would give
correlated patches with larger deltas; the largest patch is 316 px at mean 1.9. What remains is sub-texel movement of
sample points (1-step noise on textured surfaces) and coverage changes on edges (the large deltas).

What is not bounded: the views are small and far (finding 7). ESTIMATE: at the fly resolution (2,541 x 1,055, 45
degrees vertical, about 90 degrees horizontal) one pixel at 5 m is about 3.9 mm, and the cross-layout distance is up
to 5.9 mm (`R2-4_DESIGN.md:579`). So a facade at 5 m can move by up to about 1.5 pixels between layouts. That is a difference between two
equally accurate copies, not an error against the source; each layout is inside its own budget.

To bound it I would measure, all without a GPU window on Windows:

1. Offline, per camera: project every vertex of both layouts and report the maximum screen displacement in pixels
   at 2,541 px width, for three street-level cameras 3 to 5 m from a facade.
2. Offline, per facade triangle: position difference mapped through the UV Jacobian, maximum texel shift at mip 0.
3. Byte comparison of normals between layouts (the UV tool does not read them).
4. On the main PC: the existing fixture at full size with a street-level facade view, classic / perDraw / bake, and the
   delta histogram above as the pass rule (for example: deltas of 17 or more only on existing edges, no connected patch
   with mean delta above 4). Also one view of road paint at a grazing angle for depth near-ties.

## 6. Can `bake=1` become the default (branch C)?

Gate side: yes. A2 can move from "provisionally accepted" to accepted on this evidence.

Default flip: reasonable as a separate, reversible slice, not as part of this sign-off. Residuals to settle first:

- Over-draw, LOCAL-MEASURED: steady culled frames 1.68x calls, +9.2 % triangles, render delta p50 0.0 to 0.1 ms
  (unpaired medians 0.0 to 0.3 ms). In the close-up pixel view it is larger: 119 to 419 calls (3.5x) and +17 % triangles.
  Harmless on this GPU. HYPOTHESIS: on a draw-call-bound device it may not be. No tolerance exists yet (finding 12).
- First view, LOCAL-MEASURED: bake passes all ten medians; first frame is 16 to 19 ms slower in two views and faster in
  three; view-complete is faster in four of five. First-frame samples are bimodal (classic pendry 356 / 212 / 214), so
  three loads cannot resolve 50 ms. The upload "fail" (277 against 264) and the bake "pass" are both weak.
- Dense tiles (finding 2): bake alone is at about 3.1 ms on tiles of median density. Upload warm gives the margin, and it
  is held for the triangle check, the pendry first frame and a show-frame increase one step under its limit.
- Missed vsyncs do not improve with bake (finding 4). U1 is met by no arm (largest non-compile unit 5.7 to 11.7 ms in bake).
- Facade close-up check not done (finding 7). Transparent materials are refused in layout 2 (design 10.9, O1).
- Evidence is one GPU, one driver stack, headless.

Recommended conditions for the flip: keep the classic path and an off switch; rerun the reader tests with the default
inverted; do the facade check of section 5; set the over-draw tolerance from a frame budget. Keep `warmup=1` opt-in
until its three holds are cleared, then measure it again; it is the arm that actually has margin.

## 7. Test and process quality

- Raw hashes: 108 of 108 verified by me. Tool pins: 10 of 10 and the D2 pin verify. `report-D.json` and
  `report-D2.json` hashes match the notes. D has a UTF-8 BOM, D2 does not. The summaries I compared (charged, deltas,
  low and high, steady, first view, placebo) are identical between D and D2.
- `test_r24d_reduce.py`: 19 passed (one run, 9.4 s).
- `r24d__done.json`: 107 of 107, attempt 1, no errors. Late frames 0 everywhere. Placebo gate inside its limit.
- Void first attempt: handled as the recipe demands (fresh folder, fresh plan, nothing pooled, recorded in the notes).
  I cannot inspect the preserved folder on the Windows PC. The identical plan hash is expected; the plan is deterministic.
- What should have been done differently:
  1. The absolute dt rule was chosen with no 30 m/s data although the reviewer offered the relative form. The
     smoke run or the prior window's raw files could have supplied classic dt first.
  2. The launcher detachment cost one attempt; the recipe should have said how to keep the session alive.
  3. The recipe's own return list was not followed (finding 10).
  4. The notes should surface the all-25 and dense-tile readings and the 0.9 ms upload contrast (findings 1, 2, 5).
  5. Isolation polls should account for total CPU (finding 9).
- Identifier scan of `results_r24d_win/`, the three R2-4d notes, the recipe, the prep review, the two handoffs, the
  smoke notes and the new tools: no IP address (only a loopback literal in the prep review and the Chrome version
  string), no user name, host name, home path, mail address or MAC address. The six PNGs carry no text chunks. GPU app
  names in the polls are replaced by `[sanitized]`. The notes name the GPU model and "Steam helper"; neither identifies
  the machine. Clean.

## Limits of this review

- I did not rerun either reducer, the bootstrap bounds, the placebo gate, Codex's offline renderer replay or its camera
  cross-check. I did not open the Windows PC, its logs or the void attempt.
- My pixel statistics come from the three small views only.
- Agreement between my numbers and the reducer's is agreement on arithmetic from the same raw files, not a second measurement.
