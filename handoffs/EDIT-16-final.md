# EDIT-16 final (designer; design only, nothing committed, no compiler files touched)
Deliverable: research/places/edit16/DESIGN.md (8 sections: inventory, rule-layer architecture, region-scale terrain, UX, failure cases, acceptance, milestones, 5 owner questions).
Evidence: 43 region files, 88 param keys; regex scan 138 keys read in code, 66 named in no region file; 295 (core) + 478 (BeamNG adapter) module constants as an upper bound of code-only tuning values; numpy cost table for 1e5/1e6/6e6 nodes (float64, indicative).
Key decisions: rules are ops (o3e.ops/3: zone.set, rule.set, extended terrain.sculpt); one precedence rule; registry + coverage test with ratchet; stack not graph; no scripting; EDIT-14 gate kept, plus z-only over S and a tile fast path for >1 km2.
Open: owner Q1-Q5 (section 8). Not measured: a real compile beyond the Fells window; JS evaluator speed; regex scan is crude (misses 15 keys, an AST scan is part of R0).
Failed attempts: shapely absent in system python (used numpy only); a stray inspect.py in the scratchpad shadows the stdlib module (use python -I from another cwd).
Continuation: owner answers Q1-Q5, then coordinator dispatches R0 (registry harvest + coverage test) first; EDIT-14 implementation is a prerequisite for R2/R3.
