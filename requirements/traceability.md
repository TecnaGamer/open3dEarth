# Requirements Traceability Matrix (permanent)

Source: `requirements/source/worldgen-hard-list-1202.md` (sha256 847b65ca...f4c56, 2026-12-02). IDs A1-F10 are permanent.
All 46 issues (A1-A11, B1-B8, C1-C5, D1-D5, E1-E7, F1-F10) are listed. Revision T-004 (responses to reviews/T-001-verdict.md and reviews/T-003-verdict.md; see reviews/T-002-responses.md and reviews/T-004-responses.md).
Source provenance (source lines 3-9): compiled from BNE memory topic files, CHANGELOG known issues, ROADMAP, the 2026-11-16 road complaint survey and the tq257 brief.
Source warning: status words (SOLVED / MITIGATED / OPEN / PARKED) are "as of the memory files' dates, so a later commit may have changed a status; check before relying on one."
Source survey headline: bridges and tunnels are the mod's biggest complaint area (user, 2026-10-27); 393 of 975 GitHub issues were road-related by the 2026-11-16 survey.
"GH / reports / Discord" counts below are the source's per-topic survey tallies. All BNE facts here are BNE-reported (source), not independently validated.

## Conventions
- **Verification status** (new project): `UNVERIFIED` (nothing built/measured) | `RESEARCHING` | `DESIGNED` | `EXPERIMENT-PASSED` | `IMPLEMENTED` | `VERIFIED`.
  Every row is `UNVERIFIED` at Phase 0. A design mention never advances status.
- **BNE legacy status (as of source date)** in each heading = status word(s) the source gives for the legacy BeamNG.Earth implementation, quoted from the source. It is NOT this project's status. Where the source gives no status word for the issue overall the heading says "unspecified in source"; any subfeature history (a fix, proposal or open case the source reports without an overall status) is listed separately after it and is not the issue's overall status (D1, D2, B6, C3, E5). Mixed statuses are listed per subfeature (A7, B5). F-series headings use the same wording: "BNE legacy status (as of source date): ..."; F10 is a tooling pitfall for which the source gives no status.
- **Evidence labels** (AGENTS.md rule 3): *BNE-reported* = statement made in the source (unvalidated history, not a PUBLISHED citation); where this matrix attributes such a statement to the source, that attribution is itself DEDUCED from the supplied source text (the S refs locate it) while the statement stays BNE-reported; *DEDUCED* = this matrix's inference from source text; *HYPOTHESIS* = untested candidate. In "Root cause" lines, text under "BNE-reported" is the source's "Why"; anything under DEDUCED is not established. *S<n>* = line number(s) of requirements/source/worldgen-hard-list-1202.md locating a source assertion; each row has a "Source" line and "Root cause" lines carry S refs. Text that is not under BNE-reported (marked DEDUCED or HYPOTHESIS) is this matrix's interpretation, never source fact. A sequence in the source (X followed by Y) is reported as a sequence, not as causation, unless the source says "why"/"cause".
- **Responsibilities**: GEOM (canonical geometry/ownership), TOPO (network/topology), TERR (terrain), WATER, BLDG, VEG, DATA (fusion/provenance/licence),
  COORD (geodesy/index), COMP (offline compile/caching/determinism), STORE (storage/hosting), STREAM (client/streaming), EXPORT (adapters/interop), VALID (QA).
- **WS** = research workstream 01-20 (see research/BACKLOG.md).
- **Prevention** = candidate mechanism, a HYPOTHESIS to be compared against alternatives and tested; never a decision. No language, DB, CRS, spatial index, tile/mesh format or renderer is selected here.
- **Acceptance** = DRAFT; must be made measurable (thresholds set before experiments) in Phase 1/2. Core acceptance is stated as representation-independent physical outcomes. Reuse BNE numbers only as regression baselines with their stated conditions, never as project requirements.
- BNE-specific engine facts (F1-F9, "game engine") are **adapter constraints**, not canonical-world constraints. Each needs an outcome-based adapter conformance test (see F section). F10 is a tooling/process constraint, exempt from adapter conformance.
- Historical code paths/names in rows are source locators only, not implementation commitments.

Row format: Symptom | Root cause | Responsibilities | WS | Prevention (candidate) | Acceptance (draft) | Validation | Limits | Status

