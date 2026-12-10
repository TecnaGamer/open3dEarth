# ATTR-3 final (implementer, Claude Opus, 2026-12-09). Not committed.

Owner decision 2026-12-09 ("yes on 1 and 2"): (1) recompile Fells Point once; (2) per-file sidecars for the raw USGS
terrain and lidar files. `<data>` = the private data root. No code was changed. Changed files: docs/DATA_LICENSING.md
(new section "Acquisition sidecars"), this file. Not touched: registry.json, attribution.json, attribution.py, the
beamng adapter, G6, validate.

## 1. Recompile (LOCAL-MEASURED)
Command (cwd = repo; lock held 03:37:04Z to 03:38:18Z UTC, no wait):
```
flock -w 1800 /tmp/o3e-heavy.lock sh -c 'nice -n 19 <data>/envs/py/bin/python -I -B compiler compile-region \
  --region compiler/real/regions/fellspoint_place3_pier1.json --out <data>/out/attr3/fells_compile'
```
- status OK. Compiler wall_s 73.1. Shell wall 74 s with a fresh output dir. The machine was under load from other
  agents' tests (load average about 25 on 16 cores). PIER-1 took 145 s.
- New release `9aab6865009dbd78fe05794a38b05569aa5d9ae4d4859c21b1ff559e75740a54`. The old one was `342b8ba8...` (PIER-1).
- The release hash changed. The cause is manifest.json only:
  - `config.terms_registry` / `terms.registry_digest` changed from 1b680b02... to 1812b6e9... (SRC-1/ATTR-2 registry).
  - `adapter.version.code` changed from bab68b8b... to e8bfa095....
- All 9 payload files are byte-identical to the old release (sha256 compared file by file): assets.glb,
  collision.o3col, features.arrow, instances.arrow, ledger.json, materials.json, ownership.json, provenance.json and
  visual.glb.
- The existing out/ levels built from 342b8ba8 (o3e_fellspoint_12 checked in its build report; others not checked)
  stay valid files. The geometry in
  their release inputs is identical (DEDUCED from the payload equality). A level rebuild from 9aab... was not run. Its
  build_report `release` field would differ.
- The old release still fails attribution with TERMS_RECORD_CHANGED us.usgs.3dep@3. This is expected.

## 2. Sidecars (data files in <data>, not in the repo)
Script: `<scratchpad>/make_sidecars.py`, run as `nice -n 19 python3 -I -B make_sidecars.py <data>`. It:
- reads the PLACE-1 folder manifest.json;
- checks the payload sha256 and size against the manifest;
- writes the sidecar with exclusive create (open mode "x").

Files written:
- `<data>/raw/lidar_fellspoint_2026-12-08/USGS_LPC_MD_4County_D24_18suj620490.laz.provenance.json`
- `<data>/raw/dem_fellspoint_2026-12-08/USGS_1M_18_x36y435_MD_4County_D24.tif.provenance.json`

