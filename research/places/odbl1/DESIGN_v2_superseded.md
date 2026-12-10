# ODBL-1: packaging design for ODbL data (OpenStreetMap, Overture ODbL themes) in released worlds

> SUPERSEDED (2026-12-09) by research/places/odbl1/DESIGN.md (round 3 redesign after the owner decision "License everything OSM-derived as ODbL"). Kept for the review trail; do not implement from this file.

TASK ODBL-1, designer round 2 (Claude Opus, 2026-12-09), after the Codex review `reviews/ODBL-1-REVIEW-codex.md`
(CHANGES-REQUIRED, 8 findings). **Not legal advice.** No case law or OSMF Licensing Working Group (LWG) statement on
3D meshes, game levels or method offers was found **in the sources searched** (the endorsed OSMF guideline pages, the
Attribution Guideline, the ODbL text; mailing lists, LWG minutes and court databases were NOT searched). Every
classification below is a reading of the licence text and the OSMF guidelines; a court or counsel could read them
differently. Labels (AGENTS.md): PUBLISHED (primary text, re-read 2026-12-09 by plain HTTP GET; "verbatim" means
exact text, "paraphrase" is marked), LOCAL-MEASURED (seen in this repository's code or the private build), DEDUCED,
UNPROVEN (an open question that evidence could settle), HYPOTHESIS.

Owner basis: requirements/USER_DIRECTIVE_2026-12-09_maps_sources.md item 3 (ODbL approved for the main world, with a
compliant packaging design shown to the owner before any release); DECISIONS.md X (2026-12-06) and Z (2026-12-07):
"Do not automatically place all geographic data, software, assets or independently derived products under ODbL";
"qualifying OSM-derived geographic databases" may be distributed under ODbL "provided all contributing source licenses
are compatible"; compiler code stays MIT; NLOD 2.0 x ODbL is UNRESOLVED.

## Round 2 changelog (review finding -> change)

| # | Finding (short) | Disposition | Change made (section) |
|---|---|---|---|
| 1 | "Every build" overstates classification and offer trigger | ACCEPTED, with one scoping note | Classification scoped to the documented generic-profile Fells Point pipeline (4.1). Four use modes separated: internal use, direct Produced Work use, public use of a Produced Work from a Derivative Database, public conveyance of database copies (4.1). Substantiality now argued from the ODbL definition, not from exceeding the OSMF safe harbour. Experiments E1 to E3 added (7). Note kept: in this pipeline no public output is rendered from unchanged OSM (every OSM read goes through the scene compile, section 3), so the "direct render" mode has no instance today (DEDUCED). |
| 2 | Collective conclusion does not follow package-wide; boundary per type/property | ACCEPTED | Boundary table per feature type and property with join, selection, fallback and dedup (4.2). Measurements located by OSM footprints/axes marked UNPROVEN. Design B: split columns explicitly do NOT settle independence (5). Regional Cuts "at least a country" quoted; its bearing on B kept open (L4). Independent USGS-only products and code/assets keep their own terms where lineage supports it. |
| 3 | Automatic Produced Work label turns indicators into legal tests | ACCEPTED | §6.1 automatic label replaced by artifact-specific dispositions with a HOLD state (4.3, 6.2). Extraction test on exact shipped files (stripped mesh, keyed mesh, raster control; individually and together) added as E4 (7). Id stripping is a reversible release control, not a classification. manifest.json and NOTICE now treated as documentation unless a payload carries contents. |
| 4 | G5/G6 prove integrity of a declared list, not completeness of the offer | ACCEPTED (one clarification) | Authoritative database inventory written at build time (6.1); every public output bound to the snapshot digest it used; non-self-referential digest scheme and fixed build order (6.3); clean-consumer readability check; tests for digest-correct incomplete offer, stale preview, missing sidecar, post-gate revision (9). Retention stated as project policy separately from the legal duration question (6.3, L6). Clarification: byte identity is a project control; the licence does not require it (PUBLISHED: 4.6 names no format beyond "machine readable form"). |
| 5 | Keep unresolved source terms out; G7 owner boolean too coarse | ACCEPTED | G7 replaced by a per-input rights decision record (dataset, edition, terms version and text digest, permitted uses, obligations, waivers, scope per output surface) (6.7). Interim: CC BY 3.0 (City of Baltimore), NLOD 2.0, Copernicus DEM out of the fused public build; incompatibility marked UNPROVEN, with the evidence that would settle each (6.7). Private/unresolved inputs that influenced a build force a rebuild without them; deleting rows from the offer afterwards is not allowed (6.7, F6). |
| 6 | Notice checks must test what recipients see | ACCEPTED | Per-surface notice table (game menu, loading/credits, viewer, preview image, gallery image, video, offer page, detached database file, Overture-only build) with the check for each (6.4). N1 now carries the licence URI. N2 names the database and has correct paths from both locations. N3 preserves upstream notices (ODbL 4.2(c)) instead of replacing them. N4 rewritten: the Overture combined line is its Explore-tool example; the pinned release's theme and source notices are preserved. 4.7(b) parallel copy must be the same database and "at least as accessible" (6.4). |
| 7 | G1 to G12 leave reproducible false passes | ACCEPTED | Independent propagation test (OSM ablation/perturbation rebuild plus input-access trace) so an omitted lineage edge fails (6.1, G2b). Archive members, nested and format-encoded data scanned (G3). The §6.1/§6.5 contradiction removed (6.5). New rows: concurrency, interrupted upload, restart, redirects, host loss, stale approval, channel terms, cross-project extraction accounting, exact input pinning and canonicalisation (Overpass vs planet), privacy of retained tags and provenance (9). |
| 8 | Source audit corrections; L1 to L6 around exact artifacts and actors | ACCEPTED | Quotes corrected or marked paraphrase; revisions pinned (2). Added ODbL 4.8 "You may not sublicense the Database." and 5.1(c). Full "Publicly", "Use", "Convey" definitions. Produced Work "alternations" kept verbatim and read subject to the 4.6 trigger. Geocoding names-only clause added. Attribution quotes un-stitched and the printed-URL rule attributed to its media section. Regional Cuts quoted. Overture: Transportation has a theme-level ODbL licence; the TomTom line is a source-level evidence gap, not a block. Planet + Overpass do not verify exact replay; the retained extract is called a curated extract with removed fields listed. L1 to L6 rewritten around artifacts and phase 3 actors (10). |

No finding is rebutted outright. Partial pushback is recorded in rows 1 and 4.

## Summary for the owner (plain words)
- In the documented Fells Point pipeline, the compiler builds an OSM-derived database (the building and road records,
  changed with lidar heights and inferred widths). If anything made from it is shown publicly (a level, a render, a
  video), that database must be offered free under ODbL. A private build creates no public duties.
- Recommended now: offer that database itself under ODbL, at a fixed web address named in every credit; show a short
  OpenStreetMap credit wherever a person sees or receives the world. Code stays MIT, CC0 textures stay CC0, other
  sources keep their licences.
- Not yet decided by evidence: whether the downloadable meshes and the BeamNG level count as "pictures" (Produced
  Works) or as databases themselves. They stay ON HOLD until an extraction test on the exact files (E4) and a decision
  (yours, ideally with counsel) settle it; a fallback is to license them under ODbL too where all their inputs allow it.
- Inputs whose terms are unresolved with ODbL (City of Baltimore CC BY 3.0 facts, Norwegian NLOD data, Copernicus
  DEM) are kept out of public builds for now. That is a caution, not a finding that they are incompatible.
- The compiler must record, per output, exactly which databases and inputs it used; a release gate checks labels,
  credits, the offer and the rights decisions automatically, and a perturbation test catches missed OSM influence.
- Your decisions: section 10 (offer host and who maintains it, licence for outputs, per-input rights decisions,
  private facts, counsel). Counsel questions L1 to L6 are listed with the exact artifacts and actors.

## 1. Question

What must a public release of a compiled world contain, and how must it be licensed, when OpenStreetMap (or an
Overture ODbL theme) is an input? In particular:
1. Which released files are an ODbL Derivative Database, which are Produced Works, which may stay outside ODbL, and
   which cannot be decided yet?
2. What notice text goes where, and how is it checked on what recipients actually see?
3. What is offered under ODbL 4.6, how is its completeness proven, where does it live, and how does it survive deletion
   of raw data (roadmap phase 3)?
4. How is the share-alike scope bounded so that MIT code, CC0 materials and independent non-OSM layers are not pulled in?
5. Which checks can a release gate run automatically, and which need a recorded human decision?

## 2. Definitions and operative text (PUBLISHED, verbatim unless marked)

ODbL 1.0, https://opendatacommons.org/licenses/odbl/1-0/ (re-read 2026-12-09; the page carries no revision id).

**Section 1, definitions.**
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
- "Extraction" – "Means the permanent or temporary transfer of all or a Substantial part of the Contents to another
  medium by any means or in any form."
- "Convey" – "As a verb, means Using the Database, a Derivative Database, or the Database as part of a Collective
  Database in any way that enables a Person to make or receive copies of the Database or a Derivative Database.
  Conveying does not include interaction with a user through a computer network, or creating and Using a Produced
  Work, where no transfer of a copy of the Database or a Derivative Database occurs."
- "Publicly" – "means to Persons other than You or under Your control by either more than 50% ownership or by the power
  to direct their activities (such as contracting with an independent consultant)."
- "Use" – "As a verb, means doing any act that is restricted by copyright or Database Rights whether in the original
  medium or any other; and includes without limitation distributing, copying, publicly performing, publicly displaying,
  and preparing derivative works of the Database, as well as modifying the Database as may be technically necessary to
  use it in a different mode or format."
- Read together (DEDUCED): agents and contractors we direct are not "Publicly"; players, viewers and downloaders are.
  Showing a Produced Work is Use; handing over a copy of a database is Conveying.

**2.4** "The individual items of the Contents contained in this Database may be covered by other rights, including
copyright, patent, data protection, privacy, or personality rights, and this License does not cover any rights (other
than Database Rights or in contract) in individual Contents contained in the Database."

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
Collective Database, and that it is available under this License." "a. Example notice. The following text will
satisfy notice under Section 4.3: Contains information from DATABASE NAME, which is made available here under the
Open Database License (ODbL). DATABASE NAME should be replaced with the name of the Database and a hyperlink to the
URI of the Database. "Open Database License" should contain a hyperlink to the URI of the text of this License. If
hyperlinks are not possible, You should include the plain text of the required URI's with the above notice."

**4.4 Share alike.** "a. Any Derivative Database that You Publicly Use must be only under the terms of: i. This
License; ii. A later version of this License similar in spirit to this License; or iii. A compatible license. If You
license the Derivative Database under one of the licenses mentioned in (iii), You must comply with the terms of that
license." "b. For the avoidance of doubt, Extraction or Re-utilisation of the whole or a Substantial part of the
Contents into a new database is a Derivative Database and must comply with Section 4.4." "c. Derivative Databases and
Produced Works. A Derivative Database is Publicly Used and so must comply with Section 4.4. if a Produced Work created
from the Derivative Database is Publicly Used." "d. Share Alike and additional Contents. For the avoidance of doubt,
You must not add Contents to Derivative Databases under Section 4.4 a that are incompatible with the rights granted
under this License."

**4.5 Limits of Share Alike.** "a. For the avoidance of doubt, You are not required to license Collective Databases
under this License if You incorporate this Database or a Derivative Database in the collection, but this License still
applies to this Database or a Derivative Database as a part of the Collective Database; b. Using this Database, a
Derivative Database, or this Database as part of a Collective Database to create a Produced Work does not create a
Derivative Database for purposes of Section 4.4; and c. Use of a Derivative Database internally within an
organisation is not to the public and therefore does not fall under the requirements of Section 4.4."

**4.6 Access to Derivative Databases.** "If You Publicly Use a Derivative Database or a Produced Work from a Derivative
Database, You must also offer to recipients of the Derivative Database or Produced Work a copy in a machine readable
form of: a. The entire Derivative Database; or b. A file containing all of the alterations made to the Database or the
method of making the alterations to the Database (such as an algorithm), including any additional Contents, that make
up all the differences between the Database and the Derivative Database. The Derivative Database (under a.) or
alteration file (under b.) must be available at no more than a reasonable production cost for physical distributions
and free of charge if distributed over the internet."

**4.7** "a. This License does not allow You to impose (except subject to Section 4.7 b.) any terms or any
technological measures on the Database, a Derivative Database, or the whole or a Substantial part of the Contents that
alter or restrict the terms of this License, or any rights granted under it, or have the effect or intent of
restricting the ability of any person to exercise those rights." "b. Parallel distribution. You may impose terms or
technological measures on the Database, a Derivative Database, or the whole or a Substantial part of the Contents (a
"Restricted Database") in contravention of Section 4.7 a. only if You also make a copy of the Database or a Derivative
Database available to the recipient of the Restricted Database: i. That is available without additional fee; ii. That
is available in a medium that does not alter or restrict the terms of this License, or any rights granted under it, or
have the effect or intent of restricting the ability of any person to exercise those rights (an "Unrestricted
Database"); and iii. The Unrestricted Database is at least as accessible to the recipient as a practical matter as the
Restricted Database." "c. ... You may place this Database or a Derivative Database in an authenticated environment,
behind a password, or within a similar access control scheme provided that You do not alter or restrict the terms of
this License ..."

**4.8** "You may not sublicense the Database. Each time You communicate the Database, the whole or Substantial part of
the Contents, or any Derivative Database to anyone else in any way, the Licensor offers to the recipient a license to
the Database on the same terms and conditions as this License. ... You may not impose any further restrictions on the
exercise of the rights granted or affirmed under this License."

**5.1** (a) Licensor waives moral rights where waiver is allowed; (b) otherwise agrees not to assert them (paraphrase
of a and b); "c. For jurisdictions not allowing waiver or an agreement not to assert moral rights under Section 5.1 a
and b, the author may retain their moral rights over certain aspects of the Database." DEDUCED: in some jurisdictions
contributors' moral rights may survive; our design does not misattribute or present OSM data as from another source
(Attribution Guideline: no "false or misleading impression"), which is the practical safeguard.

**OSMF Community Guidelines** (index https://osmfoundation.org/wiki/Licence/Community_Guidelines, oldid 9904): "On
legal advice, what a Licensor says carries weight with users of our data and, potentially, to a judge. A court would
make a final decision on the issue". Guidelines are not the licence.
- **Produced Work** (oldid 3984, "Endorsed by the OSMF board 2014-06-06"): "If the published result of your project is
  intended for the extraction of the original data, then it is a database and not a Produced Work. Otherwise it is a
  Produced Work. However, if you publish a produced work, the underlying database has to be published as well (or
  alternations to the original database as is the case of derived databases), according to section 4.6 of ODbL."
  ("alternations" is the page's spelling.) "We can clearly define things that are USUALLY Produced Works: .PNG, JPG,
  .PDF, SVG images and any raster image; a map in a physically printed work." "Database dumps are usually not Produced
  Works, e.g a Planet dump." Examples: "None". DEDUCED: the "has to be published as well" sentence must be read subject
  to the 4.6 trigger, which applies to a Produced Work "from a Derivative Database", not to one made directly from the
  unmodified Database. 3D, meshes and games are not mentioned.
- **Collective Database** (oldid 3980, endorsed 2016-06-17): "An OSM dataset and a non-OSM dataset combined in a single
  database will be considered independent (and thus form a Collective Database rather than a Derivative Database) so
  long as the data used for a particular data type is either all OSM or all non-OSM within the same regional cut."
  No share-alike when: "the non-OSM and OSM datasets do not reference each other; or" "non-OSM data completely replaces
  a particular type of geometry or data for a primary feature within a regional cut (e.g., non-OSM highway data replaces
  all OSM highway=motorway feature data in a regional cut); or" "the non-OSM data adds a particular type of geometry or
  data for a primary feature that was not already present within a regional cut, and the added feature data includes no
  OSM data; or" "a non-OSM database replaces or adds a property of a primary feature, and uses either all OSM data or no
  OSM data for that property of that primary feature within the same regional cut ...; or" "a combination of the
  above." "Technically a reference between non-OSM and OSM data can be by a database key or any other method of
  identifying a specific OSM or non-OSM element that may be used with a database join." "Technical implementations that
  are functionally equivalent to a reference but facilitate performance improvements -- for example joining two
  databases together by a key for purposes of a production database -- are equivalent to a reference." "'Primary
  feature' means data from a key value pair, or combination thereof, but not inclusive of properties (e.g. colour,
  brand, operator, or width)." "Two data sets need not be physically separated to qualify as 'independent' for purposes
  of the definition of a Collective Database." Example: "You generate traffic data from in-car GPS information and
  store and use the location information from your traffic data in a database that also contains OSM data. You use
  your location and traffic information to categorize roads to optimize routes produced in your routing application.
  Your location and traffic information is not subject to share-alike." Example outside the guideline: complementing a
  proprietary list with OSM data "removing any duplicate objects in the process".
- **Regional Cuts** (oldid 3986, endorsed 2014-06-06): "This primarily relates to making and publicly publishing visual
  2D maps, (a Produced Work within the terms of our ODbL license), and where the map covers a very large, probably
  global, area." Criteria include "OpenStreetMap data should be used completely through out the Regional Cut. No cuts
  from other data within the Regional Cut." and "The Regional Cut is at least a country. [Allowing smaller areas is an
  ongoing matter of discussion.]" Whether the Collective guideline's "regional cut" carries this criterion is not
  stated on either page (UNPROVEN; L4).
- **Horizontal Map Layers** (oldid 3982, endorsed 2014-06-06): "This primarily relates to making and publicly
  publishing visual 2D maps"; "if all data for that Feature Type is from non-OpenStreetMap sources, then the ODbl
  share-alike conditions do not apply to that Feature Type"; "If you use OpenStreetMap data along with
  non-OpenStreetMap data for a given Feature Type, then the share-alike condition would apply regardless of whether
  some data for that Feature Type is in a different layer than the other data for that Feature Type." Its interacting
  example is restaurants added "only those restaurants not present in the OpenStreetMap layer". DEDUCED: it informs but
  does not settle our 3D cases (e.g. lidar trees filtered by OSM roads).
- **Substantial** (oldid 5296, endorsed 2014-06-06): insubstantial if "the extraction is one-off and not repeated over
  time for the same or a similar project" and "Less than 100 Features." or "The features relating to an area of up to
  1,000 inhabitants"; "village map OK, town map not OK. If you intended use is obviously larger than our guideline,
  well, you'll have to consult your lawyer."; "we regard repeated small extractions as one big extraction!" DEDUCED:
  being above this safe harbour does not by itself make an extraction Substantial; it only removes the safe harbour.
- **Geocoding** (oldid 4907, endorsed 2017-08-24): a collection of results is not substantial provided "1. only names,
  addresses, and/or latitude/longitude information are included in the Geocoding Results, and 2. the collection is not
  a systematic attempt to aggregate all or substantially all Primary Features of a given type (as defined in the
  Collective Database Guideline) within a geographic area city-sized or larger." "Furthermore, if only names are
  provided in Geocoding Results from OSM -- in particular, latitude/longitude information from OSM is not included in
  the Geocoding Results -- a collection of such results is not a substantial extract." Our footprints, centerlines and
  tags are not geocoding results (DEDUCED).
- **Trivial Transformations** (oldid 3990): listed on the index, but the page says "This is at the proposal stage in our
  process - it may change after discussion by the OpenStreetMap community". Its examples ("Faster access for a game")
  are conditioned on "provided that no other source of data is involved"; our compile merges lidar (DEDUCED: not
  applicable even if endorsed).
- **Attribution Guideline** (oldid 14786, "Adopted by the OpenStreetMap Foundation board on 2021-06-25"):
  "Attribution must be to “OpenStreetMap”." "Attribution must also make it clear that the data is available under the
  Open Database License. This may be done by making the text “OpenStreetMap” a link to openstreetmap.org/copyright".
  "The historical forms of attribution “© OpenStreetMap contributors” or “© OpenStreetMap” are acceptable." "if you have
  rendered OSM data to your own design, you may wish to use “Map data from OpenStreetMap.”" Databases (two separate
  sentences): "You must include attribution to OpenStreetMap and either the text of the ODbL or a link to it as part of
  the database, derivative database, or database as part of a collective database." and "You must include the notices
  in a location (such as a relevant directory) where users would be likely to look for it, such as a readme file, or
  within the data or metadata." Computer games and simulations: "attribution can be provided either by a splash screen
  on application startup, in the game view, during gameplay, on the credits page, in the menu, or in another suitable
  location. Detailed information must be provided in a suitable location if the initial attribution does not provide
  detailed information." "Attribution text on a splash screen must be easily legible and visible such that the typical
  viewer has time to comprehend the attribution". Interactive maps: if collapsed, "the user must still be able to find
  the licence information if they look for it". The rule "The URL to openstreetmap.org/copyright must be printed out."
  belongs to the "Books, magazines, and printed maps" section (and similar wording to merchandise and video end
  credits); DEDUCED: we apply it by analogy wherever a link cannot be clicked. "we prefer to only be attributed for
  those areas or features that actually contain OpenStreetMap data." The page also states the guidelines "may not be
  the only, best or absolute minimum attribution necessary" and are a "technically feasible safe harbour".
- **openstreetmap.org/copyright**: "You are free to copy, distribute, transmit and adapt our data, as long as you credit
  OpenStreetMap and its contributors. If you alter or build upon our data, you may distribute the result only under the
  same license." "If you are distributing OSM in data form, please name and link directly to the license(s)."
- **Overture** (https://docs.overturemaps.org/attribution/, page has no revision id; read 2026-12-09): Base, Buildings,
  Divisions and Transportation each say "License for theme: ODbL" and "© OpenStreetMap contributors. Available under the
  Open Database License." followed by source lines (Buildings: "Global ML Building Footprints. Licensed by Microsoft
  under the Open Database License.", "Esri Community Maps contributors. Available under CC BY 4.0.", "Google Open
  Buildings. Available under CC BY 4.0.", USGS 3DEP and others; Transportation: "Data from TomTom." with no licence on
  that line). Places lists CDLA Permissive 2.0, Apache 2.0 and CC0 sources. The line "© OpenStreetMap contributors,
  Overture Maps Foundation." is introduced as what "our Explore tool" displays. DEDUCED: Transportation has a
  theme-level ODbL licence; the TomTom line is a source-level evidence gap to check against the pinned release's own
  notices, not by itself a block.

Other licences re-read this round (for 6.7): CC BY 3.0 Unported legal code
(https://creativecommons.org/licenses/by/3.0/legalcode) s.4(a): "You may Distribute or Publicly Perform the Work only
under the terms of this License. You must include a copy of, or the Uniform Resource Identifier (URI) for, this License
with every copy ... You may not sublicense the Work. ... You may not impose any effective technological measures on the
Work that restrict the ability of a recipient of the Work from You to exercise the rights granted ... This Section 4(a)
applies to the Work as incorporated in a Collection, but this does not require the Collection apart from the Work
itself to be made subject to the terms of this License." NLOD 2.0 (https://data.norge.no/nlod/en/2.0) s.2: "The
Licensee shall not sub-license or transfer this licence."; s.9 lists "for those parts of the information which
constitute databases: Open Data Commons Attribution License (version 1.0)" and "This provision does not prevent other
licences from being compatible with this licence based on their content." ODbL is not listed. Copernicus WorldDEM-30
licence PDF (documentation.dataspace.copernicus.eu .../License-COPDEM-30.pdf), Article 6(e): "Where the user grants to
any Subsequent User the rights to distribute or communicate to the General Public the Copernicus WorldDEM-30, modified
or not, he shall ensure that its Subsequent Users are bound by the above obligations."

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

## 4. Classification (DEDUCED; uncertainty stated)

### 4.1 Scope and use modes
Scope: the documented generic-profile pipeline as built for Fells Point (section 3). Other profiles (Bergen, Rotterdam,
OSM-free Rotterdam) and future inputs need their own inventory before any conclusion carries over.

Four use modes, kept apart because the licence attaches different duties to each:

| Mode | What happens | Duties (PUBLISHED text, DEDUCED application) | Instance in this pipeline |
|---|---|---|---|
| M0 internal | build, inspect, test on our machines or by agents/contractors we direct ("Publicly" excludes persons "under Your control") | none under 4.4 (4.5(c)); a Derivative Database may exist without public duties | every build today |
| M1 direct Produced Work | a work made from the unmodified Database and shown publicly | 4.3 notice only; 4.6 applies only to a Produced Work "from a Derivative Database" | none today: every OSM read goes through the scene compile, which alters and merges (section 3) |
| M2 Produced Work from a Derivative Database | a render, video or (if so classified) a level made from the fused database and shown or handed out | 4.3 notice; 4.4(c) makes the Derivative Database Publicly Used; 4.6 offer to recipients | renders, preview images, videos; meshes and level if they are Produced Works |
| M3 public conveyance of a database copy | handing over a copy of the Derivative Database (feature table, keyed mesh, instruction files, or any output classified as a database) | 4.2 notices, 4.4(a) licence, 4.6 offer (satisfied by the copy itself if complete), 4.7, 4.8 | the offer itself; phase 3 instruction files; meshes and level if they are databases |

Classification of the documented database (DEDUCED, medium-high confidence): the scene compile takes all OSM buildings
(1,179) and all OSM ways of the selected highway classes in the place into a systematic, individually accessible
feature table, then alters it (lidar heights, inferred widths, kerbs, pier acceptance). That fits "Extracting ...
the whole or a Substantial part of the Contents in a new Database" and "modification" in the Derivative Database
definition, on the Substantial definition's own terms ("quantity or quality"; a complete local building and road set
is a qualitatively complete extract of the area). The OSMF Substantial guideline's safe harbour does not apply ("town
map not OK"), but exceeding it is not itself the reason. Uncertainty: no court has applied "Substantial" to an OSM
neighbourhood extract (UNPROVEN).

### 4.2 Database boundary per feature type and property (Fells Point)

| Feature type | Property | Origins (counts LOCAL-MEASURED) | Join / selection / fallback / dedup | Boundary status |
|---|---|---|---|---|
| Building | existence, footprint | OSM | selection by OSM tags (building/layer/location) | OSM: in the Derivative Database |
| Building | height | lidar p70 inside the OSM footprint 1,165; OSM height tag; levels x storey 1; default by OSM building type 13 | spatial mask = OSM footprint; fallback ladder | fused property fails Collective case (4) ("all OSM data or no OSM data for that property"); the lidar values alone: UNPROVEN (their location is defined by OSM) |
| Building | tags kept (building, name, roof:shape, addr:*) | OSM | copied | OSM |
| Building | facade facts (floors, wall) | OSM tags win; City of Baltimore (CC BY 3.0) and PRIVATE CAMA/Mapillary fill or conflict | joined by OSM key (opaque key join = "reference"); precedence between sources | fused; resembles the guideline's excluded "removing any duplicate objects" pattern; derivative |
| Road | centerline, class, surface, oneway, lanes | OSM | copied | OSM |
| Road | width | lidar kerb along OSM axes 64; OSM tag 2; inferred from OSM lanes/class 256 | fallback ladder; measurement located by OSM axis | fused fails case (4); lidar rung UNPROVEN |
| Kerb, ramp | geometry | OSM kerb/crossing nodes plus inferred walls | OSM-driven | OSM-derived |
| Water, coast | polygons | OSM | copied | OSM |
| Pier | land/deck | OSM polygon accepted against lidar shore observations, merged into terrain | spatial match + selection | fused |
| Terrain | heights | USGS DEM; 40 tiles altered by OSM (piers, footprint slivers, road seating) | geometric dependency | altered tiles fused; untouched DEM crop independent |
| Tree (Fells) | existence, position | lidar candidates; moved off OSM carriageways; optionally dropped unless an OSM tree node is within 3 m | selection and placement by OSM | moved/selected trees UNPROVEN, treated as derivative; trees neither moved nor filtered: independent candidates |
| Pole | class (streetlight) | lidar + proximity to OSM roads | classification by OSM | UNPROVEN, treated as derivative |
| Furniture (Bergen/Rotterdam) | existence, height | BGT, else OSM node, else lidar | cross-source dedup by preference | derivative (dedup pattern) |
| Measurement files | kerb_obs | lidar returns sampled along OSM axes | location from OSM | UNPROVEN (L3) |
| Measurement files | DEM crop, lidar surface, canopy candidates, shore observations | USGS only (if lineage confirms) | none | independent |

What is conveyed matters as much as how it was computed: a property that stays internal (M0) creates no duty even if
fused. The traffic example in the Collective guideline supports keeping independently collected measurements outside
share-alike; it does not settle measurements whose sample locations come from OSM geometry (UNPROVEN).

### 4.3 Artifact dispositions (replaces the automatic Produced Work label)
Dispositions: `ODBL_DB` (part of the Derivative Database, licensed ODbL), `DOC` (documentation, carries no database
contents), `PW` (Produced Work, strong case), `HOLD` (classification unresolved; not published until E4 and a recorded
decision), `INDEPENDENT` (own source terms), `INTERNAL` (never published). Removing ids is a reversible release control;
it does not by itself change a disposition.

| Artifact | Disposition | Reason / evidence still needed |
|---|---|---|
| features.arrow | ODBL_DB | systematic, individually accessible records with OSM keys and tags: strongest database case |
| provenance.json, ledger.json | ODBL_DB (components) | supply linked contents (keys, sources, values) of the feature database |
| ownership.json, instances.arrow | ODBL_DB (provisional) | per-record outputs of the fused scene; record-by-record review of what they carry is still needed |
| manifest.json | DOC once the 14 pier ids and rung payloads move into the database files; until then ODBL_DB component | editorial metadata is documentation; record payloads are contents |
| attribution manifest, NOTICE | DOC | sources and licences only |
| visual.glb as compiled (keyed) | HOLD, conveyed only inside the offer as part of the database | joinability by key strongly suggests a database, but does not alone settle it |
| visual.glb stripped, collision.o3col, level DAE tiles, level items, materials | HOLD | object boundaries, transforms, tile indexes and materials can still yield individual buildings and roads; E4 measures this on the exact files, individually and together |
| preview image, renders, ordinary video | PW (strong) | Produced Work guideline: "any raster image"; M2 duties apply |
| build-report fact sections, facade_layouts.json, facade observations, tree evidence, route.json | ODBL_DB when they fed a public output (whether or not their files are published) | per-building records with OSM ids and OSM-derived values |
| kerb_obs and other OSM-located measurements | in the database inventory; ODBL_DB (conservative) until L3 is answered | UNPROVEN independence |
| USGS-only derived rasters | INDEPENDENT (not shipped now) | lineage and perturbation test must confirm (E3) |
| CC0 material library, MIT code | INDEPENDENT | contain no OSM contents |
| repo route specs (18 way ids), small fixtures | repository policy item (6.5), not a substantiality determination | accounted in the cross-project extraction ledger (G16) |

## 5. Candidate packaging designs

**(A) Database offer plus Produced Works.** Offer the complete Derivative Database under ODbL (4.6(a)); publish only
outputs with a supported Produced Work case (raster previews, renders, video) with the 4.3 notice. Meshes and the level:
- A1: publish as Produced Works only if E4 and a recorded decision (ideally with counsel, L1) support it;
- A2: publish them under ODbL as part of, or as a second, database, where every input's rights decision allows that
  surface (6.7);
- A3: withhold them.
Consequences: share-alike stays on the database; meshes are the open risk, handled by HOLD, not by a label. All non-OSM
contents fused into the database must have a rights decision allowing them inside an ODbL database; PRIVATE and
unresolved inputs force a rebuild without them.

**(B) Instruction files (phase 3).** The published artifact is the instruction set, which is a database (M3), so a
Produced Work claim is unavailable for it; a complete instruction database is its own 4.6(a) copy. Splitting a fused
property into columns or files (for example `height_lidar` in one layer and `height_osm` in another, chosen by the
reader) does **not** settle independence: the lidar values are still sampled inside OSM footprints (UNPROVEN, L3), the
place is far smaller than the Regional Cuts guideline's "at least a country" (bearing on the Collective guideline
UNPROVEN, L4), and an opaque key join is a "reference". Until those are settled, every layer whose values depend on OSM
geometry is part of the ODbL database. Reader actors (phase 3) need separate analysis (L5): our conveyance of the
instruction database; any hosted or publisher-directed rebuild (our public use); private local rebuild by a recipient
(the recipient's internal use, 4.5(c), and possibly the recipient's own Produced Work); a later public release by that
recipient (their duties, not ours, but our notices must reach them).

**(C) Permissive-only substitutes in the default release.** Replace OSM buildings and roads with non-ODbL sources
(lidar-derived footprints, Microsoft footprints direct release under CDLA, municipal centerlines; none registered for
Baltimore streets yet), keep OSM internal (M0). Consequences: no ODbL duties; but the generic profile cannot run without
OSM today, road classes, sidewalks, kerbs and widths would be lost or re-derived, and decision X says OSM stays and
national sources are not dropped to simplify licensing. Useful as an alternative publication path, not the main world.

## 6. Recommended design: (A) now (A1/A2/A3 chosen per artifact after E4), built so that (B) uses the same rules

### 6.1 One authoritative record: the database inventory and output lineage
- At build time the compiler writes `db_inventory.json`: every database the build reads or constructs, input,
  intermediate or output (OSM curated extract, scene feature set, kerb_obs, facade observations, tree evidence, route
  spec, build-report fact sections, instances, ownership), each with: id, kind, file (or named in-memory table that is
  serialised into the release), canonical content digest, terms records, upstream database ids.
- Every output file (database, mesh, level file, image, video, report) gets an output lineage record:
  `uses_db: [{id, digest}]` and the inputs it opened.
- **Taint** = the transitive closure over inventory edges reaches a share-alike ODbL terms record (`org.osm@*`, later
  Overture ODbL themes). Taint selects candidates; the disposition (4.3) is a recorded decision, not computed from
  taint alone.
- **The Derivative Database D of a release** = every tainted inventory entry that fed any public output, whether or not
  its own file is published.
- **Independent propagation check** (so an unrecorded edge cannot pass): (a) an input-access trace records every file
  each stage opens; an open not reflected in lineage fails; (b) an OSM perturbation rebuild with caches bypassed: shift
  one footprint by 1 m, change one highway class, remove one tree node, change one building:levels tag; every output
  that changes must have OSM in its lineage, and every output whose lineage has no OSM must be byte-identical.
- Replaces: the release-level `terms_used` union as the only record of OSM use, and per-observation terms that name
  only the main source (the 787-feature gap, 3.3). Code changes are for a later implementation task.

### 6.2 What is licensed how (first release, Fells Point shape)
- `ODBL_DB`: D, licensed ODbL 1.0 under the name "open3dearth <place> OpenStreetMap-derived database <first 16 hex of
  D_db>". Contents from other sources keep their own terms (ODbL 2.4) only where their rights decision allows the
  surface "content of an ODbL database" (6.7).
- `PW`: raster previews, renders, video. Licence chosen by the owner and scoped to what the project can grant (our own
  contribution), always subject to the source terms and notices.
- `HOLD`: keyed and stripped meshes, collision, level package until E4 and a decision; then A1, A2 or A3 per artifact.
- `INDEPENDENT`: USGS-only rasters (not shipped now), CC0 material library, MIT code.
- `INTERNAL`: everything else. PRIVATE facts (Mapillary, Maryland CAMA) and inputs without a permitting rights decision
  are excluded by **rebuilding without them** before any public output (6.7).

### 6.3 Offer, digest scheme, fixed build order, retention
- **4.6(a) full copy**, not 4.6(b): a method offer needs the base, every additional content and a reproducible
  toolchain (LIC-2 Q1: determinism tested on one platform only); phase 3 deletes raw data. Byte identity of the offered
  files is a project control; the licence asks only for "a copy in a machine readable form".
- **Digests (no cycle)**: `D_db` = sha256 of the canonical JSON list of (path, sha256) of D's files. D's files never
  contain the offer URL or any digest computed over themselves or over the release. Offer path
  `<OFFER_BASE>/odbl/<place>/<D_db>/`. Produced Works and level files carry the URL in their notices (they are not in
  D). The release manifest covers the non-D files plus `D_db`, the URL, the offer verification record digest, the
  rights decision ids and the approval ids; the release digest `R` is computed last. Nothing in D references `R`.
- **Fixed build order**: (1) build; write `db_inventory.json`, lineage and D's files; (2) compute `D_db`; (3) assemble
  the offer directory: D's files, `LICENSE-ODbL-1.0.txt` (full text), README (N2, preserved upstream notices, per-content
  licences, schema, CRS, relations), `OSM_BASE.json`, curated extract, `MANIFEST.json` (files, sha256, `D_db`);
  (4) clean-consumer check: in a fresh environment (python -I, pyarrow and json only) load every file with the documented
  schema, check CRS metadata, check every relation resolves (feature ids in provenance, ledger, ownership, instances and
  fact files exist in features); (5) upload; fetch every file from the public URL without credentials and compare
  digests; write a verification record (UTC time, URL, digests, HTTP status); (6) write Produced Work and level outputs
  with notices containing the URL; (7) write the release manifest; compute `R`; (8) gate; (9) publish. Any change after
  step 2 means a new `D_db`, a new offer path and a new run from step 3. Offers are never overwritten.
