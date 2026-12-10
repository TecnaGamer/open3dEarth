# FURN-1 final: OSM street furniture (opt-in `--osm-furniture`), 2026-12-10

Role: designer and implementer, CPU only. Model: Claude Opus. Nothing was committed. No GPU was used and nothing was
copied to ~/bnge-tests. `<data>` is the data root. Labels follow AGENTS.md.

The design note and pre-registration are in compiler/adapters/beamng/DESIGN_FURN1.md:
- Sections 1-4 were hashed before any Fells build or render: sha256 1e1ef440...edaefd. The hash was re-verified
  unchanged at the end.
- Results are in section 5.
- Checkpoints: FURN-1-1 and FURN-1-2.

## 1. Mechanism
There is ONE new owner, compiler/adapters/beamng/osm_furniture.py, used with the flag `--osm-furniture SPEC` (kind
o3e-osm-furniture@1, sha256-checked).

What it builds:
- It takes OSM nodes within 60 m of the route lane and maps their tags to kinds: street_lamp, bench, waste_basket,
  bike_stands, bike_post, bollard, post_box, hydrant, planter, picnic_table.
- Every object is a procedural mesh with flat colours. Lamps are the FELLS-5 black post-top lantern, with no light
  and no emissive material.
- Each object gets one closed box collision proxy of 10 triangles, following the DEMO-13 and FELLS-5 convention.

Ownership: FURN-1 is the lowest rung.
- Order: release instances, then `--furniture`, then `--waterfront`, then FURN-1.
- A node whose key another owner's rule claims is refused, whether that owner built it or not.
- An object of the same family that another owner built within 2 m is also refused.

Gates, applied in this order:
- building (centre or plan corner)
- floor: the base is the lowest floor under the plan; a floor span above 0.2 m is refused
- carriageway (a bollard tagged motor_vehicle=no is exempt)
- 0.9 m ramp keep-clear
- lane envelope
- overlap with another object

Then route_obstruction runs over everything this module made. Every refusal is listed in build_report.json
`osm_furniture.dropped`.

Hooks are minimal:
- build.py: import, parameter, construct, build after waterfront, changes_geometry, readme.
- run.py: the argument.
- No code of the other tasks was touched.

## 2. Results (LOCAL-MEASURED; one build-look-fix round)
**Bars met:**
- B2: 0 objects inside buildings.
- B3: 0 objects on the carriageway.
- B4: 31 / 31 objects within 0.2 m of the baseline floor at the centre and all corners.
- B5: level triangles +1,842 (+0.083 %; 2,208,156 -> 2,209,998); all objects within their caps.
- B6: collision +310 = 10 x 31; the baseline collision is a subset in every tile; `check --obstruction` exit 0 and
  pass; `check --zip` ok.
- B7: the default output is byte-identical (Fells same flags and Rotterdam demo35, `diff -rq` empty).
- B8: two flagged builds are byte-equal (zip sha256 equal).
- B9: fail-first holds (HEAD: 1 error, module absent); test_furn1 13 OK; test_demo13 14, test_fells5 13 and
  test_demo2 14 OK.
- B10 (renders): met by eye, with caveats.

**Bar missed:**
- B1: 31 / 43 eligible = 72.1 %.
  - Missed kinds: bike_stands 4/8, bike_post 4/7, waste_basket 4/7, post_box 1/2, hydrant 0/1.
  - All 12 misses are nodes whose centre lies on a released car-road surface (11) or straddles a step (1).
  - Possible causes: in-street placements (HYPOTHESIS), OSM position error, or over-wide release road widths.
  - Not tuned.

**Objects built by kind:**
- FURN-1: street_lamp 3, bollard 11, waste_basket 4, bike_stands 4, bike_post 4, planter 2, bench 1, post_box 1,
  picnic_table 1, hydrant 0.
- The FELLS-5 waterfront built lantern_lamp 37, bollard 60, bench 17 in the same level. FURN-1 left it 28 lamps,
  16 benches and 1 bollard.

**Level:**
- `<data>/out/furn1/o3e_fellspoint_17.zip`, 166,643,770 B.
- sha256 a007e4d4071d393cdb3785527167d31927cc1a113e9a73f4e7f54696fb2c8146.
- Build wall time 244.1 s (`<data>/out/furn1.build_timing.json`); round 1 took 286.8 s.
- Flags: the GEN-4 set (TEX-1 flags + `--material-library` + `--facade-order`) plus `--osm-furniture
  <data>/derived/furn1_2026-12-10/osm_furniture.json`. No PAV-1, MARK-2 or HGT-1 flags.
- The build ran from a snapshot of the working tree (other tasks' uncommitted code was present but its flags were
  off).

**Fix round:** the report gained `dropped`. Geometry was unchanged.

**Process note:** heavy jobs were SIGSTOPped during a game test, which held the lock. The first baseline build hit
the flock timeout, and the second was killed by `timeout` while stopped. My own misordered chain was stopped
(only my PIDs) and re-run in order.

## 3. Still wrong / open
- Few new lamps: the Thames St / Broadway Square front is already the waterfront's.
- The 12 on-carriageway nodes need a photo check. The keys are in `dropped`; one candidate fix is to measure the
  release road widths.
- Facade relief near walls is not tested.
- Lamp height is a fixed 3.9 m ESTIMATE. Colours and shapes are INVENTED.
- There is no in-game look yet.
- The output is OSM-derived (ODbL; ODBL-1 parked).

## 4. Commands (repository root; W = `<data>/build/tmp/furn1`)
```
$W/run_furn1.sh snap failfirst tests        # snapshots (base = new tree minus FURN-1 via hooks_*.patch), fail-first
$W/run_furn1.sh build check zipcheck base   # flagged build + checks, baseline without the flag
$W/eval_furn1.py <new_tree> <data>/out/furn1 <data>/out/furn1_base $W/eval2.json   (python -I -B)
$W/render.sh <out> <dest>; $W/pairs.py $W/r2_base $W/r2_new $W/r2_pairs
$W/run_furn1.sh det ident_fells ident_rot   # determinism, Fells and Rotterdam byte identity
```
- Deletable outputs: `<data>/out/furn1_base`, `furn1_det` and `furn1_ident/`.

## 5. Files (uncommitted)
- New: compiler/adapters/beamng/osm_furniture.py, compiler/adapters/beamng/DESIGN_FURN1.md,
  compiler/tests/test_furn1.py, handoffs/FURN-1-{1,2,final}.md.
- Modified (FURN-1 hunks only): compiler/adapters/beamng/build.py, compiler/adapters/beamng/run.py.
- DESIGN.md has no pointer yet, because it is a shared file that other tasks are editing. The coordinator may add
  one.
- Data: `<data>/derived/furn1_2026-12-10/osm_furniture.json`.
