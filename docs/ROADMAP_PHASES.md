# Roadmap: look, then speed, then distribution (owner plan, 2026-12-09)

Owner plan, in order. We are in phase 1.

1. **Make the generated world look good** (now). Accuracy and realism first. Only record cost while doing it (build wall time now goes to `<out>.build_timing.json`; package sizes in build reports).
2. **Make the generator fast and efficient.** Goal: generate the world quickly, i.e. raise offline throughput (km2 of compiled world per core-hour) as far as possible. This is about the GENERATOR, not the viewer.
3. **Distribute as instructions.** The generator downloads the data and images it needs, builds the world, then deletes the raw data. Its output is a very small instruction set (facts, recipe versions, pinned sources). A separate INSTRUCTION READER
   (runs where the world is viewed or played) builds the terrain and the high-quality world data from the instructions in real time. Two components, two speed goals: generator = throughput; reader = latency near the viewer.

## Measured so far (Fells Point, 0.375 km2, about 1,180 buildings; build time estimated from file write times before the timing file existed)
- Compile 1.6 to 15 min per area depending on cached measured inputs (ESTIMATE: about 5 min typical). Excludes data download and measurement steps, check and zip: not yet timed from a cold start.
- Package 272 MB, zip 151 MB (meshes 177 MB, textures 107 MB). Facade layout records 15 MB raw, about 1 MB gzipped. Raw lidar 42 MB.
- Extrapolation (ESTIMATE, one dense place): about 13 min per km2 compile only; 3 million km2 of built-up land is about 70 core-years (23 to 215 across the observed range), about a month on 1,000 machines. Finished meshes about 400 MB per km2 (about 1.2 PB for those cities), which is why distribution is instructions, not meshes.

## Phase 2 work (to start when the look is settled)
- Profile one cold, full build stage by stage (acquire, measure, compile, check, zip); list the top costs. HYPOTHESIS: measured-input processing and mesh writing dominate.
- Per-tile independence and a tile scheduler so many machines can build in parallel; cache keyed by pinned input hashes; skip unchanged tiles.
- Move hot loops out of Python (vectorise, then native code) behind the same deterministic outputs; every speed change must keep byte-identical output (the existing A/B test).
- Target throughput and measurement method to be set from the profile, before optimising.

## Rules to keep now so phases 2 and 3 stay possible
- Deterministic generation: same facts and recipe give the same bytes (tested today).
- Every source pinned by version and checksum so data can be fetched again.
- Raw data may be deleted after a build, but licence, attribution and notice records stay (including the ODbL credit and database offer, and the Mapillary logo and link where API-derived facts ship). Photos are deleted; derived facts are kept.
- The surviving file is facts plus recipe version, not meshes. Its format is still undecided (candidate, not a decision).

## Later (owner request 2026-12-10, not started): community editing
A hosted, OSM-style editable world map so people can hand-edit buildings and other features on top of the generated starting point. The generator must still be pushed to be as detailed and accurate as possible on its own; editing is not a substitute. See requirements/USER_DIRECTIVE_2026-12-09_maps_sources.md item 16 for the design constraints (override layer as a pinned input, stable object ids, licence settled first, reader unaware of edits). Needs an owner decision before any hosting or outside contributors.

