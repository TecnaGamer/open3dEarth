# EDIT-24 checkpoint 1 (UI implementer, nothing committed)

Done: read AGENTS.md, edit22 design/migration/owner answers (item 33b), live editor (static/*), editor suites.
S0 written first: `compiler/tests/test_ui_contract.py`; on the unchanged HEAD 73b2a07 files it gives 13 failed / 5 passed (fail-first record:
the core, session, refusal and shell checks fail; file/route/engine-name scans pass).

Finding (LOCAL-MEASURED, compiler/ops/ui/server.py line 24): static files are served from a fixed table of four names. A new `static/core/*.js`
file cannot reach the browser without a server.py edit, and the brief allows server edits only for auto-compile. Decision: the DOM-free core is
ONE delimited block (`/*O3E-CORE-BEGIN*/ ... /*O3E-CORE-END*/`) at the top of `editor3d.js`, self-contained, exported as `globalThis.O3E_CORE`;
the contract test extracts it and runs it under node with no page objects. Moving it to its own file later = cut, one route line, one script tag.

Assumptions: auto-compile needs no server change (POST /api/compile already checks and refuses a second running job; writes are allowed
while a job runs). No pause switch (owner chose Q2 option 1; MIGRATION lists none as a step).

Remaining: rewrite editor3d.js (core + facade + shell UI), app.js, index.html, app.css; run editor suites; headless driver + shots;
NOTES.md, SCORES.md, EDIT-24-final.md.
Continuation: edit only compiler/ops/ui/static/* and compiler/tests/test_ui_contract.py; docs in research/places/edit24/.
