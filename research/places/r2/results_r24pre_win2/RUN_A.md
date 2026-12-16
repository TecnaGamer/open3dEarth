# R2-4-pre stage A repeat (A2) on the Windows PC: clean drive, reducer REJECTED, verdict HOLD

TASK R2-4pre-win-A2, measurement operator, 2026-12-16, 10:45 to 11:10 AM EST. Repo HEAD 8149ba2. Stage B NOT run.
1 attempt used of 2. The second was not used because the reducer rejection is deterministic (see "Why no attempt 2").
Raw JSON, the __done file, serve.log, logs and the two diagnostic traces stay on the Windows PC (project subfolder
r24w2: results_r23i/, diag_trace/). Both earlier void attempts are untouched (r24w/void1, r24w/void2).
No official report-A.json exists because the reviewed reducer exited 1. report-A_diag.json comes from a diagnostic
copy with two asserts turned into counters. It is NOT a stage report and cannot authorise anything.

## 1. Reframe void2 (step "Reframe void2 before repeating A"; no browser)
- LOCAL-MEASURED. 16 raw files sha256-match results_r24pre_win/raw_A_attempt2_sha256.txt (0 mismatches). Reframe
  exit 0: 14 diagnostics, including primes. Only r24A_P4_3_30_stream_P0 was rejected (`core`), as the recipe requires.
  Files: reframe.json and reframe_summary.txt. Tool: analyse_r24pre.mjs, sha256 8df120f1...
- VAO frames vs non-VAO frames, median per frame: P0 600 frames with nDraw 712 and drawMs 0.30, against 1,265 frames
  with nDraw 513 and drawMs 0.20. P4: 631-634 frames with nDraw 700, against about 1,233 with nDraw 505.
  P1a: 85-86 frames with nDraw 1,291-1,329 and drawMs 0.5-0.6, against about 1,781 with nDraw 979 and drawMs 0.40.
  VAO frames carry about 40 % more draws, which confirms review concern 1.
- nonShowFit ĉ (us per VAO): P0 -6.9..12.1, P4 1.4..13.9, P1a -1.7..24.7. vaoFit (corrected windows): P0 -5.8..11.6,
  P4 1.1..14.5, P1a -4.6..26.0. Every CI is wide. The JS cost per createVertexArray call
  ((createVertexArray.ms + vertexAttribPointer.ms) / calls) is 4.0-10.1 us.
- Corrected deferred term (ms per L2 tile): P0 0.00-0.57, P4 0.06-0.80, P1a 0.00-0.14. The old clipped term was
  P0 4.84-6.26, P4 6.07-7.27 and P1a 0.75-1.08. The random non-VAO placebo mean is 50-67 % of the old term in every
  run.
- Permuted-nVao placebo: 13/14 pass. P1a_2 P1a fails, with CI [+0.9, +60.7] us.
- **Artifact rule fires in 14/14 runs**: placebo ≥ old/2, and corrected deferred/old ≤ 0.13. The indicative void2
  lines in results_r24pre_win/RUN_A.md are therefore declared ARTIFACTS. The P1a "-4.8 ms" and the P0/P4 lines of 9-14
  ms must not be used.

## 2. Set-up (LOCAL-MEASURED)
- count_draws.mjs passed: 33 tiles, 2,251 draws, 80,507,314 B, flags 0/0/6/9/11 and 0/0/6/11/14. A fresh site
  `<data>/r2/r24pre2` was built by make_probe_site.py (`nice -n 19 taskset -c 15`; main PC load average about 20 from
  another session). reader.js is a regular file.
- Pins on Linux and Windows, before and after the drive and after the trace: reader.js c12a00c2...d7506 (the required
  patched reader) and o3e_reader.wasm 6c9e5281...cdac1. The planner's own pin check passed.
- Windows: a fresh subfolder r24w2 with a dereferenced site copy, named r24pre so that the recipe commands run
  verbatim. The site has a private empty plans dir. Also there: a git-archive HEAD repo subset, and the scratch driver
  and server. The app is reached through a junction. 318 files sha256-verified, 0 mismatches.
- Scratch fixes, in the Windows copies only (diffs in scratch_r0_serve.diff and scratch_r23i_drive.mjs.txt):
  - Server: request_queue_size 511, daemon_threads, poll_interval 0.05. HTTP/1.0 kept, so keep-alive is NOT enabled.
  - Driver: the server is set to Normal priority right after spawn. A suite readiness fetch (50 x 100 ms) runs before
    Chrome. Startup runs under cleanup.
  - Driver fail-fast: each completed id is checked (JSON present, id, error, core.on, 0 fallbacks, 4 workers on). An
    abort writes STOP and exits nonzero. Any retry also aborts.
