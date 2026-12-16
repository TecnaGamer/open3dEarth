# R2-4pre-defterm-review: stage-A "charged per L2 tile" and the deferred outside-VAO term

TASK R2-4pre-defterm-review. Role: REVIEWER (read-only). Date 2026-12-16. Repo HEAD 399d84d. No GPU, browser or network
work. Inputs: handoffs/R2-4pre-win-A-1.md, research/places/r2/results_r24pre_win/ (RUN_A.md, STEP02.md,
indicative_runs_A.txt, indicative_paired_A.json.txt, attempt_*), research/places/r2/tools/analyse_r24pre.mjs,
make_probe_site.py, R2-4pre_NOTES.md, R2-4_DESIGN.md 3.3/4.1/4.4/10, reviews/R2-4pre-review.md,
compiler/web/static/reader.js (sha f9124e06..., the patch base), research/places/r2/results_r2_3i_win/tools/r23i_drive.mjs,
research/places/r0/tools/r0_serve.py, compiler/web/serve.py. Raw run JSON stays on the Windows PC and was not
available. Every number from it is a reduced value in indicative_runs_A.txt.

## Verdict: PARTLY REAL. The size of the P1a saving is mostly an artifact. CHANGES-REQUIRED to the metric before the repeat.

- **P1a vs P0, -4.8 ms: direction plausible, size not supported.** About 4.1 ms of the 4.8 ms comes from the deferred
  term (P0 4.84-6.26, P1a 0.75-1.08). That term does not measure first-use cost (finding 1). The part outside the
  deferred term is measured. Paired raw (build + warm) deltas are -0.66, -1.30 and -0.50 ms, and show cost is about 0
  in both arms. With a plausible real VAO cost added (ESTIMATE, below), the P1a saving is about 0.8-2.0 ms and the
  P1a line about 3.2-3.5 ms. That puts the decision near the tree's D band (3.0-3.6 ms, saving >= 1.0 ms), so it is
  undecided, not a clear GO.
- **P4: the show cost is real. Its absolute line is inflated, but the +2..3 ms delta survives.** P4's show cost
  (3.0-4.2 ms) is wall time of renderer.render on its own first-show frame, minus the median of the same run's next
  five frames. It does not rest on the deferred term, and P4 is correctly placed (it is not a group arm). P4 fails
  branch B on the show gate (3x over the 1 ms gate) under any definition of the deferred term. The P4 line of
  12.5-13.8 ms carries the same deferred artifact plus show/deferred double counting (finding 3). Corrected ESTIMATE:
  about 6-8 ms, still about +2..3 ms over a corrected P0 of about 4-5.3 ms.
- **The misplaced P1a geometry is NOT what lowers P1a's deferred term** (finding 2). It is a second-order concern for
  CPU-side metrics. It does matter for stage B GPU and steady-frame numbers.

## 1. The deferred term is extensive in the number of VAO frames, not in VAO cost (DEDUCED from code and reduced rows)

Definition (analyse_r24pre.mjs:143-146):
`deferred = Σ over run frames with nVao>0 of max(0, outside_f - median(outside over run frames with nVao=0)) / L2 run shows`.
`outside_f` is row[4] of the frame's outside row: the sum of all wrapped GL call times outside units (reader.js
671-672). That is mostly main and shadow drawElements, plus the wrapped createVertexArray and vertexAttribPointer.
Four defects:

1. **No conditioning on draw count.** Outside time scales with the number of draws in the frame, and that number
   changes over the run: STEP02 outside rows show 31 draws at f31-35, 45 at f39 and 450 at f723. A single median for
   the whole run, taken over non-VAO frames, is not a counterfactual for a given VAO frame. VAO frames happen while
   new geometry streams in, so they are likely biased toward frames with more draws (HYPOTHESIS, testable from
   rows[12]).
2. **The positive-part truncation biases the term upward even with zero effect.** E[max(0, X - median)] > 0 for any
   noisy X. Timer resolution here is 0.1 ms (STEP02), and P0's baseline is 0.20 ms, so 2 ticks. A Poisson tick model
   with mean about 2 gives about 0.05-0.09 ms per frame. Over about 600 VAO frames that is about 1.7-2.7 ms per L2
   tile of pure measurement noise, out of P0's 4.8-6.3 ms (ESTIMATE, model-based).
