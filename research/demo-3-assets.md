# RESEARCH REPORT: DEMO-3 assets for the drivable Rotterdam street

- Task: DEMO-3   Workstream: data acquisition (Decision AA)   Author model: claude-sonnet-5-5   Date: 2026-12-07
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION

1. **Executive summary**
   - LOCAL-MEASURED: 21 CC0 material sets (ambientCG, 2K JPG) in `/home/tecnagamer/open3dearth-data/raw/materials/` (328 MB on disk, 555 MB downloaded).
   - LOCAL-MEASURED: 2025 aerial orthophoto, 0.08 m, 25 tiles of 2500 px, full slice bbox, in `/home/tecnagamer/open3dearth-data/raw/ortho_rotterdam/` (14 MB).
   - PUBLISHED: ortho licence CC BY 4.0, attribution required ("Naamsvermelding verplicht, Beeldmateriaal.nl").
   - Not obtained: water normal map; a real bitumen roof texture (proxy used).

2. **Requirements and problem IDs**: DECISIONS.md AA item 1 (recognisable, drivable street); DATA_POLICY.md (data outside Git, licence records).

3. **Existing research and implementations**: ambientCG (documented API v2 `full_json`; assets CC0). PDOK WMS `hwh/luchtfotorgb/wms/v1_0`.

4. **Candidate approaches**
   - Textures: ambientCG or Poly Haven. Only ambientCG was used (one licence, one API). Poly Haven was not evaluated.
   - Ortho: PDOK WMS GetMap (used) or original files from the beeldmateriaal.nl dataroom (not tried; account requirement and sizes unknown).

5. **Comparative evaluation**
   - Year: 2025 and 2026 HR layers were compared on one street crop. LOCAL-MEASURED (visual, one crop): 2025 has the street lit, 2026 has it in deep shadow. 2025 chosen.
   - Resolution: PUBLISHED: 2025 was flown at 5 cm only in blocks 3, 4 and 5, otherwise 8 cm. DEDUCED from the block map: Rotterdam (block 1 or 8) is 8 cm. No open 7.5 cm or 5 cm source for 2025 Rotterdam was identified; earlier 7.5 cm years were not compared.

   Material sets (`name` = directory; sizes from the manifest):

   | name | asset id | repeat (m) |
   |---|---|---|
   | asphalt | Asphalt015 | unpublished, ESTIMATE 2 |
   | asphalt_red | Asphalt029A | unpublished, ESTIMATE 2 |
   | paving_block | PavingStones108 | 2.4 |
   | paving_brick_red | PavingStones114 | 1.6 |
   | open_paving | Ground075 | 0.9 |
   | ballast_gravel | Gravel022 | 1.5 |
   | grass | Grass004 | 1.4 |
   | shrub_ground | Ground037 | 2.1 |
   | soil | Ground048 | 1.4 |
   | sand | Ground054 | 3.5 |
   | concrete | Concrete034 | 1.1 x 0.55 |
   | kerb_stone | Concrete046 | 2.4 |
   | masonry | Bricks089 | 2.2 x 1.1 |
   | facade_brick | Bricks051 | 1.25 |
   | facade_window | Facade018A | 13 |
   | facade_glass | Facade006 | unpublished, ESTIMATE 13 |
   | roof_tile | RoofingTiles014A | 2.9 |
   | roof_tile_dark | RoofingTiles013A | 2.9 |
   | roof_flat (proxy) | Asphalt010 | unpublished, ESTIMATE 2 |
   | bark | Bark014 | 1.2 |
   | foliage | LeafSet024 | 0.4 |

6. **Failure modes and limitations**
   - Normals are the OpenGL (+Y) variant. A DirectX-convention consumer must flip green. Which one BeamNG expects was not checked.
   - Some sets also carry `opacity`, `ao` or `metalness`. `foliage` is a loose leaf atlas, not a composed branch card.
   - Repeat sizes: the unit of ambientCG `dimensionX/Y` is DEDUCED to be cm.
   - `materials.py` has ids not covered here (water, road_marking, facade_generic, steel_galvanized, lamp_emissive, timber, sign_face). `facade_generic` maps naturally to facade_brick or facade_window (consumer's choice). The new names paving_brick_red, kerb_stone, facade_*, roof_* have no material id yet.
   - Ortho: the server returns JPEG, about 0.7 bit/pixel average (LOCAL-MEASURED), so expect compression softness. Hard building and bridge shadows are baked in. PUBLISHED: tall buildings and structures are not corrected for lean, so roofs and the bridge deck are displaced. Exact flight date unknown (year only). Parked and moving vehicles are in the image.

7. **Cross-system dependencies**: material binding and any new material ids belong to `compiler/real/materials.py`. Any product that shows ortho pixels must carry the attribution. The repo is public: do not commit these files.

8. **Recommended experiments and acceptance criteria**: overlay BGT kerb lines on the ortho tiles along the demo street; accept if the offset at ground level is under 0.3 m (not run here).

9. **Recommendations supported by evidence**: use the ortho for ground colour and layout reference; do not project it onto facades or the bridge deck without checking displacement.

10. **Unresolved questions**: water normal source (a procedural one is an option); bitumen roof texture; normal convention in BeamNG.

11. **Primary-source references** (accessed 2026-12-07)
    - https://docs.ambientcg.com/license/ (CC0 1.0)
    - https://docs.ambientcg.com/api/
    - https://service.pdok.nl/hwh/luchtfotorgb/wms/v1_0 (capabilities: Fees None, keyword "open data cc-by"; copy saved beside the tiles)
    - https://www.nationaalgeoregister.nl/geonetwork/srv/api/records/bc9b2d88-9d6b-46c9-ad0e-23f0b7da657c (2025 HR orthophoto record: CC BY 4.0, attribution to Beeldmateriaal.nl; copy saved beside the tiles)
    - https://github.com/kadaster/metagegevens-voorbeelden/raw/master/Beeldmateriaal_blokindeling_2025.jpg (block map linked from the record)

Licence readings here are not legal advice.
