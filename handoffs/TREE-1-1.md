# TREE-1 checkpoint 1 (2026-12-10)

Role: implementer, CPU only. Model: Claude Opus. Nothing committed.

## Done
- Audit of tree production, drop path and the old credibility numbers: compiler/adapters/beamng/DESIGN_TREE1.md 1.
- Pre-registration written (sections 1-4). sha256 of the file text before the line "## 5. Results":
  `054b3802910273af991eff35e55f6e6a1bdabf8c40cf5bd03f7a6ed64421e245`
  (command: `awk '/^## 5. Results/{exit} {print}' compiler/adapters/beamng/DESIGN_TREE1.md | sha256sum`).
  Hashed BEFORE any per-attribute credibility number, build or render.

## Evidence (LOCAL-MEASURED)
- Release 342b8ba8... (GEN-4 build input): 787 tree features, frame sha256:35a8f2ce...; vegetation.json 3,214
  candidates, fields height/crown/rough/centroid, no confidence field.
- City layer (owner-only terms, evaluation only): 551 records, 115 "Potential Well/Pit", 166 TREE_HT 0; all
  LOC_TYPE Street. Old FELLS truth included empty pits (DESIGN_TREE1 1.2).
- Existing OSM evidence <data>/derived/fells6_2026-12-09/trees/tree_evidence_3.0.json: 26 confirmed, same frame.

## Assumptions / open questions
- Street-only truth: yard trees cannot be scored; they are not admissible (R0).

## Remaining steps
measure dev half -> freeze rule file (hash in TREE-1-2) -> held-out -> tree_policy.py + hooks + tests -> snapshot
builds (HEAD+TREE-1 only) -> renders -> one fix round -> TREE-1-final.

## Continuation
Data root /home/tecnagamer/open3dearth-data; scratch <data>/build/tmp/tree1/.
