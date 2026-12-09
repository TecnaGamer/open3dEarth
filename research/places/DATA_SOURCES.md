# Data sources for Fells Point (Baltimore) and US places in general

Task LIDAR-1 part C, web survey. All pages and APIs read 2026-12-08. No data files downloaded; only web pages,
catalogue JSON and service descriptions. Licence detail and draft questions: `LICENCES_BALTIMORE.md` (same folder).
Earlier measurements: `docs/places/FELLS_POINT.md`.

Labels: PUBLISHED (a named source says it), LOCAL-MEASURED (measured by this project), DEDUCED, ESTIMATE,
HYPOTHESIS. "Search excerpt" means the text came from a search result and the page itself was not read.

Box: WGS 84 lon -76.5964 to -76.5903, lat 39.2803 to 39.2873.

Funding rule (`requirements/USER_DIRECTIVE_2026-12-08_funding.md`): the main world uses only data that allows any
use. The main ranking (section 8) holds only such sources. Non-commercial sources are in section 9.

## 0. Main findings

1. **Panoramax has recent 360-degree street imagery in the box**, CC BY-SA 4.0. At least 500 pictures (the query
   limit), taken in 2026, mostly one day in late October. PUBLISHED (API).
2. **No newer or denser open point cloud than the held 2024 USGS tile was found.** No open mobile or terrestrial
   scan of Baltimore streets was found. Insufficient evidence that none exists.
3. **CHAP Historic Districts (earlier marked as stating no licence) and Edge of Pavement are listed in the city's
   open-data catalogue**, so City Code art. 1 section 9-8 applies to them. Trees, hydrants, signals and parking
   meters are not listed.
4. The NOAA 2019 Chesapeake topobathy lidar **does not reach this box** (its north edge is 39.108).
5. No official city 3D building model and no free oblique imagery were found.

## 1. Point clouds and elevation

| Source | Year | Density | Building class | Covers box (how checked) | Size | Terms | Value / effort |
|---|---|---|---|---|---|---|---|
| USGS 3DEP `MD_4County_D24` LPC (held) | Dec 2024 | 10 pts/m2 (LOCAL-MEASURED) | no | yes | 43 MB tile; about 50-60 MB per km2 (ESTIMATE) | US public domain | already the best found |
| USGS `Sandy_Supplemental_MD_PA_QL2` LPC and DEM | 2014 (published 2016) | QL2 by name; not measured | unknown | yes (TNM API) | LAZ 64 MB (tile `18SUJ615485`) | US public domain | change detection only / S |
| USGS `MD_BALTIMORE_2008` LPC; NOAA copy, id 1199 | 2008 per title (the NOAA STAC record says 2011) | 1.31 pts/m2 (search excerpt) | unknown | yes (TNM API, STAC extent) | 26 and 51 MB tiles | NOAA STAC states CC-BY-1.0 | almost none / S |
| USGS Original Product Resolution DEM `MD_4County_D24` | 2024 | raster | n/a | yes (TNM API) | 14 MB | US public domain | small gain over the 1 m DEM / S |
| MD iMAP Baltimore City LiDAR DEM services | about 2014-15 (HYPOTHESIS) | raster, 1 m | n/a | yes by name | by window | MD iMAP terms | none over 3DEP |
| MD iMAP pre-defined LAZ blocks | Baltimore City 2015 (search excerpt) | unknown | unknown | by name | 10 GB blocks (search excerpt) | MD iMAP terms (DEDUCED) | not worth it; page says links were suspended |
| NOAA 2019 Chesapeake topobathy (id 9424) | 2019 | high; not read | classes 1, 2, 7, 40-46 | **no** (STAC extent) | 259 GB whole set | STAC states CC-BY-1.0 | none here |

- OpenTopography catalogue query for the box returns only the 2008 and 2014 collections. PUBLISHED.
- TNM API returned no NAIP products and no 1 m DSM for the box. A surface model has to be made from the LPC.
- URLs: <https://tnmaccess.nationalmap.gov/api/v1/products>,
  <https://noaa-nos-coastal-lidar-pds.s3.amazonaws.com/laz/geoid18/1199/index.html>,
  <https://noaa-nos-coastal-lidar-pds.s3.amazonaws.com/laz/geoid18/9424/index.html>,
  <https://imap.maryland.gov/pages/lidar-point-cloud-download>,
  <https://portal.opentopography.org/API/otCatalog>.