- **Completeness**: the gate reconciles the offer `MANIFEST.json` against D from `db_inventory.json` (not against a
  hand-written list); every Produced Work's `uses_db` digests must be members of D.
- **Retention (project policy, separate from the legal question)**: offer paths are never deleted; two independent
  copies (primary host and an archive mirror) plus the private archive; a named maintainer (owner decision O1) runs a
  reachability check at least quarterly while any release is public and restores from the archive on loss. Whether the
  licence requires any particular duration is open (L6); the policy is chosen to exceed any reading found so far.

### 6.4 Notices, by what recipients actually see
Texts (placeholders in angle brackets are filled by the build):
- **N1 (short credit)**: `Map data from OpenStreetMap (https://www.openstreetmap.org/copyright), © OpenStreetMap
  contributors, available under the Open Database License (ODbL) 1.0 (https://opendatacommons.org/licenses/odbl/1-0/).
  OpenStreetMap-derived database of this world: <OFFER_URL>`. Where links work (viewer, web page), "OpenStreetMap"
  links to the copyright page and "Open Database License" to the licence, per the 4.3 example and the Attribution
  Guideline.
- **N2 (database README / release NOTICE)**: `This directory contains <DB_NAME>, a Derivative Database of OpenStreetMap
  (https://www.openstreetmap.org/copyright). Contains information from OpenStreetMap, which is made available here under
  the Open Database License (ODbL) (https://opendatacommons.org/licenses/odbl/1-0/). © OpenStreetMap contributors.
  <DB_NAME> is licensed under the ODbL 1.0. Contents from other sources keep their own licences (ODbL section 2.4); they
  and their notices are listed below. File list: MANIFEST.json in this directory (in a release package:
  odbl/MANIFEST.json). Free copy: <OFFER_URL>.`