---
## TOP 10 trace (source lines 11-21; rank text preserved)
Source rank 1 also states "every road failure concentrates here" (A1/A2).
| Rank | Source text | Rows (primary + companions) |
|---|---|---|
| 1 | Stacked / multilevel interchanges and bridge-to-ground meeting; every road failure concentrates here | A1 (tag #1), A2 (companion; no rank tag in source heading) |
| 2 | Tunnels, especially portals/entrances and approaches | A3 |
| 3 | Grading: many roads at different heights sharing a 2 m terrain lattice | A5 |
| 4 | Grade separations missing from the map (rail over road, untagged flyovers) | A6, D2 |
| 5 | Sharp terrain: cuttings, retaining walls and cliffs vs a smoothed 2 m DEM | A8, B1 (source heading tags #5 "with B1"); B2 (named in rank text) |
| 6 | Cold world-gen cost versus data download (NYC cold 7.5 min vs 7 s goal) | E1 |
| 7 | Bit-identical plans across CPUs/threads, plus cache keys that miss an input | E2, E3 |
| 8 | High-speed streaming: collision and road tiles must be ready 480+ m ahead | E5, F1 |
| 9 | Water (sea, bays, rivers, sub-sea tunnels) under engine water-object rules | B5, A4 (sub-sea tunnels), F4 (engine water-object rules) |
| 10 | Contradictory / missing source data (OSM vs Overture vs DEM, surface models in the DEM) | D1, D2, D3, D4 |

---
## A. ROAD GEOMETRY

**A1 Multilevel bridges, stacked interchanges** (BNE legacy status (as of source date): MITIGATED; whole system under REWRITE; TOP10 #1)
- Source: S27-38 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom: overpass lying on the road below or just above it (road/rail/foot lower-level scope); several levels collapsed into one; parallel carriageways at different heights; torn ramp merges (Bay Bridge, Almondsbury tri-level, Fort Pitt, Miami, Perth, Tokyo, Four Level). Survey: about 55 GH issues "overpass too low or on the road".
- Root cause (BNE-reported, S30-32): deck height solved from DEM + OSM level/layer + ramp ratcheting; deck end takes ground at its end; DEM at an old interchange already has pads and fills smeared in; twin carriageways must share a height (DUAL_DECK_M); deck-over-deck lift once ratcheted up to 33 m; untagged stretches meet ramps at 0.05 m. DEDUCED: this describes a heightfield-centric pipeline; calling it "2.5D" is this matrix's interpretation, not source wording.
- Resp: GEOM, TOPO, DATA, VALID. WS: 01,03,04,02.
- Prevention (HYPOTHESIS): explicit 3D topology with per-surface ownership; vertical alignment solved as constraints (clearance, grade, continuity) not read from DEM; compare against alternatives.
- Acceptance (draft): every vertical clearance >= specified minimum; no two owned drivable surfaces intersect or coincide; deck grade/step within spec (thresholds TBD); twin carriageway height consistency.
- Validation: synthetic stacked-interchange fixtures + invalid fixtures; real: Almondsbury, LA Four Level, Fort Pitt, Miami, Bay Bridge, Perth, Tokyo. BNE bridgehealth survey of 43 places as baseline (conditions: that tool/survey): 38 decks over 10 % grade (a count of decks, not of places), 17 steps over 0.3 m, 27 ramp ends over 12 %.
- BNE-reported mitigations/history: pins/abutments, deck-over-deck rule, ramp trims, level rules in Rust; still seen on 1.10.x (more than 25 roads fully blocked). Rewrite: bridge-rewrite, archv2-approved, BNE_ROADSYS "road surface is master geometry, one owner per drivable face"; source says "Do not patch old code meanwhile" (process note, historical BNE context; see Open items).
- Limits: depends on tag quality (D2); NBI/Wikidata data licences (WS14). Status: UNVERIFIED.

**A2 Bridge deck ends: steps, lips, ledges, jagged pads** (BNE legacy status (as of source date): MITIGATED; TOP10 #1 companion)
- Source: S41-47 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom: 0.3 m step or ramp at the end of an overpass (I-405 case reproduced, not fixed); round jagged terrain pad over the deck end; bare pale slab without markings; autodrive crashing into the step.
- Root cause (BNE-reported, S43-44; attribution DEDUCED from S43-44): deck profile and grading disagree at the abutment (S43); grade_points blends neighbouring segments' heights with weight w/(1+(d/4)^2), so a road beside outvotes the road whose core holds the point.
- Resp: GEOM, TERR, TOPO. WS: 04,06,03.
- Prevention (HYPOTHESIS): one authoritative owner per surface at transitions; terrain and road ownership kept mutually consistent (road-derived/clipped terrain is one candidate, not an invariant).
- Acceptance (draft): continuous surface across bridge/ground transition within tolerance TBD (position, slope, curvature); no pad over deck end; no autodrive-blocking step.
- Validation: I-405 transitions (reproduced, not fixed in BNE), Nordschleife (8 reports at one site; source name is Nordschleife), Four Level (33 % over 25 m steep deck; inconsistent end heights); fail-first on BNE cases. Parity cross-link: Rust and Python grade_points must stay equal (see E2).
- BNE-reported mitigation: abutment rule within 14 m of a bridge end, global GRADE_SEP fade, EXTRAP_M 4.
- Limits: tolerance values undecided. Status: UNVERIFIED.

**A3 Tunnels: portals, lids, approaches, bores** (BNE legacy status (as of source date): fixes shipped 2026-11-12 with many cases OPEN; TOP10 #2)
- Source: S50-62 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom: portals blocked or filled with terrain; white/pale patches or holes beside portals; bores drawn on the surface or as open trenches; tubes missing (sub-sea, city cut-and-cover); stone block in a lane beside a low arch (Stuttgart); tunnel piece taller than the clearance between two decks; "players turn tunnels off on purpose"; user: "entrances are where the biggest problems are".
- Root cause (BNE-reported, S54-57): a tunnel feature arrives as differently CLIPPED parts per map cell with the same fid; terrain blocks, road tiles and grader run in different processes and zooms, so "every decision must read the same inputs or holes and meshes land metres apart"; terrain holes are per SW sample; cliff cuts at portals need square tests; DEM and OSM disagree (lidar shows open trench, OSM says tunnel); cover/burial tests (8 m cover, 5 % grade, 150 m run). DEDUCED: a synchronisation requirement across processes/zooms; whether a particular failure is an input mismatch must be evidenced per case (HYPOTHESIS otherwise).
- Resp: GEOM, TERR, TOPO, COMP, DATA. WS: 05,06,02,16.
- Prevention (HYPOTHESIS): tunnel as one feature identity with excavation volume + portal geometry, resolved in a domain independent of delivery tiles; compare alternatives.
- Acceptance (draft): every tunnel has closed bore, open unobstructed portal, terrain-excavation consistent with bore, identical result regardless of tiling and of process/zoom; portal synchronisation across zooms/processes tested (see M02).
- Validation: Stuttgart, Hamburg Elbtunnel, Fort McHenry, Burnley; tile-boundary shift test.
- BNE shipped (2026-11-12): network solve + one source per tunnel + burial (earthfast 256). BNE OPEN cases: Malta, Hamburg Elbtunnel, Moscow, NYC/FDR, Stuttgart breaks_upper 37, DC blocked mouths 8, Hospental-type short ridge tunnels, Bratenbrua white patches, Burnley #128 (land piece beside a dropped wet piece). A "dynamic tunnel system" redesign is queued (tunnels-redesign-todo). No AI graph through tunnels (navgraph.AI_TUNNELS False, Fort Pitt crash; see A11/F9). Tunnel survey: 51 GH / 23 reports / 118 Discord. Related: F5 (hole rule), A11/F9 (graph).
- Limits: coverage and quality of portal geometry data are unknown; sparsity is NOT supported by S50-64 (HYPOTHESIS to test, not a source fact). Status: UNVERIFIED.

**A4 Underwater / sub-sea tunnels** (BNE legacy status (as of source date): OPEN, deliberately left out; players ask for it; TOP10 #9 companion)
- Source: S67-70 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom: tunnel missing under harbour/fjord (Fort McHenry, Aspfjord, Ryfylke, Burnley under the Yarra).
- Root cause (BNE-reported, S68-69): sea WaterBlocks also lie under the land; approach trenches are below sea level so water shows in every portal; a "dry" sea mode failed; parts > 25 % wet are dropped whole (_mark_drowned), with a chain rule for adjacent parts.
- Resp: GEOM, WATER, TERR. WS: 05,07.
- Prevention (HYPOTHESIS): water bodies and dry exclusion volumes as first-class canonical volumes; engine water handled in adapter (F4).
- Acceptance (draft): tube present and dry below sea level; approach trenches dry; water exclusion validated; no whole-part drop caused by wet fraction in the canonical model.
- Validation: Fort McHenry, Burnley, Aspfjord, Ryfylke; fixtures for dry portals and adjacent wet/dry parts.
- Limits: engine-specific mismatch in adapters. Status: UNVERIFIED.

**A5 Grading beside/under other roads** (BNE legacy status (as of source date): MITIGATED; TOP10 #3)
- Source: S73-79 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom: terrain spikes/mounds through motorways under grade separations; junction warped by side road; roads in trenches or humps; steps at every junction (BR-381); wavy dirt roads; "bumpy roads" setting. Survey: 62 GH / 25 reports / 111 Discord.
- Root cause (BNE-reported, S75-76): map splits roads at every connector and each part was smoothed alone; DEM is a surface model in places (Copernicus GLO-30 shows pads, forest edges as 20-38 % bumps); underpass dips need shortfall rules; lattice is 2 m.
- Resp: GEOM, TERR, TOPO, DATA. WS: 03,06,02.
- Prevention (HYPOTHESIS): network-level alignment solve first, terrain conformed to it; DSM-to-DTM correction with provenance.
- Acceptance (draft): no terrain protrusion into any clearance envelope; no step at junctions beyond tolerance TBD; shortfall handling at underpasses validated; roughness kept as a separate road attribute ("bumpy roads" setting).
- Validation: BNE's general validation baseline is a wide corpus (150-200 places) plus 30 study sites (S78 "Judged now on the wide corpus"; S290-291); the source does not say these sites specifically exercise BR-381 junction steps or underpass shortfall. Phase 2 must name specific grading fixtures (BR-381 junction steps (S74), motorway-under-grade-separation, underpass dip/shortfall incl. local-road overpasses (S77-78), coarse-data rail underpass); roadprof/gradegrid-style profile checks (S79; to be rebuilt).
- BNE-reported mitigation: chains, point-reflected ends, 40 m motorway sigma, pins, underpass dip incl. local-road overpasses, coarse-data rail underpass fix.
- Limits: resolution depends on source. Status: UNVERIFIED.

**A6 Rail crossings; rail over/under road** (BNE legacy status (as of source date): PARTLY; inference OPEN; TOP10 #4 with D2)
- Source: S82-87 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom: embankment or viaduct drawn as solid block across a road; rail at grade across a motorway (no bridge in OSM, #387); short rail tunnel under a street with no road deck (Pregerson); raised track catching wheels; abandoned or historical lines built. Survey: 38 GH / 17 reports / 53 Discord.
- Root cause (BNE-reported, S85-86): grade-separation INFERENCE needed when the data has none; Overture rail class "unknown" = OSM proposed / construction (dropped); abandoned lines wanted but drawn worn.
- Resp: TOPO, DATA, GEOM. WS: 03,04,02.
- Prevention (HYPOTHESIS): explicit crossing topology (level crossing | over | under) with provenance (tagged | inferred | unknown), kept distinct from lifecycle classification (built | abandoned/historical | proposed/construction); inference rules separately validated.
- Acceptance (draft): each rail/road crossing classified with confidence and source-evidence class; rail lifecycle class recorded independently of crossing inference; no solid block across carriageway.
- Validation: BNE issue #387, Pregerson; precision/recall of inference on labelled set; lifecycle fixtures.
- BNE-reported state: coarse-data rail deck over road (25d69024), abandoned drawn worn, proposed dropped.
- Limits: legal source (WS14). Status: UNVERIFIED.

**A7 Junctions, banking, lane count and width** (BNE legacy status (as of source date), per subfeature: banking SOLVED 2026-10-28; junction humps/kerb slabs MITIGATED; lane count/width OPEN (part of road rewrite); roundabouts OPEN since early ROADMAP)
- Source: S91-98 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom: 5-8 % bump at each vertex (banking); junction surface humps, kerb/sidewalk slabs across lanes (20 GH / 7 / 19); abrupt narrowing often at a bridge, missing lanes, roads too wide, lanes lost on bridges (26 GH / 5 / 45); roundabouts: ring as cobbles, D-shaped island from the map outline. One "spikes beside road" report unexplained after the banking fix.
- Root cause (BNE-reported; attribution DEDUCED from the cited lines): banking (S91-93): map draws curves as chords with vertices 90-114 m apart, so per-vertex curvature gave 5-8 % bump; fix = curvature as turning over a 50 m stencil, 60 m runoff. Width/lane (S95-97): width per class; per-way lane tags (PR #471 regression on the Stelvio); no smooth lane-change model; user asked for dynamic, smooth lane/width changes (part of the road rewrite; user request, S96-97).
- Resp: TOPO, GEOM, DATA. WS: 03.
- Prevention (HYPOTHESIS): parametric horizontal/vertical alignment, variable cross-section, lane connectivity graph, junction templates; curvature from arc-length, not vertices.
- Acceptance (draft): curvature/grade/crossfall continuity within spec; smooth lawful width/lane-count transitions including lane additions and drops, with legal lane connectivity along every path; islands/roundabouts validated against source geometry and traversability (no mandatory circular shape).
- Validation: I-80 banking case, Stelvio, Compiegne roundabout; synthetic alignments.
- Limits: lane tags unreliable. Status: UNVERIFIED.

**A8 Retaining walls and cuttings** (BNE legacy status (as of source date): MITIGATED; not in an official-map-quality state; TOP10 #5 with B1)
- Source: S101-107 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom: wall so thick it merges into and covers the road above (Stelvio hairpins); walls do not blend with terrain; missing/extra walls at McGraw-Graben; lattice "teeth" up to 2.83 m in front of a sharp step.
- Root cause (BNE-reported, S103-105): DEM is smoothed (a vertical wall becomes a slope of at least ~4 m at 2 m cells); any sharp step on a 2 m lattice gives teeth; "only hiding works" (face moved, top evened).
- Resp: GEOM, TERR, BLDG(structures). WS: 06,12.
- Prevention (HYPOTHESIS): walls/cuts as explicit features in canonical geometry; terrain representation that supports discontinuities (candidates compared).
- Acceptance (draft): vertical faces represented without lattice artefacts; wall geometry meets terrain with no gap/overlap; material and context appropriate; vegetation contact/embedding validated.
- Validation: Stelvio hairpins, McGraw-Graben; synthetic sharp-step fixtures.
- BNE-reported appearance requirements (user): thick flat tops rejected; rock cliff meshes rural, thin concrete in cities, stone in parks, sunk into terrain with vegetation. BNE decisions 2026-11-01 (S106-107): rock-face dressing and 1 m terrain direction decided (a direction; the default is open work, S293); fine mesh dropped. BNE mitigations: sharp cuttings, dual_cap, concrete vs stone.
- Limits: the appearance preferences above are user-stated requirements (kept as historical context; not generic subjectivity). Status: UNVERIFIED.

**A9 Mountain switchbacks and hairpins** (BNE legacy status (as of source date): MITIGATED; surface texture, parapets, wall gaps OPEN)
- Source: S111-115 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom: wavy / grainy surface; continuous parapets (real: blocks with gaps); no walls within 15 m of hairpins; AI autodrive stalls at hairpins (stated as an AI limitation); mountain road given too many lanes after a per-way lanes tag.
- Root cause (BNE-reported, S113): GLO-30 (30 m) blurs hairpins; tight bends need own width/rules; Mapillary GPS 5-20 m off on hairpins.
- Resp: TOPO, GEOM, DATA. WS: 03,06,09.
- Prevention (HYPOTHESIS): alignment fitted to geometry with uncertainty; roughness as independent attribute.
- Acceptance (draft): hairpin radius/width/superelevation within spec; no surface waviness beyond tolerance; metrics for parapet gaps and surface texture; consumer AI limits separated from geometry validity.
- Validation: Stelvio Pass.
- BNE-reported mitigation: Spec.mountain rule (3+ switchbacks), steep grading flag, 1 m parapet threshold.
- Limits: source resolution. Status: UNVERIFIED.

**A10 Gravel / dirt roads** (BNE legacy status (as of source date): PARTLY)
- Source: S118-119 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom: players ask for gravel roads; OSM surface=/tracktype= and Overture surface not always present.
- Root cause (BNE-reported): none stated beyond tag availability. DEDUCED: sparse surface/tracktype tags.
- Resp: DATA, GEOM. WS: 12,02,03.
- Prevention (HYPOTHESIS): surface material as attribute with provenance (OSM surface=/tracktype= and Overture surface attributed separately) and independent roughness.
- Acceptance (draft): surface class tagged with provenance; unknown remains unknown; known gravel/dirt rendered as such.
- Validation: labelled sample regions. Limits: none known.
- BNE-reported state: dirt roads worn since 1.8.x, off-by-default wave; #455/#677 PRs and a survey queued (gravel-roads-todo). Status: UNVERIFIED.

**A11 Roads: AI graph and traffic** (BNE legacy status (as of source date): MITIGATED / OPEN)
- Source: S122-123 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom: U-turns at the edge of the loaded graph, no tunnel graph, AI drives off bridges and gets lost at interchanges.
- Root cause (BNE-reported): none beyond symptoms; "halo off for cost" (a cost tradeoff in ai-graph-facts). DEDUCED: partial/tile-bounded graph (matrix inference).
- Resp: TOPO, EXPORT. WS: 13,03.
- Prevention (HYPOTHESIS): lane-level navigation graph from the canonical network, independent of tiles; adapters export. Canonical connectivity (through tunnels/bridges) kept separate from per-consumer export/readiness.
- Acceptance (draft): canonical graph continuous across partition boundaries and through tunnels/bridges; connectivity validated; interchange routing cases; per-consumer export tested separately (F9).
- Validation: graph connectivity and topology tests; Fort Pitt (AI_TUNNELS False crash, see A3).
- Limits: AI behaviour is consumer-specific. Status: UNVERIFIED.

---
## B. TERRAIN AND WATER

**B1 Smoothed DEM, cliffs, steep slopes** (BNE legacy status (as of source date): MITIGATED; TOP10 #5 with A8)
- Source: S129-133 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom: cliffs and vertical walls become slopes; jagged hairpins; bridges and walls misplaced against terrain.
- Root cause (BNE-reported, S130-131): terrain grid 2 m sampled at ~z15 (1.6 m/px at 48 N), i.e. height sampling, not an "imagery-derived grid"; Mapterhorn z16/z17 only in lidar areas; elsewhere Copernicus GLO-30 plus z12 DSM filter; pipeline only interpolates bilinearly.
- Resp: TERR, DATA, GEOM. WS: 06,08,02,14.
- Prevention (HYPOTHESIS): fuse LiDAR/DSM/DTM with break-lines; representation supporting discontinuities.
- Acceptance (draft): cliff height and slope recovered within tolerance where source data exists; unknown flagged elsewhere.
- Validation: lidar-covered cliff sites vs reference; storage cost of finer data (WS17). Compare 1 m alternatives rather than inherit BNE parameters.
- BNE historical measurements (conditions: BNE pipeline): 1 m terrain direction decided 2026-11-01 (S106-107, S132; a direction, not a shipped default; the default is listed as open work, S293) (block swap ~29 ms measured, 4x heights/.ter size, Deck cost "to check"); z16 costs 1.2 s vs 0.6 s per cold block (3x tiles).
- Limits: global coverage varies. Status: UNVERIFIED.

**B2 Terrain holes and fine ground (engine rule)** (BNE legacy status (as of source date): fine mesh (BNE_FINE) PARKED/dropped 2026-11-01 after lag spikes and flicker; holes still used for tunnel portals)
- Source: S136-139 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom: a hole sample removes the square whose SOUTH-WEST corner it is (ownership: sample -> square to its NE); a kept square with a hole corner is drawn pale/beige; terrain collision is NOT solid below the heightfield; block collides about +-512 m around centre (see F1).
- Root cause (BNE-reported, S136-139): the source lists engine facts (hole-sample ownership, pale square, collision limits; S136-137; attribution DEDUCED from S136-139) and reports that the fine mesh (BNE_FINE) was parked/dropped after lag spikes and flicker, 2026-11-01 (S138). The source gives the sequence only; it does not state that the mesh caused them. HYPOTHESIS (untested, not DEDUCED): fine mesh may have contributed to the lag/flicker. Matrix B2 text was derived from engine facts; not a general cause.
- Resp: EXPORT, STREAM, TERR. WS: 18,19.
- Prevention (HYPOTHESIS): engine terrain quirks live in adapters; canonical model represents openings/excavations in a representation-independent way (mechanism undecided).
- Acceptance (draft): adapter generates engine terrain without pale squares under the exact ownership rule; canonical openings are specified physically (topology/coverage), independent of any sampling lattice. Adapter behaviour tested separately.
- Validation: adapter test per consumer; link F1/F5/A3. Limits: BNE-specific. Status: UNVERIFIED.

**B3 Polar and extreme latitudes** (BNE legacy status (as of source date): MITIGATED (hangs fixed))
- Source: S142-145 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom (BNE-reported, per-source limits; S142-144): Web Mercator stops at 85.05; Mapterhorn heights stop at 85.0 (0 m in the 85.0-85.05 band); GLO-30 used for |lat| >= 85; REMA has no data within ~100 km of the South Pole; north of 85 N no Copernicus files = 0 m. Past 85.05: snow colour only (no imagery); Arctic sea ice south of 85 N shows open water; north-up minimap not done.
- Root cause (DEDUCED from S142-144, BNE-reported facts; the source gives no "Why" line): projection and dataset coverage limits (Mercator bound S142; Mapterhorn/GLO-30/REMA/Copernicus coverage S142-143; imagery/sea-ice/minimap S144). Status word S145.
- Resp: COORD, DATA, TERR. WS: 15,14,07.
- Prevention (HYPOTHESIS): index scheme candidates compared for polar behaviour (non-Mercator is one candidate, not a decision); explicit unknown for missing data (never 0).
- Acceptance (draft): valid reconstruction/index across poles and antimeridian; missing data distinguishable from zero; coverage/void and display tested independently; per-source and per-hemisphere bounds recorded.
- Validation: polar benchmark regions; round-trip coordinate tests. Limits: no imagery past 85.05 in the sources BNE used (BNE availability, not a general claim). Status: UNVERIFIED.

**B4 Earth curvature and long sight lines** (BNE legacy status (as of source date): SOLVED by bounded water objects, far tiles)
- Source: S148-149 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom: flat water plane diverges 0.3 m at 2 km, 7.8 m at 10 km (BNE water-plane limit).
- Root cause (BNE-reported): water plane cannot follow the curve; heights use geodetic_to_enu (legacy implementation).
- Resp: COORD, WATER, STREAM. WS: 15,07,18.
- Prevention (HYPOTHESIS): geodetic/ellipsoid-aware height model is a candidate (not decided); local frames in adapters.
- Acceptance (draft): results independent of local origin/rebase to specified tolerance; curvature error tested across distances and seams separately from rebase invariance.
- Validation: round-trip and rebase invariance tests. Limits: BNE adapter limit = engine water plane (F4). Status: UNVERIFIED.

**B5 Water, coasts, bays, rivers** (BNE legacy status (as of source date): PAUSED since 2026-10-13 ("still some issues"); built: sea, lakes, wide rivers (tilted tiles), narrow rivers (River objects, flow), NOAA bathymetry; rest PARKED; TOP10 #9)
- Source: S152-157 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom: shores, bay edges, carved beds, glossy far water.
- Root cause (BNE-reported engine facts, S153-154; attribution DEDUCED from S153-154): WaterBlock surface is at its position (not box top) (S153); a vehicle sees only the newest water object it is in (edge nodes count only over one block) (S153-154); water created around a parked car is seen after it moves (S154); rivers lose near mesh if widest/SubdivideLength exceeds 8 columns (S154); one flat plane floods far low land (S154). Built/PARKED status: S155-156. "Flat only" applies to WaterPlane (F4), not all water objects.
- Resp: WATER, TERR, EXPORT. WS: 07,18.
- Prevention (HYPOTHESIS): hydrology-based water bodies with level/flow/bathymetry in canonical model; engine approximation in adapter.
- Acceptance (draft): water surfaces consistent with terrain at shorelines; rivers continuous; levels sourced/inferred labelled; adapter fixtures for overlapping objects, parked-car spawn, river widths, tilted wide rivers and flooding.
- Validation: bays, rivers (various widths), NOAA bathymetry sites; sub-sea tunnels link A4. Limits: bathymetry coverage. Status: UNVERIFIED.

**B6 Terrain trees and floating objects** (BNE legacy status (as of source date): unspecified in source; GRADED_CLEAR_M fix applied; Wabash slot OPEN)
- Source: S160-163 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom: street trees 1-2 m inside rowhouses; trees on graded cut/fill faces (fixed via GRADED_CLEAR_M); OPEN: a 10 m slot near the Wabash tunnel portal (28 items float). Trees with collision at high speed: see E5.
- Root cause (BNE-reported engine facts; attribution DEDUCED from S161): engine returns base z (-64 m) outside every block; tree items sit in Forest local space (S161). Historical: GRADED_CLEAR_M fix for graded faces (S160-161); Wabash 10 m slot, 28 items float, OPEN (S162). DEDUCED (not source): placement not constrained by final geometry.
- Resp: VEG, GEOM, VALID. WS: 11,01.
- Prevention (HYPOTHESIS): placement queries final authoritative surfaces + exclusion volumes.
- Acceptance (draft): no object floats/penetrates beyond tolerance; automatic check; engine -64 m / Forest-space handling in adapter (F7) and collision link to E5/F7.
- Validation: contact checks; Wabash tunnel case; 1-2 m rowhouse case. Limits: none. Status: UNVERIFIED.

**B7 Snow and weather rules** (BNE legacy status (as of source date): policy SOLVED; implementation follows (pending))
- Source: S166-168 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom/policy: rule (user, 2026-11-27): snow only where real data says it snowed or lies; local by elevation/aspect; never from calendar or climate. Bare deciduous trees by season are OK.
- Root cause (BNE-reported): none (policy). Resp: DATA, STREAM. WS: 13,14.
- Prevention (HYPOTHESIS): dynamic layer separate from persistent geometry; observation-driven.
- Acceptance (draft): every snow value traces to an observation-backed record with provenance (a modelled/climatological estimate alone does not qualify; Open-Meteo snow_depth was BNE's source); local terrain effects (elevation/aspect) tested; seasonal vegetation state distinguished from snow.
- Validation: provenance audit. Limits: weather data licences. Status: UNVERIFIED (policy only).

**B8 Generated ground (experimental)** (BNE legacy status (as of source date): PARKED/experimental)
- Source: S171-172 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom: ground + roofs from S2/WorldCover/OSM instead of 1 m photos (BNE_GEN_GROUND, off by default); deterministic across thread counts; not tested in game.
- Root cause (BNE-reported): none. DEDUCED/HYPOTHESIS: a procedural fallback may be needed where photo sources are missing.
- Resp: DATA, COMP. WS: 12,02,16.
- Prevention (HYPOTHESIS): procedural layer labelled `procedural` with provenance.
- Acceptance (draft): deterministic including thread-count equivalence; visually/measurably bounded vs a 1 m photo baseline.
- Validation: experiment. Limits: unknown. Status: UNVERIFIED.

---
## C. BUILDINGS AND OBJECTS

**C1 Building shape: roofs, courtyards, parts** (BNE legacy status (as of source date): MITIGATED on dev 2026-11-10)
- Source: S178-182 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom: roof shapes from sparse tags (half_hipped alias, saltbox, barrel), outline roofs (heightfield_roof), courtyards (holes on flat roofs only), building_part columns, ML heights vs mapped floors; footprints overlapping roads/sidewalks (#505 FrontageCoverage); buildings on roads: queued agent job. Research ranked next steps in docs/research/2026-11-10-buildings (local).
- Root cause (BNE-reported, S178-180): straight skeleton is BNE's own implementation (a mechanism, not an established cause). DEDUCED: sparse semantics; overlap between independent layers.
- Resp: BLDG, DATA, GEOM. WS: 10,02,08.
- Prevention (HYPOTHESIS): parts-based semantic model, multi-source heights with uncertainty, ownership vs roads.
- Acceptance (draft): valid watertight geometry for applicable solid objects; holes/courtyards on nonflat roofs; no overlap with owned road surfaces; sidewalk clearance; height-source comparison; height uncertainty recorded.
- Validation: Manhattan, Washington DC; reference LOD2 sets. Limits: data licences. Status: UNVERIFIED.

**C2 Windows, facades, night lights** (BNE legacy status (as of source date): MITIGATED; some regions generic)
- Source: S185-186 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom: one material per sheet, variety in Rust wall kernel, emissive swaps at 23:15 / 3:00 (PR #916 merged); BD TOPO (France, PR #456) and 3DBAG (NL) datasets; LOD2 for CH/EE/Vienna; roof photo colours.
- Root cause (BNE-reported): none. DEDUCED: limited facade semantics.
- Resp: BLDG, STREAM. WS: 10,12,09.
- Prevention (HYPOTHESIS): facade parameter model + material library, regional LOD2 where licensed.
- Acceptance (draft): facade attributes with provenance; day/night and material/LOD checks; export parity.
- Validation: sample regions with their dataset/type distinctions: France (BD TOPO), NL (3DBAG), LOD2 CH/EE/Vienna. Limits: licences. Status: UNVERIFIED.

**C3 Canopies, gas stations, industrial detail** (BNE legacy status (as of source date): gas-station canopy fix 2b44946, always on since 1.6.3; others unspecified; solar farms TODO)
- Source: S189-192 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom: Overture gas-station pins wrong by 10-60 m, whole lot mapped as one building, train platform roof mistaken for a canopy (fixed 2b44946). Tanks/silos/chimneys: NYC rooftop tanks detector P 0.95 / R 0.73 (scope: NYC rooftop tanks, not tanks/silos generally); procedural rule wrong by neighbourhood; bulkheads avoid only the procedural tank spot. Solar farms TODO (BNE idea: West Coast USA solarpanel model, rows in plant areas; historical mention).
- Root cause (BNE-reported): none beyond symptoms. DEDUCED: POI positional inaccuracy; detector/rule mismatch.
- Resp: BLDG, DATA, VALID. WS: 10,09,02.
- Prevention (HYPOTHESIS): conflation with positional uncertainty; detector precision/recall tracked.
- Acceptance (draft): feature position error bounded; PR targets set per feature class; industrial overlap and POI misclassification validated.
- Validation: labelled samples. Limits: ML licence/data (WS14). Status: UNVERIFIED.

**C4 Street lighting, signs, furniture** (BNE legacy status (as of source date): unspecified in source)
- Source: S195-197 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom: lamps visible to 3 mi: LOD ball glow (nulldetail drew nothing at any distance), 128-light pool; spacing per state. Signs: textures must be DDS (PNG deadlocks the engine TextureCooker; 3DMR textures with alpha still PNG, residual risk; runtime PNG deadlock).
- Root cause (BNE-reported): engine constraints (F3, F6). Resp: EXPORT, STREAM. WS: 13,18,19.
- Prevention (HYPOTHESIS): abstract light/sign objects in canonical model; adapters handle LOD/texture format.
- Acceptance (draft): canonical data engine-neutral; adapter tests for range/LOD transition and the alpha-texture path (F3/F6).
- Validation: adapter test. Limits: BNE-specific. Status: UNVERIFIED.

**C5 Parked cars, traffic** (BNE legacy status (as of source date): unspecified in source)
- Source: S200 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom: stock parking system used; adaptive traffic (docs/ADAPTIVE_TRAFFIC.md); distant traffic; default AI traffic off.
- Root cause (BNE-reported): none. DEDUCED: dynamic content is consumer-specific.
- Resp: EXPORT, STREAM. WS: 13.
- Prevention (HYPOTHESIS): dynamic layer separate from persistent geometry.
- Acceptance (draft): persistent layer contains no traffic state; consumer defaults (e.g. AI traffic off) are adapter-level.
- Validation: schema check. Limits: none. Status: UNVERIFIED.

---
## D. DATA QUALITY

**D1 Overture vs OSM disagreement** (BNE legacy status (as of source date): unspecified in source for the issue overall; subfeature history: local corrections layer keyed by OSM way id proposed, NOT started (wide-corpus) (S207-208))
- Source: S206-208 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom: tags lost or differently spelled (Overture splits features at tile cells, changes bridge+tunnel to two bridges, half_hipped); OSM edits change which version players see (Compiegne roundabout).
- Root cause (BNE-reported): none beyond symptoms. DEDUCED: independent pipelines; no stable identity or conflation (inference).
- Resp: DATA, COMP. WS: 02,14.
- Prevention (HYPOTHESIS): stable feature identity (distinct from BNE's historical OSM way ID key), conflation, corrections layer keyed by identity, frozen source manifests.
- Acceptance (draft): identity survives source updates (rule TBD); conflicts recorded not silently resolved; corrections persist across source revisions with provenance.
- Validation: version-pair replay tests (Compiegne roundabout; half_hipped example). Limits: licensing (ODbL/CDLA etc. to be verified, WS14). Status: UNVERIFIED.

**D2 Missing grade separations/structure tags** (BNE legacy status (as of source date): unspecified in source for the issue overall; subfeature history: fixes shipped (FHWA NBI, Wikidata, site rules) (S211-213), movable spans/cantilever profile not drawn (S213); TOP10 #4 [source tags #4] and #10)
- Source: S211-213 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom: rail over trunk with no bridge; untagged flyover stretch; bridge:structure sparse (Queensboro untagged).
- Root cause (BNE-reported): none beyond symptoms. DEDUCED: source incompleteness.
- Resp: DATA, TOPO. WS: 02,04,14.
- Prevention (HYPOTHESIS): auxiliary inventories with provenance + geometric inference labelled `inferred`.
- Acceptance (draft): each structure flag carries one of distinct states directly tagged / corroborated / inferred / unknown; coverage metric reported.
- Validation: Queensboro (untagged bridge:structure case) etc.
- BNE-reported shipped: FHWA NBI npz (15,060 rows), Wikidata npz (7,956; demolished excluded), site rules per structure. Not drawn: movable spans, cantilever profile.
- Limits: licensing of NBI/Wikidata outputs to be verified. Status: UNVERIFIED.

**D3 DEM is a surface model / coarse** (BNE legacy status (as of source date): unspecified in source)
- Source: S216-217 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom: Brazil and many regions are Copernicus GLO-30: pads, forest edges become bumps; lidar coverage gaps change results by timing (US lidar late answers made deck plans without lidar, so surveys must run 1-2 at a time).
- Root cause (BNE-reported): as stated. DEDUCED: DSM contamination; nondeterministic data arrival.
- Resp: TERR, DATA, COMP. WS: 06,08,14,16.
- Prevention (HYPOTHESIS): DSM->DTM correction, frozen source manifests, deterministic data selection independent of arrival.
- Acceptance (draft): identical output for identical manifest regardless of arrival order; DSM artefacts bounded or flagged.
- Validation: Brazil coarse coverage; lidar-present/absent comparison; same-manifest arrival-order regression (late vs on-time lidar); survey concurrency 1-2 at a time (see Open items). Limits: none. Status: UNVERIFIED.

**D4 Imagery and photo sources** (BNE legacy status (as of source date): unspecified in source)
- Source: S220 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom: regional 1 m photo hosts as bottleneck (EOX ~135 req/s; USGS 15/s limit is BNE's own choice, not a provider limit); polar imagery missing.
- Root cause (BNE-reported): as stated; provider capacity and local throttling differ. Resp: DATA, COMP. WS: 14,16.
- Prevention (HYPOTHESIS): bulk acquisition under licence into a content-addressed store (if rights allow).
- Acceptance (draft): acquisition plan with rights per source; throughput and coverage reported separately from rights.
- Validation: licence audit. Limits: rights. Status: UNVERIFIED.

**D5 Data supply and legal** (BNE legacy status (as of source date): unspecified in source)
- Source: S223-225 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom: Overture parquet: no page index, ~50 MB per place; DuckDB 2.0 pinned out (corrupts reads); photon.komoot.io now refuses requests (address search); unused data backlog: trees points, traffic signals, POIs, turn restrictions; player-report coordinates with dropped minus signs; Mapillary dashcam GPS 5-20 m off (test tooling; origin: player reports vs dashcam/test tool).
- Root cause (BNE-reported): tooling fragility as stated. DEDUCED: no cited cause links "unclear terms" to these failures; legal uncertainty is a separate concern.
- Resp: DATA, COMP. WS: 14,09.
- Prevention (HYPOTHESIS): source catalog with machine-readable rights; format-agnostic ingestion; input sanity checks; geocoding fallback.
- Acceptance (draft): every source has recorded rights per dimension; ingestion validated (coordinate sanity, toolbox accuracy, format integrity, geocoding fallback, named backlog traced separately).
- Validation: licence matrix review. Limits: legal uncertainty, not advice. Status: UNVERIFIED.

---
## E. PERFORMANCE, DETERMINISM, CACHING

**E1 Cold-load cost** (BNE legacy status (as of source date): OPEN, big program; TOP10 #6)
- Source: S231-236 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom (BNE-reported, distinct milestones): fresh NYC about 45 s drivable, far field 6.5 min, last road tile 7.5 min, cache 4.5 GB; goal 7 s (a target, not a measured result). First block graded 23 s (provisional 1 s) in game; ~240 Mapterhorn 404 probes per fresh block; serial map-cell fetches; teleport network-bound by BNE's own rate limits; Steam Deck 30 fps goal; server 3.5 GB RAM on Deck.
- Root cause (BNE-reported): none stated. HYPOTHESIS (not established): on-demand reconstruction and network-bound acquisition both contribute; client-side reconstruction is not shown by the source.
- Resp: COMP, STORE, STREAM. WS: 16,17,18.
- Prevention (HYPOTHESIS): offline compile, clients download compiled products.
- Acceptance (draft): measure time and bytes per readiness milestone (drivable, far field, last road tile) per environment, isolating reconstruction from acquisition and client instantiation; targets are set by the project, none inherited from BNE.
- Validation: benchmark suite (WS20). Limits: storage economics.
- BNE legacy program (history only): full Rust port, archv2 (one Rust process, deadline scheduling), adaptive worldgen goal, road products split (BNE_ROAD_PRODUCTS prototype first). Status: UNVERIFIED.

**E2 Determinism** (BNE legacy status (as of source date): unspecified in source for the overall rule; TOP10 #7)
- Source: S239-244 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom/rule: plans bit-identical on Linux/Windows/any CPU. Hazards: float reduction order, dict/hash iteration order, platform libm, threads. ARM vs x86 (2026-11-18): facts identical, 36/116 plans differ about 1e-12 m (max 9e-7 m, metres), numpy SIMD dispatch; AVX-512 players the real risk. 2026-11-26 finds: anchor key rounding (7 decimals vs exact); open tunnels read in dict insertion order (= thread timing); covers/keeps (not only covers) from "every cell planned so far". Pattern to review: any read over memo dicts filled by threads; keys that round an input others use exactly. Rust and Python grade_points must stay equal (AbutmentTest).
- Root cause (BNE-reported, S239-243): float reduction order, hash order, libm, threads; order-dependent reads.
- Resp: COMP, VALID. WS: 16,20.
- Prevention (HYPOTHESIS): documented reproducibility contract per subsystem; order-independent algorithms; cross-platform CI.
- Acceptance (draft): authoritative decisions identical across threads/CPUs per the strict source rule; any numerical tolerance must be separately justified and declared; arrival-order, key-precision (rounded vs exact) and Rust/Python parity checks included.
- Validation: cross-arch/thread-count rebuild diff. Limits: GPU/numerical tolerance explicit. Status: UNVERIFIED.

**E3 Cache keys and staleness** (BNE legacy status (as of source date): unspecified in source; TOP10 #7 companion)
- Source: S247-250 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom/facts (BNE-reported): plans and cell facts keyed by PLANS_FORMAT / FACTS_FORMAT (survive updates); any output change MUST bump the number in the same commit; golden test catches fixture-visible changes only. Road tiles and far content are code-keyed. Revisit cache: snapped anchors, valid only if revisit.faults() did not change. Per-anchor mixing of old and new data at seams is the stated RISK (not an observed-failure list).
- Root cause (BNE-reported, S247-250): manual number bump; code-keyed caches. DEDUCED: missing inputs in keys is a risk.
- Resp: COMP, STORE. WS: 16,17.
- Prevention (HYPOTHESIS): content-addressed products; full dependency identity; atomic releases; schema version separate from cache invalidation.
- Acceptance (draft): every output-changing input provably in the identity; mixed versions rejected by clients; cache domains (plans/facts, road tiles, far content, revisit) tested separately; cross-release seams/revisit and atomic dependency consistency tested.
- Validation: mutation test (change each input, expect invalidation). Limits: none. Status: UNVERIFIED.

**E4 Seams: tiles, blocks, anchors** (BNE legacy status (as of source date): unspecified in source)
- Source: S253-255 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom (BNE-reported): same tunnel/bridge part clipped per cell; overlapping blocks must agree (64 m halo; global texel grid for generated ground); rebase changes anchors; materials by 4 banks by block parity; seam failures show as steps, holes, pale squares.
- Root cause (BNE-reported): none stated beyond seam behaviour. DEDUCED: boundary-dependent decisions.
- Resp: COORD, COMP, STREAM. WS: 15,16,18.
- Prevention (HYPOTHESIS): domains separate from tiles; boundary-invariant authoritative geometry; halo/shared boundary rules.
- Acceptance (draft): result independent of tile partition and client origin, including clipped parts, overlapping-halo geometry, material banks and texel-grid seams.
- Validation: shift-grid and rebase invariance tests with overlapping geometry/material/texel fixtures. Limits: none. Status: UNVERIFIED.

**E5 Hitches and high-speed streaming** (BNE legacy status (as of source date): NaN item SOLVED; remainder unspecified; TOP10 #8)
- Source: S258-263 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom (BNE-reported measurements, conditions as stated): block swap hitch ~55 ms at 2 m; 90-110 ms estimated at 1 m 1024^2 (ESTIMATE); measured 29 ms on the Stelvio retry; piece creation about 2 ms each; long sessions get stuttery; fast drive through a dense city can outrun road surfaces. Collision: next terrain block took 7.5 s once because road tiles saturated pinned CPUs; after 4ab2c7c colliders solid at 184 mph for 480+ m, road tiles 608+ m; speed ladder to 300+ mph; goal 500 mph NYC. NaN at 150 mph under overpasses: SOLVED (the test driver's 1000 m ground ray hit decks); tree collision (SOLID_M) investigated earlier as a cause.
- Root cause (BNE-reported, S258-263): as stated: next terrain block took 7.5 s once because road tiles saturated pinned CPUs (S260-261); NaN under overpasses attributed to the test driver's 1000 m ground ray hitting decks (S262); tree collision (SOLID_M) was investigated as a cause earlier (S262-263). HYPOTHESIS (no source basis in S258-263; not DEDUCED from source): client work at stream time and a readiness policy may contribute to hitches and late readiness; to be tested, not assumed.
- Resp: STREAM, EXPORT. WS: 18,19.
- Prevention (HYPOTHESIS): precompiled client-ready products, predictive prefetch, bounded per-frame cost.
- Acceptance (draft): frame-time and readiness distance measured vs targets (TBD); terrain-collider readiness and road-tile readiness measured independently under CPU load; harness ray validated.
- Validation: speed ladder benchmarks per consumer. Limits: consumer-specific; BNE 480+ m / 608+ m / mph figures are historical baselines. Status: UNVERIFIED.

**E6 RAM and CPU totals** (BNE legacy status (as of source date): unspecified in source)
- Source: S266-267 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom (BNE-reported): user wants total CPU/memory/GPU/disk, not just fps. Deck 10 GB users; server six workers 0.3-0.5 GB; tile caches GBs; "FATAL MEMORY ERROR" on a raw 1 m swap on the Deck.
- Root cause (BNE-reported): none. DEDUCED: unmeasured whole-system cost.
- Resp: STORE, STREAM, COMP. WS: 17,18,20.
- Prevention (HYPOTHESIS): resource budgets as acceptance criteria.
- Acceptance (draft): elapsed, cumulative and peak CPU/RAM/GPU/disk reported per subsystem and system-wide (across workers, server, client) per benchmark.
- Validation: benchmark harness. Limits: none. Status: UNVERIFIED.

**E7 Review/fix loop (tq257)** (BNE legacy status (as of source date): unspecified in source; process; applies to all rows)
- Source: S270-271 (assertions BNE-reported unless labelled DEDUCED/HYPOTHESIS; those are this matrix's interpretations, not source fact).
- Symptom: 71 % of Codex blockers were incomplete own fixes (the line patched, the invariant not swept); 26 % introduced by fixes. Remedy per source: invariant-first design notes, replace patches with one mechanism. Applies to all of the above.
- Root cause (BNE-reported): symptom patching without invariant sweep.
- Resp: VALID (process). WS: 20.
- Prevention (required process; effectiveness UNVERIFIED, HYPOTHESIS that it reduces recurrence): AGENTS.md "Invariant-first method (user-specified)" (AGENTS.md lines 31-34) REQUIRES, for every non-trivial design or implementation, a concise design note first (line 32), one authoritative mechanism with failure cases and measurable acceptance criteria (line 32), and adversarial self-review (line 32); a second substantive repair round on related findings triggers root-cause reassessment, and repeated defects mean redesign or a scope-cut proposal to the user (line 33); owned-PID tracking is required by the Process-tooling rule (line 34; not part of rule 9, line 19). The Central rule (lines 6-8) also gates implementation. Whether these requirements reduce incomplete-fix recurrence is UNVERIFIED.
- Acceptance (draft): recurring finding classes tracked; invariant-wide (all-row) corrections tested for recurrence.
- Validation: review-finding classification statistics. Limits: process. Status: UNVERIFIED (process rules adopted in AGENTS.md; effectiveness unproven).

---
## F. PLATFORM / ENGINE LIMITS (become adapter constraints; canonical world must not inherit them)

Each F1-F9 row: BNE-reported fact (BNE legacy status (as of source date) noted), Resp, WS, Prevention (HYPOTHESIS), Acceptance (draft) = outcome-based adapter test, Status UNVERIFIED.
**F1 Terrain collision only about +-512 m centred on a block; forest/collision rebuild on large item counts races block swaps** (S: S275-276) (BNE legacy status (as of source date): mitigated with look-ahead probes (S276); TOP10 #8 companion) - Resp: EXPORT, STREAM. WS: 18,19. Prevention: adapter look-ahead. Acceptance: swap/probe test at high item counts; measured readiness distance recorded; collision distinguished from rendering. Status: UNVERIFIED.
**F2 One-sided terrain: car placed in a tunnel before its road tile loads falls through; mod waits on roads.settledFor and floorZ; tunnel colliders park until the CAR (not camera) is near** (S: S277-278) (BNE legacy status (as of source date): unspecified in source) - Resp: EXPORT, STREAM. WS: 18,19,05. Prevention: adapter readiness gating. Acceptance: spawn/teleport-before-road-tile test; car-vs-camera separation fixtures. Status: UNVERIFIED.
**F3 Engine TextureCooker deadlock on runtime PNG (use DDS only); texture/shape pool slot_<n>.cdae reuse** (S: S279) (BNE legacy status (as of source date): unspecified in source) - Resp: EXPORT. WS: 19,12. Prevention: adapter ships DDS from compile step. Acceptance: adapter DDS-only and slot-reuse conformance, incl. alpha inputs (C4). Status: UNVERIFIED.
**F4 Water objects: one per vehicle, surface at position, nudge needed; WaterPlane flat only (WaterPlane, not all water objects); newest-containing object wins; edge nodes count only over one block** (S: S280 for surface/nudge/WaterPlane constraints; S153-154 for newest-containing priority and edge-node scope) (BNE legacy status (as of source date): unspecified in source) - Resp: EXPORT, WATER. WS: 07,19. Prevention: adapter approximation of canonical water. Acceptance: adapter tests for nudge, newest-object priority, edge nodes, tilted wide river vs River object. Status: UNVERIFIED.
**F5 Terrain hole SW-corner rule (a hole sample removes the square whose SW corner it is), pale beige square from a kept square's hole corner, ~2 ms per new shape (historical cost)** (S: S281 for shorthand rule and cost; S136-137 for sample ownership and kept-square/beige artifact) (BNE legacy status (as of source date): unspecified in source) - Resp: EXPORT. WS: 19,06. Prevention: adapter-only quirk handling. Acceptance: exact sample ownership defined; visual artefact and shape-creation cost tests. Status: UNVERIFIED.
**F6 Lighting: nulldetail LODs draw nothing; 128-spot pool; lamp glow via multi-level LOD** (S: S282) (BNE legacy status (as of source date): unspecified in source) - Resp: EXPORT. WS: 18,19. Prevention: adapter LOD strategy. Acceptance: lamp visibility through LOD transitions validated. Status: UNVERIFIED.
**F7 Lua: getTerrainHeight returns -64 outside blocks; Forest local space; castRayStatic hits tree/wire collision** (S: S283) (BNE legacy status (as of source date): unspecified in source) - Resp: EXPORT. WS: 19. Prevention: adapter placement helpers; sentinel kept adapter-local. Acceptance: out-of-block placement, Forest transform, and tree/wire hit rejection/classification tests. Status: UNVERIFIED.
**F8 GPU: Vulkan GPUVM faults on 0.40.4; gamescope WSI crash on Deck (Deck-scope); Windows engine patches (texkeep etc., AV risk; Windows/texkeep scope)** (S: S284) (BNE legacy status (as of source date): unspecified in source) - Resp: EXPORT. WS: 19,18. Prevention: adapter compatibility matrix; no engine patches in core. Acceptance: platform/version-specific supported-configuration verification. Status: UNVERIFIED.
**F9 Mod file edits while the game runs break its Lua (full restart needed); BeamNG version updates (0.40) need the compat check first (check before upgrade); AI: no navgraph tunnels, U-turn at graph edge** (S: S285-286) (BNE legacy status (as of source date): unspecified in source) - Resp: EXPORT. WS: 19,13. Prevention: adapter versioning and compat check. Acceptance: restart/recheck and graph-boundary tests separately; topology link A11. Status: UNVERIFIED.
**F10 Pitfall for tooling: pkill/pgrep -f patterns match the calling shell** (S287; BNE legacy status (as of source date): unspecified in source) - process/tooling constraint, NOT an adapter or export constraint (exempt from adapter conformance). Resp: process. Prevention: AGENTS.md rule 9 (AGENTS.md line 19) requires never killing processes you did not start and bracketed pgrep patterns; the "Process-tooling rule" (AGENTS.md line 34, under "Invariant-first method", lines 31-34) requires tracking owned PIDs and bracketed patterns. These are required practice for agents; their effectiveness is UNVERIFIED. Acceptance: shell-safe process-selection check. Status: UNVERIFIED.

For F1-F9: Acceptance (draft) = limit documented in the relevant adapter spec, outcome-based adapter conformance test per constraint (listed above), and no canonical-model requirement derives from it. Validation = adapter conformance tests per consumer (Phase 6). Core acceptance stays representation-independent physical coherence; BNE behaviour/limits live only in historical or adapter fields.

---
## Cross-cutting items from "Open items" section (source lines 289-293)
- Wait for the road system rewrite design to land before touching bridge code (historical BNE context, A1); judge on the BNE wide corpus (150-200 places) plus 30 study sites; run US surveys 1-2 at a time (D3 timing hazard).
- Tunnel entrance redesign (A3); sub-sea tunnels (A4); rail/road grade-separation inference (A6/D2); local data-corrections layer (D1; BNE historical key was OSM way id, "proposed, NOT started"; project candidate = stable identity, distinct).
- Water return (B5); "1 m terrain default and Deck cost" (S293, B1/E6; listed as open work: the source reports a historical 1 m direction decided (S106-107, S132-133), not a default); polar imagery (B3/D4); snow from real data (B7); gravel roads (A10); solar farms (C3).

---
## Proposed additional requirements (NOT issue IDs; DRAFT; each tagged with the T-001 finding it answers)
These are candidate sub-criteria; they do not alter the 46 IDs, do not select technology, and remain UNVERIFIED.
- [M01] Rail lifecycle (A6): lifecycle class (built/abandoned/proposed) tested independent of crossing inference.
- [M01] Wall/parapet realism and gaps (A8/A9): context-appropriate appearance and gap metrics.
- [M01] Multi-source building height, courtyard and sidewalk conflict resolution (C1) with recorded uncertainty.
- [M01] Source-backed local snow plus seasonal vegetation (B7); explicit directly tagged / corroborated / inferred / unknown evidence states (A6, D2).
- [M02] Multi-stage readiness and CPU-contention tests with independent milestone instrumentation (E1, E5).
- [M02] Cumulative and whole-system resource accounting by subsystem and in total (E6).
- [M02] Arrival-order, exact-vs-rounded cache-key coherence and applicable Rust/Python parity tests (D3, E2, E3, A2).
- [M02] Portal synchronisation across zooms and processes (A3). Carry historical measurements as baselines with their conditions.
- [P02] Candidate boundaries: representation mechanisms (openings/volumes, planetary indexing, ellipsoidal heights, offline compile, content addressing) stay prevention candidates; acceptance framed as physical topology, coverage and geometry invariance, valid applicable solid geometry, legal lane connectivity.
- [P03] Evidence class and source-line citation per causal assertion; historical measurements separated from new criteria.
- [P01] Outcome-based adapter test per F1-F9 adapter constraint (F10 tooling check separate); core acceptance representation-independent.