Each sidecar has these fields:
- licence_id `LicenseRef-USGS-3DEP-Terms` (the record's id);
- attribution = the record's wording;
- terms_record `us.usgs.3dep@3`;
- url, bytes, retrieval time and Last-Modified, copied from the manifest;
- source_version;
- terms_quote: the useconst text, labelled PUBLISHED for the LAZ (its own tile_metadata.xml) and DEDUCED for the DEM
  (same project; the DEM's own metadata was never read);
- public_domain_quote.

The manifest's free-text licence was not parsed.

Coverage check:
- us.usgs.3dep@3 `products` name both raw files by name and sha256 as the sources of the covered derived files.
- Its evidence is the LAZ tile's own metadata. I re-read it: the useconst says acknowledgement "would be appreciated",
  modifiers must "describe the types of modifications", and users must not misrepresent the data or imply USGS
  endorsement.
- The record's licence_url page was re-read (WebFetch, 2026-12-09). Quote: "USGS-authored or produced data and
  information are considered to be in the U.S. Public Domain". Third-party material marked copyrighted is excluded. The
  page does not mention elevation or lidar.

Raw payloads and manifests are unchanged: sha256 of all 5 files before = after
(`<scratchpad>/raw_hashes_before.txt`). Nothing was deleted.

## 3. NOTICE (LOCAL-MEASURED; deterministic: a rerun is byte-identical)
```
nice -n 19 <data>/envs/py/bin/python -I -B compiler attribution --release <data>/out/attr3/fells_compile/releases/9aab6865... \
  --region compiler/real/regions/fellspoint_place3_pier1.json --out <data>/out/attr3/notice_tex1 --build-report <data>/out/tex1/build_report.json
```
(Run the same command without `--build-report`, with output to `<data>/out/attr3/notice_release`.)
- Outputs:
  - notice_tex1: ATTRIBUTION.txt e33f9556..., manifest 68cdbfb5....
  - notice_release: ATTRIBUTION.txt 2d527e6b..., manifest 9f39a43e....
  - Distribution status: BLOCKED.
- Contents:
  - OSM: required, 3 wordings.
  - USGS: the 3 modification statements are required (3dep, kerb, shore); the credit is courtesy. All 6 upstream
    entries resolve through the new sidecars (licence_id_source SIDECAR).
  - NOAA: GEOID18 grid us_noaa_g2018u0.tif, courtesy, LicenseRef-US-NOAA-PD. It is a transformation grid with no
    sidecar.
  - ambientCG (com.ambientcg@1): 12 courtesy credits from the TEX-1 build report.
  - Unresolved: ODBL_4_6_OFFER, ODBL_PACKAGE_CLASSIFICATION, ODBL_PACKAGING_DESIGN, USGS_PD_UNVERIFIED.
- Other SIDECAR_MISSING inputs: none left for this region. Its only upstream raw files are these two tiles. OSM
  overpass.json already had a sidecar. No other raw source is read by the release.

## 4. Credits the level o3e_fellspoint_12 would need (from <data>/out/tex1/build_report.json facades.observations)
The release NOTICE above covers only the release and the material sets. The level also ships facade facts that the
attribution tool does not read:
- Baltimore City Real Property: 1472 OPEN facts. Credit "City of Baltimore". The licence (CC BY 3.0, from the ArcGIS
  licenseInfo) has NO terms record. Gap.
- Mapillary: 189 PRIVATE facts (FELLS-3/4), with 32 per-image creator credits. They DO ship in level 12, which is a
  private build with open_only false. They need com.mapillary@1 s.11 logo and link, s.12 and s.5.1 if the level were
  ever distributed. They are not in the release, so they are not in the NOTICE.
- Maryland iMAP parcel points (SDAT): 282 PRIVATE facts, credit "State of Maryland". These come from the older
  md_parcels path, not FACT-1's us.md.imap-cama@1, which has no terms record path in level 12.
- OSM building tags: 98 facts, covered by org.osm@1.
- No CAMA (FACT-1) facts are in level 12.

## Open / residual
- USGS_PD_UNVERIFIED stays open. Closing it needs a new record version (us.usgs.3dep@4 with licence_quote and its
  caveat updated), a snapshot and a recompile. Caveat: "USGS-produced" was not verified for the DEM tile, and 3DEP
  lidar is often acquired by contractors.
- The attribution tool ignores build-report facade observation credits. A level NOTICE needs that input, plus terms
  records for Baltimore City Real Property and the old md_parcels source (or a switch to us.md.imap-cama@1).
- The release does not pin upstream sidecar bytes, only the payload sha256. An edited upstream sidecar would change the
  NOTICE silently. This is documented in DATA_LICENSING.md and not fixed here.
- Cosmetic: the USGS courtesy credit appears in 3 near-duplicate wordings, and the OSM credit in 3 wordings (known
  ATTR-2 residual). The licence name for LicenseRef-USGS-3DEP-Terms is shown as its id, because the record has no
  licence_name.
- check_public_text: docs/DATA_LICENSING.md and this file are clean. Not legal advice. Needs review by a different
  model family.
