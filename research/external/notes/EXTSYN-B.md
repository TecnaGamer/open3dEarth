# EXTSYN-B: reading of EXT-05 (storage), EXT-06 (data discovery), EXT-07 (gap analysis)
Inputs, not authority. Labels per AGENTS.md. EXT-05/06/07 cite via opaque "citeturn" tokens, so none of their citations can be traced to URLs except where a URL is printed in a table.

## 1. Reusable technologies/datasets not previously found internally
Internal baseline: R-014/R-021/R-019 already cover 3D Tiles, glTF, meshopt, KTX2, PMTiles, COG, COPC, OpenVDB, GeoParquet, GERS, roofer/3DBAG, val3dity, PDAL, GDAL, PROJ, CGAL, 3dfier, swiss/AHN/3DEP DEMs. R-014 has NO entry for Norway (grep: zero hits for Norway/NLOD/NVDB/Bergen in research/reports).

| Item | Claim source | Licence (as claimed) | Maturity | New? |
|---|---|---|---|---|
| Norway NVDB (roads, bridges, tunnels, signs, markings, height limits; REST JSON) | EXT-06 S11-S14, EXT-07 S13 | NLOD 2.0 (PUBLISHED, VERIFIED by me on data.norge.no) | national, continuous | New |
| Finland Digiroad (explicit vertical levels, tunnel/underground values) | EXT-06 S15 | "reported" CC BY 4.0; legacy closed 09/2026, successor 2027 | transitioning | New |
| Denmark DHM (classes terrain/building/vegetation/bridge) | EXT-06 S26 | CC BY 4.0 | mature | New |
| France LiDAR HD, Spain PNOA, Finland NLS, Canada CanElevation, LINZ, ELVIS, USIEI | EXT-06 | Etalab 2.0 / CC BY 4.0 / OGL-Canada | mature | Mostly new as named leads (R-014 "other_national_open_dem" lists ~70 DEMs) |
| FHWA NBI/NTI (bridge/tunnel inventories) | EXT-06 S27/S28 | public; redistribution grant UNVERIFIED (EXT-06 admits) | annual | New |
| Panoramax (federated open street imagery) | EXT-06 S32 | per-instance (CC0, CC BY-SA...) | maturing | New; R-014b only covers Mapillary/KartaView |
| NL NWB roads (CC0), 3D Basisvoorziening (CC BY 4.0) | EXT-06 S06/S07 | as stated | mature | New (3DBAG known; this is the Kadaster product) |
| Manifold (robust Boolean, Apache-2.0), libigl (MPL-2.0 core) | EXT-07 | as stated | active | New |
| DuckDB spatial (MIT) | EXT-07 | MIT | mature | New |
| ASAM Quality Checker (OpenDRIVE) | EXT-07 | "project-specific" | active | New |
| EXT_mesh_gpu_instancing, DSF/MSFS precedent, TOST-1.0 OpenUSD licence, G-PCC patent caveat, NanoVDB static topology | EXT-05 | various | - | Partly new (caveats) |
| Bazel/Nix as design precedents (not dependencies) | EXT-07 | Apache/LGPL | - | Precedent only |

