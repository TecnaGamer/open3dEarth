# MAPS-1 FINAL: where Apple, Google and Bing get their map data, and which open and free sources we can use

Method: two independent researchers of different model families (claude-r1.md, codex-r1.md), a comparer (compare-r1.md, 23 numbered disagreements, 19 claims re-read), a Codex adjudication
from primary pages (codex-r2.md). One adjudication round was enough; nothing here was decided by the coordinator. Labels as in AGENTS.md. Not legal advice.
Full tables (12 layers, row by row with licence quotes, class and URL): compare-r1.md section 4 (merged master list), refined by codex-r2.md. This file is the summary and the decisions.

## 1. What the three big providers use (PUBLISHED credits; supplier-per-layer mostly DEDUCED from credit lines)
- All three assemble third-party data plus their own fleets. They own: camera cars and planes, phone-location data, and the pipelines that turn aerial photos into 3D meshes.
- Apple: OSM and TomTom credits (the two attribution revisions differ: only one names TomTom), Maxar-type imagery, own ground-survey vans.
- Google: agency and commercial imagery mosaic (Landsat documented), own and contributor Street View. Use of OSM by Google Maps generally is UNPROVEN.
- Bing: TomTom Orbis addresses, historical DigitalGlobe credits, acquired oblique and Streetside imagery. Vexcel as Bird's Eye supplier and Streetside removal are UNPROVEN.
- Their served products (tiles, 3D Tiles, APIs) cannot be a source for a redistributable world: class C (Google's Photorealistic 3D Tiles forbid caching and offline use).
- No open equivalent found for: recent sub-metre satellite imagery, 45-degree oblique imagery at scale, fleet street-level imagery, textured 3D meshes (only a few cities), traffic, indoor maps, reviews.

## 2. Open and free sources usable now (class A any use; class B attribution or notices only), ready to register (Codex list, primary pages)
B ESA WorldCover 2020/2021 (CC BY 4.0) | B Microsoft Global ML Building Footprints, direct CDLA release (carry the CDLA text) | A USDA NAIP (public domain; checked 2024 edition) | A Natural Earth |
A Poly Haven (CC0) | A ambientCG (CC0 1.0) | B GEBCO grid (acknowledgement) | B WRI/Meta canopy height CHMv2 (CC BY 4.0) | B Helsinki city OBJ mesh (CC BY 4.0) | B Foursquare OS Places (Apache 2.0).
Also class A/B, per the comparer and adjudication: Copernicus GLO-30/GLO-90 (needs a registry record, and the Article 6 notice and liability sentence must pass to anyone we redistribute to; the GLO-30 View Service
was restricted from 28 July 2026, which does not affect the data licence), NASADEM (A, NASA record), Landsat (A), NRW state mesh/LoD1/LoD2/DOP (A, dl-de/zero 2.0 per the state's own grant), Japan GSI and PLATEAU (B, PDL 1.0, verify per edition),
Dynamic World (B, CC BY 4.0; bulk access unproven), Google Open Buildings (B, CC BY option), IGN France, EOX Sentinel-2 2016 (B; 2018-2025 service layers are C), national open data under OGL/Etalab/dl-de (verify each product).
Ranked value for us (compare-r1.md section 6): WorldCover, GLO-30 record, Microsoft footprints, CC0 materials, canopy height, French stack, Open Buildings, German state 3D buildings, England 1 m lidar.

## 3. Restricted: listed separately (class C) or unresolved (class D)
C: Mapillary and KartaView image adaptations under BY-SA in the default main world; GlobalBuildingAtlas polygons, height maps, LoD1 (BY-NC); EOX 2018-2025 layers (BY-NC-SA); all served Apple, Google and Bing content.
D: OpenTopography as a catalogue (per-dataset licences), Danish Skraafoto release use, OGL-UK exact text (page unreadable; National Archives framework confirms commercial reuse with attribution),
Panoramax per instance, Foursquare "non-commercial categories" claim, Streetside removal.

## 4. Decisions for the project owner (the adjudication would not settle these)
1. **Mapillary (the corpus we already hold).** Image licence is CC BY-SA (confirmed). The Terms page could not be read by Codex, so Claude's quotes (s.12.1 commercial-purpose limit, s.5.1 data-mining ban, s.3.2 CC wins on conflict) are
   confirmed by the comparer but not by the adjudicator. Our use today: measurement only, images never shipped (image policy), CC BY-SA photo facts may ship OPEN with attribution (your 2026-12-09 decision). Proposal: keep that policy; do not ship image-derived textures or adaptations; accept that
   automated facts extraction from the held corpus stays "class D" until the effective Terms are read and the acquisition history is recorded. Decide: keep as is, or ask Mapillary in writing (needs your OK; outward contact).
2. **Share-alike (BY-SA) assets in the main world:** default no (class C). Only separately identifiable assets could ship under their own BY-SA terms in a clearly marked add-on package.
3. **ODbL data (OSM, Overture roads/buildings theme):** the compiled world may count as a Produced Work but might trigger an offer of the underlying database. Decide: approve a packaging design (a downstream offer and notices),
   or use only permissive substitutes (Microsoft footprints CDLA, national open data) for the default release. Until decided OSM stays "conditional".
4. **Microsoft footprints:** README says CDLA Permissive 2.0, Overture lists the same data as ODbL; we use the direct Microsoft release (class B).

## 5. Next steps (not started; need your go)
- Registry records and attribution entries for the ten ready sources plus GLO-30 (compiler/terms/registry.json), each with exact licence page, access date and edition pinned.
- Fetch plans with size estimates (no downloads done), starting with WorldCover and canopy height for Fells Point and Rotterdam to test tree and land-cover rules (trees are the biggest missing realism item).
- Re-read the unreadable terms (Mapillary Terms, OGL-UK, dl-de/zero, Panoramax FAQ) via a browser session when you want.
