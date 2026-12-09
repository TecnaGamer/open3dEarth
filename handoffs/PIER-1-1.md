# PIER-1 checkpoint 1 (about 35 tool calls), 2026-12-09

Role: designer+implementer (CPU only). Model: Claude Opus. Nothing committed. `<data>` = the data root.

## Done
- Read AGENTS.md, FELLS-6/7/8 finals, FELLS-6 game test, LIDAR-1, KERB-1, DESIGN_KERB1, LIDAR_USES.
- Code paths read: terrain.build_field (2 m block mean of the 1 m DEM + pull-push), scene_no.build_ground / compose /
  _water / _bank_wall_mesh / _terrain_tiles, scene.ground_z / set_shore, scene_osm (KERB-1 hooks), kerb_osm,
  sources.py (kinds, PINNED_KINDS; `deck_obs` is TAKEN by the NL PC-1 deck fits), crs_evidence, identity ledger.
- Exploration (scratch `<scratchpad>/pier1/explore*.py`; LOCAL-MEASURED on the PLACE-3 box, class 1/2 LAS
  `<data>/build/tmp/kerb1/box12.las`):
  - DEM sea cells are hydro-flattened at -0.30 m (float32); OSM coastline sea polygon matches them.
  - DEM edge is smeared over about 2 cells (-0.3, -0.1, 0.4, 1.1, 1.3): a TIN across the breakline.
  - Field at land cells 0-2 m from the sea vs held-out class-2 returns (odd points; fit on even):
    current median -0.162 p10 -0.462, 30 % off by > 0.3 m; water cells excluded from the block mean (W):
    -0.030 / -0.199 / 7 %; W + band 3 m of class-2 cell medians, unmeasured band cells excluded (Q):
    -0.005 / -0.038 / 4 %.
  - OSM man_made=pier: 7 area polygons (2 floating), 7 two-node lines (no width). Central pier (way 485984118,
    7,525 m2) has a large building; deck strips about 1.6-1.8 m, a south plaza 2.2-2.8 m: NOT one plane
    (plane MAD 0.40 m). Small piers 0.6-2.1 m, sparse returns (0.1-2 per m2).
- Release frame: features.arrow positions are ECEF int32; for level-space checks use the package DAEs
  (`compiler/adapters/beamng` dae reader, as FELLS-8 pkg_spot.py).

## Decided (design note to write next: compiler/real/DESIGN_PIER1.md)
- ONE owner: the ground field (terrain.build_field input array). Opt-in param `shore_surface` + pinned input kind
  `shore_obs` (offline tool compiler/real/places/shore_measure.py). Corrected DEM array: water cells -> NaN (W),
  shore band cells -> class-2 cell median or NaN (Q), accepted pier cells -> deck surface or NaN (P), then the
  unchanged block mean. Accepted area piers are subtracted from the water (they become land, terrain tiles).
- Pier deck: cell minima of class 1/2 returns in (wl+0.25, wl+4] m, grey opening (7 m window) removes cars/boats,
  deck cells within 0.15 m of the opening; per-pier acceptance on deck-cell coverage.

## Remaining
Design note; shore_measure.py; compiler module + hooks; kind/terms/crs plumbing; region JSON; tests (fail-first);
compile release `<data>/out/pier1`; adapter level o3e_fellspoint_6 (FELLS-8 flags); check --obstruction; renders;
identity (Bergen, Rotterdam compile non-manifest products, demo35); final handoff.

## Checkpoint 2 (about 70 tool calls)
- Written: compiler/real/DESIGN_PIER1.md, compiler/real/shore_surface.py, compiler/real/places/shore_measure.py,
  hooks in scene_osm.py (build_ground, water_cands, _add S6), pipeline_real.step_effects switch, sources.py kind
  shore_obs (+PINNED), crs_evidence ELEVATION_INPUTS, terms registry us.usgs.3dep-shore@1 + attribution,
  region compiler/real/regions/fellspoint_place3_pier1.json, compiler/tests/test_pier1.py (14 OK).
- Measurement: `<data>/derived/pier1_2026-12-09/shore_obs/shore_obs.json` sha256 74037dff...431b (all returns;
  7 area piers accepted, 7 line piers without width not built). Held-out (even doc vs odd returns,
  `<data>/build/tmp/pier1/heldout.json`): band 0-2 m median -0.192 -> -0.004 m, p10 -0.482 -> -0.051,
  share > 0.3 m 0.324 -> 0.028; pier deck medians within 0.04 m except floating way/837298001 (-0.124).
- First real finding: a whole-pier "crossed by bridge" refusal refused the central pier because a gangway touches
  it; replaced by masking cells under bridge ways.
- Run script `<data>/build/tmp/pier1/run_pier1.sh measure|compile|validate|build|check|zipcheck`.
- Next: compile result, validate, rekey/reuse shapes + facts, level build, check, renders, identity, fail-first.

## Checkpoint 3 (about 110 tool calls)
- Class-2 returns now win in pier cells (the opening alone lowered the class-2 pier by 0.1-0.2 m). Document
  regenerated: sha256 8f0252ed...790b (pins in region + terms updated). Release c9dc7bec...2609 compiled (gate OK,
  ledger identical to the KERB-1 release: same feature ids). Shapes re-run on it: 542 corrected (as FELLS-6).
- Remaining land nodes lowered > 0.1 m: 176, all inside or within 2 m of buildings (DEM under buildings is TIN).
- Tests: test_pier1 15 OK; fail-first on HEAD 1 failure + 12 errors of 14 (`<data>/build/tmp/pier1/failfirst_base.txt`);
  related suites OK (kerb1, place2, attr1, evidence, m2a, rev4).
- Running: level build/check/zipcheck (run_pier1.sh), identity compiles (ident.sh), baseline renders done
  (`<data>/build/tmp/pier1/render_fells8`).
