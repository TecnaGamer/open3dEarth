# EDIT-13 Codex review of the editor stack (f5db763..19f7286), recorded by the coordinator
Verdict: CHANGES-REQUIRED. All findings DEDUCED by Codex (read-only, tests not run); must be reproduced before fixing. Full text: handoff of the review agent (summarised here).
HIGH
1 Startup privacy gate checks a different object than /api/glb serves (list_features projection vs raw GLB; no region/CRS/bbox/source identity check of release vs region; roof-preview inherits). server.py:59,162; api.py:228; products_real.py:196; build.py:183.
2 Compile job can publish (CURRENT advanced) before the parent's privacy check; no spatial validation. compile_job.py:72,92; pipeline_real.py:533; api.py:264.
3 Compile snapshot writes follow symlinks/hard links; predictable _ui_compile/<sha-prefix>; written before pin_region containment. compile_job.py:30,68; cli.py:97; safeio.py:22.
4 Op log / binding diagnostics bypass privacy: existing layers unvalidated, /api/ops,/api/diff raw ops, /api/check can reveal denied tree key via rebind or candidate list, compile errors return child stderr. server.py:98,118,180; check_region.py:39; bind.py:131; merge.py:301; compile_job.py:89.
MEDIUM
5 wgs84_e7 layers bypass the mm-space privacy guard. server.py:102,118; api.py:114; bind.py:18; merge.py:116.
6 Tree conflict detection forgets earlier fields after rebinding (3 ops -> 1 tree, last wins silently). bind.py:135,150; merge.py:263.
7 Surface paint missing from visual cache key (stale GLB). pipeline_real.py:459; products_real.py:51,159.
8 Legacy roof path changes when roof_shapes absent (0.5 m hip-ridge rule applies with ext=False): violates opt-in invariant. scene_no.py:894; buildings_detail.py:266.
9 roof_shapes:"ops" remeshes untargeted buildings of a block, suppresses legacy roofs, trusts a source o3e:roof_edit tag. buildings_detail.py:2024,2055,2098; merge.py:351,469.
10 In-flight save can discard newer pending edits. editor3d.js:304,483,498.
11 Undo-last-save can undo an intervening change after reload; leaves pending empty. editor3d.js:503,507; app.js:140.
12 Superseding rewrites unrelated authored fields/metadata. editor3d.js:26,489; merge.py:520,580.
13 Check status/compile metadata/GLB not pinned to one revision (job id, expected sha). api.py:196; compile_job.py:36,50; editor3d.js:520.
14 Compiled view vs edit gestures use different scene roots. app.js:169; editor3d.js:153,278,303,341.
15 Clear-material / return-to-origin / flat-roof gestures leave previous edit in effect. editor3d.js:73,203,319,350; roof_preview.py:49.
16 Roof painting misclassifies steep roof faces (>0.5 normal rule) as walls; carry roles from mesher. schema.py:90; buildings_detail.py:1983; products_real.py:173; editor3d.js:174.
LOW
17 Bad input -> 500; append silently repairs invalid version header. api.py:99,132; schema.py:352,442.
18 Failed response after committed batch (fsync error); lock not anchored for all fs ops. api.py:38,152; safeio.py:45,79.
19 HTTP mutations can omit base_sha. server.py:142,327; api.py:190.
20 Roof controls keep values from previous building; NaN to null. editor3d.js:195,396,459.
Held: 127.0.0.1+token, Host/Origin/fetch-site, no route traversal, no subprocess arg injection; batch atomicity; version header rules; paint off path; engine neutrality scan clean.
