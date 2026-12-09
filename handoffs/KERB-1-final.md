# KERB-1 final: curbs, raised walks, curb ramps and lidar widths for the generic profile (2026-12-09, opus)

Nothing committed. `<data>` = the data root. Labels: LOCAL-MEASURED, DEDUCED, ESTIMATE, INFERRED (release kind).
Design note (written before the code): compiler/real/DESIGN_KERB1.md. Checkpoints: handoffs/KERB-1-1.md.

## 1. Result
- Kerb release (region compiler/real/regions/fellspoint_place3_kerb1.json; same `name` as place3 because the derived
  vegetation document names its region): `<data>/out/kerb1/run2/releases/fc705d18a9fc...b4f9` (run3 = second fresh build, all 11
  files byte-identical, manifest included). Exact ownership gate OK (gate and policy files untouched, nothing weakened).
- Features: kerb 286 (119 kerb wall features = 16.0 km, 167 ramp returned-face features), footway 367 (incl. 167 ramp
  features), road 122 (car), terrain 40 (raised near curbs), buildings / trees / water as before.
- Curb face end heights in the release: min 0.060, p50 0.139, max 0.203 m; 0 wall ends in (0, 0.05] m (relcheck).
- Opt-in: params `kerbs_osm` (+ `walkable_class`) and input `kerb_obs`. Without them the code paths are no-op hooks.

## 2. Lidar measurement (scope addition) -> compiler/real/places/kerb_measure.py, <data>/derived/fellspoint_2026-12-08/kerb1
- Class-2 returns (1.09 M in the box), profile every 5 m across each OSM car way, +-6 m pooling, along-grade removed,
  per side a step fit with a +-0.3 m transition band (the curb is smeared over a few decimetres in the returns; a sharp
  step model measured only 6 cm median). Acceptance: >= 10 returns per window, sigma <= 5 cm, t >= 8, slopes <= 0.12,
  5-35 cm step. Way "measured" with >= 3 accepted stations per side. Deterministic (two runs, same sha256 9694d895...).
- LOCAL-MEASURED: 117 car ways; 64 measured = 7.33 km of 9.39 km of car-way centreline (78 %). 1884 stations; left
  1008, right 1102, both 783 accepted. Curb step at accepted stations p10/50/90 0.059 / 0.125 / 0.192 m.
  Release curb heights: 60 ways lidar median, 4 floored to 60 mm, 55 default 150 mm (ESTIMATE).
- Width error against the city Edge of Pavement layer (no licence, source date 2000: evaluation only, never an input;
  itself not ground truth), per car way, 58 ways with >= 3 reference stations, released width minus reference:
  before (place3 ladder) median -1.55 m, median |d| 1.55, mean |d| 3.16; after median +0.09, median |d| 0.56,
  mean |d| 2.04. Lidar-measured ways (44): median +0.25, median |d| 0.45; the 14 ways left on the ladder: median -4.39.
  Per station (both sides accepted, 507): median +0.20, MAD 0.30, 65 % within 0.5 m. OSM centreline vs reference mid:
  MAD 0.58 m -> per-side offsets are used (asymmetric buffer), not a symmetric width.
- Known measurement failure: South Broadway west carriageway (one lane + parking both sides) measures 6.2-6.5 m vs
  8.3 m reference: bimodal left edge (2.5 m in 13 stations, 4.6 m in 4); cause unknown (median islands, bump-outs or
  parked-car occlusion: HYPOTHESIS). Dual carriageways with a median: one curb pair per OSM way, fine per way.
- Intensity: asphalt road returns median 11.8k (p10 7.4k), sett 13.4k, concrete 12.8k, cobblestone 14.9k:
  overlapping, does NOT separate surfaces per station. Walk brighter than road in 55 % of stations (ratio > 1.3), so
  not a curb cue alone. Paint: returns within 0.25 m of primary/secondary centrelines vs 1-2 m off: same median and
  same share above 30k (0.7 % vs 0.8 %): no paint signal at this density and centreline accuracy.
- Not used: class-1 returns (many are ground-level on streets; would roughly double density; future work).

## 3. Geometry (DESIGN_KERB1 K1-K5)
- One local edit of the one ground: carriageway = ground_z unchanged; every other draped level-0 face = ground_z + o,
  o = h within 2.5 m of a kerb line, blending to 0 over 2 m (ESTIMATE); h per car way (lidar or default) via the
  nearest kerb segment. Kerb walls on every carriageway|raised edge (from the shared vertices: watertight), facing the
  carriageway (exact facing from oriented face edges).
