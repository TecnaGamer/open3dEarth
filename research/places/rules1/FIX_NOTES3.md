# RULES-7 fix notes (scope narrowing after RULES-6-REVIEW, HEAD e531c59; NOTHING COMMITTED)
Basis: coordinator disposition at the end of REVIEW3.md (AGENTS: a third repair round on the same defect class means stop patching, narrow the scope). No new mechanism for the comparison itself: the general verifier is VERIFY-1. Docs: DESIGN.md section 12.

| REVIEW3 finding | RULES-7 change | fail-first on a git archive of HEAD (test_rules7.py copied into the archive) |
|---|---|---|
| HIGH 1 explicit target bypasses the rule comparison | rule layers may hold only zone.set, rule.set, note, review-mark: `schema.experimental_exclusive` (ONE helper and table for terrain.sculpt and zone/rule; code OPS_RULES_REFUSED, terrain keeps OPS_TERRAIN_REFUSED), called by `_check_rules` (static: every writer/reader), `Ctx.apply_rules`, `Ctx.apply_terrain`. `collect` no longer skips a targeted key when rules are installed. | fails (14 of 16 tests of the file fail on the archive; the 2 that pass: notes/review marks allowed, eager `pinned()` unchanged) |
| HIGH 2 own_change_only (50 m sideways upper vertex, prefix fields) | `DECLARED_FIELDS` exact names, no prefixes; geometry: equal vertex/triangle counts, triangles bit-identical, XY of every vertex bit-identical, base-level vertices bit-identical, +0.0 != -0.0. Choice: the simplest sound option (topology never judged; a change needing another roof topology is REFUSED, documented over-refusal) | fails (API absence for DECLARED_FIELDS is part of the failure of 2 tests; the sideways, connectivity, -0.0 and base-height tests are behavioural: the old function accepted them) |
| HIGH 3 scene key omits rules/isolation.py | `merge.ADMISSION_MODULES = ("isolation.py",)`, hashed in `code_digest()` | fails (isolation-only edit leaves the key unchanged) |
| MED flags-off: decorator opens four rule files | `registry.pinned(lazy=True)` via `pinned_call`: the Snapshot is read on the first `snapshot()` call; a layer-free compile makes none | fails (1 snapshot created on the archive) |
| MED wording / advisory | DESIGN.md section 12: refusal is at compile, warn_skip drops the rule (no refusal), advisory `rules.blocked_in_zones` is in the CLI/check result only; the browser check response is not changed (ops/ui/* out of scope) | n/a |
| MED fail-first attribution | FIX_NOTES2.md corrected: TestSnapshot cannot run on the archive (API absence), it is not behavioural evidence | n/a |

Tests changed because they encoded the removed behaviour (stated, not weakened): test_rules1 `test_sculpt_layers_cannot_mix_with_zones` now uses the helper; test_rules3 `test_height_edit_wins_over_a_rule...` (explicit edit beside a rule) replaced by a rule-only allowance test; test_rules5 `test_the_9m_to_12m...` uses the rule alone (the explicit neighbour edit is now refused at the writer, test_rules7).

Residuals (stated, not fixed; VERIFY-1 scope, see DESIGN.md section 12)
1. Rules and explicit edits can no longer be combined in one layer (the user must split layers; the release check of each layer holds the other's edits fixed only by that split). The report path that resolved a rule-allowance height for an explicit levels op is no longer exercised by a test.
2. Isolation graph remains a conservative approximation; guard still compares in-memory features, not released products; no rule-specific baseline on released products; late, expensive refusal; `_KNOBS` cache and resolve.py/ratchet.json read-consistency items of REVIEW3 MEDIUM are not touched.
3. `own_change_only` over-refuses a legitimate rule change that alters roof topology or XY of roof vertices (e.g. a pitched roof whose ridge scales); LOCAL-MEASURED accepted on the real Fells hit (flat roof).
4. Browser check response still lacks `rules.blocked_in_zones` (ops/ui/* out of scope).
