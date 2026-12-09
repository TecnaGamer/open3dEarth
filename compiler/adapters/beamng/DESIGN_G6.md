# G6 design note: a size-relative footprint gate for lidar building shells (G6-DESIGN)

Status: DESIGN ONLY, round 4 (2026-12-09). The user approved one more round after round 3. Round 4 changes only two things:
- (c) components are connected through shared edges;
- AC8 field scoping.
- Review history: `reviews/G6-REVIEW-codex.md` (round 1) and `reviews/G6-REVIEW-codex-r2.md` (round 2) and
  `reviews/G6-REVIEW-codex-r3.md` (round 3), all CHANGES-REQUIRED.
- Section 10 maps every finding to its fix. Where a claim could not be supported, it was dropped and the drop is
  stated.
- Brief for the reviewer: `research/g6/REVIEW_BRIEF.md`.
- The gate in code is unchanged: `P["G6_max_m2"] = 0.05` in `lidar_shapes.py`.
- Authority: USER_DIRECTIVE_2026-12-09_decisions item 3, with the procedure of DECISIONS AA item 2.
- Labels as in AGENTS.md. `<data>` is the data root.
- Measurement scripts and outputs: `<data>/build/tmp/g6/` (round 2: `g6r2.py`, `sweep.py`, `bisect.py`, `down.py`
  and their logs/JSON). They are read-only uses of `lidar_shapes.py`.

Disclosure (narrowed in round 2, finding 4):
- Fells Point and the Rotterdam 77 were measured before the rule was written. The expected status changes in AC7
  were therefore set AFTER looking at these data. They are a regression check, not independent evidence.
- The values `w` and `δ` are declared policy allowances, traced to mesher constants (section 4.3). They are NOT
  proven bounds on the whole pipeline.
- Independent evidence must come from buildings not yet looked at, evaluated only after the rule and the invariant
  tests are frozen (AC11).

## 0. Scope
- In scope:
  - G6, the per-building footprint gate in `lidar_shapes.assess`;
  - the same rule re-run by `load_shapes`;
  - a base-contact and release-identity check on the loader side (section 4.5).
- Not G6, and not changed: `compiler/ownership_exact.py` and `compiler/validate/policy.py`. No adapter module
  imports either (LOCAL-MEASURED by grep).
- Gates that are not changed: G1-G5, G7, G8, A1, A2, D1, D2, and every value in `P` and `P_PLANES` apart from the
  new G6 keys.
- Out of scope: the relative-only G3.

## 1. Root invariant (what G6 protects)
**G6-I: a corrected shell, as shipped, stands on its building's released footprint, at its released base, within a
declared tolerance.** As shipped means as serialized: V rounded to 4 decimals.
- The shell's plan `P_s` is the union of its up-facing triangles. The released footprint `F` is the plan union of the
  released visual up-facing triangles, from `released_buildings(rel)`. Producer and loader use the same function.
- (a) Pointwise: every point of `P_s` is within `w` of `F`, and every point of `F` is within `w` of `P_s`.
- (b) On average: `area(P_s △ F)` stays within the size-relative allowance of section 4.1.
- (c) Base support, per connected component of the shell: every component reaches the released base, and stands on
  its own bottom cap there. The union of the caps satisfies (a) and (b) against `F`.
- (d) Declared identity: the file says it was made for this release. This is a consistency check, not provenance.
  Provenance is the build's sha256 pin.

Why: `ShapedRelease` swaps the released building for the shell in both the visual and collision streams (a declared
I1 exception). Neighbours, kerbs, sidewalks, the ground drape and the release-level checks were all built against
`F` and the released base, and nothing else compares the shell with them:
- `check.py` checks only the lane (G7);
- `load_shapes` checks closure and a 3 m bounding-box margin.

The reviewer confirmed this (DEDUCED).

## 2. Diagnosis: the current gate measures perimeter, not error (LOCAL-MEASURED unless marked)
Data sets:
- Fells Point LIDAR-1 file: 1,143 scored buildings.
- Rotterdam current-code DEMO-14b re-run: 77 buildings.
- The 16 G6-refused shells were refitted deterministically; the refits reproduce the files' rounded G6 scores. The
  reviewer re-derived this independently.

