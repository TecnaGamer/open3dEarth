# G6 design note: a size-relative footprint gate for lidar building shells (G6-DESIGN)

Status: DESIGN ONLY, 2026-12-09. It needs review by a different model family before any code changes.
Brief: `research/g6/REVIEW_BRIEF.md`.
- The gate in code is unchanged: `P["G6_max_m2"] = 0.05` in `lidar_shapes.py`.
- Authority: USER_DIRECTIVE_2026-12-09_decisions item 3, with the procedure of DECISIONS AA item 2 (write it down,
  review it, then touch the gate).
- Labels as in AGENTS.md. `<data>` is the data root.
- Measurement scripts and outputs: `<data>/build/tmp/g6/`. They are read-only uses of `lidar_shapes.py`, and
  nothing was written to the repository.

Disclosure: the data were measured before this note was written. They are not "fixed before results" in the DEMO-14
sense. The two new thresholds are derived from mesher constants that already exist in the code (section 4.3), not
fitted to the data. The reviewer should check that derivation on its own terms.

## 0. Scope
- In scope: G6 only, the per-building footprint gate in `lidar_shapes.assess`. Plus a loader re-check of the same
  rule (section 4.5).
- Not G6, and not changed: `compiler/ownership_exact.py` (the compiler's exact ownership gate) and
  `compiler/validate/policy.py`. No adapter module imports either (LOCAL-MEASURED by grep). They judge releases,
  not lidar shells.
- Gates that are not changed: G1-G5, G7, G8, A1, A2, D1, D2, and every value in `P` and `P_PLANES` apart from the
  new G6 keys.
- Out of scope: the relative-only G3 that LIDAR-1 (hook 3) also suggested. It is a separate decision.

## 1. Root invariant (what G6 protects)
**G6-I: a corrected shell stands on its building's released footprint, up to the mesher's declared representation
error.**
- The plan of the shell (`P_s` = union of its up-facing triangles, as now) and the released footprint (`F` = plan
  union of the released up-facing triangles, as now) must agree:
  - pointwise: every point of `P_s` is within `w` of `F`, and every point of `F` is within `w` of `P_s`;
  - on average along the outline: the area of `P_s △ F`, divided by the outline length `L(F)` (all rings), is no
    more than the mean displacement that the mesher's snapping can produce.

Why this matters (DEDUCED from DESIGN.md section 17 and the code):
- `ShapedRelease` swaps the released building for the shell in both the visual and collision streams. This is a
  declared exception to I1.
- Everything else was built against the released footprint, and nothing re-checks the shell's plan against it:
  - neighbouring buildings and their party walls;
  - kerbs, sidewalks and the ground drape;
  - the release-level checks on the release.
- `check.py` only checks the lane (G7). `load_shapes` only checks a 3 m bounding-box margin
  (`FOOTPRINT_MARGIN_M`).
- So G6 is the ONE place that carries the release's footprint guarantees over to the shell.

The failures G6 must catch:
- a wall moved or missing;
- a notch;
- a part or courtyard dropped or filled;
- a frame or transform error.

It must not refuse a building for representation noise: the 1 mm snapping grid and the declared 3 mm un-pinch.

## 2. Diagnosis: the current gate measures perimeter, not error (LOCAL-MEASURED unless marked)
Data sets:
- Fells Point LIDAR-1 shapes file: 1,143 scored buildings, `<data>/derived/lidar1_2026-12-08/building_shapes.json`.
- Rotterdam: the current-code DEMO-14b re-run, `<data>/build/tmp/lidar1/ident/` (77 buildings, 7 G6 failures).
- The refused shells were re-fitted with the run's own parameters. The refit is deterministic: it gives the file's
  `footprint_change_m2` exactly for all 16.

Findings:
- Every scored building has a non-zero footprint change, from 0.0016 to 0.1127 m2.
- Almost all of it appears before the fit, in `clean_footprint` (1 mm snap in the rotated local frame, sliver drop,
  un-pinch). The cleaning alone gives a median of 0.0088 m2; the fit adds a median of 0.0008 m2 (maximum 0.0047 m2).
- The change scales with the outline length, not with the area:
  - correlation 0.964 with perimeter against 0.848 with area;
  - change per metre of outline: median 2.0e-4 m, P99 2.9e-4 m, maximum 3.7e-4 m;
  - change per m2 of area: median 1.2e-4, maximum 8.4e-4.
  - In words: the mean outline displacement is about 0.2 mm, and the spread is much tighter per length than per
    area.
- So the absolute 0.05 m2 acts as an outline-length cap at about 250 m. Every corrected Fells shell has
  L <= 247 m, and every G6 refusal has L >= 142 m. G6 refuses large buildings for snapping noise.
- At the same time it admits real local defects (DEDUCED from the formula; tests T3/T4 in section 7):
  - a 0.2 x 0.2 m notch (0.04 m2) on any building;
  - one 1 m wall moved out by 4 cm;
  - a dropped 0.009 m2 compact part.
- The local displacement of the measured shells, as the smallest `w` in the ladder 0.5/1/2/3/4/6/8/16 mm with
  `P_s ⊆ F ⊕ B(w)` and `F ⊆ P_s ⊕ B(w)`:
  - Fells, 550 shells (541 corrected + 9 refused): 94 at 0.5 mm, 449 at 1 mm, 3 at 2 mm, 3 at 3 mm, 1 at 4 mm (the
    pier building: its un-pinch leaves a 3.46 mm thick piece);
  - Rotterdam, 14 shells: 12 at 1 mm, 1 at 2 mm, and **02534 above 16 mm**. Its shell leaves a 66 mm thick piece of
    released footprint uncovered: a real footprint change, not noise.
- Boundary Hausdorff distance is the wrong measure:
  - the refused pier shell has interior hairline gaps in its plan (0.1 mm wide, up to 10 m from the outline);
  - they give a boundary Hausdorff distance of 10.15 m, while the region containment test gives 4 mm.

## 3. Owners, readers, writers
- Writer (the one authority): `lidar_shapes.assess` computes G6. Its parameters live in `P`, which is owned by
  `lidar_shapes.py`, fixed under the "never tune to pass" rule, and written into every shapes file. `P_STAIRCASE`
  and `P_PLANES` derive from `P`.
- Record fields: `footprint_change_m2` (exists) and `reasons` ("G6 ...").
- Readers of the verdict:
  - `produce` runs G7 and A1/A2 bookkeeping only on corrected shells;
  - `load_shapes` and `ShapedRelease` take every corrected shell. Through them, `build.py`, `facade.py` (walls),
    `check.py` (lane, route), furniture, ortho drape and street all read the shell as the building.
- Readers of the text:
  - DESIGN.md section 17 ("kept within 0.05 m2");
  - handoffs/DEMO-14-1.md (the gate list);
  - DESIGN_LIDAR1.md ("G1-G8 unchanged");
  - research/places/LIDAR_USES.md (the suggested relative G6).
- Tests: `test_demo14.py:120` and `test_lidar1.py:116` assert `footprint_change_m2 < 0.05` on small fixtures.
- Unaffected: the release, the compiler gates, the BeamNG collision authority (I1 exception unchanged), facade
  facts.

## 4. Mechanism (one rule, one function)
### 4.1 The rule (replaces `if sd >= prm["G6_max_m2"]` in `assess`)
`G6 passes  <=>  (a) and (b)`. Both are evaluated in one function `footprint_gate(plan, fp, prm)`, which is called
by `assess` and by `load_shapes`.
- **(a) Local, the same for every size:** `P_s ⊆ F ⊕ B(w)` and `F ⊆ P_s ⊕ B(w)`, with `w = G6_offset_m`.
  - Evaluated as `difference(P_s, buffer(F, w))` and `difference(F, buffer(P_s, w))`. Both must be empty.
  - The overlay is snap-rounded on the 0.1 mm grid, which is the grid `_poly_of_tris` already uses for `F`.
  - Buffer polygons are inscribed in the true disks (`quad_segs` 16), so the test can only be stricter than exact.
- **(b) Global, size-relative:** `area(P_s △ F) < max(G6_max_m2, G6_mean_offset_m × L(F))`.
  - `L(F)` is the total ring length of `F`: exterior plus holes, all parts.
  - Equivalent form: the mean outline displacement is below `max(G6_max_m2 / L, G6_mean_offset_m)`.
- Any exception inside the gate means the building is kept with reason `G6 check failed: ...` (fail closed).

### 4.2 What it replaces
- The single absolute area test.
- `G6_max_m2` stays at 0.05 and keeps its meaning for outlines up to `0.05 / G6_mean_offset_m` = 100 m.
- The records gain:
  - `footprint_perimeter_m`;
  - `footprint_allow_m2`;
  - `footprint_offset_m`: the smallest passing `w` in the fixed ladder (0.0005, 0.001, 0.002, 0.003, `w`), or
    null. It is diagnostic only; the verdict uses `w`.
- `VERSION` becomes `lidar-shapes@3`. This is a declared break of shapes-file byte identity (section 6, AC8).

### 4.3 Values (DEDUCED from existing constants; not fitted)
- `G6_offset_m` = `UNPINCH_M + GRID_M` = 0.003 + 0.001 = 0.004 m.
  - `_unpinch` moves a vertex 3 mm (its `move_m` default, to become the named constant `UNPINCH_M`).
  - Snapping to the 1 mm grid moves a point by at most 0.71 mm.
  - The bound by construction is therefore 3.71 mm. It is written in code as the sum, not as a literal.
- `G6_mean_offset_m` = `GRID_M / 2` = 0.0005 m.
  - This is the largest mean perpendicular displacement from 1 mm snapping for a wall aligned with the local frame
    (`dominant_frame`): each end moves at most 0.5 mm across it.
  - Walls off the frame (up to 0.71 mm) and un-pinch area can exceed it in principle. Such a building falls back to
    the 0.05 m2 floor or is refused, so the error is on the refusing side.
  - Measured maxima: 3.7e-4 m on Fells, 2.5e-4 m on Rotterdam.
- `G6_max_m2` = 0.05 is unchanged.

### 4.4 Why perimeter, not area (alternatives rejected)
1. **Area-relative `max(0.05, k × A)`** (the LIDAR-1 and FELLS-6 suggestion):
   - The units are wrong: noise grows with length. The data agree (section 2).
   - A large building would hide local defects up to `k × A`: at `k` = 1e-4, a 1 m2 notch on a 10,000 m2 building.
   - With `k` = 1e-5 (LIDAR_USES.md section 8), it would admit none of the 7 Fells buildings (1e-5 × 5,186 m2 =
     0.052 < 0.072 m2). The "expected effect 1 building" in that file is wrong (DEDUCED arithmetic).
2. **Perimeter-relative area only (b without a)**: it would admit Rotterdam 02534 (0.0715 < 0.141 m2) with its
   66 mm uncovered piece. Part (a) carries the load here.
3. **Boundary Hausdorff**: it measures interior hairline gaps, not the footprint (pier: 10.15 m).
4. **(b) without the 0.05 floor (pure `δ × L`)**:
   - It would be stricter for small buildings, and changes no verdict on either data set (no building has
     `sd / L` >= 5e-4).
   - It is not chosen, so that small-building behaviour stays exactly as it is today apart from (a).
   - The reviewer may prefer it.
5. **Remove the noise at the root** (keep the released outline vertices exactly, snap only the interior):
   - This would be the better long-term fix, but it is a mesher change, and G6 would still be needed.
   - Recorded as a follow-up, not done here.

### 4.5 Loader re-check
- `load_shapes` today only refuses a shell that reaches 3 m outside its released bounding box.
- Proposed: it runs `footprint_gate` on every corrected shell against the release's footprint and fails closed.
- This covers:
  - a file from an older or looser producer;
  - a renumbered release where an id now names a different footprint.
- Old files are compatible: every corrected shell in both data sets passes (a) at <= 3 mm (LOCAL-MEASURED). Their
  (b) verdicts can only stay the same or get looser.

## 5. Failure cases
| Case | Behaviour under the proposal |
|---|---|
| Self-touching released outline (pinch) | Un-pinch moves the outline 3 mm: passes (a) by construction; area counted in (b) |
| Compact released part or hole < 0.01 m2 dropped by `clean_footprint` | Wider than 4 mm: refused (old gate admitted it if under 0.05 m2) |
| Shell fills a released courtyard, or misses a part | Refused by (a) at any size |
| Notch, moved wall, missing corner | Refused by (a) if deeper than 4 mm, at any size |
| Systematic shift, rotation or scale error | > 4 mm anywhere: (a). Smaller but systematic: (b) when the mean exceeds max(0.05/L, 0.5 mm) |
| Interior hairline gaps in the shell plan | Within `w` of `P_s`: not a G6 matter (G5 closure still holds) |
| GEOS float noise | Snap-rounded overlay on the 0.1 mm grid; inscribed buffers; emptiness test, no area floor |
| Shapely or GEOS version change | 0.1 mm-level differences possible near `w`; determinism is claimed per pinned environment only (as for all shapely use here) |
| Exception inside the gate | Building kept, reason recorded (fail closed) |
| Stale or foreign shapes file | Loader re-check (4.5); the sha256 pin is still optional |
| Reused or renumbered ids (FELLS-6) | Loader compares with this release's footprint; a mismatch fails closed |
| Very long outlines (L ~ 2 km) | (b) allows ~1 m2 in total, but (a) still caps every point at 4 mm |
| Newly admitted building near the lane | G7 runs on it in `produce` (it never ran on refused shells); it may still be refused |
| Partial write / crash | Unchanged: the shapes file is written whole and pinned by sha256 in the build; G6 adds no state |

## 6. Evidence: verdicts before and after (LOCAL-MEASURED; refits, no files rewritten)
Status changes only where G6 was the only failing gate. The other G6 failures change their G6 verdict but stay kept
for other reasons. "Dist" is distance to the route lane (m).

Fells Point (generic labels; identities stay out of the repo):
| | A m2 | L m | change m2 | allow m2 | local w | other gates | held-out MAE m (before -> after) | dist | status |
|---|---|---|---|---|---|---|---|---|---|
| pier building | 4,430 | 549 | 0.113 | 0.275 | 4 mm | none | 3.78 -> 0.47 | 14 | kept -> corrected* |
| F2 | 5,186 | 413 | 0.072 | 0.206 | 1 mm | none | 2.28 -> 0.40 | 76 | kept -> corrected* |
| F3 | 2,929 | 280 | 0.051 | 0.140 | 1 mm | none | 1.23 -> 0.29 | 128 | kept -> corrected* |
| F4 | 2,207 | 396 | 0.081 | 0.198 | 1 mm | none | 0.86 -> 0.23 | 18 | kept -> corrected* |
| F5 | 1,628 | 369 | 0.069 | 0.185 | 1 mm | none | 2.48 -> 0.37 | 207 | kept -> corrected* |
| F6 | 1,574 | 254 | 0.050 | 0.127 | 1 mm | none | 1.39 -> 0.35 | 61 | kept -> corrected* |
| F7 | 604 | 142 | 0.051 | 0.071 | 3 mm | none | 0.75 -> 0.20 | 37 | kept -> corrected* |
| F8 | 3,822 | 393 | 0.056 | 0.196 | 1 mm | G3 | 0.38 -> 0.11 | 158 | kept |
| F9 | 3,583 | 348 | 0.056 | 0.174 | 1 mm | G3 | 0.78 -> 0.39 | 194 | kept |

\* subject to G7, which has not run on them. A1/A2 already ran: the only reason recorded is G6.

The other 534 corrected shells pass (a) and (b) as before: no Fells building loses its correction. FELLS-6 reports
the same count (7) on the KERB-1 release.

Rotterdam (current code, DEMO-14b parameters):
| id | A m2 | L m | change m2 | allow m2 | local w | other gates | MAE before -> after | status |
|---|---|---|---|---|---|---|---|---|
| 02523 | 2,450 | 348 | 0.051 | 0.174 | 1 mm | none | 5.59 -> 0.37 | kept -> corrected* |
| 02534 | 676 | 282 | 0.072 | 0.141 | **> 16 mm** | none | 5.45 -> 0.39 | kept (now by (a)) |
| 02352, 02686, 02614, 02577 | 1,872-3,481 | 265-535 | 0.051-0.119 | | 1-2 mm | G3, G4 | | kept |
| 02673 | 2,238 | 234 | 0.056 | 0.117 | 1 mm | A1 | | kept |

The 7 corrected Rotterdam shells pass (a) at 1 mm.

## 7. Acceptance criteria (measurable; none weaker for small buildings)
- AC1 Small outlines are not weakened:
  - for every building with `L <= 100 m`, the new G6 passing implies the old G6 passing ((b) equals the old test
    there; (a) only adds refusals);
  - tested on fixtures (T2) and checked on both data sets.
  - Honest limit: buildings with a small area but a long outline (`L > 100 m`; on Fells 17 buildings under 500 m2,
    the smallest 190 m2) get the per-length allowance. They still get the same 4 mm local bound.
- AC2 Local defects are refused at every size (T3, T4: the old gate admits both). AC2 is the fail-first evidence.
- AC3 Large shells with only snapping and un-pinch are admitted (T1; the old gate refuses them).
- AC4 Systematic offset: a uniform 2 mm outward offset on L = 400 m is refused by (b) (T5). This proves (b) is
  needed.
- AC5 Interior hairline gaps (0.1 mm, 10 m from the outline) are not refused (T6). This guards against a later
  switch to boundary Hausdorff.
- AC6 Fail closed: an exception in the gate keeps the building (T7). A loader re-check of a hand-offset (10 mm)
  corrected shell raises (T8).
- AC7 Real data:
  - Fells (on the release in use, i.e. the KERB-1 release used by FELLS-6): exactly the 7 G6-only buildings change
    from kept to corrected, minus any that G7 refuses, which are listed;
  - Rotterdam: exactly 02523 (same G7 proviso);
  - no other status changes. The held-out MAE of every newly corrected building is as in section 6.
- AC8 Declared identity:
  - the Rotterdam re-run differs from the HEAD file only in `version`, `params` (the new keys), the new record
    fields, and the buildings named in AC7;
  - checked by a scripted JSON diff, not by eye;
  - two runs on the same inputs are byte-identical.
- AC9 Level: a Fells build with the new shapes file passes `run.py check --obstruction` (exit 0), with 0 lane hits
  and 0 route gaps or steps. Renders of the pier building are looked at.
- AC10 Existing tests unchanged and passing: test_demo14, test_lidar1, test_fells6. Their `< 0.05` assertions stay
  (small fixtures).

## 8. Plan (after acceptance only; fail-first)
1. Pure refactor:
   - move the current check into `footprint_gate(plan, fp, prm)` with the OLD rule;
   - add `UNPINCH_M`;
   - Rotterdam DEMO-14b output must stay byte-identical; test_demo14 and test_lidar1 must pass.
2. Write `compiler/tests/test_g6.py`, T1-T8 (synthetic, no place data). Fixtures:
   - T1: two 30 x 70 m blocks touching at a corner (L > 300 m), run through `assess` with a synthetic cloud;
   - T2: perturbation set on L <= 100 m footprints, asserting new pass implies old pass;
   - T3: a 0.2 x 0.2 m notch on a 60 x 70 m footprint;
   - T4: a 0.09 x 0.09 m part 3 m away, missing from the shell;
   - T5: a uniform 2 mm buffer, L = 400 m;
   - T6: an interior 0.1 mm slit;
   - T7: the gate is made to raise;
   - T8: a hand-offset shell in a shapes file.
3. Run T1-T8 on the step-1 tree. Expected failures: T1, T3, T4 and T8 (T8: the loader has no re-check). Keep the
   failing output as the fail-first record. T2, T5, T6 and T7 must pass on the old rule too; that is recorded, not
   hidden.
4. Switch the rule (section 4.1), add the record fields and the loader re-check, and bump `VERSION`. Then rerun
   T1-T8 and the existing tests.
5. Real data:
   - re-run Rotterdam (ident command) and Fells (FELLS-6 shapes command);
   - check AC7 and AC8 with the diff script;
   - rebuild the Fells level and run the obstruction check (AC9).
6. Docs, each by its owner: DESIGN.md section 17, DESIGN_LIDAR1.md, the LIDAR_USES.md correction (section 4.4
   item 1), and a DECISIONS entry by the coordinator.

## 9. Adversarial self-review
- "Perimeter scaling is just a looser gate under another name." For L > 100 m, yes: the total-area allowance grows.
  The compensation is (a), which the old gate did not have: it caps every point at 4 mm, and the old gate admitted
  local defects of up to 0.05 m2. Rotterdam 02534 shows the local test matters.
- "w = 4 mm was chosen to admit the pier (3.46 mm)." It is the sum of two existing constants, and the bound from
  them is 3.71 mm. It was not taken from the data, but the data were seen first (see the disclosure).
  - A stricter w = 3 mm would refuse only the pier.
  - w = 2 mm would also refuse F7 and 2 currently corrected un-pinched shells (182 and 195 m2). That would be
    stricter than today for small buildings, for representation noise the mesher declares.
- "The pier passes by a margin of 0.29 mm." This margin is a bound by construction, not a statistic. If the reviewer
  wants margin, it must come from a declared term (for example a stated overlay-grid tolerance), not from rounding
  `w` up silently.
- "δ = 0.5 mm is not a rigorous bound for walls off the frame." Agreed (section 4.3). It errs on the refusing side.
- "The 0.1 mm overlay grid can create or remove slivers near the threshold." It can move a verdict only when the
  true displacement is within about 0.1 mm of `w`, and the inscribed buffers bias the test towards refusal. A
  cross-version GEOS difference is a declared residual.
- "Could (a) refuse old shells and break existing files through the loader?" Measured: no corrected shell in either
  data set needs more than 3 mm.
- "Does admitting 8 more buildings change anything the user sees?" Yes: their roofs. The facade per-wall grid
  (FELLS-6) applies to them as well. G7 runs on them. They are named, so they can be checked in renders.
- Not verified: G7 on the 8 newly admitted buildings; the effect on a third data set; cross-version GEOS behaviour.
