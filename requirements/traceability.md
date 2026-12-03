# Requirements Traceability Matrix (permanent)

Source: `requirements/source/worldgen-hard-list-1202.md` (sha256 847b65ca...f4c56, 2026-12-02). IDs A1-F10 are permanent.
All 46 issues (A1-A11, B1-B8, C1-C5, D1-D5, E1-E7, F1-F10) are listed. Source statuses are BNE statuses as of memory-file dates.

## Conventions
- **Verification status** (new project): `UNVERIFIED` (nothing built/measured) | `RESEARCHING` | `DESIGNED` | `EXPERIMENT-PASSED` | `IMPLEMENTED` | `VERIFIED`.
  Every row is `UNVERIFIED` at Phase 0. A design mention never advances status.
- **Responsibilities**: GEOM (canonical geometry/ownership), TOPO (network/topology), TERR (terrain), WATER, BLDG, VEG, DATA (fusion/provenance/licence),
  COORD (geodesy/index), COMP (offline compile/caching/determinism), STORE (storage/hosting), STREAM (client/streaming), EXPORT (adapters/interop), VALID (QA).
- **WS** = research workstream 01-20 (see research/BACKLOG.md).
- **Prevention** = candidate mechanism, a HYPOTHESIS to be tested, not a decision.
- **Acceptance** = draft; must be made measurable (thresholds set before experiments) in Phase 1/2. Reuse BNE numbers only as regression cases.
- BNE-specific limits (F-series, "game engine") become **adapter constraints**, not canonical-world constraints.

Row format: Symptom | Root cause | Responsibilities | WS | Prevention (candidate) | Acceptance (draft) | Validation | Limits | Status

---
## A. ROAD GEOMETRY

