# RESEARCH REPORT: local manual edit layer, phase 1 (design only)

- Task: EDIT-1   Workstream: editing (ROADMAP "Later")   Author model: Sonnet 5.5   Date: 2026-12-11
- Evidence labels: PUBLISHED | LOCAL-MEASURED | DEDUCED | ESTIMATE | HYPOTHESIS | SPECULATION
- Status: DESIGN ONLY. No compiler code written, no existing file changed. Everything below is a proposal (provisional, reversible per AGENTS.md rule 5), not a decision.

## 1. Executive summary
- One authoritative mechanism: a text **override document** `o3e.edits/1` (canonical JSON, sha256-pinned in the region file as one more `inputs` entry, source_id `local.edits.<layer>`), read by the compiler as the strongest-precedence source input with a terms record. DEDUCED from the region JSON structure (inputs carry path, source_id, kind, sha256, declaration).
- Edits bind to **stable keys, never to `f-o3e-default-<serial>`** ids. LOCAL-MEASURED/DEDUCED: release feature ids are sequential serials and `tools/remap_ids.py` exists because they move between releases (ramp_merge renamed clusters); the stable thing is the external key (`way/<id>`, `way/<id>#kerb`, merged `<key>~<n>`) plus class.
- Generated-only features (trees, kerbs, ramps, crossings) have no OSM key. Proposal: a **generator key (gkey)** = class + parent ekey (or tile cell) + quantised anchor, with a fingerprint and a bounded-distance rebind rule. Rebinding is never silent: orphaned, moved or ambiguous edits are reported and fail closed unless the layer says otherwise.
- Edit-created features get layer-owned ids `e:<layer>/<name>` that never depend on the generator; they are the most robust edits.
- Merge happens at the **observation/input stage** (before meshing and before the exact ownership gate), so the gate judges the merged result and a bad edit fails the compile with the same verdicts as any source. No gate weakening.
- Reader and instruction format see only the merged result (no edit fields). Without an edit layer the pipeline is untouched: byte-identical output is an acceptance test.
- Phase-1 editor = a text file plus `tools/edit_apply.py check|diff|rebind|export|import`. GeoJSON/OSM XML round trip is a later converter on the same schema.
- Licensing of contributed edits is listed only as owner questions (section 10).

## 2. Requirements and problem IDs
- USER_DIRECTIVE_2026-12-09_maps_sources item 16 (constraints a-d), item 15 (generator -> instructions -> reader), docs/ROADMAP_PHASES.md "Later". Invariants addressed:
  - I1 same inputs + same edit layer => same bytes.
  - I2 no edit layer => output byte-identical to today.
  - I3 an edit names its target by a key that survives regeneration; otherwise it is reported, never mis-applied.
  - I4 every shipped byte has a provenance and terms record; edits carry theirs (existing provenance/terms gate, compiler/terms.py).
  - I5 the ownership gate (compiler/ownership_exact.py) is the only physical-validity authority; edits cannot bypass it.
  - I6 reader independence (item 16d).
  - I7 editing never lowers the generator bar: edit counts per class are reported as a metric of generator gaps, not as a substitute (item 16).

## 3. Existing research and implementations
- Repo (LOCAL, read): `compiler/ADR-identity.md` and `compiler/identity.py` (identity ledger: ids `f-<authority>-<serial>`, source keys as aliases, SELECT picks canonical geometry, SPLIT/MERGE/RETIRE; ledger replay gives same ids with same inputs). The region pipeline (`compiler/real`) uses the sequential `f-o3e-default-<10 digits>` form per release; `tools/remap_ids.py` re-keys id-keyed documents (building shapes, height facts, facade observations, tree evidence) via `(class, external_keys)` and handles `<key>~<n>` merged clusters; it fails on any id without counterpart. Region files list inputs with sha256 and declarations; `compiler/terms/registry.json` maps source ids or prefixes to terms records with licence_id and attribution; `compiler.terms.gate` requires every provenance to reference terms.
- OSM editing practice (PUBLISHED, general knowledge, not re-fetched here): OSM objects have immutable numeric ids plus version; JOSM/iD exchange OSM XML and GeoJSON; OSM data is ODbL with contributor terms; Simple 3D Buildings tags (building:levels, height, roof:shape, roof:colour, building:part) are the existing community vocabulary. Not fetched in this task: treat details as HYPOTHESIS until checked at implementation time.
- No independent external design source was consulted; this is a repo-grounded design.

