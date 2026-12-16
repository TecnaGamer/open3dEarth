# R2-4-pre stage A on the Windows PC: VOID twice, verdict HOLD (repeat needed)

TASK R2-4pre-win-A, measurement operator, 2026-12-16 9:55-10:15 AM EST. Repo HEAD b5de9f8. Stage B NOT run.
Raw JSON, __done files, serve logs and both void attempts stay on the Windows PC (project subfolder r24w, void1/ and
void2/). This folder holds only small summaries. No report-A.json exists because the reviewed reducer rejected the plan.

## Set-up (LOCAL-MEASURED)
- Step 0.2 gate read and recorded first: STEP02.md (7.1 ms unit cannot be named from the rows; residual stays open).
- count_draws.mjs passed on build 5b04c17b6c86582b; make_probe_site.py made the fresh site `<data>/r2/r24pre`
  (`nice -n 19 taskset -c 15`). reader.js is a regular file.
- Pins, Linux and Windows, before and after the drive: reader.js b486b5c905bf...f6efb0f9 (the required patched reader),
  o3e_reader.wasm 6c9e5281...cdac1. The planner's own hash check passed.
- Windows copy: dereferenced tar (the shared plans link was replaced by an empty private plans dir), a minimal repo
  copy (git archive HEAD: compiler/web/serve.py, fly.js, r0_serve.py, research/places/r2/tools) and r23i_drive.mjs
  in a fresh subfolder of the approved project folder. The portable app is reached through a junction, not a second
  copy. 317 files sha256-verified byte-identical on Windows, 0 mismatches.
- Isolation: no BeamNG process before, during (checked about 10:04, 10:07 and 10:11 AM EST, plus the driver's 20 s check) or after. No other GPU application
  (nvidia-smi: dwm and LogonUI only, 0 %, P8, 67 MiB). Screen at the Windows lock screen (LogonUI).
  Power plan Balanced. NVIDIA GeForce RTX 3060, driver 610.88 (32.0.16.1088). Renderer: ANGLE (NVIDIA RTX 3060
  Direct3D11 vs_5_0 ps_5_0, D3D11), HeadlessChrome/159.0.0.0, file version 159.0.8154.107. Viewport 2210x918, DPR 1.15.
  Node v22.24.0. CPU load 0-3 % before start.

## Attempts
1. 10:00 AM EST: the first run (`r24A_prime_0_30_stream_P0`) ended with error "Failed to fetch" (x3), attempt 1. This is
   the same symptom as R2-3i's first cold run. The plan was stopped with the driver's STOP file after 2 runs and
   preserved as void1. HYPOTHESIS: the local server dropped connections under the cold burst (ThreadingHTTPServer
   default listen backlog 5). serve.log shows no error lines, which is consistent with a TCP-level refusal but proves
   nothing.
2. 10:01-10:10 AM EST: 15/15 runs, 0 errors, 0 retries, attempt 1 throughout, driver exit 0, pins unchanged. The
   reducer failed `core`: run `r24A_P4_3_30_stream_P0` (rep 3 control of the P4 pair) fell back off the core path,
   `core.on=false, why=worker-init`, 3 workers listed instead of 4, 0 tiles in core. The suite did not count this as an
   error. Preserved as void2.
Two failures, so I stopped as instructed. No third attempt was made, and stage B was not started.

## Indicative numbers (NOT a stage report; the plan is void; label LOCAL-MEASURED, the Windows PC, street 30, prof=1)
These come from the reviewed reducer's reduceRun applied per run to the 14 valid runs of attempt 2, with the
reducer's paired()/decide() evaluated on the valid pairs. The only copy change exports paired. The P4 pair has only
2 reps, since rep 3's control is the rejected run. Files: indicative_runs_A.txt, indicative_paired_A.json.txt.

| Per L2 tile p50 (ms), run-first L2 shows (19 run + 6 early); ranges over non-prime runs | P0 (5 valid) | P4 (3) | P1a (3) |
|---|---|---|---|
| build | 0.7-1.0 | 0.8-0.9 | 0.5-0.6 |
| warm | 2.56-3.40 | 1.8-2.3 | 2.3-2.4 |
| raw = build+warm | 3.53-4.70 | 2.9-3.1 | 3.16-3.40 |
| show (render excess) | -1.0-0.1 | 3.0-4.2 | 0.0-0.1 |
| deferred outside-VAO term | 4.84-6.26 | 6.32-7.27 | 0.75-1.08 |
| charged line | 8.71-10.81 | 12.53-13.77 | 3.95-4.84 |
| low / high attribution bound | 7.9-9.5 / 9.3-11.1 | 9.1-10.0 / 12.6-13.8 | 3.28-3.35 / 3.95-5.44 |
| outside-unit VAOs per run | 1,049 | 2,583 | 141 |

- Paired charged deltas vs the adjacent P0: P1a -4.76 / -4.93 / -4.78 (median -4.78, bounds -6.28 .. -4.00). P4 +2.97 /
  +2.02 (bounds -1.71 .. +3.10). Show increase: P4 -0.1 .. 3.1 (p50 show 3.0-3.8, over the 1.0 ms gate). P1a 0 .. 0.2.
- Largest unit: no unit compiled a program (bootPrograms 10, or 11 with the cheap shader in P4). Non-compile maxima are
  6.5-10.0 ms (P0 warm), 3.8-10.2 ms (P4) and 7.6-8.6 ms (P1a, build or warm), primes excluded. U1 is false in every run, and every run
  has a unit over 2 ms.
- decide() on these pairs gives bounds [GO B, STOP] and so `HOLD attribution`. The low end gives GO B: P1a low 3.34 <= 3.6
  and saving >= 1. The high end gives STOP: P1a high 4.38 > 3.6 and P4 fails, 12.6 > 3. noisy=false for both pairs
  (P1a spread 1.06 < |delta| 4.78).
- DEDUCED: P1a's charged line (3.95-4.84) misses Go (3.0) in every rep. The tree's D path is the only way to GO B, and it
  rests on the low attribution bound. P4 is far from branch B: its show-frame cost and the deferred first draw are
  exactly the hidden cost that decision 10.4 charges.
- DEDUCED attribution caveat on the deferred term: on VAO frames all of the positive outside excess is drawElements time
  (tex 0, buf 0). Frames that create VAOs also draw newly visible geometry, so the term may include ordinary draw cost
  of new geometry as well as first-use cost. It decides the P0 and P4 lines (about 5-7 ms of 9-14). P0's 1,049
  outside VAOs per run on about 600 of 1,866 run frames are far more than "shadow-pass only", as the review expected.

## Verdict A: HOLD (decision tree 4.4 branch A, invalid probe: repeat, nothing else starts)
Reasons: the plan is void because one of 15 runs fell back (worker-init), after an earlier attempt was voided by a fetch
error. Even the indicative reduction of the valid runs lands on `HOLD attribution`, with GO B only at the low bound and
STOP at the high bound. Before a repeat: (1) find why a worker or fetch fails on this local server, since 2 of 17 cold
or warm starts failed with no tool change; (2) have the coordinator or reviewer confirm the deferred-term definition,
because it decides the P0/P4 lines; (3) a main-thread trace for the 6-8 ms non-compile units (STEP02).

Caveats: headless Chrome with GL wrapping (prof=1). The headless readback artifact (HYPOTHESIS from R2-3e/3f) can
inflate frame times. performance.now() resolution here is 0.1 ms. The display was at the lock screen. NVIDIA's shader
cache is outside the browser profile. P4 has 2 reps. The indicative script copies are scratch and unreviewed.
