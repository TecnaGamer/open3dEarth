# R2-4e0-A offline shift and browser flag prep

**LOCAL-MEASURED — HOLD.** F2 facade bake/source reached 1.3493 px against 1.1000 px.
The peak vertex had optical depth 1.3205 m. Across all L2 draws the largest axis errors were
1.221 mm classic and 1.222 mm bake, with 0 changed normal bytes of 14,337,552 and identical UV arrays.
DEDUCED — the grazing view includes foreground much closer than its target. Scaling by each vertex's
depth passes throughout, but that diagnostic does not replace the fixed camera gate. No pixel acceptance.

## LOCAL-MEASURED — fixed cameras in level metres (east, north, up)

|View and start|Eye|Target|Distance|Bake/source and classic/bake limits (px)|
|---|---|---|---:|---|
|F1 Street 7, square|−14.796738, −80.579884, 4.038208|−18.791244, −80.789469, 4.038208|4|1.1000 / 2.2000|
|F2 Street 7, 10° along same front|−18.304006, −76.819255, 4.038208|same as F1|4|1.1000 / 2.2000|
|F3 Street 2, detailed|180.202666, 219.355277, 7.378893|179.899918, 224.346103, 7.378893|5|0.8800 / 1.7600|
|F4 Street 2, white paint|185.740000, 215.450000, 7.381209|175.726000, 215.054000, 5.736333|10.155916|0.4332 / 0.8665|

LOCAL-MEASURED — Source-only selection before comparing layouts. F1 uses a 6.736 m row front and
1.6 m above interpolated pavement. F3 led the sampled fronts near Street 1–4 and 6–7 with 535
triangles over 6.068 m (first corner within the wall span, 0.6 m of its plane and below base + 5 m).
F4 targets a marking triangle centroid. Exact poses are in the tool and JSON.

## LOCAL-MEASURED — max / p99 / p50 pixels / max mip-zero texels

|View|Class|Classic/source|Bake/source|Classic/bake|Gate|
|---|---|---|---|---|---|
|F1|facade|0.6369 / 0.0522 / 0.0062 / 3.3451|0.7002 / 0.0565 / 0.0075 / 18.1869|0.9475 / 0.0758 / 0.0094 / 21.5320|PASS|
|F1|geometry|0.3332 / 0.0399 / 0.0071 / 2.4790|0.5776 / 0.0410 / 0.0079 / 2.2582|0.6901 / 0.0517 / 0.0094 / 2.3125|PASS|
|F2|facade|1.5813 / 0.0427 / 0.0052 / 3.3451|1.3493 / 0.0465 / 0.0064 / 18.1869|1.8785 / 0.0572 / 0.0079 / 21.5320|FAIL|
|F2|geometry|0.5669 / 0.0387 / 0.0052 / 5.3797|0.5721 / 0.0430 / 0.0068 / 5.5928|0.8614 / 0.0560 / 0.0087 / 10.9289|PASS|
|F3|facade|0.4814 / 0.0630 / 0.0078 / 4.4129|0.4194 / 0.0674 / 0.0089 / 13.5655|0.7090 / 0.0983 / 0.0121 / 14.0612|PASS|
|F3|geometry|0.5521 / 0.0562 / 0.0092 / 3.2417|0.5635 / 0.0590 / 0.0096 / 3.6722|0.7379 / 0.0771 / 0.0125 / 6.1845|PASS|
|F4|facade|0.0900 / 0.0281 / 0.0035 / 1.9221|0.0906 / 0.0296 / 0.0041 / 4.6134|0.1366 / 0.0386 / 0.0052 / 4.2807|PASS|
|F4|geometry|0.5490 / 0.0394 / 0.0039 / 15.5123|0.4010 / 0.0437 / 0.0043 / 14.0492|0.6813 / 0.0572 / 0.0054 / 23.6455|PASS|