- Isolation: no BeamNG process before, during (checks at about 10:54, 10:56, 11:00 and 11:03 AM EST, plus the driver's
  20 s check) or after. The only other GPU applications were dwm and LogonUI (nvidia-smi: 0 %, P8, 67 MiB idle).
  The display was at the lock screen (LogonUI).
- System: power plan Balanced. NVIDIA GeForce RTX 3060, driver 610.88 (32.0.16.1088). Renderer ANGLE (NVIDIA RTX 3060
  Direct3D11 vs_5_0 ps_5_0, D3D11), HeadlessChrome/159.0.0.0, file version 159.0.8154.107. Viewport 2210x918, DPR 1.15.
  Node v22.24.0. CPU 1 % before the start. One browser, one plan.

## 3. Stage A attempt 1 (10:54-11:03 AM EST)
- Drive: 15/15 runs, 0 errors, 0 retries, attempt 1 throughout. Every fail-fast check passed: core on, 4 workers,
  no fallback. Driver exit 0, about 34 s per run, 9 min. serve.log shows only two expected 404s (__none plan and
  favicon). TCP counters over the plan: Failed Connection Attempts +1 (DEDUCED: probably the readiness probe before
  listen) and Reset Connections +82. **The start failures of void1 and void2 did not recur.**
- **Reduce: exit 1, `permuted VAO placebo excludes zero`** (reduce-A_attempt1_err.txt). The cause is
  r24A_prime_0_30_stream_P0, permuted CI [-16.2, -2.2] us. Plan rule: discard the incomplete report.

## 4. Diagnostic reduction (NOT a stage report; scratch_analyse_r24pre_diag.diff)
The two failing asserts become counters. Everything else is the reviewed reducer. A second hard gate then surfaced:
- **P1a submission check fails deterministically.** P1a issues 530 calls per frame (median) against P0's 335 (+58 %),
  and P1a calls ≥ P0 on every matched frame. Triangles per frame are 656,369 against 609,800. The per-frame ratio is
  p05 1.04, p50 1.09, p95 1.21. It falls outside ±1 % on 1,845-1,852 of about 1,850 matched frames per rep, from m 0
  onward, with identical values in all 3 reps. DEDUCED: the coarser union-box culling draws whole 24-group slices,
  which raises both calls and triangles. The ±1 % assert contradicts the review's own expectation that P1a draws at
  least as many groups. It needs a reviewed decision.
- Permuted placebo: 13/15 pass. The failures are prime P0 [-16.2, -2.2] and P4_3 P0 [-17.0, -3.1] us. Including
  void2, that is 3 of 29 runs. DEDUCED: one 95 % gate per run, applied to 15 runs, rejects a whole plan with about 54 %
  probability even when calibrated.
- Paired per-L2-tile p50 (ms), street 30, prof=1:

| pair | control P0 charged | treatment charged | per-rep delta | median delta [low, high] | spread / noisy |
|---|---|---|---|---|---|
| P1a | 3.80-4.06 | 2.33 / 2.54 / 2.76 (p50 2.54) | -1.30 / -1.26 / -1.69 | -1.30 [-2.30, -0.35] | 0.43 / no |
| P4 | 3.90-5.18 | 5.20-7.69 (p50 5.62) | +0.44 / +2.68 / +1.30 | +1.30 [-2.91, +3.06] | 2.49 / **yes** |

- P1a: build 0.5-0.6, warm 1.7-2.1, raw 2.23-2.57, show 0.0. Raw delta vs P0 is -1.32 / -1.57 / -1.37. The low/high
  line is 2.20-2.32 / 2.61-3.45. Show increase [0, 0.4]. requant time is 134-171 ms per run, subtracted from build.
- P4: raw 3.0-3.3 against P0 3.8-4.5, so 1.2 ms less build+warm, but show is 2.2-4.0 ms (p50 2.6). That fails the
  < 1 ms show gate in every rep.
