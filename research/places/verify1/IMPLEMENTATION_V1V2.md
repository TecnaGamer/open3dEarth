# VERIFY-2: implementation of milestones V1 (release model) and V2 (Delta, laws, comparison engine) of DESIGN.md

Role: implementer, 2026-12-13. Nothing committed. Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION.
New code: `compiler/verify/{release,delta,laws,compare,mutations,cli}.py` (+ `__init__`), minimal glue in `compiler/cli.py` (3 lines: `release` subcommand),
tests `compiler/tests/test_verify.py`, scripts `research/places/verify1/{real_run,mutate_real,old_gate_compare}.py`, evidence `*.txt` in the same directory.
NOT touched: `compiler/ops/*`, `compiler/real/*`, `release_diff.py`, `sculpt.py`, `own_change_only` (replacement is V5/V6). The new package only READS them
(`ops.sculpt.GROUND_CLASSES` for the sculpt ceiling; `real.products_real._pad`, `real.markings.product.decode`, `real.bridges.release.dumps` for round trips).

## 1. What was built

V1 `release.py`. `load_release(dir)` -> `Release` (records keyed `(product, owner)`), or raises `ReleaseRefusal(code, product, detail)`. Per product a strict decoder with
ROUND-TRIP EXACTNESS (decoded model re-encoded, bytes must equal) and exactly one owner per record:
| product | decoder / round trip (writer imported) | owner of a record | declared GLOBAL part |
|---|---|---|---|
| manifest.json | strict JSON, exact key set, canonical re-encode, product set in `admissible_product_sets()`, re-hash of every product + ledger, file set exact | - | static part compared; adapter code / step_effects / config / identity / inputs / scene / observations / relations = free, digests reported |
| features.arrow | `pf.read_features_arrow` + `pf.features_arrow` (writer) | feature `("F", class, source key)`; fields class, kind, frame, observations, external_keys, assertions, positions_q, triangles, attr_order, one field per attribute | - |
| visual.glb | own strict parser + `glb_assemble` (padding rule imported) + min/max recomputed, accessors/views/meshes used exactly once | feature (node by extras class/source/key, must equal features.arrow's id/name) | asset, material set |
| assets.glb | same parser | asset `("A", asset_id)` | asset, materials |
| collision.o3col | `pf.read_o3col` + `o3col_assemble` (container; table is not a function of the model alone) + welded-unique check | surface -> feature; CANONICAL FORM = expanded corner quanta + local first-use weld pattern + cross-surface weld classes in owner terms (vertex renumbering is invisible) | header, unused vertices |
| instances.arrow | `pf.read_instances_arrow` + `pf.instances_arrow` | row -> its feature | asset index, meta |
| materials.json | canonical re-encode | assignment row -> feature; material by id | conventions etc. |
| provenance.json | canonical re-encode | features[] by fid, relations[] by (kind, over, under, relation_id), attribution by digest | schema fields |
| ownership.json | canonical re-encode | `owners[]` member per feature; `stacked[]` by (upper, lower, n) | matrix, policy, stats, ... (each key its own owner) |
| markings.json | canonical re-encode + its own `decode` | markings by id, lane_tables by road, junction_zones by (zone, road), sources, reference_lines per key | every other top-level key |
| bridges.json | `bridges.dumps` re-encode | records by record_id, sources | every other top-level key |
Digests: tree text via `json.dumps(sort_keys, allow_nan=False)` (shortest-repr floats = bit equality, -0.0 != +0.0, 1 != 1.0, NaN/inf refused), numpy arrays by dtype+shape+raw bytes.
Feature ids are ledger-local: a string equal to a feature id of THIS release is replaced by the owner key before digesting. A digest that equals a sibling product's digest
(markings/bridges `inputs`) is replaced by `@ref:<product>` (derived input reference). Unknown product / file / manifest key, extra bytes, duplicate or orphan record,
owner set mismatch between products (e.g. glb nodes != features with vertices) => refusal.

V2 `delta.py` (o3e.delta/1: integer-only canonical JSON, exact key sets, digest, `loads` round-trip check, producer CEILINGS: laws, classes, selector kind, entry count,
polygon area; overlap refused), `laws.py` (closed registry L-ZONLY with seam postcondition and declared attribute names, L-OWNGEOM-Z with frozen base level),
`compare.py` (`verify(base, layered, delta) -> Verdict` ACCEPT | REJECT | REFUSE; per (owner, product) judging; per-artefact localisation with both endpoints; manifest frame;
time cap; deterministic verdict digest), `cli.py` (`python -m compiler release verify BASE LAYERED --delta FILE`, exit 0 ACCEPT, 1 REJECT, 2 bad Delta, 4 REFUSE),
`mutations.py` (harness, section 4).

## 2. Real-data results (LOCAL-MEASURED; machine load < 1 during runs, `nice`)
Round trip passes on EVERY product of every release tried, no product failed to round trip:
- Fells pier1 `tmp/e21_fellspoint_place3_pier1_new` (8 products incl. instances, assets, materials): all 8; load 2.8 s per release.
- Fells window `terrain1fells/out_b0, out_b1, out_t5_flat6/flata/flatb` (8 products): all 8; load 1.0-1.3 s.
- Rotterdam slice1 `tmp/e21_rotterdam_slice1_new` (5 products): all 5; load 4.8 s per release.
- Rotterdam full `out/place2/new_rot`, `head_rot`, `out/det1/rot_t1` (10 products incl. markings, bridges): all 10; load 7.6 s per release.
One decoder correction came from real data: markings `junction_zones` share a zone_id between roads (owner = zone_id + road_key); assets.glb nodes sort by library name, not asset id.
Verify wall time (two releases loaded + compared): pier1 5.9-6.0 s (budget <= 10 s: MET); Rotterdam slice1 9.6-9.8 s (borderline); the 10-product Rotterdam about 15 s (OVER budget; loading
dominates: Python tree walks of provenance/ownership/collision canonicalisation; lever = cached per-release universes, V7). Fells window 2.6 s.
Flag-off identical case: `verify(B, B)` with the empty Delta = ACCEPT, 0 changed records, on every release above. pier1 `_head` vs `_new` (two builds of one region): ACCEPT, 0 changed.
Fells sculpt releases (TERRAIN-1/5 measurements) with a Delta declared from the STROKE (support polygon + 8.33 m margin, the earlier measured margin; L-ZONLY on the ground classes, tol 500 um,
HEIGHT_DERIVED attrs): `flata` and `flatb` ACCEPT (8 changed records each: 2 owners in each of features, glb, collision, provenance; all covered; 2.6 s). `bump15` (15 m stroke, the one the
TERRAIN-5 gate REFUSES because it reaches two buildings) REJECT: building positions/observations changed in features, glb, collision, provenance; terrain collision `xweld` (building vertices
welded to terrain moved) and ownership.json `stats` (5 records). `flat6` (6 m stroke) released bytes identical to the baseline (0 changed): ACCEPT, an empty-change case, not evidence for the law.

## 3. Findings from real data (honest accounting)
1. ownership.json `stats` and `stacked[].min_separation_mm_approx` are derived from geometry: any sculpt that reaches stacked features changes them. v1 laws do not free ownership.json;
   V5 must decide (free `stats` per a declared law, or refuse) rather than silently exempt.
2. collision `xweld` (cross-surface weld classes) of a ground tile changes when a non-covered neighbour's coincident vertex moves: the seam violation is reported on BOTH owners.
3. Manifest `adapter.version.code` and `terms.step_effects` differ between a flag-off and an ops build by construction; they are reported as free, not compared. `config` / `inputs` /
   `identity` / `scene` / `observations` / `relations` are free too (listed in `stats.manifest_free_changed`). V4 must bind `config` minus ops and `inputs`.
4. A release directory name is the manifest digest; mutants have other names, so the name check applies only to names that match the release pattern.
5. glb float32 `POSITION` zeros strictly inside min/max do not occur in the real GLBs (mutant `glb.vertex_negzero` finds no site); the -0.0 bit-pattern path is exercised by a unit
   test that first plants +0.0 then flips it, and by the material factor mutant.
6. Round-trip of collision and glb is at the CONTAINER level (decoded model re-assembled). Regenerating them from features with the real writers (`products_real.collision_o3col/visual_glb`)
   is a stronger cross-product check I did NOT add to the mandatory path (HYPOTHESIS: it holds for unpainted releases; painted GLBs need the region switch).

## 4. Mutation harness (acceptance criteria A1-A9, subset) and evidence
`compiler/verify/mutations.py`: every mutant is a VALID release (manifest rehashed; only the decoders/comparison can catch it) except `release.stale_product_digest`. Expectations:
POSITIVE controls (must ACCEPT): `collision.renumber_vertex_table`, `ids.consistent_renumbering` (all feature ids shifted in every product). NEGATIVE (must not ACCEPT), by product:
features (position, attribute, observation id, duplicate owner, no source key); visual.glb (far vertex, node transform, scale added, rename, swap names, extras, orphan node, bogus min/max, extra mesh,
extra accessor+view, material edit, material -0.0, vertex -0.0 where a site exists, trailing bytes, non-canonical JSON, padding byte); collision (far vertex, far triangle index, weld split, surface
meta, orphan surface, header frame, trailing bytes); instances (row field, orphan row); assets.glb (vertex, non-canonical JSON); materials (assignment, global); provenance (kind, orphan, duplicate, attribution);
ownership (stacked, stats, orphan owner); markings (record, global); bridges (record, report); structure (frame digest, self-consistent other frame, compiler field, unknown file, unknown manifest key,
unknown product, drop one product of a group, drop a whole group, stale digest). Results (LOCAL-MEASURED, empty Delta = every change is "far"):
- Fells pier1 (8 products): 51 mutants run, 0 misses, 5 skipped (no site or absent product), fuzz sample included (`mutants_fells_pier1.txt`); Rotterdam slice1 (5 products): 42 mutants, 0 misses; place2 Rotterdam sidecars (markings, bridges, ...): 9 mutants, 0 misses.
- byte-flip fuzz sample (5 offsets per product on pier1; sample only, not full A1) in the pier1 file: no ACCEPT.
- FAIL-FIRST value: `old_gate_vs_new.txt` judges the same mutants with the OLD gate (`release_diff.verify`, with the stroke) and the new verifier on the toy region. The old gate ACCEPTS (false accept) 18 of the
  NOT_ACCEPT mutants (glb node rename/swap, extra mesh/accessor, non-canonical JSON, collision weld split, assets, materials, provenance x4, ownership x3, manifest frame digest, compiler field, unknown file,
  unknown manifest key); the new verifier has 0 misses. Tests that only fail because the module does not exist at HEAD are weak evidence; the evidence here is per-mutant on a module that exists in both worlds.
- the positive control `ids.consistent_renumbering` is fail-first against a real defect found while testing: my first Idmap pattern `f-[A-Za-z0-9_.]+-[0-9]+` never matched the real namespace `o3e-default`
  (REJECT UNCOVERED_CHANGE with that pattern, ACCEPT after the fix; reproduced by monkeypatching the old pattern).

## 5. Tests
`compiler/tests/test_verify.py`: Units (registry coverage, bit patterns, fid normalisation incl. hyphen namespace, strict JSON, Delta schema/ceilings/overlap/float refusals), ToyRelease (round trip on all 8 toy
products, identity ACCEPT, deterministic verdict digest, real sculpt ACCEPT with covered changes in >= 3 artefacts, same sculpt with empty Delta REJECT, law that frees too little REJECT, CLI exit codes),
ToyMutations (one sub-test per mutant, positive controls, every product has a planted change, fuzz sample), RealFells (skips without data). Regression: `test_verify test_ops test_terrain1 test_terrain3
test_rules_coverage` = 204 passed, 49 subtests (before the last additions; final count in the handoff).

## 6. Adversarial self-review (what I tried to break in my own work)
- Bug found and fixed: fid normalisation regex (above). Bug found and fixed: `collision.weld_split` mutant first only truncated the table (header counts stale) so it tested the layout check, not the weld check; header counts now updated.
- Manifest-level honesty: adapter/terms/config/inputs are NOT compared (listed as free). A layered build compiled from different source inputs is only caught through the products it changes.
- Law semantics are HYPOTHESIS-level for L-OWNGEOM-Z: "base level" = vertices with ENU z <= owner min z (+ band param); real buildings on sloped ground may need the producer to declare the base set (V6).
- tolerance `tol_um` = 500 (the old GLB tolerance); the measured ground bound was 0.031 mm (TERRAIN design F5), so 500 um is conservative-loose; V5 should declare the tighter measured value.
- `Violation.field` of a changed array names the product field, and the detail carries first differing index + both endpoints (truncated to 4 fields).
- Over-refusal known: ownership.json stats/separation, xweld on neighbours, glb NORMAL of crease-shaded ground (not freed), any provenance field other than `observations`.
- Not done (out of V1/V2 scope): mechanism digest from the structural import closure (V4: today a hash of the verify package source), baseline recipe, verdict record in the manifest, `--recheck`, producers, instance/tree anchor law,
  full A1 (all offsets), A9 randomised generator, A5 old-defect fixtures beyond the mutant list.

## 7. What V3 and V4 need
V3: scale the harness: full byte-flip A1 on the toy (all offsets), A5 fixtures taken verbatim from REVIEW/REVIEW2/REVIEW3 (rules HIGH 2 "upper vertex sideways" needs an L-OWNGEOM-Z mutant: planted inside a Delta covering the
owner, x/y moved 50 m, must be LAW_XY; not yet in the harness), seam mutants inside a Delta, A7 shuffled-owner determinism, and a mutant for each law field. V4: baseline recipe + private baseline workspace, `verification` block
in the manifest (bind config minus ops, inputs), mechanism digest from `code_closure` over ENTRYPOINTS, `release verify --recheck`, cached universes (cost: Rotterdam 10-product load 7.6 s per release).
