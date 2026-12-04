# DECISIONS index

Classes: L = reversible local, X = cross-system, F = foundational (needs 2 independent proposals + review + user approval).

## Accepted
- 2026-12-03 USER-ACCEPTED foundational invariants (identity, coordinates, physical ownership, provenance, engine independence):
  full text in requirements/USER_DIRECTIVE_2026-12-03_implementation.md. These are invariants, not a universal ontology.
- 2026-12-03 USER-AUTHORIZED: implementation of the LOCAL offline compiler foundation (M0..M5 plan in the same file). Publication,
  downloads, installs, spending and remote access remain gated (see RESOURCE_REQUEST.md).
- 2026-12-03 PROVISIONAL (reversible, coordinator may change): modular-monolith offline compiler; Python orchestration;
  native (Rust/C++) only where measured need; candidate libraries listed in the directive are evaluation candidates, not dependencies.
- ADRs go in `architecture/adr/ADR-NNNN-*.md`.

## Process decisions recorded (coordinator, reversible)
- 2026-12-03 L: project records live in /home/tecnagamer/Documents/open3dearth (not a git repo yet; see PROJECT_STATE).
- 2026-12-03 L: BNE report copied verbatim to requirements/source/ as frozen input.

## Undecided technologies and assumptions (do not assume)
Native-component language(s); database/task system; canonical world representation (F); geometry ownership mechanism (F);
coordinate reference/ellipsoid handling and global index (F); spatial index; tile/product format; mesh/texture formats;
compression; renderer/streaming protocol; interchange formats (glTF, 3D Tiles, CityGML, OGC I3S, USD, etc. are candidates only);
determinism contract per subsystem; content-addressing scheme; hosting/CDN; project name and licence; repository host.
- 2026-12-03 L (coordinator, reversible): Rotterdam first slice uses AHN4 (CC0 verified), BGT/NWB (CC0), 3D BAG/Basisvoorziening (CC BY 4.0); AHN5 deferred until licence is verified. Bergen: NVDB anonymous with generic X-Client 'open3dearth-research-client'; Hoydedata terrain only via anonymous download (no registration); Norwegian buildings from OSM (ODbL) as fallback because FKB-Bygning is restricted.
- 2026-12-03 M (coordinator, reversible): (a) Large construction edits (ground lifts, clamps; Rotterdam one 47.7 m deck clamp, Bergen slope raises up to 12.5 m) are NOT rejected yet; they are reported per feature by the validators as findings and are the target of M2 (deck heights from point cloud, grading). They stay INFERRED and unbounded-labelled; a bound becomes a gate once M2 replaces the rules. (b) Features clipped by the region box keep INFERRED footprint (no tiling exemption, no weakening); a 'clipped_by_region' property is to be added so consumers and metrics can separate boundary artefacts.
- 2026-12-03 N (coordinator, reversible): Validator thresholds from VAL-1 stay PROVISIONAL and labelled (headroom 4 m, passage split 2 m, etc.); they are reported, not tuned to pass. Building embedding policy: a building base must not float above terrain and may be embedded on slopes (foundation below min terrain on footprint); 'sunk' = roof below ground at any footprint point is a failure; no uphill-embedding limit yet, measured only. VAL-2 (next): wall-closure test for portal cuts/elevated edges and an independent source reader (road coverage vs source polygons).
- 2026-12-03 O (coordinator, reversible): coverage.ground_holes must not count plan areas covered by an owned at-grade deck surface (holes by design there); it counts plan areas with NO owned surface. To implement in VAL-2. M2-b's reporting of samples on elevated-end stations separately from landings is accepted provisionally pending independent review (M2-R).
- 2026-12-03 P (coordinator, reversible): footways/sidewalks/cycle paths get a walkable-only surface class distinct from drivable "road"; road_road_steps (0.05 m) applies to drivable-drivable joints; kerb steps (observed in DTM, median 0.083 m) are explicit PHYSICAL features between classes with provenance (observed height where the DTM supports it, else inferred), never silently smoothed. Terrain default for adaptive mode is the greedy TIN at eps 100 mm (Rotterdam eps 250 fails the exact gate).
- 2026-12-04 Q (coordinator, reversible; evidence: research/notes/VERIFY-1.md, Codex+web search, one model family: input not authority): AHN5 is CC BY 4.0 (not CC0) and PDOK aerial 8/25 cm is CC BY 4.0: record attribution duties in terms registry (TODO: registry update). BAG is Public Domain Mark (consistent with registry). Norge i bilder is NOT open; no Norwegian imagery for derived geometry. N302:2025 exists publicly (effective 2025-02-21): replace 2015-draft values in markings conventions after reading it. Hoydedata DOM1 CC BY 4.0 (M3-V2, Geonorge record) vs VERIFY-1 'no product-level CC BY grant recovered' (INSPIRE noConditionsApply): CONFLICT, keep current use, re-check before any publication. NVDB Bru/markings NLOD confirmed. Open NL bridge inventory (all owners) not found; RWS WEGGEG structures layers are CC0 (candidate source for NL bridge/clearance data: evaluate).
- 2026-12-04 R (coordinator, reversible, DEDUCED): NVDB type name "Kulvert, plassp(111)" (cast-in-place culvert, name starts "Kulvert") maps to structure class culvert; add to the exact code list with source note. Erasmusbrug movable flag: BGT 'not movable' over 97% of deck conflicts with its known bascule span (HYPOTHESIS: inventory mislabel): keep movable=UNKNOWN until FIS/NDW or primary corroboration; never promote to 'none'. RWS GAR kunstwerkdeel layer licence UNVERIFIED: do not ingest into releases until verified. Evidence: handoffs/BRG-2-3.md.
