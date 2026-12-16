# R2-3f review: reader.js experimental switches ?fix=10..13

- Task: R2-3f-review. Role: reviewer, read-only. Date: 2026-12-16, 3:41 AM EST. My model family differs from the implementer's (Codex).
- Scope: the uncommitted tree (`git diff HEAD` at b9a2bfa). That covers compiler/web/static/reader.js,
  compiler/tests/test_reader2_chunks.mjs, compiler/tests/test_reader2_prof.py, research/places/r2/R2-3f_NOTES.md and
  handoffs/R2-3f-1..2.md. Motivation: handoffs/R2-3e-1.md and research/places/r2/CPUPROF_NOTES.md.
- Conditions: `nice -n 19`, test files run one at a time in the background, RSS watched (peak about 1.06 GB for the whole
  process tree; no abort). No GPU, no browser, no network, no ulimit -v. All scratch work went under the session scratchpad
  (`.../scratchpad/rv`: mut_py.py, mut_syn.mjs, corpus.sh and their logs). The repo is unchanged: `git status` is the same
  before and after, apart from this file.

## Verdict: ACCEPT-WITH-RESIDUALS

There are no P1 findings. With the flags off, behaviour is unchanged from HEAD. fix=10 gives the same world matrices as r147 for
every tile object over an evicting flight in which root moves. fix=11 and fix=12 are exact or conservative, and fix=13 restores
all the state it changes. The residuals are test gaps: 5 of my mutants survive on invariants that matter (F1-F3). There are also
P3 items about scope and measurement. Fix F1-F3 before or in the commit. None of them blocks the GPU window, because the code
itself checks out.

## 1. Reproduced evidence (LOCAL-MEASURED unless labelled)
| Check | Result |
|---|---|
| Five-file pytest, one file at a time (chunks, prof, reader0_fly, reader1_stream, web5) | 7 + 19 + 14 (1 skip) + 32 + 17 = **89 passed, 1 skipped**. I needed no stdout preload for R1: the nine empty-JSON failures that Codex saw did not happen here |
| R2-3f replay tests (6 raw stdout comparisons against b9a2bfa, core=0) | pass, inside the run above |
| Own core=1 flags-off replay in the R1 sim | equal. Caveat: in the sim core falls back to off (`why: "glue"`), so this does not exercise chunkBuild. The core=1 flags-off path is instead pinned by the existing corpus assertion `built sum == 2251` (my mutant C2 is killed there) |
| Own fly probe with a stricter reference (`parent.matrixWorld * x.matrix` rather than compose(position, quaternion, scale)) for `fix=10,12,13`, budget 30, root moved every 11 frames | pass: 25 evictions, the counter equals the traversal count, no unfrozen tile object, and root and camera stay live |
| warmOnly entry in the fly sim (instrumented copy) | 306 of 306 warm units take warmOnly, carrying 2,628 meshes. The old path is never taken on core=0 Fells |
| Fells index | 33 nodes, **0 `fac.frame` groups**: real data never exercises the CITY explicit-frame path |
| Hygiene | The diff and the new files contain no usernames, home paths, IPs or URLs. `git diff --check` is clean. compiler/real/regions/fellspoint_place3_ground13r.json is untouched (mtime 2026-12-11, before this task). Only the allowed paths changed |

## 2. Review by item

1. **Flags off: no change (PASS).** Every new branch is gated on `FX[10..13]`. `S.fix` is `KNOWN_FIXES.filter(FX)`, so it serializes
   the same as before unless 10-13 are requested. `fix=all` stays exactly 1..9; the replay asserts this. `p.fixes` and
   `p.matrixAutoUpdateOff` exist only when they are requested, so the JSON key order is unchanged. There are two always-on changes,
   and both are neutral when nothing throws:
   - `scissorRender` now uses try/finally. The calls run in the same order; only on a throw is the scissor state now restored.
   - `chunkBuild` now counts `j.built++` per mesh, which equals `c.nDraws` when fix=11 is off.

   Parser: `off,12` now gives `[12]`, where it was `[]` before (≥10 used to be ignored). `all,10` gives `[1,2,10]`, because `all`
   only works as the whole value. Both are acceptable but undocumented (F7).
