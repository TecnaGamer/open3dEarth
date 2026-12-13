# EDIT-6 design addendum: footprint ops with recompute-and-certify

Task EDIT-6 (implementation agent). Builds on `research/places/edit5/DESIGN.md` Part 1. Claims are labelled
LOCAL-MEASURED, DEDUCED or HYPOTHESIS. No coordinates are given anywhere in this file.

## 1. What was built
- `compiler/ops/certify.py` (new): influence set and certificate. `compiler/ops/cli_footprint.py` (new): op builders,
  atomic append, source-side preview and the CLI commands; this is the module `api.py` imports (`add_op`, `replace_op`,
  `delete_op`, `validate_op`, `append_op`, `preview`, `register(sub)`).
- `schema.py`: ops `building.add / replace / delete`, exact integer polygon validation (no floats), canonical ring form,
  `neighbours: report|allow`, switch `FOOTPRINT_ENABLED` (True). `bind.py`: `building.add` binding by explicit `ekey`
  (new building id waits for stable-id item 16b). `merge.py`: footprint pre-checks, simulation of the edited records, the
  certify call and the report entry `certificate`.
- Authoritative mechanism: the edited release IS the ordinary compile of the edited source records (no second code
  path; a test asserts the footprint modules import no meshing or terrain code). The gate only compares the output of two
  ordinary builds (B0 baseline, B1 edited).

## 2. Gate (all exact, no tolerance)
Influence = E (old and new polygons) + K (buildings in the transitive contact cluster, both versions) + C (2 m drape cells
touching E or K, dilated 2 cells) + T (terrain tiles meeting C).
- C1: a feature present in only one release must have every triangle inside C.
- C2: an unchanged feature must be bit-equal (attribute-only changes need a vertex in C).
- C3: terrain only in T; buildings only in K (of the building input's source); other classes: the exact triangle-multiset difference (winding kept, bytes
  compared) must lie in C.
- C0 (identity, class, domain) and C5 (encoded order outside C): section 5c.
Any violation fails closed with OPS_LOCALITY_VIOLATION naming the feature. Layers with no footprint ops keep the old
neighbour invariant.
Other refusals: OPS_FOOTPRINT_OVERLAP (interior overlap of another building, unless `neighbours: allow`),
OPS_OVERLAPS_ROAD (road or water candidate overlap, same switch), OPS_NOT_REALISED, OPS_BAD_GEOMETRY (invalid or below minimum
area), OPS_CONFLICT (two ops within contact distance). Touching neighbours are reported in `certificate.neighbours`.
Overlap is the exact positive-area interior overlap (section 5b): there is no inset and no tolerance.

## 3. P0 influence radius (LOCAL-MEASURED, public window, 41 builds, no coordinates)
Categories: free, tile edge, concave, near building, near road, over building, over road, move, delete.
- Terrain, tree, kerb, road, footway, centreline in all non-road-overlap categories: every changed triangle within 1.86 m
  of the edit (maximum 1.856 m, delete), i.e. 0 to 1 cells. No terrain tile beyond the two tiles touching the edit changed.
  No change reached a non-adjacent tile.
- Buildings: changed neighbour buildings are exactly those in the touching/overlap chain (cluster K); distances to the edit up to 23 m
  are whole-building re-clean effects inside K, which the gate covers by membership, not distance.
- Over a road (refused by default): terrain up to 4.67 m (2 cells) and two footway (ramp) features changed 325 m and 463 m from the edit.
  That is a NON-LOCAL effect (ramp merge across the road network).
Conclusion: radius is bounded (at most 2 cells, R_CELLS=2 chosen) for every case the gate accepts; the road-overlap case is
unbounded. This is the fallback (F) case: road/water overlap is refused unless `neighbours: allow`, and even with allow the
gate fails closed on the far footway change. No GEOS ordering non-locality was observed outside that case. Contact distance
stays 50 mm toy / 120 mm real (max(2 eps, weld, touch) + reach 0).

