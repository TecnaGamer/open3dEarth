# ODBL-1: ODbL packaging design for released worlds (round 3 redesign)

TASK ODBL-1, designer round 3 (Claude Opus, 2026-12-09). This is a REDESIGN, not a patch. Previous version:
research/places/odbl1/DESIGN_v2_superseded.md (kept for the review trail). Reviews: reviews/ODBL-1-REVIEW-codex.md
(round 1) and reviews/ODBL-1-REVIEW-codex-r2.md (round 2), both CHANGES-REQUIRED. **Not legal advice.** Labels
(AGENTS.md): PUBLISHED (primary text re-read 2026-12-09, verbatim unless marked paraphrase), LOCAL-MEASURED, DEDUCED,
UNPROVEN, HYPOTHESIS.

**Owner decision (2026-12-09, relayed by the coordinator): "License everything OSM-derived as ODbL".** It is not yet in
requirements/ or DECISIONS.md; the coordinator should record it there (this task may not edit those files). It narrows
decision X ("Do not automatically place all geographic data, software, assets or independently derived products under
ODbL"): OSM-derived files now go under ODbL by rule; code, and data and assets that are not OSM-derived, still keep
their own licences, so X's protection of independent products is kept (DEDUCED reading; owner to confirm).

## Root cause of the repeated review findings (why redesign)
Rounds 1 and 2 tried to decide, per artifact, whether a file is a Produced Work, a Derivative Database or part of a
Collective Database, and to make that legal classification machine-checkable. That produced a HOLD state that still
leaked through the offer, digests that referred to themselves, and gates that compared declarations with
declarations. The owner's decision removes the need: every OSM-derived released file is treated as part of the ODbL
database. The remaining engineering problem is narrow and checkable: **which files have OSM in their lineage, is that
lineage complete, is every input allowed inside an ODbL release, is the full copy offered before anything depending on
it is public, and do recipients see the notices.**

## Changelog against the round 2 review (r2 findings; r1 findings were folded into r2)

| r2 # | Finding (short) | Status in round 3 | How |
|---|---|---|---|
| 1 | "every OSM read goes through the scene compile" is false; substantiality not established | FIXED (fact) / NO LONGER APPLICABLE (classification) | Section 3.1 now lists the direct readers `facades()` and `trees()` in `tools/beamng/place_evidence.py` (:330-334, :462-470), which load OSM outside the compile. Use modes M0-M3 and the substantiality argument are no longer needed for releases: everything with OSM lineage is ODbL whatever its class. The OSMF safe-harbour result is stated as not established (section 2). |
| 2 | Dependency turned into membership; Bergen/Rotterdam row inside Fells table | RESOLVED BY SIMPLIFICATION / FIXED | Treating dependency as membership is now the owner's deliberate, conservative rule (over-inclusion is chosen, not inferred). Bergen/Rotterdam moved to a separate comparison note (3.5). Collective case (4), regional cuts and split-column Design B are no longer needed for any release decision. |
| 3 | HOLD still allowed public conveyance; A2 vs offer contradiction; E4 cannot decide classification | NO LONGER APPLICABLE | No file is claimed to be a Produced Work; HOLD, A1/A2/A3 and the extraction test are removed. Optional note only (6.8): a raster/video preview may be treated as a Produced Work after a lawyer says so. |
| 4 | Inventory boundary; curated extract listed twice; cycles (N3 with D_db prefix, approvals hashed into R, step 6 adding dependencies); clean-consumer semantics | RESOLVED (design), FK spec STILL OPEN (implementation) | ODbL layer = lineage-derived file list (6.2), curated extract listed once as an ODbL input file. Offer path keyed by a pre-assigned database id `DBID`, not by a digest; files never embed digests of themselves or of the release; approvals are detached records naming `R`; all producing stages finish before any hashing (6.4). The exact foreign-key list for the readability check is written at implementation (G5 names what it must cover). |
| 5 | Rights record scope/obligations; GLO-90 terms | RESOLVED BY SIMPLIFICATION / STILL OPEN (GLO-90) | One question per input: may it be inside a public ODbL release? Decision bound to the input's sha256 (or an edition with a digest list), with obligations mapped to notice lines that G4 checks on the delivered notices (6.5). Copernicus (both editions) stays out; GLO-90 needs its own pinned terms before any future decision. |
| 6 | Notice templates and recipient-visible checks | RESOLVED (mostly) / STILL OPEN (video) | Notices generated from the inventory (actual upstream databases); offer delivered as one archive with README and LICENSE, so a bare download of a database file without notices is not offered; N3 only where the format allows, companion notice otherwise; Overture template names the actual theme and release (6.6). Map-focused video credit remains open until a video is planned. |
| 7 | No single authorization invariant; in-memory dependencies; string scans; offer exposed before gates; G14/G16 undefined | RESOLVED BY SIMPLIFICATION | One invariant (6.1 I4): nothing becomes publicly reachable unless its exact bytes are in a gated, approved release candidate, and dependent surfaces only after the offer is verified. Separation is structural: non-ODbL files must come from stages run in a sandbox without OSM access (process boundary removes in-memory leaks), backed by an ablation rebuild. String scans dropped. Offer-loss response defined. Substantiality ledger replaced by repository coverage (G10). One privacy policy for extract, offer, provenance, reports and publications (G9). |
| 8 | Precedent claim, moral rights wording, O6, L5 actors, E6 numeric canonicalisation | FIXED | Precedent claim scoped to sources searched; moral-rights note no longer claims attribution resolves them; counsel is a pending owner decision; phase 3 actors listed (6.9); canonical numeric representation defined (6.7). |

## Summary for the owner (plain words)
- Rule: every released file that OpenStreetMap (or an Overture ODbL theme) influenced in any way is released under the
  ODbL 1.0 as one database layer, and that whole layer is offered free at a fixed web address before anything built
  from it is published.
- Code stays MIT and is not in the world archive. Files made without OSM (for example textures from the CC0 library,
  or terrain built only from USGS data) sit in the same archive as separate files with their own licences.
- Only inputs that may legally sit inside an ODbL release are used in public builds. For now that excludes City of
  Baltimore CC BY 3.0 facts, Norwegian NLOD data, Copernicus DEM, and the private Mapillary and Maryland CAMA facts.
  Builds that used them are rebuilt without them before release.
- Ten automatic gates check this; each has a deliberately broken example that must fail.
- Your decisions (section 7): offer host and who keeps it alive; the licence statement for the released world
  (proposed: ODbL for the database, DbCL for our own contents, own licences for separate files); which sources may sit
  inside the ODbL layer; dropping private facts and names/addresses; whether to consult counsel.

## 1. Question
How must a public release of a compiled world (today: a BeamNG level plus the compiled release; phase 3: instruction
files) be packaged so that all OSM-derived content is under ODbL 1.0 with notices and a full-copy offer, while code
and non-OSM files stay under their own terms, and how can a gate verify that automatically?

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
  over anything within the Contents"; 2.2 "You must comply with the ODbL."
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
layer), an input whose terms cannot sit inside ODbL (4.4(d)), a missing or late offer, and missing notices. The design
targets exactly those.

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

