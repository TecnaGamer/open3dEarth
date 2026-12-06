> Superseded/updated by LIC-2 (2026-12-06): see docs/LICENSING_Q_NARROWED.md (corrections in its section 0).

# Licensing decision summary (LIC-1, 2026-12-06)

Not legal advice. An evidence summary for the project owner. Labels: PUBLISHED (public page read 2026-12-06 unless noted), LOCAL-MEASURED (repo provenance sidecars), DEDUCED, UNVERIFIED. Machine record: `compiler/terms/registry.json`. Source list: `handoffs/LIC-1-final.md`.

## 1. ODbL (OpenStreetMap)
**Which inputs are ODbL (LOCAL-MEASURED, sidecars).** Only OSM, via Overpass, ODbL-1.0: `osm/bergen_slice1/overpass.json` (retrieved 2026-12-03T15:52:58Z, sha256 546bfdb8...; ways building/highway/bridge/tunnel/water), `osm/rotterdam_slice1/overpass.json` (2026-12-03T15:07:51Z, sha256 1da04ef2...), `osm-m3v2/*/furniture_nodes.json` (trees etc., 2026-12-04, sha256 c3565d80... Bergen, 28011b39... Rotterdam). In the compile, OSM is the Bergen building footprint/height-tag source (N50 too sparse: 16 vs 887 buildings) and a furniture/tree source. Everything derived from them (feature records, meshes, renders) inherits ODbL status. Per README/audit: 933 Rotterdam and 1,045 Bergen delivered feature records carry OSM terms. The Bergen OSM highway/bridge layer is a comparison source only (DATA-3), not a build input (DEDUCED from DATA-3 notes; check the feature table).

**Text (PUBLISHED, opendatacommons.org/licenses/odbl/1-0/).** Produced Work = a work "resulting from using" the contents (image, audiovisual...). 4.3: publicly using a Produced Work needs a notice that it came from the database under the ODbL. 4.4: a publicly used Derivative Database may be offered only under ODbL (or later/compatible); "Publicly using a Produced Work from a Derivative Database" triggers the same. 4.5: a Collective Database (unmodified, independent databases) need not be ODbL; making a Produced Work does not itself create a Derivative Database; internal use is not public. 4.6: for a publicly used Derivative Database or a Produced Work from one, offer the whole Derivative Database in machine-readable form, or a file of alterations/method; free over the internet.

**OSMF guidance (PUBLISHED, osmfoundation.org/wiki/Licence/Community_Guidelines/...).**
- Produced Work guideline: if the published result is meant for extracting the data it is a database, not a Produced Work; images and printed maps are usually Produced Works; publishing a Produced Work still requires making the underlying derived database available (4.6).
- Substantial guideline: under 100 features, one-off, is insubstantial; systematic extraction (e.g. all of a type in an area) is substantial; repeated small extractions count as one.
- Collective Database guideline: independent only if, per regional cut, each data type is all-OSM or all-non-OSM, and no references between them beyond listed cases. Horizontal Layers guideline (2D maps): layers interact, so share-alike applies, where a feature type mixes OSM and non-OSM data. It addresses visual 2D maps only. No OSMF guideline found for 3D/game packages.
- Geocoding guideline: results limited to names/addresses/coordinates, non-systematic, are insubstantial. Our footprints and heights are neither.

**Classification (DEDUCED).**
| Product | Likely class | Basis |
|---|---|---|
| Bergen building set (all OSM buildings in 1 km2, footprints+levels) | Substantial, systematic extraction | all buildings of an area; > 100 features |
| Compiled package with per-feature table, IDs, attributes (releases: visual glTF, collision, feature table, provenance) | Derivative Database (the feature table and any structure recoverable) | meant to be queried/extracted, not just viewed |
| Single fixed render (PNG) | Produced Work, but 4.4 still demands the offer of the underlying derivative DB if one exists | Produced Work guideline; ODbL 4.4/4.6 |
| Package containing no OSM-derived feature at all | Not ODbL | all feature types non-OSM |

**Split into ODbL and non-ODbL parts?** PUBLISHED rule: possible as Collective Database only if the OSM part stays unmodified and independent; the OSMF test is stricter (per feature type all-OSM or all-non-OSM, no cross-references). Our compile cross-references (buildings seated on DTM height, roads and bridges clipped to buildings/terrain, trees from OSM plus AHN detections) so a naive file split probably fails (DEDUCED). A feasible split is by feature type: OSM-free types stay clean; the OSM-sourced types go into a separate, ODbL-licensed layer that no other layer references. Needs an engineering check against the feature table (TERR-3 mechanism must not read OSM geometry). Not tested.

