# PLACE-2 checkpoint 1 (about 25 tool calls)

## Done
- Read AGENTS.md, docs/places/FELLS_POINT.md, docs/DATA_AVAILABILITY.md, compiler/real/pipeline_real.py, geodesy.py,
  scene_no.py (roads, buildings, water, terrain tiles, compose), sources.py (open_input, sidecars, kinds),
  terms.py + terms/registry.json, assets/instances.py (apply, enabled), assets/canopy.py (build), pointcloud.py
  (PDAL extract + read_las_mm), adapters/beamng/release.py (read only: needs visual.glb, collision.o3col v2,
  materials.json, instances.arrow, assets.glb; markings.json optional).
- Downloaded (public, no account; to be reported): https://cdn.proj.org/us_noaa_g2018u0.tif, 16,742,155 B, sha256
  fa9a407a...abce2 (trust on first use), into <data>/cache/proj-data/us_noaa_g2018u0/ with provenance.json; and
  https://cdn.proj.org/us_noaa_README.txt (licence evidence: "License: Public Domain"; TIFF copyright tag
  "Derived from work by NOAA. Public Domain").

## Evidence (LOCAL-MEASURED)
- PROJ 9.8.1 best operation EPSG:6347+5703 -> EPSG:6319 = "Inverse of UTM zone 18N + Inverse of NAD83(2011) to
  NAVD88 height (3)", accuracy 0.015 m, grid us_noaa_g2018u0.tif. Without the grid PROJ falls back to a ballpark.
- PROJ EPSG:4326 -> 6347 = "Inverse of NAD83(2011) to WGS 84 (1)", accuracy 2.0 m.
- DEM tile: EPSG:26918, 1 m, origin (359994, 4350006), 10012 x 10012, nodata -999999, float32.
- LAZ: EPSG:6347 + NAVD88 (EPSG:5703), 10,125,959 points, extent 362000-363000 / 4349000-4350000, scale 0.01.
- laspy 2.7.0 without lazrs: LAZ must go through the PDAL binary (pointcloud.run_pdal), as canopy.py does.
- WGS box -> UTM 18N: x 362317-362835, y 4349088-4349596. Chosen region box 362330-362830 / 4349100-4349600.

## Decisions so far
- Rotterdam byte identity: code_digest() hashes every compiler/real/*.py, so ANY generalisation changes the manifest's
  code digest. Proof target (repo practice, INT-1/DEMO): every non-manifest product file byte-identical to a HEAD
  build, manifest diff limited to code/registry digests and action keys.
- Builder: subclass of NorwaySceneBuilder with no NVDB (empty structures), roads from OSM, building heights from a
  lidar surface raster, water level measured from lidar water class.

## Remaining
Design note; geodesy profile; generic profile in pipeline_real; scene_osm builder; offline derivations (DEM crop,
lidar surface raster, canopy doc); terms records; tests; Fells compile; Rotterdam identity proof; final handoff.
