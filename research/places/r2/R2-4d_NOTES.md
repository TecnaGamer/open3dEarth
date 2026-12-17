# R2-4d: real speed gate on the shipped reader (Windows PC, 2026-12-16)

Coordinator notes. Raw evidence: 108 result files (242 MB) in the data root at `r2/results_r24d_win_raw` (hashes in
`results_r24d_win/raw_D_sha256.txt`, all verified after copy-back). Reducer output `results_r24d_win/report-D.json`
(sha256 580E71CB900851C5B1F1A9F76B297A32416B0548535FDC838767E708D02E23CD), produced by the pinned reducer
(`analyse_r24d.mjs`, pin in `tools/r24d-tools.sha256`) on the Windows PC. Everything below is LOCAL-MEASURED on the Windows PC (RTX 3060,
ANGLE D3D11, headless Chrome from the earlier portable install) unless labelled otherwise.

## What ran

- Fresh project folder, all 273 site pins and the tool pins verified before and after, plan hash identical before and after.
- 107 entries: 5 pixel controls, 45 first views, 3 primes, 54 flies (3 reps x 3 speeds x 3 arms x oracle/stream pairs).
  Started 7:34 PM EST, finished 8:17 PM EST. Retries 0, errors 0, no STOP, drive exit 0.
- Isolation polls every ~3 min (16 polls): foreign CPU peaked at 12.4 % during browser launch, otherwise <= 3.2 %; no foreign
  BeamNG, game, python or build process; no foreign GPU app other than the desktop/lock-screen/Steam helper that was idle.
- VOID FIRST ATTEMPT (recorded, preserved on the Windows PC, folder `r24d_win`): started 7:26 PM EST, the driver died after
  4 of 107 entries because the remote shell session that launched it ended (Windows kills children of that session). No
  results were used; per the recipe a fresh folder and a fresh plan were used for the second run. Lesson for the recipe:
  the run must stay attached to a live remote session (or a scheduled task), never detached from a launcher that returns.

## Speed gate (measured charged cost per L2 tile at street 30 m/s, median of three reps of the per-rep p50)

| Arm | rep p50 values (ms) | median | vs limit 3.0 ms |
|---|---|---|---|
| classic (control, old path) | 4.31, 3.90, 3.82 | 3.90 | FAILS |
| bake=1 (chunk meshes) | 2.46, 2.62, 2.62 | 2.62 | passes |
| bake=1 + warmup=1 (opt-in upload warm) | 1.91, 1.92, 1.82 | 1.91 | passes |

- Paired bake minus classic: -1.29 ms (paired bounds -1.89 .. -1.30; cross bounds -3.19 .. -0.29). Upload minus classic: -2.01 ms.
- Reducer decision: speedPass true for both treatments; bake `uncertain: true` because the treatment's high estimate (p50 3.1 ms)
  straddles the 3.0 line, so the reducer says REVIEW BOUNDS for bake (point estimate passes, bounds straddle); upload is not uncertain.
- Late frames: 0 in every run at 13.9 / 30 / 82 m/s, all arms. Pop at 82: bake delta -0.0024 (u1 popDelta), upload +0.0024.
- Show-frame: bake increase 0 ms; upload +0.7 ms (limit strict < 1.0 ms: passes).
- U1 (unit rule 1 ms) is reported, not claimed.

## Findings the reducer flagged (each needs a decision or a fix)

1. D1 dt rule is unattainable: in the OLD (classic) arm the stream dt max is 50 ms (33-50 ms) at all three speeds in 9 of 9 runs, so
   `flyPass` (dt max <= 16.8 at 13.9 and 30) is false for every arm including the control. A rule that the control fails cannot
   separate treatments. Amendment (to be reviewed): compare dt max with the same-rep classic (aboveClassic flag, tolerance one frame 16.7 ms), report all.
   Observed: bake dt max never exceeds same-rep classic by more than one frame (13.9 m/s rep 1: 66.7 vs 50.0, equal to +16.7 ms, i.e. at the tolerance).
2. Fit cross-check: 25 of 27 stream runs show `rankDeficient` (classic) or `disagreement` (bake/upload predicted 3.8 vs measured 2.9 ms). The
   old per-unit formula was fitted on the old path and does not model chunk meshes; it is a model-validity warning, not a measured result.
   The measured charge is the gate. Do not use the formula for bake without refitting.
3. Upload arm, first view `pendry_firstFrameMs`: 277 ms against classic 214 ms (limit classic + 50 ms = 264): +63 ms, one of ten first-view medians. The
   upload warm is opt-in and off by default.
4. Upload arm draws 948 FEWER triangles in the unculled whole-scene check (2,567,497 against 2,568,445 in classic, repeat, per-draw and bake;
   draw calls equal). Pixels in the three views are identical to bake. Cause not found. This is what raised the reducer's "unculled oracle"
   assertion, which made the pinned reducer report `visual: error` and disposition HOLD VISUAL (D2 says a pixel finding must not block the timing summary). HYPOTHESIS: a few warm-uploaded meshes
   not yet visible to that check; needs a reader-code reading.
5. Steady-state over-draw (reported, not gating): in culled views the bake draw calls are 1.68x classic and triangles +9.2 % (chunk-level culling is coarser; render time delta p50 about +0.1 ms).

## Pixels and UV (Windows GPU, 574 x 203 views)

- classic vs classic repeat: 0 differing pixels in all three views. Per-draw vs bake: 0. Upload vs bake: 0. (The new path adds nothing over per-draw on the same geometry.)
- classic (layout 0) vs bake (layout 2): 1,230 / 4,262 / 16,150 pixels (1.06 % / 3.66 % / 13.9 %), max channel delta 71 / 67 / 98 of 255. By eye
  (east, marking, overview pairs at native scale, all in `results_r24d_win/pairs`) there is no visible difference: facade alignment, road paint and building edges look the same.
  The difference is the layout-2 geometry (positions within the D2 budget), expressed as edge-pixel flips; see DESIGN 10.10(c).
- Numeric UV: all 2,189 textured draws, 7,168,776 UV components, 0 changed between layouts (replay byte-identical to `r24d-uv.json`).
  Still not bounded: on-screen texture shift from moved positions, sampling and mip selection.

## Status

- The real gate (per L2 tile <= 3.0 ms on the shipped reader) is MET on the measured point estimate for bake (2.62 ms) and met clearly for upload (1.91 ms),
  with the straddle caveat above for bake. It is NOT yet signed off: needs the reducer amendments (finding 1 and splitting the pixel error out), a diagnosis of finding 4, and a Fable review.
- A Windows repeat is only needed if the review asks for one because of the bake straddle.
- Next: reducer amendment on the same raw files (new pin, old report kept), diagnose finding 4, review, then record the decision in the design (branch C).