DEDUCED — R2-56 §3.2 uses 1.1 × 4/d px and twice that for the cross-layout sum, with d
the eye-to-target distance. Project source-frustum vertices at 2541 × 1055, vertical 45°, without
occlusion or backface filtering. Nearest-rank percentiles include distant, hidden vertices.
For textured triangles touching that set, apply the source tangent-plane UV Jacobian to all corner
displacements using decoded UVs and each WebP's dimensions. Singular faces have no inverse and are
counted separately. GEO2 uses integer mm for exact collinearity. This measures position-induced
tangent shift, without raster sampling, mip selection or visibility.

LOCAL-MEASURED — Run `node tools/r24e0_shift.mjs <r2/r24d> results_r24e0/shift.json` from this
directory. Verified 273 child pins, 25 L2 tiles and 2,189 draws. Exit 1 retains the failure report.
Before the comparison, `--shifted` displaced bake by 10 mm at 4 m and failed both limits
at 3.1837 px. The unshifted control passed. The first pass exposed false nonsingular GEO2 faces
from metre rounding. Exact mm arithmetic corrected the Jacobian without changing screen maxima.

LOCAL-MEASURED — Lint failed before URL edits and on a copy of the classic arm missing bake.
32 focused lint and CPU replay tests passed. Browser arms carry all four flags. The CPU precedence
fixture retains its missing-fix case. No browsers, shipped changes or default inversion.
DEDUCED — lint covers literal reader paths in the test tree. Dynamic assembly also has a runtime
flag check in the injected R2-4c fixture. The GPU and inverted-default gates remain open.

## Coordinator reading (2026-12-16, about 9:00 PM EST)

