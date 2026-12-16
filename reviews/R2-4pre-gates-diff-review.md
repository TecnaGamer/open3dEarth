# R2-4pre-gates-diff-review: G1-G5 implementation diff

TASK R2-4pre-gates-diff-review. Role: REVIEWER (read-only except this file). Date 2026-12-16. HEAD e142bf6 plus the
uncommitted diff of analyse_r24pre.mjs, R2-4pre_RUN.md, R2-4pre_NOTES.md, test_r2_probe.py and handoffs/R2-4pre-1.md.
The spec is reviews/R2-4pre-gates-review.md (G1-G5). Current reducer sha256 63544dbf...04ee3 (LOCAL-MEASURED). It
matches the RUN.md pin. No GPU, browser or network. The full suite was not run; the coordinator runs it. All runs were
`nice -n 19 taskset -c 15` node one-liners on scratch copies.

## Verdict: ACCEPT-WITH-RESIDUALS

No must-fix. G1-G5 are implemented as specified. Every relaxed criterion maps to a review clause or to DESIGN 4.4.
decide() on the A2 diagnostic returns GO B for the right reason.

## (a) Relaxed or removed criteria and their licence

| Removed or relaxed | Licence |
|---|---|
| Per-run `permuted VAO placebo excludes zero` assert (reducer and test) | G1 "delete line 128" |
| P1a `calls >= P0` per frame becomes at most 1 % under-draw frames per rep | G2 |
| P1a triangles within +-1 % becomes no upper limit, under 0.99 counted as under-draw (test case 1011 now passes) | G2 "No upper limit" |
| Cross-rule `low`/`high` and `showIncrease` become same-rule; cross values kept as crossLow/crossHigh/crossShowIncrease | G3 |
| p4ok, P3 `show` and branch D use showFrameIncrease, not attributed per-tile show | G4 |
| Central `charged` uses show/n, not the full show | G4 |
| `noisy`: spread > abs(effect) becomes an inclusive per-rep range spanning a threshold; spread still reported | G5 |
| cross(): noisy by spans(adjustedReps, 0.5 or 1.0) | G5 |
| cross().bounds becomes same-rule and decide() indexes bounds[i], not bounds[1-i]; the old pairing is kept as crossBounds | Not named in G3, which covers paired() and showIncrease only. It is consistent with G3's like-with-like rule, and NOTES G3 states it. DEDUCED: stage B only, it cannot affect stage A. |
| 3.6 range check applies to P1a only, not to every treatment | Narrower than the literal G5 text. DESIGN 4.4 uses 3.6 only for P1a (branches D/E), so a P4 range spanning 3.6 cannot change any branch. LOCAL-MEASURED: P4 charged ranges 3.546-4.280; applying 3.6 to P4 gives a false A repeat. Accepted. |
| Test fixtures: P2 warm 1 -> 0.95 (bind adjusted 1 -> 1.05); VAO phase varies within 5-frame blocks | Fixture changes, not criteria. Without the first, the new G5 rule correctly flags adjusted = 1 exactly as noisy, and `bindBoundary` now tests that case. Without the second, a perfectly periodic synthetic VAO aliases the 20-frame block bootstrap. |

Nothing else is weakened. 3.0, 3.6, 1.0, 0.5, 0.6 and the 'low'/'high' tile bounds are unchanged.

## (b) G1 statistics (all verified)

- k(N): the loop keeps tail = P(X >= k) and stops at the first value <= 0.01. Independent python check
  (LOCAL-MEASURED): N = 15 gives k = 4 (tail 0.547 %, k-1 gives 3.62 %). N = 42 gives k = 7 (0.450 %, k-1 gives 1.74 %).
  The code agrees for N = 1, 5, 20 and 100.
- Bonferroni limit Φ⁻¹(1 - 0.005/m). biasLimit (normal series plus bisection) gives 2.93520 for A and 3.14398 for B.
  NormalDist gives 2.93520 and 3.14398.
- Note for the coordinator: the A arm count is **m = 3** (P0, P1a, P4 stream runs), not 2. With m = 2 the limit would be
  2.807. The review's 2.935 and the code's groups.size = 3 are both correct.
- Stream inventory: A has 15 streams (P0 7, P1a 4, P4 4, primes included). B has 42 streams in 6 arms. Oracles are
  excluded, since streams are filtered by `mode === 'stream'`.
- Per-run seed: `parseInt(sha256(r.id).slice(0,8),16)||1`, and ingest asserts r.id === e.id. The bootstrap seed stays
  32711. The unpermuted fit gets no seed, so it is not shuffled. The test asserts the seed and z.
- z = cHat × 3.92 / (high - low), and a non-finite z rejects.
- Calibration test: 4 seeds × 2,500 = 10,000 plans. Bounds are <= 200 false fails and >= 8,000 rejections at half CI
  width. The handoff reports 1.45 % and 81.26 %.

## (c) G2

