# EXT-006: Open Geographic Data Discovery for Simulation-Ready Earth Reconstruction

## Executive summary

**PUBLISHED — High confidence.** The strongest less-obvious data opportunities are not additional global basemaps but **national, high-resolution government datasets** that can correct exactly the failure modes described in the brief. France’s LiDAR HD supplies classified point clouds at roughly 10 points/m² plus DTM/DSM products; Denmark’s national LiDAR explicitly classifies terrain, buildings, vegetation and bridges and reports 0.06 m vertical RMS; Norway’s NVDB exposes bridges, tunnels, widths, height restrictions, signs and road markings; Finland’s Digiroad encodes explicit underground/underpass/bridge levels; the U.S. publishes machine-readable national bridge and tunnel inventories; Japan’s PLATEAU provides reusable semantic 3D city models; and Panoramax/KartaView provide genuinely open street imagery. citeturn882438search2turn465578search1turn376034search0turn376034search3turn467394search1turn467394search0turn575301search0turn986975search0turn986975search25

**DEDUCED — High confidence.** A planetary compiler should therefore treat national authoritative sources as high-value regional corrections rather than expect one global dataset to solve grade separation, terrain cleaning, façade detail and infrastructure geometry everywhere.

**PUBLISHED — Medium-high confidence.** Licensing is often favorable—CC BY 4.0, Etalab 2.0, NLOD 2.0, CC0, U.S. public-domain datasets—but several attractive sources remain legally awkward or heterogeneous. Mapillary imagery is CC-BY-SA but its API/data use is additionally governed by platform terms; Panoramax licensing varies by instance; OpenTopography access restrictions vary even when underlying source data are open; Brazilian and Chilean portals federate data from many producers, so dataset-level licenses must be verified individually. citeturn986975search2turn986975search6turn986975search30turn627707search4turn627707search0turn627707search3

## Research method and source table

**PUBLISHED.** I screened more than 40 candidate datasets or national portals, emphasizing first-party government pages, official catalogs and publisher licensing pages. I did not download bulk datasets or execute data-processing benchmarks. “Full text accessed” means the relevant official webpage or machine-readable catalog entry was directly readable; “partial” means the search/index exposed sufficient metadata but I did not inspect every linked specification. One Digiroad PDF was text-readable, but its PDF screenshot endpoint failed; I therefore treat visual/layout-specific interpretation from that document as unverified.

