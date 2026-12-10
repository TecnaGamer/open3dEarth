# ODBL-1: ODbL packaging design for released worlds (round 4: first repair of the all-ODbL design)

TASK ODBL-1, designer round 4 (Claude Opus, 2026-12-09). Repairs the round 3 redesign after
reviews/ODBL-1-REVIEW-codex-r3.md (CHANGES-REQUIRED, 7 findings; the reviewer judged the lineage rule "coherent as a
release policy"). Earlier rounds: DESIGN_v2_superseded.md (classification design), reviews -codex.md and -codex-r2.md.
**Not legal advice.** Labels: PUBLISHED (primary text re-read 2026-12-09, verbatim unless marked), LOCAL-MEASURED,
DEDUCED, UNPROVEN (open until demonstrated), HYPOTHESIS.

Owner basis: requirements/USER_DIRECTIVE_2026-12-09_maps_sources.md item 4 records the owner's answer "License
everything OSM-derived as ODbL" (the round 3 claim that it was unrecorded was wrong). It narrows decision X for
OSM-lineage files; code and non-OSM files keep their own licences.

## Round 4 changelog (r3 findings)

| r3 # | Finding | Disposition | Change (section) |
|---|---|---|---|
| 1 | Lineage does not define share-alike scope or the full-copy offer | ACCEPTED | Two separate records: the lineage **label** (release treatment, owner rule) and declared **snapshot membership** (what the Derivative Database is). Every public surface is bound to the snapshots it uses or conveys; the offer is the union of those snapshots in full, including joined non-OSM constituents and sidecars, with schema, relations, CRS and notices. Recipients see the boundary in the offer README (4). The build consumes the curated OSM extract itself, so what is shipped is what was consumed (6.9). Phase 3 full-copy status stays UNPROVEN until the instruction set is shown to contain its snapshots (6.12). |
| 2 | DbCL scope must be explicit | ACCEPTED | Grant table by content class: DbCL 1.0 only for project-owned copyright in contents of the offered snapshots; third-party contents keep their terms; DbCL gives no right in the OSM database (ODbL 4.8) and no privacy clearance. Every first-party public image or file is a member of a snapshot, so no orphan works need a separate grant (6.7); N2 states the grants. |
| 3 | Hash boundary and publication transaction incomplete | ACCEPTED | Acyclic digest graph with detached manifests that never list themselves (6.4); `R` covers both archives and every first-party public object and controlled page text with its destination. Correct statement: notice edits inside a snapshot (e.g. `info.json`, N3) change `D`. Publication is a staged transaction: validate privately, approve, authorise and expose the offer, verify it, then each dependent surface; conditional create, remote reconciliation after a crash, re-verification on resume, post-exposure verification, suspension on offer loss (6.5). |
| 4 | Rights decisions per material and use; printing an obligation does not fulfil it | ACCEPTED | Decision record per exact material, content used, operation and destination, with waivers scoped and status CONDITIONAL until evidence is recorded. Each obligation names its fulfilment check, verified on the delivered or publicly fetched bytes, not on build files (6.6, G4). GLO-90 has its own ESA text (cited in the registry); its pinning and clearance stay open. |
| 5 | Recipient-visible notice proof | ACCEPTED | Notice preservation checked against the input notices (independent of the generator); recipient-view evidence per enabled surface, captured from the public delivery path and bound to `R`, rechecked when bytes or delivery path change (6.8, G6). Video is an activation condition. |
| 6 | Ten gates admit false passes | ACCEPTED | Each gate rewritten with the r3 fixtures; a per-gate table lists the failure caught, the false pass that remains, and the fix (8). Default-deny input mediation for every stage (not only sandboxed ones) closes the omitted-edge class. Remaining residuals are stated, not hidden. |
| 7 | O1-O5, Q1-Q5 and changelog statuses | ACCEPTED | O/Q rewritten (7); the r2 status table below corrected as the reviewer specified. |

**r2 findings, status after round 4** (corrected per r3 finding 7): r2-1 and r2-8 largely resolved on factual wording;
legal scope and actor details open (Q4, Q5). r2-2 and r2-3 resolved for the artifact-labelling workflow; database
boundaries and content rights were open and are addressed by sections 4 and 6.7 in this round (still to be reviewed).
r2-4 resolved for the two explicit digest cycles and late data production; completeness and candidate identity addressed
in 4, 6.4 and 6.5 this round (to be reviewed). r2-5 and r2-6 partial (6.6, 6.8). r2-7 open on enforcement until the gates
are implemented. **UNPROVEN until demonstrated:** ablation coverage, clean-consumer readability, actual notices on
recipient surfaces, channel access, restart safety.

## Summary for the owner (plain words)
- Rule (yours): every released file that OpenStreetMap (or an Overture ODbL theme) influenced is released under ODbL
  1.0. Code stays MIT outside the archive; files made without OSM keep their own licences.
- New this round: the build must also say exactly which "database snapshots" each published thing was made from or
  contains. The free offer contains all of those snapshots in full, including non-OSM tables that were joined in, so
  nobody can say the offered database is incomplete.
- Our own copyright in the contents (meshes, layouts) is licensed under the Database Contents License (DbCL) 1.0;
  other people's contents keep their own licences.
- Publishing is a step-by-step transaction: check privately, you approve, publish the offer, verify it from outside,
  then publish the level and images one by one, verifying each after it is live. If the offer disappears, nothing new is
  published and the level is withdrawn if the offer cannot be restored within 7 days (project policy).
- Credits are proven by what a player or visitor actually sees (screenshots and fetched pages), not by build files.
- Not yet proven in practice: the leak test, file readability, on-screen credits, channel access, crash-safe publishing.
- Your decisions: section 7.

## 1. Question
How must a public release of a compiled world (today: a BeamNG level plus the compiled release; phase 3: instruction
files) be packaged so that all OSM-derived content is under ODbL 1.0 with notices and a complete full-copy offer, while
code and non-OSM files keep their own terms, and how does a gate verify that before anything is exposed?

## 2. Legal basis (PUBLISHED quotes; full text of the earlier analysis in DESIGN_v2_superseded.md section 2)
ODbL 1.0, https://opendatacommons.org/licenses/odbl/1-0/ (no revision id on the page).
- 2.2(a): "The copyright licensed includes any individual elements of the Database, but does not cover the copyright
  over the Contents independent of this Database." 2.3(a): "This License does not apply to computer programs used in
  the making or operation of the Database". 2.4: "this License does not cover any rights (other than Database Rights or
  in contract) in individual Contents contained in the Database." DEDUCED: ODbL alone does not license any copyright
  we may hold in individual meshes or other contents; a contents licence is needed for those (O2), and code is outside
  ODbL.
- 4.2: when Publicly Conveying a Derivative Database: "a. Do so only under the terms of this License ...; b. Include a
  copy of this License ... or its Uniform Resource Identifier (URI) with the Database or Derivative Database, including
  both in the Database or Derivative Database and in any relevant documentation; and c. Keep intact any copyright or
  Database Right notices and notices that refer to this License. d. If it is not possible to put the required notices
  in a particular file due to its structure, then You must include the notices in a location (such as a relevant
  directory) where users would be likely to look for it."
- 4.3 (Produced Works): a notice "reasonably calculated to make any Person that uses, views, accesses, interacts with,
  or is otherwise exposed to the Produced Work aware that Content was obtained from the Database ... and that it is
  available under this License." Example: "Contains information from DATABASE NAME, which is made available here under
  the Open Database License (ODbL)."
- 4.4(a): "Any Derivative Database that You Publicly Use must be only under the terms of: i. This License; ii. A later
  version ...; or iii. A compatible license." 4.4(d): "You must not add Contents to Derivative Databases under Section
  4.4 a that are incompatible with the rights granted under this License."
- 4.5(a): "You are not required to license Collective Databases under this License if You incorporate this Database or
  a Derivative Database in the collection, but this License still applies to this Database or a Derivative Database as
  a part of the Collective Database".
- 4.6: "If You Publicly Use a Derivative Database or a Produced Work from a Derivative Database, You must also offer to
  recipients of the Derivative Database or Produced Work a copy in a machine readable form of: a. The entire Derivative
  Database; or b. ..." and "free of charge if distributed over the internet."
- 4.7(b) parallel distribution: a restricted copy only if an unrestricted copy is "available without additional fee"
  and "at least as accessible to the recipient as a practical matter as the Restricted Database". 4.8: "You may not
  sublicense the Database." and "You may not impose any further restrictions on the exercise of the rights granted or
  affirmed under this License."
- 5.1(c): "the author may retain their moral rights over certain aspects of the Database." DEDUCED: correct
  attribution reduces but does not exclude moral-rights questions in such jurisdictions; not analysed further.
- Database Contents License (DbCL) 1.0, https://opendatacommons.org/licenses/dbcl/1-0/: 2.1 grants "a worldwide,
  royalty-free, non-exclusive, perpetual, irrevocable copyright license to do any act that is restricted by copyright
  over anything within the Contents"; 2.2 "You must comply with the ODbL."; 2.3 "This license does not cover any
  Database Rights, Database copyright, or contract over the Contents as part of the Database."
- OSMF Collective Database guideline (oldid 3980): "Two data sets need not be physically separated to qualify as
  'independent' for purposes of the definition of a Collective Database." and the reference definition ("by a database
  key or any other method of identifying a specific OSM or non-OSM element that may be used with a database join").
- OSMF Attribution Guideline (oldid 14786): "Attribution must be to “OpenStreetMap”."; ODbL availability "may be done
  by making the text “OpenStreetMap” a link to openstreetmap.org/copyright"; "The historical forms of attribution “©
  OpenStreetMap contributors” or “© OpenStreetMap” are acceptable."; Databases: "You must include attribution to
  OpenStreetMap and either the text of the ODbL or a link to it as part of the database, derivative database, or
  database as part of a collective database." and "You must include the notices in a location (such as a relevant
  directory) where users would be likely to look for it, such as a readme file, or within the data or metadata.";
  games: "attribution can be provided either by a splash screen on application startup, in the game view, during
  gameplay, on the credits page, in the menu, or in another suitable location. Detailed information must be provided in
  a suitable location if the initial attribution does not provide detailed information."
- Overture (https://docs.overturemaps.org/attribution/): Base, Buildings, Divisions, Transportation: "License for theme:
  ODbL" with "© OpenStreetMap contributors. Available under the Open Database License." plus per-theme source lines
  (Transportation: "Data from TomTom." without a licence on that line: a source-level evidence gap for the pinned
  release).
- OSMF Substantial guideline (oldid 5296): safe harbour for one-off extracts of "Less than 100 Features" or "an area of
  up to 1,000 inhabitants". Whether a given place falls inside it is NOT established here (population and one-off facts
  not recorded); under the owner's rule it does not change any release decision.
- Precedent: within the sources searched (ODbL text, endorsed OSMF guideline pages, Attribution Guideline; not mailing
  lists, LWG minutes or court databases), no statement on 3D meshes, game levels or offers for them was found.

Why the rule is legally conservative (DEDUCED, not legal advice): if a file that is really a Produced Work is released
under ODbL with the database notices and the full offer, the 4.3 notice and 4.6 offer duties are still met (the ODbL
notices name OpenStreetMap and the licence, and the offer is made). If a file that is really a database had been called
a Produced Work, 4.4 would be breached. Over-inclusion costs openness of our own geometry, which the owner accepted;
under-inclusion risks breach. The residual risks are therefore: incomplete lineage (an OSM-influenced file outside the
layer); an offer that misses part of the database (lineage labels do not define database membership: a non-OSM table
joined downstream is part of the database even though its own file has no OSM lineage; section 4); an input whose
terms cannot sit inside ODbL (4.4(d)); a missing or late offer; and notices that recipients do not actually see. The
design targets exactly those. CC BY 3.0 Unported s.4(b) (re-read): when distributing the Work or Collections "You
must ... keep intact all copyright notices for the Work and provide, reasonable to the medium or means You are
utilizing" the author and attribution details (relevant to 6.6).

## 3. Inventory: OSM-derived content per output artifact class

Scope: the Fells Point place (region `compiler/real/regions/fellspoint_place3_pier1.json`, input `osm`, source
`org.osm.overpass`), one compiled release (ATTR-3 recompile) and one BeamNG level build of it, both in the private
data directory (`<data>`). Read-only code and data inventory by an ODBL-1 subagent, 2026-12-09. Counts are
LOCAL-MEASURED in that release; code references are LOCAL-MEASURED. Bergen and Rotterdam are comparisons only (3.5),
not part of the Fells Point inventory. Overture:
no adapter and no registry record exist (LOCAL-MEASURED), so nothing Overture-derived is in any output today.

**3.1 What the compiler reads from OSM (LOCAL-MEASURED).**
- Loader `compiler/real/sources_no.py:215-274`: buildings, coastline, water (natural=water), highways. Keys
  `way/<id>`, `relation/<id>`; all tags held in memory.
- Roads (`compiler/real/scene_osm.py`): class from highway/area/bridge/tunnel/covered/layer/location/indoor/surface
  (:296-319); width ladder width tag, then lanes plus parking:*, then a class default (:101-119); tags copied into
  features (`OSM_KEEP`, :60): highway, name, surface, width, lanes, oneway, service, parking:both, parking:lane:both,
  ref; centerlines as separate line features (:393-428).
- Buildings: footprint plus building/layer/location filters (`scene_no.py:748-763`); height ladder
  (`scene_osm.py:437-458`); tags copied (:498-500): building, height, building:levels, name, roof:shape,
  addr:housenumber, addr:street.
- Water: coastline to sea polygon, all coastline way ids joined into attribute `coastline_ways` (`scene_no.py:997`);
  water polygons with the `water` tag (:769-770, :1010).
- Kerbs: highway=crossing, kerb, barrier=kerb nodes (`kerb_osm.py:110-121`), keys `way/<id>#rampN`.
- Piers: man_made=pier polygons or width on a line (`shore_surface.py:41-75`); bridges (:78-90).
- Direct OSM readers outside the compile (`tools/beamng/place_evidence.py`): `facades()` loads the OSM extract with
  `load_osm` and reads building:levels, building:material, building:colour (:330-361); `trees()` reads the OSM JSON
  directly and selects natural=tree nodes (:462-470). Their outputs (facade observations, tree evidence) feed the level
  build. Any later tool that opens the OSM extract is a reader in the same sense.
- Not used for Fells Point: furniture, markings, `osm_width`, bridge:structure, roof detail (see 3.5). No reader uses
  landuse.

**3.2 Per artifact.**

| Artifact class | File | OSM-derived content | OSM ids / tags kept? | Evidence |
|---|---|---|---|---|
| Compiled release | features.arrow | 2,120 of 2,947 rows have OSM as main source (building 1,179, footway 367, kerb 286, centerline 164, road 122, water 1, bank_wall 1); footprint and centerline geometry is OSM | Yes: `external_keys` [["org.osm.overpass","way/<id>"]]; attributes osm_building, addr, name, highway, surface, lanes, `coastline_ways`, width_rule, z_rule | `product_formats.py:47-54`, `products.py:50`, `scene_osm.py:370,415,498` |
| Compiled release | visual.glb | one node per feature, OSM geometry | Yes: `extras.source`, `extras.key` on 2,120 nodes (node names are opaque ids) | `products_real.py:104-107` |
| Compiled release | collision.o3col | OSM-shaped geometry; class and physics material only | No (byte scan: no `way/`, no `org.osm`) | `products_real.py:143-146` |
| Compiled release | provenance.json | per observation source_id, external_key, terms, steps | Yes | `products.py:159-182` |
| Compiled release | ledger.json | identity aliases (source_id, key) | Yes (2,071 `way/` hits) | `identity.py:47` |
| Compiled release | instances.arrow | lidar trees and poles, moved off OSM carriageways; poles turned into streetlights by OSM roads | No keys in columns; values OSM-influenced | `instances.py:256-262,331-338,571,650-654` |
| Compiled release | ownership.json, materials.json, assets.glb | none found by scan | No (0 hits); lineage not yet traced (ownership is computed from the fused scene: DEDUCED) | scan |
| Release manifest | manifest.json | scene report: height/width rung counts, accepted/rejected pier keys, OSM vintage, terms_used incl. `org.osm@1` | Pier way ids (14) | `pipeline_real.py:487-489`, `shore_surface.py:208` |
| Release manifest | attribution manifest / NOTICE (`compiler attribution`) | credits from terms_used and facts | Licence ids only | `attribution.py:543-545` |
| Level package | DAE tiles, items, materials, info.json, preview jpg | geometry and road/roof look derived from OSM (road look reads osm_surface/osm_highway, roofs read osm_building) | No ids or tags (0 hits); tiles merged per tile and material, ids `g{k}`; persistentIds uuid5 of tile/material names | `dae.py:88`, `level.py:54`, `road.py:49,154`, `roof_elements.py:425` |
| Build report | build_report.json | facade facts, waterfront section, furniture objects | Yes: `ids: ["osm:way/<id>"]` (98 in facades), waterfront 58 way + 51 node ids, furniture OSM keys | `facade.py:1941-1944`, `waterfront.py:238-249`, `furniture.py:483,499,620,684` |
| Instruction / fact files (today's precursors of phase 3) | facade_layouts.json | per-building layout records; `observed` carries the same OSM ids | Yes (98) | `facade.py:2373-2375`, `build.py:567-570` |
| Instruction / fact files | facade observations (`tools/beamng/place_evidence.py facades`) | OSM building:levels to floors, building:material/colour to wall, matched by OSM key; merged with City of Baltimore (CC BY 3.0), Maryland CAMA and Mapillary facts (PRIVATE) | Yes | `place_evidence.py:131,269,345,361` |
| Instruction / fact files | tree evidence (`place_evidence.py trees`) | a lidar tree is CONFIRMED only with an OSM natural=tree node within 3 m; `--drop-trees unconfirmed` removes the rest from the level | node ids stored | `place_evidence.py:470-491`, `build.py:159` |
| Instruction / fact files | route.json (level) and `compiler/adapters/beamng/routes/fellspoint_*.json` (in this public repo) | the route's OSM way keys | 18 way ids | `route.py:56-61,115` |
| Derived measurement inputs | kerb_obs.json | curb edges measured along OSM road axes | no ids recorded (DEDUCED from code) | `places/kerb_measure.py:239,327` |
| Repository | code, tests, docs | small real fixtures `compiler/tests/fixtures_brg1/real_*.json` (a handful of NVDB and OSM/AHN facts, per docs/DATA_LICENSING.md); route specs above | a few ids | docs/DATA_LICENSING.md |

**3.3 Where origins mix (LOCAL-MEASURED unless marked).**
- Building height: lidar p70, then OSM height tag, then levels x storey, then a default by OSM building type
  (`scene_osm.py:437-458`); recorded per feature in `z_rule`. Data: lidar 1,165, default 13, levels 1. The lidar value
  is measured inside the OSM footprint; the default depends on the OSM building tag (DEDUCED).
- Road width: lidar kerb measurement first, else the tag ladder (`scene_osm.py:340-351`); `width_evidence`,
  `width_rule`. Data: LIDAR_KERB 64, OSM_TAG 2, INFERRED 256. The kerb measurement itself runs along OSM axes, so even
  the lidar rung depends on OSM (DEDUCED).
- Piers: OSM polygons accepted against lidar shore observations, then merged into terrain (`shore_surface.py:188-199`).
- Terrain tiles: DEM main source, OSM listed as contributor (`scene_no.py:1224,1234-1236`); 40 terrain tiles carry
  `org.osm@1` terms.
- Trees/poles (Fells): lidar-only provenance, but positions and classes changed using OSM carriageways
  (`instances.py:256-262,331-338`). **Taint gap: 787 features are influenced by OSM but carry no OSM terms.**
- Facade facts: OSM tags win, CAMA fills gaps, city and Mapillary facts merge per building (`place_evidence.py:269`).

**3.4 Existing source tagging.** Each observation carries `source_id` and `terms` (`observations.py:62-88`);
`combine_prov` merges contributor terms (`scene.py:139-148`); the terms gate records `terms_used` and fails closed
(`terms.py:211-223`). From provenance.json a gate can list 2,160 OSM-termed features today (2,120 main source plus 40
terrain tiles). Not covered: build report, facade layouts, route, evidence files, and OSM influence on lidar items
(3.3). An OSM-free variant exists only for Rotterdam (`rotterdam_slice1_int3_osmfree.json`); the generic profile used
by Fells Point cannot run without OSM (`scene_osm.py:226`).

**3.5 Comparison only, not part of the Fells Point decision (LOCAL-MEASURED in code).** Bergen and Rotterdam builds use
further OSM readers: furniture (`assets/furniture.py:110-169`: natural=tree, street_lamp, bench, traffic_sign, poles,
species/genus/leaf/height/crown tags; key preference BGT, then OSM node, then lidar, `instances.py:497-645`), lane
markings (Rotterdam, `markings/release.py:580-627`), `osm_width` (Norway, `corridor/width.py:34`), bridge:structure
(Bergen, `bridges/structure_type.py:43`). Bergen buildings come from OSM. Each region needs its own inventory before a
release; the rule in section 6 applies unchanged, the inputs and rights decisions differ (NVDB is NLOD 2.0, excluded
from public builds for now).

## 4. Database snapshots, share-alike scope and the full-copy offer

Two records, kept apart on purpose:
- **Label** (owner rule, release treatment): a released file is `ODBL` if OSM or an Overture ODbL theme is in its
  lineage (6.1). Labels decide the licence statement on files. Labels do not define the database.
- **Snapshot membership** (what the Derivative Database is): each stage that builds a database writes a snapshot
  declaration: snapshot id, every member file, every incorporated constituent (including non-OSM tables it joined,
  e.g. lidar vegetation candidates, kerb observations, facade observations), required sidecars, schema, relations,
  CRS, and the upstream snapshots it was built from. G2's input mediation makes omission detectable: every file a
  snapshot writer read must be a member, a constituent or a declared upstream snapshot.

Snapshots of the first (Fells Point) release, by construction of section 3 (DEDUCED; implementation confirms):
| Snapshot | Built by | Members and constituents |
|---|---|---|
| S_osm | acquisition + canonicaliser | curated OSM extract (the exact file the build consumes, 6.9) |
| S_scene | scene compile | features.arrow, provenance.json, ledger.json, ownership.json, instances.arrow, visual.glb, collision.o3col, manifest scene payloads; constituents: DEM crop, lidar surface, vegetation candidates, kerb_obs, shore_obs (USGS-derived, joined) |
| S_facts | `place_evidence.py facades()` / `trees()` | facade observations, tree evidence (OSM-sourced facts only; PRIVATE/uncleared sources excluded by rebuild, 6.6) |
| S_level | BeamNG adapter | DAE tiles, items, materials JSON, `info.json`, preview image, route.json, facade_layouts.json, build-report fact sections; constituents: CC0 textures it references (by id; bytes carried as SEPARATE files in the level archive and included in the offer) |

Binding: every public surface records `uses` (snapshots it was made from) and `conveys` (snapshots it contains a copy
of). The level archive conveys S_level and uses S_scene, S_facts, S_osm; a gallery image uses S_level.

**Scope of share-alike and of the offer.** The Derivative Database offered under 4.6(a) is `D` = the union of every
snapshot that any public surface uses or conveys, each **in full**: all members, all constituents (even if
independently produced and separately licensed in the archive), required sidecars, schema description, relation
description and CRS metadata, with the notices of every constituent. Outside the offer, and why: compiler code (ODbL
2.3(a) "computer programs used in the making"); build logs, timing and caches (not database contents; not published);
PRIVATE and uncleared inputs (not used in a public build at all, 6.6); the raw Overpass response (the curated extract is
what is consumed and shipped; removed fields listed). A non-OSM constituent appears in the offer as part of `D` under
its own terms (ODbL 2.4) and may also appear in the level archive as a SEPARATE file; same bytes, same own licence.

**How a recipient can tell.** The offer README lists each snapshot, its members and constituents, the licence of each
(ODbL for the database; DbCL for project-owned contents; own terms for third-party contents), and the exclusions above
with their reasons. The level archive README lists which files are members of which snapshot and which files are
SEPARATE, with licences, and the offer URL.

## 5. Labels and the Fells Point consequence
- `ODBL`: lineage contains OSM/Overture-ODbL (6.1).
- `SEPARATE`: produced by a sandboxed stage whose inputs are all clean (no OSM in their own recorded lineage), 6.3.
- `DOC`: produced by the notice generator, which reads only inventory metadata, licence texts and rights decisions
  (no data files); README, NOTICE, LICENSE copies, companion notices.
- Every other output is `ODBL` (default). This removes the conflict between "iff" and the default in round 3.

| File or file set | Label | Snapshot |
|---|---|---|
| features.arrow, provenance.json, ledger.json, ownership.json, instances.arrow, visual.glb, collision.o3col | ODBL | S_scene |
| facade observations, tree evidence | ODBL | S_facts |
| level DAE tiles, items, materials JSON, info.json, preview image, route.json, facade_layouts.json, build-report fact sections | ODBL | S_level |
| curated OSM extract | ODBL | S_osm |
| terrain as built today (40 tiles altered by OSM) | ODBL | S_scene (an OSM-free base terrain built in the sandbox would be SEPARATE, optional) |
| CC0 textures, unchanged | SEPARATE | constituent of S_level by reference |
| USGS-only rasters (if shipped) | SEPARATE | constituents of S_scene |
| README, NOTICE, LICENSE, companion notices | DOC | n/a |
| City of Baltimore, Maryland CAMA, Mapillary facts and anything built from them | not used; rebuild without them | n/a |

## 6. Design

### 6.1 Invariants
- I1 Label: as section 5.
- I2 Separation: SEPARATE files come from sandboxed stages with clean inputs and are byte-identical across the
  ablation runs (6.3).
- I3 Admissibility: every input of a public build has a rights decision allowing its exact use and destinations (6.6).
- I4 Completeness: the offer contains `D` in full (section 4); every public surface's `uses`/`conveys` snapshots are in
  `D` at the digests recorded.
- I5 Authorization: nothing is exposed unless its exact bytes are listed in an approved candidate `R` and the
  transaction step allowing it has passed (6.5).
- I6 Notices: every enabled surface delivers the required notices to recipients, proven on the delivered bytes (6.8).

### 6.2 Inventory and input mediation (single authority)
Every stage (not only sandboxed ones) runs through one runner that copies its declared inputs, by content digest, into
a fresh working directory and gives the stage no other readable data (default deny: the data directory, release
directories and caches are not mounted; file descriptors are not inherited). The runner writes a stage manifest:
inputs (digests), outputs (digests), environment, code digest. Caches are content-addressed and each cache entry carries
the lineage of what produced it; a cache hit inherits that lineage. `inventory.json` (detached; never inside an archive)
is assembled from stage manifests and snapshot declarations.

### 6.3 Separation (sandbox plus ablation)
- SEPARATE stages: the runner additionally checks that every input is clean, i.e. its own recorded lineage (stage
  manifests or acquisition sidecar) contains no OSM. Already-derived data declared clean without such a record is not
  clean.
- Ablation (G3): first two baseline builds must be byte-identical (determinism); then rebuilds with perturbed OSM
  extracts (delete all buildings; all highways; all natural=tree nodes; drop building:levels/material/colour; delete
  piers and water), caches disabled. Each perturbation must change at least one ODBL output that depends on the branch
  it targets (proves the branch ran); every SEPARATE file must stay byte-identical.

### 6.4 Digest graph (acyclic)
- Level 0: file bytes, sha256 each.
- Level 1: per snapshot a snapshot manifest (members, constituents, sidecars, their sha256; it never lists itself);
  `S_i` = sha256 of that manifest.
- Level 2: offer manifest (snapshot manifests' digests plus sha256 of the offer DOC files; never lists itself); `D` =
  sha256 of the offer manifest. The offer archive (deterministic zip: fixed order, fixed timestamps) holds members,
  snapshot manifests, offer manifest and DOC files; `A_offer` = sha256 of the archive bytes.
- Level 3: the release candidate manifest (detached): `DBID`, `D`, `A_offer`, `A_level`, and every other first-party
  public object (image, page text block for a controlled page) with its sha256 and exact destination URL; rights
  decision ids. `R` = sha256 of it. Approvals are separate records naming `R`.
- No file contains `S_i`, `D`, `A_*` or `R`. Files may contain `DBID` and the offer URL, which are fixed before the build
  (`<OFFER_BASE>/odbl/<place>/<DBID>/`).
- Changes: any byte change in a snapshot member (including `info.json` text or N3 metadata) changes `S_i`, `D`,
  `A_offer` and `R`. Any change to the offer archive after the offer is exposed requires a new `DBID` (write-once
  path). A change only to a non-snapshot DOC file of the level archive or to a page caption changes `R` only.

### 6.5 Publication transaction
Objects are published from an immutable, content-addressed private staging store. A journal (append-only, per `DBID`)
records intent and result of each step.
1. P0 Validate: G1-G10 on staged bytes (G6 recipient checks on a private test delivery of the same bytes).
2. P1 Approve: owner record naming `R` and the destinations.
3. P2 Authorise offer: precondition approval matches `R`; acquire the publisher lock for `DBID` (conditional create of
   a lock object at the destination; a second publisher fails); journal intent.
4. P3 Expose offer: conditional create (write-once / if-none-match). Journal result.
5. P4 Verify offer: fetch as a recipient (no credentials, following redirects); final bytes must equal `A_offer`,
   whatever the final URL.
6. P5 For each dependent surface in a fixed order (level archive, then images, then pages): re-verify the offer (fresh
   fetch) and approval scope; journal intent; conditional create; journal result; fetch as a recipient and compare
   digests; on mismatch remove the object (or mark it withdrawn where the channel does not allow deletion) and stop.
7. Crash recovery: on resume, for each journal intent without a result, reconcile the remote state: absent -> retry;
   present with the staged digest -> record success; present with a different digest -> stop, incident, no further
   exposure. Approval and offer availability are re-verified before any further step.
8. Offer loss after publication: monitoring (6.10) detects; new dependent publication is suspended at once; restore
   from a copy within 7 days (project policy); otherwise withdraw dependent surfaces we control. Recipients who already
   hold copies keep them (legal duration question Q3).

### 6.6 Rights decisions per exact material and use
Record: material (input file sha256, or edition plus digest list), content used (fields/facts), operation (copy,
join, derive, render), destinations (offer constituent, level archive, image, page, channel), status (CONDITIONAL until
evidence recorded, then CLEARED or REFUSED), evidence (licence text digest, page/PDF), waivers or permissions with their
scope, obligations. Each obligation has a fulfilment check type: `text_at_surface` (exact text verified on the delivered
surface by G6), `licence_copy_delivered` (licence text present in the delivered archive), `no_restriction` (channel
terms recorded and no technical or contractual restriction, ODbL 4.7/4.8 and e.g. CC BY 3.0 s.4(a)), `flow_down` (terms
binding onward recipients delivered with the copy), `other` (manual, with evidence). G4 checks every obligation against
the delivered or publicly fetched bytes. A CLEARED decision cannot supply rights the evidence does not show.

Interim decisions (owner confirms; incompatibility UNPROVEN in every non-cleared case):
| Material | Status | Open point |
|---|---|---|
| OSM curated extract | CLEARED (ODbL) | none |
| USGS 3DEP DEM and lidar tiles (Fells Point) | CONDITIONAL | close registry caveat USGS_PD_UNVERIFIED |
| CC0 textures (Poly Haven, ambientCG) | CLEARED | none |
| CC BY 4.0, CDLA Permissive 2.0 sources (future) | CONDITIONAL per source | evidence per exact product and use |
| City of Baltimore real property (CC BY 3.0 Unported) | REFUSED for public builds | separate factual use from reuse of protected material; s.4(a) "applies to the Work as incorporated in a Collection", s.4(b) credit duties |
| NVDB (NLOD 2.0) | REFUSED for public builds (decision Z: UNRESOLVED) | database reuse vs individual contents vs relicensing; s.9 list non-exhaustive |
| Copernicus DEM GLO-30 / GLO-90 | REFUSED for public builds | per edition: does the artifact distribute or communicate modified DEM; how Article 6 duties incl. 6(e) would be fulfilled; GLO-90 text exists (ESA), product pinning open |
| Overture ODbL themes (future) | CONDITIONAL | pin theme and release; preserve source notices and links; the TomTom credit is neither a grant nor evidence of incompatibility |
| Mapillary facts, Maryland CAMA facts | REFUSED (PRIVATE) | none |
Rule: a REFUSED or CONDITIONAL input that influenced a build is not removed afterwards; the release is rebuilt without
it.

### 6.7 Grants by content class
| Content class | Grant | Notes |
|---|---|---|
| The databases in `D` (structure, selection, arrangement, database right) | ODbL 1.0 | upstream OSM database stays under ODbL; we cannot sublicense it (4.8) |
| Project-owned copyright in contents of `D` (meshes, layouts, preview images, level files we authored) | DbCL 1.0 | DbCL 2.2: "You must comply with the ODbL"; 2.3: does not cover database rights or copyright; covers only copyright the project owns |
| Third-party contents in `D` (OSM elements, USGS-derived values, CC0 textures referenced) | their own terms (ODbL 2.4) | listed per constituent in the offer README |
| SEPARATE files in the level archive | their own terms | listed in the archive README |
| DOC files | CC0 1.0 (proposed, O2) | licence texts themselves keep their publishers' terms |
| Compiler code | MIT (repository) | not in the archives |
Neither ODbL nor DbCL clears privacy or other rights in contents (ODbL 2.4). Every first-party image or file published
is a member of a snapshot in `D`, so no first-party work is published outside these grants.

### 6.8 Notices and recipient-visible proof
Texts are generated from the snapshot bindings and the rights decisions (not hand-written):
- N1 (menu, viewer, captions): `Map data from OpenStreetMap (https://www.openstreetmap.org/copyright), © OpenStreetMap
  contributors, available under the Open Database License (ODbL) 1.0 (https://opendatacommons.org/licenses/odbl/1-0/).
  Database of this world: <OFFER_URL>` plus, when an Overture theme is in `uses`, the theme credit lines of the pinned
  release.
- N2 (offer README, level archive README): database name and `DBID`, the upstream list from `uses`, the grants of 6.7,
  per-constituent licences and notices, exclusions with reasons, offer URL.
- N3 (inside snapshot files where the format has a metadata slot) and companion notices for formats without one.
Checks:
- Preservation: every notice line required by an input (from its rights decision obligations and its acquisition
  sidecar, an independent source from the generator) appears verbatim in the delivered notice for every surface that
  uses that input.
- Recipient view, per enabled surface, from the public delivery path (P4/P5 fetches; for P0, a private delivery of the
  identical bytes): BeamNG level menu (screenshot of the installed downloaded archive; text read back and compared, so
  clipping fails); level archive listing (README/LICENSE at root); gallery or page (rendered page fetched as a visitor;
  caption adjacent to the image); viewer if enabled (start-up screenshot; licence reachable when collapsed); offer
  (fetched archive README and LICENSE). Evidence records name `R`; a change of bytes or delivery path requires a new
  record. Bare downloads of single snapshot files are not offered.
- Activation conditions: video (OSMF guideline: corner credit when the map is a major component, end credits or
  description otherwise) and any restrictive channel (4.7(b): the same database unrestricted, free, at least as
  accessible; verified by accessing it as a recipient through that channel) must be designed before use.

### 6.9 Pinned OSM input and privacy
- `OSM_BASE.json`: source type (`overpass_snapshot` or `planet_extract`), endpoint or planet file and md5, exact query,
  bbox, `timestamp_osm_base`, raw response sha256 (recorded at acquisition in an exclusive-create sidecar, the trusted
  baseline), curated extract sha256, canonicalisation version, removed fields.
- The canonicaliser runs first; **the build consumes the curated extract**, not the raw response, so `S_osm` is exactly
  what was used. Canonicalisation v1: elements sorted by (type, id); keep type, id, version if present, tags (keys
  sorted), geometry or member references as required by the query's output mode (`out body geom` needs way node
  coordinates); numbers as the exact decimal strings of the response (decimal parser, never binary floats); remove user,
  uid, changeset, timestamp; canonical JSON (sorted keys, no insignificant whitespace, UTF-8, LF).
- Partial responses are rejected: an Overpass `remark` reporting an error or timeout, a missing `osm3s` block, or a
  vintage differing from the sidecar.
- Overpass vs planet: a planet file does not reproduce an Overpass answer; Overpass `[date:]` replay is UNPROVEN (E3).
- Privacy policy, applied to S_osm, every snapshot, provenance, reports and publications: no user/uid/changeset;
  `name` and `addr:*` per owner choice O4, subject to any applicable privacy obligation.

### 6.10 Offer retention (project policy; legal duration is Q3)
Write-once offer path; archive mirror; private copy; named maintainer (O1) runs a recipient fetch and digest check at
least monthly while any dependent surface is public; loss response in 6.5 step 8.

### 6.11 Optional Produced Work note
A raster or video preview may be treated as a Produced Work (4.3 notice and 4.6 offer, not ODbL itself) only after a
lawyer advises so (Q5); until then it is ODBL and a member of S_level.

### 6.12 Phase 3
Instruction files follow the same rule: snapshot declarations, `uses`/`conveys` bindings and a full offer. Whether an
instruction set is itself a complete copy of its snapshots is UNPROVEN until shown by G5 on real instruction files.
Actors for counsel: Q4.

## 7. Owner decisions and legal questions

Owner:
- O1 Offer host, archive mirror, the release destinations, the named maintainer, and who may suspend or withdraw
  publications.
- O2 Grants of 6.7: ODbL for databases, DbCL for project-owned copyright in contents, CC0 for DOC files (proposed), own
  terms kept for third-party contents and SEPARATE files.
- O3 Select among inputs whose rights decisions are CLEARED; exclude the rest (6.6 table).
- O4 Mandatory: uncleared and PRIVATE inputs are excluded (not a choice). Owner choice: keep or drop `name` and `addr:*`
  (proposed drop), subject to any applicable privacy obligation.
- O5 Counsel before the first public release: pending owner decision.
Separate authorizations: OSMF LWG contact; network replay E3.

Legal (each needs the exact artifact and data flow):
- Q1 Are the SEPARATE files (CC0 textures, USGS-only rasters) independent of `D` when the level reads them by asset id or
  the scene joins their values? Material: it decides whether their own licence or ODbL governs them as part of `D`; the
  offer includes them in full either way (section 4).
- Q2 Per product and use: CC BY 3.0 (Baltimore facts), NLOD 2.0 (NVDB), Copernicus GLO-30/GLO-90 Article 6, Overture
  source notices including the TomTom line, and the terms of any distribution channel.
- Q3 Legal duration of the 4.6 offer, including after first-party withdrawal while recipients retain copies.
- Q4 Phase 3 data flows: (a) we convey instruction files; (b) we or a host we direct serve results from a reader, with or
  without transfer of copies; (c) a controlled rebuild we direct for others; (d) a recipient's private rebuild creating a
  database, a Produced Work or both; (e) an independent host or viewer serving our files; (f) a later distributor.
- Q5 Treatment of the actual published previews and images (Produced Work or database contents), as it affects notices,
  the offer and copyright in them; not used as a labelling algorithm.

## 8. Gates (10)
Each gate: check; invalid fixtures that must fail; remaining false pass after the fix (honest residual).

| Gate | Check (fixed) | Invalid fixtures | Remaining false pass |
|---|---|---|---|
| G1 Archive sets | per archive (offer, level) and per other public object, an expected member set from the snapshot manifests and DOC list; paths normalised (Unicode NFC, case-folded, no `.`/`..`, no duplicates); digests compared per member | extra member; missing member; nested-archive omission; same-path substitution; duplicate path differing only in case | a member that is correct by digest but belongs to a snapshot that is itself incomplete (caught by G5) |
| G2 Lineage and mediation | labels recomputed from stage manifests under default-deny mediation; cache hits inherit lineage | facade layouts labelled SEPARATE; a stage reading an undeclared file (must error); a cached input whose lineage was dropped | a stage that derives OSM-dependent data from a declared input whose own record is wrong at acquisition (G9 trusted baseline narrows it) |
| G3 Separation | sandbox for SEPARATE stages; clean-input check; deterministic baselines; ablation with branch-exercise proof | sandboxed stage opening the OSM extract; trees moved by roads labelled SEPARATE; derived data declared clean without record; inherited file handle; shared cache; a perturbation that changes no ODBL output (coverage failure) | an OSM dependency through a branch none of the perturbations reaches; mitigated by the branch-exercise rule per reader in 3.1 |
| G4 Rights | every input digest has a decision covering its content, operation and every destination; status CLEARED; obligations verified on delivered bytes by type | CC BY 3.0 input; PRIVATE fact; decision for another digest; expired; YES with an out-of-scope waiver; unmet `no_restriction` duty on a restrictive channel; obligation text only in a build file | a decision whose evidence is itself wrong (human review of evidence) |
| G5 Completeness and readability | offer = `D` in full per section 4; every surface's `uses`/`conveys` digests in `D`; every file read by a snapshot writer accounted for; per-format readers in a clean environment: Arrow (pyarrow), JSON (parser plus schema), glTF (glTF 2.0 parser, validator if available), DAE (XML parse, COLLADA 1.4 structure), o3col (project reader), images (decoder); relations resolve (ids across features, provenance, ledger incl. aliases and rejected features, ownership, instances, facts, level items) | offer missing a snapshot but self-consistent; snapshot omitted from both inventory and offer (caught by mediation records); stale snapshot digest; a clean constituent omitted; dangling id | reader availability (no installs authorised now): a format without a reader is a gate failure, not a pass |
| G6 Notices | preservation against input notices; recipient-view evidence per enabled surface from the delivery path, text read back | correct string clipped in the menu; caption stripped by the gallery; upstream notice omitted by both inventory and generator (caught by the sidecar source); companion notice missing after host extraction | appearance on a recipient setup that differs from the test setup (screen size, language); mitigated by testing the default configuration |
| G7 Digests | digest graph rebuilt from manifests: acyclic, no manifest lists itself or a descendant; no file contains `S_i`/`D`/`A_*`/`R`; all digests recompute at gate time and at every publish step | self-inclusion; post-validation mutation; `info.json` change with unchanged `D` claimed; DOC-only change producing a new `D` | none known beyond hash collision |
| G8 Transaction | P0-P5 preconditions enforced by the publisher before exposure; conditional create; lock; journal reconciliation; recipient fetch compares final bytes | dependent surface before offer verified (publisher refuses); crash after remote create before journal (reconciled); concurrent publisher (lock refuses); stale offer on resume (re-verify fails); redirect serving other bytes (digest fails) | destinations without conditional create or deletion; such channels are not used until handled (O1) |
| G9 Pinning and privacy | curated extract re-derived from the raw baseline and compared; vintage and completeness checks; schema-aware scan of all snapshot formats for meta fields and policy tags | extract with `user`; `addr:street` in features when dropped; raw digest mismatch; vintage mismatch; partial response with `remark`; metadata nested in glTF extras; coordinates re-serialised through floats | raw baseline wrong at acquisition (exclusive-create sidecar written by the acquirer is the only trust anchor) |
| G10 Repository | for each repository publication candidate (the change set to be pushed), every data-like file, doc image and generated artifact is in a repository data register with source, extraction event (place, date, count) and licence; register items with OSM carry an ODbL notice and, being in the repository, are their own full copy | new fixture with OSM tags unregistered; generated doc image from a release unregistered; route spec with way ids unregistered | a manually authored file containing OSM-derived values without ids or tags and not registered: residual, mitigated by a review checklist; repeated extractions are tracked in the register, the substantiality judgement stays with counsel if ever needed |

## 9. Experiments
- E1 Determinism baseline plus ablation rebuild of Fells Point (6.3); output: the labelled file list and branch
  coverage. UNPROVEN until run.
- E2 Recipient-view evidence for the first release surfaces (BeamNG menu from the downloaded archive, archive listings,
  any page). UNPROVEN until run.
- E3 (needs network authorization) Overpass `[date:]` replay of the pinned query, canonicalised per 6.9; a mismatch
  leaves the shipped curated extract as the evidence.
- E4 Clean-consumer readability of `D` with the per-format readers of G5. UNPROVEN until run.
- E5 Publication dry run against a test destination with injected crashes at each step (G8). UNPROVEN until run.

## 10. Failure cases and where they are caught
Missed OSM influence (G2 mediation, G3); in-memory or cached leak (process sandbox, cache lineage, G3); incomplete
offer or joined constituent missing (G5); inadmissible or private input (G4, rebuild rule); obligation printed but not
delivered (G4/G6 on delivered bytes); stale preview or post-gate edit (G7); exposure before validation, crash,
concurrency, redirects (G8); offer loss (6.5 step 8, 6.10); notice clipping or stripping (G6); personal data (G9); OSM
data in the code repository (G10); restrictive channel (activation condition, G4 `no_restriction`).

## 11. Evidence index
Primary texts re-read 2026-12-09: ODbL 1.0 (https://opendatacommons.org/licenses/odbl/1-0/); DbCL 1.0
(https://opendatacommons.org/licenses/dbcl/1-0/); CC BY 3.0 Unported legal code; NLOD 2.0; Copernicus WorldDEM-30
licence PDF (Article 6(e)); OSMF guidelines (Collective Database oldid 3980, Produced Work 3984, Regional Cuts 3986,
Horizontal Layers 3982, Substantial 5296, Geocoding 4907, Trivial Transformations 3990, Attribution 14786);
openstreetmap.org/copyright; Overture attribution page; planet.openstreetmap.org/pbf/; Overpass QL wiki. Not re-read by
me: the ESA GLO-90 licence PDF (cited by reviews r3 and codex-r2 D6 and the registry). Full guideline quotes:
DESIGN_v2_superseded.md section 2. Repository: reviews/ODBL-1-REVIEW-codex.md, -r2.md, -r3.md;
requirements/USER_DIRECTIVE_2026-12-09_maps_sources.md items 3-4; DECISIONS.md X, Z; docs/LICENSING_Q_NARROWED.md;
compiler/terms/registry.json; compiler/attribution.py; tools/beamng/place_evidence.py; section 3 references.
