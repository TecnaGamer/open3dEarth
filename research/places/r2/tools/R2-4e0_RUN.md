# R2-4e0 B and C on the Windows PC

DEDUCED — Coordinator only, after reservation. Leave `D:\bnge-test` untouched. Use a **fresh, space-free folder** outside it for each attempt. No reuse of outputs, profiles, server or plan from an interrupted attempt. Keep all logs and raw files private. No dependency changes.

ESTIMATE — Plan **about 25 minutes** per R2-56 §3.6. Allow 3 for verification and warm load, 6 for 32 captures, 8 for six alternating street runs including charge, 3 for two static batches and 5 margin including the mandatory dry run. No full-size browser timings exist yet. Allow separate copy time and at least 2 GiB free.

DEDUCED — Reserve 40 minutes. **Hard stop at minute 35 including cleanup**. Start the clock when the window opens, before checks. Both driver launches share that clock. The watchdog interrupts at minute 32 to leave three minutes for cleanup. The last five minutes of the reservation are unused. Entry timeouts total 1,386 seconds, including the dry run, from 33 captures at 22 seconds, six streams at 65 and three static batches at 90. Startup, inter-entry pauses, checks and cleanup are additional. Stop earlier if the remaining time is insufficient.

## Prepare before the window

DEDUCED — From the repository root on the preparation machine, with DATA set to the data root and OUT set to a new destination for both siblings, reproduce or verify the reviewed bundle. The generator needs the pinned D siblings. Keep the exact bytes and line endings. Do not run the old smoke or start a browser during preparation.

```sh
set -eu
T=research/places/r2/tools
sha256sum -c "$T/r24e0-tools.sha256"
nice -n 19 taskset -c 15 python3 -I -B "$T/make_r24e0.py" "$DATA/r2" "$OUT"
nice -n 19 taskset -c 15 node "$T/analyse_r24e0.mjs" verify "$OUT/r24e0"
sha256sum "$OUT"/r24e0_operator/*
```

DEDUCED — In the new project folder on the Windows PC, place the existing portable app at `app/chrome-win64/chrome.exe`, the generated `r24e0` directory including plans, and a scratch `repo` containing the tool manifest and every repo-relative file it lists. Place the generated `r24e0_operator/r23i_drive.mjs` at project root and its `r0_serve.py` at `repo/research/places/r0/tools/r0_serve.py` in this copy only. Use the existing Node 22 and Python 3.12. Take the r24e0-tools.sha256 digest from the coordinator's reviewed R2-4e0_NOTES.md, Tooling → Review disposition, independently of this copy. Enter it at the prompt below. Browser, Node and Python binaries are version-recorded only. No detached launcher. Keep the foreground PowerShell session and its connection alive until the driver exits and cleanup is verified.

## Check and launch

DEDUCED — Open two consoles in that folder. In the first run the following. Check for quiet CPU and GPU, power plan, fixed display state, free disk and exclusive use. Record the driver version, browser version, renderer, scale and viewport privately. No other GPU application, game, transfer, build, benchmark or active browser. Never stop another process to clear the machine.

```powershell
$windowStart = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
$ErrorActionPreference = 'Stop'
$manifest = (Read-Host 'Reviewed tools SHA256 from the Tooling notes').Trim()
if ($manifest -notmatch '^[0-9a-f]{64}$') { throw 'missing manifest pin' }
$t = 'repo/research/places/r2/tools'
$tool = "$t/analyse_r24e0.mjs"
$plan = 'r24e0/plans/plan_r24e0.json'
$expected = '5dc2f9bb38debcb335ee645775a9e19d7e4708d25c2a5de04af78613801522cb'
function Confirm-Digest($file,$hash) {
  if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $hash) { throw "pin failed $file" }
}
function Confirm-Window {
  Confirm-Digest "$t/r24e0-tools.sha256" $manifest
  foreach ($line in Get-Content "$t/r24e0-tools.sha256") {
    $h,$file = $line -split '  ',2
    Confirm-Digest "repo/$file" $h
  }
  Confirm-Digest 'r23i_drive.mjs' '57da5333591506dea3002654fb610e67a8c80aa90030ae347ac2ead39d938fa1'
  Confirm-Digest 'repo/research/places/r0/tools/r0_serve.py' 'bb16f94e6898e14dd66f1cf18456942072a11f5767f53def50e8fcf5c18d5381'
  Confirm-Digest $plan $expected
  node $tool verify r24e0
  if ($LASTEXITCODE) { throw 'site drift' }
}
foreach ($f in 'STOP','dry-evidence','dry.log','results_r23i','drive.log','serve.log','pids.txt','E','prof-*','poll_state.txt','raw_E_sha256.txt') {
  if (Test-Path $f) { throw "fresh folder required, found $f" }
}
if (!(Test-Path "$env:LOCALAPPDATA/Programs/Python/Python312/python.exe")) { throw 'Python missing' }
Confirm-Window
$before = (Get-FileHash $plan).Hash
$before | Set-Content -Encoding ascii plan-before.txt
powercfg /getactivescheme
nvidia-smi
Get-Counter '\Processor(_Total)\% Processor Time' -SampleInterval 5 -MaxSamples 2
```

