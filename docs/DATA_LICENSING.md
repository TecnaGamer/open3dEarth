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

## What this repository publishes
Source code, documentation, synthetic fixtures, tests, and a few small derived artifacts: renders in `docs/screens/` and two small test fixtures (`compiler/tests/fixtures_brg1/real_*.json`, a handful of facts from NVDB and OSM/AHN-derived measurements). Renders and facts derived from the sources above carry those sources' attribution: AHN (CC0), BGT/NWB (CC0), 3D BAG, PDOK (CC BY 4.0, (c) respective publishers), Kartverket/Statens vegvesen (NLOD/CC BY 4.0), (c) OpenStreetMap contributors (ODbL).
No compiled regions, raw datasets, point clouds or tiles are published. Official world releases do not exist.
