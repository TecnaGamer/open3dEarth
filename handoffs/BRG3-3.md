# BRG-3 checkpoint 3 | Opus 5.5 | 2026-12-04 | nothing committed

## State
- Coordinator pause (BeamNG test): my only heavy process was the Erasmus probe (flock waiting, PIDs 1395966 zsh,
  1395968 flock), SIGSTOPped. On "resume": `kill -CONT 1395968 1395966`.
- New-mechanism diag (diag/{bergen,rot}_diag_new.json): Nonnekloppen accepted (unchanged); dcd5 ACCEPTED (gate
  OK; was skipped); 285 Floyfjell now rejected ONLY by CONTACT_OVER_LEVEL0_PRISM with OSM way/375966018 on a deck
  contact row (7.55 m2; deck has no slab clearance anywhere: slab_runs 0); its approach carve (346 cells, 362 m2,
  4 OSM buildings) passes the exact window gate in trial D. Erasmus still CONTACT pand 16fd01722ad2 1.3 m2, not
  carvable (deck or deck-adjacent row; probe pending), R2-05 gate failures behind it. Nygardstangen 8 groups +
  V/III: unchanged rejections (junction), now with every rule listed.
- DESIGN_BRG3.md written. Frozen code copy out/brg3/frozen (git archive HEAD 7ab66d9 + BRG-3 integrate.py /
  scene_sites.py); others are editing pipeline_real.py etc. in the working tree concurrently, so compiles use frozen.
- scripts/chain.sh ready: ber1 rot1 ber2 rot2 (compile + validate *1), configs = INT-1 integrated configs unchanged.

## Next
Resume -> chain.sh; compare features/validator with INT-1 releases (ber 13a7374d..., rot 500fce03...); per-file
determinism ber1/ber2, rot1/rot2; final report.
