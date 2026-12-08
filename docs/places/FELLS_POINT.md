# Fells Point, Baltimore, Maryland: preparation

Task PLACE-1, 2026-12-08. Data research and acquisition only; nothing here is implemented.
Claim labels: PUBLISHED (a named source says it), LOCAL-MEASURED (measured on the downloaded files, including
looking at the imagery), DEDUCED, ESTIMATE, HYPOTHESIS. `<data>` is the data root outside this repository.

## 1. Area

WGS 84 box W -76.5963, S 39.2803, E -76.5904, N 39.2848, about 509 x 500 m. It holds Thames Street, the Broadway
square and market, and the Recreation Pier. Drivable spine: Thames Street plus South Broadway.

## 2. Downloaded

About 308 MB in total, in `<data>/raw/<name>_fellspoint_2026-12-08/`. Each directory has a `manifest.json` with URL,
bytes, sha256, licence and retrieval time. LOCAL-MEASURED.

| Directory | Content |
|---|---|
| `lidar` | one USGS LPC tile, 43 MB, covers the whole box |
| `dem` | USGS 1 m DEM, 10 km tile, 239 MB |
| `ortho` | 25 aerial tiles, 0.08 m per pixel, 600 x 600 m, EPSG:26918, south-west corner (362310, 4349080), row 0 north |
| `city_gis` | pavement edges 155, footprints 104, water 2, historic district 1, real property 1118, centrelines 81, trees 551, parking meters 67, signals 4, hydrants 24 |
| `mdimap` | parcel points 737, assessment (CAMA) building 772, core 754, sub-area 1462, computer-generated footprints 28, road centrelines 20, historic inventory 61 |
| `osm` | Overpass query and all nodes, ways and relations in the box |

Owner, mailing, sale, value and contact fields were deliberately not requested from the property layers.

## 3. Sources and terms

"Use" below is a reading of the quoted terms, not legal advice (DEDUCED).

### 3.1 USGS 3DEP (elevation and lidar)

- Search: <https://tnmaccess.nationalmap.gov/api/v1/products>
- Point cloud: <https://rockyweb.usgs.gov/vdelivery/Datasets/Staged/Elevation/LPC/Projects/MD_4County_D24/MD_4County_2_D24/LAZ/USGS_LPC_MD_4County_D24_18suj620490.laz>
- DEM: <https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/1m/Projects/MD_4County_D24/TIFF/USGS_1M_18_x36y435_MD_4County_D24.tif>
- Terms, tile metadata (PUBLISHED): "Acknowledgement of the originating agencies would be appreciated in products
  derived from these data. Any user who modifies the data is obligated to describe the types of modifications they
  perform." It also forbids misrepresenting the data or implying USGS endorsement, and gives no warranty. USGS data
  are generally US public domain; that statement comes from general knowledge, was not re-fetched here, and should
  be confirmed before a terms record is written.
- Use: yes, with credit and a description of changes.
- Lidar (LOCAL-MEASURED): LAS 1.4, point format 6, NAD83(2011) / UTM 18N (EPSG:6347) with NAVD88 heights
  (Geoid18). In the box: 2,643,275 points, 10.0 per m2. Flown December 2024 (metadata 17 to 30 December), so trees
  are bare. Classes: unclassified 1,840,111, ground 713,336, water 53,446, noise 34,963, ignored ground 1,419.
  **There is no building class.**
- DEM (LOCAL-MEASURED): 1 m, EPSG:26918, ground in the box -0.30 to 4.89 m, mean 2.10 m, no gaps.
- Older alternatives, not downloaded: 2014 Sandy supplement (DEM 117 MB, LAZ 64 MB), 2008 Baltimore LAZ (26 and
  51 MB), MD_Central_Processing_D24 DEM (54 MB).

### 3.2 Maryland iMAP (State of Maryland)

- Services under <https://mdgeodata.md.gov/imap/rest/services> and <https://mdgeodata.md.gov/imagery/rest/services>.
- Imagery used: <https://mdgeodata.md.gov/imagery/rest/services/ThreeInch/MD_ThreeInchImagery/ImageServer>, native
  0.0762 m. The service says 2025 is the Western Shore year, so Baltimore imagery is 2025 (DEDUCED). Leaf-off.
