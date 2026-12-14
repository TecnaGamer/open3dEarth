# VERIFY-8-REVIEW: third independent review of the declared-delta verifier, now THE terrain.sculpt gate (HEAD ec5c8a0, VERIFY-7)

Role: independent code reviewer, read-only. Nothing under the repo was edited except this file. Nothing was committed. Date 2026-12-14.
Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION.

Read: AGENTS.md; verify1/{DESIGN (sections 3, 9, 10, 12), IMPLEMENTATION_V5, FIX_NOTES2, SCORES, REVIEW2 + disposition}; handoffs/VERIFY-7-final.md, VERIFY-7-2.md;
compiler/verify/{laws, compare, delta, ceilings, recipe, record, cache}.py; ops/sculpt.py (support, SculptProducer); real/pipeline_real.py (_sculpt_gate, compile_region);
build.py diff; tests test_verify_v7.py (all), test_verify.py ToyBase, test_terrain3.py (Toy3, f6/f7/v5, MechanismOffGate); the writers real/scene_osm.py (centrelines)
and scene.py (assertions); the old gate at fbdfce9 (ops/release_diff.py, assertion handling only).

Run constraints: the coordinator paused CPU-heavy work during this review (Earth timing gate). I ran no pytest, no real-release run and no pier1 timing. I ran only
small toy compiles under `nice -n 19`, one process at a time, about 5 s each. The scripts are in /tmp/v8r (two_strokes.py, detail.py, assert_probe.py, many_parts.py),
not in the repo. Items marked DEDUCED below were not run.

## Verdict: CHANGES-REQUIRED (on false REJECT, not on safety)

- False ACCEPT: none found. Within the DESIGN 10 threat model (an honest compiler with bugs), I found no way for a real baseline-to-sculpt difference to escape.
  I checked the uncovered comparison, the region and seam laws, the cross-product derivations, the provenance binding, the layer, recipe and baseline binding,
  the staging order and the cache. The guarantee in DESIGN 10 holds as stated (DEDUCED from code, plus the probes below).
- False REJECT: legitimate sculpts are refused in common cases, and this is now the only gate.
  - H1: any stroke that moves a vertex of an OSM car-road centreline. This covers the generic profile, which is the Fells profile.
  - H2: two disjoint strokes over one terrain tile or one road.
  - M1: eight or more separate stroke areas, and any connected stroke area over 4 km2. These also escape as an untyped exception.
  - H1 is a regression: the retired gate accepted these sculpts.
- These are small, local fixes. They should land before terrain.sculpt is called usable. See "Fitness" at the end.

## HIGH

H1. A legitimate stroke over a car road is refused: the centreline's footprint and surface assertion kinds follow its height kind.
LOCAL-MEASURED (toy, through compile_region). DEDUCED for Fells.
- Where:
  - laws.py:355-366 (`_aspect_violations`) allows a changed kind only for the aspects the producer declares.
  - delta.py:89-90 gives the terrain.sculpt ceiling `aspects` = {"height"}, and sculpt.py:439 declares `["height"]`.
  - The writer, scene_osm.py:442-443, builds `asr = (("footprint", zk), ("height", zk), ("surface", zk), ("width", wk))` with `zk = z_kind(v)`.
    Every aspect except width therefore flips OBSERVED -> INFERRED when the sculpt makes the draped z inferred.
- Scenario: one 8 m `offset` stroke on open toy ground at (265, 45) m crosses Toy Lane (way/900).
  - The compile is REFUSED `OPS_TERRAIN_NEIGHBOUR_CHANGED`, verdict REJECT, with one violation:
    `LAW_FIELD features.arrow road_centerline way/900#cl assertions: the assertion kind of aspect ['footprint', 'surface'] changed`.
  - Measured assertions: B0 `[footprint OBSERVED, height OBSERVED, surface OBSERVED, width INFERRED]` -> B1 `[footprint INFERRED, height INFERRED, surface INFERRED, width INFERRED]`.
  - The terrain tile and the road surface pass (only `height` flips there).
  - Control: the same size stroke at (220, 130), off the road, is COMMITTED with verdict ACCEPT.
