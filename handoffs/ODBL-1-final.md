# ODBL-1 final (designer, Claude Opus, 2026-12-09; round 3 redesign). Not committed. Not legal advice.

Trigger: two Codex reviews CHANGES-REQUIRED (reviews/ODBL-1-REVIEW-codex.md, -r2.md) and the owner decision
"License everything OSM-derived as ODbL" (relayed by the coordinator; NOT yet recorded in requirements/ or DECISIONS.md:
coordinator to record; it narrows decision X for OSM-lineage files).

Files: research/places/odbl1/DESIGN.md (rewritten); research/places/odbl1/DESIGN_v2_superseded.md (round 2 kept, with a
superseded banner). No registry, code or authoritative doc edited; no dataset downloads (only the DbCL licence page was
newly read this round). `python3 tools/check_public_text.py` passes on both.

## Root cause and redesign
Rounds 1-2 tried to make the Produced Work / Derivative / Collective classification machine-checkable per artifact
(HOLD leaks, self-referential digests, declaration-vs-declaration gates). Now ONE rule: a released file is ODBL iff
its build lineage has OSM/Overture-ODbL; SEPARATE files come from sandboxed stages with no OSM access; every input of
a public build must be allowed inside an ODbL release (so a misjudged SEPARATE file is still admissible); full-copy offer
(4.6(a)) at a write-once path keyed by a pre-assigned DBID, published and verified before dependent surfaces.

## r2 findings
1 fixed fact (direct readers facades()/trees()) / classification no longer applicable; 2 resolved by simplification,
Bergen/Rotterdam moved to a comparison note; 3 no longer applicable (no Produced Work claims, HOLD/E4 removed); 4 resolved
(DBID path, detached approvals, all producing stages before hashing, extract listed once), FK list still open for
implementation; 5 resolved (one admissibility question bound to input sha256, obligations checked in NOTICE), GLO-90 terms
open; 6 mostly resolved (inventory-generated notices, archive-only delivery, Overture template), video credit open;
7 resolved by simplification (invariant I4, sandbox separation, ablation, journal, offer-loss response); 8 fixed.

## New finding this round
ODbL 2.2(a)/2.4 do not license copyright in individual contents; proposed licence statement adds DbCL 1.0 for our own
contents (owner O2).

## Open
Owner O1-O5 (host/maintainer, licence statement, admissible sources, private facts and name/addr, counsel); legal Q1-Q5;
experiments E1 (ablation), E2 (notice screenshots), E3 (Overpass replay, needs network authorization). Next: Codex
review round 3, then owner.
