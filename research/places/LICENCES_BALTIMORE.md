# Licences and terms: Baltimore and Maryland sources

Task LIDAR-1 part C. All items retrieved 2026-12-08. This is a reading of published text by a research agent, not
legal advice. Nothing was sent to anyone. The draft questions below are for the user to decide on.

Labels: PUBLISHED (quoted from the named page), DEDUCED, HYPOTHESIS. "Search excerpt": text seen in a search result,
page not read. Quotes obtained through a page-summarising fetch tool should be checked on the page before they are
copied into a terms record.

Verdict columns: **P** private use, **D** redistribution of derived geometry, **C** commercial use.
"Ask" means only the owner can answer. Silence is not treated as permission.

## 1. City of Baltimore

### 1.1 The governing text

City Code art. 1 section 9-8(b), <https://codes.baltimorecity.gov/us/md/cities/baltimore/code/1/9-8> (Ord. 16-463),
PUBLISHED:

> "Datasets published on the Open Data Portal shall be available to the public on an open license basis, with no
> restrictions on copying, publishing, further distributing, modifying, or using the data for any non-commercial or
> commercial purpose."

Section 9-8(a) names the "Open Baltimore" web portal as that portal. Section 9-1
(<https://codes.baltimorecity.gov/us/md/cities/baltimore/code/1/9-1>) defines a dataset as "a named collection of
related records that contains data organized or formatted in a specific or prescribed way."

The grant is tied to **publication on the portal**. Being public on a city GIS server is not the same thing.

### 1.2 Other places checked

| Place | Result |
|---|---|
| City ArcGIS organisation, <https://www.arcgis.com/sharing/rest/portals/UWYHeuuJISiGmgXx?f=json> | `licenseInfo`, `disclaimer`, `accessInformation` all empty |
| Open Baltimore site item, <https://www.arcgis.com/sharing/rest/content/items/bb5a4d421ed64feeb4c3c879dede44f2?f=json> | `licenseInfo` null; no portal-wide terms page among its pages |
| Open Data Policy link, <https://www.baltimorecity.gov/technology/open-data-policy> | no licence text; only the website footer "All rights reserved" |
| Data Governance page of the portal | classification and stewardship material; no reuse terms in the text read |
| Portal catalogue, <https://data.baltimorecity.gov/api/feed/dcat-us/1.1.json> | 987 entries, 911 with an empty `license`, 41 CC BY 3.0 |

An empty per-item licence therefore does not remove the ordinance's grant for catalogue entries, and does not add a
grant for layers outside the catalogue (DEDUCED).

### 1.3 Per layer

| Layer (source of the held copy) | In catalogue | Item terms | P | D | C | Verdict |
|---|---|---|---|---|---|---|
| Edge of Pavement (`Edgeofavement`, item `3a93fdf9d4a341898b38e781b97dfe10`) | **yes** | none; credit "City of Baltimore" | yes | yes | yes | settled by 9-8 (DEDUCED) |
| Buildings Footprint (`76a89d3fc9674eb791bba9ecadca40bc`) | **yes** | none | yes | yes | yes | settled by 9-8 |
| Street Centerline (Native `69d9eb1e37044f1c9cc9941df1797c43`, NG911 `6454e7137e6943ca9c7984d0ab1eb4d4`) | **yes** | none on data; its data dictionary is CC BY 3.0 | yes | yes | yes | settled by 9-8; the held copy came from the city's server of the same name |
| Water (`8ed6565f93a04455ae6bd5bcb7d272db`) | **yes** | none | yes | yes | yes | settled by 9-8 |
| CHAP Historic Districts (`2aa812e5042e4fc8950ffff2a6ce9291`) | **yes** | "Contact MOIT Enterprise Geographic Information Services for access constraints." | yes | yes | yes | 9-8 applies; the item note points the other way and is worth one question |
| Real Property Information (`64110b108565433d8da40dd0e422064e`) | **yes** | "Creative Commons Attribution 3.0 Unported License" | yes | yes, credit | yes, credit | settled |
| Contours, Vegetated Area (not downloaded) | **yes** | none | yes | yes | yes | settled by 9-8 |
| Trees (`Forestry/TreeInventory_Public`) | **no** | none | ask | ask | ask | Q1 |
| Hydrants (`911/...RapidDeploy.../3`) | **no** | credit line to city agencies; no licence. Service made "for the 911 RapidDeploy vendor's map application" | ask | ask | ask | Q2 |
| Traffic signals (`911/...RapidDeploy.../5`) | **no** | credit "Baltimore City Department of Transportation (BCDOT)" | ask | ask | ask | Q2 |
| Parking meters (`PABC_Assets/PABC_AssetsP2/2`) | **no** | none | ask | ask | ask | Q3 |
| `sidewalk_slices`, `streetlights_pt1/pt2`, `Real property CAMA`, `realprop_lulc_footprint`, `ada_*` (not downloaded) | **no** | none | ask | ask | ask | Q4 |

Trees: the catalogue does list "Baltimore Tree Inventory", but as a web application
(`d2cfbbe9a24b4d988de127852e6c26c8`) whose data points at a 2017 layer (`Trees_12052017`), not at the held layer.
Whether 9-8 covers data behind a catalogued app is not answered by the text read. Not cleared.

"Ask" for P means no permission was found; the earlier project note limits these to private evaluation. That is the
project's own choice, not a licence.

### 1.4 Draft questions (not sent)

Common opening: "City Code art. 1 section 9-8(b) puts datasets on Open Baltimore under an open licence. The layer
named below is publicly served by the city but I cannot find it in the Open Baltimore catalogue."

- **Q1, Department of Recreation and Parks, Forestry Division:** "Is the street tree layer
  `Forestry/TreeInventory_Public` available under the 9-8(b) terms? May positions and species derived from it be
  redistributed, including commercially, and what credit do you want?"
- **Q2, Baltimore City Office of Information Technology, Enterprise GIS (with DOT and Fire for their layers):**
  "May the hydrant and traffic-signal layers in the 911 map service be reused under the 9-8(b) terms, or are they
  restricted to the 911 application? Could they be published on Open Baltimore?"
- **Q3, Parking Authority of Baltimore City:** "May parking meter positions from your asset layer be reused and
  redistributed, including commercially? Does the City Code open-data subtitle apply to the Authority's data?"
- **Q4, Enterprise GIS:** "Are sidewalk slices, streetlights and the CAMA views open data? Do any include material
  from a commercial supplier that limits redistribution?" (An earlier project note says some derive from commercial
  street imagery.)