DEDUCED — Step A verdict stays **HOLD under the gate as written**: F1, F3, F4 pass; F2 fails (bake/source
1.349 px against 1.100 px). Nothing is loosened or re-labelled as a pass.
DEDUCED — the cause is the gate's form, not the geometry: the limit was derived for the target distance
(4 m) but the grazing camera F2 also sees foreground at 1.32 m, where one pixel is about 3 times finer in
millimetres. The physical error is the same everywhere: the largest axis error over all 2,189 L2 draws is
1.221 mm (classic) and 1.222 mm (bake), inside the 2.0 mm budget, with 0 changed normal bytes and identical
UV arrays. So the budget and the frame are intact (no budget or frame bug, which is what the plan's stop
rule is for).
Decision: the per-vertex-depth form of the rule (limit = 2.0 mm x sqrt(3) in pixels at that vertex's depth)
is a candidate replacement gate, proposed here only; it is NOT applied to this result and needs a reviewer's
agreement before it is used. Step B (pixels on a GPU, with the Fable by-eye read) still decides branch C, so
the F2 fixed-gate FAIL is carried into that review as an open residual rather than blocking the window.

## Tooling

DEDUCED — See tools/R2-4e0_RUN.md. The frozen plan binds 32 individual F captures,
six ABABAB streams at 30 m/s and two seven-view batches of 300 frames per pose.
ESTIMATE — 25 minutes including five minutes of margin under §3.6. No GPU result yet.

DEDUCED — The D child manifest identifies the inherited corpus for D2 reduceRun.
childHash separately binds the E child. One frozen plan hash covers all entries.
The fixture converts level coordinates with L, fixes the drawing buffer and projection,
primes the shadow pass and times renderer.render only. The two aerial views use
index poses and marking uses the D rounded midpoint. B compares max absolute RGBA
deltas, a per-channel classic Sobel magnitude of 68 (17-step axis edge), clamped
borders, Euclidean radius two and 8-connected changed pixels as in the C fixture.
The three native-scale bands are feature search regions. Unseen or absent details
remain for manual review. No automatic visual clearance or resolution of F2.

DEDUCED — D2 defines build, group-share warm, positive shared show and deferred
charge. The median of three dense run-first p50s is report-only. T1 uses nearest-rank
paired deltas, per static frame index or same-rep equal recorded route distance
with a common visible dense run tile, covering all eight. D2 excludes show plus
five frames and VAO frames. T2 includes all steady bake street frames independent
of matching. Neither aerial frame is street-level. The extra visible-list sample
runs after the render timer. Windows gates C. No timing claim for another device.

LOCAL-MEASURED — The data root was read-only. The verified child and operator pair
were staged under /tmp/claude-1000/r24e0-b/bundle. The runbook reproduces them.
Initial red was missing reducer. 25 focused E and D tests passed. Offline smoke
verified ten D raw hashes, reproduced 1,230 / 4,262 / 16,150 changed pixels with
exact controls and measured dense charged bake p50s of 2.926 / 3.117 / 3.348 ms
using D2 (the review's 3.10 ms describes build plus warm). All three D bake
steady maxima were 1,261 calls. Historical files lack per-frame L2 visibility.
The smoke rejects those rows for E, then uses synthetic membership, static samples
and full-size solid images for integration. No historical dense T1 verdict.
No browser, GPU, Windows session or real feature placement was tested here.

### Review disposition

DEDUCED — R2-4e0-B-2 supersedes the earlier Tooling instructions for the bundle,
visual read and timing disposition. The coordinator amended T2 on 2026-12-16
before any E measurement. T1 alone gates Cnumeric. The absolute call estimate
lacks supporting integrated-device measurements and the classic default already
exceeds it. Keep the 1,000-call comparison visible for every steady street frame.

LOCAL-MEASURED — Reviewed-copy anchor for `tools/r24e0-tools.sha256` is
`17ec51b3cb785f3c1695fa9ddbac10fd22ddfe4262a8dda0a008b038fe623026`.
The new bundle is under `/tmp/claude-1000/r24e0-b-2/bundle`. The regenerated
273-file child manifest is byte-identical. Both plan files are separately
checked. The full plan SHA256 is
`5dc2f9bb38debcb335ee645775a9e19d7e4708d25c2a5de04af78613801522cb`.

| Finding ID | Change |
|---|---|
| 1 | DEDUCED — Keep the mixed-component mean test and independently count 8-connected components above delta 4. Any such patch of 64 pixels fails. LOCAL-MEASURED — The 16 × 16 delta-16 block fails alone and surrounded by delta-1 noise. |
| 2 | ESTIMATE — T2 (ESTIMATE, predicted FAIL; classic baseline also exceeds it) is reported without gating. LOCAL-MEASURED — D steady maxima in each of three reps were 1,066 classic and 1,261 bake. Both maxima accompany the E verdicts. |
| 3 | DEDUCED — crops-E.json indexes native left/right pairs up to 1,024 pixels wide, extrema, failing patches, three feature candidates and an overlapping grid. Fable confirms actual features, requests focused crops as needed and writes results_r24e0/visual-E.md. Missing detail holds. |
| 4 | ESTIMATE — About 25 minutes in a 40-minute reservation. DEDUCED — The shared watchdog stops driving at minute 32 for cleanup by minute 35. Entry timeouts including dry entries total 1,386 seconds. |
| 5 | DEDUCED — The injected fixture remains untested in a browser. The Windows PC must pass a separate F1 classic capture and classic static batch before measurement. Quarantine dry evidence and abort on any failure. |
| 6 | LOCAL-MEASURED — The tools manifest digest above anchors the runbook's before and after checks. Runtime binaries remain version-recorded only. |
| 7 | DEDUCED — The report names unbalanced order and drift for the classic-first street and single static pairs. |
| 8 | DEDUCED — Assert 32/6/2 input entries, 8/3/7 reduced rows and same-rep street controls before accepting a verdict. |
| 9 | DEDUCED — The runbook names the stable gate. Any classic or bake change across reps fails Bnumeric. |
| 10 | DEDUCED — Print dense matched n beside each street T1 and retain coverage of all eight dense tiles. No new sample floor. |
| 11 | HYPOTHESIS — Street T1 p95 may be borderline. LOCAL-MEASURED — With synthetic membership only, D replay yielded n of 1,015 / 1,015 / 1,020 and p95 of 1.3 / 1.0 / 1.0 ms. These cannot establish E performance. |
| 12 | LOCAL-MEASURED — Four off-edge strong pixels in the old small D marking view remain an offline regression control. The F-view edge gate is unchanged. |

LOCAL-MEASURED — Six initial regressions failed on the reviewed tooling. The
focused crop test also failed before implementation. All 30 tests in the E
reducer, D reducer and E flag suites passed. Offline smoke exercised the two dry
schemas, rejected a truncated static batch and confirmed the indexed synthetic
peak. No browser, GPU or Windows execution. F2 remains on HOLD.

## Bias experiment

LOCAL-MEASURED — `node tools/r24e0_bias.mjs <r24d child> > results_r24e0/bias.json`
verified 273 pins, 25 L2 tiles, 2,189 draws, identical UV bytes and topology.
Mean decoded minus source over 3,584,388 vertices, in mm (x east, y up, z south),
was **(+0.000503, −0.000117, +0.000367)** for classic and **(−0.001621,
−0.006246, +0.000353)** for bake. No axis exceeded three tile-cluster standard
errors overall or by class. This descriptive screen allows correlated corners.
`node tools/r24e0_bias.test.mjs` failed first with the tool missing, then flagged
both signs of a planted 0.5 mm bake bias, cleared the control and passed occlusion checks.

LOCAL-MEASURED — All codes matched nearest rounding, with zero facade ties and
at most 0.00763 mm from final float conversion. Exact rays through front-facing
or double-sided classic vertices left 130 / 16,114 / 1,236 / 26,266 visible in
F1–F4. Separately, every eighth pixel in each direction was depth-tested in both
layouts. For the same front triangle, reprojecting its classic hit at fixed
barycentric weights gave peak lengths 0.909 / 3.516 / 0.697 / 0.710 px.
These are geometric samples without alpha discard, polygon offset or MSAA.

LOCAL-MEASURED — F1 review rectangle median (dx, dy) was (−0.543, +0.099) px.
At its peak, classic and bake dx versus source were +0.273 and −0.399 px.
The difference was −0.672 px, short of the reported −0.83. Two corners shared
the same z errors (−0.637 and +1.110 mm), yet the whole draw averaged just
+0.024 mm bake minus classic on z. F3 pilaster dx reached −0.491 px and F4
paint-region dx +0.432 px. F2 foreground dx spanned −1.616 to −2.903 px at
0.601–0.907 m. At the right edge all three source corners were outside the
frustum, one at 0.116 m behind the near plane. The visible interior at 0.601 m
moved −2.903 px horizontally. Step A's reproduced 1.8785 px maximum only covers
in-frustum vertices. Recomputing the shared grid without snapping changed dx
at the F1 and F2 crop peaks to −0.018 and +1.616 px respectively.

DEDUCED — Neither layout owns a systematic signed bias. The local shifts fit
correlated nearest rounding on different grids. Classic facade `part()` in
`compiler/instr/js/facade_quant.mjs` uses per-draw minima. Layout 2 uses
`native/o3e-reader/src/pack.rs` (`finish`, `Frame::new`, `step_for`, `quantum`)
to floor facade class minima to mm and recompute max extent / 65535. Geometry
uses unsnapped mm minima via `geometry_frame` and `on_frame`. Both round once.
Shared rounding preserves equal positions and axis order per tile/class (K5/K6).
Keeping those guarantees and matching unchanged classic grids requires a frame
redesign. A rounding tweak cannot do both. The existing gates stay on HOLD.

## Coordinator reading of the bias experiment (2026-12-16, about 9:50 PM EST)

DEDUCED — The Step B failure is not a bug and not a systematic bias: classic and layout 2 each round once to their own grids, each is within the 2.0 mm budget of the source (Step A: at most 1.22 mm over all 2,189 draws), and their difference is correlated rounding noise that moves whole wall panels by 0.1-0.9 px (2.7 px only in the grazing foreground, which Step A did not sample). So pixel rule 2 as written (classic vs bake) measures the difference between two valid quantisations and cannot be passed by any layout pair on a different grid; it stays FAILED as written and is not edited here.
PROPOSAL (not applied, needs an independent reviewer before use): replace the cross-layout pixel rule with a source-referenced one: each layout rendered against the unquantised source geometry must stay within the budget-derived pixel limit (Step A with the per-vertex-depth form and sampling that includes near-plane clipped foreground), plus the unchanged rules 1, perDraw==bake, and the visual read. T1 needs a balanced-order rerun. bake=1 stays opt-in until that is decided; no frame redesign is proposed because nothing is out of budget.
