# EDIT-18 scores (R0 knob registry)
| criterion | result | label |
|---|---|---|
| region-file keys covered (88) | 88/88 found by AST scan and registered; the 15 regex misses included | LOCAL-MEASURED |
| core knobs / adapter knobs | 117 / 1 (beamng) | LOCAL-MEASURED |
| tuning constants scanned | 453: 11 exempt, 2 registered, 440 legacy (ratchet 440) | LOCAL-MEASURED |
| fail-first | 8 planted read/constant forms + adapter, deleted entry, un-pinned edit, dead knob, ratchet up, ratchet not lowered, smuggling, stale: all fail; baseline copy passes | LOCAL-MEASURED (22 tests pass, 76 s) |
| behaviour change | none: `git archive HEAD` vs working tree compile of fellspoint_place3_pier1 (release 283b199e...) and rotterdam_slice1 (release 8931cddc...): same release ids, `diff -r` of release trees identical | LOCAL-MEASURED |
| digested files touched | none in a generator closure; compiler/cli.py edited (lazy import of compiler.rules.cli, same pattern as `ops`); release ids unchanged | LOCAL-MEASURED |
| bounds curated | 1 core + 1 adapter constant only; param knobs seeded with bounds null | honest gap (R1/R6) |
