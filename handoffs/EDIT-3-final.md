# EDIT-3 final
Done: Milestone A editor (op log + static edits) default-off. Code: compiler/ops/{schema,bind,merge,cli,check_region,toy}.py; hooks (default-off) in compiler/real/pipeline_real.py, sources.py, assets/instances.py, compiler/cli.py (`ops` subcommand); terms record local.ops@1 + snapshot compiler/terms/snapshots/4101cda8...json + rule in attribution.json + local_only blocker in compiler/attribution.py. Tests: compiler/tests/test_ops.py (34, pass). Docs: research/places/edit3/{DESIGN,GUIDE,SCORES}.md, demo/.
Addendum done: optional intent (never shipped), review-mark verb, author + author_class mandatory (owner|generator_agent).
Residuals: (1) exact gate unreachable via footprint ops; pre-flight overlap check is the guard. (2) height edits land on the 100 mm roof lattice (50 mm bound). (3) full Fells compile not run; identity shown by key inputs. (4) one ops input per region, generic profile only, JSON Lines only. (5) test_cal0 fails 3 tests from existing kerb_osm constants, not from this work. (6) manifest of every release changes once (adapter table, code digest). (7) code is uncommitted.
Owner decisions (defaults taken, reversible): ODbL-style local_only licence; fail-closed orphan policy with warn_skip; edit beats lidar; JSON Lines first (GeoJSON/OSM XML open); toy layer synthetic; rebind radius 1500 default, 3000 max.
Generator-as-user hook: DESIGN section 8 (not migrated).
Continuation: none required.

## Addendum: review fix round (2026-12-12)
All nine fix groups implemented (see SCORES.md erratum). Code: `compiler/ops/{merge,schema,cli,check_region}.py`, hooks in
`compiler/real/{pipeline_real,sources}.py`. Tests: `compiler.tests.test_ops` 47 OK. Full suite log:
`<data>/build/tmp/edit3/full_suite.log` (expect only the 3 pre-existing test_cal0 failures). Residuals: mutation set not re-run;
demo not rebuilt; gate attribution unit-tested only; lidar override untested; ramp_merge not exercisable on the toy; DESIGN.md/GUIDE.md
not yet updated for ekey/report location (SCORES erratum is authoritative). No commit.

## Addendum 2: final fix round (2026-12-12)
Root-cause redesign: input snapshot (sources.ops_snapshot) and exact neighbour invariant (merge.same_feature, one documented re-noding relaxation). P2s fixed (alias checks, op-type fuzz, height attribution, tree.add duplicate). test_ops 64 OK; mutations 22/22 killed; demo rebuilt; full suite log full_suite2.log in <data>/build/tmp/edit3. See SCORES.md Erratum 2. No commit.

## Addendum 3 (scope cut 26a)
Implemented as in REVIEW.md: exact equality (merge.same_feature/same_terrain_outside), overlap-or-touch refusal at 50 mm (merge pre-flight and schema add-add), per-compile SnapshotRoot, O_NOFOLLOW reads. HEAD includes CV-9 (5f1f896); no roof_colour/build/facade/run hunks touched. Evidence and numbers in research/places/edit3/SCORES.md Erratum 3. Scratch: build/tmp/edit3/{mut7.py,mut7.log,full_suite3.log,ident_*.txt}.

## Addendum 4 (gap closure)
test_ops 72 OK; all cut mutants killed (bbox via L-shape fixture, stale pattern fixed, obsolete dropped); demo rebuilt (build/edit3_demo4) and PNG regenerated; pre-existing failures reproduced on clean HEAD. See SCORES Erratum 3b.

## Addendum 5 (round 5, six findings)
Done: exact rational terrain gate (compiler/ops/exact_terrain.py), old-footprint pre-flight, descriptor-based writes (compiler/ops/safeio.py) and reads (fstat regular, nlink 1, size before read), canonical-ring keys, duplicate members and surrogates refused, GUIDE/DESIGN/SCORES updated (root-cause 10 lines in DESIGN). Evidence: SCORES "Round 5". test_ops 93 OK; suite 2096 tests with the 4 pre-existing failures; Rotterdam identity empty; Fells differs only in manifest.json; demo rebuilt (build/edit3_demo5). Residual: only planar toy terrain exercised; nonplanar real tiles would be refused, not accepted. Scratch: build/tmp/edit3/{mut9,mut10,mut11}.log, full_suite4.log.

## Addendum 6 (terrain finding, pin race, one reader)
See SCORES "Round 5b" and DESIGN "Terrain editing is deferred...". Terrain gate kept pending the coordinator's decision because footprint edits change terrain tiles (measured). schema.read_file shadowing removed; safeio.write_atomic(forbid) decides aliases on the opened dir fd.

## Addendum 7 (owner cut: height/tree ops only; footprint ops deferred)
Milestone A = building.set, tree ops, review-mark, note. building.add|replace|delete rejected with OPS_FOOTPRINT_DEFERRED (item 20 open; later milestone with a redesigned terrain gate). exact_terrain.py moved to research/places/edit3/deferred/ (not importable from compiler/; two open findings in its header). Safety check: all terrain tiles byte-identical to the layer-free baseline (merge.same_feature, no tolerance); forced change refused. test_ops 73 OK; 7/7 mutants of the new checks killed; demo rebuilt (build/edit3_demo6) and PNG and toy_edits.ops.jsonl regenerated. DESIGN, GUIDE, SCORES (Round 6) updated; earlier addenda that mention footprint ops, the pre-flight or the exact gate are superseded. Full-suite and identity numbers: SCORES Round 6 / final report. No commit.
