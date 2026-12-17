# R2-4d | coordinator on the Windows PC only

## Freeze and reserve

DEDUCED — Use one new, space-free project directory with the existing app, repo and a private r24d sibling. Copy bytes with no line-ending conversion. Include compiler/web (including serve.py and static/fly.js), the r0 server and the new r2 tools, both reducers and both manifests. Install the staged r24d_operator/r23i_drive.mjs beside repo and r24d_operator/r0_serve.py over **only the scratch copy** in repo/research/places/r0/tools. These are the A2 driver and the server after scratch_r0_serve.diff, also used for B. HTTP/1.0, queue 511, daemon threads, 50 ms polling, normal server priority, readiness before Chrome, cleanup on startup failure and completed-ID checks including primes and last result. Preserve STOP and busy checks. Use the existing Python 3.12, Node 22 and Chrome setup. No dependency changes. No old plans or results.

LOCAL-MEASURED — The installed child is `$HOME/open3dearth-data/r2/r24d` with an empty plans directory. Copy it including plans. The manifest r24d-site.sha256 is relative to its parent. The two operator files can be reproduced from research/places/r2/results_r24pre_win2. Copy scratch_r23i_drive.mjs.txt unchanged as r23i_drive.mjs (c2199e19…). Apply scratch_r0_serve.diff to research/places/r0/tools/r0_serve.py with output in a fresh directory (bb16f94e…). Full pins are checked below. For a missing sibling run from the repository root on Linux.

```sh
set -eu
ops="$HOME/open3dearth-data/r2/r24d_operator"
src=research/places/r2/results_r24pre_win2
mkdir "$ops"
cp "$src/scratch_r23i_drive.mjs.txt" "$ops/r23i_drive.mjs"
patch -o "$ops/r0_serve.py" research/places/r0/tools/r0_serve.py < "$src/scratch_r0_serve.diff"
sha256sum "$ops"/*
```

DEDUCED — The pinned source build is 11d01dc0870ed760 from instr5/site_r24c2. To reproduce on Linux with a local release WASM, set DATA, WASM and a new empty OUT first.

```sh
set -eu
T=research/places/r2/tools
sha256sum -c "$T/r24d-tools.sha256"
nice -n 19 taskset -c 15 python3 -I -B "$T/make_r24d.py" "$DATA/instr5/site_r24c2" "$WASM" "$OUT/r24d" > "$OUT/site.sha256"
cmp "$OUT/site.sha256" "$T/r24d-site.sha256"
nice -n 19 taskset -c 15 node "$T/analyse_r24d.mjs" verify "$OUT/r24d"
nice -n 19 taskset -c 15 node --max-old-space-size=2048 --wasm-max-mem-pages=8192 "$T/r24d_uv.mjs" "$OUT/r24d" > "$OUT/uv.json"
cmp "$OUT/uv.json" "$T/r24d-uv.json"
```

ESTIMATE — Book two hours exclusive including setup and review, with contingency to three. 107 entries comprise five untimed readback controls, 45 first views, three primes and 54 flies. At the B cadence of about 36 s at 30 and 16–20 s at 82, allowing 70–80 s at 13.9 gives about 40–45 minutes of flies plus static loads, checks and cleanup. Allow at least 2 GiB free for output and profiles. Stop if the owned run exceeds 8 GiB of resident memory. Never set a Node virtual memory limit.

DEDUCED — Obtain the exclusive window from the coordinator before starting. No other browser, GPU app, game, benchmark, build, transfer, trace or competing session during the window. Record two quiet samples before launch and poll about every three minutes using research/places/r2/results_r24pre_win4/scratch_poll_B4.ps1.txt. In the private copy set the working directory to the fresh project, change the file filter to r24d_* and label the count Dfiles. Run without -Arm before launch and with -Arm during the drive. Keep STOP enabled. Check foreign CPU, GPU and process names, recording only sanitized summaries. Record power plan, lock/display state, GPU, driver, actual renderer, viewport, scale, Chrome version and revision. Keep them fixed. Stop on contention, unknown load, changes or a lost reservation. Never stop foreign processes.

