# R2-4e0-rule2-review

**DEDUCED — CHANGES-REQUIRED.** Accept source-relative displacement for Step A. Require a separate rendered appearance check for Step B. Keep bake opt-in. Preserve the original F2 failure, four rule 2 failures, visual holds and two street T1 failures. Freeze and review the new rules before new captures.

LOCAL-MEASURED — Read-only review of local reports, summaries and code with arithmetic checks. Prior render and timing measurements below are attributed to the recorded run. I did not inspect raw images, re-reduce frames or run a browser or build. Paths below are relative to `research/places/r2/` unless rooted at `reviews/`, `compiler/` or `native/`.

## 1. High — Displacement alone loses the appearance test

`R2-4e0_NOTES.md:183-186`, `R2-56_PLAN.md:264-274,427-428`, `tools/R2-4e0_RUN.md:121`, `reviews/R2-4e0-E-review.md:21-31`

LOCAL-MEASURED — Both exact comparisons and repeat stability held. The 33.2–71.2% changed shares were descriptive. The failures include 5 / 3,948 / 59 / 86 strong off-edge pixels and 587 / 334 / 198 / 96 connected patches above four.

DEDUCED — Different grids can move textured panels enough to trip the original rule. Different grids need not always fail it, for example on a flat constant-colour interior. Conversely, consider a deterministic +5 channel error in an isolated flat 8 × 8 region in **both** layout-2 paths. Geometry, UVs, normals, repeats and per-draw equality all pass. The original 64-pixel test fails. A single +17 error far from edges also fails. A visual reader may miss either. Even perfect placement bounds permit a thin surface to collapse, a depth winner to switch or a texture derivative to change.

**DEDUCED — Required change.** Keep the zero-pixel controls and cross-rep stability. Use a pinned post-weld, pre-position-pack source with the same topology, attributes, materials, camera, lights, shadows and sampling. Capture the source and both production layouts. Predict the displacement from source correspondence alone. One concrete control is to re-render the source through a trusted per-draw reference path with only positions changed to independently calculated grid positions for each layout. Keep production material binding, transforms and culling under test. Never fit a warp to the observed colours.

DEDUCED — Apply the existing edge and both patch tests to each production image against its position-matched reference, using reference edges, and to the unexplained signed classic-to-bake difference after subtracting the predicted image difference, using classic edges. Take maximum absolute channel error **after** subtraction. Retain the ≥17, radius 2, Sobel 68 and both 8-connected ≥64 tests (mean >4 and pixels >4). Report raw comparisons too. Check source against both layouts for lost features and unexpected coverage separately, since a reference with moved positions can reproduce a real defect. Hold unexplained changes, including at silhouettes, alpha cutouts and shadows. Demonstrate rejection of the two planted faults, a dropped strip and a wrong mip, and clearance of a pure valid grid change before use.

## 2. High — Specify a maximum over corresponding surface points

`R2-4_DESIGN.md:103-107,579`, `R2-4e0_NOTES.md:56-69`, `tools/r24e0_shift.mjs:35-61,165-189,245-248`, `tools/analyse_r24e0.mjs:252-260`

**DEDUCED — Required change.** For each L2 layout against source require ≤2.0 mm absolute error per world axis at every corresponding vertex, retaining the per-tile sum check between layouts. Require Euclidean screen displacement **≤4.4 / z pixels** per layout at source optical depth z in metres, with full perspective division for each point. Keep the 1.10 px at 4 m convention. The corresponding pair limit is 8.8 / z by the triangle inequality. Use source depth for both, never target distance, range or a depth chosen by the candidate. This is a separate screen tolerance. At x/z = 0.9 and z = 4 m, camera-aligned errors of +2 mm laterally and −2 mm in depth alone give 1.21 px.

DEDUCED — Match original triangles at fixed 3D barycentric weights. Cover the union of source and candidate frusta on each triangle, including clipped edges and interiors even when no original corner is inside. Use a proven bound or exhaustive conservative subdivision for maxima. For raster evidence inspect both directions at full resolution including sample coverage, changed winners and one-sided hits. Account for clipping, sidedness, alpha discard, depth offsets and multisampling. Missing correspondence or unresolved coverage holds. A sparse same-triangle subset cannot clear this gate.

LOCAL-MEASURED — `results_r24e0/shift.json:9-17,135-165` gives axis maxima 1.220703 / 1.221657 mm. F2 bake peaks at 1.3493 px at 1.32054 m and classic at 1.5813 px at 1.38455 m. `results_r24e0/bias.json:37557-37559` records a 3.5164 px **pair** shift at classic depth 0.601474 m with all three source corners outside, one at depth 0.115703 m.

DEDUCED — The two vertex limits are 3.332 and 3.178 px respectively. Both points clear the proposed test without an F2 exception. At that interior pair peak, weighting the reported source corner depths gives z ≈ 0.60102 m. The recorded vectors give classic/source ≈1.226 and bake/source ≈4.742 px against 7.321 px each. At the 0.5 m near plane the limit reaches 8.8 px, which makes the independent appearance check important.