- Crossings: 243 crossing points from OSM crossing ways / crossing nodes; 7 kerb=raised (no ramp); 167 ramps built
  (120 with OSM kerb=lowered, 47 untagged: INFERRED), 69 dropped because their zone overlapped another ramp (two
  crossings at one corner: a residual). Ramp = 2.0 x 1.8 m (+0.3 m flat), flush at the carriageway (exactly 0 on
  carriageway boundary vertices), margins on all four sides; every 0..h taper lies inside the ramp feature, the
  returned faces are its own kerb feature. Junction corners follow the carriageway union outline.
- Water: bank wall tops follow the land side (carriageway runs: ground_z; other runs: raised ground). Buildings: base
  unchanged (walls reach below the raised walk). Trees: placed on the shipped meshes; KERB-2 near_kerb rule applies.
- Fail-closed check (kept): a ramp face bordering another owner's raised ground raises AdapterError (it fired on the
  first compile: 15 edges where the carriageway was shallower than the ramp base; fixed by a carriageway-side margin).

## 4. VAL suite (validators, not the gate), place3 (before; PLACE-3 report, same validator code) vs kerb run2 (after)
Same check verdicts except none newly failing at check level; subcheck changes:
- better: drivable_slope 528 -> 20 m2 over limit (23 -> 8 features, max grade 15.0 -> 0.30); road_road grade breaks
  11 -> 2; centreline_profile 24 -> 22 lines.
- kerb_steps max step 0.011 -> 0.203 m (limit 0.25, PASS): the curbs.
- worse, declared kerb effects:
  - self_overlap_2p5d 4 -> 153 features: 149 are ramp features with overlaps of 2-7e-6 m2 along the returned edge (one
    owner holds two heights at one plan point; local-frame plan coordinates then differ by micrometres; DEDUCED, same
    mechanism as KERB-2 RC3). Validator owner could floor this; geometry unchanged.
  - step_edge_closure unclosed 2.9 -> 95.3 m (94.6 m below walk-step height, max 0.15 m): kerb segments within
    100 mm of a facade get no wall (would coincide with the facade, same facing); 93.1 m skipped (report).
  - buildings_ground sunk 3 -> 4 (raised walk around lidar-roof buildings; the walls still reach the DEM).
  - holes_below_floor 8619 -> 11608 (below floor, never a FAIL; kerb edges, as KERB-2 RC3).
- orientation_consistency: 2 inconsistent edges in run1 (probe-based facing), 0 after the exact facing fix (run2).
Reports: `<data>/out/kerb1/validate2.{json,txt}` (after), `<data>/out/place3/validate.{json,txt}` (before).

## 5. Identity (HEAD archive vs working tree, same region, `<data>/build/tmp/kerb1/ident.sh`, ident_status.txt)
- fellspoint_place3: all 10 non-manifest files identical. bergen_slice1_int3: all 13 identical.
- rotterdam_slice1_int3: all 13 non-manifest files identical.
- Manifests differ (code digests; terms registry gains a separate record us.usgs.3dep-kerb@1 so us.usgs.3dep@3 and
  every existing release keep their terms references).

## 6. BeamNG (adapter code not edited)
- `run.py build` from the run2 release (route fellspoint_fells1, --road-look granite_curb, --drop-trees all,
  level o3e_fellspoint_kerb1): exit 0, references OK, route pass. `run.py check --obstruction`: exit 0, pass, 0 hits
  (4536 candidates), 3 wheel lines with 0 gaps and 0 steps (max |dz| 4 mm). Output `<data>/out/kerb1/beamng2/`.
