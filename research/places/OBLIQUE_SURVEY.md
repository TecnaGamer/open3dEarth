# RESEARCH REPORT: Oblique and low-altitude imagery (between satellite and street level)

- Task: OBL-1   Workstream: places / data sources   Author model: claude-opus-5-5   Date: 2026-12-09
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION.
  "Search excerpt" = the text was only seen in a search-result summary, and the page itself was not read.
  WebFetch answers are model summaries of the page. Quotes shown here are as returned and should be re-read on the
  page before any licence decision.
- Policy applied (`requirements/USER_DIRECTIVE_2026-12-09_decisions.md`):
  - Imagery is a MEASUREMENT source only. Per-place images are never shipped.
  - Terms that say nothing about commercial use count as usable, with credit.
  - An explicit non-commercial, no-redistribution, research-only or consent-required clause keeps a source out of the
    main world. Such sources are listed separately here.
  - Licence readings are a research agent's reading, not legal advice.
- Test places:
  - Fells Point box: lon -76.5964..-76.5903, lat 39.2803..39.2873.
  - Rotterdam test point: 51.9081 N, 4.4833 E.
- Companion files:
  - `DATA_SOURCES.md`, `IMAP_SURVEY.md`, `research/demo-1-rotterdam-textures.md`.
  - Checkpoint `handoffs/OBL-1-1.md`; final `handoffs/OBL-1-final.md`.
  - Benchmark licence checks were delegated to helper OBL-1b (Sonnet, read-only), whose output is folded into 3.3.

## 1. Executive summary

1. **Neither test place has open oblique imagery that comes with camera poses.**
   - Maryland obliques are a licensed buy-up (PUBLISHED, IMAP-1).
   - The Netherlands has no open oblique product. Beeldmateriaal publishes ortho and stereo under CC BY 4.0
     (PUBLISHED); no oblique product was found (insufficient evidence that none exists).
   - OpenAerialMap holds 0 images in either box (LOCAL-MEASURED, API).
2. **The only open imagery near the test places is single, unposed photos on Wikimedia Commons:**
   - Fells Point: one drone oblique from 2022, CC BY-SA 4.0. A second file is a crop of the same picture.
   - Rotterdam: elevated views towards Kop van Zuid (2010-2020), CC BY-SA 4.0 or attribution-only.

   All six were fetched (25 MB) with a sha256 manifest (LOCAL-MEASURED).
3. **Best open national oblique programme found: Denmark (Skråfoto).**
   - 10 cm national coverage, refreshed about every two years since 2017. Resolution and start year are PUBLISHED
     in a press report; the later capture years come from a tender search excerpt.
   - The free-geodata terms allow commercial use, modification and redistribution with a credit line (PUBLISHED,
     terms PDF read).
   - The STAC API answers 401 without a token (LOCAL-MEASURED). Using it needs a free account, and creating one needs
     the user's approval.
4. **Best open research set: TUM2TWIN (Munich).**
   - Real UAV nadir and oblique images with RTK poses, plus LoD3 ground truth. Licence CC BY 4.0 per the repo page
     (PUBLISHED; the LICENSE file text was not read).
   - Size about 6 GB for the UAV part (search-level figure from the helper), so a fetch needs approval.
5. **Open textured city meshes made from aerial obliques:**
   - Helsinki: CC BY 4.0 (PUBLISHED, CKAN API).
   - Melbourne photomesh 2018 and 2020: CC BY with inconsistent version metadata (search excerpts).
   - Hamburg: textures from 20 cm obliques; dl-de/by-2-0 on the LoD2 record (search excerpts).

   These are good method testbeds. None of them is a test place.
6. **Explicitly restricted, kept out of the main world:**
   - UrbanBIS and UrbanScene3D: non-commercial, no redistribution (PUBLISHED).
   - UseGeo: CC BY-NC-SA 4.0 (PUBLISHED).
   - The 3drotterdam.nl textured mesh: the imprint has a non-commercial clause that conflicts with a Public Domain
     Mark record (PUBLISHED, DEMO-1).

## 2. Requirements and problem IDs

The goal is better facade and roof geometry: bay rhythm, window positions, storey heights, roof planes, and the
material or colour class used to pick library materials. This must not create per-place texture storage (image data
policy).