**A1 Multilevel bridges, stacked interchanges** (BNE: MITIGATED, rewrite underway; TOP10 #1)
- Symptom: overpass lies on/just above lower road; levels collapse; parallel carriageways at different heights; torn ramp merges; ~55 GH reports.
- Root cause: heights solved from DEM + level/layer tags + ratcheting in a 2.5D heightfield; DEM already contains smeared interchange pads; deck end takes ground height; untagged stretches meet ramps at 0.05 m.
- Resp: GEOM, TOPO, DATA, VALID. WS: 01,03,04,02.
- Prevention: explicit 3D topology with per-surface ownership; vertical alignment solved as constraints (clearance, grade, continuity) not read from DEM.
- Acceptance: every vertical clearance >= specified minimum; no two owned drivable surfaces intersect or coincide; deck grade/step within spec (thresholds TBD).
- Validation: synthetic stacked-interchange fixtures + invalid fixtures; real: Almondsbury, LA Four Level, Fort Pitt, Miami, Bay Bridge; BNE bridgehealth numbers as baseline (38/43 decks >10% grade; 17 steps >0.3 m; 27 ramp ends >12%).
- Limits: depends on tag quality (D2); NBI/Wikidata data licences (WS14). Status: UNVERIFIED.

**A2 Bridge deck ends: steps, lips, ledges, jagged pads** (MITIGATED)
- Symptom: 0.3 m step at deck end (I-405), terrain pad over deck end, bare slab, autodrive crash.
- Root cause: deck profile and terrain grading disagree at abutment; neighbouring-segment height blending lets an adjacent road outvote the owner.
- Resp: GEOM, TERR, TOPO. WS: 04,06,03.
- Prevention: single authoritative surface at transitions; terrain derived from/clipped by road surfaces, never co-authoritative.
- Acceptance: continuous surface across bridge/ground transition within tolerance TBD (position, slope, curvature).
- Validation: I-405 transitions, Nurburgring (8 reports at one site), Four Level (33%/25 m steep deck); fail-first on BNE cases.
- Limits: tolerance values undecided. Status: UNVERIFIED.

**A3 Tunnels: portals, lids, approaches, bores** (MITIGATED/OPEN; TOP10 #2)
- Symptom: blocked/filled portals, pale patches, bores on surface or open trenches, missing tubes, clearance conflicts; "players turn tunnels off".
- Root cause: tunnel feature split into differently clipped parts per cell; terrain/road/grading in separate processes reading different inputs; DEM vs OSM disagreement (lidar open trench vs tunnel tag); burial/cover tests.
- Resp: GEOM, TERR, TOPO, COMP, DATA. WS: 05,06,02,16.
- Prevention: tunnel as one feature identity with excavation volume + portal geometry, resolved in a domain independent of delivery tiles.
- Acceptance: every tunnel has closed bore, open unobstructed portal, terrain-excavation consistent with bore, identical result regardless of tiling.
- Validation: Stuttgart, Hamburg Elbtunnel, Fort McHenry, Burnley; BNE open cases (Malta, Moscow, NYC/FDR, DC mouths, Hospental, Bratenbrua, Burnley #128); tile-boundary shift test.
- Limits: portal geometry data is sparse. Status: UNVERIFIED.

**A4 Underwater / sub-sea tunnels** (OPEN, left out)
- Symptom: tunnels missing under harbours/fjords; water in every portal.
- Root cause: sea water volume covers land and approaches; engine water objects (F4); wet-fraction drop rule.
- Resp: GEOM, WATER, TERR. WS: 05,07.
- Prevention: water bodies and dry exclusion volumes as first-class canonical volumes; engine water handled in adapter.
- Acceptance: tube present and dry below sea level; approach trenches dry; water exclusion volume validated.
- Validation: Fort McHenry, Burnley, Aspfjord, Ryfylke.
- Limits: engine-specific mismatch in adapters. Status: UNVERIFIED.

**A5 Grading beside/under other roads** (MITIGATED; TOP10 #3)
- Symptom: terrain spikes/mounds under grade separations, junction warped by side road, trenches/humps, steps at junctions, wavy dirt roads.
- Root cause: roads split at connectors and smoothed alone; DSM contamination (GLO-30 pads, forest edges 20-38% bumps); 2 m lattice; underpass dip rules.
- Resp: GEOM, TERR, TOPO, DATA. WS: 03,06,02.
- Prevention: network-level alignment solve first, terrain conformed to it; DSM-to-DTM correction with provenance.
- Acceptance: no terrain protrusion into any clearance envelope; no step at junctions beyond tolerance TBD.
- Validation: BNE wide corpus (150-200 places) + 30 study sites; roadprof/gradegrid-style profile checks (to be rebuilt).
- Limits: resolution depends on source. Status: UNVERIFIED.

**A6 Rail crossings; rail over/under road** (PARTLY; TOP10 #4 with D2)
- Symptom: embankment/viaduct as solid block across road; rail at grade across motorway; short rail tunnel with no road deck; raised track catches wheels.
- Root cause: missing grade-separation data requires inference; Overture "unknown" rail class; abandoned lines.
- Resp: TOPO, DATA, GEOM. WS: 03,04,02.
- Prevention: explicit crossing topology (level crossing | over | under) with provenance (tagged/inferred); inference rules separately validated.
- Acceptance: each rail/road crossing classified with confidence; no solid block across carriageway.
- Validation: BNE issue #387, Pregerson; precision/recall of inference on labelled set.
- Limits: legal source (WS14). Status: UNVERIFIED.

**A7 Junctions, banking, lane count and width** (banking SOLVED; others MITIGATED/OPEN)
- Symptom: 5-8% bumps per vertex (solved), junction humps, kerbs across lanes, abrupt lane/width changes at bridges, missing lanes, ring roundabouts as cobbles, D-shaped islands.
- Root cause: chord-drawn curves with 90-114 m vertices; width per class; per-way lane tags (PR #471 regression); no smooth lane-change model.
- Resp: TOPO, GEOM, DATA. WS: 03.
- Prevention: parametric horizontal/vertical alignment, variable cross-section, lane connectivity graph, junction templates; curvature from arc-length, not vertices.
- Acceptance: curvature/grade/crossfall continuity within spec; lane count continuity along every path; roundabout geometry circular.
- Validation: I-80 banking case, Stelvio, Compiegne roundabout; synthetic alignments.
- Limits: lane tags unreliable. Status: UNVERIFIED.

**A8 Retaining walls and cuttings** (MITIGATED; TOP10 #5 with B1)
- Symptom: walls so thick they cover road above; do not blend with terrain; missing/extra walls; lattice "teeth" up to 2.83 m before sharp steps.
- Root cause: smoothed DEM turns vertical wall into >=4 m slope at 2 m cells; sharp step on regular lattice yields teeth.
- Resp: GEOM, TERR, BLDG(structures). WS: 06,12.
- Prevention: walls/cuts as explicit features in canonical geometry (not as heightfield artefacts); terrain representation that supports discontinuities.
- Acceptance: vertical faces represented without lattice artefacts; wall geometry meets terrain with no gap/overlap.
- Validation: Stelvio hairpins, McGraw-Graben; synthetic sharp-step fixtures.
- Limits: appearance/material is subjective (user prefers rock rural, thin concrete urban). Status: UNVERIFIED.

**A9 Mountain switchbacks and hairpins** (MITIGATED)
- Symptom: wavy surface, continuous parapets (real: blocks with gaps), no walls within 15 m of hairpins, too many lanes.
- Root cause: 30 m DEM blurs hairpins; hairpins need own width/rules; Mapillary GPS 5-20 m off.
- Resp: TOPO, GEOM, DATA. WS: 03,06,09.
- Prevention: alignment fitted to geometry with uncertainty; roughness as independent attribute.
- Acceptance: hairpin radius/width/superelevation within spec; no surface waviness beyond tolerance.
- Validation: Stelvio Pass.
- Limits: source resolution. Status: UNVERIFIED.

**A10 Gravel / dirt roads** (PARTLY)
- Symptom: players want gravel; surface tags incomplete.
- Root cause: sparse surface/tracktype tags.
- Resp: DATA, GEOM. WS: 12,02,03.
- Prevention: surface material as attribute with provenance and independent roughness.
- Acceptance: surface class tagged with provenance; unknown remains unknown.
- Validation: labelled sample regions. Limits: none known. Status: UNVERIFIED.

**A11 Roads: AI graph and traffic** (MITIGATED/OPEN)
- Symptom: U-turns at loaded-graph edge, no tunnel graph, AI drives off bridges.
- Root cause: navgraph partial and tile-bounded; tunnels excluded (crash at Fort Pitt).
- Resp: TOPO, EXPORT. WS: 13,03.
- Prevention: lane-level navigation graph from the canonical network, independent of tiles; adapters export.
- Acceptance: graph continuous across tile boundaries and through tunnels/bridges; connectivity validated.
- Validation: graph connectivity and topology tests; Fort Pitt.
- Limits: AI behaviour is consumer-specific. Status: UNVERIFIED.

---
## B. TERRAIN AND WATER

**B1 Smoothed DEM, cliffs, steep slopes** (MITIGATED)
- Symptom: cliffs become slopes; jagged hairpins; misplaced bridges/walls.
- Root cause: ~1.6 m/px imagery-derived 2 m grid; coarse elsewhere (GLO-30 30 m); bilinear interpolation only.
- Resp: TERR, DATA, GEOM. WS: 06,08,02,14.
- Prevention: fuse LiDAR/DSM/DTM with break-lines; representation supporting discontinuities.
- Acceptance: cliff height and slope recovered within tolerance where source data exists; unknown flagged elsewhere.
- Validation: lidar-covered cliff sites vs reference; storage cost of finer data (WS17).
- Limits: global coverage varies. Status: UNVERIFIED.

**B2 Terrain holes and fine ground (engine rule)** (fine mesh PARKED)
- Symptom: hole sample removes SW square; pale squares at hole corner; collision not solid below heightfield.
- Root cause: engine terrain model. Fine mesh caused lag spikes/flicker.
- Resp: EXPORT, STREAM, TERR. WS: 18,19.
- Prevention: engine terrain quirks live in adapters; canonical terrain has true openings/volumes.
- Acceptance: adapter generates engine terrain without pale squares; canonical model has no lattice-dependent holes.
- Validation: adapter test per consumer. Limits: BeamNG-specific. Status: UNVERIFIED.

**B3 Polar and extreme latitudes** (MITIGATED)
- Symptom: Mercator ends at 85.05; heights 0 m past 85; REMA gap near South Pole; sea ice shown as water.
- Root cause: projection and dataset coverage limits.
- Resp: COORD, DATA, TERR. WS: 15,14,07.
- Prevention: non-Mercator planetary indexing; explicit unknown for missing data (never 0).
- Acceptance: valid reconstruction/index across poles and antimeridian; missing data distinguishable from zero.
- Validation: polar benchmark regions; round-trip coordinate tests. Limits: no imagery past 85.05 in known sources. Status: UNVERIFIED.

**B4 Earth curvature and long sight lines** (SOLVED in BNE)
- Symptom: flat water plane diverges 0.3 m at 2 km, 7.8 m at 10 km.
- Root cause: planar approximation. Resp: COORD, WATER, STREAM. WS: 15,07,18.
- Prevention: ellipsoidal/geodetic canonical heights; local frames in adapters.
- Acceptance: results independent of local origin/rebase to specified tolerance.
- Validation: round-trip and rebase invariance tests. Limits: none. Status: UNVERIFIED.

**B5 Water, coasts, bays, rivers** (PAUSED; TOP10 #9)
- Symptom: shores, bay edges, carved beds, glossy far water.
- Root cause: engine water-object rules (F4): one per vehicle, surface at position, flat only; one flat plane floods low land.
- Resp: WATER, TERR, EXPORT. WS: 07,18.
- Prevention: hydrology-based water bodies with level/flow/bathymetry in canonical model; engine approximation in adapter.
- Acceptance: water surfaces consistent with terrain at shorelines; rivers continuous; levels sourced/inferred labelled.
- Validation: bays, rivers (various widths), NOAA bathymetry sites. Limits: bathymetry coverage. Status: UNVERIFIED.

**B6 Terrain trees and floating objects** (MITIGATED/OPEN)
- Symptom: trees in rowhouses, on graded faces, floating (28 items at Wabash portal).
- Root cause: placement not constrained by final geometry; engine returns -64 m outside blocks.
- Resp: VEG, GEOM, VALID. WS: 11,01.
- Prevention: placement queries final authoritative surfaces + exclusion volumes.
- Acceptance: no object floats/penetrates beyond tolerance; automatic check.
- Validation: contact checks; Wabash tunnel case. Limits: none. Status: UNVERIFIED.

**B7 Snow and weather rules** (policy SOLVED)
- Symptom: policy: snow only where real data says; never calendar/climate.
- Root cause: avoid invented dynamic state. Resp: DATA, STREAM. WS: 13,14.
- Prevention: dynamic layer separate from persistent geometry; observation-driven.
- Acceptance: every snow value traces to observation/weather estimate with provenance.
- Validation: provenance audit. Limits: weather data licences. Status: UNVERIFIED (policy only).

**B8 Generated ground (experimental)** (PARKED)
- Symptom: ground/roofs from S2/WorldCover/OSM instead of photos; deterministic; not game-tested.
- Root cause: need for procedural fallback. Resp: DATA, COMP. WS: 12,02,16.
- Prevention: procedural layer labelled `procedural` with provenance.
- Acceptance: deterministic; visually/measurably bounded vs reference. Validation: experiment. Limits: unknown. Status: UNVERIFIED.

---
## C. BUILDINGS AND OBJECTS

**C1 Building shape: roofs, courtyards, parts** (MITIGATED)
- Symptom: roof shapes from sparse tags, courtyards only on flat roofs, building:part columns, ML vs mapped heights, footprints overlapping roads (#505).
- Root cause: sparse semantics; own straight skeleton; overlap between independent layers.
- Resp: BLDG, DATA, GEOM. WS: 10,02,08.
- Prevention: parts-based semantic model, multi-source heights with uncertainty, ownership vs roads.
- Acceptance: valid watertight geometry; no overlap with owned road surfaces; height uncertainty recorded.
- Validation: Manhattan, Washington DC; reference LOD2 sets. Limits: data licences. Status: UNVERIFIED.

**C2 Windows, facades, night lights** (MITIGATED)
- Symptom: one material per sheet; some regions generic; emissive swaps.
- Root cause: limited facade semantics. Resp: BLDG, STREAM. WS: 10,12,09.
- Prevention: facade parameter model + material library, regional LOD2 where licensed.
- Acceptance: facade attributes with provenance; export parity. Validation: sample regions (France/NL/CH/EE/Vienna). Limits: licences. Status: UNVERIFIED.

**C3 Canopies, gas stations, industrial detail** (MITIGATED)
- Symptom: POI pins off 10-60 m, whole lot as one building, platform roof as canopy; tanks/silos detector P 0.95/R 0.73; solar farms TODO.
- Root cause: poor POI positional accuracy; detector/rule mismatch.
- Resp: BLDG, DATA, VALID. WS: 10,09,02.
- Prevention: conflation with positional uncertainty; detector precision/recall tracked.
- Acceptance: feature position error bounded; PR targets set per feature class.
- Validation: labelled samples. Limits: ML licence/data (WS14). Status: UNVERIFIED.

**C4 Street lighting, signs, furniture** (MITIGATED)
- Symptom: lamp LOD glow, 128-light pool, sign textures must be DDS (engine-specific).
- Root cause: engine constraints. Resp: EXPORT, STREAM. WS: 13,18,19.
- Prevention: abstract light/sign objects in canonical model; adapters handle LOD/texture format.
- Acceptance: canonical data engine-neutral; adapters document limits. Validation: adapter test. Limits: BeamNG-specific. Status: UNVERIFIED.

**C5 Parked cars, traffic** (stock system)
- Symptom: stock parking; adaptive traffic; default off.
- Root cause: dynamic content consumer-specific. Resp: EXPORT, STREAM. WS: 13.
- Prevention: dynamic layer separate from persistent geometry.
- Acceptance: persistent layer contains no traffic state. Validation: schema check. Limits: none. Status: UNVERIFIED.

---
## D. DATA QUALITY

**D1 Overture vs OSM disagreement** (corrections layer proposed)
- Symptom: tags lost/respelled; Overture splits features at cells; bridge+tunnel becomes two bridges; OSM edits change what players see.
- Root cause: independent pipelines, no stable identity, no conflation.
- Resp: DATA, COMP. WS: 02,14.
- Prevention: stable feature identity, conflation, corrections layer keyed by identity, frozen source manifests.
- Acceptance: identity survives source updates (rule TBD); conflicts recorded not silently resolved.
- Validation: version-pair replay tests (Compiegne). Limits: licensing (ODbL/CDLA etc. to be verified, WS14). Status: UNVERIFIED.

**D2 Missing grade separations/structure tags** (partly fixed via NBI/Wikidata)
- Symptom: rail over trunk with no bridge; untagged flyover; sparse bridge:structure.
- Root cause: source incompleteness. Resp: DATA, TOPO. WS: 02,04,14.
- Prevention: auxiliary inventories with provenance + geometric inference labelled `inferred`.
- Acceptance: each structure flag labelled measured/inferred; coverage metric reported.
- Validation: Queensboro etc. Limits: licensing of NBI/Wikidata outputs to be verified. Status: UNVERIFIED.

**D3 DEM is a surface model / coarse** (OPEN)
- Symptom: pads, forest edges as bumps; lidar coverage gaps change results by timing.
- Root cause: DSM contamination; nondeterministic data arrival.
- Resp: TERR, DATA, COMP. WS: 06,08,14,16.
- Prevention: DSM->DTM correction, frozen source manifests, deterministic data selection independent of arrival.
- Acceptance: identical output for identical manifest; DSM artefacts bounded or flagged.
- Validation: Brazil coarse coverage; lidar-present/absent comparison. Limits: none. Status: UNVERIFIED.

**D4 Imagery and photo sources** (OPEN)
- Symptom: regional 1 m photo hosts as throughput bottleneck; polar imagery missing.
- Root cause: external provider limits and coverage. Resp: DATA, COMP. WS: 14,16.
- Prevention: bulk acquisition under licence into content-addressed store (if rights allow).
- Acceptance: acquisition plan with rights per source. Validation: licence audit. Limits: rights. Status: UNVERIFIED.

**D5 Data supply and legal** (OPEN)
- Symptom: Overture parquet lacks page index; DuckDB 2.0 corrupts reads; geocoder refuses; unused data backlog; dropped-minus-sign coords; Mapillary GPS 5-20 m off.
- Root cause: tooling fragility; unclear terms.
- Resp: DATA, COMP. WS: 14,09.
- Prevention: source catalog with machine-readable rights; format-agnostic ingestion; input sanity checks.
- Acceptance: every source has recorded rights per dimension; ingestion validated.
- Validation: licence matrix review. Limits: legal uncertainty not advice. Status: UNVERIFIED.

---
## E. PERFORMANCE, DETERMINISM, CACHING

**E1 Cold-load cost** (OPEN; TOP10 #6)
- Symptom: NYC cold 7.5 min vs 7 s goal; 4.5 GB cache; ~240 probes per block; serial fetches; Deck 3.5 GB RAM.
- Root cause: on-demand reconstruction at the client side and network-bound acquisition.
- Resp: COMP, STORE, STREAM. WS: 16,17,18.
- Prevention: offline compile, clients download compiled products.
- Acceptance: measured time/bytes to drivable per environment vs explicit targets (BNE 7 s was a target, not measured result).
- Validation: benchmark suite (WS20). Limits: storage economics. Status: UNVERIFIED.

**E2 Determinism** (partly; TOP10 #7)
- Symptom: ARM vs x86 plans differ ~1e-12 m (max 9e-7); anchor rounding; open tunnels read in dict insertion order; covers depend on planning order.
- Root cause: float reduction order, hash order, libm, threads; order-dependent reads.
- Resp: COMP, VALID. WS: 16,20.
- Prevention: documented reproducibility contract per subsystem; order-independent algorithms; fixed-point/rounding policy; cross-platform CI.
- Acceptance: authoritative products bit-identical across threads/CPUs (or declared tolerance with justification).
- Validation: cross-arch/thread-count rebuild diff. Limits: GPU/numerical tolerance explicit. Status: UNVERIFIED.

**E3 Cache keys and staleness** (OPEN)
- Symptom: outputs change without cache invalidation; seam mixing of old and new data.
- Root cause: format-number keys bumped manually; missing inputs in keys.
- Resp: COMP, STORE. WS: 16,17.
- Prevention: content-addressed products; full dependency identity; atomic releases; schema version separate from cache invalidation.
- Acceptance: every output-changing input provably in the identity; mixed versions rejected by clients.
- Validation: mutation test (change each input, expect invalidation). Limits: none. Status: UNVERIFIED.

**E4 Seams: tiles, blocks, anchors** (OPEN)
- Symptom: steps, holes, pale squares at seams; rebase changes anchors.
- Root cause: reconstruction decisions depend on tile/block boundary.
- Resp: COORD, COMP, STREAM. WS: 15,16,18.
- Prevention: domains separate from tiles; boundary-invariant authoritative geometry; halo/shared boundary rules.
- Acceptance: result independent of tile partition and client origin.
- Validation: shift-grid and rebase invariance tests. Limits: none. Status: UNVERIFIED.

**E5 Hitches and high-speed streaming** (OPEN; TOP10 #8)
- Symptom: swap hitch 55 ms (est. 90-110 ms at 1 m), piece creation ~2 ms, long sessions stutter; fast drives outrun roads; collision ready needs 480+ m ahead; NaN at 150 mph was a test-driver ray bug.
- Root cause: client work at stream time; collision readiness policy.
- Resp: STREAM, EXPORT. WS: 18,19.
- Prevention: precompiled client-ready products, predictive prefetch, bounded per-frame cost.
- Acceptance: frame-time and readiness distance measured vs targets (TBD).
- Validation: speed ladder benchmarks per consumer. Limits: consumer-specific. Status: UNVERIFIED.

**E6 RAM and CPU totals** (OPEN)
- Symptom: need totals (CPU/mem/GPU/disk), Deck 10 GB; "FATAL MEMORY ERROR" on raw 1 m swap.
- Root cause: unmeasured whole-system cost. Resp: STORE, STREAM, COMP. WS: 17,18,20.
- Prevention: resource budgets as acceptance criteria.
- Acceptance: peak RAM/CPU/GPU/disk reported per benchmark. Validation: benchmark harness. Limits: none. Status: UNVERIFIED.

**E7 Review/fix loop (tq257)** (process)
- Symptom: 71% of Codex blockers were incomplete own fixes; 26% introduced by fixes.
- Root cause: symptom patching without invariant sweep.
- Resp: VALID (process). WS: 20.
- Prevention: invariant-first method (prompt §9), root-cause reassessment after second repair round.
- Acceptance: design note before each non-trivial implementation; recurring finding classes tracked.
- Validation: review-finding classification statistics. Limits: process. Status: UNVERIFIED (process adopted in AGENTS.md; unproven).

---
## F. PLATFORM / ENGINE LIMITS (become adapter constraints; canonical world must not inherit them)

**F1 Terrain collision about +-512 m; rebuild races** - Resp: EXPORT, STREAM. WS: 18,19. Prevention: adapter look-ahead; canonical model independent. Acceptance: adapter documents readiness distance. Status: UNVERIFIED.
**F2 One-sided terrain: car falls through in tunnel before road tile loads** - Resp: EXPORT, STREAM. WS: 18,19,05. Prevention: adapter readiness gating; tunnel colliders by vehicle proximity. Status: UNVERIFIED.
**F3 TextureCooker deadlock on runtime PNG; slot reuse** - Resp: EXPORT. WS: 19,12. Prevention: ship engine-ready compressed textures from compile step. Status: UNVERIFIED.
**F4 Water objects: one per vehicle, surface at position, flat only** - Resp: EXPORT, WATER. WS: 07,19. Prevention: adapter approximation of canonical water. Status: UNVERIFIED.
**F5 Hole SW-corner rule, pale squares, 2 ms/new shape** - Resp: EXPORT. WS: 19,06. Prevention: adapter-only terrain quirk handling. Status: UNVERIFIED.
**F6 Lighting: nulldetail LODs draw nothing; 128-spot pool** - Resp: EXPORT. WS: 18,19. Prevention: adapter LOD strategy. Status: UNVERIFIED.
**F7 Lua: getTerrainHeight -64 outside blocks; Forest local space; castRayStatic hits tree/wire** - Resp: EXPORT. WS: 19. Prevention: adapter placement helpers. Status: UNVERIFIED.
**F8 GPU: Vulkan GPUVM faults 0.40.4; gamescope WSI crash; engine patches (AV risk)** - Resp: EXPORT. WS: 19,18. Prevention: adapter compatibility matrix; no engine patches in core. Status: UNVERIFIED.
**F9 Mod edits while game runs break Lua; version updates need compat check; AI no navgraph tunnels/U-turns** - Resp: EXPORT. WS: 19,13. Prevention: adapter versioning and compat check. Status: UNVERIFIED.
**F10 pkill/pgrep -f matches calling shell** - tooling pitfall. Resp: process. Prevention: bracketed patterns, owned-PID tracking (AGENTS.md rule 9). Status: adopted as rule, UNVERIFIED.

For all F-rows: Acceptance (draft) = limit is documented in the relevant adapter spec and no canonical-model requirement derives from it. Validation = adapter conformance tests per consumer (Phase 6).

---
## Cross-cutting items from "Open items" section
- Local corrections layer keyed by stable id (D1) -> WS02.
- Sub-sea tunnels (A4), tunnel entrance redesign (A3), rail/road grade-separation inference (A6/D2).
- Water return (B5), 1 m terrain and device cost (B1/E6), polar imagery (B3/D4), snow from real data (B7), gravel (A10), solar farms (C3).
- Judge on BNE wide corpus (150-200 places) + 30 study sites; run US surveys 1-2 at a time (D3 timing hazard).
