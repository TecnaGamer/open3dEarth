# EDIT-6-REREVIEW2 (Codex; written by the coordinator from the reviewer's final message, since its sandbox was read-only)

**Verdict: CHANGES-REQUIRED** (DEDUCED; four planted changes outside the influence set returned CERTIFIED, LOCAL-MEASURED).

P1
1. Target identity: a tree target exempted an unrelated far tree with the same key but a different source; target ownership is inferred from scene maps (merge.py ~378).
2. Ordered geometry: swapping two excursions from the same far polyline vertex reordered four far segments and still certified; a mesh probe changing two far triangles from a shared vertex to coincident copies certified because local vertex references collapse to -1 (certify.py ~415).
3. Wedge material: a kerb range edit reassigned the wedge to a different far triangle; inserting a local triangle shifted far row indices and reassigned the wedge with unchanged attrs (certify.py ~483, pipeline_real.py ~211). The claimed residual does let an outside change certify.
4. Relations: removing a crossing whose whole overlap was far certified because one endpoint also had a local vertex; a near endpoint masked a missing endpoint (certify.py ~502).
P2: as_x dropped a GEOS-valid polygon with zero float area but positive rational area; ring order changed whether it was kept (certify.py ~68).
P3: P0 counts resolved (38 at R=0, 1 at R=1, 2 refusals through R=4).
Passed: zero-length edge, mixed collection, non-finite regressions; 45 selected tests.
Root cause (coordinator, DEDUCED): the gate compares index-encoded output (vertex/triangle indices, ranges) with local masking, so index shifts and collapsed references are unsound. Third round of related findings: stop patching.
