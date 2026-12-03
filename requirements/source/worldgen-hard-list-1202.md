# BeamNG.Earth: common world-generation issues and hardest features (2026-12-02)

Sources: memory topic files (bridges, tunnels, grading, banking, walls, Stelvio, polar, trees, fine ground, water,
buildings, gas stations, high speed, road revamp, wide corpus, perf), CHANGELOG known issues, ROADMAP, the 2026-11-16
road complaint survey (.claude/work/road-complaints-2026-11-16.md), tq257 brief (invariant-first rethink).
Status words: SOLVED / MITIGATED / OPEN / PARKED. "Where" = module or doc. Notes are as of the memory files' dates,
so a later commit may have changed a status; check before relying on one.
Survey headline: bridges and tunnels are the mod's biggest complaint area (user, 2026-10-27); 393 of 975 GitHub issues
were road-related by the 2026-11-16 survey.

## TOP 10 HARDEST (ranked)
1. Stacked / multilevel interchanges and bridge-to-ground meeting (A1, A2): every road failure concentrates here.
2. Tunnels, especially portals/entrances and approaches (A3).
3. Grading: many roads at different heights sharing a 2 m terrain lattice (A5).
4. Grade separations missing from the map (rail over road, untagged flyovers) (A6, D2).
5. Sharp terrain: cuttings, retaining walls and cliffs vs a smoothed 2 m DEM (B1, B2).
6. Cold world-gen cost versus data download (NYC cold 7.5 min vs 7 s goal) (E1).
7. Bit-identical plans across CPUs/threads, plus cache keys that miss an input (E2, E3).
8. High-speed streaming: collision and road tiles must be ready 480+ m ahead (E5, F1).
9. Water (sea, bays, rivers, sub-sea tunnels) under engine water-object rules (B5).
10. Contradictory / missing source data (OSM vs Overture vs DEM, surface models in the DEM) (D1-D4).

---------------------------------------------------------------------------------------------------------------
## A. ROAD GEOMETRY

### A1. Multilevel bridges and stacked interchanges  [TOP 10 #1]
- Symptom: overpass lying on the road below or just above it (road/rail/foot), several levels collapsed into one,
  parallel carriageways at different heights, torn ramp merges (Bay Bridge, Almondsbury tri-level, Fort Pitt, Miami,
  Perth, Tokyo, Four Level). Survey: about 55 GH issues for "overpass too low or on the road".
- Why hard: deck height is solved from DEM + OSM level/layer + ramp ratcheting; a deck end takes ground at its end,
  and the DEM at an old interchange already has pads and fills smeared in. Twin carriageways must share a height
  (DUAL_DECK_M); deck-over-deck lift once ratcheted up to 33 m. Untagged stretches meet ramps at 0.05 m.
- Status: MITIGATED. Fixes: pins/abutments, deck-over-deck rule, ramp trims, level rules in Rust. bridgehealth survey
  (43 places): 38 decks over 10 % grade, 17 steps over 0.3 m, 27 ramp ends over 12 %. Still seen on 1.10.x
  (more than 25 roads fully blocked). Whole system under REWRITE (bridge-rewrite, archv2-approved, BNE_ROADSYS:
  "road surface is master geometry, one owner per drivable face"). Do not patch old code meanwhile.
- Where: roads.py BridgeProfiles, grading.py, roadmesh, docs/BRIDGE_CLEARANCE.md, BRIDGE_JUNCTION_VALIDATION.md,
  CARRIAGEWAY_SOLVER.md; tool .claude/devtools/bridgehealth.py; memory bridge-survey-2026-10-27.

### A2. Bridge deck ends: steps, lips, ledges, jagged pads
- Symptom: 0.3 m step or ramp at the end of an overpass (I-405 case reproduced, not fixed), round jagged terrain pad
  over the deck end, bare pale slab without markings, autodrive crashing into the step.
- Why: deck profile and grading disagree at the abutment; grade_points blends neighbouring segments' heights
  (w/(1+(d/4)^2)), so a road beside outvotes the road whose core holds the point.
- Status: MITIGATED (abutment rule within 14 m of a bridge end, global GRADE_SEP fade, EXTRAP_M 4). Inconsistent end
  heights still give steep decks (33 % over 25 m at the Four Level). Nordschleife: 8 reports at one site.
