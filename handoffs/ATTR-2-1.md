# ATTR-2 checkpoint 1 (2026-12-09)
Done: compiler/tests/test_attr2.py written first (fail-first on ATTR-1 code: 17 tests, failures=6, errors=35 incl.
subtests: LICENCE_UNKNOWN for CDLA/Apache/CC-BY-SA/DL-DE-ZERO/GEBCO, TERMS_REGISTRY_MISMATCH, missing kwargs/keys).
Implemented in compiler/attribution.py: registry-driven _licences (record name/URL, SPDX fallback, LicenseRef only via
record or rules licence_refs), _Pinned dual-read registry + content-addressed snapshots compiler/terms/snapshots/,
required notices, owner decisions as unresolved, class-A credit to courtesy, adapter material sets (--build-report).
attribution.json: licence_refs (NOAA grid), asset_hosts (ambientCG, Poly Haven). cli.py --build-report.
test_attr1 + test_attr2: 42 OK.
Remaining: run test_rev4/fact1/src1; Fells e2e (read-only) on out/pier1/compile/releases/342b8ba8...; design note
compiler/DESIGN_ATTR2.md; public-text check; final handoff.
