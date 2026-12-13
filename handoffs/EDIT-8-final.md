# EDIT-8 final (M0/M1 partial)
Done: editor3d.js + app.js hooks + /api/batch + /api/materials + api.append_ops; 9 new tests; stale footprint messages fixed. Nothing committed.
Files: compiler/ops/ui/{server.py,static/{editor3d.js,app.js,app.css,index.html}}, compiler/ops/api.py (append_ops), compiler/tests/test_editor3d.py, research/places/edit8/*.
Not done: TransformControls/BVH (not in cache, no downloads: own handle), vertex drag (footprint ops refused), measurements, touched-area compile, drag in real browser.
Open: 2 test_ui1 failures come from the other agent's merge.py (_Stub.inputs) - re-run when it settles. test_ui1 asserts the word "deferred"; kept.
Continue: interactive drag test when Chrome extension connects; M2 materials palette from /api/materials.
