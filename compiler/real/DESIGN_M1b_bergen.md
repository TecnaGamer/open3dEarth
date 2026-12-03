# DESIGN_M1b (TASK M1-b): Bergen slice 1, contrasting terrain case

PROVISIONAL defaults (DECISIONS.md "Undecided" governs). Labels: DEDUCED unless stated. Builds on DESIGN_M1 (same
pipeline, store, identity ledger, terms gate, ownership-scaled validator, products and viewer). Only the
region profile (frame/CRS converter, adapters, scene composition) differs.

## Root invariants
1. Terrain is ONE owned surface family (DTM tiles) whose heights come only from the 1 m Hoydedata DTM (OBSERVED).
   Nothing modifies terrain heights. The terrain surface above a bored tunnel is not cut.
2. Every XY point at level 0 has at most one owner (planar partition, explicit precedence). The only level-0 areas
   removed from terrain are areas owned by another level-0 feature (building, road, water, tunnel portal cut).
3. Stacked surfaces (bridge decks above, tunnel bores below) never coincide with or cross level-0 surfaces: the
   ownership gate (ownership-scaled@2) is the final authority and blocks the release on any violation.
4. Every feature resolves to registered terms (terms registry) and its kind is never upgraded by a processing step.
5. Identity keys are source keys: NVDB object id (+ role suffix), NVDB segment `referanse`, OSM `way/<id>` or
   `relation/<id>`, DTM tile key. IDs come only from the identity ledger.

## One authority per concern (what it replaces)
| Concern | Authority | Replaces / not used |
|---|---|---|
| Frame | utm.ProjConverter: EPSG:25833 -> ETRS89 geodetic (inverse UTM, no datum shift) + NN2000 + constant geoid offset (ESTIMATE, no HREF2018 grid offline) | RD converter |
| Ground Z | terrain.Field over DTM 1 m (2 m nodes, no grading); `lower()`/`upper()` rigorous per-cell bounds | DOM (comparison attribute only, never terrain) |
| Structure identity/extent | NVDB Bru (60) / Tunnelløp (67) records (OBSERVED identity, centreline XYZ, Bredde, Høyde) | OSM bridge/tunnel ways (comparison counts only) |
| Structure geometry | INFERRED: flat-cap buffer of the NVDB centreline by Bredde; Z = NVDB centreline Z at the nearest projection (no cross-fall) | - |
| Bridge deck extent | elevated mask: field cells where deck top - thickness - gap >= field.upper (and water level); smaller decks are not emitted (counted). Overlapping decks at similar Z: later NVDB id trimmed | Rotterdam plateau/ramp rule |
| Tunnel | per in-bbox endpoint: portal cut (endpoint -> first station with cover >= gap: floor at NVDB Z, cut walls, headwall above the mouth; removes terrain only in the cut) then bored section (tunnel_road floor + tunnel_bore ceiling/walls beneath unmodified terrain; cover verified per vertex against field.lower) | draping tunnel roads on terrain |
| Road surfaces | NVDB vegnett segments (detaljnivå Vegtrase-only and Gangfelt dropped), width ESTIMATE by type/lanes; parts linked by linear reference (own or superstedfesting) to a tunnel or an elevated deck are removed | OSM highways (comparison only) |
| Buildings | OSM footprints (ODbL); height: OSM `height` tag, else levels x 3 m + 1 m, else default by type (INFERRED); roof >= ground max + 2.5 m; clamped below decks | N50 (sparse), DOM heights |
| Water | OSM coastline -> sea polygon (land left of way) at NN2000 0.0 m (ESTIMATE: tide); ponds at their lowest ring ground (INFERRED) | - |
| Licence | terms registry records no.hoydedata (CC-BY-4.0), no.nvdb (NLOD-2.0), org.osm (ODbL-1.0); provenance licence = registry licence; sidecar licence text must match the record or be listed in it | free-text sidecar licence labels |

