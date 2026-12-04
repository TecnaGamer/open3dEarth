# MARK-1 final (2026-12-04, Claude Opus 5.5)

## Delivered
- compiler/real/DESIGN_MARK1.md (contract, rules, results), compiler/real/markings/SOURCES.md (survey + method table +
  measured aerial test), compiler/real/markings/{model,conventions,lanes,generate,drape,product,check,proto,render}.py,
  compiler/tests/test_mark1.py (18/18 OK; 9 invalid fixtures + naive-drape regression).
- research/prompts/MARK-1-DR{1-conventions-NL-NO,2-aerial-extraction,3-junction-lane-topology}.md;
  research/BNE_REUSE.md MARK-1 section appended.
- Outputs (read-only use of out/ref2/bergen/build and out/m3v2/rotterdam/build): out/mark1/{bergen,rotterdam}/
  {markings.json, summary.json, render/*.png}; out/mark1/rotterdam/{ortho_eval.json, ortho_overlay_full.jpg,
  ortho_eval.py, overlay.py}. Screens: docs/screens/mark1/{bergen_nonnekloppen_drive.png, bergen_nonnekloppen_deck_top.png,
  rotterdam_vasteland_top.png, rotterdam_vasteland_ortho_overlay.jpg} (all <= 60 KB).
- Download (approved <= 50 MB): /home/tecnagamer/open3dearth-data/raw/pdok-luchtfoto-mark1/ (capabilities.xml 41 KB,
  vasteland_orthoHR_8cm.jpg 320 KB sha256 8c50d6ba4dadd9b65e214a1a945744e8d216ac3dce9ffb112316ffa88425692c, provenance
  json with URL; licence: capabilities "open data cc-by", Fees/AccessConstraints None; CC BY 4.0 text unconfirmed).

## Measured (see DESIGN_MARK1.md Results)
Bergen Nonnekloppen is an NVDB Sykkelveg (1S,2S): 1 continuous yellow centre line, 45 dashes over approach-deck-approach,
checker OK, 19.8 KB, 0.54 s. Rotterdam Vasteland: 3 lane lines + 2 arrows, checker OK, 20.9 KB, 4.5 s. Ortho: paint
detectable (contrast 80/255), pattern measurable (1.12/2.76 m => 1-3, replaced the 3-9 ESTIMATE), width not
(FWHM 0.24 m); generated lane line offset p50 +0.14 m (p10/p90 -0.80/+0.70); observed solid edge lines contradict the
NL no-edge-line default.

## Fixes found by running
up-facing filter (slab undersides were treated as surfaces -> 193 false steps); ray pieces split at a vertex on the
ray must be merged (caused false corridor gaps); conservative edge smoothing (never outward); cycle-track role.

## Not done / residuals
Release/pipeline hooks not applied (shared files busy; need a compile); validator hand-over of check.py to
compiler/validate (M3-T3). NL edge-line rule and conventions need DR1; lane additions (turn bays) need lane-table
events (MARK-2); stop/give-way need OSM control nodes or NVDB 519 (download request < 2 MB each); dash phase only from
observed markings (NVDB 99 / imagery).
