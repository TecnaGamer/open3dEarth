# DIR-1 (fable) checkpoint 1, 2026-12-07

Done (repo side, read-only): AGENTS.md, BRIEF, all USER_DIRECTIVE files, VISION/REQUIREMENTS/DECISIONS/PROJECT_STATE/RISKS/
DATA_POLICY/THIRD_PARTY, BACKLOG head, TASKS tail, PROGRESS_REPORT_2026-12-03, LICENSING_DECISION_SUMMARY, VALIDATOR_TRIAGE head,
NATIVE_SWITCHOVER head, materials.py, R-027 head, BNE_REUSE head, BNE README head, git log (212 commits, 2026-12-03..07).
Renders viewed: out/int3/render/rot_base/contact_sheet.png, rot_ground/contact_sheet.png, int1/rot_04_street_A.jpg, int1/ber_02_oblique_SE.jpg.

Evidence gathered (LOCAL-MEASURED unless noted):
- Project age 5 days; commits/day 103, 38, 11, 22, 38. Code: compiler non-test 34.9k lines py, tests 19.2k, native 3.9k rs, tools 9.0k, markdown 33.9k lines; 238 handoffs; 37 review files, 34 contain CHANGES-REQUIRED.
- Renders are flat-colour untextured greybox: no textures, no facades/windows, trees = brown cylinders, 1 km2 slices, three.js debug viewer. materials.py: "no textures shipped". No engine exporter in compiler/ (no BeamNG/Unreal/Godot code).
- Raw data on disk about 100 MB total; no imagery used except one 8 cm ortho crop for markings; no point cloud colour; no street-level imagery.
- TERR-3: 7 review rounds all CHANGES-REQUIRED, parked then resumed; RUST gate: RUST-2..5, RUST-5 reverted. Validators: Bergen 26 / Rotterdam 22 failing subchecks; refline decks 1/13 accepted.
- BNE (earlier project) is released, planet-wide, textured from Sentinel-2/orthophotos.

Remaining: web research (data sources NL/NO/other regions/global; splats/photogrammetry/mesh extraction; local generative models + licences; ROCm state; BeamNG level format/limits; 3D Tiles), then write research/direction-review-2026-12-07/fable.md, then 8-line hand-back.
No failed attempts. No files written besides this one.

## Checkpoint 2 (about 45 tool calls)
Web pages opened so far (PUBLISHED): 3d.kadaster.nl/productbeschrijving (8 products; LoD2.2 buildings, DSM 8 cm/20 cm LAZ from aerial photos; no textures; licence not on that page);
beeldmateriaal.nl/dataroom (ortho 7.5 cm + 25 cm RGB/CIR and STEREO images open, CC BY 4.0; oblique not mentioned);
data.overheid.nl Amsterdam panoramas (CC BY 4.0, API, last updated 2023-06-02); mlit.go.jp/plateau/en (250+ cities, CityGML; licence not on page);
rocm.docs.amd.com Radeon Linux matrix (ROCm 7.2.1; "select 7000 series", 7900 XTX not named on page); github.com/ArthurBrussee/brush (Apache-2.0, AMD ok, splats only, no mesh export);
arxiv 2411.00771 abstract (CityGaussianV2); arxiv 2504.05249 abstract (Texture2LoD3).
Search-only leads (not opened; mark as such): Rotterdam 3D textured LoD2 (CC BY 4.0 per third party), Helsinki mesh, swisstopo, Mapillary CC BY-SA, Panoramax per-picture licences,
Meta/WRI canopy height CC BY 4.0, GlobalBuildingAtlas CC BY-NC (unusable for distributed products).
Remaining web: generative model licences (SDXL/FLUX/TRELLIS/Hunyuan3D), CC0 PBR libraries, MSFS approach, BeamNG level limits (local BNE docs), 3DEP/NYC, Norway point cloud licence (local provenance file).