## 4. Candidate approaches
- A. Override document applied at input stage (RECOMMENDED). Edits are one more source; generator code gets a small "apply edits to its input records" step before building.
- B. Patch the finished release (mesh/feature level). Rejected: breaks ownership gate and determinism of provenance, couples edits to instruction format (violates I6).
- C. Fork the OSM input (edit a copy of overpass.json). Works for OSM-keyed buildings only, loses trees/kerbs/surfaces/notes and mixes licences into a source file. Rejected as the general mechanism; kept as an export target (section 8).
- D. Full identity-ledger decisions as the edit store (ALIAS/SELECT). Overlaps but the ledger is append-only and release-bound, wrong for hand-written diff-friendly text. Edits reference the ledger's external keys, not replace it.

## 5. Comparative evaluation
Accuracy: A keeps generator geometry unless overridden; B can silently bypass the gate. Determinism: A and C trivial; B depends on release layout. Complexity: A moderate (one merge step per class, built incrementally). Scalability: A shards by tile (a layer may be split per region). Licensing: A isolates edit provenance as its own source record; C mixes it into a licensed OSM file. (All DEDUCED.)

## 6. Detailed design

### 6.1 Override document `o3e.edits/1`
Canonical JSON (compiler/canon.py conventions: sorted keys, integer millimetres, no floats), UTF-8, LF, one edit per object, edits sorted by `id`. Hand-writable: to stay dependency-free the hand form is plain JSON in a one-edit-per-line style, which `edit_apply fmt` canonicalises (diff-friendly: one line per edit). Header:
```
{"schema":"o3e.edits","schema_version":1,"layer":"<layer-id>","region":"<region name>",
 "base":{"generator_recipe":"<optional note only>"},"terms_id":"local.edits.<layer>@1","created":"2026-..","edits":[...]}
```
`created` and per-edit `date` are carried data and are NOT read by the build for any decision (so dates cannot break determinism).
Edit record, common fields: `id` (layer-unique, immutable, `[a-z0-9._-]+`), `op`, `target`, `set`/`geom`, `why` (free text), `source` (free text: survey, photo ref, own observation), `author` (handle), `date` (ISO date), `confidence` (observed|inferred|estimate, maps to the existing Kind: OBSERVED/INFERRED), `on_conflict` (default `fail`; allowed `warn_skip`).
Ops and fields (units: mm, degrees as integer millidegrees; colours `#rrggbb`; materials from the existing materials vocabulary compiler/real/materials.py, an unknown name fails):
- Buildings: `building.replace` (target ekey; `geom` = outer ring plus holes in local ENU mm or lon/lat 1e-7 deg integers, CRS declared once in the header), `building.add` (new id `e:`, geom, optional parts), `building.delete`, `building.set` (height_mm, min_height_mm, levels, roof.shape in {flat,gabled,hipped,pyramidal,skillion,mansard,dome,...} chosen from the roof model actually supported, roof.height_mm, roof.colour, roof.material, wall.colour, wall.material).
- Facade: `facade.set` on a building edge selected by edge index plus endpoint fingerprint (so a changed footprint orphans it): bay width/pattern, storey heights, string courses, base material; `wall.set`, `door.add|set|delete`, `window.add|set|delete` with position as (edge, offset_mm from edge start, sill_mm, w_mm, h_mm, type).
- Vegetation: `tree.add` (point, height_mm, crown radius, species note), `tree.delete` (target gkey, or area selector with explicit polygon, see 6.2), `tree.set`.
- Ground furniture: `kerb.add` (polyline, height_mm), `kerb.delete`, `ramp.add` (site point + way ekey pair), `ramp.delete`, `crossing.add` (way pair or polyline, marking type), `surface.set` (polygon or target ekey, material, optionally tier). Ground edits still pass through the same kerb/ramp builders where possible so the exact gate sees ordinary features (DEDUCED preference: edits supply parameters/sites, not raw meshes, in phase 1).
- `note` (free-form, no geometry effect): allowed anywhere and standalone; carried into provenance for audit.
No op may change terrain/DEM, hydrology or the ownership policy parameters in phase 1 (out of scope, would change the gate).