Findings:
- The footprint change is mostly cleaning noise, and it scales with the outline:
  - correlation 0.964 with perimeter against 0.848 with area (the reviewer recomputed 0.96432 and 0.84766);
  - `sd/L`: median 0.201 mm, P99 0.286 mm, maximum 0.371 mm.
- The absolute 0.05 m2 therefore acts as an outline cap of about 250 m. It also admits local defects of up to
  0.05 m2 on any building (DEDUCED from the formula).
- **True two-way containment distance E** (round 2): the smallest `w` with `P_s ⊆ F ⊕ B(w)` and `F ⊆ P_s ⊕ B(w)`,
  found by float-overlay bisection (`bisect.py`, 64-segment buffers, no grid):
  - pier building 3.453 mm; F7 2.296 mm;
  - the five corrected shells that the earlier snapped ladder put at 2-3 mm: 1.32-2.39 mm.
- Vertex-only distances understate E. For the pier the largest vertex distance is 0.54 mm against E = 3.45 mm: the
  maximum lies inside an un-pinch piece. The predicate must therefore test regions, not vertices.
- Rotterdam 02534: one released piece lies 198 mm (vertex distance) from the shell. The plan containment fails above
  16 mm, and so does its bottom-cap plan. This is a real footprint change.
- Boundary Hausdorff distance is the wrong measure (pier: 10.15 m, from interior hairline gaps).

## 3. Owners, readers, writers
- Writer (the one authority): a new function `footprint_gate(V, T, building, prm)` in `lidar_shapes.py`.
  - It is called by `assess` on the serialized (rounded) shell, and by `load_shapes` on the file's shell.
  - Today `assess` scores the unrounded V while the file ships the rounded V. Round 2 closes that gap.
- Parameters: in `P` (owned by `lidar_shapes.py`, written into every shapes file).
- Record fields: `footprint_change_m2` (exists) and `reasons`. New: `footprint_perimeter_m`, `footprint_allow_m2`,
  `footprint_gate` (per-part verdicts).
- Readers of the verdict:
  - `produce` (G7, A1/A2 bookkeeping);
  - `load_shapes` and `ShapedRelease`, and through them `build.py`, `facade.py`, `check.py`, furniture, ortho,
    street.
- Readers of the text: DESIGN.md section 17, handoffs/DEMO-14-1.md, DESIGN_LIDAR1.md, LIDAR_USES.md.
- Tests: `test_demo14.py:120` and `test_lidar1.py:116` (`< 0.05` on small fixtures; unchanged).

## 4. Mechanism
### 4.1 The rule (replaces `if sd >= prm["G6_max_m2"]` in `assess`)
- The common verdict `footprint_gate(V_ser, T, F, base, prm_code)` is (a) AND (b_ser) AND (c), on the serialized
  shell, with the parameters compiled into the running code. The producer and the loader compute it identically.
- The producer adds (b_raw): the same (b) on the unrounded V, which is what the old gate scored.
- The loader adds (d).

**(a) Local containment, the same for every size.** Both of these evaluations must report
`difference(P_s, buffer(F, r))` and `difference(F, buffer(P_s, r))` empty:
1. a snap-rounded overlay, `grid_size` = `g` = 0.1 mm, at `r = w_eff = w - 2√2·g` = 3.717 mm;
2. an explicitly floating overlay, `grid_size=0` (round 3: not the default `None`, which may inherit a stored
   precision), at `r = w` = 4 mm.

Buffers have `quad_segs` 16 and are inscribed in the true disks.

What is claimed (round 3, narrowed; finding 3):
- NO general error bound is claimed for either evaluation. The round-2 argument that snap rounding moves each operand
  by at most `g/√2` does not cover thin regions or ring topology, and it is withdrawn. So is the claim that GEOS
  version differences stay within 0.283 mm.
- The claim is only what the sweeps show, and requiring both evaluations can only refuse more.
- Sweep 1 (`sweep.py`, round 2):
  - one convex-bump family, 1,890 cases, forward vertex distance;
  - the snapped overlay at `w` gave 579 false passes; the snapped overlay at `w_eff` gave 0;
  - its "float" evaluation used the default precision, not an explicit `grid_size=0`, so it is superseded by sweep 2.
