# DEMO-27 checkpoint 1 (observer, opus)

## Done
- Read AGENTS.md, DEMO-19-final, DEMO-20-final, facade.py observation format (OBS_FACTS, checks), DESIGN.md 15.1/15.2.
- Work dir `<data>/demo27/` (scripts copied from demo19/demo20 with the current route `out/demo23/route.json`;
  new `zoom.py` plan map, `crop.py`, `cover.py` photo coverage per 20 m of route).
- Photo coverage (LOCAL-MEASURED): s 0-100 rich (2014-2020 perspective), s 100-200 sparse (2015), s 200-280 none,
  s 280-500 rich, s 500-640 2025 panos, s 640-750 none.
- Part (b): I had already read the DEMO-19 table (the brief asked me to read DEMO-19-final first), so the blind
  re-identification was delegated to a separate agent (TASK DEMO-27-B) that was barred from all earlier conclusions.
  Targets 02480, 02477, 02481, 02614, 02516. Result returned: identity agrees on 5/5; 02480 reads as yellow-ochre BRICK
  (DEMO-19: render, low confidence) and 02481 as beige brick (DEMO-19: render, low); frames dark (HYPOTHESIS) on
  02477/02516 vs DEMO-19 light. Same model family and same photos: not independent evidence.
- Part (a) readings settled (DEDUCED by eye): 02695, 02384, 02390, 02373, 02514, 02515, 02592, 02619, 02620, 02618,
  02476; plus 02480 wall material re-read as brick (seen in 819675092280685).
- Left out (not sure / no view): 02349, 02352, 02673, 02615, 02617, 02593, 02513, 02540, 02374, 02686, 02378, 02616,
  and the s 200-265 row (02389 02590 02388 02591 02408 02519 02518; 02387 02475 02478 02482): no photos.

## Remaining
make_obs.py -> derived/demo27_facade_obs_2026-12-08; build out/demo27 with demo26 flags; check --obstruction;
compare renders (demo20 compare.py adapted); final handoff.
