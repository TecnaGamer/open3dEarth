# REV-1 final (implementer, Sonnet 5.5). Not committed. Labels: LOCAL-MEASURED unless noted.

## Verified / refuted
| # | Claim | Verdict | Evidence |
|---|---|---|---|
| 1 | aggregate(): PASS+NOT_CHECKED -> PASS | VERIFIED | compiler/validate/report.py aggregate() (only all-NOT_CHECKED gives NOT_CHECKED); run.py main_cli returned `{PASS:0, NOT_CHECKED:0}` (old line ~137) |
| 1b | exit 0 on NOT_CHECKED | VERIFIED | same line; real runs always had NOT_CHECKED subchecks (watertight, lane_drivability, ...) yet exit 0 |
| 2a | scene / ownership / validators cache keyed by code | REFUTED (already keyed) | pipeline_real.code_digest in _versions(); ownership_exact.implementation_identity (pipeline_real ownership action); validate/report.code_digest + shared_code_digest in cache_key (run.py) |
| 2b | feature, features, visual, collision, provenance actions keyed only by version string | VERIFIED | pipeline_real.py b.run(...) calls and pipeline.py b.run(...) passed only *_BUILDER_VERSION + data inputs; editing products.py / products_real.py without a bump hit the cache |
| 2c | instances/assets/materials | PARTLY | keyed by assets.code_digest (_m3v_digest) but not by products.py/product_formats.py which instance_rows/pf.instances_arrow use: VERIFIED gap for those shared modules, fixed (products_code) |
| 2d | delivery/package | REFUTED as a cache | delivery.package has no action cache; recomputes every call from release bytes, records level+codec_version in delivery.json; DELIVERY_VERSION gates only the schema read in unpack() |
| 3 | AUTHORITY_RE accepts 'o3e\n' | VERIFIED | identity.py:28 `^...$` + `.match` in IdentityLedger.__init__; fail-first test fails with match, passes with fullmatch |
| 3b | other `$` regexes | VERIFIED same pattern: workspace RELEASE_NAME_RE/DIGEST_RE/HEX_RE (.match, many sites), build.py RELEASE_NAME_RE, coordinates.py epoch, markings/lanes _CODE, assets/furniture _NUM, workspace _LEDGER_TAIL (.search with `$`). NOT changed (harmless or search-based or a file I must not touch): bridges/group.py _DECK/_NEXT (.search on refline ids), scene_no.py:1280 and buildings_detail.py:1911 (`\s*$` already tolerates whitespace by design) |
| 4 | CI lists | see below |

## Changes
- compiler/identity.py, workspace.py, build.py, coordinates.py, real/markings/lanes.py, real/assets/furniture.py: `fullmatch` (and `\Z` for _LEDGER_TAIL).
- compiler/validate/report.py: `overall()`, `classify_unchecked()`, `exit_code()`, state constants. run.py: report gains `overall`, `overall_state` (existing `status` unchanged, legacy aggregate); CLI flags `--release-kind {standard,publication}`, `--allow-incomplete`; compiler/cli.py help text. Report is written before exit in every case (failed outputs inspectable). Docs: docs/VALIDATION_BASELINE.md section "Overall states and exit codes" incl. explicit statement that exact ownership/this suite is not a general solid-intersection / coverage / continuity / clearance / drivability certification.
- compiler/products.py `code_digest(extra)`, real/products_real.py `code_digest()`; pipeline.py and real/pipeline_real.py add `"code"` to the inputs of feature:*, features, visual, collision, provenance (and `products_code` to M3-V instances/materials). Computed once per compile. Side effect (DEDUCED): one-time cache miss for existing build dirs; release digests of existing releases will change on rebuild because action keys are recorded.
- tests: compiler/tests/test_rev1.py (7 tests): trailing newline (fail-first confirmed by reverting identity fix), overall states/exit codes, CLI integrity exit 4 with --allow-incomplete, product cache miss on digest change without version bump, digest tracks file bytes.
- .github/workflows/tests.yml: file list below (manual/PR only, timeout 20 min kept).

