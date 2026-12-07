# TERR-3-V1 checkpoint 3 (~85 tool calls)
- Baseline (frozen HEAD a8d678c + my files, int3 region) = REG-4: all product files byte-identical, manifest differs only in
  code digest; validator report identical to reg4 (no subcheck delta). out/terr3v1/ber_base.
- Opt-in run 1: CanonicalError (float in report) -> report in int units (mm, permyriad); regression test added.
- Opt-in run 2 (out/terr3v1/ber_v1_bleed): gate PASS, but width applied to all 76 width-eligible segments -> scope bleed
  (drivable area +11 000 m2, bridge_end_steps 15->18, road_headroom 25->30, drivable_slope 208->232 features). Fixed:
  observed width only on treated segments + junction_recheck vs final footprints; dry run: exactly 3 cands change.
- Running: opt-in run 3 (chain2.sh -> chain3.log). Next: valcmp vs base/reg4, tools/eval/terr3v1_compare.py, final handoff.
