# PLACE-2 final: Fells Point (Baltimore) release through a country-neutral `generic` profile

Date 2026-12-08. Role: designer and implementer (compiler). Nothing committed or pushed. `<data>` = the data root.
Labels: PUBLISHED, LOCAL-MEASURED, DEDUCED, ESTIMATE, HYPOTHESIS.

## 1. Result
- Release (fresh build, gate OK): `<data>/out/place2/fells_rerun/releases/9add82f09f9813781dbb047e8eef06db2ec93c850ff39bc2bcbacece4e01924e`
  Files: features.arrow, visual.glb, collision.o3col (v2), ownership.json, provenance.json, instances.arrow,
  assets.glb, materials.json, ledger.json, manifest.json (25.1 MB). Same format the BeamNG adapter reads:
  `compiler/adapters/beamng/release.py` `Release(...)` loads it without error (LOCAL-MEASURED, working-tree reader).
- Features 1,619: building 695, road 268 (car and walk/cycle surfaces), road_centerline 103 (lines), terrain 25,
  water 1, bank_wall 1, tree 526 (instances). Kinds: 1,516 INFERRED, 103 OBSERVED (centrelines). Relations 0.
- Exact ownership gate: OK (1,737 stacked pairs counted). verify-region: OK. Two fresh builds byte-identical
  (`<data>/out/place2/fells_determinism.txt`, 10 of 10 files). Compile wall time 13-22 s.
- Terms used: org.osm@1 (ODbL; distribution decision still OPEN, as for Bergen), us.usgs.3dep@1 (new).
- Missing on purpose (reduced, honest): bridges, tunnels, piers, kerbs, markings, furniture, facade observations,
  orthophoto, sett/brick ground materials, any city or Maryland data.

## 2. Rotterdam and Bergen unchanged (I5)
HEAD trees built from `git archive HEAD compiler` (scratch) vs the working tree, same command:
- Rotterdam (`rotterdam_slice1_int3.json`): all 11 non-manifest files byte-identical (assets.glb, bridges.json,
  collision.o3col, features.arrow, instances.arrow, ledger.json, markings.json, materials.json, ownership.json,
  provenance.json, visual.glb). Bergen: all 6 identical. Manifest differs only in adapter.version.code /
  .adapters (new kinds dem, lidar_surface), terms registry digest, derived-product code digests, config.instances
  and product action keys (code digests are inputs of every key). Proof: `<data>/out/place2/identity_comparison.txt`.
- Code hashes at those builds: `<data>/out/place2/code_at_identity_builds.sha256`. After them only
  compiler/real/scene_osm.py changed (centrelines), which nl/no never import-execute beyond module load.
- Unit tests pinned on HEAD values: nl/no conversion-record digests, frame digests and the WGS 84 record are equal
  before and after (test_place2.TestExistingProfilesUnchanged).

## 3. What changed (files)
- New: compiler/real/DESIGN_PLACE2.md (design note, written first), compiler/real/scene_osm.py (OsmSceneBuilder),
  compiler/real/places/{__init__,derive}.py (offline derivation), compiler/real/regions/fellspoint_place2.json,
  compiler/tests/test_place2.py (22 tests).
- Modified: geodesy.py (us-utm10..19-navd88-geoid18 profiles, GEOID18 grid pin, Profile datum fields with ETRS89
  defaults, PROFILE_BY_CRS lookup for profile `generic`, WGS 84 record label per datum); coordinates.py (EPSG:6317
  NAD83(2011) frame contract); pipeline_real.py (profile `generic`); sources.py (kinds dem, lidar_surface; the latter
  pinned); assets/instances.py (existence_kind: OBSERVED only for nl, same values for nl/no); scene_no.py (two hooks,
  identity for Norway: _terrain_contrib, _bank_shore); terms/registry.json (us.usgs.3dep@1); terms/attribution.json
  (its attribution entry); tests/test_geodesy.py (see section 7).
- Not touched: ownership_exact.py, validate/policy.py, anything under compiler/adapters/.

