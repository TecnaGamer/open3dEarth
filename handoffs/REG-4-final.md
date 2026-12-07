# REG-4 final (measurement, Sonnet 5.5, 2026-12-07). HEAD 76471b0 frozen at out/reg4/frozen. Nothing committed, rendered or published.
Data and scripts: /home/tecnagamer/open3dearth-data/out/reg4/ (chain.sh, cmp_all.sh, mdiff.py, raw/, attr-{ber,rot}/, pkg/, slope_*). Configs *_slice1_int3.json, method as REG-3; one run each, heavy lock, nice 19, <=2 threads, timeout 2400.
Releases: Bergen 3caa2ab6622410e83c4ebc2e81cf78fb0709b181cf6e916d92b2574d6981e2de (REG-3 a538dbd8); Rotterdam da5521efed7f205b3ba5b58923efa64b93d6ce9bab78e12fb4266069e2b69b55 (REG-3 4bdb5d50).

## Products and validators (LOCAL-MEASURED)
- Both regions: 11 of 12 files sha256-IDENTICAL to REG-3 (assets, bridges, collision, features, instances, ledger, markings, materials, ownership, provenance, visual). Only manifest.json differs (bridges.json no longer differs).
- manifest diff, both regions, only: /adapter/version/code, /config/derived_products/markings/code, /config/instances, /config/refline, and action_key of assets.glb, instances.arrow, markings.json, materials.json. Cause (DEDUCED): code digests moved by BRG-4 S2/S2b (refline), S4 (markings), KERB-2 (instances), pipeline_real edits (RUST-3b); not bisected per commit.
- Validator: Bergen FAIL, 26 failing subchecks; Rotterdam FAIL, 22 failing. Same sets as REG-3; valcmp2.py reports no status or n_findings delta.
- Bridges: Bergen 1 accepted (bru703759791, group report identical: conformed 225, edit_max 5096 mm, piers replanned 0), 10 rejected; Rotterdam 0 accepted, 2 rejected. All rejected entries identical to REG-3:
  - Bergen: 272321214/376/377 FREE_END_AT_FOREIGN_STRUCTURE x1; 285 CONTACT_OVER_LEVEL0_PRISM x1; 374 and 420 DECK_DECK_OVERLAP x1 + FREE_END x1; 379 DECK x3 + FREE_END x2; 381 DECK x1 + FREE_END x2; 383 DECK x2 + FREE_END x2; 386 DECK x2 + FREE_END x1.
  - Rotterdam: 600676461 DECK_FOOTPRINT_NOT_OWNED x9; 600892247 CONTACT_OVER_LEVEL0_PRISM x1 + DECK_FOOTPRINT_NOT_OWNED x31.

## Drivable grade (terr3a_slope_analysis.py, plan area; stage A only)
JSON output is equal for the reg3 and reg4 releases in both regions.
| grade (tan) | Bergen % | Rotterdam % |
|---|---|---|
| 0-0.05 | 50.9 | 93.4 |
| 0.05-0.10 | 22.1 | 5.2 |
| 0.10-0.15 | 8.5 | 0.7 |
| 0.15-0.25 | 5.2 | 0.4 |
| 0.25-0.5 | 5.0 | 0.2 |
| 0.5-1 | 4.9 | 0.1 |
| >=1 | 3.5 | 0.0 |
Over 0.15: Bergen 23948 of 129106 m2 (18.55 %), >45 deg 4452 m2; Rotterdam 662 of 90708 m2 (0.73 %), >45 deg 20.5 m2. Max grade 9.52 / 8.64.

## Cost (LOCAL-MEASURED; GB = ru_maxrss_kib/1e6)
| run | wall s | CPU s | peak RSS GB | REG-3 wall/CPU/RSS | REG-2 |
|---|---|---|---|---|---|
| Bergen compile | 163 | 153 | 1.79 | 329/240/1.59 | 195/174/1.78 |
| Bergen validate | 69 | 68 | 1.13 | 74/72/1.13 | |
| Rotterdam compile | 745 | 726 | 2.72 | 1254/1097/2.67 | CPU 877, 2.4 |
| Rotterdam validate | 80 | 80 | 2.18 | 86/84/2.18 | |
- REG-4 load about 1, major faults <= 93; REG-3 load 9-25 with 0.55M (Bergen) / 1.23M (Rotterdam) major faults in compile. So REG-3's CPU growth was machine contention/paging, not code (DEDUCED; resolves its open HYPOTHESIS). Rotterdam RSS +13 % vs REG-2 remains unattributed.
- Sizes, bytes, uncompressed / package (zstd level 19, manifest stored uncompressed): Bergen 91,672,400 / 29,561,608; Rotterdam 121,975,092 / 44,905,219. Both identical to REG-3 releases packaged with the same current code (per-file uncompressed sizes also identical).

## Native gate, O3E_NATIVE_GATE=shadow (2 threads)
Second compile into the same warm output: executed 1 action (ownership), same release digest, one log record per region (raw/{ber,rot}_shadow.jsonl).
- Bergen: 0 mismatches; box_pairs 1,673,836; classify_pairs 1,621,959; signed-zero-only diffs 348 (accepted class); run 22 s wall, RSS 1.09 GB.
- Rotterdam: 0 mismatches; box_pairs 8,349,743; classify_pairs 8,161,532; signed-zero-only 1510; run 66 s wall, RSS 2.20 GB. (Closes the RUST-3b gap "Rotterdam real shadow not re-run"; kerbs variant not run.)
- Library rebuilt offline -j 2 from frozen HEAD into out/reg4/rust-target; sha256 7936adee... equals the existing shared build.

## Attribution (`compiler attribution`)
Both status OK, distribution BLOCKED.
- Bergen unresolved: HOYDEDATA_PROJECT_RESTRICTION, HOYDEDATA_WCS_LICENCE, NVDB_NLOD_IN_ODBL, NVDB_NLOD_VERSION, ODBL_4_6_OFFER, ODBL_PACKAGE_CLASSIFICATION.
- Rotterdam unresolved: ODBL_4_6_OFFER, ODBL_PACKAGE_CLASSIFICATION, PDOK_ORTHO_MEASUREMENT.

## Not covered
Opt-in paths (brg4/brg4b configs, kerbs, accel mode), verify-region/determinism repeat, test suite, Windows/macOS. Timings are single runs.
