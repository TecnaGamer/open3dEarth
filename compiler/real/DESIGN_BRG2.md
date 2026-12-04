# DESIGN BRG-2: first machine-checked pieces of the BRG-1 bridge contract (2026-12-04)

Scope: a sidecar package `compiler/real/bridges/` (no scene hook, no product change). Inputs are read-only:
NVDB Bru (NLOD 2.0), the latest Bergen release report, PC-1 deck fits and BGT (CC0), and a CC0 Rijkswaterstaat GAR
bbox extract. External Deep Research (research/external/dr2/BRG-DR1, BRG-DR2) and research/notes/VERIFY-1.md are
inputs, not authority. Labels: DEDUCED unless marked. Thresholds marked ESTIMATE are versioned parameters
(`bridges.params.PARAMS`), not facts.

## 1. Root invariants
- I1 **No invented type.** `structure_type` is `unknown` unless an inventory or tag states it, or a whitelisted
  above-deck signature passes its density gate and coherence tests. Absence of exposed members is never evidence of
  slab, girder or box girder. A hybrid (two signature families pass) is `unknown`.
- I2 **Claims follow density.** Every LiDAR-derived claim carries the measured point density on the deck. Below
  4 pts/m2 only L1 geometry. From 4 to 8 pts/m2 a signature is recorded as a hint, not a type. At 8 pts/m2 or more a
  coarse exposed-system type may be inferred.
- I3 **Supports are bounded, not invented.** Interior support stations come from ONE deterministic solver. Inventory
  bands and evidence go in. Each support comes out with the [min, max] station interval over all near-optimal
  layouts. The basis is `measured` only when every near-optimal layout puts it on a stable vertical return. It is
  `inferred` only when the interval is narrow and the span count is unique among near-optimal layouts. Otherwise it is
  `unknown`, with value null. A best-layout station may be kept as `procedural_candidate_s` for visual completion
  only. It never feeds an L2 claim.
- I4 **Clearance has a reference.** A clearance value is meaningless without its kind (structural | signed |
  navigation_reference | dynamic), its reference level and its vertical datum. A dynamic value never becomes a static
  record value.
- I5 **Licence per fact.** Every non-unknown fact carries source_dataset, source_record_id, retrieved_at,
  source_version, licence_id, licence_scope and transformation. A fact whose licence is unverified blocks
  redistribution of the record. It is not silently dropped.

Authority and what it replaces:
- `bridges.structure_type.classify` is the only place a type is decided. It replaces the BRG-1 fixtures' unsourced
  design-truth types for any OBSERVED record.
- `bridges.supports.solve` is the only support-position authority for BRG-2 records. Releases still place piers with
  `scene_no.build_piers` (equal spacing at the derived lower-bound count). BRG-2 does not change that. It reports
  where the release disagrees with the solver.

## 2. Owners, readers, writers
- Writer: `compiler/real/bridges/*` produces `out/brg2/brg2_bridges.json` and `out/brg2/REPORT.md`.
- Readers: tests (`compiler/tests/test_brg2.py`); future scene hooks (not wired, by brief).
- Inputs (read-only):
  - `raw/nvdb/bergen_slice1/vegobjekter_60_bru.json`;
  - the Bergen release `manifest.scene.report.piers`;
  - `derived/pointcloud/rotterdam_slice1/deck_fits.json`;
  - `raw/bgt/rotterdam_slice1/overbruggingsdeel.geojson`;
  - `raw/rws-kunstwerken-brg2/*`;
  - `compiler/tests/fixtures_brg1/*.json`.
- Record shape: the BRG-1 record (it passes `test_brg1.check_record`), plus a BRG-2 extension (`brg2`: density,
  type decision trace, support solution, clearance records, licence summary). The extension is checked by
  `bridges.record.validate_brg2`.

## 3. Support solver (bridges/supports.py)
Station s runs along the carried road centreline.

