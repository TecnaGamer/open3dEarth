# RESEARCH REPORT: Rotterdam textured 3D model for a demo block in rotterdam_slice1

- Task: DEMO-1   Workstream: demo / appearance   Author model: claude-sonnet-5-5   Date: 2026-12-07
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION

1. **Executive summary**
- Technically usable. Public, no account, no e-mail: textured LOD2 buildings as 3D Tiles. Whole slice sample downloaded (851 MB on disk). LOCAL-MEASURED
- Facades: median 18.7 texels/m (about 5.4 cm per texel); roofs 19.6 (5.1 cm). Windows, frames, doors and brick colour read well. LOCAL-MEASURED
- Textures are projected aerial photos: roofs and trees of things in front are painted onto some walls, and sun and shadow are baked in. LOCAL-MEASURED (visual)
- Licence is **not cleared**: two official sources conflict and neither names the 3D Tiles export. Local evaluation only until the owner resolves it. PUBLISHED
- Exact flight date: insufficient evidence.

2. **Requirements and problem IDs**: appearance gap and step 1 of the coordinator recommendation in
`research/direction-review-2026-12-07/SYNTHESIS.md`.

3. **Existing sources: access routes** (all PUBLISHED unless labelled)

| Route | Textures | Account / e-mail | Note |
|---|---|---|---|
| 3D Tiles used by the viewer ("Gebouwen LOD2 texture - Actueel"): `https://www.3drotterdam.nl/datasource-data/3adbe5af-d05c-475a-b34c-59e69ba8dadc/tileset.json` | yes | no | **use this one**; files dated 2025-12-16 (LOCAL-MEASURED) |
| 3D Tiles linked on rotterdam.nl/rotterdam-in-3d (`.../a6aee273-9406-41c4-a504-de2a59f7d514/tileset.json`) | yes | no | old: files dated 2019-11-22 (LOCAL-MEASURED) |
| Per-neighbourhood zips `https://www.3drotterdam.nl/global/download/citygml/<Buurt>.zip` (also skp, dwg) | CityGML: **none** (0 texture elements in Cool, Stadsdriehoek, Nieuwe Werk, LOCAL-MEASURED); skp/dwg not opened | no | files dated 2026-06-08 |
| Viewer export tool (OBJ, FBX, glTF, CityGML ...), area-limited | option exists | **needs e-mail address and accepting terms of use** (DEDUCED from viewer config) | not used; terms text not seen |
| Order form for large areas | ? | contact | not used |

Bridges, textured: `.../69926a30-444d-46bb-995e-bb14b151d3ab/tileset.json`. Trees, textured, viewer layer:
`.../8c6167e5-e84b-4b57-9c03-b8b7bcc3a2b7/tileset.json` (there is also a separate private-trees layer, not fetched).

4. **Candidate approaches** for using it
- A. Take their textured LOD2 building meshes as they are, matched to our footprints by BAG id (tile ids are `BAG_0599...`, LOCAL-MEASURED).
- B. Keep our 3DBAG geometry and re-project / bake their textures onto it.
- C. Do not use it; CC0 facade materials plus PDOK aerial photo on roofs.

5. **Comparative evaluation**

Sample (LOCAL-MEASURED; leaf and parent tiles intersecting the slice):

| Layer | Format | Files | Bytes (as served, gzip) | Textures |
|---|---|---|---|---|
| buildings, Actueel | b3dm + glTF 2.0, no Draco, embedded JPEG | 190 (108 leaf) | 828 MB | 838 leaf images, mostly 1024x1024; 705 MB JPEG |
| buildings, page link (2019) | cmpt/b3dm, legacy shader materials | 81 (45 leaf) | 38 MB | 48 images, up to 2048x2048 |
| bridges | b3dm | 6 (2 leaf) | 2.3 MB | 4 images |
| trees | i3dm instances of 6 prototype glb | 38 + 6 | 1.3 MB | 128x128 / 256x128 PNG; 1070 instances in the leaf tiles (extend past the slice) |

Texel density, buildings Actueel, triangles with centroid inside the slice, weighted by area (LOCAL-MEASURED).
Facade = normal within about 11.5 degrees of horizontal; roof = upward component above 0.5; slivers under 0.05 m2 skipped.

| | area m2 | untextured m2 | p10 | p25 | p50 | p75 | p90 (texels/m) |
|---|---|---|---|---|---|---|---|
| facade | 771,481 | 3,720 (0.5%) | 9.5 | 13.9 | 18.7 | 20.3 | 21.4 |
| roof | 156,313 | 0 | 10.9 | 14.5 | 19.6 | 20.4 | 21.9 |

This is nominal sampling density. True optical sharpness is lower or equal and was not measured (DEDUCED).

Visual check: 16 street-facing facades (outward side over a BGT `wegdeel` polygon), rectified at 5 cm, spread across
the candidate list (209), not a random sample. By eye: 12 clean or nearly so, 1 heavily crossed by bare tree branches,
3 with a large area showing another building's roof or wall (LOCAL-MEASURED, one observer). A first, unfiltered set of 8
walls was mostly roofs or road painted onto walls, so non-street walls (courtyard, rear, party walls) are often wrong.
Several facades are very dark (shaded side) or washed out (sunlit).

