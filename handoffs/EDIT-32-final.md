# EDIT-32 final (designer-implementer; nothing committed). Details: research/places/edit32/DESIGN_NOTES.md

Built: Sculpt ground (B) in the editor. Raise / Lower / Flatten / Smooth, ring on the ground, live preview with the compile's integer arithmetic (JS port, parity-tested
node by node), red ring + hatched no-sculpt ground before the press, one stroke = one pending change / chip / undo step, Terrain tab layer "Hand sculpting (n strokes)"
labelled authored, Save -> compile -> "Verified: only ground inside the strokes changed" from the manifest's verification block, refusal cards by code.
Server: REQ_KEYS + sculpt fields (closed-world, sculpt.check_op, region opt-in), GET /api/terrain, job.code + job.verification, compile-region prints a JSON error for a refused layer.

Files: compiler/ops/ui/{server,privacy,compile_job}.py, compiler/cli.py, compiler/ops/ui/static/{index.html,app.css,editor3d.js,core/terrain.js (new),core/ops.js,core/session.js,
core/refusals.js}, compiler/tests/test_edit32.py (new), small harness/list extensions in test_ui_contract, test_editor3d, test_edit9/11/15/19/21/30 (DESIGN_NOTES 9).
Not touched: compiler/verify, compiler/rules, export_package.py, compiler/ops/api.py (no editor-channel change was needed: it never blocked terrain.sculpt), sculpt.py.

Findings: no VERIFY_* code exists (verifier refusal = OPS_TERRAIN_NEIGHBOUR_CHANGED); strokes cannot share a change log with other edits (compile rule) so the editor refuses
to mix; on Fells a stroke across a street is refused by the compile, open ground is accepted (8 of 7724 records changed, verified, 140 s on the shared machine).

Tests after the last edit: 128 + 53 + 99 passed; ops/terrain group 157 passed (before the last CSS-only edit). Fail-first on git archive of HEAD: 11 failed, 4 errors, 1 control passed.
Browser: real Chrome on the real Fells window; shots research/places/edit32/shots/fells_0..6_*.jpg. Toy region: server tests only, not driven in the browser.

Residuals: R1 one log per session vs "strokes alone"; R2 every editor compile rebuilds the verifier baseline (cold time); R3 Fells west/south band hatched because the OSM
acquisition box ends 5.9 m / 0.9 m beyond the window; R4 preview base heights come from the displayed meshes (exact for Raise/Lower, mm-level approximate for Flatten/Smooth),
buildings/trees do not follow in the preview; R5 the pre-flight cannot predict OPS_TERRAIN_NEIGHBOUR_CHANGED; R6 /api/terrain shows the clipped survey box edge near the window;
R7 no ramp gesture, no per-stroke revert of saved strokes, no zones/rules/stack reorder.
Leftovers on disk (mine, outside the repo): open3dearth-data/edit32/ (two region copies, layer files, serve.sh, logs). Servers stopped.

Owner questions (default first): see DESIGN_NOTES 7 (1 mixing strokes with other edits; 2 strength units; 3 falloff look).
