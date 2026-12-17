# R2-4e0-B-review: tooling for the R2-4e0 GPU window (Step B pixels, Step C over-draw)

- TASK: R2-4e0-B-review. Role: reviewer, read-only (this file is the only write). Model: Fable 5.2.
- Date: 2026-12-16, about 9:15 PM EST. Light CPU only (one core, nice 19). No browser, no GPU, no remote machine.
- Reviewed: `research/places/r2/tools/make_r24e0.py`, `analyse_r24e0.mjs`, `r24e0_fixture.js`, `r24e0_smoke.mjs`,
  `R2-4e0_RUN.md`, `r24e0-site.sha256`, `r24e0-tools.sha256`, `compiler/tests/test_r24e0_reduce.py`,
  `research/places/r2/results_r24e0/plan_r24e0.json`, `handoffs/R2-4e0-B-1.md`, `-2.md`, the Tooling section of
  `research/places/r2/R2-4e0_NOTES.md`; against `R2-56_PLAN.md` sections 3.3, 3.4, 3.6 and both R2-4d reviews.
- Reviewed manifest: `r24e0-tools.sha256` SHA256 `46690899753a88af89ad64fb33b49348243e92dfb200368e4a355278ec653fe0`
  (19 of 19 entries verify, LOCAL-MEASURED). Any fix below changes this value and the pinned files.

## Verdict: CHANGES-REQUIRED

Three things must change before a reservation is spent (findings 1, 2, 3). They are small. The rest of the tooling
is sound: the reducer fails closed, the plan matches the planned arms and counts, pins are checked before and after,
and the operator document has abort criteria, a hard stop and no identifying data.

## What I ran (all LOCAL-MEASURED, one core)

- `sha256sum -c r24e0-tools.sha256`: 19 of 19 OK. Staged operator pair matches the two hashes in the run document.
- `node --check` on the generated `pixel.js` and `observed.js` in the staged bundle: both parse.
- The six functions of `test_r24e0_reduce.py`, called directly (pytest is not installed for the interpreters I
  could use): 6 of 6 pass. I did not reproduce the "25 passed" figure of the handoff.
- `r24e0_smoke.mjs` on the D raw files: passes in 2.9 s. It prints steady street maximum calls of 1,066 classic and
  1,261 bake in all three reps.
- A scratch copy of the smoke that prints the street rows (scratch only, nothing in the repo): dense matched frames
  1,015 / 1,015 / 1,020; paired render delta p50 0.0 ms in all reps; p95 1.3 / 1.0 / 1.0 ms. Membership in this
  replay is synthetic (cumulative "seen", not "visible"), so this is not a T1 verdict.
- A scratch probe of `pixels()`: a 16 x 16 block of delta 16 alone fails rule 2; the same block inside a field of
  delta-1 pixels passes (`patches 0`, one component of 4,096 px).

## Findings