- Data used: `PlanningCadastre/MD_PropertyData`, `MD_ComputerAssistedMassAppraisal`, `MD_BuildingFootprints`,
  `Transportation/MD_RoadCenterlines`, `Historic/MD_InventoryHistoricProperties`.
- Terms, item licence (PUBLISHED): 'The Spatial Data, and the information therein, (collectively the "Data") is
  provided "as is" without warranty of any kind ... The Data can be freely distributed as long as the metadata entry
  is not modified or deleted. Any data derived from the Data must acknowledge the State of Maryland in the
  metadata.'
- Use: appears to allow use, redistribution and derivatives with that acknowledgement. It is a custom licence, so it
  needs a reviewed terms record.
- Also available, not downloaded: six-inch imagery 2023 to 2025, NAIP, a Baltimore City 1 m DEM from 2014.
- The state's footprints are Microsoft computer-generated and described as "not considered accurate enough". Only
  28 fall in the box.

### 3.3 City of Baltimore

- Servers used: <https://baltegis.baltimorecity.gov/mapping/rest/services> and the city's ArcGIS Online organisation
  <https://services1.arcgis.com/UWYHeuuJISiGmgXx/arcgis/rest/services>. Several other city GIS host names timed out.
- Terms, City Code art. 1 section 9-8(b) (<https://codes.baltimorecity.gov/us/md/cities/baltimore/code/1/9-8>,
  PUBLISHED): "Datasets published on the Open Data Portal shall be available to the public on an open license basis,
  with no restrictions on copying, publishing, further distributing, modifying, or using the data for any
  non-commercial or commercial purpose." The Real Property item also states CC BY 3.0 Unported.
- Listed on the portal, so use looks allowed: Edge of Pavement, Buildings Footprint, Real Property, Street
  Centerline, Vegetated Area, Tree Inventory (web app). A 2013 OpenStreetMap mailing-list thread questioned the
  terms of that time.
- Trees (the downloaded layer), parking meters, signals, hydrants and the historic-district layer state no licence.
  **Insufficient evidence: private evaluation only.**
- Not downloaded, no stated licence and not on the portal (some derive from commercial Cyclomedia street imagery):
  sidewalk slices (4701 in the box, with width), streetlights (285 and 380), a 2026 tree inventory view (556),
  real-property CAMA (1119), land-use footprints (593).
- Pavement edges: last update 2011 per the item. Subtypes in the box: paved road 73, parking 35, intersection 32,
  driveway 14, alley 1. The material field is blank.
- Building footprints: "has not been fully reviewed and updated since 2010"; only 104 polygons here. Prefer OSM.
- No curb, street-sign, utility-pole or paving-material dataset was found.

### 3.4 OpenStreetMap

ODbL 1.0, "(c) OpenStreetMap contributors". Use: yes, with attribution and share-alike on derived databases.
LOCAL-MEASURED in the box:

- 700 buildings; `building:levels` on 162, `height` on none, `roof:shape` on 18, material on 3.
- Surfaces: Thames Street all 6 ways `sett`; South Broadway 6 asphalt and 4 sett; Fell Street sett; South Ann,
  South Bond and Lancaster mixed. Some widths are feet-and-inches strings such as `21'8"`.
- Points: 72 crossings, 47 street lamps, 23 bollards, 82 kerb nodes, 18 benches, 25 bicycle parkings, 24 trees.
  No power objects.

### 3.5 Property attributes (what facades can use)

LOCAL-MEASURED:

- CAMA buildings: centre unit 258, end unit 96, mixed residential and retail 81, garden condo 73. Style strings
  encode storeys (for example 3-story and 2.5-story townhouse).
- Construction year (664 records): earliest 1765, 10th percentile 1810, median 1920, 90th percentile 2004. Spikes
  at 1900 and 1920 may be assessor placeholders (HYPOTHESIS).
- Parcel points (737): year on 609, style on 653, storeys on only 171, construction on 374 (brick 298, frame 49,
  stucco 7, siding 5). Use descriptions include 81 "retail with apartment upstairs". Width and depth fields exist.

### 3.6 Street photos