**What to publish if OSM-derived content is redistributed (DEDUCED from 4.2-4.6).** (1) Attribution "(c) OpenStreetMap contributors" with link to openstreetmap.org/copyright (the page asks to "credit OpenStreetMap and its contributors"); (2) licence the OSM-derived database under ODbL 1.0 and state it; (3) offer the derivative database (the OSM-derived feature records, small, a few MB) in a machine-readable form, free, alongside the package or renders; (4) keep non-OSM contents compatible (CC0, CC BY 4.0, NLOD are attribution-only, so including them in an ODbL database looks compatible; DEDUCED, not tested by counsel).

## 2. Norwegian height data (Hoydedata, Kartverket)
**Exact products used (LOCAL-MEASURED).** WCS 1.0.0 `wcs.geonorge.no/skwms1/wcs.hoyde-dtm-nhm-25833`, coverage `nhm_dtm_topo_25833` (DTM, 1 m, 1000x1000 px, EPSG:25833, bbox -31670,6733100,-30670,6734100), retrieved 2026-12-03T15:52:15Z, sha256 f4b23530...; DOM `nhm_dom_topo_25833`, 2026-12-03T15:52:17Z, sha256 c86f2416... (DOM excluded from terrain). Project/year not reported by the service (national mosaic). N50 Bergen GML (CC BY 4.0, Last-Modified 2026-11-27, sha256 d28d2c36...) also used.

**The conflict, stated precisely.**
| Source | Says |
|---|---|
| Geonorge record "Hoyde DOM1" (uuid 35e66707...; read 2026-12-06) | CC BY 4.0 link, access "Apne data", DateUpdated 2021-01-25 (PUBLISHED) |
| data.norge.no "hoyde-dtm1" | CC BY 4.0, public, but "unpublished from data.norge.no by the publisher", status "Not provided", dates 2021-01-25 and 2026-02-16 (PUBLISHED) |
| Kartverket terms page | free products "licensed under" CC BY 4.0, credit "(c) Kartverket"; page does not name Hoydedata (PUBLISHED) |
| Service/umbrella laser records (VERIFY-1, DATA-3) | INSPIRE `noConditionsApply`, no named licence (PUBLISHED per those notes; not re-read by me) |
| Mapping WCS coverage to DTM1/DOM1 record | DEDUCED (same publisher, same national 1 m model) |
So the "conflict" is: no record found that attaches a CC BY grant to the WCS coverage itself; the dataset records say CC BY 4.0, the service says no conditions. Neither forbids reuse, redistribution or derived products; the only difference is whether attribution is a legal duty. A NC term was not found for these products (a CC BY-NC appears only on an old DTM10 2017 record, not used here).
**Options.** (a) Treat as CC BY 4.0 (current practice): attribution "(c) Kartverket, Nasjonal hoydemodell (Hoydedata), CC BY 4.0" - cost nil, safe under either reading. Recommended. (b) Ask Kartverket in writing (owner-only; agents may not make outward contact). (c) Ignore attribution: not recommended. Residual: exact acquisition project (Geovekst/municipal) unknown, a project-level restriction cannot be excluded (UNVERIFIED).

## 3. Other datasets (NL and NO)
| Dataset, version used | Licence | Attribution (recommended) | Evidence |
|---|---|---|---|
| AHN4 DTM 0.5 m, PDOK WCS `dtm_05m`, retrieved 2026-12-03T15:04:25Z, sha256 e70c3207... ("Het huidige AHN is versie 4", flown 2020-2022) | CC0 1.0 (service says "Geen beperkingen") | not required; courtesy "AHN, Rijkswaterstaat" | PUBLISHED, WCS GetCapabilities read 2026-12-06 |
| AHN5 (not used in any product) | CC BY 4.0 ("AHN1/2/3/4 CC0 1.0; AHN5/6 CC BY 4.0", basisdata.nl AHN sheet index) | required if ever used: credit AHN/Rijkswaterstaat, link CC BY 4.0 | PUBLISHED; the ahn.nl/licentie page returned 404 |
| AHN4 LAZ via GeoTiles sub-tiles (deck fits, canopy) | CC0 points, GeoTiles CC BY 4.0 | credit TU Delft GeoTiles | per registry, not re-read |
| 3D BAG, api.3dbag.nl, retrieved 2026-12-03T15:08:01Z, sha256 493dbd0f... (686 buildings; API reports no version) | CC BY 4.0 | "(c) 3DBAG by tudelft3d and 3DGI", link the copyright page, say if modified | PUBLISHED docs.3dbag.nl/en/copyright |
| BGT (PDOK OGC, 2026-12-03, no version reported) and NWB wegvakken | CC0 1.0 | not required; "Kadaster/PDOK, Rijkswaterstaat" courtesy | LOCAL-MEASURED API licence links |
| BAG pand (PDOK v2) | Public Domain Mark 1.0 | none | LOCAL-MEASURED |
| PDOK aerial 8/25 cm (colour sampling) | CC BY 4.0 (per VERIFY-1) | "PDOK, Beeldmateriaal Nederland" credit | not re-read; textures/colours are copied expression: check before shipping imagery-derived colour |
| NVDB Les API v4 (vegobjekter 60 Bru, 67 Tunnelloep, vegnett), retrieved 2026-12-03T15:52:18Z, sha256 ada0b2dd... (Bru) | NLOD 2.0 | "Contains data from NVDB, Statens vegvesen (NLOD 2.0)" | VERIFY-1 quotes NLOD 2.0 §2, §5; I could not fetch NLOD text (406/403), not re-read |
| Kartverket N50 Bergen | CC BY 4.0 | "(c) Kartverket" | PUBLISHED, Kartverket terms |
| FKB-Bygning, Norge i bilder, RWS GAR kunstwerkdeel | restricted / licensed / unverified | not used, keep excluded | VERIFY-1 |
| OSM | ODbL 1.0 | see section 1 | |
No 3DBAG or Kartverket building dataset is used for Bergen; Bergen buildings are OSM.

