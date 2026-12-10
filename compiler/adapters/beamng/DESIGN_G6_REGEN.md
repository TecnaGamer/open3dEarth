# G6-1 design note: the loader rebuilds lidar shells from validated integer shell facts (addendum to DESIGN_G6.md)

Status: DESIGN ONLY. Revision 2 (2026-12-10), after `reviews/G6-1-REVIEW-codex.md` (round 5, CHANGES-REQUIRED,
10 findings). This is the first repair round of this addendum. No code, gate value, test or shared document is
changed. Labels follow AGENTS.md. `<data>` is the data root and `<scratch>` the session scratch directory.

Measurement scripts (read-only uses of `lidar_shapes.py`, CPU only, `nice 19`, under the heavy-work lock):
`g6scope.py`, `summ.py`, `front.py`, `facts2.py`.

Owner decisions (`requirements/USER_DIRECTIVE_2026-12-09_maps_sources.md` item 5):
- (1) A fifth independent review is approved.
- (2) Old-format (v2) shell files are RETIRED. There is no migration, no v2 loading and no v2 tests; a v2 file is
  refused with a clear error.
- (3) Strict refusal when a shell digest differs across machines. World generation must be deterministic across
  different machines.

Relation to DESIGN_G6.md:
- That note's gate predicate is kept: (a) 4 mm two-way containment, (b) the size-relative area allowance under S1,
  (c) per-component base support, (d) release identity.
- This addendum replaces what geometry the loader gates and how that geometry is made. It replaces DESIGN_G6.md
  sections 4.1 (c)-(d) as applied to shipped meshes, 4.5, the loader rows of section 5, and AC6.
- The task named `DESIGN_G6.md` as the output path. That file holds the reviewed G6-DESIGN note and was not
  overwritten.

## 0. What G6 is (corrected, finding 10)
- **Rule** (LOCAL-MEASURED, code read). `lidar_shapes.py:70` sets `P["G6_max_m2"] = 0.05`. At `:1574-1579`, `assess`:
  - takes the plan of the shell's up-facing triangles on the UNROUNDED producer V;
  - builds that plan with `_poly_of_tris` (`:358-363`): a union snapped to a 0.1 mm grid, dropping triangles under
    1e-8 m2, then `make_valid`;
  - computes the area of the symmetric difference with the released visual footprint;
  - refuses the shell when that area is 0.05 m2 or more.
- **Other checks around it:**
  - G7 checks lane obstruction separately (`:1899-1914`).
  - G8 bounds roof heights against lidar and the base (`:1580-1587`).
  - G6 does NOT check base support today.
  - The loader checks closure and a 3 m bounding-box margin only (`:1770-1780`).
- **What it does not guard:** package size, triangle or collision budgets, or level identity. A shell is never refused
  for being taller or larger.
- **Pendry** (release feature `f-o3e-default-0000000043`, PIER-1 release; LOCAL-MEASURED). The record in the PIER-1
  shapes file (sha256 `7196a55b...`, used by GEN-4) has a score of 0.1127 m2 and reason G6.
  - That the whole change is un-pinch and snapping noise is UNPROVEN for this record.
  - Supporting evidence comes from another release: the PLACE-3 refit has a two-way containment distance of 3.45 mm
    (DESIGN_G6.md section 2; a numerical estimate).
- **Width.** S1 (a) permits plan changes of up to 4 mm, so the front width changes by at most about 4 mm (DEDUCED).
  The 13.34 m figure is the released box height above the PIER-1 base.
  - The GEN-4 portal is narrow only indirectly, through its rise rule (DESIGN_GEN4.md section 2.4).
  - Downstream layouts may change wherever the drawn geometry changes (section 4).

## 1. Root invariants
- **G6-I** (DESIGN_G6.md, unchanged). Every drawn shell stands on its released footprint and base, within (a)-(c).
- **R-I1, one geometry authority.** `shell_from_facts(release, fid, facts)` is the only producer of drawn shell
  geometry. It is a code-owned, integer-exact builder. No shipped vertex is ever drawn.
- **R-I2, producer equals loader.** Every producer gate except `b_raw` sees the decoded output of `shell_from_facts`
  on the exact encoded facts, through the same decoder the loader uses.
- **R-I3, final-edge identity** (mesher requirement, finding 2). In every accepted mesh:
  - distinct vertex indices have distinct FINAL positions, as integer 0.1 mm triples after the world transform and
    rounding;
  - closure and support components both use index edges, which by injectivity equal position edges.
- **R-I4, valid facts.** The facts are validated BEFORE building, by exact integer predicates on the facts
  themselves. No check depends on the builder's output to reject bad facts (finding 3).
- **R-I5, cross-machine determinism of shells.** The canonical shell bytes are a function of the facts alone. They are
  computed with Python integers, plus a fixed sequence of IEEE-754 binary64 basic operations for the world
  transform. No GEOS, NumPy arithmetic or libm function takes part.
- **R-I6, v3 only.** Every shapes entry point accepts exactly `version: lidar-shapes@3` and refuses everything else.
- **R-I7, untouched without shapes.** A build without `--building-shapes` is byte-identical to today.

