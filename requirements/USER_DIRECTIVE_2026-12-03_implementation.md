# User directive 2026-12-03: transition from research to active development

Source: user message "Final research handoff and transition to active development" (condensed faithfully by the
coordinator; the user's wording governs where this file is unclear). Authoritative for all agents.

## Strategy
- Long term: open-source, engine-independent, geographically accurate, simulation-ready Earth.
- Immediate: a functioning OFFLINE WORLD COMPILER, demonstrated on several geographically diverse showcase regions.
  Public demonstration (later, needs separate approval) may be used to seek donations/sponsorship. Make no promises
  about donation revenue or planetary coverage. NOT compiling or hosting the planet initially.
- Research is now a supporting activity for development. The next deliverable is working code and an actual compiled scene.

## Foundational invariants (ACCEPTED; architectural invariants, not a mandate for a universal ontology)
Identity: persistent feature identity independent of mutable position, source IDs, classification and delivery tiles;
external IDs are mappings, not the sole authority; updates, splits, merges keep explicit lineage; identity
generation/reconciliation supports reproducible compilation.
Coordinates: explicit CRS, horizontal and vertical datums, units, epochs where relevant; globally referenced authoritative
positions; bounded local frames for detailed geometry; NO absolute planetary float32; explicit precision/tolerance contracts.
Physical ownership: each authoritative physical surface/structure has a defined owner; overlapping observations do not
imply overlapping physical surfaces; terrain, transportation, structures, water and underground spaces share physical
constraints; reconstruction domains and delivery tiles are distinct; delivery boundaries never determine identity.
Provenance: every derived authoritative feature traceable to source observations, versions, legal terms and processing
decisions; observed / inferred / procedural / unknown distinguishable; never silently turn guesses into facts; lineage
sufficient for attribution and licence audits.
Engine independence: authoritative geometry/semantics independent of any renderer/simulator; visual, collision and
navigation products derivable independently; visual LOD never compromises authoritative physical surfaces;
engine-specific restrictions live in exporters and clients.

## Implementation direction (provisional candidates, not mandatory dependencies)
Modular offline compiler; modular monolith, not microservices; small versioned internal contracts; replaceable components.
Candidates: Python orchestration; Rust/C++ native components where justified; GDAL, PDAL, PROJ, GEOS/Shapely,
Manifold/CGAL/libigl; GeoParquet; 3dfier, City4CFD, Roofer; OpenDRIVE, Lanelet2; CityGML/CityJSON/IFC/CDB as semantic
references; glTF first visual output; 3D Tiles future streaming; meshoptimizer/Basis later.
Do not choose a technology just because several reports mention it. Do not reimplement mature low-level technology; do not
write expensive geometry in slow Python loops; do not rewrite working modules without practical reason. Prefer legally
uncomplicated dependencies. GPL/AGPL/LGPL, share-alike and commercial-use restrictions need review; a process boundary does
not automatically resolve licensing.
Design for replacement of: terrain, road, bridge/tunnel, building, vegetation, material inference, geometry kernels,
source datasets, compression, output formats, storage providers, scheduling. Small clear interfaces; NO plugin framework yet;
versioned data contracts and migration paths; track inputs/outputs for incremental rebuild (simple manifests first).

## Showcase regions
Provisional pair: Rotterdam (NL) and Bergen (NO). Verify coverage, legal terms, vintages before downloading. Small slices:
0.25-1 km2 first full run; 1-4 km2 infrastructure tests; 5-15 km2 showcase; larger only after measuring cost and quality.
Coordinator may adjust boundaries and pick better nearby sites without approval. Do not hand-author showcase regions in ways that
hide weaknesses of automatic generation. Later: dense Japan, arid, poor-coverage regions.

## Milestones
M0 compiler skeleton: build/test setup; source adapter interfaces; normalized observations; persistent feature identity
foundations; coordinate policy; provenance records; compile manifests; basic dependency tracking; one simple output path;
small synthetic fixtures. Exit: reproducible local compile command; actual compiled output; traceable input/config refs;
tests for foundational contracts. Do NOT make it a lengthy documentation phase.
M1 first geographic scene: real data ingestion; bare-earth terrain; basic roads; simple buildings; basic water; basic reusable
materials; visual and collision products; simple viewer or existing visualization tool. Exit: automatically compiled real region,
interactively inspectable; record compile time, peak memory, output size; viewer needs no source downloads. Approximate where
necessary, clearly marked.
M2 physically coherent transportation: continuous roads, junctions, explicit bridge/tunnel relationships, terrain grading,
abutments, retaining walls, portals, vertical clearance, lane/network connectivity. Evaluate existing algorithms first. Do NOT repeat
the BeamNG.Earth pattern of independently generated conflicting geometry repaired by accumulating patches; reconcile through
shared physical constraints. Permanent regression fixtures.
M3 showcase appearance: buildings/roofs, ground materials, markings, curbs, sidewalks, vegetation, street furniture, signs,
signals, variation. Reusable legally usable assets; no unique high-res texture per feature.
M4 second region and delivery: contrasting region on the same core; measure bytes/km2, CPU and wall time, peak memory, input
acquisition cost, runtime loading, geometry/physical correctness, accuracy vs reference. Only the delivery/simulator integration
needed for the first demonstration.
M5 public technical preview: reproducible demo, documented sources and attribution, known limitations, visuals, physical
correctness evidence, metrics. PUBLICATION REQUIRES SEPARATE APPROVAL.

## Testing
Proportionate engineering validation: synthetic fixtures, real regression locations, geometry validity, physical continuity,
clearance, lane connectivity, cross-domain seams, reproducibility, visual regression where useful. Test observable behaviour and
physical invariants, not output formatting. Determinism defined at subsystem boundaries; preserve exact identity/topology where
required with explicit numerical error bounds elsewhere; bit-identical output where required for content addressing, cache
correctness or a declared artifact contract. Do not silently weaken determinism requirements. EX-0 stays parked; formal
comparative claims dependent on it stay blocked; ordinary engineering and exploratory tests do not depend on it. No
publication-quality methodology for routine implementation.

## Coordinator autonomy
Authorized without further asking: create/modify project files, implement, test, fixtures, local builds/tests/benchmarks,
reversible prototypes, branches/worktrees, local commits, assign agents, reprioritize, ordinary implementation choices,
refactors, defect fixes, reasonable defaults, proceed to the next task. Do not stop after each task or milestone to ask. Keep
persistent project state; keep coordinator context bounded. Use Codex and Claude by demonstrated effectiveness. Review depth
proportionate to consequence.

## Permissions (unchanged until broadened)
Restrictions on downloads, dependency installation, remote access, private data, spending and external actions REMAIN. No
system-wide installs, no elevated privileges, no credentials, no provider contact, no publishing, no purchases, no remote
machines. Prepare ONE consolidated resource request (see RESOURCE_REQUEST.md). Continue unblocked local work meanwhile.

## Escalate only for
Significant change of objectives; hard-to-reverse foundational architecture change; material legal uncertainty; security or
privacy risk; spending; external publication/communication; destructive operations; exceeding resource limits. Otherwise pick a
reversible default and document it. Uncertainty becomes a bounded experiment or task. Consolidate escalations. A blocker in one
subsystem must not stop unrelated work.

## Explicitly defer
Planet-wide compile/hosting; distributed compilation; custom DB engines; custom geometry kernels without demonstrated need;
custom codecs; plugin frameworks; universal ontologies; every simulator exporter; comprehensive neural reconstruction; full formal
comparative benchmarking; advanced production infrastructure; paid hosting.

## Addendum 2026-12-03 (user): the compiler is not a rendering engine
The viewer stays an inspection/debugging tool. Do NOT spend effort on viewer shadows, lighting, reflections, atmosphere, post-processing or anything a consuming
game engine already does. Prioritise quality, accuracy, completeness and detail of the GENERATED WORLD: terrain with preserved breaklines; physically accurate roads;
bridges/tunnels and associated structures; detailed buildings and architectural features; vegetation and roadside infrastructure; curbs, sidewalks, markings,
surface boundaries; reusable PBR materials/assets; correct normals, UVs, material assignments; accurate collision; semantic information for consumers.
Distinguish PHYSICAL geometry, VISUAL-ONLY geometry and MATERIAL-LEVEL detail. No high-res collision for purely decorative features. Preserve observed detail where data
exists; use clearly identified procedural detail elsewhere. A capable engine should need no geographic reconstruction. Reconstruction quality over viewer aesthetics.

## Addendum 2026-12-03 (user): living and dynamic world (long-term requirement, NOT an M1/M2 interruption)
The platform must eventually support more than a static snapshot, engine-independently (BNE already does seasonal vegetation, rain/snow accumulation, lit buildings at night).
Layers kept SEPARATE: (1) permanent geographic geometry+semantics; (2) environmental/physical properties; (3) dynamic environmental state; (4) runtime simulation;
(5) engine-specific rendering/physics. No per-season/weather/time-of-day full world products. No expensive geographic reconstruction at runtime on condition change.
Future capabilities to not preclude: seasonal vegetation, species-dependent foliage/growth, hemisphere/climate/elevation seasons; rain/snow/frost/ice accumulation;
wetness, permeability, drainage; weather-dependent friction; dynamic water levels/tides; window illumination/occupancy; streetlights; traffic signals and dynamic
transportation; parked vehicles, pedestrians; agricultural/ecological seasonality; environmental audio; long-term geographic change.
Compiler provides stable semantic properties where appropriate: vegetation species/probable class, dimensions, seasonal traits; surface material, permeability, drainage,
physical properties; building usage, floors, windows, emissive regions; streetlight positions and fixture types; traffic infrastructure and connectivity; water
classification; stable feature IDs and procedural variation seeds. Observed vs inferred vs procedural distinguished per property. Dynamic state lives apart from permanent
data; lightweight runtime updates without rebuilding the world; possibly an optional engine-independent environmental simulation reference library later. No engine-specific
weather/shader/lighting in the authoritative representation. Do NOT design an exhaustive environmental ontology or build a full runtime simulation now; research each system when it becomes relevant.

## Addendum 2026-12-03 (user): continuous planetary-scale world (foundational scalability requirement)
One continuous geographically referenced world from centimetre ground detail to the whole planet from space (BNE already has unlimited draw distance, true curvature,
horizon visibility, travel to space). Do not design around isolated flat maps with arbitrary draw distances. Account for: Earth curvature; continuous positioning; accurate
geometric horizon and terrain occlusion; hierarchical planetary LOD; high-precision local frames; polar regions and antimeridian continuity; seamless transitions between
resolutions; cross-tile and cross-LOD consistency; horizon/visibility culling; predictive streaming for driving/flight/orbit; independent visual/collision/navigation detail;
sparse high-resolution regions inside lower-resolution global coverage. Progressive coverage: (1) low-res global, (2) intermediate regional, (3) high-res local terrain/features,
(4) fully reconstructed simulation-grade showcase regions; detail expandable without recompiling the global layer; missing detail falls back to lower resolution with defined
limits. Compiler provides geometry, spatial bounds, geometric-error metadata, hierarchy info, compiled LODs where required. Consumers own rendering, visibility selection, atmosphere,
engine resource management. Optional engine-independent streaming library later. No engine limits in the authoritative representation. Visual LOD must not redefine physical
feature identity or compromise required collision accuracy. Vehicle speed influences streaming priority/prefetch, not sole determinant of visual detail. NOT now: full global
compile, advanced planetary LOD, large-scale streaming. Now: keep coordinates, identity, spatial boundaries, manifests and output contracts planetary-compatible; add small
regression fixtures for geographic boundary and precision behaviour. No new broad research/architecture cycle.

## Addendum 2026-12-03 (user): BeamNG.Earth as reference implementation; continuous technology improvement
BNE is a reference implementation, baseline and regression source, NOT the quality ceiling or a template. Preserve CAPABILITIES (continuous planetary geography, curvature/horizon,
ground-to-space, global+regional coverage, transport, buildings, vegetation, ground materials, water, navigation/traffic, weather, seasons, dynamic surface conditions, night
illumination, predictive streaming, cached/offline operation), not implementations. Before each major subsystem do a focused, proportionate assessment of: BNE implementation,
open-source/mature libraries, published research, national reconstruction programmes, better source datasets, new methods only if existing are inadequate. No automatic porting
of BNE code, no automatic rejection for newer/complex methods; published research is not assumed production-ready. Evaluate on: physical correctness, geographic accuracy, detail,
ground-level realism, environmental realism, robustness to incomplete/contradictory observations, global applicability, determinism, runtime performance, storage density,
streaming efficiency, offline cost, maintainability, extensibility, licensing. Simplest approach that meets quality/reliability/scalability. Exploit offline compute where it buys
quality (joint road/terrain/structure reconstruction, bridge geometry from point clouds, underground volumes, breakline-preserving terrain, building/facade reconstruction,
tree detection, ground semantics, material inference, hydrologically consistent water, climate-dependent vegetation, snow/surface conditions, traffic/building semantics,
precompiled planetary LOD) as directions, not simultaneous requirements; costs must stay reasonable at planetary scale. BNE reuse classification per subsystem: reuse directly |
reuse with refinement | extract and adapt | algorithmic reference | performance/quality baseline | regression reference | replace with better established method | new method | leave
behind (engine-specific). Preserve copyright notices; verify third-party code/data/asset licences separately. Do NOT reproduce: independently generated conflicting surfaces,
terrain-first assumptions, patch-on-patch grading, tile-dependent reconstruction, engine restrictions in authoritative data, anchor-dependent identity, runtime reconciliation of
infrastructure, validators of stand-ins. Keep baselines (BNE, previous compiler, third-party, independent reference data, regression locations) with metrics (geometric error,
continuity, clearance, completeness, detail, time, memory, size); no superiority claims without evidence; no tuning only for showcase regions. Research-on-demand: no new broad
research phase; focused assessment before each major subsystem; if a consequential gap remains, write a focused standalone Deep Research prompt for the user and continue unrelated
work. Retain source observations/intermediate evidence for reconstruction improvement; versioned artifacts and incremental builds; remove superseded implementations when appropriate;
no speculative abstraction layers. Regression corpus from BNE issue history and hard-list, incrementally, alongside Rotterdam/Bergen. Do not modify BNE. Do not pause M1/M2.

## Addendum 2026-12-04: bridges and road markings (user)
Dedicated attention in the new compiler (both persistent BNE difficulties). Integrated into M2/M3; no broad research restart; unrelated work not blocked.
BRIDGES: not merely an elevated road surface; eventually complete, geographically appropriate structures: deck geometry, curvature, superelevation, variable cross-sections, continuous approaches, abutments, piers/supports, girders, trusses, arches, suspension/cable-stayed, barriers/railings, expansion joints, pedestrian/bicycle facilities, correct clearance, integrated markings. Evaluate observation-based reconstruction from LiDAR, infrastructure inventories, aerial imagery, legally usable street-level imagery. Quality levels by source availability; measured/inferred/procedural distinct; do not assume generic concrete deck on evenly spaced pillars. Evaluate the reference-line approach (curves, banking, widths, continuous lanes). Regression cases: complex interchanges, approaches, railway crossings, bridges over water, unusual structure types. Physical correctness first; structural visual detail improves incrementally.
MARKINGS: semantic transportation features derived from actual road/lane geometry: lane dividers, centrelines, edge lines, solid/dashed, arrows, turn lanes, stop/yield lines, crossings, merge/diverge, exit gores/chevrons, bicycle/bus lanes, parking, regional symbols. Must conform to the final road surface (curves, slopes, banking, bridges, tunnels); must account for lane topology and junction connectivity; prevent overlap, wrong direction, floating, discontinuity, outside-road; country conventions where unobserved; investigate extraction from aerial/street-level imagery and authoritative databases; prefer observed geometry where reliable and legal; engine-independent definitions (clients render decals/meshes/materials).
TECHNOLOGY: BNE implementations are references, not optima; evaluate research, civil-engineering methods, open source, standards, better data; exploit offline compile; for consequential gaps prepare focused Deep Research prompts for the user.
