# WEB-3 checkpoint 2 (2026-12-14 21:47)

## New since checkpoint 1
- Bug found by the first real build: `self._frame` (seed frame) shadowed the Facades method `_frame` -> every facade build
  failed, flags off included. Renamed `_seed_frame`; AST regression test added (test_web3_seed 10 pass). heavy1 killed (own
  session), restarted as heavy1b.sh for the remaining steps.
- Identity (LOCAL-MEASURED): compile of fellspoint_place3_pier1 (10 digests incl. ledger + manifest) and rotterdam_slice1
  (7) identical HEAD archive vs working tree, manifests identical too. Flags-off adapter build of the cv9 release (generic
  flag set, route fells4): 221 of 221 files byte-identical HEAD vs working tree (web3/gen_off_head vs gen_off_repo).
- Fail-first: all of test_web3_seed / zone / jobs fail on the HEAD tree (9 / 18 / 18 failed), pass on the working tree.
- Generic level web3/build_generic: stable seed on (fallback 0), roof elements 1,179 prior / 0 observed,
  scan.generic_problems = [] ; the WEB-1 open level is refused by the same gate (6 problems).
- Leak baseline (scratchpad leak3.py, scalar errors only): WEB-2 blend site E1 48.6/47.8 m, hard site 32.2/31.6 m,
  know-nothing baselines 264-332 m.

## Running
- heavy1b (build_open with the flag), then heavy2 (chunk runs s1x1, s2x2 with --stable-seed --overlay-dirty, then b1x1,
  b2x2 without) -- pid files in <data>/web3. Do NOT edit compiler/adapters while heavy2 runs (overlay is read per run).

## Remaining
Site build (site.sh <out> --zone-core generic --generic-build <data>/web3/build_generic), leak3 on it, browser + shots with
scratchpad viewcheck3.py, compare runs, C numbers, final docs, cleanup.
