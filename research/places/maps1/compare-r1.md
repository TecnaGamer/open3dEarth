# MAPS-1 Round 2: comparison of the two Round 1 reports

- Task: MAPS-1 (comparison, round 1 of comparison). Role: neutral comparer. Model: Claude Fable 5.2. Date: 2026-12-09.
- Inputs: [BRIEF.md](BRIEF.md), [claude-r1.md](claude-r1.md) ("Claude", researcher A), [codex-r1.md](codex-r1.md)
  ("Codex", researcher B). Structure follows [../auto2/compare-r1.md](../auto2/compare-r1.md).
- Labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION. Check verdicts:
  **CONFIRMED** | **WRONG** | **UNPROVEN**, each with its evidence.
- Independence caveat (AGENTS.md rule 4): this comparer is a Claude model, the same family as researcher A. Where a
  check supports a Claude position, the evidence is the primary page quoted in section 3, not family agreement.
- This file does not decide legal or technical disagreements. Section 2 lists them as questions for a Codex
  adjudication round. Class letters in section 4 show both positions where they differ.
- Method: web pages only, read on 2026-12-09 through a fetch tool that summarises pages and can shorten quotes. One
  licence PDF (Copernicus GLO-30, 111 KB) was saved by the tool and read with `pdftotext`. No dataset, tile or
  account. Not legal advice.
