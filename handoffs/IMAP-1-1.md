# IMAP-1 checkpoint 1 (2026-12-09)

Role: researcher and measurer. Model: Claude Opus. Nothing committed.

## Done
- Read AGENTS.md, DATA_SOURCES.md, LICENCES_BALTIMORE.md section 2, AUTO_FACTS.md, DESIGN.md 15.1 and 20, the
  directives of 2026-12-08 (places) and 2026-12-09 (decisions), and handoffs/FELLS-4-final.md.
- Converted the box with the repo geodesy: lon -76.5963..-76.5904, lat 39.2803..39.2872. The held iMAP pull
  (2026-12-08) reaches lat 39.2848 only (the old box).
- Listed the REST folders of mdgeodata.md.gov: imap (24 folders), imagery (8), lidar (28). A per-layer survey with
  box counts runs in the scratchpad (`svc.py`, outputs svc1.json and svc2.json).
- Terms, PUBLISHED: State Government 10-1501 and 10-1502 (2025 Statute Web PDFs); the MD iMAP Data Submission Policy
  v3.0 (March 2025) carries the standard "Access and Use Constraints" statement and the "MD iMAP" credit rule; the
  Hub pages for imagery overview, orthoimagery and the 2025 Northern Tier collection were read (six-inch leaf-off;
  3-inch Baltimore City 2025; obliques only as a licensed buy-up).
- Held CAMA profile: storeys appear in the style text ("N Story"), in subarea rows (STRY) and in BLDG_STORY (171 of 737
  points). There is no roof or colour field. Construction appears as DESCCNST (Brick 298, Frame 49, ...).

## Next
- Measurement script tools/eval/imap1_cama.py: join parcel and CAMA to released buildings; compare storeys, material
  and shop with photo facts (FELLS-4 merged file, Mapillary facts only), OSM levels and lidar heights (fells4
  geom.json). The private building is excluded through a file under `<data>`.
- Fetch the north strip of the same layers and the small extra layers into `<data>/raw/mdimap_more_2026-12-09`.
- Write research/places/IMAP_SURVEY.md and handoffs/IMAP-1-final.md.
