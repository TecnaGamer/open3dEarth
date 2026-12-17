# R2-4e0-E review: may `bake=1` become the default (branch C)?

- TASK: R2-4e0-E-read. Role: reviewer/analyst, read-only. Model: Fable 5.2. Date: 2026-12-16, about 9:45 PM EST.
- Subject: the Windows PC run of R2-4e0 steps B and C (RTX 3060, ANGLE Direct3D11),
  `results_r24e0_win/E/report-E.json` sha256 `23306585...fe5138`, plan hash `5dc2f9bb...522cb` (same before
  and after), 41 raw files, dry and drive exits 0.
- Companion: `research/places/r2/results_r24e0/visual-E.md` (the by-eye read).

## Verdict: CHANGES-REQUIRED

`bake=1` must not become the default on this evidence. Step B fails rule 2 in all four views, Step C fails T1
on two of three street reps, the visual read has named differences and incomplete rows, and F2 is still on
HOLD from Step A. The rules were fixed before the data and I apply them as written.

This is not REJECT-DESIGN: I found no sign of a colour, lighting, mip or normal fault, and the chunk path adds
nothing over per-draw layout 2 (0 px). What differs is where layout 2 puts the geometry, by up to a few
millimetres, against layout 0.

## Findings

### 1. Step B rule 2 fails in F1, F2, F3 and F4 (LOCAL-MEASURED, report-E.json)

| View | Changed | Max delta | Off-edge px at 17 or more | Patches (mixed rule) | Patches above delta 4 | Share at 5 or more | Share at 17 or more |
|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | 71.2 % | 139 | 5 | 0 | 587 | 15.5 % | 2.07 % |
| F2 | 61.4 % | 194 | 3,948 | 4 | 334 | 20.8 % | 3.64 % |
| F3 | 33.2 % | 121 | 59 | 29 | 198 | 3.5 % | 0.81 % |
| F4 | 53.7 % | 71 | 86 | 6 | 96 | 3.7 % | 0.27 % |

Rule 1 holds: classic repeat 0 px, perDraw against bake 0 px, rep 2 identical to rep 1. Every view fails each
part of rule 2 it can fail except F1's mixed-patch count. Bnumeric is false.

### 2. Cause of the 33 to 71 % changed pixels: position, not UV, not shading (DEDUCED)

Evidence, all LOCAL-MEASURED:

- UV arrays are the same in both layouts: `tools/r24d-uv.json` reports 0 changed of 7,168,776 UV components
  between layout 0 and layout 2, and `r24e0_shift.mjs` asserts it again. Classic here is `core=1&bake=0`
  (layout 0) and bake is layout 2, so the two arms sample with identical UVs per vertex. UV quantisation
  classes cannot be the difference between these two arms.
- Normals: 0 changed bytes of 14,337,552.
- On the crops, undoing a sub-pixel translation removes the difference: on brick the luminance residual falls
  from about 9 levels to about 1. The mean signed RGB difference is within 0.5 level in every one of the 87
  crops. So there is no brightness, tint, blur or mip change.
- Straight geometry edges move in the same direction as the texture beside them: F1 frame/glass edge -0.25 px,
  F1 brick/frame edge between -0.75 and -1.0 px (the whole column flips, which is the 139 peak), F3 pilaster
  edge -0.50 px, F2 glass/brick edge -0.9 px. The renders are 4x antialiased, so edge positions come in
  quarter-pixel steps.
- Size of the shift: F1 main wall 0.5 to 0.8 px, varying smoothly across the panel and constant down it;
  neighbouring panels have other values (-0.1, +0.4, -0.6). F3 and F4 0.1 to 0.6 px. F2 foreground 1.8 to
  2.7 px.

Reading: each wall panel is displaced between the layouts by its own small vector, and the texture rides on
it. On fine brick, half a pixel of slide changes most pixels by a few levels and mortar lines by 17 or more.
That is what the histograms show (F1: 848,517 px at delta 1, mean delta of changed pixels 3.65).

The "18 texels" in Step A is a different thing: it is the worst single triangle when a position error is
pushed through the UV Jacobian, which is large only on sliver faces. It does not describe the walls. The
walls slide by about one texel or less.

Ruled out as the dominant cause: UV quantisation (identical arrays), normals (identical), mip or filtering
(no blur or level change after registration), chunk merging (perDraw equals bake).

