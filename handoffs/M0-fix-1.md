# M0-fix checkpoint 1 | implementer Claude Opus | 2026-12-03

## Done
- Baseline Rotterdam clean compile (pre-fix code af1043a, LOCAL-MEASURED, load avg ~4, nice 19): 42.3 s wall,
  peak RSS 620,660 KiB, release 95,637,570 B, out dir 272,674,839 B, 2949 features, release 0a6d8004...
- Fail-first tests written: compiler/tests/test_m0_fix.py (32 tests). Run against pre-fix code: 20 FAIL + 9 ERROR,
  3 pass (guards: tessellation threshold, exact-rational forward oracle, raw permutation; update-crash test also
  passes after a test bug fix = guard). Record: /home/tecnagamer/open3dearth-data/build/tmp/m0fix/failfirst.txt
  Substantive pre-fix failures (stable API): R01 alternate-birth IDs differ; R01 state loss re-genesis/no fail-closed;
  R03 tiny coplanar, coincident vertical, opposite-order overlaps, empty claim crash; R04 int64-min/uint64/1e300
  sentinels, inverse unchecked, tie parity, frame/CRS labels; R05 registry-kill STALE window, repair dangling CURRENT,
  malformed pointer, no-fcntl unlocked, interleaved verify; R06 manifest missing product, list cache entry crash;
  R07 unknown terms/licence mismatch/mislabeled OBSERVED, writable arrays, no rehashable bodies.
  Errors by API absence (new ledger API): R01 multi-source/lineage, opaque serials; R02 all four.

## Plan (remaining)
identity.IdentityLedger (sole authority) -> workspace pointer/ledger-in-release (build/pipeline) -> ownership gates
(M0 + scaled) -> coordinates -> terms/evidence gate + immutable observations -> adapt M1 + M0 tests -> ADR -> measure.
