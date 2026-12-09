# PIER-1: walkable quay edges and pier decks from lidar (generic profile)

Status: design note written before the compile code (invariant-first). Labels: PUBLISHED, LOCAL-MEASURED, DEDUCED,
ESTIMATE, HYPOTHESIS, INFERRED (release kind). Builds on DESIGN_PLACE2.md (generic profile) and DESIGN_KERB1.md (derived
lidar document pattern; the compiler never reads the point cloud).

## 1. Problem (LOCAL-MEASURED, Fells Point PLACE-3 / KERB-1 release and game test FELLS-6)
- Quay edges sit 0.7-0.9 m low. Two causes in the ground field (terrain.build_field: 2 m node = mean of the 1 m DEM
  cells in its window, bilinear between nodes):
  1. the DEM is hydro-flattened (sea cells at one value, -0.30 m here), and land nodes next to the water average those
     cells in (W);
  2. the DEM edge itself is a TIN across the breakline: the last 1-2 land cells hold intermediate values
     (-0.1, 0.4, 1.1 before 1.3) (Q).
  Land cells 0-2 m from the sea vs held-out class-2 returns: field median -0.16 m, p10 -0.46 m, 30 % off by > 0.3 m.
- Pier decks: deck returns are class 1 (unclassified), so the bare-earth DEM has no deck. The central pier's DEM is a
  TIN from the land to the water (game: west strip 1.6 -> 0.7 m over 30 m). Small area piers lie inside the OSM sea
  polygon and are released as water.
- OSM man_made=pier is not read by the compiler.

## 2. Root invariant and the ONE owner
- S1 (one ground): every draped level-0 height is still ONE pure function ground_z(x, y) of the ONE field. PIER-1 does
  not add a second surface: it changes only the ARRAY the unchanged block mean is computed from. The owner of the
  deck / quay height is that corrected array, built in one place (`shore_surface.corrected_dtm`), and nothing else
  writes a deck or quay height. Every reader (terrain tiles, roads, footways, kerb field and walls, ramps, bank wall
  tops, building bases, centrelines, shore rule) gets it through ground_z, unchanged code.
- S2 (land cells only): a field node next to water is computed from LAND cells only: DEM cells whose centre lies in
  the compiler's own water (sea + OSM water, after S3) are excluded from the block mean (NaN -> existing pull-push
  fill for nodes with no land cell).
- S3 (pier = land only when measured): an OSM man_made=pier AREA polygon becomes land (subtracted from the sea and
  the OSM water polygons before the level-0 partition) iff the measurement document accepted its deck. Its cells take
  the measured deck surface (or NaN where unmeasured). A rejected or unmeasured pier keeps today's behaviour.
- S4 (quay band): land cells within `shore_band_mm` of the water (not in an accepted pier) take the median of the
  class-2 (ground) returns in the cell; a band cell with no class-2 return is excluded (NaN). Rationale: in the band
  the DEM is a TIN between the same class-2 returns and the flattened water; the returns are the observation.
- S5 (opt-in, identity): region param `shore_surface` (bool) + pinned derived input kind `shore_obs`. Without the
  param the code paths are not entered: every existing release (Rotterdam, Bergen, Fells place3 / kerb1) stays
  byte-identical in its non-manifest products. With the param and no `shore_obs` input only S2 applies.
- S6 (provenance): a feature any of whose vertex plan positions has a field value different from the uncorrected
  field carries the shore_obs input provenance, step `shore-surface@1` and attribute `shore_surface_max_mm`
  (largest |dz| at its vertices). Water surfaces (flat at the water level) are not marked.

