# VERIFY-1 phase A: ONE released-product verifier for experimental layers (design only)

Role: designer. Date 2026-12-13. Nothing in compiler/ changed. Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION.
Inputs read: AGENTS.md; terrain1/{REDESIGN,REVIEW3,SCORES}.md; rules1/{DESIGN 11-12,REVIEW3}.md; edit27/GUARANTEE.md; compiler/ops/{release_diff,sculpt,merge}.py;
compiler/real/pipeline_real.py (`compile_region`, `_sculpt_gate`, `scene_key_inputs`); compiler/product_formats.py; compiler/real/code_closure.py.
Not read in depth (so marked HYPOTHESIS where relied on): decoders of assets/materials/provenance/ownership/markings/bridges; instances row layout.

## 0. Summary

Three Codex cycles each on terrain.sculpt and the rule layer found one defect class: "this change is local" is certified by a hand-written policy or exemption over
IN-MEMORY features (`locality_violations`, `own_change_only`, `isolation.py`, `HEIGHT_DERIVED`), and the released products then differ in ways the policy never modelled
(collision renumbering, node names, -0.0, sidecars, provenance, instances). The fix is to move the whole safety claim onto the RELEASED bytes and to make the
permission a small DECLARED object, not a policy inside the checker.

Recommendation (one mechanism): DECLARED-DELTA PRODUCT COMPARISON (DDPC).
  safety = a strict, exhaustive comparison of two released builds, B0 = same ops minus the experimental families, B1 = full ops, where EVERY record of EVERY released
  product has exactly one owner, and an owner's records are bit-equal unless a Delta entry, declared by the compiler stage that owns the change from the layer's
  causal inputs (never from the observed output), names the owner, the product fields and a LAW from a small closed registry, and the observed change satisfies the law.
  Producer-side policies (isolation, reach planner, structure clearance, private zones) are demoted from SAFETY to PRECONDITIONS: they may only shrink the Delta or refuse
  early; if one is wrong the verifier still refuses (safe), it just refuses later or more often.

## 1. Root invariant

I-DELTA (DEDUCED from the review history). For a region R, explicit edits E and an experimental layer X (terrain.sculpt, zone.set, rule.set), with
B0 = release(compile(R, E)) and B1 = release(compile(R, E + X)), both built by the same engine and the same code:

  For every product p in the released product set and every record r of p with owner o:
    r1 == r0 bit-for-bit (after the identity normalisation of section 3.4)       if o is not covered by a Delta entry for p;
    law_L(r0, r1, params) holds                                                  if entry (o, L, params) of the Delta covers (o, p);
  the owner sets of B0 and B1 are equal, the product sets are equal, every global record (frame, headers, tables, asset library) is equal, and the Delta digest, the
  mechanism digest and both manifests' digests are recorded in the commit.

Why this is the right invariant: it is a statement about OBSERVABLE released bytes (what a game or tool consumes), it needs no model of how heights propagate, and it is
the exact content of all three Codex requirements: (1) one comparison with E held fixed (B0 contains E), (2) a per-feature delta carried through every product, (3) the
mechanism that admits is part of the key. It is a per-compile CERTIFICATE (this layer, this region, this code), not a theorem about all layers.

Not a goal: proving values inside the Delta are right (section 12).

## 2. What exists, who owns what (enumeration)

