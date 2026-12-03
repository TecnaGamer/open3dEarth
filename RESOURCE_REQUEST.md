# Consolidated resource request (coordinator to user, 2026-12-03)

Status: APPROVED 2026-12-03 by the user, with modifications below (standing permission, not one-time). Original proposal follows.
Approved terms (override the proposal where different):
- Data root /home/tecnagamer/open3dearth-data/ (configurable); 150 GB aggregate limit incl. raw, temp, caches, extracted archives, generated
  products and project-local environments; 150 GB min free reserve; check space before large downloads/extraction/compilation; never commit datasets or
  world products to Git; reuse valid caches; may delete explicitly disposable temp files and reproducible caches only (never source data/results/unrelated files).
- Network: 100 GB per rolling 30 days (data, dependencies, tools, appropriate model weights); respect rate limits; prefer bounded extracts and range
  requests; record URL, version, licence, checksum; no accounts, private services, provider contact or costs.
- Dependencies: routine installs in isolated project-local envs (venv, cargo, CMake local builds, conda/pixi, official standalone executables), pinned and
  licence-recorded; GPL/AGPL may be installed and evaluated locally but kept separate from the core compiler; process separation does NOT resolve
  copyleft; escalate consequential licensing before production integration or redistribution. No sudo/system-wide/system config/untrusted install scripts.
- Compute: 12 CPU threads + 48 GB RAM TOTAL across all concurrent jobs (not per job); coordinator allocates dynamically; monitor aggregate memory incl.
  subprocesses; avoid nested thread-pool oversubscription; local GPU use authorised within limits; no GPU driver or system GPU config changes; no remote
  machines; reasonable process priority (nice).
- Standing autonomy through M0, M1 and later approved milestones; escalate only consequential decisions or limit exceptions.
Original status line was: PENDING USER APPROVAL.
Goal: one standing envelope so agents stop asking per file or per dependency.

## 1. Data storage location
- Proposed root: `/home/tecnagamer/open3dearth-data/` (OUTSIDE the git repo; repo never holds datasets).
  Subdirs: `raw/<source>/<version>/` (immutable, one empty dir per download, treated as untrusted), `cache/`, `build/`, `out/`.
- Alternative if the user prefers a different disk: any path they name.

## 2. Aggregate disk limit and reserve
- Proposed aggregate cap: 150 GB for M0..M2 (two cities, 1-4 km2 slices need ~1-20 GB each, ESTIMATE; lidar tiles dominate).
- Minimum free-space reserve on /home: 150 GB (currently 653 GB free). Agents stop and report if free space would drop below.
- Raise only on request with measured bytes/km2 from M1.

## 3. Network download budget
- Proposed: 100 GB total over the first 30 days, max 20 GB per single source/day; polite rate limits; respect robots/terms; no bulk mirroring.
- Each download logged (URL, date, size, sha256, licence id, attribution) into the provenance records; no authenticated downloads.

## 4. Approved source categories (public, no account, no payment, licence recorded first)
- National open-government elevation/LiDAR and 3D/topography: Netherlands (AHN, PDOK 3D Basisvoorziening, BGT/BAG, NWB), Norway
  (Hoydedata, NVDB, Kartverket), plus later FR/DK/CH/ES/NZ/US 3DEP/JP PLATEAU for second wave.
- OpenStreetMap extracts (ODbL; attribution + share-alike analysis tracked).
- CC0/permissive asset and material libraries (Poly Haven, ambientCG).
- Excluded without further approval: sources needing registration, API keys, payment, NC/ND licences, platform-terms-gated imagery
  (Mapillary API, Google), anything with unresolved licence.

## 5. Dependency installation policy
- Proposed: user-space only, no sudo, no system-wide installs, into a project venv `/home/tecnagamer/open3dearth-venv` and/or a
  `cargo` build dir; pinned versions; PyPI/conda-forge/crates.io from official indexes only; licences recorded.
- Initial set requested: `pytest`, `pyproj`, `shapely`, `rasterio` or GDAL Python bindings (via conda-forge/wheels), `laspy` or PDAL
  (via conda-forge), `pyarrow`/`duckdb` (GeoParquet intermediates), `trimesh` or `pygltflib` (glTF validation), `manifold3d`.
  GPL/AGPL tools (3dfier, City4CFD, val3dity, Roofer) built/run only as separate processes in the venv, never vendored; legal review recorded.
- Until approved: stdlib + numpy only (already installed).

## 6. Compute and concurrency
- CPU only for now (Ryzen 7 5800XT, 64 GB). Max 12 threads sustained, `nice -n 19` for batch work, 48 GB RAM ceiling per job.
- Agent concurrency: up to 4 research/implementation agents + 2 reviewers. One timing-sensitive benchmark at a time.
- No GPU use, no remote or LAN machines, no cloud, until separately authorised.

## 7. Not requested
Spending, accounts, publishing, provider contact, credentials, elevated privileges, remote machines.

## 8. Decision needed
Approve, edit or reject sections 1-6. Smallest useful partial approval: sections 1-3 plus the Python install list in section 5.