## 2. Mechanism
### 2.1 What moves where
- **Producer** (machine-dependent steps allowed; their cross-machine identity is tested in AC2-4):
  - lidar fit;
  - `level_polygons` (current `terrace_mesh` lines 1110-1147);
  - the GEOS stages of the current mesher: grouping, `_unpinch`, noding, gap fill, crossing splits, seam welds
    (`:1148-1239`).
  - The result is a FINAL planar partition with per-vertex heights. The producer encodes it as facts.
- **Builder** (`shell_from_facts`, project code, used by the producer AND the loader). It works in four steps:
  1. Validate the facts (2.3).
  2. Triangulate each face with an integer-exact ear-clipping triangulator with fixed tie-breaks. This replaces
     GEOS `constrained_delaunay_triangles`.
  3. Build walls with the existing wall-walk logic (`:1279-1300`) on integer heights.
  4. Add caps at the base under every roof triangle (as at `:1274-1275`), then apply the world transform and
     canonical rounding.
- Triangle count is unchanged. Any triangulation of a polygon with n vertices and h holes, without added points, has
  n + 2h - 2 triangles (DEDUCED).

### 2.2 Shell facts schema (record field `shell`; the file has no `mesh` field)
| Field | Type and rule |
|---|---|
| `builder` | exactly `o3e-int-shell@1` (code-owned profile; anything else is refused) |
| `frame` | `[c, s, ox, oy]` JSON floats. Global grid: exactly `[1.0, 0.0, 0.0, 0.0]`. Dominant: producer-computed `cos`/`sin` of `dominant_frame` (`:101-123`), with `abs(c*c + s*s - 1) <= 1e-12` |
| `base_q` | int, 0.1 mm. Must equal `round(B.base * 10000.0)` exactly, where `B = released_buildings(rel)[fid]` (`:399-416`; min z of the released VISUAL triangles) |
| `outline` | cleaned local footprint `F_c` (producer `clean_footprint`, `:764-780`): a list of polygons, each `[exterior, *holes]`. Rings are lists of `[X, Y]` ints in mm, not closed, exterior counter-clockwise, holes clockwise |
| `faces` | list of `{"kind": "flat" or "plane", "plane": [a, b, c] (plane only), "rings": [[[X, Y, Zq], ...], ...]}`. XY in mm; `Zq` in 0.1 mm |
| `footprint_sha256` | sha256 of the building's released visual triangles (float64 little-endian bytes in release order) |
| `shell_sha256` | sha256 of the canonical shell bytes (2.4) |

File header:
- `kind`, `version: lidar-shapes@3`, `frame`;
- `release` (directory name);
- `release_manifest_sha256`: the `manifest_digest` from `compiler/release_integrity.check_release` (`:103-136`);
- `params` (recorded, never read by the loader).

### 2.3 Validation (R-I4; each rule has its own reason code; Python ints; bounded)
- **V0 parse.** The file goes through the existing bounded parser (`spec.parse`), as `load_shapes` does today. Limits:
  - `abs(X), abs(Y) <= 10^9`;
  - at most 20,000 faces and 200,000 ring vertices per building;
  - output at most `MAX_VERTS` / `MAX_TRIS` (`:45`);
  - real ints only (no bools or floats where an int is required), finite floats.
- **V1 rings** (faces and outline):
  - at least 3 vertices;
  - no repeated consecutive XY;
  - simple: no proper or touching intersection between non-adjacent edges (exact integer orientation tests; an O(n
    log n) sweep, or O(n^2) under the bounds);
  - the exterior is counter-clockwise with twice its area > 0; holes are clockwise, strictly inside their exterior
    and pairwise disjoint.
