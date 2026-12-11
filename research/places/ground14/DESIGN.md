# GROUND-14: root cause and design for the flared-ramp wedge wall material (investigation only, nothing built)

Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS. Sources read: AGENTS.md, research/places/ground13/REVIEW.md,
handoffs/GROUND-12-*.md and GROUND-13-1/2.md, compiler/ownership_exact.py, compiler/pipeline.py (claims), compiler/real/kerb_osm.py (walls(), _quads,
_left_of, uncovered_pieces, _trim_touching), compiler/real/scene_osm.py (_kerb_emit), compiler/real/scene.py (_add), compiler/products.py (glb),
compiler/real/materials.py, compiler/adapters/beamng/{release,build,road}.py, tools/remap_ids.py. No builds run.

## 1. Root invariant

I-OWN (LOCAL-MEASURED by reading the gate; the claim rule is recorded in the pipeline's ownership stage as "every feature"):
the exact gate's unit of ownership is the FEATURE. `pipeline.run_ownership` makes one Claim per feature; `_box_pairs` keeps only pairs with
`owner[a] != owner[b]`. Coincidence inside one feature is invisible to the gate; across two features, steep (wall) triangles that are parallel within
alpha = 1.79 deg, same facing, and closer than T = 50 mm (coincide_mm, plus the 1 mm quantisation) are DOUBLE_OWNERSHIP, back-to-back is ALLOWED by default.

Consequence (DEDUCED from I-OWN + GROUND-13-1 measurement): a continuous collinear kerb-line chain (a wall, then the next wall meeting it at a
shared vertex) is safe only while it stays inside one feature. The moment a cut through the chain separates two features, the join is a
quantisation sliver (each feature quantises its own join vertices micrometres apart) with a top-height difference that can be below T (measured 49 mm
between wedge top and neighbour). GROUND-13's own measurement says the 53 pairs were END-TO-END joins, not overlaps (no collinear ordinary wall within
80 mm / 3 deg of any of 1271 wedge edges). So the review's "overlap clipping" model of the problem was wrong from the start, and every heuristic built on it
(2 mm filter, clipping, 1 mm pull-back) treats a symptom. The baseline (level 25/27) is gate-clean because the wedge is in the same feature as its neighbours.

Why a split wall is structurally fragile: (a) the gate threshold (50 mm, 1.79 deg, per-feature quantisation) is a property of the validator, the filter
is a property of the compiler, and they must agree to the micrometre; (b) every cut needs a gap or a >T step to be safe, so geometry must be altered (the
1 mm pull-back opens a crack at an I-SEAM); (c) clipping edits segments, so facing (`_left_of` keys on the lattice edge), nonlinear height (endpoint
resampling) and stable ids all become dependent on the clip; (d) it is order- and tolerance-sensitive (P2 findings 3, 4). The material of a face is a
VISUAL property and should not decide the ownership partition. The defect to fix is "wedge faces are drawn in kerb_stone/kerb_step look", not "wedge faces
belong to the wrong owner".

## 2. Owners, readers, writers (LOCAL-MEASURED, read)

| Item | Role |
|---|---|
| `KerbField.walls()` (kerb_osm.py ~L825-990) | writer: per way `out[k]` ordinary (+ in baseline wedge appended via `A, Bv, own` concat), `ret[ramp key]` returned walls, step walls (GROUND-12), wedge (GROUND-13 branch `wedge{}`) |
| `_quads` / `_left_of` | facing from lattice-keyed directed carriageway edges; triangle order = all first halves then all second halves of the quads |
| `SceneBuilder._kerb_emit` (scene_osm.py L619) | writer: one feature per way `way/<id>#kerb` material kerb_stone; one per ramp `<ramp>#kerb` material paved when flared; attrs ints only (`_add` rejects floats) |
| `scene.py _add` | stores v, t, attrs unchanged (no weld/reorder here) |
| `pipeline.run_ownership` | reader: one Claim per feature, gate runs on shipped quanta |
| `products.py` glb writer, `materials.materials_doc` | one primitive per feature, ONE material per feature (assignments row); so a per-triangle material needs either a release schema change or a side channel |
| `Release.visual_meshes` | reader: yields per feature `material = material_of[fid]`; attributes are not in it, but `rel.features()["features"]` (already read in build()) has every attribute |
| `build._add_feature_visual` | reader: selects up-facing vs not; `rl.wall_parts` gives class `kerb` walls the stepped kerb look unless the material is paving_block (GROUND-11 guard); this is where the dark strip comes from (HYPOTHESIS about the game colour; LOCAL-MEASURED that the wedge sits in the kerb_stone feature) |
| `tools/remap_ids.py` | reader: re-keys by external key + class; a retired key referenced structurally makes it exit (GROUND-13 retired `way/1451448533#kerb`) |
| collision | unaffected by material (physical either way) |