DEDUCED — In the second console prepare the existing isolation poll in the private copy. Take two quiet samples. While driving run `& ./poll.ps1 -Arm` about every three minutes and watch the clock and GPU separately. The poll flags foreign builds, games, Python and two consecutive foreign CPU samples above 25%.

```powershell
$src = 'repo/research/places/r2/results_r24pre_win4/scratch_poll_B4.ps1.txt'
(Get-Content $src) -replace '^Set-Location .*','Set-Location $PSScriptRoot' -replace 'r24B_','r24e0_' -replace 'Bfiles','Efiles' | Set-Content -Encoding ascii poll.ps1
& ./poll.ps1
Start-Sleep -Seconds 5
& ./poll.ps1
```

DEDUCED — Start in the first console after both samples are clear. Stay attached. The driver uses the local server only. Look for the RTX 3060 and ANGLE D3D11. Stop on an unknown or software renderer. The 7900 XTX is a separate option for a reserved Linux run with the same site and plan. Its C numbers are report-only. The supplied driver is Windows-specific.

### Mandatory dry run on the Windows PC

DEDUCED — The injected E fixture has **never run in a browser** during preparation. Syntax and synthetic checks leave real readback, POST size, static looping and cross-arm equality unverified. Run the first F1 classic entry and the classic seven-view static batch with dry-only IDs. Confirm the dry acceptance line, driver exit, no exception, clean process exit and profile removal. Any failure voids the window. Do not continue to measurement, repair in place or reuse dry output. The dry run cannot establish cross-arm equivalence.

```powershell
node r23i_drive.mjs 8874 r24e0 dry_r24e0 $windowStart | Tee-Object -FilePath dry.log
if ($LASTEXITCODE -or (Test-Path STOP) -or (Test-Path 'prof-*')) { throw 'abort dry run' }
if (Select-String -Path dry.log -Pattern 'EXCEPTION|ABORT|profile cleanup') { throw 'abort dry run' }
Confirm-Window
node $tool dry $plan results_r23i
if ($LASTEXITCODE) { throw 'abort dry validation' }
New-Item -ItemType Directory dry-evidence | Out-Null
Move-Item results_r23i,serve.log,pids.txt,dry.log -Destination dry-evidence
```

### Measurement after successful dry validation only

DEDUCED — Keep the first console open. Use the same clock. Confirm the dry log is separate and the next profile and results folder will be fresh.

```powershell
if (!(Test-Path dry-evidence/dry.log) -or (Test-Path results_r23i)) { throw 'dry run required' }
node r23i_drive.mjs 8874 r24e0 plan_r24e0 $windowStart | Tee-Object -FilePath drive.log
$exit = $LASTEXITCODE
$after = (Get-FileHash $plan).Hash
$after | Set-Content -Encoding ascii plan-after.txt
Confirm-Window
if ($exit -or $before -ne $after -or (Test-Path STOP) -or (Test-Path 'prof-*')) { throw 'void window' }
if (Select-String -Path drive.log -Pattern 'EXCEPTION|ABORT|profile cleanup') { throw 'void window' }
Get-ChildItem results_r23i/*.json | Sort-Object Name | ForEach-Object {
  (Get-FileHash $_.FullName).Hash.ToLowerInvariant() + '  ' + $_.Name
} | Set-Content -Encoding ascii raw_E_sha256.txt
```

