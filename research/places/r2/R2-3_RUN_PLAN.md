# R2-3: GPU run plan for the coordinator (headless Chromium, about 35 min; NOT run by the designer or implementer)

- Written 2026-12-15, 10:25 PM EST with R2-3_DESIGN.md, before any code. Follows research/places/r1/RUN_PLAN.md (same
  runner, same protocol). Nothing in this file is measured yet; every number it produces is LOCAL-MEASURED, single
  runs, one machine, headless Chromium, 60 Hz, Fells only.
- Purpose: (a) measurement M1 (DESIGN.md 1.3): split a streaming unit into bytes, per-mesh GL work and per-render
  overhead; (b) the R2-3 acceptance lines (R2-3_DESIGN.md 5.4) for `?core=1` against `?core=0` in the same session.
- Tools the implementer must deliver before the window (named here, not yet written):
  `research/places/r2/tools/gen_plans_r2.py` (plans below, same JSON shape as gen_plans_r1.py),
  `research/places/r2/tools/analyse_r2.mjs` (analyse_r1.mjs lines plus the M1 fit and the core lines),
  `research/places/r2/tools/make_site_r2.sh` (make_site.sh plus links for core_glue.mjs, core_worker.mjs and the `.wasm`).
- Step 2 alone (control arm of M1) needs only the profile patch in reader.js, no core: it can run in an earlier
  8-minute window (R2-3_DESIGN.md decision 6).

## 0. Before the window (CPU only, about 6 min)
```sh
cd /home/tecnagamer/Documents/open3dearth
D=/home/tecnagamer/open3dearth-data
uptime                                                      # load average under 2 before anything timing-sensitive
TMPDIR=/tmp nice -n 19 $D/envs/py/bin/python -B -m pytest -p no:cacheprovider -q compiler/tests/test_reader_core_r2.py compiler/tests/test_reader1_stream.py compiler/tests/test_reader0_fly.py compiler/tests/test_instr5.py compiler/tests/test_web5.py
export CARGO_TARGET_DIR=/tmp/claude-1000/r23-target
(cd native && nice -n 19 cargo build --offline --locked -j1 --release -p o3e-reader --lib --target wasm32-unknown-unknown)
mkdir -p $D/r2/bin && cp $CARGO_TARGET_DIR/wasm32-unknown-unknown/release/o3e_reader.wasm $D/r2/bin/
sha256sum $D/r2/bin/o3e_reader.wasm >> $D/r2/run.log        # the binary that was measured
sh research/places/r2/tools/make_site_r2.sh $D/r2/site $D/r2/bin/o3e_reader.wasm    # refuses an existing directory
python3 -I -B research/places/r2/tools/gen_plans_r2.py      # writes r2_*.json into $D/r0/plans
mkdir -p $D/r2/results
nice -n 19 python3 -I -B research/places/r0/tools/r0_serve.py --dir $D/r2/site --out $D/r2/results --port 8964 > $D/r2/serve.log 2>&1 &
echo $! > $D/r2/serve.pid
```
- One site serves both arms: `core=0` is this checkout's reader.js on its JS path (T-R8 in the design proves it equals
  the reader before the edit in the simulation). The R1 control site is not rebuilt; R1's numbers are context only.
- `--locked` assumes the coordinator has refreshed native/Cargo.lock (R2-1 residual); otherwise drop it and say so.

## 1. GPU sharing protocol (memory note "GPU sharing protocol"; every item is part of the run)
1. The window is granted by Earth main through the coordinator. Without a grant: do not start.
2. Start: write one line to `~/bnge-tests/open3d-handoff/gpu-job.txt`
   ("R2-3 reader core fly runs, headless Chromium, 35 min, < 2 GB VRAM, started <time, 12-hour EST>") and send Earth
   main one line (job, duration, VRAM).
