# TREE-1 checkpoint 2 (2026-12-10): credibility measurement done, verdict INSUFFICIENT EVIDENCE (lidar-only)

Pre-registration sha256 (TREE-1-1) unchanged: 054b3802910273af991eff35e55f6e6a1bdabf8c40cf5bd03f7a6ed64421e245.
Script <data>/build/tmp/tree1/measure_tree1.py (outside the repo; owner-only city layer read as evaluation truth,
aggregate counts only). Outputs: overview_dev.json, diag.py, diag2.py in the same directory.

## Results (LOCAL-MEASURED)
- Truth T: 346 live records of 551 (115 empty pits, 90 vacant/stump excluded). All 346 inside scope E.
- Released 787: 488 in E (299 unscored), 380 in E and street zone Z.
- Development half (E): precision 0.276 (69/250); E and Z 0.342 (69/202); yards (E, not Z) 0/48.
  Classes (dev, E and Z): A OSM 0.50 (5/10); B row 0.35 (45/127); C other 0.29 (19/65).
- Grid search (960 conjunctions of height, crown, building distance, row support; M5 family; roughness is not a
  released attribute and was not searched): NO conjunction reaches dev precision >= 0.90 with >= 25 admitted.
  Best achievable (diagnostic only, not used): 0.56 (14/25).
- => M5/M6: no rule; RULE = None in tree_policy.py; no rule file frozen; held-out half NOT evaluated (nothing to test).
  Verdict: INSUFFICIENT EVIDENCE for lidar-only admission. Branch B (OSM-confirmed only) is built.
- Branch B pre-refusal precision on all of E and Z: 0.40 (8/20), Wilson [0.22, 0.61]; P1 (0.85) will be MISSED.
- Diagnostics: truth -> nearest of all 3,214 lidar candidates: median 3.26 m, 161/346 within 3 m (released: 146/346);
  OSM tree nodes: 24, 12 within 3 m of a live city record; OSM has 0 natural=tree_row, 2 denotation tags.

## Remaining
tree_policy.py hooks (build.py, run.py), tests, snapshot builds, renders, one fix round, final handoff.