The invariant is that every derived fact carries its source, licence and credit, and no source pixels reach a build.
Obliques fill the gap between nadir ortho or lidar (roofs, footprints) and street photos (ground floors). From above
they show upper storeys, roof edges and rear or courtyard walls, which street photos rarely reach (DEDUCED).

## 3. Existing sources (survey)

### 3.1 Open commons and catalogues

| Source | What | Licence (exact) | Near Fells Point | Near Rotterdam | Label |
|---|---|---|---|---|---|
| OpenAerialMap, `https://api.openaerialmap.org/meta?bbox=...` | user-uploaded orthos, mostly drone | catalogue says "CC-BY 4.0" | 0 results (box -76.62,39.27,-76.57,39.30) | 0 results (box 4.44,51.89,4.52,51.93) | LOCAL-MEASURED |
| Wikimedia Commons, `Category:Aerial_photographs_of_Baltimore` | 100 files, 2 subcategories; 2 titled Fell's Point | per file | 1 distinct drone oblique, 2022, CC BY-SA 4.0, DJI FC3411 per EXIF; no GPS in file metadata | n/a | PUBLISHED (file page, API) |
| Commons, `Category:Aerial_photographs_of_Erasmusbrug_(Rotterdam)` | 23 files | per file: CC BY-SA 3.0/4.0, CC BY 3.0/4.0, PD, "Attribution" | n/a | modern elevated views 2010-2020; Euromast pair 2015 (CC BY-SA 4.0) | PUBLISHED (API) |
| Commons, `Category:Aerial_photographs_of_Rotterdam` | 12 subcategories, mostly port, historic, bridges | per file | n/a | few modern obliques of the test area | PUBLISHED |
| OpenDroneMap ODMdata, <https://github.com/OpenDroneMap/ODMdata> | example drone sets | no repo-wide licence found; an issue thread suggests CC or CC0 per donor | none known | none known | search excerpt; insufficient evidence |
| Mapillary, KartaView, Panoramax | street level; elevated or drone captures not flagged in the APIs we use | CC BY-SA 4.0 | already surveyed in `DATA_SOURCES.md` | held | DEDUCED |
| Flickr CC | drone photos exist; the API needs a key (an account) | per photo; NC licences are common and excluded | not queried | not queried | DEDUCED |

The Commons API answered HTTP 429 to a Python client with a generic user agent. Plain curl worked later
(LOCAL-MEASURED). No contact address was sent.

### 3.2 Government programmes and city models

