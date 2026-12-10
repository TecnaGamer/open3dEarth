# ODBL-1 checkpoint 1 (designer, Claude Opus, 2026-12-09)

## Done
- Read: AGENTS.md, USER_DIRECTIVE_2026-12-09_maps_sources.md, maps1/FINAL.md, codex-r2.md D3/D4, compare-r1.md D3,
  registry org.osm@1 (no Overture record exists), docs/DATA_LICENSING.md, LICENSING_DECISION_SUMMARY.md (LIC-1),
  LICENSING_Q_NARROWED.md (LIC-2, supersedes LIC-1 in parts), R-014 (ODbL lines), ROADMAP_PHASES.md,
  GALLERY_WITHDRAWN.md, DESIGN_ATTR2.md, attribution.py (DISTRIBUTION_STATUS constant BLOCKED).
- Primary texts re-fetched 2026-12-09 by plain GET into the session scratchpad (not in repo): ODbL 1.0, OSMF Produced Work
  (oldid 3984), Collective Database (3980), Horizontal Map Layers (3982), Substantial (5296), Geocoding (4907),
  Trivial Transformations (3990, still "proposal stage"), Community Guidelines index (9904), Attribution Guideline
  (adopted 2021-06-25, oldid 14786; has a "Computer games and simulations" and a "Databases" safe harbour),
  openstreetmap.org/copyright, Overture attribution page, planet.openstreetmap.org/pbf/ listing (dated weekly planets
  with .md5 retained back to 2020 in pbf/), Overpass QL wiki (`[date:]` attic queries back to 2012-09-12).
- Code facts so far (LOCAL-MEASURED): Fells Point region input `osm` (org.osm.overpass); features carry
  `external_keys` with `org.osm.*` prefixes (place_evidence.py:131); facade facts mix OSM building:levels/material/colour
  with Baltimore CAMA and Mapillary facts for the same property (place_evidence.py:269, 343-361); tree evidence confirms
  lidar trees by OSM natural=tree nodes (place_evidence.py:486-491); acquire_m3v2.py:96 uses `out meta` (OSM user
  names/uids in raw furniture extracts: personal data, must not be republished as-is); no acquire script uses `[date:]`.
- Explore subagent dispatched for the per-artifact OSM inventory (release payload files, BeamNG level, build report).

## Remaining
1. Receive inventory; 2. write research/places/odbl1/DESIGN.md; 3. check_public_text.py; 4. handoffs/ODBL-1-final.md.

## Continuation
Primary-text quotes are in this conversation only; if resumed fresh, re-fetch the URLs above (plain GET) before quoting.