## 4. Exact commands (repository root; PY=<data>/envs/py/bin/python)
```
# derivation (once; writes <data>/derived/fellspoint_2026-12-08/place2/, then pin its sha256 values in the region)
flock -w 900 /tmp/o3e-heavy.lock timeout 1800 prlimit --as=8000000000 nice -n 19 env OMP_NUM_THREADS=2 \
  $PY -I -B -c "import sys; sys.path.insert(0, '$PWD'); from compiler.real.places.derive import main; main()" \
  --region compiler/real/regions/fellspoint_place2.json \
  --dem <data>/raw/dem_fellspoint_2026-12-08/USGS_1M_18_x36y435_MD_4County_D24.tif \
  --laz <data>/raw/lidar_fellspoint_2026-12-08/USGS_LPC_MD_4County_D24_18suj620490.laz \
  --osm <data>/raw/osm_fellspoint_2026-12-08/overpass.json --out <data>/derived/fellspoint_2026-12-08/place2 \
  --workdir <scratch>/derive_work
# compile, verify, validate
flock -w 3600 /tmp/o3e-heavy.lock timeout 1800 prlimit --as=8000000000 nice -n 19 env OMP_NUM_THREADS=2 \
  $PY -I -B compiler compile-region --region compiler/real/regions/fellspoint_place2.json --out <data>/out/place2/fells_rerun
$PY -I -B compiler verify-region --region compiler/real/regions/fellspoint_place2.json --out <data>/out/place2/fells_rerun
$PY -I -B compiler validate --release <data>/out/place2/fells_rerun --out <...>/fells_rerun_validate.json --summary <...>.txt
# tests
$PY -I -B -m unittest discover -s compiler/tests -t . -p test_place2.py   (also test_geodesy, test_bergen, test_m3v,
  test_evidence, test_attr1, test_coordinates: all OK)
```
Note: `python -I -B -m compiler...` does not find the package (isolated mode puts no cwd on sys.path); the CLI form
`$PY -I -B compiler <cmd>` works.

## 5. Measured vs inferred
- Geodesy (PUBLISHED via PROJ 9.8.1 proj.db): EPSG:6347 + NAVD88 -> EPSG:6319 = "Inverse of UTM zone 18N + Inverse
  of NAD83(2011) to NAVD88 height (3)", 0.015 m, grid us_noaa_g2018u0.tif. Independent check (inverse UTM +
  numpy bilinear on the grid file) agrees within 1 mm (test). Frame: EPSG:6317 NAD83(2011), epoch 2010.0.
- OSM -> NAD83(2011): PROJ's "Inverse of NAD83(2011) to WGS 84 (1)" (2 m accuracy), recorded in the report.
  Alignment scan of 631 OSM footprints against lidar-elevated cells: 0.9852 at zero shift, best 0.9856 at
  (0, +0.75 m): no measurable offset, but the test is insensitive (LOCAL-MEASURED, weak).
- DEM: USGS labels it EPSG:26918; treated as EPSG:6347 by an explicit region equivalence (DEDUCED: produced from the
  same NAD83(2011) lidar project). Vertically: DEM minus lidar ground class median -1 mm, p05 -34, p95 +36 mm over
  675,309 points (LOCAL-MEASURED). Source origin float noise ~0.03 mm rounded to the metre grid (recorded).
- Terrain and every road surface: DEM only, 2 m drape cell (terrain.build_field needs an even multiple of 1 m).
- Buildings (695): roofs separated from other returns by footprint mask (shrunk 0.5 m) + at least 2.5 m above the
  DEM + coverage >= 50 % of cells; p70 of the 0.5 m max-z raster of class-1 returns. 691 lidar heights, 1
  building:levels, 3 type defaults (all labelled; lidar heights still INFERRED because the separation is a rule).
  10 footprints modified by the sliver cleanup (INFERRED, attribute footprint_clean_move_mm).
- Road widths (275 candidates): OSM width tag 4, lanes x 3.0 m (+2.4 m per tagged parking side) 57, class default
  214 (ESTIMATE table in the region). width_rule and width_evidence on every road feature. Private evaluation only
  (not a release input): against Baltimore Edge of Pavement polygons on 62 car ways the ladder is narrower: median
  -1.83 m, mean |d| 6.0 m; lanes rung median -1.57 m. Parameters were NOT tuned to that unlicensed layer.