Writers of a released change: `terrain.sculpt` evaluator (`ops/sculpt.py` + `real/terrain.py` field), rule resolver (`rules/{registry,resolve,isolation}.py`, applied in
`ops/merge.py` `Ctx.apply_rules`), explicit edit ops (merge.py; already gated by the existing neighbour invariant, unchanged by VERIFY-1).
Readers of ground/height that turn a layer into changes elsewhere: roads/kerbs/footways (drape), shore/quay, buildings (base rule, `_plan_building_no`), trees and
instances (anchors), bridges (deck vs ground), markings (drape), collision (copy of geometry), GLB (copy).
Checkers today (to be replaced or demoted): `release_diff.verify` (4 artefacts + manifest frame), `sculpt.locality_violations`/`FeatureDelta`, `Ctx._collect_sculpt`
(scene twin, second baseline scene build), `merge.own_change_only` + `collect`, `rules/isolation.py`, `terrain.HEIGHT_DERIVED` exemption.
Released products (manifest `products`, from `compile_region` lines ~470-575 and `admissible_product_sets()`): features.arrow, visual.glb, collision.o3col, ownership.json,
provenance.json, and the all-or-none groups instances.arrow + assets.glb + materials.json, markings.json, bridges.json. Today only the first three plus instances are compared.

## 3. The single mechanism, precisely

### 3.1 Delta (`o3e.delta/1`, canonical JSON, digest-pinned)
A Delta is a list of ENTRIES plus provenance, produced as part of the scene build and stored beside the scene in the CAS (so the warm-cache path returns it unchanged):
  { "schema": "o3e.delta/1", "layer": <digest of the experimental ops>, "baseline_recipe": <digest of the recipe, 3.3>,
    "producer": {"name","version","closure_digest"},
    "entries": [ { "owner": selector, "products": [names], "law": "<registry name>", "params": {...} }, ... ] }
selector = explicit list of baseline owner keys (class, source key) OR a (class set, polygon in the frame) pair; both are resolved to a concrete owner set when the verifier
loads B0 (selector never names feature_ids: those are ledger-local).
An entry is an UPPER BOUND ("may change"), never a prediction. An entry that nothing realises is not an error here (a no-op rule is legal); "the edit was realised" stays a
producer postcondition (merge.py already has it).

