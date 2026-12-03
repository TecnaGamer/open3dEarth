# Progress report, 2026-12-03 (Phase 2: offline world compiler)

Labels: LOCAL-MEASURED = measured here on one machine; DEDUCED = reasoned/read from code; ESTIMATE; UNVERIFIED.

## 1. State in one paragraph
A local offline compiler exists (`compiler/`, 133 tests passing, local git only). It compiles two real 1 km2 slices end to end
(Rotterdam/Erasmusbrug, Bergen/Nygard-Floyfjell) from open data into a visual .glb plus a separate collision product, with provenance,
persistent feature identity, an exact ownership validator, incremental rebuild and a no-network viewer. Nothing is published.

## 2. What was built (commits)
- External research: 7 reports stored, one synthesis (research/external/SYNTHESIS.md). Resource envelope approved; project venv in the data root.
- M0 skeleton (4c79519): coordinates (int64 ECEF at 2^-17 m), identity, observations, ownership, manifest, atomic writes, 5 invalid fixtures.
- Data: DATA-1 licence/coverage check; DATA-2 Rotterdam slice (73.7 MB); DATA-3 Bergen slice (21.9 MB). All with sha256 + provenance JSON.
- M1-a Rotterdam scene (af1043a), M1-b Bergen scene with NVDB bridges/tunnels/portals (bd8cdc1).
- Review-driven rework: M0-fix (identity ledger etc.), root-cause redesign (ADR-reassessment), M0-S1 (single commit record, HWM, coordinate boundary),
  M0-S2 (exact ownership validator, evidence meet, construction fixes). Codex M1 review (M1-R) is running.

## 3. Measurements (LOCAL-MEASURED, single runs, shared machine)
| | Rotterdam | Bergen |
|---|---|---|
| clean compile | 104.7 s (was 52.9 before exact gate) | 33.3 s (was 20.5) |
| peak RSS | 1.94 GB (was 0.60) | 1.22 GB (was 0.45) |
| release size | 136.4 MB (was 100.2) | 79.8 MB (was 60.0) |
| OBSERVED features | 15 (was 2382) | 0 (was 108) |
Warm rerun with no changes: about 1 s, 0 actions. Two clean compiles are byte-identical (same machine only). Disk: 0.9 GB of 150 GB used.

## 4. Findings that matter
1. The first M0 validators looked fine and passed 36 tests, yet two independent Codex reviews found 6 high-severity gaps each round
   (content-seeded IDs, tolerance-based ownership, split commit state). Both rounds shared one root cause: gates checked a stand-in for the
   shipped output. The fix was a redesign, not more patches.
2. Exact checking exposed ~625 (Rotterdam) and ~1239 (Bergen) double-ownership defects that the 5 mm tolerance had hidden: slivers, T-junctions,
   wall facing. They were fixed in scene construction. Honest consequence: almost every height is now labelled INFERRED.
3. Real data facts: AHN4 DTM is 72% void under water/buildings and has no bridge decks; BGT gives only 2D bridge/tunnel polygons and stacking order;
   3D BAG excludes underground; NVDB (Norway) gives 708 bridges/86 tunnel bores in Bergen with anonymous access; Hoydedata DOM-DTM differs by up to -11.9 m
   (different mosaics, vintage unreported). Heights currently rely on estimated geoid offsets (43 m NL, 47 m NO), not official grids.
4. Licensing: AHN4, BGT, NWB CC0; 3D BAG, Hoydedata, N50 CC BY 4.0; NVDB NLOD 2.0 (not re-verified for Bergen run); OSM ODbL (compiled-package question open,
   local use only); FKB-Bygning restricted. AHN5 licence unverified.
5. Process: 8-line hand-backs and wrapper agents sometimes report interim; I verified by re-running tests and reading files. One rules slip: I tried
   `git add -A` once; it was blocked and redone with explicit paths.

## 5. Known limitations
Bridge decks from my height rules (no piers/abutments, ~1.5 m end steps); tunnels are boxes; water level fixed; buildings are extrusions;
no vegetation/curbs/markings; coverage obligations not checked ('coverage: NOT_CHECKED'); steep interpenetration not certified; output uses JSON
(large); no cross-platform determinism test; identity authority name not unique across workspaces; Maastunnel not in the Rotterdam slice.

## 6. Next
Codex M1 review result; compact binary outputs and compile-time/memory reduction; official geoid/RD grids; AHN point-cloud-based deck heights;
M2 (abutments, junction, lane connectivity, retaining walls, portals); a Maastunnel slice; ODbL decision and licence register.
