# RESEARCH REPORT: bridge source survey for Rotterdam, Bergen and in general (BRG-1)

- Task: BRG-1   Workstream: transport/structures   Author model: Claude Opus 5.5 (licence look-ups by sub-agent
  BRG-1-SRC, Sonnet)   Date: 2026-12-04
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION.
- In the licence column, PUBLISHED means a primary page was read on 2026-12-04. UNVERIFIED means the page failed,
  needed a login, or only secondary text was seen.
- Nothing was downloaded in this task (0 MB). Every count below comes from files already on disk.

## 1. Executive summary
- Bergen: NVDB type 60 is the strongest bridge source on disk. Each object carries a structure type, length, width,
  material and year; most also carry a longest span. NLOD 2.0 is recorded at acquisition.
- Rotterdam: no on-disk source states a structure type. Measured deck geometry comes from AHN4 point clouds (class
  26, LOCAL-MEASURED) through PC-1. BGT gives deck and pier footprints (CC0 1.0).
- OSM tags no bridge:structure in either slice (0 of 63 bridge ways). The Erasmusbrug carries only bridge=yes.
- Imagery:
  - Dutch 25 cm aerial orthophotos are reported as CC BY 4.0 (UNVERIFIED).
  - Norge i bilder is a licensed product, not open (PUBLISHED, Kartverket terms).
  - Street-level imagery (Mapillary, KartaView, Panoramax) is CC BY-SA, or has open terms questions (R-014b).
  - Cyclomedia is commercial (UNVERIFIED).
  - No imagery source is cleared for redistributed derived bridge geometry.
- Named bridges that are NOT in the 1 km slices: Willemsbrug, De Hef, Puddefjordsbroen. Their types are not claimed
  here. The Nygardstangen bridges and Nonnekloppen are present.

## 2. Requirements and invariants addressed
User addendum 2026-12-04, bridges:
- observation-based reconstruction from LiDAR, inventories, aerial imagery and legal street-level imagery;
- quality levels that depend on the sources available;
- measured, inferred and procedural values kept distinct.

The contract is in compiler/real/DESIGN_BRG1.md.

## 3. What is on disk (LOCAL-MEASURED)

### Bergen slice (EPSG:25833 bbox -31670..-30670, 6733100..6734100)

NVDB vegobjekter 60 "Bru": 17 objects. The properties seen across them are:
- Byggverkstype, Brukategori, Lengde, Bredde (16/17), Lengste spenn (12/17);
- Materialtype, Byggeår, Status, Eier, Brutusnummer;
- load ratings (Bruksl./Sv);
- no clearance and no support positions.

The 17 objects:

| NVDB id | name | Byggverkstype -> structure_type | length / width m | notes |
|---|---|---|---|---|
| 272321376, 272321374 | Nygardstangen viad V / H | Kassebru (415) -> box_girder | 486 / 10.5, 477 / 10.5 | form multi_span_viaduct |
| 272321377, 272321379 | Nygardstangen III / IV | Kassebru (415) | 209.9 / 6.96, 188 / 6.96 | ramps |
| 272321420, 272321383, 272321381, 272321386, 272321214 | Nygardstangen I h / I v / II v / II h / V | Kassebru (415) | 47-61 / 6.8-17.25 | interchange links |
| 703759791 | Nonnekloppen | Kassebru (435), steel, G/S-bru | 79.5 / 6.93 | REF-2 accepted |
| 1017744656 | Hansaparken halvbru | Platebru (211) -> slab | 104 / 6.05 | built 2025, not emitted (never_clears_ground) |
| 272320756, 272321096 | Busstasjonen, Parkeringshus | Kulvert (111), "Bru i fylling" -> culvert | 4.9 / 4.3, 4.6 / 4.0 | not emitted (never_clears_ground) |
| 272321285, 272321217, 272321219 | Floyfjell sor, Nygard fra / mot sentrum | Tunnelportal (952/953) -> portal_lid | 42 / 28.4, 67, 84 | lid over a tunnel mouth |
| 272321215 | Nygardstangen VI | Stottemur (910) -> retaining | 87 | not_a_deck |

Other Bergen sources:
- NVDB deck evidence (Hoydedata DOM vs NVDB Z): 17 records. Example: Nonnekloppen DOM - NVDB median 47 mm, robust
  SD 27 mm. Hoydedata point clouds were NOT obtained: the LaserInnsyn export needs an e-mail or a login.
- OSM: 25 bridge ways:
  - Nygardstangen bru: 10 trunk/trunk_link ways, 830 m;
  - Nygardstangen viadukt: 8 ways, 1018 m;
  - Nonnestien cycleway: 77 m;
  - 6 footway/service ways.
  - One man_made=bridge relation with no structure tag.
  - 0 bridge:structure tags. 3 tunnel=culvert waterways.
- N50 (zip, 9.9 MB): not inspected for bridges in this task.