- **N3 (inside each D file)** where the format allows (Arrow schema metadata, glTF `asset.copyright`/`asset.extras`,
  top-level JSON fields): `license: "ODbL-1.0"`, `license_url`, `attribution: "© OpenStreetMap contributors"`,
  `database_name`, and `upstream_notices`: the verbatim notices carried by every input that contributed (ODbL 4.2(c)
  "Keep intact any copyright or Database Right notices"), not a fixed four-field replacement. No offer URL inside D
  (digest cycle); the README beside the files carries it (4.2(d)).
- **N4 (Overture)**: for each Overture theme in the lineage, the pinned release's "License for theme" line, its source
  lines and any licence or NOTICE files shipped with that release, verbatim; plus N1/N2 for the database. The Explore
  tool line may be used as a short credit only alongside them.

| Surface | What the recipient sees | Required | Check (G4) |
|---|---|---|---|
| BeamNG level menu (`info.json` title/description) | text in the level selector | N1 complete and legible | E5 screenshot record per release; fail if truncated or hidden |
| Level loading screen or credits page (if added) | splash or credits | N1, visible long enough to read | E5 screenshot record |
| Level archive | README and LICENSE at the archive root | N1, N2 summary, PW licence scope, upstream notices | archive member scan (G3/G4) |
| Interactive viewer (future) | corner credit, collapsible to an (i) control | N1 with links | UI test: credit present at start; licence reachable when collapsed |
| Preview image inside the level | image next to the menu text | covered by the menu N1; a standalone copy needs its own caption | G8 publication check |
| Gallery image (README, web page) | a bare image | caption with N1 adjacent; a bare image fails | G8 publication check of the page source |
| Video | end credits or description | N1 with URLs printed | G8 checks the description text; credits by recorded review |
| Offer location | directory listing and README | N2, LICENSE, upstream notices | G6 fetch |
| Detached database file | file metadata only | N3 | G4 reads metadata from each D file standalone |
| Overture-only build | as above | N4 plus N1/N2 | fixture build in G11 |

