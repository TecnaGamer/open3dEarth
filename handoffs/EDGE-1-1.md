# EDGE-1 checkpoint 1 | implementer Claude Opus 5.5 | 2026-12-03 | nothing committed

## Done (investigation only)
- Read VALIDATION_BASELINE (After M2-c), M2-c-3, VAL-2-2, DESIGN_M2c, DESIGN_VAL2, reviews/M2-review.md (coordinator
  folded R2-03/04/06/07/08 into EDGE-1; R2-01/02/05 NOT to be started: listed open).
- Rotterdam rot_a5 elevated_edge unclosed 4268 m, 47 features (LOCAL-MEASURED, probe build/tmp/edge1/probe_attrs2.py):
  BGT kunstwerkdeel_vlak `steiger` / `ponton` (plus_type ponton) at relatieveHoogteligging 1-2, emitted as TOP-ONLY
  surfaces (no vertical, no down-facing triangles). Heights: AHN fit ~1.4-3.9 m (stop = water at ~0 m), or bridge rule
  plateau 7.30 m (level 1) / 11.30 m (level 2) via deck_plateau_ramp_clamp (water clearance cone). A pontoon at 7.3 m
  is a HEIGHT defect of the bridge rule applied to floating structures (DEDUCED), not a closure defect.
  Level 1-3 BGT wegdeel footpaths (2403 248 m, 2292, 2410, 2409, 2422, 2293, 2301, 2424, 2538) and deck_surface grass at
  level 2 (0494): elevated travel surfaces with no carrying bridge_structure. bridge_structure 1034: 7.8 m.
- Bergen ber_a5: 412 m, all bridge_structure sides along landing blends (solid decks): missing structure, overlaps
  R2-02 (joint walls) -> classify, do not build.

## Plan
A landing@2 (policy-derived interim 50 mm, contact-interval population, per-end distribution collision+visual,
  declared discontinuities, claims diagnostic only). B wall_closure@2 semantic classes + surface_model declaration in
  scene.py/scene_no.py. C pier bearing (gap policy, as-built bearing, derived count labels). D cache keys (R2-08).
  E sidecar dependency set + fit-influence provenance (R2-06). Then compile both regions to out/edge1, validate, docs.
