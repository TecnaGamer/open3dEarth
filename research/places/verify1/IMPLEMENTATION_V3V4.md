# VERIFY-3: implementation of milestones V3 (hardening) and V4 (admission, record, cache, report) of DESIGN.md

Role: implementer, 2026-12-13. Nothing committed. Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION.
Builds on IMPLEMENTATION_V1V2.md. Not touched: compiler/ops/*, compiler/real/* (the verifier only reads them), sculpt/rules ports (V5/V6).

## 1. What was added
- `verify/release.py`: faster decoders (single JSON encoder, vectorised collision canonical form; the xweld digest is redefined as a CSR hash, all other digests unchanged,
  checked on slice1); manifest-derived checks `check_manifest_derived` (observations, identity.assignment, relations, scene feature_counts, step_effects all recomputed from the
  products, refusal MANIFEST_DERIVED); `manifest_free` shrunk to the truly free set (now also `products.action_key`, see 5); optional `verification` block outside the core digest.
- `verify/laws.py`: attribute bound `attr_kinds` (share/max, parity with the old gate), LAW_NOMOVE, and the new law L-DERIVED-OWN for ownership.json (stacked separation bounded
  by displacement, other counters bounded by the piece budget, triangles frozen). `verify/delta.py`: report selector, DeltaProducer base class, ceilings.
- `verify/compare.py`: manifest_violations (config/params/declarations/inputs/identity by construction), Delta.layer digest binding, cache_dir, Verdict.meta.
- `verify/admission.py`: ENTRYPOINTS (verifier + every producer module, planned ports included), mechanism digest = closure digest + runtime identity, `lint()`.
- `verify/recipe.py`: baseline recipe (layer minus experimental ops/switches; recursion guard; `build_baseline` verified equal to the flag-off compile on the toy).
- `verify/record.py`: verification block, `attach` (new release dir named by the digest of the manifest with block; verdict binds the manifest core digest = circularity rule),
  `recheck` (OK, NO_BLOCK, BLOCK_INVALID, STALE_MECHANISM, BASELINE/DELTA/RECIPE/CORE/VERDICT_MISMATCH, NOT_ACCEPT).
- `verify/cache.py`: universe cache keyed by H(manifest bytes, mechanism digest); a hit re-hashes every product against the manifest, payload sha256 (corrupt = rebuild).
- `verify/report.py` (VOCAB code -> kind/meaning/action; an AST test requires every emitted code to be in it) and `verify/cli.py` (verify, --recheck, attach, codes;
  exit 0 ACCEPT, 1 REJECT, 2 bad Delta, 3 recheck not OK, 4 REFUSE).
- `verify/sweep.py` (A1) and layered mutants `mutations.run_layered` (A5).

## 2. A1 byte-flip sweep: method and result (LOCAL-MEASURED)
Exhaustive 10^7 flips are out of reach (a decode of a real product is 0.5-2 s). Method: (1) every product is partitioned into REGIONS (container headers, Arrow buffers per column,
GLB bufferViews per attribute + padding, o3col sections, JSON tokens grouped by key path x token kind incl. whitespace); `partition_check` proves the regions cover every byte exactly once;
(2) from every region all bytes if <= cap, else >= max(min_samples, 16 x element width) bytes spread over it with every (byte lane, bit) pair hit; `coverage` proves no region and no lane/bit is
missed (all sweeps: uncovered 0, lane/bit gaps 0); (3) each flip is re-decoded product-locally against the loaded baseline universe: REFUSE | CHANGED | SAME;
a SAME (accepted and every record digest equal) is a survivor. `cross_check` re-judges samples with the FULL verifier on a mutant directory: classifications agree (test).
Results: 17 sweeps, 0 survivors, 0 crashes (full table `sweep_results.txt`): toy all 8 products + manifest.json; pier1 (Fells, 43 MB) all 8 products, sampled (cap/min 24-96, about 1400-5300 flips each).
manifest.json (toy, every token class, 9905 flips): 5295 refused, 3254 changed, 1356 FREE (reported by digest: scene.digest, ledger, adapter code, step_effects, action_key), 0 SAME.
The sweep found two real defects, both fixed (fail-first evidence: found by the sweep before the fix, 0 after): (a) a renamed key in `inputs[]` crashed `manifest_violations` with a KeyError instead of
refusing; (b) `products.<p>.action_key` was in no compared or free set (8 products x ~50 bits survived); it is now declared free and reported, with a documented reason.
Benign finding handled: a declaration `osm: null` renamed to another null key was equal (null = absent); key sets are now compared as well.
LIMITS: pier1 is sampled, not exhaustive; large regions (vertex arrays) are sampled by lane/bit, so a flip of one specific unsampled vertex is represented, not enumerated. The cause of
refusal is mostly the round-trip + owner-set checks; CHANGED flips are those the comparison reports, they are not proven to be refused by themselves (an empty Delta rejects them).

## 3. A5 mutants
Layered mode: mutate the layered build B1, judge (B0, mutant, Delta); the unmutated (B0, B1, Delta) must be ACCEPT (asserted first). Six mutants on the toy sculpt, all NOT_ACCEPT:
undeclared attribute on a covered owner (LAW_FIELD), 3 m horizontal drift (LAW_REGION, LAW_XY), ground owner outside the Delta changes (UNCOVERED_CHANGE), triangle order of a covered owner
(LAW_FIELD, LAW_NOMOVE), collision surface metadata (UNCOVERED_CHANGE, not the intended LAW_FIELD: caught, by a different rule), building vertex (UNCOVERED_CHANGE).
NOT DONE from the planned list (residual R1): +0/-0 inside the Delta, GLB accessor/bufferView extra keys, NORMAL consistency, seam drift within tolerance, one-sided wall change, kerb mutants,
L-OWNGEOM-Z negative set and a real L-OWNGEOM-Z positive control (needs a rules-layer fixture; arrives with V6), L-DERIVED-OWN negatives, malformed verification block beyond check_block unit tests.
Kerb: a consistent fabrication inside the declared cap cannot be recomputed from the products (DESIGN 12.1): ACCEPTED RESIDUAL, not a catch.

## 4. Speed (LOCAL-MEASURED, load 3-11, nice; empty-Delta verify of two builds)
| set | cold | cache miss | cache hit |
|---|---|---|---|
| Fells pier1 | 4.8 s | 6.6 s | 2.2 s |
| Rotterdam slice1 | 6.0 s | 8.6 s | 2.5 s |
| Rotterdam 10-product | 11.3 s (budget 10 s) | 8.8 s (one side cached) | 3.3 s |
A parallel child-process cold load was tried and was SLOWER (13.7 s) under load; removed. Profile of the 10-product cold: features.arrow 2.1 s, provenance 1.0 s, collision 0.7, visual 0.7.
Real runs (Fells window, Delta with stroke polygon + attr_kinds + L-DERIVED-OWN): flata/flatb ACCEPT (8 changed, all covered), flat6 ACCEPT (0 changed), bump15 REJECT (38 changed, 30 covered; the refusal reason is
the building owners and terrain collision xweld, the designed one).

## 5. Decisions and honest accounting
- Ownership stats law: stacked separation is bounded by the vertex move + 2 mm, counters by the piece budget B = 2 ntri(moved) + sum max(pieces): a HYPOTHESIS-level bound, documented in laws.py.
- `products.action_key` is declared free: it is a cache key of the build action, not a property of the bytes.
- Fail-first vs control: the sweep fixes (a)(b) and the six layered mutants are fail-first/negative; the determinism, build_baseline equality, cache/recheck OK paths are positive controls.
- Test totals are in handoffs/VERIFY-3-final.md.

## 6. Residuals and what V5/V6 need
R1 unfinished mutants (section 3). R2 pier1 sampled. R3 10-product cold 11.3 s over the 10 s budget under load (cache hit 3.3 s); features.arrow decode dominates. R4 pickle cache is a trusted local path.
R5 cross-product consistency (e.g. feature positions vs glb vs collision) is only compared per product, not cross-checked. V5/V6 need: DeltaProducer implementations in ops/sculpt.py and rules/isolation.py emitting
Deltas with the recipe digest; wiring `recipe.build_baseline` into compile_region and `record.attach` into the manifest commit; deleting the scene twin / own_change_only gate once verified; re-running
`admission.lint()` as a gate; a rules fixture for the L-OWNGEOM-Z positive control.