### 3. Two things in the measured shift that Step A does not explain (HYPOTHESIS, needs the experiment in 4)

- a. F1 main wall: 0.5 to 0.8 px is 1.6 to 2.5 mm at 4 m (3.14 mm per pixel). The two layouts' worst axis
  errors sum to 2.44 mm. A whole panel sitting near that sum, with one sign, is not what independent rounding
  of each vertex would give. It points to a systematic offset per draw or per chunk: a different quantisation
  origin or step, or truncation in one layout and rounding in the other. Step A's p50 of 0.009 px did not show
  this because its percentiles are over every vertex in the frustum, most of them far away.
- b. F2 foreground: 1.8 to 2.7 px measured against a Step A maximum of 1.88 px for classic against bake. Step
  A projects vertices that lie in the frustum. In a grazing view the nearest wall surface is the inside of a
  large triangle whose near vertices are off screen, at about 0.7 to 1 m from the eye where a pixel is under
  1 mm. So Step A understates the shift for F2. If so, 2.7 px is still about 2 mm and inside the budget, but
  that is an estimate, not a measurement.

Neither proves a bug. Both mean I cannot yet say the pixel shift is fully accounted for by the 1.22 mm budget.

### 4. The one offline experiment that separates the causes (no GPU)

Extend `tools/r24e0_shift.mjs`, which already decodes both layouts, the source and the cameras:

1. For every draw that covers pixels in F1 and F2, print the signed mean and spread of (bake - classic)
   vertex position in millimetres, per axis, and the same for each layout against source.
2. For a grid of pixel centres in each view, cast the ray, find the front triangle in each layout, and report
   the predicted on-screen shift of the surface point (including triangles whose vertices are outside the
   frustum).
3. Compare with the measured field: F1 full-frame x 1573 to 1829, y 245 to 757 should be dx -0.5 to -0.8,
   dy +0.1; F2 x 2029 to 2541 should be dx -1.8 to -2.7.

Outcomes: prediction matches and per-draw means are biased, then it is a quantisation frame bias in the
compiler (fixable: same origin and rounding in both layouts, or a finer step for facades). Prediction matches
with unbiased means, then it is the budget itself and only a tighter budget helps. Prediction is far smaller
than measured, then the reader places layout 2 differently on the GPU (dequantisation or chunk origin) and
that is a reader bug.

### 5. Rule 2 cannot be met by any pair of layouts that differ by a tenth of a pixel on brick (finding, not a waiver)

Rule 2 assumes a geometry shift shows only as strong deltas next to strong edges. On a textured wall a slide
of 0.5 px gives delta 5 or more on 15 to 20 % of the frame and connected patches above delta 4 by the hundred
(F1 587, F2 334). The Sobel threshold of 68 does not mark mortar lines as edges, so textured walls also
produce off-edge pixels (F2 3,948). The rule therefore tests "do the two layouts land on the same pixels",
which a 2.0 mm budget does not promise at 4 m, where 2 mm is 0.64 px.

The verdict stays on the rule as written: fail. If the coordinator wants a rule that tests appearance and not
registration, it has to be proposed, reviewed and fixed before a new run (for example: compare after a
per-panel registration bounded by the budget in pixels, then apply rule 2 to the residual). That is a new
gate, not a reading of this result.

### 6. Step C, T1 fails on street reps 1 and 3 (LOCAL-MEASURED)

| Pair | n | Render delta p50 (ms) | p95 (ms) | T1 |
|---|---:|---:|---:|---|
| street rep 1 | 884 | 0.1 | 1.6 | FAIL |
| street rep 2 | 885 | 0.0 | 1.0 | pass (at the limit) |
| street rep 3 | 884 | 0.1 | 1.2 | FAIL |
| F1 | 300 | -0.2 | 0.6 | pass |
| F2 | 300 | -0.7 | 0.6 | pass |
| F3 | 300 | -1.1 | -0.1 | pass |
| F4 | 300 | -0.8 | 0.4 | pass |
| overview | 300 | -3.5 | -1.5 | pass |
| east | 300 | -1.4 | 0.1 | pass |
| marking | 300 | 0.4 | 0.9 | pass (close on both) |

