# R2-4-pre stage B on the Windows PC (attempt label 4, the single authorised attempt of this window)

TASK R2-4pre-win-B, measurement operator, 2026-12-16, repo HEAD d9c0294. Exclusive window on the Windows PC agreed
with the other session until 2:10 PM EST. Raw JSON, `__done`, serve.log and the run scripts stay on the Windows PC
(project subfolder r24w2). This directory holds reports and summaries only. Every number below is LOCAL-MEASURED on
the Windows PC (RTX 3060, driver 610.88, ANGLE D3D11, HeadlessChrome 159.0.8154.107, Node v22.24.0, power plan
Balanced, viewport 2210x918, DPR 1.15, display at the lock screen), prof=1, street path, unless labelled otherwise.

## Pre-checks (12:19-12:21 PM EST)
- Reducer analyse_r24pre.mjs sha256 63544dbf...04ee3 on Linux and on the Windows copy (unchanged, never edited).
- Site: the kept copy r24pre (`<data>/r2/r24pre2` on Linux), not rebuilt. reader.js c12a00c2...d7506 (regular file,
  not a link) and o3e_reader.wasm 6c9e5281...cdac1 on both sides, before and after the drive.
- Scratch driver r23i_drive.mjs sha256 c2199e19... (identical to results_r24pre_win2/scratch_r23i_drive.mjs.txt);
  r0_serve.py with request_queue_size 511, daemon_threads, poll_interval 0.05, HTTP/1.0 (as in A2/A3).
- No BeamNG, python, node, earthd, luajit or cargo process; GPU apps only dwm and LogonUI (0 %, 67 MiB, P8).
  CPU 2-3 % idle (two polls). results_r23i held only the 16 A files; plans dir only r24A.json; no STOP file.
- Run script: runB_B4.ps1 = runB_A3.ps1 (results_r24pre_win3/scratch_runB_A3.ps1.txt) with only the header comment
  changed; invoked with attempt 4 so the A3 logs are kept.

## Drive (12:21:15 PM - 12:47:17 PM EST, 26 min)
- 54 of 54 runs, retries 0, errors 0, drive exit 0, reduce exit 0 with empty stderr.
  report-B.json sha256 7b5e02be6488b72242a4a90fde7eca8538c5fe2daf5d90fd562a5fbd9ae585ca (copied here).
  raw_B_attempt4_sha256.txt lists the 55 raw B files (54 runs + `__done`).
- The single page exception at 12:21:27 (`suite` JSON parse of an HTML response before the plan loads) also appears in
  both A3 attempts; it precedes `plan r24B started` and no run.
- TCP counters pre/post: failed connection attempts 91 -> 94, resets 58,562 -> 58,768, retransmitted 1,339 -> 1,431.
- Isolation polls (isolation_polls.txt, script scratch_poll_B4.ps1.txt): 2 before and 9 during the drive, about
  every 3 minutes, armed to write STOP on a foreign BeamNG/earthd/luajit/cargo/rustc/python process or foreign CPU
  > 25 % at two consecutive polls. No foreign process at any poll. Foreign CPU (all processes outside the driver,
  server and Chrome tree, as a share of 12 logical CPUs) 0.1-1.7 %, except 8.7 % at 12:36:55 PM (SearchIndexer 9 %).
  Caveat: the 12:22 and 12:25 polls read about 0 per-process CPU (rate counter sampled once; fixed at 12:26 PM); the
  process-name check was valid at every poll. Each poll itself runs a PowerShell for about 5 s on the Windows PC.

## Report reading (reducer output, 3 reps, per L2 tile, ms)
decide(A,B): **decision `A repeat`** (a noisy flag is set), **bounds [C, E profile]**, saving 1.757, flags build false,
savingConflict false, smallBind false, showAbove1 [P4] (stage A).

Gates: placebo B F = 1 of 42 (k = 7); Stouffer Z P0 -1.13, P1a -0.82, P2 +0.08, P3 +0.01, P1b -0.08, P4 +0.18
(limit 3.144): pass. P1a under-draw 0 frames in each rep (1,847 / 1,847 / 1,855 matched); call ratio p50 1.60
(p05 1.22, p95 2.29-2.31); triangle ratio p50 1.09 (min 1.03, max 1.68): pass. Stage A inside the same reduce
(plain reduce of the same 16 raw files) reproduces report-A of A3: GO B.

