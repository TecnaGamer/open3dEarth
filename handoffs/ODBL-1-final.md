# ODBL-1 final (designer, Claude Opus, 2026-12-09; round 2 after Codex CHANGES-REQUIRED). Not committed. Not legal advice.

Deliverable: research/places/odbl1/DESIGN.md (round 2, changelog table at the top mapping findings 1-8 to changes).
Review: reviews/ODBL-1-REVIEW-codex.md. Checkpoint: handoffs/ODBL-1-1.md. No registry, code or authoritative doc
edited; no dataset downloads (only licence and guideline pages and the Copernicus licence PDF were read).
`python3 tools/check_public_text.py` passes.

## Round 2 dispositions
All 8 findings ACCEPTED. Two have partial pushback recorded: (1) the direct-render mode exists in law but has no
instance in this pipeline (every OSM read goes through the scene compile); (4) byte identity of the offer is a project
control, not a licence requirement. Primary texts re-checked this round: ODbL s.1 (Publicly, Use, Convey in full), 4.7,
4.8 (no sublicensing), 5.1(c); Regional Cuts oldid 3986 ("at least a country"); Geocoding names-only clause; Produced
Work "alternations"; Attribution Guideline (database quotes un-stitched; printed-URL rule attributed to its section);
CC BY 3.0 s.4(a); NLOD 2.0 s.2 and s.9; Copernicus WorldDEM-30 Article 6(e) (PDF read with pdftotext); Overture
Transportation theme-level ODbL plus TomTom source line.

## Main design changes
Scoped classification and four use modes (M0-M3); per-type/property boundary table with UNPROVEN measurement cases;
artifact dispositions with HOLD for meshes/level pending extraction test E4 (A1/A2/A3); build-time db_inventory as the
one authority, output lineage, OSM perturbation rebuild + access trace; non-cyclic digest scheme (D_db, then R) and a
fixed 9-step build order; project retention policy separated from the legal duration question; per-input rights
decisions (interim: CC BY 3.0, NLOD, Copernicus out of fused public builds, incompatibility UNPROVEN); per-surface
notice table; G1-G18 plus a list of fixtures that must fail; experiments E1-E6; L1-L6 restated around artifacts and
phase 3 actors.

## Open
Owner O1-O8; lawyer L1-L6; E1-E6 not run (E6 needs network approval). Next: re-review by Codex, then owner review.
