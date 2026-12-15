# WEB-3 checkpoint 1 (2026-12-14 21:29)

## Done
- Design note research/places/web3/DESIGN_NOTES.md (A, B, C invariants; written before code).
- A: adapter flag `--facade-stable-seed` (run.py, build.py, facade.py seed_keys / ecef_wall_key / Facades._seed, matlib seed_of).
  Flags-off path unchanged by construction (seed None -> feature id; house key old format). First draft (ECEF plane offset)
  rejected: tilted normals x 6,400 km vector. Tests compiler/tests/test_web3_seed.py 9 pass (+1 real-run skip).
- B: compiler/web/scan.py GenericRef, generic_problems, check_markers, scan_tile(generic, marks); build.py load_generic,
  assemble(generic=...), build_site(zone_core, generic_build); CLI --zone-core/--generic-build (build + scan-site).
  Tests compiler/tests/test_web3_zone.py 18 pass (+1 real-site skip).
- C: compiler/web/chunks.py JobTable (atomic, flock, recover stale/reused pid/missing output), run_jobs (workers, HOLD soft/
  hard, memory admission), kill_session, build_run on the job table, peak RSS via wait4, dirty overlay into the scratch repo,
  facade_signature + compare() per-class / tolerance / facade metrics. Tests compiler/tests/test_web3_jobs.py 18 pass.
- Regression: test_web1 + test_web2_edge + test_web2_chunks + test_web3_jobs: 60 passed.

## Running (own pid, setsid): <data>/web3/heavy1.sh (pid file heavy1.pid), log heavy1.out
Sequence: ident compiles pier1/rotterdam head vs repo (ident/*.digests.json), adapter flags-off head vs repo (gen_off_head,
gen_off_repo), generic level flag-on (build_generic), open level flag-on (build_open).

## Remaining
1. Compare ident digests + manifests; compare gen_off_head vs gen_off_repo packages (sha256 of all files).
2. Fail-first proof: copy test_web3_*.py into <data>/web3/headtree/compiler/tests and run (must fail there).
3. Chunk runs with flag: chunk-build --stable-seed --overlay-dirty, grid 1x1 -> web3/chunks/s1x1, 2x2 -> s2x2; compare.
4. Site: build --zone-core generic --generic-build web3/build_generic --build web3/build_open -> web3/site; leak estimators
   (scratchpad leak3.py); browser measure, shots to research/places/web3/shots/ (frustum check vs zone + band).
5. C plan numbers into DESIGN_NOTES section 5; handoffs/WEB-3-final.md; delete intermediates; df.