### Rotterdam slice (RD bbox 92300..93300, 435400..436400)
- BGT overbruggingsdeel: 32 parts (dek 11 at relative levels 1 and 3; pijler 21). hoort_bij_typeoverbrugging is
  "waardeOnbekend" on all 32. overbrugging_is_beweegbaar is set on 3 decks (false).
- BGT kunstwerkdeel: 55 parts (29 pontoon, 20 jetty, 6 lock). Also tunneldeel 3 and scheiding (wall / quay wall) 239.
- NWB wegvakken: 249 (no structure attributes; rel_hoogte set on 7).
- PC-1 (AHN4 tiles 37HN1_03/_08/_09, CC0): 30 deck groups (12 fitted, 2 poor_fit, 16 insufficient_evidence).
  - Erasmusbrug group deckgrp-710e805d: 805 m, 161 segments, crossfall up to 1.5 %.
  - AHN class 26 holds 1,029,201 points inside its deck polygons, against 124,577 class-2 points. Class 26 is
    therefore the deck class (LOCAL-MEASURED, not a published code table).
- OSM: 38 bridge ways:
  - Erasmusbrug: 7 ways, bridge=yes, layer 2, NO bridge:structure, NO bridge:movable.
  - Rijnhavenbrug: man_made=bridge with bridge:movable=bascule (the only structure-relevant tag in either slice).
  - Nieuwe Leuvebrug.
  - 20 footway, 2 tram.
  - No railway bridge in either slice.
- A railway overpass case therefore needs a slice extension or a synthetic fixture. A synthetic fixture was used.

## 4. Candidate sources by capability (general; licence state as of 2026-12-04)

| source | provides for bridges | licence | label |
|---|---|---|---|
| NVDB type 60 Bru (NO) | type, length, width, longest span, material, year, owner; Brutus id | NLOD 2.0 recorded at acquisition (provenance.json). data.norge.no "bridges" record says open licence / NLOD (record unpublished 2025-09-18) | licence PUBLISHED (catalogue record); property list from data on disk; datakatalog pages returned HTTP 400 |
| NVDB related types (rails, height restriction, clearance) | possibly railings and clearance | as NVDB | UNVERIFIED (type ids not confirmed) |
| Brutus (Statens vegvesen bridge management) | spans, supports, drawings? | not found | insufficient evidence |
| BGT overbruggingsdeel / pijler (NL) | deck and pier footprints, relative level, movable flag | CC0 1.0 (provenance.json at acquisition) | value lists UNVERIFIED (IMGeo pages 404) |
| NWB Wegen (NL) | road axis for refline; no structure data | CC0 1.0 (provenance) | as acquired |
| Rijkswaterstaat FIS / vaarweginformatie (NL) | bridge clearances, opening data for fairways | related RWS datasets listed as CC0 1.0; the feed itself has no licence seen | UNVERIFIED |
| RWS DISK / kunstwerken | structure inventory | not found publicly | insufficient evidence |
| AHN4 point cloud (NL) | measured deck surface (class 26), possibly piers and members | AHN DTM record on data.overheid.nl: CC0 1.0 (PUBLISHED); point cloud licence UNVERIFIED (R-014 open question). Whole-tile LAZ is 8 GB per tile (LOCAL, SKIPPED.json) | class number LOCAL-MEASURED |
| 3D Basisvoorziening (NL) | buildings + terrain/water/roads from BGT; DSM 8/20 cm point clouds | CC BY 4.0 (PUBLISHED, PDOK OGC API) | no bridge collection listed (PUBLISHED); it inherits AHN lineage (one source, SYNTHESIS s1.4) |
| Hoydedata / Nasjonal hoydemodell (NO) | DTM/DOM on disk; point clouds need registration | CC BY 4.0 per DATA-1 records; point-cloud licence and bridge class UNVERIFIED | export blocked (registration) |
| FKB (NO) | bridge outlines | not stated on Kartverket terms pages | UNVERIFIED (FKB is generally restricted; SPECULATION until checked) |
| OSM | bridge outline (man_made=bridge), structure/support/movable tags (wiki values PUBLISHED), layer | ODbL 1.0 | tag coverage in our slices: 0 structure tags (LOCAL-MEASURED) |
| Wikidata | structure type, spans (BNE uses it) | CC0 (not re-verified here) | UNVERIFIED in this task |
| FHWA NBI (US) | structure type, spans, clearances | R-014: no licence statement | as R-014 |
| PDOK / Beeldmateriaal 25 cm ortho (NL) | deck outline, members seen from above, markings | CC BY 4.0 per search summaries and a GEE catalogue; primary pages 404 | UNVERIFIED |
| Norge i bilder (NO) | ortho | "licensed product". Screenshots are allowed with credit. Copying from WMS z12-20 may need the rights holder's permission | PUBLISHED: not open; derived data not cleared |
| Mapillary | street imagery | CC BY-SA 4.0 imagery; ToU behind a login; derived geometry UNCLEAR-BLOCKING | R-014b |
| KartaView / Panoramax | street imagery | CC BY-SA 4.0 (wiki); Panoramax adds a grant for non-photographic derivatives on the OSM-FR instance | UNVERIFIED (own terms pages not read) |
| Cyclomedia / StreetSmart | street imagery | commercial | UNVERIFIED; not usable without a contract (not pursued) |

