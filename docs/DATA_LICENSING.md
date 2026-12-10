# Geographic data licensing (separate from the software licence)

The software licence (see `LICENSE`) covers original source code and documentation only. It grants nothing in any geographic data. Each source keeps its own licence and attribution duty. Machine-readable record: `compiler/terms/registry.json`; decisions: `DECISIONS.md` (L, Q, R). Status as of 2026-12-04; this is a project record, not legal advice.

| Source | Use here | Licence (as recorded) | Status |
|---|---|---|---|
| AHN4 (NL elevation/lidar) | Rotterdam terrain | CC0 | verified |
| AHN5 | not yet used | CC BY 4.0 | corrected in decision Q; attribution duty to be applied |
| BGT, NWB (NL) | roads, bridges | CC0 | verified |
| 3D BAG / BAG | buildings | CC BY 4.0 / Public Domain Mark | verified |
| PDOK aerial 8/25 cm | colour sampling | CC BY 4.0 | verified |
| Kartverket Høydedata (NO) | Bergen terrain | CC BY 4.0 per one source; **conflict** with another reading | unresolved, re-check before any publication |
| NVDB (NO roads, bridges, tunnels) | Bergen | NLOD 2.0 | recorded, anonymous access |
| Kartverket N50 | Bergen context | CC BY 4.0 | recorded |
| OpenStreetMap | some features (933 Rotterdam and 1,045 Bergen delivered feature records carry OSM terms; 360 of the Bergen ones are instance-class) | ODbL 1.0 | **open question**: how ODbL applies to compiled 3D packages; blocks publishing compiled products |
| FKB-Bygning, Norge i bilder, RWS GAR kunstwerkdeel | not used | restricted / not open / unverified | excluded |

## Registered, not yet used (SRC-1, 2026-12-09)
Terms records with status REGISTERED (licence page re-read 2026-12-09, quoted sentence, class, permissions and UNPROVEN items in `compiler/terms/registry.json`; wording in `attribution.json`). No adapter uses them yet and nothing was downloaded. Basis: research/places/maps1/FINAL.md and codex-r2.md.
Class A: USDA NAIP (North Dakota 2024 edition only), Natural Earth, Poly Haven (CC0), ambientCG (CC0), NASADEM V001, Landsat, NRW Open Data geobasis (dl-de/zero 2.0).
Class B: ESA WorldCover 2020/2021 (CC BY 4.0), Microsoft Global ML Building Footprints direct release (CDLA Permissive 2.0, ship the agreement text), GEBCO Grid, WRI/Meta CHMv2 (CC BY 4.0, Vantor imagery notice), Helsinki 3D mesh (CC BY 4.0), Foursquare OS Places (Apache 2.0), Copernicus DEM GLO-30 and GLO-90 (Article 6 notices and the liability sentence must bind anyone we let redistribute), Google Open Buildings (CC BY 4.0 option), Mapillary (facts only, owner decision 2026-12-09 under Terms s.12; image adaptations not allowed).
Owner decisions 2026-12-09: Mapillary usable under its Terms s.12 on its conditions; ODbL data (OSM, Overture) approved for the main world, packaging design pending (OSM row above: still blocks publishing until that design exists).

## Acquisition sidecars (ATTR-3, 2026-12-09)
Every raw or derived data file that a release reads, directly or as an upstream input of a derived document, has a sidecar `<file>.provenance.json` next to it in the private data directory (never in this repository). The attribution build (`compiler attribution`, `compiler/attribution.py`) reads it and fails closed with SIDECAR_MISSING, SIDECAR_INCOMPLETE or UPSTREAM_CHANGED.
- Required fields: `licence_id`, `attribution`, `sha256` (of the payload). A source URL (`source_urls_or_queries` or `url`) is required unless the file is itself derived and lists `inputs`. Optional: `source_version`, `retrieval_time_utc`, `licence_name`, `licence_url`, `note`.
- `licence_id` is the licence id of the terms record in `compiler/terms/registry.json` that covers the use, or a label that record lists in `sidecar_licence_ids`. Free-text licence wording is never parsed; it counts only through a reviewed, payload-pinned mapping in `compiler/terms/attribution.json`.
- A folder-level `manifest.json` is not a sidecar. The two raw USGS 3DEP files of Fells Point (the 1 m DEM tile and the lidar tile of project MD_4County_D24) had only such a manifest (PLACE-1). ATTR-3 wrote per-file sidecars for them, citing terms record `us.usgs.3dep@3`, whose covered products name both files by sha256. Url, size and retrieval time were copied from the manifest, and the payload sha256 was checked again. The payloads were not changed. The lidar tile's terms come from its own metadata (PUBLISHED). The DEM tile's terms are DEDUCED from the same project. The USGS copyrights page was re-read on 2026-12-09: "USGS-authored or produced data and information are considered to be in the U.S. Public Domain". The registry caveat (USGS_PD_UNVERIFIED) stays open until a reviewed record version replaces it.
- The release binds the exact bytes of the sidecar of each declared input (SIDECAR_CHANGED). For upstream inputs it binds only the payload sha256 (UPSTREAM_CHANGED); since ATTR-4 the attribution manifest also records the sha256 of every upstream sidecar it read, so an edited upstream sidecar changes the manifest digest. ATTR-3 created its sidecars with exclusive create. If a licence reading changes, write a new terms record version, recompile, and rebuild the attribution.

## Facade facts of a level (ATTR-4, 2026-12-09)
A BeamNG level can apply observed facade facts that are not part of the release (build report `facades.buildings[].observed`). `compiler attribution --build-report` credits them: every fact source key (the `<key>` of a fact id `<key>:...`) maps through `fact_sources` in `compiler/terms/attribution.json` to one terms record, pinned to the reviewed source record. An unknown key, an edited source record or credits that do not match the applied facts fail closed. PRIVATE facts, and facts under a record that does not grant redistribution, are listed as NOT DISTRIBUTABLE; `--distributable` refuses them. The distribution status stays BLOCKED in every case.
- City of Baltimore, Real Property Information (Open Baltimore; ArcGIS item 64110b108565433d8da40dd0e422064e): CC BY 3.0 Unported, read on the item on 2026-12-09, consistent with City Code art. 1 section 9-8(b). Terms record `us.md.baltimore-city.real-property@1` (REGISTERED, class B, credit "City of Baltimore"). The held copies came from the MapServer endpoint of the same service; that both endpoints serve the same data is DEDUCED.
- Mapillary facts (com.mapillary@1) and the older Maryland parcel-point facts (us.md.imap-cama@1) are PRIVATE in the Fells Point level 12, so that level is not distributable.

## What this repository publishes
Source code, documentation, synthetic fixtures, tests, and a few small derived artifacts: renders in `docs/screens/` and two small test fixtures (`compiler/tests/fixtures_brg1/real_*.json`, a handful of facts from NVDB and OSM/AHN-derived measurements). Renders and facts derived from the sources above carry those sources' attribution: AHN (CC0), BGT/NWB (CC0), 3D BAG, PDOK (CC BY 4.0, (c) respective publishers), Kartverket/Statens vegvesen (NLOD/CC BY 4.0), (c) OpenStreetMap contributors (ODbL).
No compiled regions, raw datasets, point clouds or tiles are published. Official world releases do not exist.
