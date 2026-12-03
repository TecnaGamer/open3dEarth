# Visual + size baseline of the existing compiled scenes (VIS-1, 2026-12-03)

Builds (read-only): `/home/tecnagamer/open3dearth-data/out/current/{rotterdam,bergen}/build`. No git repo exists here, so "commit" = the compiler
build commit digest (CURRENT): rotterdam `sha256:57f09ae816...` (release `cdcd38e091...`), bergen `sha256:81bfcbe936...` (release `f1cb91251e...`).
All numbers LOCAL-MEASURED unless labelled. Renderer: tools/visual/ (three.js r147 vendored copy driven by headless Chromium/SwiftShader; no installs, requirements.lock unchanged).

Reproduce:
`PY=/home/tecnagamer/open3dearth-data/envs/py/bin/python; nice -n 19 $PY -I -B tools/visual/render_baseline.py --release <build dir> --region compiler/real/regions/<region>.json --out <dir> --jobs 4 --analyse`
(views listed in tools/visual/views/<region>.json; ~45 s per region). Outputs: `out/baseline/<region>/*.png` (1600x1000, label = region | commit | release | date | view [mode]),
`contact_sheet.png`, `views_resolved.json`, `diagnostics.json`. Selected screens: docs/screens/baseline/.

## Sizes (bytes), separately per region
| item | rotterdam_slice1 | bergen_slice1 |
|---|---|---|
| visual.glb | 28,347,228 | 16,829,716 |
| collision.o3col | 43,094,256 | 25,803,544 |
| features.json | 56,157,654 | 32,525,502 |
| manifest.json | 519,722 | 263,421 |
| provenance.json | 7,082,689 | 3,738,742 |
| ledger.json | 850,619 | 367,997 |
| ownership.json | 364,577 | 277,281 |
| release dir total | 136,416,745 | 79,806,203 |
| content store (build/cas) | 247,928,146 | 145,713,031 |
| whole build dir | 384,991,722 | 225,828,971 |
Collision / visual triangles: rotterdam 1,145,238 tri, 1,018,819 verts (+247 line features, visual only); bergen 735,086 tri, 578,153 verts. Water alone is 284k of Rotterdam's tris (25%) and 43k of Bergen's; Rotterdam road 505k, Bergen terrain 387k (collision product).
Note: features.json (full geometry as quantised ints in JSON) is the largest file, larger than both runtime products.

## Compile cost (out/current/*.compile.log)
| | rotterdam | bergen |
|---|---|---|
| wall time | 147.0 s | 36.1 s |
| peak RSS (self; children 0) | 1,904,112 KiB (1.82 GiB) | 1,150,900 KiB (1.10 GiB) |
| features / relations / stacked | 2948 / 22 / 1400 | 1404 / 175 / 1149 |

## Feature counts
Rotterdam by class: road 1167, terrain 914, building 346, road_centerline 247 (lines), structure 155, road_verge 61, deck_surface 16, water 16, bank_wall 14, bridge_structure 6, bridge_pier 5, ground_unclassified 1.
Bergen by class: building 585, road 697, terrain 96, bridge_structure 10, tunnel_bore 4, tunnel_portal 4, tunnel_road 4, bank_wall 2, water 2.
By provenance kind (features.json kind == provenance.json kind for every feature: 0 mismatches in both): Rotterdam INFERRED 2933 / OBSERVED 15 (13 terrain from BGT vegetation/bare, 2 structure from BGT scheiding_vlak); Bergen INFERRED 1404 / OBSERVED 0.
Kind is per feature and is INFERRED as soon as any z is inferred, so the kind colouring is almost uniform. The finer per-aspect assertions are more informative (feature counts): Rotterdam footprint OBS 2579/INF 369, surface OBS 2233/INF 715, height OBS 21/INF 2927; Bergen footprint OBS 585/INF 819, surface OBS 789/INF 615, height OBS 782/INF 622. (OBSERVED footprint in Rotterdam is mostly BGT; Bergen heights are largely OSM tags/levels.) No render colours by assertion yet; suggest it as a follow-up.

