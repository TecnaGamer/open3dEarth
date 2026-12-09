# ROAD-1 checkpoint 1 (ground and road look), 2026-12-08

Done (read-only investigation, ~25 tool calls):
- Read AGENTS.md, DESIGN.md (1-20), build.py, level.py, mesh.py, look.py header, check.py Ground, release.py.
- Shots `shots_demo33` (montage + cam01/03/07/08) judged; release `out/reg4/rot/releases/da5521ef...` measured with
  scratch scripts (not in repo).

Evidence (LOCAL-MEASURED, release da5521ef, surfaces within 20-30 m of the demo route):
- Road/footway edges are FLUSH: 2545 m of road boundary meets footway paving, height difference median 2 mm
  (p10 -1 mm, p90 5 mm); terrain paving 203 m (median 22 mm), grass 166 m, red cycle track 152 m. Steep (kerb face)
  area of road + footway features: 0.4 m2 in total. So there is no kerb in the release at all; asphalt meets paving
  in one hard texture seam (visible in cam01, 03, 07, 10).
- Markings: 387 in the release (202 edge, 146 lane line, 39 arrows). Within 15 m of the route only 40 m of edge line;
  most route roads have boundary state "unknown-convention" (NL erftoegangsweg) or "none" (no centre line, EHK).
  That is the release's decision, not an adapter defect. The adapter DROPS all 39 arrows (geometry_kind "symbol",
  closed outlines; `Release.marking_runs` keeps only lines).
- Texture albedo (linear luminance of colour maps): asphalt 0.172, paving_block 0.331, kerb_stone 0.605 (too bright,
  manifest says "tint down"), red asphalt 0.154. Asphalt/paving ratio 0.52 is plausible; asphalt colour left alone.
- Paving UVs are world-axis planar (mesh.corner_uvs), so block rows run diagonally to kerbs that are not N-S/E-W.
- Lane tables in markings.json carry `country` (NL here): a generic key for per-country kerb/gutter styles.

Decision (design note to be written as DESIGN.md section 21):
1. Kerb band + gutter band along every carriageway edge that meets a footway / paving / verge, from the released
   surfaces (boundary edges of road asphalt), flush (no collision change; the release has no kerb step), per-country
   style table (NL concrete kerb, US granite curb + concrete gutter pan; default), procedural textures from the CC0
   kerb_stone / asphalt sets.
2. Paving UVs aligned per feature to the adjoining carriageway edge direction.
3. Render the release's arrow symbols (closed outlines -> triangulated, draped like line markings).
4. (if budget) invented patches / sealed cracks. Wheel-track wear NOT done: soft blending needs a second UV set or
   detail map, both unverified in game.
Flag: `--road-look` (opt-in), module `compiler/adapters/beamng/road.py`.

Remaining: write design note, implement road.py + hooks in build.py/run.py, tests test_road1.py, build out/road1,
render textures to PNG and inspect, final handoff.
