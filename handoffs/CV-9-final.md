# CV-9 final handoff (round 2, after the Codex review)

Done (all LOCAL-MEASURED): the six review fixes plus the surviving mutants; see research/places/cv9/DESIGN.md (round-2 text) and SCORES.md.
- Denylist: exact Fraction disc test, strict parser, sha256 pin on the CLI (`--roof-colour-denylist-sha256`), symlink / empty / inside-repo refused; Fells denylist is a circumscribed 20.05 m buffer in the data root.
- Facts: tools/roof_colour_measure.py measures every eligible released building with no mask; footprint digest per building binds colour to the released footprint; denylist applied only at consumption; no denied count printed; facts file refused inside the repo (test scans the repo).
- Colour rule integer (grid 8, chroma <= 64, luma 40..232), neutral stays neutral, swept; UVs equal flag on vs off.
- 29g rebuilt: 330 buildings tinted, 108 new materials (199 -> 307), triangles unchanged, zip +0.018 %. Identity: flag-off equals 29d, demo35 empty, second build empty; check and zip check pass.
- Tests 54 OK; 92 mutants: 88 detected, 4 equivalent (justified in SCORES.md). Renders (not sent): <data>/out/cv9/render/{before,after}/{oblique_a,oblique_b,street_a,street_b}.png.
- Owner decisions: judge the look; keep or drop; denylist file location and pin; NAIP merge; one targeted re-review.
- Residuals: re-pinned colour edit accepted; facts file holds private-zone numbers (data root only); one-mm footprint change rejects the file; not seen in game. Nothing committed.

Round 3: tool prints no counts, report lost with_colour/materials, fresh no-follow outputs (write_new); 57 tests OK; package byte-identical to previous 29g (only build_report.json differs). See SCORES.md round 3.
