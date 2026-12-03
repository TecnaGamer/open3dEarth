# TOOLS-1 checkpoint 1 (2026-12-03)
Done: pixi 0.85.0 installed project-local (envs/pixi, sha256 verified vs release .sha256 + GitHub digest; env.sh sets cache dirs).
PDAL 2.10.2 + GDAL 3.13.3 + PROJ 9.9.0 from conda-forge in envs/pdal (pixi.lock present; post-link scripts NOT run). Licence BSD-3-Clause (read LICENSE.txt in pkg).
AHN4 point cloud: publisher has only 8 GB sheet LAZ (no COPC/EPT found). Slice bbox lies in sheet 37HN1 (DATA-2 HEADed 37E* sheets = wrong sheets).
Downloaded GeoTiles sub-tile AHN4_T/37HN1_08.LAZ (374,365,486 B, sha256 8d6f03b5...c3, x 91980-93020 y 434980-436270, 38.2 M pts, PDF8, AHN class 26 = kunstwerk)
to cache/tools1/dl-ahn4t-37HN1_08/ with provenance json.
Roofer v1.0.0 and v1.1.0-beta.2 linux binaries + 3dfier v1.5.0 linux binary downloaded (sha256 verified vs GitHub digests) to envs/roofer, envs/3dfier.
Sources cloned at tags in cache/tools1/src (roofer GPL-3.0, 3dfier GPL-3.0, City4CFD AGPL-3.0, val3dity GPL-3.0 per LICENSE files).
Running: tools/eval/pdal_bridge_eval.py run (outputs build/tools1/pdal/). Next: analyse; reprojection grid test; roofer on BAG footprints+LAZ; 3dfier; City4CFD/val3dity builds.
Our compiler reference: Rotterdam compile 147 s, peak RSS 1.9 GB, release 136 MB; Erasmusbrug deck plateau 15.321 m NAP (rule, not measured).