## 4. Deviations from the design
- T comes from the dilated cells, so FP3's "neighbour tile not in T" became "in T but byte-equal".
- FP13 uses a same-polygon replace (provenance differs) instead of add then delete; a same-polygon replace also re-triangulates
  the one tile under it (integer-mm ring vs 1e-9 degree source), which the certificate lists as a neighbour.

## 5. Failure cases covered
Partial append (atomic write), stale or reused target (OPS_STALE / orphan), duplicate ekey, invalid ring, ops within contact,
dropped building (OPS_NOT_REALISED), deleted building still present, planted far-away one-bit, duplicate-triangle and
extra-record changes (tests TestPlantedViolations).

## 5b. Review round 2 (CHANGES-REQUIRED, REVIEW.md): root cause and what replaced what
Root cause of P1-1/2/3 and P2-1/2: the first gate was a collection of float predicates and partial comparators (triangles only, a
1 mm inset, a 1 mm buffer, 1e-9 extents, the attribute subset the Milestone A invariant used), each correct for its own case and
open for the next. Round 2 replaces them by ONE exact kernel and ONE comparator (nothing is patched case by case):
- compiler/ops/exact.py (new): rational (Fraction, mm) predicates for contact distance, interior overlap, closed cell/polygon
  meeting, and exact grid indices of float64 coordinates. The float geometry is only a certified bracket (float error below
  1e-8 m, margin 1e-6 m): outside the band it is trusted, inside the band the rational answer decides. No inset, no buffer, no epsilon extent.
- certify.py: grid and tiles in integer mm (ceil extent); cluster K from exact contact over the old AND the new source polygons; C from exact
  closed-square meets; the comparator covers EVERY field the release encodes (FIELDS: source_id, kind, assertions, attrs with floats by hex,
  full provenance record, lines, fp, vertices, triangles; relations as records) and three geometry primitives (triangles, polyline segments,
  vertices) that must each lie in C (a primitive on a grid line needs both cells; a point needs one containing cell). A centreline has no triangles
  and is now compared by segment: the 275-segment road-overlap case with `neighbours: allow` is REFUSED (OPS_LOCALITY_VIOLATION, naming the centreline).
- merge.py: the overlap policy (building, road, water, pier) is the exact interior overlap, however small: an add overlapping a source building by
  less than 1 mm is refused under the default policy, a gap of less than 1 mm is a reported neighbour; minimum area is exact integer mm2; ops within
  contact are an exact conflict; generated-key duplicates are checked for building adds too; the report lists unchanged cluster neighbours (touching
  flagged, exact) and unchanged candidates within contact.
Consequence for users (owner decision to confirm): a footprint can only TOUCH a neighbour exactly if its integer-mm vertices coincide with the source
vertices; OSM coordinates are 1e-9 degrees, so a drawn footprint next to a neighbour either overlaps it by a sub-millimetre sliver (refused unless
`neighbours: allow`) or leaves a gap (reported as a neighbour within contact). The editor should snap to the neighbour's exact vertex or offer `allow`.

### P0 re-validated against the implemented gate (LOCAL-MEASURED; recounted in round 3 from the per-case log, 41 builds)
The 41 P0 builds were re-run with the round-3 certify code (identity, all fields, order, all primitives, relations) and the smallest R_CELLS (0..4) that
certifies each was found. The locality check was called directly on every case, so the policy outcome is stated separately:
- Accepted by the DEFAULT policy (no `neighbours: allow`): free 6, tile edge 4, concave 3, near building 4, near road 3, delete 10, move 6 = 36 builds,
  all certify at R=0.
- Need `neighbours: allow` (overlap of a building or road): over building 2 (one R=0, one R=1), over road 3 (one R=0; two never certify up to R=4 because
  they change footway ramps hundreds of metres away, a non-local effect: refused).