2. **fix=10 (PASS by evidence and by reasoning).**
   - From the r147 source: `updateMatrixWorld` forces children regardless of `matrixWorldAutoUpdate`, so a guard at the tile
     level is the right place.
   - The guard compares the parent world exactly and then forces the whole subtree. That holds for parent moves, for A→B→A within
     one frame, and for root `updateWorldMatrix` (that call leaves `matrixWorldNeedsUpdate` set, so the next scene pass
     recomposes).
   - Nothing writes a transform to a tile descendant after attach. I grepped position, scale, quaternion, rotation, matrix,
     applyMatrix4 and lookAt: the only writers are the build calls before `root.add`.
   - Every build, including `buildQ` with sms>0, finishes before attach, so no child is added under a frozen tile.
   - Picking (`intersectObjects`) reads `matrixWorld`, which stays exact. Eviction decrements the counter over the same traversal
     set that was counted at freeze.

   Limits:
   - Only a documented invariant protects later writers (F5).
   - The `fac.frame` path is DEDUCED correct (the frame Group already has `matrixAutoUpdate=false` and is composed before the
     freeze), but no test exercises it. The committed test reference would wrongly fail on such groups (F4).
3. **fix=11 (PASS for correctness, no effect on Fells).**
   - Draws merge only when material index, lo, step and the contiguous index interval all match, inside one chunk. Merging is
     therefore legal: one model matrix covers them all.
   - The merged bounds are the union of qmin/qmax, and the sphere is the box's circumsphere, so it is conservative.
   - `Mesh.raycast` clamps to `drawRange`, and `faceIndex` stays relative to the chunk, as it was unmerged.
   - Shadow flags and side are per material or per mesh, so they are identical. Warm bytes are still charged once per chunk.
   - Measured: zero merge candidates on all 33 tiles, so 2,251 physical meshes stay 2,251.
   - `userData.ranges` has no consumer (F8). Transparent draws, if they were ever merged, would lose sorting between draws (F8).
4. **fix=12 (PASS).** `storedBounds` reads the raw stored XYZ lanes with the attribute's `itemSize`, skipping the 4th pad lane.
   That is what r147 `computeBoundingBox`/`computeBoundingSphere` do for non-normalized Uint16 or Float32 positions. Positions are
   never half-float; only UVs are. The corpus test compares every core=0 mesh to three exactly and checks that every vertex lies
   inside, and frustum decisions agree on 12 cameras (my mutant C1 is killed by "stored bounds"). The scan cost moves from the
   first frustum test to build; it is not removed (F6).
5. **fix=13 (PASS for safety, weak tests).**
   - It runs only when every selected mesh is a direct leaf of a hidden, flat object tile and is visible and frustumCulled.
     Otherwise it falls back to the old path, whose text is unchanged.
   - Lights, fog and environment are scene children, not root children, so the program variants are the same.
   - The `finally` restores children arrays, tile visibility, frustumCulled, sky and shadow needsUpdate. Picking and the displayed
     frame never see the narrowed lists, because the render is synchronous.
   - fix=10 refreshes the tile worlds before pruning, so omitted siblings stay exact. The synthetic "rebase" check kills the
     mutant that removes this.
   - Gap: no test checks what is actually drawn during the warm render (F1).
6. **?prof=1 counters (PASS).** `matrixAutoUpdateOff` gets one `[frameNo, count]` per real frame, capped at 20,000. The fly probe
   checks the count against a traversal. Build rows count physical meshes.

## 3. Mutation testing (own mutants; LOCAL-MEASURED)
| # | Mutant | Harness | Result |
|---|---|---|---|
| M1 | fix10 guard copies parentWorld but never recomposes | fly sim (strict ref) | killed: wrong world |
| M2 | freezeTile before the first compose | fly sim | killed: wrong world |
| M3 | evict does not decrement frozenObjects (leak) | fly sim | killed: wrong counter |
| M6 | default flipped (`FIX_ON=[1,2,10]`) | raw replay vs b9a2bfa | killed |
| M7 | `fix=all` maps to KNOWN_FIXES | raw replay `fix=all` | killed |
| S1 | merged count off by one (`idxCount-3`) | synthetic | killed: merge barriers |
| S2 | merged sphere not recomputed | synthetic | killed: second pick |
| S4 | storedBounds stride fixed at 4 | synthetic | killed: radius |
| S5 | warmOnly does not restore tile child lists (stale list) | synthetic | killed: restore |
| S6 | frustumCulled not restored | synthetic | killed: restore |
| C1 | storedBounds radius loop skips the last vertex | corpus (33 tiles) | killed: stored bounds (survives synthetic) |
| C2 | j.built miscount with the flags off (core=1) | corpus | killed: 2375 !== 2251 |
| M10 | no refresh before pruning | fly sim | survives there; killed by Codex's synthetic "rebase" |
| **M4** | warmOnly omits `x.frustumCulled=false` | fly sim + synthetic | **SURVIVED** (F1) |
| **M5** | warmOnly leaves the sky visible | fly sim + synthetic | **SURVIVED** (F1) |
| **S7/C3** | merge ignores index contiguity | synthetic + corpus | **SURVIVED** (F2) |
| **C4** | merged sphere radius halved (non-conservative) | synthetic + corpus | **SURVIVED** (F3) |
| S8 | guard never updates the parentWorld copy (recomposes every frame after a move: performance only) | synthetic | SURVIVED (F5) |
| M9 | no `root.updateWorldMatrix` before freeze at load | fly sim | SURVIVED. Equivalent in the harness, because the probe updates the scene right after each root move and real code never moves root (F5) |

