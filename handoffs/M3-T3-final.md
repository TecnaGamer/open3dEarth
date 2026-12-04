# M3-T3 final hand-back (2026-12-04)

Design: compiler/real/DESIGN_M3T3.md (sections 1-7). Checkpoints: handoffs/M3-T3-{1..5}.md. Numbers are LOCAL-MEASURED
unless labelled. Machine load was 1-6 from other agents.

## Deliverables
| region | release (double compile) | status | release B | collision / features / glb / prov / manifest / ownership / ledger B | wall s | peak RSS KiB |
|---|---|---|---|---|---|---|
| Rotterdam | fd4a2159b4ae... == fd4a2159b4ae... (byte-identical) | OK | 79,529,059 | 16,682,460 / 23,018,954 / 30,473,760 / 7,578,645 / 563,381 / 359,829 / 852,030 | 345.7 / 286.1 | 2,395,260 |
| Bergen | c689edb5... vs af72e1f5... | OK | 55,020,170 | 12,991,320 / 16,269,602 / 20,723,452 / 4,079,746 / 284,033 / 293,824 / 378,193 | 86.4 / 88.9 | 1,809,700 |

- Bergen: every product file is byte-identical. The manifests differ only in `code`, because MARK-1 committed compiler
  changes between the two compiles (same situation as EDGE-1).
- Builds are in out/m3t3/{rotterdam,bergen}/build and build2. Region pair: compiler/real/regions/{rotterdam,bergen}_slice1_tin.json
  - TIN eps 100, walkable_class on, kerbs off, deck_clamp_ref "cell".
  - The canonical and legacy configs are unchanged; generator: build/tmp/m3t3/mkreg.py.
- Release size equals M3-T2 TIN (79.5 / 55.0 MB).
- Validator tables: out/m3t3/table_{rotterdam,bergen}.md. Before = M3-T2 TIN under the old and the new validator; after = M3-T3 build.
  Reports are in out/m3t3/reports/.
- Renders: out/m3t3/render_{rotterdam,bergen}. Screens (4): docs/screens/m3t3/:
  - footway collision class;
  - TIN aerial;
  - TIN wireframe;
  - Bergen portal.
  There are no kerb close-ups, because kerbs are not shipped.

## Results per task
1. Walkable-only class: shipped. 251 Bergen footways, 280k Rotterdam footway triangles.
   - road_road now applies to drivable pairs only. drivable|walkable joints are a new "kerb" kind (limit 0.25 m).
   - Rotterdam road_road max 0.027 -> 0.00004 m. Drivable slope area over the limit 5966 -> 662 m2.
   - Drivable graph components: Rotterdam 29 -> 33, Bergen 18 -> 14 (footways leave the graph by design).
   - Kerbs: implemented (KerbTinField two-domain ground plus kerbs.py, gated params) but NOT shipped. They fail the exact gate.
     - Evidence: 15.9 km of kerb faces would be built, 8.4 km of them with OBSERVED height. Observed step p50 0.072 m.
     - Iterations: 413 -> 7 -> 18 -> 7 errors (DESIGN section 6).
     - Root cause: per-face CDT slivers along boundary chains turn steep wherever z along the chain kinks. A vertical kerb face
       on that line, facing the same way within T, is one surface to the gate.
     - Fix options:
       - (a) triangulate draped faces without boundary-only triangles (construction only);
       - (b) make the kerb face part of the carriageway owner;
       - (c) add a gate policy for a declared kerb.
       (b) and (c) are ownership decisions for the coordinator.
     - Experimental config: rotterdam_slice1_tin_kerbs.json.
2. Joint-step suspicion: it was a VALIDATOR ERROR, now fixed.
   - continuity@2 adds same-level occlusion. wall_closure@3 adds an exact adjacency rule (val-policy@5 now).
   - Walkable max 0.104 -> 0.015 m (Rotterdam) and 0.071 -> 0.016 m (Bergen). Bergen road_road joints over 0.05 m: 2 -> 0.
   - No real step was lost: the lost joints are all <= 35 mm. Mutation tests are in place.
3. TIN regressions.
   - Bergen tunnel_mouth FAIL and most of the step_edge/void growth were probe artefacts.
     - Rotterdam step_edge 74.5 -> 17.2 m (quadtree 13.6 m), void 0.46 -> 0.001 m.
     - Bergen tunnel_mouth PASS, void 0.84 -> 0.04 m.
   - Rotterdam elevated_edge 1408 m: 776 m of it comes from 2 near-vertical deck slivers in feature 0499 (per-cell clamp jumps).
     - The continuous clamp removes them, but it makes an abutment wall coincide with a steep footway triangle (gate ERROR, the
       same sliver class).
     - Default stays "cell"; the switch is deck_clamp_ref.
   - Bergen overhang 37.6 -> 122 m: missing deck side walls along landing blends (REF scope). Recorded, not patched.
   - Non-manifold building 1222: building module. Not analysed.
4. Breaklines: not implemented (needs constrained edges in the TIN). Shorelines are already constrained; documented.
5. Folded from M3-V2.
   - continuity@3: centrelines are selected by class.
   - wall_closure@4 / coverage@4: instance proxies are solids, not floors. Fail-first mutation tests added.
   - Real residual: one Bergen OSM tree at a tunnel mouth (0.09 m). Reported only.
Tests: 115 OK (test_m3t3 26 plus the validate, edge1, m3t, m3t2, m3v and ref2 suites).

## Hooks in shared files
- scene.py: kerbs import and STEP_EVIDENCE.
  - kerbs.carriage_sources passed in _adaptive_terrain.
  - kerbs.surface_class at 2 sites.
  - kerbs.drape_fn at 2 drape sites.
  - kerbs.setup and kerbs.emit.
  - footway added to the _relations lower classes.
  - continuous_clamp (deck_clamp_ref) and level0_cell_bound_bilinear, used in clamp_ref.
- scene_no.py: WALK_ROLES, footway class in _road, LOWER_CLASSES.
- compiler/real/continuity.py, materials.py, viewer.py, assets/instances.py: class lists.
- research/BNE_REUSE.md: appended (kerbs).

## Files
New:
- compiler/real/kerbs.py, compiler/real/DESIGN_M3T3.md, compiler/tests/test_m3t3.py
- compiler/real/regions/{rotterdam,bergen}_slice1_tin.json, rotterdam_slice1_tin_kerbs.json
- docs/screens/m3t3/*.png (4)
- handoffs/M3-T3-{1,2,3,4,5,final}.md
- build/tmp/m3t3/* (scripts)

Edited:
- compiler/validate/{continuity,closure,policy,coverage,fidelity,landing,clearance}.py
- compiler/real/terrain_adaptive.py
- compiler/tests/test_validate.py (centreline fixture declares its class)
- plus the hooks above
