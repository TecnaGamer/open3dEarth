# RESEARCH REPORT: Storage, compression, deduplication and hosting economics for planetary compiled world products

- Task: R-017   Workstream: WS (storage/economics; backlog item 17)   Author model: Sonnet 5.5   Date: 2026-12-03
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Scope: bytes, bandwidth, money only. Not compilation architecture (R-016). No format/architecture is chosen. Research only: nothing downloaded, nothing bought. Matrix rows E1/E6/B1 were not located outside other agents' reports (not read, per instruction); REQUIREMENTS.md R-ECO/R-OFF used instead.

## 1. Executive summary
1. No publisher states bytes/km2 for photoreal 3D (Google Photorealistic 3D Tiles: no size figures found). Real per-class numbers for textured planet-scale products do not exist in the sources reached; everything for tiers T2/T3 below is ESTIMATE and must be measured (section 8).
2. Anchors that ARE published: OSM planet PBF 89 GB; Protomaps planet vector basemap ~120 GB (z0-15); MS Flight Simulator Bing source data 2-2.5 PB (claims vary 2 to 3 PB); Mapterhorn total PMTiles 2.6 TiB (secondary mirror, unverified at primary); 3DBAG ~70 GB (2021-era tiles, secondary).
3. DEDUCED densities (land 149 M km2, general figure): OSM ~0.6 kB/km2, Protomaps ~0.8 kB/km2, Mapterhorn ~19 kB/km2 (mixed resolution), MSFS source 13-17 MB/km2 land (4-6 MB/km2 of full surface), 3DBAG ~1.7 MB/km2 (NL).
4. Storage money is small relative to engineering at coarse tiers and large at fine tiers: 30 m terrain-only ~0.1-0.5 TB (ESTIMATE); 1 m global terrain, if sources existed, ~200-800 TB; textured buildings/photoreal ~200-1100 TB (very wide). At R2/B2 list prices that is roughly $1.5k-$17k per month storage for the largest tiers per copy (ESTIMATE, section 5).
5. Egress, not storage, dominates cost on S3-style clouds (about $0.05-0.09/GB, third-party-reported, not verified at AWS). R2 (zero egress, listed) and B2 (free up to 3x stored, listed) change the economics; the cost shifts to request counts (R2 Class B $0.36/M) and to what happens if a vendor changes terms.
6. Single-file range-request archives (PMTiles, COG, COPC) avoid per-object write cost (PMTiles docs: ~US$1,500 for ~300 M individual tile PUTs, publisher's own figure) but are rewrite-whole-file on update: update cost granularity is a first-order unknown.
7. Dedup/instancing and procedural parameterisation could dominate gains but are unmeasured for this project. Candidate-only; no choice made.
8. Biggest unknowns: real compressed bytes/km2 per class, dedup ratio of repeated assets, update churn, client cache working set. All have proposed experiments with pre-set criteria.

## 2. Requirements and problem IDs
R-ECO (storage/bandwidth/compute cost measured per environment type; no spending without user permission), R-OFF (offline-first compile; retain compact procedural/instanced forms when measured to pay off); problems E1, E6 (per REQUIREMENTS.md mapping). DATA_POLICY classes (raw, canonical, products, regional packages, releases) used for the backup/retention section. Invariants addressed: every number carries a label; no spending; no dataset downloaded here.

## 3. Existing research and implementations (published figures)
| Item | Figure | Label | Source |
|---|---|---|---|
| OSM planet PBF | 89 GB (planet-latest.osm.pbf, ~6 days old at fetch); bz2 XML 168 GB; full-history file exists, size not listed | PUBLISHED | [1] |
| Protomaps planet basemap PMTiles | ~120 GB, z0-15, daily builds (no build date on page) | PUBLISHED | [2] |
| PMTiles format | single-file, HTTP range requests, internal tile dedup "70%+" for global vector basemaps (mechanism not described), read-only (update = rewrite) | PUBLISHED (publisher claim) | [3] |
| Mapterhorn | total PMTiles 2.6 TiB, raw source 2.9 TiB (v0.0.5 note via Bluesky mirror; not at primary); planet.pmtiles z0-12, regional archives up to z17 | PUBLISHED, secondary, single-source | search result; Protomaps blog [4] gives no size |
| Copernicus GLO-30 | COG tiles in S3 `copernicus-dem-30m` (eu-central-1), AWS Open Data sponsored; total size not stated in reachable pages | PUBLISHED (size missing) | [5] |
| Overture | no single planet file; July 2023 release buildings 110 GB of ~200 GB Parquet; July 2024 release reported 517 GB Parquet; ~2.35 B conflated buildings (Jan 2024 notes) | PUBLISHED secondary (blogs) | [6] |
| Microsoft GlobalMLBuildingFootprints | 1.4 B (intro) vs 999 M (FAQ) footprints, gz line-delimited GeoJSON by country/quadkey, CDLA-Permissive-2.0; total bytes not stated | PUBLISHED, internally inconsistent count | [7] |
| 3DBAG | ~70 GB tiles (2021 release, Cesium forum); 68.55 GB as one FlatCityBuf file, 10,771,547 features | PUBLISHED secondary | [8] |
| MS Flight Simulator | Bing data 2.5 PB (MS dev blog); other outlets 2 PB, one 3 PB; streamed on demand from Azure; client adapts to bandwidth | PUBLISHED (claim; claims vary) | [9] |
| Google Photorealistic 3D Tiles | streamed, no published size/TB/km2 found; coverage by region | INSUFFICIENT EVIDENCE for size | [10] |
| Planet/Maxar basemaps, Cesium ion, national LiDAR (3DEP, IGN HD, AHN) | no verified size obtained this round (catalog entries are "unverified"; ArcticDEM 2 m mosaic 17 TB, strips 236 TB per catalog page) | INSUFFICIENT EVIDENCE / catalog-only | datasets/source_catalog.yaml |
| meshoptimizer | index codec ~1 byte/triangle best case, 1-1.2 typical (vertex-cache optimised), ~2 B/index if references non-sequential; vertex data 2-4x over already-quantised packed data; meshlets 9-12 bits/tri aggregate; coloured points 35-40 bits/point; decode 3-6 GB/s; no Draco ratio given | PUBLISHED (author) | [11] |
| Draco | no general ratio published; quantisation defaults POSITION 11, NORMAL 7-8, TEX_COORD 10, COLOR 8 bits; Apache-2.0; designed to maximise ratio at cost of reordering/decode speed | PUBLISHED | [12] |
| SPZ (Niantic) | ~10x smaller than PLY (README claim); 20 B/Gaussian base before ZSTD (pos 9, alpha 1, colour 3, scale 3, rot 4) + SH 0/9/24/45/72 B for degree 0-4 | PUBLISHED (claim, quantisation detail) | [13] |
| COPC/LAZ | point-cloud in single LAZ 1.4 file with clustered octree, range-readable; examples 80 MB / 2.3 GB / 1.9 GB; no ratio vs LAS stated | PUBLISHED | [14] |
| KTX2/Basis, AVIF/WebP, NanoVDB/VDB compression | not verified this round | INSUFFICIENT EVIDENCE (needs separate survey) | - |

Source independence note: Mapterhorn, Protomaps, PMTiles figures all derive from Protomaps-community material; count once.

## 4. Candidate approaches (storage/delivery; none selected)
A. Baked per-tile objects on object storage (millions of small files). Costs: write ops, listing, per-object overhead.
B. Single-file range-request archives (PMTiles/COG/COPC style) per region or per layer. Cheap writes, CDN/range friendly; whole-file rewrite on update; one corrupt file = large blast radius.
C. Content-addressed chunk store (hash-keyed blobs, manifests per release). Cross-release and cross-region dedup; indirection and GC cost; many small requests unless packed.
D. Procedural parameterisation / instancing (store parameters + shared asset library; expand on client or at install). Potentially 10-1000x smaller for repeated structure (HYPOTHESIS, unmeasured); costs client CPU, determinism burden.
E. Distribution channels: (i) object store + CDN; (ii) self-host (rented server/colo); (iii) torrent/IPFS-style P2P with HTTP web-seed; (iv) community mirrors of whole-release archives. P2P/mirror options reduce publisher egress but add integrity, availability and takedown/licensing complexity (attribution and ODbL share-alike obligations travel with copies; non-advice, see R-014).
F. Compression building blocks (candidates): quantisation + delta/prediction, meshopt/Draco, KTX2/Basis for GPU-resident textures vs AVIF/WebP for transmission (trade: GPU-transcodable vs smaller on disk), LAZ/COPC for points, SPZ for splats, NanoVDB for volumes.

## 5. Comparative evaluation

### 5.1 Public prices (fetched 2026-12-03; vendor pages, no effective date unless noted)
| Provider | Storage | Egress | Requests | Notes |
|---|---|---|---|---|
| Cloudflare R2 Standard [15] | $0.015/GB-mo ($15/TB) | free | Class A $4.50/M; Class B $0.36/M | free tier 10 GB, 1 M A, 10 M B; page dateModified 2026-10-30; Infrequent Access $0.01/GB-mo, $0.01/GB retrieval, A $9/M, B $0.90/M, 30-day min |
| Backblaze B2 [16] | from $6.95/TB-mo | free up to 3x avg monthly stored; then $0.01/GB | Class A/B/C free (PAYG); Class D $0.004/10k after 2,500/day | no min duration/size; committed terms discount |
| Hetzner Object Storage [17] | EUR 6.49/mo base incl. 1 TB storage + 1 TB egress; extra storage EUR 0.0087/TB-hour (~EUR 6.47/TB-mo at 744 h); egress EUR 1.00/TB | as left | S3 API calls free | ex VAT; eu-central |
| AWS S3 | $0.023/GB-mo first 50 TB, $0.09/GB egress first tier, Deep Archive $0.00099/GB-mo (180-day min) | tiered | GET $0.0004/1k (AWS page, Object Lambda example) | **Standard storage/egress/Deep Archive prices are third-party reported only; AWS page fetch did not return them: UNVERIFIED.** |
| Open-data sponsorship | AWS Open Data program pays storage for some public datasets (Copernicus DEM is one) [5] | - | - | eligibility/terms not verified; no outreach authorised |
Self-hosting, IPFS pinning, torrent seedboxes: no verified list prices gathered; model with parameters only.

### 5.2 Estimated density by environment class
All rows ESTIMATE unless stated. Derivation basis shown; none measured. Units MB/km2 compressed, delivered form.
| Class | Area share of land (ESTIMATE, to be replaced by WorldCover-derived stats) | T2 buildings+roads, untextured | T3 textured/photoreal geometry+texture | Basis |
|---|---|---|---|---|
| Dense urban | 0.2% | 5-20 | 100-600 | T2: 3DBAG 1.7 MB/km2 NL-wide average (DEDUCED from [8] and area ~41,500 km2, general figure) scaled up for dense cores x3-12. T3: 20 cm/10 cm texture, 25-100 Mpx/km2 at 0.1-0.5 B/px AVIF-like or ~1 B/px BC7-like, x1.33 pyramid, plus mesh ~1-1.2 B/tri at assumed 1-5 M tri/km2 (HYPOTHESIS) |
| Suburban | 0.8% | 1-5 | 30-150 | same method, lower tri/texture density |
| Rural/agri | 20% | 0.05-0.5 | 2-10 | sparse buildings; texture at coarser GSD |
| Forest | 30% | 0.01-0.1 | 1-5 | canopy mesh/instanced vegetation excluded |
| Mountain | 12% | 0.01-0.1 | 1-5 | terrain dominates; steep faces need higher mesh density (HYPOTHESIS) |
| Desert | 18% | 0.005-0.05 | 0.5-3 | low texture entropy compresses well (HYPOTHESIS) |
| Polar/ice | 10% | 0-0.01 | 0.2-1 | |
| Other (wetland, water edges, misc) | 9.2% | 0.02-0.2 | 1-5 | |
| Coastal/ocean | excluded from land area; bathymetry tier only | | | GEBCO ~4 GB zipped (catalog) at ~15 arc-sec; ocean surface ~361 M km2 (general figure) |
Cross-check (DEDUCED): MSFS source data 13-17 MB/km2 of land (2-2.5 PB / 149 M km2), 4-6 MB/km2 of total surface; the T3 estimate in 5.3 averages 1.5-7.6 MB/km2 of land (DEDUCED from the class table), i.e. below the MSFS source figure, which is plausible for a delivered product but unverified. Not comparable one-to-one: MSFS figure is source imagery incl. multiple LODs, not a delivered product.

### 5.3 Parametric cost model (spreadsheet form)
Inputs (all ESTIMATE until measured):
- A_land = 149e6 km2; f_c = class area fraction; d_c,t = delivered MB/km2 for class c, tier t; r = replica count; p_store = $/TB-mo; E = egress TB/mo; p_egr = $/TB; Q = requests/mo (millions); p_req = $/M; u = update churn (fraction of bytes rewritten per year); k_ver = retained versions.
Formulas:
- S_t (TB) = A_land * SUM_c(f_c * d_c,t) / 1e6   [MB to TB: /1e6]
- Stored_t = S_t * (1 + u * (k_ver - 1)) * r      (versions assumed to share nothing; dedup factor delta in [0,1] reduces the added term: u*(k_ver-1)*(1-delta))
- Monthly storage $ = Stored_t * p_store
- Monthly egress $ = max(0, E - free_egress) * p_egr ; E = N_users * sessions/user/mo * MB_session / 1e6 ; B2 free_egress = 3 * Stored_t (avg), R2 = unlimited, Hetzner = 1 TB incl. then EUR 1/TB
- Monthly request $ = Q * p_req ; Q = N_users * sessions * requests/session / 1e6 (range-request archives: requests ~ tiles_fetched / coalescing_factor)
- Update compile cost = u * S_t / throughput  (compute outside scope; R-016)
Tier results (computed; all ESTIMATE):
| Tier | Derivation | Size | R2 $/mo (1 copy) | B2 $/mo (1 copy) | Range |
|---|---|---|---|---|---|
| T0 30 m terrain-only | 165 Gpx (A_land*1e6/900) * 0.5-2 B/px * 1.33 pyramid | 110-440 GB | $1.7-6.6 | $0.8-3.1 | factor 4; real number needs LERC/quantised-terrain test |
| T1 1 m terrain complete | 1.49e14 px * 1-4 B/px * 1.33 | 200-790 TB | $3.0k-11.9k | $1.4k-5.5k | **1 m source does not exist globally**; applies only where lidar/DSM exists, so T1 realistic = fraction of this. Roads from OSM add ~0.6 kB/km2 raw; meshed roads 10-100 kB/km2 (ESTIMATE) = ~1.5-15 TB |
| T2 buildings+roads untextured | class table 5.2 | 5-37 TB | $78-560 | $36-260 | factor 7; dominated by dense urban and suburban |
| T3 textured/photoreal | class table 5.2 | 218-1132 TB | $3.3k-17k | $1.5k-7.9k | factor 5; texture bytes/px and GSD dominate; HYPOTHESIS tri densities |
Totals combine T0 + T1(fraction) + T2 or T3. Multiply by r (e.g. 2-3 copies: primary + backup + canonical-vs-product separation). Compute cost for builds is excluded.
Egress example (ESTIMATE, illustrative): 10,000 monthly active users x 4 sessions x 500 MB = 20 TB/mo: R2 $0 egress (+ requests: 10,000*4*2,000 req = 80 M B-ops = $28.8); B2 $0 if Stored >= 6.7 TB else $10/TB beyond; Hetzner EUR 19 beyond 1 TB; S3 at $0.09/GB = $1,800 (unverified price). At 1M users x 500 MB x 4 = 2 PB/mo: R2 ~$0 egress but requests ~8 B ops = ~$2.9k; S3 ~$100k+ (UNVERIFIED rate, tiered lower).
Sensitivity: price tiers T0 and T2 are negligible next to engineering; T1/T3 and egress at scale are where money is. A 10x error in bytes/km2 on T3 moves storage by ~$15k/mo per copy at R2, which is inside the width of the stated range.

### 5.4 Technique evaluation (published facts only; ratios on our data UNKNOWN)
| Technique | Published facts | Unknown for this project |
|---|---|---|
| Quantisation + delta | Draco default POSITION 11 bits; SPZ 24-bit fixed pos | error tolerance vs R-ACC accuracy needs; effect at 1 m terrain |
| meshopt | ~1-1.2 B/tri indices, 2-4x vertex over packed; fast decode 3-6 GB/s | bytes/vertex for our attribute mix |
| Draco | higher ratio but reorders; no numbers given | head-to-head vs meshopt on our meshes |
| Textures | KTX2/AVIF figures not verified | bytes/px for aerial texture at each GSD |
| LAZ/COPC | octree, range reads; no ratio published | lidar classes after ground/building split |
| SPZ | ~10x vs PLY claim; 20 B/splat base | relevance/count of splats per km2 (HYPOTHESIS: only where photogrammetry fails) |
| Dedup | PMTiles tile dedup 70%+ on vector basemaps (publisher) | dedup ratio for our repeated assets (road cross-sections, building types, vegetation); content-defined chunking overhead |
| Procedural vs baked | none for this product | break-even where parameters + shared library < baked bytes, and client CPU cost |

## 6. Failure modes and limitations
- Estimates multiply uncertain GSD, texture bpp and triangle density: compound error possibly >10x. Bias risk: published anchors are vector/DEM data, not textured products; extrapolating to T3 is weak.
- Source hit-or-miss: 1 m terrain and photo coverage is not global; tier T1/T3 totals are upper bounds on available data, not on achievable coverage. Licensing may forbid redistributing derived textures (see R-014 and catalog entries such as EOX non-commercial); storage cost is moot where redistribution is unlawful.
- Price risk: list prices change; zero-egress and 3x-free-egress are commercial policies, not guarantees; R2 request charges can dominate with unbatched small objects; B2 free egress is tied to stored volume; Hetzner traffic quotas per account; S3 egress unverified here.
- Vendor lock-in and egress-to-leave cost (R2 free egress mitigates; S3 does not).
- Single-file archives: whole-file rewrite per update, partial-upload corruption, CDN range-cache behaviour untested, 5 TB-ish object limits possibly apply (UNVERIFIED, check).
- Content-addressing: small-object explosion, GC of orphaned chunks, determinism requirement (identical bytes for identical input) is prerequisite for dedup and is R-016's domain.
- Dedup claims from PMTiles apply to vector basemaps with many blank/ocean tiles; do not transfer to textured meshes.
- P2P/mirrors: availability depends on seeders; integrity must be hash-verified; licence/attribution propagation; no verified evidence on adoption cost.
- Backup/DR: canonical data is "never evicted" (DATA_POLICY): replicas multiply storage; cold archive classes have minimum durations and retrieval fees (R2 IA: 30 days, $0.01/GB; S3 Deep Archive 180 days, price unverified). Restore time and egress at restore can dominate; untested.
- Host reality: /home has 68 GB free; no local measurement beyond small samples is possible without a storage root decision.

## 7. Cross-system dependencies
R-016 (compilation, determinism, incremental build granularity; defines update unit and chunking), R-001a/b/c (representation chosen determines bytes), R-014 (licensing of redistributing derived packages, share-alike), R-021 (source catalog sizes, many "unverified"), R-018/WS rendering (client cache working set, decode throughput), R-022 (BeamNG.Earth shared raw store). Ownership conflict: size budgets set here should not drive representation choice without R-001 evidence.

## 8. Recommended experiments and acceptance criteria (set before running)
All require coordinator/user approval for any download; none run. Disk preflight per DATA_POLICY (download / extracted / temp / output / peak / free-after: current free 68 GB; policy: keep peak below 20 GB without approval).
| ID | Experiment | Acceptance criteria (pre-set) | Preflight (dl / extracted / temp / output / peak) |
|---|---|---|---|
| X1 | Verify missing sizes by listing, not downloading: `aws s3 ls --summarize` style listings / HTTP HEAD for Copernicus DEM, Overture themes, 3DBAG, MS footprints, 3DEP index (needs approval since it contacts third parties; read-only) | each size recorded with date and source; discrepancy with this report >2x flagged | 0 / 0 / 0 / <1 MB text / ~0 |
| X2 | 30 m terrain compression: 25 GLO-30 tiles (5x5 degrees) mixed relief, test lossless COG deflate/zstd, LERC at 0.5/1 m tolerance, quantised 16-bit | report B/px per class (flat/mountain/desert/forest); pass if spread across 3 relief classes measured and RMSE vs source reported; decision criterion: B/px 95% CI width <30% | ~0.35 GB (about 14 MB per 1x1 tile, ESTIMATE; confirm via X1) / ~0.7 GB / 1 GB / <0.5 GB / ~3 GB |
| X3 | Buildings untextured: one dense-urban, one suburban, one rural 10 km2 block from Overture/OSM/3DBAG; encode meshes with meshopt (and Draco for comparison) at 2 quantisation levels | B/km2 by class with min/median/max over >=10 sub-blocks; Draco vs meshopt ratio reported; pass if each class has >=10 samples | <2 GB / <4 GB / 4 GB / <0.5 GB / ~8 GB (cap 10 GB) |
| X4 | Texture bytes/px: 20 sample 1 km2 aerial chips (public-domain source e.g. NAIP, licence UNVERIFIED in catalog: confirm first) encoded as KTX2/BC7, AVIF, WebP at 3 quality settings, SSIM/PSNR logged | bytes/px/quality curve per class; criterion: pick-neutral report (no format chosen) | NAIP chips ~<1 GB / 2 GB / 2 GB / 1 GB / 6 GB |
| X5 | Dedup: take outputs of X3 and a synthetic city of N repeated assets; content-defined chunking at 3 chunk sizes | dedup ratio and index overhead (bytes per chunk, objects count); pass if overhead <5% of saved bytes or reported otherwise | from X3 / 0 / 4 GB / <1 GB / ~6 GB |
| X6 | Range-request archive cost simulation with local synthetic archive and recorded request trace (no cloud): requests/session, bytes/session, coalescing factor | fills the Q and E parameters; acceptance: >=100 traces, report p50/p95 | 0 / 0 / 2 GB / 1 GB / ~4 GB |
| X7 | Update churn: diff two consecutive releases of one small region (e.g. one Overture theme tile area) | u measured as fraction of bytes changed per release | <3 GB / <6 GB / 6 GB / <1 GB / ~12 GB |
| X8 | Price re-verification and a paid-tier dry run is NOT authorised; instead, record vendor calculators only | all prices in 5.1 re-dated and S3 verified at primary | 0 |
Each experiment records: tool versions, seed, input hashes, wall time, peak RSS; one timing-sensitive benchmark at a time, `nice`.

## 9. Recommendations supported by evidence
- Treat 30 m terrain-only as small (hundreds of GB, ESTIMATE; storage cost negligible): feasibility is not storage-bound.
- Treat textured/photoreal tiers as potentially hundreds of TB; do not commit to global texture without X4 and a licensing check. Evidence for the figure is weak (HYPOTHESIS-based).
- Keep per-tile object count and update granularity as explicit design inputs; evaluate both packed range archives and chunk stores on X6/X7 before comparison.
- Prefer measuring bytes/km2 per class (X2-X4) over extending published anchors.
- Evidence insufficient to recommend a hosting vendor; list prices favour zero/free-egress providers for read-heavy distribution but are not verified for S3 and carry policy risk.
- No spending recommended or authorised.

## 10. Unresolved questions
- Real bytes/km2 of Google 3D Tiles and MSFS delivered content (not published).
- Exact planet sizes: Copernicus DEM total, Mapterhorn primary figure, Overture current themes, MS footprints bytes, national lidar totals.
- KTX2/Basis, AVIF/WebP, VDB/NanoVDB figures (not verified here); instancing ratios in real cities.
- S3 primary prices; R2/B2 fair-use limits for multi-hundred-TB public datasets; max object sizes; CDN range-cache behaviour.
- Whether community mirrors/open-data sponsorship programs would host a derived product (no contact authorised).
- Update churn rate and client cache working set (R-018).
- Area-share table (5.2) needs replacing with derived land-cover statistics.

## 11. Primary-source references (accessed 2026-12-03 unless noted)
1. https://planet.openstreetmap.org/ : OSM planet listing (data ODbL; page terms not read).
2. https://docs.protomaps.com/basemaps/downloads : Protomaps downloads (docs; basemap data ODbL via OSM).
3. https://docs.protomaps.com/pmtiles/ : PMTiles overview (BSD-3 software; docs licence not stated).
4. https://protomaps.com/blog/mapterhorn-terrain/ : Mapterhorn blog (no size). Mapterhorn 2.6 TiB figure: web-search snippet of a Bluesky mirror, primary not opened; treat as secondary.
5. https://registry.opendata.aws/copernicus-dem/ (search result summary; page itself not opened): AWS registry listing.
6. https://docs.overturemaps.org/ and https://tech.marksblogg.com/overture-dec-2024-update.html (secondary blog sizes, via search results; pages not opened).
7. https://github.com/microsoft/GlobalMLBuildingFootprints : footprints README (CDLA-Permissive-2.0).
8. https://www.cityjson.org/flatcitybuf/datasets/ and https://community.cesium.com/t/pipeline-importing-3d-bag-data-into-cesium-ion/22240 (via search results; not opened).
9. https://developer.microsoft.com/en-us/games/blog/microsoft-flight-simulator-the-future-of-game-development/ (via search results; snippets only) ; also Game Developer article.
10. https://developers.google.com/maps/documentation/tile/3d-tiles-overview : no size data found.
11. https://meshoptimizer.org/ : meshoptimizer docs (MIT per project; licence not re-verified).
12. https://github.com/google/draco : Apache-2.0.
13. https://github.com/nianticlabs/spz : SPZ README (licence not read).
14. https://copc.io/ : COPC spec site.
15. https://developers.cloudflare.com/r2/pricing/
16. https://www.backblaze.com/cloud-storage/pricing
17. https://www.hetzner.com/storage/object-storage/
18. AWS S3 prices: https://aws.amazon.com/s3/pricing/ page did not return storage/egress tables; $0.023, $0.09, $0.00099 figures are from third-party search summaries (UNVERIFIED).
Several rows cite search-result snippets rather than opened pages; treat as secondary until X1 re-verifies. Legal readings in this report are not legal advice.
