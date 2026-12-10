# MARK-2 (US markings) checkpoint 4, 2026-12-10

## Round 1 (build fells16, LOCAL-MEASURED, `<data>/build/tmp/mark2us/eval1.json`)
- build exit 0 (240.5 s wall; baseline 256.1 s), check --obstruction exit 0, check --zip exit 0.
- M1 32/32, M2 52 crosswalks in range, M3 32 stop lines (min gap 1.52 m, all controlled), M4 0 violations,
  M5 ok, M7 +18,460 tris = +0.836 % level, max tile +2.088 %, zip +0.321 %, M8 25 tiles collision equal, M13 172
  records all INFERRED.
- M6 FAILED: vertices at +0.0199..0.0201 m, but 456/18,460 triangle centroids outside [0.010, 0.030]
  (0.0026..0.0791): 1 m chords span surface creases.

## Fix round (the one round; no bar changed)
- us_markings.refine_strip: midpoint subdivision where the surface under an edge/centre midpoint departs > 4 mm
  from the chord (new rule values drape_tol_m 0.004, drape_min_seg_m 0.1, ESTIMATE, labelled fix round).
  In-memory check on the release: 20,718 tris, centroid dz 0.0146..0.0283, 0 outside.
- New test test_crease_inside_a_chord: fails on the round-1 module (`failfirst_crease_round1.txt`), passes now
  (19 OK).
- Round-1 views (views.json) were inside buildings; views2.json puts the eyes on released road centrelines
  (mkviews.py). Rendering round 1 into render_r1b (queued on the heavy lock).

## Next
Look at render_r1b; fold any look fix into the same round; then run_mark2.sh snap tests build check zipcheck build2
head ident_rot; eval (eval2.json); renders round 2; DESIGN_MARK2.md section 6; MARK-2-final.md.
