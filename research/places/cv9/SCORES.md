# CV-9 scores: opt-in roof colour facts, level 29g (out/cv9, o3e_fellspoint_29g), round 2

All numbers LOCAL-MEASURED unless marked. Design: research/places/cv9/DESIGN.md. Region: compiler/real/regions/fellspoint_place3_cv9r.json (byte copy of fellspoint_place3_acc8r.json, corners off; the flag is a BUILD flag, not a region key). Data: <data>/out/cv9 (compile, build, det, off, render), <data>/out/cv9_ident, <data>/derived/cv9_2026-12-12, <data>/build/tmp/cv9 (scripts run9.sh / chain9*.sh, mut.py, render9.py, logs). Everything ran from a clean `git archive HEAD` copy plus only my files (<data>/build/tmp/cv9/cleanrepo): the working tree holds uncommitted EDIT-3 changes that were not used.

## Status in one paragraph (owner override, stated plainly)
The CV-8 roof facts FAILED their pre-registered rule on one bar, RX (cross-sensor agreement: dE median 16.5 vs bar 8, p90 48.9 vs 18, Spearman 0.205 vs 0.6); every within-image bar passed. The owner decided (requirements item 25b, option A) to accept them behind an opt-in flag judged by a before/after render. That is an OWNER OVERRIDE of a pre-registered bar, recorded as such in the facts file, build report and package README. Nothing here repairs or re-scores RX. Roads stay unproven and are not wired. The facts mean "what the 2025 Maryland iMAP image shows for this footprint"; with a second sensor the tone ordering of roofs would differ (CV-8: Spearman 0.2).