- Totals: R=0 38 builds, R=1 1 build, never 2 builds (38 + 1 + 2 = 41). The earlier "37 at R=0" was a miscount (the detailed bins were right). No C5-order
  violation occurred in any of the 41 real builds, i.e. the order check does not reject the real pipeline's local re-meshes.
R_CELLS=2 keeps one cell of margin over the largest need among accepted cases; the sample is small and the gate, not the radius, guarantees safety.

### EDIT-7 finding: TERMS_LICENCE_MISMATCH on `ops apply` (diagnosed)
Root cause: compiler/real/scene.py combine_prov builds a licence expression from `{base.licence_id} | {extra.licence_id}` and treats an already combined
licence ("CC-BY-4.0 AND ODbL-1.0", which every building with DTM/lidar contributions carries) as ONE atom. The ops step combines a second time
with the ops licence (ODbL-1.0), producing "... AND ODbL-1.0 AND ODbL-1.0"; terms.check_provenance compares with the DISTINCT set of the terms records
and refuses it. Default builds combine once, so only edited buildings hit it. Fix in ops code (merge.py `_add`): the licence of an edited feature is
normalised to a sorted set. The general root cause lives in compiler/real (combine_prov should split composite licences): reported, not changed there.

## 5c. Review round 3 (CHANGES-REQUIRED, REVIEW2.md): root cause and what replaced what
Root cause of both P1s: the comparator did not compare records under their RELEASE IDENTITY (source_id, external key) nor in their ENCODED ORDER. It
keyed features by (class, key) in a dict (the last of two equal keys hid the first), exempted every record with a target's bare key, resolved relation
endpoints by bare key, and reduced geometry to multisets (a pure reorder of far vertices or triangles, or a reorder next to a local change, was invisible).
One redesign of the comparator (certify.py) replaces all of that; nothing is patched per case:
- Identity: `index_scene` indexes every scene by (source_id, key); a repeated full identity is refused BEFORE indexing (C0-identity). The class is a compared
  field (C0-class when it changes). Targets are full identities (a bare string is a TypeError); merge builds them from the building input's source_id and the
  tree features. Relation endpoints are (source_id, key) and resolve by that identity; an endpoint in neither scene fails closed (C4). `Influence.bsrc` scopes
  K to buildings of the building input; merge passes the raw feature lists, never a (class, key) dictionary.
- Order: `ordered_far` pins, for every changed non-target feature, the far vertices in array order and the far triangles in array order (resolved xyz and the
  far-vertex ordinal of each index, so shared versus coincident-but-distinct vertices are part of it). Rows inside C may appear, vanish or move among the far
  rows: a local re-mesh interleaves with far rows in real tiles (LOCAL-MEASURED on the toy tile: every other triangle row), so pinning run positions was
  refused by a real build and was dropped. C5-order is a violation when the far subsequence differs. Fixtures: pure reorder, reorder plus an admissible local
  change (polyline and mesh), vertex array permuted with indices remapped, coincident-vertex index swap. Residual (DEDUCED): a far row's absolute index
  shifts when local rows change in number; wedge attributes that refer to triangle ranges are in `attrs`, whose changes are only admissible in K and T features.
- Numeric domain (exact.py): every coordinate finite float64 metres with |v| <= 1e8 m (DOMAIN_M); inside it a float mm value is within 1.1e-5 mm of the exact
  rational, a hundredth of the 1e-3 mm candidate margin. Outside it: DomainError, turned into OPS_BAD_GEOMETRY (source, candidate or op polygon) or C0-domain
  (a non-finite or oversize scene vertex anywhere, targets and identical input arrays included; no diagnostic geometry is built from it).
- Exact final decisions, conservative candidates: no GEOS distance, buffer or predicate decides anything any more. within / touches / overlap use a float
  bounding-box filter widened by the margin (a superset inside the domain) and then rational arithmetic; cell membership is rational `meets_box` for every
  candidate cell (the old buffered bracket is gone); the cluster and candidate queries use STRtree ENVELOPE queries only; the grid index tolerance is derived from
  the float rounding bound instead of a constant. A test makes shapely.distance / buffer / intersects / dwithin / contains raise and spies that no STRtree
  predicate is used.
