# WEB-5 checkpoint 1 (2026-12-14)
Done: design note research/places/web5/DESIGN_NOTES.md (sections 1-5). Code: compiler/web/scan.py (accept_fact_sources,
dotted sections, section_get, fact_accepted), compiler/attribution.py (accept_fact_sources, owner_observation sources,
unstated sources, dotted sections, logos), compiler/terms/level_sections.json (pavilions.facts, plaza_paving pinned;
held {}; fact_sources.mapillary; logos com.mapillary@1), compiler/web/build.py (PHOTO_SECTIONS + PHOTO_FACT_SOURCES
defaults, load_logos, credits page logo/owner credits), compiler/web/__main__.py (--photo-fact-sources),
compiler/web/obs_filter.py (new). Tests compiler/tests/test_web5.py 17 OK (1 skip: real level); test_web4 16 OK after
updating the two WEB-4 assertions the owner answer superseded (held table; plaza_paving now SECTION_UNREVIEWED).
Logo: logos.zip 1,728,942 B sha256 932eb1c5... in <data>/downloads/web5/mapillary_logos/ (extracted PNGs + guidelines PDF in x/; the dark 2x PNG copied to mapillary_logo_dark_2x.png).
Running: <data>/web5/build_look.sh (own pid in build_look.pid), waiting on /tmp/o3e-heavy.lock.
Filtered observations <data>/web5/facade_observations_mapillary.json sha256 5a65e541... (1638 OPEN + 199 Mapillary;
320 md_parcels dropped).
Remaining: site build (site.sh with --section-spec x3), scans, browser shots (web4 camera), measurements, fail-first
run of test_web5 on HEAD archive, other suites, df, delete intermediates, final docs.
