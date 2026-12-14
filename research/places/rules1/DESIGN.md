# RULES-1: R1 of EDIT-16 (zone.set + rule.set in the op log, one resolver) - design

Role: designer+implementer. Date 2026-12-13. Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS.
Inputs: AGENTS.md, USER_DIRECTIVE_2026-12-09 items 31/32/33, edit16/DESIGN.md (2.2-2.5, 7), edit14/DESIGN.md, compiler/rules/*, compiler/ops/{schema,merge,bind,api,check_region}.py,
terrain1/REVIEW3.md (terrain stays experimental; the terrain gate files are not touched).

## 1. Scope of R1 (the first usable slice) and what is deliberately left for R2+
IN: `o3e.ops/3` with two ops, `zone.set` (polygon zone, stable id = the op id) and `rule.set` (scope zone only) that overrides ONE registered PARAMETER
for the features whose locator lies in the zone; registry fields that make a knob zone-scopable; ONE resolver; three read sites; checks (`ops check`,
`ops check --region`, compile); AUTHORED labelling; the existing neighbour invariant extended so a rule-changed feature is exempt and everything else must stay
bit-identical to the layer-free build.
OUT (R2+): class / zone_class / region scope, composable `scale_permille`, constants (kind "constant") as rule targets, terrain knobs and `terrain.sculpt`
shapes (a layer with zones/rules AND terrain.sculpt is refused by the existing mixed-layer refusal: no change to the terrain gate), road/kerb/width knobs
(they change shared geometry; the neighbour invariant would need declared reach, R3), the editor UI, EXPLAIN UI, expression nodes (32b: bounded nodes come with R2).

## 2. Root invariants
I1 One declaration of what a rule may touch: the registry (`scope` contains "zone" + a value schema). Nothing else decides.
I2 One resolution function: `compiler/rules/resolve.py: RuleSet.value(knob, locator, base, ...)`. Generator code never walks zones or rules itself.
I3 Deterministic and integer: containment is exact integer arithmetic (boundary inclusive) on region mm; locator = centre of the footprint bounding box in integer mm;
   precedence is a total order; no float feeds the decision.
I4 Opt-in, byte-identical default: with no `zone.set`/`rule.set` op the compile path is the old one (the accessor returns the raw `self.P[...]` object).
I5 Fail closed: unknown knob, knob not zone-scopable, wrong type, out of bounds, unknown index, unknown zone, ring not simple / outside region / too many vertices,
   count over limits, v3 op under a v1/v2 header, v3 header without a v3 op, zone meeting a denied (private) area -> refusal naming the op; never a clip.
I6 Locality is observed, not modelled (EDIT-14 O2 style): after the build every feature that no op and no rule hit changed must equal the layer-free baseline bit for bit
   (merge.Ctx.collect, unchanged mechanism); a violation is OPS_NEIGHBOUR_CHANGED attributed to the rule ops.
I7 Authored content is labelled: a feature whose value came from a rule gets the z_rule token `zone_rule` and the ops provenance + `ops-edit-inferred@1` step
   (the same label a feature op gets); op ids never reach a product.

## 3. Op model (o3e.ops/3; a strict superset of /1, /2)
```
{"op":"zone.set","id":"z-fells-1","geom":{"ring":[[x_mm,y_mm],...]},"order":10,"author":..,"author_class":..,"why":..}
{"op":"rule.set","id":"r-ht-1","knob":"default_heights_mm","index":"house","value":12000,"scope":{"kind":"zone","zone":"z-fells-1"},"author":..,..}
{"op":"rule.set","id":"r-ra-1","knob":"roof_allowance_mm","value":1500,"scope":{"kind":"zone","zone":"z-fells-1"},..}
```
- zone ring: 3..256 vertices, integer region mm, simple (no self-touch, no repeated vertex, non-zero area, exact integer test), inside the region bbox; closing vertex dropped by
  canonicalise (the field is `geom.ring`, the SAME field the sealed-window validator (privacy.check_layer / `_op_points`) already bounds-checks, so zones need no new privacy code).
  `order` optional int 0..10000 (default 0). Limits: zones <= 64, rules <= 512 per layer (ESTIMATE; bounds cost, not geometry).
- rule.set: `knob` registered, `scope` exactly `{"kind":"zone","zone":<id of a zone.set in the same layer>}`; `index` only for table knobs (required there); `value` a typed integer inside
  the registry bounds. One rule per (zone, knob, index) (a second one is OPS_CONFLICT, like two sets on one field).
- Header: `schema_version` 3 is written ONLY when a v3 op is present (api._finalize); a v3 op under a v1/v2 header is OPS_UNKNOWN_OP; a v3 header with no v3 op is OPS_BAD_HEADER
  (so every layer has one canonical byte form).
- Refusal codes (existing vocabulary plus one): OPS_UNKNOWN_FIELD (unregistered knob), OPS_NOT_SCOPABLE (new: registered but not zone-scopable), OPS_BAD_VALUE (type, bound, index, ring,
  limits), OPS_ORPHAN (rule names a missing zone), OPS_OUTSIDE_REGION, OPS_CONFLICT, OPS_PROFILE_UNSUPPORTED (non generic profile), OPS_TERRAIN_REFUSED (mixed with terrain.sculpt),
  generic privacy refusal text for a zone meeting a denied area.

## 4. Registry extension (the ONE declaration)
Knob entry gains, for zone-scopable knobs only: `"scope": ["region","zone"]` plus `"zone": {...}`:
- scalar knob: top-level `bounds {min,max}` (required when "zone" in scope);
- table knob (dict of int): `"zone": {"item": "int", "item_bounds": {min,max}, "index": {"keys": [..closed list..], "wildcard": true}}`, value replaces ONE table entry;
- `"zone": {"unscoped_readers": {"compiler/real/scene_no.py": "reason"}}` lists the reader files that still read the raw parameter and why that is safe (here: the Norway profile builder, unreachable
  because ops need the generic profile).
Coverage test additions (`registry.check`, extending the ratchet logic, never weakening it): (a) schema validity of the `zone` section; (b) for every zone-scopable knob each reader file found by
the AST scan is either routed through the scoped accessor `.rule("knob", ...)` (the scan now recognises that call as a reader AND marks it scoped) or listed in `unscoped_readers`: a raw read added
later fails the test (fail-first mutant); (c) a rule.set can only name a knob that passes (a)+(b). New pin written with `registry pin --write` (hash covers the new fields).
Chosen knobs (all three readers live in ONE function, `scene_osm.OsmSceneBuilder._plan_building_no`, so the scoped accessor is the only reader on the ops path):
1. `default_heights_mm[<building type>]` (table; the "no height, no levels, no lidar" rung). Justification: single reader in the generic profile; PROCEDURAL default today; the natural "what is a house here" authoring act.
2. `roof_allowance_mm` (scalar 0..10000; the levels rung `levels x storey + allowance`). Readers: plan + `merge._height_report` (resolved the same way, so the requested/realised report stays true).
3. `min_roof_above_ground_mm` is NOT scoped (second reader in buildings_detail; R2) and `storey_height_mm` likewise (buildings_detail roof:levels path). Honest limit: two knobs, not three, because the other
   candidates have a second reader and half-scoping a knob is exactly the inconsistency I1 forbids.
Registry defaults are `null` today (every value comes from the region file); the chain is registry default (absent) < region params < rule; absent in both stays the old KeyError.

## 5. ONE authoritative resolution mechanism (replaces ad hoc direct `self.P[...]` reads at the scoped sites only)
`resolve.RuleSet(zones, rules, registry)`; `value(knob, key, point, base)` with the precedence
`base (region params, itself over the registry default)  <  rules by zone scope  <  feature ops`; rules matching a locator are ordered by (zone.order, zone id bytes, rule id bytes), later wins; table knobs
apply entries in that order onto a COPY of the table (the base table object is never mutated; no matching rule returns the base object itself). Feature ops (building.set height/levels) act on the tags
before the plan, so they win over the default/levels rungs exactly as before (a tagged height never reads these knobs).
Read site: `OsmSceneBuilder.rule(knob, geom, key)`: `self._rules is None` -> `self.P[knob]` (identical object, identical KeyError); otherwise the resolver. The ops wrapper installs `_rules` only when the layer
holds zone/rule ops. Hits (feature key -> deciding rule ids) are recorded by the resolver; collect() exempts hit features from the neighbour invariant; finalize() reports per rule op `applied_to`.
Replaces: raw `self.P["default_heights_mm"]` / `["roof_allowance_mm"]` reads in scene_osm `_plan_building_no` and in merge `_height_report`. Nothing else.

## 6. Failure cases and how each is handled
| case | handling |
|---|---|
| partial write / crash | unchanged: api._finalize validates the whole postimage; atomic write |
| rule names a zone removed later | OPS_ORPHAN on the next validation of the postimage (a UI removing a zone must remove its rules in the same batch; append_ops(remove_ids) exists) |
| reused ids (zone id reused for another polygon) | ids are the op ids; duplicate id is OPS_DUPLICATE_ID; a removed-and-reused id simply is a new zone: rules pin by id so they follow it (documented; the layer sha is the version) |
| stale registry (knob later made non-scopable / bounds tightened) | layer re-validated against the CURRENT registry on every read: refusal, never silent reinterpretation; registry.pin digest joins the ops code digest (cache key) |
| zone overlap | allowed; resolved by order then id (tested) |
| feature straddling the border | one value from its locator (stated rule); never split |
| locator exactly on the border | inside (boundary inclusive, exact integers) |
| NaN / float | refused at parse (all numbers are integers) |
| zone meeting a denied area | `Ctx.apply_rules` -> `merge.private_hook` on the zone's bbox (outward-rounded integers), OPS_BAD_VALUE with the generic text, on `ops check --region` and on every compile whose scene is built (see R-1 The zone private-area test runs in `Ctx.apply_rules` (plan time: `ops check --region` and every scene BUILD). A scene served from the scene cache skips the plan, so a denylist added AFTER a zone layer was
   compiled is not re-tested on a warm-cache compile. TERRAIN-5 closed the same gap for sculpt with `_sculpt_private_gate` in pipeline_real.py; doing the same for zones needs a small hook there (out of RULES-1 scope: pipeline_real is not a knob read site). R2 should add it (one function: zones from ops_full -> private_hook).
R-2 `privacy.check_layer` (ops/ui, not touched) validates zone points as bounds-checked integers and the denied-token text scan but does not test a zone against denied polygons at write time; the compile does.
R-3 Two knobs scoped, not three (see 4).
R-4 R2+: class/zone_class/region scope, composable scales, expression nodes, constants, terrain/road/kerb knobs with declared reach, `rev` pinning of rules, Why? inspector, editor UI.

## 9. Evidence summary (LOCAL-MEASURED, this machine, 2026-12-13)
- Fells pier1 (real data): baseline vs layer with ONE zone (11 m x 11 m) + ONE rule `default_heights_mm["*"]=15000`: 2947 features, exactly 1 changed (way/336291784, roof 11800 -> 17800 mm, z_rule gains `+zone_rule`); 5 of 10 release files differ (collision, features, ownership, provenance, glb) plus the manifest; the ground tiles, roads, trees and the other 2946 features are bit-identical.
  A first zone placed on two other untagged buildings was refused by the repo's private denylist (generic text), which is the intended behaviour; its place is not recorded here.
- Flags-off identity vs a clean `git archive` of HEAD, released artefacts of Fells pier1 (10 files) and rotterdam_slice1 (7 files): every file byte-identical except manifest.json, whose ONLY difference is `adapter.version.code` (the hash of the compiler source, which this change necessarily alters).

## 10. Addendum RULES-3 (first fix round on RULES-2-REVIEW; supersedes the statements it names)
- **Hit** (replaces 5, "Hits"): a rule is a hit for a feature only if it is the WINNING rule for the value the feature actually SELECTED and that value differs from the value without
  rules. Table knobs are read through `rule_item(knob, geom, key, index, fallback)`: the feature selects `index` if the (rule-applied) table has it, else `fallback`; a rule for another
  entry, an overridden rule, and a rule equal to the plain value are NOT hits (status `NO_EFFECT`, no AUTHORED token). `applied_to`, the `+zone_rule` token, the ops provenance and the
  neighbour exemption all come from the same `RuleSet.hits`. The "generated" shadow plan of an edited feature runs inside `RuleSet.silent()`.
- **Exemption is exact**: only keys in `hits` (own resolved scoped value differs from baseline) are exempt from the baseline comparison. Explicit `height_mm` edits never read the knobs (no hit);
  a `levels` edit reads the scoped `roof_allowance_mm` (a hit) and the report resolves it through the same locator (`peek`).
- **Shared walls**: buildings share wall levels through the weld lattice. A non-targeted neighbour is held to the baseline (unchanged mechanism). Two exempt buildings (one rule-changed, the other
  rule-changed or op-targeted) that share a lattice vertex would never be compared, so the smallest sound rule is REFUSAL: `OPS_NEIGHBOUR_CHANGED` naming the rule ops. R2 may replace this by
  a baseline recomputed with the same rule set.
- **Private areas** (replaces the R-1 residual): `merge.zone_private_refusal` is the one verdict; `Ctx.apply_rules` (plan, `ops check --region`) and `pipeline_real._zone_private_gate` (EVERY compile, after
  the scene is built or served from the cache, from `ops_full["zone_ops"]`) call it. Generic text.
- **Cache/registry**: `merge.code_digest()` (scene key) covers `rules/resolve.py`, `rules/registry.json`, `rules/registry.pin`. `schema.zone_knobs()` re-reads on any stat change of the registry files and refuses a registry that does not match its pin.
- **Projection**: `bind.to_region_mm` re-proves ring simplicity on the projected, mm-rounded ring (OPS_BAD_GEOMETRY).
- **Mixed layers**: `schema._check_rules` refuses zone/rule + `terrain.sculpt` with `OPS_TERRAIN_REFUSED` at every static writer and reader. `api._editor_channel`: a write that carries the editor's window `gate` cannot ADD zone.set / rule.set
  (`OPS_NOT_EDITABLE`), because the editor allowlist (ops/ui/server.py REQ_KEYS: has `geom`, lacks order/knob/index/scope/value) cannot express a rule; removal stays allowed. REQ_KEYS itself is untouched (ops/ui is out of scope).
- **Coverage**: the registry scan keeps raw and scoped readers per file (a raw read beside a scoped one fails); `resolve.Trap` / `trap_params` / `base_value` enforce at runtime that nothing but the resolver reads a zone-scopable knob (copies, aliases, getattr, `dict(P)`, `{**P}`, `.items()` all carry the trap).

## 11. Addendum RULES-5 (root-cause reassessment after RULES-4-REVIEW; owner decision: ISOLATED-BUILDING SCOPE; supersedes the shared-wall and whole-feature-exemption statements of sections 5 and 10)
**Root invariant (DEDUCED from meshing.py / scene_no.py / buildings_detail.py).** A rule hit says which INPUT changed, not which OUTPUT may change. The hit may exempt a feature from the layer-free baseline comparison only if the permitted output change is EXACTLY that building's own
geometry. The mesher couples buildings in exactly two ways, both through the same relation "two footprints share a lattice vertex" (`meshing.lattice_key`, weld lattice 1 mm, over `rings_of(p.geom)` of the level-0 pieces):
(1) wall columns take the levels of every footprint vertex they share (`_wall_levels`, read by `meshing.walls(levels=)` of buildings AND of piers, `scene_no._pier_no`); (2) detailed roofs are meshed as connected blocks, union-find over the same vertex relation (`buildings_detail.blocks_of`, one block = one `mesh_block_ladder` with block-wide blending, demotion, fallback).
Hence the exemption is exact iff the building is ISOLATED: its block under that relation (over buildings, piers and tunnel cuts) has size 1.
**Other readers of a building's height (checked, DEDUCED from the code, not from the ownership gate output):** roads, ground tiles, trees and instances read building FOOTPRINTS only (`building_cands`, `_kerb_building_cands`, `round_corners`, `_bank_shore`, `assets/instances.EXCLUDE` plan-view triangle hits); `_relations_no` and the kerb stage carry no height token; decks are emitted BEFORE buildings and bound them (`deck_ceiling`), never the reverse. No other generator stage reads a rule-changed height, so isolation is the whole condition. If a later stage starts reading building height (shadows, instances on roofs), `isolated` must be extended in `rules/isolation.py` and the test `test_predicate_agrees_with_the_output_meshes` will not notice: it checks adjacency, not new readers.
**ONE predicate.** `rules.isolation.block_sizes(geoms)` CALLS `buildings_detail.blocks_of` (the mesher's own block builder, `protected_keys` empty); `level0(builder.L0)` applies it to the structure pieces. There is no parallel adjacency code. `tests/test_rules5.py` additionally derives the adjacency independently from the OUTPUT meshes of the real Fells scene and asserts the same block sizes.
**Mechanism (replaces `_shared_wall_problems` / `wall_keys` and the whole-feature skip).** (a) `Ctx._isolation_problems`: every building a rule changed (a hit) whose block size is > 1 is refused, `OPS_NEIGHBOUR_CHANGED`, message names the structure ("a connected block of N footprints that share wall vertices"), never a feature key. This includes a terrace, a corner touch, and two hit buildings linked only through a third (block of 3). It also makes the "shared level moved 9 m to 12 m" case an explicit, documented refusal instead of a mesh comparison that false-refuses or passes by luck.
(b) A hit building stays exempt only through `merge.own_change_only(base, ruled)`: same class and kind, same assertion names, every assertion kind but `height`, identical attributes outside the families `z_*`, `roof_*`, `facade_*`, same `base_mm`, same footprint (xy of the base-level vertices); the mesh may differ. Everything else, including all non-hit buildings, is bit-identical or refused.
(c) Hits keep their RULES-3 meaning (winning, selected, effective). A rule that changes nothing in a terrace is not a hit and is not refused.
**Scope of `ops check --region`.** The check does not build geometry, so it cannot know which buildings a rule will change. It reports `rules.blocked_in_zones` (source footprints in a rule zone that belong to a connected block, same predicate on the raw OSM footprints) as an ADVISORY count; the refusal is taken when the scene is built (compile), which is the authority. This is a deviation from "refused at check".
**Failure cases.** partial write/crash: unchanged (compile writes nothing before the gate). restart: the predicate is pure on the footprints. reused ids: not involved. stale version: the layer sha and the scene key (which now include the one registry snapshot, section 12 of FIX_NOTES2) cover it. missing data: a building absent from `builder.L0` is treated as isolated only if it is not in `L0`, which cannot be a hit. cross-platform: integer lattice keys, no float decision beyond `np.rint`, the same as the mesher.
**Acceptance (measured in FIX_NOTES2).** terrace, corner, chain-of-three and neighbour-explicit-height fixtures refuse; isolated buildings change exactly their own mesh and nothing else; a forced-changed-wall fixture proves the neighbour would have changed; flags-off byte identity.

## 12. Experimental status and what VERIFY-1 must provide (RULES-7; coordinator disposition on RULES-6-REVIEW, third rule-layer review)
**Status (DEDUCED from three CHANGES-REQUIRED rounds with the same defect class: a policy or an exemption instead of one exact mechanism).** Zone rules (o3e.ops/3 `zone.set`, `rule.set`) are EXPERIMENTAL. Narrowed scope, enforced in code:
1. A rule layer may hold ONLY `zone.set`, `rule.set`, `note`, `review-mark`. Any explicit feature op beside them (building.set, material.set, tree.*, ...) is refused with `OPS_RULES_REFUSED` by the static validator (`schema.experimental_exclusive`, called from `_check_rules`, so every writer and reader, and again in `Ctx.apply_rules`). The same helper serves `terrain.sculpt` (`OPS_TERRAIN_REFUSED`; the two families exclude each other). Consequence: `target_keys` is empty in a rule layer and the neighbour comparison no longer skips a targeted key when rules are installed (`collect`).
2. `merge.code_digest()` (scene key) now includes `rules/isolation.py` (the admission predicate) besides the registry snapshot. `merge.ADMISSION_MODULES` is the list a new admission module must join.
3. `merge.own_change_only` (the only exemption of a rule-hit building): attributes may differ only in the EXACT names `merge.DECLARED_FIELDS` (z_rule, z_source_mm, z_edits, z_displacement_mm, roof_mm, facade_storey_mm; no prefix families, so roof_colour / roof_template / facade_kind are refused). Geometry: same vertex and triangle counts, triangle connectivity bit-identical, XY of EVERY vertex bit-identical (the footprint and base ring cannot move and no upper vertex can leave the footprint), the base-level vertices bit-identical in x, y, z, so only the height of non-base vertices may change. +0.0 and -0.0 are different. A change that would need another roof topology is refused, not judged (documented over-refusal).
4. Flags off: `compile_region`'s registry decorator reads the four rule files lazily (first `snapshot()` call), so a compile without an ops input does not open them.
5. Wording: `ops check --region` cannot know the hits; the isolation refusal happens at COMPILE (scene build), the check reports only the advisory `rules.blocked_in_zones` (in the CLI/check result; the browser check response does not carry it, `ops/ui/*` is out of scope of RULES-7, a UI task must forward it). With `on_conflict warn_skip` the offending rule op is dropped and the scene rebuilt without it, i.e. the compile does NOT refuse, the rule just has no effect.
**What VERIFY-1 (the general released-product verifier, shared with terrain sculpt) must provide before the experimental label can go (Codex, RULES-6-REVIEW; HYPOTHESIS that these three are sufficient):**
(1) ONE enforceable rule-on vs rule-off comparison on the released products with the SAME explicit edits held fixed in both builds (so rules and explicit edits may share a layer again);
(2) a defined per-feature delta (which fields, which geometry, per product) carried through every required product: features, GLB, collision, instances (not the in-memory features before serialisation; provenance, source, footprint metadata and relations included; collision's shared vertex table renumbering handled);
(3) the scene key includes the admission mechanism (done for isolation.py in RULES-7; VERIFY-1 must make it structural so no admission module can be forgotten).
Known open points it must also settle (Codex medium items, not fixed in RULES-7): the isolation graph is a conservative approximation of the mesher's groupings (roof processing depends on height: template eligibility, demotion, fallback; an explicit roof edit changes roof_shapes='ops' membership); `registry._KNOBS`-style process-global caches across threads; `resolve.py` hashed from disk while the imported module runs; `ratchet.json` read separately from the snapshot; refusal is late and expensive (ruled and baseline scenes built before adjudication).
