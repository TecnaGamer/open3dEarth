# VERIFY-7 / V5: the verifier is THE gate of terrain.sculpt inside compile_region

Task VERIFY-7 (implementer). Base HEAD fbdfce9. Design source: DESIGN.md section 11 (V5), REVIEW2.md and its disposition. Labels: LOCAL-MEASURED = run in this
session on this machine; DEDUCED = argued from code.

## 1. Invariant and the ONE mechanism

Invariant: CURRENT may advance with a terrain.sculpt layer only if the RELEASED products of that compile differ from the layer-free build only inside the
allowance the producer declared from its causal inputs, as judged by the verifier (compiler/verify), which never sees the producer.

Mechanism (one, replacing three): `pipeline_real._sculpt_gate`, run on the STAGED products before `commit_generation`:

1. B0 = `verify.recipe.build_baseline` (the same region minus experimental ops and switches; layer-free when the layer holds only strokes), compiled by
   `compile_region` into the private sibling workspace `<out>.verify/baseline/<key>/out`, key = digest(baseline region, recipe, namespace). The release is
   checked against its own manifest (`check_baseline_release`) before use: a stale workspace is refused, never reused.
2. B1 = the products of THIS compile (CAS bytes named by `prod`) + the ledger snapshot + the manifest exactly as the commit will publish it
   (`build.stage_ledger_identity`, idempotent, the same helper `commit_generation` calls).
3. Delta = `ops.sculpt.SculptProducer().declare(layer_bytes, {conv, frame}, params)`: ground-z-only entries, one per connected part of
   `support_local(support_polygon(strokes), locality_margin_m(cell, reach))`, plus the derived-ownership entry; params (attrs, kinds, aspects) from
   `terrain.HEIGHT_DERIVED`; layer digest, recipe digest, baseline_ops digest, producer closure digest. No release argument exists.
4. Verdict = `verify.compare.verify(B0, B1, Delta, layer_ops=bytes, cache_dir=<ws>/cache)`.
   ACCEPT -> `record.make_block` goes into `manifest["verification"]` and is published by the SAME commit (one commit, no second write).
   REJECT / REFUSE / baseline cannot be built / layer is not the manifest's ops input -> `OpsError("OPS_TERRAIN_NEIGHBOUR_CHANGED")` carrying the verifier
   violations (codes from verify.report.VOCAB in `problems`); nothing is published; CURRENT does not move (fail closed, no override).

The layer bytes are the compile's ONE read (`sources.open_input` snapshot) and are checked equal to the manifest's `ops` input digest before use.

## 2. Cost rule (DEDUCED + LOCAL-MEASURED)

The gate runs only when `ops_full["sculpt_ops"]` is non-empty (unchanged condition). A flags-off compile, a note-only layer and every other ops layer never
create `<out>.verify` (tests: test_terrain3 `test_v5_flags_off_compile_has_no_verification_and_no_workspace`, `test_v5_a_layer_without_sculpt_strokes_does_not_run_the_verifier`).
Byte identity of flags-off products against a clean `git archive HEAD`: see handoffs/VERIFY-7-final.md (pier1, rotterdam_slice1).
Real Fells wall time through compile_region (LOCAL-MEASURED, cold baseline workspace for flata, shared baseline for flatb): flata 271 s, flatb 131 s,
bump15 refused after 148 s.

## 3. What was retired, and what replaced it

See handoffs/VERIFY-7-final.md (table with replacing test ids). Summary: `ops/release_diff.py` (a second decoder, a second diff, the metadata
whitelist = the HEIGHT_DERIVED exemption path, the seam check) is deleted; `sculpt.locality_violations` and `sculpt.FeatureDelta` are deleted; the scene-level
twin was already gone (TERRAIN-5) and a test now pins that. `terrain.HEIGHT_DERIVED` STAYS: it is the producer's declaration (read by `verify.delta`), no longer an
exemption table of a second judge. `support_local` and `BOUNDARY_SLACK_M` moved to `ops/sculpt.py` (pure geometry the producer and the verifier's region
recomputation share).

## 4. Failure cases considered

| case | handling |
|---|---|
| baseline compile raises / baseline workspace stale | `OpsError` (fail closed) / `StaleBaseline` refused, never reused |
| crash between verify and commit | nothing published before `commit_generation`; the workspace holds only a reproducible baseline |
| layer file replaced during the compile | the gate uses the snapshot bytes; digest equality with the manifest input is asserted |
| second compile of the same layer | warm baseline (workspace) + verifier cache; the block is deterministic so `commit_generation` stays a warm no-op |
| other namespace | own baseline key (namespace is in the key) |
| layer region with a hole (loop stroke) | declared exterior ring is larger than the recomputed region -> DELTA_INVALID -> refused (fail closed; residual R3) |

## 5. Residuals

R1 collision-only seam crack is covered by the shared seam loop over all products and by the collision cross-product test, not by a dedicated collision seam
test (the synthetic RD test was retired). R2 the block records `layered_core_digest` of the manifest WITHOUT the block, so the committed release name differs from
the staged directory name used for verification (by construction). R3 a stroke whose union has a hole cannot be expressed as one simple ring; the gate refuses it.
R4 `<out>.verify` is a sibling workspace the user must not delete during a compile (it is keyed and rebuilt if missing).
