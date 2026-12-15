# WEB-1 checkpoint 2 (second PAUSE, 2026-12-14 evening)
## Done since WEB-1-final.md (round 1)
- Browser works (claude-in-chrome): range server `compiler/web/serve.py` (stdlib + single byte ranges); reader took the PACK path (mode packs).
- LOCAL-MEASURED cold load (fresh origin 127.0.0.1:8732, start view "Overview east"): 15.61 MB body / 15.65 MB transferred, 173
  requests, first frame 75 ms after reader start (+67 ms navigation), tiles view-complete 279 ms, last resource 391 ms; 0 errors.
  Earlier street start view (cold, 8731): 18.75 MB, first frame 632 ms, complete 1129 ms. Live rAF 230-240 fps (idle, not the bench).
- Fixes: views named and an east overview candidate; view list now in the build id; attribution line collapsed (click to expand).
- Draft shot: research/places/web1/shots/draft_overview_east_v1.jpg (zone not in its frustum: scratchpad viewcheck.py prints booleans only).
- Found: L1/zone public-base colours far too pale; release kerb_stone is the magenta placeholder [1,0,1]. Code fix written (base_material:
  sRGB->linear, placeholder -> stone grey), NOT yet rebuilt.
## Remaining
rebuild site (47 s), rerun test_web1, serve on a fresh port, ?bench=10 fps, plain http.server file path check, screenshots (overview east,
street 1-4, credits page), numbers into DESIGN_NOTES + WEB-1-final, kill server, delete nothing else.
