# EDIT-25 DESIGN: the closed shareable package (scope cut after four privacy rounds)

Owner decision (item 33d): the live editor session is NOT a sharing boundary (127.0.0.1, per-launch token, single user). Sharing/export
goes through a fresh CLOSED package that is BUILT, not filtered, and only that package is privacy-scanned. Inputs read: EDIT-23 REVIEW
(round 4, 8 findings), EDIT-19/21 designs, ui/privacy.py, ui/compile_job.py, ui/server.py, safeio.py, product_formats.py.

## Root invariant (DEDUCED from the four rounds)
Each round found a new place where a denied or out-of-window fact rode along in something that was FILTERED (the manifest scene report, Arrow
schema metadata, GLB bounds, provenance attributes). Filtering enumerates what to remove; a build enumerates what is allowed. Therefore:

  I1  A package contains ONLY what a closed projection builds. Nothing is copied from a release by name; every byte of the package is
      generated from decoded, typed values (manifest from an allowlisted field set; Arrow regenerated from decoded records; GLB the one
      shipped visual product, accepted only after the closed-vocabulary check).
  I2  The package is judged from its own bytes (plus the region and the pinned denylist): `scan_package(files)` passes or fails with no
      reference to the source release. The builder runs it on its output; the CLI runs it again on the bytes it wrote to disk.
  I3  Every string of the package is scanned after NFKC + removal of Cf/Cc + full Unicode case folding; denylist keys are folded the same way.
  I4  OSM-shaped ids (way/N, node/N, relation/N) appear only as external keys of features that are IN the package; source-id provenance
      attributes are not shared at all.
  I5  Geometry is judged as numbers: every vertex in the window; GLB declared bounds EXACTLY equal the float32 extremes read as float64.

## ONE authoritative mechanism (compiler/ops/export_package.py) and what it replaces
`build_package` (the single builder) + `scan_package` (the single scanner) + `write_package`/`export` (atomic write + re-scan from disk) + CLI
`python -m compiler ops export`. For SHARING it replaces the use of `privacy.Seal.check_release` + the release directory as the unit of
sharing (Seal stays the editor-session gate; it is not extended; privacy.py is frozen in this task).

## Package layout (exactly three files, directory holds nothing else)
- manifest.json = `o3e.package/1`, keys EXACTLY {schema, schema_version, region, bbox_mm, crs_epsg, vertical_epsg, profile, frame{digest,record},
  compiler, builders{features,visual}, inputs[{name,source_id,licence_id,digest}] (ops layer excluded), products{features.arrow,visual.glb: {sha256,size}}}.
  No scene report, no relations/observations/identity/ledger, no companion product refs (collision, assets, instances, provenance), no `config.params`.
- features.arrow = pf.features_arrow(records from decode, attributes in DROP_ATTRS removed). Before decoding, the SOURCE Arrow must carry exactly
  the approved schema (== schema of `pf.features_arrow([], frame)`: schema metadata dict, field metadata, layout) and no record-batch custom
  metadata; else refused (product_formats accepts extra metadata: LOCAL-MEASURED that the old seal accepts it). Canonical form check: regenerated
  bytes == source bytes (an honest release round-trips byte for byte, LOCAL-MEASURED on the toy).
- visual.glb = source bytes, accepted only if `privacy.check_glb` (FoldedDenylist as `deny`, so the same fold rule applies inside it) passes
  AND `exact_bounds_problem` passes (float64 equality; the writer emits float(float32)).

## DROP_ATTRS (closed provenance rule)
coastline_ways (EDIT-23 1), corridor_v1, removed_on_structures, nvdb_portal_structures, bag3d_part_ids: lists of SOURCE record ids that
helped build a feature. Not content, not needed by a viewer, the only attributes that name other records. Dropped by the builder; their
presence in a package is a scan failure. Any OTHER attribute string naming way/node/relation N must match a package external key (I4).
Residual (HYPOTHESIS): an id of a non-OSM shape (e.g. an NWB/NVDB id) in an attribute NOT on this list passes unless it is on the denylist.
`osm_name` etc. are public tags and kept.