| Country / city | Product | Obliques open? | Poses? | Licence (exact or summary) | Label |
|---|---|---|---|---|---|
| Denmark (SDFI / Klimadatastyrelsen) | Skråfoto, national, 10 cm, 2017 then every 2 years (2019, 2021, 2023, 2025 per a tender) | **yes** | the STAC API serves "metadata"; orientation fields not confirmed (HYPOTHESIS: present, since Skråfoto Web lets users "måle", i.e. measure) | Dec 2022 terms: "verdensomspændende, gratis, ikke-eksklusiv ... brugsret"; may be "bruges kommercielt og ikke-kommercielt"; credit "Indeholder data fra Styrelsen for Dataforsyning og Infrastruktur", plus dataset name and date | terms PUBLISHED (PDF text read); 401 without token LOCAL-MEASURED; years from search excerpts |
| Netherlands (Beeldmateriaal, Kadaster) | ortho 25 cm and 5-8 cm, HR stereo | **no open oblique found** | stereo orientation files not confirmed | ortho CC BY 4.0 | PUBLISHED (data.overheid.nl records); oblique absence = insufficient evidence |
| Rotterdam (3drotterdam.nl) | textured LoD2 3D Tiles, textures from aerial photos | mesh only | n/a | imprint: may not be copied for "commerciele doeleinden" without consent; data.overheid.nl record says Public Domain Mark 1.0 | PUBLISHED (DEMO-1). Explicit restriction: **out of main world**, local evaluation only |
| Cyclomedia, Vexcel (NL incl. Rotterdam) | aerial obliques | commercial | yes | paid | search excerpt |
| Maryland / Baltimore | state imagery programme | **no**: "Licensed oblique imagery ... can also be purchased" | n/a | n/a | PUBLISHED (IMAP-1) |
| US counties (Johnson KS, Island WA, Lake OH, King WA ...) | Pictometry, EagleView or Nearmap obliques | viewer only; King County: "due to licensing agreements, not all datasets are available" | n/a | vendor terms | search excerpts |
| Switzerland (swisstopo) | LUBIS oblique collection, about 4,000 black-and-white images, 1927-2004 | yes, but historic | no | STAC says "proprietary" but links OGD terms: "may be ... used commercially"; "A reference to the source is mandatory" | PUBLISHED (STAC, OGD page) |
| Switzerland | swissBUILDINGS3D | not imagery | n/a | OGD (same terms) | DEDUCED from R-021 and the OGD page |
| Zurich (city) | 3D-Stadtmodell (DXF, GPKG) | not imagery | n/a | opendata.swiss open terms; city says most datasets CC0 | search excerpt |
| Norway (Kartverket) | historical Widerøe obliques (about 315,000); Norge i bilder skråfoto 2021 (Agder, Innlandet) | historical: public viewing; current: licence not found | no | not found | search excerpt; insufficient evidence |
| Estonia (Land Board) | obliques | contested: a privacy memo by the Chancellor of Justice (secondary report) | ? | ortho: open licence allows commercial use | search excerpt; insufficient evidence |
| Finland, Helsinki | reality mesh 2015 and 2017 (about 50,000 aerial images, 10 cm GSD), textured LoD2 CityGML | mesh, not raw images | no | "Creative Commons Attribution 4.0" (CKAN `license_title`) | PUBLISHED (CKAN API, modified 2026-10-17) |
| Germany, Berlin | LoD2 (untextured, standard roofs) | no | n/a | dl-zero-de/2.0 | search excerpt of the metadata record |
| Germany, Berlin | 3D download-portal mesh (OBJ) | mesh | n/a | unclear ("Other restrictions") | search excerpt |
| Germany, Hamburg | LoD3.0-HH and LoD2 with textures "aus Schrägluftbildern" at 20 cm | textured model | n/a | LoD2 INSPIRE record: dl-de/by-2-0 | search excerpts |
| Vienna | 3D city model | not imagery; mesh download not confirmed | n/a | city page: "CC-BY 4.0" | search excerpt |
| Prague (IPR) | mesh from oblique images, about 5 cm texture | "free of charge on request"; open release announced | n/a | IPR open data: CC BY, "data base (c) IPR Praha" | search excerpts |
| Melbourne | 3D Textured Mesh (Photomesh) 2018 (7.5 cm), 2020 (2 cm) | mesh | n/a | CC BY 4.0 on several resource pages; 3.0 AU on another | search excerpts; inconsistent |
| Czech national, Australia (states), NZ (LINZ) | no open oblique programme found | n/a | n/a | n/a | insufficient evidence |
| Bing, Google, EagleView, Nearmap | commercial obliques and 3D | no | n/a | restrictive vendor terms | DEDUCED; **excluded** |

### 3.3 Research benchmarks (from helper OBL-1b unless marked)

| Dataset | Content | Licence | Rule result | Label |
|---|---|---|---|---|
| **TUM2TWIN** (Munich centre), <https://gitlab.lrz.de/tum-gis/tum2twin-datasets>, <https://tum2t.win> | UAV images, nadir and manual oblique facade flights, 5280x3956, about 1.6 cm GSD, RTK and IMU trajectories, LoD3 models; captured Dec 2024; arXiv 2505.07396 v2 (2025-05-13) | repo page: "Creative Commons Attribution 4.0 International" | **usable** with credit; check that LICENSE covers the images | licence name PUBLISHED (checked twice); content from arXiv; repo revision not recorded |
| ISPRS/EuroSDR Multi-Platform Photogrammetry (Dortmund centre, Zeche Zollern) | nadir, oblique, UAV, terrestrial images with orientations | acknowledgement wording only ("acknowledge the provision of the datasets by ISPRS and EuroSDR"); registration form; download pages returned 404 for the helper | usable by silence, pending a manual check | search excerpts |
| Hessigheim H3D, <https://ifpwww.ifp.uni-stuttgart.de/benchmark/hessigheim/> | UAV lidar plus textured mesh; raw images not listed | no data terms visible; site footer "All Rights Reserved"; download through subscribe or login | unclear; terms may sit behind login | PUBLISHED (silence) |
| WHU-OMVS, <https://gpcv.whu.edu.cn/data/WHU_OMVS_dataset/WHU_dataset.htm> | 5-camera oblique rig, images and poses, rendered from a virtual scene | "please cite" only | usable by silence; synthetic | PUBLISHED |
| SUM Helsinki | semantic meshes over the Helsinki mesh | no licence found; the base mesh is CC BY 4.0 | unresolved | search excerpt |
| SensatUrban | UAV point clouds (Birmingham, Cambridge) | GitHub shows MIT (code?); NC claim unconfirmed | unresolved; point clouds only | conflicting |
| Swiss3DCities | point clouds | no licence found | unresolved | insufficient evidence |
| UrbanBIS, <https://vcc.tech/UrbanBIS> | Chinese oblique-derived point clouds; images not offered | "non-commercial uses only"; "refrain from disseminating" | **out** | PUBLISHED |
| UrbanScene3D, <https://vcc.tech/UrbanScene3D> | aerial images (128k), meshes | same NC and no-redistribution text | **out** | PUBLISHED |
| UseGeo, <https://github.com/3DOM-FBK/usegeo> | UAV images with full orientation | "Creative Commons Attribution-NonCommercial-ShareAlike 4.0" | **out** | PUBLISHED |
| ETH3D, Vaihingen and Toronto | not urban obliques | n/a | irrelevant | DEDUCED |

