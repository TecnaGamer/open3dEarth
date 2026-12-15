# WEB-5 final (2026-12-14): Mapillary facade facts, pavilion facts, plaza paving in the demo; Pendry arch and columns back
Nothing committed. Detail: research/places/web5/DESIGN_NOTES.md (design first; section 6 results). Checkpoint: WEB-5-1.md.

## What changed
- Gate: scan.open_only_problems(accept_fact_sources=...) accepts non-OPEN facade facts whose ids cite only accepted keys
  (report + layouts); dotted section names ("pavilions.facts"). Default () = WEB-4 gate.
- Attribution: build(accept_fact_sources=...) (reviewed level_sections.json fact_sources entry, same terms record as
  attribution.json mapping, FACT_ACCEPT_UNKNOWN / FACT_ACCEPT_MISMATCH); section sources may be owner observations (no terms
  record, no licence text, fixed credit) or unstated (report_attribution null); doc keys accepted_fact_sources and logos
  only when the new arguments are used (manifest without them byte-identical).
- Table compiler/terms/level_sections.json: pavilions.facts (sha256 c263bb03...) and plaza_paving (7eabdfca...) pinned as
  owner reference observations; held {}; fact_sources.mapillary (md_parcels NOT accepted); logos com.mapillary@1 (pinned PNG).
- compiler/web: defaults PHOTO_SECTIONS (+pavilions.facts, plaza_paving), PHOTO_FACT_SOURCES ("mapillary"), CLI
  --photo-fact-sources; load_logos (fail closed when a used record requires a logo); credits page shows the logo linked to
  mapillary.com and the owner-observation credits. New compiler/web/obs_filter.py (OPEN + accepted-key facts; MD iMAP parcel
  facts dropped) because the adapter's open-only switch is all-or-nothing (adapter untouched).
- Download: Mapillary press-kit logos.zip (1,728,942 B, sha256 932eb1c5..., no repo licence; used per Terms s.11 only).

## Results
- Level <data>/web5/build_look (300.7 s, nice 19, heavy lock): Pendry floors 2, profile [7.20, 5.76] m, portal 1, columns 6.
- Site <data>/web5/site: 33 tiles, scans clean, 69 credits, 7 terms records, no blockers, 70 MB.
- Shots research/places/web5/shots/01_pendry_front_after_web5.jpg (vs web4/shots/01, 02), 02/03 Broadway Square before/after
  (grey -> red brick), 04_pavilion_after_web5.jpg (unchanged look: owner facts = class prior), 05_credits_mapillary_logo.jpg.
- Overview cold: 3.48 MB / 12 req, first frame 64 ms, complete 124 ms. Pendry view 12.20 MB (WEB-4 12.04). fps 58.6 (display
  cap); timer-query ESTIMATE ~700 fps uncapped (GPU 1.05 ms, CPU 1.42 ms/frame; WEB-4 ~750).
- Tests: test_web5 17 OK (16 fail on HEAD); web1/web2*/web3*/web4/instr1/instr2/attr1/attr2/attr4 OK; rules_coverage 22 passed.
  test_web4: two WEB-4-hold assertions updated (superseded by the owner answer).

## Residuals
Footer disclaimer still says "Generated from open data"; logo on credits page only (map footer: owner question); press-kit
repo has no licence (s.11 use only); BY-SA reach of photo facts unresolved; chunks.py city pipeline still strict open-only.
Files: compiler/web/{scan,build,__main__,obs_filter}.py, compiler/attribution.py, compiler/terms/level_sections.json,
compiler/tests/{test_web5,test_web4}.py. Data: <data>/web5/{build_look 332 MB (kept: the site's level), site 70 MB,
facade_observations_mapillary.json, *.sh, logs}, <data>/downloads/web5 (2.1 MB). Own servers stopped, tabs closed. df: 312 GB free.