DEDUCED — An analytic check covers even unsampled interiors for these **offline decoded positions**. Convex interpolation bounds 3D error by E = √3 × 0.001222 m. For focal length f = 1273.498 px and maximum normalized corner radius r = 1.080218, write the displacement in camera space as (u, w), lateral and axial. If the source is in frame at normalized location s, then z times pixel displacement is f ‖u − s w‖ z/(z+w), bounded by f E √(1+r²)/(1−E/0.5) **<3.985 px·m**, below 4.4. If only the candidate is in frame, use its normalized location in the same norm and the depth factor cancels. This proves the geometric bound given the reported correspondence, camera and maxima. It cannot certify actual GPU placement, visibility or shading. Recompute per corpus. Substituting the full 2 mm allowance gives 6.54 px·m, so D2 alone cannot certify this test.

## 3. High — The F1 joint and visual coverage remain open

`results_r24e0/visual-E.md:23-33,56,86,100-117`, `reviews/R2-4e0-E-review.md:159-165`, `tools/R2-4e0_RUN.md:125-134`

LOCAL-MEASURED — The read reports a one-pixel line 8–15 levels from neighbours on about half the rows, a weaker shifted step in bake and a second location. The reader did not view 45 grid crops or flip images in place. Several named features were unavailable.

**DEDUCED — Required change.** Hold both locations. Inspect native-scale source, classic and bake crops side by side and flipped in place at the fixed pose and small predeclared subpixel camera offsets. Compare joint profiles, source-connected edges, foreground coverage and depth winners along both seams. Require no new exposed background, overlap flicker or lost source joint. A classic-only crack closed by bake can be an improvement if source continuity and the coverage evidence establish it. A lost intentional detail fails. Unresolved cases hold.

DEDUCED — The unchanged visual rule still holds *any* named difference. Explicitly decide before rerunning whether demonstrated removal of a classic artifact and predicted registration alone are permissible. Complete the missing read and supply actual readable feature crops, including F2 foreground and F4 paint. If a feature is absent, predeclare supplementary poses or approve a coverage matrix before capture. Never silently count an unavailable feature as passed.

## 4. High — Balanced timing needs a frozen schedule and a new reducer

`reviews/R2-4e0-E-review.md:110-130`, `tools/R2-4e0_RUN.md:7,138-142`, `tools/analyse_r24e0.mjs:18-37,145-180,351-395`

LOCAL-MEASURED — Street p95 was 1.6 / 1.0 / 1.2 ms on 884 / 885 / 884 matches. Static marking was 0.4 / 0.9 ms. All pairs ran classic first. The reducer requires three classic-first street pairs and one classic-first static pair and retains a single static control.

**DEDUCED — Required change.** Use four fresh adjacent pairs for street and four for the seven-pose static batch, each scheduled **AB | BA | BA | AB** with A classic and B bake. This gives two pairs per order, balances ordinal drift and adds replication for static views. Three pairs cannot balance first arm. One ABBA block has only one pair per order. Keep setup, warm-up, isolation and pose order identical within pairs. This is a repeatability gate on the tested device, with no population confidence claim.

DEDUCED — Pair by repetition, arm and workload independent of arrival order. Reject missing, duplicate, stale or mismatched inputs and test reversed order with known signed deltas. Preserve 300 static frames per pose by index, same-distance steady street matches with common visible dense tile, all eight covered and the existing show-plus-five and VAO exclusions. Report matched and excluded counts and results by order. Require **every** pair and pose to pass nearest-rank bake-minus-classic render deltas p50 ≤0.5 ms and p95 ≤1.0 ms. No pooling, rounding into a pass or retrying valid failures. Keep T2 descriptive. Time around renderer submission does not establish GPU completion time.

DEDUCED — Re-pin the plan, counts, dry runs and reducer. Separate timing from imagery. At existing timeouts, eight streams and eight static batches plus the two dry entries total 1,352 s. Adding even the old 32 captures raises this to 2,056 s before overhead, beyond the 1,920 s driving window.

## 5. Medium — Narrow the causal claims

`R2-4e0_NOTES.md:142-186`, `results_r24e0/bias.json:18,37557`, `tools/r24e0_bias.mjs:135-141,163-177,343-357,382-410,424-438`, `reviews/R2-4e0-E-review.md:184-190`

LOCAL-MEASURED — The signed means in mm are (+0.000503, −0.000117, +0.000367) classic and (−0.001621, −0.006246, +0.000353) bake. No axis triggered the descriptive three-standard-error screen. F2 has 35,063 classic hits, 35,062 bake hits and 34,747 same-triangle hits on the sampled grid.

**DEDUCED — Required change.** Report “no global bias detected on this corpus.” The nearest-code checks and different frame origins strongly support correlated rounding (`compiler/instr/js/facade_quant.mjs:99-111`, `native/o3e-reader/src/pack.rs:57-67,396-416,507-535`). Global cancellation cannot exclude local offsets. The bias tool reuses Step A cameras and inputs. Its eight-pixel grid omits raster effects and its stable subset excludes 316 classic hits in F2. The reported 2.7 px horizontal registration is neither a vector maximum nor a source error. Equal UV and normal bytes, low signed crop means and an unpinned registration script cannot exclude localized filtering, lighting or coverage errors. Preserve these as diagnostics and require the independent render controls above before deciding on a default or frame redesign.