- Sweep 2 (`sweep2.py`, round 3), through the real precision path: polygon, constrained Delaunay triangles, 4-decimal
  rounding, `_poly_of_tris`. It uses an L-shaped (concave) base footprint and six families with E = h by
  construction:
  - A outward bump;
  - B shell notch (reverse direction);
  - C footprint notch covered (forward);
  - D footprint narrow hole filled (ring topology);
  - E shell narrow hole (ring topology, reverse);
  - G near-parallel wedge over 20 m (thin region).
  Rotations 0-87°; labels for rotation 0 use h as rounded to the grid; rotated cases leave a 0.15 mm rounding margin.
- Sweep 2 results (LOCAL-MEASURED):
  - false passes: snapped 0, float 0, both 0, over 540 cases above `w`;
  - refusals at or below `w - 0.3 mm`: float 0 of 360; snapped 10 of 360 (B, C, D, E). The snapped evaluation is
    conservative near `w`.
- Not covered by any sweep: other GEOS versions; self-intersecting or degenerate inputs (refused earlier by
  `clean_footprint` and G5).

**(b) Global, size-relative:** `area(P_s △ F) < allow`, evaluated on the serialized shell (b_ser) and, in the
producer, also on the unrounded shell (b_raw). Both must pass (round 3, finding 2). Here:
- `allow = max(G6_max_m2, δ·L)` if `L > G6_max_m2/δ` (100 m) AND `A >= (G6_max_m2/(4δ))²` (625 m2, the square
  whose perimeter is 100 m);
- otherwise `allow = G6_max_m2`, exactly as today.
- `L` is the total ring length of `F`; `A` is its area.

This is option S1, the default. Small means `L <= 100 m` OR `A < 625 m2`, and those buildings keep the old area test
unchanged, with (a), (b_ser) and (c) added.
- Round 3: b_raw is the old test on the same unrounded geometry the old gate scored.
- The reviewer's 1 x 37 m shell shifted 0.65 mm (0.0518 m2 unrounded, 0.0481 m2 serialized) is therefore refused by
  b_raw, as before.
- The reviewer's counterexample (1 x 60 m shifted 0.5 mm, A = 60 m2) is refused, as before.
- Option S2 (the round-1 form, outline length only) is NOT proposed. It would admit that counterexample. It needs an
  explicit user decision, with the argument that a 0.5 mm uniform offset is within declared snapping noise (an
  axis-aligned wall snapped to 1 mm can move by up to 0.5 mm along its whole length).