- Degenerate input: constructors drop consecutive repeated vertices (the closed region is unchanged) and `_one_way` skips a zero-length edge, so a repeated
  vertex or zero-length edge cannot divide by zero. The polygon extraction of a source or candidate geometry (`as_x`) is the builder's policy
  (scene_osm.clean_footprints: Polygon parts with positive area, nested collections flattened; lines and points own no area), so a clipped multipolygon with a
  touching line part no longer raises.

## 5d. Review round 4 (CHANGES-REQUIRED, REVIEW3.md): root cause and what replaced what
Root cause (DEDUCED): the comparator compared index-encoded output (vertex and triangle indices, wedge row ranges) with local masking, so a change that kept the
masked indices equal but changed far content certified. Replaced, not patched: the outside-C comparison is INDEX FREE (`certify.canonical_far`).
- Triangle = its 3 coordinate triples (as encoded) plus the wedge flag of THAT triangle (the wedge row range is dereferenced to a per-triangle flag; a malformed range is C0-wedge). Sharing of vertices = first-appearance labels over the triangles kept. A triangle is skipped only if wholly in C; one that merely touches C still counts for its far parts. Local vertex references are no longer collapsed.
- Polyline = far vertex sequence plus ordered far segments (coordinate pairs). Excursion swaps and far reorders are C5-order.
- Relations: no location is recorded, so no reading of "near" can prove a crossing local. ANY relation record that appears, vanishes or changes is C4 (fail closed). Real P0 cases all have equal relations (41/41).
- Targets carry explicit full identity from the producer side: building (building source, key); existing tree (veg_obs source, key); layer-created tree (ops input source, key, `Ctx.tree_new`). Missing veg source is OPS_NOT_ENABLED. No scene-map inference.
- P2: `as_x` keeps a part iff its exact rational area is positive (ring-order independent).
Residuals (stated, none lets an outside change certify): R04 (far wedge flag in the order token) and R06 (segment token) mutants survive; argued redundant (flag change is already a far row diff; segment reorder already changes the far vertex sequence), not proven. The float-area fixture mocks GEOS area to 0 (no natural valid example found).
Validation (LOCAL-MEASURED): 194 tests pass (test_footprint 92, test_ops, test_ui1); 12 new mutants R01-R12, 10 killed first run, R02 killed after a new test, R04 R06 argued; P0 41 builds: 38 at R=0, 1 at R=1, 2 never, relations equal in all, no C5.

## 5e. Shelving outcome (after REVIEW4, CHANGES-REQUIRED)
Footprint ops (building.add, replace, delete) are SHELVED: no further patching (four reviews, one root cause: a hand model of the encoding). The full implementation and patch are in research/places/edit6/deferred/ (README there). Live tree restored to height, levels, roof colour, tree and attribute ops: schema.py, bind.py, test_ops.py are the HEAD versions; merge.py is HEAD plus the licence-set normalisation (TERMS_LICENCE_MISMATCH); certify.py, exact.py, cli_footprint.py and test_footprint.py are removed from the live tree. UI keeps the footprint button disabled with a 'shelved (deferred)' message; api.py and the UI-1 cli migration are kept. Verification: see handoffs/EDIT-6-final.md.

## 6. Residuals
- P0 sample is small (41 builds, 1 region window); the 2-cell radius is DEDUCED safe from the maximum plus margin and
  enforced by the gate anyway (a larger effect is refused, not accepted).
- Over-road adds are refused; supporting them needs a ramp-network locality proof (not attempted).
- New building ids need stable-id work 16b (`ekey` required meanwhile).
- Building footprints with holes are validated and canonicalised but only lightly exercised in builds.
