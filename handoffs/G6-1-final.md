# G6-1 final (designer, Claude Opus, 2026-12-10)

Deliverable: `compiler/adapters/beamng/DESIGN_G6_REGEN.md` (design only; nothing committed; no tracked file changed).
The assigned path `DESIGN_G6.md` already holds the reviewed G6-DESIGN note (rounds 1-4), so it was not overwritten.
The new note is a round-5 addendum. The coordinator may add a pointer to it from DESIGN_G6.md.

What G6 is (LOCAL-MEASURED, from the code):
- Where: `lidar_shapes.py:1574-1579`, with `P["G6_max_m2"] = 0.05` at `:70`.
- Rule: the plan of the shell's up-facing triangles, symmetric-differenced with the released footprint, must have
  an area below 0.05 m2.
- It is a footprint-identity gate. It is not a gate on size, package, triangle, collision or obstruction budgets.
- The Pendry (0043) is refused by 0.1127 m2 of outline noise along its 549 m outline, not for being larger.
- G6 changes height and roof form only. Front width (44.9 m) comes from the footprint and does not change.

Recommendation:
- Design A: the loader regenerates every v3 shell with `shell_from_facts`, from integer level polygons plus planes.
  The producer gates and writes the same function's output.
- This closes the round-4 P1 (coincident-edge base borrowing) by construction, and its root cause (verifying meshes
  that no trusted code produced).
- B (the reviewer's one-check fix) is folded in as an assertion. C (raise the limit, budgets, overrides) is rejected.

Measured scope (Fells, PIER-1 shapes file):
- 7 buildings fail only G6. 6 are admitted under S1, subject to G7 and a refit on the PIER-1 release:
  17,954 m2 of footprint, 0.5 % of buildings.
- Pendry head front: about 20.6 m against 13.34 m today (DEDUCED from the PLACE-3 refit).
- Facts are about 1.9 MB against 3.4 MB of meshes (ESTIMATE).
- Not in scope: 115 kept buildings whose lidar top is more than 2 m above the released top. Other gates hold them
  back, not G6.

Pre-registered bars:
- AC-R1 to AC-R14, SHA-256 `5bf41f7f...7868`, recorded in the note.
- Key bars: bit-exact regeneration; Pendry head median wall top within 1.0 m of 20.2 m; exactly the S1 status
  changes; package and triangle growth of 1 % or less; other layouts byte-equal beyond 25 m; check --obstruction,
  --zip and level_identity pass; determinism; byte identity without a v3 file.
- Drop rules: D1-D5.

Open owner questions: see note section 8. The first is approval of a fifth review round before any code.
Scripts and outputs: `<scratch>/g6scope.py`, `summ.py`, `front.py`, `pier1_scope.json`, `refused_scope.json`.
