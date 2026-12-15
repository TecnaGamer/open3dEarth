# COLL-1 final handoff (2026-12-15, claude-fable-5-2, researcher/architect, read-only)

Report: research/places/coll1/REPORT.txt (11 template sections; covers the 7 deliverables).

## Done
- Read AGENTS.md, READER-2 REVIEW (4.2, 8.3), READER-1 notes (BeamNG parts), the 2026-12-15 directive sections,
  BeamNG.Earth docs (ARCHITECTURE.md engine facts and patch section, tools/gcpatch/README.md head, SECURITY.md) and the
  installed game's Lua (file names listed first; call sites grepped; a few short ranges read).
- Wrote the report. Nothing built, benchmarked, launched, downloaded, committed. No web access. No credentials read.
  Nothing edited outside research/places/coll1/ and this file.

## Evidence (all local files; see report section 11 for lines)
- Contact model is native: per-node friction parameters go to the core via `obj:setNode(...)`; wheels read results
  via `getSlipVelEnergyDownPeakForceDepthMats()`; ground models are native tables set by `be:setGroundModel`.
- Lua can add forces per node at step rate (`onPhysicsStep` extension hook, `obj:applyForceVector`); stock precedent:
  playerController.lua.
- No custom primitive, no query callback, no batch node API found.
- BNE already ships optional native in-memory engine patches (gcpatch), from outside the mod.

## Assumptions / estimates (none measured)
- 2000 Hz step; about 150 wheel nodes and 600 nodes per car; 0.1 to 0.3 us per Lua-to-engine call; 250,000 city
  buildings, 24 triangles each; city land about 240 km2. All per-step costs in the report are ESTIMATES.

## Open questions
- Terrain collision range (+-512 m: block size or engine limit?). Same-step or next-step force application.
- RAM of about 6 M static collision triangles. Behaviour of buildings stamped into the heightfield.
- EULA position on native patching (EULA.pdf not read). Owner questions Q1..Q3 in report section 10.

## Failed attempts
- None. (A LuaJIT micro-benchmark was deliberately not run: HOLD.)

## Remaining steps / exact continuation
1. Owner answers Q1..Q3.
2. BNE session, when free: B-1, B-4x, B-7, B-8, then C-1 (specs in report section 8).
3. After results: COLL design note (invariants I-C1..I-C5, one owner per surface), then the COLL chunk in the
   instruction container (sketch in report 4.5), then the materialiser.
