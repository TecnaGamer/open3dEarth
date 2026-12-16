# R2-4-pre A3 on the Windows PC: offline re-reduction of A2 attempt 1, then stage B

TASK R2-4pre-win-A3, measurement operator, 2026-12-16. Repo HEAD 323598b. Reducer analyse_r24pre.mjs sha256
63544dbf...04ee3 (pin verified on Linux and on the Windows copy). Raw JSON, __done files, logs and serve.log stay on
the Windows PC (project subfolder r24w2: results_r23i/). This directory holds reports and summaries only.

## Step 1: offline re-reduction of A2 attempt 1 (no GPU, no browser), 11:32 AM EST

- LOCAL-MEASURED. Copied the reducer (63544dbf...) and R2-4pre_RUN.md (da50c108...) into the Windows repo copy, plus
  the committed manifest results_r24pre_win2/raw_A2_attempt1_sha256.txt (80346000..., CRLF bytes kept). The previous
  reducer copy (8df120f1...) is preserved beside it in r24w2/old_tools_8df120f1/.
- LOCAL-MEASURED. Independent Get-FileHash check: 16/16 attempt-1 files (15 runs + r24A__done) match the manifest,
  0 mismatches. results_r23i held exactly those 16 files. rereduce also hash-checks each file as it parses it.
- LOCAL-MEASURED. `node analyse_r24pre.mjs rereduce results_r23i`, run ONCE: exit 0, stderr empty.
  report-A.json sha256 357d79be...2881 (copied here). Script: scratch_rereduce_A3.ps1.txt, log: rereduce_A3.log.
- decide(A): **GO B**, bounds [GO B, GO B], saving 1.429 ms, flags build false, savingConflict false,
  showAbove1 [P4].
- G1 placebo: F = 1 of N = 15 (k = 4). Per-arm Stouffer Z: P0 -0.39, P4 +0.89, P1a +0.04 (limit 2.935). Pass.
- G2 P1a under-draw: 0 frames in each of the 3 reps (matched 1,849 / 1,852 / 1,845). Call ratio p05 1.22, p50 1.60,
  p95 2.29 (min 1.16, max 3.08); triangle ratio p05 1.04, p50 1.09, p95 1.21 (min 1.03, max 1.68). Pass.
  (P4 pair: under-draw 3 / 14 / 7 frames of about 1,860; P4 is not under the P1a gate.)

Stage A numbers (street 30, prof=1, per L2 tile, ms, LOCAL-MEASURED, the Windows PC, A2 attempt-1 raw files):

| arm | charged p50 (rep range) | low / high p50 | raw | build / warm | showFrame increase | paired delta vs P0, charged, per rep |
|---|---|---|---|---|---|---|
| P1a | 2.371 (2.326-2.759) | 2.200 / 3.200 | 2.326 | 0.5 / 1.7 | 0.0 (-0.1..0.0) | -1.217 / -1.429 / -1.690 (median -1.429) |
| P4 | 3.650 (3.546-4.280) | 2.564 / 6.173 | 3.0 | 0.9 / 2.1 | 2.6 (2.2..4.0) | -1.142 / -0.733 / -0.150 (median -0.733) |
| P0 (P1a pairs) | 3.976 (3.80-4.015) | 3.3 / 4.586 | 3.8 | 0.8 / 3.0 | | |

- Same-rule P1a saving: low 1.100, high 1.418 (per rep high 1.418 / 0.760 / 1.977). Neither pair is noisy under G5.
- steadyDelta P1a minus P0: outside +0.1 ms, render +0.3 ms (per rep 0.0 / 0.3 / 0.4), as in A2. P4: 0.0 / 0.0.
- 12 of 12 non-prime runs have a non-compile unit over 2 ms (over2).

## Step 2: stage B (54 runs), operator conditions

- Site: the kept fresh copy r24pre (A2's `<data>/r2/r24pre2`), not rebuilt: pins unchanged. Before B, 316 of 318
  manifest files sha256-match. The 2 mismatches are the deliberately updated reducer and RUN.md in the repo subset.
  reader.js is a regular file, c12a00c2...d7506. o3e_reader.wasm is 6c9e5281...cdac1.
- Scratch driver and server: unchanged from A2 (r23i_drive.mjs sha256 c2199e19..., identical to
  results_r24pre_win2/scratch_r23i_drive.mjs.txt). r0_serve.py has request_queue_size 511, daemon_threads and
  poll_interval 0.05, with HTTP/1.0 (no keep-alive). Run script: scratch_runB_A3.ps1.txt.
- Before step 2, another session's integration test suite (python unittest test_integration_drive, D:\ release
  folders, no BeamNG process, no GPU memory) was running on the Windows PC from 11:22 to 11:47 AM EST, with CPU at
  2-48 %. I waited until it ended.

