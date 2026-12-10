# GROUND-3-1 (design agent, 2026-12-10)
- Done: research/places/ground3/DESIGN.md written (design only; no code, no build, no CPU job, no test run).
- Pre-registration hash: sha256 of the DESIGN.md text before the line "## 5." (sections 1-4) =
  f778cfda7bb7c1384364b067bfbdc669dc721483058b2ca3afc67f5058469fff
  (command: `awk '/^## 5\./{exit} {print}' research/places/ground3/DESIGN.md | sha256sum`), computed before any measured number
  was added (none was measured; section 7 empty).
- Evidence: code read (kerb_osm.py, scene_osm.py, scene_no.py, terrain.py, DESIGN_KERB1.md, road.py headers), AUDIT, G2R.
- Assumptions: double raise is DEDUCED not measured (M1 tests it); EoP evaluation-only unless owner decides.
- Open: owner decisions listed in DESIGN.md section 8; pad depth values need primary-source verification.
- Remaining: coordinator runs M1-M6 after the PC pause; then implement in the order of section 8.