**(c) Base support, per connected component** (round 3, finding 1; replaces round 2's global (c1)-(c3) and its
1e-6 m2 normal floor):
- Components are the shell's triangles connected through shared UNDIRECTED EDGES, keyed by rounded vertex
  positions (round 4: no longer through shared vertices, which let a part touching at one vertex borrow the main
  part's base).
- For EVERY component:
  - (c1) its own `min z` is at the released base, within 0.05 mm (the serialization half-step);
  - (c2) its cap (triangles with all three vertices at the base within 0.05 mm, and a downward normal) is
    non-empty, and the component's roof plan and cap plan pass the two-way containment of (a).
- (c3) The union of all caps passes (a) and (b) against `F`.
- No area floor is used: normals of cap triangles are exact in sign, because all three z values are the same
  rounded base.
- This refuses:
  - the reviewer's floating prism (a 1 mm prism 2 m above the base inside a grounded cube);
  - a vertically shifted shell;
  - a displaced base.
- `comp4.py` self-checks (edge connectivity, round 4):
  - the reviewer's closed tetrahedron touching a grounded cube at one vertex is refused;
  - the floating prism is refused;
  - two grounded parts are admitted.

**(d) Declared identity (loader only):** the file's `release` field must equal the loaded release's directory name.
The field is already written but is never checked today.
- This refuses a file that declares another release, for example a reused feature id from a renumbered release.
- It is NOT provenance: a file can declare anything. Provenance is the sha256 pin (`--building-shapes-sha256`,
  optional today).
- Making the pin mandatory is recommended but is a separate decision, not part of G6.

**Parameters in the loader (finding 4):** the loader uses the G6 values compiled into the running code (`P`). It
never uses the file's `params`, so file metadata cannot relax the rule. A file whose recorded G6 values differ from
the code's is still judged by the code's values, and the difference is reported.

**Fail closed:** any exception inside the gate means the building is kept, with reason `G6 check failed: ...`. In
the loader it is a `ShapeError` for the whole file.

### 4.2 What it replaces
- The single absolute area test on unrounded vertices. It is kept as b_raw for small buildings, and with the
  size-relative allowance for large ones.
- The loader's reliance on the 3 m bounding box. The bounding box stays as a cheap first check.
- `G6_max_m2` stays at 0.05.
- New keys in `P`: `G6_offset_m` 0.004, `G6_mean_offset_m` 0.0005, `G6_grid_m` 0.0001, `G6_base_tol_m` 0.00005.
- `footprint_change_m2` keeps its current meaning (unrounded). The serialized value goes in a new field,
  `footprint_change_ser_m2`.
- `VERSION` becomes `lidar-shapes@3`.

### 4.3 Values: declared allowances, not proven bounds
- `w` = 4 mm: the largest single declared displacement (3 mm, `_unpinch`) plus one 1 mm grid cell. The whole pipeline
  has NO proven bound below 4 mm.
- Measured E (bisection, `bisect.py`, default overlay precision): pier 3.453 mm; all other shells below 2.4 mm.
- With the explicit `grid_size=0` evaluation (round 3, `g6r3.py`), every Fells shell, including the 9 candidates and
  refusals, passes at `w`.
- `δ` = 0.5 mm: half the grid. It is a policy allowance for the whole pipeline. Measured maximum: 0.371 mm.
- `g` = 0.1 mm: the grid `_poly_of_tris` uses for `F`, and the file's serialization step.

### 4.4 Alternatives rejected
1. **Area-relative `max(0.05, k·A)`.** The units are wrong, and it hides local defects up to `k·A`. At `k` = 1e-5 it
   admits none of the 7 Fells buildings (LIDAR_USES.md's "1 building" is wrong; DEDUCED).
2. **(b) without (a).** It admits Rotterdam 02534.
3. **Boundary Hausdorff.** It measures interior hairline gaps (pier: 10.15 m).
4. **Vertex-distance checks.** They miss interior maxima (pier: 0.54 mm against E 3.45 mm).
5. **The round-1 predicate** (snapped at `w`). It is unsound.
6. **Option S2** (outline only). Not proposed.
7. **Pure `δ·L`.** Not proposed.
8. **(b_ser) alone.** It breaks AC1: the reviewer's 1 x 37 m case.
9. **Global base checks with a normal-area floor** (round 2). They miss floating components.
10. **A general snap-rounding error bound.** Withdrawn: not evidenced for thin regions or ring topology.
11. **Fixing the noise at the root in the mesher.** A follow-up.

### 4.5 Loader
- `load_shapes(path, rel)` builds `F` and the base with `released_buildings(rel)` (released visual triangles, as in
  `assess`). It runs the common verdict (a), (b_ser), (c) with the code's parameters, plus (d), on every corrected
  shell.
- Any failure refuses the whole file and names the building. There is no partial load and no grandfathering of
  `lidar-shapes@2` files.
- Measured compatibility (LOCAL-MEASURED, serialized shells):
  - (a): all 541 corrected Fells and 7 corrected Rotterdam shells pass both evaluations (round 3 with explicit
    `grid_size=0`: unchanged);
  - (c) per component (`comp4.py`, edge connectivity): 543 Fells shells (541 corrected, the pier, and one other refused shell) and 7
    Rotterdam shells pass, including 6 multi-component shells;
  - (d): the release fields match.
- Not measured:
  - (c) on the 7 other candidates' refit meshes (not saved);
  - the DEMO-14, DEMO-14b and FELLS-6 files (L8 reports them; a failing file is refused).

## 5. Failure cases
| Case | Behaviour |
|---|---|
| Self-touching outline (pinch) | Un-pinch piece, E 3.45 mm (pier): passes (a); area in (b) |
| Compact released part or hole dropped by `clean_footprint` | (a) reverse containment against the ORIGINAL `F` refuses it |
| Remote dropped part (any size) | Refused by (a) |
| Filled courtyard, missing part, holes, multipart | (a) on whole multipolygons with holes (sweep 2 families D/E; tests P5, P6, P12) |
| Notch, moved wall, bump or wedge just over `w` | Refused by (a) (sweeps 1 and 2; P2, P3, P12) |
| Systematic shift <= 4 mm | (b_raw), (b_ser): small buildings keep 0.05 m2 on the old representation |
| Vertical shift, displaced base, floating component | (c) per component (L3-L5) |
| Interior hairline gaps | Pass (a) (P8) |
| Overlay rounding near the threshold | Both evaluations required. No general bound is claimed; evidence is the sweeps only |
| GEOS version change | NOT bounded. Determinism is claimed per pinned environment. P1/P12 rerun on any GEOS upgrade |
| Exception in the gate | Building kept (producer); file refused (loader) |
| Producer and loader differ | Same function, serialized V, `released_buildings(rel)`, code parameters (AC6) |
| File metadata tries to relax the rule | Ignored: the loader uses code parameters (L7) |
| Reused id or declared foreign release | (d) refuses. Provenance needs the sha256 pin (recommended mandatory; separate decision) |
| Legacy file failing the new rule | Whole file refused with a re-run message |
| Newly admitted building near the lane | G7 runs on it in `produce` |
| Partial write / crash | Unchanged: the file is written whole; builds pin its sha256 |

## 6. Evidence: verdicts before and after, under S1 (LOCAL-MEASURED refits; a regression baseline, not independent)
"Dist" is the distance to the route lane (m). E is the true two-way containment distance.

Fells Point (generic labels):
| | A m2 | L m | change m2 | allow m2 (S1) | E mm | other gates | MAE m | dist | status |
|---|---|---|---|---|---|---|---|---|---|
| pier building | 4,430 | 549 | 0.113 | 0.275 | 3.45 | none | 3.78 -> 0.47 | 14 | kept -> corrected* |
| F2 | 5,186 | 413 | 0.072 | 0.206 | < 1 | none | 2.28 -> 0.40 | 76 | kept -> corrected* |
| F3 | 2,929 | 280 | 0.051 | 0.140 | < 1 | none | 1.23 -> 0.29 | 128 | kept -> corrected* |
| F4 | 2,207 | 396 | 0.081 | 0.198 | < 1 | none | 0.86 -> 0.23 | 18 | kept -> corrected* |
| F5 | 1,628 | 369 | 0.069 | 0.185 | < 1 | none | 2.48 -> 0.37 | 207 | kept -> corrected* |
| F6 | 1,574 | 254 | 0.050 | 0.127 | < 1 | none | 1.39 -> 0.35 | 61 | kept -> corrected* |
| F7 | 604 | 142 | 0.051 | **0.05** (A < 625) | 2.30 | none | 0.75 -> 0.20 | 37 | kept (S1; corrected only under S2) |
| F8, F9 | 3,822 / 3,583 | 393 / 348 | 0.056 | 0.196 / 0.174 | < 1 | G3 | | | kept (G6 reason removed) |

\* subject to G7, which has not run on them. Their E values come from the snapped evaluation at `w_eff` and the float
evaluation at `w` (`g6r2.py`, and `g6r3.py` with explicit `grid_size=0`; all pass), plus bisection for the pier and F7. "< 1" means the largest vertex distance
was below 1 mm and both evaluations passed. Bisection was run only on the shells whose snapped ladder step was 2 mm or
more.

Among the 26 Fells buildings with L > 100 m and A < 625 m2, F7 is the only one the old gate refuses, so S1 and S2
differ only on F7.

Rotterdam:
| id | A m2 | L m | change m2 | allow m2 | (a) | other | status |
|---|---|---|---|---|---|---|---|
| 02523 | 2,450 | 348 | 0.051 | 0.174 | passes | none | kept -> corrected* |
| 02534 | 676 | 282 | 0.072 | 0.141 | **fails** (E > 16 mm; 198 mm vertex) | none | kept (reason now (a)) |
| 02352, 02686, 02614, 02577 | | | 0.051-0.119 | | passes | G3, G4 | kept (G6 reason removed) |
| 02673 | 2,238 | 234 | 0.056 | 0.117 | passes | A1 | kept (G6 reason removed) |


## 7. Acceptance criteria
Three groups: predicate (P), status (S), file (L).
- AC1 Small buildings are not weakened.
  - For `L <= 100 m` OR `A < 625 m2`, a new producer pass implies an old pass. b_raw IS the old test, on the same
    unrounded geometry; (a), (b_ser) and (c) only add refusals.
  - Tests:
    - P9: property set comparing the new producer verdict with the old function on the same fixtures;
    - P10: 1 x 60 m shifted 0.5 mm, refused;
    - P11: the reviewer's 1 x 37 m shifted 0.65 mm, refused by b_raw.
  - Larger buildings (L > 100 m AND A >= 625 m2) get the per-length allowance under the 4 mm local test. This is
    the approved size-relative change.
- AC2 (a) has no false pass above `w` on sweeps 1 and 2 (P1, P12) or on the reviewer's 45° bump (P2), through the
  real precision path. This is the whole claim; there is no general bound.
- AC3 Part-level verdicts are asserted separately (from step 4). P4: (a) passes, (b) fails.
- AC4 Coverage: holes, courtyard fill, multipart, a dropped remote part, interior gaps, concave corners,
  near-parallel wedges, per-component base support, grounded multipart, legacy files.
- AC5 Fail closed: S6 (producer exception keeps the building) and L1-L7 (file refused).
- AC6 Common verdict equality: `footprint_gate(V_ser, T, F, base, P_code)` gives the same result in `assess` and in
  `load_shapes` for every corrected shell in the fixtures and in the L8 files (S4).
  - Overall statuses are NOT compared: `assess` adds b_raw and the other gates, and `load_shapes` adds (d) and the
    file checks.
- AC7 Regression baseline (set after observation):
  - Fells: the 6 S1 buildings go from kept to corrected, minus any G7 refuses, which are listed. F7 stays kept.
  - Rotterdam: 02523, with the same G7 proviso.
  - No other status changes; every existing corrected shell stays corrected.
- AC8 Expected file diff. A script compares the old and new JSON after normalising ONLY these:
  - `version`, `params` (new keys), `summary` counts;
  - new fields on every record: `footprint_change_ser_m2`, `footprint_perimeter_m`, `footprint_allow_m2`,
    `footprint_gate`;
  - `reasons`: G6 text removed for F8, F9, 02352, 02686, 02614, 02577, 02673; 02534's replaced by the (a) form; G7
    reasons possible on newly admitted buildings;
  - `lane_clearance` added on EVERY record newly evaluated by G7, including candidates that G7 returns to kept.
    `produce` writes it before G7 decides.
  - `status` changes only as in AC7.
  - `mesh` added only on records whose FINAL status is corrected. `write_shapes` writes a mesh only for corrected
    records, after G7.
  Everything else must be equal. The file sha256 changes, so the new files are new artefacts:
  - the old files stay untouched;
  - every build script that pins the old sha256 (for example FELLS-6's `run_fells6.sh`) must be updated deliberately.
  Two runs on the same inputs must be byte-identical.
- AC9 Level: a Fells build with the new file gives `run.py check --obstruction` exit 0, with 0 lane hits and 0 route
  gaps or steps. Pier renders are looked at.
- AC10 Existing tests pass unchanged.
- AC11 Independent evidence after the freeze:
  - rule, values and tests are frozen and recorded by the coordinator;
  - then unseen buildings are evaluated, for example Rotterdam outside the 77, from the local AHN5 tiles (crop extent
    to be checked; no download);
  - failures are reported, not tuned away.

## 8. Plan (after acceptance only; fail-first)
1. Pure refactor: `footprint_gate(...)` returns a verdict object `{passes, parts}` computed with the OLD rule (`parts`
   holds only `area_raw`). Add `UNPINCH_M`. Rotterdam DEMO-14b output must stay byte-identical, and the existing
   tests must pass.
2. Write `compiler/tests/test_g6.py`, synthetic data only. In the fail-first stage, every test asserts only the
   overall `passes` / status / load outcome. That works against the step-1 API, so the predicates do not need to
   exist yet. Part-level assertions (AC3) are added in step 4 and are NOT fail-first; this is stated.

| Test | Fixture | Old outcome (step-1 tree) | Required | Fail-first? |
|---|---|---|---|---|
| P1 | sweep 1 (convex bumps, 1,890 cases) | passes many above `w` | refuse all above `w` | yes |
| P2 | reviewer's 4.0305 mm 45° bump (sd 0.0058 m2) | pass | refuse | yes |
| P3 | 0.2 x 0.2 m notch, 60 x 70 m footprint | pass (0.04 m2) | refuse | yes |
| P4 | uniform 2 mm offset, 100 x 100 m | refuse (0.8 m2) | refuse | no (guards (b)) |
| P5 | 0.2 x 0.2 m courtyard filled | pass | refuse | yes |
| P6 | multipart, 0.2 x 0.2 m part missing | pass | refuse | yes |
| P7 | 0.09 x 0.09 m remote part dropped | pass | refuse | yes |
| P8 | 0.1 mm interior slit | pass | pass | no (guard) |
| P9 | small-building property set | equals old | new implies old | no (trivial on step 1) |
| P10 | 1 x 60 m shifted 0.5 mm | refuse | refuse | no (guard) |
| P11 | 1 x 37 m shifted 0.65 mm | refuse (0.0518 raw) | refuse | no (guards b_raw) |
| P12 | sweep 2 (6 families, concave, holes, wedge; `_poly_of_tris` path) | passes the small-area ones above `w` | refuse all above `w` | yes |
| S1 | two 30 x 70 m blocks touching at a corner | kept (G6) | corrected | yes |
| S2 | S1 plus a 0.2 m notch | kept | kept | no (guard) |
| S3 | small pinched footprint | unchanged | unchanged | no (guard) |
| S4 | producer and loader common verdict | loader has no gate | equal | yes |
| S6 | `_poly_of_tris` made to raise in the gate | exception escapes `produce` | building kept | yes |
| L1 | corrected shell offset 10 mm | loads | refused | yes |
| L2 | release field of another release | loads | refused | yes |
| L3 | shell lifted 0.2 m | loads | refused | yes |
| L4 | base cap displaced in xy, roof correct | loads | refused | yes |
| L5 | reviewer's floating 1 mm prism in a grounded cube | loads | refused | yes |
| L5b | reviewer's closed tetrahedron touching the grounded cube at one vertex, plan inside the cube | loads | refused | yes |
| L6 | grounded two-part shell, v2 file | loads | loads | no (guard) |
| L7 | file `params` with G6 values relaxed, shell offset 10 mm | loads | refused (code params) | yes |
| L8 | the four existing real files | loads | report per file | report |

3. Run the table on the step-1 tree and record each outcome. A "yes" row that passes is a defect in the test.
4. Switch the rule: round V before gating; add the record fields, the loader checks and the code-parameter rule; bump
   `VERSION`. Add the part-level assertions, then rerun everything.
5. Real data: AC7 and AC8 (Rotterdam ident command, Fells FELLS-6 shapes command), AC9, then AC11.
6. Docs by their owners: DESIGN.md section 17, DESIGN_LIDAR1.md, the LIDAR_USES.md correction, and a DECISIONS
   entry.

## 9. Adversarial self-review
- "This is a loosening dressed up as a correction."
  - Only buildings that are large by both outline and area get a larger total allowance.
  - Every building gains the 4 mm local test and per-component base support.
  - Small buildings keep the old test on the old representation (b_raw).
- "w was chosen to admit the pier." Traced to declared constants, but the data were seen first.
  - Pier E 3.45 mm against `w_eff` 3.717 mm. A `w` of 3 mm would refuse only the pier; that is the reviewer's
    alternative to weigh.
- "No bound is proven for the overlay." Correct, and none is claimed now. The evidence is two sweeps (1,890 above-`w`
  cases, 0 false passes when both evaluations are required) plus the real-data runs. A GEOS change requires P1 and
  P12 to be rerun.
- "A raised part could share an edge with the grounded part and borrow its base."
  - A closed 2-manifold shell gives each edge exactly two triangles (G5), so a part that shares an edge is one
    surface with the grounded part. Any underside it has must then be a cap at the base, or a downward face that
    (c2) does not count as cap. Its roof plan must still match the cap plan within `w`.
  - Residual (DEDUCED, untested): a single edge-connected surface with a raised underside whose roof plan stays
    within `w` of the cap. This needs an overhang, and the terrace mesher builds only vertical walls.
- "AC7 is circular." Yes: a regression baseline. AC11 is the independent step.
- Not verified:
  - G7 on the candidates;
  - (c) on the 7 unsaved candidate meshes;
  - the loader on the DEMO-14, DEMO-14b and FELLS-6 files;
  - GEOS cross-version behaviour;
  - unseen buildings.

## 10. Responses to the reviews
Round 1 (`reviews/G6-REVIEW-codex.md`):
| Finding | Fix |
|---|---|
| 1 P1: snapped overlay passes 4.03 mm | Snapped at `w_eff` AND float at `w` (round 3: explicit `grid_size=0`) |
| 2 P1: loader does not enforce standing on the footprint | (c) base support, (d) declared identity, `released_buildings(rel)`, no grandfathering |
| 3 P2: AC1 only up to 100 m | S1 (L > 100 m AND A >= 625 m2); round 3 adds b_raw |
| 4 P2: wording | Policy allowances; AC7 is a baseline; AC11 freeze |
| 5 P2: test groups and diffs | P, S and L groups; fail-first table; AC8 normalised-field list |

Round 2 (`reviews/G6-REVIEW-codex-r2.md`):
| Finding | Fix |
|---|---|
| 1 P1: a globally valid cap hides a floating component | (c) is now per connected component: own min z at the base, own non-empty cap, roof plan and cap plan within `w`; no area floor. `comp.py`: the reviewer's fixture is refused, two grounded parts are admitted, and 543 Fells + 7 Rotterdam real shells pass (6 multi-component). Tests L5, L6 |
| 2 P2: AC1 fails across representations | b_raw: the producer also runs the old test on unrounded V, so a new pass implies an old pass on the same geometry. `footprint_change_m2` keeps its unrounded meaning. Test P11 |
| 3 P2: bound and coverage claims exceed the evidence | General snap-rounding bound and GEOS-version claim WITHDRAWN. Float evaluation is explicit `grid_size=0`. Sweep 2 runs through the real `_poly_of_tris` path with 6 families (concave, holes/rings, reverse direction, near-parallel wedge) and scores each evaluation separately: 0 false passes; snapped refuses 10 of 360 cases at or below `w - 0.3 mm` |
| 4 P2: AC6/AC8 vs the file contract and test sequence | AC6 compares the common shipped-geometry verdict with code parameters. The loader never reads G6 values from the file (L7). AC8 lists mesh, lane_clearance, summary, G7 reasons and sha256-pin updates. The fail-first table gives the old outcome per fixture, and part-level assertions come after the switch |

Round 3 (`reviews/G6-REVIEW-codex-r3.md`; round 4 approved by the user, 2026-12-09):
| Finding | Fix |
|---|---|
| 1 P1: vertex connectivity lets a raised tetrahedron borrow the base | Components are now connected through shared undirected edges. `comp4.py` (LOCAL-MEASURED): the reviewer's tetrahedron is refused, the floating prism is refused, two grounded parts are admitted, and all 543 Fells + 7 Rotterdam real shells still pass (6 multi-component). New test L5b requires refusal |
| 2 P2: AC8 rejects an output AC7 permits | AC8 allows `lane_clearance` on every record newly evaluated by G7, including G7 refusals. `mesh` only on records that finish corrected (as `write_shapes` does) |