| arm (30 m/s) | charged p50 (rep range) | low / high | build / warm | showFrame increase (range) | paired charged delta vs fresh P0, per rep | fresh P0 charged | noisy | steady outside / render |
|---|---|---|---|---|---|---|---|---|
| P1a | 2.638 (2.586-2.816) | 2.300 / 3.033 | 0.5 / 2.0 | 0.0 (0.0-0.0) | -1.804 / -1.748 / -1.757 | 4.391 (4.386-4.573) | no | +0.1 / +0.4 |
| P2 | 1.973 (1.782-2.220) | 1.700 / 2.259 | 0.5 / 1.3 | 0.0 (-0.1-0.1) | -1.780 / -2.393 / -3.032 | 4.175 (4.000-5.005) | no | +0.1 / -0.7 |
| P3 | 1.683 (1.645-1.835) | 1.300 / 3.007 | 0.5 / 0.9 | 1.0 (0.8-1.1) | -2.861 / -2.612 / -2.615 | 4.448 (4.298-4.505) | **yes** (show range spans 1) | +0.1 / +0.4 |
| P1b | 3.702 (3.533-3.767) | 3.300 / 4.049 | 0.6 / 3.044 | 0.0 (0.0-0.2) | -0.584 / -0.422 / -0.754 | 4.188 (4.117-4.456) | no | +0.2 / +0.4 |

- P1a same-rule saving low 1.251, high 2.647 (cross -3.380 / -0.518).
- Bind (P1a minus P2, adjusted): 0.645 (per rep -0.024 / 0.645 / 1.275), raw 0.843, bounds low 1.000 / high 0.878,
  **noisy** (range spans 1).
- Upload (P1a minus P3, adjusted): 0.864 (per rep 1.057 / 0.864 / 0.858), raw 0.942, bounds 0.900 / 0.140, not noisy.

82 m/s (each stream against its adjacent oracle; fast82_summary.txt):

| arm | late frames per rep | pop max % stream vs oracle per rep | popEqual |
|---|---|---|---|
| P0 | 0 / 0 / 0 | 0.717 vs 0.717, 0.717 vs 0.717, 0.717 vs 0.7164 | 2 of 3 |
| P4 | 0 / 0 / 0 | 0.717 vs 0.7164, 0.717 vs 0.717, 0.717 vs 0.717 | 2 of 3 |
| P1b | 7 / 9 / 10 (1 episode each, longest 117 / 150 / 167 ms) | 0.7182 vs 0.7182, 0.7182 vs 0.7206, 0.7182 vs 0.7182 | 2 of 3 |
| P3 | 0 / 0 / 0 | 0.7182 vs 0.7206, 0.7182 vs 0.7206, 0.7206 vs 0.7182 | 0 of 3 |

U1 (reducer): P1b false, P3 false. Non-compile regular maxima (summary_B.txt, per run):
- P3: build 2.8-3.0 ms at 30 and 2.8-3.7 ms at 82 (tile 2_0_1, 503,878 B, 2 objects); warm 2.0-2.2 ms. Above 1 ms in
  every run. Oversize singles pass the 0.2 ms + MiB x rate rule in the reported rows (0.2-0.3 ms).
- P1b: build up to 6.3 ms (2_0_0, 516,858 B, 2 objects); warm up to 7.8 ms (2_1_2, 551,812 B, 2 objects); late at 82.
- 36 of 36 non-prime B runs have a non-compile unit over 2 ms (over2). No compile in any run's maxima.

## Verdict for R2-4_DESIGN §4.4 (DEDUCED from the reducer output; review required before use)
- The stage is complete and valid (54/54, no retry, gates pass), but the reducer's decision is **`A repeat`**: P3's
  showFrame increase range 0.8-1.1 spans the 1 ms threshold and the bind adjusted range -0.02..1.27 spans 1 ms.
  Without the noisy flag the bounds still disagree ([C, E profile]) = HOLD attribution.
- Branch B: excluded (P4 showFrame increase 2.6 ms in stage A; P4 late 0 at 82 in all reps does not rescue it).
- Low end: P1a low 2.300 <= 3 gives C; upload bound 0.900 > 0.5 but P3 show increase 1.0 is not < 1, so C without
  upload. High end: P1a high 3.033 > 3 (by 0.033); D needs P3 high <= 3 (3.007, by 0.007) and P3 show increase < 1
  (1.0): fails; bind high bound 0.878 < 1 gives E profile.
- Central p50 reading (not a decide() output): P1a charged 2.638 <= 3 with saving 1.757 >= 1 favours C; upload 0.864
  > 0.5 would add upload only if P3's show increase were < 1 (measured 1.0, range 0.8-1.1).
- P3 C vs D: undecided at the thresholds (P3 high 3.007, show 1.0). Unit rule and U1: fail for both P1b and P3
  (regular maxima 2-7.8 ms > 1 ms; P1b late at 82; P3 pop unequal in 3 of 3, but P0 and P4 also fail pop equality
  once each, so pop equality at the fourth decimal is not stable between oracle runs).
- Bind share: 0.645 ms adjusted (noisy, -0.02..1.27); not decisive.

## Caveats
prof=1 GL wrapping, 0.1 ms timer, lock screen, 3 reps. Fresh P0 charged medians vary 4.18-4.45 between pair sets
(stage A P1a pairs 3.98). Thresholds are crossed by 0.007-0.033 ms at the high ends, below the timer resolution.
Isolation was confirmed by polls about every 3 minutes, not continuously; the poll itself adds brief load.
