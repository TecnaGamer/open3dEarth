# DATA-1 checkpoint 2 (2026-12-15)
- Open Baltimore DONE, all re-hashed against MANIFEST.json (0 mismatches): buildings 108,047 feat / 162.0 MB; edge of
  pavement 103,178 / 372.9 MB; street centerline 48,522 / 150.7 MB; water 469 / 7.4 MB (total 692 MB, Esri JSON WGS84).
- Validation (derived/data1_2026-12-15/validation.json): counts = expected, OIDs unique, all pages wkid 4326; invalid
  geometries buildings 3, EoP 35; water 1 null geometry. Bboxes cover the city (centerline bbox = city extent); frame box is
  the city rounded outward so "covers frame" is False by design. Buildings/EoP extend NE to -76.48/39.447 (1,221
  footprints outside the frame).
- Footprints carry NO height/storey/construction-year fields (SRCDATE = survey date 1997/2000/2008). Block-merged: 156
  footprints in the Fells region vs 1,177 generator (OSM) buildings -> raw rho 0.13 at Fells; unusable as rho unscaled.
- plan: default (no density) 1,400 chunks of 512 m, 164.6 core-h, disk peak 86.6 GB; raw-footprint density 396 chunks,
  14.6 core-h (underestimate). Files plan_none.json, plan_city_footprints.json in the derived dir.
- OSM: count probe OK at 2nd retry (tagged nodes 119,215; nodes 3,120,386; ways 457,161; relations 3,885). Data request
  (tagged nodes + ways + relations, out body geom) running in background into downloads/city-stage1/osm/.
- Next: MANIFEST for osm, analyze with osm, plan with density_osm.json, REPORT.md, final handoff.
