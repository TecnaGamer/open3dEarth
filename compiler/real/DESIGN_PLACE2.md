# PLACE-2: a country-neutral OSM + DTM + lidar region (first use: Fells Point, Baltimore)

Status: design note written before the code (invariant-first). Labels: PUBLISHED, LOCAL-MEASURED, DEDUCED, ESTIMATE.

## 1. Goal and non-goals
Compile a release in the existing format (features.arrow, visual.glb, collision.o3col, ownership.json,
provenance.json, and the M3-V group instances.arrow, assets.glb, materials.json that the BeamNG adapter requires) for
a place that has only global or generic sources: OSM, a lidar-derived bare-earth DEM, and a classified point cloud.
Not in scope: bridges, tunnels, piers, kerbs, markings, facade observations, sett or brick ground materials, a route.

## 2. Root invariants (unchanged, reused)
- I1 One coordinate authority: every scene vertex reaches ECEF through geodesy.Converter.to_ecef_q with a pinned
  EPSG operation and pinned grids; no ballpark fallback.
- I2 One level-0 ownership mechanism: the precedence partition of scene_no (inherited); the exact gate
  (ownership_exact.py) and validation thresholds (validate/policy.py) are not touched.
- I3 Every input is a declared file with a sha256 sidecar and exactly one terms record; derived documents are pinned
  by sha256 in the region JSON.