- Sea: OSM coastline polygon 22,272 m2 (the DEM's hydro-flattened water covers 21,325 m2 at -0.30 m). Water level
  +0.070 m NAVD88 = median of 41,536 lidar water-class returns (one tide state, December 2024). The DEM's own
  flattening level (-0.30 m) disagrees by 0.37 m: open question.
- Trees: 2,142 candidates in the derived document (most are roofs: no building class); 526 emitted after the instance
  step's exclusions (1,516 on or near buildings, 67 box edge, 18 carriageway, 15 water); existence INFERRED.
  Private evaluation: 166 of 526 within 3 m of a city tree record (242 within 5 m); all 24 OSM trees have one within
  3 m. So roughly a third to a half are real trees (ESTIMATE): the rest are likely vehicles, roof parts outside
  OSM footprints, boats or masts.

## 6. Validators (VAL suite, unchanged; not the compile gate) on the delivered release: FAIL (exit 1)
PASS coverage. FAIL: geometry (17 down-facing near-vertical wall/roof triangles in 6 buildings and 3 roof
self-overlaps of <= 2.1e-5 m2; source footprints are clean, HYPOTHESIS: mm-length ring segments inserted by the
level-0 arrangement, tilted by quantisation), continuity (10 road joints over the grade-break limit, max 0.18;
centreline_profile 17 of 103 lines, 13 with samples off the surface), ground_contact (2 buildings sunk),
connectivity drivable_slope (457 m2 of 53,861 m2 over the slope limit, max grade 15: buffers over quay or kerb
edges in the DEM), wall_closure (bank 91 m unclosed with <= 0.11 m steps; one 2.9 m step edge). For comparison the
HEAD Bergen release fails more checks under the same suite (coverage, clearance, bridges, slope 33,720 m2, ...);
reports: `<data>/out/place2/fells_rerun_validate.{json,txt}`, `head_ber_validate.{json,txt}`.

## 7. Gates and tests
- Exact gate first FAILED (4 DOUBLE_OWNERSHIP: 3 building x building, 1 bank_wall x building). Fixed in the
  generator (footprint cleanup; no bank wall along building pieces, shore building walls to the water level), not
  in the gate. Fail-first: test_place2 on HEAD code: 13 of 20 failed; later sliver test shows the hazard exists
  without cleaning.
- test_geodesy.test_pinned_pipeline_equals_epsg_registered_operation: changed to append only the grid directories
  of the profiles it checks. With all 4 pinned grid directories on PROJ's search path (about 380 characters) PROJ
  9.8.1 no longer finds nlgeo2018 and picks a ballpark (3 dirs / 316 chars OK; LOCAL-MEASURED). The compiler never
  uses that search path (absolute grid paths). Same assertions; a reviewer should confirm this is not a weakening.

## 8. Downloads and outward reads (public, no account)
- https://cdn.proj.org/us_noaa_g2018u0.tif (16,742,155 B, sha256 fa9a407a...abce2, trust on first use) and
  https://cdn.proj.org/us_noaa_README.txt, into `<data>/cache/proj-data/us_noaa_*/` with provenance.json.
- Read-only web check (subagent) of the Baltimore Edge of Pavement item 3a93fdf9d4a341898b38e781b97dfe10: ArcGIS
  licenseInfo empty, Hub `openData: false`, `license: none`; portal listing unconfirmed (404). Hence excluded.
- Written next to raw data: `<data>/raw/osm_fellspoint_2026-12-08/overpass.json.provenance.json` (from manifest.json).

## 9. Licences and caveats
- us.usgs.3dep@1: LicenseRef-USGS-3DEP-Terms from the LPC tile metadata use constraints (acknowledgement
  appreciated; modifications must be described; no endorsement). US public-domain status NOT verified here; the DEM
  tile's own metadata was not read (DEDUCED same terms). Attribution entry lists it as unresolved.
- Not used, no stated licence or unreviewed custom terms: all Baltimore city layers, all Maryland iMAP layers, the
  2025 orthophotos. FELLS_POINT.md 3.3 claimed Edge of Pavement is on the open-data portal: not confirmed.

## 10. Adapter changes needed (not made; compiler/adapters/ is owned by others)
1. route.py `centerlines()`: accept source `org.osm.overpass` keys `way/<id>#cl[<part>]` (attributes osm_name,
   osm_oneway, osm_highway, part, width_mm, width_rule, width_evidence) in addition to `nl.nwb.wegvakken`; a route
   file of OSM way ids, e.g. Thames Street + South Broadway ways (the PLACE-1 route_lonlat.json can seed it). One-way
   from osm_oneway; there are no NWB jte ids, so joining must be geometric (JOIN_TOL_M already exists).
2. run.py: default route and level name are Rotterdam; pass `--route` and `--level` explicitly for this release.
3. ortho.py is RD-only (refuses non-28992 releases): leave `--ortho` off; road.py style `auto` must not assume NL
   (the frame record says NAD83(2011), crs_id EPSG:6317).
4. Materials: sett/cobblestone carriageways are released as `paved` (osm_surface kept as an attribute); a sett look
   needs a ground material on the adapter side.

## 11. Open questions / next steps
- Water level: lidar water median +0.07 m vs DEM flattening -0.30 m; a tide-gauge datum would settle it.
- Width evidence: no licensed surveyed carriageway outline exists; OSM width/lanes tagging or a lidar kerb detector
  would raise the rung. Ask the city about Edge of Pavement terms only with user approval.
- Trees: leaf-off lidar gives poor tree precision; a classified or leaf-on cloud, or a licensed tree register.
- Geometry validator findings in 6 buildings (section 6).
- ODbL decision (OSM features) still blocks publication.
