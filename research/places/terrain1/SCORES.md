# TERRAIN-1 scores (T0 + T1 + T2 gate; nothing committed). Labels: LOCAL-MEASURED unless stated.

| criterion (design 6) | result |
|---|---|
| A1 flag off: product files byte-identical to `git archive HEAD` | Fells pier1: assets/collision/features/instances/ledger/materials/ownership/provenance/visual identical; rotterdam_slice1: collision/features/ledger/ownership/provenance/visual identical. manifest.json differs in ONE field, `/adapter/version/code` (digest of compiler/real/*.py: terrain.py, scene_no.py, shore_surface.py were edited), so the release id MOVES (pier1 283b199e -> cb1ccd27; rotterdam 8931cddc -> b18cfd59). Script: research/places/terrain1/identity.sh |
| A1 zero delta | toy: zero-dz stroke gives byte-identical visual.glb/collision/features/instances vs layer-free (test_c); release id differs because the pinned ops layer and region param are identity inputs (HYPOTHESIS that equal ids are wanted; design text says equal id, impossible while params + ops input are digested) |
| A2 evaluator | determinism, order by id, level absolute within 0.6 mm, ramp plane, smooth, path-sample invariance: tests. JS port / parity vectors NOT DONE (T3) |
| A3 Fells window | 15 m bump (+2 m, hardness 300) at 95 m E / 375 m N of the public window: L holds, ground classes z-only, 0 topology changes. 10-stroke x 3-place x all-modes matrix NOT DONE (one stroke measured) |
| A4 mutants and refusal fixtures | 37 tests in compiler/tests/test_terrain1.py; each artefact (features, glb, collision, instances) mutant killed and missed when that artefact is skipped; 1-quantum far shift, ground topology change, horizontal move, presence mismatch, margin 0, byte patches of collision.o3col and visual.glb, decoder failure, evaluator mutant lifting ground 100 m away (compile refuses) |
| A5 fidelity preview vs compile | NOT DONE (needs the editor tool, T3) |
| A6 source immutability | DEM sha256 unchanged around a sculpted compile (test_b); Field copy, input array unchanged (test) |
| A8 performance | see below |

## Fells public window (cell 2 m, kerbs on, 1059 features; machine load average 2-3, `nice`)
- B0 layer-free compile 28.7 s; B1 sculpted compile 36.8 s (the compile also builds the layer-free baseline scene for the scene-level gate: two scene builds in one compile; the design's 15 s was a quieter machine / one scene); released-artefact verify 1.3 s.
- Changed: 8 of 1059 features (design 2.3 at a different spot: 21 of 1059): 2 buildings, 2 footways, 1 kerb, 1 road, 1 road_centerline, 1 terrain tile. 1051 of 1059 GLB nodes bit-identical. 0 unchanged features had a vertex inside the support. No feature with a topology change.
- Farthest moved vertex from the support: ground classes <= 4.24 m (terrain tile), 3.4 m footway; buildings: nearest vertex 0 m (a long building has vertices up to 83 m away: the whole building lifts with its base, allowed by the feature-level rule).
- INVESTIGATED FINDING: the first run was REFUSED by the scene-level gate. Terrain vertices 4.24 m beyond the support moved by 0.07 to 3.6 mm, beyond the design's policy margin sqrt(2)*cell + 1 = 3.83 m. Cause (code read + data): `kerb_osm.offset` (raise_mode deficit) reads `ground_z` at the NEAREST KERB POINT, up to kerb_band + kerb_blend = 4.5 m from the vertex. So the dependency reach is a property of the code, not noise. The margin is now `sqrt(2)*cell + 1 m + terrain.sculpt_reach_mm(P)` (4.5 m with kerbs on, 0 without), derived from registered knobs, not tuned to pass; margin 8.33 m for this region. Rerun: ok, 8 changed, all inside.

## Residual risk / not done
- Allowed-set margin is a stated policy (one-hop building coupling is not a proof); other ground readers with long reach (road grading windows, shore_surface bands, `road_grading_window_cells` > 1) are not added to the reach unless kerbs: fail closed means a false refusal, never a false accept.
- Corridor_v1 regions refuse every stroke (conservative). Railways / `man_made=bridge` are not loaded by the generic OSM adapter, so not detected as structures.
- Private-zone refusal exists as a hook (`Ctx.private`, `sculpt.refusals(private=)`), NOT wired to the editor Seal (compiler/ops/ui untouched); the editor privacy gate does not yet inspect `path` points.
- Not written: `z_rule dtm_field+sculpt` attribute and an explicit sculpt provenance step (sculpted nodes only flip the Field `inferred` flag); the AUTHORED label (later, items 31/32); JS port; editor tool; region-scale terrain; the verify step is a function (`release_diff.verify`) and not yet invoked by the UI/CLI after a Save (T3/T4 wiring).
- Another agent's EDIT-21 work (schema duplicate-member message) makes `test_ops.py::test_duplicate_json_members_are_refused` fail; unrelated to this change (171 other tests pass).


## TERRAIN-3 update (answers REVIEW.md; LOCAL-MEASURED)
- Tests: compiler/tests/test_terrain3.py 36 new + test_terrain1.py 34 (static scan hardened: aliases, getattr strings, same-function `T = finish_field(T)` rule, planted mutants). Full run test_ops, ui1, editor3d, edit9..12/15/19/21, terrain1, terrain3, rules_coverage: 334 passed (12 min 40 s). Registry coverage green, no new knob.
- Fail-first: test_terrain3.py against a `git archive HEAD` copy: 28 of 36 fail there (the rest are controls); 3 of the 36 are weakened by the HEAD signature shim and so are not fail-first evidence.
- Flag off (identity.sh, HEAD archive vs tree): Fells pier1 and rotterdam_slice1 products identical except manifest.json (adapter code digest moves; release ids pier1 cb1ccd27 -> d4b4721f, rotterdam b18cfd59 -> 4e6b567d). Same single-field difference class as TERRAIN-1.
- Fells 15 m stroke re-verified with the new verify on the existing B0/B1 releases (made by the TERRAIN-1 compile, NOT recompiled through the new in-compile gate): ok, 8 of 1059 changed, 1051 GLB nodes identical, ground classes <= 5.9 m, building up to 83 m (whole building lifts). Finding during re-measure: `kerb_raised_vertex_permille` / `kerb_raise_max_mm` are heights-derived aggregates; now classed as height-derived (release_diff.HEIGHT_DERIVED) after the first re-run falsely refused. No toy test exercises this (toy has no kerbs).
- Residuals: shore case and kerb-derived attributes untested on the toy (Fells only, measured once); no fresh in-compile Fells run of the new gate; mixed layers refused rather than supported; non-ground dependency rule is a policy, not a proof; Python-only decoder; fells_measure.py parameters updated to the new verify signature.
