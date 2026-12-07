# QUAL-1 checkpoint 1 (2026-12-07, Opus 5.5)
Done: listed failing subchecks (Bergen 26, Rotterdam 22) from out/reg4/raw/*_validate.validate_report.json.
Evidence so far (LOCAL-MEASURED, scratch scripts in session scratchpad q/):
- ground_holes: Bergen 1111/1143 rings >=1 cm2 have inscribed radius <1 mm, Rotterdam 416+90/516 <5 mm; 99.7 % / 99.98 % of
  their area is the plan projection of building walls leaning 0.002 deg p50. Lean = plumb (geodetic) wall in the tangent ENU
  frame: n_z matches -(n_h . r)/R_earth, Bergen corr 0.989, median rel err 0.8 %; Rotterdam median rel err 0.5 %.
  => validator artefact candidate (vertical triangles excluded from plan cover). domain_coverage slivers: all 30 Bergen
  and 22/30 Rotterdam listed pieces sit against building walls (same mechanism).
Remaining: inspect pier/building 2534 Rotterdam, markings, buildings_ground, bridge cluster, terrain cluster; write
docs/VALIDATOR_TRIAGE.md; pick + fix one independent compiler bug with fail-first test.

## checkpoint 2 (~45 calls)
- road_vs_source (Bergen): VALIDATOR BUG found: fidelity._bergen_roads uses np.nan_to_num(z) but NVDB z sentinel is -999999
  (3 segments, all 3027353 Lungegardskaien); ENU plan shifts 42-47 m toward origin. Masking it: uncovered 607.5 -> 416.9 m,
  road_area_beyond_reach 891.1 -> 0.0 m2, Enkel bilveg cover 0.986 -> 0.997. Still FAIL from Gangfelt (68, estimated widths).
- Rotterdam pier G0599.16fd..: _plan_pier returns None (pier_no_headroom) -> footprint left unowned inside building 2534 =
  largest Rotterdam ground hole 1.66 m2 + pier_vs_source. Candidate independent compiler bug (scene.py compose).
- markings: short junction edge-line pieces (Rotterdam overlap of 3 OSM ways' edge lines on one BGT wegdeel).

## checkpoint 3 (~78 calls) - decision
- Real (non-artefact) ground holes: Bergen 17 (0.707 m2, road/terrain at Nygardstangen landing area), Rotterdam 5 (2.82 m2;
  1.66 m2 = dropped pier_ge1 G0599.16fd016ff3ab.. inside pand 2534; nothing above it at any level).
- Root cause: pier_ge1 (precedence -1) cuts the pand in the level-0 partition; compose() then drops it (pier_no_headroom,
  _plan_pier -> None) and nobody re-owns its faces. Fix chosen: SceneBuilder._plan_level0_structures: plan piers first;
  a dropped pier's faces go to the next owner by the partition's own rule (meshing._membership over remaining pieces' src
  in rank order) or to the unowned remainder; re-run set_shore if released faces touch water on a non-water receiver.
- Bergen bridge_carried_road: Bergen never emits a level>=1 carried road (deck top is bridge_structure) -> representation gap.
- buildings_ground sunk: base = DTM ring min vs validator's delivered neighbour ground (few probes) -> low value.
