# G6-1 design note: the loader regenerates lidar shells from surface facts (round-5 addendum to DESIGN_G6.md)

Status: DESIGN ONLY (G6-1, 2026-12-10). No code, gate value, test or shared document changed. Labels as in AGENTS.md.
`<data>` is the data root, `<scratch>` the session scratch directory (measurement scripts `g6scope.py`, `summ.py`,
`front.py`; read-only uses of `lidar_shapes.py`, CPU only, `nice 19`, under the heavy-work lock).

Path note: the task named `compiler/adapters/beamng/DESIGN_G6.md` as the output. That file already exists. It is the
reviewed G6-DESIGN note (rounds 1-4, all CHANGES-REQUIRED). It was NOT overwritten. This note is an addendum to it:
it keeps that note's gate predicate and replaces only what geometry the loader gates (its sections 4.1 (c)-(d),
4.5, and the loader rows of section 5 and AC6).

## 0. What G6 actually is (correcting the task framing)
- **G6 rule today** (LOCAL-MEASURED, code read). `lidar_shapes.py:70` sets `P["G6_max_m2"] = 0.05`.
  `lidar_shapes.py:1574-1579` takes the plan of the shell's up-facing triangles (unrounded V) and computes its
  symmetric difference with the released footprint. If that area is 0.05 m2 or more, the building is kept as released,
  with reason `G6 footprint changed by ... m2`.
- **What it does NOT guard** (DEDUCED from code):
  - package size, triangle budgets, collision budgets, `validate`, or level identity;
  - height or volume. A shell is never refused for being taller or larger than the extruded box.
  - Lane obstruction is G7 (`lidar_shapes.py:1899-1914`). The 3 m bounding-box margin is a loader file check
    (`lidar_shapes.py:47`, `:1776-1780`).
- **What it guards** (DESIGN_G6.md section 1, reviewer-confirmed, DEDUCED). Invariant G6-I: a corrected shell stands
  on its building's released footprint, at its released base. `ShapedRelease` (`:1786-1825`) swaps the released
  building for the shell in both the visual and collision streams. Neighbours, kerbs, sidewalks, the ground drape
  and the release-level checks were all built against the released footprint.
- **Why the Pendry is refused.** This is the benchmark building of BENCH-1, release feature `...0043` in the PIER-1
  release, footprint 4,430.2 m2, outline 549.4 m.
  - Its lidar shell changes the footprint by 0.1127 m2 (LOCAL-MEASURED, record in the PIER-1 shapes file, sha256
    `7196a55b...`, which the GEN-4 build uses).
  - That change is un-pinch and snapping noise that scales with the outline. Measured on 1,143 Fells records:
    `change / outline` has median 0.200 mm, P99 0.286 mm and maximum 0.371 mm.
  - The true two-way containment distance for this shell is 3.45 mm (DESIGN_G6.md section 2).
  - So the shell is refused because its outline is long, not because it is large.
- **Width versus height.** G6 changes only height and roof form. The front WIDTH is the released footprint's: the
  head front measures 44.9 m along its north walls (LOCAL-MEASURED) and is the same with or without G6. "13.3 m" is
  the released box HEIGHT above the PIER-1 base. It comes from the height fallback, because OSM has no height tags
  (BENCH1.md section 5 item 1).
  - The GEN-4 portal (9.73 m against a hand read of 14-17 m, ESTIMATE) is narrow only INDIRECTLY. The 13.3 m wall
    leaves a 7.2 m ground storey, and the portal rule caps the span through its rise rule (DESIGN_GEN4.md section
    2.4; GEN-4 results, line 154).
- **Prior state** (LOCAL-MEASURED, file read):
  - DESIGN_G6.md proposes a size-relative rule. Its parts are (a) 4 mm two-way containment, (b) area at most
    max(0.05, 0.5 mm x outline) for buildings with outline > 100 m and area >= 625 m2, (c) per-component base
    support, and (d) declared release identity.
  - The round-4 review (`reviews/G6-REVIEW-codex-r4.md`) left one P1. The loader checks SHIPPED meshes. G5 closure
    pairs edges by vertex INDEX, while support components connect by rounded POSITION. Two closed shells joined
    along a coincident edge, with separate indices, therefore let a raised part borrow a base.
  - Four review rounds have each patched a predicate over arbitrary file meshes. Per AGENTS.md, a second repair
    round on related findings already calls for a root-cause reassessment.
  - The root cause (DEDUCED): the loader verifies geometry that no trusted code produced. The owner's direction,
    "the loader regenerates the shell", removes that cause.

