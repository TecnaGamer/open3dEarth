# R2-4g subtree pruning

## Design before implementation

LOCAL-MEASURED — O3E-BNG-01 §3 and R2-56_PLAN §10 identify a parent rejection. In
`compiler/web/build.py` (1068–1129,1177) and `stream.py` (388–493,512) the v1 web
index stores per-node `bbox` (glTF min XYZ, max XYZ), `id/lvl/err/children` and
`roots`. GLB extrema, `geoms.py` and `facades.py` (via `quant_check.mjs`, plus
`chunks.py` frame transforms for stitching) supply content bounds. Both packers
group GLBs by that box's center. Object merging leaves traversal to the reader.

LOCAL-MEASURED — As in R1 DESIGN §§3–4 and R2 DESIGN, JS owns LOD. Startup links
`byId/kidsN/parentN/rootsN`. Both `boxOf` and direct `.box` reads feed select,
visit5, SSE, queue priority, eviction, ringStep/rv, covDown/applyShow/fadeStep,
fly diagnostics and iv/idealAt (preload, late checks, worker warmup).
The R1 simulator supplies rounded boxes and runs this reader. No separate node
pruner found in tests, workers or native/o3e-reader. Mesh/draw bounds and
Three's object visibility, ray tests and shadow camera are separate.

DEDUCED — Every pruning box must enclose its own content box and every descendant
box. Use the existing reader cache once per index, unioning every resolved child
postorder before first use. This replaces content-only pruning for all paths,
keeps serialized bounds and draw geometry intact, works on old sites and avoids
two writer changes, pack movement and per-frame work. Linear time, tree-depth
stack. Synchronous startup has no interleaving, persistent writes or stale cache
across reloads. Assume the existing finite rooted forest contract with unique
IDs and valid boxes. Broken links, cycles, duplicate IDs and incomplete indexes
remain invalid. A stale reader still needs replacement.

DEDUCED — Accept only if the old code misses both witnesses, all runtime boxes
equal independent extrema including self, both selectors and ideal agree with
an exhaustive scan at sampled poses, and skipped-level, first-child-only and
content-prune mutants lose the witness. Check prediction, fallback and coverage.
Use the shared glTF frame directly, level (east,north,up) maps to (east,up,−north).
Tile-local decoder origins are already accounted for in the index.

## Evidence and limits

LOCAL-MEASURED — On 11d01dc0870ed760, 4/4 then 13/25 edges escape.
The review ray is valid, but Three r147 tests each frustum plane separately.
At eye (−172.636158,12,10), target (−172.636158,9.723672,14.845691), 45°
vertical FOV, 800×600, near/far 0.5/9000, the L1 maximum signed near-plane
distance is +0.636 m. The old reader **does** select 2_-2_0 there. Advancing
along that ray to (−172.636158,11.530236657682051,11), same target, makes
it −0.469 m. The old selectors, ideal and prediction miss the leaf. All
recover it after union. No frame offset was added (GEO origin −256,0,0).

LOCAL-MEASURED — Direct Node run failed 5/6 before the change and passed 9/9
after adding three mutants. Flat leaf and replacement checks span both eyes,
12 index views and a look away, default and zero SSE, both selectors.
The synthetic grandchild is the second sibling and escapes both ancestors.
Exact all-node extrema, unchanged input, pending fallback, prediction and
coverage passed. See handoffs/R2-4g-1.md for the 13 affected legacy cases and pins.

DEDUCED — Wider boxes can change refinement, overfetch, fallback and fade
timing. Nearest-centimetre writer rounding and LOD footprint mismatch remain.
This establishes containment of indexed boxes and selection, without claims
about all decoded vertices, occlusion, rendered pixels or GPU cost.

## Fallout resolved

### What changed in the 13 failing fixtures

LOCAL-MEASURED — I compared each original historical reader with the working
reader on the same R1 simulator input. For the fade control I used the R24d
reader with SHA-256 214f377364655fcae262f77c63fe1294f3699a6f9723882b2a9951f335c9e328.
In temporary reader copies I recorded curShowList(), idealAt's result, camera
position, frustum tests and SSE just after the per-frame ideal selection.
Frame totals and positions matched in each pair. For each case a third run
used the old reader with every raw minimum and maximum passed to expandByPoint
on every ancestor via parentN after linking. That reproduced the entire new
parsed result exactly, including the added diagnostics. This control uses no
recursive child union. The permanent historical comparison prepares the same
extrema on the input via the simulator's PARENT map.

LOCAL-MEASURED — Numbers below are zero-based row positions in sim.cjs NODES
and zero-based run frames, inclusive. All deltas apply to both the shown
target set and the ideal set. They exclude outgoing objects still fading.
All unlisted rows and frames had identical membership. I checked all 32
fixture rows on each run against the working reader. Each raw min and max
was inside its own runtime box and every ancestor box on all three axes.

| Root → L1 | Raw L1 min / max | Corrected box shared by root and L1 | Additional selected leaves and their collective raw min / max |
|---|---|---|---|
| 0 → 4 | (−250,0,−11) / (12,26,379) | (−250,0,−11) / (13,28,379) | none |
| 1 → 5 | (−257,1,−375) / (3,24,6) | (−257,1,−375) / (3,27,27) | 11 at (−157,2,−130) / (3,24,20) |
| 2 → 6 | (−13,0,−10) / (257,24,375) | (−13,0,−14) / (257,26,375) | 20,21,22,26,27,28 at (−5,0,−14) / (257,26,375) |
| 3 → 7 | (−2,1,−379) / (250,24,6) | (−2,1,−380) / (250,27,11) | 23 at (−2,2,−135) / (139,23,11) |