- under-draw = `y.calls < x.calls || y.triangles < 0.99*x.triangles`. Each matched frame counts once.
- Rejects when underDraw > 0.01 × matched in a P1a rep. steady() runs once per rep.
- callRatio and triangleRatio record n, min, p05, p50, p95 and max (F.pct(·,0) = min). Zero denominators are skipped,
  and n is reported.
- The tests cover:
  - 3 of 264 low-call frames rejected; 2 of 200 accepted (boundary).
  - 3 frames at 0.989 rejected.
  - A "halved group" 2400 + 300 idx giving 900 triangles is rejected.
  - +9 % on every frame passes with every ratio at 1.09.
- Residual: the halved-group fixture is a hand-set triangle count of 900/1000. It does not exercise real group geometry.

## (d) G3-G5 and decide() on report-A_diag.json (LOCAL-MEASURED, replay path)

decide(diag.A) returns `GO B` with bounds [GO B, GO B] and saving 1.429.

| Arm | low / high / charged p50 | charged rep range | showFrame increase (rep range) | Δlow / Δhigh | noisy |
|---|---|---|---|---|---|
| P4 | 2.564 / 6.173 / 3.650 | 3.546-4.280 | 2.60 (2.20-4.00) | | false |
| P1a | 2.200 / 3.200 / 2.371 | 2.326-2.759 | 0.00 (-0.10-0.00) | -1.100 / -1.418 | false |

- P4 branch low: line 2.564 <= 3, so it fails **only** on showFrameIncrease 2.6 >= 1. That is the show-cost rule, not a
  mismatched bound.
- P4 branch high: it fails both the line and the show rule.
- P1a low (2.2 <= 3) gives GO B. P1a high (3.2 <= 3.6 with same-rule saving 1.418 >= 1) gives GO B.
- These figures match the gates review section 3.
- G4 detail: showFrame is the median over distinct run-phase L2 show frames of max(0, show), zeros included. 'high'
  keeps the full cost, and 'low' keeps 0 for n > 1. Both are unchanged.
- In all 228 shown rows, `simultaneous` equals the L2 count of the frame.

## (e) rereduce

- The command reads the committed manifest research/places/r2/results_r24pre_win2/raw_A2_attempt1_sha256.txt (CRLF,
  16 lines). The manifest must list exactly plan('A') plus r24A__done, with no duplicates.
- Each file is read once, hash-checked and then parsed from the same bytes.
- The normal stageReport('A') runs, with all G1/G2 gates, and is followed by decide(A).
- The decision quantities do not depend on the permutation seed: deferred uses the unpermuted fit and bootstrap 32711.
  If G1 and G2 pass, the decision equals the replay's GO B (DEDUCED).
- The RUN.md pin 63544dbf... equals the current file hash. A CRLF checkout fails safe ("wrong reducer").

## (f) Mutant spot-check (independent; scratch copies, scripts extracted from the test file via ast)

- The unmutated copy passes both GATES and ANALYSIS.
- G01 `F<=k` is killed: "Missing expected exception" at 4 of 15.
- G05 (3.6 for all arms) is killed: the decision is not strictly equal.
- G06 `false||` (ignore calls) is killed at the submissions throw (3 low-call frames).
- G09 `noisy:false` is killed at assert(bindBoundary.bind.noisy).
- 4 of 4 sampled mutants are killed by the stated checks. The table is consistent.

## (g) New-defect scan: no defect that can make a timed decision wrong. Residuals (non-blocking)

1. **Failure reports are thin.** On rejection, placeboGate throws before it returns k, Z and the limit.
   - The bias message names only the arm, and 'P1a under-draw' gives no count or rep.
   - The recipe does not save stderr; only "record rejection" is thrown.
   - The review asks that F, N, k and every Z are reported, and that the one re-reduction is recorded whatever it is.
   - Cheap fix before the Windows step: put the numbers in the assert messages and add `2> rereduce-A_err.txt`. Doing
     this changes the pin. Otherwise, re-running the deterministic reducer offline recovers them.
2. decide() holds a replay-only branch, triggered when showFrameIncrease is undefined and A.runs is present. It skips
   stage validity. The CLI paths always pass fresh stageReport output, so the branch is unreachable there. Better as a
   test helper or an explicit flag.
3. `simultaneous` counts every level's first shows in that frame, not only L2. A run-phase L1 show would dilute the L2
   show/n charge. It is 0 of 228 rows here, but stage B is unverified. Consider an assert or an L2-only n.
4. The placebo-bias gate's calibration depends on VAO timing structure relative to the 20-frame blocks; the fixture
   needed de-periodising. HYPOTHESIS: a regular real chunk cadence could give a design-driven P0 bias rejection. The
   cost is an attempt 2 and escalation, not a wrong GO.
5. DESIGN 4.4 branch A still says "rep spread > the effect". G5 replaces this, so record a design amendment.
6. Set-Content -Encoding utf8 on PowerShell 5.1 writes a BOM. Consumers use trim(), and B re-reduces A from raw.
   Cosmetic.
