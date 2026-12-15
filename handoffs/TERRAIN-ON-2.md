# TERRAIN-ON checkpoint 2 (second PAUSE, Earth gate)

State = handoffs/TERRAIN-ON-1.md plus:
- test_rules5 + test_verify_v9 + test_verify_v11 re-run after CLEAR: 163 passed, 51 subtests passed (1027 s). Requested group earlier: 327 passed.
- Byte-identity run was in progress (first compile: fellspoint_place3_pier1 on the HEAD archive tree); killed on PAUSE (my loop shell
  pid 2068030 and compile pid 2068036 only). No digests recorded yet; partial output dir
  /home/tecnagamer/open3dearth-data/terrainon_ident/fellspoint_place3_pier1_head may be incomplete: delete it before re-running.

## Exact continuation (after CLEAR)
rm -rf /home/tecnagamer/open3dearth-data/terrainon_ident/fellspoint_place3_pier1_head*; then for reg in fellspoint_place3_pier1 rotterdam_slice1,
for tree in scratchpad/head and the repo, sequentially:
`TMPDIR=/tmp nice -n 19 .../envs/py/bin/python -I <scratchpad>/ident.py <tree> <reg>.json /home/tecnagamer/open3dearth-data/terrainon_ident/<reg>_<head|repo>`
(scratchpad = /tmp/claude-1000/-home-tecnagamer-Documents-open3dearth/8a88a05b-3176-41c7-b985-71d6af2ca9bc/scratchpad). Compare *.digests.json
(products + ledger equal); diff the *.manifest.json copies (only code digests may differ). Then handoffs/TERRAIN-ON-final.md and the <= 8-line report.
