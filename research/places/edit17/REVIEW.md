# EDIT-17 Codex re-review of the privacy/integrity group (commit 1dd1241), recorded by the coordinator
Verdict: CHANGES-REQUIRED (DEDUCED unless stated; /tmp read-only so no pytest run).
HIGH
1 Release gate checks GLB labels, never rendered geometry (POSITION accessors, binary chunk, transforms); Arrow positions_q unused by gate; roof-preview vertices/tags/attributes unchecked. privacy.py:177,234; api.py:308; server.py:185.
2 Manifest already records CRS/profile/bbox (crs_epsg, vertical_epsg, profile); gate ignores them; manifest input digests not compared to region pins. pipeline_real.py:131,317; privacy.py:214.
3 Compile isolation: worker drops dir descriptor before child path resolution; containment checked only after child; clone has inspect/link gap; refused job leaves job-local CURRENT/products on disk. safeio.py:78,90; compile_job.py:124,141; pipeline_real.py:536.
MEDIUM
4 [LOCAL-MEASURED] denied identifier accepted as an op ID (note op); responses echo op IDs; mutation paths gate only incoming ops with a synthetic header; a replaced layer can be mutated. privacy.py:276,313; server.py:130,221; api.py:184,199.
5 Binding privacy gate runs after source records influenced the result (tree delete rebinding to a denied key; diagnostic codes differ). server.py:195; privacy.py:324; bind.py:107; merge.py:297; compile_job.py:152.
6 [LOCAL-MEASURED] Malformed values still raise uncoded exceptions (geom.holes:1 TypeError; 10**400 OverflowError; two same-target building.set with set:1 / set:[[]]). privacy.py:260,292; schema.py:423,454; server.py:414.
7 Browser does not reconcile 503 uncertain writes (no sha compare; undo says nothing changed). editor3d.js:523,539; app.js:134.
8 roof_shapes "ops" + building_detail "osm_roof_shape": filter bypassed; neighbours can remesh (OPS_NEIGHBOUR_CHANGED). merge.py:188,353; buildings_detail.py:2030,2069.
LOW
9 Check button omits base sha; need_sha checks length only. server.py:155,190,370; app.js:146.
Holding: paint cache key; hip-ridge gating; _load_valid header repair; source o3e:roof_edit tag ignored.
Coordinator note: second related round on the privacy gate (EDIT-15 then this). Per AGENTS.md: root-cause reassessment, not another per-endpoint patch.
