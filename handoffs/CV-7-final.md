# CV-7 final (2026-12-11): NAIP leaf-on cover statistics, no class passes, no hook
- NAIP fetched (own folder raw/naip_fellspoint_2026-12-11, 18.35 MB, sha256 2019e1fb...ab2547f4, USGS ImageServer, item 2023-05-25, 0.3 m RGBN, no account); licence primary page 403 to fetch (service text + 11(d) used).
- PREREG a6497709...; AMEND1 d2d895fe... (B-N0 lidar-based gate failed 0.116<0.15, replaced by truth-free band gate: the one repair round); AMEND2 d82d09ce... (fixture code bug only).
- TEST (81 blocks of 50 m): tree med 0.045 ok, p90 0.227 FAIL, r 0.21 FAIL; impervious med 0.25 FAIL; open med 0.18 FAIL; water bars pass only vacuously (predicts 0), not accepted. Shift-robust, so failure is not geolocation.
- Post-hoc info: NAIP tree share vs CHM window r 0.72 but lidar-tree truth agrees with neither (r 0.13-0.26): truth is the weak link; a re-score with CHM truth would be a second repair, so STOPPED.
- Rotterdam: PDOK local ortho is RGB only, not testable; CIR fetch not approved. No compiler code touched/wired; no commit; public-text scan clean.
- Owner decisions: accept imagery cannot give cover; or one new pre-registered round with better tree truth; authorise PDOK CIR fetch or drop. Report research/places/cv7/REPORT.md, results *.json there, scripts <data>/build/tmp/cv7/.
