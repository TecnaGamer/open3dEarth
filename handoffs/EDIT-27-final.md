# EDIT-27 final handoff (implementer; nothing committed)

Done: all six EDIT-26 findings addressed in compiler/ops/export_package.py, ops/ui/compile_job.py, ops/safeio.py, ops/cli.py (export only);
tests compiler/tests/test_edit27.py (25) + updated test_edit25.py (13); docs research/places/edit27/{GUARANTEE,SCORES}.md.
Not touched: merge/schema/bind/check_region/sculpt/release_diff, ui/privacy.py, ui/static, real/{terrain,pipeline_real,sources_no,scene_no}.

Evidence (LOCAL-MEASURED): fail-first against `git archive d0214fd`: 21 of 25 new tests fail, 4 pass (regressions that must hold).
Full required suite: 153 passed twice (before and after the last patch: numeric denied-tail made opt-in for feature values so JSON offsets and digests cannot false-refuse).
Corpus sweep over 802,063 real features: 0 unknown classes / external keys / failing allowlisted values.

Mechanisms (one each): attributes = per-class allowlist + typed values (CLASS_ATTRS, INT_KEYS, NAME_KEYS...), external keys = EXTERNAL_KEY_SHAPES registry,
identifier rule `id_problem` on attributes/manifest/GLB strings; GLB = `regen_glb` (canonical bytes required by scanner, normals recomputed);
manifest values pinned (PKG_COMPILER, PKG_BUILDERS, DIGEST_RE, source registry); input digests = `input_digest` (public projection), observation ids =
`obs_ids` after projection; publication = stage 0700 -> read staged inode via fd -> check -> renameat2 NOREPLACE -> inode check -> fsync (PublishedUncertain,
CLI code EXPORT_PUBLISHED_UNCERTAIN exit 3); compile_job: ONE place sets terminal status, after scratch+job dir removal; denylist/pin inodes skipped in
clone (only when they have another hard link, to keep the EDIT-19 hook signature), output tree containing the denylist disables compile.

Residuals / deferred (details in GUARANTEE.md N1-N9): geometry not independent of private input (terrain private-zone predicate unwired; NVDB whole-line
retention; feature-id serials; supporting external keys); sea noding vs provenance not literally one list (not shared now); normals recomputed per feature
(crease shading across features not reproduced); int attribute values typed by kind only; new classes/attributes dropped/refused until listed; Linux only.
Deferred to others: server.py should pass --denylist path to CompileJobs(deny_paths=...); terrain private-zone wiring (TERRAIN-3); NVDB projection.
Test-scope note: loader->scene->export test covers only the toy OSM path (a way outside the window); the Norway coastline loader is not exercised end to end.
Continuation if more is needed: nothing pending; review should try (a) a Norway fixture through sources_no for coastline, (b) CLASS_ATTRS completeness for new classes.
