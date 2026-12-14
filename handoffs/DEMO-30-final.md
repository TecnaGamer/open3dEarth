# DEMO-30 final hand-off (planner/estimator, 2026-12-14)

Note: the id DEMO-30 was used earlier for an unrelated fix (handoffs/DEMO-30-FIX-*). This one is the Baltimore City
browser demo plan.

## Done
- research/places/demo30/PLAN.md (216 lines): stage inventory and gaps, per-km2 measurements, city estimates, tile
  scheme and LOD/streaming, first-view download, disk budget, source download list with terms, reader gap and editor
  reuse, feedback options, credits per source, open3d.earth URL layout with owner Cloudflare steps (coordinator
  addendum), milestones M0-M5, risks, 5 owner decisions. `tools/check_public_text.py` passes on it.
- Nothing committed, nothing downloaded, no account touched. Only `du`/`gzip | wc -c` under `nice -n 19`.

## Evidence (LOCAL-MEASURED)
- speed1 REPORT: 412 s whole chain for 0.375 km2 = 18.3 core-min/km2, peak RSS 3.8 GB.
- out/cv9: compile 77 s, build 255 s; release 45.1 MB; BeamNG package 315 MB (DAE 177, PNG 139), zip 182 MB; DAE
  tiles gzip 45.3 MB; visual.glb 13.0 MB -> 4.9 MB gzip; textures shared (145 MB).
- Disk: /home 238 GB free (94 %), btrfs; data root 237 GB, of which out/ 179 GB, build/ 24 GB, envs 17 GB.
- cv9 build used PRIVATE-class facts (SDAT parcel points 284, Mapillary 189); `--facade-observations-open-only` exists.

## Assumptions
- City detail 0.3-0.6 of Fells (HYPOTHESIS; building count not in repo). All Cloudflare limits/pricing are recalled,
  not read (HYPOTHESIS). DEM tile list from an approximate city bbox (ESTIMATE).

## Open questions
- Q1-Q5 in PLAN.md section 9. Also: privacy-zone handling default (generic public-data massing, no facts, no
  bookmark) should be confirmed by the owner.

## Remaining steps / continuation
- Coordinator asks Q1-Q5; then M1: tile writer/packer + minimal reader on the existing Fells build (open-only).