- I4 Every inferred value carries a rule attribute and a registered INFERS step (terms gate).
- NEW I5 Existing regions are unaffected: nl and no profiles take exactly the code paths they took before; every
  non-manifest product of a Rotterdam build is byte-identical to a HEAD build. (The manifest necessarily differs:
  code_digest() hashes every compiler/real/*.py, and the terms registry digest changes.)

## 3. Mechanisms
### 3.1 Geodesy (geodesy.py)
- New profile family `us-utmNN-navd88-geoid18`: NAD83(2011) / UTM zone NN (EPSG:6339..6348 for zones 10..19) +
  NAVD88 height -> NAD83(2011) geographic 3D (EPSG:6319) -> geocentric (EPSG:6317). Pipeline = inverse UTM (GRS80)
  + vgridshift us_noaa_g2018u0.tif (EPSG "NAD83(2011) to NAVD88 height (3)", accuracy 0.015 m per PROJ 9.8.1).
- Profile gains datum fields (geographic 3D, geocentric, datum label). Defaults are the ETRS89 values, so the nl and
  no conversion records (and their digests, which every feature's provenance step names) are byte-identical.
- The frame record names NAD83(2011) for this profile, not ETRS89.
- Profile choice for the new region profile `generic` is by (crs_epsg, vertical_epsg) lookup, not by country.
- OSM (WGS 84) -> region CRS: PROJ's "Inverse of NAD83(2011) to WGS 84 (1)" (2 m accuracy); recorded with a label
  that names the actual datum. Whether OSM in Baltimore is aligned better with NAD83 or WGS 84 is measured
  (section 5), not assumed.

### 3.2 Region profile `generic` (pipeline_real.py)
Same bbox_mm / crs_epsg layout as `no`; scene module scene_osm; geodesy by lookup. nl and no branches unchanged.

### 3.3 Scene builder `scene_osm.OsmSceneBuilder` (subclass of the Norway builder, no NVDB)
- Terrain and drivable surface: the DEM only (field and draping inherited). The DEM file must be cropped to the box
  corner. What it is (CRS, datum, survey) is decided by section 3.6 only (USGS labels NAD83(2011) DEMs EPSG:26918: a
  listed realization relabel, DEDUCED, checked against lidar ground, section 5).
- Roads: OSM highway ways. Width ladder (first rung that applies; rung recorded in width_rule and width_evidence):
  1. OSM `width` tag parsed (metres, or feet and inches) -> width_evidence OSM_TAG (community-observed, step
     PRESERVES for the value; the buffer itself INFERS);
  2. OSM `lanes` x lane width (ESTIMATE param) -> INFERRED;
  3. class default by highway type (ESTIMATE params) -> INFERRED.
  A surveyed carriageway polygon rung is supported by the design but not used here: the Baltimore Edge of Pavement
  layer states no licence (ArcGIS item licenseInfo empty, Hub `openData: false`, `license: none`), so it must not
  feed the release. Ways tagged bridge, tunnel, covered or a non-zero layer are dropped and counted (no structures).
- Material from OSM surface, only to palette entries that exist (asphalt, paved, concrete); osm_surface kept as an
  attribute. The palette is not extended (that would change every visual.glb).
- Buildings: OSM footprints. Height ladder:
  1. lidar roof: p70 of the lidar surface raster cells inside the footprint shrunk by 0.5 m that stand at least
     min_roof_rise above the DEM, accepted when they cover >= roof_cover_permille of the shrunk footprint cells
     (separation of roofs: the cloud has no building class; footprint mask + height above DEM + coverage, trees are
     bare in December 2024 so canopy rarely reaches the coverage share; p70 follows 3D BAG's LoD1.2 roof height);
  2. OSM height tag; 3. OSM building:levels x storey height; 4. default by type. Rungs 2-4 as in scene_no.
- Water: OSM coastline sea polygon + OSM water polygons; sea level = median of lidar water-class (9) returns,
  LOCAL-MEASURED by the derivation tool and recorded as a region parameter with its note.

### 3.3b Added after the first compile failed the exact gate (LOCAL-MEASURED, gate unchanged)
- Footprints: OSM rowhouses mapped a few cm apart left partition slivers whose walls coincided, facing the same way,
  with the neighbour's walls (3 DOUBLE_OWNERSHIP building x building). One rule: scene_osm.clean_footprints makes
  building footprints disjoint in key order and opens them by footprint_min_half_width_mm (60 mm: no part thinner than
  120 mm > 2T); modified footprints are INFERRED (step footprint-clean); removed slivers become terrain.
- Shore: a building on the coastline and the sea bank wall coincided (1 DOUBLE_OWNERSHIP). One rule: no bank wall along
  a building piece (scene_no._bank_shore hook, identity for Norway), and a shore building's walls reach the water
  level (step base-to-water-level).
- Road centreline LINE features of the car ways, clipped to each way's own emitted surface (route selection by OSM
  way id), as scene.py emits NWB centrelines.

### 3.4 Offline derivation (compiler/real/places/derive.py; the compiler never runs PDAL)
From the raw LAZ and DEM, written to <data>/derived/<region>/ with sha256 sidecars and pinned in the region:
- DEM crop to the box (byte-exact values, same CRS label), sidecar licence = USGS terms.
- lidar_surface.tif: 0.5 m max z of class-1 (unclassified) returns, NaN where none; EPSG of the cloud.
- vegetation.json (veg_obs): canopy.detect on (1 m max of the surface) - DEM, flat_filter on (structures rejected),
  poles off; existence INFERRED (no classes), exactly as the `no` profile.
- stats.json: point counts per class, water-class median z, DEM minus lidar-ground statistics.

### 3.5 Terms
- us.usgs.3dep@3 (@2 plus the PLACE-3 box) covers ONLY the files listed by sha256 in its `products` (DEM crop: DEDUCED terms; lidar surface:
  PUBLISHED tile terms; tree candidates: DEDUCED). A new tile or re-derivation with other bytes needs new evidence.
  Terms quoted from the tile metadata use constraints;
  licence id LicenseRef-USGS-3DEP (the "US public domain" status is general knowledge, not verified here: caveat).
- OSM: existing org.osm record (ODbL; distribution decision still open, as for Bergen).
- Not used (no stated licence or unreviewed custom terms): Baltimore city layers, Maryland iMAP layers, orthophotos.

### 3.6 Input evidence (REV4-FIX, compiler/real/crs_evidence.py; the one rule)
Horizontal CRS, vertical datum, geoid model and survey identity of every elevation input (raw files in derive.py;
dtm, lidar_surface, veg_obs at compile and verify-region) come from the file's own metadata or from a declaration in
the region JSON bound to the file's sha256. A file statement is never overruled, except the listed NAD83 ->
NAD83(2011) same-zone relabel, declared explicitly. Free-text notes authorize nothing; overlap proves nothing.
Derived files are bound to their sources (`derived_from` = sidecar inputs = `source_declarations`).
Limit: for LAS < 1.4 with GeoTIFF keys, a vertical key that laspy does not parse is not seen; the declaration decides.

## 4. Failure cases
Missing geoid grid -> GeodesyError (no fallback). DEM not cropped or wrong CRS -> AdapterError. Lidar surface
missing, wrong sha or not pinned -> AdapterError. Footprint with too few roof cells -> next rung (never a silent
default). Unparseable width tag -> next rung, counted. OSM way crossing the box edge -> clipped. Re-run -> same
bytes (no randomness; pinned inputs). Rotterdam/Bergen regions -> unchanged code path (tests + byte comparison).

## 5. Acceptance (measured, not asserted)
- Fail-first tests: the US profile is rejected before the change; a wrong grid digest fails; nl/no conversion records
  equal their pre-change values; width parser and ladder; lidar roof rung on synthetic rasters (coverage below
  threshold falls through); region with an unpinned lidar surface fails.
- Fells Point compiles through the unchanged exact gate; report counts per rung (lidar vs inferred heights, width
  rungs), DEM vs lidar ground offsets, OSM offset against lidar building edges.
- Rotterdam: every non-manifest product byte-identical to a HEAD build.
