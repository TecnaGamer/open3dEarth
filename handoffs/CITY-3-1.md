# CITY-3 checkpoint 1 | 2026-12-17 | designer + implementer

LOCAL-MEASURED. Read CITY-2 handoffs, R2 prerequisite and REV-CITY-1, current city,
chunks, diskbudget, manifest, stream, registry, attribution, DATA-2/4 tools and
reader selection. No data-root inspection. Design in CITY-3-design.md. Initial
pytest collection failed on missing coverage import. First 9 new tests passed
in 10.32 s with laspy warnings. Tests pinned nice 19, CPU 15, excluded scratch tmp.

LOCAL-MEASURED. Added compiler/web/city/coverage.py, tools/city_register.py,
compiler/tests/test_city3.py and CLI dispatch in compiler/web/__main__.py.
No protected edits. No change to city/__init__.py or writer (both pinned).
The square receipt is rejected. Gate A writer and CLI integration still to test.
DEDUCED. A run-only registry in committed HEAD is needed because scratch_repo
forbids a terms overlay. The XML and URLs require a real review by the coordinator.
The private view assumes Linux FICLONE, complete DATA-4 catalogue and DATA-2
tile metadata. Actual inputs, memory and mixed voids remain unverified.

DEDUCED next. Exercise tiny synthetic end-to-end inspection/registration, interruption,
sidecar attribution, CLI active rows, stale build/stitch and negative fixtures. Check
the manifest link and public text. Run serial focused suites, document CLI steps,
remaining limits and measurements. Continue from the new test file and design.