- Class scheme used by each report:
  - Claude: A; B-attr; B-SA (share-alike, allowed pending the project's ODbL decision); C; D.
  - Codex: A; B; B* (share-alike database, outside the default published world until a legal boundary is set); C
    (includes share-alike image adaptations); D.

## 1. Points of agreement

Both reports read many of the same primary pages (Apple acknowledgements, Google tile policies, Microsoft footprints
README, Overture attribution, the GLO-30 licence PDF, WorldCover, Open Buildings, INEGI terms, LINZ attribution, Poly
Haven). Agreement on those pages is one reading of one source made twice. It is not independent evidence.

1. **The big three assemble many suppliers and own the collection fleets.** Apple and Google run their own
   street-level surveys; all three credit government agencies and commercial imagers. (claude-r1.md:19-22;
   codex-r1.md:9)
2. **Served Apple, Google and Bing content cannot be compiled offline or redistributed.** Claude: Google 3D Tiles
   are class C (claude-r1.md:83-85). Codex: all three served products are C (codex-r1.md:196). Same Google policy
   family cited by both.
3. **Supplier-to-layer assignment from credit strings is an inference.** Claude: "which credited firm supplies
   which layer ... Inferred" (claude-r1.md:112-113). Codex: credits "establish provider presence at catalogue
   level" only (codex-r1.md:45).
4. **Global floor:** Copernicus GLO-30 (B), Sentinel-2 (B), Landsat (A), ESA WorldCover (B), Microsoft Global ML
   Building Footprints (CDLA Permissive 2.0), Google Open Buildings under the CC BY 4.0 option (B), Meta/WRI canopy
   height (B), Dynamic World (B), CC0 materials (A).
5. **OSM and Overture's ODbL themes are share-alike and depend on the open project decision on ODbL packaging.**
   The label differs (D3), the dependency does not.
6. **Class C:** GlobalBuildingAtlas (CC BY-NC 4.0), Copernicus EEA-10 (restricted users).
7. **Class B national sources named by both:** IGN BD TOPO, BD ORTHO and LiDAR HD (Etalab 2.0); NLS Finland
   orthophotos (CC BY 4.0); LINZ imagery and elevation (CC BY 4.0, licensor named per survey); HRDEM Canada
   (OGL-Canada); INEGI (free-use terms); PDOK aerial (CC BY 4.0); 3DBAG (CC BY 4.0); England lidar (OGL-UK, two
   different products, see section 4.6).
8. **Class D or per-item:** OpenAddresses and Overture addresses per source; OpenAerialMap per item; IBGE; city tree
   inventories; Maryland 2023 imagery (vendor-restricted).
9. **No open equivalent at planetary scale** for recent sub-metre satellite imagery, fleet street-level imagery,
   continuous textured city meshes, indoor plans, probe traffic and rich place data. (claude-r1.md:341-344;
   codex-r1.md:216)
10. **Every source needs a dated, product-level terms record before it enters a build.** (claude-r1.md:305-307;
    codex-r1.md:213, :223)
11. **Top additions overlap:** WorldCover, Microsoft global footprints, Meta/WRI canopy height, a French national
    stack, Poly Haven, PLATEAU, Overture Places.

## 2. Disagreements and gaps, as questions for adjudication

Each item gives both positions, their sources, and the primary URL that would settle it. "Check" refers to section 3.

### 2.1 Licence readings and class assignment

**D1. Mapillary: is the binding constraint the image licence (CC BY-SA) or the Terms of Use, and what class follows?**
- Claude: class **D**. Terms of Use s.12 limits commercial use to listed purposes and s.5 bars unapproved data
  mining or extraction, "on top of CC BY-SA" (claude-r1.md:31-33, :198). Source: <https://www.mapillary.com/terms>.
- Codex: class **C** for image adaptations, because the images are CC BY-SA; feature data and observable facts to be
  assessed separately (codex-r1.md:103). Source: the Mapillary help article only. Codex did not cite the Terms.
- Check C1: the Terms text is CONFIRMED, and s.3.2 also says the CC licence terms "will apply to the extent of any
  conflict" with the Terms. Neither report quotes that sentence.
- Questions: (a) Does s.3.2 make CC BY-SA prevail over s.5.1 and s.12.1 for images already obtained? (b) Does
  s.12.1(i) ("improvement, training, and development of ... datasets ... or technologies") cover deriving facade
  facts for a compiled world? (c) Was the project's API retrieval "approved by Mapillary" in the s.5.1 sense?
- Settles it: <https://www.mapillary.com/terms> s.3.2, s.5.1, s.12.1 read in full, plus the API terms they refer to.

**D2. Share-alike imagery (CC BY-SA): may adapted textures, meshes or facts enter the main world?**
- Claude: Panoramax and KartaView are **B-SA**; Commons "A/B per file" (claude-r1.md:199-201).
- Codex: known SA adaptations are **C** "under the brief's policy" (codex-r1.md:24, :101-104).
- The brief says both "share-alike-restricted sources are listed separately" and class B = "attribution or
  share-alike conditions that still allow the main world (say which)". The two reports read this differently.
- Questions: (a) Is a texture or mesh adapted from a BY-SA photo an Adaptation that must itself be BY-SA? (b) Are
  facts observed from a BY-SA photo (floor count, colour) outside the licence? (c) Which reading of the brief does
  the owner intend?
- Settles it: <https://creativecommons.org/licenses/by-sa/4.0/legalcode.en> s.1(a), s.3(b);
  <https://wiki.creativecommons.org/4.0/Treatment_of_adaptations>; then an owner decision.

**D3. OSM and Overture ODbL themes: B-SA (in the main world pending decision) or B* (outside it until decided)?**
- Claude: B-SA (claude-r1.md:124-125). Codex: B*, with a separately governed ODbL integration as an option
  (codex-r1.md:49-50, :201).
- Question: until the ODbL packaging decision is made, is the default include or exclude?
- Settles it: <https://opendatacommons.org/licenses/odbl/1-0/> s.4.3-4.6 and
  <https://osmfoundation.org/wiki/Licence/Community_Guidelines/Produced_Work_-_Guideline>, applied to the actual
  package format; then an owner decision.

**D4. Microsoft Global ML Building Footprints: which licence applies, and is compiled output "Results" or "Data"?**
- Claude: class **A**; notes that Overture lists the same data as ODbL (claude-r1.md:153, :348-349).
- Codex: "**A for Results, B for Data redistribution**"; a transformed file that still shares the Data "should be
  treated as Data unless the Results distinction is established" (codex-r1.md:32, :52). Codex does not mention the
  Overture ODbL statement.
- Check C2: both licence statements are CONFIRMED on their own pages. The conflict is real.
- Questions: (a) Does a copy taken through Overture's buildings theme carry ODbL? (b) Is a building mesh extruded
  from a footprint a "Result" under CDLA Permissive 2.0 s.1? (c) Which class goes in the registry?
- Settles it: <https://cdla.dev/permissive-2-0/> definitions of Data and Results;
  <https://github.com/microsoft/GlobalMLBuildingFootprints> commit history of the licence line;
  <https://docs.overturemaps.org/attribution/>.

**D5. Overture Places: B-attr (Claude) or A for Results / B for Data (Codex)?**
- Same CDLA question as D4(b). Claude also flags Foursquare records in "non-commercial categories" as D
  (claude-r1.md:126, :129). Codex has no such caveat.
- Check C9: the Foursquare docs page read shows Apache 2.0 and no non-commercial text. Claude's caveat is UNPROVEN.
- Settles it: <https://docs.foursquare.com/data-products/docs/fsq-places-open-source> and the Foursquare Places
  Portal terms; <https://cdla.dev/permissive-2-0/>.

**D6. Copernicus DEM GLO-30: which article carries the notice duty, and is access being restricted?**
- Claude: notices under Art. 6, including a liability sentence that flows down; a search excerpt says the view
  service is limited to authorised users from 28 July 2026 (claude-r1.md:207, :284-285).
- Codex: "Apply art. 4 source, modification, warranty/liability and downstream notices"; "Article 4 notice"; pin
  GLO-90 terms separately (codex-r1.md:113, :124).
- Check C3: Art. 4 is the grant, Art. 6(a)-(e) the notices. Codex's article number is WRONG; the substance agrees.
  The 28 July 2026 restriction is UNPROVEN.
- Questions: (a) Does Art. 6(e) require the project's own licence to bind recipients of compiled worlds? Is that
  compatible with an MIT-licensed tool and freely redistributable output? (b) Does GLO-90 have the same text?
- Settles it: the GLO-30 PDF (URL in section 3) and the matching GLO-90 licence PDF on the same CDSE path.

**D7. NASADEM and SRTM: A or D?**
- Claude: NASADEM/SRTM **A**, "openly shared, without restriction" (search excerpt; claude-r1.md:209).
- Codex: **A** for a verified USGS SRTM package, **D** for NASADEM pending LP DAAC item terms (codex-r1.md:114).
- Check: the Earthdata page returned 403. UNPROVEN either way.
- Settles it: <https://www.earthdata.nasa.gov/data/catalog/lpcloud-nasadem-hgt-001> and
  <https://www.earthdata.nasa.gov/engage/open-data-services-software-policies/data-use-guidance>.

**D8. NAIP: A for all years, or D for recent years?**
- Claude: A, with a D flag for post-2019 years because FSA "considered a COTS licence after 2018"
  (claude-r1.md:175). Codex: A for official cleared assets (codex-r1.md:72).
- Check C10: the USGS page shows "Public domain" only on a sample image and states no dataset-wide licence.
- Settles it: the USDA FSA NAIP page and the metadata `useconst` field of one recent state-year file.

**D9. Japan GSI DEM and base data: B-attr or D?**
- Claude: B-attr (PDL1.0, CC BY 4.0-compatible), with a surveying-law caveat as D (claude-r1.md:136, :226).
- Codex: D; "survey-law procedure need[s] verification for game redistribution" (codex-r1.md:121).
- Settles it: <https://www.gsi.go.jp/kikakuchousei/kikakuchousei40182.html> (GSI content terms) and the Survey Act
  art. 29-30 approval pages on gsi.go.jp.

**D10. PLATEAU: which licence set, and how much is restricted?**
- Claude: PDL1.0, CC BY 4.0-compatible, ODC-BY or ODbL also allowed; some content restricted by other law;
  B-attr with D items (claude-r1.md:162). Source: site policy.
- Codex: CC BY 4.0, ODC BY and ODbL listed; B for a permissive edition, B* for ODbL-only outputs, D for unclear
  sub-assets (codex-r1.md:137). Source: start guide and an MLIT meeting document.
- Question: is licence choice per dataset or per user, and do any city datasets offer only ODbL?
- Settles it: <https://www.mlit.go.jp/plateau/site-policy/> and one city dataset record on the G-Spatial
  Information Center catalogue.

**D11. Panoramax: one licence or per instance?**
- Claude: "CC BY-SA 4.0 per item", from project docs (claude-r1.md:199).
- Codex: "The conditions of the open data licence used on the instance apply"; permissive items possible
  (codex-r1.md:102).
- Check: the FAQ page returned only its title. UNPROVEN. HYPOTHESIS (comparer, not verified today): the IGN
  instance may use Licence Ouverte 2.0, which would make part of Panoramax class B-attr.
- Settles it: <https://panoramax.fr/foire-aux-questions/juridique> and the terms pages of the IGN and OSM-France
  instances.

**D12. KartaView: B-SA (Claude, from the OSM wiki) or C/D (Codex, could not extract current terms)?**
- Neither read the publisher's terms. Settles it: the KartaView terms page linked from <https://kartaview.org/>.

**D13. NRW state geodata: A under dl-de/zero 2.0, or B/D by edition?**
- Claude: NRW LoD1/LoD2 class **A**, "Datenlizenz Deutschland – Zero – 2.0" (search excerpt of the CKAN record;
  licence text page timed out; claude-r1.md:158).
- Codex: NRW DOP "B or D by edition" and NRW 3D mesh D, citing the state licence sheet (codex-r1.md:77, :136).
  Codex does not list NRW LoD2.
- Check: govdata.de timed out again today. UNPROVEN.
- Settles it: <https://www.govdata.de/dl-de/zero-2-0> and
  <https://www.bezreg-koeln.nrw.de/system/files/media/document/file/lizenzbedingungen_geobasis_nrw.pdf>.

**D14. Dynamic World: is a CC BY 4.0 dataset usable when the only access route is Earth Engine?**
- Claude: B-attr, but export needs an Earth Engine account, which is not authorised (claude-r1.md:236).
- Codex: B; "service access and quotas apply" (codex-r1.md:149).
- Question: is there a bulk route without an account, and do Earth Engine terms add limits to exported data?
- Settles it: <https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_DYNAMICWORLD_V1> and
  <https://earthengine.google.com/terms/>.

**D15. Class A threshold.** Claude gives A where a credit is optional or notice-only (GEBCO, USGS). Codex gives A
only with "no material source-specific obligation". No row changes class today because of this, but the master
list needs one rule. Owner or adjudicator to pick.

### 2.2 Facts about Apple, Google and Bing

**D16. Does Apple credit TomTom?**
- Codex: yes (codex-r1.md:9, :171), from <https://gspe21-ssl.ls.apple.com/html/attribution-329.html>.
- Claude: TomTom is absent from its Apple table, from <https://gspe21-ssl.ls.apple.com/html/attribution.html>.
- Check C5: both are CONFIRMED for the page each read. The -329 page ends "Rev. 08/13/2026" and has "TomTom data ©
  2026 TomTom." The unnumbered page ends "Rev. 11/12/2026" and has no TomTom line.
- Question: which page does the current Maps app serve, and did Apple drop the TomTom credit between August and
  November 2026? DEDUCED: Codex read an older revision. Not settled here.

**D17. What does TomTom supply to Bing?**
- Claude: base map from TomTom since June 2020 (Wikipedia, secondary; claude-r1.md:91).
- Codex: Orbis addresses rolled out globally; other layers "continuing work" (Bing blog, 30 Mar 2026;
  codex-r1.md:44).
- Check C6: both CONFIRMED at their own level. Wikipedia cites a June 2020 Bing blog for the base map. The 2026
  blog names addresses only.
- Settles it: the June 2020 Bing Maps blog post cited by Wikipedia (primary).

**D18. Elevation suppliers of the big three.**
- Claude: lists Apple credits (DLR/Airbus WorldDEM wording, Intermap, CGIAR SRTM, GEBCO 2019) and Google credits
  (GEBCO, IBCAO, SIO, NOAA, USGS) as elevation, labelled DEDUCED (claude-r1.md:58, :78).
- Codex: "Insufficient evidence ... to assign a current, cell-level ... terrain supplier" (codex-r1.md:109).
- These differ in how much to infer from a credit string. The credit strings themselves are CONFIRMED (C5).

**D19. Bing Streetside and Bird's Eye status and supplier.**
- Claude: Streetside from Vexcel (OSM forum), removed in 2025 (Wikipedia, "citation needed"); Microsoft left own
  collection in 2012 (Search Engine Land) (claude-r1.md:94-95).
- Codex: Bird's Eye from Vexcel (a Microsoft Q&A answer); Streetside documented in 2018; "No current Microsoft
  collection fleet inventory was verified" (codex-r1.md:87, :97).
- Check C6: the Wikipedia removal sentence is uncited. UNPROVEN.
- Settles it: a Microsoft statement on the Bing Maps blog or learn.microsoft.com about Streetside retirement.

**D20. Does Google use OSM?** Claude: not seen in about 300 of 314 thousand characters of the legal notices page
(claude-r1.md:73). Codex: silent. Gap, not a conflict. Settles it: full read of
<https://www.google.com/help/legalnotices_maps/>.

### 2.3 Coverage gaps where one report found something the other said was absent

**D21. Open oblique imagery.** Claude: "none found open at scale" (claude-r1.md:192). Codex: Denmark Skråfoto
(class D pending product terms) and selected OpenAerialMap items (codex-r1.md:91-92). Question: do the Danish
free-data terms cover Skråfoto image download in bulk? Settles it: <https://docs.dataforsyningen.dk/skraafoto> and
the Dataforsyningen terms PDF Codex cites.

**D22. Open textured city meshes.** Claude: "textured meshes almost nowhere open"; Helsinki only in an unchecked
list (claude-r1.md:164, :271). Codex: Helsinki mesh class B, NRW mesh D (codex-r1.md:135-136). Check C8: Helsinki's
CC BY 4.0 statement is CONFIRMED for both the mesh and the CityGML model. Question: mesh year, and whether textures
carry third-party rights.

**D23. Repository presence ("in project" column).**
- OpenTopography: Claude Y, Codex N. Check: `grep -ci opentopography research/places/DATA_SOURCES.md` returns 3.
  LOCAL-MEASURED. Codex's N is WRONG at source level (its row is about lidar items, which may explain it).
- Overture Places: Claude "Y (mentioned, not needed)", Codex "N for Places product". Not checked.
- Many rows are "r" for Claude (older research reports only) and "N" for Codex (not in the four named files). These
  agree once the definitions are aligned: a grep of the four files finds none of WorldCover, NASADEM, Dynamic
  World, GEBCO, PLATEAU, LINZ, swisstopo, HRDEM, INEGI, Poly Haven, ambientCG (LOCAL-MEASURED 2026-12-09).

### 2.4 Sources named by only one report

Only Claude: Lantmäteriet (Sweden), GeoDanmark and Danmarks Højdemodel, swisstopo set, PNOA and CNIG (Spain),
Bavaria and other German states, NRW LoD2, Hong Kong 3D, GEBCO, ETH canopy height, ambientCG, FABDEM, FathomDEM, EOX
cloudless, Maxar Open Data, TIGER/Line, Foursquare OS Places as its own row, Open Buildings 2.5D Temporal, the EU
High-Value Datasets regulation, ELVIS, NLS Finland laser data, Esri Community Maps buildings.

Only Codex: Natural Earth, OS Open Roads and OpenMap Local, GeoNames, Wikidata, DENUE, OneMap, Helsinki 3D, NRW mesh
and DOP, Skråfoto, ALOS AW3D30, GEDI and GLAD canopy, NYC and Paris tree inventories, HABS/HAER/HALS, Queensland
imagery, INEGI orthoimagery, IBGE/IGAC/NGI/NLSC orthos, Canadian provincial orthos, GB road traffic counts, PeMS,
OSM indoor tagging, open floor plans.

Each single-researcher row is marked in section 4 and has had no second reading unless section 3 says so.

## 3. Claims checked against primary sources

All pages read 2026-12-09. Quotes are as returned by the fetch tool except C3, which is from the PDF text.

| # | Claim (report) | Verdict | Evidence |
|---|---|---|---|
| C1 | Mapillary Terms limit commercial use to listed purposes (s.12) and bar unapproved data mining (s.5); effective 15 Feb 2024 (Claude) | **CONFIRMED**, with two corrections | <https://www.mapillary.com/terms>: "Effective date: February 15, 2024". s.12.1: "You may use the Mapillary Services only for the following commercial purposes:" (i) "improvement, training, and development of products, services, maps, studies, platforms, websites, applications, software, algorithms, datasets, solutions, or technologies; and" (ii) "in the provision of services for or on behalf of one or more of your clients." s.5.1: "Use any data mining, robots or similar data gathering or extraction methods not approved by Mapillary". The CC BY-SA sentence is in s.3.2 (Claude wrote "s.3(b)") and continues ", unless we indicate otherwise." The fetch showed two commercial purposes; Claude's third ("anti-reidentification safeguards") was not returned as a purpose: UNPROVEN. Not quoted by either report, s.3.2: "Those license terms will apply to the extent of any conflict between those license terms and these Terms." The licence version is not named in the text (link points to by-sa/4.0). |
| C1b | "All images on Mapillary are shared under a CC-BY-SA license" (Codex, help article) | **UNPROVEN** today | <https://help.mapillary.com/hc/en-us/articles/115001770409-CC-BY-SA-license-for-open-data> returned 403. Consistent with Terms s.3.2. |
| C2 | Microsoft global footprints are CDLA Permissive 2.0 (both); Overture still lists ODbL (Claude) | **CONFIRMED** both halves | README: "This data is licensed by Microsoft under the CDLA Permissive 2.0." No mention of ODbL. <https://docs.overturemaps.org/attribution/>: "Licensed by Microsoft under the Open Database License." Buildings theme licence: ODbL. |
| C2b | Imagery "between 2014 and 2021" (Claude) | **WRONG** as of today | README now reads "from Bing Maps imagery between 2014 and 2024 including Maxar, Airbus, and IGN France imagery". "1.4B buildings" and "30,108 tiles across 225 regions" (2026-11-12) are CONFIRMED; the README FAQ also says "999M building footprint polygon geometries", an internal inconsistency. |
| C3 | GLO-30 notices are in Art. 6 (Claude) / Art. 4 (Codex) | **CONFIRMED** Claude; **WRONG** article number in Codex | PDF text: "Article 4. Right of Use ... (a) reproduction; (b) distribution; (c) communication to the General Public; (d) adaptation, modification and combination with other data and information." "Article 5 ... free of charge to the User." "Article 6. User Obligations": (a) source notice "© DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved."; (b) the "produced using Copernicus WorldDEM-30 ..." form for modified data; (c) the sentence "The organisations in charge of the Copernicus programme by law or by delegation do not incur any liability for any use of the Copernicus WorldDEM-30" must be added "in a licence or any legal warning or notice"; (e) "he shall ensure that its Subsequent Users are bound by the above obligations." URL: <https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/DEM/resources/license/License-COPDEM-30.pdf>. Also Art. 9: IPR stays with Airbus. |
| C3b | GLO-30 view service restricted from 28 July 2026 (Claude, search excerpt, flagged weak) | **UNPROVEN** | <https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM> says "available worldwide with a free license", "All registered users ... can freely access the 30m and 90m resolution instances", and "will be maintained until 2026". No 28 July date. Latest release 2024_1. The "maintained until 2026" sentence is a new point neither report raises. |
| C4 | Google tiles: no caching, no offline use, no extraction (Claude, search excerpt; Codex, Aerial View policies) | **CONFIRMED** on both pages | <https://developers.google.com/maps/documentation/tile/policies>: "you must not pre-fetch, index, store, or cache any Content except under the limited conditions stated in the terms"; non-visualization uses barred include "Image analysis", "Object detection or identification", "Geodata extraction or resale", "Offline uses, including for any of the above". <https://developers.google.com/maps/documentation/aerial-view/policies>: "Don't export, extract, or scrape Google Maps Content for use outside the Services." Maxar appears only as an example attribution string, as Codex says. |
| C5 | Apple credit strings (both); TomTom credit (Codex only) | **CONFIRMED**, page-dependent | Both pages: "Contains map data © OpenStreetMap contributors", "Map data © Maxar Technologies, Inc.", "© DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2017", "Map data © 2012 Intermap", "Data source: INEGI (DENUE, 2025). Modified by Apple Maps.", "Map data provided by GEBCO Compilation Group (2019)". attribution-329.html ("Rev. 08/13/2026"): "TomTom data © 2026 TomTom." attribution.html ("Rev. 11/12/2026"): no TomTom line. See D16. |
| C6 | Bing base map from TomTom since June 2020 (Claude, Wikipedia); Orbis addresses global (Codex) | **CONFIRMED** each at its own level | Wikipedia: on June 1, 2020 "the base map data of the Bing Maps Platform would now be sourced from TomTom" (cites a Bing blog). Bing blog 30 Mar 2026: "We've completed the worldwide rollout of TomTom Orbis Maps Addresses"; "the majority of the addresses on Bing Maps come from Orbis"; roads and base map not mentioned. Wikipedia's Streetside removal sentence ("October 2025") is tagged citation needed: UNPROVEN. Vexcel is not in the Wikipedia article. |
| C7 | OGL-UK v3 grants commercial use (Codex quotes it; Claude could not read it) | **UNPROVEN** today | <https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/> returned 403 to this comparer as well. Codex's quote could not be re-read. OGL-Canada is CONFIRMED: "The Information Provider grants you a worldwide, royalty-free, perpetual, non-exclusive licence to use the Information"; exemptions include "Personal Information" and "third party rights the Information Provider is not authorized to license". Those exemptions matter for address data and for third-party imagery; neither report states them. |
| C8 | Helsinki mesh is CC BY 4.0 (Codex) | **CONFIRMED** | <https://www.hel.fi/en/decision-making/information-on-helsinki/maps-and-geospatial-data/helsinki-3d>: mesh "The model is licensed under" CC BY 4.0, OBJ; the CityGML urban data model is also CC BY 4.0. The mesh year is not stated on the page (a layer name contains "2015"). |
| C9 | Foursquare OS Places: Apache 2.0 with a non-commercial categories table (Claude, search excerpt) | Apache 2.0 **CONFIRMED**; non-commercial table **UNPROVEN** | <https://docs.foursquare.com/data-products/docs/fsq-places-open-source>: "Licensed under the Apache License, Version 2.0", "Copyright 2024 Foursquare Labs, Inc." The page read shows no non-commercial text and no gating. Overture lists Foursquare as "Available under Apache 2.0." |
| C10 | NAIP is public domain (both) | **UNPROVEN** as a dataset-wide statement | <https://www.usgs.gov/centers/eros/science/usgs-eros-archive-aerial-photography-national-agriculture-imagery-program-naip>: "Public domain" appears on the sample image caption only. Resolution: 1 m for 2003-2017; from 2018 "the ground resolution standard changed to .6 meter" with a 0.3 m option. Codex's 0.6 m is CONFIRMED. |
| C11 | WorldCover terms and credit (both) | **CONFIRMED** | <https://esa-worldcover.org/en/data-access>: "The ESA WorldCover product is provided free of charge, without restriction of use."; CC BY 4.0; credit "© ESA WorldCover project [year] / Contains modified Copernicus Sentinel data ([year]) processed by ESA WorldCover consortium". |
| C12 | Google Open Buildings v3: CC BY 4.0, 1.8B detections (both); coverage includes Oceania (Codex) | Licence **CONFIRMED**; Oceania **UNPROVEN** | <https://sites.research.google/gr/open-buildings/>: "The data is shared under the Creative Commons Attribution (CC BY-4.0) license"; coverage "Africa, South Asia, South-East Asia, Latin America and the Caribbean"; "1.8 billion building detections". The fetch did not return Oceania. |
| C13 | Meta/WRI canopy height: CC BY 4.0; ~1 m (Claude, v1 registry page); Vantor imagery notice (Codex, v2 page) | Licence and Vantor notice **CONFIRMED**; resolution **UNPROVEN** on the v2 page | <https://registry.opendata.aws/dataforgood-fb-forestsv2/>: License "https://creativecommons.org/licenses/by/4.0/"; "Source imagery for CHM © 2016" Vantor. No numeric resolution on the page. The two reports cite different product versions (v1 and CHMv2). This also supports Claude's Maxar-to-Vantor note. |
| C14 | GlobalBuildingAtlas repository (Codex cites `Krymmeno/globalbuildingatlas`) | Licence **CONFIRMED**; citation is a **fork** | The Krymmeno repository is a fork of `zhu-xlab/GlobalBuildingAtlas` with no stars. Upstream: "CC BY-NC 4.0 polygons and LoD1 building models", "CC BY-NC 4.0 height maps", `GBA.ODbLPolygon` under ODbL, code "MIT with Commons Clause (no commercial use allowed)". Use the upstream URL <https://github.com/zhu-xlab/GlobalBuildingAtlas>. Upstream says the BY-NC data is "PLANET-derived". |
| C15 | GeoNames: CC BY, commercial use allowed (Codex) | **CONFIRMED**; version not stated | <https://www.geonames.org/export/>: "cc-by licence (creative commons attribution license)"; "commercial usage is allowed". |
| C16 | 3DBAG CC BY 4.0 (both) | **CONFIRMED** | <https://docs.3dbag.nl/en/copyright/>: "3DBAG by the 3D geoinformation research group and 3DGI is licensed under CC BY 4.0"; credit "© 3DBAG by tudelft3d and 3DGI". |
| C17 | Overture: G-NAF has its own EULA (Codex); Places sources CDLA / Apache / CC0 (Claude) | **CONFIRMED** | Overture attribution page: G-NAF "Available under the Open Geo-coded National Address File End User Licence Agreement"; Meta and Microsoft places "Available under CDLA Permissive 2.0"; Foursquare "Apache 2.0"; AllThePlaces "CC0 1.0"; addresses "All carry permissive open licenses." "Some have special terms or require attribution." |
| C18 | EOX cloudless: 2016 CC BY 4.0, later years CC BY-NC-SA 4.0 (Claude, search excerpt) | **UNPROVEN** | <https://cloudless.eox.at/> front page has no per-year licence text; the "License Non-Commercial" page was not read. |
| C19 | NASADEM openly shared without restriction (Claude); dl-de/zero 2.0 for NRW (Claude); Panoramax per-instance licence (Codex) | **UNPROVEN** (three pages unreachable) | Earthdata page 403; govdata.de timed out; the Panoramax FAQ returned only its title. See D7, D13, D11. |

Other claims that look thin and were not checked:
- Claude rows labelled "PUBLISHED (search excerpt)" are not page reads. This covers BD TOPO and BD ORTHO (a news
  site, not IGN), PNOA, Bavaria, NRW, Hong Kong, GSI, INEGI, LINZ, FABDEM, Maxar Open Data, KartaView, Open Buildings
  2.5D, ETH canopy, CLMS, and all of the Apple van, Bing 2012 and Esri imagery statements.
- Claude: TIGER, Landsat and NLCD public-domain status is DEDUCED from a general USGS page. Codex quotes a
  Landsat-specific USGS page for Landsat; TIGER is a Census Bureau product and no Census page was read by either.
- Claude: swisstopo "imagery position reportedly changed" and Lantmäteriet "personal data" points rest on forum or
  wiki reports.
- Claude: IGN LiDAR HD tile size ESTIMATE (0.1-0.3 GB per km²) is the report's own estimate against a blog figure.
- Codex: class legends rely on generic licence texts (BY4, OGL-UK, Etalab) plus a product page. For OS Open Roads,
  NLS orthophotos, BD ORTHO (a GeoBretagne metadata mirror), DENUE, HRDEM and GB traffic counts, the product-to-
  licence link was not re-read here.
- Codex: the Bird's Eye supplier rests on a Microsoft Q&A answer, which is a forum-style page.
- Codex: PLATEAU licence overview cites a meeting slide deck (page 44), not the site policy.
- Codex: "Queensland ... freely available to use under an open licence" comes from a GitHub README; Codex itself
  marks the raster terms D.
- Both: EU High-Value Datasets (Claude only) is used to deduce class for EU agencies; implementation per country
  was not checked.

## 4. Merged candidate master list

Columns: source | publisher | coverage | resolution | licence quote | class | access | in project | evidence + URL.
"By" column: **AB** both reports, **A** Claude only, **B** Codex only. Rows marked A or B rest on one researcher.
Class shows "Claude / Codex" where they differ; the D-number points to section 2. "✓C" means re-read in section 3.
In project: Y = in the four named project files; r = older research reports only (Claude's finding); N = not found.
All evidence is PUBLISHED by the citing report unless marked; "(excerpt)" = search excerpt, weaker.

### 4.1 Base map vector (roads, buildings 2D, addresses)

| By | Source | Publisher | Coverage | Resolution | Licence quote | Class | Access | In project | Evidence + URL |
|---|---|---|---|---|---|---|---|---|---|
| AB | OpenStreetMap | OSMF / contributors | global | vector | "you may distribute the result only under the same license" (ODbL) | B-SA / B* (D3) | planet PBF, extracts | Y | <https://www.openstreetmap.org/copyright> |
| AB | Overture base, buildings, divisions, transportation | Overture Maps Foundation | global | vector GeoParquet | "License for theme:" ODbL ✓C17 | B-SA / B* (D3) | cloud Parquet | Y (buildings) | <https://docs.overturemaps.org/attribution/> |
| AB | Overture addresses; OpenAddresses | Overture / OpenAddresses / national publishers | many countries, patchy | points | "All carry permissive open licenses." "Some have special terms or require attribution." G-NAF has its own EULA ✓C17 | D per source; B per cleared feed | Parquet, bulk | N (Claude: Overture addresses mentioned) | same; <https://github.com/openaddresses/openaddresses> |
| AB | Microsoft Global ML Building Footprints | Microsoft | global, 1.4B (README; FAQ says 999M) | polygons, partial heights | "This data is licensed by Microsoft under the CDLA Permissive 2.0." ✓C2. Overture: "Licensed by Microsoft under the Open Database License." | A / A for Results, B for Data (D4) | GitHub links, GeoJSONL | N (US product Y) | <https://github.com/microsoft/GlobalMLBuildingFootprints> |
| AB | Google Open Buildings v3 | Google Research | Africa, S and SE Asia, Latin America, Caribbean | polygons + confidence | "The data is shared under the Creative Commons Attribution (CC BY-4.0) license"; "you can pick which of the two licenses you prefer" ✓C12 | B | GCS, Earth Engine | Y | <https://sites.research.google/gr/open-buildings/> |
| B | Natural Earth | Natural Earth contributors | global | 1:10m to 1:110m | "All versions of Natural Earth raster + vector map data found on this website are in the public domain." | A | bulk | N | <https://www.naturalearthdata.com/about/terms-of-use/> |
| A | US Census TIGER/Line, USGS National Map | US federal | US | vector | USGS: "Most U.S. Geological Survey (USGS) information resides in the Public Domain"; TIGER status DEDUCED | A | bulk | TNM Y, TIGER N | <https://www.usgs.gov/information-policies-and-instructions/crediting-usgs> |
| B | OS Open Roads, OpenMap Local | Ordnance Survey | Great Britain | vector | OGL-UK: "exploit the Information commercially and non-commercially" (C7 UNPROVEN today) | B | downloads | N | <https://docs.os.uk/os-downloads/products/transport-network-portfolio/os-open-roads/os-open-roads-technical-specification> |
| AB | IGN BD TOPO | IGN | France | vector 3D | Etalab 2.0: "Reproduce, copy, publish and transmit the 'Information'" | B | Géoplateforme | r / N | Codex: <https://www.ign.fr/institut/des-donnees-et-logiciels-ouverts-au-service-de-la-nation>; Claude (excerpt, news site) |
| A | swissTLM3D and swisstopo OGD | swisstopo | Switzerland | vector 3D | "may be used, distributed and made accessible", "used commercially"; "A reference to the source is mandatory" | B-attr | download | r | <https://www.swisstopo.admin.ch/en/terms-of-use-free-geodata-and-geoservices> |
| A | NLS Finland topographic database | Maanmittauslaitos | Finland | vector | "licensed under a Creative Commons Attribution 4.0 International License" | B-attr | download | r | <https://www.maanmittauslaitos.fi/en/opendata-licence-cc40> |
| A | Lantmäteriet open data | Lantmäteriet | Sweden | vector, raster | "Our open spatial data is available under the open data license Creative Commons, CC0." | A per product; D for HVD items | Geotorget | N | <https://lantmateriet.se/en/geodata/our-products/open-data> |
| A | GeoDanmark / Dataforsyningen | Klimadatastyrelsen | Denmark | vector, raster | free-data terms (not read by Claude) | B-attr (unread) | Dataforsyningen | r | (excerpt) |
| A | GSI Japan base data | GSI | Japan | vector | PDL1.0, CC BY 4.0-compatible (excerpt) | B-attr / D (D9) | tiles, download | r | <https://www.gsi.go.jp/kikakuchousei/kikakuchousei40182.html> |
| AB | INEGI vector | INEGI | Mexico | vector | "Puede explotar comercialmente la información, utilizándola como insumo para generar otros productos o servicios." | B | download | N | <https://www.inegi.org.mx/inegi/terminos.html> |
| AB | IBGE vector | IBGE | Brazil | vector | BC250 has its own use terms | D | download | N | <https://geoftp.ibge.gov.br/cartas_e_mapas/bases_cartograficas_continuas/bc250/versao2019/informacoes_tecnicas/BC250_termo_uso_2019.pdf> |
| AB | BGT, NWB | PDOK | Netherlands | vector | CC0 (project registry) | A | OGC API | Y | registry `nl.bgt`, `nl.nwb-wegen` |
| A | NVDB, N50 | Statens vegvesen, Kartverket | Norway | vector | NLOD 2.0, CC BY 4.0 (project registry) | B-attr | API | Y | registry `no.nvdb` |
| A | EU High-Value Datasets rule (context, not a dataset) | EU | EU | n/a | "or alternatively under CC BY 4.0, or any equivalent or less restrictive open licence" | n/a | n/a | N | <https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32023R0138> |

### 4.2 Buildings: heights, 3D city models, meshes

| By | Source | Publisher | Coverage | Resolution | Licence quote | Class | Access | In project | Evidence + URL |
|---|---|---|---|---|---|---|---|---|---|
| A | Open Buildings 2.5D Temporal | Google Research | same regions as v3, 2016-2023 | raster presence, count, height | CC BY 4.0 or ODbL (excerpt) | B-attr | Earth Engine | N | <https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_Research_open-buildings-temporal_v1> |
| AB | GlobalBuildingAtlas | TUM (zhu-xlab) | global | LoD1 | "CC BY-NC 4.0 polygons and LoD1 building models"; ODbL polygon part ✓C14 | C | GitHub links | Y | <https://github.com/zhu-xlab/GlobalBuildingAtlas> |
| AB | 3DBAG | TU Delft / 3DGI | Netherlands | LoD1.2-2.2 | "is licensed under CC BY 4.0" ✓C16 | B | API, bulk | Y | <https://docs.3dbag.nl/en/copyright/> |
| A | NRW LoD1/LoD2 | Geobasis NRW | NRW | LoD2 | "Datenlizenz Deutschland – Zero – 2.0" (excerpt; text unread) | A (D13) | opengeodata.nrw.de | r | <https://ckan.open.nrw.de/nl/dataset/5d9a8abc-dfd0-4dda-b8fa-165cce4d8065> |
| B | NRW 3D mesh | Geobasis NRW | NRW | textured photogrammetric mesh | state licence sheet; texture coverage unverified | D (D13) | state delivery | N | <https://www.bezreg-koeln.nrw.de/system/files/media/document/file/geobasis_lusat_3d-mesh_nutzerinfo_3d-mesh.pdf> |
| A | Bavaria LoD2 and geobasis data | LDBV | Bavaria | LoD2, DOP40, DGM1 | "CC-BY 4.0 bzw. CC-BY ND 4.0" (excerpt) | B-attr; C for ND items | opengeodata | N | <https://www.bayern.de/pdf/printpdf.php?id=117544> |
| A | Other German states, Berlin, Hamburg | state agencies | per state | LoD1/LoD2 | not checked | D | portals | N | <https://github.com/OloOcki/awesome-citygml> (list only) |
| A | swissBUILDINGS3D 3.0 | swisstopo | Switzerland (partial) | LoD2 | swisstopo OGD terms | B-attr | download | r | swisstopo terms URL above |
| AB | PLATEAU | MLIT, municipalities | ~210 municipalities (Claude) | LoD1-LoD3, some textured | PDL1.0, CC BY 4.0-compatible; ODC-BY or ODbL also listed | B with D items / B, B*, D (D10) | G-Spatial centre | r / N | <https://www.mlit.go.jp/plateau/site-policy/>; <https://www.mlit.go.jp/plateau/start-guide/> |
| AB | Helsinki 3D mesh and CityGML | City of Helsinki | Helsinki | textured mesh; semantic model | "The model is licensed under" CC BY 4.0 ✓C8 | D (unchecked list) / B (D22) | OBJ, CityGML | N | <https://www.hel.fi/en/decision-making/information-on-helsinki/maps-and-geospatial-data/helsinki-3d> |
| A | Hong Kong 3D Spatial Data | Lands Department | Hong Kong | 3D Tiles | free if users "clearly identify the Government and this website as the source" (excerpt) | B-attr (full terms unread) | CSDI API | N | <https://portal.csdi.gov.hk/csdi-webpage/apidoc/3d-spatial-data-api> |
| A | Poland, Estonia, Vienna, Prague, Luxembourg, NYC, US LoD1 | various | listed | LoD1/LoD2 | not checked | D | various | N | awesome-citygml (list only) |
| A | Esri Community Maps buildings (via Overture) | Esri contributors | patchy | polygons | "Available under CC BY 4.0." | B-attr | Overture | Y via Overture | Overture attribution page |

### 4.3 Satellite and aerial imagery (nadir)

| By | Source | Publisher | Coverage | Resolution | Licence quote | Class | Access | In project | Evidence + URL |
|---|---|---|---|---|---|---|---|---|---|
| AB | Sentinel-2 | EU Copernicus / ESA | global | 10/20/60 m | grants "reproduction", "distribution", "adaptation, modification and combination with other data and information"; credit "Contains modified Copernicus Sentinel data [Year]" | B | CDSE, AWS | Y | <https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice> |
| AB | Landsat Collection 2 | USGS / NASA | global | 30 m, 15 m pan | "Landsat data are controlled by the USGS and considered to be an official USGS record in the public domain." (Codex) | A | USGS, cloud | Y | <https://www.usgs.gov/faqs/are-landsat-data-cloud-still-considered-be-within-public-domain> |
| AB | NAIP | USDA FSA via USGS | contiguous US | 1 m to 2017; 0.6 m from 2018; 0.3 m option ✓C10 | "public domain NAIP imagery" (Codex); dataset-wide statement UNPROVEN | A; Claude flags D after 2019 (D8) | EarthExplorer, TNM | Y | <https://www.usgs.gov/centers/eros/science/usgs-eros-archive-aerial-photography-national-agriculture-imagery-program-naip> |
| A | EOX Sentinel-2 cloudless 2016 | EOX | global | 10 m | CC BY 4.0 (excerpt; C18 UNPROVEN) | B-attr | WMTS | r | <https://cloudless.eox.at/license-non-commercial> |
| A | EOX Sentinel-2 cloudless 2018+ | EOX | global | 10 m | CC BY-NC-SA 4.0 (excerpt) | C | WMTS | r | same |
| AB | OpenAerialMap | HOT / contributors | patchy | per item, cm-level | "CC-BY 4.0, with attribution as contributors of Open Imagery Network"; FAQ: "Each image has its own license" | B per cleared item; D otherwise | STAC, API | r / N | <https://openaerialmap.org/legal/>; <https://docs.imagery.hotosm.org/about/faq/> |
| A | Maxar Open Data Program | Maxar (Vantor) | disaster areas | 30-50 cm | "Creative Commons Attribution Non Commercial 4.0" (excerpt) | C | AWS | N | <https://registry.opendata.aws/maxar-open-data/> |
| AB | IGN BD ORTHO | IGN | France | 20 cm | Etalab 2.0 | B | Géoplateforme | r / N | Codex: <https://geobretagne.fr/geonetwork/srv/api/records/IGNF_BD-ORTHO> (mirror); Claude (excerpt) |
| AB | PDOK aerial | Beeldmateriaal Nederland | Netherlands | 8 / 25 cm | "De beelden worden beschikbaar gesteld met een CC BY 4.0 licentie." | B | WMTS, download | Y | <https://www.beeldmateriaal.nl/dataroom> |
| A | SWISSIMAGE 10 cm | swisstopo | Switzerland | 10 cm | swisstopo OGD terms | B-attr | download | r | swisstopo terms URL |
| AB | NLS Finland orthophotos | Maanmittauslaitos | Finland | 0.5 m (Codex) | CC BY 4.0 | B | file service, WCS | r / N | <https://www.maanmittauslaitos.fi/en/maps-and-spatial-data/datasets-and-interfaces/product-descriptions/orthophotos> |
| A | Lantmäteriet orthophotos | Lantmäteriet | Sweden | unread | CC0 or CC BY 4.0 (unclear) | D | Geotorget | N | Lantmäteriet URL above; forum (excerpt) |
| A | PNOA orthophotos | IGN/CNIG Spain | Spain | 15-25 cm (unread) | "CC-BY 4.0" (excerpt) | B-attr | CNIG | r | <https://www.ign.es/resources/licencia/Condiciones_licenciaUso_IGN.pdf> |
| A | Bavaria DOP40 | LDBV | Bavaria | 40 cm | CC BY 4.0 (excerpt) | B-attr | opengeodata | N | Bavaria URL above |
| B | NRW DOP / True DOP | Geobasis NRW | NRW | per campaign | state terms per edition | B or D (D13) | open data catalogue | N | <https://www.bezreg-koeln.nrw.de/system/files/media/document/file/geobasis_nutzerinfo_true_dop.pdf> |
| AB | LINZ aerial imagery | LINZ, councils | New Zealand (95% per Claude) | to 5 cm urban | "for re-use under the Creative Commons Attribution 4.0 International licence"; licensor is the original owner | B per survey | LDS, AWS | r / N | <https://www.linz.govt.nz/products-services/data/licensing-and-using-data/attributing-elevation-or-aerial-imagery-data> |
| B | Queensland public imagery | Queensland government | Queensland | per project | "freely available to use under an open licence" (README; raster terms unpinned) | D | STAC | N | <https://github.com/qld-imagery/open-data> |
| B | INEGI orthoimagery | INEGI | Mexico | per edition | INEGI free-use terms | B per covered item | catalogue | N | <https://www.inegi.org.mx/temas/imagenes/ortoimagenes/> |
| B | Canadian provincial orthos | provinces | per province | per project | OGL-Canada or provincial where stated; exemptions for third-party rights ✓C7 | D | provincial catalogues | N | <https://open.canada.ca/en/open-government-licence-canada> |
| B | IBGE, IGAC, South Africa NGI, Taiwan NLSC orthos | national agencies | Brazil, Colombia, South Africa, Taiwan | per campaign | redistribution grant not evidenced | D | varies | N | URLs in codex-r1.md:81 |
| AB | Maryland iMAP imagery 2023 | Maryland | Maryland | 7.6-15 cm | vendor-restricted | D | services | Y | registry `us.md.imap-imagery-2023` |

### 4.4 Oblique / 45-degree imagery

| By | Source | Publisher | Coverage | Resolution | Licence quote | Class | Access | In project | Evidence + URL |
|---|---|---|---|---|---|---|---|---|---|
| B | Skråfoto | Danish geodata agency | Denmark | per campaign | free geographic data terms and CC BY 4.0; product-level grant unpinned | D (D21) | viewer, API | N | <https://docs.dataforsyningen.dk/skraafoto> |
| B | OpenAerialMap oblique items | HOT / contributors | opportunistic | per item | "Each image has its own license." | B per cleared item; D otherwise | STAC | N | OAM FAQ URL above (coverage DEDUCED by Codex) |
| B | Bing Bird's Eye (not open) | Microsoft / Vexcel | selected areas | 45° | "You may not save, download, print, distribute, transmit or manipulate the bird's eye imagery" (2012 terms) | C | service only | N | <https://www.bingmapsportal.com/terms/TermsSeptember2012> |
| A | (Claude: none found open at scale) | | | | | | | | claude-r1.md:192 |

### 4.5 Street-level imagery

| By | Source | Publisher | Coverage | Resolution | Licence quote | Class | Access | In project | Evidence + URL |
|---|---|---|---|---|---|---|---|---|---|
| AB | Mapillary | Meta / contributors | global, crowd | flat and 360° | s.3.2 "subject to the Creative Commons Share Alike (CC BY-SA) license"; s.12.1 "only for the following commercial purposes"; s.5.1 data-mining bar ✓C1 | D / C (D1) | API | Y (held) | <https://www.mapillary.com/terms> |
| AB | Panoramax | federation (OSM France, IGN, others) | growing, France strong | 360° | "The conditions of the open data licence used on the instance apply." (Codex); CC BY-SA 4.0 per item (project docs) | B-SA / C for SA items, A/B for permissive items (D2, D11) | STAC API | Y | <https://panoramax.fr/foire-aux-questions/juridique> (unreadable today) |
| AB | KartaView | Grab / contributors | global, crowd | flat | CC BY-SA 4.0 (OSM wiki, project docs); publisher terms unread by both | B-SA / C or D (D2, D12) | API | Y | <https://wiki.openstreetmap.org/wiki/KartaView> (secondary) |
| AB | Wikimedia Commons | contributors | global, uneven | per file | per file (CC0, PD, CC BY, CC BY-SA) | A/B per file; Codex: C for SA adaptations (D2) | API | Y | <https://commons.wikimedia.org/wiki/Commons:Reuse> |
| B | HABS/HAER/HALS | US NPS / Library of Congress | US documented sites | per item | US government items can be public domain; item-level rights advisory | A per verified item; D otherwise | LoC catalogue | Y (listed) | <https://loc.gov/pictures/collection/hh/> |

### 4.6 Terrain, elevation, lidar, bathymetry

| By | Source | Publisher | Coverage | Resolution | Licence quote | Class | Access | In project | Evidence + URL |
|---|---|---|---|---|---|---|---|---|---|
| AB | Copernicus DEM GLO-30 / GLO-90 | EU / ESA; Airbus | global land | 30 / 90 m DSM | Art. 4 "(b) distribution; ... (d) adaptation, modification and combination"; Art. 6 notices and flow-down ✓C3 | B (D6) | CDSE (registered users), AWS | Y (ladder; no registry record) | licence PDF URL in C3 |
| AB | Copernicus EEA-10 | same | Europe | 10 m | "limited to a specific subset of users" | C | restricted | N | CDSE COP-DEM page (C3b) |
| AB | SRTM / NASADEM | NASA, NGA, USGS | 60°N-56°S | 1 arc-second | "openly shared, without restriction" (Claude, excerpt); Codex: NASADEM item terms unpinned | A / A for USGS SRTM, D for NASADEM (D7) | Earthdata (login), USGS | N | <https://www.earthdata.nasa.gov/data/catalog/lpcloud-nasadem-hgt-001> (403 today); <https://www.usgs.gov/centers/eros/science/usgs-eros-archive-digital-elevation-shuttle-radar-topography-mission-srtm-1/> |
| B | ALOS AW3D30 | JAXA | near-global | ~30 m DSM | terms unresolved | D | JAXA portal | N | <https://www.eorc.jaxa.jp/ALOS/jp/dataset/aw3d30_j.htm> |
| A | FABDEM | Univ. Bristol / Fathom | global | 30 m bare earth | not quoted; non-commercial per excerpt | C (DEDUCED) | Fathom | r | <https://www.fathom.global/insight/fabdem-download/> |
| A | FathomDEM | Fathom | global | 30 m | CC BY-NC-SA 4.0 (excerpt) | C | Zenodo | N | <https://zenodo.org/records/14511570> |
| AB | USGS 3DEP | USGS | US | lidar, 1 m DEM | USGS public domain statements | A (Codex: A/B by item notice) | TNM, AWS | Y | registry `us.usgs.3dep` |
| AB | NOAA coastal lidar, BlueTopo | NOAA | US coasts | per survey | CC BY 1.0 / CC0 (project docs) | B / A | S3 | Y | DATA_SOURCES.md s.1 |
| A | EA National LIDAR Programme | Environment Agency | England, 2017-2023 | 1 m DSM/DTM, LAZ | "Open Government Licence"; "© Environment Agency copyright and/or database right 2022. All rights reserved." | B-attr | Defra download | r | <https://www.data.gov.uk/dataset/f0db0249-f17b-4036-9e65-309148c97ce4/national-lidar-programme> |
| B | England composite DTM | Environment Agency | England | 1 m DTM | OGL-UK (C7 UNPROVEN today) | B | download | N | <https://environment.data.gov.uk/dataset/6f59c1ce-cc11-43aa-b11d-e1c3ab43a192> |
| AB | IGN LiDAR HD | IGN | France (Claude: not Guiana) | "au moins 10 impulsions au m²" (Claude) | "Licence Ouverte / Open Licence version 2.0" | B | Géoplateforme | r / N | <https://www.data.gouv.fr/datasets/nuages-de-points-lidar-hd>; <https://geoservices.ign.fr/lidarhd> |
| A | swissALTI3D, swissSURFACE3D | swisstopo | Switzerland | 0.5-2 m (unread) | swisstopo OGD terms | B-attr | download | r | swisstopo terms URL |
| A | NLS Finland laser 0.5 p / 5 p | Maanmittauslaitos | Finland | 0.5 and 5 pts/m² | CC BY 4.0; 5 p not "in unmodified form or at a comparable precision level" (excerpt) | B-attr / C (5 p) | download | r | <https://www.maanmittauslaitos.fi/en/node/398> |
| A | Lantmäteriet elevation and laser | Lantmäteriet | Sweden | 1 m | CC0 per forum (not official) | D | Geotorget | N | forum (excerpt) |
| A | Danmarks Højdemodel | Klimadatastyrelsen | Denmark | 0.4 m (unread) | free-data terms (unread) | B-attr (unread) | Dataforsyningen | r | (excerpt) |
| AB | AHN4 / AHN5 | Rijkswaterstaat | Netherlands | 0.5 m | CC0 / CC BY 4.0 (registry) | A / B | PDOK | Y | registry |
| AB | Kartverket Høydedata | Kartverket | Norway | 1 m | CC BY 4.0, metadata conflict recorded | B; Codex: D for mismatched record | WCS | Y | registry |
| A | PNOA LiDAR, MDT | IGN/CNIG Spain | Spain | 0.5-2 pts/m² (unread) | CC BY 4.0 (excerpt) | B-attr | CNIG | r | IGN Spain licence PDF above |
| AB | HRDEM (CanElevation) | NRCan | Canada | 1-2 m | "Open Government Licence - Canada" | B | STAC, GeoTIFF | r / N | <https://open.canada.ca/data/en/dataset/957782bf-847c-4644-a757-e383c0057995> |
| AB | ELVIS; Queensland lidar | Geoscience Australia, states | Australia | per dataset | per dataset; Queensland lidar under 3 years old is paid (Claude, excerpt) | D | ELVIS, STAC | r / N | <https://www.ga.gov.au/scientific-topics/national-location-information/digital-elevation-data> |
| AB | LINZ elevation | LINZ | most of NZ | 1 m | CC BY 4.0, licensor named | B | LDS, AWS | r / N | LINZ attribution URL above |
| AB | GSI DEM | GSI | Japan | 5 / 10 m | PDL1.0 (Claude, excerpt); Codex: unverified | B-attr / D (D9) | tiles, download | r / N | GSI URLs above; <https://service.gsi.go.jp/kiban/app/help/> |
| A | INEGI lidar DEM | INEGI | Mexico (partial) | 5 m | INEGI free-use terms | B-attr | download | N | INEGI terms URL |
| A | GEBCO grid | GEBCO / IHO-IOC | global ocean and land | 15 arc-seconds | "The GEBCO Grid is placed in the public domain and may be used free of charge." | A | download | r | <https://www.gebco.net/data-products/gridded-bathymetry-data> |
| AB | OpenTopography | SDSC / contributors | catalogue | per project | "Certain datasets may have open data licenses (e.g., Creative Common CC BY 4.0) associated with them." | per dataset | API | Y / N (D23: Y by grep) | <https://opentopography.org/citations> |

### 4.7 Land cover, vegetation, trees

| By | Source | Publisher | Coverage | Resolution | Licence quote | Class | Access | In project | Evidence + URL |
|---|---|---|---|---|---|---|---|---|---|
| AB | ESA WorldCover 2020/2021 | ESA | global | 10 m, 11 classes | "provided free of charge, without restriction of use."; CC BY 4.0 ✓C11 | B | AWS, Zenodo | r / N | <https://esa-worldcover.org/en/data-access> |
| AB | Dynamic World V1 | Google, NGS, WRI | global, 2015 on | 10 m per scene | "This dataset is licensed under CC-BY 4.0 and requires the following attribution" | B (access: D14) | Earth Engine | r / N | <https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_DYNAMICWORLD_V1> |
| AB | Meta/WRI canopy height (v1, CHMv2) | Meta, WRI | global and regional | ~1 m (Claude; not on v2 page) | License "https://creativecommons.org/licenses/by/4.0/"; "Source imagery for CHM © 2016" Vantor ✓C13 | B | AWS open data | r / N | <https://registry.opendata.aws/dataforgood-fb-forestsv2/> |
| A | ETH global canopy height 2020 | ETH Zürich | global | 10 m | "provided free of charge, without restriction of use"; CC BY 4.0 (excerpt) | B-attr | download, GEE | r | <https://langnico.github.io/globalcanopyheight> |
| B | GEDI L3; GLAD GEDI-Landsat canopy | NASA ORNL DAAC; UMD GLAD | GEDI latitudes | gridded; 30 m | redistribution grant not established | D | NASA archive, GLAD | N | <https://glad.umd.edu/dataset/gedi/> |
| AB | CORINE and CLMS layers (incl. Tree Cover Density) | EEA / Copernicus Land | Europe | 100 m; 10-20 m | "full, open and free of charge" (Codex); Claude's page 503 | B | CLMS portal | N | <https://land.copernicus.eu/en/data-policy> |
| AB | NLCD (Annual NLCD) | USGS / MRLC | contiguous US | 30 m | USGS public domain (DEDUCED by Claude; product page by Codex) | A | MRLC, cloud | r / N | <https://www.usgs.gov/centers/eros/science/usgs-eros-archive-land-cover-annual-nlcd-collection-1-land-cover> |
| AB | City tree inventories (Baltimore held; NYC, Paris named by Codex) | cities | per city | points, species | per city | D; B per cleared item | portals | Y (Baltimore, uncleared) | DATA_SOURCES.md; codex-r1.md:154 |

### 4.8 Materials and textures

| By | Source | Publisher | Coverage | Resolution | Licence quote | Class | Access | In project | Evidence + URL |
|---|---|---|---|---|---|---|---|---|---|
| AB | Poly Haven | Poly Haven | textures, HDRIs, models | to 16K (unread) | "Our assets are all licensed as CC0" | A | web, API | r / N | <https://polyhaven.com/license> |
| A | ambientCG | ambientCG | PBR materials, HDRIs | to 8K (unread) | "All ambientCG assets are provided under the Creative Commons CC0 1.0 Universal License." | A | web | r | <https://docs.ambientcg.com/license/> |

### 4.9 Places

| By | Source | Publisher | Coverage | Resolution | Licence quote | Class | Access | In project | Evidence + URL |
|---|---|---|---|---|---|---|---|---|---|
| AB | Overture Places | Overture (Meta, Microsoft, Foursquare, AllThePlaces) | global | points | "Available under CDLA Permissive 2.0."; Foursquare "Apache 2.0"; AllThePlaces "CC0 1.0" ✓C17 | B-attr / A for Results, B for Data (D5) | cloud Parquet | Y mentioned / N | Overture attribution page |
| A | Foursquare OS Places | Foursquare Labs | global, 100M+ | points | "Licensed under the Apache License, Version 2.0" ✓C9 | B-attr; D for "non-commercial categories" (UNPROVEN) | Hugging Face and others | N | <https://docs.foursquare.com/data-products/docs/fsq-places-open-source> |
| AB | OSM POIs | OSM contributors | global | points, polygons | ODbL | B-SA / B* (D3) | planet | Y | OSM copyright page |
| B | GeoNames | GeoNames | global gazetteer | points | "cc-by licence"; "commercial usage is allowed" ✓C15 | B | bulk dumps | N | <https://www.geonames.org/export/> |
| B | Wikidata | Wikimedia contributors | global | per item | CC0 | A | dumps | N | <https://www.wikidata.org/wiki/Wikidata:Licensing> |
| B | DENUE | INEGI | Mexico | establishment points | INEGI free-use terms | B for approved fields | releases | N | INEGI terms URL |
| B | OneMap | Singapore Land Authority | Singapore | per product | "non-transferable, non-exclusive, royalty-free, revocable licence" | D | site, registered API | N | <https://www.onemap.gov.sg/legal/termsofuse.html> |

### 4.10 Traffic

| By | Source | Publisher | Coverage | Resolution | Licence quote | Class | Access | In project | Evidence + URL |
|---|---|---|---|---|---|---|---|---|---|
| B | GB Road Traffic Counts | UK Department for Transport | Great Britain | count points, AADF | OGL-UK (C7 UNPROVEN today) | B | CSV, API | N | <https://www.data.gov.uk/dataset/208c0e7b-353f-4e2d-8b7a-1a7118467acc/gb-road-traffic-counts> |
| B | PeMS | Caltrans | California | station data | no redistribution grant established | D | account service | N | <https://dot.ca.gov/programs/traffic-operations/mpr/pems-source> |
| B | NVDB traffic counts | Statens vegvesen | Norway | per link | NLOD 2.0 for the registered road source; count feed unverified | B / D | API | Y roads, N counts | <https://data.norge.no/nlod/en/2.0> |
| A | (Claude: no open global traffic source found) | | | | | | | | claude-r1.md:252 |

### 4.11 Indoor

| By | Source | Publisher | Coverage | Resolution | Licence quote | Class | Access | In project | Evidence + URL |
|---|---|---|---|---|---|---|---|---|---|
| B | OSM indoor features | OSM contributors | scattered venues | rooms, levels | ODbL | B* (D3) | planet | Y for OSM, N for indoor | <https://wiki.openstreetmap.org/wiki/Simple_Indoor_Tagging> |
| B | Individually cleared floor plans | institutions, Commons | single buildings | per plan | only where the asset states CC BY 4.0 or CC0 | A/B per asset; D otherwise | item downloads | N | Commons reuse page (route DEDUCED by Codex) |
| A | (Claude: no open indoor source found) | | | | | | | | claude-r1.md:252 |

### 4.12 Not open (excluded by both)

Google Map Tiles and Photorealistic 3D Tiles, Apple Maps content, Bing Maps content and Bird's Eye: class C. ✓C4.

## 5. Apple, Google and Bing provenance per layer, stated versus inferred

"Stated" = the company's own page says it. "Credit" = the name appears on the company's attribution page, with the
layer assignment inferred. "Reported" = press or community source. "By" shows which report carries the claim.

### 5.1 Apple

| Layer | Suppliers | Basis | By |
|---|---|---|---|
| Base map | Own vehicle and pedestrian surveys | Stated (Apple Image Collection pages) | AB |
| Base map | Vans with cameras and lidar, satellite imagery, iPhone probe data, editors | Reported (TechCrunch 2018, Engadget 2020; excerpts) | A |
| Base map | OSM contributors, Ordnance Survey, Royal Mail, Statistics Canada, DMTI, Geoscape, LINZ, NLS Finland, IGN, swisstopo, GSI, INEGI, Census TIGER, USGS, NRCan, others | Credit (attribution page; layer inferred) ✓C5 | AB |
| Base map / incidents | TomTom | Credit on the Aug 2026 revision only; absent from the Nov 2026 revision (D16) | B |
| Satellite / aerial | Maxar, MDA | Credit (layer inferred) ✓C5 | AB (MDA: A) |
| Elevation | DLR/Airbus (WorldDEM wording), Intermap, CGIAR SRTM, GEBCO 2019, NGA, NOAA | Credit (layer inferred). Codex: insufficient evidence (D18) | A |
| Oblique | No separate 45° archive identified | Insufficient evidence | B |
| Street-level (Look Around) | Own vehicle and backpack surveys | Stated | AB |
| 3D / Flyover | Product stated; operator and vendor not established | Insufficient evidence | AB |
| Land cover / trees | Depicted; supplier not established | Insufficient evidence | B |
| Indoor | Venue submissions in IMDF | Stated (Apple indoor programme) | B |
| Traffic | Crowd-sourced device data (privacy notice); One Network, TripService, Haas Alert, transit agencies | Stated (privacy notice, B); Credit (A) | AB |
| Places | Apple Business Connect; INEGI DENUE 2025 "Modified by Apple Maps" | Stated | B |
| Places | Foursquare, Yelp, Tripadvisor, Booking.com, Yext and others | Credit ✓C5 | A |

### 5.2 Google

| Layer | Suppliers | Basis | By |
|---|---|---|---|
| Base map | "more than 1,000 third-party sources" (USGS, INEGI named), Street View and satellite imagery, ML, user edits | Stated (Google blog 2019) | A |
| Base map | Authoritative data via the Maps partner programme; no current global supplier list found | Stated (partner page) | B |
| Base map per country | German state survey offices and BKG, Ordnance Survey, Royal Mail, PDOK, US federal agencies, Geoscape, city portals | Credit (legal notices; partial read) | A |
| Base map | OSM not seen (partial read) | Gap (D20) | A |
| Satellite | State agencies, geological surveys, commercial providers, mosaicked by Google; Landsat 8 mosaic (2016) | Stated (Google blogs) | B |
| Satellite / aerial | CNES/Airbus, Airbus, DigitalGlobe, Planet, Landsat/Copernicus, Vexcel, Sanborn, Getmapping, Bluesky, AeroWest, Aerometrex and others | Credit (legal notices; satellite/aerial split inferred) | A |
| Satellite | Maxar | Example attribution string only ✓C4 | B |
| Oblique | Legacy 45° imagery in the Maps JavaScript API | Stated (API deprecation notes) | B |
| Street-level | Own cars and Trekker; contributor imagery | Stated | AB |
| 3D meshes | Photogrammetry from aerial collections; 3D Tiles share Google Earth's source | Stated (help page B; product page excerpt A) | AB |
| Elevation / bathymetry | GEBCO, IBCAO, SIO, NOAA, USGS, SOEST | Credit (layer inferred). Codex: insufficient evidence (D18) | A |
| Land cover | "Copernicus Global Land Cover" | Credit | A |
| Indoor | Venue floor-plan submissions | Stated | B |
| Traffic | Aggregate location data, historical patterns, local authority data | Stated (Google blog) | B |
| Places | Owner submissions, public web content, licensed third-party data, user contributions | Stated (Business Profile help) | B |

### 5.3 Bing / Microsoft

| Layer | Suppliers | Basis | By |
|---|---|---|---|
| Base map | TomTom from June 2020 | Reported (Wikipedia citing a Bing blog) ✓C6 | A |
| Addresses | TomTom Orbis, global rollout; "majority of the addresses" | Stated (Bing blog 30 Mar 2026) ✓C6 | B |
| Base map | Some content may be ODbL | Stated (Bing Maps terms) | B |
| Imagery | Maxar, Airbus, IGN France, Vexcel | Stated, for the imagery behind the footprints dataset (README) ✓C2b | A |
| Imagery | DigitalGlobe (2017 examples); UltraCam contractor flights (2011) | Stated (Bing blogs, historical) | B |
| Imagery | Airbus named in Azure supplier terms | Stated, not tile-level | B |
| Imagery (older) | USGS orthos, Earthstar Geographics, DigitalGlobe | Reported (cached supplier page, excerpt) | A |
| Own collection | Ended 2012; assets later sold to Uber | Reported (Search Engine Land) | A |
| Oblique (Bird's Eye) | Vexcel | Stated in a Microsoft Q&A answer (weak) | B |
| Street-level (Streetside) | Vexcel (OSM forum); removed 2025 (uncited); Azure Maps does not support it | Reported, UNPROVEN (D19) | A |
| Street-level | Streetside available to OSM iD editor (2018) | Stated | B |
| 3D | 3D city releases (2021) | Stated; vendor not established | B |
| Elevation | Elevations API exists; supplier not established | Insufficient evidence | AB |
| Indoor | Venue Maps module; suppliers not established | Stated product only | B |
| Traffic | Supplier not established | Insufficient evidence | AB |
| Places | Bing Places submissions, reviewed user and business suggestions | Stated | B |

### 5.4 Context providers

TomTom Orbis builds on Overture and OSM (Claude, excerpt). Esri World Imagery uses Vantor (Maxar) mosaics and
community aerial imagery (Claude, excerpt). HERE, Mapbox, Yandex and Baidu were researched by neither report.

## 6. Ranked additions not yet in the project

Merged from claude-r1.md section 9 and codex-r1.md section 9. Rank is by breadth of coverage per adapter, then
licence clarity as of this comparison. It is a proposal for the adjudicator, not a decision. "Open" lists the
section 2 items that should close before a build uses the source.

| Rank | Source | Class (as reported) | Adds | Effort | Risk | By | Open items |
|---|---|---|---|---|---|---|---|
| 1 | ESA WorldCover 10 m | B | global ground-cover rung | S | low | AB | none (C11) |
| 2 | Copernicus GLO-30 registry record and notices (listed, not registered) | B | makes the existing bottom terrain rung releasable | S | low-medium | AB | D6 (Art. 6 flow-down; maintenance "until 2026") |
| 3 | Microsoft Global ML Building Footprints with heights | A / A-B | global footprints, partial heights | S-M | medium until D4 closes | AB | D4 |
| 4 | CC0 materials: Poly Haven, ambientCG | A | finished generic surfaces | S | very low | AB (ambientCG: A) | none |
| 5 | Meta/WRI canopy height (ETH 10 m fallback) | B | tree height and canopy everywhere | S-M | low licence, accuracy unknown | AB (ETH: A) | source-imagery notice (C13) |
| 6 | French national stack: LiDAR HD, BD ORTHO, BD TOPO | B | country-wide lidar, 20 cm orthos, 3D topo; roads independent of ODbL | M | low; very large volumes | AB | size estimate before any download |
| 7 | Great Britain stack: OS Open Roads, OpenMap Local, EA lidar | B | permissive road network plus 1 m lidar | M | low | roads B, lidar AB | C7 (OGL text unread today) |
| 8 | Google Open Buildings v3 (listed) and 2.5D Temporal | B | footprints and heights in the Global South | S-M | low; access route | v3 AB, 2.5D A | D14-style access check for Earth Engine |
| 9 | Helsinki 3D mesh and CityGML | B | first open textured city mesh fixture | M | low-medium | B (✓C8) | D22 (mesh year, texture rights) |
| 10 | PLATEAU (Japan) | B with D items | LoD1-LoD3 for ~210 municipalities | M | medium | AB | D10, D9 |
| 11 | German state LoD2 (NRW first, then Bavaria) and NRW mesh | A / B / D | LoD2 roofs; a second mesh | M | medium (16 state licences, ND items) | LoD2 A, mesh B | D13 |
| 12 | Natural Earth, GeoNames, Wikidata | A / B / A | global names and coarse context | S | low | B (✓C15 for GeoNames) | none |
| 13 | swisstopo set; LINZ; HRDEM; NLS Finland; CNIG Spain; Lantmäteriet | B (Lantmäteriet A/D) | national lidar and orthos | M each | low-medium | mixed (see section 4) | per-product pages unread for several |
| 14 | Overture Places (and Foursquare OS Places) | B / A-B | shop and POI semantics | S | medium | AB | D5 |
| 15 | GEBCO grid | A | sea floor and coast | S | very low | A | none |
| 16 | NASADEM / SRTM | A / D | second global DEM | S | low-medium | AB | D7 |
| 17 | Dynamic World | B | per-scene land cover | S-M | medium (access) | AB | D14 |
| 18 | Denmark Skråfoto | D | first open national oblique archive, if cleared | M | high until D21 closes | B | D21 |
| 19 | Hong Kong 3D Spatial Data | B-attr | whole-territory 3D tiles | S | medium (terms unread) | A | full terms read |
| 20 | GB Road Traffic Counts | B | traffic calibration | S | low; low relevance to a static world | B | C7 |

Not for the main world as reported (class C): GlobalBuildingAtlas, FABDEM, FathomDEM, EOX cloudless 2018+, Maxar Open
Data, Copernicus EEA-10, NLS Finland 5 p laser, Bavarian CC BY-ND products, all served Apple/Google/Bing content.

Already in the project and needing a decision rather than an adapter: Mapillary held images (D1), Panoramax,
KartaView and BY-SA Commons items (D2, D11, D12), OSM and Overture ODbL themes (D3).

## 7. Summary for the adjudication round

1. Fifteen licence or class questions (D1-D15), five big-three fact questions (D16-D20) and three coverage or
   repository gaps (D21-D23) are open. None is decided here.
2. Most consequential: D1 (Mapillary Terms s.3.2 against s.5.1 and s.12.1), D2 (BY-SA adaptations in the main
   world), D3 (ODbL default), D4 (Microsoft footprints: CDLA against Overture's ODbL statement; Results or Data),
   D6 (GLO-30 Art. 6 flow-down).
3. Checks: 19 claims re-read. Confirmed: Mapillary Terms text, the Microsoft/Overture licence conflict, GLO-30
   articles, Google caching ban, Helsinki CC BY 4.0, WorldCover, 3DBAG, GeoNames, OGL-Canada.
4. Wrong: Codex's GLO-30 article number; Claude's "2014 and 2021" imagery years; Codex's "N" for OpenTopography;
   Codex's GlobalBuildingAtlas URL is a fork.
5. Unproven because pages were unreachable today: OGL-UK text, NASADEM terms, dl-de/zero 2.0, Panoramax FAQ,
   Mapillary help article, EOX per-year licences. Also unproven: the 28 July 2026 GLO-30 restriction, Foursquare
   non-commercial categories, Streetside removal, NAIP dataset-wide public domain.
6. New points neither report makes: Mapillary s.3.2 conflict clause; Apple's two attribution revisions differ on
   TomTom; CDSE says GLO-30/90 "will be maintained until 2026"; OGL-Canada exempts personal information and
   third-party rights.
7. About half of the master list rows rest on one researcher (marked A or B in section 4).
