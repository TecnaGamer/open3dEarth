# BRG-3 checkpoint 2 | Opus 5.5 | 2026-12-04 | nothing committed

## Done since checkpoint 1
- Rotterdam base cached (656 s, 2953 features). scripts/nl_discover.py: 12 deck groups in the scene; only 710e
  (Erasmus), dcd5 (fit axis nwb:600676461), 7bbdb (13.7 m2 footway) have an NWB axis; e4d8 (footway beside Erasmus)
  and 599f only cross an NWB line; 7 BGT 'structure'-only groups have no centreline (source data limitation).
- diag/rot_diag.json (old code): erasmus CONTACT pand 1.3 m2 masks the R2-05 problem (trial gate: 10
  DOUBLE_OWNERSHIP, banded pand parts + pand under the refline deck); dcd5 ACCEPTED (gate OK) when given its fit
  axis 600676461 -> its skip was configuration only; ge4d8 bogus candidate (Erasmus line).
- Implemented (compiler/real/refline/integrate.py, originals in out/brg3/orig/): Params.cell_ownership (default True;
  False = REF-2 rule); occupies() = ONE prism predicate; prism_index (level <= 0, both facings); truncation only by
  centre-third occupation; carve_cells (approach cells only, never deck-adjacent, centreline carve = declared
  conflict CARVE_ON_CENTRELINE); C/F/conform segments from owned cells (+ carve edges); group_features drops carved
  cells (compacted); conflicts(): height-aware CONTACT test; ONE register (all rules evaluated, conflict_codes);
  FREE_END only for non_group_elevated ends; carve report (cells, edges, area, owners).
- scene_sites.nl_sites: empty wvk -> deck fit axis_source nwb:<id> (wvk_basis recorded).
- compiler/tests/test_brg3.py 15 tests OK (+ test_ref2 8 OK); fail-first assertions run the REF-2 rule in-suite.

## Running
scripts/run_diag2.sh -> diag/{bergen,rot}_diag_new.{json,log}.

## Next
Regression table from new diag; DESIGN_BRG3.md; compiles out/brg3/{ber,rot}{,2} with configs base/*_brg3*.json;
validate vs INT-1 releases; determinism; final report.
