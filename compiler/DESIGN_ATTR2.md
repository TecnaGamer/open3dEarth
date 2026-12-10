# ATTR-2: registry-driven notices and per-record release pinning (2026-12-09)

Extends compiler/DESIGN_ATTR1.md. Code: `compiler/attribution.py`. Tests: `compiler/tests/test_attr2.py`.

## Root invariants
1. Every licence named in a NOTICE has a name and an http(s) URL taken from the terms record that governs the use.
   An id that no record defines and that is not a standard SPDX id fails closed (LICENCE_UNKNOWN).
2. Every `required_notices` entry of a used record goes into the NOTICE verbatim and only once (Copernicus Art. 6(a)-(e),
   including the 6(e) flow-down; Mapillary Terms s.11 logo and link, s.12, s.5.1).
3. A record's own `attribution` wording is a required credit only when the record says `attribution_required: true`.
   Otherwise (class A: CC0 material sets, public domain) it is a courtesy credit.
4. The attribution of a release is built from exactly the terms records that were in force when it was compiled.
   Records the release never reads may change. A change to a record it reads, or to which records cover one of its
   sources, fails.

## One mechanism for invariant 4 (replaces whole-registry digest equality)
The release already pins `config.terms_registry` (sha256 of registry.json). `compiler/terms/snapshots/<hex>.json`
holds the exact bytes of every registry version a kept release may pin (content-addressed, checked by hash). One
attribution run sends every registry read through `_Pinned`. Each read is answered by the current registry and must give
the same answer from the pinned snapshot. The reads are:
record content (canonical JSON), `covering(source_id)`, product checks and sidecar label mappings.
- Pinned digest == current digest: no snapshot needed (same as before).
- No snapshot for the pinned digest: TERMS_REGISTRY_MISMATCH (same as before: fail closed).
- Snapshot bytes do not hash to the name: TERMS_SNAPSHOT_CORRUPT.
- Any read differs: TERMS_RECORD_CHANGED. Recompile.
The output records `release_terms_registry` and `terms_records` (a digest per used record).
Rule for editors: whenever registry.json changes, copy the new file to `snapshots/<sha256>.json`. The test
`test_current_registry_is_snapshotted_and_snapshots_are_intact` enforces this.
The check is not weakened: it still compares whole records, so a wording, status or URL change in a used record fails.
Not changed: the compile action key still includes the whole-registry digest (pipeline_real.py, inside the
code_digest closure), so any registry edit still recompiles every region. Narrowing that key is a separate design.

## Licence resolution (`_licences`)
For an atom stated by the governing record: the name is the record's `licence_name` (single licence) and the URL is the
record's `licence_url` (split on " | " per atom for combinations). Only SPDX-table ids and `LicenseRef-*` may be defined
this way. Next comes the SPDX table: standard ids only, canonical URLs, plus a flag for no attribution duty. Last comes
the rules `licence_refs` (transformation grids, which have no record: `LicenseRef-US-NOAA-PD`). Upstream sidecar
labels resolve against the record that carries the derived document. A LicenseRef that the carrier does not state is
unknown.

## Other
- Adapter material sets: `build(texture_sets=...)` / CLI `--build-report`. Input is the BeamNG build report's
  `texture_sets_used` plus facade `material_library.sets`. A set maps to one record through rules `asset_hosts` and the
  record's single source prefix. Its licence must equal the record's. `<asset name>` in the record wording is expanded
  per asset.
- A used record must have status IN_USE or REGISTERED, and must grant offline_compile when it states permissions
  (TERMS_NOT_USABLE).
- `pending_owner_decisions` become unresolved items.
- Upstream leaf detection: an input named `laz` is not a leaf (the PLACE-2/KERB-1 sidecar shape).

## Failure cases covered
Unrelated record added or edited (stays valid). Used record edited, version-bumped or removed (fails). A new record
overlaps a used source's coverage (fails). A new label mapping for an upstream label (fails). Snapshot missing or
corrupt. Unknown record, upstream or grid licence id. EXCLUDED record. Asset with an unknown host, a wrong licence or
missing fields.