### 6.2 Stable object ids
Three key classes (DEDUCED from the code read above):
1. **ekey** (external key): `<source_id>|<key>` e.g. `org.osm.overpass|way/NNN` or `...|way/NNN#kerb`. Stable as long as the source keeps the object. Used by building/road edits. If the source id is retired or split (OSM way split/merge), see rebinding.
2. **gkey** (generator key) for features the generator derives (trees, ramps, merged ramp clusters, derived kerbs): `g:<class>:<parent_ekey-or-tilecell>:<ax>:<ay>` with anchor quantised to a 500 mm grid in the region CRS (ESTIMATE: grid chosen larger than lidar-derived jitter; to be measured), plus a stored **fingerprint** (class, quantised size, parent ekey) inside the edit as `target.fp`. Anchors rely on deterministic generator output; a generator improvement that moves a tree by more than the rebind radius orphans the edit.
3. **layer id** `e:<layer>/<id>` for objects created by the layer; never rebound, never orphaned (they are the layer's own).
`f-o3e-default-<serial>` ids are never written in an edit; the editor tool may show them but resolves them to ekey/gkey on export (reusing remap_ids' (class, external_keys) map). Result: edits survive the serial renumbering that GROUND-8/ramp_merge already caused.

Rebinding rules at compile (one transition function, applied in sorted edit-id order):
- exact key match and fingerprint match -> APPLIED.
- key present, fingerprint changed (e.g. footprint geometry moved): `building.set` still applies (OSM way identity is the target); geometry edits (`replace`, edge-bound facade/door/window) -> STALE; fails the compile (fail closed) unless `on_conflict: warn_skip`.
- key missing: gkey candidates within `rebind_radius` (default 1500 mm, per-edit overridable, never above 3000 mm) of the same class and parent; exactly one -> REBOUND (reported, with old->new key and distance; `edit_apply rebind` can write the new key back into the layer); zero -> ORPHAN; several -> AMBIGUOUS. ORPHAN and AMBIGUOUS fail by default.
- the build never mutates the layer file. Report `edits_report.json` (one record per edit with status and reasons, canonical, byte-deterministic) is a build side output.
- duplicates (two edits on one target): fail unless ops commute (e.g. different `set` fields); conflicting edits are never resolved silently by edit id order; they are an error.
Not solved here: OSM way split/merge across regeneration with different ekeys (needs a human `retarget`; rebinding by overlap-of-footprint IoU is HYPOTHESIS to test).

### 6.3 Precedence and where it sits in the pipeline
- The layer is declared in the region file as `inputs.edits = {path, source_id: "local.edits.<layer>", kind: "edits", sha256, declaration}`; the compiler refuses a hash mismatch exactly as for other inputs (existing mechanism).
- Merge point: after the source adapters read OSM/veg/kerb observations and before they are turned into scene features (scene_osm building clean-up `clean_footprints`, tree instancing, kerb/ramp site construction). An edit replaces or patches the record; downstream steps run unchanged, so footprint disjointness/opening and kerb-vs-building clearance rules apply to edited buildings too. Edited footprints go through `clean_footprints`; if cleaning alters/removes an edited footprint the edit's report says so (and fails by default: a hand-made footprint silently turned into terrain is a bug).
- Every edited feature's provenance names the edit layer: `source_id=local.edits.<layer>`, terms record, `kind` OBSERVED when `confidence=observed`, else INFERRED (never above what the author declared; the meet rule in compiler/observations.py stays). Provenance steps carry per-field step ids (e.g. `edit-height@1`) in the existing PRESERVES/INFERS effect table (scene_osm table) so the terms gate computes licences without a new path.
- Terms: a registry record `local.edits.*` (prefix) with licence_id = `LicenseRef-O3E-local-edits` and `status: LOCAL_ONLY` is required before ANY layer contributes to a release; compile of a product shipping an edit-derived feature is **blocked from export/publication** until the owner sets the licence (section 10). Local rendering is allowed. How the registry encodes "local only" needs a small extension (unknown today: the registry has IN_USE; whether a LOCAL_ONLY status exists was not checked, HYPOTHESIS).
- Strength: an edit overrides ANY generated or OSM value for the targeted field. Fields not set stay generated. There is no generator "lock" to prevent the generator from improving untouched fields.

### 6.4 Determinism
- Layer canonical form + sha256 pin; edit evaluation order = sorted by edit id; geometry in integer mm; no wall clock, no host paths, no dict-iteration dependence; `edits_report.json` canonical. New ids (`e:`) from names, no counters. Edit merge results enter the same canonical product writers.
- Two builds: (inputs, layer) fixed -> identical release hash. Layer text reformatting that canonicalises to the same bytes does not change the pin (pin is of canonical bytes; `edit_apply fmt` writes them).
- No-layer builds: the merge step is skipped when the region has no `edits` input, and no new field is emitted: the manifest must not even name an empty layer (byte-identity I2).

### 6.5 Validation (all fail-closed, run by `edit_apply check` offline AND inside the compile)
1. Schema: unknown field/op/enum/material, unit/range errors (heights 0 < h <= 500 m, ring >= 3 distinct vertices, mm integers).
2. Layer integrity: header region matches, ids unique, canonical bytes equal pin.
3. Geometry: rings simple, non-self-intersecting, correct winding normalised, holes inside, area >= min footprint rule (footprint_min_half_width_mm construction), no overlap with other buildings after cleaning unless declared `merge`, inside region bbox, outside water/pier polygons unless declared.
4. Binding: every target resolved (6.2) before the build; report listing.
5. Gate: after meshing, the exact ownership gate (DOUBLE_OWNERSHIP, INCONSISTENT_STACK_ORDER, crossings) runs unchanged; any verdict names the offending edit via the owner->provenance map; compile fails, nothing published. A cheaper pre-flight (`check --gate`) may run only the local tile (heavy; later).
6. Fail-first fixtures: invalid layer fixtures (self-intersecting ring, unknown material, stale key, duplicate id, footprint on road) must each be rejected with the named code.
7. Terms gate: missing/unknown terms record for the layer source -> existing terms failure.

### 6.6 CLI sketch (new file, later: tools/edit_apply.py; nothing built now)
```
edit_apply.py fmt     LAYER           # canonicalise in place (hand-edit friendly), print sha256
edit_apply.py check   LAYER REGION    # schema + geometry + binding against a built release; exit 1 on any non-APPLIED
edit_apply.py diff    LAYER_A LAYER_B # human diff by edit id
edit_apply.py rebind  LAYER REGION    # propose key updates for REBOUND edits, write a new layer file (never in place)
edit_apply.py export  LAYER OUT.geojson|OUT.osm   # for viewing in a map editor
edit_apply.py import  IN.geojson|IN.osm  LAYER    # editor round trip (later)
edit_apply.py pin     LAYER REGION    # write the sha256 into the region input entry (new file)
```
Minimal editor story: phase 1 = edit the text file by hand, `check` to validate, region rebuild, existing viewer to look. Phase 1.5 = GeoJSON/OSM XML export of generated features with ekey/gkey in tags (`o3e:key`), a user edits in JOSM/iD-style tools against that export, `import` converts differences (by key) into edit records with `author/date/source` from tags. Generated-only features appear as OSM nodes/ways with negative ids (OSM XML convention for new objects, PUBLISHED convention) plus the o3e:key tag. HYPOTHESIS: the OSM XML round trip loses nothing because the schema is a strict subset of tag-able fields; to be tested.

### 6.7 Reader and instruction-format independence
The merge produces ordinary scene records; instruction files contain no `edit` field. The only trace is provenance/terms records (already format-defined) naming the edit source id, and the release manifest's input list. The reader never loads `edits_report.json`. Removing an edit layer and rebuilding gives back an edit-free release. (DEDUCED; test in section 8.)

### 6.8 Licensing and attribution (questions only; see section 10)
Fields captured now so nothing is lost later: `author` (handle, not a real name or contact detail, no addresses), `date`, `source` (what the edit is based on), per-layer `terms_id`. Whether an edit may be derived from a third-party source (photo, other map) is the author's declared `source`; the terms gate treats it as the strictest of the layer record and any declared source records.

## 7. Failure modes and limitations
- Partial writes: layer is read-only input; `fmt`/`rebind` write a new file then rename; the compile reads once and pins the hash.
- Crash/restart: no edit state exists outside the file, so nothing to recover.
- Races: two people editing one layer file -> text merge conflicts in git by edit id (one line per edit), by design diff-friendly. Concurrent online editing is future (section 9).
- Reused ids: ekeys reused by the source for a different object would mis-bind; mitigated by the fingerprint check (class, bbox size within tolerance) and by the ledger's rule that adapters must supply never-reused keys (ADR-identity residual).
- Stale versions: `base` records region and an optional generator recipe note; mismatch warns only; binding decides.
- Cross-platform: integer mm, canonical JSON, no locale-dependent sort (byte-order sort of ASCII ids).
- Generator improves: an edit that now duplicates a better generated value is still applied (edit wins); a report line `edit_equals_generated` lets us retire redundant edits and measure generator progress (I7).
- Edits that are wrong are worse than none: confidence/provenance fields keep them auditable; no auto-propagation.
- Sliver/ownership trouble from hand-made geometry is the main practical risk (gate failures); expected to be common for hand footprints touching neighbours (LOCAL-MEASURED history: PLACE-3 DOUBLE_OWNERSHIP on coincident walls drove clean_footprints).

## 8. Recommended experiments and acceptance criteria (fixed before running)
Stage 0 (design review, no code): owner reads sections 6 and 10; reviewer family differs from author.
Stage 1 (schema + check, no pipeline change): `check` accepts a valid toy layer and rejects each of >=8 invalid fixtures with distinct codes (A1). Canonical form idempotent: fmt(fmt(x)) == fmt(x) (A2).
Stage 2 (merge into one region, buildings and trees):
- A3 NO-LAYER IDENTITY: build the toy region (a small fixture or the smallest existing region) twice, before and after the merge code lands, without an edits input: release hash identical to the pre-change release, for every product file (byte compare).
- A4 TOY EDIT: layer with (i) `building.set` height and roof colour on one OSM building, (ii) `tree.delete` of one tree by gkey, (iii) `building.add` of one new footprint. Build: exactly those three features differ from the baseline (diff by feature key: set of changed features equals the declared three, plus unavoidable dependants listed in the report); height equals the edit to the mm; roof colour in the output; the tree absent; new building present; ownership gate PASS with the same verdict classes.
- A5 DETERMINISM: A4 build twice (second in a fresh output dir, different working directory): byte-identical release; layer reformatted but canonically equal: identical release.
- A6 REGENERATION ROUND TRIP: change a generator parameter that renumbers `f-` serials (e.g. toggle ramp_merge, which is known to rename ids) and rebuild with the same layer: all three edits still APPLIED to the same real-world objects (by ekey/gkey), report shows 3/3 applied, 0 orphans.
- A7 ORPHAN HANDLING: remove the target from the source input (or move the tree beyond rebind radius): build fails with ORPHAN naming the edit; with `warn_skip` it passes and the report lists it; ambiguous case (two trees within radius) gives AMBIGUOUS.
- A8 GATE: an edit that adds a footprint overlapping a road/neighbour wall is rejected with the gate's verdict attributed to the edit id; nothing is published.
- A9 READER INDEPENDENCE: the instruction files of A4 pass the existing reader/verify with no code change in the reader; grep shows no edit fields in instruction files.
- A10 TERMS: a layer without a registry record, or with the LOCAL-only record, cannot be exported/published (blocked), but builds locally.
Stage 3: add facade/wall/door/window, surface/kerb/ramp/crossing ops one class at a time, each with its own A4-style toy test. Stage 4: rebind tool and GeoJSON/OSM XML round trip (HYPOTHESIS test: export, no-op import yields an empty diff).
Effort estimate: ESTIMATE only, Stage 1-2 about a handful of focused agent tasks; not time-boxed here.

## 9. Risks, and what we do NOT build yet
Not built or authorised: hosting, accounts, moderation, vandalism handling, rate limits, contributor identity, review queues, tile servers, a web editor, outward contact, publishing, any non-local layer. (AGENTS.md rules 9; item 16.)
Risks: gkey instability for trees (anchor jitter) -> many orphans (mitigate: measure gkey stability across the existing releases before Stage 2 trees, ESTIMATE of jitter currently absent); edits masking generator defects (mitigate with I7 metric and review); licence taint if an author copies from a restrictive source (section 10); gate failures from hand geometry; schema growth pressure.
Later OSM-style architecture, NOTE ONLY (SPECULATION): a server holds many edit layers as an append-only changeset store keyed by the same ids; the instruction generator pulls a merged "edits snapshot" with a hash pin exactly as the local file does, so the offline compiler stays unchanged; moderation/licence flow sits in front of the snapshot, not inside the compiler. Per-tile snapshots allow incremental rebuilds. None of it is designed in detail.

## 10. Unresolved questions (owner decisions, NOT decided here)
1. Licence of edits: ODbL-style share-alike vs a project licence vs CC0 for hand-made geometry; relation to the parked ODBL-1 design and to OSM-derived base data (edits to ODbL-sourced buildings are derivative).
2. Contributor terms and what an author may base an edit on (own observation only? permitted photos? other maps forbidden?). Attribution form for authors (handles only?).
3. Is a LOCAL-ONLY terms status acceptable until 1-2 are settled (builds allowed, export blocked)?
4. Edit wins always, or should some generator fields (measured lidar roof heights) require `confidence: observed` plus a source to override?
5. On orphan: fail the whole compile (proposed default) or warn-skip per layer?
6. Phase-1.5 priority: GeoJSON export first, or OSM XML for JOSM/iD?
7. May the first toy layer use a Fells Point or Rotterdam/Bergen sample building (non-private), and is a throwaway layer under experiments/ acceptable?
8. Rebind radius default (1.5 m) and grid (0.5 m) are ESTIMATES: approve measuring them on existing releases first?

## 11. Primary-source references
- Repo, read 2026-12-11: AGENTS.md; requirements/USER_DIRECTIVE_2026-12-09_maps_sources.md items 15-16; docs/ROADMAP_PHASES.md; compiler/ADR-identity.md; compiler/identity.py; compiler/ownership_exact.py (docstring); compiler/terms.py and compiler/terms/registry.json; tools/remap_ids.py; compiler/real/scene_osm.py (key and effect-step tables); compiler/real/regions/fellspoint_place3_ground11.json (inputs structure); research/templates/REPORT_TEMPLATE.md.
- OSM conventions (ODbL, OSM XML negative ids for new objects, Simple 3D Buildings tags): general knowledge, not fetched, labelled HYPOTHESIS until verified at implementation.
