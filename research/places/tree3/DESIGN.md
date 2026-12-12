# TREE-3 design: look-based canopy criterion for released lidar trees (opt-in `--tree-policy look-canopy`, default OFF)

Owner decision 2026-12-11 item 21(c) (maps_sources directive), reading items 10(d), 17(c), 25 and 30(a). Labels as in AGENTS.md.
Sections 1-6 are the pre-registration: their sha256 is recorded in handoffs/TREE-3-1.md BEFORE any hand-check reading,
any build or any render. Results go in SCORES.md only.

## 1. Invariant and ownership
- A released tree is TWO things: a visual crown and a PHYSICAL trunk proxy (24 collision triangles, `collision: feature-proxy`)
  that a car can hit through the exact gate. A false tree is therefore a wall of collision in the road-side space plus a
  green blob where nothing grows (a roof part, vehicle, mast, boat or chimney the leaf-off lidar reads as a "tree").
  A missing real tree costs only looks. So the policy must be precise; recall is not required (item 30a: statistically
  right, instance-right not required).
- ONE authority for admission: `tree_policy.dropped_trees` (TREE-1) returns the id set left out; the FELLS-1 mechanism
  removes instance, procedural tree and trunk collision for that one set. TREE-3 adds a second admitted class `look`
  next to `osm` inside that same function; no second mechanism.
- ONE owner of the NAIP-derived facts: `compiler/adapters/beamng/tree_canopy.py`. `measure` (offline, reads imagery and the
  lidar canopy grid) writes the fact file; `read_facts` (build) reads only that file. Imagery is MEASUREMENT ONLY and
  is never read by a build. The TREE-2 canopy-height raster is NOT an input (licence not settled in writing: searched
  the repo, research/places/tree2/REPORT.md and requirements item 10(d) say "until settled"; nothing found that settles it).
- Default OFF: without `--tree-policy look-canopy` no new code path runs; the 29d package must be byte-identical.

## 2. Population (LOCAL-MEASURED; Fells region, public lidar + NAIP + OSM; private-zone trees excluded, counts only)
- 3,214 lidar tree candidates (vegetation.json, leaf-off 2024-12 flight, no building class). 786 survive compile as released
  trees (a candidate over/near a footprint or off a legal trunk site is not released). 18 are kept today (OSM-confirmed
  natural=tree within 3 m of 26 confirmed ids, after refusals on carriageway/lane/building; TREE-1).
- 100 released trees lie within 60 m of the owner-private mask: they get NO fact and are never admitted by this policy.
  686 are measured.
- Raw candidates (outside the 60 m buffer, 2,732): NAIP canopy support S >= 0.5 for 486, S >= 0.7 for 254; the median
  support of the 8-12 m class (1,163 candidates, the rowhouse eave height) is 0.04: most "trees" are roofs.
- Released + measured (686), by height (m): 3-4: 16 (S>=0.6: 5), 4-6: 80 (22), 6-8: 123 (54), 8-12: 270 (115),
  12-16: 153 (66), >16: 44 (9). S histogram (deciles 0..1): 186 50 34 40 35 70 88 66 77 40. Centre support C0 histogram:
  233 23 24 22 38 36 50 48 82 130. Lidar prominence (h minus the 10th percentile of the lidar height ring 0.5-3.5 m
  outside the crown): >= 3 m for 677 of 686: it removes only 9; the lidar leaf-off peak is never isolated enough to
  separate roofs from crowns, NAIP support does the work.
- The 26 OSM-confirmed ids: 10 pass the criterion below; 16 fail (support/centre). Diagnostic only (HYPOTHESIS: OSM nodes
  sit on the kerb side of a crown or the 2023 imagery shows a different crown than the 2024 flight).

## 3. Criterion (exact definitions; thresholds fixed before any hand-check, from the distributions above, not from precision)
For a released tree with anchor at the released trunk site, height h (released, lidar) and crown diameter cd:
- Region CRS position: exact affine from the release local frame, fitted on the non-relocated trees against their
  detection positions (residual < 0.5 mm measured; refused above 2 mm).
- NAIP canopy mask (CV-7 "tree" rule, constants not re-tuned here): 0.3 m RGBN -> 0.6 m cells by exact 2x2 sums;
  NDVI = (N-R)/(N+R) >= 0.300 (integer test 7N >= 13R; band order verified in CV-7: RGB-green cells NDVI median 0.439 vs
  grey 0.071), brightness Y >= 25, and (3x3 brightness std >= 4 or Y <= 40). The NAIP green cast / 8-bit stretch makes the
  absolute NDVI value NAIP-specific (CV-7); these constants are not claimed for other imagery.
- S = canopy cells within r = clip(cd/2, 1.5, 5.0) m of the anchor / all cells in that disc (integer permille, floor).
  C0 = the same inside the fixed 1.5 m centre disc. prom = h minus ring floor (10th percentile, integer index rule, of the
  lidar canopy grid cells 0.5-3.5 m outside r; needs >= 8 cells else no value).
