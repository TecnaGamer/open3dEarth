# ODBL-1 final (designer round 1, Claude Opus, 2026-12-09). Not committed. Not legal advice.

Deliverable: research/places/odbl1/DESIGN.md (owner summary, 10 sections). Checkpoint: handoffs/ODBL-1-1.md.
No registry, code or authoritative doc edited; no dataset downloads (only licence/guideline web pages read).
`python3 tools/check_public_text.py` passes on both files.

## Done / evidence
- Primary texts re-read 2026-12-09 by plain GET and quoted: ODbL 1.0 (defs, 2.4, 4.2-4.8, 5), OSMF Produced Work,
  Collective Database, Horizontal Layers, Substantial, Geocoding, Trivial Transformations (proposal stage only),
  Attribution Guideline 2021 (games and databases safe harbours), osm.org/copyright, Overture attribution, planet
  archive listing, Overpass `[date:]`.
- Code/data inventory (Explore subagent, read-only, LOCAL-MEASURED): OSM ids survive in features.arrow (2,120 of 2,947
  rows OSM main source), visual.glb extras, provenance, ledger, manifest (pier ids), build report, facade layouts,
  route files (also 18 way ids in repo route specs). Level DAE/items have no ids. Mixed-origin height and width
  ladders; 787 lidar trees/poles changed by OSM roads carry no OSM terms (taint gap).

## Recommendation
(A) now -> (B) in phase 3: lineage-based layer labels (ODBL_DB / PRODUCED_WORK / NON_OSM_DATA / ASSET / CODE_MIT /
NOTICE); 4.6(a) offer of the entire derived DB at `<OFFER_BASE>/odbl/<place>/<release sha256>/`; exact N1-N4 notices;
OSM_BASE.json pin; gate checks G1-G12 with fail-first fixtures.

## Open
Owner O1-O7 (host, mesh licence, per-licence ODbL compatibility incl. CC BY 3.0/NLOD/Copernicus, ids, private facts,
counsel, LWG contact); lawyer L1-L6 (meshes as database, measurements along OSM geometry, reader rebuild, CC BY 3.0,
offer duration, regional cut). No OSMF guidance on 3D/games found (insufficient evidence).

## Next
Codex review of DESIGN.md; then owner review; implementation tasks (lineage taint, LAYERS.json, gate, registry record
version with notices) only after owner answers.
