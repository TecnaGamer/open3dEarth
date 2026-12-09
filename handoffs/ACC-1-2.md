# ACC-1 checkpoint 2 (code and tests written; first real run queued on the heavy lock), 2026-12-09

Done since ACC-1-1:
- tools/eval/scorecard.py (score / compare / table), docs/ACCURACY.md, compiler/tests/test_acc1.py (21 tests OK).
- Fail-first evidence: the first version of make_metric coerced n with int(), so n = 1.5 became 1 silently;
  test_out_of_range_n_refused failed on it (1 failure of 21), fixed (only numpy integers are coerced).
- Reference files (data root, not repo): `<data>/acc1/refs/{config_fells,config_rotterdam,facade_labels_fells,
  game_fells6}.json`; run script `<data>/acc1/run_acc1.sh [fells6 fells8 pier1 gen1 demo35 compare]`.
- Rotterdam: release `<data>/out/reg4/rot/releases/da5521ef...`, shapes `<data>/derived/demo14b_shapes_2026-12-07/
  building_shapes.json` (sha 4744a5d9), lidar `<data>/derived/demo14_shapes_2026-12-07/work/ahn5_crop_frame.npz`
  (frame e4f7e43d = demo35 frame; class 6 = building; no return numbers).

Next: wait for the lock (other agents' builds queued), run pier1, debug on real data, run the other four, compare,
write research/places/ACCURACY_BASELINE.md and handoffs/ACC-1-final.md.
