# VERIFY-4-REVIEW: independent review of compiler/verify (DDPC release verifier) at HEAD a1d626f

Role: independent code reviewer, read-only (nothing under the repo edited except this file; nothing committed). Date 2026-12-14.
Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION.
Read: AGENTS.md; research/places/verify1/{DESIGN, IMPLEMENTATION_V1V2, IMPLEMENTATION_V3V4, SCORES}.md; handoffs/VERIFY-3-final.md;
compiler/verify/{release, delta, laws, compare, mutations (helpers), sweep (classifier), admission, recipe, record, cache, report, cli}.py;
compiler/product_formats.py; compiler/real/code_closure.py; compiler/tests/test_verify.py, test_verify_v3.py.
Evidence: probe scripts under /tmp/v4r (setup.py builds a fresh toy b0 = flag-off and b1 = the `fstroke` sculpt, exactly as the tests do;
probes.py / probes2.py / probe_recipe.py plant the mutants below). A mutant is a VALID release (manifest re-hashed with `mutations.write_mutant`),
so only the verifier can catch it. Control: (b0, b1, sculpt Delta) = ACCEPT, 4 covered changes (LOCAL-MEASURED).

## Verdict: CHANGES-REQUIRED

The release model itself is strong: strict decoders with round-trip exactness, bit-exact digests, exact file/key sets and owner-set checks hold for every
single-bit change I could think of, and the tool already finds escapes the old gates missed. It is NOT complete in two ways. (1) Outside the Delta, some byte
differences go unreported: list ORDER in the JSON sidecars, defaulted GLB keys, type-confused or duplicate-name manifest entries. (2) Inside the Delta, the
declared permission is much looser than DESIGN 3.2/3.6: provenance (licence, attribution, source, attributes) is freed whole; the law parameters (tolerance,
region, freed attribute names) have no ceiling; the baseline is not bound to the recipe. Five of the findings below are LOCAL-MEASURED false ACCEPTs, three of
them under the real `terrain.sculpt` ceiling. With these open, the guarantee in DESIGN section 10 ("a change that escapes the layer's declared reach in any
released product ... a decoder blind spot" is caught) does not hold. All fixes are small and local. None needs a redesign.

## HIGH

H1. Provenance and observation identity are freed whole on every covered owner that moved (licence and attribution laundering). LOCAL-MEASURED.
- Where: laws.py:144-150 (`_freed_fields`: features.arrow frees `observations`, provenance.json frees `observations`); laws.py:177-182 (the only condition is
  "some vertex of this owner moved"). The design frees much less. DESIGN 3.2 says "Provenance: only the observation digests of that owner may differ", and the
  L-ZONLY text there frees no observation field at all.
- Scenario: provenance.json `features[].observations[]` is the whole observation record: `body.provenance.{licence_id, attribution, source_id, terms, processing}`,
  `body.attributes` (material, level, class_note ...), `body.external_key`, `role`, `observation_id`. Probe P1 rewrites only provenance.json of the layered toy
  build for the covered terrain owner f-...-08. It sets licence_id to "PROPRIETARY-NO-REDISTRIBUTION", empties attribution, sets attributes.material to "water"
  and gives a bogus `provenance` digest. Result: **ACCEPT** (4 changed, 4 covered) under the "test" ceiling and again under the `terrain.sculpt` ceiling (P1').
  In features.arrow the observation id LIST is freed too, so an observation can be added, dropped or swapped. The manifest-derived check only demands
  consistency inside each release, not between the two builds.
- Minimal fix: decode each provenance observation into sub-fields and free only the geometry-derived ones (`body.positions_q`, `body.triangles`, `n_positions`,
  `n_triangles`, the declared height-derived `body.attributes` names under the same bounds, assertion kinds, and `observation_id`, which is a content hash).
  Everything else (`body.provenance`, other `body.attributes`, `external_key`, `source_id`, `role`, `feature_class`, `kind`) stays bit-equal. In features.arrow,
  require an equal observation COUNT and an id change only where the matching provenance body changed. Add P1 as a layered mutant.

H2. Law parameters have no ceiling, so one Delta parameter re-admits the escapes the old reviews found. LOCAL-MEASURED.
- Where: laws.py:36-53 (`_check_params` checks only types: `tol_um` is any non-negative int, `region_mm` any polygon, `attrs` any names, `attr_kinds` optional);
  delta.py:165-174 (the area ceiling applies to the SELECTOR polygon only, never to the law's `region_mm`); laws.py:184-196 (an attribute in `attrs` but not in
  `attr_kinds` is freed with no bound at all).
- Scenarios, all judged under producer `terrain.sculpt` (its own ceiling, not "test"):
  P2b': a covered terrain vertex moved 3 m east. Default tol gives REJECT LAW_XY (P2a). With `tol_um: 5000000` it is **ACCEPT**. A 50 m version of
  rules-REVIEW HIGH 2 "upper vertex 50 m sideways" passes the same way under L-OWNGEOM-Z.
  P2d': the farthest vertex of the covered terrain tile, outside the stroke polygon, raised 5 m. With region_mm = the selector polygon it is REJECT LAW_REGION
  (P2c). With region_mm scaled x1000 and the selector unchanged, the ceiling passes and the result is **ACCEPT**.
  P2f: `material` changed to "water" on the covered terrain owner, with attrs = HEIGHT_DERIVED + ["material"]: **ACCEPT**.
- DESIGN 3.6 says the ceilings exist so that "a buggy producer cannot declare everything may change". R1 in DESIGN 10 covers a law that frees too much,
  not an unbounded parameter of a correct law.
- Minimal fix: per-producer parameter ceilings in `Delta.validate`:
  - `tol_um` at most a measured constant (for example 50 um; TERRAIN F5 measured 0.031 mm);
  - L-ZONLY `region_mm` must equal the selector polygon, or lie inside it (shapely `covers`), and is area-capped too;
  - `attrs` must be a subset of a registered set per producer (`terrain.HEIGHT_DERIVED` for sculpt; the knob's DECLARED_FIELDS for rules);
  - `attr_kinds` must be present for every name in `attrs`.
  Add P2b, P2d and P2f as Delta-refusal tests.

H3. The baseline is not bound to the recipe, and the recipe can hand back a stale baseline. LOCAL-MEASURED (P4, recipe) plus DEDUCED.
- Where:
  - compare.py:56-63 and 67-68 drop `config.params.terrain_sculpt`, `declarations.ops` and every `inputs[name=ops]` on BOTH sides, so B0 is never checked for
    being experiment-free;
  - compare.py:203 binds Delta.layer to B1's ops input only when the string starts with "sha256:" (the tests use "sculpt", which is unbound);
  - `Delta.baseline_recipe` and `producer.closure_digest` are never checked by `verify`. Only `recheck` compares the recipe digest, and it never checks the
    closure (DESIGN 4 "belt and braces" is missing);
  - recipe.py:87-88 returns `sorted(releases)[0]`, not the CURRENT release.
- Scenarios:
  P4: the layered build passed as its own baseline, carrying `terrain_sculpt: "ops"` and an ops input, gives ACCEPT with no complaint. A baseline that already
  contains X, or part of X, hides every escape of X. DESIGN 7 lists "baseline with the experimental ops accidentally included" as handled; the verifier does not
  handle it.
  Recipe: `build_baseline` called three times on one persistent workspace (lane_width_mm 3000, 3100, 3200). The third call returned the 3100 release:
  **STALE** (probe_recipe.py). Here the config difference would still be caught as MANIFEST_CONFIG. A stale baseline that differs only in the explicit edits
  E would not be caught, because `inputs.ops` is free on both sides. Today E is empty (`experimental_exclusive`); after V6 this path is open.
- Minimal fix:
  - refuse when B0's config has any SWITCH_PARAMS key or `declarations.ops` that implies an experimental op;
  - make `Delta.layer` a mandatory digest for a non-empty Delta;
  - add `baseline_ops` (the digest of `baseline_ops_text(layer)`, or "none") to the Delta, and check it against B0's ops input, or its absence;
  - check `baseline_recipe == recipe.digest()` in `verify`;
  - check `producer.closure_digest` against the live producer closure for every producer except "test";
  - in recipe.py, return the release that `out/CURRENT` names.

## MEDIUM

M1. List order in the JSON sidecars is neither compared nor validated (this confirms the interrupted lead "the record model drops fields that survive
re-encoding"). LOCAL-MEASURED.
- Where: release.py:668-700 (`_partition`: list records are keyed by owner, and the `#set` record is SORTED owner names); release.py:730-736 (ownership
  `owners` keeps membership only). The sidecar round trip is `canon.canonical_bytes`, which keeps list order but does not enforce the writer's sort rule,
  unlike features.arrow and instances.arrow, where the writer sorts and the round trip proves the order.
- Scenarios: swapping two entries of provenance.features (P3a), ownership.owners (P3b), materials.assignments (P3c) or ownership.stacked (P3d) changes the
  bytes, and every one of them is ACCEPTED with 0 changed records. Benign for lists with set meaning. markings.json `markings` and `junction_zones` (not in
  the toy, DEDUCED) may carry draw or priority order, and there it is a real semantic change.
- Minimal fix: per release, refuse a sidecar list that is not in its writer's canonical order (each writer's sort key: fid, (upper, lower), id ...). Order is
  then a function of content, and normalised ids stay comparable. Add P3a-P3d as mutants. The byte-flip sweep cannot find this class: a single bit flip never
  swaps two records.

M2. Cross-product consistency of covered owners is not checked (R5). LOCAL-MEASURED.
- Where: compare.py:215-241 judges each (owner, product) alone; laws.py:177-182 (`ctx.moved` reads features.arrow only, and POSITION/corners need no move there).
- Scenario: P2b changed features.arrow ONLY (glb and collision untouched), so the layered build shows the vertex in different places in the feature table,
  the mesh and the collision. With a permissive tol it is ACCEPT. The same holds for any z-only change made in one artefact and not the others, under the
  default parameters: a car-falls-through-terrain release passes as long as each artefact stays within the law.
- Minimal fix: collision corners equal `positions_q[triangles]` of the same owner exactly (both int64 quanta, one numpy comparison per owner). For visual.glb,
  check that POSITION is moved exactly at the vertices that moved in features.arrow, for every covered owner. Rules-out the class at almost no cost.

M3. L-OWNGEOM-Z is looser than the design and has no tests (part of R1).
- Where: laws.py:335-348. Moved non-base vertices may drift horizontally by `tol_um`, which is unbounded (H2); DESIGN 3.2 says x,y bit-identical, with only a
  quantum-level ENU tolerance justified. "Base" is a z-band heuristic over B0 (min z + base_band_mm), which a sloped footprint defeats (HYPOTHESIS, already
  noted in IMPLEMENTATION_V1V2 6). There is no positive control and no negative mutant (IMPLEMENTATION_V3V4 3).
- Minimal fix: before any rules use, bound `tol_um` to the quantum tolerance, take the base vertex set from the producer as a declared parameter, and add the
  planned R1 negatives (sideways upper vertex, base vertex moved, one-sided wall). Until then, refuse L-OWNGEOM-Z in the `rules` ceiling.

M4. Manifest comparisons use Python equality and name-keyed dicts. LOCAL-MEASURED.
- Where: compare.py:198-199 (`manifest_static[k] != ...`), compare.py:67-71 (`inputs` become a dict by name, so the last entry wins and order is ignored),
  compare.py:72-74, release.py:183 (`schema_version != 1` accepts `true`). Python treats True == 1 == 1.0.
- Scenarios: P5, `schema_version: true` in the layered manifest: ACCEPT. P6, an extra, conflicting `osm` input (other size and provenance) listed BEFORE the
  real one: ACCEPT. A source input added to the build goes unreported.
- Minimal fix: compare `canon.digest_obj` of every compared manifest part, as `manifest_violations` already does for `config`; refuse duplicate input names
  in `load_manifest`; check `type(...) is int` for schema_version.

## LOW

L1. Defaulted GLB keys are not distinguished from explicit ones (release.py:441-442 `p.get("mode", 4)`, `material` absent vs null). P7: `"mode":4` removed
from one primitive gives ACCEPT (LOCAL-MEASURED). Same meaning by the glTF spec, but a byte difference; `"material": null` is invalid glTF and is accepted the
same way (DEDUCED). Fix: digest the presence of each key (or refuse explicit defaults and nulls).

L2. The seam postcondition looks only at covered owners (laws.py:282-318). A covered vertex moving away from a coincident vertex of an UNCOVERED owner is
caught only through the collision `xweld` field, and only when both owners have triangles. Point or line owners have no such guard (DEDUCED). Fix: include
every owner's B0 vertices in the coincidence groups.

L3. The `test` producer ceiling (delta.py:58-60: every law, every selector, GROUND+building) can be reached from any Delta file through the CLI. Fix: register
it only in tests (an environment guard or a test-only ceilings hook).

L4. L-DERIVED-OWN never bounds `pieces` in a stacked record (laws.py:368-384); only separation is bounded. Fix: bound it with the piece budget.

L5. record.attach (record.py:48-66) re-reads the layered manifest after the verdict without checking `layered_core_digest`, and writes in place. A crash
leaves a digest-named directory with no manifest, and every later attach hits FileExistsError. Fix: assert the core digest, write to a temporary sibling, rename.

L6. TIME_CAP is checked only inside the covered-record loop (compare.py:172-176, 240), never during decode or the uncovered comparisons. Fix: check per
product decode and per 10k records.

L7. Delta encoding is not unique: `products: []` means the same as the explicit list, and polygon rotation or class order give a different digest for the same
permission (delta.py:82-90). This is harmless to safety but defeats verdict reuse and makes digests ambiguous. Fix: normalise before hashing.

L8. Tests that could not fail, or may not run:
- test_verify.py:182-192 `test_undeclared_height_derived_attribute_rejected` passes on both branches;
- test_verify_v3.py:260-264 puts `unittest.main()` BEFORE `class LayeredMutants`, so a direct `python test_verify_v3.py` run never executes the A5 layered
  mutants (pytest does collect them).
Fix: plant a height-derived attribute change explicitly; move the main guard to the end of the file.

L9. A1 accounting (IMPLEMENTATION_V3V4 2): the manifest's 1356 FREE flips are ACCEPTED verdicts that report a digest in stats; they are not catches. The sweep
can only exercise single-bit flips, so the "0 survivors" claim says nothing about reorderings (M1), key removal (L1) or type swaps (M4). State this in SCORES.

L10. The verdict digest (compare.py:92-95) binds neither the B0 nor the B1 manifest digest; the verification block does. Harmless today. Include them if the
verdict digest is ever used alone as a cache key (DESIGN 4 verdict key).

Checked and found sound (LOCAL-MEASURED by the existing suite, or DEDUCED from code):
- features.arrow digests every RECORD_KEYS field, and the schema metadata is fixed by the writer round trip;
- instances.arrow digests every column and cross-checks the anchor and asset with the feature;
- GLB rejects stride, sparse, extensions, unused views, accessors and meshes, shared accessors, and min/max that disagree with the data (including the sign
  of zero); materials are compared by content;
- collision renumbering is invisible while weld or index changes are not (welded table, so weld classes follow from the quanta);
- -0.0 and NaN payloads are compared by bit pattern;
- the cache re-hashes every product on a hit, and its key follows the mechanism digest;
- the static import closure reaches every lazily imported writer (`products_real._pad`, markings, bridges, `ops.sculpt`, coordinates); no decoder reads a data
  file.

## Residuals R1-R6 against DESIGN section 10

- R1 (unfinished mutants): BLOCKING for L-OWNGEOM-Z / rules use (M3). For the sculpt path it is not the binding gap: the planned mutants would not have found
  H1 or H2 either. Add those probes to the A5 list.
- R2 (pier1 sampled): not blocking. Sampling every region, lane and bit is a defensible method.
- R3 (11.3 s against the 10 s budget): not blocking for correctness.
- R4 (pickle cache): acceptable under the section 10 threat model if the CLI says so. It is opt-in (`--cache`). Not blocking.
- R5 (cross-product consistency): should be fixed before shipping (M2). Exact and cheap for collision.
- R6: not defined in IMPLEMENTATION_V3V4, handoffs/VERIFY-3-final.md or any VERIFY handoff; only R1-R5 exist. The nearest candidate is the kerb "consistent
  fabrication inside the declared cap" (IMPLEMENTATION_V3V4 3), which DESIGN 12.1 accepts. That one is not blocking.
- Net: R1-R5 alone would allow ACCEPT-WITH-RESIDUALS for the sculpt path. H1-H3 and M1/M2/M4, found outside R1-R6, are why the verdict is
  CHANGES-REQUIRED. After H1-H3, M1, M2 and M4 are fixed and their probes are added as fail-first tests, I expect ACCEPT-WITH-RESIDUALS (R2-R4, L-items) for
  the standalone tool and the sculpt port (ESTIMATE).

## Test run (reviewer, nice, TMPDIR=/tmp)
`python -m pytest -p no:cacheprovider compiler/tests/test_verify.py compiler/tests/test_verify_v3.py`: 47 passed, 56 subtests passed in 70 s (LOCAL-MEASURED).
The suite is green, yet every probe above is accepted: the suite does not exercise any of H1-H3, M1, M2 or M4.
Probe scripts (for fail-first tests): /tmp/v4r/setup.py, probes.py (P1-P7), probes2.py (the same mutants under the terrain.sculpt ceiling),
probe_recipe.py (stale baseline). They are in /tmp and not kept in the repo.

## Coordinator disposition (VERIFY-4-REVIEW by an independent Opus reviewer; Codex declined the task twice with its cybersecurity filter and the owner chose a non-Codex reviewer)
CHANGES-REQUIRED accepted. This is the first review of the verifier and every finding is a bounded fix inside compiler/verify (not the policy-on-features class), so one fix round (VERIFY-5) is appropriate, not a redesign. VERIFY-5 must make every probe in /tmp/v4r a committed fail-first test. Order: H2 law ceilings from the producer's causal inputs (laws take bounds only from declared producer parameters and the verifier recomputes the ceiling from the layer, never from the Delta file alone); H1 free only observation digests, not licence/attribution/material; H3 bind baseline to the recipe (verify checks baseline_recipe and producer.closure_digest, refuses a baseline built with the experimental switch, recipe.build_baseline refuses reused workspace unless digest matches); M1 order of sidecar lists compared against the writer sort rule; M2 features.arrow-only change must fail cross-product consistency; M4 strict type equality in manifest checks and duplicate input refusal; then LOW items. R6 in the handoff is undefined: fix the doc. V5/V6 (port sculpt/rules) wait for VERIFY-5 acceptance.