| ID | Title | Organization | Year/current status | Type | Direct reference | License | Full text | Label |
|---|---|---|---|---|---|---|---|---|
| S01 | 3DEP LiDAR Point Cloud | USGS | current | dataset/doc | [USGS catalog](https://data.usgs.gov/datacatalog/data/USGS%3Ab7e353d2-325f-4fc6-8d95-01254705638a) | U.S. public domain | Yes | PUBLISHED citeturn907421search0 |
| S02 | 3DEP products/services | USGS | current | doc | [USGS](https://www.usgs.gov/3d-elevation-program/about-3dep-products-services) | Public domain | Yes | PUBLISHED citeturn907421search1 |
| S03 | U.S. Interagency Elevation Inventory | NOAA et al. | 2026 | catalog | [NOAA](https://www.coast.noaa.gov/inventory/) | public-domain inventory | Yes | PUBLISHED citeturn907421search3 |
| S04 | NOAA Coastal Topobathy LiDAR | NOAA/USACE/USGS | current | dataset | [NOAA](https://www.coast.noaa.gov/digitalcoast/data/jalbtcx.html) | public U.S. data; dataset-specific metadata still relevant | Yes | PUBLISHED citeturn907421search4 |
| S05 | AHN | Dutch government | current | dataset | [AHN](https://www.ahn.nl/open-data) | open; newer AHN generations CC BY 4.0 | Yes | PUBLISHED citeturn986876search0turn986876search3 |
| S06 | 3D Basisvoorziening | Kadaster/PDOK | current | dataset/API | [PDOK API](https://api.pdok.nl/kadaster/3d-basisvoorziening/ogc/v1?f=html&lang=en) | CC BY 4.0 | Yes | PUBLISHED citeturn986876search20 |
| S07 | NWB roads | Rijkswaterstaat/PDOK | current | dataset/API | [PDOK API](https://api.pdok.nl/rws/nationaal-wegenbestand-wegen/ogc/v1?f=html) | CC0 1.0 | Yes | PUBLISHED citeturn986876search34 |
| S08 | Finland 0.5 p LiDAR | NLS Finland | current | dataset | [NLS](https://www.maanmittauslaitos.fi/en/maps-and-spatial-data/datasets-and-interfaces/product-descriptions/laser-scanning-data-05-p) | CC BY 4.0 | Yes | PUBLISHED citeturn986876search5 |
| S09 | Finland 2 m elevation model | NLS Finland | current | dataset | [NLS](https://www.maanmittauslaitos.fi/en/maps-and-spatial-data/datasets-and-interfaces/product-descriptions/elevation-model-2-m) | CC BY 4.0 | Yes | PUBLISHED citeturn986876search21 |
| S10 | Finland 3D Buildings | NLS Finland | current | dataset | [NLS](https://www.maanmittauslaitos.fi/kartat-ja-paikkatieto/aineistot-ja-rajapinnat/tuotekuvaukset/rakennukset-3d) | CC BY 4.0 | Yes | PUBLISHED citeturn986876search25 |
| S11 | Norwegian NVDB road network | Statens vegvesen | continuously updated | dataset/API | [data.norge.no](https://data.norge.no/en/datasets/5cc39c2b-b7da-3e6d-ad9c-efae687e7dc8/road-network-and-regulations-in-nvdb) | NLOD 2.0 | Yes | PUBLISHED citeturn376034search0 |
| S12 | Norwegian Bridges | Statens vegvesen | current | dataset/API | [data.norge.no](https://data.norge.no/en/datasets/31d3e32c-ebe4-3aa6-969a-ce42f9367434/bridges) | NLOD 2.0 | Yes | PUBLISHED citeturn376034search2 |
| S13 | Norwegian Road Tunnels | Statens vegvesen | current | dataset/API | [data.norge.no](https://data.norge.no/en/datasets/6dd68d52-9ec8-3144-ab9c-679219cc2e53/road-tunnels) | NLOD 2.0 | Yes | PUBLISHED citeturn376034search1 |
| S14 | Norwegian static traffic information | Statens vegvesen | current | dataset/API | [data.norge.no](https://data.norge.no/en/datasets/8ec20afc-a9b4-32d6-848b-1bc002ba13dd/static-traffic-information-in-nvdb) | NLOD 2.0 | Yes | PUBLISHED citeturn376034search3 |
| S15 | Digiroad | Väylävirasto | final legacy release 2026; successor 2027 | dataset/spec | [data documentation](https://aineistot.vayla.fi/?path=ava%2FTie%2FDigiroad%2FAineistojulkaisut%2Flatest%2FJulkaisudokumentit%2FEN_Description_of_data_objects_2_2025.pdf) | reported CC BY 4.0 in official Finnish government material | Partial | PUBLISHED citeturn951035search25turn951035search26turn951035search3 |
| S16 | France LiDAR HD | IGN France | current | dataset/program | [IGN](https://www.ign.fr/institut/programme-lidar-hd-vers-une-nouvelle-cartographie-3d-du-territoire) | Licence Ouverte Etalab 2.0 | Yes | PUBLISHED citeturn882438search2turn882438search0 |
| S17 | France BD TOPO / BD ORTHO | IGN France | current | datasets | [IGN open data](https://www.ign.fr/institut/des-donnees-et-logiciels-ouverts-au-service-de-la-nation) | generally Etalab 2.0; exceptions noted by IGN | Yes | PUBLISHED citeturn882438search3 |
| S18 | Project PLATEAU | MLIT Japan | current, v5 spec | dataset/program | [PLATEAU](https://www.mlit.go.jp/plateau/en/) | PDL 1.0 / CC BY 4.0 / ODC-BY / ODbL depending resource | Yes | PUBLISHED citeturn575301search7turn575301search0 |
| S19 | GSI DEM tiles | Geospatial Information Authority of Japan | current | dataset/API | [GSI tile list](https://maps.gsi.go.jp/development/) | Japan Public Data License / GSI terms; attribution rules apply | Yes | PUBLISHED citeturn575301search16turn575301search21 |
| S20 | NZ National Elevation Programme | LINZ | current | dataset | [LINZ](https://www.linz.govt.nz/products-services/data/types-linz-data/elevation-data) | commonly CC BY 4.0; verify individual layer | Yes | PUBLISHED citeturn882438search7turn882438search6 |
| S21 | ELVIS | Geoscience Australia | current | catalog/dataset | [GA](https://www.ga.gov.au/scientific-topics/national-location-information/elvis-elevation-information-system) | most datasets CC BY; individual sources vary | Yes | PUBLISHED citeturn882438search8 |
| S22 | CanElevation LiDAR | NRCan | 2026 | dataset | [Open Canada](https://open.canada.ca/data/en/dataset/7069387e-9986-4297-9f55-0288e9676947) | Open Government Licence – Canada | Yes | PUBLISHED citeturn107573search6turn107573search26 |
| S23 | CanElevation HRDEM | NRCan | 2026 | dataset | [Open Canada](https://open.canada.ca/data/en/dataset/957782bf-847c-4644-a757-e383c0057995) | Open Government Licence – Canada | Yes | PUBLISHED citeturn107573search22 |
| S24 | swissALTI3D / swissSURFACE3D | swisstopo | current | datasets | [swissALTI3D](https://www.swisstopo.admin.ch/en/height-model-swissalti3d), [swissSURFACE3D](https://www.swisstopo.admin.ch/en/height-model-swisssurface3d) | Swiss OGD terms; commercial use allowed, source attribution required | Yes | PUBLISHED citeturn107573search0turn107573search1turn741808search0 |
| S25 | PNOA-LiDAR / PNOA orthophoto | IGN Spain | current | datasets | [PNOA](https://pnoa.ign.es/) | CC BY 4.0 for cited current products | Yes | PUBLISHED citeturn107573search5turn741808search21turn741808search27 |
| S26 | Denmark DHM LiDAR | Klimadatastyrelsen | current | dataset | [Dataforsyningen](https://dataforsyningen.dk/data/3931) | CC BY 4.0 | Yes | PUBLISHED citeturn465578search1turn465578search3 |
| S27 | FHWA National Bridge Inventory | FHWA | annual, 2026 transition | dataset | [FHWA NBI](https://www.fhwa.dot.gov/bridge/nbi/nbi_data.cfm) | public access; exact downstream rights for contributed state data should still be confirmed | Yes | PUBLISHED citeturn467394search1turn797710search21 |
| S28 | FHWA National Tunnel Inventory | FHWA | annual | dataset | [FHWA NTI](https://www.fhwa.dot.gov/bridge/inspection/tunnel/inventory/download.cfm) | public access; exact downstream rights not explicitly stated on inventory page | Yes | PUBLISHED citeturn467394search0 |
| S29 | GEBCO grid | GEBCO/IHO/IOC | 2026 | dataset | [GEBCO](https://www.gebco.net/data-products/gridded-bathymetry-data) | GEBCO terms, attribution; not an open-license shorthand such as CC0 | Yes | PUBLISHED citeturn467394search39turn467394search43 |
| S30 | EMODnet Bathymetry | EU | current | dataset/service | [EMODnet](https://emodnet.ec.europa.eu/en/bathymetry) | derived EMODnet products CC BY 4.0; source-survey rights can differ | Yes | PUBLISHED citeturn467394search21turn467394search35 |
| S31 | KartaView | Grab | current | street imagery | [terms](https://kartaview.org/terms) | imagery/3D spatial data CC BY-SA 4.0; code MIT | Yes | PUBLISHED citeturn986975search0 |
| S32 | Panoramax | IGN France/open community | current | street imagery/federated platform | [docs](https://docs.panoramax.fr/) | instance-dependent; examples include CC0, CC BY-SA 4.0, and derived-data permissions | Yes | PUBLISHED citeturn986975search25turn986975search24turn986975search30 |
| S33 | Mapillary | Meta | current | street imagery | [legal/help](https://help.mapillary.com/hc/en-us/articles/115001770409-CC-BY-SA-license-for-open-data) | imagery CC BY-SA; API/Commercial Terms additionally apply | Yes | PUBLISHED citeturn986975search2turn986975search6 |
| S34 | Brazil INDE/DBDG | IBGE/Brazilian government | current | federated catalog | [INDE](https://inde.gov.br/DBDG) | dataset-specific | Yes | PUBLISHED citeturn627707search0turn627707search1 |
| S35 | IDE Chile | SNIT | current | federated catalog | [IDE Chile](https://www.ide.cl/) | dataset-specific despite “open data” portal | Yes | PUBLISHED citeturn627707search2turn627707search3 |
| S36 | OpenTopography | NSF/UCSD ecosystem | current | discovery/access platform | [OpenTopography](https://opentopography.org/) | underlying datasets vary; some access tiers restricted | Yes | PUBLISHED citeturn627707search4turn627707search5 |

## Dataset catalog

### Elevation, LiDAR, terrain cleaning and orthophotography

| Dataset | Coverage | Resolution / accuracy | Format/access | Update | License & redistribution | Usefulness | Simulation value |
|---|---|---|---|---|---|---:|---|
| **France LiDAR HD** | Metropolitan France, Corse, most overseas departments; program excludes Guyane in cited description | ≥10 pts/m² average; classified ground, vegetation, buildings, water; DTM/DSM/height products | classified point cloud + derived rasters; open download | national multiyear program | Etalab 2.0; commercial reuse allowed with attribution requirements | **5/5** | Excellent for bare-earth recovery, cliffs, cuttings, retaining-wall cues, bridge decks and vegetation separation. citeturn882438search2turn882438search0 |
| **Denmark DHM** | Nationwide Denmark | 8 pts/m² for collections from 2018 onward; reported RMS 0.15 m horizontal / 0.06 m vertical | LAZ point clouds; terrain/surface products | ~20% of country reflown annually, five-year cycle | CC BY 4.0 | **5/5** | Particularly valuable because point classes explicitly include **terrain, building, vegetation and bridge**; directly attacks bridge/terrain contamination. citeturn465578search1turn465578search17 |
| **Netherlands AHN** | Nationwide Netherlands | 0.5 m raster products; dense point clouds; AHN generations improve over time | point cloud + raster via PDOK/download | repeated national surveys | recent generations CC BY 4.0; older releases had freer terms | **5/5** | One of the best validation regions for ground-vs-surface separation, bridges and extremely flat terrain where small vertical errors matter. citeturn986876search0turn986876search3turn986876search27 |
| **Finland NLS LiDAR 0.5p** | Finland | 0.5 pts/m² open product; higher-density 5p exists under separate terms | point cloud/open file service | national refresh program | CC BY 4.0 | **4/5** | Bare-earth reconstruction and vegetation; lower open density than Denmark/France but highly reusable. citeturn986876search4turn986876search5 |
| **Finland Elevation Model 2m** | Finland | 2 m grid, lidar-based | raster download/service | national | CC BY 4.0 | **4/5** | Useful standardized DTM; much better baseline than global 30 m DEM. citeturn986876search21 |
| **Norway National Detailed Height Model** | Norway | acquisition minimum cited as 2 pts/m²; national 1 m terrain model is used by Kartverket; typical vertical accuracy cited as better than 0.1 m for that model | hoydedata.no downloads/services | ongoing updates | open datasets exist; verify layer-level NLOD/CC terms | **5/5** | Excellent mountainous stress case for steep roads, cuttings, cliffs and tunnel portals. citeturn986876search45turn986876search16turn986876search32 |
| **Spain PNOA-LiDAR** | Nationwide Spain | current third coverage 2022–2025; derived 0.5 m DTM/DSM products in released regions | LiDAR, COG rasters, download center | cyclical national program | CC BY 4.0 on cited current products | **5/5** | High-value road/terrain reconstruction plus matching current orthophoto. citeturn107573search2turn741808search21turn741808search29 |
| **Spain PNOA orthophotos** | Nationwide Spain | annual products commonly ~0.25 m; some 2024 flights 0.18–0.35 m | COG/WMS/download | annual/rolling | CC BY 4.0 on current cited products | **5/5** | Sharp pavement, markings, curbs and land-cover evidence; same national program as LiDAR simplifies co-registration. citeturn741808search27turn741808search28 |
| **swissALTI3D** | Switzerland | high-resolution terrain without vegetation/development | downloadable DEM | continuously refreshed regions | Swiss OGD; commercial reuse allowed, attribution required | **5/5** | Strong bare-earth oracle for Alpine cut/fill, viaducts and tunnels. citeturn107573search0turn107573search14turn741808search0 |
| **swissSURFACE3D** | Switzerland | classified LiDAR surface point cloud, now including COPC distribution | COPC/point cloud | regional rolling updates | Swiss OGD | **5/5** | Paired with swissALTI3D, provides unusually clean DTM/DSM comparison for separating vegetation/buildings from ground. citeturn107573search1turn107573search15 |
| **Canada CanElevation LiDAR** | substantial parts of Canada; project-based | project-specific airborne LiDAR | LAS/download directories, REST metadata | ongoing national strategy | Open Government Licence – Canada | **4/5** | Large-country test bed, especially useful for checking heterogeneous acquisition metadata. citeturn107573search6turn107573search26 |
| **Canada HRDEM** | Canada, strongest lidar-derived coverage in south | commonly 1 m/2 m mosaic products where high-resolution data exist | GeoTIFF, STAC, download | ongoing | Open Government Licence – Canada | **4/5** | High-resolution terrain without needing raw point-cloud ingestion everywhere. citeturn107573search22turn107573search31 |
| **LINZ National Elevation Programme** | most of New Zealand | survey-specific; LiDAR DEMs/point clouds | download and stream | continuing program | typically CC BY 4.0; inspect each layer | **5/5** | Excellent varied terrain and road geometry, plus permissive commercial terms. citeturn882438search7turn882438search6 |
| **Australia ELVIS** | Australia, heterogeneous regional coverage | varies by contributing survey | LiDAR point clouds, DEMs, some DSM/building/canopy models | rolling catalog | most content CC BY, but provider-specific | **4/5** | One portal exposes many otherwise fragmented state/local high-resolution elevation sources. citeturn882438search8 |
| **USGS 3DEP** | U.S. | most post-2014 acquisitions target QL2 specifications; project quality varies | LAZ, DEM, HTTP, APIs, AWS requester-pays | ongoing | public domain | **5/5** | Major source for clean ground, bridge deck, earthwork and vegetation analysis at continental scale. citeturn907421search0turn907421search1turn907421search2 |
| **NOAA Coastal Topobathy** | U.S. coasts | survey-specific; green-laser bathymetry + topo | LAZ/custom download | 1999–present | publicly accessible U.S. data | **4/5** | Valuable at bridge approaches, shorelines, causeways and shallow-water infrastructure where terrestrial DEMs fail. citeturn907421search4turn907421search7 |

**DEDUCED — High confidence.** France, Denmark, the Netherlands, Switzerland, Spain, Norway and parts of North America/New Zealand form unusually strong “golden regions” for evaluating a compiler because multiple independent high-quality sources overlap. They are better prototype locations than regions where the only input is OSM plus a coarse global DEM. citeturn882438search2turn465578search1turn986876search20turn107573search0turn741808search27turn986876search16turn907421search1turn882438search7

### Roads, bridges, tunnels, rail and roadside assets

| Dataset | Coverage / content | Format/access | Update | License | Usefulness | Simulation value |
|---|---|---|---|---|---:|---|
| **Norway NVDB** | Entire Norwegian road network; road references, width, height restrictions, bridges, tunnels and regulations | JSON/XML API | continuous | NLOD 2.0 | **5/5** | One of the strongest discovered datasets for validating physical road topology beyond OSM tags. citeturn376034search0turn376034search4 |
| **NVDB Bridges** | all bridges registered in NVDB | JSON/XML API | current | NLOD 2.0 | **5/5** | Can directly confirm that a crossing is structural rather than at-grade. citeturn376034search2 |
| **NVDB Tunnels** | Norwegian road tunnels | JSON/XML API | dataset updated through 2025/metadata 2026 | NLOD 2.0 | **5/5** | Strong portal/tunnel prior, especially in Norway’s mountainous road network. citeturn376034search1 |
| **NVDB static traffic data** | signs, variable signs, road markings, tolls, regulations | JSON/XML API; small CSV exports | active | NLOD 2.0 | **5/5** | Unusually valuable for sign and marking placement instead of inferring everything visually. citeturn376034search3 |
| **Finland Digiroad** | national road/street centerlines and attributes; historical schema includes explicit tunnel, underground, underpass, ground, and numbered bridge levels | dataset releases | legacy service closed Sept. 2026; successor Digitraffic Road Network staged for 2027 | prior releases reported CC BY 4.0 | **5/5** | Rare authoritative example of explicit vertical-level encoding for stacked crossings. citeturn158011view0turn951035search3 |
| **Netherlands NWB** | national road database | OGC API | current | CC0 1.0 | **4/5** | Strong authoritative road skeleton to compare with community vectors. citeturn986876search34 |
| **FHWA National Bridge Inventory** | U.S. public-highway bridges; annual agency submissions | 2026 downloads; legacy years include Excel/JSON/GeoJSON/ASCII depending year | annual | public dataset; rights verification still advised for redistributed derived product | **5/5** | Excellent ground truth for bridge existence, dimensions and inventory cross-checks. citeturn467394search1turn467394search8 |
| **FHWA National Tunnel Inventory** | U.S. public-highway tunnels | Excel/XML | annual; finalized annually by June | public dataset; explicit redistribution license not found on inventory page | **5/5** | Contains portals, tunnel length, roadway width, vertical clearance, bore count, shape and whether under navigable water. citeturn467394search0turn467394search14 |
| **New York Traffic Data Viewer** | New York roads, bridges, grade crossings, traffic | web GIS | updated Apr. 2026 | public access; detailed redistribution terms not verified | **4/5** | Regional supplementary grade-crossing/bridge reference. citeturn907421search11 |
| **Ordnance Survey Routing Structure** | Great Britain bridge/tunnel/crossing concepts | OS DataHub | monthly | **not generally open to arbitrary users**; PSGA/partner access constraints | **2/5** | Technically useful but poor candidate for unrestricted planetary redistribution. citeturn907421search8 |

**PUBLISHED — Important discovery.** Digiroad’s model does not merely label a feature “bridge”; it assigns stacked bridges successive positive levels and underground features negative levels, with a dedicated tunnel value. That makes Finnish data especially valuable as an independent grade-separation validation set. citeturn158011view0

### Semantic 3D buildings and city models

| Dataset | Coverage/content | Formats | License | Usefulness | Why it matters |
|---|---|---|---|---:|---|
| **Japan PLATEAU** | hundreds of Japanese cities; semantic buildings and other city objects, with varying LoDs and attributes | CityGML; conversion ecosystem includes 3D Tiles/OBJ/etc. | PDL1.0 / CC BY 4.0 / ODbL / ODC-BY depending resource | **5/5** | Arguably the strongest open national semantic 3D-city resource discovered. Commercial reuse is explicitly supported. citeturn575301search0turn575301search2turn575301search26 |
| **Netherlands 3D Basisvoorziening** | Dutch 3D national base derived from BGT/BAG, aerial heights and AHN | OGC API / 3D products | CC BY 4.0 | **5/5** | Already performs part of the expensive 2D-vector + elevation → 3D fusion problem. citeturn986876search20turn986876search40 |
| **Finland 3D Buildings** | Finnish 3D building vectors | downloadable vectors/services | CC BY 4.0 | **4/5** | Avoids re-estimating building massing where authoritative models exist. citeturn986876search25 |

**DEDUCED.** These products should be treated as regional authoritative observations, not assumed to define global truth. Their LoD, temporal currency and semantics differ, and PLATEAU itself notes that simple LOD1 models abstract height. citeturn575301search0

### Street-level imagery

| Dataset | Coverage | Access | License | Usefulness | Caveat |
|---|---|---|---|---:|---|
| **Panoramax** | federated, expanding Europe-centric/global community instances | API, federated catalog, bulk metadata exports | instance-specific; examples include CC0 and CC BY-SA 4.0; some explicitly permit derived data/AI models under open licenses | **5/5 where covered** | Best licensing architecture discovered, but each instance/license must be persisted per image. citeturn986975search24turn986975search30turn986975search32 |
| **KartaView** | crowdsourced global street imagery | web/API ecosystem | imagery and 3D spatial data CC BY-SA 4.0; code MIT | **4/5** | Share-alike obligations must be analyzed for any redistributed derived imagery/database. citeturn986975search0 |
| **Mapillary** | very large crowdsourced global coverage | API/web | imagery CC BY-SA, but platform/API Commercial Terms also apply | **4/5 technically; 2–3/5 legal simplicity** | Do not assume the CC license alone answers bulk automated extraction and redistribution questions. citeturn986975search2turn986975search6turn986975search10 |

**DEDUCED — High confidence.** Panoramax is strategically interesting because its architecture is itself open and federated, whereas using Mapillary at planetary compilation scale introduces an additional platform-terms dependency even though individual imagery is openly licensed. citeturn986975search25turn986975search38turn986975search6

### Water and bathymetry

| Dataset | Coverage | Resolution/content | License | Usefulness | Simulation value |
|---|---|---|---|---:|---|
| **GEBCO 2026** | global oceans | global gridded bathymetry; only 28.7% of ocean floor mapped to modern Seabed 2030 standards in 2026 | GEBCO terms; attribution/usage conditions | **4/5** | Global baseline for sea floor and underwater terrain, but resolution/source heterogeneity makes it unsuitable as tunnel-depth ground truth. citeturn467394search39turn467394search43 |
| **EMODnet Bathymetry** | European seas plus selected adjacent regions | 2024 DTM 1/16 arc-minute; high-resolution local DTMs also cataloged | EU-derived products CC BY 4.0; underlying surveys vary | **5/5 Europe** | Superior regional reference for bridges, causeways, ports and sub-water context. citeturn467394search21turn467394search35 |
| **NOAA/NCEI bathymetry** | U.S./global archive contributions | multibeam, singlebeam, lidar, crowdsourced bathymetry | public with no restrictions according to NOAA page | **5/5 where surveyed** | High-quality local water-bottom geometry. citeturn907421search5 |
| **Denmark Depth Model 50 m** | Danish waters | 50 m model | free worldwide commercial/noncommercial reuse with attribution; not for navigation | **3/5** | Better regional baseline than a global grid but too coarse for local bridge/tunnel geometry. citeturn465578search15 |

### Discovery portals worth indexing rather than copying wholesale

**PUBLISHED.** Brazil’s INDE, Chile’s IDE, Australia’s ELVIS, the U.S. Interagency Elevation Inventory and OpenTopography are valuable **discovery layers** because they aggregate many producer datasets. They should not be assigned one blanket license: their child datasets can differ substantially. citeturn627707search0turn627707search2turn882438search8turn907421search3turn627707search5

| Portal | Geography | Practical usefulness | Main issue |
|---|---|---:|---|
| Brazil INDE/DBDG | Brazil | **3/5** | excellent discovery, but license/quality are producer-specific. citeturn627707search0 |
| IDE Chile | Chile | **3/5** | official catalog with downloads/services; layer-level legal and precision verification still required. citeturn627707search2turn627707search3 |
| ELVIS | Australia | **4/5** | high-value elevation broker, but licensing and acquisition specs vary. citeturn882438search8 |
| USIEI | U.S. | **5/5** | excellent national footprint/metadata index of public elevation surveys. citeturn907421search3 |
| OpenTopography | international | **4/5 discovery, variable access** | some value-added access is subscriber/academic-limited even when source datasets are directly open elsewhere. citeturn627707search4turn627707search5 |

### Regions with notably poorer verified open-data coverage

**DEDUCED — Medium confidence, not a claim that no data exist.** This research found dense, clearly licensed national high-resolution sources for much of western/northern Europe, the U.S., Canada, Japan, Australia and New Zealand. In contrast, I did **not** verify comparable nationwide, clearly licensed, high-density LiDAR/3D infrastructure programs for most of Africa, much of South America, Central Asia, the Middle East, South/Southeast Asia or many Pacific states. Brazil and Chile have strong spatial-data infrastructures, but this search did not establish a France/Denmark-style nationally uniform LiDAR product with equally explicit reuse terms. citeturn627707search0turn627707search2

**HYPOTHESIS.** Those regions will likely require heavier reliance on global DEMs, community mapping, regional/local government sources and targeted reconstruction uncertainty rather than uniform authoritative source fusion.

## Ranked reuse candidates

| Rank | Candidate | What it provides | License | Maturity | Evidence | Integration risk | Failure modes addressed |
|---:|---|---|---|---|---|---|---|
| **1** | France LiDAR HD | dense classified national LiDAR + DTM/DSM | Etalab 2.0 | national production program | High | Low–medium | terrain contamination, cliffs, cut/fill, bridge decks, vegetation. citeturn882438search2 |
| **2** | Norway NVDB | authoritative road structures/assets | NLOD 2.0 | continuously maintained national DB | High | Medium schema work | missing bridges/tunnels, clearance, width, markings/signs. citeturn376034search0turn376034search3 |
| **3** | Denmark DHM | classified high-accuracy national LiDAR | CC BY 4.0 | mature national program | High | Low | bare earth vs bridge/building/vegetation; grade geometry. citeturn465578search1 |
| **4** | Japan PLATEAU | semantic 3D city models | open multi-license | national production | High | Medium CityGML/schema complexity | building massing, city semantics, 3D baseline. citeturn575301search0turn575301search7 |
| **5** | U.S. NBI + NTI | bridge/tunnel inventories and structural attributes | public; exact redistribution review advised | federal annual programs | High data existence, medium licensing clarity | Medium geospatial joining | wrong/missing structures, tunnel portal/clearance priors. citeturn467394search1turn467394search0turn467394search14 |
| **6** | Finland Digiroad | explicit vertical crossing levels | historically CC BY 4.0; successor pending | mature, currently transitioning | High semantics, medium operational continuity | Medium-high due 2026–27 transition | grade separation, stacked roads, tunnel/underpass distinction. citeturn158011view0turn951035search3 |
| **7** | Netherlands AHN + 3D Basisvoorziening | dense elevation + pre-fused 3D national base | CC BY 4.0 for current products | mature | High | Low–medium | terrain cleaning, buildings, 3D surface validation. citeturn986876search3turn986876search20 |
| **8** | PNOA Spain | current LiDAR + high-res orthophoto | CC BY 4.0 | mature national program | High | Low | geometric/visual registration, pavement detail, terrain. citeturn741808search21turn741808search27 |
| **9** | Panoramax | open federated street imagery | per-instance open license | rapidly maturing | Medium-high | Medium provenance/license tracking | façade/sign/curb/portal evidence at eye height. citeturn986975search25turn986975search32 |
| **10** | LINZ LiDAR | high-res open terrain/point clouds | typically CC BY 4.0 | national program | High | Low | complex terrain, vegetation/ground, road grade. citeturn882438search7 |

**DEDUCED.** Norway NVDB and Finland Digiroad are disproportionately valuable because they supply information ordinary elevation or imagery cannot reliably infer: explicit structure identity and vertical network semantics. Their value is therefore not measured merely by geographic coverage or geometric resolution. citeturn376034search0turn158011view0

## What we should NOT build ourselves

1. **PUBLISHED/DEDUCED — Do not build a national LiDAR ground classifier from scratch before evaluating publisher-classified products.** France, Denmark, the U.S. and other national programs already distribute classified point clouds and/or derived DTMs. Denmark even separates bridges, terrain, buildings and vegetation in the released point cloud. Custom reclassification may still improve edge cases, but treating every raw point cloud as unclassified would discard existing public investment. citeturn882438search2turn465578search1turn907421search1

2. **PUBLISHED/DEDUCED — Do not infer every U.S. bridge or tunnel solely from imagery/OSM.** FHWA already publishes annual nationwide bridge and tunnel inventories; the NTI exposes length, lanes, clearance, portal coordinates, bores, shapes and ground-condition attributes. Use inference for reconciliation and missing geometry, not to rediscover known structure existence. citeturn467394search0turn467394search14turn467394search1

3. **PUBLISHED/DEDUCED — Do not invent an independent Norwegian roadside-asset inventory.** NVDB already includes road widths, height restrictions, bridges/tunnels, traffic signs and road markings and is continuously maintained. citeturn376034search0turn376034search3

4. **PUBLISHED/DEDUCED — Do not independently reconstruct every Japanese building volume where suitable PLATEAU models exist.** PLATEAU already supplies standardized CityGML 3D city models under open licenses and supports commercial reuse. Reconstruction should focus on missing/obsolete/high-detail geometry. citeturn575301search0turn575301search7

5. **PUBLISHED/DEDUCED — Do not build a proprietary street-imagery collection protocol before testing Panoramax.** Panoramax already provides an open-source, federated, STAC-compatible ecosystem and supports large catalog exports. Its instance-level licenses still require careful provenance tracking. citeturn986975search25turn986975search32turn986975search46

6. **PUBLISHED/DEDUCED — Do not create an independent global bathymetry baseline.** GEBCO already provides global grids, while EMODnet and NOAA offer higher-value regional/survey data. Custom work should focus on harmonization, local correction and shoreline/interface consistency. citeturn467394search43turn467394search35turn907421search5

7. **DEDUCED — Do not build a single static catalog of all national datasets by hand.** Catalogs such as USIEI, ELVIS, INDE, IDE Chile and OpenTopography are already dynamic discovery indexes. Build ingestion adapters and provenance records around publisher metadata rather than manually mirroring every child listing. citeturn907421search3turn882438search8turn627707search0turn627707search2turn627707search5

## Open problems and main candidate limitations

### No source gives a globally consistent physical road world

**PUBLISHED + DEDUCED — High confidence.** National road datasets can be exceptionally rich, but their semantics differ radically. Norway exposes assets such as bridges, tunnels, width restrictions and markings; Finland’s legacy Digiroad encoded vertical levels; the Netherlands provides a national road file; many other countries do not expose equivalent structure semantics. Therefore, planetary compilation still requires a normalization and conflict-resolution layer. citeturn376034search0turn158011view0turn986876search34

### LiDAR does not automatically solve bridge and tunnel topology

**DEDUCED.** A point cloud can show surfaces but does not intrinsically identify why two surfaces cross, whether a lower path continues through a tunnel, whether an apparent deck is temporary, or whether the published point classification is correct. The existence of separate inventory products such as NVDB, NBI and NTI is evidence that geometry and semantic infrastructure inventories complement one another rather than substitute for one another. citeturn376034search2turn467394search1turn467394search0

### Dataset vintages will disagree

**PUBLISHED.** Many national programs update in rolling blocks rather than atomically. Denmark updates roughly one fifth of the country annually; Swiss LiDAR updates are issued canton by canton; PNOA releases products by region; PLATEAU’s underlying municipal model production is likewise not one synchronized global epoch. citeturn465578search17turn107573search15turn741808search20turn575301search0

**DEDUCED.** “Newest source wins” is therefore unsafe: a 2026 road inventory may describe a bridge absent from a 2024 LiDAR survey, or vice versa.

### Open street imagery is legally reusable, but not legally uniform

**PUBLISHED.** KartaView’s imagery is CC BY-SA 4.0; Panoramax instances can publish under different open licenses; Mapillary imagery is CC-BY-SA while API/data use remains subject to Mapillary terms. citeturn986975search0turn986975search30turn986975search2turn986975search6

**DEDUCED.** Image-level provenance and license lineage should therefore be retained through any semantic extraction or material-generation workflow.

### Global seabed data remain incomplete

**PUBLISHED.** GEBCO reported in 2026 that only 28.7% of the world’s ocean floor had been mapped to modern standards; its global grid necessarily combines direct measurements and lower-confidence interpolated/derived inputs. citeturn467394search39

**DEDUCED.** Global bathymetry should not be treated as sufficient evidence for exact submarine tunnel cover depth, harbor-wall geometry or shallow-water collision surfaces.

### Infrastructure databases are often inventories rather than exact geometry

**PUBLISHED/DEDUCED.** FHWA NTI provides portal coordinates and extensive attributes, but that is not equivalent to a surveyed three-dimensional bore mesh. NBI identifies and describes bridges, but it is not a deck/abutment surface model. These inventories are powerful semantic priors and validation oracles, not ready-to-render geometry. citeturn467394search14turn467394search1

### Open high-resolution coverage is geographically unequal

**DEDUCED — Medium confidence.** The research found strong, redistributable national high-resolution data in Europe, North America, Japan, Australia and New Zealand, while equivalent verified sources were much harder to establish for large parts of Africa, Latin America and Asia. This is a research-coverage finding, not evidence that no local data exist.

### Specific candidate limitations

**France LiDAR HD:** PUBLISHED — excellent geometry, but raw classified point clouds alone do not provide road connectivity or true tunnel bores; program storage is itself enormous—IGN cites about **3 PB** for the national LiDAR program—which illustrates why raw-source resolution cannot simply become distributed runtime scenery. citeturn882438search2

**Denmark DHM:** PUBLISHED — very high quality but small geographic scope; water/non-reflective surfaces can have lower point density. citeturn465578search1

**Norway NVDB:** PUBLISHED — rich semantics, but APIs/schema require country-specific integration and the data are not themselves detailed 3D surfaces. citeturn376034search0turn376034search3

**Digiroad:** PUBLISHED — extremely useful schema, but the legacy service closed in September 2026 and replacement by Digitraffic Road Network is scheduled progressively for 2027, making immediate production integration risky until the successor schema stabilizes. citeturn951035search3

**PLATEAU:** PUBLISHED — strong semantics, but coverage and LoD vary by municipality, and LOD1 representations abstract building form/height. citeturn575301search0

**ELVIS/OpenTopography/INDE/IDE Chile:** PUBLISHED — discovery portals aggregate heterogeneous sources; they cannot safely be assigned one resolution, vintage or license. citeturn882438search8turn627707search4turn627707search0turn627707search3

## Small practical experiments

### Cross-source bridge truth experiment

**Goal:** determine how much authoritative infrastructure inventories reduce grade-separation errors.

**Inputs:** one Norwegian interchange with NVDB bridge/tunnel data, publicly available national elevation/LiDAR, and OSM; alternatively one U.S. interchange with 3DEP + NBI.

**Procedure:** reconstruct structure identity first from OSM + elevation only, then repeat with NVDB/NBI as an additional observation. Compare inferred crossing order, deck elevation, bridge length and false structures against manual inspection.

**Success criterion:** at least one documented case in which authoritative inventory data prevents or corrects an otherwise ambiguous/wrong grade separation; report precision/recall rather than forcing a positive result.

**Effort:** 4–8 hours.

**PUBLISHED rationale:** NVDB and NBI provide independent bridge identity unavailable in a DEM alone. citeturn376034search2turn467394search1

### DTM contamination experiment

**Goal:** quantify the benefit of classified point clouds over generic raster elevation.

**Inputs:** ~1 km² each from Denmark DHM and France LiDAR HD containing a road, building, vegetation and bridge.

**Procedure:** derive terrain from (a) supplied DTM, (b) only ground-class points, and (c) an intentionally naive minimum/median rasterization of all points. Inspect road elevation, bridge clearance, tree/building contamination and cut slopes.

**Success criterion:** numerical vertical-error profiles and a list of which artifacts the supplied classification prevents.

**Effort:** 4–12 hours.

**PUBLISHED rationale:** Denmark explicitly supplies terrain/building/vegetation/bridge classes; France supplies classified clouds and DTM/DSM products. citeturn465578search1turn882438search2

### Finland vertical-level validation experiment

**Goal:** test whether explicit national level semantics can detect errors in community map tagging.

**Inputs:** a small set of Finnish stacked road crossings; legacy Digiroad release + OSM + orthophoto/elevation.

**Procedure:** compare each source’s structure type and vertical ordering. Record missing tags, contradictions and cases where Digiroad’s positive/negative level model resolves ambiguity.

**Success criterion:** produce a confusion table for at-grade / bridge / underpass / underground / tunnel and identify concrete mismatch cases.

**Effort:** one day.

**Risk:** the Digiroad service is transitioning to its 2027 successor; use an archived final release, not a production dependency. citeturn158011view0turn951035search3

### Open street imagery licensing and extraction experiment

**Goal:** determine which open street-imagery source can safely contribute signs, curbs and façade semantics to a redistributed world.

**Inputs:** one location present in Panoramax, KartaView and Mapillary if overlap exists.

**Procedure:** fetch only a small sample under documented permitted interfaces; record image license, API terms, attribution identity and whether machine-derived metadata may be redistributed. Run one existing segmentation/object detector purely as a test; retain provenance from output back to image.

**Success criterion:** demonstrate an end-to-end provenance record and identify which derived output can legally be redistributed under a clearly documented license path.

**Effort:** one day.

**PUBLISHED rationale:** the three services have materially different licensing/platform models. citeturn986975search0turn986975search30turn986975search6

### Semantic 3D reuse experiment

**Goal:** determine whether authoritative national 3D models meaningfully reduce compilation effort.

**Inputs:** one Japanese PLATEAU tile and one Dutch 3D Basisvoorziening tile covering dense urban blocks.

**Procedure:** convert to a neutral representation such as CityJSON/glTF or internal analysis meshes; measure feature count, building-height completeness, semantic fields, topology problems and bytes/km² before and after generic mesh conversion.

**Success criterion:** establish what semantic information would be lost by treating these datasets as generic meshes and quantify the storage cost of preserving it.

**Effort:** one to two days.

**PUBLISHED rationale:** PLATEAU is explicitly semantic CityGML, while the Dutch 3D base is produced from authoritative topography, buildings, aerial heights and AHN. citeturn575301search0turn986876search20

### National-source disagreement experiment

**Goal:** measure temporal/source disagreement rather than assuming official data are mutually consistent.

**Inputs:** PNOA LiDAR + orthophoto + national vectors in Spain, or AHN + NWB + 3D Basisvoorziening in the Netherlands.

**Procedure:** select newly built/rebuilt roads; register layers in one CRS; compute horizontal road offset, road-vs-terrain vertical residual, building footprint mismatch and source dates.

**Success criterion:** quantitative mismatch distributions and at least a proposed uncertainty record for stale/conflicting observations; no source is declared “truth” merely because it is governmental.

**Effort:** one to two days. citeturn741808search27turn986876search20turn986876search34

## What could not be verified

**PUBLISHED/UNVERIFIED.** I could not establish a single, uniformly licensed national high-density LiDAR product for Brazil or Chile from the official national portals inspected. Both portals clearly federate substantial government geodata, but rights, resolution and update cadence are dataset-specific; every promising child layer would need separate verification. citeturn627707search0turn627707search3

**UNVERIFIED.** I did not verify a South African national open LiDAR/3D-city dataset with terms suitable for redistributed commercial derived products. This should remain an open discovery task rather than be interpreted as “none exists.”

**UNVERIFIED.** I did not establish comprehensive open inventories of retaining walls, embankments, cuttings or underground utility structures at continental/global scale. Norway’s NVDB and some national topographic products may contain subsets, but a globally reusable authoritative source was not found in this research.

**UNVERIFIED.** I did not establish a globally open, machine-readable rail-structure inventory equivalent to the U.S. NBI/NTI for bridges/tunnels.

**UNVERIFIED.** I did not verify planet-scale open datasets of individual traffic markings, manholes, curbs or road-surface material classes. Norway’s road marking/sign database is a notable regional exception. citeturn376034search3

**UNVERIFIED.** The exact legal status of redistributing a derived planetary database built from FHWA NBI/NTI records deserves specific legal verification. The inventories are public and downloadable, but FHWA’s own copyright guidance warns that material appearing in a U.S. government work is not automatically public domain when third-party rights are involved. citeturn467394search1turn467394search0turn797710search21

**UNVERIFIED.** For Mapillary, I verified the CC-BY-SA imagery statement and the existence of additional Commercial Terms, but I did not resolve every question around high-volume automated extraction, model training, permanent storage and redistribution of derived appearance products. Those uses should not be assumed solely from the image license. citeturn986975search2turn986975search6

**UNVERIFIED.** Panoramax does not impose one universal image license across all instances. Any planet-scale ingestion must read and preserve the license of each contributing instance/image rather than treating “Panoramax” as a single licensed dataset. citeturn986975search30turn986975search32

**UNVERIFIED.** OpenTopography should be used primarily as a discovery/processing convenience layer, not automatically as the legal source of record. Some value-added access to otherwise open USGS/NOAA/Arctic products is restricted to U.S. academics or paid subscribers because of OpenTopography’s funding model, while the underlying public datasets remain obtainable from their original publishers. citeturn627707search4turn627707search5

**DEDUCED — Overall conclusion, high confidence.** The most consequential discovery is that the data problem is less “find a better single global dataset” and more **build a source registry capable of exploiting unusually rich national datasets where they exist while explicitly representing uncertainty where they do not**. France, Denmark, Norway, Finland, the Netherlands, Spain, Switzerland, Japan, the U.S., Canada, New Zealand and Australia collectively provide enough high-quality open material to create demanding regional benchmarks before attempting uniform planet-scale compilation. citeturn882438search2turn465578search1turn376034search0turn986876search5turn986876search20turn741808search27turn107573search0turn575301search0turn907421search1turn107573search6turn882438search7turn882438search8