- ADMIT (class `look`) iff h >= 4.0 m AND prom >= 3.0 m AND S >= 0.600 AND C0 >= 0.750, plus the standing TREE-1 fail-safe
  refusals (trunk within 0.3 m of a released building footprint, on a released carriageway, within 1.0 m of the driven
  lane half-width) and relocated <= 3.0 m. The street-zone limit R0 of the register-based rule does NOT apply (the
  register bar is replaced, item 21c); the OSM-confirmed class is kept as before (union). A tree without a fact is not
  admitted (fail closed).
- The criterion makes NO claim about tree COVER statistics from imagery (17c); it judges single trees only.

## 4. Mechanism and binding
- CLI: `--tree-policy look-canopy --tree-canopy-facts FILE --tree-canopy-facts-sha256 SHA [--tree-evidence EV]`. The facts
  flags are refused with `admit-credible` or without a policy. Excludes `--drop-trees` (as TREE-1).
- Fact file `o3e-tree-canopy@1`: kind, release frame digest, measurement PARAMS (the loader refuses a file with other
  values), NAIP sha256 + date + attribution (public domain, measurement only), licence note, and per tree id an object
  {key, h_mm, prom_mm, s_permille, c0_permille, cells}. `key` = sha256 over (anchor_q, height_mm, crown_diameter_mm,
  detect_key): the EXACT key of the released tree. Whole-file rejection on: missing/mismatched sha256 pin, non-strict JSON,
  duplicate keys, wrong kind/frame/params, an id that is not a released tree, any key/height mismatch (stale or reused id).
  Trees are not shells: they have no footprint to hash, so the exact release key replaces the footprint hash; the release
  key moves with every release change and rejects a stale file by construction. Remapping ids across releases is NOT
  supported for this file (re-measure instead: the measurement takes 1 s).
- The decision constants live in code (`DECISION`), are applied to the stored integers at build time and are written to
  the build report and README. The hash-pinned file holds measurements, not verdicts.

## 5. Failure cases and how each is handled
Roof/chimney/awning (no NAIP canopy: S fails; building-footprint refusal); vehicles and boats (no canopy; low NDVI; if under a
canopy they are not the tree); powerlines/masts (thin: S fails); water (NDVI low); roads/kerbs (carriageway and lane
refusals; relocated trees keep the 3 m cap); trees overlapping buildings (0.3 m footprint refusal; compile already drops
those over a footprint); two admitted trees close to each other (peaks are >= 2 m apart by detection; proxies are separate
features); leaf-off lidar vs leaf-on NAIP (different dates, 2024-12 vs 2023-05: a felled or planted tree shows as a false
tree or a miss; counted by the hand-check); NAIP vs lidar geolocation (CV-6: zero-mean scatter median 0.28 m, p90 0.75 m,
max 1.46 m; support discs are >= 1.5 m radius); lawn/shrub support (tree rule needs texture or dark; shrubs 4 m and taller
count as trees by the look, accepted); partial writes of the fact file (atomic write); stale ids (exact key); missing
imagery at a location (no fact); lawn next to a tall roof part (centre disc C0 fails).

## 6. PRE-REGISTERED acceptance
Hand-check (fixed written rules, `research/places/tree3/READING_RULES.md`, hashed with this note):
- H1 sample: 40 look-admitted released trees (seeded random, outside the 60 m private buffer, not in the OSM-confirmed
  class) read on the NAIP RGB crop (36 m square, 0.3 m pixels, circle at the crown radius), PLUS 10 controls (h >= 4 m,
  prom >= 3 m, S < 0.6, same exclusions) shuffled in blind. Two independent passes: pass A by the designer, written to a
  file BEFORE the key is opened; pass B by a fresh reader given only the rules and the sheets.
- B1 PRECISION: false-tree rate on the 40 admitted <= 0.15 for EACH reader (verdict N or U counts as false). Also reported:
  strict consensus (tree only if both read T), Cohen kappa, Wilson 95 % upper bound (n = 40 cannot prove 0.15 by itself:
  stated, not hidden). The controls are NOT a bar (they show whether support separates).
- B2 no recall bar. B3 ownership: compile exit 0 with the exact ownership gate executed; `check --obstruction` pass;
  `check --zip` exit 0 and problems []; 0 admitted trunk on a carriageway surface or within 1.0 m of the lane.
- B4 trunk budget: collision growth = 24 triangles x (kept - 18) exactly against 29d, and <= +3 % total; visual growth
  <= 300 triangles x (kept - 18) and <= +5 % against 29d.
- B5 determinism: the fact file regenerated byte-identical; second build `diff -rq` empty.
- B6 identity: default build (no flag) byte-identical to the 29d package (`diff -rq` empty, built with the new code and the
  29d inputs, same level name); `--tree-policy admit-credible` output unchanged by construction and by test; Rotterdam
  demo35 `diff -rq` empty.
- B7 tests: new tests fail first on HEAD (module missing) and pass; deliberately invalid fixtures (stale key, wrong
  frame/sha/params, duplicate keys, unreleased id, tree in a building / on the road / below thresholds, flag combinations)
  all refused; mutation checks on each threshold, the exact-key check, the pin and the refusals: every mutant detected.
- One round only: a fix may not change any threshold of section 3. If B1 is missed the verdict is that the look criterion
  admits too many false trees; no weaker or re-tuned rule is tried in this task.