## 3. Offline measurement (compiler/real/places/shore_measure.py -> shore_obs.json, sha256 sidecar, pinned)
Grid = the region DEM grid (1 m cells from the bbox NW corner); the document states it and the compiler refuses a
different grid. Water = the compiler's own sea polygon (sources_no.sea_polygon) + OSM water polygons; piers and
buildings from the compiler's OSM reader (one definition of a pier polygon, `shore_surface.osm_piers`).
- Deck (per accepted pier): candidate returns = class 1 or 2, z in (wl + deck_clear, wl + deck_max_above]
  (0.25 m, 4.0 m ESTIMATE: above tidal water noise and wave returns; below roofs, masts and ship superstructures).
  Cell minimum z per 1 m cell (cells whose centre is in a building footprint are skipped). A grey OPENING (erosion
  then dilation, 7 x 7 cells = 7 m > a car or small boat, ESTIMATE) of the cell minima; a cell is DECK if its minimum
  lies within 0.15 m (ESTIMATE) of the opening. Deck cell value = median of its returns within 0.15 m above the
  opening. A cell with class-2 returns is deck with their median instead (the provider's ground classification wins;
  first run: the filter alone put a class-2 pier deck 0.1-0.2 m below its DEM in places, LOCAL-MEASURED). Non-deck cells of the pier take the median of deck cells within 3 m (gap fill, ESTIMATE) when at least 3
  exist. Before the fill, deck cells farther than max(0.30 m, 4 x 1.4826 MAD) from the pier's robust plane are not
  deck (boats, gangway ends larger than the window on a flat deck; a pier with real levels has a large MAD);
  class-2 cells are never dropped. After
  acceptance every remaining non-building cell of the pier takes the median of its deck cells (first build: a narrow
  floating pier had unmeasured end cells that the block mean's pull-push fill took from distant land, 0.5-0.8 m humps,
  seen in a render). Accept a pier iff deck cells >= 6 and (deck + filled) cells cover >= 0.5 of its
  non-building, non-bridge cells. Cells within 0.5 m of an OSM bridge way (bridge=* or man_made=bridge, buffered by
  half its width tag, 2 m without one) are never measured (a gangway or bridge deck). Reasons are recorded per pier.
  This is the progressive-morphological ground-filter idea (Zhang et al. 2003; PUBLISHED method family, here a single
  window) restricted to OSM pier polygons. Release kind of the deck height: INFERRED (rule on observed returns).
- Quay band: land cells within shore_band_max (4 m, the compiler may use less) of the water: median z of the
  class-2 returns in the cell and the count.
- Validation of the measurement itself: fit on even-index returns, score on odd-index returns (held out), as LIDAR-1.

## 4. Failure cases
- Bridges: generic profile drops bridge ways; cells under an OSM bridge way are not measured (first measurement: a
  gangway touching two piers had made a whole-pier refusal rule refuse both, LOCAL-MEASURED); the quay band
  uses class 2 only (bridge decks are not ground; abutments classified ground by the provider are ground).
- Boats on water: outside pier polygons -> never read. Boats in a pier polygon (slips): above deck_max_above (masts)
  or removed by the opening; water returns in slips are below wl + deck_clear.
- Ships moored at quays: class 1, outside the band rule (class 2 only) and outside piers.
- Tidal water / water noise: class 9 and 7 are never read; returns below wl + 0.25 m never count as deck. Floating
  piers are measured at the flight's tide state (attribute `floating`, report).
- Missing lidar: a pier with too few returns is rejected (stays as today); a band cell without returns is excluded
  from the mean (neighbouring land cells decide); no `shore_obs` input: S2 only.
- Line piers (two-node OSM ways) without a width tag: not built (counted, stay water). With a width tag: flat buffer.
- A pier on land (inside the coastline): S3 replaces its cells; no partition change.
- Building on a pier: its cells are skipped (no deck there); its base = min ground on its ring (unchanged rule),
  now the deck height around it.
- Terrain mode adaptive or a non-generic profile with `shore_surface`: AdapterError (not supported, fail closed).
- Stale document: pinned sha256 (region), terms product sha256, grid and region-name checks.
- Partial writes / crash / restart: the compiler pipeline writes products after the gates (unchanged); the measure
  tool refuses a non-empty output directory; deterministic (sorted keys, no randomness).
- Reused IDs: no new source keys (piers join the terrain tiles); the identity ledger is unchanged.

## 5. Acceptance (measured)
- Exact ownership gate OK on the Fells variant (gate and policy files untouched).
- Rotterdam, Bergen and Fells place3/kerb1 regions without the param: non-manifest products byte-identical to HEAD.
- Against the lidar (held-out odd returns): land cells 0-2 m from the water: |median| <= 0.05 m, p10 >= -0.10 m,
  share off by > 0.3 m <= 0.05 (before: -0.16, -0.46, 0.30). Accepted pier decks: released minus held-out deck median
  within 0.10 m per pier.
- Against the game test numbers (FELLS-6 game test): the pier west strip no longer slopes (1.6 -> 0.7 m over 30 m
  before); on the package collision mesh the strip's z range <= 0.25 m along 30 m and its level within 0.15 m of the
  lidar deck.
- BeamNG: `run.py check --obstruction` passes on route fellspoint_fells4; level o3e_fellspoint_6 built from the new
  release with the FELLS-8 flags.
- Fail-first tests: block mean without water cells (W), band replacement (Q), deck opening with a car and a boat
  (P), pier acceptance and rejection, identity without the param, provenance marking, grid mismatch refused.