## 4. Consequence of the rule for the Fells Point release (DEDUCED from section 3)

Layer labels: `ODBL` (OSM or Overture-ODbL in lineage: released under ODbL 1.0, offered in full), `SEPARATE` (no OSM in
lineage: own licence, separate file in the same archive), `DOC` (licence, notice and manifest text that carries no
data records), `OUT` (not released).

| File or file set | Layer | Why |
|---|---|---|
| features.arrow, provenance.json, ledger.json, ownership.json, instances.arrow, manifest.json scene report payloads | ODBL | built by the OSM-reading scene compile (instances: trees/poles moved and reclassified by OSM roads) |
| visual.glb, collision.o3col | ODBL | geometry from the OSM-reading compile |
| BeamNG level: DAE tiles, items, materials JSON, info.json, preview image, route.json | ODBL | built from the release and from OSM-derived facts; a texture image file itself is SEPARATE if it comes from the CC0 library unchanged |
| build report fact sections, facade_layouts.json, facade observations, tree evidence | ODBL if released or if a released ODBL file depends on them (6.2) | outputs of `facades()`, `trees()` and the adapter |
| curated OSM extract (6.7) | ODBL (input file, listed once) | unmodified OSM elements minus removed fields |
| terrain | ODBL as built today | 40 terrain tiles are altered by OSM (piers, footprint slivers, road seating); a terrain built in an OSM-free stage would be SEPARATE (engineering option, 6.3) |
| CC0 material library textures (unchanged) | SEPARATE (CC0) | no OSM lineage; ODBL files may refer to them by asset id |
| USGS-only derived rasters (DEM crop, lidar surface, canopy candidates, shore observations) | SEPARATE if released and produced in the sandbox (6.3); not released today | no OSM lineage |
| kerb_obs.json | ODBL if released | sampled along OSM road axes |
| NOTICE, LICENSE files, README, release manifest, attribution manifest | DOC | text about the files; any data payloads move into ODBL files |
| compiler source | not in the archive; MIT in the public repository | ODbL 2.3(a) excludes programs used in making the database |
| City of Baltimore facts, Maryland CAMA facts, Mapillary facts, and any output that used them | OUT; rebuild without them | no permitting rights decision (6.5) |