Licence texts (PUBLISHED; not legal advice):
- data.overheid.nl dataset `10230-rotterdam-3d`: `license_title` "Publiek domein",
  `http://creativecommons.org/publicdomain/mark/1.0/deed.nl`; description "De panden in Rotterdam zijn op basis van de BAG
  en Laseraltimetrie gemodelleerd inclusief texturen op basis van een luchtfoto". Textures are mentioned. But the record
  dates from 2009 metadata, its tag is CityGML, and its links point to a rotterdam.nl page, not to any tileset.
- 3drotterdam.nl viewer imprint: "**Copyright:** Alle rechten voorbehouden. Alle inhoud (tekst, afbeeldingen, grafieken,
  animaties) is auteursrechtelijk beschermd. Ze mogen zonder toestemming van de Gemeente Rotterdam niet voor commerciele
  doeleinden worden gekopieerd, verspreid of gewijzigd." The same viewer also says "Er kunnen geen rechten worden
  ontleend aan het gebruik van de data", and that most 3D data is available to everyone to use in their own software.
- rotterdam.nl/rotterdam-in-3d: "Gemeente Rotterdam stelt het 3D-stadsmodel van Rotterdam vrij ter beschikking aan
  iedereen die daarmee aan de slag wil gaan." (names gamers among users).
- rotterdam.nl/proclaimer: "Alle data op Rotterdam.nl zijn volledig openbaar en mogen hergebruikt worden." Third-party
  copyright excepted. It speaks about rotterdam.nl, not 3drotterdam.nl. The municipality says buildings are made with an
  external party; whether that party holds rights in the textures is unknown.

Capture date: the viewer text says height data and aerial photos are taken once a year, usually March or April, and
textures are added at the yearly update (PUBLISHED). Building `creationDate` values are mostly 2024-10-28 / 2024-11-01,
some 2025-12 (LOCAL-MEASURED); these are model dates. Leafless trees in the photos fit early spring. Spring 2024 or 2025
is a HYPOTHESIS; no flight date was found.

6. **Failure modes and limitations**
- Occlusion painting, baked lighting, trees and street objects burnt into ground floors. At walking distance the ground
  floor is the weakest part (visual judgement).
- The viewer says buildings changed during the year lose their texture and export grey (PUBLISHED).
- Coordinates are earth-centred with a local origin (`RTC_CENTER`), not RD/NAP (LOCAL-MEASURED). Joining to our slice
  needs an RDNAP transform; no pyproj here. This work used an approximate series (selection only, not for placement).
- No check of geometric agreement with our 3DBAG buildings or ground heights. Bridge coverage not inspected visually.
  Tree prototypes are tiny generic textures: not a recognisable-vegetation source (DEDUCED).
- Tile URLs are unversioned and can change; the manifest hashes pin this copy.

7. **Cross-system dependencies**: material/UV binding and the engine adapter (SYNTHESIS); roughly 800 textures of
1024x1024 for 1 km2 will need atlas/LOD thought for BeamNG (ESTIMATE). Provenance records must carry the licence state.

8. **Recommended experiments and acceptance criteria** (proposed, not run)
- E1: one block, approach A, BAG-id match. Pass: footprint offset against our buildings median under 0.5 m, textures
  visible in BeamNG, and owner judges the block recognisable from the fixed street cameras.
- E2: count street-facing facade area with occlusion painting on the chosen route; set a threshold before looking.

9. **Recommendations supported by evidence**
- Worth using for a private, local demo block: best facade evidence found so far for this slice. No other source was
  compared in this task.
- Do not publish, commit or ship anything derived from the textures until the municipality confirms in writing which
  licence applies. Contacting them (3d@rotterdam.nl) is outward contact and is the owner's decision.

10. **Unresolved questions**: licence for the 3D Tiles textures (commercial use, redistribution, modification);
third-party rights; flight date; terms shown by the export tool.

11. **Primary-source references** (accessed 2026-12-07; copies of 1, 2, 3, 4 under the data directory `licence/`)
1. https://www.rotterdam.nl/rotterdam-in-3d
2. https://www.rotterdam.nl/proclaimer
3. https://data.overheid.nl/data/api/3/action/package_show?id=10230-rotterdam-3d (Public Domain Mark 1.0 claimed)
4. https://www.3drotterdam.nl/app.config.json and the three `configs/*.json` it lists (imprint, help text, layer list)
5. https://www.3drotterdam.nl/global/download/Buurten_download.json

Data: `~/open3dearth-data/raw/demo1-rotterdam-3d_2026-12-07/` (`README.txt`, `MANIFEST.json` with URL, time, sha256;
MANIFEST sha256 `46e8354ddb05ff5cd8ad7d36e023d684568ebf9d26b1361d3bf2f15f8dca13d0`). Example images in `examples/`
(`street_sheet.png`, `street_0..15.png`, `contact_sheet.png` = unfiltered walls). Nothing from the download was executed.