1. **HIGH. The 64-px patch rule can be diluted to nothing.** `analyse_r24e0.mjs:78-97`.
   The tool takes 8-connected components of every changed pixel (delta >= 1) and tests the mean of the whole
   component. The plan says "no connected patch of >= 64 px with mean delta > 4" (`R2-56_PLAN.md:270`). A real
   patch of delta 5 to 16 that sits inside 1-step texture noise is averaged with that noise and passes
   (LOCAL-MEASURED on the probe above). At full size and street distance the 1-step noise on textured walls and
   paving is likely to join into very large components (HYPOTHESIS; the D marking view already had 15,545 delta-1
   pixels of 116,522). Rule 2a does not cover this range, because it only looks at deltas >= 17.
   Required: keep the current test and add a second one that cannot be diluted, fixed before any image exists:
   8-connected components of pixels with delta > 4; any such component of >= 64 px fails (its mean is above 4 by
   construction, so this follows from the plan's words). Add the dilution case to `test_pixels` as a fail-first
   test. Report both component counts.

2. **HIGH. T2 is already known to fail, for both arms, and the documents do not say so.**
   `R2-4e0_RUN.md:99`, `R2-4e0_NOTES.md:98-101`, `analyse_r24e0.mjs:113,141-142`.
   - What the reducer measures: the maximum draw calls over every steady street frame of the bake arm (not masked,
     not a VAO frame, matched or not) in each of the three street runs, plus every frame of the five static
     street-level views (F1 to F4, marking). Overview and east are exempt. That is the plan's T2, not weakened.
   - LOCAL-MEASURED on the D raw files (same content as the E site): bake steady maximum 1,261 calls, classic
     steady maximum 1,066 calls, in all three reps. Bake p95 is 1,206.
   - DEDUCED: the window will return Cnumeric false through T2 whatever else happens, and the classic reader that
     is the default today also exceeds the limit. So T2 as written does not isolate bake over-draw.
   - The run document states T2 as a plain rule under a DEDUCED label. The plan (`R2-56_PLAN.md:285-287`) is honest:
     1,000 is an ESTIMATE for a draw-call-bound integrated GPU and a HYPOTHESIS until such a device is measured.
     The notes report "1,261" but not the consequence and not the classic 1,066.
   Required: (a) the run document and the Tooling notes say that T2 is an ESTIMATE with no device behind it, that
   the D data predicts FAIL (bake 1,261, classic 1,066), and that the result of the window on T2 is therefore
   known in advance; (b) the coordinator records, before the window and with the owner where it is an owner
   matter, one of: run anyway and accept "flip HOLD on T2"; or amend T2 in the plan first, with the reason and the
   date, before any E data exists. The reducer must not be loosened on its own. I make no recommendation on the
   number; a limit relative to the same-rep classic count is one candidate (SPECULATION).

3. **MEDIUM. The visual-read step is not executable as written.** `analyse_r24e0.mjs:165-171`,
   `R2-4e0_RUN.md:97`.
   - Each PNG is 2,541 x 1,024 (classic band stacked over bake band). An image reader that scales long images
     down would not see it at native scale (HYPOTHESIS; the limit of the reader used is not stated anywhere).
   - The three names (window reveal, arch or cornice, wall/ground joint) are fixed horizontal bands, not located
     features. The notes say so honestly, but the plan asks for three crops of features per view.
   - No crop is aimed at where the numbers differ (largest delta, first failing patch, off-edge pixels).
   - Classic and bake sit 512 px apart, which makes a sub-pixel shift hard to judge by eye.
   - No output path or format for the read is named; `review: 'PENDING'` in the report has no way to be filled.
   Required: emit tiles no wider than about 1,024 px (or state and check the reader's limit); add per view a
   small set of crops centred on the highest-delta locations, with classic and bake side by side; name the file
   the read is written to (for example `results_r24e0/visual-E.md`, one row per view and feature, "no visible
   difference" or a named difference) and who writes it. The band crops can stay as the frame-coverage set.

4. **MEDIUM. The hard stop is longer than the planned window.** `R2-4e0_RUN.md:5`, `make_r24e0.py:119`.
   The estimate is 25 minutes (3 + 6 + 8 + 3 + 5, consistent with `R2-56_PLAN.md:312-320`), but the hard stop and
   the driver watchdog are 40 minutes, and the watchdog counts from driver launch, after about 3 minutes of
   checks. The plan names 25 minutes for Windows and 35 for the main PC. The sum of per-entry timeouts is 48
   minutes (32 x 60 s + 8 x 120 s), so only the watchdog bounds the run.
   ESTIMATE from D wall times (street run 34 s, small pixel capture 4 to 7 s): the 40 entries need about 10 to 12
   minutes.
   Required: either the reservation is stated as 45 minutes including cleanup, or the watchdog and hard stop are
   set to the reserved length (25 minutes fits the estimate with margin). One number, the same in the run
   document, the driver edit and the reservation.

5. **MEDIUM. The injected fixture has never run in a browser.** `r24e0_fixture.js`, `make_r24e0.py:77-104`,
   `R2-4e0_RUN.md:9` ("do not ... start a browser during preparation").
   I confirmed the generated pages parse and that `L`, `placeShadow`, `draw`, `S.pickAt`, `gl`, `views`, `shots`,
   `checks` exist at the injection point (DEDUCED from the staged `pixel.js`). A runtime fault (read-back of
   10.7 MB, a 14 MB post to the sink, the 300-frame loop, pick equality between arms, the exact camera-matrix
   check at 1e-9) would only show in the first minute of the reserved window and void it.
   Required: one dry run of a B entry and the static entry on any real browser before the reservation, outside
   the GPU-sharing window rules as the coordinator sees fit, with the result discarded; or record the acceptance
   of that risk. I could not do this under my constraints.

6. **LOW. Manifest hash is checked "independently" with no value and no command.** `R2-4e0_RUN.md:20`.
   The run document is itself in the manifest, so it cannot carry the manifest hash. Required: record the
   manifest hash in the notes or in the coordinator's hand-off and name that place in the run document.
   Also unpinned: the browser, Node and Python binaries (versions are recorded privately; acceptable residual).

7. **LOW. Street order is always classic then bake.** `make_r24e0.py:69-71`. This is the ABAB of the plan, so it
   is not a deviation. Order and drift effects inside a pair are not balanced; the static batch has one rep with
   all classic frames before all bake frames (`make_r24e0.py:72-73`). Residual to state in the report. No change
   required for this window.

8. **LOW. Expected sizes are implied by the frozen plan, not asserted.** `analyse_r24e0.mjs:283-289`.
   `B.every`, `[...street, ...fixed].every` would pass on empty arrays. They cannot be empty while the plan hash,
   the exact inventory and the echoed entries hold (DEDUCED), so this is not a vacuous pass today. Required:
   assert `B.length === 8`, `street.length === 3`, `fixed.length === 7`, and that the classic control of a street
   pair has the same rep as its bake run, so a later plan edit cannot open the hole.

9. **LOW. The cross-rep "stable" requirement is an added gate that the run document does not name.**
   `analyse_r24e0.mjs:271-274,286`, `R2-4e0_RUN.md:95-97`. It is stricter than the plan, which is allowed.
   Required: one sentence in the run document that a classic or bake image that differs between rep 1 and rep 2
   fails Bnumeric.

10. **LOW. No lower bound on dense matched frames.** `analyse_r24e0.mjs:119-145`. Coverage of all eight dense
    tiles is asserted, the count of paired frames is not. D gives about 1,015 (LOCAL-MEASURED, synthetic
    membership). Required: report `n` beside each T1 verdict (already in `denseTiming.n`) and state it in the
    result; a floor is optional.

11. **INFO. T1 on the street is likely to be close to its p95 limit.** HYPOTHESIS from the D replay above (p95
    1.3 / 1.0 / 1.0 ms with a timer step of 0.1 ms, synthetic membership). Not a tooling defect. The coordinator
    should expect a possible T1 fail and should not read it as noise afterwards.

12. **INFO. Rule 2 is tight on existing data.** LOCAL-MEASURED: the D marking view (574 x 203) has 4 pixels of
    delta >= 17 farther than 2 px from a classic edge, so that view would fail rule 2 at the old size. It is not
    one of the gated F views. No change; it shows the rule is not lenient.

## Answers to the nine review questions

1. Pass rules. Thresholds match the plan: 0 px for repeat and for perDraw against bake (`:98`), delta >= 17
   (`:44,76`), 2 px Euclidean from a classic Sobel edge (`:45-61`; magnitude 68 equals a 17-step axis edge, fixed
   in the tool before any image, as the plan allows), 64 px and mean > 4 (`:93`). Share, maximum and histogram
   are reported only. Not weakened, except the patch rule's dilution (finding 1).
2. Plan. 32 B captures (2 reps x 4 views x classic, perDraw, bake, repeat), 6 street runs ABABAB at 30 m/s,
   2 static batches of 7 views x 300 frames; 40 entries; hash `ea9a2a2f...` matches tool, run document and
   manifest. 25 minutes is consistent with section 3.6. The hard stop is not (finding 4).
3. Vacuous pass. Wrong plan hash, a BOM-altered or edited plan, a missing or extra raw file, a missing arm, a
   retry, a hidden page, an entry mismatch, a wrong buffer length, empty or unequal timing arrays, non-finite
   render times, a software or unknown renderer all throw (DEDUCED from the code; hash, length and empty-array
   cases LOCAL-MEASURED in the tests). NaN in a comparison gives false, which fails. The BOM is stripped only
   after the hash is taken on raw bytes. `flip` is always HOLD. Residuals: findings 8 and 10.
4. Operator document. Abort criteria, STOP file, Ctrl+C, 40-minute hard stop and watchdog, attached foreground
   session, fresh folder guard, profile removal checked, PID ownership check before manual cleanup, "never stop
   another process", the other tenant's folder left untouched. Identifier scan of the run document, tools,
   handoffs and the pinned poll script: no IP address, host name, user name, home path, password or street
   address (LOCAL-MEASURED by pattern search plus reading). The run document names one drive folder of the other
   tenant, which identifies no person or machine.
5. Pins. Tools manifest 19 files, site manifest 273 files plus the plan with an exact inventory and no links,
   driver and server by hash in the run document, all checked before and after the run. Gap: finding 6.
6. Cameras. I did not open the denylist. DEDUCED from `compiler/web/zone.py` (start views keep 135 m from the
   zone, eye and target) and the site index: F1 to F4 eyes and targets are within 10.6 m of start views Street 7
   and Street 2, so at least about 124 m clear. Overview and east are the index's own start views. Marking is 50
   to 55 m from Street 6, so outside the zone by at least about 80 m, but it does not meet the 135 m bookmark
   clearance by this deduction alone; it produces timing rows only, no image. "Off the home street" cannot be
   confirmed by me without the denylist; it rests on the same clearance. No tool in this bundle runs the zone
   check itself (residual: the coordinator can run the existing zone point check on the seven poses).
7. Crops and visual read: finding 3.
8. T2: finding 2.
9. Fixture and smoke. Beyond schema they prove: the delta count reproduces the D review's independent numbers
   (1,230 / 4,262 / 16,150) with exact controls; the camera matrices agree between two different derivations; the
   charged-cost path reproduces D2; the street pairing runs on real D rows. They do not prove: the injected
   browser code (finding 5), real per-frame visibility, real static samples, the full-size images (the synthetic
   ones are solid black), or any feature placement. The smoke says this itself.

## Limits of this review

- No browser, GPU or Windows session. I did not regenerate the bundle with `make_r24e0.py`; I compared the staged
  bundle's operator hashes and read the generated pages.
- I did not read the denylist or any credential file. The zone conclusion is a deduction from clearances.
- My street numbers come from the same D raw files the implementer used; agreement is arithmetic, not a second
  measurement.
- The F2 Step A residual (1.3493 px against 1.1000 px) is carried unchanged; the reducer hard-codes the HOLD
  (`analyse_r24e0.mjs:288`). The proposed per-vertex-depth gate is not reviewed here.
