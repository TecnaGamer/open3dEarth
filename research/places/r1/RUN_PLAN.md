# R1-stream: GPU run plan for the coordinator (headless Chromium, about 45 min; NOT run by the implementer)

- Purpose: measure REVIEW 8.4 with the R1 reader on the real GPU, against a true R0 control in the same session, and
  decide four defaults: ring (ON now, provisional), streaming budget `sms`/`smsnow` with the texture gate (OFF now),
  fade (OFF now). Method = R0's (HITCH_NOTES 2.1) with new plans. Every number this produces is LOCAL-MEASURED; nothing
  in this file is yet.
- Revised after reviews/R1-stream-review.md (P2-4): busy checks before Chromium starts, 5-minute all-clear, Earth-main
  messages, revert rows, R0 control.
- Keep R1 tables apart from HITCH_NOTES: there "base" meant no fix and shot tag "all" meant fix=all; here "base" = the
  new defaults (#1, #2, ring) and shot tag "all" = defaults + fade=250. `viewCompleteMs` no longer waits for prefetch.

## 0. Before the window (CPU only, about 4 min)
```sh
cd /home/tecnagamer/Documents/open3dearth
D=/home/tecnagamer/open3dearth-data
TMPDIR=/tmp nice -n 19 $D/envs/py/bin/python -m pytest -p no:cacheprovider -q compiler/tests/test_reader1_stream.py compiler/tests/test_reader0_fly.py compiler/tests/test_instr5.py compiler/tests/test_web5.py
# R1 test site = INSTR-5 tiles + THIS checkout's reader.js/fly.js (symlinks). make_site.sh refuses an existing directory.
sh research/places/r0/tools/make_site.sh $D/r1/site
# R0 control site = the same tiles + reader.js and fly.js exactly as committed in 0031753 (tile_worker.mjs is unchanged)
sh research/places/r0/tools/make_site.sh $D/r1/site_r0
rm $D/r1/site_r0/reader.js $D/r1/site_r0/fly.js              # the two symlinks just made, nothing else
git show 0031753:compiler/web/static/reader.js > $D/r1/site_r0/reader.js
git show 0031753:compiler/web/static/fly.js    > $D/r1/site_r0/fly.js
python3 -I -B research/places/r1/tools/gen_plans_r1.py       # writes r1_*.json into $D/r0/plans (both sites link to it)
mkdir -p $D/r1/results $D/r1/results_r0
nice -n 19 python3 -I -B research/places/r0/tools/r0_serve.py --dir $D/r1/site    --out $D/r1/results    --port 8962 > $D/r1/serve.log 2>&1 &
echo $! > $D/r1/serve.pid
nice -n 19 python3 -I -B research/places/r0/tools/r0_serve.py --dir $D/r1/site_r0 --out $D/r1/results_r0 --port 8963 > $D/r1/serve_r0.log 2>&1 &
echo $! > $D/r1/serve_r0.pid
```

## 1. GPU sharing protocol (memory note "GPU sharing protocol"; every item is part of the run)
1. The window is granted by Earth main through the coordinator. Without a grant: do not start.
2. Start: write one line to `~/bnge-tests/open3d-handoff/gpu-job.txt`
   ("R1-stream reader fly runs, headless Chromium, 45 min, < 2 GB VRAM, started <time>") and send Earth main one line
   (job, duration, VRAM).
3. `free` below runs BOTH busy checks (`<data>/tools/gpu_busy.sh` and R0's `$D/r0/busy.sh`; exit 0 = busy). It is called
   before EVERY drive line, so Chromium is never started on a busy card. While a drive runs, `r0_suite_drive.mjs`
   itself runs `$D/r0/busy.sh` every 20 s and stops Chromium within seconds; a step is at most 11 min, and `free` is run
   again between steps, so `gpu_busy.sh` is evaluated at least every 11 min. For the protocol's "every few minutes",
   also run `sh $D/tools/gpu_busy.sh; echo $?` by hand about every 5 min during steps 2-4 and kill the drive
   (`kill $(cat $D/r1/chrome.pid)`) if it prints 0.
4. On ANY busy signal or a message from Earth main asking for the card: stop within 30 s (the drive does; otherwise
   kill the Chromium pid above), and do NOT resume until both checks have been clear for 5 minutes without a break
   (`free` again, wait 5 min, `free` again). Plans are restartable: rerun only plans without `<plan>__done.json`.
5. First job is the short one (step 1, 2 min). Report its result to the coordinator before the long steps.
6. End (finished or stopped): delete `~/bnge-tests/open3d-handoff/gpu-job.txt`, kill the two servers by their pid files
   (own processes only), send Earth main one line ("R1-stream finished/stopped, GPU free").
7. nice 19 on node and Chromium (in the commands); no data leaves the machine (127.0.0.1 only); VRAM far below 8 GB
   (DEDUCED from R0: 77 MB of tile data; not monitored).

## 2. In the window
```sh
free(){ sh $D/tools/gpu_busy.sh && { echo "BUSY (gpu_busy.sh): stop, 5 min all-clear needed"; return 1; }; sh $D/r0/busy.sh && { echo "BUSY (busy.sh)"; return 1; }; return 0; }
DRIVE="nice -n 19 node research/places/r0/tools/r0_suite_drive.mjs http://127.0.0.1:8962 $D/r0/busy.sh $D/r1/chrome.pid"
DRIVE0="nice -n 19 node research/places/r0/tools/r0_suite_drive.mjs http://127.0.0.1:8963 $D/r0/busy.sh $D/r1/chrome.pid"
A="node research/places/r1/tools/analyse_r1.mjs $D/r1/results"
free && $DRIVE  r1_smoke r1_failfirst >> $D/r1/drive.log 2>&1 ; $A rsmoke ; $A rff     # step 1,  2 min: report, then go on
free && $DRIVE0 r1_r0ctl              >> $D/r1/drive.log 2>&1 ; node research/places/r1/tools/analyse_r1.mjs $D/r1/results_r0 rctl   # step 2, 5 min
free && $DRIVE  r1_head               >> $D/r1/drive.log 2>&1 ; $A rhead               # step 3, 12 min
free && $DRIVE  r1_fade               >> $D/r1/drive.log 2>&1 ; $A rfade               # step 4, 11 min
free && $DRIVE  r1_ablate             >> $D/r1/drive.log 2>&1 ; $A rabl                # step 5,  9 min
free && $DRIVE  r1_shots r1_budget    >> $D/r1/drive.log 2>&1 ; $A rbud                # step 6,  5 min
$D/envs/py/bin/python -I -B research/places/r0/tools/shots_diff.py $D/r1/results $D/instr5/shots_raw   # CPU, after the window
kill $(cat $D/r1/serve.pid) $(cat $D/r1/serve_r0.pid) ; rm -f ~/bnge-tests/open3d-handoff/gpu-job.txt   # then message Earth main
```
| Step | Plan | Runs | What it answers | Est. |
|---|---|---|---|---|
| 1 | r1_smoke, r1_failfirst | 3 + 2 (6-8 s each) | reader boots with the defaults; `shader miss 0` with fade=250; stall and late tile flagged | 2 min |
| 2 | r1_r0ctl (R0 site, port 8963) | street 30, 82 x (no fix, fix=all) x (oracle, stream) | **control**: the reader of 0031753 in THIS session; must reproduce HITCH_NOTES 2.3 (street 30 fix=all: dt max 16.8, work p99 about 8 ms, about 72 late frames) | 5 min |
| 3 | r1_head | 5 paths x (oracle, stream) with the defaults; street 13.9/30/82 stream with `sms` | ring: late frames against step 2; budget: work p99 and late frames against base | 12 min |
| 4 | r1_fade | street 13.9/30/82, flight 250 x (oracle, stream), fade=250, per-frame pop replay | 8.4 pop line; cost of the fade (oracle dt and work against step 3) | 11 min |
| 5 | r1_ablate | street 30: base, fix12, off, sms, strict, ring3, sms1, r0all; street 82: base, fix12, strict | which mechanism carries which line; knob choice | 9 min |
| 6 | r1_shots, r1_budget | 10 shots; street 30 at budget 40 MB: base, fix12, sms | static look unchanged; eviction and prefetch under pressure | 5 min |
Total about 44 min. If the window is 40 min: drop step 6's r1_budget and run steps 1, 2, 3, 4 first; step 5 is the one
to cut. Variant names: gen_plans_r1.py header. `r0all` (new reader, fix=all, ring=0, sms=0) is close to R0 but not R0
(the warm step no longer overshoots by one mesh and orders by urgency): the control is step 2.

## 3. Reading the output (one line per streaming run from analyse_r1.mjs)
- Step 1: `rsmoke_street30_stream_base` no ERRORS; `rsmoke_street30_stream_fade` `shader miss 0`, `snaps 0`, pop
  `per frame` far below `hard`; `rff_street30_stream_base` late FAIL (61 late frames expected) and a stall flagged.
  `shader miss > 0`: the dither patch did not apply; skip step 4.
- Step 2 calibrates the session: if `rctl_street30_stream_all` is far from HITCH_NOTES 2.3 (work p99 8.0 ms, 72 late
  frames, 0 frames over), the session is not comparable (load, driver, Chromium): say so and compare within the session only.
- Step 3, ring (GATED lines = street 13.9 and 30, variant base): late ok (0 frames) is the claim; compare `late` with
  step 2's `all` runs and with step 5's `fix12`. `ring ... MB` = wire bytes requested ahead of need.
- Step 3, budget (variant sms): `work p99 <= 2 ms` with `late` not worse than base is the claim. `units over budget`
  names the stage that breaks 2 ms (a texture or a large mesh as one unit); `boost` = frames at 4 ms; the result's
  `r1.texWaits` / `texWaitMs` say how long tiles were held back for textures (the real library has 206 texture files,
  3 maps per material), `r1.warmRate` (bytes per ms; units are capped at 1 MB) whether the rate estimate is sane.
- Step 4: pop `per frame` <= 0.5 with fade 250; oracle dt p99/max within 1 ms of step 3's (no cost spike). Afterwards
  look at one fade by eye in a normal browser window (`?fade=250`): shadows fade, no sparkle at rest, no holes.
- Step 6: `shots_diff.py` prints, per view, pixels over 24/255 against INSTR-5b: limit 0.06 % for `default` (new
  defaults) and `all` (fade=250 compiled in, nothing fading); `all` against `default` should be 0 px. Shot bytes
  (`netBytes`) against HITCH_NOTES 2.5: equal expected (camera at rest: no prefetch beyond the padded view).

## 4. Decisions after the run (each default has a keep row and a revert row)
| Default | Result | Action |
|---|---|---|
| ring=2 (ON) | street 13.9 and 30 base: fewer late frames than step 2 `all` and step 5 `fix12`, no new long frame | keep ON |
| ring=2 (ON) | base shows MORE late frames or long frames than `fix12`, or `ring ... MB` is far above the path's 4.5 MB | **revert**: `qn('ring',OLD?0:2)` -> `qn('ring',0)` in reader.js; update `test_defaults_and_escape_hatch` and `test_r0_paths_and_defaults` |
| sms / smsnow / texture gate (OFF) | variant sms: work p99 <= 2 ms on street 13.9 and 30 AND late frames not above base AND no frame over the limit | turn ON: `qn('sms',0)` -> `qn('sms',OLD?0:1.5)`, `qn('smsnow',0)` -> `qn('smsnow',4)`; the gate follows `sms>0`; update the same two tests |
| sms / smsnow / texture gate (OFF) | sms lowers work p99 but adds late frames against base | stay OFF; try `strict`/`sms1` numbers, or the gate alone is the cause (`texWaitMs` large): give the gate its own flag before turning sms ON |
| sms / smsnow / texture gate (OFF) | sms does not lower work p99 against base, or step 2 shows no 2 ms problem with ring + #1 + #2 | stay OFF; record that the budget is not needed on this GPU |
| smsnow=4 | sms passes only with `strict` (boost frames push p99 over 2 ms) | ON with `smsnow` = `sms`; owner question: a late tile vs 4 ms of work |
| fade (OFF) | step 4 and step 6 `all` pass, and it looks right by eye | turn ON: `qn('fade',0)` -> `qn('fade',OLD?0:250)`; update the two tests |
| fade (OFF) | sparkle, holes, shadow pop or a measurable frame cost | stay OFF; candidates: blue-noise texture, one-phase complementary thresholds, alpha-to-coverage |
| any default | static shots differ from INSTR-5b beyond 0.06 % | find the mechanism with `?ring=0`, `?fix=off` shots; do not ship that default |

## 5. Not covered by this plan
144 Hz, Firefox, throttled network (50 Mbit/s, 40 ms RTT), weaker GPU, a larger site than Fells (ring samples, eviction
scan and the 64 MB all-around cap need a city-scale run), BeamNG. Single runs per configuration, as in R0. Cancel
counts include requests cancelled after the worker had answered (the tile still loads), so they overstate saved work.