### 1.5 Tree layer re-check, 2026-12-10 (owner asked to clear the tree layer terms)

Re-read the public record only; nobody contacted. PUBLISHED, read today:
- Portal catalogue <https://data.baltimorecity.gov/api/feed/dcat-us/1.1.json> (988 entries): the only tree-inventory
  entry is the web app "Baltimore Tree Inventory" (item `d2cfbbe9a24b4d988de127852e6c26c8`, owner `baltimore_forestry`),
  with an empty licence. `Forestry/TreeInventory_Public` itself is not a catalogue dataset. The other tree entries are
  area statistics (percent canopy, trees planted per area), not tree positions.
- App item JSON: `licenseInfo`, `accessInformation`, description all empty; no terms text in the app configuration.
- Result: unchanged. No grant covers the held layer. Section 9-8(b) reaches datasets on the portal; whether it reaches
  a catalogued app's underlying layer is not answered by any text (DEDUCED). The layer stays owner-only (evaluation).
- What would clear it: Q1 above, answered in writing by the Forestry Division (or the portal listing the layer as a
  dataset). Only the owner can send it. Fallback with no clearance: OSM `natural=tree` nodes (ODbL), 18 kept trees.

## 2. Maryland iMAP (parcels, CAMA, historic inventory, road centerlines, footprints, imagery, DEM services)

Item `licenseInfo`, full text, for example
<https://www.arcgis.com/sharing/rest/content/items/a4d93683504e4c2598bfe3840ef8aeaf?f=json>, PUBLISHED:

> "The Spatial Data, and the information therein, (collectively the "Data") is provided "as is" without warranty of
> any kind, either expressed, implied, or statutory. The user assumes the entire risk as to quality and performance
> of the Data. No guarantee of accuracy is granted, nor is any responsibility for reliance thereon assumed. In no
> event shall the State of Maryland be liable for direct, indirect, incidental, consequential or special damages of
> any kind. The State of Maryland does not accept liability for any damages or misrepresentation caused by
> inaccuracies in the Data or as a result to changes to the Data, nor is there responsibility assumed to maintain
> the Data in any manner or form. The Data can be freely distributed as long as the metadata entry is not modified
> or deleted. Any data derived from the Data must acknowledge the State of Maryland in the metadata."