## 5. Alternatives considered
- Per-artifact classification (Produced Work / Derivative Database / Collective) with HOLD: rounds 1-2; abandoned (root
  cause above).
- Permissive-only substitutes (no OSM in public builds): still available as a separate publication path (OSM-free
  Rotterdam profile); not the main world (decision X: OSM stays).
- Whole archive under ODbL, including CC0 and USGS-only files: simpler, but contradicts decision X's protection of
  independent products; kept only as the fallback reading if a court treated the archive as one database (harmless,
  because every input in a public build must be allowed inside ODbL, 6.5).
- 4.6(b) method offer (code plus pinned inputs): rejected; needs every input and a reproducible toolchain, and phase 3
  deletes raw data.

## 6. Design

### 6.1 Invariants
- I1 Ownership: a released file is `ODBL` iff its build lineage contains an OSM or Overture-ODbL input. Nothing else
  decides it.
- I2 Separation: every `SEPARATE` file is produced by a stage that had no access to OSM data or to any `ODBL` file
  (structural, 6.3), and is unchanged when the OSM input is removed or perturbed.
- I3 Admissibility: every input of a public build, in either layer, has a rights decision allowing it inside a public
  ODbL release (6.5). So if a `SEPARATE` file were later judged part of the database, its terms would still allow it.
- I4 Authorization: nothing is publicly reachable unless its exact bytes belong to a release candidate `R` that passed
  G1-G10 and has a detached approval naming `R`; files that depend on database `DBID` become reachable only after the
  offer for `DBID` is published and verified.
- I5 Notices: every public surface shows or carries the notices generated from the inventory for the databases it
  depends on (6.6).

### 6.2 The inventory (single authority)
At build time the build writes `inventory.json`:
- `databases`: one entry per database snapshot read or produced (curated OSM extract, scene feature set, facade
  observations, tree evidence, build-report fact sections, level data), each with a stable id, the files it consists of
  and the ids it was derived from.
- `files`: every file the build wrote or will ship, with sha256, producing stage, the input file digests that stage
  read, its layer label, and its licence.
- `ODbL layer` (the database `DBID`) = all `ODBL` files in the release archive, plus every `ODBL` database snapshot that
  any of them depends on even if not otherwise shipped (e.g. facade observations used by the level). The curated OSM
  extract appears once, as an input file of that layer.
- The inventory is written by the build runner from what each stage actually opened (stage manifests), not hand
  listed. G1 compares it with the archive walk; G2/G3 test it independently.

### 6.3 Separation mechanism (replaces tracing and string scans)
- Stages that produce `SEPARATE` files run as separate processes in a sandbox whose readable inputs are only their
  declared non-OSM inputs (copied into a fresh directory; the OSM extract, the release directory and `ODBL` files are
  not present). In-memory leaks cannot cross the process boundary.
- All other stages are `ODBL`-producing by default (fail-safe: a new stage is ODbL until shown otherwise).
- Terrain option: if terrain should be SEPARATE, split it into an OSM-free base terrain built in the sandbox and an ODBL
  overlay holding the OSM-driven changes (piers, footprint slivers, road seating). Not required for the first release.
- Ablation check (G3): rebuild with the OSM extract replaced by perturbed copies that exercise every reader (delete all
  buildings; delete all highways; delete all natural=tree nodes; drop building:levels/material/colour tags; delete pier
  polygons and water), caches bypassed, and require every `SEPARATE` file to be byte-identical across all runs.