- **V2 exact tiling.** The faces tile `F_c` exactly. Two checks:
  - (i) Edge cancellation. The multiset of directed XY edges of all face rings, together with the REVERSED edges of
    the outline rings, cancels exactly. Every directed edge meets its reverse once, which also rules out
    T-junctions.
  - (ii) The sum of twice the face areas equals twice the outline area, as integers.
  - With V1 orientation, (i) makes the winding-number sum of the faces equal the indicator of `F_c`. Positive simple
    faces then cannot overlap or leave gaps (DEDUCED). (ii) is a redundant guard.
  - This refuses an uncovered strip, a face outside the outline, and overlapping faces (the reviewer's three cases).
- **V3 heights:**
  - every roof vertex has `Zq >= base_q + 25,000` (G8 minimum 2.5 m) and `Zq <= base_q + 4,000,000`;
  - a `flat` face has all `Zq` equal;
  - in a `plane` face, every vertex is within 0.1505 m (seam tolerance 0.15 m plus 0.5 mm rounding) of its stored
    plane, evaluated with the 2.4 float rule;
  - the stored plane is the effective surface, so a "disappearing" plane is impossible.
- **V4 walls.** On every edge, with left and right heights at both ends (right = base on the outline),
  `(zl_a - zr_a) * (zl_b - zr_b) >= 0`. Sides never cross; the producer splits crossings first (`:1190-1223`).
- **V5 canonical order.** Faces are sorted by their smallest `(X, Y)` key; each ring starts at its smallest key.
  Non-canonical facts are refused, so each shell has exactly one byte representation.
- **V6 binding.** `release`, `release_manifest_sha256`, `frame`, `footprint_sha256` and `base_q` must equal the
  values recomputed from the loaded release.
- **V7 representation.** A record with `mesh` or without `shell`, a file without `version`, or any other version is
  refused. A `lidar-shapes@2` file gets: "v2 shell files are retired (owner decision 2026-12-10); re-run the
  producer to write lidar-shapes@3".

### 2.4 Canonical shell bytes and digest (R-I5, finding 1)
- **Local vertices** are integer triples `(X mm, Y mm, Zq 0.1 mm)`. The cap uses `base_q`. The vertex order is first
  use, in a fixed emission order: faces in V5 order; per face its triangles, then caps; then walls by sorted
  directed edge.
- **World transform**, per vertex, in this exact order of CPython float operations:
  - `xl = X / 1000.0`, `yl = Y / 1000.0`;
  - `xw = ox + (c * xl - s * yl)`, `yw = oy + (s * xl + c * yl)`;
  - `qx = round(xw * 10000.0)`, `qy = round(yw * 10000.0)` (Python `round`: exact, half to even);
  - `qz = Zq`.
- Each step is a separate CPython float operation: correctly rounded IEEE-754 binary64, not fused (DEDUCED from
  CPython's per-operation float objects). The result does not depend on NumPy, BLAS, GEOS or libm.
- **Bytes:**
  - ASCII `o3e-int-shell@1\n`;
  - `nV`, `nT` as uint32 little-endian;
  - V as int64 little-endian `(qx, qy, qz)`;
  - T as uint32 little-endian.
  - There is no signed zero, because the values are ints. `shell_sha256 = sha256(bytes)`.
- **Drawn V** is `q / 10000.0` as float64. This conversion is deterministic.
- **Injectivity (R-I3, DEDUCED).**
  - Local keys that differ in XY differ by at least 1 mm. The rotation error is at most about 1e-12 relative, and
    rounding moves each coordinate by at most 0.05 mm, so their final positions differ.
  - Keys equal in XY differ in `Zq`.
  - It is still ASSERTED on the final triples (2.5).

### 2.5 Final-mesh assertions (defence in depth, finding 2)
These run on the built mesh, after validation:
- unique final triples;
- `mesh_closed` (index edges, `:1304-1332`);
- no zero-area triangle, by an exact integer cross product in local coordinates;
- components through shared index edges, each with min z equal to the base, a non-empty cap, positive volume, and
  roof plan equal to cap plan (DESIGN_G6.md (c));
- DESIGN_G6.md (a) and (b_ser) against the released footprint.

Embeddedness (DEDUCED from the construction):
- roofs are graphs over interior-disjoint faces (V2);
- walls are vertical over partition edges and never twist (V4);
- caps lie at the base under the faces;
- roofs are at least 2.5 m above the base (V3).

The round-4 coincident-edge fixture, the round-3 tetrahedron and the floating prism are refused by this assertion
function in shared tests. They cannot be expressed as v3 facts.

### 2.6 Which geometry each producer gate sees (finding 5)
| Gate | Geometry |
|---|---|
| G1, G2 | none (coverage, dates) |
| G3, G4 (MAE gain, P90 tail) | decoded v3 shell (what is drawn) |
| G5 closure | decoded v3 shell |
| G6 (a), (b_ser), (c) | decoded v3 shell, against the released footprint |
| G6 b_raw | unrounded producer V, kept in memory only (DESIGN_G6.md AC1 implication) |
| G7 lane | decoded v3 shell |
| G8 | top margin on decoded V against lidar max; minimum height by V3 |
| A1, A2 | both fits (regularised and the staircase comparator `P_STAIRCASE` or plane-staircase) go through encode, decode and `shell_from_facts` (like with like) |

- Mesher profiles are code-owned. The producer's `P`/`P_PLANES` keys (`seam_tol_m` exists only in `P_PLANES`, `:85`)
  shape the facts.
- The builder has no tunables. Its fixed tolerances (V3 0.1505 m, V0 limits) belong to `o3e-int-shell@1`.
- The global-grid path (`:1549-1551`, no rotation) encodes `frame [1, 0, 0, 0]`.
- `assess` returns `(record, facts, unrounded V)`. Today it returns world `lv` and hides `hz` (`:1547-1548`); the
  producer keeps the local partition and never re-derives it from world polygons.

### 2.7 Release binding, provenance, commit semantics (finding 6)
- **Release identity.** The loader runs `check_release(rel.dir)`. Every bound release file is re-hashed against the
  manifest. The loader requires `release_manifest_sha256` to equal the result.
  - A same-name, same-frame release with changed collision or materials has another manifest digest, so it is
    refused.
  - Per building, `footprint_sha256` and `base_q` must match. The existing "has released collision" check stays.
- **Authoritative base:** the min z of the building's released visual triangles (`Building.base`).
- **Facts pin.** `--building-shapes` REQUIRES `--building-shapes-sha256`, in `run.py` (today optional, `:85`), the
  `build()` API and the roof CLI (already required, `roof_elements.py:793`).
  - The loader hashes the exact bytes it parses (it reads once, hashes, then parses, as at `:1744-1747`).
  - The build report records the sha and `version`.
  - Roof observations bind to that sha (`roof_elements.py:331-333`).
- **Sidecar.** `building_shapes.json.sha256` is informational. No consumer reads it, so a stale sidecar cannot be
  trusted by accident.
- **Producer commit:**
  - an exclusive lock file in the output directory; a concurrent writer fails at once;
  - write JSON to a temporary file in the same directory, `fsync`, `os.replace`, `fsync` the directory;
  - then the sidecar the same way;
  - print the sha last.
  - Atomic visibility comes from the rename. Durability after power loss comes from the fsyncs. A crash between the
    two files leaves the new JSON with an old sidecar, which nothing trusts.
- **Build commit.** `LS.apply` runs before any package file is written (`build.py:150`; only `mkdir` precedes it,
  `:146`). A refusal therefore leaves earlier package files untouched (tested, AC2-15).

## 3. Consumer and migration inventory (finding 7)
| Consumer | Reads | v3 change | Where refusal occurs |
|---|---|---|---|
| `lidar_shapes.produce` / CLI `shapes` | lidar, release | writes v3 only | producer (building kept) |
| `lidar_shapes.render_all` (`:2034-2058`) | today raw JSON, `r["mesh"]` (a BYPASS) | routed through `load_shapes` | loader |
| `load_shapes` / `apply` / `ShapedRelease` | v3 file | the single reader | loader, whole file |
| `build.py:150-177`: replacement conflict (`:169`), report | `rel.shapes` | report adds `shapes_version` | loader |
| Scene consumers via the shaped `rel`: `facade.Facades`, `roof_elements`, `ortho.Drape`, `street.Street`, `furniture`, `waterfront`, `road.RoadLook`, tiling, collision (`build.py:177-200`) | shell geometry through `ShapedRelease` | none (they see decoded V/T) | n/a |
| `roof_elements` `measure` CLI (`:785-801`) and `load_observations` (`:323-333`) | `LS.apply`, shapes sha, roof digests | observations must be re-measured against the v3 file | roof loader |
| `tools/eval/scorecard.py:483-520` | `load_shapes` | none; cards that pinned a v2 file can no longer be recomputed (documented) | loader |
| `tools/eval/lidar1_uses.py` | imports `lidar_shapes` (`:99`); evaluation only | to be checked in implementation; any shapes read goes through `load_shapes` | loader |
| `check --package --obstruction`, `check --zip` (`run.py:116-120`, `check.py:522`) | the BAKED package | none. These check package geometry and naming, NOT facts | package check |
| BeamNG | baked level and DAE assets | none. Existing zips keep working | n/a |
| Tests: `test_demo14.py`, `test_demo23.py` (`:60-103`, direct loader cases), `test_lidar1.py`, `test_roof1.py` | v2 fixtures | v2 fixtures retired; rewritten as v3, plus v2-refusal tests | tests |
| Receipts and pins (FELLS-6 `run_fells6.sh`, GEN-4 `run_gen4.sh`, roof observation pins) | v2 sha | new pins after the v3 run | n/a |

Rebuilding or re-evaluating an old artefact through the v3-only reader requires new v3 inputs.

## 4. Candidates (finding 1 changed the ranking inside A)
| | A2: integer builder (recommended) | A1: loader reruns the GEOS mesher | B: ship meshes plus an edge-identity check | C: raise the limit, budgets, overrides |
|---|---|---|---|---|
| r4 P1 | closed by R-I3 | closed if R-I3 is asserted | closed for this instance | not addressed |
| Invalid facts | refused by V1-V5 before building | GEOS gap fill and first-match accept them (reviewer probe) | n/a | n/a |
| Cross-machine | by construction (R-I5), tested (AC2-3) | depends on the GEOS build and the platform; only testable | file bytes only | n/a |
| Owner item 5 | meets (2) and (3) | (3) at risk | (2) yes; (3) not applicable | rejected: weakens G6 for every building |
| Effort | builder, validator, encoder, about 40 tests | smaller | smallest | trivial |

- A2 changes every corrected shell's ROOF triangulation; walls and caps keep the same algorithm. Drawn bytes of all
  542 shells therefore change while positions stay. AC2-9 compares this geometry against the v2 baseline.
- **Size** (ESTIMATE, `facts2.py`; faces approximated by merging up-facing triangles through shared edges with equal
  normals): facts about 2.43 MB plus records 1.83 MB gives a file of about 4.25 MB, against 5.24 MB for v2. There
  is no proven upper bound.

## 5. Scope (finding 10 corrections; artefact named on every number)
**PIER-1 shapes file** (sha `7196a55b...`, LOCAL-MEASURED):
- 1,179 records, 1,143 scored, 542 corrected;
- 9 name G6: the 7 below fail only G6; `...0129` and `...0599` also fail G3.

| id (`f-o3e-default-000000xxxx`) | area m2 | outline m | score m2 | released h | lidar P99.5 h | MAE m | lane m | under S1 |
|---|---|---|---|---|---|---|---|---|
| 0597 | 5,186.1 | 412.8 | 0.0724 | 10.56 | 13.03 | 2.28 -> 0.40 | 76.2 | candidate |
| 0043 | 4,430.2 | 549.4 | 0.1127 | 13.34 | 23.60 | 3.78 -> 0.47 | 13.9 | candidate |
| 1969 | 2,928.5 | 280.4 | 0.0508 | 24.21 | 29.37 | 1.23 -> 0.29 | 127.6 | candidate |
| 2101 | 2,206.7 | 396.1 | 0.0815 | 17.64 | 23.62 | 0.86 -> 0.23 | 18.0 | candidate |
| 0136 | 1,627.8 | 369.2 | 0.0694 | 20.80 | 23.30 | 2.48 -> 0.37 | 206.8 | candidate |
| 0254 | 1,574.4 | 254.5 | 0.0505 | 15.67 | 18.28 | 1.39 -> 0.35 | 98.1 | candidate |
| 0689 | 604.3 | 142.5 | 0.0507 | 10.92 | 11.53 | 0.75 -> 0.20 | 37.2 | stays kept (area < 625) |

- **Candidates:**
  - The six candidates' areas sum to 17,953.7 m2 (LOCAL-MEASURED; the review's 17,005 is an arithmetic slip, see
    section 10).
  - They are 0.5 % of the 1,179 buildings.
  - Candidate status is a PROJECTION. Real outcomes need the v3 refit on PIER-1, including G7 (AC2-8).
- **Pendry head height.**
  - 21.72 m above base, measured on the PLACE-3 diagnostic refit (LIDAR-1 file; LOCAL-MEASURED).
  - About 20.6 m on PIER-1, by subtraction: UNPROVEN until AC2-7.
  - BENCH-1 M3 reference: 20.2 m (lidar band, PIER-1 build).
- **Geometry changes beyond the six:**
  - A2 retriangulates the roofs of all corrected shells (positions within 0.1 mm, AC2-9).
  - Neighbours within 25 m of the six may change layouts (AC2-11).
- **Not in scope** (LOCAL-MEASURED, PIER-1 file):
  - 236 buildings have a lidar top more than 2 m above the released top; 115 of them are kept.
  - Their first reasons are G3, A1, G8 and A2, not G6.
- **Costs:** the 5-30 s builder cost is a HYPOTHESIS (AC2-16 measures it).

## 6. Failure cases
| Case | Behaviour |
|---|---|
| Partial write, crash, concurrent producer | lock, temp + fsync + `os.replace`; nothing trusts the sidecar; the build checks the pin it was given (2.7) |
| Loader crash or restart | pure function of (release, file bytes, code) |
| Stale or foreign release, same name and frame | manifest digest (V6); `footprint_sha256`; `base_q` exact |
| PLACE-3 against PIER-1 base (0.467 against 1.547 for the Pendry, LOCAL-MEASURED) | `base_q` mismatch refuses; shells are refitted per release |
| Reused feature id | `footprint_sha256` plus G6 (a) |
| Invalid facts (gap, outside, overlap, T-junction, self-intersection, orientation, crossing wall, too low, non-planar, limits, order) | V0-V5, specific reason; whole file refused |
| A digest that differs across machines | strict whole-file refusal before any package write (owner item 5) |
| GEOS or NumPy version change | does not affect shells (R-I5). It may change producer facts (AC2-4) and gate verdicts near the 4 mm boundary. Pendry margin: 3.45 against 4 mm (PLACE-3 estimate). A verdict flip shows up as a refusal, never as a silent difference |
| v2 file, missing or unknown version, mixed representation | V7 refusal with the retirement message |
| Hollow-building case (PIER-2: the west pier deck point lies inside 1969) | 1969's roof becomes lidar planes; PIER-2's ray result stays "not on the deck"; reported |
| Courtyards, multipart | outline polygons with holes; V2 tiling; positive multipart fixture |
| Piers, decks | the shell base is the release base; decks are released features and do not change |
| Places without shapes (Rotterdam no-shapes, others) | byte-identical (AC2-14) |
| Exception in the builder or gate | producer: building kept, no facts emitted for it; loader: whole file refused |

## 7. Acceptance criteria
### 7.1 Original pre-registered block (verbatim; SUPERSEDED by 7.2; hash still verifiable)
SHA-256 `5bf41f7fb10cdb2ed853db44b698e75cb4dac33b214067b01957347516597868`. Recompute with
`sed -n '/^<!-- AC-BEGIN/,/^<!-- AC-END/p' DESIGN_G6_REGEN.md | sed '1d;$d' | sha256sum`.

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

### 7.2 Revised block (2026-12-10; no experiment has run)
Reasons for the revision:
- the owner retired v2, so AC-R11 and the v2 parts of R-I4 are wrong;
- findings 1, 3 and 8 showed that R2, R3, R5, R7-R12 allowed false passes or could not be run;
- the A2 builder changes roof triangulation, so R5's "equal v2 meshes" is impossible by design and is replaced by
  geometric equivalence (AC2-9).

The numeric bars of R4, R6, R7 and R13 are unchanged. The hash rule is the same as in 7.1, with `AC2-BEGIN` and
`AC2-END` markers.

<!-- AC2-BEGIN G6-1 -->
- AC2-1 Refactor stage (before v3 exists): existing tests pass unchanged, and a Rotterdam DEMO-14b producer rerun with the refactored code gives a shapes file byte-identical to a rerun of the same pinned command on the pre-change commit, both run in this experiment into clean directories.
- AC2-2 Producer equals loader: on the Fells v3 file for the PIER-1 release, the loader's corrected set equals the producer's (full feature ids), and for every corrected building the loader's canonical shell bytes equal the producer's and hash to the stored shell_sha256; mismatches 0.
- AC2-3 Cross-machine shells (X1): the same v3 file bytes, loaded on a second machine with a different OS (the Windows LAN PC, CPU only, the pinned runtime of section 8), reproduce every stored shell_sha256 and load in full; mismatches 0. A fixture with valid facts and one altered shell_sha256 is refused as a whole file before any package file is written.
- AC2-4 Cross-machine producer (X2): the v3 file produced on the second machine from the same pinned inputs is byte-identical to this machine's. Blocking for the claim that world generation is deterministic across machines; on failure section 9 D6 applies.
- AC2-5 Final-edge invariant: every loaded shell has unique final integer positions, passes mesh_closed on index edges, has no zero-area triangle by the exact integer test, and every index-edge component meets DESIGN_G6.md (c) with positive volume. The round-4 coincident-edge fixture, the round-3 one-vertex tetrahedron and the floating prism are refused by the shared assertion function; a grounded two-part v3 shell is admitted through the full v3 path.
- AC2-6 Fact validation: each of these well-formed v3 fixtures (valid header and binding, shell_sha256 set to what the builder produces with validation disabled) is refused with its own reason code: uncovered strip; face outside the outline; two overlapping faces; T-junction; self-intersecting ring; wrong ring orientation; hole outside its exterior; crossing wall heights; roof vertex below base + 2.5 m; Zq out of bounds; flat face with unequal Zq; plane face vertex off its plane beyond 0.1505 m; bool, float or non-finite where an int is required; counts over limits; non-canonical order; unknown builder; base_q off by 1; footprint_sha256 wrong; release_manifest_sha256 wrong; a record with mesh; a lidar-shapes@2 file; a missing version; an unknown version. Positive controls (single, multipart, holes, sloped with welds) load.
- AC2-7 Pendry massing: in the v3 build, for feature f-o3e-default-0000000043, the north-facing outer wall triangles (outward normal y-component > 0.9) whose centroids lie within 15 m of the released footprint's northern extent are sampled every 0.5 m along x across their x range; per sample the highest wall top among triangles spanning it; samples without a wall count as missing; at least 90 % of samples present; the median of (top - released base) is within 1.0 m of 20.2 m. The BENCH-1 M3 script, its sha256 recorded before the first v3 build, gives a length-weighted wall-top error of at most 1.0 m for the head part and at most 1.0 m for the wing outer walls; the BENCH-1 0.5 m bar is reported.
- AC2-8 Status: baseline is the PIER-1 v2 file (sha256 7196a55b...) by full feature id. In the Fells v3 file every record other than ...0597, ...0043, ...1969, ...2101, ...0136, ...0254 has the same status and the same set of gate codes (first token of each reason), except that G6 disappears from ...0129 and ...0599; any other difference fails. Each of the six is corrected, or kept only by G7 or by a gate that also refuses the same building's old-representation shell computed in the same run by the frozen comparison script; each is listed with its reason. In the Rotterdam DEMO-14b v3 rerun, only the changes of DESIGN_G6.md AC7 and AC8 occur.
- AC2-9 Geometry equivalence for previously corrected shells (frozen offline script reading the v2 JSON directly, not the product loader): for each of the 542 v2-corrected ids, the final vertex positions match one-to-one within 1 unit of 0.1 mm per coordinate; triangle counts are equal; the up-facing plans differ by less than 1e-6 m2; roof heights on a 0.25 m sample grid differ by at most 2 mm; and the wall triangles match as unordered position triples within the same 1-unit rule.
- AC2-10 Budgets against the GEN-4 build at <data>/out/gen4 (package = sum of regular file sizes under package/ = 304,564,677 B; build_report tiles: visual 2,208,156 tris, collision 438,320 tris, largest DAE 11,475,812 B), rerun with the command of handoffs/GEN-4-final.md section 3 plus the v3 file, its sha and re-measured roof observations: package at most +1.0 %, visual at most +1.0 %, collision at most +1.0 %, largest DAE at most +5 %, v3 shapes file at most 5,243,559 B. Every metric must be present and nonzero in both builds, and facades, facade scale and order, roof elements and waterfront must be enabled as in GEN-4; a missing or skipped component fails.
- AC2-11 Other buildings: N = the newly corrected set; the neighbourhood = buildings whose PIER-1 released footprint lies within 25 m of a footprint in N, computed and recorded before the v3 build. For every building outside N and the neighbourhood, facade layout and roof element records keyed by feature id have identical key sets and byte-identical canonical JSON, except fields that hash or copy the drawn roof triangles, named in the comparison script before the run. Changed records inside the neighbourhood are listed with their cause.
- AC2-12 Package checks on the staged directory and the zip of the v3 build: run.py check --package with the pinned GEN-4 route and --obstruction exits 0, and its report shows route length > 0, 0 lane hits, 0 route gaps and 0 steps; run.py check --zip exits 0 (naming and references only); content identity is AC2-13.
- AC2-13 Determinism on this machine: two v3 producer runs into clean directories give byte-identical files; two v3 builds give the same package digest (sha256 over the sorted list of relative path and file sha256) and byte-identical zips.
- AC2-14 No shapes and v2 refusal: no-shapes builds (the GEN-4 command without shapes and roof observations; the Rotterdam DEMO-14b command without shapes) give package digests equal to the same commands on the pre-change commit. The pinned PIER-1 v2 file given to build, roof measure, scorecard and render is refused with the retirement message and a nonzero exit, and no package file is created or changed.
- AC2-15 Fail closed: an exception injected into the builder for the second candidate in the producer keeps that building with a reason, emits no facts for it, and leaves other records unchanged; a v3 file with a valid first record and an invalid second is refused whole by the loader, and a pre-existing output directory is left byte-unchanged.
- AC2-16 Cost: wall and CPU time of the whole load_shapes on the Fells v3 file (including check_release and the gate) and of shell_from_facts alone, with shell count and environment; the builder alone at most 30 s CPU on this machine.
- AC2-17 DESIGN_G6.md tests: P and S rows run unchanged. L rows record fail-first evidence on the step-1 tree with v2 mesh fixtures (the old loader accepts them), then become v3 assertion or validation tests with specific reasons. DESIGN_G6.md AC8 (field-scoped diff, with shell in place of mesh) and AC11 (frozen evaluation of unseen buildings) are retained.
- AC2-18 Report only: whether the GEN-4 portal was placed on the Pendry north front and its span (target at least 12.0 m; now 9.73 m).
<!-- AC2-END G6-1 -->

Revised block SHA-256: `314c6d4ab2e5a037f00cc0021282af7ba31ad37a105df31f044e59b01d63215c`. Recompute with
`sed -n '/^<!-- AC2-BEGIN/,/^<!-- AC2-END/p' DESIGN_G6_REGEN.md | sed '1d;$d' | sha256sum`.

Old hash `5bf41f7f...7868` is replaced by the new hash above. Bar-by-bar mapping is in section 10.

## 8. Runtime matrix and experiment plan (CPU only; no GPU, no game, no downloads)
**Runtime matrix** (pinned by `compiler/requirements.lock`; LOCAL-MEASURED on this machine):
- CPython 3.14.10, NumPy 2.5.5, Shapely 2.2.0 with GEOS 3.14.1.
- Machine A: this Linux x86-64 machine.
- Machine B: the Windows x86-64 LAN PC, project-folder environment, CPU only.
- Shells (R-I5) depend only on CPython integer and float semantics. Producer facts and gate verdicts depend on all
  four pins.
- **Precondition:** machine B needs the pinned environment. If it is missing, installing it needs coordinator and owner
  approval. AC2-3 and AC2-4 cannot be skipped (D7).

**Plan.** Each step runs under `nice 19` and the heavy-work lock; outputs go to `<data>/build/tmp/g6regen/`.
1. Step-1 tree: pure refactor of `terrace_mesh` into `level_polygons` and the GEOS stages.
   - Run the fail-first rows (AC2-17, L rows with v2 fixtures).
   - Run AC2-1 (two Rotterdam runs, minutes).
2. Builder, validator, encoder, v3-only loader, render and pin changes; unit tests AC2-5, AC2-6, AC2-15 (synthetic).
3. Fells v3 producer on PIER-1, run 1 (about 23 min, LOCAL-MEASURED from the earlier run), then run 2 for AC2-13.
   - AC2-2, AC2-8, AC2-9, AC2-16.
   - Also the Rotterdam v3 producer (AC2-8).
4. Re-measure roof observations against v3.
5. GEN-4 command with v3, twice (about 2 x 247 s): AC2-7, AC2-10 to AC2-13, AC2-18.
6. No-shapes builds on new and pre-change code, and v2 refusals (AC2-14).
7. Machine B:
   - copy the v3 file and the release;
   - run the loader (AC2-3);
   - run the producer from the same pinned inputs (AC2-4, about 23 min ESTIMATE).
8. Software renders through `load_shapes`. The owner looks in game later.

Total ESTIMATE: about 2.5 h CPU across both machines.

**Later instruction-reader phase.** `o3e-int-shell@1` facts are already a reader-side instruction; the reader runs
the same builder. Still needed:
- a binary encoding;
- a footprint reference by release feature id plus `footprint_sha256`;
- a per-building latency budget (from AC2-16);
- cross-machine producer determinism (AC2-4).

## 9. Stop and drop rules (operational; every fallback decision stays with the owner; finding 9)
- **D1.** One repair round is allowed, counted from the first failing run. If any of AC2-2, AC2-3, AC2-9 or AC2-13
  still fails on any shell after it: stop. The owner chooses among A1, B and dropping G6-1.
- **D2.** If the final Codex check of this revision reports any P1 in support, identity, fact validity or
  determinism: stop, with no implementation. This includes a recurrence of the round-4 edge bug or a new failure in
  these classes. Finding 3 (fact validity) is answered here by V1-V5; the coordinator confirms before
  implementation.
- **D3.** If the Pendry, refitted on PIER-1, is kept by any gate: stop. The owner decides whether the other five
  justify the work.
- **D4.** AC2-7 fails: stop and refer to the owner.
- **D5.** Every AC2-10 miss blocks acceptance. A scope-cut trigger (stop and refer to the owner) fires if any one of
  these holds:
  - package or visual or collision growth over 2.0 %;
  - largest DAE over +10 %;
  - shapes file over 5,243,559 B by more than 10 %.
- **D6.** AC2-3 passes but AC2-4 fails: shells are deterministic given facts, but fact production is not deterministic
  across machines. That conflicts with owner item 5, so the owner decides whether G6-1 may merge with that residual.
- **D7.** Machine B is unavailable or lacks the pinned environment: acceptance is BLOCKED (not passed) until the owner
  approves a project-folder install.

## 10. Changelog against `reviews/G6-1-REVIEW-codex.md`
| # | Finding | Response | Where |
|---|---|---|---|
| 1 P1 | no cross-machine test; GEOS, trig, reductions, ties | ACCEPT. The A2 integer builder takes GEOS, NumPy and libm out of shell bytes; exact canonical encoding and transform; runtime matrix; X1 and X2 two-machine bars; valid-geometry mismatch fixture; reproducibility stays UNPROVEN until AC2-3 and AC2-4 pass | 2.1, 2.4, 8, AC2-3/4 |
| 2 P1 | final-edge invariant unproven | ACCEPT. R-I3 on final integer triples (proof sketch plus assertion); index-edge components; integer zero-area test; embeddedness preconditions V2-V4; shared fixtures for r3/r4 cases plus a positive multipart | 1, 2.3-2.5, AC2-5 |
| 3 P1 | invalid facts give valid shells (re-checked: `:1182-1189` fills gaps with the lowest neighbour, `:1181-1183` gives outside faces no surface, `next(...)` takes the first match) | ACCEPT. Facts are the FINAL partition; exact tiling by edge cancellation and integer areas before building; no gap repair in the builder; G8 minimum on stored effective heights; plane tolerance; specific reason codes; fixtures with builder-produced digests | 2.2, 2.3, AC2-6 |
| 4 P1 | v2 path contradicts item 5 (re-checked: `load_shapes` checks `kind` and `frame`, never `version`, `:1752-1755`) | ACCEPT. v3 only at every entry point; v2, missing, unknown and mixed refused with a message; AC-R11 replaced; fixtures and pins listed; baked zips unaffected; old artefacts need new inputs | R-I6, 2.3 V7, 3, AC2-14 |
| 5 P2 | contract incomplete (re-checked: world `lv` at `:1548`; `seam_tol_m` only in `P_PLANES`, `:85`; global path `:1549-1551`) | ACCEPT. Facts are local and post-weld; frame covers global and dominant; gate-to-geometry table; b_raw kept separately; staircase comparator through the same path | 2.1, 2.2, 2.6 |
| 6 P2 | identity, provenance, commit (re-checked: the adapter `Release` never calls `check_release`) | ACCEPT. Manifest digest via `check_release`; `footprint_sha256`; exact `base_q`; mandatory pin; sidecar untrusted; lock, fsync, rename; build refusal before writes | 2.7, AC2-15 |
| 7 P2 | inventory and render bypass (re-checked: `:2058` reads `r["mesh"]`) | ACCEPT. Full table; render through `load_shapes`; package checks distinguished from fact checks | 3 |
| 8 P2 | false passes and unrunnable bars | ACCEPT. Revised hashed block. R1 is pure refactor with a pinned two-run baseline. R2 compares canonical bytes plus the id set. R3 is split into AC2-5/6. R4 is fully specified with coverage. R5 has frozen ids and gate codes, and Rotterdam is reconciled with DESIGN_G6 AC7/8. R7 is pinned, nonzero and complete. R8 has a frozen predicate and key sets. R9 is on staged outputs with explicit counts. R10 uses a sorted digest plus zip bytes. R11 is replaced. R12 injects failures. R13 times the whole path. R14 is ported honestly. Second producer run added | 7.2, 8 |
| 9 P2 | drop rules not operational | ACCEPT. D1-D7 with counted repair round, a stop gate on P1, per-metric thresholds, and owner decisions | 9 |
| 10 P3 | scope and evidence claims | PARTLY. Claims are now scoped to artefact and release; 0.1127 m2 attribution and 20.6 m are UNPROVEN; the size estimate has no upper bound; the cost is a HYPOTHESIS. REBUT the total: 5,186.1 + 4,430.2 + 2,928.5 + 2,206.7 + 1,627.8 + 1,574.4 = 17,953.7 m2 (LOCAL-MEASURED from `pier1_scope.json`), not 17,005 | 0, 5 |

Bar mapping from the old block to the new one:
- R1 -> AC2-1;
- R2 -> AC2-2 (plus AC2-3 and AC2-4);
- R3 -> AC2-5 and AC2-6;
- R4 -> AC2-7;
- R5 -> AC2-8 and AC2-9;
- R6 -> AC2-18;
- R7 -> AC2-10;
- R8 -> AC2-11;
- R9 -> AC2-12;
- R10 -> AC2-13;
- R11 -> AC2-14 (redefined);
- R12 -> AC2-15;
- R13 -> AC2-16;
- R14 -> AC2-17.

## 11. Open questions for the owner
1. Approve installing the pinned environment in a project folder on the Windows LAN PC, CPU only, for AC2-3 and
   AC2-4?
2. If X2 fails (D6), may shells merge with "deterministic given facts", or must producer determinism come first?
3. 0689 stays kept under S1. Admitting it needs the S2 decision recorded in DESIGN_G6.md.
4. Is the GEN-4 portal (AC2-18) part of success, or report only (as proposed)?
5. Accept `w` = 4 mm, given that the Pendry estimate of 3.45 mm was seen first (DESIGN_G6.md section 9)?