## 3. Designs

Common acceptance (all): real exact gate status OK; default-off (ramp_shape != flared) byte-identical release; two builds `diff -rq` empty; remap_ids
passes for the shipped id-keyed documents; wedge wall facing and heights unchanged.

### D1c (recommended): one owner, material split by a triangle range recorded as attributes, applied in the build
Keep the wedge geometry exactly where baseline has it (inside the per-way kerb feature, ONE claim, so I-OWN is satisfied by construction and the
latent same-feature overlap stays exempt as at level 25/27). Make the compiler emit the wedge quads as a separate block AFTER the ordinary quads of the
feature (separate `_quads` call, concatenated) and record two integer attributes `wedge_tri_from`, `wedge_tri_count` (kerb_osm). The build reads them
from `rel.features()["features"]` by feature id and, for that triangle range only, uses the walk material (the same `paved` -> paving_block the ramp
feature uses) instead of kerb_stone / the kerb_step look. Visual only, a swap; collision unchanged.
- Exact gate: geometry identical to level 27 (as a set), same features, same owners, so the gate result equals level 27 (DEDUCED; verify by comparing ownership reports). Nothing to clip, so no new coincidence.
- Default-off: attributes and the block split emitted only when `self.flared`; non-flared byte-identical.
- Determinism: triangle order is a fixed function of sorted keys; no tolerances.
- Stable ids / remap_ids: no feature added, retired or renamed (unlike GROUND-12/13 which shift 2,451 serial ids). Ids of level 27 stay.
- Facing: untouched (same `_left_of` on the original lattice edges). Nonlinear heights: untouched (no resampling).
- Cost: touches the compiler emit (small) and the build material choice (small); NO release schema change (attributes are generic int attrs).
- Failure cases: (1) triangle order is changed between emission and the build (glb writer / any later stage re-sorts triangles): then the range paints wrong
  faces. HYPOTHESIS that order is preserved (products.py writes the feature's triangle array as one index buffer, scene._add copies it); mitigated by a
  fail-closed build check: every triangle in the range must be vertical (|nz| < 0.1) and the range must lie within the feature, else raise (not silent). Add a
  test that runs emit -> products.visual glb -> Release.visual_meshes and asserts the range triangles equal the wedge quads. (2) a later stage merges or
  splits kerb features (ramp_merge renames ramp keys, not way kerb features): the range is per feature, so unaffected. (3) the wedge and an ordinary wall
  partly coincide with different materials: z-fight. GROUND-13 measured no collinear ordinary wall within 80 mm / 3 deg of the 1271 wedge edges, so
  DEDUCED negligible; check by a measurement (below). (4) `rl.wall_parts` u/v for the kerb_step look must exclude the range (it receives only the
  non-range triangles).
- Size (ESTIMATE): kerb_osm.py ~25 lines changed; scene_osm.py ~6; build.py ~20; tests ~90; revert of the GROUND-13 helpers (~80 lines out).

### D1r: per-triangle material in the release (materials.json per-primitive, glb two primitives per feature)
Principled but a release-format change (products.py, materials_doc, Release.visual_meshes, checks, schema_version bump, default-off byte identity via
version gating). ESTIMATE 200-350 lines plus format-spec edits that AGENTS.md puts under owner/coordinator control. Gate: unaffected (still one claim).
Rejected for now; it is the natural follow-up if more per-face materials are wanted.

### D2: single authoritative wall per kerb-line segment (flare declares the wall, ordinary walls generated from one segment list)
Needs a normalised kerb-line graph: collinear chains merged with 1D union and a height profile per merged run, then ONE owner per run. It removes true
overlaps but does nothing about the real failure (end-to-end joins across features) unless the cut lands in a feature boundary that carries a >T height step
or a gap, which kerb geometry does not guarantee. To work it must make the whole chain one feature, which is D1's ownership with extra geometry edits
(re-sampled heights on nonlinear edges, new serial ids). Rejected: more change for the same ownership outcome.

### D3: ordinary kerb walls beside flares to walk material (owner option c)
Feature granularity is per way, so "beside flares" either paints the entire way (whole streets lose the kerb_step look: a large visual regression) or splits the
way's feature, which re-creates the cross-feature chain cut of I-OWN (transitive: moving a wall out of a chain cuts the chain at the next join,
so closure runs along the whole street). Rejected.

