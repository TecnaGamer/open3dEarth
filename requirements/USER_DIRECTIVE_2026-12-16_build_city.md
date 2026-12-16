# Owner directive 2026-12-16 (about 8:10 AM EST), verbatim
"Once the instructions and reader is ready. You can build the whole city"

## Coordinator reading
- Authorizes the Baltimore City build itself (chunked city-build + city-stitch, CITY-1 tooling) once (a) the instruction files and (b) the web reader are ready (same condition as the hosting gate: reader finished, stored-geometry path verified).
- Does NOT by itself approve the stage 2 data downloads (lidar 11-15 GB, 1 m DEM 1.4 GB, real property 0.3-1 GB) or waive the disk safety margin; those were asked separately (see the answers appended below when given).
- Hosting remains a separate gate (tell the owner when reached).

## Owner answers (2026-12-16, about 8:20 AM EST, via the question UI)
- Stage 2 data downloads APPROVED: USGS 3DEP lidar for Baltimore City (11-15 GB; coverage check and exact file list/total first), USGS 3DEP 1 m DEM (1.4 GB), Baltimore City real-property data (0.3-1 GB). Each into its own empty directory under <data>/downloads/, checksum/size recorded, untrusted data (never executed). The approval covers the sizes quoted; if a total exceeds 15 GB (lidar), 2 GB (DEM) or 1.5 GB (property) stop and ask.
- Texture tool: KTX-Software 4.4.2 download approved earlier in the day (7.03 MB, done, <data>/tools/ktx-4.4.2).
- City build disk rule (DATA-3 margin): stop cleanly (with resume) if free space on /home would drop under 100 GB.
- Build start condition unchanged: reader finished and stored-geometry path verified.

## Owner answer (2026-12-16, about 8:35 AM EST, via the question UI)
- Lidar: fetch ALL 277 tiles of MD_4County_D24 covering Baltimore City (15,562,757,989 B = 15.56 GB = 14.49 GiB; slightly over the 15 GB cap, approved). Same disk rule (stop under 100 GB free on /home).
