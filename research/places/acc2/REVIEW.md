# ACC-2 review record

Round 1 (comprehensive, Codex, read-only, 2026-12-11): CHANGES-REQUIRED. Default-off identity verified (saved default file 7196a55b; G6 predicate unchanged; no set-order regression).

| # | Sev | Finding | Disposition |
|---|-----|---------|-------------|
| 1 | P1 introduced | C4 fails for building 1220 (cells >2 m: 0 -> 6, MAE 1.286 -> 0.112); the producer's MAE/P90 checks allow it; the refusal of the regularised shell is G8, not A1 as scored | Accepted; fix (shell must not add >2 m cells, or fall back to the box) and correct the scoring text |
| 2 | P1 introduced | C7 +23.8% against +10%; no per-shell or aggregate triangle cap; the reader rejects over 100,000 vertices / 200,000 triangles / 16 MiB only after production | Accepted; add per-shell and aggregate caps with a documented rationale and measured effect; the +10% bar was an estimate, a cap level goes to the owner as a decision with data |
| 3 | P1 pre-existing | A stale shapes file can replace a different building when another release reuses an id (loader checks id and 3 m bbox only) | Recorded as pre-existing, not this change; separate task if the owner agrees; not blocking ACC-2 |
| 4 | P2 introduced | G7 (lane intrusion) runs after the ladder choice, so the staircase is never tried when the regularised shell fails G7 | Accepted |
| 5 | P2 introduced | G3F admits boundary cases because it uses rounded values | Accepted; use unrounded values in the new gate |
| 6 | P2 introduced | Staircase assessment drops caller thresholds; A1/A2 can compare different roof models | Accepted |
| 7 | P2 | Consumer ignores unsupported version/rung fields | Accepted (rejecting unknown rungs/versions is cheap and fail-closed) |
| 8 | P2 | C5 marked MET despite 0.0007 m2 drift (building 1076) | Accepted; correct the score text (bar was exact identity) or restate the bar with the owner |
| 9 | P2 | Test strength gaps (default-off test discards the sha, selector tests inject statuses, version assertions on writer only) | Accepted |

Decision: ONE fix round (ACC-3) on the introduced findings, then one targeted verification (budget: 1 comprehensive + 2 verification). Finding 3 recorded for the owner. Owner choice still open: the aggregate triangle cap level, G6 (still parked).

## Fix round ACC-3 and verification round 1 (Codex, 2026-12-11): CHANGES-REQUIRED, two residual items
- P2 finding 6 (part): when the forced staircase refit still returns a different roof model, the producer marks it unusable for shipping but still passes its mesh and error to A1/A2 (lidar_shapes.py ~2017); a fixture fell back to the box solely because of A2, and level 29b shows cross-model A1 refusals for buildings 1339 and 1340. DISPOSITION: deferred with justification (protocol: P2 may be deferred unless it violates acceptance criteria). The failure direction is conservative (a building keeps its box instead of gaining a shell); no wrong geometry can ship; no acceptance bar is violated by it. Recorded as a follow-up; a second repair round on this related area is not run (AGENTS.md: second substantive repair round on related findings means stop and present residuals).
- P3 scoring text: building 1220's staircase refusal was A3 alone; the regularised shell failed A3 and G8. Corrected in research/places/acc3/SCORES.md (erratum).
Verified OK: 47 tests; 8 mutations caught; default-off sha 7196a55b reproduced; PIER-1 and 28b shapes files load 542 shells each under the new version requirement; caps accept equality and drop above; aggregate drops are input-order independent; saved builds byte-identical; C5 original miss and amendment recorded; findings 2, 4, 5, 7, 8, 9 not open.
Review budget used: 1 comprehensive + 1 verification. No P0/P1 open (finding 3 is pre-existing and recorded).