3. **The count of VAO frames is set by the arm's object structure.** Warm renders with frustumCulled=false and
   shadowMap.needsUpdate=false (reader.js 630-637), so main-program VAOs are made inside warm units. The outside VAOs
   are the (geometry, depth program) VAOs, made at a mesh's first shadow draw. Shadows refresh on every fly frame,
   because FX[4] is off under fix=1,2,10,14 and the fly sets shadowDirty every frame (reader.js 1014, 1051). P0 has
   one geometry per draw, which gives 1,049 such VAOs spread over about 600 of 1,866 frames. P1a has one geometry
   per 24-group slice, which gives 141. A per-VAO-frame noise floor times 4-7x fewer VAO frames reproduces the P1a
   "saving" without any first-use cost.
4. **The implied unit costs do not agree across arms.** Term x 19 shows / outside VAOs gives about 95 us per VAO in
   P0 (5.3 x 19 / 1,049), about 124 us in P1a (0.92 x 19 / 141) and about 50 us in P4 (6.8 x 19 / 2,583) (DEDUCED
   arithmetic on reduced rows). A real per-VAO cost would be roughly constant across arms. It is also 6-15x the
   design 3.3 ESTIMATE of 6-9 us. P4's 1,534 extra main-program VAOs are bunched on show frames, and they add only
   about 1-1.4 ms per tile. That fits a constant cost per VAO frame better than a cost per VAO.

Part of the term may be real. In P0, rep 3 has a show p50 of -1.00, so the frames after a show cost more than the
show frame itself. That is consistent with first shadow-pass draws and depth VAOs of a new tile landing in the
following frames (HYPOTHESIS). The real JS-side VAO cost is directly recorded but unused:
`prof.methods.createVertexArray.ms` and `.vertexAttribPointer.ms` (run totals, reader.js 666).

## 2. Concern (1), misplaced geometry: it does not reduce P1a's draws (DEDUCED)

- Every P1a group keeps its own index range (`addGroup(idxStart, idxCount)`). Chunk draws are contiguous (glue check
  in reviews/R2-4pre-review.md section 1), so r147 issues one drawElements per group with the same index counts as
  P0. The draw and triangle submissions are the same for any mesh that is drawn.
- Culling uses the union box in the correct place (make_probe_site.py 67-73; DESIGN 4.1). The union is coarser than
  per-draw spheres, so P1a draws at least as many groups as P0, never fewer. The doubled non-VAO baseline (P1a 0.40
  ms vs P0 0.20 ms, LOCAL-MEASURED in indicative_runs_A.txt) agrees with more or costlier draws per frame in P1a.
- Misplacement changes only rasterised pixels: GPU fill and the content of the shadow map. JS-side wrapped times
  would see that only through command-buffer back-pressure, which is unlikely at this load (HYPOTHESIS).
- **Not verified:** per-frame calls or triangles were not inspected. The raw frame rows hold nDraw (col 12) and
  drawMs (col 13) but no triangle count. The check is listed below.
- New issue: P1a's steady outside GL time is +0.2 ms on **every** frame, about 370 ms per 1,866-frame run. The charged
  line only covers first-use cost for each tile, so this per-frame cost appears nowhere in it. DESIGN 4.1 already
  says steady frame times from chunk arms are invalid. So this has to be measured with correct placement before A2
  is judged.

## 3. Concerns (2) and (3): pairing and baselines

- **Same-window ABAB pairing is valid** for drift (adjacent runs, rotation, one reversed order). The fault is in what
  is being differenced. A term that grows with the number of VAO frames turns a paired difference into the
  difference in VAO-frame counts times the noise floor.
- **The show baseline (median render of the next five frames) is sound,** because it is within the same run and the
  same arm, and never compares P0 content with P1a content. Two known weaknesses:
  - (a) Work deferred to the following frames depresses it. P0's show is negative, and `max(0, show)` clips it to 0.
    The deferred term then picks it up only through the faulty estimator.
  - (b) Simultaneous shows are already bounded from 0 to full.