## Run once in PowerShell from the project directory

DEDUCED — Check manifest authenticity against the reviewed Linux copy. The first line pins the new reducer. The second pins the immutable pre reducer used for fit, vaoFit and placeboGate. The project may contain only a fresh plans directory. The planner refuses overwrite. Save logs privately.

```powershell
$ErrorActionPreference = 'Stop'
$t = 'repo/research/places/r2/tools'
$python = Join-Path $env:LOCALAPPDATA 'Programs/Python/Python312/python.exe'
if (!(Test-Path $python)) { throw 'driver interpreter missing' }
$tool = "$t/analyse_r24d.mjs"
function Check-FileHash($file, $digest) {
  if ((Get-FileHash -Algorithm SHA256 -LiteralPath $file).Hash -ne $digest) { throw "pin failed $file" }
}
function Check-WindowFiles {
  foreach ($line in Get-Content "$t/r24d-tools.sha256") {
    $h,$file = $line -split '  ',2
    Check-FileHash "repo/$file" $h
  }
  Check-FileHash 'r23i_drive.mjs' 'c2199e1997c4ea4df37770dadbf8deeccbe17510c7ba3f0d9a5fc0d6d1927985'
  Check-FileHash 'repo/research/places/r0/tools/r0_serve.py' 'bb16f94e6898e14dd66f1cf18456942072a11f5767f53def50e8fcf5c18d5381'
  node $tool verify r24d
  if ($LASTEXITCODE) { throw 'site drift' }
}
foreach ($f in 'STOP','results_r23i','drive.log','report-D.json','pairs','serve.log','pids.txt') {
  if (Test-Path $f) { throw "use a fresh folder, found $f" }
}
if (Get-ChildItem r24d/plans -Force) { throw 'plans not empty' }
Check-WindowFiles
powercfg /getactivescheme
tasklist
Get-Counter '\Processor(_Total)\% Processor Time' -SampleInterval 5 -MaxSamples 2
```

DEDUCED — Inspect load before continuing. Start a separate monitoring console in the same directory. Keep tasklist output private. The driver records its own process IDs. A software renderer is invalid. The driver’s initial empty suite navigation is a readiness probe only.

```powershell
node $tool plan r24d
if ($LASTEXITCODE) { throw 'plan failed' }
$planHash = (Get-FileHash r24d/plans/r24d.json).Hash
node r23i_drive.mjs 8874 r24d r24d | Tee-Object -FilePath drive.log
if ($LASTEXITCODE -or (Test-Path STOP)) { throw 'void window' }
if (Select-String -Path drive.log -Pattern 'EXCEPTION') { throw 'void window' }
Check-WindowFiles
Check-FileHash 'r24d/plans/r24d.json' $planHash
Get-ChildItem results_r23i/*.json | Sort-Object Name | ForEach-Object {
  (Get-FileHash $_.FullName).Hash.ToLowerInvariant() + '  ' + $_.Name
} | Set-Content -Encoding ascii raw_D_sha256.txt
$counts = node $tool inventory results_r23i
if ($LASTEXITCODE) { throw 'layout evidence failure' }
$counts | Set-Content -Encoding utf8 inventory.json
$report = node $tool reduce results_r23i
if ($LASTEXITCODE) { throw 'rejected, preserve evidence' }
$report | Set-Content -Encoding utf8 report-D.json
Get-FileHash report-D.json
& $python -I -B "$t/r24d_pairs.py" results_r23i pairs
if ($LASTEXITCODE) { throw 'HOLD VISUAL, preserve timing report' }
```

DEDUCED — Abort by writing `'abort' | Set-Content STOP` in the second console. Allow the driver’s busy poll and finally block to finish. For a hung navigation use Ctrl+C in its own console. Confirm the recorded children exited and the private profile was removed. Verify ownership and creation time before any manual cleanup. Never act on a reused PID. Preserve the directory and STOP on failure. Release the exclusive reservation after checking cleanup. A retry, hidden run, stuck entry past timeout, missing result, console or GL error, fallback, badBlob, missing worker, dropped row, changed hash, interruption or load conflict voids the window. Never trim, resume, pool or silently retry. Escalate for a fresh window. A gate miss is a result and must be retained.

