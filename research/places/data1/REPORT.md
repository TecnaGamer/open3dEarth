# DATA-1: Baltimore stage-1 downloads (2026-12-15)

Owner approved stage 1 on 2026-12-15 (requirements/USER_DIRECTIVE_2026-12-14_baltimore_demo.md). Raw data lives under
`<data>/downloads/city-stage1/<source>/` with a MANIFEST.json each (never committed). Scripts: `fetch_stage1.py`,
`analyze_stage1.py`, `density_proxy.py` in this directory. Derived files: `<data>/derived/data1_2026-12-15/`.
Labels: LOCAL-MEASURED unless marked.

## Downloaded (Open Baltimore, paged REST by object id, 2,000 per page, >= 0.6 s between requests, no authentication)
| Source | Features | Size |
|---|---|---|
| building footprints | 108,047 | 162.0 MB |
| edge of pavement | 103,178 | 372.9 MB |
| street centerline (Native) | 48,522 | 150.7 MB |
| water | 469 | 7.4 MB |

Total 692 MB. sha256 re-check: 0 mismatches. Feature counts equal the service id lists; every page wkid 4326; ids unique.
The catalogue item licenseInfo is empty, so no conflict with LICENCES_BALTIMORE.md (City Code 9-8(b), credit "City of Baltimore").
Invalid geometries: 3 buildings, 35 edge-of-pavement, 1 water feature without geometry; 1,221 footprints fall outside the frame.

## OSM: NOT obtained
Count probe worked (119,215 tagged nodes, 3.12 M nodes, 457,161 ways, 3,885 relations). The data request (tagged nodes, ways,
relations, out body geom) failed 5 times over 32 minutes: 502 "at capacity" x3, 504 timeout x2. Stopped. Geofabrik Maryland
PBF is 218 MB (HEAD only) but envs/py has no PBF reader. Expected full-city size 0.35-0.7 GB (ESTIMATE; above the approved
0.1-0.3 GB, under the 3 GB cap). Options put to the owner.

## Density
City footprints are merged by block (Fells region: 156 footprints vs 1,144 OSM buildings, raw rho 0.13). Proxy used for
planning (ESTIMATE): footprint area x 1,144 / 153,822 m2: 2 superblocks at rho >= 0.6, 13 at 0.25-0.6, 32 below 0.25.
Acceptance once OSM arrives: re-run analyze_stage1.py with the OSM path; accept the proxy if OSM rho on the dense
superblocks is within +-30%, otherwise use the OSM density directly.

## Plan with the proxy (ESTIMATE)
527 chunks (72 x 512 m, 208 x 768 m, 247 x 1024 m), 36.8 core-h, 10.8 wall-h at 4 workers, 18.1 GB stores, 3.9 GB site,
25.4 GB disk peak, max chunk RSS 4.53 GB. No-density upper bound: 1,400 chunks, 164.6 core-h, 86.6 GB. Raw footprints:
396 chunks, 14.6 core-h (too low). Count x 7.33: 875 chunks, 126.5 core-h, 11.5 GB RSS.

## Attributes
Footprints have no height, storeys or construction year (SRCDATE = survey date 1997/2000/2008; layer not fully updated since
2010). Centerline street_width filled on 10 rows, lane_count on 5 (so these cannot drive road widths).

## Residuals
Plan averages density over each superblock, hiding local peaks: local rho reaches 1.41 and 57 cores would exceed the
4,500 MB per-job limit (up to 7.5 GB, ESTIMATE); the plan's own maximum (4.53 GB) is slightly over.
