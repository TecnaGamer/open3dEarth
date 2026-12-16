# R0-wasm-browser handoff 1 (final). 2026-12-15, about 9:15 PM EST

## Done
- Built the 4 wasm builds offline (`cargo rustc --offline`) into scratch only. No `target/` or `Cargo.lock` in the
  repo, and native/o3e-bench is unchanged. The builds are deterministic.
- New harness:
  - compiler/instr/js/bench_browser_run.mjs: driver with a 127.0.0.1 server, browser launch, HOLD polling, digest
    gate and aggregation.
  - bench_browser_page.mjs: the main-thread orchestrator.
  - bench_browser_worker.mjs: cold, warm and real-tile modes.
- Ran Chromium 157 and Firefox 160, 9 restarts each (fresh profile each), headless with no GPU, nice 19, inside a
  loopback-only network namespace. All digests matched in every restart.
- Results are in research/places/r0/wasm_browser/{NOTES.txt, chromium/, firefox/}. NOTES has the tables, the
  conclusion and the caveats.
- Test: compiler/tests/test_r0bench_browser.py (3 passed in 5.0 s). It has a short Chromium smoke test, a fail-first
  check (a perturbed pinned digest leads to VOID, exit 2) and a verifyRestart unit test.

## Key results (LOCAL-MEASURED, JS/WASM; Chromium | Firefox)
- K1: warm 1.83 | 1.37; cold 1.29 | 1.02 (tie). Ship-eligible.
- K2: warm 3.0 | 5.6; cold 1.5 | 1.16. Ship-eligible.
- K3 checked: warm 1.00 | 0.86; cold 1.37 | 0.94. Fails the gate in Firefox: not ship.
- K3 unchecked: warm 2.97 | 2.55; cold 2.09 | 1.36. Ship-eligible, but only with overflow excluded by up-front range
  validation plus wrapping ops.
- Overflow checks cost +190-200 % warm on K3 in both browsers and 16 % or less on K1/K2. SIMD gives no useful gain,
  so scalar is the baseline.
- The real first facade tile (2_0_0) takes 217-307 ms cold, dominated by the JS facade expander and quantise. The
  K1+K2+K3 proxy is 13-22 ms. The kernel ratios do not settle whether to port the real expander.

## Assumptions and caveats
- No WASM expander exists, so the first-tile WASM side is a proxy: K1+K2+K3 in one worker, one module load, outputs
  copied out. The real JS reader path was measured alongside it for scale.
- bench_kernels.mjs is served with its `node:fs` import line replaced by a stub. The kernels are byte-identical.
- Phase B cold samples are process-warm. Only phase A is first-in-process (each implementation first 3 times per
  browser).
- One machine, shared, load 0.4-2.8. Firefox's timer is 20 us.

## Open questions and residuals
- The Firefox root-tile stalls (90-120 ms in module import or tables fetch in 8 of 9 restarts) and the K2 simd-off
  anomaly in Chromium were not investigated.
- The site handler in bench_browser_run checks the joined path prefix, not realpath, so symlinks inside the site are
  followed. That is acceptable for local read-only data.
- BENCH_NOTES.txt was not edited (outside my write scope). The coordinator may want a pointer added from its REVIEW
  paragraph to wasm_browser/NOTES.txt.
- .gitignore still lacks `native/**/target/` (review residual, outside my scope).

## Failed attempts
- `nice -n 19` gives 15 here because the agent shell starts at nice -4. The driver now calls setPriority(19) itself.
- Chromium aborted (SIGABRT) when TMPDIR was long (pytest), because its singleton socket path overflows sun_path.
  The driver now gives the browser TMPDIR=/tmp when TMPDIR is longer than 60 characters. Signal exits are also
  detected now (before this, a signal exit hung the driver).

## Remaining
- None for this task. Nothing is committed.