- Corrected deferred (ms per tile): P0 0.00-0.54, P4 0.00-0.66, P1a 0.00-0.19. vaoFit ĉ: P0 -3.6..11.0 us, P4
  -3.1..12.1 us, P1a -9.5..35.2 us. The artifact rule fires in 12/12 runs. The old clipped term is P0 4.86-6.11 and
  P1a 0.65-0.89 ms, which **reproduces the old -4.8 ms gap as an artifact.**
- steadyDelta, treatment minus P0 on matched non-VAO, non-show frames: P1a outside +0.1 ms and render +0.3 ms
  (per rep 0.0 / 0.3 / 0.4). That figure is contaminated by P1a's extra calls and triangles. P4: 0.0 / 0.0.
  Unmatched frames per rep are 5-21.
- Units: 0 compiles (boot programs 10, or 11 in P4). U1 is false in all runs, and all 12 non-prime runs have a unit
  over 2 ms. The largest non-compile units:
  - P0 warm 10.8-11.9 ms at f725/f728 on tiles 2_0_-1 and 2_0_-2. This is the same place as the old 7.1 ms unit at
    f723 2_0_-1.
  - P1a build 12.4 ms at f37 2_0_0.
- The per-tile fit is rank-deficient for P0/P4 (expected: the same objects and groups columns). It disagrees by more
  than 15 % in all P1a runs.
- decide(): bounds [GO B, STOP] → **`A repeat`** (the P4 pair is noisy). The low bound reaches GO B through P4 low
  2.56 ≤ 3 with show increase 0. The high bound gives STOP: P1a high 3.2 > 3.0 with saving -high 0.35 < 1, and P4
  high 6.2.

## 5. Why no attempt 2
The triangle gate fails on every matched frame, with the same numbers in all reps. A repeat would hit the same
rejection unless a reviewed change is made to the reducer gate, or to P1a culling or placement. Repeating until the
placebo passes would be a selective re-run. Attempt 2 is kept for after review.

## 6. Untimed CDP trace pair (diagnostic only, never pooled; trace_pair_diag.txt)
After the clean drive: one street-30 P0 then P1a run, top-level page, same flags. Categories: gpu, gpu.service, viz,
v8, devtools.timeline, plus disabled-by-default devtools.timeline and v8.cpu_profiler (added for stacks). All
categories were accepted on Chrome 159. dataLoss was false. The traces were 140 and 146 MB and stay on the PC.
Frame alignment: prof.main 'main' ms against FireAnimationFrame duration, offset 0, correlation 0.993 / 0.991.
- Long warm units sit in rAF slices dominated by FunctionCall self time. The top samples are the GL wrapper
  (reader.js:783, prof=1) and three.js render internals. Two P0 frames include `CommandBufferProxyImpl::WaitForToken`
  of 3.3 ms: f738 (rAF 19.1 ms) and f750. That is the main thread blocked on a full GPU command buffer. HYPOTHESIS:
  GPU-process back-pressure is one source of the one-off untimed ms.
- The GPU-process main thread is busy about 8 ms per frame on VAO frames and non-VAO frames alike: P0 8.12 vs 8.04,
  P1a 7.92 vs 8.15. No GPU-process VAO cost is visible. The cause of that constant 8 ms is unidentified (HYPOTHESIS:
  headless compositing or readback).
- Build units run in async continuations outside rAF: P0 f41 has a 1.2 ms rAF against 3.6 and 6.7 ms units. The traced
  run did not reproduce a 7-12 ms unit at f723-728 (it was 3.7 ms there). Its largest is the first L2 warm, 10.9 ms at
  f42.

## Verdict A: HOLD
Not GO B and not STOP. There is no valid stage report, and decision tree §4.4 branch A applies: repeat, and nothing
else starts. The diagnostic numbers point the following way:
- P1a 2.54 ms per L2 tile at p50, saving about 1.3 ms (consistent with the defterm review ESTIMATE of 0.8-2.0). The
  high bound is 3.2-3.45, above 3.0.
- P4 fails the show gate (2.6 ms). Its pair is noisy.
Before the next attempt, the reviewer or coordinator needs to:
1. Decide the P1a triangle/calls gate: the ±1 % assert is incompatible with union-box culling.
2. Make the permuted-placebo gate multiplicity-aware, or define it per arm.
3. Re-review the patch and reducer, per the recipe. No independent post-repair review is on disk.

Caveats: headless Chrome with GL wrapping (prof=1), 0.1 ms timer, lock screen, NVIDIA shader cache outside the
profile, and 3 reps. The diagnostic reducer copy and the trace scripts are scratch and unreviewed.
