# ATTR-2 final (implementer, 2026-12-09). Not committed.

## Done
- `compiler/attribution.py` reads licences from the registry (`_licences`). The name and URL come from the governing
  record (`licence_name`, `licence_url`; " | " splits the URLs of combined licences). The SPDX table is only a fallback,
  for standard ids: CC0, PDM, CC-BY-4.0, CC-BY-SA-4.0, NLOD-2.0, ODbL-1.0, CDLA-Permissive-2.0, Apache-2.0,
  DL-DE-ZERO-2.0. A `LicenseRef-*` is known only through its record, or through the rules' `licence_refs` for grids
  (NOAA). Everything else fails with LICENCE_UNKNOWN. This covers every licence id in the registry today.
- NOTICE content (manifest plus ATTRIBUTION.txt):
  - required credits, then `required_notices` copied verbatim from each used record and listed once (Copernicus
    Art. 6(a)-(e) with the 6(e) flow-down; Mapillary s.11 logo and link, s.12, s.5.1);
  - courtesy credits;
  - "What changed";
  - licence name and URL for each licence;
  - a block for each terms record;
  - the adapter's material sets;
  - unresolved items, now also including `pending_owner_decisions`.
- A record's own attribution wording is now required only when `attribution_required` is true; otherwise it is courtesy
  (fixes the SRC-1 note). CC0 material sets come from `build(texture_sets=)` or CLI `--build-report` (the BeamNG
  build report): they are courtesy only, with `<asset name>` filled in for each asset.
- Used records must be IN_USE or REGISTERED, and must grant offline_compile (otherwise TERMS_NOT_USABLE).
- Bug fix: an upstream input named `laz` was read as a leaf (UPSTREAM_UNBOUND on every PLACE-2/KERB-1/PIER-1 sidecar).
- Registry digest: design in `compiler/DESIGN_ATTR2.md`. There is one mechanism: `_Pinned` sends every registry read
  (record content, coverage, product check, label mapping) to the current registry. Each answer must equal the answer
  from the registry the release pinned. That registry is read from content-addressed snapshots in
  `compiler/terms/snapshots/<sha256>.json` (7 files: the 6 git versions from PLACE-2 onwards, plus the current one).
  - Records the release never reads may change.
  - A used record that differs fails with TERMS_RECORD_CHANGED.
  - A missing snapshot fails with TERMS_REGISTRY_MISMATCH, as before.
  - A snapshot whose bytes do not match its name fails with TERMS_SNAPSHOT_CORRUPT.
  - A test makes sure the current registry is always snapshotted.
- Also changed: `compiler/terms/attribution.json` (licence_refs for NOAA; asset_hosts for ambientCG and Poly Haven) and
  `compiler/cli.py` (`--build-report`). terms.py, registry.json, the pipeline, beamng, G6 and validate/policy were not
  touched. attribution.py and cli.py are outside code_digest(), so release digests are unchanged.

## Evidence (LOCAL-MEASURED)
- Fail-first: on the ATTR-1 code, test_attr2 ran 17 tests with failures=6 and errors=35 (counting subtests). The errors
  were LICENCE_UNKNOWN for CDLA, Apache, CC-BY-SA, DL-DE-ZERO and GEBCO, TERMS_REGISTRY_MISMATCH for the
  unrelated-record case, and unknown kwargs and keys.
- After the change, each module was run on its own and all passed: test_attr2 (18 tests), test_attr1 (25), test_rev4,
  test_fact1, test_src1, test_evidence, test_kerb1. The 165-test combined run with `-k` filters showed one failure,
  test_rev4.test_runs_without_the_grid. It is caused by the `-k` filter leaking into that test's inner loader, and the
  test passes when test_rev4 runs on its own.
- check_public_text: clean on the files I wrote. It flags cli.py lines 52, 56 and 80, which are existing `--data-root`
  defaults, not added here.

## Fells Point end to end (read-only on `<data>/out/pier1/compile/releases/342b8ba8...`)
- Real run: `TERMS_RECORD_CHANGED: us.usgs.3dep@3`. This is correct: SRC-1 added `status` to all 15 old records and a
  decision to org.osm@1, so every release built before SRC-1 must be recompiled once. The mechanism helps from now on.
- Diagnostic run (my scratchpad script; output in `<data>/build/tmp/attr2-fells/diag/`):
  - The release's own snapshot stood in as the current registry, and an in-memory status was added.
  - The flow then fails SIDECAR_MISSING on the raw USGS tiles. PLACE-1 stored a directory `manifest.json` with free-text
    licence text instead of per-file `.provenance.json` sidecars. This gap already existed and recompiling will NOT fix
    it.
  - With in-memory stand-in sidecars, the NOTICE is complete: OSM required credit, USGS modification statements
    required, USGS credit as courtesy, the NOAA grid licence known (courtesy), and the LicenseRef URLs.
  - The real build report resolves to 6 ambientCG sets (com.ambientcg@1).
- Needed for a real Fells NOTICE:
  1. Recompile (not run). Command: `cd <repo> && nice -n 19 <data>/envs/py/bin/python -I -B compiler compile-region
     --region compiler/real/regions/fellspoint_place3_pier1.json --out <data>/out/attr2/fells_compile`. The PIER-1
     compile of this region took wall_s 145 s; a new output dir has no cache, so it may take longer.
  2. Per-file sidecars for the two raw USGS files (licence_id LicenseRef-USGS-3DEP-Terms, attribution, url, sha256), or
     teach attribution to read the PLACE-1 directory manifest. Either way, the free-text to LicenseRef mapping needs a
     reviewed decision. I did not do this: it is outside scope and it is a licensing judgement.
  3. Then run `compiler attribution --release <new> --region ...pier1.json --out <dir> --build-report
     <data>/out/pier1/beamng/build_report.json`.

## Open / residual
- The compile action key still contains the digest of the whole registry, so any registry edit still recompiles every
  region. Narrowing that key needs pipeline_real.py and is a separate design.
- Rules mandatory lists still repeat the notice text. Code removes the duplicates; the data duplication remains.
- `<edition year>` in the GEBCO wording is left as is (ORG_GEBCO_GRID_U1).
- The SPDX table names and URLs are standard knowledge and agree with the registry's URLs for those ids (DEDUCED). They
  were not fetched again.
- Needs review by a different model family. Not legal advice.
