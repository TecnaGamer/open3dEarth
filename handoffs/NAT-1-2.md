# NAT-1 checkpoint 2 (progress)
Done: licences re-read (see NAT-1-1.md part 1); pre-registration written and hashed (NAT-1-1.sha256); WorldCover, ETH,
NASADEM windows for tiles A and B fetched into raw/nat1/{wc,eth,nasadem}_{A,B}; scripts in
/home/tecnagamer/open3dearth-data/build/tmp/nat1/ (tiles.py, ept_size.py, fetch_lidar.py, fetch_rasters.sh, truth.py,
gbm.py, score.py). Waiting on /tmp/o3e-heavy.lock (another build holds it) for the lidar EPT fetch of tile A, then B.
Coordinator message 2026-12-10 (licence type no longer a criterion; NC allowed): noted; this experiment already uses only
CC BY / public-domain sources; report will list NC candidates without using them (no extra fetch).
Remaining: fetch lidar A, B (88 and 49 MB estimates); pdal translate to LAS; truth.py; gates; score.py twice
(byte-equal); report; check_public_text; final handoff.
Failed: first fetch_lidar run died because python -I drops the script dir (import tiles); rerun without -I.
