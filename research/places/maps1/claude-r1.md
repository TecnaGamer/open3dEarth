# RESEARCH REPORT: Where Apple, Google and Bing get map data, and which open sources Open3DEarth can use

- Task: MAPS-1 (round 1, researcher A)   Workstream: places / data sources   Author model: Claude Opus 5.5   Date: 2026-12-09
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Method: web pages and catalogue metadata only, all read on 2026-12-09. No data downloaded, no accounts, no contact.
  One licence PDF (Copernicus DEM GLO-30, 111 KB) was saved by the fetch tool and its text extracted locally to quote it.
- "PUBLISHED (page)" means the quoted page was fetched and read. "PUBLISHED (search excerpt)" means the text came from a
  search-result summary and the page itself was not read; treat those as weaker. Quotes are as returned by the fetch tool,
  which can truncate. Not legal advice; uncertain readings are flagged.
- "In project" column: **Y** = named in research/places/DATA_SOURCES.md, docs/DATA_AVAILABILITY.md, docs/DATA_LICENSING.md
  or compiler/terms/registry.json; **r** = only mentioned in older research reports (research/reports, research/external);
  **N** = not found in the repo (grep, 2026-12-09).
- Class: **A** any use incl. commercial and redistribution, no conditions beyond an optional or notice-only credit;
  **B** attribution (B-attr) or share-alike (B-SA) conditions that still allow the main world; **C** non-commercial,
  no-derivatives or research-only (separate list); **D** unclear.

## 1. Executive summary

1. The big three are assemblers. Their attribution pages credit national mapping agencies, OSM (Apple), commercial imagers
   (Maxar/Vantor, Airbus/CNES, Planet, Vexcel, Getmapping, Bluesky and others), global open elevation (SRTM, GEBCO) and
   business-listing vendors. What they own is fleets (Street View, Look Around, Apple vans with lidar), probe data from
   phones, and the photogrammetry pipeline that turns aerial imagery into 3D meshes. PUBLISHED (attribution pages, company blogs).
2. Almost every base layer has an open global floor usable by the main world: OSM/Overture (B-SA), Copernicus GLO-30 (B-attr),
   ESA WorldCover and Dynamic World (B-attr), Microsoft and Google building footprints (A / B-attr), Meta and ETH canopy
   height (B-attr), GEBCO (A), CC0 textures (A).
3. The open ceiling is set by national agencies. The EU High-Value Datasets regulation requires CC0 or CC BY 4.0 for
   designated public geodata, and France (LiDAR HD, 10 pulses/m²), England (1 m lidar), Switzerland, Finland, Sweden,
   Spain, the Netherlands, German states, Japan (PLATEAU), New Zealand and Canada publish lidar, orthos or 3D models openly.
4. No open equivalent exists at planetary scale for: sub-metre recent satellite imagery, oblique imagery, fleet-grade
   street-level imagery, textured photogrammetry meshes, traffic/probe data, indoor maps, and rich POI data with reviews.
5. **New risk for data already held:** Mapillary's Terms of Use (effective 15 Feb 2024, read today) restrict commercial use
   to listed purposes (s.12) and prohibit unapproved data mining or bulk extraction (s.5), on top of CC BY-SA for imagery.
   Class D for the main world until resolved. This adds operative text to the R-014b finding, which could not read the terms.
6. Microsoft's Global ML Building Footprints README now states CDLA Permissive 2.0, not ODbL; Overture still lists it as
   ODbL. Google's Photorealistic 3D Tiles forbid caching and offline use, so they are not a source.
7. Top additions (not yet in project): IGN France LiDAR HD + BD ORTHO, Microsoft global footprints with heights, ESA
   WorldCover, Meta/ETH canopy height, Google Open Buildings 2.5D, German state LoD2, EA England lidar, CC0 texture libraries.

## 2. Requirements and problem IDs

- Owner requirement (BRIEF): main world uses only data that allows any use, including commercial use, derivative works and
  redistribution of compiled output; silence on commercial use counts as usable (decision 2026-12-09); an explicit
  restriction excludes. Non-commercial and share-alike-restricted sources listed separately.
- Decision AC (docs/DATA_AVAILABILITY.md): per-layer ladders whose bottom rung needs only near-global data. This report
  supplies candidate rungs per layer and region.
- Open project item carried over: ODbL treatment of compiled 3D packages (registry `org.osm`, decision_status OPEN). Every
  B-SA source below (OSM, Overture, Panoramax, KartaView) depends on that decision.

## 3. Existing research and implementations: where the big three get their data

### 3.1 Apple Maps

| Layer | Supplier(s) | How known | Label + URL |
|---|---|---|---|
| Base map (roads, buildings) | Own data since the 2018 rebuild: vans with "eight high-resolution cameras, four lidar arrays, GPS", satellite imagery, iPhone probe data, human editors | Credible reporting of Apple interviews (TechCrunch, Engadget); US rebuild done Jan 2020 | PUBLISHED (search excerpt) <https://techcrunch.com/2018/06/29/apple-is-rebuilding-maps-from-the-ground-up/>, <https://www.engadget.com/2020-01-30-apple-is-officially-done-rebuilding-its-maps-in-the-us.html> |
| Base map, open and government inputs | "OpenStreetMap contributors" (ODbL); Kartverket; Geoscape Australia; LINZ (CC BY 3.0 NZ); "Ordnance Survey" (OGL v3.0); Government of Ireland; GSI Japan; INEGI; IGN France; swisstopo; NRCan CanVec (OGL-Canada); US Census TIGER/Line; USGS; "Esri U.S. Federal Datasets" (CC BY 4.0); NYC Open Data; Vejdirektoratet | Apple attribution page, "Rev. 11/12/2026" | PUBLISHED (page) <https://gspe21-ssl.ls.apple.com/html/attribution.html> |
| Satellite/aerial imagery | "Map data © Maxar Technologies, Inc."; "MDA Information Systems, Inc." | Attribution strings only; layer not stated | PUBLISHED (page) same URL; assignment to imagery is DEDUCED |
| Elevation | "© DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2017" (WorldDEM/TanDEM-X wording); "Map data © 2012 Intermap"; "CGIAR-CSI SRTM"; GEBCO 2019; NGA VMAP0; NASA, NOAA NGDC | Attribution strings | PUBLISHED (page); WorldDEM and Intermap as elevation is DEDUCED from the credit wording |
| Street-level (Look Around) | Own vehicle surveys and pedestrian backpack surveys; faces and plates blurred | Apple Image Collection pages | PUBLISHED (search excerpt) <https://maps.apple.com/imagecollection/locations> |
| 3D buildings / Flyover meshes | Not established this round | none read | insufficient evidence |
| Places | Foursquare, Tripadvisor, Booking.com, Yelp, Yext, Factual, Localeze, Yell, PagesJaunes, Tabelog, Dianping, Instacart and others | Attribution page | PUBLISHED (page) |
| Traffic, transit, weather | One Network USA, TripService B.V., Haas Alert; Moovit, Swiftly, agency feeds (TfL, 511.org, Trafiklab, Digitransit); NWS/NOAA, Met Office/ECMWF, BreezoMeter | Attribution page | PUBLISHED (page) |
| Indoor | not checked | | insufficient evidence |