3. `free` below runs BOTH busy checks (`$D/tools/gpu_busy.sh` and `$D/r0/busy.sh`; exit 0 = busy) before EVERY drive
   line, so Chromium never starts on a busy card. While a drive runs, `r0_suite_drive.mjs` runs `$D/r0/busy.sh` every
   20 s and stops Chromium within seconds. Also run `sh $D/tools/gpu_busy.sh; echo $?` by hand about every 5 min
   during steps 4 and 5 and kill the drive (`kill $(cat $D/r2/chrome.pid)`) if it prints 0.
   R1 note: `gpu_busy.sh` reported "busy: BeamNG process" for konsole/zsh windows whose command line contains the
   name. Check `comm` of each match before treating it as clear; a real BeamNG process is a hard stop.
4. On ANY busy signal or a message from Earth main asking for the card: stop within 30 s, and do NOT resume until
   both checks have been clear for 5 minutes without a break. Plans are restartable: rerun only plans without
   `<plan>__done.json`.
5. First job is the short one (step 1, 2 min). Report its result to the coordinator before the long steps.
6. End (finished or stopped): delete `~/bnge-tests/open3d-handoff/gpu-job.txt`, kill the server by its pid file (own
   process only), send Earth main one line ("R2-3 finished/stopped, GPU free").
7. nice 19 on node and Chromium; 127.0.0.1 only, no data leaves the machine; VRAM far below 8 GB (DEDUCED from R0:
   77 MB of tile data; not monitored). One timing run at a time; no cargo, pytest or node harness during the window.