Channels: before a store, launcher or mod repository is used, its terms are recorded. If it restricts copies of any
artifact classified as a database (keyed mesh, level under A2, instruction set), the 4.7(b) parallel copy must be an
unrestricted copy of **that same database**, free, and "at least as accessible to the recipient as a practical matter"
(e.g. a link on the same page). An offer of a different database elsewhere does not cure it. A channel whose terms bind
recipients beyond ODbL for a database is not used until this is satisfied.

### 6.5 Bounding share-alike (contradiction of round 1 removed)
- Rule 1: ODbL attaches to D and to any output whose disposition is `ODBL_DB` (including A2 meshes).
- Rule 2: `PW` outputs may have ODbL lineage (they are made from D); they carry no database records (no ids, tags,
  names, addresses, per-feature attribute payloads), and they carry N1 and the offer.
- Rule 3: `INDEPENDENT` data files have no ODbL taint in lineage and pass the perturbation test byte-identically.
- Rule 4 (phase 3, not now): a non-OSM layer may reference OSM keys and stay `INDEPENDENT` only by a recorded decision
  per property after L3 and L4; until then it is part of D.
- MIT code reading OSM is not Contents and stays MIT (decision X). CC0 textures stay CC0: D may reference a texture id;
  a texture baked from an OSM-driven layout is tainted and gets a disposition like any other output.
