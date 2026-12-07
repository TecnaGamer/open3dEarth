# TERR-3-V3 checkpoint 2 (~60 tool calls). Not committed.
- Frozen tree out/terr3v3/frozen = git archive HEAD f7ca926 + my files; HEAD test tree out/terr3v3/headtest.
- Fail-first evidence: headtest (HEAD + test_terr3v3.py) 7/9 fail (spiral now probes the true start cap: 68.74 mm,
  matches R-TERR3V2); frozen 40/40 corridor tests pass.
- ber_base (int3, my code): 11 product files byte-identical to reg4; manifest diff = adapter code digest + markings
  code digest/action_key (DET-1 in HEAD, not this task). Validator: VAL-1 changes reg4 measurements, so all comparisons
  use the current validator (ber_base_validate).
- ber_v1 (my code): gate OK (rc 0), 227 s vs 172 s base; 2 stretches 84.9 m (HEAD 109.3 m): one 24.8 m stretch
  rejected `nonlocal_change`, 2 judge rounds. Diagnosing (scratchpad diag.py -> out/terr3v3/diag_v1.pkl/log);
  added report.judge_rejections evidence (item, area, position) to corridor_v1.
- Running: chain.sh (lanes/w50/w40 compile+validate), chain2.sh (re-validate saved V2 releases = "before").
Next: explain nonlocal_change (suspect TIN faces straddling 100 m terrain-tile lines, re-binned when a zone outline
splits them), decide fix, recompile affected variants, eval (tools/eval/terr3v3_compare.py), final handoff.