- Where: grading.grade_points (Rust + Python must stay equal), roads._pin; memory grading-blend-facts.

### A3. Tunnels: portals, lids, approaches, bores  [TOP 10 #2]
- Symptom: portals blocked or filled with terrain; white/pale patches or holes beside portals; bores drawn on the
  surface or as open trenches; tubes missing (sub-sea, city cut-and-cover); stone block in a lane beside a low arch
  (Stuttgart); tunnel piece taller than the clearance between two decks; "players turn tunnels off on purpose";
  user: "entrances are where the biggest problems are".
- Why: a tunnel feature arrives as differently CLIPPED parts per map cell with the same fid; terrain blocks, road
  tiles and grader run in different processes and zooms, so every decision must read the same inputs or holes and
  meshes land metres apart. Terrain holes are per SW sample; cliff cuts at portals need square tests. DEM and OSM
  disagree (lidar shows open trench, OSM says tunnel). Cover/burial tests (8 m cover, 5 % grade, 150 m run).
- Status: network solve + one source per tunnel + burial shipped 2026-11-12 (earthfast 256); OPEN: Malta, Hamburg
  Elbtunnel, Moscow, NYC/FDR, Stuttgart breaks_upper 37, DC blocked mouths 8, Hospental-type short ridge tunnels,
  Bratenbrua white patches, Burnley #128 (land piece beside a dropped wet piece). A "dynamic tunnel system" redesign
  is queued (tunnels-redesign-todo). No AI graph through tunnels (navgraph.AI_TUNNELS False, Fort Pitt crash).
  Tunnel survey: 51 GH / 23 reports / 118 Discord.
- Where: roads.TunnelProfiles, grading._tunnel_chains, roadmesh.tunnel, earthfast tunnel_holes; tunnel-facts,
  tunnels-redesign-todo, ai-graph-facts.

### A4. Underwater and sub-sea tunnels
- Symptom: tunnel missing under harbour/fjord (Fort McHenry, Aspfjord, Ryfylke, Burnley under the Yarra).
- Why: sea WaterBlocks also lie under the land; approach trenches are below sea level so water shows in every portal;
  a "dry" sea mode failed. Parts > 25 % wet are dropped whole (_mark_drowned; chain rule for adjacent parts).
- Status: OPEN, deliberately left out; players ask for it. Where: roads._dry, sea.lua; tunnel-facts, water-engine-facts.

### A5. Grading beside and under other roads  [TOP 10 #3]
- Symptom: terrain spikes/mounds through motorways under grade separations; junction warped by side road; roads in
  trenches or humps; steps at every junction (BR-381); wavy dirt roads; "bumpy roads" setting.
- Why: the map splits roads at every connector and each part was smoothed alone; DEM is a surface model in places
  (Copernicus GLO-30 shows pads, forest edges as 20-38 % bumps); underpass dips need shortfall rules; lattice is 2 m.
- Status: MITIGATED (chains, point-reflected ends, 40 m motorway sigma, pins, underpass dip incl. local-road
  overpasses; coarse-data rail underpass fix). Survey: 62 GH / 25 reports / 111 Discord. Judged now on the wide corpus.
- Where: grading.py, plancache; grading-profile-facts, grading-blend-facts; devtools roadprof.py, gradegrid.py.