The same licence text appears on the items read for CAMA (core, building, subarea, land), Parcel Points, historic
inventory, building footprints, road centerlines, Six Inch and Three Inch image services, NAIP services and the
Baltimore City LiDAR DEM services. The ArcGIS organisation record
(<https://maryland.maps.arcgis.com/sharing/rest/portals/self?f=json>) has no `licenseInfo`; its "Legal Notice" is
about account holders of that system.

| P | D | C |
|---|---|---|
| yes | yes: distribution is "free" and derived data is expressly contemplated; keep metadata, acknowledge the State | **not expressly addressed.** No restriction is stated (DEDUCED permitted) |

- Building footprints are credited "MD iMAP, DoIT, Microsoft". Microsoft publishes its US footprints under ODbL
  (<https://github.com/microsoft/USBuildingFootprints>). Treat that layer as ODbL (DEDUCED).
- NAIP: data.gov lists a US public domain label (search excerpt,
  <https://catalog.data.gov/dataset/national-agriculture-imagery-program-naip-imagery>).
- Imagery: the image service item carries the same licence, so textures or traced geometry from the three-inch
  imagery are covered as "data derived from the Data" (HYPOTHESIS: the text was written for spatial data and does
  not mention pixels or textures).

**Q5, MD iMAP / Department of Information Technology, Geographic Information Office (not sent):** "Your item licence
says the Data can be freely distributed and that derived data must acknowledge the State. Does this include
commercial use? Does it cover 3D geometry and textures made from the three-inch imagery and shipped in a free game
level that others may redistribute?"

### 2.1 State law as it bears on reuse

2015 Chapter 149 (SB 94), <https://mgaleg.maryland.gov/2015rs/Chapters_noln/CH_149_sb0094e.pdf>, read, PUBLISHED:

- State Government section 10-902: mapping system products "developed at public expense should not be unreasonably
  withheld from private commercial users of geographic information, but should not provide a public subsidy to
  private commercial users."
- "Governmental unit" includes the State and a political subdivision, so the City.
- Section 10-904 lets a unit charge fees for system products.
- Section 10-905, which required a contract for online access to geographic data, was repealed.

What this does not do: it grants no copyright licence and sets no reuse terms (DEDUCED). The Public Information Act
(General Provisions title 4) is a right of access to records; no text found makes it a reuse licence (DEDUCED;
current statute text not read). It does not settle any layer above.

## 3. Federal

| Source | Text | P / D / C |
|---|---|---|
| USGS, <https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits> | "USGS-authored or produced data and information are considered to be in the U.S. Public Domain." Credit requested. | yes / yes / yes |
| USGS lidar tile metadata (earlier project record) | acknowledgement appreciated; modifications must be described; no implied endorsement | yes / yes / yes |
| NOAA lidar STAC records (ids 1199, 9424) | `license`: "CC-BY-1.0" | yes / yes, credit / yes |
| NOAA BlueTopo and NCEI surveys | CC0 (search excerpt); not for navigation | yes / yes / yes |
| HABS/HAER/HALS, <https://www.nps.gov/subjects/heritagedocumentation/copyright-guidance.htm> | "At the Library of Congress, HDP Documentation is in the public domain." A search excerpt of the LoC advisory adds that images copied from other sources may be restricted | yes / yes / yes, check each item's source |
| National Register nomination forms | no rights statement found; often written by non-federal authors (HYPOTHESIS) | facts: usable (HYPOTHESIS); text and pictures: ask NPS or the Maryland Historical Trust |

## 4. Heritage and photo sources

| Source | Terms | P / D / C |
|---|---|---|
| MD Historical Trust inventory | Digital guidelines, search excerpt (<https://mht.maryland.gov/projectreview_digitalguidelines.shtml>, page itself returned 404): original images "are intended to be available to the public for unrestricted use and reproduction, provided appropriate credit is given". Medusa pages carry a copyright notice (search excerpt) | images yes with credit (not verified on a live page); form text: ask (Q6) |
| Panoramax | `CC-BY-SA-4.0` on each item and in the instance configuration | yes / yes with BY-SA / yes |
| Mapillary | CC BY-SA 4.0 (earlier project record) | yes / yes with BY-SA / yes |
| KartaView | CC BY-SA 4.0 (<https://wiki.openstreetmap.org/wiki/KartaView>). Search excerpt of <https://kartaview.org/terms>: rights include commercial use; credit "(c) Grab and KartaView Contributors". **Not non-commercial** | yes / yes with BY-SA / yes |
| Wikimedia Commons | per file | per file |
| Baltimore Heritage Digital Collections | no rights statement on the item read | ask |
| CHAP guidelines PDF, news articles | no reuse licence found | read for facts only |
| OpenStreetMap, Overture buildings | ODbL 1.0 | yes / yes with attribution; share-alike on derived databases / yes |

**Q6, Maryland Historical Trust library (not sent):** "May descriptions, materials and dates taken from inventory
forms, and photographs in them, be used in a free 3D reconstruction that others may redistribute? What credit?"

## 5. Non-commercial material and donation funding

Project rule: the main world uses only data that allows any use. Non-commercial data is noted, never mixed in.

### 5.1 What was found

One explicit non-commercial source: GlobalBuildingAtlas `GBA.Polygon`, `GBA.LoD1`, `GBA.Height`, CC BY-NC 4.0
(<https://github.com/zhu-xlab/GlobalBuildingAtlas>). KartaView, which the task suspected, is BY-SA.

### 5.2 The licence's own definition

<https://creativecommons.org/licenses/by-nc/4.0/legalcode.en>, section 1, PUBLISHED:

> "NonCommercial means not primarily intended for or directed towards commercial advantage or monetary
> compensation."

CC guidance, PUBLISHED:

- <http://wiki.creativecommons.org/NonCommercial_interpretation>: it "depends on the primary purpose for which the
  work is used, not on the category or class of reuser."
- <https://creativecommons.org/faq/>: "CC's definition does not turn on the type of user" and "CC cannot advise you
  on what is and is not commercial use."

**Donation funding: unclear.** Neither page read mentions donations. Being free or non-profit does not decide it.
Soliciting donations around a work is "monetary compensation" only in some readings; the test is the primary purpose
of the use (DEDUCED). Only the licensor can give certainty for this project.

### 5.3 Mixing with ODbL output, and downstream users

- OSM Foundation, <https://osmfoundation.org/wiki/Licence/Licence_Compatibility>, PUBLISHED: listed as
  incompatible: "All Creative Commons Non-commercial licences (CC BY-NC)". The page is about data going into
  OpenStreetMap.
- ODbL 1.0 (<https://opendatacommons.org/licenses/odbl/1-0/>): a publicly used Derivative Database must be under
  ODbL or a compatible licence (4.4a); no extra restrictions may be added (4.7). So NC data cannot be merged into an
  OSM-derived database that is published (DEDUCED).
- CC FAQ, PUBLISHED: adapting BY-NC material, "your adapter's license should also contain the NC restriction";
  NC material in a collection stays non-commercial.
- Downstream: anyone using a game level or mod that contains NC material is bound by NC, and could not sell it or
  use it commercially (DEDUCED). This conflicts with the project rule, so it must stay out of builds.
- OSMF Collective Database Guideline
  (<https://osmfoundation.org/wiki/Licence/Community_Guidelines/Collective_Database_Guideline_Guideline>) allows
  independent datasets to sit side by side; that limits ODbL share-alike but does not remove the NC restriction.

### 5.4 Related: share-alike and ODbL (not NC, but affects builds)

- OSMF Produced Work guideline
  (<https://osmfoundation.org/wiki/Licence/Community_Guidelines/Produced_Work_-_Guideline>): images are usually
  Produced Works; a result "intended for the extraction of the original data" is a database. It does not mention
  games or 3D. Whether a compiled level is a Produced Work or a Derivative Database is **not settled by the text
  read** (project-wide open question; the OSMF Licensing Working Group is the body to ask).
- A level containing textures adapted from BY-SA photos must offer those textures under BY-SA (DEDUCED). Facts read
  from photos (storey count, window count, colour class) are probably not adaptations (HYPOTHESIS).
- OSMF also treats CC BY and share-alike data as needing permission before import into OSM. That matters only if
  data is ever contributed to OSM.

## 6. What is still open

| Question | Who can answer |
|---|---|
| Terms of city trees, hydrants, signals, parking meters, sidewalk, streetlight and CAMA layers | Forestry, Enterprise GIS, Parking Authority (Q1-Q4) |
| Meaning of the "access constraints" note on CHAP Historic Districts | Enterprise GIS (add to Q4) |
| Commercial use and texture use of MD iMAP data and imagery | MD Geographic Information Office (Q5) |
| Reuse of inventory form text; verification of the image statement | Maryland Historical Trust (Q6) |
| Rights in the National Register nomination | NPS / Maryland Historical Trust |
| Is a compiled game level an ODbL Produced Work? | OSMF Licensing Working Group |
| Does donation funding fit CC BY-NC? | each licensor; moot while NC stays out of builds |