- Repository policy (separate from substantiality): OSM-derived items in the code repo are listed in
  docs/DATA_LICENSING.md, credited, and counted in a cross-project extraction ledger; the count across all repo items,
  releases and revisions is what G16 reads, not a per-file count.

### 6.6 Input pinning, curated extract, privacy
- `OSM_BASE.json` per release: endpoint, exact Overpass QL, bbox, response `timestamp_osm_base` (the acquire scripts
  already record it in sidecars: LOCAL-MEASURED, `tools/acquire/acquire_m3v2.py:104`), raw sha256, curated extract
  sha256, canonicalisation spec version, list of removed fields.
- Canonicalisation spec v1: elements sorted by (type, id); keep type, id, version if present, tags (sorted keys),
  geometry or member references exactly as returned (coordinates as the returned decimal strings); remove user, uid,
  changeset, timestamp; canonical JSON (sorted keys, no insignificant whitespace, UTF-8).
- Replay honesty: the planet archive lists dated weekly planets with `.md5` files, and Overpass documents `[date:]`
  attic queries back to 2012-09-12 (PUBLISHED); neither is shown to replay our exact query result (UNPROVEN; E6). A
  weekly planet also does not by itself reconstruct an arbitrary Overpass timestamp (replication diffs and identical
  query semantics would be needed). Therefore the **curated extract itself** is kept in the offer, described as curated,
  with the removed fields listed. Future acquisition should add `[date:"<timestamp_osm_base>"]` (none does today).