### A6. Rail crossings and rail over/under road  [TOP 10 #4 with D2]
- Symptom: embankment or viaduct drawn as solid block across a road; rail at grade across a motorway (no bridge in
  OSM, #387); short rail tunnel under a street with no road deck (Pregerson); raised track catching wheels; abandoned
  or historical lines built. Survey: 38 GH / 17 reports / 53 Discord.
- Why: needs grade-separation INFERENCE when the data has none; Overture rail class "unknown" = OSM proposed /
  construction (dropped); abandoned lines wanted but drawn worn.
- Status: PARTLY. Coarse-data rail deck over road (25d69024), abandoned drawn worn, proposed dropped. Inference OPEN.
- Where: railways.py, grading; railway-data-sources, bridge-survey; docs/CROSSING_LETTERING.md.

### A7. Junctions, banking, lane count and width
- Banking: map draws curves as chords with vertices 90-114 m apart, so per-vertex curvature gave 5-8 % bump at each
  vertex. SOLVED 2026-10-28 (curvature = turning over a 50 m stencil, 60 m runoff); one "spikes beside road" report
  unexplained. Where: grading.bank / Rust bank_profile; banking-facts, docs/I80_BANKING_FIX.md.
- Junction surface humps, kerb/sidewalk slabs across lanes: MITIGATED. 20 GH / 7 / 19.
- Lane count and width: abrupt narrowing often at a bridge, missing lanes, roads too wide, lanes lost on bridges
  (26 GH / 5 / 45). Cause: width per class, per-way lane tags (PR #471 regression on the Stelvio), no smooth lane
  change model. User asked for dynamic, smooth lane/width changes: part of the road rewrite. OPEN.
- Roundabouts: ring as cobbles, D-shaped island from the map outline: OPEN since early ROADMAP.

### A8. Retaining walls and cuttings  [TOP 10 #5 with B1]
- Symptom: wall so thick it merges into and covers the road above (Stelvio hairpins); walls do not blend with
  terrain; missing/extra walls at McGraw-Graben; lattice "teeth" up to 2.83 m in front of a sharp step.
- Why: DEM is smoothed (a vertical wall becomes a slope of at least ~4 m at 2 m cells); any sharp step on a 2 m
  lattice gives teeth; only hiding works (face moved, top evened). Thick flat tops rejected by the user: use rock
  cliff meshes rural, thin concrete in cities, stone in parks, sunk into terrain with vegetation.
- Status: MITIGATED (sharp cuttings, dual_cap, concrete vs stone). Rock-face dressing and 1 m terrain direction
  decided 2026-11-01 (fine mesh dropped). Not in an official-map-quality state.
- Where: roads.retaining_walls, grading Plan.cut; retaining-walls-direction, terrain-1m-decision, fine-ground-facts.

### A9. Mountain switchbacks and hairpins (Stelvio class)
- Symptom: wavy / grainy surface, continuous parapets (real: blocks with gaps), no walls within 15 m of hairpins,
  AI autodrive stalls at hairpins (AI limitation), mountain road given too many lanes after a per-way lanes tag.
- Why: GLO-30 (30 m) blurs hairpins; tight bends need own width/rules; Mapillary GPS 5-20 m off on hairpins.
- Status: MITIGATED. Spec.mountain rule (3+ switchbacks), steep grading flag, 1 m parapet threshold. Surface texture,
  parapets, wall gaps OPEN. Where: roads._mountain_roads; stelvio-mountain-roads.

### A10. Gravel / dirt roads
- Symptom: players ask for gravel roads; OSM surface=/tracktype= and Overture surface not always present.
- Status: PARTLY (dirt roads worn since 1.8.x, off-by-default wave); #455/#677 PRs and a survey queued (gravel-roads-todo).

### A11. Roads: AI graph and traffic
- U-turns at the edge of the loaded graph, no tunnel graph, AI drives off bridges and gets lost at interchanges.
  Status: MITIGATED / OPEN. Where: navgraph.lua; ai-graph-facts (halo off for cost).

---------------------------------------------------------------------------------------------------------------
## B. TERRAIN AND WATER

### B1. Smoothed DEM, cliffs and steep slopes
- Symptom: cliffs and vertical walls become slopes; jagged hairpins; bridges and walls misplaced against terrain.
- Why: terrain grid 2 m sampled at ~z15 (1.6 m/px at 48 N); Mapterhorn z16/z17 only in lidar areas; elsewhere
  Copernicus GLO-30 plus z12 dsm filter; pipeline only interpolates bilinearly.
- Status: MITIGATED. 1 m terrain direction decided (swap ~29 ms measured, 4x heights/.ter, Deck cost to check).
  z16 costs 1.2 s vs 0.6 s per cold block (3x tiles). Where: heightmap.SQUARE, dem.FINE_ZOOM; terrain-1m-decision.

### B2. Terrain holes and fine ground (engine rule)
- Engine facts: a hole sample removes the square whose SOUTH-WEST corner it is; a kept square with a hole corner is
  drawn pale/beige; terrain collision is NOT solid below the heightfield; block collides about +-512 m around centre.
- Status: fine mesh (BNE_FINE) PARKED/dropped after lag spikes and flicker (2026-11-01). Holes still used for tunnel
  portals. Where: finepatch.py (legacy), earthfast tunnel_holes; fine-ground-facts.

### B3. Polar and extreme latitudes
- Web Mercator stops at 85.05; Mapterhorn heights stop at 85.0 (0 m in 85.0-85.05); GLO-30 for |lat| >= 85;
  REMA has no data within ~100 km of the South Pole; north of 85 N no Copernicus files = 0 m.
- Past 85.05: snow colour only (no imagery); Arctic sea ice south of 85 N shows open water; north-up minimap not done.
- Status: MITIGATED (hangs fixed). Where: server/polardem.py; polar-facts.

### B4. Earth curvature and long sight lines
- Water plane cannot follow curve (0.3 m at 2 km, 7.8 m at 10 km); heights use geodetic_to_enu. Status: SOLVED by
  bounded water objects, far tiles. Where: sea.lua, geodesy; curvature-heights, water-engine-facts.

### B5. Water, coasts, bays, rivers  [TOP 10 #9]
- Symptom: shores, bay edges, carved beds, glossy far water; PAUSED since 2026-10-13 ("still some issues").
- Engine facts: WaterBlock surface is at its position (not box top); a vehicle sees only the newest water object it is
  in (edge nodes count only over one block); water created around a parked car is seen after it moves; rivers lose
  near mesh if widest/SubdivideLength exceeds 8 columns; one flat plane floods far low land.
- Status: sea, lakes, wide rivers (tilted tiles), narrow rivers (River objects, flow), NOAA bathymetry built;
  rest PARKED. Sub-sea tunnels see A4. Where: sea.lua, seacarve; water-design-decisions, water-engine-facts.

### B6. Terrain trees and floating objects
- Floating trees: street trees 1-2 m inside rowhouses; trees on graded cut/fill faces (fixed via
  GRADED_CLEAR_M); engine returns base z (-64 m) outside every block; tree items sit in Forest local space.
  OPEN: a 10 m slot near the Wabash tunnel portal (28 items float). Where: trees.lua, vegetation; floating-trees-facts.
- Trees with collision at high speed: see E5 (NaN crashes).

### B7. Snow and weather rules
- Rule (user 2026-11-27): snow only where real data says it snowed or lies; local by elevation/aspect; never from
  calendar or climate. Bare deciduous trees by season are OK. Status: policy SOLVED; implementation follows.
  Where: winter plan, Open-Meteo snow_depth; feedback-snow-only-when-snowed.

### B8. Generated ground (experimental)
- Ground + roofs from S2/WorldCover/OSM instead of 1 m photos (BNE_GEN_GROUND, off by default); deterministic across
  thread counts; not tested in game. Status: PARKED/experimental. Where: genground.rs; generated-ground.

---------------------------------------------------------------------------------------------------------------
## C. BUILDINGS AND OBJECTS

### C1. Building shape: roofs, courtyards, parts
- Hard bits: roof shapes from sparse tags (half_hipped alias, saltbox, barrel), outline roofs (heightfield_roof),
  straight skeleton (own implementation), courtyards (holes on flat roofs only), building_part columns, ML heights vs
  mapped floors. Status: MITIGATED on dev 2026-11-10; research ranked next steps in docs/research/2026-11-10-buildings
  (local). Where: roofs.rs, buildings.py; buildings-fidelity-*.
- Building footprints overlapping roads/sidewalks (#505 FrontageCoverage); buildings on roads: queued agent job.

### C2. Windows, facades, night lights
- One material per sheet, variety in Rust wall kernel, emissive swaps at 23:15 / 3:00 (PR #916 merged); BD TOPO
  (France, PR #456) and 3DBAG (NL), LOD2 for CH/EE/Vienna; roof photo colours. MITIGATED; some regions generic.

### C3. Canopies, gas stations, industrial detail
- Gas stations: Overture pins wrong by 10-60 m, whole lot mapped as one building, train platform roof mistaken for a
  canopy (fixed 2b44946). Always on since 1.6.3. Where: server/gasstations.py; gas-station-facts.
- Tanks/silos/chimneys: NYC rooftop tanks detector P 0.95 / R 0.73, procedural rule wrong by neighbourhood; bulkheads
  avoid only the procedural tank spot. Solar farms: TODO (use West Coast USA solarpanel model, rows in plant areas).

### C4. Street lighting, signs, furniture
- Lamps to 3 mi: LOD ball glow (nulldetail drew nothing at any distance), 128-light pool; spacing per state.
  Signs: textures must be DDS (PNG deadlocks the engine TextureCooker; 3DMR textures with alpha still PNG, risk).
  Where: lamps, signs (dirsigns, busstationsign); street-lighting-facts, pmtiles-freeze.

### C5. Parked cars, traffic
- Stock parking system used; adaptive traffic (docs/ADAPTIVE_TRAFFIC.md), distant traffic. Default AI traffic off.

---------------------------------------------------------------------------------------------------------------
## D. DATA QUALITY

### D1. Overture vs OSM disagreement
- Tags lost or differently spelled (Overture splits features at tile cells, changes bridge+tunnel to two bridges,
  half_hipped); OSM edits change which version players see (Compiegne roundabout). Local corrections layer keyed by
  OSM way id: proposed, NOT started (wide-corpus). Where: overture.py, mapdata; docs/OSM_TAGS.md.

### D2. Missing grade separations and structure tags  [TOP 10 #4]
- Rail over trunk with no bridge; untagged flyover stretch; bridge:structure sparse (Queensboro untagged).
  Fixes: shipped FHWA NBI npz (15,060 rows), Wikidata npz (7,956; demolished excluded), site rules per structure.
  Not drawn: movable spans, cantilever profile. Where: tools/build_bridge_db.py; bridge-structure-data.

### D3. DEM is a surface model / coarse
- Brazil and many regions are Copernicus GLO-30: pads, forest edges become bumps; lidar coverage gaps change results
  by timing (US lidar late answers made deck plans without lidar, so surveys must run 1-2 at a time).

### D4. Imagery and photo sources
- Regional 1 m photo hosts as bottleneck (EOX ~135 req/s, USGS 15/s limit is our own choice); polar imagery missing.

### D5. Data supply and legal
- Overture parquet: no page index, ~50 MB per place; DuckDB 2.0 pinned out (corrupts reads); photon.komoot.io now
  refuses requests (address search). Unused data backlog: trees points, traffic signals, POIs, turn restrictions.
- Player-report coordinates with dropped minus signs; Mapillary dashcam GPS 5-20 m off (test tooling).

---------------------------------------------------------------------------------------------------------------
## E. PERFORMANCE, DETERMINISM, CACHING

### E1. Cold-load cost  [TOP 10 #6]
- Symptom: fresh NYC about 45 s drivable, far field 6.5 min, last road tile 7.5 min, cache 4.5 GB; goal 7 s.
  First block graded 23 s (provisional 1 s) in game; ~240 Mapterhorn 404 probes per fresh block; serial map-cell
  fetches. Teleport is network-bound by own rate limits. Steam Deck 30 fps goal; server 3.5 GB RAM on Deck.
- Status: OPEN, big program: full Rust port, archv2 (one Rust process, deadline scheduling), adaptive worldgen goal,
  road products split (BNE_ROAD_PRODUCTS prototype first). Where: docs/ARCHITECTURE.md; world-gen-speed-facts,
  goal-7s-cold-nyc, archv2-approved, road-products-design.

### E2. Determinism  [TOP 10 #7]
- Rule: plans bit-identical on Linux/Windows/any CPU. Hazards: float reduction order, dict/hash iteration order,
  platform libm, threads. ARM vs x86 (2026-11-18): facts identical, 36/116 plans differ about 1e-12 m (max 9e-7 m),
  numpy SIMD dispatch; AVX-512 players the real risk. 2026-11-26 finds: anchor key rounding (7 decimals vs exact),
  open tunnels read in dict insertion order (= thread timing), covers/keeps from "every cell planned so far".
- Pattern to review: any read over memo dicts filled by threads; keys that round an input others use exactly.
- Rust and Python grade_points must stay equal (AbutmentTest). Where: plancache, grading, earthfast; determinism-finds.

### E3. Cache keys and staleness
- Plans and cell facts keyed by PLANS_FORMAT / FACTS_FORMAT (survive updates); any output change MUST bump the
  number in the same commit; golden test catches fixture-visible changes only. Road tiles and far content are
  code-keyed. Revisit cache: snapped anchors, valid only if revisit.faults() did not change. Per-anchor mixing of old
  and new data at seams is the risk. Where: plancache.py, roads.FACTS_FORMAT, revisit.py; format-keyed-caches.

### E4. Seams: tiles, blocks, anchors
- Same tunnel/bridge part clipped per cell; overlapping blocks must agree (64 m halo, global texel grid for
  generated ground); rebase changes anchors; materials by 4 banks by block parity. Seam failures show as steps,
  holes, pale squares. Where: earthd, terrain.lua, finepatch.

### E5. Hitches and high-speed streaming  [TOP 10 #8]
- Block swap hitch (~55 ms at 2 m; 90-110 ms estimated at 1 m 1024^2, measured 29 ms on the Stelvio retry); piece
  creation about 2 ms each; long sessions get stuttery; fast drive through a dense city can outrun road surfaces.
- Collision: next terrain block took 7.5 s once because road tiles saturated pinned CPUs; after 4ab2c7c colliders
  solid at 184 mph for 480+ m, road tiles 608+ m. Speed ladder to 300+ mph; goal 500 mph NYC.
- NaN at 150 mph under overpasses: SOLVED (the test driver's 1000 m ground ray hit decks); tree collision (SOLID_M)
  was investigated as a cause earlier. Where: roads.ahead probe, terrain.lua; high-speed-collision-facts.

### E6. RAM and CPU totals
- User wants total CPU/memory/GPU/disk, not just fps. Deck 10 GB users; server six workers 0.3-0.5 GB; tile caches
  GBs; "FATAL MEMORY ERROR" on a raw 1 m swap on the Deck. Where: feedback-whole-system-perf, feedback-cpu-overhead.

### E7. The review/fix loop itself (tq257)
- 71 % of Codex blockers were incomplete own fixes (the line patched, the invariant not swept); 26 % introduced by
  fixes. Remedy: invariant-first design notes, replace patches with one mechanism. Applies to all of the above.

---------------------------------------------------------------------------------------------------------------
## F. PLATFORM / GAME-ENGINE LIMITS
- F1. Terrain collision only about +-512 m around a block; forest/collision rebuild on large item counts races block
  swaps. Mitigated with look-ahead probes.
- F2. One-sided terrain: car placed in a tunnel before its road tile loads falls through; mod waits on
  roads.settledFor and floorZ. Tunnel colliders park until the CAR (not camera) is near.
- F3. Engine TextureCooker deadlock on runtime PNG (use DDS only). Texture/shape pool slot_<n>.cdae reuse.
- F4. Water objects: one per vehicle, surface at position, nudge needed; WaterPlane flat only.
- F5. Terrain hole SW-corner rule, pale beige square from a hole corner, 2 ms per new shape.
- F6. Lighting: nulldetail LODs draw nothing; 128-spot pool; lamp glow via multi-level LOD.
- F7. Lua: getTerrainHeight returns -64 outside blocks; Forest local space; castRayStatic hits tree/wire collision.
- F8. GPU: Vulkan GPUVM faults on 0.40.4; gamescope WSI crash on Deck; Windows engine patches (texkeep etc., AV risk).
- F9. Mod file edits while the game runs break its Lua (full restart needed); BeamNG version updates (0.40) need the
  compat check first. AI: no navgraph tunnels, U-turn at graph edge.
- F10. Pitfall for tooling: pkill/pgrep -f patterns match the calling shell.

## Open items needing a decision or work (short)
- Wait for the road system rewrite design to land before touching bridge code; judge on the wide corpus (150-200
  places) plus 30 study sites; run US surveys 1-2 at a time.
- Tunnel entrance redesign; sub-sea tunnels; rail/road grade-separation inference; local data-corrections layer.
- Water return; 1 m terrain default and Deck cost; polar imagery; snow from real data; gravel roads; solar farms.
