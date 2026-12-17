# R2-4e0 B and C on the Windows PC

DEDUCED — Coordinator only, after reservation. Leave `D:\bnge-test` untouched. Use a **fresh, space-free folder** outside it for each attempt. No reuse of outputs, profiles, server or plan from an interrupted attempt. Keep all logs and raw files private. No dependency changes.

ESTIMATE — R2-56 §3.6 allows 3 minutes for verification and warm load, 6 for 32 captures, 8 for six alternating street runs including charge, 3 for two static batches and 5 margin. Total 25 minutes. Allow separate copy time before the window, at least 2 GiB free. **Hard stop at 40 minutes** from window start, including any stalls. The driver also has a 40-minute watchdog from launch. Never extend the reservation.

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

DEDUCED — In the new project folder on the Windows PC, place the existing portable app at `app/chrome-win64/chrome.exe`, the generated `r24e0` directory including plans, and a scratch `repo` containing the tool manifest and every repo-relative file it lists. Place the generated `r24e0_operator/r23i_drive.mjs` at project root and its `r0_serve.py` at `repo/research/places/r0/tools/r0_serve.py` in this copy only. Use the existing Node 22 and Python 3.12. Compare the manifest SHA256 with the reviewed origin independently. No detached launcher. Keep the foreground PowerShell session and its connection alive until the driver exits and cleanup is verified.

## Check and launch

DEDUCED — Open two consoles in that folder. In the first run the following. Check for quiet CPU and GPU, power plan, fixed display state, free disk and exclusive use. Record the driver version, browser version, renderer, scale and viewport privately. No other GPU application, game, transfer, build, benchmark or active browser. Never stop another process to clear the machine.

```powershell
$ErrorActionPreference = 'Stop'
$t = 'repo/research/places/r2/tools'
$tool = "$t/analyse_r24e0.mjs"
$plan = 'r24e0/plans/plan_r24e0.json'
$expected = 'ea9a2a2fdd1e402ca76d622ca484bc03a1626526127f397b93f0a8f9b71473f1'
function Confirm-Digest($file,$hash) {
  if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $hash) { throw "pin failed $file" }
}
function Confirm-Window {
  foreach ($line in Get-Content "$t/r24e0-tools.sha256") {
    $h,$file = $line -split '  ',2
    Confirm-Digest "repo/$file" $h
  }
  Confirm-Digest 'r23i_drive.mjs' '3e8e6f9f0f172f30cb25aef1701116dce2fbe237da53da40e6ccbfc91983e6f0'
  Confirm-Digest 'repo/research/places/r0/tools/r0_serve.py' 'bb16f94e6898e14dd66f1cf18456942072a11f5767f53def50e8fcf5c18d5381'
  Confirm-Digest $plan $expected
  node $tool verify r24e0
  if ($LASTEXITCODE) { throw 'site drift' }
}
foreach ($f in 'STOP','results_r23i','drive.log','serve.log','pids.txt','E','prof-*','poll_state.txt','raw_E_sha256.txt') {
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

```powershell
node r23i_drive.mjs 8874 r24e0 plan_r24e0 | Tee-Object -FilePath drive.log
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

DEDUCED — Abort with `'abort' | Set-Content STOP` in the second console. Allow up to 20 seconds for polling. Use Ctrl+C in the attached console for a hang or at the hard stop. Confirm server and browser exit and removal of this attempt's private prof-* folder on success or failure. Check creation time and ownership against pids.txt before manual cleanup. Never signal a reused PID. Release the reservation after cleanup. Preserve partial results and STOP. A retry, hidden page, timeout, exception, context loss, fallback, refusal, bad blob, missing worker or row, hash change, contention, unknown load, owned memory above 8 GiB, lost session or lost reservation voids the attempt. Start fresh only after a new reservation. Never trim or pool.

## Reduce and review

DEDUCED — After cleanup, run from the same project folder. Node writes UTF-8 directly. Do not redirect report text through PowerShell. Preserve numeric failures as results.

```powershell
node $tool reduce $plan results_r23i E
if ($LASTEXITCODE) { throw 'evidence rejected, preserve attempt' }
Get-FileHash E/report-E.json
```

DEDUCED — Require 40 results and one completion file. Verify all 41 raw hashes on replay. The reducer checks the frozen plan bytes and every echoed entry. Read Bnumeric, Cnumeric, Cscope and individual failures separately. Both exact comparisons must be zero. A classic-to-bake maximum channel change of at least 17 must be within two Euclidean pixels of the classic Sobel mask. No 8-connected changed component of 64 or more pixels may average above 4. Share, maximum and histogram are descriptive.

DEDUCED — Review cropList with Fable at native scale. Each PNG stacks classic over bake. The three overlapping bands cover the frame. Confirm the requested feature actually appears, including the joint and the paint in F4. Record “no visible difference” or name the difference per feature and view. Missing detail, any named difference or a missing read holds the flip. Rep 2 gets extra crops on drift. F2 still fails Step A and needs review.

DEDUCED — T1 uses paired render differences per view and rep, p50 at most 0.5 ms and p95 at most 1.0 ms. T2 allows at most 1,000 calls on every steady bake street frame, including unmatched ones. Only overview and east are aerial. Triangles and dense charged medians are descriptive. Return the plan, both plan hashes, pins, raw hashes, report, PNGs, sanitized isolation and renderer summary, review and residuals. Keep raw files, paths, process lists and private logs on the Windows PC.