## What was built (round 2, after the Codex review)
- compiler/adapters/beamng/roof_colour.py: `load` (the one reader) and the integer colour rule. tools/roof_colour_measure.py (the one producer; replaces round 1's `bind` of the CV-8 file; no mask or denylist input). Flags `--roof-colour-facts F --roof-colour-facts-sha256 S --roof-colour-denylist D --roof-colour-denylist-sha256 S2` (build.py, run.py); needs `--facades`; the four flags are a set.
- Rule (all integer; ESTIMATE constants): dequantise (51q+5)//10, snap each channel to the grid of 8 (half up, max 248), chroma max-min <= 64 (scale about the middle), luma 54R+183G+19B in 40..232 (uniform shift by a multiple of 8). Flat material `o3e_v_rc_<RRGGBB>`, no texture set, roughness 0.9, baseColorFactor (c/255)^2.2. UVs are those of the original material.
- Facts: measured by tools/roof_colour_measure.py (method = tools/colour_facts.py sample(), method hash recorded) on the RELEASED footprints of the 29d release (88c56ad7..., unchanged), MD iMAP 2025 8 cm image, sha256 700ecac2bc415b38f22d6f7041a07c7e8eb729a7977fcab3318e0891c64c2097, file `<data>/derived/cv9_2026-12-12/roof_colour_facts.json` (data root only: it holds colour numbers for the private zone and must never be committed or shared). All 1,179 released buildings are listed with keys, observations and a footprint digest; every building that is >= 25 m2 and wholly inside the image and has >= 6 m2 of clean cells gets a measured colour (the count is kept out of the repo on purpose: with the applied count it would give the number of denied buildings). NAIP was not mixed in (one source per file).
- Consumption: the data-root denylist (pinned, circumscribed 20.05 m buffer of the private mask, exteriors only, sha256 pinned on the CLI) is applied only here; denied buildings keep the default roof. The build report states only the applied counts.
- Round-1 numbers (337 coloured, 119 new materials, material count 318) are superseded: they came from the old CV-8 file measured with the mask on OSM-way footprints.

## Fix-round results (REVIEW.md findings)
| finding | result |
|---|---|
| P2-1 inscribed denylist disc, self-intersecting polygon accepted | exact Fraction disc test (closed, millimetres); bowtie, unclosed, holey, multi, wrong-typed polygons rejected; test: 0.99999 m between the vertices of 16, 64 and 256-gons is excluded, 1.00001 m is not |
| P2-2 old colour on a changed footprint | footprint digest per building (integer-mm up-facing triangles of the release), compared at load; a 10 mm and a 25 mm move of a coloured and of an uncoloured building each reject the whole file |
| P2-3 mask decides which rows lack colour | tool has no mask input; eligibility reconstruction equals the coloured set; denylist only at consumption; no denied count anywhere in report/README (test) |
| P3 neutral [18,18,18] -> [96,96,88]; envelope exceeded | integer rule; every neutral stays neutral; sweep of all 51^3 facts plus an 8-bit lattice (step 5 and extremes) stays on the grid, luma 40..232, chroma <= 64; idempotent |
| P3 flat-roof UV repeat | UVs from the original material's repeat (and paving_uv given the original info); positions and UV bytes equal flag on vs off (flat path, with and without a road look); steep UV rows equal |
| denylist unpinned, symlink, empty | pin required and exact; symlink refused; empty refused; inside-repo refused |
| 3 surviving mutants | extra source keys, duplicate denylist keys, fractional CRS code: each now has a test and is detected |
| re-pinned structurally valid colour edit | NOT fixable: the consumer reads no imagery and cannot re-measure; the pin verifies bytes (residual) |

## Acceptance
| id | result |
|---|---|
| A1 default identity | MET (re-run on the round-2 code). `diff -rq out/acc8/build out/cv9/off` EMPTY (flag-off 29d, zip included). demo35 Rotterdam `diff -rq` vs out/gen4_ident/rot_base EMPTY (<data>/build/tmp/cv9/ident_rot.txt, 0 bytes). Release digest unchanged (88c56ad7...) |
| A2 only roof materials change | MET. Triangle counts identical to 29d (visual 2,212,615, collision 467,093); largest .dae identical; positions and UVs equal with the flag on (test); collision payloads not touched |
| A3 fail-first tests and mutations | MET. compiler/tests/test_cv9.py 54 tests OK. 92 mutants (<data>/build/tmp/cv9/mut.py): 88 detected, 4 equivalent, 0 other survivors. Equivalent: `sha_optional` (a missing pin cannot equal the digest, so the compare rejects anyway), `denylist_pin_optional` (same), `footprint_hex_unchecked` (a non-hex value cannot equal the digest), `denylist_empty_ok` (an empty file is rejected by the JSON parse; only the message differs). Run in three passes: 84 detected, 6 survived and 2 pattern errors in pass 1; the 2 patterns were fixed and re-run, 2 survivors got a test (partly covered building; uncoloured buildings stay listed); pass 2 detected all four re-run mutants |
| A4 determinism | MET. second build `diff -rq out/cv9/det out/cv9/build` empty |
| A5 checks | MET. compile exit 0 (ownership gate executed, release unchanged), check --obstruction: errors [], references ok, route pass; check --zip: level_identity_ok true, problems [] |
| A6 budgets | below |
| A7 public text | MET (tools/check_public_text.py clean on every new repo file) |
Other suites re-run on the edited build.py: test_tex1 12, test_color2 10, test_gen1 14, test_demo22 10, test_hgt1 28 OK, test_fells8 OK (clean copy).

## Budgets (29d -> 29g, round 2)
| item | 29d | 29g | change |
|---|---|---|---|
| materials | 199 | 307 | +108 flat-colour roof materials (distinct grid colours) |
| visual / collision triangles | 2,212,615 / 467,093 | same | 0 |
| tile .dae bytes | 184,333,535 | 184,574,441 | +0.131 % |
| package bytes | 328,965,486 | 329,260,250 | +0.090 % |
| zip bytes | 190,670,061 | 190,704,937 | +0.018 % |
| largest .dae | 11,179,290 | 11,179,290 | 0 |
Painted: 330 buildings (of 1,179 = 28.0 %), 16,708 flat-roof and 118 steep-roof triangles; 0 changed by the envelope (every measured colour of the file is inside it; the clamp is covered by unit tests); 0 pavilion-owned. In game 108 extra materials add draw-call splits per tile (not measured, not seen in game).

## Score against CV-8
- Within-image (PASSED in CV-8, unchanged here): coverage 0.989, split-half dE median 0.85 / p90 3.84, identification AUC 0.976, 1 m shift median 0.97 / p90 6.04. These bound the noise of the number, not its truth.
- Cross-sensor RX FAILED and stays failed. Not re-scored; no new bar invented.
- New here (not CV-8): the grid of 8 adds up to 4/255 per channel of rounding (dE about 2-3, comparable to the p90 split-half noise); the chroma and luma clamp acted on none of this file's colours.
- No colour ground truth exists for these roofs; the facts are not checked against any independent roof observation.

## What the render shows (software point-splat, NOT the game's renderer; textured materials are drawn by their mean colour; owner must judge)
Images (not sent): <data>/out/cv9/render/{before,after}/{oblique_a,oblique_b,street_a,street_b}.png (same poses, before = flag-off 29d build, after = 29g). Poses are about 250 m or more from the private zone (distance test only) with a 150 m far clip; chosen in round 1 on the densest cluster of tinted non-private buildings, reused unchanged in round 2 (renders regenerated from the round-2 builds).
- Oblique: before, nearly every roof is one dark charcoal (the roof_flat texture mean). After, roofs differ per building: large flat tops of the industrial-style blocks read pale grey-white, row-house roofs mid grey with a violet or blue cast, several flat roofs dark navy, some warm grey. The row-house strips read as separate properties, which they did not before. Wall colours, windows, geometry are identical.
- Some roofs read bluish or violet and a few almost navy; I cannot tell from the image whether that is the real tar / membrane colour, a leaf-off or shadow effect of the source image, or the grid quantisation. A patchwork edge exists: only 28.0 % of buildings are tinted (the Maryland mosaic covers part of the region; denied buildings keep the default), so tinted and default roofs sit side by side.
- Street level: the street poses look at walls from an alley; roofs are barely visible, so the street views show almost no difference. The change is an overview/air effect, not a street-level one.
- Not judged: whether it looks right in BeamNG (lighting, normal/roughness loss on tinted roofs).

## Residuals
- Owner judgement of the look; RX remains a pre-registered failure that this override does not fix.
- Coverage 28.0 % tinted (the image mosaic covers part of the region, and denied buildings keep the default); NAIP (different sensor, Spearman 0.2 in CV-8) was not mixed in.
- A re-pinned, structurally valid edit of a colour number is accepted (the consumer reads no imagery and cannot re-measure; the owner pins what the tool printed).
- The facts file holds colour numbers for the private zone: data root only, refused inside the repo, never share it. The package shows default roofs on denied buildings; someone rebuilding eligibility from the same public image could still see those untinted (DESIGN section 7).
- The footprint digest rejects the whole file on any one-millimetre change of any footprint vertex (fail closed; re-measure takes about a minute). A recompile with sub-millimetre noise near a rounding boundary also rejects.
- Envelope (luma 40..232, chroma <= 64) and grid (8) are ESTIMATES.
- Denylist: the data-root file used here (`<data>/build/tmp/cv9/denylist2.json`) was generated from the existing private mask with a circumscribed 20.05 m buffer, not hand-maintained by the owner; EDIT-4's `<data>/private/denylist.json` does not exist yet.
- Not covered: pavilion-owned buildings and roof elements (chimneys, parapets) keep default materials; not seen in game; one targeted re-review of this round is still to do.
- Superseded round-1 outputs are kept in `<data>/out/cv9_r1` and `<data>/derived/cv9_2026-12-12/roof_colour_facts.r1.json`.
- Handoffs: handoffs/CV-9-1.md, handoffs/CV-9-2.md (checkpoints), handoffs/CV-9-final.md.

## Round 3 (second review: two P2 in tools/roof_colour_measure.py)
- Differencing: the tool no longer prints counts; the report lost `with_colour` and `materials`. The build was re-run: package, zip and tiles are byte-identical to the previous 29g (`diff -rq` of package and zip empty); only build_report.json differs (two fields removed). Second-build diff empty; flag-off still equals 29d.
- Fresh outputs: `write_new` (DESIGN section 8). Tests now 57 OK. Mutants for the changed code: 10, 6 detected, 4 equivalent defence-in-depth redundancies (early output guard in main re-checked by write_new; parent check re-checked by the path check; the explicit exists check re-checked by os.link; link-vs-replace differs only in a race). Cumulative: 102 mutants, 94 detected, 8 equivalent (the 4 of round 2 plus these 4).