## 2. In the window
```sh
free(){ sh $D/tools/gpu_busy.sh && { echo "BUSY (gpu_busy.sh): stop, 5 min all-clear needed"; return 1; }; sh $D/r0/busy.sh && { echo "BUSY (busy.sh)"; return 1; }; return 0; }
DRIVE="nice -n 19 node research/places/r0/tools/r0_suite_drive.mjs http://127.0.0.1:8964 $D/r0/busy.sh $D/r2/chrome.pid"
A="node research/places/r2/tools/analyse_r2.mjs $D/r2/results"
free && $DRIVE r2_smoke r2_failfirst >> $D/r2/drive.log 2>&1 ; $A r2smoke ; $A r2ff     # step 1,  2 min: report, then go on
free && $DRIVE r2_m1_js              >> $D/r2/drive.log 2>&1 ; $A r2m1 js               # step 2,  4 min: M1, core=0
free && $DRIVE r2_m1_core            >> $D/r2/drive.log 2>&1 ; $A r2m1 core             # step 3,  4 min: M1, core=1
free && $DRIVE r2_head               >> $D/r2/drive.log 2>&1 ; $A r2head                # step 4, 12 min
free && $DRIVE r2_units              >> $D/r2/drive.log 2>&1 ; $A r2units               # step 5,  5 min
free && $DRIVE r2_shots r2_first     >> $D/r2/drive.log 2>&1 ; $A r2first               # step 6,  6 min
$D/envs/py/bin/python -I -B research/places/r0/tools/shots_diff.py $D/r2/results $D/instr5/shots_raw   # CPU, after the window
kill $(cat $D/r2/serve.pid) ; rm -f ~/bnge-tests/open3d-handoff/gpu-job.txt             # then message Earth main
```
| Step | Plan | Runs (query additions) | What it answers | Est. |
|---|---|---|---|---|
| 1 | r2_smoke | street 30, `dur=6`: oracle + stream with `core=1`; stream with `core=1&sms=1&prof=1` | core boots: `S.core.on`, tiles > 0, fallbacks 0, badBlob 0, no ERRORS | 1 min |
| 1 | r2_failfirst | street 30, `dur=8`: `core=1&coreinject=2` (every second tile of a worker fails in the core); `core=1&inject=stall@3,late@5` | fallback really runs (fallbacks > 0, 0 errors, 0 failed tiles); harness still flags a stall and a late tile with the core on | 1 min |
| 2 | r2_m1_js | street 13.9, 30, 82 stream, `core=0&sms=1.5&prof=1` | M1 on today's path: a, b, c and where the 13-15 ms warm units come from | 4 min |
| 3 | r2_m1_core | the same three, `core=1&sms=1.5&prof=1` | M1 on the chunk path; buffers, vertex arrays, bytes per unit | 4 min |
| 4 | r2_head | street 13.9, 30, 82 x (oracle, stream) x (`core=0`, `core=1`), defaults, `pop=1` | late frames, dt, work p99/max, pop: the fly-suite line | 12 min |
| 5 | r2_units | street 13.9, 30, 82 stream x (`core=0`, `core=1`) with `sms=1&smsnow=3` (paired with step 4's oracles) | unit maxima (<= 1 ms line), per-L2-tile formula, late frames under the budget | 5 min |
| 6 | r2_shots | 5 INSTR-5b views x (`core=0` tag `default`, `core=1` tag `core`), 2226 x 1125 | static look; shot bytes | 2 min |
| 6 | r2_first | 5 views x (`core=0`, `core=1`) x 3 fresh loads, record `firstFrameMs`, `viewCompleteMs`, `S.core.compileMs`, `S.obj.ms` | first view not slower | 4 min |
Total about 33 min plus checks. If the window is 25 min: run 1, 2, 3, 5, 6 (r2_shots only) and cut step 4 to street
30 and 82. Steps 2 and 3 are never cut: they are the reason for the window. `prof=1` runs are not used for the
headline lines (the wrappers cost time), and headline runs carry no `prof`.

## 3. M1: what the 20-line profile records (`?prof=1`, reader.js)
- Wrapped once on `renderer.getContext()`: `bufferData`, `bufferSubData`, `texImage2D`, `texSubImage2D`,
  `texStorage2D`, `generateMipmap`, `createBuffer`, `deleteBuffer`, `createVertexArray`, `deleteVertexArray`,
  `vertexAttribPointer`, `drawElements`. Each wrapper adds to a counter record: calls, bytes (`byteLength` of the data
  argument for the buffer calls), and ms (two `performance.now()` around the call).
- `unit(stage, t)` (the existing per-unit hook of `streamStep`) snapshots and clears the counters and pushes one row:
  `[stage, frameNo, tile id, level, ms, meshes, chunks, nBuf, bufBytes, bufMs, nVao, nAttrPtr, nDraw, drawMs, nTex,
  texMs, mipMs, nDel]` to `S.prof.units` (cap 20,000 rows). `meshes` = meshes built (build unit) or selected (warm
  unit); a warm unit that spans tiles records the first tile and a flag.
- GL work outside units (the frame's real render: first shadow-pass vertex arrays, late texture binds) goes to one
  row per frame in `S.prof.frames` when any counter is non-zero: this is the cost the unit budget does not see.
- `flyEnd` copies `S.prof` into the result. Size ESTIMATE: 2,500 unit rows x 18 numbers, under 1 MB per run.
- `analyse_r2.mjs r2m1 <arm>` prints, per run and pooled over the three speeds:
  1. least squares of warm unit ms on (bufBytes in MB, meshes, 1): **a ms/MB, b ms/mesh, c ms/unit**, with R^2 and the
     residual p95; the same fit with nBuf and nVao as separate regressors (per-buffer against per-vertex-array cost);
  2. share of warm ms inside `bufferData`, inside `drawElements`, and unattributed (three's own JS);
  3. the 10 largest warm units with all columns (what a 13-15 ms unit contains: bytes, a first program, a texture);
  4. texture units: ms inside `texImage2D`/`texStorage2D` against `generateMipmap` (input for the texture trial);
  5. per L2 tile: sum of build + warm unit ms by tile id, median and max (the direct form of the 3 ms line);
  6. out-of-unit GL work per frame: p50, p99, max ms and what it was.
- Caveats to print with the table: timer resolution (PUBLISHED, from memory: 100 us in Chromium without cross-origin
  isolation, so per-call ms are sums of coarse readings; the fits use unit totals and counts); `bufferData` returns
  before the GPU process has finished; single runs.

## 4. Reading the output
- Step 1: `r2smoke_*`: `core on`, `fallbacks 0`. `core off (<why>)`: stop, the site is wrong (missing `.wasm`, abi).
  `r2ff_*coreinject`: fallbacks > 0 with late and error lines clean, else the fallback is broken: stop before step 3.
- Steps 2-3 (M1): compare b x meshes against a x MB for a median L2 tile (98 meshes, 3.28 MB). Hypothesis 1.3 of
  DESIGN.md says b x meshes is larger on `core=0`. On `core=1` nBuf per L2 tile must drop to about a tenth and
  bufBytes must stay equal (80.5 MB over the path, both arms): if bufBytes differ, stop and report (invariant B4).
- Step 4: gated lines = street 13.9 and 30, as R1. `core=1`: 0 late frames on all three, dt max 16.8. Work p99 is
  reported against `core=0` of this session only (R1 saw work p99 move between sessions).
- Step 5: `units build max`, `units warm max` <= 1.0 ms with `core=1`; `units over budget` by stage; the per-L2-tile
  formula (98 x build ms per mesh + 3.28 x warm ms per MB) for both arms next to step 3's direct per-tile sums.
- Step 6: `shots_diff.py`: `core` and `default` against INSTR-5b <= 0.06 % px > 24; `core` against `default`
  expected 0 px (R1 residual: `default` road differed from `all` by 5 px, so up to that is session noise).
  `r2first`: medians of 3; `compileMs` says how much of a slower first view is the module.

## 5. Decisions after the run (the default stays `core` off in every row; R2-9 turns it on)
| Result | Action |
|---|---|
| all six lines of R2-3_DESIGN.md 5.4 pass | R2-3 accepted; record a, b, c in DESIGN.md 1.3 (labels LOCAL-MEASURED); go to R2-4 |
| units <= 1 ms pass, per L2 tile > 3 ms, M1: vertex arrays and draws dominate | R2-3 ACCEPT-WITH-RESIDUALS at most; decision 2 of the design (carry the 3 ms line to R2-7, or a per-chunk quantisation note); do not merge draws ad hoc |
| per L2 tile > 3 ms, M1: bytes dominate (a x MB) | the floor of DESIGN.md 1.5 applies (copy on the context's thread); report; the line needs fewer bytes (R2-7) |
| a unit over 1 ms with `core=1` | read row 3 of the M1 table: an oversize chunk (`n_oversize` > 0) -> lower `chunk_limit`; a first-use program or texture inside the unit -> not an upload cost, report separately; many meshes -> lower `warmn` and rerun step 5 only |
| late frames with `core=1` but not `core=0` | look at `S.obj.ms` (worker latency: serial jobs, module wait); keep off; implementer gets the run JSON |
| fallbacks > 0 or badBlob > 0 without `coreinject` | core bug: stop the plan after the current step, hand the code and tile id to the implementer |
| shots differ beyond 0.06 %, or `core` against `default` far above 5 px | stop; compare per-draw matrices and bounds on that view in the simulation (T-R3) |
| first view slower by more than 5 % or 50 ms | decision 4 of the design: attach the module late instead of waiting for it; rerun r2_first only |
| M1 control arm (step 2) contradicts hypothesis 1.3 before the core exists (early window) | re-size R2-3 with the coordinator before Codex starts on reader.js |

## 6. Not covered by this plan
144 Hz, Firefox, throttled network, a weaker GPU, a site larger than Fells, BeamNG, a normal (non-headless) window,
repeats for variance (single runs per configuration, as R0 and R1), GPU-process time, memory after long drives
(the 10,000-cycle test is CPU-side). Worker timing in the browser is read from `S.obj.ms` only; a proper browser
worker benchmark with restarts is R0-wasm-browser's method and is not repeated here.
