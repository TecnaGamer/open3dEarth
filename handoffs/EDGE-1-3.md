# EDGE-1 checkpoint 3 | 2026-12-03 | nothing committed

## Done since checkpoint 2
- Pier bearing: VAL-2/M2-c premise "gate allows contact" is FALSE for flat pairs (LOCAL-MEASURED): pier_top_gap 0
  failed the Bergen gate (DOUBLE_OWNERSHIP flat, bridge_structure x bridge_pier, min |dz| 7-43 mm). ownership_exact
  docstring: back-to-back allowed only for STEEP pairs; flat pieces within T=50 mm are one surface. Decision:
  pier_top_gap_mm 51 (= T + 1 mm) in both region configs; scene._plan_pier: bearing mode (gap < 2T) puts the head
  at exact footprint min underside - 51 mm, floored to mm, NOT the 2T lattice; deck_ceiling(exact=True) clips deck
  triangles to the footprint (test_edge1). Provenance step pier-bearing@1 (INFERS). Validator pier_tops now =
  as-built bearing (gap at bearing point <= 0.10 m provisional), gap_max over head, basis observed/inferred.
- clearance@2: spans between BEARING piers only; bridge_support = measured structural defects; new
  bridge_support_observation_gap = spans over NVDB Lengste spenn where positions are unavailable and candidates were
  not placed. ground_contact@3 pier_evidence: DERIVED labels, both lengths, candidate accounting (count_basis rows
  from scene_no build_piers), bearing count.
- R2-08: cache key = whole policy record + shared compiler code digest (transitive relative imports: product_formats,
  coordinates, workspace, canon, identity, store, build) + runtime identity (python, numpy, shapely, geos, pyarrow,
  pyproj, proj) + raw source / PROJ grid sha256 for source_fidelity & landing_crosscheck. Warm-vs-cold test.
- R2-06: load_deck_fits requires DECK_FIT_DEPENDENCIES present (empty/missing map fails); fit influence (codes 1-4 or
  w_rule < 1) keeps the PC-1 provenance with step deck-z-fit-influenced@1 + attr deck_fit_influence_permille.
- First Bergen compile with bearing (lattice-free, coarse min): gate OK, 21/33 bearing, gap p50 84 mm; exact-min
  version not yet compiled. Rotterdam compile running (started before the exact-min edit: must rebuild).

## Next
Rebuild both regions (build + build2), validate, before/after tables, renders, full suite, baseline, final handoff.