Grid and hard constraints:
- The grid is h = 0.25 m by default; 0.1 to 0.25 m is allowed.
- The abutments lie in bands at both deck ends (measured deck extent ± tolerance).
- A span length l satisfies l_min <= l <= M_hi. M_hi is the top of the longest-span band; l_min = 5 m (ESTIMATE).
- At least one span has l >= M_lo.
- The span count K lies in its band. Without an inventory count the band is [ceil(L_lo / M_hi), that + 3], a
  declared search bound.
- No interior support may sit in a forbidden interval (crossed carriageway or fairway, blocked footprint).

Cost, in integer milli-units so that ties are exact:
- J = Σ_interior (c_sup + C_ev(s_i)) + λ Σ l_i² + w_L · dist(s_n - s_0, L band).
- C_ev(s_i) rewards (negatively costs) stable vertical returns, mapped pier footprints and banks.
- It penalises soft contradictions.
- λ Σ l² prefers balanced spans without forcing them. c_sup gives parsimony, so the count is the minimum consistent
  one unless evidence pays for more.

Solution:
- Exact DP per count K and per start-abutment station. A forward pass F_k(j, flag) and a backward pass G_k(j, flag)
  run, where flag means "a span >= M_lo has been used".
- The occupancy cost of support k at j is min over flag and start of F + node + G. The support interval is
  {j : occupancy <= J* + ΔJ} (ΔJ = 2.0, ESTIMATE). This is exact over the near-optimal set. No sampling is used.
- Best layout: smallest J. Ties go to the smaller K, then the smaller start, then the lexicographically smallest
  station sequence, by greedy forward reconstruction against G.
- The materiality margin is J(best layout that moves some support by more than 2 m) - J*.
- Status: `solved` | `infeasible` (no layout satisfies the hard constraints) | `insufficient_evidence` (no longest
  span, no count and no evidence).

Completeness. `supports_complete` holds only when the count is unique among near-optimal layouts AND bounded by an
inventory fact (count or longest span). Evidence-only solutions, such as BGT piers without spans, are incomplete.
BRG-2 rule R2b: L2 requires supports_complete.

## 4. Structure type (bridges/structure_type.py)
Inventory mappings, applied by exact code-list match only:
- NVDB Byggverkstype (name before " ("): Kassebru -> box_girder; Platebru -> slab; Bjelkebru -> girder;
  Kulvert -> culvert; Tunnelportal -> portal_lid; Støttemur -> retaining.
- OSM bridge:structure: wiki values.
- RWS GAR `type`: Duiker -> culvert. Vaste brug, Brug, Viaduct and Loopbrug give no load path.
- GAR movable: Vaste brug -> none; Ophaalbrug / Basculebrug -> bascule; Hefbrug -> lift; Draaibrug -> swing.
  The movable flag from part polygons is promoted to the record only if the agreeing parts cover >= 95 % of the
  carried s-range (ESTIMATE). Otherwise it stays unknown, because the gap may be the movable part.
- Precedence: national inventory > OSM > LiDAR signature. Every disagreement is a conflicts[] entry.

LiDAR signatures. The input is a summary (towers, catenaries, line families, ribs, lattice), each with support
points, residual and continuity beyond the deck. Whitelist:
- suspension: an accepted catenary plus a tower;
- cable_stayed: a tower plus >= 2 accepted stay families converging on it;
- arch: a rib with rise >= 5 m, residual <= 0.3 m and >= 100 points;
- truss: >= 4 panels with diagonals.

Rejecting power-line look-alikes: a line or catenary that continues more than 5 m beyond the deck, does not end at a
tower, or is one-sided is rejected. The 100-point, 0.3 m and 2 m figures are from DR1 (Goebbels/Dalitz, via
DR; ESTIMATE as compiler gates).

## 5. Density (bridges/density.py)
- Effective density = the median of per-cell counts / cell area over 2 m cells whose centre lies inside the deck
  polygon. Empty cells count, so holes and water non-return lower it. The mean n/A is also reported.