## 2. Contradictions and tensions
| Topic | Report claim | Our position | Assessment |
|---|---|---|---|
| "Begin coding now", "no remaining research question justifies delaying" (EXT-07 exec summ.; "Begin coding now" bullet) | implementation ready | PROJECT_STATE: "Production implementation NOT authorized"; Accepted decisions: none; priority 1 = exploratory prototypes (E0) | Conflict. Compatible only if "coding" = E0 disposable prototypes. EXT-07 is DEDUCED, not evidence. Do not act on it as authorization. |
| GeoParquet as staging format (EXT-07 S7) | "strong candidate" | DECISIONS: format undecided; R-019: GeoParquet "incubating", spec v2.0/draft ambiguity | Candidate only; EXT-07 itself says do not make it authority. Consistent if kept as an E0 option. |
| Python-first orchestration (EXT-07) | "low-risk starting point" | Language undecided (DECISIONS) | HYPOTHESIS, unmeasured (EXT-07 admits no benchmark). Reasonable for E0 only. |
| Rotterdam + Bergen "first pair" | "Excellent", 5-15 km2 | No city chosen; our first slice is 0.25-1 km2 | Unverified (see sec 3). 5-15 km2 exceeds our E0 budget; scale down. |
| "Hard decisions: identity, CRS, ownership, provenance" (EXT-07) | lock now as principles | R-023: all foundational (F) decisions need 2 independent proposals + review + user approval | Agrees on content with R-015/R-016b/R-023; disagrees on process. Not a licence to decide. |
| AHN licence | EXT-06 S05: "recent generations CC BY 4.0; older freer" | R-014 Q4: "CC0 or CC BY 4.0?" unresolved | My fetch of pdok.nl AHN page: names NO licence, says "open data, free, without restrictions" (PUBLISHED). Still unresolved; EXT-06 claim not confirmed. ahn.nl/open-data returned 404. |
| 3DBAG/Basisvoorziening underground | EXT-06: "treat as national 3D base" | R-021: 3DBAG drops underground and overlapping buildings | EXT-06/07 omit this limit. |
| Storage | EXT-05: "no published bytes/km2" | R-017/R-024: PB-scale ESTIMATE, unmeasured | Agree. EXT-05 adds hierarchy: dedupe/instance before codec (DEDUCED). |
| EXT-07 "EXT-001 inaccessible" | - | EXT-01.md present; Codex EXT-001 return exists | Resolved by EXTSYN-A; EXT-07 conclusions that cite "earlier reports" (fileciteturn tokens) are unsourced. |
| Quoted EXT-06 vs Codex EXT-006 | EXT-06: Norway/France/Denmark/NL "golden regions" | Codex: Swiss corridor first trial, Sweden NVDB (Trafikverket, CC0), Singapore arrows | Different leads, little overlap; Norway's NVDB is NOT in Codex. Not independent corroboration of NVDB. |

## 3. Licensing and Bergen/Rotterdam coverage
Verification key: V = I fetched primary page this task; U = report claim only.
| Source | Claimed by | Claim | Status |
|---|---|---|---|
| 3D Basisvoorziening (PDOK) | EXT-06 S06, EXT-07 | CC BY 4.0; AHN-derived terrain 2026; LoD2.2 buildings; national | Licence V (api.pdok.nl: CC BY 4.0). Page states no extent and no LoD (so "LoD2.2", "2026 AHN terrain", "covers Rotterdam" = U). 8 collections; sources BGT, BAG, AHN, aerial heights (V). |
| AHN | EXT-06 | CC BY 4.0 recent | Licence U/unresolved (V: page names none). Coverage NL-wide, ~10 pts/m2 average, WMS/WCS/ATOM (V). |
| BAG / BGT | EXT-06/07 (as inputs) | open | U. Not fetched. EXT reports give no BAG licence statement; R-014 says BAG appears in Overture. |
| NWB roads | EXT-06 | CC0 1.0 | U. |
| NVDB | EXT-06, EXT-07 | NLOD 2.0, national, API | V (data.norge.no, Statens vegvesen). Schema detail (tunnel/bridge assets) U beyond the dataset text. Note NLOD 2.0 requires attribution and is compatible with CC BY (DEDUCED, from general knowledge, not fetched). |
| Høydedata / Norwegian NDH | EXT-06 ("acquisition min 2 pts/m2", "1 m DTM", "verify layer-level NLOD/CC"), EXT-07 ("published free through Høydedata") | national, free | U. kartverket.no URL 404; hoydedata.no returned an empty shell. Licence and ANY Bergen coverage = UNVERIFIED. Neither report states a Bergen-specific LiDAR vintage or point density; EXT-07 asserts Bergen "Excellent" with no Bergen-specific source. |
| Bergen tunnels/road data | EXT-07 | NVDB covers tunnels | Deduced from NVDB national scope; Bergen not individually checked. |
| Rotterdam specific | EXT-07 | "A16-Nieuwe Maas" bridge/water | No Rotterdam-specific source; coverage inferred from national scope. |
Restrictions to carry: attribution on all (CC BY/NLOD); OSM-derived roads remain ODbL (R-014b / U-01); GPL tools (val3dity, roofer, 3dfier per R-021) run as separate processes does NOT settle obligations (PROJECT_STATE); CGAL per-package GPL/LGPL; OpenUSD TOST 1.0; G-PCC patent caveat; Mapillary terms unread (R-014b); FHWA redistribution unverified; OS Routing/GB not open; Panoramax per-image licence.