## 4. What can be published now
| Product | Status | Evidence / blocker |
|---|---|---|
| Source code, docs, synthetic fixtures (MIT) | Yes | `LICENSE`; no data in repo (audit) |
| Small real fixtures `compiler/tests/fixtures_brg1/real_*.json` | Yes with attribution, small ODbL facts | audit: low |
| Compiled packages (glTF, feature table, collision) containing OSM-derived records | **Blocked** | ODbL derivative-database duty; share-alike offer and licence decision (section 1) |
| Compiled packages with no OSM-derived feature | Supported to publish with attributions CC BY (3DBAG, Kartverket x2, PDOK, GeoTiles) and NLOD; CC0 free | DEDUCED; requires a verified OSM-free build (not built) and the Hoydedata attribution decision |
| Renders / README gallery (64 PNGs, already in the public tree) | **Rotterdam/Bergen frames containing OSM-derived objects: at risk.** Produced Work notice is present in README, but 4.4/4.6 offer of the derivative DB is not | Bergen: systematic OSM buildings. Rendering is not a way around ODbL (Produced Work guideline) |
| New renders from changed builds | Not allowed by directive until the owner decides | USER_DIRECTIVE 2026-12-06 |

## 5. Minimal owner decisions
1. OSM route: (A) exclude OSM-derived feature types from anything distributed (replace Bergen buildings by a non-OSM source, e.g. lidar DOM-DTM, or drop); (B) accept ODbL for the OSM layer and publish the OSM-derived records as an ODbL file with notices; (C) license whole packages ODbL. Recommended: B for a separable OSM layer with a mechanical rule that nothing references it, else A.
2. Existing gallery in the public repo: keep with an OSM derived-data offer file, replace OSM-heavy frames, or remove (recommended: decide before wider promotion).
3. Hoydedata: adopt CC BY attribution as mandatory (recommended); whether to contact Kartverket.
4. Record courtesy attribution for CC0 (AHN4, BGT/NWB) and make AHN5 attribution a hard gate in the registry.
5. Whether to spend on legal counsel before any compiled-package release (recommended for ODbL 3D classification; no case law found).

## Appendix: Deep Research assignment (not run)
"Determine, with primary sources, how the Open Database Licence 1.0 applies to a compiled 3D map package (visual mesh files plus a feature table with IDs and attributes) built from OpenStreetMap buildings, trees and furniture merged with CC0, CC BY 4.0 and NLOD 2.0 sources. Find: (1) OSMF Licensing Working Group statements, mailing-list rulings, FAQ and case law on 3D models, game maps, tile sets and procedurally generated meshes as Produced Work vs Derivative Database; (2) whether a Produced Work from a Derivative Database requires a public offer of the derivative database and what minimum file satisfies 4.6; (3) whether terrain-height or DTM attributes added to OSM buildings keep the OSM and non-OSM parts independent under the Collective Database guideline; (4) ODbL 4.4(d) compatibility with CC BY 4.0, NLOD 2.0 and CC0 contents; (5) examples of comparable projects (e.g. open game map generators) and how they license. Also check Kartverket's current written terms for Hoydedata WCS (nhm_dtm_topo_25833, nhm_dom_topo_25833) and whether noConditionsApply or CC BY 4.0 governs. Cite URL and retrieval date, label PUBLISHED/DEDUCED, and state 'insufficient evidence' where applicable. Do not include any private project details in queries."
