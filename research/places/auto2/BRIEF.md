# AUTO-2 BRIEF: which models and methods can turn open data into accurate building and street detail for any place on Earth

## Requirement (project owner's words, abridged)
Build a photorealistic, geographically accurate Earth from legally usable data with an offline compiler, usable in games.
It must work for every place, not only ones tuned by hand. Building facades are real 3D geometry (windows, balconies,
doors, shopfronts). Models must be local or custom-made for this project, not a company's hosted LLM. Do not look only at
LLMs: look at any model family that fits this system, and at how to make a custom model from scratch if nothing fits.

## Current state (repo: compiler/adapters/beamng/DESIGN.md section 15; research/places/SCALING.md if present)
A rule-based generator draws facades from per-building "observation facts" (floors, wall material and colour, window
grid, shopfront, cornice, stoop...). Facts today come from OSM tags, assessor records, lidar roof shapes and, for one test
area, street photos read by eye. Hand-reading does not scale.

## Questions
1. Which model families could extract those facts, or whole facade structure, from street photos, aerial imagery and
   point clouds (segmentation, detection, depth/normal, single-view reconstruction, inverse procedural modelling,
   learned grammars, point-cloud networks, generative layout models, texture synthesis, classical CV)?
2. For each: licence of code and weights (quote it), size, speed on a shared PC (CPU, maybe one consumer GPU), input
   needed, what it adds, maturity, evidence.
3. If nothing fits: how to train a custom model from scratch. Training data we can legally make (our own compiled worlds
   with known ground truth, randomised procedural facades rendered with free labels, open datasets with licences), model
   size, training cost, validation, staged plan.
4. Which pieces should stay rule-based, and where do learned models give the largest accuracy gain per effort?
5. Risks (licence, bias toward one region, hallucinated detail, determinism) and what would falsify each recommendation.

## Rules
Label every claim PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION with a URL or file:line.
Never invent citations or benchmark numbers; "insufficient evidence" is valid. Only models whose outputs may be used for
any purpose (Apache-2.0, MIT, BSD, CC0 or equivalent) count as usable; list non-commercial or restricted ones separately.
No private data, addresses or personal details in anything you write or search. Read-only: do not edit repository files.
