# TREE-1 final (2026-12-10): credible lidar street trees, opt-in `--tree-policy admit-credible`

Role: implementer, CPU only. Model: Claude Opus. Nothing committed; no GPU; nothing copied to ~/bnge-tests.
`<data>` = /home/tecnagamer/open3dearth-data. Labels as in AGENTS.md. Design note, pre-registration and results:
compiler/adapters/beamng/DESIGN_TREE1.md (sections 1-4 sha256 054b3802...e245, hashed in TREE-1-1 BEFORE any
per-attribute number, build or render; re-verified unchanged at the end). Checkpoints TREE-1-1..5.
Owner decision (2026-12-10, via coordinator): keep the 18 OSM-confirmed trees for now; no weaker lidar rule; no
city-register input.

## 1. Verdict
- Lidar-only admission: INSUFFICIENT EVIDENCE (LOCAL-MEASURED; the owner-only city layer was read offline as
  evaluation truth only, never a build input, nothing copied). No conjunction of height / crown / building distance /
  row support reaches 0.90 on the development half with >= 25 admitted (best 0.56, 14/25); street-zone base rate
  0.34. Only 161 of 346 live street trees have any of the 3,214 lidar candidates within 3 m. No rule was frozen, so
  the held-out half was never used.
- The earlier "not credible" numbers counted 115 empty pits and 90 vacant records as trees, and counted yard and
  outside-hull candidates as errors (DESIGN_TREE1 1.2). The corrected numbers are no better for the lidar.
- Branch B is built: only OSM-confirmed trees in the street zone are kept. A tree is refused when it is inside or
  near a building, on the carriageway, or near the driven lane.

## 2. Bars (final build; DESIGN_TREE1 5.2-5.3)
- P1 MISSED: 7 of the 18 kept trees are correct = 0.389 (Wilson 0.20-0.61); the bar is 0.85. P2: recall 0.020
  (7/346; it was 0 with `--drop-trees all`).
- P3: 787 released -> 18 kept, 769 left out (767 below the kept class, 2 refused on the carriageway). The 18 kept
  ids are the same before and after the fix round.
- P4 MET: 252 triangles per tree (cap 300); the level gains 4,536 triangles (+0.205 %) against the same build without
  the flag.
- P5 MET: collision +432 = 18 kept trees x 24 trunk-proxy triangles, exact. Standalone
  `run.py check --obstruction` exit 0, pass (0 gaps, 0 steps); the in-build obstruction check found 0 hits in 6,488
  candidate triangles. Every kept trunk is >= 2.1 m from the lane path.
- P6 MET (weak): anchors are 0.000 m from the released ground. The compiler set the anchors on that ground, so this
  shows no drift, not ground accuracy.
- P7 MET: a second build `diff -rq` empty. P8 MET: Fells (GEN-4 flags + `--drop-trees all`) and Rotterdam demo35, HEAD
  e342d92 vs HEAD + TREE-1 snapshots: `diff -rq` empty for both. `check --zip` exit 0.
- P9 MET: test_tree1 8 OK (fails first on HEAD: import error); fells1 11 OK (1 skip), demo7 12 OK, demo23 21 OK.

## 3. Level
<data>/out/tree1/o3e_fellspoint_18.zip, sha256 4294dcc3c4fd791e1c4270130758adcbc29d804e30f8e776b8d28e9847ddb20b.
Compile 244.3 s wall / 242.6 s CPU (round 1: 344.8 s). Flags: GEN-4's set without `--drop-trees`, plus
`--tree-policy admit-credible --tree-evidence <data>/derived/fells6_2026-12-09/trees/tree_evidence_3.0.json`.
Built from the snapshot <data>/build/tmp/tree1/mine_tree = HEAD + TREE-1 hunks only (no PAV-1/MARK-2/HGT-1/FURN-1
code). One fix round: darker greens and per-vertex lobe jitter; renders r1 (round 1) and r2 (final) are in
<data>/build/tmp/tree1/.

## 4. Still wrong
- 11 of the 18 kept trees have no city record within 3 m. The OSM positions or the 3 m match radius may be off.
  The register may also miss trees in the square; that is not measured.
- Thames St, Aliceanna St and the yards have no trees. The crowns are generic low-poly blobs (darker and ragged
  after the fix). Heights come from the leaf-off lidar. There are no species.
- Round-1 renders ran without the heavy lock: the lock holder was stopped. The final render ran under the lock.

## 5. Next (owner)
Lidar alone cannot place Fells street trees credibly. Options:
- clear the city register's terms and use its 346 live records as positions;
- map more trees in OSM (24 nodes today);
- add a second detector from leaf-on imagery or street photos.

## 6. Files (uncommitted)
- New: compiler/adapters/beamng/tree_policy.py, compiler/adapters/beamng/DESIGN_TREE1.md,
  compiler/tests/test_tree1.py, handoffs/TREE-1-{1..5,final}.md.
- Modified, TREE-1 hunks only:
  - compiler/adapters/beamng/build.py: import, kwarg, exclusive guard, TP drop set, TP.draw, changes_geometry, README.
  - compiler/adapters/beamng/run.py: flag and pass-through.
- Not added: the DESIGN.md pointer (shared file; for the coordinator).
- Scripts in <data>/build/tmp/tree1/ (outside the repo): run_tree1.sh, apply_tree1.py, measure_tree1.py,
  eval_tree1.py, render.sh.
