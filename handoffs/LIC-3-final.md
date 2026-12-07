# LIC-3 final: OSM-free Rotterdam profile (implementation+measurement, Sonnet 5.5, 2026-12-07)
Not committed, rendered or published. Distribution stays BLOCKED. Not legal advice.

## Done
- New config `compiler/real/regions/rotterdam_slice1_int3_osmfree.json` (normal profile untouched; no code changed). Difference from `rotterdam_slice1_int3.json`: input `furn_osm` removed, `derived_products.markings` removed, param_notes adjusted. `name` stays `rotterdam_slice1` (validator keys on it).
- One compile + validate + attribution + package + slope run with the REG-4 frozen code (76471b0, `out/reg4/frozen`), so the only variable is the config. NOT run against the current working tree (other agents are editing scene.py / pipeline_real.py).
- Data: `/home/tecnagamer/open3dearth-data/out/lic3/` (chain.sh, chain.log, region.json = copy of the config, raw/, attr/, pkg/, slope/). Release ba19d9958e55aa29b3ce90789ad4a34271aeeb3de17b45fe12618b7455635d75.
- test_geodesy `-k offset` (3 tests, includes the all-region-configs check): OK. Full suite not run.

## Does anything OSM-derived reach the output? (LOCAL-MEASURED)
No OSM data found.
- Inputs: 20 scene inputs, none `org.osm.*`; no derived-product inputs from OSM.
- Derived inputs (deck_fits, vegetation): recorded upstream is AHN LAZ, AHN DTM, BGT, NWB; attribution walked the upstream chain without error.
- All release files searched for `org.osm`, `openstreetmap`, `odbl`, `osm_`: zero data hits. Positive control: the same search on REG-4 hits features, provenance, ledger, markings, visual, manifest.
- Attribution: terms_used has no `org.osm@1`; no ODbL licence; no OSM credit line.

Residual OSM *names* (not data):
- manifest adapter version table lists `"osm":"osm-overpass@1"` (static code constant).
- manifest instance report has the key `bgt_osm_matched`, all counts 0.

OSM-related constants in code, none affecting this output (DEDUCED from code paths):
- `assets/instances.py` REG_MATCH_MM = 2000: LOCAL-MEASURED from BGT-to-OSM tree distances; used only to match BGT with OSM objects, and the OSM list is empty. This is the one constant calibrated on OSM that sits in an executed code path.
- `markings/*` (lane parsing, OSM speed/category rules): product disabled.
- `buildings_detail.py` OSM roof templates: Rotterdam uses `lod22` (3DBAG).
- `bridges/structure_type.py` OSM tag tables (wiki values): apply only to OSM inventory items; none supplied.
- Not checked: whether any ESTIMATE constant was historically tuned while looking at OSM data without being recorded as such. Not checked externally: that 3DBAG itself has no OSM input.

## Comparison with REG-4 Rotterdam (release da5521ef)
Non-instance features: all 2953 have identical class, kind, positions, triangles, attributes, assertions (one observation id differs, from the input-set digest in its source_version). Terrain, roads, buildings, water, decks, piers unchanged. bridges.json identical after normalising ids and hashes. Slope analysis identical apart from feature indices.

Lost:
- ALL road markings: 387 (146 lane lines, 202 edge lines, 39 turn arrows; 37 of 107 road keys). No markings.json at all.
- Benches: 98 -> 0 (the BGT extract on disk has no bench type).
- Instances 2281 -> 2062: streetlight 622 -> 562, tree 1444 -> 1386, pole 87 -> 85, sign 30 -> 29, bench 98 -> 0. 278 OSM-primary instances gone; 59 appear instead (mostly AHN detections no longer absorbed by an OSM object, DEDUCED).
- OSM tag values on 31 kept BGT objects (height and scale fall back to non-OSM values); 2 others changed through AHN re-matching. OSM corroboration of 678 BGT objects (38 poles, 109 lamps, 531 trees).
- OSM speed / road category evidence (fed only markings).

Validator (exit FAIL in both):
| subchecks | REG-4 | OSM-free |
|---|---|---|
| FAIL | 22 | 20 |
| PASS | 45 | 32 |
| NOT_CHECKED | 15 | 16 |
The two fewer FAILs are `markings_inside_road` (5) and `markings_overlap` (2): removed with the product, NOT fixed. The 13 fewer PASSes are the other markings subchecks; the markings check is now NOT_CHECKED. No other status or n_findings change.

Size / cost (single runs; machine shared with other agents, so time differences are not meaningful):
| | REG-4 | OSM-free |
|---|---|---|
| release bytes | 121,975,092 | 117,976,333 |
| package bytes (zstd) | 44,905,219 | 44,272,668 |
| compile wall / CPU s | 745 / 726 | 788 / 762 |
| compile peak RSS GB | 2.72 | 2.74 |
| validate wall s | 80 | 71 |

## Side finding
Feature ids are not comparable across profiles: `f-o3e-default-N` ordinals shift when inputs are removed (1937 of 1991 instances at the same anchor have a different id). Join by external key or position.

## Remaining obligations / open points (distribution BLOCKED)
`compiler attribution`: status OK, distribution BLOCKED, `unresolved: []` (REG-4: ODBL_4_6_OFFER, ODBL_PACKAGE_CLASSIFICATION, PDOK_ORTHO_MEASUREMENT). An empty list means the rules file records no open item for these sources; it is not a clearance. The block is the owner's and does not lift automatically.
CC BY 4.0 duties (credit, licence link, statement of changes, shipped with any distribution):
- 3DBAG (tudelft3d / 3DGI): buildings.
- GeoTiles.nl (TU Delft) sub-tiling of AHN, behind deck_fits and vegetation. The licence of tile 37HN1_08 rests on a reviewed mapping of free sidecar text.
- NSGI transformation grids `nl_nsgi_rdtrans2018`, `nl_nsgi_nlgeo2018` (via PROJ-data).
CC0 (courtesy only, as recorded in the registry, not re-verified here): AHN DTM, BGT, NWB.
Practical: ATTRIBUTION.txt is written outside the release and package, so any distribution must carry it; its mandatory list has near-duplicate lines worth tidying first.
PDOK imagery: no measured value is in this output. The question is still open for the normal profile, for the value stored in `markings/conventions.py` (in the public repo), and for any OSM-free markings that would use `nl_mode: measured_one_road` or new imagery measurements.
NLOD x ODbL: concerns Bergen only; not touched here.

## Code changes needed (not made)
1. OSM-free markings: `markings/release.py::_nl` requires `osm_lanes` for road keys, lane counts, turns, speeds and junction nodes. A national replacement needs a design: NWB gives centrelines and topology but no lane count; BGT gives carriageway polygons; WEGGEG covers rijkswegen only (markings/SOURCES.md). BGT plus-content road-marking elements are listed there as a possible download (not on disk, needs approval).
2. Optional: BGT `straatmeubilair` has `lichtpunt` (533) and `bolder` (107) that are not modelled; whether they help was not examined.
3. Optional: drop or rename the `bgt_osm_matched` report key when no OSM input is declared (cosmetic).

## Not covered
Renders, determinism repeat, native gate shadow, kerbs / brg4 variants, the current HEAD working tree.
