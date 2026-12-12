# MARK-3 scores: level 30 (material-gated markings) vs level 29b (2026-12-11)

Design and bars: DESIGN.md (sha256 e1673b38...5bfbe written before any code or build). Level 30: out/mark3 (o3e_fellspoint_30), recipe of 29b plus `--us-markings-surface-gate`, corners off, same shapes. Scores: <data>/build/tmp/mark3/score.py on the two build reports and research/places/acc4/result_v2.json. Labels: LOCAL-MEASURED unless noted. The ACC-4 sets are auto statuses, not ground truth; ACC-4 itself is one non-blind reader, small n.

| Bar | Result | Verdict |
|---|---|---|
| C1 crosswalk: >= 0.50 of the 11 unsupported suppressed | 0 of 11 (0.00). Pre-run expectation was already <= 3 of 11 | MISSED (expected) |
| C2 centreline: >= 0.40 of the 23 unsupported suppressed | 11 of 23 (0.478); the 3 supported on asphalt/concrete are untouched | MET |
| C3 no false suppression: 9 supported crosswalks, 3 supported centrelines, 6 supported stop lines kept | 9/9, 3/3, 6/6 kept (also 1 supported lane line kept) | MET |
| C4 every suppressed stop line is on a paver way | no stop line suppressed (0 off-paver suppressions) | MET (vacuous) |
| C5 change set | (a) compile release `diff -rq` vs 29b empty; (b) build report differs only in level, tiles, us_markings, check; (c) collision, materials and every non-marking visual primitive identical (per-material float/index content over all 8 changed tiles: only o3e_v_marking_white in 5 tiles and o3e_v_marking_yellow in 8 tiles change; level-name strings aside); (d) 0 unsuppressed records changed, ids identical | MET |
| C6 default-off identity | Rotterdam demo35 build `diff -rq` empty; Fells compile release identical (flag is build-only); 29b rebuilt without the flag `diff -rq` empty against stored out/acc3/build (whole package and report) | MET |
| C7 chain | compile, remap, pav, roof, build, check --obstruction (pass), check --zip (problems []), second build `diff -rq` empty, ownership gate (compile step) all exit 0 | MET |
| C8 tests | compiler/tests/test_mark3.py 11 OK; test_mark2_us 20 OK; mutation harness 14 of 14 detected (one survivor found and fixed in the test first: build refusal message) | MET |

## What changed (29b -> 30)
- Paver ways (22 of the OSM car ways with released surface: all their released features sett/cobblestone/brick or paving class; 0 mixed ways): `paver_ways` in the report.
- Suppressed records: centrelines 13 (42 -> 29 drawn), angled stalls 3 (8 -> 5), parallel stalls 4 (25 -> 21). Crosswalks 52 and stop lines 32 unchanged; lane lines unchanged.
- Visual marking triangles 20,660 -> 15,754 (-4,906, -23.7 %); packaged tiles changed 8 of the tile files, markings only.
- In ACC-4 terms the 11 suppressed unsupported centrelines are way 1017844042, 114769285, 75472072, 75472082, 773568581, 583, 584, 585, 586, 98040486, 98040589 (all sett/cobblestone ways); one indeterminate centreline (6012918) and 6 stalls (several unsupported by ACC-4) also fell.

## Why C1 misses (DEDUCED from the OSM file, not a code defect)
The 11 unsupported crosswalks lie on carriageways tagged asphalt or concrete in OSM; none of the releases' carriageway features is a paver class there, so a material rule has nothing to act on. 4 of the 20 usable crosswalks have a crossing footway tagged paving_stones, and all four also say `crossing:markings=lines/yes`; 3 of them are unsupported, 1 supported (12703936166). What-if, not implemented: letting the paver surface of the crossing way override an explicit marked tag would remove 3 of 11 unsupported (0.27) and falsely remove 1 of 9 supported (violates C3). ACC-4's reading that the missing crosswalk paint is on "brick or cobble streets" is therefore not reproducible from the generator's own surface classes; either the streets are brick in reality and tagged asphalt in OSM (no source in the generator says so), or the paint is simply absent for other reasons (aged paint, maintenance). Closing C1 needs evidence outside the material rule (the ACC-4 imagery-derived paint-evidence gate, owner decision D2, or an owner-supplied per-crossing list).

## Renders (out/mark3/render/{before,after}; 4 locations x top-down + 2 street angles; private zone distance > 400 m; none sent)
A (poses 00-02), B (03-05), C (06-08): suppressed centrelines on sett/cobble streets; D (09-11): supported centrelines on asphalt (control, paint stays). Top-down A inspected by eye: the double yellow on the sett street is gone, kerb and surface unchanged; before/after otherwise identical.

## Limits
Whole-way granularity only (a way half brick, half asphalt in reality keeps all its paint when any feature is not paver, none such in this region). The rule is an inference from surface classes, not observed paint (INFERRED). Parking-lot stalls off OSM ways, lane dashes and arrows, and ladder-vs-transverse style remain out of scope.

## Erratum (2026-12-11, after REVIEW.md round 1; level 30b, out/mark3b, o3e_fellspoint_30b)
Fixes to review findings 1-5 (code: us_markings.py; tests: test_mark3.py, now 16 tests, mutation harness 24 of 24 detected including the two reviewer mutations "stalls keep paint" and "drop zebra/ladder/ladder:skewed exemption"):
1. Crossing dedup: when a nearby node is dropped as a duplicate and it carries an explicit marked tag, the surviving record gets `explicit_marked_node` (gate mode only; default output unchanged) and the gate honours it, so the crosswalk and its stop lines stay. Fixture: lower-id signal-only node plus a 1 m zebra node. This region has no such pair, so level 30b restores nothing.
2. Class order look > material > tag now also without road look: a known asphalt/concrete material beats a paver tag; a paver material beats a paint tag; unknown material lets the tag decide. The old test that expected paver is corrected. Level 30b has the same 22 paver ways as level 30 (the road look decides there).
3. C5(d) reconciled per record: each suppressed record carries `suppressed_tris` (what it would have drawn); their sum is 4,906 = 20,660 - 15,754, and `surface_gate.suppressed_tris` says 4,906. C5(b) corrected: the stored build report differs from 29b in `level`, `tiles`, `check` (level name, tile file names, check counters) and in `us_markings` (records_by_type, counts, records, surface_gate, visual_tris); the earlier text "only the us_markings block" was wrong. Everything outside markings stays as stated in (c).
4. Tests: paver fixture with diagonal stalls, positive exemption for lines, ladder, ladder:skewed, zebra, yes, crossing=marked, crossing=zebra, dedup scenario, counters and README, material order.
5. Planner counters now move a suppressed marking from `drawn:*` to `surface_gate suppressed:*` (centreline drawn 44 -> 31, diagonal stalls 8 -> 5, parallel 26 -> 22 in the counters; records unchanged); the README lists "Drawn" without `:suppressed` keys and a separate "Suppressed, not drawn" list.
Re-score on level 30b: C1 crosswalk 0 of 11 suppressed, still MISSED. C2 11 of 23 MET. C3 9/9, 3/3, 6/6 kept MET. C4 no stop line suppressed. C5 MET with the corrected text (30b vs 30: tile and collision content identical; differs only in README, build report counters and `suppressed_tris` fields, check counters, level name). C6/C7: see MARK-3-final.md addendum (identity and chain results).