## 4. Candidate approaches

- **A. Posed obliques** (Danish Skråfoto style, or TUM2TWIN). Project each 3D footprint wall (lidar or BAG height)
  into the image with the given pose. Rectify the wall patch, then measure:
  - window grid, storey lines, bay rhythm;
  - roof edges and dormers;
  - colour and material class.

  The results are compact facts with provenance.
- **B. Unposed single photos** (Commons, Flickr CC, drone). Solve the camera first:
  - EXIF focal length gives a prior where present;
  - vanishing points;
  - PnP on 8 or more roof corners taken from lidar and footprints.

  Then proceed as in A on the few walls in view. Good for checking and for landmark detail; it does not scale.
- **C. Textured meshes from obliques** (Helsinki, Melbourne, Hamburg). The geometry is already measured. Facade
  textures are pre-rectified per face, so window-grid detection runs on texture patches. This is a testbed for
  facade parsers. It gives our test places nothing, because they are not covered.
- **D. No obliques.** Keep the nadir ortho, lidar and street-level photos (Panoramax, Mapillary), with CAMA, 3D BAG
  and OSM priors. This is the current baseline.

## 5. Comparative evaluation (what each could measure; ESTIMATE unless labelled)

| Type | Bay rhythm | Window positions | Storey heights | Roof planes | Material or colour class | Pose story | Scales? |
|---|---|---|---|---|---|---|---|
| Posed national obliques, 10 cm | good: a 1 m window is about 10 px | good on upper floors; ground floor occluded by trees and cars | +/-0.3 m when anchored to lidar eaves | good (edges, dormers) | good, with sun and shade baked in, so normalise | given (if the STAC orientation is confirmed) | yes, nationwide where open |
| UAV obliques with RTK poses, about 2 cm | excellent | excellent incl. frames | +/-0.1 m | excellent | excellent | given | no: small areas; use for validation |
| Unposed drone or high-vantage photo | good for the few walls in view | medium | relative only, metric through lidar heights | medium | good, but evening light (Fells Point image is a sunset) biases colour | must be solved per image (approach B) | no |
| Textured mesh from obliques | good on clean faces; DEMO-1 found occlusion painting on 3 of 16 Rotterdam walls | medium | from geometry | from geometry | medium (baked light) | implicit in the mesh | per city |
| Historic black-and-white obliques (swisstopo, Widerøe) | change detection only | low | low | low | none (greyscale) | none | no |

Fells Point image (viewed, LOCAL-MEASURED by eye): a drone oblique of about 30-45 degrees over the harbour, looking
inland along the main market street. Waterfront brick warehouses and pier buildings show window rows, roof forms
(gable, flat, standing-seam) and colours clearly. Inland rowhouse facades are mostly foreshortened. The
Rotterdam Euromast view shows Kop van Zuid towers side-on (bays and storey bands readable) at 1-2 km range.

## 6. Failure modes and limitations

- Baked sun and shade, and warm evening light, bias colour classes. Colour must be normalised against a grey
  reference (asphalt, concrete) or kept as a coarse class (HYPOTHESIS).
- Occlusion (trees, neighbours) and painting of the wrong surface (DEMO-1: 3 of 16 walls) give false facts.
  Confidence must be per wall, not per image.