Note: an OSM community thread argues Apple's OSM attribution is hidden behind a click (one community view, not a finding).
<https://community.openstreetmap.org/t/apple-maps-not-giving-correct-attribution/124773/1> PUBLISHED (search excerpt).

### 3.2 Google Maps / Google Earth

| Layer | Supplier(s) | How known | Label + URL |
|---|---|---|---|
| Base map | "more than 1,000 third-party sources", for example USGS and INEGI, plus municipalities, NGOs, developers; Street View and satellite imagery; ML ("map as many buildings in one year as in the previous ten"); user feedback via Local Guides | Google blog, 22 Jul 2019 | PUBLISHED (page) <https://blog.google/products-and-platforms/products/maps/google-maps-101-how-we-map-world/> |
| Base map, per country | e.g. Germany "© Vermessungsverwaltungen der Bundesländer und Bundesamt für Kartographie und Geodäsie"; UK Ordnance Survey and Royal Mail; NL PDOK geocodes, CBS, NDW; US Census Bureau, USGS, USDA Forest Service, NPS, US DOT; Australia Geoscape, state portals; many city open-data portals. OSM not seen in the parts read (about 300 of 314 thousand characters). | Google legal notices page | PUBLISHED (page) <https://www.google.com/help/legalnotices_maps/> |
| Satellite imagery | "© CNES / Airbus", "© Airbus", "© DigitalGlobe", "© Planet.com", "Landsat / Copernicus", "USGS/PGC", "© MDA EarthSat", "© TerraMetrics", "NSPO FORMOSAT-2" | Attribution strings | PUBLISHED (page) same URL; layer assignment DEDUCED |
| Aerial imagery | US "© 2023 Vexcel Imaging US, Inc", "© Sanborn", "Texas Orthoimagery Program"; UK "Getmapping plc", "Bluesky", "Infoterra Ltd & COWI A/S"; DE "© AeroWest", "© GeoContent, GeoFly", "© CyberCity AG / LGV Hamburg"; "© European Space Imaging"; NL/BE "© Aerodata"; AU "Aerometrex"; CA "Aero-Photo", "XEOS Imaging"; JP "Digital Earth Technology" | Attribution strings | PUBLISHED (page) same URL; aerial/satellite split DEDUCED from company names |
| Street-level | Own Street View cars ("nine cameras" plus lidar) and the Trekker backpack; user-contributed imagery credited to the contributor | Google pages | PUBLISHED (page) <https://www.google.com/streetview/how-it-works/>, <https://blog.google/products/maps/google-maps-101-how-imagery-powers-our-map/> |
| 3D meshes | Photogrammetry aligning "Street View, aerial, and satellite imagery, along with authoritative datasets"; Photorealistic 3D Tiles use "the same 3D map source as Google Earth", 49+ countries | Google Maps Platform blog/product page | PUBLISHED (search excerpt) <https://mapsplatform.google.com/maps-products/map-tiles> |
| Elevation/bathymetry | "GEBCO", "IBCAO", "Data IBCSO", "Data SIO", "NOAA", "Data USGS", "Data SOEST/UHM" | Attribution strings | PUBLISHED (page) legal notices |
| Land cover | "Copernicus Global Land Cover" | Attribution string | PUBLISHED (page) legal notices |
| Traffic, indoor | not checked this round | | insufficient evidence |
| Open outputs Google publishes | Open Buildings (CC BY 4.0 or ODbL), Open Buildings 2.5D Temporal, Dynamic World (CC BY 4.0) | Google dataset pages | see section 3.6 tables |

Google's 3D tiles cannot be compiled offline: its policy says apps must not "pre-fetch, index, store, or cache" content
except as allowed, and lists "offline uses, including for image analysis, object detection, and geodata extraction" as
prohibited. PUBLISHED (search excerpt) <https://developers.google.com/maps/documentation/tile/policies>. Class C (not open).

### 3.3 Bing Maps (Microsoft)