LOCAL-MEASURED — Cases 1–12 use fly=street&dur=2. P adds
`&speed=82&sms=1&smsnow=3`, A adds `&speed=30&sms=1.5`, B adds
`&speed=30&sms=1.5&prof=1` and C adds `&speed=30&sms=0&prof=1&fix=8`.
Bake rows include the indicated core query flag. The historical revisions
come from test_r23f_replay, test_core_default_off_replay and test_default_replay.

| Case | Comparison | Options | Frames | Old → new membership within range | Swaps |
|---|---|---|---:|---|---|
| 1 | profile b9a2bfa | P | 121 | absent → 6 on 35–45 | 5 → 4 |
| 2 | profile 7e471bc | P | 121 | absent → 6 on 35–45 | 5 → 4 |
| 3 | profile 282980f | P | 121 | absent → 6 on 35–45 | 5 → 4 |
| 4 | chunks 126e41f | A | 120 | absent → 6 on 94–119 | 1 → 0 |
| 5 | chunks 126e41f | B | 120 | absent → 6 on 94–119 | 1 → 0 |
| 6 | chunks 126e41f | C | 121 | absent → 6 on 94–120 | 1 → 0 |
| 7 | bake 04648f0 | core=0 A | 120 | absent → 6 on 94–119 | 1 → 0 |
| 8 | bake 04648f0 | core=1 A | 120 | absent → 6 on 94–119 | 1 → 0 |
| 9 | bake 04648f0 | core=0 B | 120 | absent → 6 on 94–119 | 1 → 0 |
| 10 | bake 04648f0 | core=1 B | 120 | absent → 6 on 94–119 | 1 → 0 |
| 11 | bake 04648f0 | core=0 C | 121 | absent → 6 on 94–120 | 1 → 0 |
| 12 | bake 04648f0 | core=1 C | 121 | absent → 6 on 94–120 | 1 → 0 |

LOCAL-MEASURED — At the first difference the set [4,5,23,24,25,29,30,31]
gained 6. Old root 2 spanned (−4,0,−8) to (256,24,371), missing part of
6 on X and Z. The root frustum test changed from miss to hit. At frame
35 on P its SSE went from 91.413 to 94.130, at frame 94 on A from
91.394 to 94.109. Both exceed the 24 px refinement threshold. The sum
of the late series stayed 36 on P and zero on A/B/C.

DEDUCED — Retaining 6 eliminates a premature removal. The replay comparisons
now use enclosed historical input for every arm of those three functions,
including the 18 already passing. The current reader always gets raw input.
The old reader remains a comparison reference only. Exact equality checks
still cover selection, swaps, statistics and timing.

LOCAL-MEASURED — Case 13 is StreamSim.test_fade_invariants_on_a_street_run_and_per_frame_pop,
with `fly=street&speed=30&flymode=stream&fade=250&pop=1&sms=1.5&smsnow=4`.
Both runs had 1,881 frames. The table gives all membership changes and
representative selector observations at range starts.

| Frames | Old → new | Selection evidence |
|---|---|---|
| 94–124, 485–486 | absent → 6 | Root 2 now intersects, as in A |
| 710–717 | 6 → 20,21,22,26,27,28 | 6 intersects both ways, SSE 23.150 → 24.087 at 710 |
| 921–929 | 3 → 23 | 7 now intersects and admits 23 |
| 930–931 | absent → 23 | 3 and 7 now intersect |
| 948–975 | 1 → 11 | 5 now intersects and admits 11 |
| 976–987 | 1 → 5 | 5 now intersects, no intersecting child, fallback at 5 |
| 988–989 | absent → 5 | 1 and 5 now intersect |
| 1358, 1473–1484 | 3 → 7 | 7 now intersects, SSE 11.617 → 11.908 at 1358 |
| 1423–1424 | absent → 4 | 0 and 4 now intersect |

LOCAL-MEASURED — Swaps went from 42 to 39, fade count from 67 to 57 and
hard swaps from 7 to 4. F2 violations and late frames stayed zero. The old
synthetic readback exposed two fades at frames 715 and 718. Each had 32
steps, maximum change 6.6683% and hard change 100%. With the accepted
bounds, refinement starts at 710. The same single top object obscured
all multi-step transitions sampled at 281, 710 and 715, each with zero
hard change. Sampling all 39 swaps in a scratch copy also yielded zero
qualifying samples.

LOCAL-MEASURED — The optional popRoots readback splits synthetic pixels
evenly across the four roots, keeping the existing object order and dither
within each. With it enabled, the same three frames yielded 32 steps each.
Maximum/hard change percentages were 1.6683/25.0004, 1.6683/24.9996 and
1.6691/25.0004. The entire corrected result outside pop matched exactly
with the option off and on. Maximum alpha step was 0.06666666666667154.
The minimum of two samples, per-frame cap of hard × 16.7 / 250 + 0.01,
duration and fade-off checks all remain in force.

DEDUCED — These are the expected consequences of conservative pruning,
SSE measured to the enlarged box and child fallback. Only the street fade
test requests separate root sampling to expose transitions in independent
branches. The readback remains synthetic. No GPU or real pixel claim follows.

LOCAL-MEASURED — All 13 now pass. The four linked-site reader hashes were
regenerated and validated in handoffs/R2-4g-2-repin.sha256. Installation
in the external data directory is blocked by its read-only mount. Frozen
R24d/R24e0 pins and the shared tile build are unchanged. See
handoffs/R2-4g-2.md for test coverage, exclusions and installation checks.
