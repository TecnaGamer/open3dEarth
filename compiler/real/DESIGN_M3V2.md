# M3-V2 design note: registry trees and street furniture merged with canopy detections (2026-12-04, Claude Opus 5.5)
Extends compiler/real/DESIGN_M3V.md. Labels: DEDUCED unless stated.

## Sources (downloaded 2026-12-03/04, tools/acquire/acquire_m3v2.py, each in its own empty dir, sidecars with sha256)
| source | content (LOCAL-MEASURED) | licence / terms record |
|---|---|---|
| BGT vegetatieobject_punt, paal, straatmeubilair, bord (PDOK OGC, Rotterdam bbox) | current records (eind_registratie null, status bestaand): 709 boom, 613 lichtmast, 45 vlaggenmast, 3 portaal, 262 lichtpunt, 39 wegwijzer, no bench type | CC0, nl.bgt (prefix) |
| OSM nodes (Overpass, both bboxes) | Rotterdam 678 tree, 188 street_lamp, 114 bench; Bergen 471 tree, 101 bench, 10 street_lamp (WGS84 envelope; about half outside the UTM bbox) | ODbL, org.osm (decision OPEN: LOCAL-ONLY) |
| AHN4 GeoTiles 37HN1_04 (336.6 MB) | closes the Rotterdam NE corner gap (no_tile_core_cells 0) | CC0 AND CC-BY-4.0 |

## Invariants (additions)
1. ONE feature per real object. The canonical source key follows a fixed precedence: BGT lokaal_id, then OSM node, then
   AHN/DOM detection key. Supporting keys are recorded in the `sources` attribute, and their terms are recorded in the
   provenance. Feature IDs come from the identity ledger, so they never depend on a source key or a position.
   - Limitation: the ledger needs explicit ALIAS/SELECT decisions to bind several aliases to one ID. So when the
     canonical key changes (for example, an AHN-only tree later gets a BGT record), the object gets a NEW ID unless an
     operator records a MOVE_ALIAS decision. Out/m3v2 workspaces are fresh (genesis).
2. Matching is deterministic and does not depend on input order. It is a greedy one-to-one match on integer-mm
   distance, with ties broken by (key_a, key_b) (furniture.greedy_match):
   - BGT and OSM objects of the same class match within 2 m;
   - registry trees match AHN treetops within max(2 m, min(crown radius, 4 m));
   - registry poles and lamps match AHN pole tops within 2 m.
   An AHN detection that is matched is emitted only once, by the registry pass.
3. Per-property evidence:
   - Registry position and existence are OBSERVED (INFERRED if the object was relocated off a carriageway by up to 3 m).
   - Height comes from the first available source:
     1. the AHN/DOM detection;
     2. the OSM height tag;
     3. the vegetation_obs v2 `chm_grid` (1 m MAX CHM, derived from AHN/DOM only): the max within 1.5 m (trees, at
        least 1.5 m) or 1.0 m (poles, at least 3 m);
     4. for a tree whose CHM data stays below 1.5 m: clamped to 1.5 m, INFERRED;
     5. otherwise a default, PROCEDURAL.
   - Species, leaf_type and leaf_cycle come from OSM tags (OBSERVED), otherwise UNKNOWN.
   - The feature kind is the meet of its geometry assertions. A PROCEDURAL geometry dimension adds the
     `furniture-default` step (PROCEDURAL).
4. Collision: only trunks, poles and lamps have PHYSICAL proxies (the 8-gon prism). Benches and signs are
   VISUAL-ONLY: each is a 2-vertex line feature (instance anchor = midpoint, collision 'none'). Signs are VISUAL-ONLY
   because BGT wegwijzers are mounted on lamp posts: in the first Rotterdam compile the exact gate refused 12
   sign/streetlight proxy pairs as DOUBLE_OWNERSHIP. The scene LINE_CLASSES carry "bench" and "sign". This is the
   existing (and only) claim-exclusion mechanism of the exact gate.
4b. Exclusive ownership BETWEEN instances (root invariant, missed in M3-V because one source cannot overlap itself):
   - Two PHYSICAL proxies must keep a clear gap of at least PROXY_GAP_MM = 100 mm (> gate T = 50 mm). This is enforced
     at emit time by ONE rule.
   - Precedence decides which proxy is kept: registry objects first (lamps / poles before trees, by class order),
     then detection-only trees and poles, then PROCEDURAL lamps.
   - The later proxy is dropped and reported as `<cls>_proxy_conflict_<other>`.
   - In the first Rotterdam compile, 5 tree/streetlight pairs overlapped.
5. Licence separability: an OSM-touched feature carries org.osm@1 in its provenance terms (licence AND includes
   ODbL). Dropping the `furn_osm` input removes all OSM content.

## Not modelled (reported counts)
- BGT portaal: a gantry has two legs.
- BGT lichtpunt: only 4.6 % lie within 3 m of an AHN pole candidate, so most are facade or catenary lights.
- Bollards, art and similar objects: no asset class.
- OSM traffic_signals, stop and give_way: they are road-way nodes, not object positions.

## Failure cases covered
- Superseded or duplicate BGT versions.
- Unparseable OSM tags (not guessed).
- A conflicting nearest pair.
- Shuffled inputs.
- CHM no-data cells.
- Dropped OSM terms, which give a licence mismatch.
- A PROCEDURAL default labelled INFERRED.
- A bench with triangles, with PHYSICAL content, or with the wrong kind.
- A PHYSICAL instance that is not a prism.
All are in compiler/tests/test_m3v2.py. The release check is compiler/real/assets/check.py.