## Captures (all in out/baseline/<region>/)
Rotterdam: 01_top, 02_oblique_SW, 03_oblique_E, 04-06 street (eye 1.7 m: A main street, B, C quay), 07 bridge deck walk (eye on deck), 08 bridge approach NW (ramp foot), 09/10 Erasmusbrug close-ups NW/SE end, 11 piers low, 12 bridge x-ray, 13-15 wireframe (block oblique, top zoom, bridge end), 16-19 collision (top, oblique, bridge end, street), 20-22 kind (top, oblique, bridge end).
Bergen: same pattern plus 11/12 portal 1 (+x-ray), 13/14 portal 2 (+x-ray), 15 Floyfjell tunnel x-ray, 08 approach SW, 09/10 bridge ends, 16-18 wire, 19-22 collision, 23-25 kind.
Legend colours: kind OBSERVED green / INFERRED orange; collision one colour per class (legend on image, triangle counts).
Caveats: the Erasmusbrug SE end is cut by the region boundary (bridge_structure ends at the edge, hits=none beyond). "Eye height" is the highest walkable collision surface (road, terrain, deck, verge, tunnel road, bridge slab) under the eye + 1.7 m.

## Honest visual problems (seen in the renders unless marked)
1. Flat colours only: no textures, no materials beyond ~25 palette colours, no sky/horizon, no roof shapes (buildings are extruded boxes; Rotterdam tall towers show vertical hairline streaks = step-lattice facets); building sides render very dark (no normals in glb, so the viewer uses flat shading).
2. Bridge ends (Rotterdam 09, 10): the ramp ends in a hard vertical slab edge instead of a taper; the deck is a thin slab sitting on/above the quay road with a visible gap at the SE end, and BGT road polygons continue underneath. Yellow centreline polylines (lifted 0.15 m by the exporter) cross the slab edge and hover over water/edges. Deck road surface at 12.0 m vs separate deck_surface features at 11.3 m (collision z values) so decks of different heights meet without transition.
3. Bridge decks carry no railings, kerbs or lane marking (07 walk is a bare beige plane to the water edge, no parapet).
4. Bergen bridges (07, 08, 09, 10): the bridge_structure is a free-floating slab 9-13 m above terrain (terrain 2.0 m below, mid-span) with no piers, no abutments and no road surface on it; the roads run on the ground beneath it (z_rule nvdb_centreline_z_flat_crossfall for the slab). The slab ends abruptly in mid-air at the SW end (09). Bergen has no bridge_pier features at all.
5. Terrain: stepped / terraced banding on slopes (portal 11, street views) from the 2 m drape grid and "step_lattice"; roads cut into slopes show dark trench-like walls. Wireframe (16-18) shows dense, uniformly tessellated grid for flat water/terrain (e.g. 284k water tris in Rotterdam) which is wasteful.
6. Tunnels (Bergen 11-15): portals are small boxes cut into terrain, bores appear as orange boxes in x-ray; heads are plain boxes without lining detail; terrain over the bore is not cut (x-ray only; solid terrain in shaded views).
7. Z-fighting: none seen in the stills; numerically (1 m raster of non-vertical collision triangles, buildings excluded from layering): 0 layered surface pairs closer than 1 cm in both regions; Rotterdam 289 pairs within 30 cm (stacked decks over roads; compiler min_gap 0.3 m), Bergen 0. Caveat: sampling at 1 m can miss narrow coincident slivers; 0.15 m centreline lift hides line/road z-fighting.
8. Holes: interior uncovered raster cells (not 4-connected to the border, buildings counted as covering): Rotterdam 773 cells in 2 patches (largest 576 cells at e=2.8,n=304 ~ the bridge approach/water edge; 197 at e=-46.8,n=273); Bergen 1110 cells in 7 patches (largest 1045 at e=-310,n=58). Not yet visually confirmed which are legitimate (e.g. un-modelled water/rail).
9. Floating / sunken buildings (building base = lowest vertex vs highest walkable surface under it; sample count is limited to buildings with a hit): Rotterdam 53 checked, 0 floating >0.5 m, 7 sunken >0.5 m (worst 4.1 m at e=-469,n=385); Bergen 125 checked, 1 flagged floating (base 174 vs 7.6 at e=87,n=475; likely a sampling artefact where a road/bridge below overlaps the hillside, UNVERIFIED), 59 sunken >0.5 m (median -0.46 m; buildings embedded in the slope: expected from slope_raise logic but visible as buried corners).
10. Kind colouring is nearly all INFERRED (see counts): the OBSERVED/INFERRED distinction at feature granularity says very little; Bergen shows zero OBSERVED.
Not examined: Rotterdam water levels vs quay heights, overlap between BGT buildings and road polygons (street B originally put the eye inside a building volume at e=312,n=-237 where road and building overlap -> sky visible through the ground, indicating a road polygon without ground under/within a building footprint; location not re-checked).
