# ACC-1b checkpoint 1 (2026-12-11). NOTE: task id ACC-1 was used on 2026-12-09 (scorecard); this task's files are ACC-1b-* so those records stay.
Done: read prior (ACCURACY_BASELINE, DEMO-14/14b, TREE-1/2, MARK-2, HGT-1, G6-1, ROOF-1); PREREG.md (sha in PREREG.sha256) written before results;
scripts research/places/acc1/scripts/{common,bld_measure,bld_summary,bld_gates}.py; private zone file in data root only (build/tmp/acc1/privzone.json, 45 m).
Part A done (LOCAL-MEASURED, level 28b out/ground16, 1143 buildings outside zone): 37 buildings "off" (>=30 m2 and >=15 % of cells > 2 m error), all boxes;
 73 % of off area is 5 G6-only refusals (footprint change 0.05-0.11 m2, 0.2-0.5 mm per m of edge) incl. Pendry head/wing; 22 head/wing candidates, 13 refused by A1;
 115 of 318 boxes lidar-pitched drawn flat. Scorecard cannot decode the tree-policy build (raises), so own scripts used.
Remaining: trees (lidar peaks + NAIP 2023 NDVI vs 18 generated), markings (OSM expectation + aerial windows A,B,C), renders in out/acc1/, REPORT.md, final handoff, check_public_text.
Data: build/tmp/acc1/bld_rows.json (per-building rows).