## 1. Root invariants
- **G6-I** (unchanged from DESIGN_G6.md): every drawn shell stands on its released footprint and released base,
  within the declared tolerance (a)-(c).
- **R-I1, one geometry authority.** The geometry the build draws for a corrected building is
  `shell_from_facts(release, fid, facts, prm_code)`, computed by the running code. In a v3 file, no shipped vertex
  is ever drawn.
- **R-I2, producer equals loader.** The producer gates and serialises exactly the output of the same function on the
  same facts. A producer verdict and a loader verdict therefore cannot differ on the same release (AC6 of
  DESIGN_G6.md holds by construction).
- **R-I3, one edge identity.** In every drawn mesh, distinct vertex indices have distinct rounded positions. Then
  closure (index edges, `mesh_closed`, `:1304-1332`) and support components (position edges) are the same graph.
- **R-I4, untouched without the flag.** Without a v3 file, every output is byte-identical to today. This covers no
  shapes file, and v2 files on their current path.

## 2. The mechanism (ONE authority) and what it replaces
**Split the mesher (pure refactor).** `terrace_mesh` (`:1104-1301`) becomes two functions:
- `level_polygons(...)`: lines 1110-1147, the lidar-dependent part (cells, regularise, thin cleanup with points,
  coverage simplify, ridge snap).
- `mesh_levels(fp, lv, hz, base, prm)`: lines 1148-1301, pure geometry (grouping, un-pinch, noding, crossing
  splits, seam welds, triangulation, walls, caps).
- `terrace_mesh = mesh_levels(fp, level_polygons(...), ...)`, so outputs are byte-identical.

**Surface facts** (new record field `surfaces`, file `version: lidar-shapes@3`), per corrected building:
- `model`: `terrace` | `planes`;
- `hz`: heights (terrace) or plane triples `[a, b, c]` (planes), as JSON floats (Python `repr` round-trips float64
  exactly);
- `lv`: one polygon per level as integer rings on the 1 mm grid (`GRID_M`, `:721`) in the building's local frame;
- `base_z` (already in the record);
- `shell_sha256`: digest of the canonical serialised (V rounded to 4 decimals, T) bytes;
- `mesher`: a version string, for example `mesh-levels@1`.

The local frame (`dominant_frame`, `:101`) is NOT stored. The loader recomputes it from the released footprint, so the
release stays the authority for the frame.

**`shell_from_facts(release, fid, facts, prm_code)`** works in four steps:
1. Load the released footprint and base with `released_buildings(rel)` (`:399`).
2. Rotate the footprint to the frame, and run `clean_footprint` (`:764`).
3. Run `mesh_levels`.
4. Rotate back, round V to 4 decimals, and return (V, T).

It refuses with a `ShapeError` in these cases:
- an unknown `mesher` or `model`;
- non-integer or non-finite values;
- `base_z` that differs from the release base by more than 0.05 mm.

**Producer** (`assess`/`produce`/`write_shapes`):
- The producer calls `shell_from_facts` on its own `(lv, hz)`, which `assess` already holds (`:1542-1546`).
- It gates that output with `footprint_gate` (DESIGN_G6.md 4.1 (a), (b_ser), (c), plus b_raw on the unrounded V).
- It writes `surfaces` and `shell_sha256`, and NO `mesh`.
- It writes through a temporary file and `os.replace`, so a crash cannot leave a truncated file under the final name.
  Today it uses a single `write_bytes`, `:1720`.

**Loader** (`load_shapes`, `:1738`):
- For a v3 file it regenerates every corrected shell with `shell_from_facts`.
- It asserts R-I3 (unique rounded positions), `mesh_closed`, `footprint_gate` (a), (b_ser), (c) with code
  parameters, and (d), the file's `release` field.
- It compares `shell_sha256`.
- Any failure refuses the whole file and names the building.
- v2 files keep today's path unchanged (R-I4). They can only hold shells that passed the absolute 0.05 m2 producer
  gate.

**What it replaces:**
- in v3 files, the shipped `mesh` field and the loader's trust in it;
- for v3, the loader-side mesh predicates of DESIGN_G6.md 4.5. Their properties now hold by construction: in
  `mesh_levels` every roof triangle gets a cap triangle under it at `base` (`:1274-1275`), walls are vertical, and
  `vid` welds by (grid key, z) (`:1249-1254`). The assertions stay, as defence in depth.