### 6.4 Digests, offer path and fixed build order (no cycles)
- `DBID`: a stable id assigned before the build (place plus build sequence, e.g. `fellspoint-0007`), never a hash.
  Offer path: `<OFFER_BASE>/odbl/<place>/<DBID>/`, write-once. Files may embed `DBID` and the offer URL; neither depends
  on any digest.
- `D` = sha256 of the canonical JSON list of (path, sha256) of the ODbL layer files. `R` = sha256 of the canonical
  release-candidate manifest (all archive members with sha256, `DBID`, `D`, the offer URL, the input rights-decision
  ids). No file embeds `D` or `R`. Approvals are detached records `{R, approver, date, scope}`, never hashed into `R`.
- Build order:
  1. Freeze inputs: resolve rights decisions for every input digest (G4 pre-check); assign `DBID`.
  2. Run every data-producing stage, including evidence tools, the level build and preview rendering. No stage runs
     after step 2.
  3. Generate the DOC files (README, NOTICE, LICENSE copies, companion notices) from the inventory. N3 metadata and
     the level credit text are written by the producing stages in step 2, which receive `DBID`, the URL and the
     upstream notices from step 1; step 3 never modifies an ODBL file. Notices contain `DBID` and the URL only.
  4. Hash: file digests, `D`, then `R`.
  5. Stage privately; run G1-G10 on the staged bytes.
  6. Owner approval record naming `R`.
  7. Publish the offer archive to the write-once path; fetch it publicly without credentials and compare digests; write
     the publication journal entry.
  8. Publish dependent surfaces (level archive, images, pages) one by one; re-hash each just before upload; journal
     each step. On restart, resume from the journal; a step is repeated only if its verification failed.
  9. Monitoring (6.8).
- A notice-only change changes `R` but not `D` (notices are DOC files or level credit text; the N3 fields inside ODBL
  files contain only static strings, `DBID` and the URL). A change to any ODBL file changes `D` and `R`; the offer path
  for that `DBID` is already written once, so it needs a new `DBID`.

### 6.5 Rights decisions per input (one question)
Per input artifact: `{id, dataset, edition, sha256 of the input file (or edition plus digest list), terms record
id@version, sha256 of the licence text read, may_be_in_public_odbl_release: YES|NO|UNRESOLVED, obligations: [notice
lines and other duties], decided_by, date, recheck_by}`. G4 requires YES for every input digest in the inventory,
not expired, and every obligation line present in the delivered NOTICE.

Proposed interim decisions (owner confirms; incompatibility is UNPROVEN in every NO/UNRESOLVED case):
| Input | Proposed | What would settle it |
|---|---|---|
| OSM curated extract | YES | n/a (ODbL) |
| USGS 3DEP DEM and lidar (Fells Point) | YES once the registry caveat USGS_PD_UNVERIFIED is closed | the product's own terms statement |
| CC0 material library (Poly Haven, ambientCG) | YES | n/a |
| CC BY 4.0 sources (future: WorldCover, CHMv2, Kartverket, 3DBAG) | owner decision D1 (earlier LIC-2): proposed YES with credits | counsel or licensor statement on CC BY 4.0 s.3(a)(5) with ODbL 4.7/4.8 |
| CDLA Permissive 2.0 (Microsoft footprints, direct release) | proposed YES, agreement text carried | n/a beyond carrying the text |
| City of Baltimore real property (CC BY 3.0 Unported) | NO for now | which facts are used and whether they are protected under CC BY 3.0; CC BY 3.0 s.4(a) "applies to the Work as incorporated in a Collection"; publisher statement or counsel |
| NVDB (NLOD 2.0) | UNRESOLVED (decision Z) | Norwegian authority statement; NLOD s.9 is non-exhaustive |
| Copernicus DEM GLO-30 / GLO-90 | NO for now | Article 6(e) flow-down vs ODbL 4.7/4.8; GLO-90 terms to be pinned separately |
| Mapillary facts, Maryland CAMA facts | NO (PRIVATE) | n/a |
| Overture ODbL themes (future) | per pinned release, after reading its source notices (TomTom line) | the release's own notice files |
Rule: an input with NO or UNRESOLVED that influenced a build cannot be removed afterwards; the release is rebuilt
without it.