### Attempt 1: VOID by the operator (STOP file), 11:47-11:51 AM EST
- 5 of 54 runs, all primes (P0, P1a, P2, P3, P1b): 0 errors, 0 retries.
- At 11:48 AM the other session's suite restarted (6 python processes, CPU 55-68 % at 11:50). That contaminates
  main-thread timing. I wrote STOP at 11:50:41 AM. The driver stopped at 11:50:56 with exit 3, and cleanup ran.
- Pins after the stop were unchanged. BeamNG was absent throughout. GPU apps were only dwm and LogonUI.
- Preserved on the Windows PC in r24w2/void_B1: 5 prime JSON files, plan r24B.json, the logs and the STOP text.
  results_r23i went back to the 16 A files, and the plans dir to r24A.json only.
- Attempt 2 started after the suite ended (about 12:10 PM EST) and after 5 quiet one-minute polls (no python, no
  BeamNG).

### Attempt 2: VOID by the operator (STOP file), 12:15-12:17 PM EST. Stage B NOT completed. Both attempts used.
- Started at 12:15:30 PM after 5 quiet polls (no python, no BeamNG, 12:11-12:15). Pre-checks: reducer pin ok, reader
  c12a00c2... and wasm 6c9e5281... pinned, beamng 0, python 0, GPU apps dwm and LogonUI only (RTX 3060, driver 610.88,
  0 %, 67 MiB, P8). Power plan Balanced. HeadlessChrome 159.0.8154.107, Node v22.24.0. Renderer ANGLE (NVIDIA RTX
  3060 Direct3D11 vs_5_0 ps_5_0, D3D11), viewport 2210x918, DPR 1.15. Display at the lock screen (LogonUI).
- At 12:15:47 PM, 16 s after the start, the other session began its next test (unittest
  test_integration_drive.MeshDrive64Test, from another D:\ release folder): 7-8 python processes, CPU 68 % at
  12:16:33. I wrote STOP at 12:16:47. The driver stopped at 12:17:06 with exit 3, after 2 primes (P0, P1a), 0 errors
  and 0 retries.
- Post-checks: pins unchanged, BeamNG absent. Preserved in r24w2/void_B2 (2 prime JSON files, plan, logs, STOP text).
  results_r23i is back to the 16 A files.
- Logs: runB_attempt1_void.txt, runB_attempt2_void.txt and isolation_polls.txt (one-minute polls; the 40-43 % CPU
  readings with python 0 at 11:47:50 and 12:15:31 are this run's own Chrome start).

DEDUCED. Pattern of the other session's suite on the Windows PC: 11:22-11:47, 11:48-12:10, then 12:15:47 onward.
The gaps were 1 and 5 minutes. A 54-run stage B needs about 30-40 minutes of exclusive CPU. It is not obtainable
until that session pauses. Its tests used no BeamNG process and no GPU memory, so the driver's BeamNG busy check
cannot see them.

## Verdicts

- Stage A (re-reduction of A2 attempt 1, reviewed reducer 63544dbf): **GO B**. This is a valid stage report, with
  G1 and G2 passing and bounds [GO B, GO B].
- Stage B: **not run to completion (2 of 2 attempts voided by external CPU load)**. No §4.4 branch B/C/D/E, P3 C vs D,
  P1b unit rule / U1, bind share or 82 m/s late/pop result exists from this task.
- Provisional reading from stage A only, for §4.4 (LOCAL-MEASURED, street 30, prof=1, the Windows PC; not a
  branch decision):
  - Branch B is excluded at stage A by P4's showFrame increase 2.6 (2.2-4.0) ms ≥ 1 and charged 3.546-4.280 > 3.0
    in every rep. P4's 82 m/s late count was never measured.
  - P1a charged 2.371 (2.326-2.759) ≤ 3.0 under the central rule, so C is the leading branch. Its high rule is
    3.200 (3.0 < 3.2 ≤ 3.6), and its same-rule saving is 1.418 ≥ 1. C against D therefore stays open until P3
    (stage B) is measured.
  - Unit rule and U1 are undecided, with no P1b or P3 data. Every A run has a non-compile unit over 2 ms.
- Escalation: stage B needs a coordinated exclusive window on the Windows PC. The other session must pause its
  integration tests. A CPU-load busy check (for example, python processes from other folders, or CPU above about
  15 % outside our own pids) would help; it is a driver change and needs review. The coordinator authorises
  further attempts.
