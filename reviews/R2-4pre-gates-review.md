# R2-4pre-gates-review: placebo multiplicity, P1a submission gate, stage A acceptance, 4.4 verdict, reducer readiness

TASK R2-4pre-gates-review. Role: REVIEWER (read-only). Date 2026-12-16. Repo HEAD e142bf6. Reducer under review:
research/places/r2/tools/analyse_r24pre.mjs, sha256 8df120f1... (the same tool the A2 run used, LOCAL-MEASURED). No GPU,
browser or network. Inputs: handoffs/R2-4pre-win-A2-1.md; research/places/r2/results_r24pre_win2/ (RUN_A.md,
analysis_A_diag.txt, per_run_diag_A.txt, report-A_diag.json, reduce-A_attempt1_err.txt, reframe_summary.txt,
scratch_analyse_r24pre_diag.diff); reviews/R2-4pre-defterm-review.md; make_probe_site.py; R2-4_DESIGN.md 1.6, 3.6,
4.1, 4.3, 4.4, 10; R2-4pre_NOTES.md; reader.js 581-599; compiler/tests/test_r2_probe.py (gate tests only).
Raw run JSON stays on the Windows PC. Every number below is either from the reduced files on disk or recomputed from
report-A_diag.json (python -I, no writes).

## Verdict: CHANGES-REQUIRED (reducer gates and decide()); NO new timed run now. Stage A provisional decision: GO B.

Third round on related findings, so this is a root-cause reassessment, not another patch list (AGENTS.md).

**Root cause (DEDUCED).** The validity gates and decision bounds were specified by reviews, including the defterm
review, without two checks: (a) the plan-level false-fail rate of each gate, and (b) whether each gate fits the
probe's known structure. Both problems are visible in the A2 data:
- Union-box culling. DESIGN 4.1 and 1.6: the chunk sphere is the union of the draw bounds.
- Every run-phase L2 show is simultaneous. Each run has 3 show frames carrying 6, 6 and 7 tiles (19/19 tiles).
  LOCAL-MEASURED from report-A_diag.json.
- P1a has mixed warm units.

So the current decide() cannot return anything except `A repeat` or `HOLD attribution` on this probe, whatever the
data. More timed runs cannot fix this. The decision-carrying measurements (raw build + warm, paired across 3 reps) are
not what failed. The diagnostic reducer differs from HEAD only by the two assert-to-counter edits
(scratch_analyse_r24pre_diag.diff, 22 lines, checked here). Its numbers therefore equal the reviewed reducer's numbers
with those two asserts off.

## 1. Permuted-nVao placebo: gate-design defect (multiplicity) plus a seeding defect

- DEDUCED (binomial, independent runs, calibrated 95 % CI): with a per-run assert, a 15-run plan is rejected with
  probability 1 - 0.95^15 = 53.7 %. A 42-stream-run stage B plan is rejected with probability 88 %.
- The observed failures are consistent with calibration:
  - P(>= 2 of 15) = 17.1 %.
  - P(>= 3 of 29) = 17.5 %.
  - Across all 29 runs, z = ĉ_perm / ((high - low) / 3.92) has mean -0.11 and SD 1.20. LOCAL-MEASURED, recomputed.
  - P0 alone (13 runs) has mean z -0.69 and SD 1.32 (Stouffer -2.49). A2-only P0 (7 runs) has Stouffer -2.11.
- Seeding defect (DEDUCED from code, vaoFit line 90): the permutation seed is the constant 9127 for every run. Runs
  of equal regression length therefore get identical permutations. A2 P0 has n = 1851 in 3 runs and 1854 in 2 runs.
  Placebos across runs are correlated, so a pooled test is invalid until the seed is per run.
  HYPOTHESIS: this correlation explains the P0 lean toward negative z.
- Mild bootstrap under-coverage is possible: z SD 1.2-1.3, chi-square p about 0.05-0.06 (HYPOTHESIS). It is
  decision-insensitive: P1a deferredHigh is <= 0.40 ms and P1a ĉ already sits in the 'high' bound.
- Correct rule: amendment G1 below. Under G1 with today's seeds, A2 would pass: F = 2 < k = 4, and the per-arm |Z| is
  2.11 / 0.01 / 0.64, all below 2.935. The binding result is the re-reduction with per-run seeds (section 3).

## 2. P1a "+-1 % triangles" gate: defect of the GATE, not of the probe

- The defterm review section 4(2) prescribed "calls >= P0" together with "triangles within +-1 %". Its own section 2
  says the union box makes P1a draw at least as many groups, never fewer. The two statements contradict each other.
  The probe culls as DESIGN 4.1 requires.
- The final A2 reader culls at the same granularity: one Mesh per chunk, box and sphere from the chunk record,
  max_groups 24 (DESIGN 1.6). So the over-draw is expected design behaviour.
- LOCAL-MEASURED: calls are never below P0 (callsBelow 0, minCallsDelta +29 in every rep). The triangle ratio is
  p05 1.04, p50 1.09, p95 1.21. The diagnostic recorded no minimum ratio, so whether any frame under-draws is UNKNOWN.
