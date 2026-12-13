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


## TERRAIN-5 update (REDESIGN.md; answers REVIEW2.md = TERRAIN-4 review; nothing committed). Labels: LOCAL-MEASURED unless stated.

### What changed in kind (not another repair round)
Root cause: the gate certified a POLICY (distance margin, wall hop, blanket height-derived exemption, assumed coverage), i.e. a hand-written model of how
the compiler derives things (the EDIT-6 failure class). TERRAIN-5 scope = what is verifiable EXACTLY: a sculpt may change only the z of ground-class
vertices inside the reach (+ a compiler-declared closed set of height-derived metadata on features that own a moved vertex, each bounded by its declared
rule); EVERY non-ground feature must be bit-identical in every artefact, else the compile is refused. Deleted: the non-ground margin policy, the wall hop
(`sculpt.wall_pairs`), the `release_diff.HEIGHT_DERIVED` prefix exemption, the scene-level twin `Ctx._collect_sculpt` (and its second baseline scene).

### The seven review items
| # | item | result | fail-first at 4d8d4bf? |
|---|---|---|---|
| 1 | deny verdict on warm scene cache | `pipeline_real._sculpt_private_gate` runs in `compile_region` on the decoded stroke list after the scene (cached or built), before the gate; test compiles once without a zone, adds the zone, recompiles the SAME output and proves the scene builder was not re-entered | yes (test_t5_private_zone_is_checked_on_a_warm_scene_cache) |
| 2 | structure coverage established | new `ops/coverage.py` derives coverage from the acquisition sidecar's declared Overpass query (tiny grammar; unrecognised = proves nothing). Fells Point OSM file: node+way+relation(bbox) `out body geom` = covers every class over its box (region window is inside it). Bergen file: no node statements and no layer/covered/location/man_made=bridge statements, single-filter rule not met = proves NOTHING, every stroke refused (the review's missing standalone man_made=bridge). Toy fixture declares a covering query. Trust point: the sidecar's query text is the acquisition record (sha256-bound to the payload), not re-verified against the file | yes (test_f4_stroke_whose_clearance_leaves_the_surveyed_box... now derives from a declared smaller box; fails at HEAD) |
| 3 | strict decoders | bufferView keys allowlist (byteStride, other buffer refused); GLB extras.feature_id reconciled with the Arrow id of the same (class,key); instance rows must be exactly the features carrying asset_id, asset_id/class/anchor must equal the feature's attributes and asset must be in the asset index; observation ids, assertion names, attributes are compared for non-ground features. Mutants applied to BOTH builds (invisible to the diff) | yes (bytestride, feature_id, asset, rows) |
| 4 | seam across artefacts | `seam_violations` per artefact (features, GLB, collision), groups from the baseline's coincident vertices, sculpted build read at the same vertex slots (also removes the old 1 micrometre re-grouping hole: a vertical move shifts ENU x/y by up to ~13 um) | GLB: yes on real bytes; collision: synthetic (a welded real file cannot crack one surface; labelled so in the test); yes at HEAD |
| 5 | cap before baseline; _line_um | baseline is built once, by the gate, after the planner (scene twin deleted, so no baseline scene before the cap check); ambiguity band is relative (`_eps`: max(1e-6, 1e-13*x)); probe cross=den=291552141710404 -> 17,074,898,000 um exact, plus 300 random pairs against Python integers | yes (probe + cap-before-baseline); the random isqrt/ramp-division test passes at HEAD too (guard, NOT fail-first) |
| 6 | height-derived / one hop | no non-ground exemptions at all; 4 declared metadata names with rule bounds (`terrain.HEIGHT_DERIVED`: share -> ceil(1000 m/n)+1, max -> D+1 mm), allowed only on a ground feature with a moved vertex, name set must match | yes (metadata bounds, no-hop unit, building-row stroke refused) |
| 7 | CURRENT preserved; shim; identity | test with a pre-existing CURRENT: gate failure leaves CURRENT and every release byte unchanged (passes at HEAD too: regression guard, NOT fail-first); the HEAD-signature shim removed from test_terrain3 (every test calls RD.verify directly); identity.sh compares file sets both ways | n/a |

Fail-first accounting: new/changed tests run against `git archive 4d8d4bf` + the new test files: 15 fail there (the 14 above + the no-hop unit test); the
controls (test_t5_pair_control_passes), `test_t5_isqrt_and_ramp_division_exact_on_large_values` and `test_t5_a_failed_gate_leaves_an_existing_current_untouched`
pass at HEAD and are NOT fail-first. `test_t5_undeclared_attribute_on_a_moved_ground_feature_is_refused` mutates the in-memory Release (an on-disk Arrow
attribute edit was not built): weaker than the others. The TERRAIN-3 `signature shim` weakened tests are now ordinary calls.

### Tests
test_ops, ui1, editor3d, edit9..12, edit15, edit19, edit21, terrain1, terrain3, rules_coverage: 349 passed (5 min 53 s). No new knob; registry coverage green.
Toy compile tests moved to flat open ground (a stroke on the building row is REFUSED, test_t5_a_building_that_would_change_is_refused).

### Fells measurements under the new scope (cell 2 m, kerbs on, 1059 features; compile ~35-49 s wall including the gate's baseline compile)
- The TERRAIN-1 15 m stroke (+2 m, 95 m E / 375 m N of the window origin) is now REFUSED: `building way/295068250 would change (features, glb, collision)` (2 violations: two buildings read the lifted ground). Nothing is published. This is the honest v1 behaviour: sculpting next to buildings is not supported yet.
- Flat-ground strokes, ACCEPTED by the in-compile gate (candidates chosen from the baseline release: >= 20 m from any non-ground vertex):
  flata = offset +1 m, R 8 m at (362430000, 4349810000): 2 of 1059 features changed (2 terrain tiles), 1057 of 1059 GLB nodes bit-identical;
  flatb = offset +1 m, R 6 m at (362420000, 4349800000): 2 terrain tiles, 1057 GLB nodes identical. Declared metadata moved: z_inferred_permille (+20, +26 / +7, +11 permille) and once kerb_raised_vertex_permille (-1), all inside the share bound.
  A stroke at (362380000, 4349500000) was accepted but changed NOTHING (the point is water: no ground geometry there): accepted-and-inert, reported so.
- Not measured: kerb-raise strokes (stroke covering kerbs), road grading windows; the ground classes road/footway/kerb were not changed by either accepted stroke.

### Residuals
JS/other-platform determinism unverified; Python-only verifier; the four height-derived names and their rules are a TRUST point in the compiler registry (a wrong declaration widens what can ride along, bounded numerically); coverage query text is the acquisition record's claim; collision-only seam crack tested synthetically; no recompute/dependency registry (buildings, trees, shore refused wholesale), so a stroke near any non-ground feature that reads the changed nodes fails the compile after a full compile (no cheap pre-check; ~40 s); toy-only coverage for the on-disk attribute-ride-along mutant; mixed layers still refused.

### Flag-off identity (identity.sh, previous revision 4d8d4bf archive vs tree; file sets compared both ways)
Fells pier1 (10 files) and rotterdam_slice1 (7 files): file sets equal; every product file byte-identical; manifest.json differs in ONE field, `/adapter/version/code`
(code digest moved; release ids pier1 d4b4721f -> 1ea4945f, rotterdam 4e6b567d -> efe928ef). Same class of difference as TERRAIN-1/3.
