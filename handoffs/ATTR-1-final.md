# ATTR-1 final (implementation, 2026-12-07). Not committed.

## Done
- `compiler/attribution.py`, rules in `compiler/terms/attribution.json`, CLI `compiler attribution --release DIR
  --region R.json [--data-root D] --out DIR2`. Design: `compiler/DESIGN_ATTR1.md`.
- Output: `attribution_manifest.json` (sources, versions, URLs, licences, upstream inputs, grids, mandatory and
  courtesy strings, unresolved items) + `ATTRIBUTION.txt`. `distribution_status` is the constant BLOCKED.
- Opt-in companion bound to the release manifest digest, NOT a release product: an in-release derived product would
  need edits to `real/pipeline_real.py` (inside `code_digest()`), changing every region's release digest even when
  disabled. No file in a digest closure was edited (`cli.py` is not imported by any generator or validator; DEDUCED
  from grep). `registry.json`, `ownership_exact.py`, `validate/policy.py` untouched.

## Evidence (LOCAL-MEASURED)
- `tests/test_attr1.py` 25/25 OK; first run failed (module absent). Invalid fixtures are each rejected by code.
  `test_int3.py` 47/47 OK. Full suite not run.
- Run on existing releases `out/int3/rot_c/releases/f0498192...` and `out/int3/ber_c/releases/7b87edd8...`: both OK,
  BLOCKED, no local paths in the JSON. Outputs in `/home/tecnagamer/open3dearth-data/build/tmp/attr1-{rot,ber}/`.

## Needs owner / reviewer attention
1. First Rotterdam run failed closed: GeoTiles sidecar `cache/tools1/dl-ahn4t-37HN1_08` has no `licence_id`, only
   licence text. I added a reviewed mapping pinned to payload and text sha256 (CC0-1.0 AND CC-BY-4.0, marked
   REVIEWED_MAPPING). This is my reading of that text; reviewer should confirm or drop it.
2. Rotterdam markings use values measured on PDOK aerial imagery with no terms record: unresolved
   PDOK_ORTHO_MEASUREMENT.
3. NVDB shows NLOD-2.0 with status UNRESOLVED (candidates 1.0, 2.0); the mandatory string keeps the recorded "2.0".
4. Attribution wording for 3DBAG, GeoTiles, OSM and AHN5 comes from the repo's licensing docs or my phrasing from
   them; no web page was re-read. AHN5 has a rule but no registry record, so AHN5 input fails closed today
   (UNKNOWN_TERMS); adding the record changes the registry digest.

## Residuals
- Enforcement is only in this command: `compiler package` and the viewer do not require or ship the manifest, and the
  viewer line still lacks "©Kartverket". The viewer file is outside `code_digest()`, so it can be fixed cheaply.
- Upstream (pre-derivation) sidecars are checked by payload sha256 only; their URL/licence text is not release-bound.
- A release built with an older terms registry is refused (e.g. `out/current/*`).
- All declared inputs are credited, whether or not a delivered feature used them (over-credit by design).
- Mandatory list holds near-duplicate wordings (registry, rule and sidecar strings are all preserved).
- BACKLOG ATTR-1 status not updated (shared doc).

## Continue
Independent review (different model family); then decide whether `package` must refuse without a matching manifest.
