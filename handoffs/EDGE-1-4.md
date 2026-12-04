# EDGE-1 checkpoint 4 | 2026-12-03 | nothing committed

- Releases: out/edge1/bergen/build (ede5c64e1129...), out/edge1/rotterdam/build (1d9c460e87bd...), gate OK both
  (stacked 1221 / 1373). Double compile build2 + final validations running (bvzat499j); then full suite once.
- pier_bearing: exact bearing-point gap (deck triangles clipped to footprint) + basis from source (BGT pijler =
  observed_position). Rotterdam 9/9 bearing (gap -0.1..51.0 mm), Bergen 33/33 (50.7-51.9 mm).
- clearance: floating decks (no bearing pier, no abutment) = structural defect before observation gap.
- Renders: out/edge1/render_{rot,ber}_{before,after}; 4 copied to docs/screens/edge1/ (38-166 KB).
- DESIGN note: compiler/validate/DESIGN_EDGE1.md. Remaining: baseline section, final handoff.