Score: 13 of 19 killed by the suite. The 6 survivors fall into 5 findings.

## 4. Findings

P1: none.

- **F1 (P2) The fix=13 tests do not check what the warm render actually draws.** The synthetic render stub asserts only list
  lengths. The sim renderer does not cull and does not count the sky. So M4 survives (a selected mesh outside the frustum would be
  culled, never uploaded, and stall at first use), and so does M5 (an extra sky draw in every warm unit).
  Fix: in the `experiment()` render stub, before throwing, assert
  `first.frustumCulled===false && sky.visible===false && renderer.shadowMap.needsUpdate===false && o.visible===true`.
  Also add one fly-sim probe that wraps `renderer.render` while `_sc` is set and asserts that the meshes reached through
  `traverseVisible` are exactly `warmSel`.
- **F2 (P2) The legality condition for merging (contiguous index intervals) is untested.** S7/C3 survive. The synthetic draws are
  all contiguous, and Fells has no candidates at all. Merging across a gap would draw the gap's triangles with the wrong material
  and transform.
  Fix: add a sixth synthetic draw with the same material, lo and step as its predecessor but an `idxStart` gap of 3 (or a reordered
  interval), and assert that it stays a separate mesh.
- **F3 (P2) Merged bounds are not tested to be conservative.** C4 (sphere halved) survives. "second pick" only probes a point near
  the centre.
  Fix: in `experiment()`, for every merged mesh, assert that every vertex referenced in `drawRange` lies inside both
  `geometry.boundingBox` and `boundingSphere` (the same enclosure loop the corpus uses for fix=12).
- **F4 (P3) The test_r23f_fly reference is wrong for objects with an explicit matrix.**
  `compose(position, quaternion, scale)` ignores a `fac.frame` Group's matrix. It passes only because Fells has 0 frames, so the
  fix=10 frame path is untested.
  Fix: use `parent.matrixWorld × x.matrix`. Separately, check `x.matrix == compose(...)` for objects that were auto-updated
  before the freeze. Also add a frame Group to the synthetic experiment.
- **F5 (P3) The fix=10 invariant is enforced only by a comment.** S8 and M9 survive: a guard that recomposes every frame would
  still pass.
  Fix:
  - In the synthetic test, after the rebase, call `scene.updateMatrixWorld()` twice and assert that the second call does 0
    descendant updates.
  - Under `prof=1`, a cheap debug check would catch writers. For example, sample one frozen object per frame and assert
    `matrixWorld == parent.matrixWorld × matrix`.
  - State in the notes that any future in-tile transform writer, or any late child, must re-freeze the tile or opt it out.
- **F6 (P3) fix=12 moves the scan rather than removing it.** The bounds cost now sits in build, on the main thread. The ESTIMATE of
  2.6 ms per L2 tile is gross. The GPU run should report build plus first show together (the notes say so); do not attribute the
  first-show drop alone.
- **F7 (P3) Flags that do not apply are recorded as active.** `S.prof.fixes` and `fly.fixes` list 12 under core=1 and 11 under
  core=0, where they do nothing. `all,10` silently drops `all`.
  Fix: record the effective set (for example `p.fixesEffective`) or reject such combinations, and document that `all` is valid
  only on its own.
- **F8 (P3) fix=11 has no payoff on Fells.** It has zero candidates (measured), and `userData.ranges` has no reader.
  Fix: keep it off and mark it dead for Fells in the notes. Either drop `ranges` or keep it with a consumer. If merging is ever
  enabled on content with transparent materials, exclude `transparent` materials, because sorting between draws is lost.

## 5. Claims checked against the notes
- "89 passed, 1 skip" reproduced without the preload. "Nine mutants killed": all nine pass inside the test run.
- "2,251 ranges, zero repeated chunk/material pairs": consistent with the corpus run, which still passes.
- "No GPU conclusions": correct. Nothing here measures GPU time, shader compilation, image parity, or the 1/3 ms gates.
