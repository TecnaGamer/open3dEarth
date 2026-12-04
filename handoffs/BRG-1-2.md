# BRG-1 checkpoint 2 | Claude Opus 5.5 | 2026-12-04 | nothing committed | LIGHT LOAD requested by user (1 thread, nice 19)

## Done since BRG-1-1
- Licence sub-agent (BRG-1-SRC, Sonnet) returned: mostly UNVERIFIED (primary pages 404/400). PUBLISHED: Kartverket
  terms (free products CC BY 4.0; Norge i bilder = licensed product, not open), 3D Basisvoorziening OGC API CC BY 4.0
  with no bridge collection, AHN DTM data.overheid record CC0 1.0, OSM wiki bridge:structure/support/movable values,
  data.norge.no NVDB bridges record "Open license"/NLOD (record unpublished 2025-09-18).
- LOCAL-MEASURED: AHN4 class 26 holds 1,029,201 points inside the Erasmusbrug deck polygons (PC-1 stats) = deck class.
- LOCAL-MEASURED: Bergen release m3v2 manifest scene.report.structures.bridges_not_emitted: both culverts
  ('never_clears_ground (Bru i fylling)'), Nygardstangen VI (not_a_deck), Nygard fra/mot sentrum, Hansaparken halvbru.
- PC-1 Rotterdam: 30 deck groups: 12 fitted, 2 poor_fit, 16 insufficient_evidence.
- Wrote compiler/tests/fixtures_brg1/make_fixtures.py and 16 fixtures (13 synthetic, 3 real-derived), 160 KB total.

## Remaining
1. compiler/tests/test_brg1.py (contract checker, fail-first geometry via compiler/validate, capability tests).
2. compiler/real/DESIGN_BRG1.md, research/BRG1_SOURCES.md, BNE_REUSE append, research/prompts/*.md.
3. Run test_brg1 single-threaded; handoff BRG-1-3.md.
