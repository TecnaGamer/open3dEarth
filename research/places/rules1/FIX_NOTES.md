# RULES-3 fix notes (first fix round on RULES-2-REVIEW, ec0f755; NOTHING COMMITTED)
Design addendum: DESIGN.md section 10. Tests: compiler/tests/test_rules3.py (new, 23), test_rules1.py (2 tests rewritten: the old precedence test enshrined the false-hit behaviour).

| # | finding | reproduced on HEAD archive? | ONE mechanism now |
|---|---|---|---|
| 1 HIGH | denylist bypassed by warm scene cache | YES (warm compile with a later NEAR denylist succeeded) | `merge.zone_private_refusal`; called by `Ctx.apply_rules` and by `pipeline_real._zone_private_gate` on every compile from `ops_full["zone_ops"]` |
| 2 HIGH | false / overridden hit, exemption, shared walls | YES: shed rule + house gave a hit (z_rule `+zone_rule`, status APPLIED); overridden rules counted. Shared-wall pair compiled (both exempt). | `RuleSet.item`/`value`: hit = winning rule of the SELECTED entry with a value that differs; `rule_item` accessor; `silent()` shadow plan; `_shared_wall_problems` refuses two exempt buildings sharing a lattice vertex |
| 2b | height_mm vs levels edit consistency | NOT reproduced (passes on HEAD): explicit height_mm never reads the knob; levels reads the scoped allowance, report resolves identically. Kept as a regression test. | unchanged |
| 3 MED | second raw reader invisible | YES statically (same-file raw read passes registry.check) | scan keeps raw vs scoped per file; `resolve.Trap`/`trap_params`/`base_value`: runtime-enforced, 8 mutants (direct, get, getattr, copy, dict, splat, alias, items) must raise `RawKnobRead` |
| 4 MED | scene key / registry pin | YES (digest unchanged by resolve/registry edits; tampered registry accepted) | `merge.code_digest` covers resolve.py + registry.json + registry.pin; `schema.zone_knobs` stat-keyed reload + pin verify, fail closed |
| 5 MED | ring simplicity after projection | YES (collapsing projection accepted) | `bind.to_region_mm` runs `resolve.ring_problem` on the projected mm ring |
| 6 MED | mixed layers / editor allowlist | YES (static writers accepted zone + sculpt; gated writer accepted zone.set) | `schema._check_rules` -> OPS_TERRAIN_REFUSED; `api._editor_channel` -> OPS_NOT_EDITABLE for a write carrying the window gate |
| minor | scalar `index: null` | YES | `knob_value_problem(has_index)` |
| minor | orphaned rules after zone removal | NOT a defect on HEAD: `remove_op` of a zone alone already refuses OPS_ORPHAN (test added); removal together with its rules works |

Fail-first (HEAD archive, test_rules3.py run there): 20 failed, 3 passed (the 3 are the two non-reproduced items and the one-sided shared-wall check). Honest limit: 6 of the 20 HEAD failures are API-absence failures (`item`, `silent`, `trap_params`) rather than behaviour mismatches; the behaviour reproductions are the end-to-end ones listed above.

Deviations and residuals
- A used rule whose value equals the plain value is NOT a hit (NO_EFFECT, no AUTHORED token): otherwise the token would make the feature differ from the baseline without being exempt. Stated in DESIGN 10.
- Shared-wall pairs are refused, not compared against a same-rule-set baseline (R2). A legitimate zone covering a terrace of touching houses is therefore refused until the zone is narrowed.
- The editor allowlist `REQ_KEYS` in ops/ui/server.py still lacks order/knob/index/scope/value (not editable here); the writer-side refusal makes the editor channel consistently refuse adding zone/rule ops. A later UI task must extend REQ_KEYS and lift `_editor_channel` together.
- Runtime enforcement covers the code paths a toy compile executes (generic profile, default-height and levels rungs); a raw reader on a path the toy never runs is caught only by the static scan (constant keys).
- `ops_full["zone_ops"]` (zone rings, region mm) is written to the ops_reports side output next to the release, like sculpt_ops.
