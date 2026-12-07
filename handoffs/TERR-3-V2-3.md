# TERR-3-V2 checkpoint 3 (~95 tool calls). Not committed.
- Review fixes verified on Bergen (out/terr3v2, frozen = HEAD 4066811 + my files):
  - ber_base (default int3): all 11 product files byte-identical to reg4; the manifest differs only in
    adapter.version.code. Validator: 0 deltas vs reg4 (80 subchecks).
  - ber_v1f (fixed V1): compile OK (gate). Vs reg4: statuses and n_findings identical; area_over_limit 23947.58 ->
    23946.22; largest_component_area_share 0.83403 -> 0.83412; markings 1750 -> 1752. Treated 109.3 m (3 stretches).
    Platform crossfall p95 0.043 -> 0.023, area over 0.15 1.38 -> 0.13 m2. Audit: 10 in-zone features labelled; 3 trees
    unlabelled (instance-ground@1 reads the delivered ground; residual).
- ber_v2_w40: compile OK (gate). Treated 681 m INFERRED (19 stretches) + 109 m OBSERVED.
  - drivable_slope area_over_limit 23947.6 -> 23770.7 m2, but drivable area -1179 m2.
  - All-class over 0.15: -32.7 m2 only, i.e. most of the drivable drop is area that changed class.
  - NOT green vs reg4: drivable_slope n 208 -> 209 (Zander Kaaes gate, treated, 0.40 m2 at max grade 0.152);
    drivable_graph largest_component_area_share 0.83403 -> 0.83250; ground_holes holes_below_floor 433 -> 435 (n equal).
  - Cluster 1 (C1): 16 643 -> 16 517 m2 (160 m treated). Cluster 3: 1 809 -> 1 780 m2. Others about unchanged.
- Running: chain (w50 validate, lanes compile+validate), then eval_w50 / eval_lanes (eval.sh, compare tool).
- Remaining: summaries for w50/lanes (scratchpad v2tools/summ.py), final handoff TERR-3-V2-final.md, hand back.