## Relations
Bridge deck over every level-0 surface feature it overlaps (order OBSERVED: NVDB Bru record). Terrain/road/water
features over every tunnel_road/tunnel_bore they overlap (order OBSERVED: NVDB Tunnelløp record). Declared clearance
= min_gap/2 (compiler guarantee, not a measured clearance).

## Failure cases
NVDB Z missing/sentinel (<= -1000) -> object skipped (counted). Bridge never clearing terrain -> not emitted
(counted, named). Tunnel cover dip inside the bbox -> no bore there (counted, `cover_gap_m`). Segment linkage
miss -> Z safety net (portions >= 2.5 m above ground under a deck dropped; >= 3 m below ground dropped, counted).
OSM multipolygon with unclosed rings -> skipped (counted). Coastline absent -> no sea. All inherited M0/M1 failure
handling (atomic release, ledger, verify, stale detection) is unchanged.

## Acceptance
Two clean compiles byte-identical; verify OK; terms on every feature (ODbL on OSM-derived, NLOD on NVDB-derived,
CC-BY on DTM); tunnel bores below terrain with declared crossings satisfied and terrain over the bore uncut (terrain
footprint covers the bore footprint outside the portal cuts); raising a bore into the terrain fails the gate;
bridge decks stacked above lower surfaces with >= 150 mm; flattening a deck fails the gate.

## Known approximations / limitations (explicit; do not drop)
- Vertical datum: NN2000 + constant 47 m geoid offset (ESTIMATE, no HREF2018 grid offline); absolute ellipsoidal
  heights uncertain by metres. OSM WGS 84 treated as ETRS89 (sub-metre offset, ESTIMATE). The slice is rotated about
  8 deg in the ENU view (UTM 33 grid convergence at 5.3 E; expected).
- Bridges: deck footprint = flat-cap buffer of the NVDB centreline by Bredde; Z = NVDB centreline Z, no cross-fall;
  deck depth 1.2 m ESTIMATE; no piers, abutments or railings; approach parts that do not clear the DTM by
  thickness + gap are not decks (the road is draped there), so a step of about 1.5 m can appear at a deck end.
  Overlapping decks at similar Z are trimmed by NVDB id. 7 of 17 NVDB Bru records are not emitted (culverts,
  retaining wall, portal structures, at-grade bridge records), named in the scene report.
- Tunnels: rectangular corridor, width = max(Bredde, Tunnelprofil T-width), height = NVDB Hoyde or 6 m ESTIMATE;
  the two Nygard bores share one NVDB centreline and are offset by lane side (direction ASSUMED = metering
  direction) with a 2 m pillar ESTIMATE. Portal = first station whose cover (field.lower, 6 m window) exceeds the
  clear height + 0.35 m; the cut between the NVDB endpoint and the portal removes terrain there (approximate portal
  structure, NVDB Tunnelportal records only attached as attributes). Fløyfjell approach road in front of the portal
  lies below the DTM (portal/lid structure on the DTM): the Z safety net removes that road portion, no cut is modelled
  outside the Tunnelløp object.
- Roads: NVDB vegnett buffered by ESTIMATE widths (lanes x 3.25 m; footway defaults); junction wedges fall back to
  terrain; Vegtrase-only and Gangfelt segments dropped; draped on the DTM field (no curbs/cross-fall).
- Buildings: OSM footprints (ODbL, decision OPEN, local unpublished compile only); only 21 of 585 have a height tag;
  others use levels x 3 m + 1 m or type defaults (INFERRED); roof raised on steep slopes to 2.5 m above the highest
  ground on the ring. DOM-DTM p90 is recorded per building as a comparison attribute only.
- Water: sea from OSM coastline (N50-derived, 2010) at a fixed 0.0 m (tide not modelled); ponds at their lowest ring
  ground. No sea bed.
- Ownership: scaled validator samples heights (can miss conflicts narrower than the sample spacing); vertical walls
  are only checked against other vertical walls; underground parts of buildings are not checked against bores.
