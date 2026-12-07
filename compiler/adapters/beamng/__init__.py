"""open3dearth -> BeamNG.drive export adapter (TASK DEMO-2). Design: DESIGN.md in this directory.

Import note: `compiler/adapters.py` (the source-adapter module) owns the name `compiler.adapters`, so this directory has
no `compiler/adapters/__init__.py` and this package is imported as top-level `beamng` with `compiler/adapters` on
sys.path (see run.py and compiler/tests/test_demo2.py). The repository root must be on sys.path for `compiler.*`.
"""
