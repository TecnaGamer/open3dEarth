# M0-fix hand-off 3 (final) | implementer Claude Opus | 2026-12-03 | nothing committed

## Result
All HIGH findings R01, R02, R03, R04, R05, R07 fixed fail-first. The cheap parts of R06 and R08 are done. ADR:
compiler/ADR-identity.md. Design notes: compiler/DESIGN_M0.md section 7, compiler/real/DESIGN_M1.md header.
Tests (LOCAL-MEASURED, venv python -I -B, nice 19): 78 OK in 141 s = 36 M0 + 10 M1 + 32 new
(compiler/tests/test_m0_fix.py). Before the fix the new tests gave 20 FAIL + 9 ERROR, with 3-4 guard tests passing
(handoffs/M0-fix-1.md; /home/tecnagamer/open3dearth-data/build/tmp/m0fix/failfirst.txt).

## Rotterdam slice 1 (LOCAL-MEASURED; single runs; machine shared with other agents)
| | before (af1043a) | after (first OK run) | after (final code) |
|---|---|---|---|
| clean wall | 42.3 s (load ~4) | 51.1 s | 139.7 s (load 19-27, contaminated) |
| peak RSS self | 620,660 KiB | 576,988 KiB | 561,328 KiB |
| release bytes | 95,637,570 | 100,194,507 | 100,194,507 |
| out dir | 272,674,839 | n/a | 280,719,263 |
The size growth is provenance.json, 2,611,135 -> 6,820,617 B (rehashable observation bodies), plus the new
ledger.json at 850,905 B. features.json, visual and collision are slightly smaller because 7,455 degenerate triangles
are dropped. The warm rerun takes 3.7 s with 0 actions. verify-region gives OK. test_real confirms that two clean
compiles are byte-identical. Final release 58db785b... Stacked pairs went from 346 to 367, because per-part sampling
now covers narrow overlaps. Ownership status is OK. Timing is NOT a clean comparison; rerun on an idle machine.

## Adapted existing tests (assertion level; invariants kept)
- test_identity_obs Identity: ported to the ledger API. Content updates no longer append events, and the test asserts
  that no decision is added.
- test_compile: the `_fid` helper now reads the ledger; the release file list gains ledger.json.
- test_crash: CURRENT is read through current_release. The "registry" kill point is removed because that write no
  longer exists; the window it covered is tested by R05 no-window.
- test_real collapsed deck: the flattened slab's zero-area sides are dropped before asserting COLLAPSED_STACKED_CROSSING.
  The unfiltered flattened claim must still fail (INVALID_CLAIM).

## Policy decisions made here (PROVISIONAL, documented in code and DESIGN_M0 section 7; reviewer should check)
Coincidence tolerance stays at 50 mm and the design text is aligned to it. An overlap category is significant if it
exceeds 1e-3 m^2 or is at least 1% of the smaller claim. Pieces thinner than 5 mm are boundary contact. Triangles of
1e-6 m^2 or less are invalid; M1 drops triangles of 1.5e-6 m^2 or less after quantization. Steep surfaces
(|n_z| < 0.05) use a facing-aware coplanar test, and back-to-back party walls are allowed. The 5 mm contact rule was
needed for Rotterdam: per-part sampling found an inferred deck ramp crossing a clamped roof on a sub-mm sliver of a
shared BGT boundary, which the old validator skipped silently.

## Residuals / beyond scope (not patched)
- R03: coverage obligations within a declared reconstruction domain and missing-patch detection need a design (DN-C/D).
  Non-coplanar interpenetration of steep surfaces is not checked. Exact predicates are not implemented.
- R01: there is no CLI for ALIAS/SELECT/SPLIT/MERGE decisions (API only), no automatic matching, no retire-on-absence,
  and no legacy registry importer CLI. Old output dirs are refused (recompile into a fresh dir).
- R05: power-loss durability is untested. The supported scope is local POSIX with flock.
- R06: manifest action keys are still opaque (the design claim is narrowed). Cache-binding validation beyond blob
  rehash is not done.
- R08: single host and toolchain only. R09 (collision oracle) is not addressed. R10: variant definitions are in the
  test file docstrings and handoff 1.
- R04: real raster heights are float32 relative NAP values, not absolute coordinates. Adapters still promote them
  without a dedicated precision contract check.
