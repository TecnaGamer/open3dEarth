# TERRAIN-5 REDESIGN: terrain.sculpt, exact-by-construction scope (designer note, written before code)

Owner decision (question UI): REASSESS with an exact-by-construction scope. Trigger: AGENTS.md "second substantive repair round on related
findings => root-cause reassessment". Rounds: TERRAIN-2 review (7 findings) -> TERRAIN-3 repair -> TERRAIN-4 review (7 findings, 4 HIGH). Labels:
DEDUCED unless stated.

## 1. Why the repair rounds did not converge (root cause, not symptoms)
Both reviews are the same defect seen from different sides: **the gate certified a POLICY ("changed things lie within a margin, buildings may hop one
wall, height-derived fields may follow moved vertices"), and a policy has to model how the compiler derives things.** Every exemption is a hand-written
model of the compiler (EDIT-6 lesson: four reviews lost to a hand-written model of the encoding):
- non-ground features: "nearest vertex within margin" / one wall hop (review 6: building way/295068253 eligible at 83 m; interior hop edges);
- HEIGHT_DERIVED blanket exemption: one moved vertex lets arbitrary change to two aggregate fields ride along;
- GLB decode that "reads what the writer writes" (byteStride, feature_id) = the same modelling error in the decoder;
- structure coverage "assumed from the region box" = a model of what the acquisition query returned;
- the private-zone verdict lived inside the cached scene builder = a model of "the scene is rebuilt every compile".
Four of the seven new findings (1, 2, 3, 6) are the verifier, or an input to it, GUESSING instead of OBSERVING.

## 2. Root invariant (E, "exactness")
> The released bytes of a sculpted compile differ from the released bytes of the layer-free compile of the same region ONLY by
> (a) the z of ground-class vertices that lie inside the stroke reach, and (b) a closed, compiler-declared set of height-derived metadata fields on
> ground-class features that own at least one such vertex. Every other decoded record of every product is EQUAL.

Equal means: after a STRICT decode (anything the decoder does not understand is a refusal, not a skip), the canonical records are identical. There is
no allowed set for non-ground features at all: a non-ground feature is either bit-identical or the compile is refused (fail closed, no override).

### The ONE authoritative mechanism
`release_diff.verify(baseline_release, staged_release, ...)`, called by `compile_region` on staged products BEFORE `commit_generation` (as TERRAIN-3).
It REPLACES: the non-ground dependency policy and wall-hop in `sculpt.locality_violations`; the `HEIGHT_DERIVED` prefix/blanket exemption; the
scene-level twin `Ctx._collect_sculpt` (a second, weaker verdict that needed a second baseline scene build; deleted, so the baseline is built once, by
the gate, AFTER the cheap planner checks: finding 5). The verifier never derives expected values and never reads compiler internals; it compares two
observations and a closed whitelist.

### Whitelist of allowed differences (the entire policy)
| what | allowed iff | how checked |
|---|---|---|
| vertex z of a GROUND class (terrain, road, footway, kerb, road_centerline) in features / GLB / collision | the vertex lies within support+margin; x,y moved <= bound; vertex count, triangle indices, all other vertex data equal | per vertex, per artefact, both endpoints (as TERRAIN-3) |
| `assertions` kinds of a ground feature | the feature owns >= 1 moved vertex; assertion NAMES identical, only kinds may change | decoded lists |
| attributes in `terrain.HEIGHT_DERIVED` (z_inferred_permille, z_shore_lift_max_mm, kerb_raised_vertex_permille, kerb_raise_max_mm) | feature owns >= 1 moved vertex AND the change obeys the bound its declared RULE implies (see 3) | numeric |
| tile seams | a seam closed in the baseline stays closed in EACH of features, GLB, collision | per-artefact coincident-vertex groups |
| everything else, every non-ground feature, every metadata field, every product header/frame/asset table | equal | strict decoders |

## 3. Candidate evaluation: compiler-declared derived-attribute registry, with recompute from the sculpted Field
Evaluated and REJECTED for v1 for buildings (and trees/instances, shore/quay classes): re-deriving a building's base height or an instance anchor from the
sculpted Field in the verifier means re-implementing `_plan_building_no` (base rule ladder, lattice, slope raise, water-level rules) and tree anchoring:
exactly the hand-written compiler model that failed four reviews. A "recompute rule the verifier re-runs" is only exact if it IS the compiler's code
(then the verifier calls the compiler: a second compile, which is what the baseline gate already is) or a re-implementation (then it is a model).
So v1 refuses by observation: a stroke whose reach changes ANY non-ground byte is refused. This is not a pre-check on distance; it is the real outcome
(a building whose base does not read a changed node stays identical and is accepted).
For the four height-derived metadata fields of GROUND features the compiler DECLARES a rule (registry `terrain.HEIGHT_DERIVED`, next to the producers):
- `share`  (permille of the feature's vertices: z_inferred_permille, kerb_raised_vertex_permille): |delta| <= ceil(1000*m/n) + 1 where m = moved vertices of the feature and n = its vertices (one vertex can change a share by at most 1/n);
- `max_lipschitz` (a maximum over per-vertex terms that each move by at most the vertex's height change: z_shore_lift_max_mm, kerb_raise_max_mm): |delta| <= D + 1 mm where D = largest |z move| of the feature's vertices (a max of terms that each move <= D moves <= D).
These bounds are sound GIVEN the declaration; the declaration is a trust point in the compiler registry (a unit test registers every `z_*` / `kerb_*` attribute that the Fells and toy builds emit, and a test that an undeclared attribute change is refused). Anything else on the feature that changes is refused.
Consequence (honest): a stroke over a road-grading window, a kerb deficit read, or any term the declaration does not bound is refused rather than proven.

## 4. What v1 sculpting can and cannot do
CAN: reshape terrain tiles and ground-class draped surfaces (roads, footways, kerbs, centrelines) on flat open ground, plazas, fields, lawns, where no
building, tree, instance, quay/shore, bridge or other non-ground feature changes a byte, and no structure is within the clearance. Preview is the same evaluator.
CANNOT (refused at the gate, nothing published): any stroke whose result moves a building base, roof, tree/asset anchor, shore/quay surface, bridge or other
non-ground feature; strokes in regions whose structure coverage cannot be proven; strokes meeting a private zone; mixed layers; corridor_v1; adaptive
terrain. Widening later = a compiler-declared dependency registry (feature class -> ground footprint -> compiler-emitted recompute hook), NOT more verifier policy.

## 5. Failure cases (and where each is closed)
partial write / crash: gate runs on staged bytes before CURRENT; failure leaves existing CURRENT untouched (new test with a pre-existing CURRENT, byte-compare).
Warm scene cache: the deny verdict is computed in `compile_region` on the decoded op list, independent of the scene cache (finding 1).
Stale coverage: coverage is DERIVED from the acquisition sidecar (declared query + extent), not assumed (finding 2); no sidecar claim = refuse.
Reused ids / duplicate: strict decoders refuse duplicates and orphans; GLB extras.feature_id is reconciled to the Arrow id (finding 3).
Cross-platform: evaluator is integer (as before); the verifier is Python-only (stated).
Race: gate decodes staged copies in a private dir, not live files.

## 6. Acceptance criteria (measurable)
1. Each of the 7 review items has a fail-first test or is named as not fail-first in SCORES.
2. Mutants killed per artefact incl. byteStride, feature_id mismatch, bad asset_id row, GLB-only and collision-only seam crack, the 291552141710404 probe, undeclared attribute riding along on a moved ground feature, building change by 1 quantum anywhere (no hop).
3. Flag-off: product files identical to the previous revision; registry coverage green.
4. Fells: the 15 m stroke result is reported as measured under the new scope (accepted or refused with the refusing feature); a flat-ground stroke is found that is accepted.
