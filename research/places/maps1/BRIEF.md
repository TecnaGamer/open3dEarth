# MAPS-1 BRIEF: where do Apple, Google and Bing get their map imagery and data, and which open and free sources can Open3DEarth use?

## Requirement (project owner's words, abridged)
Find and review where Apple Maps, Google Maps/Earth and Bing Maps get their map imagery and data from, then list all the open and free
sources we can use. Open3DEarth is a free, open-source (MIT) offline compiler that builds a geographically accurate, photorealistic Earth
for games, for every place on Earth. The main world may use only data that allows any use (including commercial, derivative works and
redistribution of compiled output); non-commercial or share-alike-restricted sources are listed separately. Silence on commercial use in
a licence is treated as usable by the owner (decision 2026-12-09), an explicit restriction still excludes.

## Questions
1. For each of Apple, Google, Bing (and optionally HERE, TomTom, Mapbox, Esri, Yandex, Baidu as context): where do these come from, per layer?
   Layers: base map vector data (roads, buildings, POIs, addresses), satellite and aerial imagery, oblique/45-degree imagery, street-level imagery,
   terrain/elevation, 3D buildings and photogrammetry meshes, land cover/vegetation/trees, indoor, traffic, place data.
   Name the actual suppliers/providers (government agencies, commercial imagers, OSM, crowd data, own fleets: vans, planes, satellites) and say
   how it is known (the company's own attribution page, press release, terms, patents, credible reporting) with a URL. Separate "stated by the company"
   from "inferred from attribution strings".
2. For each upstream source that is open or free: who publishes it, coverage, resolution/accuracy, update cadence, format and access (bulk download, API,
   tile service), exact licence text and URL, attribution wording, any restriction (non-commercial, share-alike, no-derivatives, registration required, use only inside
   an app, rate limits), and whether OUR use (offline compile, derived game assets, redistributed compiled worlds) is allowed. Quote the licence sentence.
3. Build the complete list of open/free sources usable by us, grouped by layer, global ones first, then by region/country (US, Canada, EU/Nordic/Netherlands/Germany/France/UK,
   Japan, Australia/NZ, Latin America, Africa, Asia where something exists). Include: OSM and derivatives (Overture Maps, Microsoft/Google open building footprints, OpenAddresses),
   Copernicus (DEM, Sentinel, land cover), NASA/USGS (SRTM, NASADEM, 3DEP, Landsat, NAIP), national mapping agencies with open data, open aerial/oblique/street imagery
   (Mapillary, KartaView, OpenAerialMap, Wikimedia Commons, national orthos), open 3D city models, lidar archives (OpenTopography etc.), open land-cover (ESA WorldCover, Dynamic World,
   NLCD, Corine), tree and canopy data, material/texture libraries (CC0), and anything else a reader would not think of.
4. Mark each: A = any use incl. commercial and redistribution OK; B = attribution or share-alike conditions that still allow the main world (say which); C = non-commercial/restricted/research-only (listed separately); D = unclear.
5. Which gaps remain (no open source for a layer in a region), and which source categories do the big three use that have NO open equivalent?
6. Which sources are NOT yet in the project (check research/places/DATA_SOURCES.md, docs/DATA_AVAILABILITY.md, docs/DATA_LICENSING.md, compiler/terms/registry.json) and would add most value, ranked, with effort and risk.

## Rules
Label every claim PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION with a URL (and access date). Never invent citations, coverage or licence text; "insufficient evidence" is valid.
Quote licence sentences from the primary source page, do not paraphrase from memory. Do not rely on a single blog for a licence. Not legal advice; flag unclear readings.
Do NOT download datasets or tiles (reading web pages and metadata only), create no accounts, send no emails, spend nothing. No private data, addresses or personal details in anything written or searched.
Read-only on the repository except your own output file. Use the report template research/templates/REPORT_TEMPLATE.md (11 sections) plus one table per layer with columns:
source | publisher | coverage | resolution | licence (quoted) | class A/B/C/D | access | in project already (Y/N) | evidence label + URL.
Write your report to the path assigned to you; end with a 10-line summary.
