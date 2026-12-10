# OSM-1 checkpoint 2 (final state)

Done
- research/places/osm1/census_fells.json: final (tag census, building and road coverage, lidar height check, POI-in-footprint
  counts, surface lengths). Name, address, contact, free-text, ref and route-endpoint values withheld. check_public_text: clean.
- Usage map, opportunity table (O1-O17), global taginfo table, top-10 tasks and parallel plan: written in full in the
  hand-back message.
- research/places/osm1/REPORT.md NOT written: the agent harness refused report-file writes from a subagent. The
  coordinator should save the hand-back report text to that path and run tools/check_public_text.py on it.

Evidence
- Taginfo API (data_until 2026-12-09T00:59Z) global counts; OSM wiki Simple 3D Buildings semantics.
- Geofabrik regional taginfo: HTTP 429 on every request; not retried. Geographic concentration of the tags stays a HYPOTHESIS.

Failed attempts
- Census first queued behind /tmp/o3e-heavy.lock (two builds held it); stopped and rerun with nice only (0.35 s run).

Open questions
- Which furniture owner is canonical for Fells (adapter furniture.py against the M3-V registry)?
- City GIS licence for trees, hydrants and signals.
- 8 buildings where levels and lidar differ by more than 4 m: not inspected.
