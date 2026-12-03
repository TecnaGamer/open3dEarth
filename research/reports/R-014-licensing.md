# RESEARCH REPORT: Source and licensing catalog

- Task: R-014   Workstream: WS14   Author model: Sonnet (research agent)   Date: 2026-12-03
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION (plus UNVERIFIED = agent memory or page unreadable)
- **This is not legal advice.** Statements about licence interaction are DEDUCED readings by a research agent. Counsel review is required before any redistribution of compiled products. Nothing was downloaded; only web pages were read (access date 2026-12-03). Machine-readable catalog: `datasets/source_catalog.yaml` (35 entries).

## 1. Executive summary
- Most core geometry sources (USGS 3DEP, swisstopo, AHN, German states, IGN, Nordic DEMs, GEBCO, WorldCover, Copernicus Sentinel) permit commercial use, modification and redistribution with attribution only (PUBLISHED, mostly via primary pages; some via Mapterhorn's attribution.json, a secondary source).
- The only share-alike obligations that matter for the compiled product: ODbL (OSM, Overture Base/Buildings/Transportation/Divisions) and CC BY-SA (Mapillary, KartaView). They cannot be merged in one inseparable database (DEDUCED).
- EOX Sentinel-2 cloudless is CC BY-NC-SA 4.0 for free use (commercial needs a paid EOX licence): exclude from any open or commercial product; build own mosaics from Sentinel-2 instead.
- Open-Meteo free API is non-commercial only.
- Copernicus GLO-30: public download and redistribution with a fixed notice is stated, but commercial and ML terms defer to an ESA licence that was not read: UNCLEAR, pending.
- BLOCKING / UNCLEAR: ArcticDEM/REMA (no licence named), NLCD, NAIP, NOAA bathymetry (pages not readable), KartaView, Mapillary-derived products, TomTom and USGS subsets inside Overture ("no licence stated"), Overture Addresses (G-NAF, NAD), AHN CC0-vs-CC BY conflict, JP/PL/EE/RO/TW national terms.
- Key design implication: keep ODbL-derived data in a separable layer with per-feature source IDs; a tile/mesh package from which OSM features can be re-extracted risks being a Derivative Database, not a Produced Work.
- Mapterhorn, GLO-30, national DEMs, 3DBAG/AHN, and Overture/OSM are not independent evidence (Section 5.3).

## 2. Requirements and problem IDs
R-LIC (per source and per product, unclear rights block redistribution), R-SRC (provenance, licence, lineage; shared-origin sources not independent), D1, D2, D4, D5 (traceability), R-INT/R-OFF (distribution of compiled products). Reviewed against DATA_POLICY.md (git holds only manifests; licence records belong in small manifests: this catalog is a candidate form).

## 3. Existing research and implementations (primary sources read)
See Section 11. Key texts:
- ODbL 1.0: 4.2 notices; 4.3 Produced Work needs only a notice; 4.4 Derivative Database must be ODbL (4.4b: extracting a substantial part into a new database creates one); 4.5(a) Collective Database need not be ODbL; 4.5(b) Produced Work is not a Derivative Database; 4.5(c) internal use is not public (PUBLISHED).
- OSMF guideline: test is whether the published result is "intended for the extraction of the original data"; images/printed maps usually Produced Works, database dumps are not (PUBLISHED; community guideline, not binding law).
- Overture attribution page gives licences per theme and per source (PUBLISHED).
- Mapterhorn publishes machine-readable source licences (attribution.json) (PUBLISHED).

## 4. Candidate approaches (product-licensing strategies)
A. **Single open ODbL-compatible release:** accept SA; license compiled world as ODbL (or CC BY-SA where only BY-SA inputs) - simple, but forecloses closed use.
B. **Layered release with separable databases (Collective Database):** each layer keeps its licence; geometry from permissive sources (lidar/DEM), OSM/Overture in an ODbL layer, rendering as Produced Work. Requires per-feature provenance (aligned with R-SRC).
C. **Permissive-only release:** exclude ODbL and SA sources from distributed products; use them only internally (4.5c) or as inputs that are re-measured/replaced. Loses road/building coverage where no open government data exists.

## 5. Comparative evaluation
### 5.1 Per-source summary (details per dimension in YAML)
| Source | Licence (verified level) | Commercial | Redistribute derived | SA | Verdict |
|---|---|---|---|---|---|
| OSM | ODbL (P) | Y | SA for DB; notice for Produced Work | yes | SHARE-ALIKE |
| Overture Base/Buildings/Divisions | ODbL + per-source CC BY (P) | Y | SA | yes | SHARE-ALIKE |
| Overture Transportation | ODbL + TomTom (no licence stated) | ? | ? | yes | UNCLEAR-BLOCKING (subset) |
| Overture Places | CDLA-P 2.0/Apache/CC0 (P) | Y | Y with notices | no | OK-WITH-NOTICE |
| Overture Addresses | mixed incl. G-NAF, NAD (P) | ? | ? | partly | UNCLEAR-BLOCKING |
| GLO-30/90 | Copernicus free licence + notice (P, ESA text unread) | UNCLEAR | notice | no | OK-WITH-NOTICE, commercial UNCLEAR |
| Mapterhorn | per-source mosaic (P) | per source | notice per region | no | OK-WITH-NOTICE |
| USGS 3DEP | public domain (secondary) | Y | Y | no | OK |
| AHN | open; CC0 vs CC BY conflict | Y | notice | no | OK-WITH-NOTICE |
| 3DBAG | CC BY 4.0 (partial) | Y | notice | no | OK-WITH-NOTICE |
| swisstopo OGD | OGD, source ref mandatory (P) | Y | Y | no | OK-WITH-NOTICE |
| IGN France | Etalab 2.0 (secondary) | Y | notice | no | OK-WITH-NOTICE |
| German states | dl-de/by-2.0, dl-de/zero-2.0, CC BY (secondary) | Y | notice (+change note) | no | OK-WITH-NOTICE |
| Sentinel-2 | Copernicus free/open (summary) | Y | notice | no | OK-WITH-NOTICE |
| Landsat | public domain (unverified) | Y | Y | no | OK (unverified) |
| WorldCover | CC BY 4.0 (P) | Y | notice | no | OK-WITH-NOTICE |
| NLCD / NAIP / NOAA | unverified | ? | ? | ? | UNCLEAR-BLOCKING |
| EOX cloudless | CC BY-NC-SA 4.0 / paid (P) | N | restricted | yes | RESTRICTED |
| Mapillary | CC BY-SA 4.0 + API terms (P) | C | UNCLEAR | yes | UNCLEAR-BLOCKING |
| KartaView | CC BY-SA 4.0 (thin) | ? | ? | yes | UNCLEAR-BLOCKING |
| FHWA NBI | no licence statement; not-for-clearance warning (P) | Y exp. | Y exp. | no | OK |
| Wikidata | CC0 (P) | Y | Y | no | OK |
| GEBCO | public domain, terms page unread (P) | Y | notice | no | OK-WITH-NOTICE |
| Open-Meteo/ERA5 | CC BY 4.0 API; free tier NC; Copernicus licence (P) | N free tier | notice | no | OK-WITH-NOTICE (paid/ERA5 direct) |
| ArcticDEM/REMA | no licence named (P) | ? | ? | ? | UNCLEAR-BLOCKING |

### 5.2 Licence combinations that cannot be mixed in an inseparable product (DEDUCED)
1. ODbL data with CC BY-SA data (Mapillary/KartaView images or derived features): each demands its own licence on the adaptation; no clause makes the two compatible. Keep as separate layers (Collective Database) and never fuse features into one record set.
2. CC BY-NC-SA (EOX cloudless) with anything commercial, ODbL, or permissively licensed redistributed bundle.
3. ODbL data with any release that must be closed, proprietary, or licensed differently: if the compiled package is a Derivative Database and is publicly used, ODbL applies to it (4.4). Produced Works (rendered images, possibly pre-rendered tiles) escape SA, but a mesh/vector tile set that allows re-extraction of roads/buildings likely does not (OSMF test; UNCLEAR for compiled 3D packages).
4. Overture releases mix ODbL (Buildings) with CC BY, Apache and CDLA inputs: ODbL can host them, but their notices must travel with features.
5. Open-Meteo free tier with commercial distribution.
6. dl-de/by-2.0 and Etalab need change notices/source links; they are compatible with ODbL/CC BY as notice-only (DEDUCED), but not tested.
Open point: whether ML/computer-vision extraction from CC BY-SA imagery is an "adaptation" is UNCLEAR and blocks use of Mapillary for redistributed products until legal review.

### 5.3 Shared upstream origins (not independent evidence)
- TanDEM-X/WorldDEM: GLO-30 = Mapterhorn global layer.
- OSM: OSM = Overture Base/Buildings/Divisions/Transportation (partly); Mapillary-derived signs/edits flow into OSM (UNVERIFIED).
- Sentinel-2: Sentinel-2, WorldCover, EOX cloudless.
- Landsat: Landsat, NLCD.
- AHN lidar + BAG: AHN, 3DBAG, Mapterhorn NL; BAG also in Overture Addresses NL.
- National agencies: swisstopo/IGN/DK/DE/USGS appear both directly and inside Mapterhorn; Overture Buildings lists USGS 3DEP.
- ERA5/ECMWF: Open-Meteo historical weather (DEDUCED; Open-Meteo page silent on ERA5).
- Compilations (GEBCO, ETOPO) include national and other sources.
Rule per AGENTS.md hard rule 4: count each group once.

## 6. Failure modes and limitations
- Pages summarised by a fetch model, not read verbatim; ESA, EOX binding text, Sentinel PDF and swisstopo product pages not read in full.
- Several primary pages returned 404, timeout, 403 or JS shells (USGS policy, Landsat, NAIP, NLCD site text, IGN, 3DBAG docs, KartaView, copernicus.eu, Mapillary help). Their rows are UNVERIFIED.
- Secondary evidence (Mapterhorn's attribution.json) covers ~70 national licences; it may lag or mis-state source licences (AHN example).
- Licences change; entries must be re-verified at ingestion time, with licence text hashed into the manifest.
- Some portals require registration (CDS, Dataforsyningen, EarthExplorer, Mapillary API): project forbids registration; ingestion requires user permission.

## 7. Cross-system dependencies
WS02/R-SRC (per-feature licence and source ID in lineage), WS14 manifests, WS16/17 (packaging: separable ODbL layer), WS19 (export formats must carry attributions), DATA_POLICY (manifest holds licence records and source IDs), disk budget (WorldCover 117 GB, ArcticDEM mosaic 17 TB, GEBCO ~4 GB: sizes PUBLISHED).

## 8. Recommended experiments and acceptance criteria
(Set before running; documentation-only.)
1. Counsel review (user decision): Produced Work vs Derivative Database for a compiled 3D tile package. Accept if written position covers mesh, vector, and raster tiles.
2. Read-and-record primary text for each UNVERIFIED row; acceptance: licence text hashed and stored with retrieval date.
3. Prototype a per-feature `source_id` + `licence_id` attribute and a layer-separation test: an ODbL layer can be dropped from the product without altering other layers (supports Collective Database claim).
4. Ask Overture (outward contact, needs permission) how to filter TomTom/ unlicensed subsets per feature.

## 9. Recommendations supported by evidence
- Treat UNCLEAR-BLOCKING rows as non-redistributable until resolved (R-LIC).
- Prefer government lidar/DEM (Y/OK rows) for geometry; use ODbL data only in a separable layer; do not use EOX cloudless; avoid Mapillary-derived content in redistributed products pending legal review.
- Use Mapterhorn only as a convenience cache of the underlying sources and carry the per-region attribution; do not count it as an independent measurement.
- Insufficient evidence yet for: NLCD, NAIP, NOAA, ArcticDEM, KartaView, GLO-30 commercial/ML.

## 10. Unresolved questions
1. Compiled-package classification under ODbL (blocking for any release with ODbL inputs).
2. Is ML extraction from CC BY-SA imagery an adaptation?
3. Does the ESA/Copernicus DEM licence allow commercial and ML use? (page defers to unread text)
4. AHN licence: CC0 or CC BY 4.0?
5. Overture TomTom/USGS "no licence stated" subsets.
6. ArcticDEM/REMA licence; NLCD/NAIP/NOAA/Landsat statements.
7. GDPR/personal-data exposure of high-res orthophotos, street imagery, OSM usernames, addresses (not analysed).
8. Whether WMF/OSM/Overture access terms restrict automated bulk crawling beyond published dumps.
9. Whether `dl-de/by-2.0` and Estonian/Japanese/Polish/Romanian/Taiwan national licences are compatible with intended licensing of outputs.

## 11. Primary-source references (all accessed 2026-12-03)
- ODbL 1.0 https://opendatacommons.org/licenses/odbl/1-0/ (ODbL)
- OSMF Produced Work guideline https://osmfoundation.org/wiki/Licence/Community_Guidelines/Produced_Work_-_Guideline
- OSM copyright https://www.openstreetmap.org/copyright ; API policy https://operations.osmfoundation.org/policies/api/
- Overture attribution https://docs.overturemaps.org/attribution/ (page last updated 2026-05-15)
- Copernicus DEM (CDSE) https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM
- Mapterhorn https://mapterhorn.com/ ; https://mapterhorn.com/data-access/ ; https://download.mapterhorn.com/attribution.json (secondary for national licences)
- ESA WorldCover https://esa-worldcover.org/en/data-access (CC BY 4.0)
- EOX cloudless https://cloudless.eox.at/documentation/license (binding text https://cloudless.eox.at/license-legal/ not read)
- Mapillary Terms https://www.mapillary.com/terms
- swisstopo terms https://www.swisstopo.admin.ch/en/terms-of-use-free-geodata-and-geoservices
- AHN (PDOK) https://www.pdok.nl/introductie/-/article/actueel-hoogtebestand-nederland-ahn
- 3DBAG docs repo https://github.com/3DBAG/3dbag-docs (CC-BY-4.0 shown)
- Wikidata licensing https://www.wikidata.org/wiki/Wikidata:Licensing (CC0)
- GEBCO https://www.gebco.net/data-products/gridded-bathymetry-data (public domain, GEBCO 2026)
- FHWA NBI https://www.fhwa.dot.gov/bridge/nbi/ascii.cfm
- Open-Meteo terms https://open-meteo.com/en/terms
- Copernicus climate licence https://cds.climate.copernicus.eu/licences/licence-to-use-copernicus-products
- Sentinel legal notice (PDF, unreadable) https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice
- PGC ArcticDEM https://www.pgc.umn.edu/data/arcticdem/
- KartaView https://kartaview.org/terms (thin)
- MRLC https://www.mrlc.gov/data-services-page (no licence text found)
- Failed to retrieve: USGS policy pages, Landsat data access, NAIP FSA page, IGN LiDAR HD, 3DBAG docs site, Mapillary help, copernicus.eu licence.