### D4: keep GROUND-13 and patch the six findings
Second repair round on related findings, and the findings are symptoms of the wrong model (overlap vs end-to-end). The 2 mm filter would have to become a
gate mirror (50 mm, 1.79 deg, per-feature quantisation), pull-back becomes a geometric edit at every I-SEAM, facing must be inherited per clipped piece,
nonlinear heights need endpoint-exact clipping. Rejected by AGENTS.md (stop patching, redesign).

Summary table (gate / default-off / determinism / ids / facing / nonlinear heights / test fit): D1c yes/yes/yes/stable/untouched/untouched/easy; D1r
yes/needs version gate/yes/stable/untouched/untouched/medium; D2 partial/yes/yes/shifts/edited/edited/hard; D3 fails or large regression; D4 fragile/yes/yes/shifts/edited/edited/hard.

## 4. Prototype sketch (pseudocode, no repo edits)

```
# kerb_osm.walls(), flared branch
wedge = {}   # owner way key -> (A, B, zb_a, zb_b, zt_a, zt_b) lists, same arrays as baseline (fa, fb, fo, fza, fzb, fta, ftb)
for k in sorted(set(own)):
    v1, t1 = _quads(ordinary edges of k, ...)                     # ordinary block
    v2, t2 = _quads(wedge edges of k, ..., facing=_left_of(..c_directed))   # same facing function and lattice edges as baseline
    n_ord = len(t1)
    V = concat(v1, v2); T = concat(t1, t2 + len(v1))              # wedge block = triangles [n_ord, n_ord + len(t2))
    out[k] = (V, T, length, h50, wedge_from=n_ord, wedge_count=len(t2))       # 0, 0 when not flared (attrs omitted: default-off identical)
# scene_osm._kerb_emit: if wedge_count: attrs["wedge_tri_from"] = n; attrs["wedge_tri_count"] = c   (ints)
# build(): wedge_rng = {f["feature_id"]: (from, count)} from feats["features"] attributes
# _add_feature_visual(..., wedge=rng):
#    tris = T if rng is None else T (split) : T_w = T[from:from+count], T_o = rest
#    assert all vertical(T_w) else raise BuildError (fail-closed)
#    draw T_w with the ramp's walk material (paved -> paving_block), no wall_parts; draw T_o as today
```

## 5. Acceptance tests (measurable)

1. Fail-first: a fixture whose flared wedge shares a join with a collinear ordinary wall at 49 mm height difference; with the GROUND-12/13 style two-feature
   emission the REAL gate (ownership_exact.validate with Claims built from walls() output through scene emission, see compiler/tests/test_ownership_exact.py
   for the Claim/frame pattern) reports DOUBLE_OWNERSHIP; with D1c it reports OK. Fixture passes through walls() + `_kerb_emit` + products + the real gate.
2. Regression: wedge triangles carry the walk material and ordinary walls keep kerb_stone (assert via the build's material choice, not a helper).
3. Order test: emit -> glb -> Release.visual_meshes; range triangles are exactly the wedge quads; corruption of order is detected (fail-closed check fires).
4. Chain at the level 28 region (after pause): gate OK, `diff -rq` two builds empty, release vs level 27 differs only in the two attributes and triangle order of the 83+ kerb features
   (geometry set equal), default-off compile byte-identical to HEAD, remap_ids level 27 -> new passes with zero ids shifted (ESTIMATE; verify).
5. Overlap measurement for failure case (3): count wedge triangles with any ordinary-wall triangle within 50 mm and same facing; expect 0 (GROUND-13 saw no collinear wall within 80 mm).
6. Render ramps 08, 09, 10: wedge no longer dark (game check is the owner's).

## 6. Recommendation and owner decisions

Recommend D1c; revert the uncommitted GROUND-13 code in compiler/real/kerb_osm.py (uncovered_pieces, _trim_touching, walls() wedge branch) and the
WedgeOverlap tests in compiler/tests/test_ground9.py, keeping the GROUND-12 step_wall. Decisions for the owner: (a) accept that coincident wedge/ordinary
geometry stays as at level 25/27 (a latent same-feature duplicate, none measured), so option A's "drop where covered" is replaced by "paint the wedge walk
material in place"; (b) accept an additive build-side swap keyed on two feature attributes instead of a release schema change (D1r later if wanted);
(c) approve a compute window for the level 28 chain and the overlap measurement.
Paths: research/places/ground14/DESIGN.md, handoffs/GROUND-14-final.md; code to touch later: compiler/real/kerb_osm.py, compiler/real/scene_osm.py, compiler/adapters/beamng/build.py, compiler/tests/test_ground9.py.