- Rare legitimate under-draw frames are possible (DEDUCED geometry). A per-draw circumscribed sphere can poke outside
  the union-box sphere (box 10x1x1 with a unit cube at one end: 5.37 > 5.05). So a strict ">=" would also be wrong.
- Direction of the over-draw bias (DEDUCED). The extra work is +9 % triangles, +58 % calls, and a steady render
  delta of +0.3 ms per frame (0.0 / 0.3 / 0.4 per rep; outside +0.1). It enters the charged line only as follows:
  - Warm: no effect. Warm renders with frustumCulled = false (reader.js 590-599), so culling granularity is
    irrelevant there.
  - Build: no effect. Build issues no draws.
  - Show: the steady over-draw sits both in the show frame and in its 5-frame baseline, so it cancels. Coarser
    culling can only pull a slice's first draws INTO P1a's show frame, and P1a's show measured 0.0.
  - GPU back-pressure stalls inside units: these can only ADD time. The trace shows the GPU process at about 8 ms
    per frame in both arms, so the effect is small.
  - Deferred: P1a's deferred term is 0-0.19 ms (high <= 0.40), so any mis-specification is capped there.
  - Conclusion: relative to the over-draw, P1a's charged 2.54 ms is an UPPER bound, and its saving against P0
    (which has no over-draw) is a LOWER bound. Both are conservative for the 3.0 Go line and the 1.0 ms saving rule.
- Covariates: NOT warranted.
  - nDraw is already in the OLS. Triangles are near-collinear with draws within a run.
  - drawMs is part of y, so adding it would condition on the outcome.
  - ĉ is a within-run slope, so between-arm draw differences never enter it.
  - The decision sensitivity is capped by P1a deferredHigh at <= 0.4 ms.
- Residual, not a stage A gate: the +0.3 ms per frame steady render (prof = 1) is probably a real A2 cost of
  chunk-level culling, not only a probe artifact. It belongs in R2-4c/R2-4d (steady delta, spatially coherent slices
  or per-group culling). R2-4pre_NOTES sets no numeric cutoff.

## 3. Can the diagnostic stage A numbers be accepted?

- Not as they stand. There is no reviewed report. The under-draw count is unknown. decide() is defective (G3-G5).
- No timed repeat is needed first. The A2 attempt-1 run is complete: 15/15 runs, 0 errors, 0 retries, sha256 list in
  raw_A2_attempt1_sha256.txt. Re-reducing the same raw files with the amended, reviewed reducer is an offline,
  CPU-only, minutes-long step, not a re-run.
- The amendments correct gates on design grounds. The 3.6 and 4.4 thresholds are unchanged. The permutation seed rule
  is fixed before the re-reduction, which runs once, and its result is reported whatever it is.
- Robustness of the decision quantities (LOCAL-MEASURED, recomputed from report-A_diag.json):
  - P1a charged p50 per rep: 2.76 / 2.54 / 2.33.
  - Total-preserving (show / n) P1a p50: 2.76 / 2.37 / 2.33; per-tile mean 2.86 / 2.71 / 2.53.
  - Saving against P0, p50: 1.22 / 1.43 / 1.69 (charged rule: 1.30 / 1.26 / 1.69).
  - Same-rule saving bounds: 'low' 1.10, 'high' 1.42 (per rep min 0.76).
  - Only the cross-rule pairing (P1a 'high' minus P0 'low') gives 0.35. That pairing is the source of 'STOP'. The
    NOTES already say its extremes are not jointly attainable.
  - P4 per show frame: 2.6 / 4.0 / 2.2 ms against P0's about 0. Total-preserving P4 p50: 3.55 / 4.28 / 3.65, above
    3.0 in every rep. P4 fails branch B under every attribution. Its "low" line of 2.56 exists only because
    showLow = 0 for all 19 simultaneous tiles.
- If the offline re-reduction rejects (under-draw, or the G1 aggregate):
  - Run ONE timed stage A attempt 2 (15 runs, about 25 min), with the same amended reducer and no other change.
  - If that also fails: stop patching. Escalate a scope cut to the coordinator: decide on paired raw + show-frame only.

## 4. Decision tree 4.4 verdict: GO B (conditional on the offline re-reduction passing G1-G5)

- Not branch A: under G5, nothing straddles a threshold.
- Not branch B: P4's show-frame increase is >= 2.2 ms in every rep, and its line is > 3.0.
- Not STOP: STOP came only from the cross-rule bound.
- Stage A decide(): low bound P1a 2.2 <= 3 gives GO B. High bound P1a 3.2 is in (3.0, 3.6], and the same-rule saving
  of 1.42 is >= 1, which also gives GO B.
- Not "GO R2-4b directly":
  - 4.3 'pre' acceptance requires every 4.1 arm with 3 reps. Skipping stage B would weaken it.
  - Decision 10.1 keeps A2 on hold until R2-4-pre passes.
  - The C/D ambiguity: P1a central 2.54 gives C, but the high-rule 3.2 gives D. D requires P3 <= 3.0 with
    show-frame increase < 1.0.