- Old gate: fbdfce9 release_diff.py:246 skipped the assertions of a ground feature with a moved vertex, so this was accepted. This is a regression from the
  REVIEW2 L-A fix. That fix was my own suggestion in REVIEW2, and I did not check the centreline writer then.
- Fells (generic profile, fellspoint_place3.json `profile: generic`) emits a centreline for every car way that produced a road surface. A stroke over any such road
  in Fells is refused (DEDUCED). The flata/flatb ACCEPTs are on ground that no centreline crosses.
- Minimal fix: the producer declares the aspects per class from the writer's rule: road_centerline {footprint, height, surface}, other ground classes {height}.
  Bind them with a recomputed derivation instead of a bare permission (S1 style): for road_centerline in B1, kind(footprint) == kind(surface) == kind(height)
  (the writer's rule `zk`), and height is the only independent one.
  Alternatively decide in the compiler that a centreline footprint is not z-derived. That is a semantic choice (owner/designer), not a verifier fix.
- Test: a toy stroke across Toy Lane through compile_region must COMMIT (positive control). The same with `footprint` flipped alone must REJECT.

H2. Two disjoint strokes that share one ground owner (terrain tile or road) are refused as an "overlap". LOCAL-MEASURED (toy, through compile_region).
- Where:
  - sculpt.py:434-441 declares ONE L-ZONLY entry per connected part of the support.
  - compare.py:215-219 (`_resolve`) refuses any (product, owner) that two entries cover.
  - The selector covers an owner when any of its baseline vertices lies in the polygon, and terrain tiles are 100 m (`terrain_tile_mm` 100000 in the Fells regions).
- Scenario: strokes at (220, 130) and (275, 175), 8 m radius, both on open ground in the same 100 m tile.
  - Result: REFUSED, verdict REFUSE, `DELTA_INVALID owner F/terrain/...terrain-tile:E400200N4400100 product collision.o3col is covered by entries 1 and 2 (overlap)`.
  - Each stroke area is legitimate: the first one alone is ACCEPTED (measured).
  - A long road crossing two stroke areas hits the same refusal (DEDUCED).
- Without the overlap refusal, LAW_REGION would still reject: an owner covered by entry 1 with moved vertices in part 2 lies outside entry 1's region (DEDUCED). So simply allowing overlaps is not enough.
- Minimal fix: let one L-ZONLY entry carry a multipolygon region (`polygon_mm` / `region_mm` as a list of rings, holes allowed). The producer then emits ONE entry for
  the whole support. The ceilings check (`covers`) and `_outside_region` already work on any shapely geometry.
  This also removes residual R3 (a loop stroke with a hole is refused today) and the max-entries cap problem in M1.
  Add positive controls: two strokes in one tile; a loop stroke.

## MEDIUM

M1. Producer-side ceiling failures escape the gate untyped, and legitimate large or many-part layers are refused. LOCAL-MEASURED (producer level), DEDUCED (end to end).
- Where:
  - pipeline_real.py:426: `SculptProducer().declare(...)` sits outside any try. A `DeltaError` (a ValueError) propagates out of compile_region raw, not as `OpsError(OPS_TERRAIN_NEIGHBOUR_CHANGED)`.
  - `vcache.load` at pipeline_real.py:433 can also raise `ReleaseRefusal` (for example TIME_CAP) untyped.
- Measured:
  - 7 disjoint strokes give 8 entries, OK.
  - 8 disjoint strokes raise `compiler.verify.delta.DeltaError: producer terrain.sculpt: 9 entries exceed the ceiling 8` (CEILINGS max_entries 8, delta.py:89).
  - The schema allows MAX_STROKES 2000 and paths up to 33.5 km. A single connected part over 4 km2 (`max_area_m2`) raises the same untyped error, for example a 100 m radius regrade along a 20 km road.
  - CURRENT does not move (fail closed), but the refusal has no typed code, and the user cannot tell "refused by design" from "crashed".
- Minimal fix: catch DeltaError / ReleaseRefusal in `_sculpt_gate` and raise `OpsError(SCULPT_CODE, ...)` with the reason.
  The multipolygon entry of H2 removes the parts cap. Raise or document the area ceiling against the stroke budgets (MAX_TOUCHED_NODES) so the static checker refuses
  such a layer up front (`ops check`), not after two compiles.

M2. The S2 mechanism-off harness is real for what it lists, but the list is hand-made, and some mechanisms have no isolating detector. SAME CLASS as REVIEW1 L8 / REVIEW2 M-C (third round, lower severity).
- Real: each of the 28 listed switches (test_verify_v7.py:670-699; the handoff says 29) patches the production function itself, not a stub.
  The detectors assert specific codes and use consistent re-hashes. Reading each pair, I expect at least one detector to fail per switch (DEDUCED; the harness run itself was not repeated, pytest paused).
- Gaps, each a mechanism that no test can catch when it is removed:
  a. Kerb derived-pair rule, laws.py:407-411 (`kerb_raised_vertex_permille == 0` but `kerb_raise_max_mm > 0`): no test anywhere (LOCAL-MEASURED by grep of compiler/tests).
  b. LAW_NOMOVE, laws.py:390-392. Its only nominal test, V7.test_t5_an_attribute_that_follows_no_moved_vertex_is_refused (test_verify_v7.py:363-369), edits a terrain
     tile that lies OUTSIDE the declared polygon. The fstroke support (about 231-269 by 111-149 m) is inside one 100 m tile, so the mutant is caught by UNCOVERED_CHANGE
     (compare.py:310-315), not LAW_NOMOVE. The test also asserts only `!= ACCEPT` (DEDUCED from geometry and code).
     That test replaces the retired metadata "no vertex" case in the handoff table, so that retired item is not truly re-covered.
  c. `binding.baseline_ops_vs_recipe` (test_verify_v7.py:677) uses the switch that turns ALL binding off. Its detector, test_lf_baseline_ops_* (test_verify_v7.py:504-510),
     still fails through the `BASELINE inputs.ops` check (compare.py:114-115), because the toy baseline has no ops input.
     Removing only compare.py:124-130 is not noticed (DEDUCED). The scenario the specific check exists for is not built: a baseline whose ops input equals Delta.baseline_ops, but where that is not recipe(layer).
  d. `_p_manifest_config` is defined (test_verify_v7.py:630) but not registered in MECHANISMS (LOCAL-MEASURED by reading).
  e. Gate wiring (test_terrain3.MechanismOffGate) switches off only "the whole gate" and "the block". These have no switch and, as far as I can find, no test:
     - the layer-bytes == manifest ops input check (pipeline_real.py:406-408);
     - StaleBaseline in the gate path (recipe.py:122);
     - "baseline compile raised -> typed refusal" (pipeline_real.py:424-425).
     test_v5_a_stale_baseline_workspace_is_never_used (test_terrain3.py:752-761) asserts only that another namespace gives another key. It never plants a stale workspace.
- Minimal fix:
  - a: kerb-pair test.
  - b: a mutant on a covered owner with no moved vertex (for example a road inside the polygon), asserting LAW_NOMOVE.
  - c: a baseline built from a layer that keeps one stroke, with Delta.baseline_ops set to its digest, asserting DELTA_BINDING baseline_ops.
  - d: register it.
  - e: tamper the workspace baseline (params, ops input) and the layer bytes between snapshot and gate, and assert the typed refusal.
- Structural change that ends the class: generate the mechanism inventory from code instead of a hand list. An AST scan, like the existing VOCAB scan in
  test_verify_v3, finds every `Violation(...)` / `refuse(...)` / `raise OpsError(...)` emission site under compiler/verify and in `_sculpt_gate`. A test fails when a site
  has no MECHANISMS entry whose switch disables exactly that site (patch by site id), with at least one detector failing.
  As long as the list is written by the implementer, review keeps finding the missing rows.

M3. Cost: the gated sculpt compile is about 3 to 4 times over the DESIGN 9 budget, and pier1 was not measured with the gate. LOCAL-MEASURED by the implementer (not reproduced here; machine load at the time unknown).
- DESIGN 9 budget (ESTIMATE, Fells layer-free compile 28.7 s): cold <= 2.2 x + 10 s = 73 s; warm <= 1.2 x + 10 s = 44 s.
- VERIFY-7-2 measured flata 271 s (cold baseline), flatb 131 s (warm baseline) and bump15 148 s. The handoff gives pier1 only for flags-off byte identity, not gated wall time.
- Unbounded growth (DEDUCED):
  - `<out>.verify/cache` gains one pickled universe per distinct staged B1 (pipeline_real.py:427-428).
  - `<out>.verify/baseline/<key>/out` keeps every baseline generation.
  - A killed compile leaves a `stage-*` copy of all products (TemporaryDirectory, pipeline_real.py:412), and nothing purges these.
- DoS on large strokes: bounded. The verifier has its 600 s cap (REFUSE), `_resolve` checks the deadline, and the area and entry ceilings refuse first (M1).
  The baseline compile has no cap, but it is a normal layer-free compile (DEDUCED).
- Needed: a gated pier1 timing (cold and warm baseline, one process, nice) when the coordinator releases the CPU, plus a break-down (B1 compile / B0 compile or no-op / decode / verify).
  Also a GC rule for `.verify` (keep the newest N baselines; purge `stage-*` and cache entries older than the CURRENT pair).

## LOW

- L1. The freed-field registry's "law" kind is self-certifying (S1 is real for "recomputed", weaker for "law"). DEDUCED.
  - laws.py:670-674: `LOwnDerived` adds `ctx.ran` for EVERY matched stacked freed field before the check runs. A new `FreedField(..., "law", ("R","stacked"))` would be
    reported as derived with no code checking it. `registry_problems` only checks that the name is in LAW_DERIVATIONS.
  - The law-kind derivations (D_FEAT_ATTR_BOUND, D_OWN_*) are caps, not recomputations, as the design allows ("cap, not prediction"). A wrong height-derived attribute inside its bound is accepted.
  - The S1 guarantee "recompute and compare" holds for the cross-artefact fields (collision, GLB, provenance positions/ids/assertions/attrs), not for the derived values.
  - Fix: mark `ran` only at the end of the code that checks each field, and add a registry test that patches each law-kind check to a no-op and expects a failure (M2 structural change).
- L2. The horizontal model checks per-axis magnitude, not direction (laws.py:462-484). A move of up to |dz| * r / R in ANY horizontal direction passes.
  At dz 50 m and r 8 km that is about 63 mm (DEDUCED from the formula). Fail-open only for a buggy sideways move that comes together with a large vertical one.
  Fix (REVIEW2's better option): require B1 ~ B0 moved along its own ellipsoid normal (2 quanta).
- L3. `_aspect_violations` does not check the direction of the freed height kind: INFERRED -> OBSERVED on a sculpted vertex set is accepted (laws.py:361-366, DEDUCED). Fix: a sculpt may only set INFERRED.
- L4. The gate runs iff the compiler reports applied strokes (`ops_full["sculpt_ops"]`, pipeline_real.py:474/620). The run condition therefore comes from the compiler's
  own report, not the layer. If every stroke is warn-skipped, a layered release with switch and ops input is committed with no verification block (by design: nothing was applied).
  Defence in depth: run the gate (or record "no stroke applied") whenever the layer holds a terrain.sculpt line and the switch is on (DEDUCED).
- L5. Re-reads:
  - `_sculpt_gate` reads the layer again from the RAW data root (pipeline_real.py:402; the docstring says "snapshot"). It is digest-checked against the manifest, so a race fails closed.
  - `build_baseline` re-reads the region file (recipe.py:104), which is a TOCTOU against `load_region`. A changed region gives B0/B1 config mismatches, so a false REJECT only.
  - It writes `<layer>.baseline.ops.jsonl` with a non-atomic `write_text` into the data root (recipe.py:109-112; residual R4).
- L6. Recheck reproducibility: the block names the manifest digest of the private workspace baseline. A baseline rebuilt elsewhere, with another ledger history, can
  differ in `identity.ledger` and give BASELINE_MISMATCH (DEDUCED). Document that the recheck needs the gate's own baseline, or exclude the ledger from the bound baseline digest.
- L7. Stale docstring: ceilings.py:9 still names `ops.release_diff.support_local`.

## (a) REVIEW2 items re-checked

| item | state | evidence / bypass tried |
|---|---|---|
| M-A provenance positions | CLOSED | `d_prov_positions` (laws.py:294-303) binds obs.0 `positions_q` to the feature. Only `obs.0.*` is freed (laws.py:177-179); supporting observations stay bit-equal. Reordering observations changes `obs.0.rest` (not freed). Tests a2/a2b use a consistent re-hash and assert the field; MECHANISMS has a switch for each (DEDUCED). |
| L-A assertions | CLOSED for false ACCEPT; caused false REJECT H1 | names fixed, kinds only for declared aspects; feature == observation (`d_assertions_agree`). Direction is unchecked (L3). |
| M-B tolerance | CLOSED (model), residual L2 | `horizontal_allowed_m`; the 5 m at 1 km control passes and the lateral 2 mm test fails (tests read; not run). |
| M-C test debt | PARTIAL | the named M2/H1 tests are fixed; the class remains at the list's edge (M2 above). |
| L-B bow-tie | CLOSED | `_ring_ok` = shapely is_valid and area > 0. |
| L-C tied keys | CLOSED | `#tied-order` record. |
| L-D time cap | CLOSED | the cache honours the deadline; `_resolve` checks it every 500 owners; the per-owner cross loop checks `timeout()`. The seam post loop is bounded, not interruptible (acceptable). |
| L-E switch | CLOSED | `sculpt_region` is empty without `terrain_sculpt == "ops"`. Skipped strokes are still included (over-approximation, documented). |
| L-F | CLOSED | a non-empty Delta without layer bytes is REFUSED (ceilings.py:76-81), except the env-guarded test producer. |
| L-G | rules only, open | not touched by VERIFY-7. |

## (b) S1 and S2

- S1 (registry): real.
  - `freed_match` is the only freeing path.
  - `run_derivations` runs EVERY recomputed derivation for every covered F owner, whatever changed.
  - `unrun_derivations` refuses a freed, changed field whose derivation did not run.
  - The registry test refuses an unknown derivation.
  - Weak spot: the "law" kind self-marks (L1).
- S2 (mechanism-off): real for the listed switches; incomplete list (M2).

## (c) The port

- Staging order: correct. B1 is staged from CAS bytes. The manifest goes through `stage_ledger_identity` (the same helper `commit_generation` uses; the build.py change is a pure refactor).
  Verify runs BEFORE the ops report and `commit_generation`; REJECT/REFUSE raises before anything is published.
- Crash between staging and commit: nothing is published, but `stage-*` leftovers remain (M3).
- Stale `<out>.verify`: `compile_region` re-runs the baseline and `check_baseline_release` checks params, switch and ops input. Any other staleness (inputs, code) is
  caught by `manifest_violations` as a false REJECT, never a false ACCEPT. The test of it is weak (M2e).
- Block honesty: the block binds the core digest of the staged manifest, which equals the committed manifest minus the block. `recheck` against the workspace baseline returns OK in test_v5 (read).
- Producer: declares from the layer bytes, the compile's conv/frame and the region params only. No release argument. The verifier recomputes the region from the layer and r1's manifest config.
- Mixed layers: refused before the gate (`OPS_TERRAIN_REFUSED` "own layer", test_f1_mixed). Note-bearing layers give a pinned baseline layer (R4).
- Coverage/sidecar refusals: unchanged (merge, before the scene). Typed `OPS_TERRAIN_NEIGHBOUR_CHANGED` is still reachable for verdict failures; the producer-side ceiling failures are untyped (M1).

## (d) Deleted paths

- No dangling users of `release_diff`, `locality_violations`, `FeatureDelta` or `_collect_sculpt` in compiler/ (LOCAL-MEASURED by grep). `HEIGHT_DERIVED` stays as the producer declaration.
- Flags-off path: untouched in code. The merge.py and terrain.py changes are comments, and build.py is a refactor. Byte identity on pier1 and rotterdam_slice1 is per the handoff (implementer LOCAL-MEASURED, not reproduced).
- No weaker fallback was found. The one behavioural change versus the old gate is the stricter assertion rule (H1).

## (e) Retired-item table

All rows are re-covered by a test that can fail, except:
- The metadata "no moved vertex" part: its replacement test is caught by UNCOVERED_CHANGE, not LAW_NOMOVE (M2b).
- The collision-only seam: re-covered only through CROSS_PRODUCT, which is acceptable because collision corners are recomputed bit-exact from features; residual R1 is as documented.
- The retired_gate_* tests call `L-ZONLY.positions` directly on synthetic points and assert LAW_REGION; they can fail.

## Same class as REVIEW1/REVIEW2?

- M-A class (freed field not bound): not repeated for this producer. Latent in the registry's "law" kind (L1, LOW).
- M-C / L8 class (mechanisms that no test notices): YES, a third round, at LOW-MEDIUM severity (M2). S2 ended it for the mechanisms it lists but not for the ones it does not.
  Per the disposition rule this goes to the owner. The structural end is the code-generated mechanism inventory described in M2.
- New class, and the second false-REJECT round after REVIEW2 M-B: the producer's allowance is designed and tested on ONE fixture shape (a single stroke on open toy ground).
  H1 and H2 are what that shape cannot show. Structural fix: a committed positive-control corpus through compile_region, where each case must COMMIT:
  stroke across a car road with a centreline; two strokes in one tile; a loop stroke; 8+ strokes; a far-from-origin stroke; kerbs on; a stroke across a tile corner.
  Each new producer rule should come with one such case.

## Fitness

- terrain.sculpt gate with the DESIGN 10 guarantee:
  - SAFE: no false ACCEPT found, and it fails closed everywhere I looked.
  - Not yet USABLE for common sculpts: H1 refuses every stroke over a Fells car road; H2 refuses two strokes on one tile.
  - Fix H1, H2 and M1 (small) with positive controls, then ACCEPT-WITH-RESIDUALS (M2, M3, L1-L7).
- Rules (V6):
  - The design may proceed.
  - The port should wait for: (1) the M2 structural inventory, since V6 adds mechanisms and the hand list will miss them again; (2) the REVIEW2 rules blockers that are still open
    (L-OWNGEOM-Z base ceiling computed from the producer, and L-G painted buildings). L-F is closed.

## Not done (pending the coordinator's CPU release)

- The pytest suite was not run: no reviewer confirmation of the 644-pass total or of MechanismOff.
- No switch-off runs for M2a-c.
- No gated pier1 timing (M3).
- These can be appended here as LOCAL-MEASURED once allowed.

## Coordinator disposition (VERIFY-8-REVIEW, independent Opus reviewer; Codex not used)
CHANGES-REQUIRED for false REJECTs only; no false ACCEPT found inside the DESIGN section 10 guarantee, so the gate is safe (fails closed) but not yet usable for road and multi-stroke sculpts. H1 (road centrelines refused LAW_FIELD), H2 (disjoint strokes on one tile refused as overlap) and M1 (untyped DeltaError for 8+ parts) are a NEW class (allowance tested on one fixture shape) and bounded: VERIFY-9 fixes them with a positive-control corpus through compile_region. M-C/L8 (mechanisms no test notices) is the third round of that class at LOW-MEDIUM; per the standing rule it goes to the owner. Structural end proposed by the reviewer: a mechanism inventory generated from code (every emission site must have a switch). Rules V6 design may proceed; the port waits for the inventory, L-OWNGEOM-Z and L-G.