- Unposed photos: a wrong camera solve puts facts on the wrong wall. This needs a reprojection check before
  accepting any fact.
- Privacy: obliques show yards and people (Estonia memo; the Danish terms make the user the data controller for
  personal data). Facts only; never store crops in releases.
- Commons, Flickr and drone files often carry no GPS, so geolocation is by eye. That is a manual step.
- Licence drift: the Danish terms can change ("kan til enhver tid ændre"). Data already downloaded keeps the earlier
  terms (PUBLISHED). Record the terms version per fetch.
- Several rows rest on search excerpts or model page summaries. Re-read the primary page before any licence decision.

## 7. Cross-system dependencies

- Facade facts feed the facade layout (`research/demo-11-facade-layout.md`) and the photo-fact pipeline
  (`AUTO_FACTS.md`, Mapillary and Panoramax pose work in `research/demo-16-photo-poses.md`).
- The camera-solve code for approach B should share the street-photo pose solver rather than fork it (ownership:
  photo-poses workstream).
- Share-alike: facts read from CC BY-SA photos may ship (decision 2026-12-09 item 1). Each needs a per-source credit
  record.
- Accounts: Dataforsyningen needs a free account (user decision). Flickr needs an API key (user decision).

## 8. Recommended experiments and acceptance criteria (set before running; none run)

- **E1, single-image solve (Fells Point drone photo, no new data).**
  - Inputs: held 2024 lidar and footprints.
  - Pass: reprojection RMS of at least 8 roof corners under 6 px at 2500 px width; at least 10 walls rectified.
  - Pass: storey counts read on the rectified walls agree with CAMA or OSM on at least 80 % of walls that have a
    reference.
  - Report n and fail cases. Agreement is not independent if the same person reads both.
- **E2, posed obliques (Denmark, after account approval).**
  - Fetch the STAC metadata for one 1 km2 Copenhagen cell first (under 5 MB).
  - Pass: items carry interior and exterior orientation, and projecting public footprints into the image lands within
    1 m (about 10 px).
  - Only then fetch images, under 500 MB.
- **E3, validation set (TUM2TWIN, after size approval).**
  - Run the facade parser on the UAV obliques.
  - Pass: window centres within 0.25 m and storey count exact on at least 85 % of LoD3 facades. These thresholds are
    proposals for the coordinator to set.
- **E4, mesh-texture parser (Helsinki CC BY 4.0, one tile, size check first).**
  - Same metrics against the CityGML LoD2 windows where present (HYPOTHESIS: LoD2 has none, so a hand sample would be
    needed).
- Invalid-fixture check (greenfield rule): feed a deliberately mis-posed image (5 degrees of yaw error). The
  reprojection gate must reject it.

## 9. Recommendations (ranked)

| Rank | Source | Why | Licence status | Next step | Approval needed |
|---|---|---|---|---|---|
| 1 | TUM2TWIN UAV obliques | real posed obliques with LoD3 truth: the best method-validation set | CC BY 4.0 (repo page) | list files and sizes; fetch a subset under 500 MB if one exists | download over 500 MB |
| 2 | Danish Skråfoto | the only open, posed (to be confirmed), national oblique programme; the route to scale outside the test places | free-geodata terms, credit required | metadata probe for one cell | **free account (token)** |
| 3 | Commons drone and elevated photos at the test places | the only obliques at our places | per file (CC BY-SA 4.0 etc.) | E1 on the fetched Fells Point image | none (fetched) |
| 4 | Helsinki reality mesh, Melbourne photomesh | facade-texture parser testbeds | CC BY 4.0 (Helsinki PUBLISHED; Melbourne excerpts) | size check | download size |
| 5 | Hamburg textured LoD2 and LoD3 | German testbed, textures from obliques | dl-de/by-2-0 (excerpt) | read the primary record | none for reading |
| 6 | ISPRS/EuroSDR Dortmund | classic oblique benchmark | acknowledgement only (excerpt) | manual page check | **registration form** |
| out | UrbanBIS, UrbanScene3D, UseGeo, 3drotterdam.nl textures | explicit NC or no-redistribution | n/a | local evaluation only, never in builds | n/a |

**Staged plan:**
- S0 (done): this survey and the 25 MB Commons fetch.
- S1: E1 on held data.
- S2: the user decides on the Dataforsyningen account, then E2.
- S3: TUM2TWIN size listing, then the user approves any fetch over 500 MB, then E3.
- S4: E4.