### 3.2 Laws (closed registry `ops/verify/laws.py`, code in the verifier, hashed into the mechanism digest)
A law is a pure predicate over (decoded record in B0, decoded record in B1, params) plus the exact set of FIELDS it frees; every field it does not free is compared bit-equal.
v1 laws (only these two; each has a registry unit test and a mutation test):
 L-ZONLY(region, classes, tol_q): ground-class owner. Per artefact (features, glb, collision): vertex count, triangle index multiset (canonical per owner, 5.2),
   vertex order, and every non-position vertex field equal; position x,y equal to within the declared quantum tolerance in the LOCAL ENU frame (the ECEF-quanta to ENU
   conversion makes a z change perturb x,y at quantum level; this tolerance is a declared law parameter, measured, and applies only inside the region); z free; every
   MOVED vertex (compared at both endpoints) lies inside the region. Frees additionally the height-derived attribute names the producer lists in params
   (`HEIGHT_DERIVED` becomes a producer declaration, with the same share / max_lipschitz bound formulas, no longer a verifier exemption); assertion kinds of a ground
   feature that owns a moved vertex. Seam postcondition: vertex groups coincident in B0 within an artefact stay coincident in B1 (per artefact).
 L-OWNGEOM-Z(attrs): a building (or pier) owner. Same class/kind, topology and triangle connectivity equal, x,y of every vertex bit-identical, base-level vertices
   bit-identical in x,y,z, z of non-base vertices free; attributes free only in the EXACT names in params (today's `DECLARED_FIELDS`); node/surface/row metadata equal;
   instances and every other owner's records equal. Provenance: only the observation digests of that owner may differ (3.4).
New laws (anchor-z of instances, wall-neighbour levels, kerb deficits) are added only with a producer, a registry test and a mutation test; there is no free-form law.

### 3.3 Baseline recipe and "explicit edits held fixed"
`baseline_ops(layer) = layer minus every op of the experimental families` (zone.set, rule.set, terrain.sculpt; plus `note`/`review-mark`, which are inert and stay).
If nothing remains the baseline region has NO ops input (the flags-off byte-identical path); otherwise it holds E and compiles with the normal explicit-edit gates.
The recipe is one function, its digest is in the Delta and the verdict. B0 is built by `compile_region` (recursion with verification off; asserted: the baseline layer
contains no experimental op) in a persistent private sibling workspace `<out>/.verify/baseline/` with its own ledger (hence "identity is the source key, not feature_id").
Baseline cache: the compile's action keys already make a warm baseline cost one lookup pass; the baseline release is re-used when its inputs digest (region minus X) is
unchanged, so the edit loop "tune X, keep E" pays one baseline per E change. A baseline is never trusted from disk by name: the verifier records its manifest digest and
re-hashes every product against the manifest before use (stale or half-written baseline = rebuild).
This REPLACES the mixed-layer refusal (`schema.experimental_exclusive`) once V6 lands (explicit edits + rules in one layer); sculpt+rules in one layer stays refused in v1
(two families would need disjoint entries; owner question 1 is NOT needed for that, it is a v1 scope cut).

### 3.4 Strict exhaustive identity mapping (the "universe")
Every product has a registered strict decoder `decode(bytes) -> records`, each record = (owner, product, field-tree). Owners: a FEATURE owner (class, source key), a
RELATION owner (over-owner, under-owner, kind), or a GLOBAL owner (frame, header, table name). Rules:
 a. A decoder must consume every byte: after decoding, the product is RE-ENCODED by our own writer from the decoded model and the bytes must be equal (round-trip
    exactness; we own all writers). Anything the decoder cannot represent therefore refuses (no skipped fields, no "unused accessor" holes, no key order games).
 b. The manifest product set must equal the decoder-registry set for that profile; a product without a decoder, an extra product, a missing product, or an asymmetric pair
    is a REFUSAL. A unit test enumerates `admissible_product_sets()` and fails if a name has no decoder, so a new product cannot ship unverified.
 c. Identity is by source key through each build's OWN id table; feature ids and ledger-derived values (feature_id, observation ids of features NOT in the Delta) are
    normalised through that table before comparison; unique mapping is enforced (duplicate (class,key), unmapped node/row/surface/record, one record owned twice = refusal).
 d. Canonical record digest: typed canonical encoding; floats compared by bit pattern (float64/float32 viewed as unsigned), so -0.0 != +0.0 and NaN payloads differ;
    integers exact; strings exact; order-insensitive containers sorted by canonical key; order-significant ones (triangle lists, vertex lists) kept.
 e. Per-product canonicalisation where the byte format is not a function of the record alone:
    - collision.o3col: the welded, first-occurrence-ordered vertex table renumbers when any vertex moves. Compare per surface the EXPANDED triangle corner coordinates
      plus the per-surface local welding pattern (corner -> first-use local index), plus the set of cross-surface weld classes expressed in owner terms. Pure table
      renumbering is therefore equal; changing one far index, splitting or merging a weld is a violation.
    - visual.glb: node (name, mesh, matrix/TRS, extras) -> owner; mesh -> per-primitive (mode, material, attributes, indices) with accessors resolved to values (count,
      componentType, min/max recomputed and compared to the stored ones; stored min/max that disagree with data refuse); material table is a GLOBAL owner plus per-node
      material references by resolved material content; node transforms are part of the record (a transform change moves the vertex and is localised with it).
    - features.arrow: per-row decoded attribute map, geometry arrays, assertions, supporting-observation list, relations; schema metadata and file-level key/values
      are GLOBAL owners; row order is checked by the writer round trip (sorted rule), not by comparison.
    - instances.arrow: row -> owner of its HOST feature (HYPOTHESIS: rows carry a host key; if a row has none the owner is the row's own source key); asset index = GLOBAL.
    - assets.glb, materials.json: GLOBAL owners per asset/material (bit-equal; changes only through a future law).
    - provenance.json, ownership.json, markings.json, bridges.json: per-record owners by key (provenance by feature, ownership/bridges by feature and relation, markings by
      feature); the non-keyed remainder is GLOBAL. HYPOTHESIS: exact record layouts to be confirmed in V1; where a sidecar cannot be mapped record by record it is a GLOBAL
      owner compared byte-equal, which can only over-refuse, never skip.
 f. Manifest: product digests are re-hashed; the frame record AND its digest must equal across builds and equal each product's own embedded frame.

### 3.5 Verification algorithm (`ops/verify/compare.py`)
 1. Load both manifests, check 3.4 b and f. 2. Decode both releases with the strict decoders (with round trip), producing Universe U0, U1 = owner -> product -> record digest
 (+ the decoded record kept for entries). 3. Owner set equality. 4. Resolve the Delta selectors against U0. 5. For every (owner, product): digest equality if uncovered; else
 run the law on the decoded records. 6. Run the law postconditions (seams). 7. Emit a verdict: per violation {owner, product, field path, first differing index, endpoints},
 sorted deterministically, plus counts {owners, records, covered, changed}; verdict digest. Any decoder exception, unsupported structure, size cap hit or time cap hit is a
 violation. There is no skip path and no override flag.
Per-artefact localisation: each violation is attributed to its own product, using both endpoints of every moved vertex; a near change in one product can never mask a far
change in another because each (owner, product, record) is judged on its own.
The verifier never reads compiler internals and never derives expected values. It imports the decoders/writers (product_formats) and the law registry only.

### 3.6 Where the Delta comes from, and why it is not a tautology
`DeltaProducer.declare(layer_ops, resolved_knobs, params) -> Delta` is a pure function of the experimental ops and the resolver's own output, registered by the stage
that OWNS the change:
 - terrain.sculpt (ops/sculpt.py): entries = ground classes, polygon = `support_polygon` buffered by `locality_margin_m`, law L-ZONLY, with the HEIGHT_DERIVED attribute
   names and bound kind of each ground attribute it can change. Declares NOTHING for non-ground owners (so any non-ground change is a violation, as today, but now over all
   products, not four).
 - zone/rule layer (rules/): entries = the resolver's hit set (key, knob, old, new) restricted to buildings/piers that the producer precondition admits (isolation),
   law L-OWNGEOM-Z with the declared attribute names of the knob (registry field, next to the knob).
Anti-tautology rules (enforced by lint test): a producer module may not import the verifier's decoders or open any release path; its signature has no release argument;
the Delta is computed before either release exists and stored in the scene entry. The verifier does not widen it, merge it with the observed diff, or accept "observed
change" as declaration.
Producer ceilings: each producer registers an envelope ceiling (sculpt: owners must be ground classes inside the region; rules: owners must be hit keys) and `Delta.validate`
refuses an entry outside the producer's ceiling, so a buggy producer cannot declare "everything may change". A Delta whose covered owner set exceeds a per-producer
sanity bound (sculpt: classes in GROUND; rules: hits) is refused before verification. 

## 4. Scene and verdict keys: the admission mechanism is part of the key, structurally

Replace the hand list `ADMISSION_MODULES = ("isolation.py",)` with ONE derivation: `ops/admission.py: ENTRYPOINTS` lists the module of each DeltaProducer, the law registry and
the verify package; the scene key (and the baseline key, and the verdict key) include `code_closure.closure_digest(ENTRYPOINTS)` (the existing static import closure, which
already is the project's mechanism for product generators; over-approximation only costs a re-run). A lint test AST-scans `compiler/` for subclasses of `DeltaProducer` and
modules registering laws/decoders and fails if any is outside the closure of ENTRYPOINTS; a mutation test edits `isolation.py` and asserts the scene key changes.
Keys:
 - scene key: as today plus `closure(ENTRYPOINTS)` plus the registry snapshot (one pinned read per compile, already done in RULES-5/7).
 - baseline key: H(region minus experimental ops, ops minus X, code closure of the engine).
 - verdict key: H(manifest digest B0, manifest digest B1, Delta digest, mechanism digest = closure(verify package + laws + decoders + writers), baseline recipe digest).
 A cached verdict is reused only on an exact verdict key; the verdict is recomputed on every compile if the key misses, and the staged-before-CURRENT order of
 `_sculpt_gate` stays (nothing is committed before the verdict).
 - belt and braces: the Delta stores `producer.closure_digest`; the gate re-computes the live closure and refuses a Delta from other code even if the scene key were wrong.
 - the committed manifest gets a `verification` block {mechanism_digest, delta_digest, baseline_manifest_digest, verdict_digest, recipe_digest}; `compiler release verify --recheck
   <release>` can re-run offline and detect a stale or mismatched verdict.

## 5. Plug-ins: what each producer declares, what is replaced or kept

terrain.sculpt. Declares: region polygon + margin, ground class set, tolerance params, height-derived attribute names with bounds. REPLACED: `sculpt.locality_violations`,
`FeatureDelta`, scene twin `Ctx._collect_sculpt` (the second baseline scene build is deleted), the four-artefact `release_diff.verify` (becomes the generic engine),
`HEIGHT_DERIVED` blanket exemption, `identity.sh` (replaced by the mutation tests). KEPT as preconditions: `refusals` (structure clearance, private box via
`_sculpt_private_gate`, region bounds, work budget), reach planner, `terrain_sculpt` flag, "no non-ground ops in the layer" until V6.
Rules. Declares: hit set + knob attributes. REPLACED: `merge.own_change_only`, `collect`'s neighbour comparison for rule hits and the RULES-7 "explicit target skipped" path,
the per-feature exemption grants. KEPT as preconditions: `rules/isolation.py` (admission of a hit; a wrong admission now yields a violation instead of a silent pass), registry
snapshot/pin, zone private gate on every compile. Open Codex mediums (isolation is conservative vs the mesher; roof-shape-by-ops membership) become over-refusal, not
unsoundness. The `_KNOBS` process-global cache, `resolve.py` hashed-from-disk-while-imported and `ratchet.json` separate read are NOT touched by VERIFY-1 (they are
snapshot-consistency issues of the producer, listed as open in section 13).
Explicit edits keep their own existing neighbour invariant (they are E, held fixed, not X).

## 6. Alternatives considered

A. Bisimulation: apply the Delta to B0 products with a generic patcher and require B1 == patch(B0, Delta). REJECTED as the mechanism: the Delta would have to carry
   new values (a re-implementation of drape/base rules = the model that failed four reviews) or take them from B1 (tautology). ACCEPTED only in the weaker form that survives:
   round-trip re-encoding of decoded records (3.4a), which proves the decoder is exhaustive.
B. Hash-partition products by feature and rebuild only affected partitions. REJECTED as a production mechanism: a partial rebuild must equal a full rebuild, a new unproven
   equivalence over welded collision tables, GLB buffer layout and Arrow batches (exactly the coupling the reviews found). ACCEPTED as the verifier's internal indexing
   (per-owner record digests) and as a cost lever: the compile already has per-feature CAS actions.
C. Restrict experimental layers to build-time tile partitions and splice. REJECTED for v1: needs a partitioned release format, seam handling and still needs B's equivalence;
   it only shifts the proof obligation. SPECULATION that it pays off at region scale (EDIT-16 D5); revisit with incremental compile.
D. Keep patching policies per review. REJECTED (three rounds, AGENTS second-repair rule).
E. Runtime read/write-set tracing inside the compiler to declare dependent owners automatically. NOT v1 (invasive); HYPOTHESIS as the widening path for dependent owners
   (instances anchors, trees, buildings on sculpted ground): until then a dependent change is an observed non-Delta change = refusal.
F. Declared-dependency registry with recompute hooks (REDESIGN section 4 "widening later"). Compatible with DDPC: it becomes more producers/laws, not more verifier policy.
RECOMMENDED: DDPC with D rejected, A/B partially absorbed as above, E/F as widening.

## 7. Failure cases

| case | handling |
|---|---|
| crash or partial write of baseline | private workspace under OutputLock, existing atomic compile; baseline manifest digest + per-product re-hash before use; any mismatch = rebuild |
| crash during layered compile | nothing committed before the verdict (staged, then CURRENT advances); CURRENT of a prior release is preserved on refusal (as TERRAIN-6) |
| warm scene cache | Delta is in the scene entry and keyed by closure; private/zone gates still run every compile; verdict recomputed unless the exact verdict key matches |
| stale baseline | baseline key includes engine closure and region-minus-X digest; manifest digest recorded in the verdict |
| decoder failure, truncated file, unknown key, extra bytes, unmapped record | violation (refusal) naming product and offset; no skip |
| reused ids / ledger drift | identity by source key; fid normalisation; duplicates refused; reused feature_id for another key flagged by the unique-mapping check |
| -0.0 vs +0.0, NaN | bit-pattern compare |
| platform differences (float32 conversion, endianness, numpy versions) | all compared values are decoded from the file with explicit dtype; builds compared are produced on the same machine in the same compile; the law tolerance is in integer quanta; mechanism digest includes numpy/pyarrow versions (runtime identity) |
| non-determinism (threads, BLAS) | would appear as false violations, never false accepts outside the Delta; `blas.pinned` is already used; a repeat-determinism test (two baseline builds equal) is an acceptance criterion |
| Delta too wide / empty / duplicate owners across entries | ceilings and `Delta.validate`; overlapping entries for one (owner, product) refused in v1 |
| baseline with the experimental ops accidentally included | recipe asserted; recursion guard |
| time / memory | caps are violations; budgets in section 9 |
| concurrent compiles of the same out | OutputLock (existing) |

## 8. Acceptance criteria (measurable) and mutation tests

A1 Exhaustiveness: a corpus of released products (toy and Fells pier1 window); for each product, flip one byte at each of N sampled offsets (all offsets for the toy):
   result is REFUSED (decoder or round trip) or the record digest set differs. Zero accepted-and-unchanged-digest cases except bytes proven padding by the writer (listed).
A2 Planted far change in EACH of the 10 product kinds (features, glb, collision, instances, assets, materials, provenance, ownership, markings, bridges; those that exist in the
   profile): one coordinate/value/record changed on a non-Delta owner => REFUSED naming product and owner; and the same change on an owner INSIDE the Delta but outside
   what the law frees => REFUSED. 100% detection required; any miss blocks V3.
A3 Specific mutants: (a) collision vertex-table permutation with triangles remapped => ACCEPTED (canonically equal); (b) one far triangle index changed / weld split / weld merged
   => REFUSED; (c) GLB node transform on a far node, node rename, two names swapped, bogus accessor min/max, extra unused mesh/accessor/bufferView, trailing bytes, non-canonical
   JSON => REFUSED; (d) +0.0 vs -0.0 in one far vertex => REFUSED; (e) manifest frame digest changed, or one product header frame changed => REFUSED; (f) product dropped, added,
   unknown, asymmetric => REFUSED; (g) Delta widened by a buggy producer (declares non-ground class, or region larger than ceiling) => REFUSED before comparison; (h) Delta
   selecting the right owners with a law that frees too little => REFUSED (positive control that the law is enforced inside).
A4 Positive controls: a real Fells sculpt and a real rule layer, accepted with covered owners > 0 and changed owners > 0 in at least the three artefact kinds the law frees;
   an explicit-edit + rule layer accepted with E identical in both builds.
A5 Fail-first: every LOCAL-MEASURED mutant from terrain REVIEW/REVIEW2/REVIEW3 and rules REVIEW/REVIEW2/REVIEW3 (e.g. rules HIGH 2 "upper vertex 50 m sideways, same base
   ring", terrain HIGH 1 undeclared metadata digest, HIGH 2 NORMAL change + bogus max, -0.0) is a fixture; the OLD gates are shown to accept at least those they accepted, and DDPC refuses all.
A6 Keys: editing `rules/isolation.py`, a law, a decoder, a producer, `product_formats.py` each change the scene or verdict key (structural, via closure); lint finds an
   unregistered producer module.
A7 Determinism: two baseline builds of the same region byte-equal; verifier output byte-equal across two runs and across a shuffled owner order.
A8 Flags-off: a compile with no experimental op is byte-identical to today's and does not run baseline or verifier.
A9 Whole-invariant test: a randomised layer generator (sculpt strokes and rule sets on the toy region, 200 cases) where an independent comparison (raw product-by-product
   canonical diff written separately in the test, not from the verifier) classifies each case; verifier verdict must be a refusal whenever the independent diff shows an
   uncovered change (no false accepts), and false refusals are counted and reported (target below 5 percent on cases the producers admitted, ESTIMATE-level target).

## 9. Performance budget (Fells pier1, about 40 s compile; LOCAL-MEASURED basis in terrain SCORES: B0 28.7 s, B1 36.8 s, 4-artefact verify 1.3 s)

Today a sculpted compile builds ONE baseline scene inside the scene gate plus a baseline compile inside the release gate. After V5/V6 the scene twin is deleted: cold =
B0 compile + B1 compile + verify; warm baseline = B1 compile + verify.
Budget (ESTIMATE): cold <= 2.2 x layer-free compile + 10 s; warm baseline <= 1.2 x + 10 s; verify alone <= 10 s on Fells pier1 (all ten products; today 1.3 s for four, the
decoders for provenance/GLB resolve are the unknowns), peak RSS <= 2 GB over the compile's own. Verify has a wall-clock cap (violation on exceed). Cost levers kept for later:
per-owner digests cached per release manifest digest (B0's universe cached on disk: warm verify only decodes B1), baseline reuse across layers.

## 10. Threat model (reuse of edit27/GUARANTEE.md wording)

The verifier's INPUT is the output of OUR OWN compiler (an honest producer) in a directory only the local owner can write. DDPC is defence in depth against an honest compiler
producing buggy locality: a change that escapes the layer's declared reach in any released product, a stale or half-written product, a decoder blind spot. It is NOT a defence
against a malicious release author or a process that can write the release directory or the verdict (the verification block is unsigned; a malicious compiler can declare a wide
Delta within the ceilings, edit the laws, or edit the verifier). Accepted residual R1 (DEDUCED): a producer that is wrong AND declares the wrong thing consistently (for example a
law that frees a field it should not) is caught only by the registry tests and review, not by the run. Accepted residual R2: values are compared to a baseline from the same
engine, so a bug common to both builds is invisible.

## 11. Implementation plan (agent-days ESTIMATE; sequence V1 -> V8; each ends with tests and an adversarial self-review)

V1 Release model: strict decoders for all products with round-trip exactness, owner map, canonical record digests (bit-pattern floats), collision canonicalisation. Replaces the
   ad hoc decoders in release_diff.py (reused code). 5 d. Confirms the HYPOTHESES in 3.4e (instances host key, sidecar layouts).
V2 Delta schema, law registry (L-ZONLY, L-OWNGEOM-Z), exhaustive compare engine, localisation, seams, verdict. 4 d.
V3 Mutation harness: corpus, byte-flip fuzz (A1), planted-change suite (A2/A3), old-defect fixtures (A5), determinism (A7). 4 d. Gate: 100 percent detection.
V4 Baseline recipe + persistent baseline workspace + verdict record + manifest verification block + closure-based keys (A6) + `release verify --recheck`. 4 d.
V5 terrain.sculpt as producer; delete the scene twin and `locality_violations`; re-run Fells and toy. Retires: test_terrain3 locality tests (re-expressed as verifier tests),
   identity.sh, REVIEW3 findings 1, 2, 3 (whole release), 6 (seam as law postcondition), and the HEIGHT_DERIVED exemption (finding 5 becomes a producer declaration). 3 d.
V6 Rule layer as producer; delete `own_change_only` and the collect neighbour path for rules; keep isolation as precondition; lift `experimental_exclusive` for
   explicit+rules (not sculpt+rules). Retires RULES-6 HIGH 1, 2, 3 and mediums on guard-before-serialisation, no released-product comparison, +0.0/-0.0, collision renumbering;
   test_rules3/5/7 comparison tests are re-expressed. 4 d.
V7 CLI/API/UI refusal surfaces, performance (cached universes, B0 reuse), wording in GUARANTEE-style doc, A9 randomised test. 3 d.
V8 One targeted independent review round (reviewer family different from implementer), residual fixes, decision on removing the EXPERIMENTAL label. 3 d.
Total about 30 agent-days (ESTIMATE; range 24-38). V1-V4 are shippable as a standalone `release verify` tool before any producer is ported.
After V8 (separate milestones): dependent-owner laws (anchor-z of instances, trees, buildings on sculpted ground) via the dependency-registry route (alternative F).
Retirement bookkeeping: each retired test/review item is listed in the V5/V6 handoff with the replacing DDPC test id; nothing is deleted before its replacement passes.

## 12. What DDPC still cannot establish (honest limits)

1. That values INSIDE the Delta are right (the sculpted z is the intended z, the rule-changed height is correct); only that nothing escaped, in the released bytes.
2. Semantic coherence across owners: a building beside a sculpted slope, a road that no longer meets a bridge ramp, a kerb whose deficit read changed. v1 refuses any
   non-Delta change, but a coherence problem that changes no byte of a non-Delta owner passes. Seam law covers same-class closed seams only, not junctions between classes.
3. That the baseline is correct, or any common-mode bug in both builds (R2). Determinism faults surface as refusals, but a nondeterminism that stays inside the Delta passes.
4. Completeness of structure coverage for terrain (REVIEW3 finding 4: declared acquisition query does not prove coverage): that is a producer precondition outside DDPC.
5. Private-input independence: DDPC says nothing about GUARANTEE N1; the private-zone gates stay separate and mandatory.
6. Anything the released product set does not contain: adapter outputs (BeamNG), editor previews, any later conversion.
7. Format-level validity (glTF validator, engine import) beyond equality to the baseline.
8. A guarantee for other layers or other regions: it is a certificate for this compile. An undeclared dependent reader that happens not to change bytes today is invisible
   and harmless today; it changes nothing about tomorrow's layer, which gets its own run.
9. Delta-law adequacy: a law that frees too much is a registry bug caught only by tests/review (R1).
10. Over-refusal is real: topology-changing roof edits, dependent owners, terrace buildings, any dependent anchor. It is the price of exactness and is the intended failure direction.

## 13. Open points carried (not closed by this design)

`registry._KNOBS` process-global cache across threads, `resolve.py` hashed from disk while the module executes, separate `ratchet.json` read (RULES-6 mediums): snapshot
consistency, belongs to a small RULES follow-up, independent of DDPC. Browser check response dropping the isolation advisory, `warn_skip` wording: UI follow-up.
Early refusal cost (rule layers build before adjudication) is reduced by cheap producer preconditions in `ops check`, not by DDPC.

## 14. Owner questions (only choices that are the owner's; defaults first)

Q1 Cost policy. Options: (a, default) every compile of a layer with experimental ops runs baseline+verify (baseline cached; about 1.2x warm, 2.2x cold); (b) verify only at
   publish/export time and show previews as "unverified" in the editor; (c) both: automatic for rules/sculpt below a size, on demand above.
Q2 Mixed layers in v1. Options: (a, default) allow explicit edits + rules together (V6), keep sculpt+rules mutually exclusive; (b) keep rule layers exclusive until V8 review passes;
   (c) allow all combinations with disjoint entries (adds about 3 agent-days and a bigger review).
Q3 Widening after V8. Options: (a, default) stop at ground z-only and own-building geometry, refuse dependants, widen on real demand; (b) next milestone = instance/tree anchor
   law (so sculpting near trees works); (c) next milestone = dependency registry for buildings on sculpted ground.