## Read and return

DEDUCED — There is no probe A/B branch here. Keep one browser session with fresh iframes. Check the pristine static reader on five INSTR-5b views, three loads per arm. For each firstFrameMs and viewCompleteMs median require at most classic plus max(5%, 50 ms). Inspect the static PNGs for visual changes. For flies, observed.js adds timing and evidence to the pinned production path. It is not byte-identical to reader.js. Use core=1, fix=10,14, prof=1, default SMS 0 and warm cap 96. Classic uses bake=0. Bake uses bake=1. Upload adds warmup=1 to bake. Archived classic runs omitted bake. Each of three rotating reps at each street speed pairs each stream with its own immediately preceding oracle. Primes enter G1 only. Require zero late frames at all three speeds and dt max ≤16.8 ms at 13.9 and 30 only. Read each arm’s timing array for stream, same-rep classic and matching oracle dt maxima. At 82 aboveClassic flags stream > classic +16.7 ms for review only. Read u1.popDelta as stream minus oracle maximum pop in percentage points per 82 rep. No tolerance or equality gate. No pooling with pre or historical results.

DEDUCED — Use summary.bake.classic and summary.upload.classic for treatment minus classic. Use summary.upload.bake for incremental upload minus bake, including the strict show increase <1 ms and zero late at 82. Read decision.speedPass independently of broader eligibility. Use the unrounded measured charge ≤3.0 ms, absolute showFrame ≤1.0 ms and the fit cross-check within 15%. Review G1–5 and attribution flags as described in R2-4d_PREP_NOTES.md. An inclusive straddle requests review for a repeat even at equality. Only upload uses the show increase for this rule. Read charged for individual tile maxima, p50 and shown counts per 30 rep. Different run-first L2 ID sets within a speed and rep invalidate timing, even at equal counts. A high attribution endpoint alone cannot change the measured point verdict. U1 is reported only. Review actual warm uploads, draw counts, boot and final programs, noncompile maxima and steady deltas. Keep defaults unchanged pending review.

DEDUCED — Read summary.bake.steady and summary.upload.steady for the per-rep p50 of matched steady render differences and call and triangle ratios vs classic at 30. Inspect upload.bake.steady[].diagnostic for the incremental comparison. Over-draw and steady slowdown are reported only pending coordinator tolerance. The diagnostic main subtracts same-frame build units even though SMS 0 builds run in worker-message continuations outside the frame callback. This can bias main low. Neither the charged metric nor a gate uses main.

DEDUCED — A failed pixel comparison records visual.error and HOLD VISUAL. Read timingDisposition and decision.speedPass separately. Preserve any timing failure and never accept through a visual hold. Save report-D.json before extracting PNGs. Compare pairs/overview, east and marking (L2) classic vs bake PNGs visually at native scale and zoom. Inspect facade alignment, seams, jitter, signs, window detail, texture stretch, near-ties and road paint. Record each finding. Require exact classic repeat, exact layout-2 per-draw vs grouped and exact upload vs bake. Thus classic differences must equal those against per-draw in every view. DESIGN §10.10 supersedes the old fixed pixel percentage. Any unexplained difference, insufficient facade detail or nonzero numeric UV shift holds visual acceptance. Vertex UV equality cannot bound texture sampling.

DEDUCED — Keep all 107 raw results, r24d__done.json, private logs and attempts on the Windows PC. For replay verify all 108 raw hashes and rerun reduce unchanged. No reframe or rereduce of historical pre inputs. Return report-D.json, inventory.json, raw_D_sha256.txt, the plan and pins, six lossless PNGs, numeric UV report, sanitized drive and isolation summaries and RUN_D.md to research/places/r2/results_r24d_win. Record aborts, tool hashes, complete timing verdicts, uncertainty, visual review and unresolved issues. Exclude machine identifiers, paths, account details, profile data and raw process lists.
