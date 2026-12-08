# DEMO-REV: Codex read-only review of compiler/ changes 2e9a171..bf2676b (2026-12-08)
Reviewer family: Codex (OpenAI); implementers: Claude. Static review only; no builds or tests run.
VERDICT: CHANGES-REQUIRED

1. HIGH lidar_shapes.py:1170 (collision offset :1214): negative face indices pass closure and render from own mesh, but collision adds the vertex offset and uses another mesh's vertices (invisible collision).
2. HIGH lidar_shapes.py:1170, build.py:437, run.py:71: a shapes-only build can exit 0 with a shell across the lane; loader checks no footprint/lane clearance; obstruction check not enabled by shapes; exit code uses references_ok only.
3. MEDIUM facade.py:1489, check.py:196: observed awning ground probes up to 1 m apart can miss a narrow raised strip; sidewalk clearance below 2.5 m goes unnoticed.
4. MEDIUM lidar_shapes.py:1154/866, facade.py:206/1144: NaN accepted (shape vertex; observation bay_m aborts the build); files read with no size limit.
5. MEDIUM facade.py:220-229, build.py:440: open-only copies the whole `sources` object, including PRIVATE source records, into build_report.json.
6. MEDIUM routes/rotterdam_demo2.json:5: default route spec changed (DEMO-21), so flag-free output differs.
7. LOW test_demo20.py:332: palette assertion compares a value with itself.

Coordinator disposition: 1-5 and 7 to be fixed (DEMO-23-FIX). 6 is not a defect: DEMO-21 deliberately changed the route data file; the byte-identity rule is about code paths when a flag is absent.