- Every other database input is pinned by digest through its sidecar and rights decision.
- Privacy: never retain or publish OSM user/uid/changeset metadata (`acquire_m3v2.py:96` uses `out meta`). `name` and
  `addr:*` tags are public OSM data but not needed for the world; proposed: drop them from D and every output unless a
  feature needs them (owner O5). The same check covers provenance, build reports and publication surfaces.

### 6.7 Rights decisions per exact input (replaces G7's owner boolean)
A `rights_decision` record per input: id, dataset, edition/version, source URL, terms record id@version, digest of the
licence text read (page or PDF snapshot), permitted uses, obligations, waivers or permissions, allowed surfaces
(`INTERNAL`, `PW`, `ODBL_DB_CONTENT`, `INDEPENDENT_DIST`), decided by, date, evidence references, recheck date. The gate
requires, for every input in the lineage of every public output, a decision whose surfaces include that output's
disposition and whose terms digest matches the registry record version the release pins. An owner preference (host,
licence, privacy) is not a rights decision.

Interim decisions proposed (owner to confirm), with what would settle each:
- City of Baltimore real property facts (CC BY 3.0 Unported): `INTERNAL` only; not in fused public builds. Incompatibility
  UNPROVEN. Settles it: which facts are used and whether they are protected material under CC BY 3.0 at all (facts as
  such; US law has no sui generis database right: DEDUCED, counsel to confirm); whether CC BY 3.0 s.4(a) ("applies to
  the Work as incorporated in a Collection", no technological measures, no sublicensing) is consistent with carrying the
  facts inside an ODbL database with their own notice (ODbL 2.4); a publisher statement would also settle it.
- NVDB (NLOD 2.0): `INTERNAL` for fused public builds. UNPROVEN. Settles it: a Norwegian authority statement on ODbL, or
  a reading that NLOD contents stay under NLOD inside an ODbL database (ODbL 2.4) without sub-licensing (NLOD s.2), given
  that s.9 is non-exhaustive ("does not prevent other licences from being compatible ... based on their content").
- Copernicus DEM GLO-30/GLO-90: `INTERNAL` for fused public builds. UNPROVEN. Settles it: whether a released artifact
  distributes or communicates the DEM "modified or not" (a mesh draped on it may or may not), and whether binding
  Subsequent Users by the Article 6 obligations (notice, liability, non-endorsement) is an "additional term" restricting
  ODbL rights (4.7(a), 4.8) or an attribution-type duty that coexists with them; counsel or the licensor.
- Mapillary facts, Maryland CAMA facts: PRIVATE; never in any public build.
- USGS 3DEP: allowed surfaces per its record once the open registry caveat (USGS_PD_UNVERIFIED) is closed.
- CC0 material library: all surfaces. OSM: `ODBL_DB_CONTENT` and `PW` with N1-N3.
Rule: an input that influenced a build cannot be removed from the offer afterwards; its effects remain in the outputs.
The release is rebuilt from an approved input set or held (F6).

## 7. Experiments to run before approval (engineering facts, not legal conclusions)
- E1 Direct render: render from the unmodified curated extract alone; record lineage; confirms mode M1 has its own path
  and that no current public output uses it.
- E2 Fused render: render from the normal build; lineage must name D's digest.
- E3 OSM-free output in a mixed build: for every output claimed `INDEPENDENT`, the perturbation rebuild is
  byte-identical.
- E4 Extraction test on the exact shipped files, individually and together, with ordinary tools (a glTF/DAE reader,
  JSON parser, Blender-class editor): (a) keyed visual.glb, (b) stripped visual.glb, (c) collision.o3col, (d) level
  package (DAE tiles, items, materials), (e) preview image as raster control. Metrics: share of OSM building footprints
  recoverable at polygon IoU >= 0.9 against the curated extract; share of road centerlines recoverable within 0.5 m
  Hausdorff; recoverable tag values (class, levels, surface); recoverable per-object boundaries. HYPOTHESIS: (a) to (d)
  yield most footprints, (e) does not beyond pixel resolution. Results are evidence for L1 and for the A1/A2/A3 choice.
- E5 Notice visibility: screenshots of the level menu and any loading/credits screen; archive listing.
- E6 Base replay: re-run the recorded QL with `[date:"<timestamp_osm_base>"]` and compare curated digests. Needs a
  public API read (network); run only with coordinator approval.

## 8. Failure cases

- F1 Leak: an OSM key, tag or tainted value in an `INDEPENDENT` file or a `PW`. G2, G3.
- F2 Propagation gap: OSM influences an output through selection, geometry, defaults, adapters or caches without a
  lineage edge (787 Fells trees/poles; kerb_obs; altered terrain). G2b perturbation and access trace.
- F3 MIT code contamination: real OSM extracts copied into tests, docs or generated docs. G16.
- F4 CC0 asset contamination: atlases or library assets baked from OSM-driven layouts. G2.
- F5 Method offer without base: not used (4.6(a)); G6.
- F6 Offer not "entire": a fused intermediate, sidecar-derived property, fact table or PRIVATE/unresolved input fed a
  public output but is missing from the offer, or was deleted afterwards. G5 reconciles against the inventory; G7.
- F7 Contents inside D without a permitting rights decision (4.4(d)). G7.
- F8 Stale offer: dead URL, changed redirect, host loss, files differ, offer of another build. G6, G14, G15.
- F9 Notices missing, truncated, hidden or only in one place; upstream notices dropped. G4.
- F10 Produced Work published before its offer exists or from a newer build than the offer (stale preview). G8.
- F11 Overture: Microsoft footprints via Overture (ODbL) vs direct release (CDLA) mixed; TomTom source line unchecked
  for the pinned release. G2 treats Overture ODbL themes as tainting; G7 needs a decision per pinned release.
- F12 Restricting channel without an equivalent unrestricted copy of the same database (4.7(b)). G15.
- F13 Changed or deleted OSM ids: ids are meaningful only against `OSM_BASE.json`. G10.
- F14 Partial writes, interrupted upload, crash between steps, restart, concurrent publication of two builds. G13.
- F15 Personal data in retained extract, D, provenance or reports. G10, G17.
- F16 Repeated small extractions across places, releases, fixtures and revisions treated as insubstantial. G16.
- F17 Stale approval: a rights decision or owner approval made for another release, registry version or terms text. G12.
- F18 Revision after the gate passed (file edited between gate and publish). G13 re-verifies digests at publish time.

## 9. Acceptance criteria for a release gate

| Id | Criterion | How checked | Covers |
|---|---|---|---|
| G1 | Every package member (including nested archives and sidecars) is listed in `LAYERS.json` with one disposition and a decision reference | archive walk vs manifest, automatic | F1 |
| G2 | Dispositions consistent with lineage: tainted -> `ODBL_DB`, `PW` or `HOLD`; `INDEPENDENT` has no taint; `HOLD` items are not in the publish set | automatic, from `db_inventory.json` and lineage | F1, F4 |
| G2b | Propagation independently verified: access trace matches lineage; OSM perturbation rebuild (caches bypassed) changes only outputs with OSM lineage; a fixture with a deliberately omitted edge fails | automatic, heavy (rebuild) | F2 |
| G3 | Leak scan of `PW` and `INDEPENDENT` members, including format-encoded content (glTF extras and node names, DAE ids and names, JSON in archives, image metadata): no `org.osm`, `osm:`, `way/<n>`, `node/<n>`, `relation/<n>`, compiler OSM tag keys, names or addresses | automatic | F1, F15 |
| G4 | Notices: N2 in release NOTICE and offer README; N1 in level `info.json` and archive README; N3 readable from each D file standalone with upstream notices intact; N4 iff Overture in lineage; E5 screenshot record present for each user-facing surface | automatic plus recorded review | F9 |
| G5 | Offer `MANIFEST.json` equals D as computed from `db_inventory.json`; `D_db` recomputes; no D file contains the offer URL or `R` | automatic | F6, cycle |
| G6 | Offer verification record: every file fetched from the public URL without credentials or fee matches its digest; offer is a full copy (4.6(a)); clean-consumer readability check passed | network, scripted at release | F5, F8 |
| G7 | Every input in the lineage of every public output has a rights decision allowing that output's disposition; terms digest matches the pinned registry record version; no PRIVATE input in the lineage of any public output | automatic | F6, F7, F11 |
| G8 | Every publication (level, render, gallery page, video description) names an `R` that passed G1 to G7, its `uses_db` digests are in that release's D, and its surface carries N1 | automatic for files and page sources; recorded review for video credits | F10 |
| G9 | Fail-first fixtures (section 9.1) each fail with a distinct code | automatic | all |
| G10 | `OSM_BASE.json` complete; curated extract digest recomputes under spec v1; removed fields listed; no user/uid/changeset anywhere in D or the offer; every other database input pinned by digest | automatic | F13, F15 |
| G11 | An Overture-only fixture build produces N4 and passes G4 | automatic | F11 |
| G12 | Approvals and rights decisions are bound to this `R`, this registry snapshot and these terms digests; an approval for another release or older terms fails | automatic | F17 |
| G13 | Publication is atomic per release: a lock prevents two releases publishing at once; publish re-verifies all digests; an interrupted upload or crash leaves the release unpublished and restartable from the last completed step | automatic, crash-injection test | F14, F18 |
| G14 | Offer durability: two copies verified; maintainer recorded; scheduled reachability results stored; redirects resolved to the content-addressed path and digests rechecked | network, scheduled | F8 |
| G15 | Channel terms recorded for each distribution channel; a restricting channel has the same database available unrestricted and at least as accessible | recorded review | F12 |
| G16 | Cross-project extraction ledger: count of OSM features across repo items, fixtures, routes, generated docs, releases and revisions; repo items stay listed and credited; the substantiality question is never answered by a per-file count | automatic count plus policy | F3, F16 |
| G17 | Privacy: no `name`/`addr:*` in outputs unless a decision allows it; provenance and build reports scanned too | automatic | F15 |
| G18 | `DISTRIBUTION_STATUS = "BLOCKED"` changes for a release with OSM content only after G1 to G17 pass and every `HOLD` item is either resolved by a recorded decision or excluded | manual owner decision, recorded | all |

**9.1 Deliberately invalid fixtures (each must fail):** OSM key in an `INDEPENDENT` file; a lidar item moved by OSM with
no OSM lineage edge (G2b); a keyed visual.glb in the publish set as `PW`; a `HOLD` item in the publish set; NOTICE
without the offer URL; a truncated menu credit; a D file carrying the offer URL; an offer missing one inventory table but
digest-correct for its own list; a preview whose `uses_db` digest is from a newer build; a missing sidecar; a file edited
after the gate; a PRIVATE fact in the lineage; a CC BY 3.0 input without a decision; a decision bound to another
release; an extract with `user` fields; two concurrent publishes; an interrupted upload.

## 10. Questions only the owner or a lawyer can settle

Owner (policy; these do not resolve legal questions):
- O1. Offer host, archive mirror and the named maintainer who restores offers after publication.
- O2. Licence for `PW` outputs, scoped to the project's own contribution.
- O3. After E4: A1, A2 or A3 per mesh/level artifact.
- O4. Confirm the interim rights decisions of 6.7 (CC BY 3.0, NLOD, Copernicus out of fused public builds; PRIVATE facts
  never in public builds) and who may record future decisions.
- O5. Drop `name` and `addr:*` from outputs (proposed yes); keep OSM ids inside D (proposed yes).
- O6. Counsel before the first public release with OSM content (decision X), at least for L1, L3 and L5.
- O7. Whether to ask the OSMF LWG for a view (outward contact; owner only). O8. Approve E6 (network replay).

Lawyer (each tied to exact artifacts and actors; engineering supplies lineage, E4 extraction results, the actual terms
texts and the notice screenshots):
- L1. Given E4 results, are (a) the keyed visual.glb, (b) the stripped visual.glb, (c) collision.o3col and (d) the BeamNG
  level package (DAE tiles, items, materials), as downloaded by players, databases or Produced Works under ODbL s.1 and
  the OSMF "intended for the extraction" test?
- L2. Is the documented Fells Point feature set (all buildings and selected roads of a neighbourhood, altered) a
  Derivative Database of a "Substantial" part, given ODbL's "quantity or quality" definition?
- L3. Do lidar measurements sampled inside OSM footprints or along OSM axes (building heights, kerb_obs, road widths)
  "include no OSM data" under Collective case (4), in light of the traffic example?
- L4. Does the Collective guideline's "regional cut" carry the Regional Cuts guideline's "at least a country" for a
  neighbourhood-sized property replacement?
- L5. Phase 3 actors: who Publicly Uses what when (a) we convey the instruction database, (b) we or a host we direct run
  the reader and serve results, (c) a recipient rebuilds privately on their own machine, (d) that recipient then
  publishes the rebuilt world? Which duties are ours in each case?
- L6. Duration of the 4.6 offer; and, source-specific: CC BY 3.0 facts, NLOD 2.0 contents and Copernicus Article 6(e)
  inside or alongside an ODbL database (6.7 lists the facts each turns on).

## 11. Evidence index

Primary texts re-read 2026-12-09 by plain HTTP GET (HTML converted to text; quotes verbatim unless marked paraphrase):
- ODbL 1.0: https://opendatacommons.org/licenses/odbl/1-0/ (no revision id on the page)
- OSMF Community Guidelines index (oldid 9904): https://osmfoundation.org/wiki/Licence/Community_Guidelines
- Produced Work (oldid 3984): https://osmfoundation.org/wiki/Licence/Community_Guidelines/Produced_Work_-_Guideline
- Collective Database (oldid 3980):
  https://osmfoundation.org/wiki/Licence/Community_Guidelines/Collective_Database_Guideline_Guideline
- Regional Cuts (oldid 3986): https://osmfoundation.org/wiki/Licence/Community_Guidelines/Regional_Cuts_-_Guideline
- Horizontal Map Layers (oldid 3982):
  https://osmfoundation.org/wiki/Licence/Community_Guidelines/Horizontal_Map_Layers_-_Guideline
- Substantial (oldid 5296): https://osmfoundation.org/wiki/Licence/Community_Guidelines/Substantial_-_Guideline
- Geocoding (oldid 4907): https://osmfoundation.org/wiki/Licence/Community_Guidelines/Geocoding_-_Guideline
- Trivial Transformations (oldid 3990, proposal stage):
  https://osmfoundation.org/wiki/Licence/Community_Guidelines/Trivial_Transformations_-_Guideline
- Attribution Guideline (oldid 14786): https://osmfoundation.org/wiki/Licence/Attribution_Guidelines
- https://www.openstreetmap.org/copyright (no revision id)
- Overture attribution: https://docs.overturemaps.org/attribution/ (no revision id)
- Planet archive listing: https://planet.openstreetmap.org/pbf/ ; Overpass QL `date`:
  https://wiki.openstreetmap.org/wiki/Overpass_API/Overpass_QL
- CC BY 3.0 Unported legal code: https://creativecommons.org/licenses/by/3.0/legalcode
- NLOD 2.0: https://data.norge.no/nlod/en/2.0
- Copernicus WorldDEM-30 licence PDF:
  https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/DEM/resources/license/License-COPDEM-30.pdf
Repository records: reviews/ODBL-1-REVIEW-codex.md; docs/LICENSING_Q_NARROWED.md (LIC-2); docs/LICENSING_DECISION_SUMMARY.md
(LIC-1); research/reports/R-014-licensing.md; research/places/maps1/{FINAL.md, codex-r2.md D3/D4/D6, compare-r1.md D3};
compiler/terms/registry.json (`org.osm@1`); compiler/attribution.py; compiler/DESIGN_ATTR2.md; DESIGN_ATTR4.md;
docs/ROADMAP_PHASES.md; docs/GALLERY_WITHDRAWN.md; DECISIONS.md X and Z. Code inventory: section 3 (file:line).
Not searched: OSM mailing lists, LWG minutes, court databases. Within the sources searched, no statement on 3D meshes,
game levels or method offers was found (insufficient evidence). The OSMF games guidance gives an attribution option; it
leaves mesh classification open.