- the round-4 residual (an edge-connected raised underside), which needs an overhang that `mesh_levels` cannot build.

**Owners, readers, writers, dependents:**
| Party | Role | Change |
|---|---|---|
| `lidar_shapes.py` `assess`, `produce`, `write_shapes` | writer of facts, producer gate | calls `shell_from_facts`; writes v3 |
| `lidar_shapes.py` `load_shapes`, `apply`, `ShapedRelease` | the one reader of shells | v3 regeneration path; `ShapedRelease` unchanged |
| `build.py:150`, `:169-177` | via `LS.apply`; records file and sha | none (report gains `shapes_version`) |
| `facade.py` | reads shell walls via `ShapedRelease` | none. Per-building RNG (`:649-651`) keeps other buildings' draws; neighbour probes may legitimately change near new shells (AC-R8) |
| `roof_elements.py:323-333` | observations pinned to the shapes sha | a v3 file is a new sha, so roof observations MUST be re-measured (fails closed otherwise) |
| `check.py` `--obstruction`, `--zip`, `level_identity` (`:522`) | read the built package | none; rerun as acceptance |
| `tools/eval/scorecard.py:483-520` | calls `load_shapes` | none (the single reader) |
| `compiler/validate`, `ownership_exact.py` | not readers of shells (DESIGN_G6.md section 0, grep) | none |
| release, manifest, NOTICE, terms | the release is unchanged; shells come from the same lidar source already recorded | none (DEDUCED); the facts file keeps `source` metadata |
| tests `test_demo14.py`, `test_lidar1.py`, `test_fells8.py` | v2 fixtures | unchanged; new `test_g6_regen.py` |
| DESIGN.md 17, DESIGN_LIDAR1.md, DESIGN_G6.md, LIDAR_USES.md | text | updated by their owners after acceptance |

## 3. Candidates compared (measured on the PIER-1 Fells shapes file and the GEN-4 build)
LOCAL-MEASURED inputs:
- 542 corrected shells, mesh JSON 3,410,850 B in total (median 5,833 B, maximum 27,551 B);
- 136,132 shell triangles;
- the shapes file is 5,243,559 B;
- the GEN-4 package is 304,564,677 B, its zip 166,600,697 B, and its build took 247 s of wall time;
- the Fells producer run took about 23 min of wall time (directory and file times of the PIER-1 shapes run).