## Source fixes (so the editor session and every ordinary compile stop leaking, not only the package)
1. Finding 1: `sources_no.sea_polygon_ways` returns (sea, votes, ways) where ways = keys of coastline records whose clipped line has positive length
   inside the window, i.e. exactly the ways that enter the noding that makes the sea. `scene_no` stores it (`sea_ways`) and writes
   `coastline_ways` from it. `sea_polygon` keeps its 2-tuple API (same code path). Regions without out-of-window coastlines: identical output.
2. Finding 2: the scope file, layer snapshot and its sidecar live in a mode-0700 directory `<data-root>/.o3e-scope-<random>` created exclusively
   via mkdirat on a descriptor, OUTSIDE `<out>`; removed with rmtree on the descriptor and its ABSENCE verified right after the child exits and
   before the result is examined or any status set; on a start failure the same removal runs in `finally`; a removal failure fails the job.
   `--out` equal to the data root disables compile (the scratch would sit inside the output). merge.py is unchanged (it reads
   `<snapshot>.scope.json` beside the snapshot, and the snapshot moved with it).

## Failure cases considered
partial write (tmp dir + rename, rescan after write, removal on failed scan), crash during write (hidden `.name.<rand>.tmp` only; never the final
name), crash of the editor mid-compile (a stale `.o3e-scope-*` in the data root, 0700, never in the output tree: RESIDUAL, not swept), existing
destination (refused), symlinked release files (O_NOFOLLOW, regular files only), extra files in a package dir (refused), reused/stale release
(name must equal the manifest digest; products must equal their manifest digests; identity must equal the window), wrong region/CRS/frame (refused),
features outside the window (refused, not filtered), cross-platform (no platform-specific bytes; /proc/self/fd is already a precondition of safeio).

## Measurable acceptance (tests: compiler/tests/test_edit25.py, 13 tests)
- foreign release with ONLY denied Arrow metadata mutated (schema key, approved key with denied value, field metadata, batch metadata): old seal
  accepts (LOCAL-MEASURED), export refuses, scanner refuses a package carrying it.
- straße/strasse both directions, zero-width and full-width spellings, boundary `strasse-90` not matched.
- sub-ULP accessor bound (float32-equal, float64-different) refused; honest GLB passes.
- coastline id of an out-of-window way (on no denylist) absent from every package byte; scanner refuses it under any attribute name.
- manifest closed (scene report, companion ref, extra input field, other region, denied text); product digest mismatch; missing/extra file.
- compile job: scope file never under `<out>` while the child runs, private dir is 0700, nothing left on done / failed / stuck-removal.
- ordinary-compile byte identity of sources_no/scene_no change on Fells pier1, rotterdam_slice1 (and bergen_slice1, the profile that uses the changed
  code) vs a clean `git archive HEAD` copy: see SCORES.md.

## Review-findings disposition
Made MOOT for sharing by the package (the session is no longer the boundary): 3 (package-wide guarantee: built and scanned as a whole; Arrow
metadata, manifest scene report and companion refs cannot ship), 8 (GLB float32 narrowing: the package check is float64-exact), 5 (case fold: the
package scan folds; the LIVE session `check_layer`/egress still use privacy._norm, which only matters if the session is a boundary, which it is not),
4 (startup ops sidecar identity: the package carries no ops input and no layer; only matters for what the editor serves in-session), 6 (sculpt path
coordinates: in-session only; the package contains no op layer).
FIXED at source: 1, 2.
STILL NEEDS A LATER ROUND: 7 (Reload shows an error snapshot: UI correctness, Fable UI build), 6 and 4 if the session is ever made a sharing boundary again
(sculpt paths in the seal walk; sidecar digest compare), and the unwired terrain private-zone predicate (TERRAIN-2 finding 4) which concerns what is COMPILED
from private terrain, not what the package carries. Also the stale `.o3e-scope-*` sweep after a hard crash.