## Mandatory vs optional (release kinds)
standard: mandatory = every check except source_fidelity, landing_crosscheck (optional, need raw sources / PROJ grids). publication: all checks mandatory. NOT_CHECKED classes: NOT_APPLICABLE (no such feature population; counted), KNOWN_GAP (listed in overall.not_certified: watertight, solid_self_intersection, border_coverage, road_source_coverage, navigational_clearance, lane_drivability, network_topology, elevated_edge_steps, portal_cut_edge_steps, road_centreline_vs_source, pier_vs_source), SOURCE_UNAVAILABLE, UNCLASSIFIED (fail-closed -> INCOMPLETE). A `--checks` subset omitting a mandatory check is INCOMPLETE (exit 3).

## Exit codes (`compiler validate`)
| state | exit |
|---|---|
| COMPLETE_PASS | 0 |
| FAIL (validator FAIL) | 1 |
| usage error (unknown check) | 2 |
| INCOMPLETE | 3 (0 with --allow-incomplete) |
| integrity FAIL (release unreadable/digest mismatch) | 4 (never overridden) |
| PASS_WITH_OPTIONAL_UNAVAILABLE | 5 (0 with --allow-incomplete) |
Behaviour change: scripts that relied on exit 0 for NOT_CHECKED-only releases now get 3 or 5 unless they pass --allow-incomplete (no in-repo caller found besides tools/perf/run_region.py, which uses validate_release and was not touched; it reads `status`, still unchanged).

## Item 4: tests needing no external geographic data
Method: each file run alone under bwrap with open3dearth-data/{raw,derived,cache,out,viewer} replaced by empty tmpfs (python env and build/tmp kept). PASS without data (rc=0): test_brg1 test_brg2 test_compile test_coordinates test_crash test_edge1 test_geodesy(11 skipped) test_identity_obs test_m0_fix test_m0_s1 test_m1_fix test_m2a(13 skipped) test_m2c(4 skipped) test_m3b2 test_m3b3 test_m3k test_m3t test_m3t2 test_m3t3 test_m3v test_m3v2 test_mark1 test_mark2 test_ownership test_ownership_exact(145 s) test_planetary test_pointcloud(needs local pdal: excluded from CI) test_product_formats test_real(7 skipped) test_ref1 test_ref2 test_validate test_validate2 test_rev1.
Need data (error without it): test_bergen, test_evidence (setUp compiles Bergen / geodesy grids). test_m3b not run (another agent is editing it).
Workflow now runs: test_compile test_crash test_coordinates test_edge1 test_identity_obs test_m0_fix test_m0_s1 test_m1_fix test_ownership test_ownership_exact test_planetary test_product_formats test_validate test_validate2 test_rev1 test_geodesy test_ref1 test_ref2 test_mark1 test_mark2 test_m3k test_m3t test_m3t2 test_m3t3 test_m3v test_m3v2 test_m3b2 test_m3b3 test_brg1 test_brg2 test_m2a test_m2c test_real. Measured sequential runtime locally about 4-5 min (sum of per-file times) (dominated by test_ownership_exact 145 s); CI runner time unmeasured (ESTIMATE <15 min). Caveat: the local sandbox keeps the pinned py env, so CI's lock-installed environment (pyarrow, zstd on 3.14, etc.) was NOT verified; first PR run is the real test.

## Residuals
- code digest covers products.py, product_formats.py, canon.py, coordinates.py (+products_real.py, normals.py): a change in another transitively imported module is not covered (same limitation as validator shared_code_digest style; DEDUCED).
- NOT_APPLICABLE classification is by subcheck id, so a bug that silently yields "no features" is not detected by overall().
- Full suite (nice 19, one thread): Ran 541 tests in 1114 s, OK (skipped=6, expected failures=17), includes test_m3b as it was on disk at the time.