For Rotterdam, nothing better than the held Mapillary and 3D BAG data, plus five elevated Commons photos, is
available openly (DEDUCED from this survey). For Fells Point, Panoramax remains the main photo source and the single
drone image is a check source.

## 10. Unresolved questions

- Do Skråfoto STAC items carry full orientation, and which licence version applies to the API?
- Does the TUM2TWIN LICENSE file cover the raw UAV images? What are the exact repo revision and the per-subset sizes?
- Does Beeldmateriaal publish HR stereo frames with orientation as open data? Near-nadir stereo frame edges
  (about 20-30 degree view angle) would give weak obliques of Dutch facades (HYPOTHESIS).
- What are the current licences for Norway's Norge i bilder obliques, the Estonian obliques and the Berlin mesh
  portal?
- What are the ISPRS/EuroSDR benchmark terms behind the registration form?

## 11. Primary-source references (accessed 2026-12-09)

- Danish free-geodata terms (Dec 2022), PDF via
  <https://www.SDFE.dk/Media/638052180760639799/Vilkår for brug af frie geografiske data, opdateret november 2022.pdf>
  (redirects to cdn1.gopublic.dk/klimadatastyrelsen/...). Text was extracted locally with pdftotext.
- Skråfoto pages: <https://docs.dataforsyningen.dk/skraafoto>, <https://dataforsyningen.dk/skraafoto>. STAC API:
  `https://api.dataforsyningen.dk/rest/skraafoto_api/v1.0/collections` (HTTP 401).
- Release report: <https://ing.dk/artikel/nu-kan-du-se-danmark-paa-skraa> (search excerpt).
- OpenAerialMap API: <https://api.openaerialmap.org/meta>.
- Commons: <https://commons.wikimedia.org/wiki/File:Fell%27s_Point_Aerial_2022.jpg>, the categories named in 3.1, and
  the API `https://commons.wikimedia.org/w/api.php`. Per-file licences are on each file page.
- Helsinki CKAN: <https://avoindata.suomi.fi/data/api/3/action/package_show?id=helsingin-3d-kaupunkimalli>.
- swisstopo: <https://data.geo.admin.ch/api/stac/v0.9/collections/ch.swisstopo.lubis-luftbilder_schraegaufnahmen>,
  <https://www.swisstopo.admin.ch/ogd-conditions>.
- Beeldmateriaal: <https://data.overheid.nl/dataset/77581-luchtfoto-beeldmateriaal-2026-5cm---8cm-rgb-open-data>.
- Rotterdam: see `research/demo-1-rotterdam-textures.md` section 11.
- Maryland: `research/places/IMAP_SURVEY.md`.
- Benchmarks:
  - <https://gitlab.lrz.de/tum-gis/tum2twin-datasets>, <https://arxiv.org/abs/2505.07396>;
  - <https://vcc.tech/UrbanBIS>, <https://vcc.tech/UrbanScene3D>;
  - <https://github.com/3DOM-FBK/usegeo>;
  - <https://ifpwww.ifp.uni-stuttgart.de/benchmark/hessigheim/>;
  - <https://www2.isprs.org/commissions/comm2/icwg-2-1a/benchmark_main/>;
  - <https://gpcv.whu.edu.cn/data/WHU_OMVS_dataset/WHU_dataset.htm>.
- Excerpt-only (not read):
  - Hamburg LGV 3D-Stadtmodell page; Berlin LoD2 record `gdi.berlin.de/geonetwork ... 3c7c49af-...`;
  - Melbourne photomesh records on data.gov.au; Prague <https://geoportalpraha.cz/en/data-and-services/articles-and-projects/3D-model/3D-mesh>;
  - Vienna <https://www.wien.gv.at/stadtentwicklung/stadtvermessung/geodaten/stadtmodell/>;
  - Norway historical obliques on data.norge.no; Estonia <https://geoportaal.maaamet.ee/opendata-licence>.

Data fetched: `<data>/raw/oblique_2026-12-09/` holds six Commons images (25 MB), `MANIFEST.json` (URL, author,
licence, sha256, Commons sha1 verified) and `README.txt`. MANIFEST sha256:
`964ad90adf9532f6a00f9b8c0e18a52cc8fb11f0721cd16097471dc72bf3e697`. Nothing from the download was executed.
