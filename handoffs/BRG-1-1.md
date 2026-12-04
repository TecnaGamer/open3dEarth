# BRG-1 checkpoint 1 | Claude Opus 5.5 | 2026-12-04 | nothing committed

## Done
- Read: directive addendum 2026-12-04, BACKLOG BRG/MARK, DESIGN_REF1/REF2/M2c, BNE_REUSE, REF-2-3, SYNTHESIS, R-014/R-014b.
- On-disk survey (LOCAL-MEASURED, scratch scripts in session scratchpad brg1/survey{1,2,3}.py):
  - Bergen NVDB type 60: 17 objects (11 Kassebru incl. Nygardstangen I-V/viad V/H, 1 Platebru Hansaparken, 2 Kulvert,
    3 Tunnelportal, 1 Stottemur; Nonnekloppen = G/S-bru, steel Kassebru (435), 79.5 m). Attributes incl. Byggverkstype,
    Lengde, Lengste spenn (12/17), Bredde, Materialtype, Brukategori. No clearance attribute in the extract.
  - OSM: Rotterdam 38 bridge ways (Erasmusbrug 7 ways bridge=yes, NO bridge:structure, NO movable tag; Rijnhavenbrug
    man_made=bridge bascule; Nieuwe Leuvebrug), Bergen 25 bridge ways (Nygardstangen bru/viadukt trunk + links). Zero
    bridge:structure tags in either region. No railway bridges in either slice (tram only).
  - BGT overbruggingsdeel 32: dek 11 (levels 1,3), pijler 21; hoort_bij_typeoverbrugging all waardeOnbekend.
  - Willemsbrug, De Hef, Puddefjordsbroen, Maastunnel: NOT in the 1 km slices.
  - AHN4 LAZ whole tiles skipped (>1 GB); PC-1 used cached 37HN1_03/_08/_09 subtiles (deck_fits.json, 30 decks).
- BNE (read-only): docs/BRIDGE_CLEARANCE.md, BRIDGE_JUNCTION_VALIDATION.md, TAIWAN_BRIDGE_LEVELS.md, CHANGELOG bridge
  entries read (GitHub issue numbers listed there).
- Licence verification dispatched to sub-agent (TASK BRG-1-SRC, Sonnet, background).

## Remaining
1. fixtures compiler/fixtures? -> decide dir (compiler/tests/fixtures_brg1/), test_brg1.py.
2. DESIGN_BRG1.md, research/BRG1_SOURCES.md (survey), BNE_REUSE append, research/prompts/*.md.
3. Run tests, handoff BRG-1-2.md.
