# TERR-3a final (measurement/diagnosis; Claude Sonnet 5.5)
Done: tools/eval/terr3a_slope_analysis.py (deterministic, `$PY -I -B`, 1 thread, ~5 s/region); docs/SLOPE_ANALYSIS_BERGEN.md; scratch outputs /home/tecnagamer/open3dearth-data/out/terr3a/ (terr3a_{ber,rot}.json, _tables.md).
Reproduces validator exactly: Bergen 18.55 % plan area over 0.15 (23 948 / 129 106 m2), 3.45 % over 45 deg (plan) = 6.09 % (3D area); Rotterdam 0.73 %.
Definitions: g = hypot(a,b) = tan(theta), theta = atan g; 0.15 = 8.53 deg, 1.0 = 45 deg; area-weighted by plan area; combined (long+cross) slope, no direction.
Findings: 94.5 % of over-limit area is NVDB "Enkel bilveg" on dtm_field with default width lanes(2)x3250 (6.5 m); over-limit is lateral (52 %), at 2-4 m offset from centreline (52 % over there vs 8 % within 1 m); delivered crossfall == DTM crossfall; longitudinal grade matches NVDB-Z/DTM (genuine steep >0.15 only 2.1-3.3 km of 22.3 km, max ~0.25); degenerate triangles 0.3 % (Bergen), 5 % (Rot); structure-adjacent (viaduct/portal; NVDB-Z 0.07 vs DTM 0.37) 11.7 %; micro-relief 12 % (Bergen), 64 % (Rot).
Assumptions: PCA/centreline axes; poor = aspect>20 or 3D area<0.005 m2; STRUCT_NEAR 6 m uses non-vertical structure triangles only (lower bound).
Open: true carriageway width unverified (DEDUCED); Rotterdam no source cross-check; Nonnekloppen no source Z.
Failed: none. No compiler/policy edits, nothing committed (other agents' working-tree changes untouched).
