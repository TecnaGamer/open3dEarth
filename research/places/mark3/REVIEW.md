# MARK-3 review record

Round 1 (comprehensive, Codex, read-only, 2026-12-11): CHANGES-REQUIRED; no P0/P1.
1. P2 introduced: dedup of nearby OSM crossing nodes can discard the explicit-marking evidence (a lower-ID signal-only node wins over a higher-ID crossing:markings=zebra node 2 m away), so the gate then removes an explicitly marked crosswalk and its stop lines (us_markings.py ~563, ~405). Accepted.
2. P2 introduced: with no road look, a known asphalt or concrete material does not take precedence over a conflicting paver tag (test_mark3.py:29 even expects paver); violates the registered class order look > material > tag. Accepted.
3. P3 introduced: C5 reported met although stored reports differ outside us_markings (level, tiles, check); no per-record triangle reconciliation for C5(d). Accepted: reconcile per record or restate C5 honestly.
4. P3 introduced: tests too weak (two in-memory mutations passed all six gate tests: paver stalls keeping paint; removing zebra/ladder/ladder:skewed exemptions). Accepted.
5. P3 introduced: suppressed markings counted as drawn in planner counters and README. Accepted.
Confirmed OK: C1 miss honestly reported (0 of 11); C2 11 of 23; C3 all supported kept; C4 zero stop-line suppressions; only white/yellow marking primitives changed; region file identical to acc3r; default-off path skips classification; suppressed records keep ids, no dangling refs; surface=paved, lane-only and missing surface keep current behaviour.
Plan: ONE fix round on findings 1-5, then one targeted verification (budget 1 + 2).

## Fix round and verification round 1 (Codex, 2026-12-11): ACCEPT-WITH-RESIDUALS
Findings 1-5 verified fixed (dedup carry, class order without road look, C5(d) per-record reconciliation 4,906 = sum of suppressed_tris, both reviewer mutations caught, counters/README separate suppressed from drawn). 35 tests pass (test_mark3 + test_mark2_us). Default-off build byte-identical to baseline; deterministic under reversed input order; carry edge cases fine.
Residuals (P3, introduced by fix, deferrable): (a) with the gate on, a zebra node 1 m from a lower-id signal-only node adds explicit_marked_node to the surviving record even on an asphalt way (geometry identical, record differs outside the gate), us_markings.py:571; (b) README says paint is expected "on asphalt and concrete only" but a surface=paved road with no decisive look/material keeps markings, us_markings.py:988. Disposition: accept both as documented residuals; fix the README wording at the next touch.
Commit note: build.py/run.py hold MARK-3 and ACC-5/6 hunks; committing is sequenced after ACC-8 rewrites the binding code.