- The held tile is the main unused asset: roofs, building heights, trees, poles and wires can be sought among its
  unclassified returns (HYPOTHESIS for poles and wires at 10 pts/m2).

**Harbour bathymetry** (low value for a driving level, effort S):

- NOAA BlueTopo, CC0 per NOAA (search excerpt), <https://nauticalcharts.noaa.gov/data/bluetopo_faq.html>.
  Coverage of this box not checked. Not for navigation.
- NCEI survey F00515 (2006, Inner Harbor and Patapsco), CC0 (search excerpt),
  <https://www.ngdc.noaa.gov/nos/F00001-F02000/F00515.html>. Box coverage not checked.
- MD iMAP `Elevation/MD_Bathymetry` (Chesapeake contours and depth). Box coverage not checked.

## 2. Building models and heights

| Source | What | Terms | Covers box | Size | Value / effort |
|---|---|---|---|---|---|
| City 3D model (CityGML, multipatch) | none found | n/a | n/a | n/a | insufficient evidence |
| City Buildings Footprint | 2D; no height field (fields read); stale, 104 polygons in box | City Code 9-8 | yes | small | low |
| Overture Maps buildings, <https://docs.overturemaps.org/attribution/> | merged footprints; may carry heights; lists USGS 3DEP among sources | theme ODbL | yes for footprints (global); height coverage unknown | under 1 MB for the box (ESTIMATE) | medium / S |
| Microsoft US Building Footprints, <https://github.com/microsoft/USBuildingFootprints> | 2D; imagery 2019-20 in places, otherwise about 2012 | ODbL | yes (28 in box via state layer) | small | low |
| Google Open Buildings | not known to cover the US (not re-checked) | CC BY 4.0 per Overture | HYPOTHESIS: no | n/a | none |
| GlobalBuildingAtlas LoD1 and heights | machine-learned heights | **CC BY-NC 4.0** | not checked | not checked | see section 9 |
| OSM 3D tags | `building:levels` 162 of 700, `height` 0, `roof:shape` 18 (LOCAL-MEASURED) | ODbL | yes | held | medium |

Overture needs a client (a dependency install) or a direct Parquet reader; both need approval.

## 3. Imagery from above

