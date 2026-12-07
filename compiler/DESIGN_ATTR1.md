# ATTR-1: attribution and licensing manifest from release provenance

Requirement: USER_DIRECTIVE 2026-12-06 (licensing), BACKLOG ATTR-1. Not legal advice.

## Invariant
For one verified release, the manifest lists EVERY contributing source with version, URL, licence and mandatory
attribution, or nothing is produced. Open licence questions are carried as `unresolved`, never decided.
`distribution_status` is the constant `BLOCKED`; no code path emits another value.

## Ownership (one mechanism)
- Release bytes (manifest + provenance.json) are the authority for WHAT contributed.
- `terms/registry.json` is the authority for the licence id of a source (unchanged here: editing it re-keys scenes).
- `terms/attribution.json` (new) is the only authority for attribution wording, links and unresolved items.
- Acquisition sidecars supply URL, version and retrieval time, accepted only if their bytes hash to the value the
  release manifest bound.
Replaces: nothing. The viewer's free-text attribution line stays as it is (residual).

## Placement: companion of the release, not a release product
A `derived_products.attribution` group would need edits to `real/pipeline_real.py`, which is part of
`code_digest()`: every region's scene key and release digest would change even with the product disabled. A release
directory also refuses unbound files. So the output is written OUTSIDE the release, bound to it by the manifest
digest (like `delivery.py`: a transform from the release, never a source of truth). Opt-in command:
`compiler attribution --release DIR --region R.json --data-root D --out DIR2`. No existing byte changes.

## Contributing set
1. manifest `inputs` (all declared scene inputs; may over-credit, never under-credit);
2. `config.derived_products.*.inputs` (e.g. OSM used only by markings);
3. terms of every observation and relation in provenance.json, and `terms.terms_used`;
4. upstream inputs recorded in derived-observation sidecars (recursive);
5. transformation grids in `config.coordinate_conversion.grids`;
6. imagery measurements embedded in markings values (`MEASURED-ONE-ROAD`): reported unresolved.

## Fail closed (AttributionError, no output; stale previous output removed first)
Release not intact; region/name/source_id mismatch; terms registry differs from the one the release was built with;
sidecar missing, changed, or lacking licence/attribution/URL; unknown or unverified licence label; terms key without
attribution rule; attribution-bearing licence without a mandatory string; provenance source neither declared nor
`o3e.derived`; terms used with no data source covering them; upstream licence not carried by the derived record;
AHN5/AHN6 data under a record that does not require its attribution; grid without licence data; output directory
inside the release.

One exception mechanism: `reviewed_labels` in attribution.json maps a sidecar that states its licence only as free
text, pinned to both the payload sha256 and the exact text sha256, and marked `REVIEWED_MAPPING` in the output. One
entry today (GeoTiles sub-tile 37HN1_08, upstream of the Rotterdam deck fits and canopy).

## Failure cases
Partial write: ATTRIBUTION.txt first, JSON last and binding the text digest. Reruns are byte-identical (no clock).
Local file paths are never written (only names, public URLs and digests). A later registry edit makes old releases
refuse (correct: their facts can no longer be shown to match).

## Acceptance
Unit tests in `tests/test_attr1.py` (synthetic releases, each invalid fixture rejected) plus a run on one existing
Bergen and Rotterdam release.
