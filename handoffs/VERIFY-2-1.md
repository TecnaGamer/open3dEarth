# VERIFY-2 checkpoint 1 (implementer; nothing committed)
Done: compiler/verify/{release,delta,laws,compare,mutations}.py written; V1 decoders round-trip on Fells pier1 (8 products), Rotterdam slice1 (5), place2 new_rot (10 incl markings, bridges); verify() on real Fells sculpt releases: flata/flatb ACCEPT (8 changed records, all covered), bump15 (15 m stroke, reaches 2 buildings) REJECT.
Remaining: run mutation harness on real releases (research/places/verify1/mutate_real.py), write compiler/tests/test_verify*.py, CLI glue (compiler/cli.py `release verify`), docs IMPLEMENTATION_V1V2.md, regression pytest, final handoff VERIFY-2-final.md.
Scratch: /tmp/claude-1000/work. Releases reused read-only from /home/tecnagamer/open3dearth-data (tmp/e21_*, terrain1fells/out_*, out/place2/new_rot).
