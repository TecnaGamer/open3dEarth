# ACC-1b pre-registration (written before any scored result of this task)

Task ACC-1 (generator accuracy survey, 2026-12-11). Build under test: level 28b = out/ground16 (release 88c56ad7...,
building shapes file sha256 450c3567...). All thresholds below are fixed now; none is changed after looking.
Labels per AGENTS.md. Evidence from one lidar epoch (2024-12-23, leaf-off) is not independent of the build's own shells.

## Scope and privacy
- The owner's private zone (80 m radius, level frame) is excluded from every raster, list and image. The zone file
  lives in the data root, not in the repository. No address or house number is written to the repository.
- Aerial and photo pixels are measurement only; nothing here becomes a build input.

## A. Buildings (lidar 3DEP, same flight as the shells: held-out half used wherever a shell is scored)
Unit: released building (1 m cells inside the footprint, lidar cell = >= 2 building-rule points, as the scorecard).
- A1 height error: per-building median (generated - lidar), MAE, and the area (m2) where |error| > 2.0 m.
- A2 visible deviation (a building is "off") when area with |error| > 2.0 m is >= 30 m2 AND >= 15 % of its lidar cells.
- A3 level count: cell heights sorted; a new LEVEL starts at a gap >= 1.5 m between consecutive heights; a level counts
  when it has >= 12 cells and one 4-connected cluster >= 12 cells. Same rule on the generated top surface.
- A4 head/wing candidate: lidar levels >= 2, the two largest levels each >= 15 m2 and >= 10 % of cells, their median
  heights differ >= 2.0 m, generated levels == 1, and the building is "off" (A2). A stepped-but-drawn-as-steps building
  (generated levels >= lidar levels) is not a candidate.
- A5 roof form: pitched = > 30 % of interior 1 m cells slope > 15 deg (scorecard rule), both sides. Report the 2 x 2 table
  by shell / box and the number of box buildings with lidar pitched (a form the box cannot show).
- A6 completeness: lidar structure cells (>= 3 m above ground, >= 2 non-multi-return points) with no released footprint
  within 1 m, as connected clusters >= 25 m2 (missing buildings); released footprints whose lidar support < 20 % (phantoms).
- Acceptance reading: the generator is "good" on massing when < 5 % of buildings are "off" and the head/wing list is empty.
  These are reading thresholds, not gates.

## B. Trees
- B1 canopy truth surrogates (two independent sources): (i) NAIP 2023-05-25 leaf-on, 0.3 m, NDVI >= 0.25 AND lidar height
  above ground >= 2.5 m and not a building cell -> "leaf-on canopy mask"; (ii) lidar leaf-off peaks (multi-return and
  isolated cells >= 3 m, local maxima, min spacing 3 m).
- B2 coverage: share of canopy-mask area under a generated tree crown (crown disc, radius = crown diameter / 2 from the
  feature attributes) vs under the 786 released candidates. Reported by street zone (<= 15 m from a road centreline) and
  elsewhere.
- B3 per generated tree: nearest lidar peak distance and height difference; peaks with no generated tree within 3 m
  (missed); generated trees with no canopy-mask support within its crown (phantom). The city register is NOT used here.
- Acceptance reading: a visually adequate street scene needs the street-zone canopy coverage >= 50 %; below 20 % is a
  large deficit.

## C. Markings (OSM tags + MUTCD rule table vs the generated records vs the 3-inch aerial windows A, B, C)
- C1 counts by type: expected (OSM nodes/ways that the rule table says carry paint) vs generated records, with the reason
  tally of the ones not drawn.
- C2 aerial presence test inside the windows (not in the private zone): luminance of the generated marking footprint vs a
  matched ring on the same carriageway; present when mean paint luminance - ring median >= 25 (0-255) and >= 40 % of the
  footprint pixels exceed ring median + 20.
- C3 unlabelled paint: bright elongated pixel components on the carriageway, not within 0.5 m of any generated marking,
  area >= 1.5 m2 (shadows, vehicles are excluded by a listed filter). Count and examples.
- C4 for crossings tagged unmarked/unset: present in the aerial? (tests the rule that draws nothing).
- Acceptance reading: >= 90 % of drawn paint present and < 10 unlabelled paint components per window = markings adequate.

## D. Cheap extras
- D1 roof colour: generated roof colour vs the aerial roof colour is NOT scored here (owner experiment b is separate).
- D2 ground and street width are already scored (research/places/ACCURACY_BASELINE.md); not repeated.

## Amendments written before the corresponding results
- A0 (privacy parameter, not a score threshold): the private-zone radius is 45 m (list8.py uses 40 m), applied to centroids and
  bounding corners; 36 of 1179 buildings fall in it and are not scored.
- B4 EXPLORATORY (added 2026-12-11 after seeing the B1-B3 coverage numbers, before any register comparison): do released tree
  candidates that have NAIP leaf-on canopy support reach the TREE-1 bar? Rule family fixed here: support >= s with
  s in {0.3, 0.5, 0.7, 0.9} (support = share of the crown disc that is in the canopy mask), optionally AND the nearest lidar peak
  within 1.5 m. Truth = the evaluation-only city register, aggregate counts only, scope E and street zone as in DESIGN_TREE1 M2-M3
  (match 3.0 m), checkerboard development/held-out split as M4: choose on development, report held-out once.
  Bar (TREE-1 P1): held-out precision >= 0.85 with n >= 15. Missing it means no admission rule; it does not make the result
  a failure of the survey. Register records, coordinates and attributes are never written to the repository.
