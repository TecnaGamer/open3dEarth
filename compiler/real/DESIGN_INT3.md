# DESIGN INT-3: road markings and bridge structure records in the compiled release (2026-12-04, Claude Opus 5.5)

Labels DEDUCED unless marked. Inputs: DESIGN_MARK1.md (MARK-1/MARK-2 incl. hooks), DESIGN_BRG2.md, reviews/M3-review.md
(M3-R-05), USER_DIRECTIVE_2026-12-04 section A, DECISIONS V (detail-ready contracts). Not edited: ownership_exact.py,
validate/policy.py, scene_refline.py, refline/*.

## Root invariants
1. ONE owner per plan area stays the exact gate on features.arrow. Markings are VISUAL-ONLY material-level detail and
   bridge records are semantic records; neither is a feature, a collision surface or an ownership claim. Proof
   obligation (measurable): enabling them changes no byte of features.arrow, collision.o3col, visual.glb,
   provenance.json or ownership.json (the derived actions run after the gate and their options are outside the scene key).
2. Derived from the FINAL delivered surface: both products are computed from the decoded features product of the same
   compile (post-gate quanta), never from scene intermediates. A marking's z comes from the exact drape onto the
   delivered up-facing triangles of its carrying features (DESIGN_MARK1 inv. 3).
3. Attachment by stable identity: every marking names the ledger feature IDs it lies on (`surface_features`, plus
   per-run feature IDs and the carrying features' external keys); every bridge record names its physical features by
   part (deck / support / abutment) using the ledger feature IDs. Feature IDs are ledger-stable across rebuilds.
4. Stable derived IDs: marking_id = sha256(road_key | type | slot | s0 mm) (model.marking_id); road keys come from
   source identity (OSM way id / NVDB veglenkesekvens + segment reference); dash phase is anchored at a SOURCE origin
   (OSM: first node of the way; NVDB: veglenkesekvens position 0 via startposisjon x sequence length), not at the
   crop border or the release extent. record_id = BRG-2 structure_id (brg2:no.nvdb.bru:<id>, brg2:nl.pc1:<group>,
   brg2:refline:<site>). Sub-feature identity: `<marking_id>/p<s0_mm>` per piece, `<record_id>/<role>/<source key>` per part.
5. Evidence per feature, never upgraded: marking `evidence_class` observed | inferred | procedural (lane-table-derived
   lines and rule-derived arrows = inferred; nothing here is observed paint). Verified-values rule (answers M3-R-05):
   a marking value (width, pattern, colour, offset, arrow length) is `VERIFIED` only when every registry record it uses
   is VERIFIED-PRIMARY; a value resting on a REPORTED-UNVERIFIED record carries that flag in its evidence label and in
   `value_status`; MEASURED-ONE-ROAD and ESTIMATE likewise; UNKNOWN values emit nothing. No value field of a
   non-observed marking may contain OBSERVED. Bridge facts keep BRG-2 basis measured | inferred | procedural | unknown
   with per-fact licence.
6. Release integrity covers them: each product is a manifest-bound optional group (single file), so
   release_integrity.check_release / delivery pack verify size + sha256 and reject unbound or missing files; product
   action keys include the products' code digests (all *.py of compiler/real/markings or compiler/real/bridges + the
   release adapter), the conventions registry digest, the features digests, the frame, the options and the derived
   input records; the manifest config records the same, so `verify` reports STALE on a code or option change.

## Products (one new optional group each; admissible sets = base + any union of {M3-V group, markings, bridges})
- `markings.json` o3e.markings v2 (v1 + per-row `evidence_class`, `value_status`, `values_verified`, `surface_keys`,
  per-piece `part_id`, per-run `surface_features`; document `inputs.features` = features.arrow digest it was derived
  from, `sources` = derived input records with licences, `road_states`, `value_policy`). Decoder accepts v1 (prototype
  sidecars) and v2 (release), fails closed on others.
- `bridges.json` o3e.bridge_records v1: BRG-2 records (`brg2-record@1` shape, validated by bridges.record.validate_brg2)
  + per record `record_id`, `physical_parts` [{part_id, role, features[], source_key}], `evidence_class`,
  `licence_summary`; document `inputs.features`, `scene_digest`, `params_version`.
- Config (NEW region files only; committed regions untouched): top-level `derived_products` = {"markings": {...},
  "bridge_records": {...}}; absent = off. Derived-only inputs (e.g. Rotterdam OSM lane tags) are declared there and
  opened through sources.open_input (sidecar, sha256, licence check); they are not scene inputs (scene key unchanged).

## Where markings attach (support = identity, never "topmost")
- Bergen (NO): road key = NVDB vegnett segment (car types + Sykkelveg with feltoversikt); support = delivered features
  keyed by that segment, bridge_structure features of NVDB Bru whose linear reference overlaps the segment, tunnel_road
  of overlapping Tunnelløp, and REF-2 approach/deck features whose chain contains the segment. Reference line = segment
  geometry (ENU), lanes = feltoversikt (from_nvdb), speed = OSM maxspeed near the segment (OBSERVED, ODbL) else le50
  PROCEDURAL. Junction zones at segment end nodes shared by >= 3 car segments.
- Rotterdam (NL): road key = OSM way with a lanes tag; support = delivered BGT rijbaan road features (and deck_surface /
  level >= 1 roads for bridge/layer ways) within 20 m and on the way's level (DEDUCED association: OSM and BGT share no
  ID; recorded as `attachment_rule`). The corridor is cut at the midline to any other vehicle way crossing the
  cross-section ray (shared carriageway of two ways -> no double lines). NL road category is NOT sourced (NWB wegtype
  empty): default policy `crow` paints nothing that depends on the category (state unknown-convention); the INT-3
  config opts into `nl_category: osm_deduced` + `nl_mode: measured_one_road`, every such value labelled DEDUCED /
  MEASURED-ONE-ROAD.

## Failure cases
| case | handling |
|---|---|
| surface changes under markings | action keyed by feature digests -> regenerated; validator re-drapes against delivered triangles (2 mm) |
| missing lane data | no markings; `road_states[key] = none:no-lane-data`; boundary states declared |
| junction conflict | longitudinal lines stop at zones; overlap check (<= 100 mm2) judges the rest; findings kept, not tuned |
| crop border | origin/phase from source identity; unsupported length cut out and reported, never extrapolated |
| support step / gap | run broken at > 1 mm step (reported in support_steps); continuity check |
| crash / partial write | CAS + atomic commit_generation (unchanged machinery) |
| reused IDs | duplicate marking_id / record_id refused at encode and in the validator |
| stale versions | unknown schema version fails decode; manifest config holds code digests (STALE) |
| product absent | validator subcheck `<x>_product` NOT_CHECKED, classified OPTIONAL_PRODUCT_ABSENT (distinct list, state unchanged); enabled-but-missing FAILs |
| non-determinism | canonical integer JSON, sorted inputs, no clock/random |

## Acceptance criteria (measured in handoffs/INT-3-final.md)
A1 exact gate OK; the five base products byte-identical with and without derived_products (same build dir, warm).
A2 validator `markings`: on_surface |dz| <= 2 mm at every draped vertex + midpoint; inside_road <= 2000 mm2 outside the
   carrying-surface union per run; overlap <= 100 mm2; direction, continuity, zones, phase_joins, boundary_state,
   provenance, value_labels, attachment, binding, gate_neutral as specified (check.py tolerances, unchanged).
A3 every marking attached to >= 1 delivered feature of an allowed surface class; every bridge record's parts reference
   existing features of bridge classes or state why none.
A4 0 OBSERVED value labels on non-observed markings; every REPORTED-UNVERIFIED value labelled.
A5 double compile in two fresh build dirs: identical release digest.
A6 integrity: altering or deleting markings.json / bridges.json is an integrity FAIL (tests).

## Results (LOCAL-MEASURED 2026-12-05; detail handoffs/INT-3-final.md, out/int3/stats.json)
- A1 holds: features.arrow, collision.o3col, visual.glb, provenance.json, ownership.json (and the M3-V group) are
  byte-identical with and without derived_products (Bergen 037563b9 vs 7b87edd8, Rotterdam 2db02300 vs f0498192);
  exact gate OK in every compile. A5 holds: two build dirs give identical releases (all products equal).
- Bergen: 1750 markings on 252 of 491 NVDB road keys, on_surface 231k samples 0 fail; 3 genuine findings (2 markings).
  Rotterdam (opt-in osm_deduced + measured_one_road): 387 markings on 37 of 107 lane-tagged OSM ways; 7 genuine
  findings (inside_road 5, overlap 2: junction-mouth edge-line fragments). Strict default policy (sourced_only, crow)
  on the same release: 39 arrows only, every boundary `unknown-convention`.
- Bridge records: Bergen 17 records / 55 parts on 11; Rotterdam 5 / 20 parts on 3; validator bridge_records PASS.
- Defects the release validator found and the generator now prevents (not tolerance changes): arrows on invalid
  corridor stations stacked at t = 0 (overlap 680 mm2 x 12, 87 m unsupported); arrow colour label without registry
  flag (value_labels); a BGT pier part of two PC-1 records (attachment) -> nearest deck axis owns the part, declared.

## Hooks left for others (not applied)
- BRG-3 (refline): NL refline approach/deck features carry no BGT src_functie, so they are NOT markings carriers in
  Rotterdam; association needs the group's NWB wegvak -> OSM way link (or OSM way -> refline chain). Bridge records
  attach REF-2 features only by the Bergen key pattern `bru<id>#refline-*`; an NL group must expose its deck-fit group
  id (spec "group") in report.refline.groups[].properties for the PC-1 record to claim its features.
- GAR evidence (types, movable) needs a terms-registry record for `nl.rws.gar.*` before it can be a declared input.
- markings.json `terms` lists only inputs the generator reads directly (OSM / NVDB); the carriers' licences are in
  provenance.json (a combined per-marking licence closure is not computed).

## INT-3b addendum (2026-12-05): repair of R-INT3 (CHANGES-REQUIRED), ONE mechanism per finding
| finding | root invariant | mechanism (replaces) |
|---|---|---|
| F1 M3-R-05 | a value claim must rest on a record the RELEASE identifies, not on agreement between fields of the same row | `conventions.label()` now names its registry record (`<evidence>/<verified>@<registry path>`); validator `value_label_problems` resolves every non-ESTIMATE item in the registry, requires evidence/flag to equal the record's, and (single item for width/colour/pattern) the record value to equal the emitted value; every EMITTED value field (width, colour, pattern, edge_offset of edge lines, length of arrows) must carry a label; this generator emits inferred paint only (provenance rule-derived/geometrically-inferred, evidence_class inferred, confirms_topology false); `conventions` digest/version must equal the registry. Arrow width gets an ESTIMATE label. Replaces: field-vs-field consistency |
| F2 malformed products | decoders accept exactly the shapes later checks index | structural validation (types of every indexed field, frame_record decodable and digest-bound, frame_record == manifest frame record) runs inside `markings.product.decode` / `bridges.release.decode` BEFORE semantics and raises only the format error; validators map it to FAIL; BRG-2 / geometry checker calls are guarded so an unexpected abort is a FAIL finding, never an exception |
| F3 one snapshot | action key, generator reads and manifest identity describe the same input bytes | `pipeline_real.derived_snapshot`: payload + sidecar are COPIED once into a private dir, verified there (open_input), the derived section computed from the copies, generators read the copies, and the manifest receives that same section (`dependency_identity(derived=...)`). `derived_identity` (re-open) stays only for verify-region |
| F4 per-run carriers | a painted run is judged against the surface it claims | attachment: every nonempty run has >= 1 carrier; `check.run` builds each run's grid surface / carrier union from `run_surface_features[run]` (empty set -> no support -> FAIL). Replaces the marking-wide union |
| F5 config vs bindings | the shared integrity check is the only gate delivery sees | `release_integrity._derived_binding_problems` with the ONE table `build.DERIVED_PRODUCT_GROUPS`: a derived group is bound iff config.derived_products enables it; malformed / unknown config is a problem |
| F6 shared dependencies | an action key covers every module whose code can run for it | `real/code_closure.py`: digest of the static import closure inside `compiler` (module name + bytes); both `code_digest()` use it (geodesy, coordinates, source loaders, canon...). Replaces the package-glob digest |
Residuals: third-party library versions are not in the closure; label paths bind to a registry record (not to the
source document the record cites); saved releases carry old-format labels and must be re-derived (derived actions only)
before the new validator can pass them; Bergen/Rotterdam geometry findings (3 / 7) are unchanged and unrelated.