- **Double count (P4, and P0 to a lesser degree).** renderer.render wall time on a show frame contains that frame's
  wrapped draws. In P4 the show frames are also VAO frames, so their outside excess goes into both `show` and
  `deferred`. Section 1.6 of the NOTES admits this overlap "by design". That is not acceptable for the line that
  decides the outcome.
- **P4 (concern 3).** The +2..3 ms delta is mostly show cost, so it is real. The 3.0-4.2 ms show cost is real
  main-thread wall time; with following-frame contamination it can only be underestimated. Its location is still
  unidentified: P4's deferred excess over P0 is only about 1-1.4 ms per tile, so most of the show cost sits outside
  the wrapped GL calls, in three.js binding setup, unwrapped bindBuffer and enableVertexAttribArray, or a driver sync
  (HYPOTHESIS). P4's absolute line is inflated by about 5-7 ms of the deferred artifact.

## 4. Required corrections (exact) and what to run next

**Step 0: no new run, no GPU.** Re-reduce the 14 valid void2 runs from the raw JSON on the Windows PC, or from a
scratch copy as was done for STEP02. For each run, report:

- (a) Median nDraw (row[12]) and drawMs (row[13]) per run frame, for VAO and non-VAO frames separately, for P0, P1a
  and P4. This settles concern 1.
- (b) The number of VAO frames.
- (c) A placebo: apply the current deferred formula to 1,000 random sets of non-VAO frames, each the size of the
  VAO-frame set. Report the mean and the 95th percentile.
- (d) An OLS per run on non-show run frames: `y = row[4] - row[9] - row[15] - row[16]` (outside time minus buffer,
  texture and mip ms) regressed on `[1, nDraw=row[12], nVao=row[10]]`. Report the coefficient ĉ with a 95% CI from a
  block bootstrap with 20-frame blocks.
- (e) The direct JS VAO cost per call: `(methods.createVertexArray.ms + methods.vertexAttribPointer.ms) / createVertexArray.calls`.

Rule: if the placebo is at least 50% of the term, or `ĉ x outsideVao / shows` is less than half of the term, the
indicative P1a and P4 lines are declared artifacts in RUN_A.md.

**Metric correction** (analyse_r24pre.mjs reduceRun and decide). Re-review before use.

- Replace line 146 with `deferred = max(0, ĉ) x outsideVao / events.length`, with ĉ from (d), and exclude show frames
  and their next five frames from the regression set.
- Carry `deferred_low = max(0, ĉ_lo) x ...` into `low` and `deferred_high = ĉ_hi x ...` into `high`. Today both
  bounds carry the same deferred value, so the HOLD bounds hide this uncertainty.
- Keep the placebo as an assert: the CI of a placebo ĉ, with nVao permuted across frames, must contain 0, or the run
  is invalid.
- Drop the `max(0, ·)` truncation of individual frames.
- Charge show frames only through `show`, which removes the double count.
- Add a separate reported line, **steady Δ**: the per-frame median outside time and render time of the arm minus
  P0's, on matched run frames. It is not part of the per-tile line, but it gates A2 alongside it.

**Probe and plan corrections before the stage-A repeat** (new reader hash, re-pin, re-review):

- (1) Correct P1a placement. In the GROUPS block, before `new THREE.Mesh`, requantise each slice's vertices into one
  frame:
  - `L[k] = min over a in ds of (a.lo[k] + a.qmin[k]*a.step)`
  - `S = max(max over a of a.step, max over k of (max over a of (a.lo[k] + a.qmax[k]*a.step) - L[k]) / 65535)`
  - For each a and each vertex v in a's range, from a.vtxBase to the next draw's vtxBase or c.nv:
    `q'[k] = clamp(round((a.lo[k] + q[k]*a.step - L[k]) / S), 0, 65535)` (keep w).
  - Then `x.position = og + L`, `x.scale = S`, `box = ((decoded bounds) - L) / S`.
  - Slices own disjoint vertex ranges (vtxBase is contiguous), so the in-place rewrite of the probe-only blob is safe
    before the first upload.
  - Time the requantisation with its own clock pair, record it as `p.requant[i]` and subtract it from the build row,
    so that build stays comparable. Expected error is at most S/2: <= 3.0 mm at L1, <= 1.2 mm at L2, inside the D2
    budgets.