| Layer | Supplier(s) | How known | Label + URL |
|---|---|---|---|
| Base map | TomTom since June 2020 | Wikipedia (secondary) | PUBLISHED (search excerpt) <https://en.wikipedia.org/wiki/Bing_Maps> |
| Imagery | "Bing Maps imagery including Maxar and Airbus between 2014 and 2021"; intro names "Maxar, Airbus, and IGN France imagery"; updates cite Vexcel imagery 2020-2025 | Microsoft's own building-footprint README (primary, but about the imagery used for footprints) | PUBLISHED (page) <https://github.com/microsoft/GlobalMLBuildingFootprints> |
| Imagery (older) | USGS ortho for the US, Earthstar Geographics, DigitalGlobe | Cached supplier page (the live page returned 403) | PUBLISHED (search excerpt) <https://bingexplore.azurewebsites.net/bing-data-suppliers/en/> |
| Own collection | In 2012 Bing left imagery collection and relies on licensing for 3D, aerial and Streetside; assets later sold to Uber | Search Engine Land | PUBLISHED (search excerpt) <https://searchengineland.com/bing-pares-its-mapping-image-operations-sells-some-assets-to-uber-224194> |
| Street-level (Streetside), oblique (Bird's Eye) | Streetside imagery from Vexcel (OSM forum); Streetside removed from bing.com in 2025 (Wikipedia, citation needed); Azure Maps "does not currently support" Streetside or Bird's Eye | Mixed; Microsoft docs on the Azure point | PUBLISHED (search excerpt) <https://community.openstreetmap.org/t/bing-streetside-discontinued/137189> |
| Elevation, 3D, places, traffic | not established this round | | insufficient evidence |
| Open outputs Microsoft publishes | Global ML Building Footprints (CDLA Permissive 2.0, from Bing imagery) | README | PUBLISHED (page) |

### 3.4 Context providers (brief)

- **TomTom Orbis**: Overture open base map, OSM "selectively", TomTom proprietary data (address points, speed limits).
  PUBLISHED (search excerpt) <https://docs.tomtom.com/tomtom-orbis-maps/documentation/introduction>.
- **Esri World Imagery**: Vantor (Maxar's name in the July 2026 Esri blog) Vivid mosaic 30 cm, up to 15 cm; Earthstar
  Geographics medium resolution; Community Maps aerial imagery 3-30 cm; partners Nearmap, Airbus. PUBLISHED (search
  excerpt) <https://www.esri.com/arcgis-blog/products/arcgis-living-atlas/imagery/whats-new-in-world-imagery-july-2026>.
  Maxar-to-Vantor renaming: insufficient evidence beyond that excerpt.
- HERE, Mapbox, Yandex, Baidu: not researched this round. Insufficient evidence.

### 3.5 Stated by the company vs inferred

Stated by the company: Google's source categories, Street View hardware, photogrammetry method; Apple's survey programme
(Image Collection pages); Microsoft's imagery vendors for footprints; Google tiles caching ban. Inferred from attribution
strings: which credited firm supplies which layer (satellite vs aerial vs elevation), and every per-country supplier. Credible
reporting only: Apple vans with lidar and probe data, Bing's TomTom switch and Streetside removal.

### 3.6 Upstream and other open sources, one table per layer

Columns: source | publisher | coverage | resolution | licence (quoted) | class | access | in project | evidence label + URL.

#### 3.6.1 Base map vector (roads, buildings, POIs, addresses)

| Source | Publisher | Coverage | Resolution | Licence (quoted) | Class | Access | In project | Evidence |
|---|---|---|---|---|---|---|---|---|
| OpenStreetMap | OSMF / contributors | global | vector | "OpenStreetMap is open data, licensed under the Open Data Commons Open Database License (ODbL)"; "If you alter or build upon our data, you may distribute the result only under the same license." | B-SA (ODbL; project decision open) | planet dumps, extracts | Y | PUBLISHED (page) <https://www.openstreetmap.org/copyright> |
| Overture Maps (transportation, base, buildings, divisions) | Overture Maps Foundation | global | vector (GeoParquet) | theme licence "ODbL"; credit "© OpenStreetMap contributors, Overture Maps Foundation" | B-SA | cloud Parquet | Y | PUBLISHED (page) <https://docs.overturemaps.org/attribution/> |
| Overture places | Overture (Meta, Microsoft, Foursquare, AllThePlaces, others) | global | points | per source: "Available under CDLA Permissive 2.0"; Foursquare "Available under Apache 2.0"; AllThePlaces CC0 | B-attr | cloud Parquet | Y (mentioned, "not needed") | PUBLISHED (page) same URL |
| Overture addresses | per country source, many "Distributed by OpenAddresses" | ~dozens of countries | points | "All carry permissive open licenses. Some have special terms or require attribution." | D per source (mostly B-attr) | cloud Parquet | Y (mentioned) | PUBLISHED (page) same URL |
| OpenAddresses | OpenAddresses project | many countries | points | "All data is openly licensed." "Most sources only require attribution." | D per source | bulk download | N | PUBLISHED (page) <https://openaddresses.io/> |
| Foursquare OS Places | Foursquare Labs | global, 100M+ POIs | points | Apache 2.0, "Copyright 2024 Foursquare Labs, Inc."; docs carry a non-commercial categories table | B-attr, records in non-commercial categories D | gated Hugging Face, other channels | N | PUBLISHED (search excerpt) <https://docs.foursquare.com/data-products/docs/fsq-places-open-source> |
| US Census TIGER/Line, USGS National Map | US federal | US | vector | USGS: "Most U.S. Geological Survey (USGS) information resides in the Public Domain and may be used without restriction." | A | bulk | Y (TNM) / TIGER N | PUBLISHED (page) <https://www.usgs.gov/information-policies-and-instructions/crediting-usgs> (TIGER public domain DEDUCED as a federal work, not read) |
| IGN France BD TOPO | IGN | France | vector 3D | Licence Ouverte Etalab 2.0 since 1 Jan 2021 | B-attr | geoservices / cartes.gouv.fr | r | PUBLISHED (search excerpt) <https://www.solutions-numeriques.com/lign-rend-libres-et-gratuites-toutes-ses-donnees-publiques-au-1er-janvier> |
| swissTLM3D and other swisstopo OGD | swisstopo | Switzerland | vector 3D | "may be used, distributed and made accessible", "enriched and processed", "used commercially"; "A reference to the source is mandatory" ("©swisstopo") | B-attr | download, services | r | PUBLISHED (page) <https://www.swisstopo.admin.ch/en/terms-of-use-free-geodata-and-geoservices> |
| NLS Finland topographic database | Maanmittauslaitos | Finland | vector | "Open data by National Land Survey of Finland is licensed under a Creative Commons Attribution 4.0 International License." Credit names licensor, dataset and delivery date | B-attr | download | r | PUBLISHED (page) <https://www.maanmittauslaitos.fi/en/opendata-licence-cc40> |
| Lantmäteriet open data | Lantmäteriet | Sweden | vector, raster | "Our open spatial data is available under the open data license Creative Commons, CC0." | A (per product; see 6) | Geotorget | N | PUBLISHED (page) <https://lantmateriet.se/en/geodata/our-products/open-data> |
| GeoDanmark / Dataforsyningen | Klimadatastyrelsen | Denmark | vector, raster | "Vilkår for brug af frie geografiske data" (2022): credit and pass terms on | B-attr (terms not read today) | Dataforsyningen | r | PUBLISHED (search excerpt) <https://www.SDFE.dk/Media/638052180760639799/> |
| GSI Japan (基盤地図情報 etc.) | 国土地理院 | Japan | vector, DEM | PDL1.0 applies; source with page URL; processing must be stated; CC BY 4.0 compatibility stated in GSI terms | B-attr; surveying-law caveat D | web tiles, download | r | PUBLISHED (search excerpt) <https://www.gsi.go.jp/kikakuchousei/kikakuchousei40182.html> |
| INEGI | INEGI | Mexico | vector, DEM, lidar 5 m | "Términos de Libre Uso": copy, distribute, adapt; credit "Fuente: INEGI" | B-attr | download | N | PUBLISHED (search excerpt) <https://www.inegi.org.mx/inegi/terminos.html> |
| IBGE | IBGE | Brazil | vector | product terms vary; BC250 under a use agreement limited to work projects | D | download | N | PUBLISHED (search excerpt) <https://geoftp.ibge.gov.br/cartas_e_mapas/bases_cartograficas_continuas/bc250/versao2019/informacoes_tecnicas/BC250_termo_uso_2019.pdf> |
| BGT, NWB (NL) | PDOK | Netherlands | vector | CC0 | A | OGC API | Y | registry `nl.bgt`, `nl.nwb-wegen` |
| NVDB, N50 (NO) | Statens vegvesen, Kartverket | Norway | vector | NLOD 2.0, CC BY 4.0 | B-attr | API | Y | registry `no.nvdb` |

EU context: Regulation (EU) 2023/138 Art. 4(3) requires high-value datasets to be available under CC0, "or alternatively
under CC BY 4.0, or any equivalent or less restrictive open licence"; geospatial annex includes administrative units,
geographical names, addresses, buildings, cadastral parcels; the fetch reported elevation, orthoimagery and hydrography under
the Earth-observation section and transport networks under mobility. Applies from 9 June 2024 (DEDUCED from Art. 6).
PUBLISHED (page) <https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32023R0138>. Implementation is uneven
(data.europa.eu, search excerpt). DEDUCED: EU national agency data designated under the HVD should be class A or B-attr.

#### 3.6.2 Buildings: footprints, heights, 3D city models

| Source | Publisher | Coverage | Resolution | Licence (quoted) | Class | Access | In project | Evidence |
|---|---|---|---|---|---|---|---|---|
| Global ML Building Footprints | Microsoft | 1.4B buildings, "30,108 tiles across 225 regions" (2026-11-12 update) | polygons; heights for some buildings ("estimated using imagery paired with height measurements") | "This data is licensed by Microsoft under the CDLA Permissive 2.0." | A (CDLA-P-2.0: keep licence text with raw data; results unrestricted per that licence, not re-read today) | GitHub links, tiles | N (US repo is Y, ODbL) | PUBLISHED (page) <https://raw.githubusercontent.com/microsoft/GlobalMLBuildingFootprints/main/README.md>; conflict: Overture lists it as ODbL |
| Google Open Buildings v3 | Google Research | Africa, South/South-East Asia, Latin America, Caribbean; 1.8B detections | polygons, no heights | "The data is shared under the Creative Commons Attribution (CC BY-4.0) license"; "you can pick which of the two licenses you prefer" (CC BY 4.0 or ODbL) | B-attr | GCS, Earth Engine | Y (as "not US") | PUBLISHED (page) <https://sites.research.google/gr/open-buildings/> |
| Open Buildings 2.5D Temporal | Google Research | same regions, 2016-2023 annual | raster presence, count, **height** (from Sentinel-2) | CC BY 4.0 or ODbL, user's choice | B-attr | Earth Engine | N | PUBLISHED (search excerpt) <https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_Research_open-buildings-temporal_v1> |
| GlobalBuildingAtlas LoD1 | TUM (zhu-xlab) | global | LoD1 heights | CC BY-NC 4.0 (separate ODbL polygon part) | C | GitHub | Y | DATA_SOURCES.md s.9 |
| 3D BAG | TU Delft / 3DGI | Netherlands | LoD1.2-2.2 | CC BY 4.0 | B-attr | API | Y | registry `nl.3dbag` |
| NRW 3D-Gebäudemodell LoD1/LoD2 | Geobasis NRW | NRW, ~11.6M buildings | LoD2 from airborne lidar + DGM1 | Datenlizenz Deutschland – Zero – 2.0 | A | opengeodata.nrw.de, OGC API | r (DR2 bridge report) | PUBLISHED (search excerpt) <https://ckan.open.nrw.de/nl/dataset/5d9a8abc-dfd0-4dda-b8fa-165cce4d8065>; dl-de/zero text page timed out |
| Bavaria LoD2 and other geobasis data | LDBV | Bavaria | LoD2 CityGML, DOP40, DGM1 | "CC-BY 4.0 bzw. CC-BY ND 4.0" for private and commercial use, per product | B-attr (CC BY) / C (CC BY-ND items) | geodaten.bayern.de/opengeodata | N | PUBLISHED (search excerpt) <https://www.bayern.de/pdf/printpdf.php?id=117544> |
| Other German states (BW, BB, HE, MV, NI, RP, SN, ST, SH, TH), Berlin, Hamburg | state agencies | states | LoD1/LoD2, Berlin mesh | per state, not checked | D until checked | state portals | N | PUBLISHED (page, list only) <https://github.com/OloOcki/awesome-citygml> |
| swissBUILDINGS3D 3.0 | swisstopo | Switzerland (3.0 partial regions per list) | LoD2 | swisstopo OGD terms (above) | B-attr | download | r | PUBLISHED (page) swisstopo terms |
| PLATEAU | MLIT and municipalities | ~210 Japanese municipalities | LoD1-LoD3, some textured | PDL1.0; "本利用ルールは、クリエイティブ・コモンズ・ライセンスの表示4.0 国際ライセンス…と互換性があります"; ODC-BY or ODbL also allowed; some content restricted by "個別法令" (surveying law) | B-attr, with D for survey-law-restricted items | G空間情報センター | r | PUBLISHED (page) <https://www.mlit.go.jp/plateau/site-policy/> |
| Hong Kong 3D Spatial Data | Lands Department / CSDI | whole territory | 3D Tiles, buildings from B1000 map | commercial and non-commercial use free if users "clearly identify the Government and this website as the source" | B-attr (other ToU clauses not read) | CSDI API | N | PUBLISHED (search excerpt) <https://portal.csdi.gov.hk/csdi-webpage/apidoc/3d-spatial-data-api> |
| Poland, Estonia, Vienna, Prague, Helsinki, Luxembourg, NYC, US LoD1 | various | listed | LoD1/LoD2, Helsinki reality mesh | not checked per dataset | D | various | N | PUBLISHED (page, list only) awesome-citygml |
| Esri Community Maps buildings (via Overture) | Esri contributors | patchy | polygons, some heights | "Available under CC BY 4.0" (Overture page) | B-attr | Overture | Y (via Overture) | PUBLISHED (page) Overture attribution |

#### 3.6.3 Satellite and aerial imagery (nadir)

| Source | Publisher | Coverage | Resolution | Licence (quoted) | Class | Access | In project | Evidence |
|---|---|---|---|---|---|---|---|---|
| Sentinel-2 (and -1) | EU Copernicus / ESA | global | 10 m | "free, full and open access"; permits "reproduction; distribution; communication to the public; adaptation, modification and combination"; notice "Contains modified Copernicus Sentinel data [Year]" | B-attr | CDSE, AWS, GEE | Y | PUBLISHED (page) <https://ads.atmosphere.copernicus.eu/licences/ec-sentinel> |
| EOX Sentinel-2 cloudless 2016 | EOX | global | 10 m mosaic | 2016: "licensed under the Creative Commons Attribution 4.0 International License" | B-attr | WMTS, tiles | r | PUBLISHED (search excerpt) <https://cloudless.eox.at/license-non-commercial> |
| EOX Sentinel-2 cloudless 2018-2025 | EOX | global | 10 m | "Creative Commons Attribution-NonCommercial-ShareAlike 4.0" (commercial licence sold) | C | WMTS | r | same |
| Landsat | USGS / NASA | global since 1972 | 30 m (15 m pan) | USGS public domain statement (above) | A (DEDUCED: Landsat-specific page not read) | USGS, AWS | Y | DEDUCED from USGS crediting page |
| NAIP | USDA FSA (via USGS) | contiguous US | 0.3-1 m, 4-band | "Public domain information may be freely distributed or copied, but use of appropriate byline/photo/image credits is requested" (GEE quoting FSA); FSA considered a COTS licence after 2018 | A, flag D for post-2019 years until FSA terms read | TNM, AWS, GEE | Y | PUBLISHED (search excerpt) <https://developers.google.com/earth-engine/datasets/catalog/USDA_NAIP_DOQQ> |
| IGN France BD ORTHO | IGN | France | 20 cm | Licence Ouverte 2.0 (2021 opening) | B-attr | geoservices | r | PUBLISHED (search excerpt) as above |
| PDOK aerial | Beeldmateriaal NL | Netherlands | 8 / 25 cm | CC BY 4.0 | B-attr | WMTS | Y | DATA_LICENSING.md |
| SWISSIMAGE 10 cm | swisstopo | Switzerland | 10 cm | swisstopo OGD terms | B-attr (OSM wiki says swisstopo changed its imagery position for tracing: unverified) | download | r | PUBLISHED (page) swisstopo terms |
| NLS Finland orthophotos | Maanmittauslaitos | Finland | not read | CC BY 4.0 | B-attr | JP2 download | r | PUBLISHED (page) NLS licence |
| Lantmäteriet orthophotos | Lantmäteriet | Sweden | not read | CC0 for open products; a forum report says new HVD datasets get CC BY 4.0 and purpose assessment for personal data | D until per product checked | Geotorget | N | PUBLISHED (page) + forum (search excerpt) |
| PNOA orthophotos | IGN/CNIG Spain | Spain | 15-25 cm (not read) | "CC-BY 4.0", credit "CC-BY 4.0 scne.es [year]" or "ign.es"; derived works "Obra derivada de" | B-attr | CNIG download, WMTS | r | PUBLISHED (search excerpt) <https://www.ign.es/resources/licencia/Condiciones_licenciaUso_IGN.pdf> |
| Bavaria DOP40 | LDBV | Bavaria | 40 cm | CC BY 4.0 | B-attr | opengeodata | N | PUBLISHED (search excerpt) as above |
| LINZ aerial imagery and basemaps | LINZ, councils | 95% of New Zealand | down to 5 cm urban | "licensed by (insert the licensor), for re-use under the Creative Commons Attribution 4.0 International licence"; imagery licensor is the original owner | B-attr | LINZ Data Service, AWS | r | PUBLISHED (search excerpt) <https://www.linz.govt.nz/products-services/data/licensing-and-using-data/attributing-elevation-or-aerial-imagery-data> |
| OpenAerialMap | HOT / OIN contributors | patchy, drone and aerial | cm-level | platform: uploads licensed "CC-BY 4.0"; items can carry other (e.g. NC) licences | B-attr per item; D where metadata conflicts | API | r | PUBLISHED (search excerpt) <https://openaerialmap.org/legal> |
| Maxar Open Data Program | Maxar (Vantor) | disaster areas | ~30-50 cm | "Creative Commons Attribution Non Commercial 4.0" (OSM exception) | C | AWS | N | PUBLISHED (search excerpt) <https://registry.opendata.aws/maxar-open-data/> |
| MD iMAP imagery | Maryland | Maryland | 7.6-15 cm | MD terms; 2023 vendor-restricted | D | services | Y | registry `us.md.imap-imagery-2023` |

#### 3.6.4 Oblique / 45-degree imagery

| Source | Publisher | Coverage | Resolution | Licence (quoted) | Class | Access | In project | Evidence |
|---|---|---|---|---|---|---|---|---|
| none found open at scale in this round | | | | | | | | Bing Bird's Eye unsupported in Azure Maps (search excerpt); Vexcel, EagleView, Nearmap commercial (DATA_SOURCES.md s.3). See research/places/OBLIQUE_SURVEY.md (not re-read). Insufficient evidence of any open national oblique archive. |

#### 3.6.5 Street-level imagery

| Source | Publisher | Coverage | Resolution | Licence (quoted) | Class | Access | In project | Evidence |
|---|---|---|---|---|---|---|---|---|
| Mapillary | Meta | global, crowd | photos, 360 | s.3(b): "Your use of any User Content provided by other users is subject to the Creative Commons Share Alike (CC BY-SA) license"; s.12: "You may use the Mapillary Services only for the following commercial purposes:" (improving products/datasets, client services, anti-reidentification safeguards); s.5 bars "data mining, robots or similar data gathering or extraction methods not approved by Mapillary"; effective 15 Feb 2024 | **D** (CC BY-SA image grant vs contract limits on commercial use and extraction) | API | Y (held) | PUBLISHED (page) <https://www.mapillary.com/terms> |
| Panoramax | Panoramax instances (OSM France, IGN) | growing, FR strong | 360 | CC BY-SA 4.0 per item | B-SA | API | Y | DATA_SOURCES.md s.4 |
| KartaView | Grab | global, crowd | flat photos | CC BY-SA 4.0 | B-SA (terms page not read) | API | Y | PUBLISHED (search excerpt) <https://wiki.openstreetmap.org/wiki/KartaView> |
| Wikimedia Commons | Wikimedia | global | per file | per file (CC0, PD, CC BY, CC BY-SA) | A/B per file | API | Y | DATA_SOURCES.md s.4 |

#### 3.6.6 Terrain, elevation, lidar, bathymetry

| Source | Publisher | Coverage | Resolution | Licence (quoted) | Class | Access | In project | Evidence |
|---|---|---|---|---|---|---|---|---|
| Copernicus DEM GLO-30 / GLO-90 | EU Copernicus / ESA; Airbus WorldDEM | global land | 30 m / 90 m (DSM); abs. vertical "< 4m (90% linear error)" | Art. 4 grants "(a) reproduction; (b) distribution; (c) communication to the General Public; (d) adaptation, modification and combination"; Art. 5 "free of charge"; Art. 6 notice "produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved" plus a no-liability sentence that must pass to subsequent users | B-attr (notice + liability sentence + flow-down) | CDSE, AWS | Y (ladder rung; not in registry) | PUBLISHED (page, PDF text) <https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/DEM/resources/license/License-COPDEM-30.pdf>; release 2024_1 per <https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM> |
| Copernicus EEA-10 | same | Europe | 10 m | "ESA-User license for CCM data", limited user categories | C | restricted | N | PUBLISHED (page) CDSE COP-DEM |
| NASADEM / SRTM | NASA / LP DAAC | 60N-56S | 1 arc-sec (~30 m) | "openly shared, without restriction, in accordance with the EOSDIS Data Use and Citation Guidance" | A | Earthdata (login) | N | PUBLISHED (search excerpt) <https://www.earthdata.nasa.gov/data/catalog/lpcloud-nasadem-hgt-001> |
| FABDEM | Univ. Bristol / Fathom | global | 30 m bare earth | not quoted: Fathom pages read today carry no licence text; search excerpt says commercial licence or free non-commercial | C (DEDUCED) | Fathom | r | PUBLISHED (search excerpt) <https://www.fathom.global/insight/fabdem-download/> |
| FathomDEM | Fathom | global | 30 m | CC BY-NC-SA 4.0 on Zenodo | C | Zenodo | N | PUBLISHED (search excerpt) <https://zenodo.org/records/14511570> |
| USGS 3DEP lidar and DEMs | USGS | US | QL2+ lidar, 1 m DEM | USGS public domain statement | A | TNM, AWS | Y | registry `us.usgs.3dep` |
| NOAA coastal lidar, BlueTopo | NOAA | US coasts | varies | CC BY 1.0 (STAC) / CC0 (excerpt) | B-attr / A | S3 | Y | DATA_SOURCES.md s.1 |
| EA National LIDAR Programme | Environment Agency | all England, 302 blocks, 2017-2023 | 1 m DSM/DTM, LAZ | "Open Government Licence"; "© Environment Agency copyright and/or database right 2022. All rights reserved." | B-attr | Defra download | r | PUBLISHED (page) <https://www.data.gov.uk/dataset/f0db0249-f17b-4036-9e65-309148c97ce4/national-lidar-programme> (OGL text page returned 403) |
| IGN LiDAR HD | IGN | metropolitan France + DROM (not Guiana), target 2026 | "au moins 10 impulsions au m²", 11 classes, LAZ 1 km tiles; MNT/MNS/MNH | "Licence Ouverte / Open Licence version 2.0" | B-attr | cartes.gouv.fr | r | PUBLISHED (page) <https://www.data.gouv.fr/datasets/nuages-de-points-lidar-hd> |
| swissALTI3D, swissSURFACE3D | swisstopo | Switzerland | 0.5-2 m (not read) | swisstopo OGD terms | B-attr | download | r | PUBLISHED (page) swisstopo terms |
| NLS Finland laser 0.5 p | Maanmittauslaitos | Finland | 0.5 pts/m² | CC BY 4.0; the denser 5 p data must not be published "in unmodified form or at a comparable precision level" | B-attr (0.5 p) / C (5 p) | download | r | PUBLISHED (search excerpt) <https://www.maanmittauslaitos.fi/en/node/398> |
| Lantmäteriet elevation and laser | Lantmäteriet | Sweden | 1 m DEM, point cloud | CC0 per forum (not official) | D | Geotorget | N | PUBLISHED (search excerpt) forum |
| Danmarks Højdemodel | Klimadatastyrelsen | Denmark | 0.4 m (not read) | free-data terms (credit) | B-attr (not read today) | Dataforsyningen | r | PUBLISHED (search excerpt) |
| AHN4 / AHN5 | Rijkswaterstaat | Netherlands | 0.5 m | CC0 / CC BY 4.0 | A / B-attr | PDOK | Y | registry |
| Kartverket Høydedata | Kartverket | Norway | 1 m | CC BY 4.0 (conflict noted) | B-attr | WCS | Y | registry |
| PNOA LiDAR, MDT | IGN/CNIG Spain | Spain | 0.5-2 pts/m² (not read) | CC BY 4.0 | B-attr | CNIG | r | PUBLISHED (search excerpt) IGN licence PDF |
| HRDEM (CanElevation) | NRCan | Canada (south lidar, north satellite), growing | 1-2 m DTM/DSM | "Open Government Licence - Canada" | B-attr | STAC, GeoTIFF | r | PUBLISHED (page) <https://open.canada.ca/data/en/dataset/957782bf-847c-4644-a757-e383c0057995> |
| ELVIS | Geoscience Australia + states | Australia | lidar, DEMs | per dataset; ACT lidar CC BY 4.0; Queensland lidar newer than 3 years is paid | D per dataset | ELVIS portal | r | PUBLISHED (search excerpt) <https://www.ga.gov.au/scientific-topics/national-location-information/digital-elevation-data> |
| LINZ elevation | LINZ | most of NZ | 1 m DEM/DSM | CC BY 4.0 (licensor named) | B-attr | LDS, AWS | r | PUBLISHED (search excerpt) LINZ attribution page |
| GSI DEM | 国土地理院 | Japan | 5 m / 10 m | PDL1.0 / CC BY-compatible | B-attr | tiles, download | r | PUBLISHED (search excerpt) GSI terms |
| INEGI LiDAR DEM | INEGI | Mexico (partial) | 5 m | Términos de Libre Uso | B-attr | download | N | PUBLISHED (search excerpt) |
| GEBCO 2026 grid | GEBCO / IHO-IOC | global ocean + land | 15 arc-sec | "The GEBCO Grid is placed in the public domain and may be used free of charge." | A | download | r | PUBLISHED (page) <https://www.gebco.net/data-products/gridded-bathymetry-data> |
| OpenTopography | SDSC / NSF | catalogue of others' lidar | n/a | per dataset | per dataset | API | Y | DATA_SOURCES.md |

#### 3.6.7 Land cover, vegetation, trees

| Source | Publisher | Coverage | Resolution | Licence (quoted) | Class | Access | In project | Evidence |
|---|---|---|---|---|---|---|---|---|
| ESA WorldCover 2020/2021 | ESA | global | 10 m, 11 classes | "provided free of charge, without restriction of use"; full terms CC BY 4.0; credit "© ESA WorldCover project [year] / Contains modified Copernicus Sentinel data ([year]) processed by ESA WorldCover consortium" | B-attr | AWS (no sign), Zenodo, GEE | r | PUBLISHED (page) <https://esa-worldcover.org/en/data-access> |
| Dynamic World | Google, WRI, National Geographic | global, 2015-present | 10 m, per scene | "This dataset is licensed under CC-BY 4.0" with credit to Google/NGS/WRI and "Contains modified Copernicus Sentinel data" | B-attr | Earth Engine only (DEDUCED: export needs a GEE account, not authorised) | r | PUBLISHED (page) <https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_DYNAMICWORLD_V1> |
| Meta/WRI High Resolution Canopy Height | Meta, WRI | global + regional | ~1 m (paper: "Sub-meter") | License "https://creativecommons.org/licenses/by/4.0/" | B-attr | AWS open data | r | PUBLISHED (page) <https://registry.opendata.aws/dataforgood-fb-forests/> |
| ETH global canopy height 2020 | ETH Zürich (Lang et al.) | global | 10 m | "provided free of charge, without restriction of use"; CC BY 4.0 | B-attr | download, GEE | r | PUBLISHED (search excerpt) <https://langnico.github.io/globalcanopyheight> |
| CORINE Land Cover, CLMS layers | EEA / Copernicus Land | Europe | 100 m / 10-20 m | "Users are free to copy, distribute, transmit, and adapt the CLMS data as long as the data source is given credit" (excerpt; primary page returned 503) | B-attr | CLMS portal | N | PUBLISHED (search excerpt) <https://land.copernicus.eu/en/data-policy> |
| NLCD | USGS / MRLC | US | 30 m | USGS public domain (DEDUCED) | A | MRLC | r | DEDUCED |
| City tree inventories | cities | per city | points | per city | D | portals | Y (Baltimore, uncleared) | DATA_SOURCES.md |

#### 3.6.8 Materials and textures

| Source | Publisher | Coverage | Resolution | Licence (quoted) | Class | Access | In project | Evidence |
|---|---|---|---|---|---|---|---|---|
| ambientCG | ambientCG | PBR materials, HDRIs | up to 8K (not read) | "All ambientCG assets are provided under the Creative Commons CC0 1.0 Universal License." "even for commercial purposes, all without asking permission" | A | web download | r | PUBLISHED (page) <https://docs.ambientcg.com/license/> |
| Poly Haven | Poly Haven | textures, HDRIs, models | up to 16K (not read) | "Our assets are all licensed as CC0"; "You can redistribute them … or even in a product you sell." | A | web, API | r | PUBLISHED (page) <https://polyhaven.com/license> |

#### 3.6.9 Traffic, indoor, places with reviews

No open global source found for traffic speeds, probe data or indoor maps. Open POIs: Overture places and Foursquare OS
Places (above), OSM. Insufficient evidence of open review or opening-hours data at scale beyond OSM.

## 4. Candidate approaches

1. **Global-floor-plus-national-ceiling** (DEDUCED): every ladder bottoms out in a global A/B source (GLO-30, WorldCover,
   MS/Google footprints, canopy height, OSM/Overture, CC0 materials) and climbs to national open data where it exists,
   per decision AC.
2. **Commercial-replica approach**: replicate the big three by licensing Maxar/Vantor, Vexcel, TomTom. Excluded: needs
   spending and the licences forbid redistribution of compiled output (DEDUCED from Google tiles policy and EOX/Maxar terms).
3. **Own collection** (the big three's fleets): user-supplied photos and scans (decision AC already lists them). Only route to
   oblique, street-level and mesh quality where no open data exists. Not evaluated here.

## 5. Comparative evaluation (where the open ceiling sits, by layer)

| Layer | Best open global | Best open regional | Big-three level | Gap |
|---|---|---|---|---|
| Terrain | GLO-30 30 m DSM (B) | 0.5-1 m lidar: US, England, France, NL, CH, FI, NO, DK, ES, NZ, CA south, JP 5 m | lidar + photogrammetry | Africa, most of Asia, LatAm: 30 m only |
| Buildings 2D | MS 1.4B + Google 1.8B + OSM | national cadastre / HVD in EU | similar | small |
| Building height / 3D | MS partial heights (A), Open Buildings 2.5D (B, Global South), GBA (C) | LoD2: NL, DE states, CH, JP PLATEAU, PL, EE, HK | textured meshes | textured meshes almost nowhere open |
| Imagery | Sentinel-2 10 m | 5-40 cm orthos: FR, NL, CH, ES, NZ, FI, SE?, US NAIP 0.3-1 m | 15-30 cm global satellite + aerial | **no open sub-metre global imagery** |
| Oblique | none | none found | Bing/Apple/Google 3D | full gap |
| Street-level | Mapillary (D), Panoramax/KartaView (B-SA) | Panoramax France | own fleets, global | coverage and quality gap |
| Land cover | WorldCover 10 m, Dynamic World | CORINE, NLCD | proprietary | small |
| Trees | Meta 1 m, ETH 10 m canopy height | lidar CHM, city inventories | ML from imagery | per-tree species gap |
| Places | Overture/FSQ/OSM | | vendors + reviews | reviews, hours freshness |
| Traffic, indoor | none | some city feeds | probe data | full gap (low relevance to a static world) |

## 6. Failure modes and limitations

- Licence drift: Microsoft footprints moved to CDLA-P-2.0 (README) while Overture still says ODbL; NAIP considered COTS
  licensing; Lantmäteriet HVD datasets may be CC BY 4.0 rather than CC0; swisstopo imagery position reportedly changed;
  Copernicus GLO-30 *view service* restricted to authorised users from 28 July 2026 (search excerpt only; the CDSE page read
  today did not mention it). Every source needs a dated licence snapshot in the registry.
- Contract layered over an open licence: Mapillary (s.5, s.12), Google Earth Engine-only datasets (Dynamic World export
  needs an account), Foursquare non-commercial categories, EOX per-year licences, OAM per-item licences.
- Notice flow-down: Copernicus DEM requires a liability sentence in any licence covering redistribution; LINZ requires the
  original imagery licensor; NLS needs delivery date; PLATEAU and GSI require a statement that data was processed.
- Personal data: Lantmäteriet reportedly treats buildings and orthophotos as personal data; street imagery shows people and
  plates (Mapillary requires anti-reidentification safeguards for commercial users).
- Surveying law (Japan): GSI and PLATEAU flag restrictions on survey results; some uses need an application.
- Sources here are mostly fetch-tool summaries; quotes may be shortened. Search-excerpt rows are weaker than page rows.

## 7. Cross-system dependencies

- Registry (`compiler/terms/registry.json`) must gain records before any of these enter a build; Copernicus DEM is a ladder
  rung but has no registry record and its Art. 6 notices are not yet applied (DEDUCED from registry listing).
- ODbL decision (U-01 / R-014b) gates OSM, Overture, Panoramax, KartaView and the BY-SA share of Commons in public releases.
- Mapillary held data: coordinate with the R-014b owner; this report adds the operative ToU text.
- Texture/material work (RESOURCE_REQUEST.md mentions ambientCG and Poly Haven): A-class, no dependency.

## 8. Recommended experiments and acceptance criteria (set before running)

1. **Licence snapshot pass** (no data download): for each top-10 source in section 9, save the licence page text with date
   and hash into the registry evidence. Accept when every main-world source has a primary-page quote (not a search excerpt)
   and a class A/B; any source left D is excluded from the main world.
2. **Mapillary resolution**: read s.3, s.5, s.12 in full and decide with the user whether the held images may feed derived
   assets in a published world. Accept only an explicit written decision; default is exclude from the main world.
3. **Global floor test** (after approval for small downloads): build one Rotterdam block and one place with no national data
   using only GLO-30, WorldCover, MS footprints (with heights), Meta canopy height and CC0 materials. Accept if every object
   gets a rung and the build "looks finished" under decision AC's camera views; record per-object rung shares.
4. **Height accuracy check** where lidar exists (Rotterdam, Baltimore): compare MS footprint heights and Open Buildings 2.5D
   heights (where covered) to lidar-derived heights. Report median and 90th-percentile absolute error; no pass threshold set
   here because no requirement exists yet (coordinator to set before running).

## 9. Recommendations supported by evidence: sources not yet in the project, ranked by value over effort and risk

| Rank | Source | Class | Adds | Effort | Risk |
|---|---|---|---|---|---|
| 1 | Microsoft Global ML Building Footprints (with heights) | A | global footprints + partial heights for the bottom rung | S | low; licence conflict with Overture's ODbL note to record |
| 2 | ESA WorldCover 10 m | B-attr | global ground cover rung (grass, trees, built, water, crops) | S | low |
| 3 | Meta/WRI 1 m canopy height (ETH 10 m as fallback) | B-attr | tree height and canopy everywhere | S-M | low licence risk; accuracy unknown |
| 4 | IGN France LiDAR HD + BD ORTHO 20 cm + BD TOPO | B-attr | whole-country 10 pulses/m² lidar, orthos, 3D topo | M | low; very large volumes (a 2023 blog excerpt says 0.5-2 GB per 1 km tile, which looks high for 10 pulses/m²; ESTIMATE 0.1-0.3 GB per km² from the project's 3DEP figure of 50-60 MB per km² at 10 pts/m²; check before any download) |
| 5 | CC0 materials (ambientCG, Poly Haven) | A | finished-looking generic surfaces | S | very low |
| 6 | Google Open Buildings v3 + 2.5D Temporal | B-attr | footprints and heights in Global South | S-M | low; Earth Engine access path needs checking |
| 7 | German state LoD2 (NRW dl-de/zero first, then Bavaria CC BY) | A / B-attr | LoD2 roofs for ~all of Germany | M | medium: 16 state licences, some CC BY-ND (C) |
| 8 | EA National LIDAR (England) | B-attr | 1 m DSM/DTM and LAZ for all of England | M | low |
| 9 | swisstopo set (swissALTI3D, SWISSIMAGE 10 cm, swissBUILDINGS3D) | B-attr | best-in-class Alpine terrain and imagery | M | low-medium (imagery position reportedly changed) |
| 10 | PLATEAU (Japan) | B-attr | LoD1-LoD3 for ~210 municipalities | M | medium (surveying-law items, Japanese terms) |
| 11 | HRDEM Canada, LINZ NZ, CNIG Spain, NLS Finland, Lantmäteriet | B-attr / A | national lidar and orthos | M each | low-medium (Lantmäteriet per product) |
| 12 | GEBCO 2026 | A | sea floor and coast | S | very low |
| 13 | Overture places / Foursquare OS Places | B-attr | shop and POI semantics for facades | S | medium (non-commercial category records) |
| 14 | Hong Kong 3D Spatial Data | B-attr | whole-territory 3D tiles | S | medium (full ToU not read) |

Separate list, not for the main world (class C): GlobalBuildingAtlas LoD1, FABDEM, FathomDEM, EOX cloudless 2018+,
Maxar Open Data, Copernicus EEA-10, NLS Finland 5 p laser, Bavarian CC BY-ND products, Google Photorealistic 3D Tiles and
any Google/Bing/Apple tiles (not open, caching forbidden). Unclear (D): Mapillary for derived published assets,
OpenAddresses/Overture addresses per source, ELVIS per dataset, IBGE, Lantmäteriet elevation and HVD items, OAM items with NC.

Categories the big three use with **no open equivalent**: global sub-metre satellite imagery (Maxar/Vantor, Airbus,
Planet); oblique aerial (Vexcel, Bluesky, Getmapping and similar); fleet street-level imagery with lidar; textured
photogrammetry meshes; phone probe traffic data; business listings with reviews; indoor venue maps. PUBLISHED for the
supplier names (attribution pages); "no open equivalent" is DEDUCED from this survey and is absence of evidence only.

## 10. Unresolved questions

1. CDLA Permissive 2.0 vs ODbL for Microsoft footprints: when did the licence change and which applies to copies taken
   through Overture? (Overture page says ODbL.)
2. Mapillary: does s.12 bind data obtained through the API only, or any use of CC BY-SA images? Needs the user and the
   R-014b owner.
3. Copernicus GLO-30 access from 28 July 2026: does the restriction cover download or only the view service? Licence
   text itself grants distribution.
4. NAIP licence for years after 2019; Landsat and NLCD licence pages not read directly.
5. Lantmäteriet: CC0 vs CC BY 4.0 for HVD products and the personal-data purpose assessment.
6. dl-de/zero 2.0 and OGL v3 operative text (pages timed out or returned 403 today).
7. Apple Flyover/3D source, Bing elevation and 3D source, traffic sources for Google and Bing: not established.
8. HERE, Mapbox, Yandex, Baidu: not researched.

## 11. Primary-source references (all accessed 2026-12-09)

Big three and context: <https://gspe21-ssl.ls.apple.com/html/attribution.html> (Apple, Rev. 11/12/2026);
<https://maps.apple.com/imagecollection/locations>; <https://techcrunch.com/2018/06/29/apple-is-rebuilding-maps-from-the-ground-up/>;
<https://www.google.com/help/legalnotices_maps/>; <https://blog.google/products-and-platforms/products/maps/google-maps-101-how-we-map-world/>;
<https://blog.google/products/maps/google-maps-101-how-imagery-powers-our-map/>; <https://www.google.com/streetview/how-it-works/>;
<https://developers.google.com/maps/documentation/tile/policies>; <https://mapsplatform.google.com/maps-products/map-tiles>;
<https://github.com/microsoft/GlobalMLBuildingFootprints>; <https://bingexplore.azurewebsites.net/bing-data-suppliers/en/> (403);
<https://en.wikipedia.org/wiki/Bing_Maps> (secondary); <https://community.openstreetmap.org/t/bing-streetside-discontinued/137189>;
<https://searchengineland.com/bing-pares-its-mapping-image-operations-sells-some-assets-to-uber-224194>;
<https://docs.tomtom.com/tomtom-orbis-maps/documentation/introduction>;
<https://www.esri.com/arcgis-blog/products/arcgis-living-atlas/imagery/whats-new-in-world-imagery-july-2026>.

Licences and datasets: <https://www.openstreetmap.org/copyright>; <https://docs.overturemaps.org/attribution/>;
<https://raw.githubusercontent.com/microsoft/GlobalMLBuildingFootprints/main/README.md>; <https://sites.research.google/gr/open-buildings/>;
<https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_Research_open-buildings-temporal_v1>;
<https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/DEM/resources/license/License-COPDEM-30.pdf>;
<https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM>;
<https://ads.atmosphere.copernicus.eu/licences/ec-sentinel>; <https://esa-worldcover.org/en/data-access>;
<https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_DYNAMICWORLD_V1>; <https://registry.opendata.aws/dataforgood-fb-forests/>;
<https://langnico.github.io/globalcanopyheight>; <https://land.copernicus.eu/en/data-policy> (503);
<https://www.usgs.gov/information-policies-and-instructions/crediting-usgs>;
<https://developers.google.com/earth-engine/datasets/catalog/USDA_NAIP_DOQQ>; <https://www.earthdata.nasa.gov/data/catalog/lpcloud-nasadem-hgt-001>;
<https://www.fathom.global/insight/fabdem-download/>; <https://zenodo.org/records/14511570>;
<https://www.mapillary.com/terms>; <https://openaerialmap.org/legal>; <https://wiki.openstreetmap.org/wiki/KartaView>;
<https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32023R0138>;
<https://www.data.gov.uk/dataset/f0db0249-f17b-4036-9e65-309148c97ce4/national-lidar-programme>;
<https://www.data.gouv.fr/datasets/nuages-de-points-lidar-hd>; <https://www.swisstopo.admin.ch/en/terms-of-use-free-geodata-and-geoservices>;
<https://www.mlit.go.jp/plateau/site-policy/>; <https://www.gsi.go.jp/kikakuchousei/kikakuchousei40182.html>;
<https://lantmateriet.se/en/geodata/our-products/open-data>; <https://www.maanmittauslaitos.fi/en/opendata-licence-cc40>;
<https://www.ign.es/resources/licencia/Condiciones_licenciaUso_IGN.pdf>; <https://ckan.open.nrw.de/nl/dataset/5d9a8abc-dfd0-4dda-b8fa-165cce4d8065>;
<https://www.bayern.de/pdf/printpdf.php?id=117544>; <https://github.com/OloOcki/awesome-citygml>;
<https://open.canada.ca/data/en/dataset/957782bf-847c-4644-a757-e383c0057995>;
<https://www.linz.govt.nz/products-services/data/licensing-and-using-data/attributing-elevation-or-aerial-imagery-data>;
<https://www.ga.gov.au/scientific-topics/national-location-information/digital-elevation-data>;
<https://www.gebco.net/data-products/gridded-bathymetry-data>; <https://openaddresses.io/>;
<https://docs.foursquare.com/data-products/docs/fsq-places-open-source>; <https://cloudless.eox.at/license-non-commercial>;
<https://registry.opendata.aws/maxar-open-data/>; <https://www.inegi.org.mx/inegi/terminos.html>;
<https://portal.csdi.gov.hk/csdi-webpage/apidoc/3d-spatial-data-api>; <https://docs.ambientcg.com/license/>; <https://polyhaven.com/license>.
Licences of these pages themselves were not assessed; only short quotes are reproduced.

## Summary (10 lines)

1. Apple, Google and Bing assemble data from national agencies, OSM (Apple), commercial imagers and listing vendors; they own fleets, probe data and photogrammetry.
2. Supplier names come from attribution pages (PUBLISHED); which firm supplies which layer is mostly DEDUCED from credit strings.
3. Open global floor exists for terrain (GLO-30), land cover (WorldCover), footprints (Microsoft, Google), canopy height (Meta, ETH), bathymetry (GEBCO), materials (CC0).
4. National agencies (France, England, Switzerland, Nordics, Spain, NL, German states, Japan, NZ, Canada) provide the open ceiling, mostly CC BY-type.
5. No open equivalent: sub-metre global imagery, obliques, fleet street imagery, textured meshes, traffic, indoor, reviewed POIs.
6. Mapillary's Terms (s.5, s.12) restrict commercial use and bulk extraction: class D for the main world; affects held data.
7. Microsoft global footprints now CDLA Permissive 2.0 per README (Overture still says ODbL): record the conflict.
8. Google Photorealistic 3D Tiles forbid caching and offline use: not a source.
9. Top additions: MS footprints, WorldCover, canopy height, IGN LiDAR HD/ortho, CC0 materials, Open Buildings 2.5D, German LoD2, EA lidar.
10. Many licence rows rest on search excerpts or fetch summaries; a dated primary-page snapshot pass is needed before any build use.
