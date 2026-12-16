# R2-4-pre | authorized Windows operator only

## Step 0.2 is a gate

DEDUCED. Before **any** plan, read the original Windows r3ip1_street30_stream_v11 and v8 JSON. Record every warm row over 2 ms, its adjacent units, nVao, nDraw, drawMs, nTex, texMs and mipMs. Include frame 723, tile 2_0_-1 (24 meshes, zero bytes, 7.1 ms). Keep any unexplained residual open for tracing. Summaries alone cannot close this gate. No GPU result is claimed here.

## Prepare

LOCAL-MEASURED SHA-256 pins for INSTR-5 build 5b04c17b6c86582b

| File | SHA-256 |
|---|---|
| Repository reader, reject as site | f9124e06622f0c1910929b7a23bf211baa84990cf54fc27b2082af19ea03b8c0 |
| Reviewed pre-fix patched reader, historical only | 8b4a47b928f650cb86f3ab7a42ba956f84ada1d485c88e703f5d8fe3d3d24444 |
| Required patched reader with program counters and boot shader | b486b5c905bfacc78b25d268117ac96efd798faa55d688935b354276f6efb0f9 |
| Required layout-0 WASM | 6c9e5281c462d2699e823eaf863d0e85c56f95155c143b35c725de31ce8cdac1 |

DEDUCED. Run serially in the Linux staging workspace with a fresh child. Stop on any failure. The generator calls make_site_r2.sh and detaches the link. Discard interrupted directories.

```sh
set -e
data=$HOME/open3dearth-data
tools=research/places/r2/tools
nice -n 19 taskset -c 15 node "$tools/count_draws.mjs" "$data/instr5/site"
nice -n 19 taskset -c 15 python3 -B "$tools/make_probe_site.py" "$data/r2/r24pre" "$data/r2win/bin/o3e_reader.wasm"
test ! -L "$data/r2/r24pre/reader.js"
sha256sum "$data/r2/r24pre/reader.js" "$data/r2/r24pre/instr/o3e_reader.wasm"
```

DEDUCED. Use a dereferenced r24pre copy with a private empty plans directory beside repo and app in a fresh Windows project folder. Preserve bytes. Include the uncommitted tools in repo. Copy results_r2_3i_win/tools/r23i_drive.mjs beside repo. Reserve results_r23i exclusively for this window, including both stages. Keep raw JSON, __done files and logs. Verify both required hashes before and after each stage. The planner checks actual files and embeds pins echoed by suite.html. The reducer verifies those entries and prof.arm. An echo cannot detect files swapped mid-run.

DEDUCED. Check tasklist for BeamNG and other GPU applications. Record power plan, driver version, GPU, renderer, viewport, Chrome version and revision. Keep the display on. One browser and one plan at a time. Keep STOP and busy checks. Any STOP, busy abort or retry voids the plan. Preserve it separately and repeat from a clean output directory. Never trim runs.

## Staged window

ESTIMATE at 1.25–1.67 minutes per run (72 runs in roughly 90 minutes through the original 27 in 45). These are conservative booking budgets. LOCAL-MEASURED. The earlier results_r2_3i_win/drive_r23i_main.log shows about 36 s per profiled street 30 run near 07:15 and 16–20 s per street 82 warm run near 06:27. ESTIMATE. At that cadence A would take about 9 minutes and B about 25–26 minutes of driving alone. Allow extra setup, tracing and repeat time.

| Stage | Runs | Minutes |
|---|---:|---:|
| A, street 30 only, P0/P4/P1a | 3 primes + 3 × 2 pairs = 15 | 19–25 |
| B only after A returns GO B | 6 primes + 3 × 4 pairs at 30 + 3 × 4 oracle/stream pairs at 82 = 54 | 68–90 |
| Both, including fresh B controls and repeat P1a | 69 | 87–115 |

