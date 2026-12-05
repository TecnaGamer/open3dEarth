# BRG-3 checkpoint 4 | Opus 5.5 | 2026-12-05 | nothing committed

## Done since checkpoint 3
- Resumed after the coordinator pause (probe SIGCONT, finished). Erasmus pand 16fd01722ad2 = 55 m tower at the
  deck's left edge (t 30.6-30.8 m, deck width 30.8 m = ray-cast wmax 30 m + spline overshoot), deck row.
- First compile ber1 (pre-coverage-rule code; now out/brg3/ber0_precover): rc 0, every product file byte-identical
  to INT-1 Bergen 13a7374d... except manifest; validator identical (23 failing subchecks both).
- Found: dcd5 accepted under both REF-2 and the first BRG-3 code with 483/594 m2 deck uncovered (6 m strip, rijbaan
  ray-cast coverage 0). Added DECK_FOOTPRINT_NOT_OWNED (Params.deck_cover_tol 0.02) + test. Deck-outline width trial
  (diag/rot_dcd5trial*.json): 18.0 m2 (3.0 %) uncovered, gate OK -> still rejected; tolerance NOT raised.
- 16 BRG-3 tests + 8 REF-2 OK. frozen/ refreshed. chain.sh restarted (ber1 rot1 ber2 rot2).
- handoffs/BRG-3-final.md drafted (sections 1-3), DESIGN_BRG3.md updated.

## Pause 2 (coordinator game test, ~00:20)
SIGSTOPped my PIDs: 1480753 (rot1 compile python, run_region), 1480117 (its flock), 1478181 (chain.sh, cwd
out/brg3/frozen). Resume: `kill -CONT 1480753 1480117 1478181`. rot1 wall time is invalid (paused); use its CPU.
ber1 (final code): products byte-identical to INT-1 except manifest; validator identical; 114 s wall / 102 s CPU /
1.79 GB.

## Next
Chain results -> compare (scripts/compare.py, valcmp.py) vs INT-1; determinism ber1/ber2, rot1/rot2; full suite once
in frozen/; finish BRG-3-final section 4.