- What stage B changes (68-90 min against 400-500 lines of Rust plus two review rounds):
  - P3: settles C against D, and whether upload-only warm is mandatory in R2-4c. If P3 fails and P1a's high rule
    stays above 3.0, the outcome is C against E, a coordinator call.
  - P1b at 30 and 82: the unit rule and U1. Every A2 run has a non-compile unit over 2 ms, including a P1a build unit
    of 12.4 ms and P0 warm units of 10.8-11.9 ms. A single chunk build cannot be split by the unit rule. This is the
    largest open risk to A2 before the Rust work.
  - A fresh-window P1a replication (margin 0.46 ms under 3.0).
  - P2: only on a Stop branch.
- Stage B therefore adds decision value now.

## 5. Is the metric repair reviewed enough for timed use?

- This file is an independent review of 8df120f1. Verdict: NOT yet. G1-G5 are MUST-FIX:
  - G1 and G2 reject almost every plan.
  - G3-G5 make decide() unresolvable on this probe.
- After the fix: run the fail-first tests below, then have a different-family reviewer check the diff only.
- Non-blocking residuals:
  - Possible about 20-30 % bootstrap CI under-coverage (HYPOTHESIS).
  - The 'high' rule double-counts shared warm units (sum over tiles > total). It is a loose upper bound, kept as such.
  - fit() is rank-deficient for P0/P4 and disagrees by more than 15 % for P1a. The 3.5 formula is an R2-4d criterion.
  - The steady delta is not in decide(), by design.
  - The unexplained 10.8-12.4 ms units (stage B's P1b answers this).

## Exact amendments (for the Codex implementer; analyse_r24pre.mjs and test_r2_probe.py only)

**G1 placebo.**
- vaoFit takes a seed. The permutation seed is `parseInt(sha256(run.id).slice(0,8),16)||1` in place of 9127. The
  bootstrap seed stays 32711.
- deferredMetric: delete line 128 (the per-run assert). Keep `permuted.pass` and add
  `permuted.z = cHat / ((high - low) / 3.92)`.
- Add a pure function `placeboGate(list)` over all reduced stream runs of the stage, primes included and oracles
  excluded.
  - Let F = the number of runs with `!pass` and N = the number of runs.
  - Reject `permuted placebo F of N` if F >= k(N). k(N) is the smallest k with P(Bin(N, 0.05) >= k) <= 0.01,
    computed in code: A, N = 15 gives k = 4 (false-fail 0.55 %); B, N = 42 gives k = 7 (0.45 %).
  - Per arm: Z = Σz / √n. Reject `placebo bias <arm>` if |Z| > Φ⁻¹(1 - 0.005/m), where m = the number of arms in the
    stage (A: 2.935; B: 3.144).
  - Report F, N, k and every Z.
  - Call it from stageReport.

**G2 P1a submission.** Replace steady() lines 288-289 with counters.
- Count an under-draw frame when `y.calls < x.calls || y.triangles < 0.99 * x.triangles`.
- Reject `P1a under-draw` if under-draw frames > 0.01 × matched in any rep.
- Report the per-rep triangle and call ratios: p05, p50, p95, min and max.
- No upper limit.

**G3 same-rule bounds.**
- In paired(): `low = delta.low.p50`, `high = delta.high.p50`.
- Use the same pairing for showIncrease.
- Keep the old cross values as `crossLow` / `crossHigh`, reported only.

**G4 show frame.**
- Per run: `showFrame` = median over distinct run-phase show frames of `max(0, show)`, counted once per frame.
- Per pair: `showFrameIncrease` = median over reps of (treatment.showFrame - control.showFrame).
- Every "show-frame increase < 1.0" test in decide() (p4ok, P3 'show', branch D) uses showFrameIncrease.
- Per tile: `charged = raw + max(0, show)/n + deferred`. 'high' keeps the full cost. 'low' keeps 0 for n > 1.

**G5 noise.**
- A pair is noisy only if, for one of its decision quantities, the per-rep min..max range contains the threshold:
  - treatment charged against 3.0 and 3.6;
  - P1a saving (-delta.charged) against 1.0;
  - showFrame increase against 1.0;
  - cross adjustedReps against 0.5 (upload) and 1.0 (bind).
- The old `spread` stays reported.

**Fail-first tests.**
- (i) The old decide() on the report-A_diag summary returns 'A repeat'; the new one returns 'GO B'.
- (ii) placeboGate on 10,000 simulated 15-run plans with z ~ N(0, 1) false-fails at <= 2 % (the old per-run rule:
  about 54 %). With CI half-width × 0.5 it rejects >= 80 %.
- (iii) A P1a fixture with one group's idxCount halved is rejected by G2. A +9 % over-draw fixture passes.
- (iv) Update the tests at lines 412 and 457 to the new messages.

## Minimum next step

1. Codex implements G1-G5 and the tests.
2. A different-family review of the diff.
3. On the Windows PC, sha256-verify the A2 attempt-1 raw files and re-reduce once, offline. No GPU and no timed run.
4. If it passes: report-A.json with GO B, then stage B (54 runs) with the same tool hash.
5. If it fails: one 15-run stage A attempt 2 with that tool unchanged. If that fails too: stop and escalate.