DEDUCED — Abort with `'abort' | Set-Content STOP` in the second console. Allow up to 20 seconds for polling. Use Ctrl+C in the attached console for a hang or at minute 32. Confirm server and browser exit and removal of this attempt's private prof-* folder on success or failure. Check creation time and ownership against pids.txt before manual cleanup. Never signal a reused PID. Confirm cleanup by minute 35. Release the reservation after cleanup. Preserve partial results and STOP. A retry, hidden page, timeout, exception, context loss, fallback, refusal, bad blob, missing worker or row, hash change, contention, unknown load, owned memory above 8 GiB, lost session or lost reservation voids the attempt. Start fresh only after a new reservation. Never trim or pool.

## Reduce and review

DEDUCED — After cleanup, run from the same project folder. Node writes UTF-8 directly. Do not redirect report text through PowerShell. Preserve numeric failures as results.

```powershell
node $tool reduce $plan results_r23i E
if ($LASTEXITCODE) { throw 'evidence rejected, preserve attempt' }
Get-FileHash E/report-E.json
```

DEDUCED — Require 40 measured results and one completion file. Verify all 41 raw hashes on replay. Exclude dry evidence. The reducer checks the frozen plan bytes and every echoed entry. Both within-rep exact comparisons must yield zero changed pixels. The added stable gate fails Bnumeric if classic or bake bytes differ between reps. Every maximum channel delta of at least 17 must lie within two Euclidean pixels of the classic Sobel mask. Test 8-connected components twice. Fail any changed component of at least 64 pixels averaging above 4, and any component of at least 64 pixels formed solely from deltas above 4. Share, maximum and histogram remain descriptive.

### Fable visual read

1. DEDUCED — The coordinator checks report-E.json's cropIndex field and provides Fable with `E/crops-E.json` and its PNGs. The index uses top-left pixel coordinates for one arm. Display each PNG at 100% with one source pixel per screen pixel, no fit-to-window. Check the displayed width is twice the indexed width and height is unchanged. If the reader rescales it, request a focused crop. Classic is left, bake right.
2. DEDUCED — For each F1–F4 rep in the index inspect the peak, off-edge and both failing-patch crops when present. Check the three named candidates centred on the strongest changes in the upper, middle and lower thirds. Use the overlapping 5 × 3 grid to locate the actual arch or cornice, window reveal and wall/ground joint. Check F4 paint too. Do not infer a feature from a filename. Rep 2 is repeated in the index only on drift.
3. DEDUCED — If a candidate misses its feature, Fable gives the coordinator the grid filename and pixel offset in one half. Add that offset to the indexed x and y. In the same project folder use the following command with the actual view, rep, centre and new filename. It checks the original image hashes and emits a 512 × 256 pair. Return it with its source coordinates.

```powershell
node $tool focus $plan results_r23i E/report-E.json $view $rep $x $y $newPng
if ($LASTEXITCODE) { throw 'hold visual review' }
```

4. DEDUCED — Fable writes `research/places/r2/results_r24e0/visual-E.md` separately from the immutable report. Record the report digest and one row per view, rep and feature or hotspot with PNG, centre, verified scale and “no visible difference” or the named difference. Mark unavailable features or insufficient scale as HOLD. Any named difference, incomplete read or missing detail holds the flip. F2 remains on HOLD from Step A.

### Timing disposition

DEDUCED — Coordinator amendment of 2026-12-16 before any E measurement. T1 alone gates Cnumeric on the Windows PC. For each of seven fixed views and three same-rep dense street pairs, require render delta p50 ≤ 0.5 ms and p95 ≤ 1.0 ms. Return n, p50, p95 and T1 for each. The classic-first order leaves drift unbalanced. Triangles and the dense charge are descriptive.

**T2 (ESTIMATE, predicted FAIL; classic baseline also exceeds it)** — Report the original ≤1,000-call test on every steady bake street frame including unmatched frames, plus all frames of F1–F4 and marking. Only overview and east are exempt. Return T2 and classic and bake maxima side by side. No integrated-device measurement supports that estimate. LOCAL-MEASURED — D steady maxima were 1,066 classic and 1,261 bake in all three reps. The default already exceeds it, so the absolute threshold cannot isolate bake overhead. This window reports T2 without gating on it.

HYPOTHESIS — Street T1 p95 may be borderline. D replay with synthetic membership gave 1.3 / 1.0 / 1.0 ms. Keep the predeclared threshold on the actual data.

DEDUCED — Return the plan, both plan hashes, pins, raw hashes, report, crop index, PNGs, sanitized isolation and renderer summary, visual read and residuals. Keep raw files, paths, process lists and private logs on the Windows PC.
