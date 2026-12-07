# TERR-3-PW final (2026-12-07) | data investigation, sonnet | verdict: BLOCKED (licence gate, step 1)

Done: licence/access check only. Report: `docs/POINTCLOUD_WIDTH.md`. Evidence: `/home/tecnagamer/open3dearth-data/raw/hoydedata-pc-licence_2026-12-07/` (metadata + provenance.json).
Not done (by the stop rule): no point cloud download, no `tools/eval/pointcloud_width.py`, no width estimates, no validation. No packages installed. Nothing committed.
Findings: slice-covering projects with a catalogue record are Norge digitalt-lisens; 2026, 2015, 2010, 2011 have none found; the CC BY Bergen 2018 project covers 0 % of the slice; export needs an e-mail address. `TILGANG=1` and the umbrella `noConditionsApply` record suggest public download, which conflicts with the project records.
Assumptions: DTM footprint = point cloud footprint; harvested data.norge.no records are current (Geonorge originals tried: 404).
Open questions: owner to ask Kartverket / Bergen kommune whether 2022/2026 are open and derived widths redistributable.
Failed attempts: data.norge.no SPARQL and search API (empty results); Geonorge getdata/geonetwork for project uuids (404).
Continuation: on a written yes (or user-supplied files plus permission), implement per section 5 of the report.