DEDUCED. Run the block with A first. Read the report before changing the stage to B. A screens for a plausible P4 win or a P1a C/D path. STOP saves the second window and leaves bind share and U1 undecided. A repeat or HOLD requires resolving the variance or attribution first. Require review of the reducer and reports before using §4.4.

```powershell
$stage = "A"
$tool = "repo/research/places/r2/tools/analyse_r24pre.mjs"
node $tool plan r24pre $stage
if ($LASTEXITCODE -ne 0) { throw "plan or hash failed" }
node r23i_drive.mjs 8874 r24pre "r24$stage"
if ($LASTEXITCODE -ne 0) { throw "discard aborted plan" }
node $tool reduce results_r23i $stage | Set-Content -Encoding utf8 "report-$stage.json"
if ($LASTEXITCODE -ne 0) { throw "discard incomplete report" }
```

DEDUCED. Primes and oracle timings stay out of treatment medians. Rotate treatments within each rep, reverse 30 m/s control order in rep 2 and keep each 82 oracle beside its stream. B pairs P1a, P2, P3 and P1b with fresh P0s at 30. Use B's P1a for B comparisons. At 82 each arm has its own adjacent oracle and stream, once per rep. Compare P0, P4, P1b and P3 within this profiled window only. GL wrapping can inflate p99 and late counts. Grouped geometry is displaced. Pop equality compares maximum percentages to the matching oracle and cannot confer visual acceptance.

## Read the report

DEDUCED. Reject errors, hidden runs, retries, dropped or misaligned counters, fallback, badBlob, missing workers, fixes, tiles or L2 shows. A reload invalidates the pinned 33-load comparison. Inspect the raw rows separately. Expect 25 L2, 2,251 draws, 80,507,314 scheduled bytes and equal build/warm coverage per load.

* prof.units retains the 18 M1 columns. prof.parts gives [id, level, load, objects, groups, scheduled bytes] per contributor. prof.programs holds before/after program counts aligned with createBuffer and bufferData. Fix 14 precompiles the cheap triangle for P3/P4. A positive count delta marks a compile. Report maxima with their complete rows, including bytes, GL timings and composition.
* ESTIMATE. Allocate mixed warm ms by group share, retain single-only and full shared bounds. For first visibility in run, subtract median render ms of the next five frames from render ms. Report main minus same-frame units with the same baseline procedure. Separate boot/prep/settle loads. Charge positive render excess, bounding simultaneous shows from zero to full. In every arm including P0, sum positive outside GL excess over the no-VAO median on run frames with VAOs and divide by run-first L2 shows. Add this deferred term to every charged line. Keep outside VAO totals.
* DEDUCED. Use run-first L2 p50 then median of rep p50s. Inspect ranges and paired treatment minus P0. Cross-arm savings use the median per-rep difference of these deltas alongside raw differences. The 25-tile fit uses objects, groups and MiB on raw build + warm. Report rank deficiency and disagreement above 15%. Withhold results if attribution changes the branch or spread exceeds the effect.
* DEDUCED. Read B before C before D before E. P4 ≤3 ms, show increase <1 ms and zero late at 82 favors JS-only R2-3k. P1a ≤3 provisionally admits A2, with upload if P3 saves >0.5 and show increase <1. Escalate §3.6 saving <1 conflicts. P1a in (3,3.6] saving ≥1 with P3 ≤3 and show increase <1 needs coordinator confirmation. Otherwise stop, with bind saving ≥1 leading to R2-4x design only, else CPU profiling. Inspect absolute show p50 >1, P1a build ≥0.6, noncompile build/warm >2 and bind <0.5 on a miss.
* DEDUCED. U1 separately requires P1b or P3 noncompile regular build/warm maxima ≤1 ms at both speeds, zero late and equal pop at 82 in that arm. Single oversize chunks (>524288 B, one object for warm) use 0.2 ms + MiB × measured buffer ms/MiB. Multi-object warm batches stay regular. Missing rate evidence cannot pass an oversize gate. Keep A2 on hold pending review. D2 remains 3.1 mm L0/L1 and 2 mm L2 and facades.