- First build (run1 release, trees kept): obstruction FAIL, 16 hits = one tree (see below), not a curb.
- Lane-to-kerb clearance on route fellspoint_fells1 (lane path vs kerb wall plan segments): min 2.23 m (s = 382 m), p05 2.60 m, 0 samples under
  1.0 m (half a car) or 1.1 m (the check's half width), junctions included (LOCAL-MEASURED, scratch kerbclear.py).
- Wheel lines (+-0.8 m): 0 gaps, 0 steps (curbs never under the wheels); the obstruction band starts 0.25 m above the
  road, so curbs (<= 0.20 m) are not "obstructions" by that check; the clearance above is the curb test.
- Pre-existing, not kerb-related: one tree proxy stands on a concrete-surfaced car road (instances treat only
  asphalt-like materials as carriageway: `concrete` is missing from CARRIAGEWAY) and is 0.7 m from the lane at
  s = 82 m; the same tree is in the place3 release. Built with `--drop-trees all` as FELLS-2 does.
- Adapter notes for the owners of road.py/build.py: the release now has real 6-20 cm steps and class `kerb` walls;
  road.py's visual kerb face (3-30 cm rule) and the released kerb wall coincide in place (visual only, no gate issue);
  road.py could skip its face where a released `kerb` feature exists. Ramp features are class `footway`, material
  `paved`, z_rule `kerb_ramp+dtm_field`.

## 7. Files (uncommitted)
New: compiler/real/DESIGN_KERB1.md, compiler/real/kerb_osm.py, compiler/real/places/kerb_measure.py,
compiler/real/regions/fellspoint_place3_kerb1.json, compiler/tests/test_kerb1.py, handoffs/KERB-1-1.md, this file.
Modified: compiler/real/scene_osm.py (width rung 0, kerb hooks), compiler/real/scene_no.py (3 identity hooks),
compiler/real/sources.py (kind kerb_obs, pinned), compiler/real/crs_evidence.py (kerb_obs verified like veg_obs),
compiler/terms/registry.json (+us.usgs.3dep-kerb@1), compiler/terms/attribution.json (its entry).
Not touched: compiler/ownership_exact.py, compiler/validate/*, compiler/adapters/*.
Tests: test_kerb1 14 OK (fail-first: on a HEAD archive 9 of the first 12 fail; the 3 gate fixtures pass on both: they
check the unchanged gate premise K2, incl. a deliberately invalid 60->0 mm taper between owners = DOUBLE_OWNERSHIP).
Also OK: test_place2, test_rev4 (after a getattr fix for its stand-in builder), test_attr1, test_evidence, test_kerb2,
test_m3k, test_fells2. Full suite not run. tools/check_public_text.py: clean on every file above.

## 8. Commands
```
PY=<data>/envs/py/bin/python; L="flock -w 3600 /tmp/o3e-heavy.lock nice -n 19 timeout 3600 prlimit --as=8000000000 env OMP_NUM_THREADS=2"
$L $PY -I -B -c "import sys; sys.path.insert(0, '.'); from compiler.real.places.kerb_measure import main; main()" \
  --region compiler/real/regions/fellspoint_place3.json --laz <data>/raw/lidar_fellspoint_2026-12-08/USGS_LPC_MD_4County_D24_18suj620490.laz \
  --osm <data>/raw/osm_fellspoint_north_2026-12-08/overpass.json --out <data>/derived/fellspoint_2026-12-08/kerb1 [--las <box LAS>]
$L $PY -I -B compiler compile-region --region compiler/real/regions/fellspoint_place3_kerb1.json --out <data>/out/kerb1/run2
$L $PY -I -B compiler validate --release <data>/out/kerb1/run2 --out <...>/validate2.json --summary <...>/validate2.txt
$L $PY -I -B compiler/adapters/beamng/run.py build --release <run2 release> --out <data>/out/kerb1/beamng2 --materials <data>/raw/materials \
  --route compiler/adapters/beamng/routes/fellspoint_fells1.json --road-look granite_curb --drop-trees all --level o3e_fellspoint_kerb1
$L $PY -I -B compiler/adapters/beamng/run.py check --package <data>/out/kerb1/beamng2/package --route <data>/out/kerb1/beamng2/route.json --obstruction
```
Private evaluation scripts (EoP layer) stay outside the repository (session scratch; numbers above).

## 9. Residuals / next
- 69 ramps dropped at corners where two crossings' zones overlap: merge them into one corner ramp zone.
- Kerb segments within 100 mm of a facade: open 0.15 m step (no wall); could lower those slivers inside one owner.
- Lidar: South Broadway west carriageway under-measured; add class-1 ground-level returns and a bimodality guard.
- Default (non-lidar) curb 0.15 m ESTIMATE vs local lidar median 0.125 m: consider the local median.
- Walk raise is a band edit (sidewalk at DEM + h near the curb); the DEM's own smeared curb is not removed.
