# BACKLOG (implementation; coordinator-maintained; updated 2026-12-03)

Order = priority. Status: TODO / RUNNING / DONE / BLOCKED(reason). Derived from requirements/USER_DIRECTIVE_2026-12-03_implementation.md.
Refine after research/external/SYNTHESIS.md lands.

| ID | Item | Status | Notes |
|---|---|---|---|
| M0 | Compiler skeleton: contracts (identity, coords, observations, provenance, ownership), manifest + incremental rebuild, one glTF + collision output, synthetic fixtures, tests | RUNNING (opus implementer) | stdlib+numpy only; compiler/ |
| M0-R | Independent review of M0 contracts (Codex), proportionate E1 | TODO | after M0 hand-back |
| RES | Resource envelope | DONE (approved 2026-12-03) | RESOURCE_REQUEST.md; venv installed |
| SYN | One actionable synthesis of EXT-01..07 + Codex EXT-001/002/006 | RUNNING (2 readers, then merge) | research/external/SYNTHESIS.md |
| DATA-1 | Verify Rotterdam + Bergen source coverage, licences, vintages, sizes for 0.25-1 km2 slice (no download) | TODO | feeds M1; read-only web fetch |
| M1-a | Ingestion adapters: DEM/LiDAR raster, vector roads/buildings/water | TODO (unblocked) | rasterio/pyproj/shapely/laspy/pyarrow installed; PDAL pending |
| M1-b | Bare-earth terrain, roads, buildings, water, materials, visual+collision products, viewer | TODO | needs M0 + data |
| M1-c | Viewer: existing tool (glTF viewer) | TODO | no custom renderer |
| EXP-1 | Geometry-kernel shootout (GEOS/Manifold/CGAL) on 20-50 pathological road/terrain/portal fixtures | TODO (GEOS+Manifold installed; CGAL later) | EXT-07 top experiment |
| EXP-2 | Compile-domain seam experiment (structure spanning 4 domains, shuffled job order) | TODO | can run on M0 synthetic fixtures |
| EXP-3 | Persistent identity experiment (two vintages) | TODO | needs real data |
| EXP-4 | Storage density: unique vs instanced vs semantic (bytes/km2) | TODO | after M1 |
| M2 | Physically coherent transportation (bridges/tunnels/grading/portals/clearance/lanes) | TODO | evaluate 3dfier, OpenDRIVE/Lanelet2 first |
| M3 | Showcase appearance | TODO | |
| M4 | Second region + delivery metrics | TODO | |
| M5 | Public technical preview | TODO | publication needs separate approval |
| LIC | Licence register for chosen dependencies and datasets (GPL/AGPL/ODbL/CC BY-SA) | TODO | counsel posture still open |
| OPEN | Four contract owners (decision function, identity registry, observation store, interface owner) | TODO | M0 implements provisional owners; revisit |