- (2) Append `renderer.info.render.calls, renderer.info.render.triangles` to each `p.main` row in probeShow. r147
  resets info per render() and counts the shadow pass inside it. Assert in the reducer that P1a's calls per frame
  are >= P0's and that its triangles per frame are within ±1% of P0's on matched frames; report both.
- (3) GPU/CPU split. Run one extra untimed diagnostic pair (P0 and P1a, street 30) outside the timed plan, under a
  CDP `Tracing.start` with gpu, gpu.service, viz, v8 and devtools.timeline categories. Use it to see GPU-process
  time on VAO frames and show frames, and to trace the 6-10 ms non-compile units from STEP02. The exact category
  names on Chrome 159 are a HYPOTHESIS.

## 5. Concern (5): local server failures, 2 of 17 starts

DEDUCED from code; the root cause is a HYPOTHESIS until the diagnostics below run.

- r0_serve.py uses `http.server.ThreadingHTTPServer`, which keeps socketserver's `request_queue_size = 5`. That means
  `listen(5)`, with a 0.5 s `serve_forever` poll interval and the inherited `protocol_version = "HTTP/1.0"`, so there
  is one TCP connect per request with no keep-alive.
- When the accept queue is full, Windows refuses the SYN with a RST. Linux drops the SYN and retries silently. A
  refused connection never reaches Python, which fits the clean serve.log (an exception in a handler would print a
  traceback).
- On the page side, the refusal shows up as fetch "Failed to fetch" (void1, 18 s into a cold run). If it hits one of
  the 4 module workers (core_worker.mjs, its imports or its tables fetch), the reader runs `onerror`, which leads to
  `coreFallback('worker-init')` (reader.js 399-425). That matches 3 of 4 workers listed in void2.
- The driver sets BelowNormal on node before it spawns the server, so the server's accept thread competes with
  Chrome at the same low class (r23i_drive.mjs 9-13).

**Fix for the scratch driver.** Change only the Windows copies. Do not edit repo r0_serve.py without assignment.

- (1) In a scratch copy of r0_serve.py, replace the last line of main with:
  ```python
  class Server(http.server.ThreadingHTTPServer):
      request_queue_size = 511   # was 5 (socketserver default); Windows answers a full queue with RST
      daemon_threads = True
  Server(("127.0.0.1", a.port), h).serve_forever(poll_interval=0.05)
  ```
  Optionally add `Handler.protocol_version = "HTTP/1.1"`, which gives keep-alive and about 6 sockets in total. Every
  response path sends a Content-Length: serve.py 200/206/416, send_error, and the 204 has no body. This changes the
  fetch conditions, so record it, and apply it to every arm of the stage.
- (2) In r23i_drive.mjs, before spawning Chrome, poll `fetch('http://127.0.0.1:'+portS+'/suite.html')` until `ok`
  (50 x 100 ms), and STOP otherwise. After the spawn, call
  `os.setPriority(srv.pid, os.constants.priority.PRIORITY_NORMAL)`.
- (3) Fail fast. After each run id completes, node reads `<out>/<id>.json` and requires all of these: `core.on`,
  `!core.fallbacks.length`, `core.workers.length===4` with every worker on, and `!error`. If any fails, it writes
  the STOP file, so a fallback no longer burns the window unnoticed.
- (4) Confirm the cause in one untimed diagnostic plan of about 10 cold prime starts. Log `netstat -s -p tcp`
  before and after each plan (deltas of "Failed Connection Attempts" and "Reset Connections"). Add
  `--log-net-log=<ROOT>\netlog.json --net-log-capture-mode=Default` to chrome.exe for that plan only.
  ERR_CONNECTION_REFUSED confirms the backlog. ERR_EMPTY_RESPONSE or ERR_CONNECTION_RESET points to the handler.

## Residuals

- The ESTIMATEs above, the corrected P1a saving of about 0.8-2.0 ms, the P1a line of about 3.2-3.5 ms and the P4
  line of about 6-8 ms, come from reduced p50s and a modelled JS VAO cost of 5-15 us. They are not measured.
- They must be replaced by step 0's output.
- Sums of p50s are not p50s of sums.
