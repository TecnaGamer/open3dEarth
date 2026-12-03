# External research synthesis (EXT-01..07 + Codex EXT-001/002/006), 2026-12-03

Inputs, not authority. Detail: research/external/notes/EXTSYN-A.md, EXTSYN-B.md. All "PUBLISHED" labels in EXT-05/06/07 are
unaudited (their citation tokens are unresolvable); EXT-01..04 same. Agreement between them and the Codex runs is weak evidence
(shared sources). Spot-checked so far: LINZ, swisstopo terms, PLATEAU policy, ASAM OpenDRIVE 1.9.0, SUMO licence (TASKS.md).

## 1. What this changes (actionable)
1. Reuse, do not build: PDAL (SMRF/PMF/CSF), GDAL, PROJ, GEOS, Manifold/CGAL, Roofer, 3dfier, SUMO netconvert, OpenDRIVE + ASAM QC,
   Lanelet2, meshoptimizer, KTX2/Basis, glTF + EXT_mesh_gpu_instancing, 3D Tiles. None solves the core gap: fusing contradictory observations
   into one physically coherent authority (grade separation, tunnels, joint road/terrain/structure). That gap is our novel work.
2. Norway is the strongest new lead: NVDB (roads, bridges, tunnels, signs, markings; NLOD 2.0, licence VERIFIED on data.norge.no) supplies
   structure identity that DEM/LiDAR cannot. Treat NVDB/NBI/NTI inventories as OBSERVATIONS, not geometry.
3. Other new data leads (licences unaudited): Denmark DHM (classes incl. bridge), France LiDAR HD, Spain PNOA, NL NWB (CC0), Finland
   Digiroad (legacy closed 09/2026; archive only), FHWA NBI/NTI (redistribution unverified), Panoramax (per-image licence).
4. M0 requirements added: provenance carries per-source licence id + per-instance licence; ban wall-clock/time-dependent decisions in
   deterministic stages (Roofer v1.1 beta removed one); keep authority data separate from delivery data; one lineage rule (AHN -> 3D
   Basisvoorziening -> 3DBAG count as ONE source, not three).
5. Storage hierarchy (EXT-05, DEDUCED, consistent with R-017/R-024): dedupe/instance/share before codec; physical LOD separate from visual.
   No published bytes/km2 exists anywhere; we must measure (EXP-4).

## 2. Contradictions / corrections
- EXT-07 "begin coding now": superseded by the user's explicit authorisation; its identity/CRS/ownership/provenance principles match the accepted invariants.
- EXT-04 calls OSM2World "deterministic": unsupported. EXT-01 calls Roofer v1.0.0 "stable" while the determinism fix is only in v1.1 betas.
- EXT-06 claims AHN "CC BY 4.0": PDOK page names no licence ("open data, free, without restrictions"); R-014's CC0-or-CC BY question stays OPEN.
- 3D Basisvoorziening/3DBAG omit underground and overlapping structures (R-021), which EXT-06/07 do not mention; Rotterdam has tunnels.
- Rotterdam/Bergen "excellent" is DEDUCED from national scope. No tile-level or Bergen-specific LiDAR/licence evidence yet
  (hoydedata.no and kartverket.no fetches failed).

## 3. Licensing restrictions that matter now
GPL: 3dfier, Roofer, val3dity, CommonRoad. AGPL: City4CFD, OpenDroneMap, OpenMVS. LGPL/GPL per package: CGAL, IfcOpenShell.
ODbL: OSM (compiled-package question still open; counsel). CC BY-SA: Mapillary, KartaView imagery. NC/ND data: Cityscapes, OpenLane-V2,
Argoverse 2, UrbanLaneGraph. Platform terms: Mapillary API; Google Street View forbids building 3D models. Patent caveat: MPEG G-PCC.
OpenUSD is TOST 1.0 (not Apache). Process separation does not resolve obligations. Policy: run GPL/AGPL tools only as external,
unvendored processes and record in a licence register (BACKLOG LIC).

## 4. Next experiments (ranked, <= 1 day, CPU-only)
1. DATA-1 metadata-only check: AHN licence text, Hoydedata licence + Bergen LiDAR vintage/density, BAG/BGT/NWB terms (no downloads). RUNNING.
2. NVDB bridge/tunnel records vs OSM tags on one Bergen road section (JSON <10 MB). Needs a small-download approval (RESOURCE_REQUEST s3).
3. PDOK 3D Basisvoorziening 0.25 km2 Rotterdam box (feature count, heights, underground omissions). Same approval.
4. PDAL SMRF/PMF/CSF on bridge decks (needs install approval).
5. EXP-2 compile-domain seam test on M0 synthetic fixtures (no external needs). EXP-4 instanced vs unique bytes after M1.

## 5. Remaining risks
Unaudited citations; single-tool Deep Research reports not independent; AHN/Hoydedata licences and Bergen coverage unverified;
ODbL compiled-package question; GPL tool boundaries; Rotterdam/Bergen underground fidelity; ground-level appearance at scale unmeasured.
