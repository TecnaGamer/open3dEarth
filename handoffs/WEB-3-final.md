# WEB-3 final (2026-12-14): stable-key facade seed (A), generic privacy-zone core (B), city build plan + job table (C).
Nothing committed. Detail and tables: research/places/web3/DESIGN_NOTES.md (A-C design first, sections C2 and 5 results).

## A. `--facade-stable-seed` (adapter, opt-in, default off)
- facade.py seed_keys (building| + sorted external keys; duplicate/missing -> + ECEF anchor), ecef_wall_key (house key from
  the wall's ECEF vertex mean, frame-free), Facades._seed; matlib.seed_of; build.py/run.py flag (needs --facades).
- Flags-off identity: pier1 + rotterdam_slice1 compile products, ledger and manifest identical to a clean HEAD archive;
  Fells flags-off adapter build 221/221 files identical. The `self._frame` shadowing defect (also reported by INSTR-2)
  was fixed at 21:35, before any result; the identity build was made after the fix; AST regression test added.
- Fells 1x1 vs 2x2 with the flag: L2 triangles 89.4 % on the 1 cm grid (WEB-2 19.2 %), 94.3 % within 1 cm; building
  and facade triangles 97.6 % within 1 cm (12.7 % without). Frame-free layout identical for 73.1 % of buildings: design
  criterion 99 % NOT met (same seeds, different element counts on some walls: frame- or context-sensitive placement;
  needs a global frame or frame-free placement tests). 105 triangles now kept by two chunks (stitch should dedupe).

## B. Generic zone core (`compiler.web build --zone-core generic --generic-build DIR`; default massing = WEB-2)
- Zone and the p(d) band buildings filled from a fact-free generic level of the same release (gate scan.generic_problems);
  scanner proves every non-base triangle meeting Z equals a generic-level triangle (5 mm, any vertex order) in a generic
  material (or its explicit tint alias), and refuses materials drawn only near Z. Fail-first tests: moved triangle,
  fact material, one foreign triangle, 2 mm inside Z, zone-only material, every fact input in the generic report.
- Scanner caught two real defects while building (fixed): quantisation margin of the proof set; 10 zone-only generic tints
  (a revealing marker) -> remapped to the nearest far-used look material with the same textures (2 cross-texture fallbacks).
- Site <data>/web3/site build 8a0941139ad21e71: 401 generic buildings, 692,758 generic triangles, scans clean.
  Browser (cold origin, visible tab): 16.53 MB / 177 requests, first frame 76 ms after reader start (start 102 ms after
  navigation), view complete 282 ms, 225.4 fps overview, 234.0 fps street 1.
- Leak: every simple estimator now no better than guessing (E1 no signal; E2-E5 146-512 m vs 255-322 m know-nothing
  baselines; WEB-2 blend E1 48 m). Not proven against an observer with ground truth (Fells: 1,160 of 1,179 buildings carry
  OPEN observed facts, so generic buildings stand out to someone who knows the street); city-wide the look is generic
  everywhere, so this vanishes (DEDUCED).

## C. City plan + job table (chunks.py: JobTable, run_jobs, kill_session, atomic_write, resumable build_run, peak RSS)
- Measured: build peak RSS 3.09 GB (0.375 km2 box), 1.81-2.07 GB (0.19-0.21 km2) -> 0.35 GB + 7.3 GB/km2 at Fells
  density. Memory, not halo overhead, limits the core: density-adaptive cores 512/768/1024 m, halo 128 m, 6 workers
  (8 when the BeamNG test machine is idle), soft/hard HOLD files, about 43 core-hours, 8.5-12 h wall (range 6-17 h),
  disk peak about 46 GB (compacted outputs) or 105 GB (today's pickles). Prerequisites before any city run: streaming
  stitch (today's stitch would need about 80 GB RAM), output compaction, crop terms rule, acquisition approval,
  scheduler signal handling (stopping the scheduler leaves running steps; seen and stopped by session).

## Tests and files
- compiler/tests/test_web3_seed.py 11 pass + 1 expected fail (the unmet 99 % criterion), test_web3_zone.py 21 pass,
  test_web3_jobs.py 18 pass; with test_web1/test_web2_edge/test_web2_chunks 91 pass. All three new files fail on HEAD.
  check_public_text clean on the new docs and code.
- Code: compiler/adapters/beamng/{facade,matlib,build,run}.py; compiler/web/{build,scan,chunks,__main__}.py.
- Shots: research/places/web3/shots/01_overview_east.jpg, 02_street1.jpg, 03_street3.jpg (0 of 20,634 zone + band
  sample points in each frustum).
- Data (<data>/web3, 1.6 GB): site, site.generic_alias.json (private to the build, not in the site), build_open,
  build_generic, chunks/s1x1v2 + s2x2v2 (owned pkl + texcache) + compare_*.json, ident/*.digests.json. Deleted: HEAD
  archive, flags-off builds, v1 chunk runs, chunk inputs. df /home: 313 GB free. Servers and browser tab closed (own pids).

## Owner questions
1. Generic zone core as the default for the public Fells site (the WEB-2 massing core stays available)?
2. Accept 73 % layout identity across chunk grids for now (97.6 % of facade triangles within 1 cm), or fund an adapter
   task for a global frame / frame-free placement tests before the city run?
3. City run prerequisites (streaming stitch, output compaction, crop terms rule) as the next tasks before acquisition?
