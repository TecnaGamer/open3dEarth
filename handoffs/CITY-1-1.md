# CITY-1 checkpoint 1 (about 30 tool calls)
Done: read AGENTS, directive, demo30 PLAN, web2/3/5, instr3 notes, chunks.py, build.assemble, facades.py, facade_dump,
terms registry/attribution product check, scan_site. Baseline old stitch of <data>/web3/chunks/s2x2v2 running
(<data>/city1/old_stitch.sh, RSS via <data>/city1/rss_run.py) -> <data>/city1/old_site_s2x2v2.
Findings: assemble holds every L2 prim + every blob (memory ~ city size); scan_site keeps every raw tile (seen dict);
chunk_osm copies the whole region OSM per chunk (city: ~450 x 300 MB); crops made up front for every chunk; chunk names
c{i}{j} collide for i or j >= 10; shapely STRtree.query order is tree order (not index order) -> L0 ground ties need a
deterministic tie-break in the streaming L0; facade objects must keep chunk-frame records + a per-object rigid frame.
Plan: store.py (zstd, lossless narrowing, per-key sections) + stream.py (two-pass L2, per-cell L1, per-L0-cell ground);
facade flow per chunk (dump --continue, owned-subset truth, objects keyed to region tiles, frame matrix in index + reader);
scheduler signals/watchdog/load/disk admission; city config + plan command; crop-terms rule held (owner question).
Continuation: write research/places/city1/DESIGN_NOTES.md, then code + tests test_city1*.py, then Fells proofs.