Mapillary images are CC BY-SA 4.0 and need the user's own token. None were fetched and no token or env file was
read. Coverage here is unknown. `tools/acquire/mapillary_fetch.py` takes a route polyline rather than a box; a
route along Thames Street and Broadway was derived from OSM into the data root. Command, run from the repository
root with `<data>` replaced; the token is typed at a hidden prompt:

```
python3 -I tools/acquire/mapillary_fetch.py --route <data>/derived/fellspoint_2026-12-08/route_lonlat.json \
    --out <data>/raw/mapillary_fellspoint_2026-12-08 --within-m 30
```

Add `--max-images` to change the default cap of 1500. The tool's thinning grid uses a 52 degree north reference, so
cells are slightly stretched at Baltimore's latitude (DEDUCED).

## 4. How the place is built

PUBLISHED unless labelled otherwise.

**Buildings.** City preservation commission (CHAP, <https://www.baltimorecity.gov/chap/historic-districts/maps/fells-point>):
rowhousing from the eighteenth to the early twentieth century; "many 2 1/2 and 3 1/2 story gabled roof houses with
dormers"; the earliest houses in Flemish bond brick; "immense brick" warehouses on the waterfront. The Maryland
inventory district (B-3714, listed 1969) runs from about 1763 to the late nineteenth century.

- Brick (Baltimore Heritage, <https://baltimoreheritage.org/resources/anatomy-of-a-rowhouse/>): before the 1850s
  porous "salmon" brick, often painted; from the 1850s pressed brick with white-striped joints; around 1890 narrow
  yellow-brown Roman brick. White marble steps standard in the nineteenth century, concrete or stone after the
  1920s; transoms over doors; stone lintels.
- Italianate houses from the 1850s: two or three storeys, flat roof, raised marble basement, carved wood cornice
  (<https://baltimoreheritage.org/bbotw-italianate-rowhouse/>, read as a search summary). In neighbouring Upper
  Fells Point such cornices were added in the 1870s to 1890s to older gabled houses
  (<https://apps.mht.maryland.gov/Medusa/PDF/BaltimoreCity/B-5123.pdf>).
- City design guidelines
  (<https://s3.amazonaws.com/baltimorecity.gov.if-us-east-1/s3fs-public/2025-03/chap_design_guidelines_2022.07.06_apa_version_opt.pdf>):
  brick is most common; white Cockeysville marble steps; Seneca red sandstone for lintels, sills and wall caps; wood
  shutters, cornices and window hoods; painted Formstone permissible; dormers; half-round gutters; storefront
  cornices, awnings and transom signs.
- Formstone, a simulated-stone stucco, was patented in Baltimore in 1937 (<https://en.wikipedia.org/wiki/Formstone>,
  search summary).
- Roofs seen from the air (LOCAL-MEASURED): flat roofs dominate (white, grey, black) with plant and roof decks; a
  few green standing-seam metal roofs; the long Recreation Pier building.

**Streets.**

- Guidelines section 4.2: preserve "historic paving such as granite curbs, Belgian block, and brick sidewalk and
  roadway paving".
- Broadway Square is brick with grey stone trim, adjacent streets are Belgian block, some old rail tracks were kept,
  and lamp posts carry four-sided eighteenth-century-style lanterns (Baltimore Sun, 2017,
  <https://baltimoresun.com/maryland/baltimore-city/bs-md-ci-kelly-column-fells-20171108-story.html>).
- Belgian block replaced asphalt in a 1985 restoration (<https://en.wikipedia.org/wiki/Fells_Point>, search summary).
  Thames Street blocks have had asphalt patches and later block repairs
  (<https://www.wmar2news.com/news/region/baltimore-city/unacceptable-destruction-of-historic-thames-street-in-fells-point-preservation-society-says>,
  undated).
- From the 2025 imagery (LOCAL-MEASURED): grey block carriageway on Thames Street and around the square; rail
  tracks curving along Thames; red brick sidewalks with square tree wells; perpendicular and angled parking in
  block-paved bays; brick square with a pyramid-roofed pavilion; timber and floating docks.

**Wires and poles.** A 2021 testimony describes tangled abandoned wires in Upper Fells Point alleys
(<https://mgaleg.maryland.gov/cmte_testimony/2021/fin/1Et8vAskVFyLIhDh92pDsBke-93vMueU4.pdf>, search summary).
**Insufficient evidence** about poles and wires on the main streets, kerb heights, how common shutters or painted
screens are, and individual shopfronts. Street photos would settle these.

## 5. What the generators cannot express yet

From reading and searching `compiler/adapters/beamng/facade.py` and `facade_tex.py` (LOCAL-MEASURED):

| Feature | State |
|---|---|
| Shutters, dormers, chimneys | absent |
| Marble stoop with several risers, raised basement, cellar windows and hatches, iron rails | only a 3 cm door step |
| Bracketed Italianate cornice | plain projecting band |
| Flat or jack arches, window hoods | round and segmental arches, sills and lintels only |
| Door transom light | window frames have transoms and arched openings a fanlight; a rectangular transom over a door is absent |
| Flemish bond | procedural brick is running bond only; a supplied brick texture could differ |
| Painted brick, white-striped joints, Formstone | wall types are brick colours, render, concrete, glass; no Formstone |
| Slate, standing-seam metal | pitched roofs get one roof-tile material |
| Shopfronts of this kind (projecting bay, cornice, transom signs) | four generic shop textures and awnings |
| Style set | `temperate_brick` (calibrated on north-west European photos) and `rendered` only |
| Granite sett and brick paving | no such ground material in `compiler/real/materials.py` |
| Heritage lantern posts, utility poles and wires | absent (tram wires come only from Dutch data) |

Dormers and gables also depend on roof geometry, which the facade generator takes from the release.

## 6. What the compiler needs

Today (LOCAL-MEASURED, reading code):

- Region specs in `compiler/real/regions/` list a bounding box, input files with `source_id` and `kind`, and
  parameters. Rotterdam (`rotterdam_slice1*.json`) takes AHN4, Dutch BGT layers, NWB roads and 3D BAG. Bergen
  (`bergen_slice1.json`) takes DTM, optional DSM, three NVDB layers and OSM.
- `pipeline_real.py` accepts only profiles `nl` and `no`. `geodesy.py` has only Dutch and Norwegian conversion
  profiles, and its frame record hard-codes the ETRS89 datum.
- Every input needs a provenance sidecar and a record in `compiler/terms/registry.json`; the DTM must already be
  cropped to the box corner with a matching EPSG.
- Generic already: the OSM loader, sea polygon, facade observation hook, furniture georeferencing, lidar loading.
- Netherlands- or Norway-specific: `scene.py` (BGT), `scene_no.py` (requires NVDB), `adapters/beamng/ortho.py` (RD
  New), `route.py` (NWB road ids), Rotterdam defaults in `run.py`, `appearance_rdam.py`.

Smallest change set (proposal, DEDUCED):

1. Geodesy profile for NAD83(2011) UTM 18N (EPSG:6347) with NAVD88 through a pinned GEOID18 grid (not downloaded;
   name and checksum to be verified), and a frame record that does not say ETRS89. Treating NAD83 as WGS 84, as the
   code does for ETRS89, would shift OSM data by roughly 1 to 2 m (ESTIMATE): decide and record this.
2. A country-neutral region profile and an OSM plus DTM scene builder (from `scene_no`, without NVDB), with road
   surface from OSM widths or, better, the city pavement polygons.
3. DTM crop, provenance sidecars, terms records for USGS, MD iMAP, the city and OSM. The existing licence marks
   would class the Maryland and city-code terms as private until reviewed.
4. Parcel and CAMA records converted to facade observations (storeys, year, use, brick or frame).
5. Route keyed on OSM way ids.
6. Granite-sett and brick-paving materials.

Later, for likeness: general orthophoto support; finding building points in lidar (unclassified returns inside
footprints, since there is no building class); splitting merged footprints per house; the facade items in section 5;
harbour water level as a region parameter. This follows decision AC: none of steps 1, 2, 5 or 6 should require a
United States source.

## 7. Open questions

- Is the 2011 pavement layer still right on the streets chosen? Compare with the 2025 imagery before relying on it.
- Terms for the unlicensed city layers, and whether to ask the city (would need user approval).
- Mapillary coverage.