## 4. Changes to M0-M4 work
1. First slice data plan (0.25-1 km2 each; download sizes NOT PUBLISHED in any report, all ESTIMATE; no download authorised). Rotterdam: PDOK 3D Basisvoorziening OGC API (api.pdok.nl/kadaster/3d-basisvoorziening/ogc/v1) bbox query, AHN via PDOK WCS/ATOM, NWB via api.pdok.nl/rws/nationaal-wegenbestand-wegen/ogc/v1. ESTIMATE: AHN at ~10 pts/m2 => 0.25-1 km2 is 2.5-10 M points, tens to low-hundreds MB LAZ; vector tile tens of MB. Bergen: NVDB REST (data.norge.no entry above) bbox query; Høydedata portal for DTM/DSM or LAZ tiles (URL and licence to verify; EXT-06 also warns coverage per project). ESTIMATE: 1 km2 at 2 pts/m2 = 2 M points, tens of MB. Both fit the 2 GB experiment budget; OSM only for gaps, kept in a separable layer.
2. Add provenance fields now: source id, licence id, acquisition date, per-instance licence (Panoramax lesson). Consistent with R-014b.
3. Treat national inventories (NVDB, NBI) as observations, not geometry (EXT-06 "LiDAR does not solve topology"; DEDUCED).
4. Add independence rule: AHN -> 3D Basisvoorziening -> 3DBAG are one lineage (matches R-002).
5. Storage experiments (EXT-05) fold into R-024 workload: instancing/dedup before codec; physical vs visual LOD separate (matches R-003/R-026).
6. Do not adopt Digiroad (legacy closed 2026); archive only.
7. Geometry-kernel candidates to add to the E0 shortlist: Manifold, GEOS, CGAL (per-package licence).

## 5. Remaining risks
- Rotterdam/Bergen "excellent" ratings are DEDUCED from national scope; no tile-level check.
- AHN generation/licence ambiguity; NDH licence and Bergen vintage unknown.
- 3D Basisvoorziening excludes/underrepresents underground and overlapping structures (R-021 on 3DBAG); Rotterdam has tunnels (Maastunnel, Beneluxtunnel; general knowledge, ESTIMATE of relevance).
- Norwegian terrain is steep, urban LiDAR under trees/fjord edges; bathymetry for fjords not addressed (Kartverket sjokart not mentioned by any report).
- Compiled-package ODbL issue unchanged.
- Both external reports are single-model Deep Research; not independent of each other (same tool/source pool).

## 6. Small experiments (CPU, <=1 day, ranked)
1. Licence/coverage check by metadata only (no data download): resolve AHN licence text at PDOK/NSGI record, Høydedata licence and Bergen LiDAR project year/density; 2-3 h. Blocks everything below.
2. Bridge-identity test: NVDB bridge/tunnel records vs OSM `bridge`/`tunnel` tags on one Bergen road section (JSON queries only, <10 MB); 4-6 h. Tests EXT-06's top claim.
3. Dutch lineage test: query PDOK 3D Basisvoorziening for a 0.25 km2 Rotterdam box; check feature count, height fields, underground omissions, licence in response; 3-4 h.
4. Kernel mini-shootout (EXT-07): 20 synthetic stacked-surface fixtures through GEOS/Manifold/CGAL if already installed (no installs authorised); 1 day. Only with tools present.
5. Instancing vs unique-mesh bytes on one generated block (EXT-05); 1 day; E0 only, report as EXPLORATORY.
6. Identity test across two data vintages (EXT-07), 1 day, after 3.

## 7. Citations not trusted or unsupported
- All "citeturn.../fileciteturn..." tokens in EXT-05/06/07: not resolvable; treat every PUBLISHED label as unaudited.
- EXT-07 "begin coding", "PLATEAU 306 locations", "Zurich swissALTI3D 0.5 m/2 m", "PNOA 5 pts/m2", "LINZ ±0.2 m": unaudited (LINZ accuracy CONFIRMED earlier by our spot-check; swiss product licence only partially).
- EXT-07 "Bergen = NVDB + NDH, excellent": no Bergen-specific source.
- EXT-07 says Dutch 3D Basisvoorziening "LoD2.2 buildings" and "2026 release": not shown on API page I fetched.
- EXT-06 AHN "recent generations CC BY 4.0": PDOK page names no licence.
- EXT-06 Digiroad CC BY 4.0: "reported", official legacy docs partial.
- EXT-05 "OpenUSD TOST 1.0", "KHR_gaussian_splatting ratified 2026", "OpenVDB 12": unchecked here.
- EXT-05 S5 glTF vendor-extension licence "TBD": self-flagged uncertainty.
Web fetches used: 6 of 6 (ahn.nl 404; kartverket 404; hoydedata.no empty; PDOK 3D V; PDOK AHN V; NVDB data.norge.no V).