### 6.6 Notices (generated from the inventory)
- N1 (in game, viewer, image captions): `Map data from OpenStreetMap (https://www.openstreetmap.org/copyright), ©
  OpenStreetMap contributors, available under the Open Database License (ODbL) 1.0
  (https://opendatacommons.org/licenses/odbl/1-0/). Database of this world: <OFFER_URL>`. Where links work,
  "OpenStreetMap" and "Open Database License" are links.
- N2 (offer README and release NOTICE): `<DB_NAME> (<DBID>) is a Derivative Database of <UPSTREAM LIST> and is licensed
  under the Open Database License (ODbL) 1.0 (https://opendatacommons.org/licenses/odbl/1-0/). Contains information from
  OpenStreetMap (https://www.openstreetmap.org/copyright), © OpenStreetMap contributors. Our own contents in it are
  licensed under the Database Contents License (DbCL) 1.0 (https://opendatacommons.org/licenses/dbcl/1-0/) [owner O2];
  contents from other sources keep their own licences, listed below with their required notices. Files outside the
  database in this archive (listed below) have their own licences. Full copy: <OFFER_URL>.` `<UPSTREAM LIST>` comes
  from the inventory (OpenStreetMap; for Overture: "Overture Maps Foundation <theme> release <version>, which contains
  OpenStreetMap data" with that theme's licence and source lines verbatim).
- N3 (inside ODBL files where the format has a metadata slot: Arrow schema metadata, glTF `asset.copyright`, JSON
  top-level fields): `license: ODbL-1.0`, `license_url`, `attribution: © OpenStreetMap contributors`, `database: <DBID>`,
  `offer: <OFFER_URL>`, plus the upstream notices carried by the inputs (ODbL 4.2(c)). Formats without a slot (DAE,
  images): companion notice in the same directory (4.2(d)).
- Delivery: the offer and the level are each one archive with README/LICENSE/NOTICE at the root; individual database
  files are not offered as bare downloads.
- Surfaces we will actually use first: BeamNG level menu (`info.json` description: N1), level archive root (N1, N2),
  offer archive (N2, LICENSE full text, upstream licence texts), any image or page (N1 caption adjacent). Video:
  not planned; if planned, the OSMF guideline's corner credit for map-focused footage applies (open).
- Channels: any store or mod repository is used only after its terms are recorded; if it restricts copies, the same
  database must be available unrestricted, free and "at least as accessible" (4.7(b)), e.g. linked on the same page.

### 6.7 Pinned OSM input, curated extract, privacy
- `OSM_BASE.json`: source type (`overpass_snapshot` or `planet_extract`), endpoint or planet file name and md5, exact
  query or filter, bbox, `timestamp_osm_base` (already recorded by acquire scripts, e.g.
  `tools/acquire/acquire_m3v2.py:104`), raw sha256, curated extract sha256, canonicalisation spec version, removed
  fields.
- Overpass vs planet: an Overpass response is a point-in-time answer of a live server; a weekly planet file is a dated
  full dump with an md5 (PUBLISHED listing). A planet file does not by itself reproduce an Overpass answer at another
  timestamp, and Overpass `[date:]` replay of our exact answer is UNPROVEN. Hence the curated extract itself is shipped
  in the offer; replay is only a cross-check (E3).
- Canonicalisation v1: elements sorted by (type, id); keep type, id, version if present, tags (keys sorted), geometry or
  member references; coordinates and numbers kept as the exact decimal strings of the response (parse with a decimal
  parser, never through binary floats); remove user, uid, changeset, timestamp; JSON with sorted keys, no insignificant
  whitespace, UTF-8, LF.
- Privacy policy (one policy, applied to the curated extract, every ODBL file, provenance, build reports and every
  publication): never user/uid/changeset; `name` and `addr:*` dropped unless the owner keeps them (O4). The curated
  extract is then documented as curated, listing removed tags.

### 6.8 Offer retention (project policy; the legal duration question is separate, Q3)
Write-once path, never deleted; a second copy at an archive mirror; the private archive keeps a third. A named
maintainer (O1) runs a public fetch-and-digest check at least monthly while any dependent surface is public. If the
offer is unreachable: restore from a copy within 7 days; if not restorable, withdraw the dependent surfaces until it is.
Optional note: a raster or video preview may be treated as a Produced Work (4.3 notice plus 4.6 offer, but not ODbL
itself) only after a lawyer advises so; until then previews are ODBL like everything else.

### 6.9 Phase 3 (instruction files and reader) under the same rule
Instruction files with OSM lineage are the ODbL layer and are themselves the full copy (offered at the same kind of
path). Non-OSM instruction layers are SEPARATE only if produced in the sandbox; lidar measurements taken inside OSM
footprints or along OSM axes have OSM lineage and are ODBL. Actors (DEDUCED, for counsel, Q4): (a) we convey the
instruction database: our 4.2/4.6 duties; (b) we or a host we direct run the reader and serve results to the public,
with or without transferring copies: our public use; (c) a recipient rebuilds privately and may create a database, a
Produced Work or both: their internal use; (d) that recipient publishes the result: their duties, so our notices must
travel inside the instruction set and the reader must display N1.

## 7. Owner decisions and legal questions

Owner (real decisions only):
- O1 Offer host, archive mirror, and the named maintainer.
- O2 Licence statement for the released world: proposed "database: ODbL 1.0; our own contents in it: DbCL 1.0; separate
  files: their own licences as listed; code: MIT in the public repository".
- O3 Which sources may sit inside the ODbL layer (confirm the 6.5 table).
- O4 Drop private facts from public builds (proposed yes) and drop `name`/`addr:*` (proposed yes).
- O5 Counsel before the first public release (a pending owner decision; the 2026-12-06 directive says it can be
  reconsidered before distribution).
Separate authorizations (not design choices): contacting the OSMF LWG; network replay E3.

Legal questions left (smaller than before):
- Q1 Are the SEPARATE files in the same archive independent of the ODbL database (ODbL 4.5(a), OSMF Collective
  guideline)? Low consequence: I3 makes them admissible inside ODbL anyway.
- Q2 CC BY 4.0, CC BY 3.0, NLOD 2.0, Copernicus Article 6(e) inside or beside an ODbL database (6.5 lists the facts each
  turns on).
- Q3 How long must the 4.6 offer stay available (the text names no duration)?
- Q4 Phase 3 actors (6.9).
- Q5 (optional) May a raster or video preview be treated as a Produced Work rather than ODbL-licensed?

## 8. Gates (10; each with a deliberately invalid fixture and its false-pass guard)

| Gate | Check | Invalid fixture that must fail | False-pass guard |
|---|---|---|---|
| G1 Inventory = archive | every archive member (nested archives included) is in `inventory.json` with a label, and vice versa | extra file in the archive; inventory entry with no file | inventory is written from stage manifests and compared with an independent archive walk, never derived from it |
| G2 Lineage -> label | any file whose stage read an OSM/Overture-ODbL input or an ODBL file is `ODBL` | facade layouts labelled SEPARATE | labels are recomputed from stage manifests, not read from the declared label |
| G3 Structural separation | every SEPARATE file came from a sandboxed stage, and is byte-identical across the ablation runs (6.3) | a sandboxed stage that tries to open the OSM extract (must error); a stage that moves lidar trees using roads, labelled SEPARATE | ablation set covers every reader in 3.1 incl. `facades()` and `trees()`; caches bypassed; a fixture stage with a hidden OSM read must be caught |
| G4 Rights | every input digest in the inventory has a rights decision with YES, not expired, bound to that digest; each obligation line appears in the delivered NOTICE | CC BY 3.0 input; PRIVATE fact; decision for another digest; expired decision; missing obligation line | decisions are matched by input sha256, not by source name |
| G5 Offer = layer, readable | offer archive contents equal the ODbL layer (6.2) byte for byte, plus README/LICENSE; a clean reader (fresh environment, python -I, pyarrow and json only) opens every file and resolves the documented relations (feature ids across features, provenance, ledger, ownership, instances, fact files, including identity aliases and rejected features) | offer missing one dependency snapshot but self-consistent; a dangling feature id | layer membership comes from G2's recomputation, not from the offer's own manifest |
| G6 Notices | N1 in `info.json` and archive README; N2 in release NOTICE and offer README with the upstream list from the inventory; N3 or companion notice for every ODBL file; Overture fixture produces its theme lines | truncated or missing N1; N2 naming OpenStreetMap only for an Overture-only fixture; ODBL DAE without companion notice | texts are generated from the inventory and compared by exact string; screenshots of the level menu recorded for the first release (E2) |
| G7 No cycles, frozen | no file contains `D` or `R`; recomputed `D` and `R` match; no stage ran after step 2; approval names this `R` | file embedding `D`; approval for another `R`; a stage timestamped after hashing | hashes recomputed from bytes at gate time and again at each publish step |
| G8 Authorization order | publication journal shows offer published and verified before any dependent surface; each published object's digest matches `R`'s manifest | level uploaded before offer verified; interrupted upload resumed with changed bytes; redirect to a different path | verification fetches the public URL without credentials and follows redirects only within the write-once path |
| G9 Pinning and privacy | `OSM_BASE.json` complete; curated extract re-canonicalises to its digest; no user/uid/changeset anywhere; `name`/`addr:*` absent everywhere if O4 says drop | extract with `user` fields; `addr:street` in features.arrow; float-reserialised coordinates | canonicaliser run on the raw extract by the gate, not trusted from the build |
| G10 Repository coverage | every OSM-derived file in the public code repository (route specs with way ids, real fixtures) is listed with an ODbL notice (e.g. a per-path licence file) | new fixture containing OSM tags but not listed | detector uses lineage records of the generating tools plus a way/node id pattern check on data files |

## 9. Experiments (only those that matter)
- E1 Ablation rebuild of Fells Point with the perturbation set of 6.3; list every file that changes; this both labels the
  first release and validates G3.
- E2 First-release notice check: screenshots of the BeamNG level menu and archive listings; confirm N1 is complete.
- E3 (needs separate authorization: network) Overpass `[date:]` replay of the pinned query, canonicalised per 6.7, and
  compared with the curated extract digest; a mismatch leaves the shipped extract as the evidence of what was used.

## 10. Failure cases and where they are caught
Missed OSM influence (G2, G3); in-memory or cached leak (sandbox, G3); admissibility gap or private input (G4, rebuild
rule); incomplete offer (G5); stale preview or post-gate edit (G7, re-hash at publish); approval for another build
(G7); dependent surface before offer, interrupted or concurrent publication (G8 journal, single publisher lock per
place); offer loss after publication (6.8 response); notice truncation or wrong upstream (G6); personal data (G9);
OSM data in the code repository (G10); channel restrictions (6.6, recorded before use); raw data deleted in phase 3
(the offer ships the database and the curated extract, so nothing depends on raw files).

## 11. Evidence index
Primary texts re-read 2026-12-09 (plain GET): ODbL 1.0 https://opendatacommons.org/licenses/odbl/1-0/ ; DbCL 1.0
https://opendatacommons.org/licenses/dbcl/1-0/ ; OSMF Collective Database guideline (oldid 3980), Substantial (oldid
5296), Attribution Guideline (oldid 14786), Produced Work (oldid 3984), Regional Cuts (oldid 3986), Horizontal Map
Layers (oldid 3982), Geocoding (oldid 4907), Trivial Transformations (oldid 3990, proposal stage) under
https://osmfoundation.org/wiki/Licence/ ; https://www.openstreetmap.org/copyright ;
https://docs.overturemaps.org/attribution/ ; https://planet.openstreetmap.org/pbf/ ; Overpass QL
https://wiki.openstreetmap.org/wiki/Overpass_API/Overpass_QL ; CC BY 3.0 legal code
https://creativecommons.org/licenses/by/3.0/legalcode ; NLOD 2.0 https://data.norge.no/nlod/en/2.0 ; Copernicus
WorldDEM-30 licence PDF (Article 6(e)). Full quotes of the guidelines: DESIGN_v2_superseded.md section 2.
Repository: reviews/ODBL-1-REVIEW-codex.md, reviews/ODBL-1-REVIEW-codex-r2.md, docs/LICENSING_Q_NARROWED.md,
compiler/terms/registry.json (`org.osm@1`), compiler/attribution.py, DECISIONS.md X and Z,
requirements/USER_DIRECTIVE_2026-12-09_maps_sources.md, tools/beamng/place_evidence.py, section 3 file references.