Cnumeric is false. The median cost is nil; the tail is over. Caveats that cut both ways (DEDUCED): classic
always ran first, so drift is not balanced; the timer step is 0.1 ms; the fixed views show bake faster at the
median in six of seven, which the same order effect could flatter. The pre-run hypothesis said the street p95
would be borderline (D replay 1.3 / 1.0 / 1.0), and it is. The isolation polls show no flagged process
(`hi=0`, `bad=[]`), foreign CPU 0.4 to 4.5 % during the run, and a Steam helper holding a GPU context
throughout.

### 7. T2, reported and not gated (LOCAL-MEASURED)

Street steady maximum 1,066 calls classic and 1,261 bake in all three reps. F4: 1,015 classic, 1,370 bake.
Both arms are over the 1,000 estimate, so it cannot isolate bake. Bake adds 18 % on the street maximum and
35 % in F4. Still no integrated-GPU measurement behind the 1,000 figure.

### 8. Over-draw (LOCAL-MEASURED)

Calls classic to bake: F1 462 to 753 (1.63x), F2 462 to 752, F3 279 to 366 (1.31x), F4 1,015 to 1,370
(1.35x), east 1,164 to 1,407, marking 112 to 405 (3.6x), overview 2,190 to 2,190. Triangles: F1 +11.7 %,
marking +14.7 %, F4 +6.6 %, street maximum +6.3 %. Street p50 calls 279 to 505 (1.81x). On this card the
extra work costs nothing at the median; the street p95 in finding 6 is where it may show. The marking view,
with the largest call ratio, is also the only fixed view where bake is slower at the median.

### 9. Dense tile charged cost (LOCAL-MEASURED, reported, not a gate)

Median of three: classic 5.27 ms, bake 3.23 ms. Bake per rep 3.23, 3.20, 3.40 ms, classic 5.10, 5.27,
6.73 ms. Bake is clearly cheaper than classic here. It is still above the 3.0 ms figure that was defined on
the run mix; the plan says that is not a gate for dense tiles and names `warmup=1` as the place for margin.

### 10. F2 Step A residual stays open

F2 bake against source was 1.349 px against 1.100 px. The proposed per-vertex-depth form of that gate has not
been reviewed. Finding 3b adds to it: on pixels, F2 moves more than Step A's vertex maximum. The Step A gate
for grazing views needs the interior-point form from finding 4 before it can be called passed or failed for
the right reason.

### 11. Visual read (see visual-E.md)

By eye, side by side: one named difference, a hairline at a stone-base panel joint in F1 that classic shows
and bake does not (full-frame about x 2351, y 800 to 950; a matching one at about x 190, y 816 to 980).
Everything else: no visible difference by eye. Measured on the crops, every view has a named difference
(panels displaced by 0.1 to 2.7 px). Reveal, arch or cornice and wall/ground joint could not all be read in
every view, and 45 grid crops were measured but not viewed. Under the runbook each of these holds the flip.

## What must change before a flip

1. Run the offline experiment in finding 4 and record which of its three outcomes holds.
2. If it is a frame bias or a reader placement fault, fix it and rebuild; the aim is that both layouts round
   to the same grid for facades, or near enough that panels agree to about 0.1 px at 4 m. That changes chunk
   tables and digests, so it is its own slice with review.
3. If it is the budget itself, the coordinator and a reviewer must agree, before any new image, either a
   tighter facade budget or a replacement for rule 2 that allows a bounded registration (finding 5). The
   current rule stays failed for this run either way.
4. Replace the Step A grazing gate with a form that covers triangle interiors nearer than their vertices,
   reviewed, then settle F2.
5. T1 street: rerun with balanced order (ABBA or alternating first arm) so drift is not charged to bake. If
   p95 still exceeds 1.0 ms, apply the plan's named remedies (spatial ordering before chunking, lower
   `max_groups`). Do not move the threshold.
6. Redo the visual read on the new run with focused crops on real features (a reveal, a cornice and a
   wall/ground joint per view where they exist) and an in-place flip pair for at least F1 and F2.

## Residuals and limits of this review

- The shift measurements were made on the crop PNGs with a small script (numpy, one core, nice 19); they are
  not part of the pinned tooling and have no test. The numbers are consistent across two methods (block
  registration and edge location) but should be reproduced by the experiment in finding 4.
- No browser, GPU, cargo or test suite was run. Raw JSON files were not re-reduced; I relied on report-E.json.
- The link between measured pixels and millimetres in finding 3 assumes depths I did not compute.
- Checkpoint files under `handoffs/` were not written because the brief limited output to two files.
