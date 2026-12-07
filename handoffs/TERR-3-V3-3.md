# TERR-3-V3 checkpoint 3 (~85 tool calls). Not committed.
- V1 run 1 nonlocal_change diagnosed (diag_v1.log): TIN face straddling tile line N6733900 re-binned 0.243 m2 between
  two tiles. Fix: judge treats the unowned remainder as ONE surface for I2/I3; tiles whose extent changed are extent
  receivers (near the change), unexplained tile change raises. Test RemainderRebinning added (cell 0, 50 m tiles).
  DESIGN section 7 updated.
- Final-code compiles so far: ber_w50 (OBS 109.6 m + INF 540.0 m, 2 rounds, 204 s), ber_w40 (OBS 109.6 + INF 621.0 m,
  208 s). ber_lanes run 1 used the pre-remainder judge (216 m nonlocal) -> rerun in chain3 with ber_v1 and ber_base.
- Validator (current validator, vs ber_base): w50 no status/n worse; w40 drivable_slope n 208->209, holes_below_floor
  10007->10012 (n 19 equal).
- Running: chain2 (re-validate saved V2 = before), chain3 (v1, lanes, base final code), evalchain (w50, w40, v1, lanes).
