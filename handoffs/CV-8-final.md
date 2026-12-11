# CV-8 final (2026-12-11): pinned roof / road colour facts from clean aerial pixels
Report: research/places/cv8/REPORT.md. Prereg PREREG.md sha 7ebfbf4a962dbc210db40246cb3bda9ad0583c594da6c77901725517c1453732; PREREG_AMEND1.md (two code defects, no bar changed).
Tool: tools/colour_facts.py (deterministic, sha256-pinned canonical JSON, run2 == run3 byte-identical for Fells MD, Fells NAIP, Rotterdam PDOK). Scoring: research/places/cv8/{score,fixtures}.py. Outputs: <data>/out/cv8/.
Verdict: ROOF facts FAIL (only RX cross-sensor fails: dE median 16.5, Spearman 0.2; stability, shift, identification, coverage pass in Fells and Rotterdam). ROAD facts FAIL on Fells (PK, PX, PO); Rotterdam passes all tested bars.
Not wired: rule (no type passed) and the flag needs compiler/adapters/beamng/build.py (forbidden). No render. Spec in REPORT.md. No git commit.
Owner decisions: options A-D in REPORT.md (override RX for roofs and wire after GROUND-11; re-register with NAIP shift estimate / wall-aware height test / clip-to-image; Rotterdam-type sources only; drop leaf-off road facts).
Residuals: no colour ground truth; MD road n=20; OSM geometry not compiled geometry; NAIP misregistration is a hypothesis, not tested.
