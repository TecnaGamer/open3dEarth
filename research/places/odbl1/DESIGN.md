# ODBL-1: packaging design for ODbL data (OpenStreetMap, Overture ODbL themes) in released worlds

TASK ODBL-1, designer round 1 (Claude Opus, 2026-12-09). Codex review follows. **Not legal advice.** No case law or
OSMF Licensing Working Group (LWG) ruling on 3D worlds, game levels or mesh packages was found. Every classification
below is a reading of the licence text and the OSMF guidelines. A court or counsel could read them differently.
Labels follow AGENTS.md: PUBLISHED (primary text, quoted, re-read 2026-12-09 by plain HTTP GET of the page),
LOCAL-MEASURED (seen in this repository's code or data), DEDUCED, ESTIMATE, HYPOTHESIS.

Owner basis: requirements/USER_DIRECTIVE_2026-12-09_maps_sources.md item 3 (ODbL approved for the main world, with a
compliant packaging design shown to the owner before any release); decisions X (2026-12-06) and Z (2026-12-07):
"Do not automatically place all geographic data, software, assets or independently derived products under ODbL";
"qualifying OSM-derived geographic databases" may be distributed under ODbL "provided all contributing source licenses
are compatible"; compiler code stays MIT; NLOD 2.0 x ODbL is UNRESOLVED.

## Summary for the owner (plain words)
- Every build with OSM makes an OSM "derived database" (all buildings and roads of the area, with our changes). That
  is ODbL whenever anything made from it (a level, a render, a video) is shown publicly. Rendering is not a way out.
- Recommended: publish the game level and meshes with OSM ids and tags removed, under a licence you choose, with a
  short OpenStreetMap credit in the level menu; publish the derived database itself, free, under ODbL, at a fixed web
  address named in every credit. Only the files that actually come from OSM are ODbL; code stays MIT, CC0 textures stay
  CC0, other sources keep their licences.
- The compiler must record, for every file, whether OSM influenced it (it misses some cases today), and a release gate
  checks labels, credits and the offer automatically (section 8).
- Your decisions: section 9 (host of the offer, licence for the meshes, which other licences may sit inside the ODbL
  database, dropping private facts from public builds). Three legal readings are uncertain and would benefit from
  counsel (L1 to L3).

## 1. Question

What must a public release of a compiled world contain, and how must it be licensed, when OpenStreetMap (or an
Overture ODbL theme) is an input? In particular:
1. Which released files are an ODbL Derivative Database, which are Produced Works, which may stay outside ODbL?
2. What notice text goes where (repository NOTICE, release NOTICE, in-game/in-viewer credit)?
3. What is offered under ODbL 4.6, where, for how long, and how does it survive deletion of raw data (roadmap phase 3)?
4. How is the share-alike scope bounded so that MIT code, CC0 materials and non-OSM layers are not pulled in?
5. Which checks can a release gate run automatically?

## 2. Definitions and operative text (PUBLISHED)

Source: ODbL 1.0, https://opendatacommons.org/licenses/odbl/1-0/ (re-read 2026-12-09).

**Section 1, definitions (verbatim).**
- "Database" – "A collection of material (the Contents) arranged in a systematic or methodical way and individually
  accessible by electronic or other means offered under the terms of this License."
- "Derivative Database" – "Means a database based upon the Database, and includes any translation, adaptation,
  arrangement, modification, or any other alteration of the Database or of a Substantial part of the Contents. This
  includes, but is not limited to, Extracting or Re-utilising the whole or a Substantial part of the Contents in a new
  Database."
- "Produced Work" – "a work (such as an image, audiovisual material, text, or sounds) resulting from using the whole or
  a Substantial part of the Contents (via a search or other query) from this Database, a Derivative Database, or this
  Database as part of a Collective Database."
- "Collective Database" – "Means this Database in unmodified form as part of a collection of independent databases in
  themselves that together are assembled into a collective whole. A work that constitutes a Collective Database will
  not be considered a Derivative Database."
- "Substantial" – "Means substantial in terms of quantity or quality or a combination of both. The repeated and
  systematic Extraction or Re-utilisation of insubstantial parts of the Contents may amount to the Extraction or
  Re-utilisation of a Substantial part of the Contents."
- "Convey" – "... Conveying does not include interaction with a user through a computer network, or creating and Using
  a Produced Work, where no transfer of a copy of the Database or a Derivative Database occurs."
- "Publicly" – "means to Persons other than You or under Your control ..."

**2.4** "this License does not cover any rights (other than Database Rights or in contract) in individual Contents
contained in the Database."

**4.2 Notices.** "If You Publicly Convey this Database, any Derivative Database, or the Database as part of a
Collective Database, then You must: a. Do so only under the terms of this License or another license permitted under
Section 4.4; b. Include a copy of this License (or, as applicable, a license permitted under Section 4.4) or its
Uniform Resource Identifier (URI) with the Database or Derivative Database, including both in the Database or
Derivative Database and in any relevant documentation; and c. Keep intact any copyright or Database Right notices and
notices that refer to this License. d. If it is not possible to put the required notices in a particular file due to
its structure, then You must include the notices in a location (such as a relevant directory) where users would be
likely to look for it."

**4.3 Notice for using output (Contents).** "Creating and Using a Produced Work does not require the notice in Section
4.2. However, if you Publicly Use a Produced Work, You must include a notice associated with the Produced Work
reasonably calculated to make any Person that uses, views, accesses, interacts with, or is otherwise exposed to the
Produced Work aware that Content was obtained from the Database, Derivative Database, or the Database as part of a
Collective Database, and that it is available under this License." Example: "Contains information from DATABASE NAME,
which is made available here under the Open Database License (ODbL)." ("DATABASE NAME" hyperlinked to the database
URI, "Open Database License" to the licence; "If hyperlinks are not possible, You should include the plain text of the
required URI's with the above notice.")

**4.4 Share alike.** "a. Any Derivative Database that You Publicly Use must be only under the terms of: i. This
License; ii. A later version of this License similar in spirit to this License; or iii. A compatible license." ...
"b. ... Extraction or Re-utilisation of the whole or a Substantial part of the Contents into a new database is a
Derivative Database and must comply with Section 4.4." "c. ... A Derivative Database is Publicly Used and so must
comply with Section 4.4. if a Produced Work created from the Derivative Database is Publicly Used." "d. ... You must
not add Contents to Derivative Databases under Section 4.4 a that are incompatible with the rights granted under this
License."

**4.5 Limits of Share Alike.** "a. ... You are not required to license Collective Databases under this License if You
incorporate this Database or a Derivative Database in the collection, but this License still applies to this Database
or a Derivative Database as a part of the Collective Database; b. Using this Database, a Derivative Database, or this
Database as part of a Collective Database to create a Produced Work does not create a Derivative Database for purposes
of Section 4.4; and c. Use of a Derivative Database internally within an organisation is not to the public and
therefore does not fall under the requirements of Section 4.4."

**4.6 Access to Derivative Databases.** "If You Publicly Use a Derivative Database or a Produced Work from a Derivative
Database, You must also offer to recipients of the Derivative Database or Produced Work a copy in a machine readable
form of: a. The entire Derivative Database; or b. A file containing all of the alterations made to the Database or the
method of making the alterations to the Database (such as an algorithm), including any additional Contents, that make
up all the differences between the Database and the Derivative Database. The Derivative Database (under a.) or
alteration file (under b.) must be available at no more than a reasonable production cost for physical distributions
and free of charge if distributed over the internet."

**4.7 / 4.8.** 4.7(a): no "terms or any technological measures ... that alter or restrict the terms of this License";
4.7(b) parallel distribution: a restricted copy is allowed only if an "Unrestricted Database" is also available
"without additional fee" and "at least as accessible to the recipient as a practical matter". 4.8: "You may not
impose any further restrictions on the exercise of the rights granted or affirmed under this License."

**5.** Moral rights: waived by the Licensor where possible, otherwise not asserted. No duty for us beyond 4.x (DEDUCED).

**OSMF Community Guidelines** (osmfoundation.org/wiki/Licence/Community_Guidelines, oldid 9904: "On legal advice,
what a Licensor says carries weight with users of our data and, potentially, to a judge. A court would make a final
decision"). Guidelines are not the licence.
- Produced Work guideline (endorsed 2014-06-06, oldid 3984): "If the published result of your project is intended for
  the extraction of the original data, then it is a database and not a Produced Work. Otherwise it is a Produced Work.
  However, if you publish a produced work, the underlying database has to be published as well (or alternations to the
  original database as is the case of derived databases), according to section 4.6 of ODbL." "USUALLY Produced Works:
  .PNG, JPG, .PDF, SVG images and any raster image; a map in a physically printed work. Database dumps are usually not
  Produced Works". Examples: "None". 3D, meshes and games are not mentioned.
- Collective Database guideline (endorsed 2016-06-17, oldid 3980): "An OSM dataset and a non-OSM dataset combined in a
  single database will be considered independent (and thus form a Collective Database rather than a Derivative
  Database) so long as the data used for a particular data type is either all OSM or all non-OSM within the same
  regional cut." No share-alike when "the non-OSM and OSM datasets do not reference each other; or" non-OSM data
  "completely replaces a particular type of geometry or data for a primary feature within a regional cut"; or "adds a
  particular type of geometry or data for a primary feature that was not already present ... and the added feature
  data includes no OSM data; or" "a non-OSM database replaces or adds a property of a primary feature, and uses either
  all OSM data or no OSM data for that property of that primary feature within the same regional cut"; "or a
  combination". A reference is "by a database key or any other method of identifying a specific OSM or non-OSM element
  that may be used with a database join". "Two data sets need not be physically separated". Example accepted: GPS
  traffic data used "to categorize roads" in a database that also holds OSM "is not subject to share-alike". Example
  not covered: complementing a list with OSM "removing any duplicate objects".
- Horizontal Map Layers guideline (endorsed 2014-06-06, oldid 3982; "primarily relates to ... visual 2D maps"): "if
  all data for that Feature Type is from non-OpenStreetMap sources, then the ODbl share-alike conditions do not apply to
  that Feature Type"; "If you use OpenStreetMap data along with non-OpenStreetMap data for a given Feature Type, then the
  share-alike condition would apply regardless of whether some data for that Feature Type is in a different layer".
- Substantial guideline (endorsed 2014-06-06, oldid 5296): insubstantial = one-off and "Less than 100 Features" or an
  area "of up to 1,000 inhabitants"; "village map OK, town map not OK"; "we regard repeated small extractions as one big
  extraction!"
- Geocoding guideline (endorsed 2017-08-24, oldid 4907): collections of results are insubstantial only if "only names,
  addresses, and/or latitude/longitude information are included" and not "a systematic attempt to aggregate all or
  substantially all Primary Features of a given type ... within a geographic area city-sized or larger". Our footprints,
  centerlines and tags are neither (DEDUCED).
- Trivial Transformations guideline (oldid 3990): marked "at the proposal stage", NOT endorsed. It lists "Faster access
  for a game" and coordinate changes as trivial, but only "provided that no other source of data is involved". Our
  compile merges lidar, so it does not apply even if it were endorsed (DEDUCED).
- Attribution Guideline (adopted by the OSMF board 2021-06-25, oldid 14786): "Attribution must be to
  'OpenStreetMap'." "Attribution must also make it clear that the data is available under the Open Database License.
  This may be done by making the text 'OpenStreetMap' a link to openstreetmap.org/copyright". "The historical forms of
  attribution '© OpenStreetMap contributors' or '© OpenStreetMap' are acceptable." Databases: "You must include
  attribution to OpenStreetMap and either the text of the ODbL or a link to it as part of the database ... in a location
  (such as a relevant directory) where users would be likely to look for it, such as a readme file, or within the data
  or metadata." Computer games and simulations: "attribution can be provided either by a splash screen on application
  startup, in the game view, during gameplay, on the credits page, in the menu, or in another suitable location.
  Detailed information must be provided in a suitable location if the initial attribution does not provide detailed
  information." Printed or non-link media: "The URL to openstreetmap.org/copyright must be printed out." Partial use:
  "we prefer to only be attributed for those areas or features that actually contain OpenStreetMap data."
- openstreetmap.org/copyright: "you credit OpenStreetMap and its contributors. If you alter or build upon our data, you
  may distribute the result only under the same license." "If you are distributing OSM in data form, please name and
  link directly to the license(s)."
- Overture (https://docs.overturemaps.org/attribution/): Base, Buildings, Divisions, Transportation: "License for
  theme: ODbL", each with "© OpenStreetMap contributors. Available under the Open Database License." plus per-theme
  sources (Buildings also lists "Global ML Building Footprints. Licensed by Microsoft under the Open Database License.",
  Esri Community Maps CC BY 4.0, Google Open Buildings CC BY 4.0, USGS 3DEP and others; Transportation lists "Data from
  TomTom." with no licence named). Overture's own combined line: "© OpenStreetMap contributors, Overture Maps
  Foundation." Places is CDLA Permissive 2.0 / Apache 2.0 / CC0 per source, not ODbL.

## 3. Inventory: OSM-derived content per output artifact class

Scope: the Fells Point place (region `compiler/real/regions/fellspoint_place3_pier1.json`, input `osm`, source
`org.osm.overpass`), one compiled release (ATTR-3 recompile) and one BeamNG level build of it, both in the private
data directory (`<data>`). Read-only code and data inventory by an ODBL-1 subagent, 2026-12-09. Counts are
LOCAL-MEASURED in that release; code references are LOCAL-MEASURED. Bergen/Rotterdam differences are noted. Overture:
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
- Furniture (Bergen/Rotterdam only, `assets/furniture.py:110-169`): natural=tree, street_lamp, bench, traffic_sign,
  poles, with species/genus/leaf/height/crown tags. Markings (Rotterdam), `osm_width` (Norway), bridge:structure
  (Bergen), roof detail: not used for Fells Point. No reader uses landuse.

**3.2 Per artifact.**

| Artifact class | File | OSM-derived content | OSM ids / tags kept? | Evidence |
|---|---|---|---|---|
| Compiled release | features.arrow | 2,120 of 2,947 rows have OSM as main source (building 1,179, footway 367, kerb 286, centerline 164, road 122, water 1, bank_wall 1); footprint and centerline geometry is OSM | Yes: `external_keys` [["org.osm.overpass","way/<id>"]]; attributes osm_building, addr, name, highway, surface, lanes, `coastline_ways`, width_rule, z_rule | `product_formats.py:47-54`, `products.py:50`, `scene_osm.py:370,415,498` |
| Compiled release | visual.glb | one node per feature, OSM geometry | Yes: `extras.source`, `extras.key` on 2,120 nodes (node names are opaque ids) | `products_real.py:104-107` |
| Compiled release | collision.o3col | OSM-shaped geometry; class and physics material only | No (byte scan: no `way/`, no `org.osm`) | `products_real.py:143-146` |
| Compiled release | provenance.json | per observation source_id, external_key, terms, steps | Yes | `products.py:159-182` |
| Compiled release | ledger.json | identity aliases (source_id, key) | Yes (2,071 `way/` hits) | `identity.py:47` |
| Compiled release | instances.arrow | Fells: lidar trees and poles, but moved off OSM carriageways and poles turned into streetlights by OSM roads; Bergen/Rotterdam: OSM furniture | No keys in columns; values OSM-influenced | `instances.py:256-262,331-338,571,650-654` |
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

## 4. Classification per artifact class (DEDUCED; uncertainty stated)

Common premise (DEDUCED, high confidence): the compiled feature set takes all OSM buildings (1,179) and all OSM ways
of the selected highway classes in the area. That is far above the Substantial guideline's "Less than 100 Features"
and is a "town map", and it is "Extracting ... a Substantial part of the Contents in a new Database" (definition of
Derivative Database; 4.4(b)). It is also altered (lidar heights, inferred widths). So **a Derivative Database exists
in every build**, even if it is never published. Under 4.4(c) it becomes "Publicly Used" as soon as any Produced Work
from it (a render, a level, a video) is publicly used, and 4.6 then requires the offer. The Collective Database route
is not available for the release as built: within one place, building height and road width are mixed-origin
properties (3.3), which fails "either all OSM or all non-OSM", and lidar trees are filtered and moved by OSM roads (the
Horizontal Layers guideline: layers "interacting" for a feature type trigger share-alike). No file of the current
release is "this Database in unmodified form".

| Artifact | Class | Confidence | Reasoning |
|---|---|---|---|
| features.arrow, provenance.json, ledger.json | Derivative Database | high | systematic per-feature records with OSM keys and tags; built for querying |
| ownership.json, instances.arrow | Derivative Database (parts of the same) | medium | no OSM ids, but per-record data computed from or altered by OSM geometry (3.3); lineage decides, not id scans |
| manifest.json | part of the Derivative Database's documentation | medium | contains OSM pier ids and OSM vintage; insubstantial alone, but cannot be separated from the release it describes |
| visual.glb (as released, with `extras.key`) | Derivative Database | medium-high | one node per feature with source key: joinable to OSM by key, so "intended for the extraction" cannot be excluded |
| visual.glb with keys stripped and features merged; collision.o3col; level DAE tiles, items, materials | Produced Work (likely) | LOW-MEDIUM | made for display and physics, not extraction; no keys or tags. But building walls preserve OSM footprint vertices and road meshes follow centerlines, so geometry is recoverable. No guideline covers 3D. Lawyer question L1 |
| preview jpg, renders, videos | Produced Work | high | Produced Work guideline: "any raster image" is usually a Produced Work; 4.3 notice and 4.6 offer still apply |
| build_report.json facade/waterfront/furniture/route sections, facade_layouts.json, facade observations, tree evidence, route.json | Derivative Database if published | high | per-building records with OSM ids and OSM-derived values; these are exactly the phase 3 "instruction" content |
| kerb_obs.json and other measurement files whose computation reads OSM geometry | Derivative content (taint) unless L2 is answered "no OSM data" | low | the Collective traffic example suggests measurements matched to OSM can stay independent; here the measurement locations come from OSM |
| DEM crop, lidar surface raster, canopy candidates, shore observations (if their lineage has no OSM) | not derived from OSM | high (once lineage is checked) | inputs are USGS 3DEP only |
| CC0 material library (textures), MIT code | not derived | high | contain no OSM Contents; a reference from an ODbL record to a texture id does not move OSM data into the texture |
| attribution manifest, NOTICE | documentation, not a database of OSM Contents | high | lists sources and licences only |
| repo route specs (18 way ids), small fixtures | insubstantial references/extracts | medium | under 100 features and one-off; but "repeated small extractions" count as one, so keep the count bounded and credited |

**What keeping vs stripping OSM tags and ids changes (DEDUCED).**
- Inside a file already classed as Derivative Database: nothing; ids help traceability and contributing back.
- In a mesh or level: keeping ids, tags, names or per-feature attribute payloads makes the file joinable by key (the
  Collective guideline's definition of a reference) and strongly suggests a database. Stripping them is necessary for a
  Produced Work claim but not sufficient (geometry stays recoverable, L1).
- In a non-OSM layer: any OSM key is a reference; it is acceptable only under Collective cases (2) to (4), i.e. the
  referenced property is single-origin within the cut. Our mixed ladders fail that today.

## 5. Candidate packaging designs

**(A) Produced Works plus an offer of the derived OSM database.** Ship the level/meshes (ids stripped) under the
owner's chosen licence with the 4.3 notice; do not ship the release database files to players, but offer the entire
Derivative Database (features, provenance, ledger, ownership, instances, manifest, OSM-derived facts) under ODbL 1.0
at a public URL (4.6(a)).
- Consequences: smallest share-alike footprint for assets; players get a small notice and a URL. Residual risk: if a
  court reads meshes as a database (L1), the meshes needed ODbL too. All non-OSM contents merged into OSM records (lidar
  heights, city facts) go into the offered database, so each such licence must be compatible (O3); PRIVATE facts
  (Mapillary, CAMA) must be dropped from public builds. Needs a host and a retention commitment.

**(B) Instruction files with an ODbL layer separate from CC0/MIT/other layers (phase 3).** The published artifact is a
small instruction set; OSM-derived facts form one ODbL file set; non-OSM facts (lidar measurements) form other file
sets under their own licences; the reader rebuilds the world at the user's end.
- Consequences: the instruction set IS a database, so a Produced Work claim is unavailable for it; the ODbL layer is
  its own offer (4.6(a) is satisfied by shipping it). The non-OSM layers stay outside ODbL only if they qualify as
  independent under the Collective guideline: each property single-origin within the cut, references only per cases
  (2) to (4). Today's ladders (lidar else OSM tag else OSM-class default) must be split into separate properties
  (e.g. `height_lidar` in the lidar layer, `height_osm` in the ODbL layer) with the choice made by the reader; and L2
  (measurement along OSM geometry) must be answered, else those measurement layers join the ODbL layer. The reader's
  rebuild on the user's machine is a Produced Work by the user (L3).

**(C) Permissive-only substitutes in the default release.** Replace OSM buildings and roads with non-ODbL sources
(USGS 3DEP lidar-derived footprints, Microsoft footprints direct release under CDLA, national/municipal centerlines;
none registered for Baltimore streets yet) and keep OSM only for internal comparison (4.5(c)).
- Consequences: no ODbL duties for the default release; but the generic profile cannot run without OSM today (3.4),
  road classes, sidewalks, kerbs and widths would be lost or re-derived, and decision X says OSM stays and national
  sources are not dropped to simplify licensing. Useful as an alternative publication path (the Rotterdam OSM-free
  profile), not as the main world.

## 6. Recommended design: (A) now, built so that it becomes (B) in phase 3 under the same rules

### 6.1 One authoritative rule: ODbL follows lineage, never file location
Every released file gets exactly one layer label in a per-release licence manifest `LAYERS.json`:
`ODBL_DB`, `PRODUCED_WORK`, `NON_OSM_DATA`, `ASSET`, `CODE_MIT`, `NOTICE`.
- **Taint**: a file is OSM-tainted iff its recorded build lineage (the transitive closure of every input it read,
  including inputs used only to select, filter, confirm, move, clip, classify or measure) contains an input whose terms
  record is share-alike ODbL (`org.osm@*`; later the Overture ODbL themes). The compiler writes the lineage; the gate
  reads it. String scans for ids are a second, leak-catching check, never the authority.
- **Label rule**: tainted and structured as records (tables, JSON records, per-feature nodes, any source key, tag or
  attribute) -> `ODBL_DB`. Tainted, rendered geometry or imagery with no source keys, tags, names, addresses or
  per-feature attribute payloads -> `PRODUCED_WORK`. Untainted -> its own source licences (`NON_OSM_DATA`, `ASSET`,
  `CODE_MIT`). `NOTICE` for licence and attribution text.
- **Replaces**: the release-level `terms_used` union as the only record of OSM use, and per-observation terms that
  name only the main source. It closes the 787-feature taint gap (3.3): every OSM read must add `org.osm` to the
  lineage of what it influences (code change for a later implementation task, not this round).

### 6.2 What is licensed how (first release, Fells Point shape)
- `ODBL_DB` (licensed ODbL 1.0 as one Derivative Database named "open3dearth <place> OpenStreetMap-derived database,
  release <release sha256>"): features.arrow, provenance.json, ledger.json, ownership.json, instances.arrow,
  manifest.json, visual.glb as compiled (keyed), and, when published, the OSM-derived facts (facade observations and
  layouts, waterfront/furniture/route sections, tree evidence). Contents from other sources keep their own licences
  (ODbL 2.4) and are credited; only contents whose licence the owner marked compatible (O3) may be inside.
- `PRODUCED_WORK` (licence chosen by the owner, O2; proposed CC BY 4.0 plus all source credits): the BeamNG level
  (DAE tiles, items, materials, info.json, preview), collision.o3col, a key-stripped viewer mesh, renders, videos.
  Each carries the 4.3 notice and the offer URL.
- `NON_OSM_DATA`: USGS-only derived inputs whose lineage has no OSM (DEM crop, lidar surface, canopy candidates).
  Not shipped in the first release; listed for completeness.
- `ASSET`: the CC0 material library. Rule: library assets are made from no geodata; a texture atlas baked from an
  OSM-driven layout is tainted and becomes `PRODUCED_WORK`, never `ASSET`.
- `CODE_MIT`: this repository. Rule: no OSM Contents beyond bounded insubstantial references (route specs, fixtures),
  each listed in docs/DATA_LICENSING.md and credited.
- Dropped from public builds: PRIVATE facts (Mapillary, Maryland CAMA) and any non-redistributable content (O5).

### 6.3 The offer (ODbL 4.6(a), not (b))
- Offer the **entire Derivative Database** (the `ODBL_DB` files, byte-identical, sha256 listed), not a method. Reason:
  a method offer needs the base extract, every non-OSM input ("including any additional Contents") and a reproducible
  toolchain (LIC-2 Q1: determinism tested on one platform only); raw data is deleted in phase 3. Option (a) depends on
  none of these.
- Location: a public host chosen by the owner (O1), path `<OFFER_BASE>/odbl/<place>/<release sha256>/`,
  content-addressed, containing: the `ODBL_DB` files; `LICENSE-ODbL-1.0.txt` (full text) and a README with the N2
  notice and the list of other contents' licences and credits; `MANIFEST.json` (file names, sha256, release sha256,
  `OSM_BASE.json` digest); `OSM_BASE.json` (6.6). Proposed host shape: a separate public data repository or release
  assets of one, not this MIT code repository (keeps geographic data out of the code repo, which today publishes no
  compiled regions).
- Free of charge, no account, no technical measure (4.6, 4.7(a)); if any distribution channel restricts copies, the
  offer is the parallel unrestricted copy (4.7(b)).
- Retention: content-addressed and never deleted; at minimum while any package or Produced Work of the release is
  publicly available (the text gives no duration, L5).
- Order of writes: the offer directory is published and verified first; the release manifest then binds the offer
  `MANIFEST.json` sha256 and URL; only then may a Produced Work be published.

### 6.4 Notice texts (exact)
- **N1, in game / in viewer** (level menu description in `info.json`, level README, any credits screen; OSMF games
  safe harbour "in the menu ... on the credits page"; links are not possible in the menu text, so URLs are printed):
  `Map data from OpenStreetMap (https://www.openstreetmap.org/copyright), © OpenStreetMap contributors, available
  under the Open Database License (ODbL) 1.0. OpenStreetMap-derived database of this world: <OFFER_URL>`
  Basis: "Attribution must be to 'OpenStreetMap'"; "Map data from OpenStreetMap" is the guideline's own qualified form;
  "© OpenStreetMap contributors" is an accepted historical form; the ODbL is named explicitly.
- **N2, release NOTICE and offer README** (4.3 example form, 4.2(b) licence URI, 4.6 offer):
  `Contains information from OpenStreetMap (https://www.openstreetmap.org/copyright), which is made available here
  under the Open Database License (ODbL) (https://opendatacommons.org/licenses/odbl/1-0/). © OpenStreetMap
  contributors.`
  `The files listed in odbl/MANIFEST.json form a Derivative Database of OpenStreetMap, licensed under the ODbL 1.0.
  Contents from other sources keep their own licences (ODbL section 2.4), listed below. A free copy is offered at
  <OFFER_URL>.`
- **N3, inside each `ODBL_DB` file** where the format allows (4.2(b) "both in the Database ... and in any relevant
  documentation"): Arrow schema metadata, glTF `asset.copyright`/`asset.extras`, top-level JSON fields:
  `license: "ODbL-1.0"`, `license_url: "https://opendatacommons.org/licenses/odbl/1-0/"`,
  `attribution: "© OpenStreetMap contributors"`, `odbl_offer: "<OFFER_URL>"`. Where a format cannot hold it, the
  `odbl/` directory README carries it (4.2(d)).
- **N4, Overture** (only when an Overture ODbL theme is used): `© OpenStreetMap contributors, Overture Maps
  Foundation` plus the theme's own credit lines verbatim from docs.overturemaps.org/attribution (Transportation's
  "Data from TomTom." names no licence: blocks use until resolved).
- Repository NOTICE (code repo): the code is MIT; OSM content in the repo is limited to the listed insubstantial
  references and fixtures, credited "© OpenStreetMap contributors (ODbL)".
- The registry wording "(c) OpenStreetMap contributors, ODbL 1.0" is acceptable as a credit; a new record version with
  the N1/N2 strings and the offer requirement as `required_notices` is a later task (registry not edited here).

### 6.5 Bounding share-alike
- ODbL attaches to the `ODBL_DB` file set of a release and to nothing else; the gate checks both directions: every
  tainted record file is `ODBL_DB`, and no non-ODbL file contains an OSM key or tainted value.
- MIT code that reads OSM is not Contents; it stays MIT (decision X).
- CC0 textures stay CC0: ODbL facts may reference a texture id; textures never contain OSM-derived information.
- Non-OSM inputs keep their licences at their source; only our compiled collection carries the ODbL database licence.
- Phase 3 (B): the instruction set splits into `odbl/` (all facts whose lineage has OSM) and other layers. A non-OSM
  layer may hold OSM keys only if, for the place, every referenced property is single-origin non-OSM (Collective case
  4) and L2 is answered in our favour; otherwise that layer is `ODBL_DB` too. The reader's choice between
  `height_lidar` and `height_osm` happens at the user's end.

### 6.6 Raw OSM extract: retained or reproducibly fetchable
- 4.6(a) does not depend on the raw extract, so deleting raw data (phase 3) does not break the offer.
- Each release still records `OSM_BASE.json`: endpoint, exact Overpass QL, bbox, `timestamp_osm_base` from the
  response (the acquire scripts already record it in sidecars: LOCAL-MEASURED, e.g. `tools/acquire/acquire_m3v2.py:104`),
  raw sha256, a canonical digest of the element set (sorted type/id/tags/geometry, metadata excluded), and the
  name and md5 of the last weekly planet file before the timestamp. PUBLISHED: planet.openstreetmap.org/pbf/ keeps
  dated weekly planets with `.md5` files (listing read 2026-12-09, back to 2020 in that folder; older years under
  /planet/<year>/); Overpass `[date:"..."]` returns the database as of that time, with attic data from
  2012-09-12. Future acquisition should put `[date:"<timestamp_osm_base>"]` in the query (none does today:
  LOCAL-MEASURED).
- Proposed: also keep a canonical extract (elements, tags, geometry; no user, uid, changeset or timestamp metadata) in
  the offer directory. It is unmodified OSM data, redistributable under ODbL with the notices. `acquire_m3v2.py:96`
  uses `out meta` (user names and uids): never republish those fields.

## 7. Failure cases

- F1 Mixed layers / leak: an OSM key, tag or tainted value ends up in a `NON_OSM_DATA`, `ASSET` or `PRODUCED_WORK` file.
  Caught by lineage (G2) and by the secondary string scan (G3).
- F2 Taint gap: OSM influences an item whose provenance names only lidar (787 Fells trees/poles; kerb_obs measured
  along OSM axes; terrain with OSM contributor). Caught only if every OSM read writes lineage (6.1); G2 fixtures must
  include such an item.
- F3 MIT code contamination: real OSM extracts above 100 features copied into tests or docs; route specs growing.
  G9 bounds the count and requires each to be listed.
- F4 CC0 asset contamination: atlases or "library" assets baked from OSM-driven layouts. Rule 6.2; G2.
- F5 Deleted raw data with a method offer: avoided by choosing 4.6(a); G6 refuses a release whose offer is a method.
- F6 Offered database not "entire": PRIVATE or non-redistributable facts (Mapillary, CAMA) were applied but cannot be
  offered. The existing NOT_DISTRIBUTABLE mechanism (ATTR-4) must cover the ODbL layer; G7.
- F7 Incompatible contents inside the ODbL database (4.4(d)): Copernicus Article 6(e) flow-down, NLOD 2.0
  (UNRESOLVED), CC BY 3.0 (L4). G7 requires an owner-recorded compatibility flag per licence.
- F8 Stale offer: URL dead, host gone, offer files differ from the release, offer names another release. G5/G6; the
  manifest binds the offer digest; offers are content-addressed and never overwritten.
- F9 Attribution in the wrong place: credit only in the repo but not in the level menu, or only in game but not in the
  package README; collapsed or timed-out splash with no menu entry. G4.
- F10 Produced Works published before the offer exists (renders, videos, README gallery, level preview): the gallery
  was withdrawn on 2026-12-06 for this reason. The write order (6.3) and G8 apply to every publication, not only
  packages.
- F11 Overture mix-ups: Microsoft footprints via Overture are ODbL while the direct release is CDLA; Transportation's
  TomTom line has no licence. Never mix the two Microsoft paths; G2 treats Overture ODbL themes as tainting.
- F12 Restricting channels (4.7): a store or launcher that adds DRM or terms requires the unrestricted parallel copy.
- F13 Changed or deleted OSM ids: ids are meaningful only against `OSM_BASE.json`; the offer stores the base pin.
- F14 Partial writes / crashes: release written but offer not yet published, or offer half uploaded. G6 checks
  presence and digests before any release is marked publishable.
- F15 Personal data: OSM user names and uids (`out meta`), addresses (addr:* tags are in features.arrow). Strip
  metadata always; whether to keep addr:* is owner choice (proposed: drop, not needed for the world).
- F16 Many small places: "repeated small extractions" count as one, so no place may rely on being insubstantial.

## 8. Acceptance checks for a release gate (machine-checkable unless marked)

- G1 Completeness of labels: the set of files in the package equals the set in `LAYERS.json`; every file has exactly
  one label from the six.
- G2 Lineage taint: every file whose lineage contains an ODbL-share-alike terms record is `ODBL_DB` or
  `PRODUCED_WORK`; every `NON_OSM_DATA`, `ASSET`, `CODE_MIT` file has no such record in its lineage.
- G3 Leak scan: no `PRODUCED_WORK`, `NON_OSM_DATA` or `ASSET` file contains `org.osm`, `osm:`, `way/<digits>`,
  `node/<digits>`, `relation/<digits>`, or OSM tag keys used by the compiler (`building:levels`, `highway`, `addr:`,
  `name` as an attribute key, ...); no `PRODUCED_WORK` has per-feature attribute payloads (e.g. glTF node extras
  with `key`/`source`).
- G4 Notices: the release NOTICE contains N2 verbatim with the real offer URL; the level `info.json` description and
  level README contain N1 verbatim; every `ODBL_DB` file carries the N3 fields or the `odbl/` README does; N4 present
  iff an Overture ODbL theme is in the lineage.
- G5 Offer manifest: `odbl/MANIFEST.json` lists exactly the `ODBL_DB` files with matching sha256 and the release sha256;
  the release manifest records the offer URL and the `MANIFEST.json` sha256.
- G6 Offer reachability (scripted at release time, network; result stored with UTC time): every file at the offer URL
  is fetchable without login or fee and matches its sha256; the offer is a 4.6(a) database copy (no method-only offer).
- G7 Offerable contents: no `ODBL_DB` file contains PRIVATE facts or content under a record that does not grant
  redistribution; every non-OSM licence in the ODbL layer's lineage has an owner-recorded `odbl_compatible: YES`.
- G8 Publication order: any Produced Work publication (render, video, level) cites a release that passed G4 to G7.
- G9 Repository bound: OSM-derived items in the code repo are listed in docs/DATA_LICENSING.md, each under 100
  features, total count recorded.
- G10 Base pin: `OSM_BASE.json` exists with query, endpoint, `timestamp_osm_base`, raw sha256, canonical digest; any
  retained canonical extract has no user/uid/changeset fields.
- G11 Fail-first fixtures (greenfield: show the gate rejects deliberately invalid inputs): an OSM key in a
  `NON_OSM_DATA` file; a lidar item moved by OSM without OSM lineage labelled `NON_OSM_DATA`; a keyed visual.glb
  labelled `PRODUCED_WORK`; NOTICE without the offer URL; offer manifest digest mismatch; a PRIVATE fact in the ODbL
  layer; an unlabelled file; a CC BY 3.0 fact with no compatibility flag. Each must fail with a distinct code.
- G12 (manual, owner) The owner has seen this design and answered O1 to O5 before the constant
  `DISTRIBUTION_STATUS = "BLOCKED"` is changed for any release with OSM content.

## 9. Questions only the owner or a lawyer can settle

Owner (policy choices; the design works with either answer, the gate enforces whichever is recorded):
- O1. Host of the offer (section 6.3): a separate public repository, release assets, or another host. Retention
  commitment: "as long as any Produced Work or package of the release is publicly offered, plus 3 years" is proposed.
- O2. Licence of PRODUCED_WORK files (meshes, level, renders): proposed CC BY 4.0 with the source credits; or ODbL as
  well (simplest, removes the mesh-is-a-database risk, but places geometry assets under ODbL, which decision X says not
  to do automatically); or "all rights reserved apart from the source licences".
- O3. Per non-OSM licence: may its content sit inside the ODbL layer (4.4(d))? Needed for: CC BY 3.0 (City of
  Baltimore real property facts), CC BY 4.0 (Kartverket, 3DBAG, PDOK, WorldCover, CHMv2), NLOD 2.0 (NVDB; already
  UNRESOLVED per decision Z), Copernicus DEM (Article 6(e) flow-down looks like an additional term under ODbL
  4.7(a)/4.8: DEDUCED risk; proposed answer NO), CDLA Permissive 2.0 (Microsoft footprints; proposed YES, text
  carried), public domain / CC0 (YES).
- O4. Whether to keep OSM element ids inside the ODbL layer (proposed YES: traceability, contribution back, and it does
  not change the classification of a file that is ODbL anyway).
- O5. Whether Mapillary facts and Maryland CAMA facts (PRIVATE today) are dropped from public builds (proposed YES:
  they cannot be part of an offered "entire Derivative Database", see F6).
- O6. Whether to spend on counsel before the first public release with OSM content (decision X: "reconsider counsel
  before first substantial geographic distribution"). Recommended for L1 to L3 below.
- O7. Whether to ask the OSMF LWG for a view (outward contact; owner only).

Lawyer (legal readings the design cannot settle):
- L1. Is a textured 3D mesh (glTF/DAE) or a BeamNG level whose building walls preserve OSM footprint vertices
  "intended for the extraction of the original data" (database) or a Produced Work? No guideline example; geometry is
  recoverable by reading vertex rings.
- L2. Does a lidar measurement taken inside an OSM footprint or along an OSM centerline "include no OSM data" in the
  sense of Collective case (4) (the traffic example suggests yes)? This decides whether the per-feature measurement
  files can stay outside the ODbL layer in the phase 3 design.
- L3. Is a reader that rebuilds the world from an ODbL layer plus non-ODbL layers on the user's machine a Produced Work
  use by the user (4.5(b), internal use 4.5(c)) or a public use by us?
- L4. CC BY 3.0 Unported has no sui generis database clause comparable to CC BY 4.0 s.4(b); can its facts be carried
  inside an ODbL database with credits (ODbL 2.4)?
- L5. How long must a 4.6 offer stay available (the text names no duration)?
- L6. Is a "regional cut" in the Collective guideline bound by the Regional Cuts guideline's "at least a country"
  (relevant only to design C or to Collective claims for small places)?

## 10. Evidence index

Primary texts, all re-read 2026-12-09 by plain HTTP GET (raw HTML converted to text; quotes verbatim):
- ODbL 1.0: https://opendatacommons.org/licenses/odbl/1-0/
- OSMF Community Guidelines index (oldid 9904): https://osmfoundation.org/wiki/Licence/Community_Guidelines
- Produced Work (oldid 3984): https://osmfoundation.org/wiki/Licence/Community_Guidelines/Produced_Work_-_Guideline
- Collective Database (oldid 3980):
  https://osmfoundation.org/wiki/Licence/Community_Guidelines/Collective_Database_Guideline_Guideline
- Horizontal Map Layers (oldid 3982):
  https://osmfoundation.org/wiki/Licence/Community_Guidelines/Horizontal_Map_Layers_-_Guideline
- Substantial (oldid 5296): https://osmfoundation.org/wiki/Licence/Community_Guidelines/Substantial_-_Guideline
- Geocoding (oldid 4907): https://osmfoundation.org/wiki/Licence/Community_Guidelines/Geocoding_-_Guideline
- Trivial Transformations (oldid 3990, proposal stage):
  https://osmfoundation.org/wiki/Licence/Community_Guidelines/Trivial_Transformations_-_Guideline
- Attribution Guideline (adopted 2021-06-25, oldid 14786): https://osmfoundation.org/wiki/Licence/Attribution_Guidelines
- https://www.openstreetmap.org/copyright
- Overture attribution: https://docs.overturemaps.org/attribution/
- Planet archive listing: https://planet.openstreetmap.org/pbf/ ; Overpass QL `date` setting:
  https://wiki.openstreetmap.org/wiki/Overpass_API/Overpass_QL
Not re-read here (earlier records): Regional Cuts guideline (LIC-2, oldid 3986), CC BY 4.0 legal code, NLOD 2.0,
OSMF Licence Compatibility page (all in docs/LICENSING_Q_NARROWED.md).
Repository records: docs/LICENSING_Q_NARROWED.md (LIC-2, Q1 to Q5), docs/LICENSING_DECISION_SUMMARY.md (LIC-1),
research/reports/R-014-licensing.md, research/places/maps1/{FINAL.md, codex-r2.md D3/D4, compare-r1.md D3},
compiler/terms/registry.json (`org.osm@1`), compiler/attribution.py and compiler/DESIGN_ATTR2.md, DESIGN_ATTR4.md,
docs/ROADMAP_PHASES.md, docs/GALLERY_WITHDRAWN.md, DECISIONS.md X and Z. Code inventory: section 3 (file:line).
Not found: any OSMF/LWG guideline, ruling or case law on 3D meshes, game levels or method offers (insufficient
evidence; searched only the endorsed guideline pages above, not mailing lists or LWG minutes).
