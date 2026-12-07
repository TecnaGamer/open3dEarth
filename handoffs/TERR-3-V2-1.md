# TERR-3-V2 checkpoint 1 (~27 tool calls). Not committed.
Done:
- compiler/real/corridor_v1.py: opt-in keys under params.corridor_v1 (absent from DEFAULTS so V1 config/report unchanged):
  inferred_width {mode lanes|fixed}, dg_max_mm 300, dg_step_mm 250, dg_report_mm [150,300,500]. Functions
  inferred_width (capped at legacy w), displacement (max_t |a+bt - G| over |t|<=hw, edges incl., 0.25 m), step_evidence.
  plan(): no_observed_width parts become INFERRED candidates (observed units processed first, so V1 stretches unchanged);
  per core D_g register (rep.dg_register), reject dg_exceeds_limit / narrowing_exceeds_ring; ring extended to reach
  legacy edge; treated inferred segments: w/width_source/width_evidence=INFERRED on full-weight platform only;
  rep.inferred_rejected_by_street_mm.
- scene_no._road: inferred -> step corridor-v2-width-inferred@1, no NVDB width inputs in provenance, attr width_evidence.
- pipeline_real.step_effects -> corridor_v1.step_evidence(region) (equal to STEP_EVIDENCE for V1 regions).
- compiler/tests/test_terr3v2.py 8 OK (first run: 2 errors TypeError + 1 threshold fail); test_terr3v1 17 OK.
Next: region files bergen_slice1_terr3v2_{lanes,w50,w40}.json; frozen tree out/terr3v2/frozen (git archive HEAD 4066811
+ my 5 files); dry-run plan per width; compiles + validates (flock, timeout); V1 byte-identity check; eval tool
tools/eval/terr3v2_compare.py (clusters from reg4 15 m cells); final handoff.
