# DATA-1 checkpoint 1 (2026-12-15)
- Done: item metadata re-read (licenseInfo empty for all 4 layers, accessInformation "City of Baltimore" on EoP and Water; no
  conflict with research/places/LICENCES_BALTIMORE.md 1.3). Counts: buildings 108,047; edge of pavement 103,178; street
  centerline (Native, baltegis server) 48,522; water 469.
- Downloads (own dirs under /home/tecnagamer/open3dearth-data/downloads/city-stage1/<src>/, MANIFEST.json each, log
  fetch_log.txt): water DONE 7.4 MB; buildings DONE 161.4 MB; edge_of_pavement and street_centerline running (background,
  fetcher research/places/data1/fetch_stage1.py, nice 19, >= 0.6 s between requests).
- OSM: Overpass count probe got HTTP 502 "server at capacity" (public endpoint says it is meant for human-operated use);
  retry with backoff 60/120/240/480 s in background. bbox frame+500 m: w s e n -76.72423 39.18302 -76.51674 39.3841.
- Finding: city footprints are block-merged (104 features in the Fells PLACE-1 bbox vs ~1,177 OSM buildings in the Fells
  region) so rho must be computed from OSM buildings (the generator's building source, the 3,150 reference) or calibrated.
- Next: run research/places/data1/analyze_stage1.py <root> <out> [osm] with envs/py python -I; plan with density file;
  write research/places/data1/REPORT.md and handoffs/DATA-1-final.md.