| Source | Resolution, year | Terms | Covers box | Value / effort |
|---|---|---|---|---|
| MD iMAP ThreeInch (held), <https://mdgeodata.md.gov/imagery/rest/services/ThreeInch/MD_ThreeInchImagery/ImageServer> | 7.6 cm, Western Shore 2025 | MD iMAP terms | yes | already best nadir |
| MD iMAP SixInch, including `SixInchImagery2023_2024_2025` and older sets back to 2010 | 15 cm | MD iMAP terms | yes (state service) | second date for shadows and occlusion / S; about 10-15 MB per km2 (ESTIMATE) |
| MD iMAP NAIP services (2005 on) | about 0.3-1 m | NAIP public domain (search excerpt); MD copy has MD terms | yes | little; near-infrared could help vegetation (HYPOTHESIS) |
| NOAA 2018 NGS colour mosaic of Baltimore Harbor, <https://www.fisheries.noaa.gov/inport/item/55512> | not read | not read | by name only | check later |
| Sentinel-2 | 10 m | free with "Copernicus Sentinel data [Year]" credit (search excerpt, <https://ads.atmosphere.copernicus.eu/licences/ec-sentinel>) | yes | none at this scale |
| Landsat | 30 m (15 m pan) | US public domain (not re-fetched) | yes | none |
| Historic: MD iMAP `Historical/` (1865 atlas and others), MGS aerial photo collection <https://www.mgs.md.gov/publications/mgs_data_preservation/aerial_photos.html> | varies | varies; not read | unknown | none for the present-day level |

**Oblique:** no free source found. Vexcel advertises Maryland metro obliques
(<https://vexceldata.com/countries/united-states/maryland/>, search excerpt) and EagleView sells oblique imagery;
both appear commercial. A search excerpt says the state programme includes obliques; no public download or terms
were found. Insufficient evidence.

## 4. Street-level photos and heritage records

| Source | Content in box | Terms | Value / effort |
|---|---|---|---|
| **Panoramax**, <https://api.panoramax.xyz/api/search> (bbox) | at least 500 pictures, 3 sequences, 360-degree camera, 2026; returned points span lon -76.5947 to -76.5920, lat 39.2824 to 39.2852 | CC BY-SA 4.0 on every item (instance configuration says the same) | **very high** / S |
| Mapillary (held) | see held set | CC BY-SA 4.0 | already held |
| Wikimedia Commons geosearch | 121 files: 52 CC0, 41 BY-SA 4.0, 22 BY 2.0, 3 public domain, 3 older BY-SA | per file | high for landmarks and details / S |
| KartaView, <https://wiki.openstreetmap.org/wiki/KartaView> | 71 pictures within 400 m of the centre, 2017-2023, flat (not 360) | CC BY-SA 4.0 | low to medium / S |
| HABS/HAER/HALS, <https://www.loc.gov/pictures/collection/hh/> | 64 search hits for "Fells Point" Baltimore (not all in box, not inspected) | public domain at LoC (<https://www.nps.gov/subjects/heritagedocumentation/copyright-guidance.htm>); LoC rights page returned 403 | measured drawings of period houses / M |
| MD Inventory of Historic Properties forms (Medusa), <https://apps.mht.maryland.gov/Medusa/Search.aspx> | district B-3714 and many properties | images "intended to be ... for unrestricted use" with credit (search excerpt); text of forms unclear | materials, storeys, dates per building / M |
| National Register nomination 69000319 and the 1986 increase, <https://npgallery.nps.gov/pdfhost/docs/NRHP/Text/69000319.pdf> | district description | rights not found: unclear. Use facts only | style rules / S |
| Baltimore Heritage collections, <https://collection.baltimoreheritage.org/items/show/175> | nomination copies | no rights statement: unclear | none beyond the above |
| CHAP guidelines and district page (see `docs/places/FELLS_POINT.md`) | design vocabulary | reference reading only; no reuse licence found | held |

Panoramax and the other photo sets show people and vehicles. Blurring status was not checked.

## 5. City, state and national GIS layers

City terms depend on whether the exact layer is in the portal catalogue
(<https://data.baltimorecity.gov/api/feed/dcat-us/1.1.json>, 987 entries). Details in `LICENCES_BALTIMORE.md`.

| Layer | In catalogue | Notes | Value / effort |
|---|---|---|---|
| Edge of Pavement | yes | last updated 2011; includes paved surfaces and sidewalks per description | high (check against imagery) / held |
| Street Centerline (Native, NG911) | yes | | held |
| CHAP Historic Districts | yes | outline only | low / held |
| Real Property Information | yes, CC BY 3.0 | do not request owner or value fields | held |
| Water, Contours 2 ft, Contours 10 ft, Vegetated Area | yes | contours add little to a lidar DEM | Vegetated Area: low-medium / S |
| "Baltimore Tree Inventory" (a web app entry) | yes, but it is an app, not the downloaded layer | | see licence note |
| Trees (`Forestry/TreeInventory_Public`) | no | 551 points in the held query | high, not cleared |
| Hydrants, traffic signals (911 vendor service) | no | | medium, not cleared |
| Parking meters (Parking Authority) | no | | low-medium, not cleared |
| `sidewalk_slices`, `streetlights_pt1/pt2`, `ada_*`, `Real property CAMA`, `realprop_lulc_footprint` | no | widths, lamp positions | high, not cleared |
| MD iMAP parcels, CAMA, road centerlines, historic inventory, footprints (held) | state terms | storeys, year, construction | held |

- No open curb-height, street-sign, utility-pole, paving-material or pavement-condition layer was found.
  A "Crosswalks SRs" item is service requests, not crosswalk geometry (DEDUCED from the title).
- Utilities and stormwater: not evaluated beyond the catalogue; no need found.
- MD SDAT property data reaches us through the iMAP parcel and CAMA layers. The SDAT web lookup works by address
  and was not used.

## 6. OSM, Overture, weather

- OSM: ODbL 1.0, held. Missing here: heights, materials, most trees and lamps (LOCAL-MEASURED). Better mapping
  from the CC BY-SA photos is possible but is outward contribution and needs the user's decision.
- Overture licences by theme (PUBLISHED, attribution page): buildings, transportation, base, divisions: ODbL;
  places: mostly CDLA Permissive 2.0, with Apache 2.0 and CC0 sources; addresses: per source. Some listed sources
  show no licence line of their own (USGS 3DEP, TomTom). Not needed beyond buildings.
- Climate for weathering choices: NOAA 1991-2020 normals, <https://www.ncei.noaa.gov/products/land-based-station/us-climate-normals>
  (page not read; URL from general knowledge). Freeze-thaw counts would be derived from daily data (ESTIMATE of
  value: low; use to bias patching, staining and salt wear).

## 7. For US places in general

Same order of checks for any US box (DEDUCED from this survey): TNM API (LPC, DEM); OpenTopography and NOAA for
extra lidar; state GIS imagery (often better than NAIP); NAIP as fallback; city open-data catalogue (DCAT feed)
plus the local open-data ordinance; Panoramax, Mapillary, KartaView and Commons by bounding box; HABS and the state
historic inventory; OSM and Overture. Licences must be rechecked per city and state: none of the Baltimore or
Maryland conclusions transfer.

## 8. Ranking (sources that allow any use; value over effort)

"Any use" includes sources with attribution or share-alike conditions. Share-alike material must stay separable:
anything adapted from BY-SA photos (for example textures) carries BY-SA (DEDUCED).

| Rank | Source | Terms | Improves | Effort | Status |
|---|---|---|---|---|---|
| 1 | Panoramax 360 imagery | CC BY-SA 4.0 | facades, shopfronts, paving, kerbs, poles, wires, signs, furniture | S | new |
| 2 | Held 2024 lidar, used further (roofs, heights, trees, poles) | public domain | geometry | M | held |
| 3 | City catalogue layers (pavement edges, centrelines, vegetated area, districts) | City Code 9-8 | road and sidewalk surfaces, planting | S | mostly held |
| 4 | Overture buildings | ODbL | footprints, maybe heights | S | new |
| 5 | Wikimedia Commons | per file: CC0, BY, BY-SA, PD | landmarks, details | S | new |
| 6 | HABS/HAER drawings and photos | public domain at LoC | window, door, cornice and roof shapes | M | new |
| 7 | MD historic inventory forms (facts; images with credit) | partly unclear | per-building materials and dates | M | new |
| 8 | MD iMAP CAMA and parcels | MD terms | storeys, year, construction | M | held |
| 9 | Six-inch and older ortho | MD terms | gap filling under shadow | S | new |
| 10 | KartaView | CC BY-SA 4.0 | older second view | S | new |
| 11 | BlueTopo or NCEI bathymetry | CC0 (excerpt) | harbour bed | S | new |
| 12 | 2014 lidar | public domain | change detection | S | new |

Not ranked because not cleared: city trees, hydrants, signals, parking meters, sidewalk slices, streetlights.
Sidewalk slices and streetlights would rank near 3 if the city confirms terms (ESTIMATE).

## 9. Non-commercial, better

**None found that is better than the freely usable data for this box.**

Only one explicitly non-commercial candidate turned up: GlobalBuildingAtlas LoD1 and height maps, CC BY-NC 4.0
(<https://github.com/zhu-xlab/GlobalBuildingAtlas>). Its heights are machine-learned; measured 10 pts/m2 lidar is
better here (DEDUCED). For a place with no lidar and no OSM heights it could be better than guessing (HYPOTHESIS;
accuracy not read). **It must not be mixed into any build.** Its separate `GBA.ODbLPolygon` part is ODbL.

No other source in this survey states a non-commercial restriction. Sources with no stated terms are not
"non-commercial"; they are simply not cleared.

## 10. Recommended next downloads (need coordinator or user approval)

| # | What | Size (ESTIMATE) | Note |
|---|---|---|---|
| 1 | Panoramax: item metadata for the box, then standard-definition pictures at about 5 m spacing | metadata 5-20 MB; images 0.3-1.5 GB | credit contributor and CC BY-SA per picture |
| 2 | Wikimedia Commons files in the box with their licence metadata | 0.2-0.6 GB originals; under 100 MB at 2000 px | keep per-file licence |
| 3 | Overture buildings for the box | under 1 MB | check how many carry height |
| 4 | City `Vegetated Area` and contours clipped to the box | under 5 MB | catalogue layers |
| 5 | HABS records inside the box (selected drawings and JPEGs) | 50-300 MB | filter by location first |
| 6 | MD historic inventory PDFs for district B-3714 and listed properties | 20-100 MB | facts only until terms confirmed |

Total about 0.5 to 2.5 GB. Free space on 2026-12-08 was about 400 GB.

## 11. Limits of this survey

- Counts from Panoramax, Commons, KartaView and HABS are catalogue results; no picture was viewed.
- Several licence texts are search excerpts, marked as such.
- Baltimore Open Data was read through its catalogue feed and ArcGIS items, not by browsing every layer.
- Mobile scans, obliques and a city 3D model: absence of evidence only.