- With no point cloud the density is null and the gate is L1_ONLY (`no_point_cloud`). This is the Bergen case today:
  Hoydedata point clouds were not obtained.

## 6. Clearance (bridges/clearance.py)
Record: {value_m, kind, reference_level_name, reference_level_elevation_m, vertical_datum, observation_time,
accuracy_m, basis, facts}.

Rules:
- unknown <=> null.
- structural needs a reference surface and a datum; over water it also needs a water elevation and its time, or a
  named reference level.
- navigation_reference needs a named reference level and a datum.
- signed needs a sign source.
- dynamic needs an observation time and an accuracy. It has static_use_allowed = false and is never clearance_min_m.

## 7. Failure cases covered (tests)
- A type from a flat deck. A type below the density gate. A hybrid signature.
- A power line through the deck. A one-sided catenary. Truss chords without diagonals.
- An inventory conflict. Movable promoted from partial coverage.
- Support solver:
  - procedural even spacing claimed as inferred;
  - a support inside a forbidden interval;
  - a span > M_hi;
  - nondeterminism (a repeated run must be byte-identical);
  - grid-step sensitivity (0.1 vs 0.25 m: stations agree within 0.25 m when determined);
  - ties (main-span position ambiguity: three layouts tie and the result is `unknown`, with the lexicographic pick
    reported);
  - an infeasible band;
  - no inventory;
  - a stale count (an inventory length that conflicts with the geometry -> conflicts[]).
- Clearance: a navigation value without a datum, a dynamic value used as static, a value with unknown basis.
- Licence: a missing field, an unverified licence blocking redistribution, ODbL marked share-alike.

## 7b. Revisions made during evaluation (brg2-params@2)
- **Longest-span band** is now [S - 0.5, S + 0.05]. With ±0.5, the upper tolerance let the solver claim counts below
  ceil(L/S): K=2 for Nygårdstangen I høyre, K=3 for Fløyfjell sør, and 3 "inferred" supports. Those claims came from
  a tolerance, not from evidence. A span longer than the published value contradicts the inventory. The lower side
  stays loose because of convention.
- **Elongated footprints.** A mapped footprint longer than 6 m along s is not ONE support. Erasmusbrug BGT pijler
  polygons of 20-45 m let the DP pack several 5 m spans inside one footprint. They are now ignored as point evidence
  and listed in the record.
- **Short inventory spans.** The 5 m plausibility floor drops to the inventory longest span when that is smaller
  (culvert 4.6 m).
- **Abutment cost** of w_abutment = 2 per m: the abutments stay at the measured deck ends unless paid. Without it, the
  balance term shrank the bridge.
- **Known bias.** λ Σ l² pulls the main span to the bottom of its band (59.5..60.05 -> 59.5, 179.5..180.05 -> 179.5).
  This is within the band and declared.

## 7c. Generic path (any reference-line group)
- `bridges.group.record_for_group(structure_id, road_id, deck_s, level, inventory, density, signatures,
  total_length_m, span_count, longest_span_m, evidence, forbidden, clearance_records, properties)` is the single entry
  point. Bands are built there from the versioned params, never by adapters.
- `bridges.group.refline_groups(report)` turns accepted REF-2 groups into (road_id = refline:<site>, deck s-range from
  the deck / next-approach feature stations).
- Bergen (NVDB), Rotterdam (PC-1/BGT/GAR) and REF-2 groups all use this path. A new region needs only an adapter.

## 8. Limits (not solved here)
- Real forbidden intervals for Bergen are taken from the release's own pier-placement failures (report.piers windows
  of ±slack around the equal-spacing stations). Stations outside those windows are UNTESTED, not known free.
  Solutions using them are labelled `conditional_on_untested_free_stations`.
- No above-deck signature extractor is implemented (no point-cloud member fitting). Fixtures exercise the rule on
  synthesized signature summaries only.
- Nothing is wired into scenes. The 12 BRG-1 expected failures test validators, refline and releases, so this sidecar
  cannot flip them (see the report).