| | A: loader regenerates from surface facts (recommended) | B: ship meshes, add one-edge-identity check | C: raise the absolute limit / budget accounting / per-building override |
|---|---|---|---|
| Closes r4 P1 | by construction (R-I3; the producer cannot emit coincident distinct indices) | yes, for this instance (the reviewer's own fix) | no (the loader is unchanged) |
| Root cause | removed: no untrusted geometry is drawn | stays: each new mesh trick needs a new predicate (4 rounds so far) | n/a |
| File size | facts about 1.92 MB against 3.41 MB of meshes (ESTIMATE: up-facing surfaces regrouped from the meshes, 30 B per surface + 16 B per ring vertex; the plane grouping over-splits, so this is an upper estimate). Pier: about 41 KB against 117 KB | unchanged | unchanged |
| Load cost | regeneration of 542 shells: HYPOTHESIS 5-30 s CPU (a shapely mesher on a few hundred vertices per building); measured in AC-R13 | negligible | none |
| Phase 3 fit | the facts ARE an instruction record; the reader runs `shell_from_facts` | none (meshes) | none |
| New risk | cross-platform triangulation order (GEOS); digest mismatch then refuses (section 5) | missed future cases | 0.12 m2 admits local defects up to 0.12 m2 on EVERY building; G6 is not a budget, so "budget accounting" measures the wrong thing; an override list keyed by feature id breaks on renumbering and admits without a rule |
| Effort | refactor, writer, loader, about 15 tests, one Fells producer rerun | one check, two tests | trivial, but weakens the gate (AGENTS.md: never weaken) |

Decision: **A**, the owner's direction. B's uniqueness check is folded into A as the R-I3 assertion. C is rejected.

## 4. Scope (only where lidar and footprint disagree beyond a data-derived threshold)
- **The verdict changes only through DESIGN_G6.md's S1 rule.**
  - Size floor: outline > 100 m AND area >= 625 m2. Per-length allowance δ = 0.5 mm, against a measured maximum of
    0.371 mm (P99 0.286 mm) on 1,143 Fells records.
  - Smaller buildings keep the old 0.05 m2 test on the old representation.
- **Measured candidates** (Fells, PIER-1 file; LOCAL-MEASURED). 9 records name G6; 7 fail only G6. Heights are above
  each building's base.
  - Released height is the box. "Lidar top" is the P99.5 of building points, so it includes roof monitors and is an
    upper value.
  - MAE is against the held-out lidar half.

| id | area m2 | outline m | change m2 | released h m | lidar top h m | MAE before -> after m | lane m | S1 |
|---|---|---|---|---|---|---|---|---|
| 0597 | 5,186 | 413 | 0.072 | 10.56 | 13.03 | 2.28 -> 0.40 | 76 | admitted* |
| 0043 (Pendry) | 4,430 | 549 | 0.113 | 13.34 | 23.60 | 3.78 -> 0.47 | 14 | admitted* |
| 1969 (on a pier) | 2,929 | 280 | 0.051 | 24.21 | 29.37 | 1.23 -> 0.29 | 128 | admitted* |
| 2101 | 2,207 | 396 | 0.082 | 17.64 | 23.62 | 0.86 -> 0.23 | 18 | admitted* |
| 0136 | 1,628 | 369 | 0.069 | 20.80 | 23.30 | 2.48 -> 0.37 | 207 | admitted* |
| 0254 | 1,574 | 254 | 0.051 | 15.67 | 18.28 | 1.39 -> 0.35 | 98 | admitted* |
| 0689 | 604 | 143 | 0.051 | 10.92 | 11.53 | 0.75 -> 0.20 | 37 | stays kept (area < 625) |

  \* subject to G7 and to the refit on the PIER-1 release (the earlier refits used the PLACE-3 release, section 5).
- **Scope in numbers.**
  - 6 of 1,179 buildings (0.5 %), 17,954 m2 of footprint.
  - Every other building's geometry is unchanged.
  - Pendry head front, from the LIDAR-1 diagnostic refit (PLACE-3 release, LOCAL-MEASURED): north-wall top median
    21.72 m above that release's base of 0.467 m (P10 19.93, P90 23.92). That is about 20.6 m above the PIER-1 base
    of 1.547 m (DEDUCED by subtraction), against 13.34 m today.
  - The shell has 2,878 triangles. Its wall area is 7,865 m2 against 7,923 m2 for the box, both on the PLACE-3 release (-0.7 %). The wing walls
    drop from 13.3 m to about 8 m, and the head rises.
- **Not in scope, stated so the benefit is not overclaimed** (LOCAL-MEASURED).
  - The lidar top exceeds the released top by more than 2 m on 236 buildings and by more than 5 m on 38. 115 and 22
    of those are kept. Their first reasons are G3 (gain), A1, G8 and A2, not G6.
  - Fixing G6 helps 6 buildings. The large-disagreement population is held back by other gates.
- **Scope-cut fallback (drop G6-1 and keep the absolute gate) if ANY of these holds.**
  - D1: regeneration is not bit-exact (AC-R2) on any existing corrected shell after ONE repair round. Do not fall
    back to patching mesh predicates; the owner chooses B or drop.
  - D2: the independent review of this addendum raises a new P1 in the support or identity class.
  - D3: the Pendry shell, refitted on the PIER-1 release, is refused by any gate (G1-G8, A1, A2). The main
    benefit is then absent, and the owner decides whether the other 5 justify the work.
  - D4: AC-R4 fails.
  - D5: AC-R7 budgets are exceeded by more than 2x.

## 5. Failure cases
| Case | Behaviour |
|---|---|
| Partial write or crash while writing the file | temp + `os.replace` (new); the build's sha256 pin refuses a damaged file |
| Crash or restart in the loader | pure function of (release, file, code); a rerun gives the same result |
| Stale mesher (file from another `mesher` version) | refused, with a re-run message; never "best effort" |
| Stale release: renumbered ids, other base | (d) `release` field; frame digest; `base_z` against the release base within 0.05 mm. The Pendry's base differs by 1.08 m between PLACE-3 (0.467) and PIER-1 (1.547) (LOCAL-MEASURED), so shells are release-specific and must be refitted per release |
| Reused feature id | (d) together with the per-building footprint test (a); provenance is the sha256 pin |
| Facts that would draw invalid geometry (overlapping levels, a polygon outside the footprint, a gap, NaN, a plane below base) | `mesh_levels` raises, or (a), (c), R-I3, `mesh_closed` or the G8-min check refuses; the whole file is refused |
| Facts plus a `mesh` field in one v3 record | refused (one representation per version) |
| Cross-platform or GEOS version change reorders triangles | `shell_sha256` mismatch refuses the file (strict, owner question 4); determinism is claimed per pinned environment only |
| Determinism | facts are integers and repr floats; `mesh_levels` iterates sorted keys (`:1279`); two producer runs and two builds must be byte-identical (AC-R10) |
| Hollow-building case (a building over a pier deck, PIER-2) | The west pier is 74 % under buildings and its deck test point lies inside 1969 (PIER-2). Admitting its shell replaces the box roof (25.79) with lidar planes; PIER-2's deck ray stays "not on the deck". This is reported, not counted as a regression |
| Courtyards and holes | `lv` rings carry holes; (a) reverse containment against the original footprint (Pendry courtyard ring) |
| Piers and decks (PIER-1) | the shell base is the release base; deck surfaces are released features and do not change |
| Rotterdam and other places without a v3 file | byte-identical (R-I4, AC-R11) |
| v2 files | today's path, byte-identical outputs; retiring v2 is owner question 2 |
| Roof observations pinned to the v2 sha | the build fails closed until they are re-measured against v3 (`roof_elements.py:331-333`) |
| Facade layout of a new shell with many wall units (Pendry: 236 regularised wall planes; A1 passed against 305 staircase planes) | budget bar AC-R7; window count reported |
| Exception in the producer gate | building kept (fail closed), as in DESIGN_G6.md |

## 6. Pre-registered acceptance criteria
Written before any experiment of the implementation. The SHA-256 of the lines strictly between the two markers below
(LF line endings, markers excluded) is recorded after the block. Any later change to the bars must be a new, dated
block with the reason; the old block stays. Disclosure: the Pendry refit height (section 4) was measured BEFORE
these bars were written, on another release. AC-R4 is anchored to the BENCH-1 lidar reference and the hand read,
not to that refit. It is a regression check, not independent evidence. Independent evidence remains DESIGN_G6.md
AC11 (unseen buildings after the freeze).

<!-- AC-BEGIN G6-1 -->
- AC-R1 Pure refactor: after splitting terrace_mesh into level_polygons + mesh_levels and adding shell_from_facts, the existing tests pass unchanged and a Rotterdam DEMO-14b producer rerun (v2) gives a shapes file with the same sha256 as before the refactor.
- AC-R2 Regeneration exactness: for every corrected shell of the new Fells v3 file (PIER-1 release), the loader's shell_from_facts (V rounded to 4 decimals, T) is array-equal, in the same order, to what the producer gated; mismatches = 0.
- AC-R3 Edge identity and support: every regenerated shell has unique rounded vertex positions, passes mesh_closed, and passes DESIGN_G6.md (a), (b_ser), (c) with code parameters; fixtures that must be refused: overlapping levels, level outside the footprint, uncovered gap, non-finite or non-integer value, plane below base + G8 minimum, unknown mesher, base_z off by 0.1 mm, foreign release field, v3 record carrying a mesh field, shell_sha256 altered.
- AC-R4 Pendry massing: in the built level, the head front (north-facing outer walls within 15 m of the footprint's northern extent, top sampled every 0.5 m) has a median wall top within 1.0 m of 20.2 m above the PIER-1 base (BENCH-1 M3 lidar band), and the BENCH-1 M3 length-weighted wall-top error is at most 1.0 m for the head part and at most 1.0 m for the wing outer walls (BENCH-1's 0.5 m bar reported as well).
- AC-R5 Status changes: exactly the S1 candidates 0597, 0043, 1969, 2101, 0136, 0254 change from kept to corrected, minus any refused by G7 or another gate (each listed with its reason); 0689 stays kept; no other status changes; all previously corrected shells stay corrected and their regenerated meshes equal the v2 meshes after rounding.
- AC-R6 Secondary (reported, not blocking): the GEN-4 portal on the Pendry north front, with the GEN-4 options unchanged, spans at least 12.0 m (now 9.73 m).
- AC-R7 Budgets against the GEN-4 build (same options plus the v3 file): package bytes +1.0 % at most (base 304,564,677), visual triangles +1.0 % at most (base 2,208,156), collision triangles +1.0 % at most (base 438,320), largest tile DAE +5 % at most (base 11,475,812 B); the v3 shapes file is not larger than the v2 file (5,243,559 B).
- AC-R8 Other buildings: facade layout and roof element records are byte-equal for every building except the newly corrected ones and buildings within 25 m of them; every changed record within 25 m is listed with its cause.
- AC-R9 Checks: run.py check --obstruction exit 0 with 0 lane hits and 0 route gaps or steps; check --zip passes; level_identity returns no problems; no gate value is changed for the run.
- AC-R10 Determinism: two producer runs give byte-identical v3 files; two builds give byte-identical packages and zips.
- AC-R11 Untouched without the flag: the GEN-4 build with its pinned v2 shapes file and a Rotterdam build with its pinned v2 file reproduce packages with the same sha256 as builds from the pre-change code.
- AC-R12 Fail closed: any exception inside shell_from_facts or the gate refuses the whole file in the loader and keeps the building in the producer.
- AC-R13 Cost: loader regeneration of all corrected Fells shells takes at most 30 s CPU on this machine (measured and reported).
- AC-R14 The DESIGN_G6.md P/S/L test table, with the L rows re-expressed for v3 where they concern shipped meshes, passes; the fail-first rows fail on the pre-change tree.
<!-- AC-END G6-1 -->

AC block SHA-256: `5bf41f7fb10cdb2ed853db44b698e75cb4dac33b214067b01957347516597868` (computed with `sed -n '/^<!-- AC-BEGIN/,/^<!-- AC-END/p' DESIGN_G6_REGEN.md | sed '1d;$d' | sha256sum`).

## 7. Experiment plan (one CPU run; no GPU, no game, no downloads; `nice 19` under the heavy-work lock)
These steps start only after the review and owner gate (section 8, Q1):
1. Refactor and unit tests (AC-R1 part one, AC-R12, AC-R14 fail-first). Minutes.
2. Rotterdam DEMO-14b producer rerun as v2, then a sha comparison (AC-R1). Minutes.
3. Fells producer as v3 on the PIER-1 release (the release GEN-4 uses). About 23 min (LOCAL-MEASURED from the
   earlier run). Then AC-R2, AC-R3, AC-R5, AC-R13.
4. Re-measure the roof observations against the v3 file (ROOF-1 `measure`). Minutes (ESTIMATE).
5. GEN-4-equivalent build with v3, twice (about 2 x 247 s). Then AC-R4, AC-R6, AC-R7, AC-R8, AC-R9, AC-R10.
6. GEN-4 build with the v2 file, and the Rotterdam build, on the new code (AC-R11).
7. Software renders of the Pendry (not the game). The owner looks in game later.

Total ESTIMATE: about 1.5 h CPU. Outputs go to `<data>/build/tmp/g6regen/`. Evaluation follows the D1-D5 drop rules.

Later instruction-reader phase (phase 3, ROADMAP_PHASES.md), DEDUCED requirements:
- the facts become the instruction record, referenced by release feature id plus a footprint digest;
- a mesher whose output does not depend on the GEOS version (an own constrained triangulation, or a pinned library
  inside the reader);
- a compact binary encoding of `lv` and `hz`;
- `shell_sha256` as the cross-machine check;
- a per-building latency budget near the viewer, taken from the AC-R13 measurement;
- the G6 gate run reader-side, on the reader's own output.

## 8. Open questions for the owner
1. Approve a fifth independent review round (a different model family) on DESIGN_G6.md plus this addendum before any
   code? DECISIONS AA item 2 requires review before the gate changes.
2. v2 files: keep loading them on today's path (current choice, so old builds stay reproducible), or refuse them once
   v3 exists?
3. 0689 (604 m2) stays kept under S1. Admitting it needs the S2 decision recorded in DESIGN_G6.md.
4. Cross-platform policy on a `shell_sha256` mismatch: strict refusal (proposed), or accept regenerated geometry that
   passes the gate and report the drift? This decides how phase 3 handles different machines.
5. Is the portal width (AC-R6) part of the success definition? It is set by GEN-4's rise rule, not by G6.
6. Accept `w` = 4 mm when the Pendry's measured containment distance is 3.45 mm and was seen first (DESIGN_G6.md
   section 9)?