## 5. Comparative evaluation (DEDUCED)
L0/L1 coverage:
- Bergen: NVDB plus refline gives L1 now.
- Rotterdam: PC-1 measured decks give L1 geometry with structure_type unknown.

L2:
- Bergen: NVDB "Lengste spenn" bounds the span. Positions need point clouds (blocked) or BGT/OSM piers.
- Rotterdam: BGT pijler footprints (21) give OBSERVED pier positions.

L3/L4:
- Type-specific members need a type source. In Bergen it is NVDB. In Rotterdam none is on disk; Wikidata or OSM
  outline tags would be needed, and their licences are open or ODbL respectively.
- Members also need LiDAR classes, or imagery whose derived-data terms are cleared. None is cleared today.

## 6. Failure modes and limitations
- Inventory lengths are along the structure axis. Comparing them with the plan length needs the same axis (NVDB
  "egengeometri" is false on the evidence records).
- OSM layer is ordinal, not a height.
- The BGT relative level is ordinal (Erasmusbrug decks are at level 3).
- Single-source robust fits fail on contiguous contamination (dem_filled_underpass, LOCAL-MEASURED 6.26 m).
- Licence gaps block every imagery-derived feature for redistribution.

## 7. Cross-system dependencies
- REF-2/REF-3 own carried surfaces.
- The junction/road-link model (not built) owns merges and portal ends.
- MARK-1 owns markings on the same z(s, t).
- LIC owns the licence register.
- DATA-x owns acquisitions. The AHN LAZ subtile cache is shared with PC-1.

## 8. Experiments (criteria set before running)
- E1: BGT pijler footprints vs PC-1 deck gaps on 12 fitted Rotterdam groups. Accept as an L2 source if 100 % of
  piers fall under a deck and the inter-pier distance is less than or equal to the PC-1 deck length.
- E2: NVDB Lengste spenn vs refline/M2 unsupported span on 12 Bergen bridges. This is already a validator input
  (clearance.bridge_support).
- E3: PDOK 25 cm ortho licence. Read the beeldmateriaal.nl primary page manually before any use.

## 9. Recommendations
- Use NVDB (Bergen) and PC-1 + BGT (Rotterdam) for L1/L2 now.
- Keep structure_type unknown where no source says otherwise.
- Do not use Norge i bilder, Mapillary-derived or Cyclomedia data for redistributed geometry.
- Insufficient evidence on Brutus, DISK, NVDB clearance types and FKB terms.

## 10. Unresolved questions
1. Is the PDOK ortho licence CC BY 4.0, and does the 7.5/8 cm variant differ?
2. Which NVDB types hold clearance (seilingshøyde / fri høyde) and railings?
3. What is the AHN4 point-cloud licence (CC0 or CC BY)?
4. Do the Hoydedata class codes include a bridge class?
5. What is the FKB licence?

## 11. Primary-source references (read 2026-12-04 by BRG-1-SRC unless "on disk")
- https://www.kartverket.no/api-og-data/vilkar-for-bruk and https://www.kartverket.no/en/api-and-data/terms-of-use
  (Kartverket CC BY 4.0; Norge i bilder licensed)
- https://data.norge.no/en/datasets/3e2d4667-bbfc-42a3-b518-00afd3832bdd/bridges (NVDB bridges record, NLOD link)
- https://api.pdok.nl/kadaster/3d-basisvoorziening/ogc/v1/collections?f=json (CC BY 4.0, collections)
- https://data.overheid.nl/dataset/47567-actueel-hoogtebestand-nederland--ahn--dtm (AHN DTM CC0 1.0)
- https://wiki.openstreetmap.org/wiki/Key:bridge:structure, Key:bridge:support, Key:bridge:movable,
  Tag:man_made=bridge (documentation); https://www.openstreetmap.org/copyright (ODbL 1.0)
- On disk: provenance.json next to every raw file (NVDB NLOD 2.0, BGT/NWB/AHN CC0 1.0, OSM ODbL 1.0, Hoydedata
  CC BY 4.0 per DATA-1); research/reports/R-014*.md (Mapillary, KartaView, NBI)
- Failed (HTTP 400/404): nvdbapiles.atlas.vegvesen.no/vegobjekttyper/60, beeldmateriaal.nl/open-data, ahn.nl/*,
  docs.geostandaarden.nl IMGeo, aquo.nl Brug, data.overheid.nl records 54436 / 56588.
Not legal advice.
