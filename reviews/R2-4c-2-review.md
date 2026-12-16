# R2-4c-2 review: reader.js `?bake=1` (S6-S12)

- TASK: R2-4c-2-review. Role: reviewer (read-only). Model: Claude Fable 5.2. Date: 2026-12-16, about 4:10 PM EST.
- Object: uncommitted working tree on base 48185ff (11 modified files, 3 new test files, notes, 2 handoffs).
- Spec: research/places/r2/R2-4c_PLAN.md S6-S12, A1-A9; R2-4_DESIGN.md section 10 items 7-9; residuals R1-R3 of
  reviews/R2-4c-1-review.md.
- Scratch: /tmp/claude-1000/r2-4c-2-review (scripts, logs, mutated reader copy). Nothing in the tree was edited.
- Not run by me: the full pytest reader suite (coordinator runs it), the full 33-tile ray corpus (I ran 2 tiles at
  full 1,000 rays and the rest of the bake test in reduced form), the A7 benchmark, any browser.

## Verdict: ACCEPT-WITH-RESIDUALS

No defect found in the shipped reader behaviour. Both resolved findings are sound. Residuals are four untested
checks, two acceptance-text changes the coordinator must record, and the browser gap (section 6).

## 1. Spec coverage (DEDUCED from the diff unless marked)

| Item | Result |
|---|---|
| S6 remove `fix=11` | Done. No `FX[11]`, `userData.ranges` or `effectiveFix(11)` left in reader.js; `KNOWN_FIXES` drops 11; a URL with 11 is ignored. Only historical docs still name it. |
| S7 flags, request, acceptance | Done. `layoutFor` is the only request rule (bake flag, quantisation, WebGL2, policy `v === 1`, node `fits` and `layout === 2`). Acceptance needs header = worker-reported layout, and either header = asked with no retry record, or a full 208 record (`asked 2, got 0, code 208`). |
| S8 `chunkBuild` | Done. Dispatch on `m.core.header.layout` only. One Mesh, one geometry, dense material array, group k = draw `firstDraw + k`, box/sphere from the chunk record, transform from the frame record. |
| D-4c-1 demotion | Done. A chunk whose materials disagree on `alphaTest > 0` goes through the same per-draw loop; counted in `bake.demoted`. |
| T-R15 transparent refusal | Done. Checked on the first chunk over all material names of the blob, before any Mesh; the tile object is never added to `root`. |
| S9 array consumers | Done: `texNeed`, `fadeSet`/`fadeClear`, profile `groups`. I found no other reader of `x.material` on chunk Meshes (grep of all 14 uses). |
| S10 warm | Done. Group count in the adaptive cost and in `learnWarmDraw`; `warmRender` is the only warm render call (both call sites); restore in `finally`. |
| S11 `S.pick` / `S.pickAt` | Done. Identity is (tile, class, src, material name); `feature: null`. The double-click handler uses the same `rayHit`. |
| R1 (c-1) worker retry asserts | Done (2 lines in r2_worker_test.mjs). |
| R2 (c-1) one cap source | Done. `index.objects.bake.max_groups` goes to `coreConfig.maxGroups`, the worker init and `readBlob`. No constant 24 in reader.js. LOCAL-MEASURED: mutant `capindex` (hard-coded 24) killed. |
| R3 (c-1) empty-class rule | Done. `geometryFrames` in frame_check.mjs is the one rule for both gates (absent class: no evidence; present and empty: veto). Fells: still 33 of 33 `fits` (LOCAL-MEASURED on the new index). |

One mechanism per rule: holds for request, dispatch, cap, warm render and empty-class. One exception, small:
the transparency fact is read from two places (`material(name).transparent || lib[name].transparent === true`);
the second clause is untested (section 5).

Layout-0 tiles in a bake scene: same per-draw loop as before, plus `userData.draw`. LOCAL-MEASURED in my reduced
run: mixed scene of 28 baked, 5 classic, 1 JS-path, 1 refused-208 tile gives 2,251 draws and 80,507,314 bytes.

A9 size: reader.js +116 / -50 (plan about +170 / -15). The deletions are over 1.5x; the implementer reported it.

## 2. The two resolved findings, judged independently

### (a) T-C2 cross-layout distance: SOUND, a corrected derivation

- D2 (design 10.2) is an absolute budget per reconstruction against the source: 3.1 mm at L0/L1, 2.0 mm at L2.
  The plan line "within the D2 budget of the layout-0 decoded positions" compared two lossy reconstructions with
  one budget. That is wrong: layout 0 has its own error up to about 3 mm, on a different lattice (DEDUCED).
- The correct bound is |p0 - p2| <= E0 + E2 (triangle inequality), with E0 <= D2 and E2 <= D2 each tested.
  The new test checks both layouts per vertex against the exact input. This is stricter than the plan line: the
  old line never tested layout 0 against the source at all.
- LOCAL-MEASURED by me, own script (`err.mjs`, production glue only, source = raw `decodeGeo2` / `hgrdDecode`
  output, not `checkFrame`), all 33 tiles, GEO2 and HGRD classes, f64 without f32 rounding:

| Tile | E0 mm | E2 mm | Cross mm | Limit |
|---|---:|---:|---:|---:|
| 1_-1_-1 (worst L1) | 2.974731 | 2.978470 | 5.915587 | 3.1 |
| 1_0_-1 | 2.908263 | 2.936233 | 5.824338 | 3.1 |
| 0_-1_0 GEO2 (worst overall) | 3.054994 | 3.054994 | 3.961074 | 3.1 |
| 0_0_0 GEO2 | 2.973159 | 2.973159 | 5.724178 | 3.1 |
| worst L2 GEO2 (2_-1_0) | 1.194446 | 1.194446 | 2.177401 | 2.0 |

  - Every tile and class is inside its own budget. My cross value 5.915587 equals the implementer's f64 figure;
    their 5.920410 and 2.986 / 2.992 include `Math.fround`, as their note says.
  - Not measured by me: the facade class (vertex order after partition); I rely on their table there.
- Two remarks:
  - `assert.ok(cross <= e0 + e2)` in the test can never fail (it is the triangle inequality on the same
    numbers). The real gates are the two lines above it. Harmless, but it is not evidence.
  - Margin is thin: 0_-1_0 is at 3.0703 mm with f32 rounding (frame record 3,071 um) against 3,100. Not new
    (R2-4b), but a slightly larger L0 piece in another city will not fit and takes layout 0.

### (b) A3, the 5 % ambiguity cap: replacement is SOUND; it does not hide a regression

- The cap fails on the frozen layout-0 geometry alone: 173-307 of 1,000 rays per L0/L1 tile meet the plan's own
  rule (edge or second hit within 3 steps; 3 steps is about 18 mm there). No baked tile is involved in that
  count. The cap was a wrong estimate in the plan, not a property the implementation can meet (DEDUCED).
- What the cap was for: to stop the test from passing by discarding rays. The replacement covers that differently:
  - both layouts' picks are checked against an independent face-interval lookup on every ray, ambiguous or not
    (`pick interval`). This is the check that catches a wrong group-to-draw mapping.
  - the ambiguity reason is computed for every ray, before and independent of whether the identity changed.
  - per-tile counts (classic rule, and symmetric rule) and the total of changed identities (13) are pinned
    exactly. No ray is redrawn or dropped.
- LOCAL-MEASURED by me (scratch test, tiles 1_-1_-1 and 2_-1_-1, full 1,000 rays each):
  - control reproduces their rows exactly: 275 / 275 / 0 changed, max 0.875327; 11 / 17 / 2 changed
    (both `origin`), max 0.893741; 0 wrong, 0 far.
  - mutant: grouped Meshes moved 1 m, direct transform assert removed from the test copy: killed (`hit/miss`).
  - mutant: grouped Meshes moved 3 steps up, same removal: killed; 755 stable rays logged over 2 steps and the
    pinned counts moved (277, 21 against 275, 17).
  - mutant `u.draws[k+1]`: killed (`pick interval`). Mutant wrong tile id: killed.
- Weak point to know: the excuse radius for `origin` and `seam` is the measured vertex movement between the two
  layouts, so a misplaced Mesh widens its own excuse. Only the pinned counts, the 2-step line and the T-C2
  transform asserts contain that. With the pins in place this is fine; a later change that loosens the pins to
  ranges would reopen it.
- Coverage is lower than the plan intended on L0/L1: 69-83 % of rays are stable there (97-100 % on L2). All 8 of
  those tiles had 0 changed identities even among ambiguous rays. Not measured by anyone: how many of the 2,251
  draws got at least one stable ray.
- The 8 `origin` flips are an artefact of the ray start (4 steps above the sampled face, sometimes inside another
  layer). HYPOTHESIS: a larger stand-off would remove them; not tested.
- Process: A3 and the T-C2 wording say "none may be weakened". These two are corrections with coordinator
  approval, and the notes report the 5 % line as missed, not green. The plan / design section 10 should record
  both changes (coordinator action, not the implementer's).

## 3. Invariants (LOCAL-MEASURED by me)

- `err.mjs`, 33 tiles, production glue, wasm sha256 8bd99c27...c2e2 (release, no harness):
  - layout 0 map cceaef73726e0e26f8e37f362135eefdf0d1b2704a5b2213557df160d2dcb333
  - layout 2 map d57edab3a5bc7ce30d3a688d3bb97a982b108ad5deced1a6f1cde0c8264be9a9
  - 2,251 draws; 80,507,314 bytes in both layouts.
- Build ids, my replay of compiler/web/build.py 1150-1171 against the three new siblings with working-tree JS:

| Site | Id in index | Replayed |
|---|---|---|
| instr3/site_r24c2 | db4f186839b0dbd9 | db4f186839b0dbd9 |
| instr4/site_all_r24c2 | 81653a5dd7d1aa32 | 81653a5dd7d1aa32 |
| instr5/site_r24c2 | 11d01dc0870ed760 | 11d01dc0870ed760 |

  - DEDUCED: reader.js is in `STATIC` (copied into every site) but not in any `SITE_JS` manifest and not in the
    hash. So the claim "build ids unchanged" is true, and it is also why new siblings were needed: the id cannot
    tell an old shell from a new one.
  - File-by-file sha256 diff, old sibling against new: the only differences are reader.js (f9124e06... to
    214f3773..., equal to the working tree) and, for instr5, index.json (the `bake` fields). The instr5 index
    minus `bake` equals the site_r24b index. 33 of 33 nodes `{fits: true, layout: 2}`, policy `{v: 1, max_groups: 24}`.
  - Tests: test_instr3/4/5 point at the `_r24c2` siblings; test_r24c_index keeps site_r24b as the no-`bake`
    control. All old sites are still present (site, site_r24b, site_old_5b04, site_all, site_all_r24b).
  - `<data>/r2/r2-repin.sha256`: 19 lines, `sha256sum -c` 19 OK. The r2 children it pins use the old wasm
    6c9e5281 (handoff says so); they are not R2-4d sites.

## 4. Failure cases (DEDUCED unless marked)

| Case | Finding |
|---|---|
| Transparent refusal, build fault in a later chunk | The throw leaves `o` unattached; `blobDone` is not reached, so no byte accounting; no GL object exists because nothing was rendered. LOCAL-MEASURED in the reduced run: state `failed`, 0 children in `root`, `mem` 0, another tile still loads. |
| 208 downgrade | Accepted only with the full record. LOCAL-MEASURED: mutants `downgrade` and `refusedcount` killed. |
| Worker says a layout the header does not have | `badBlob`, tile failed (test `message`). |
| `n.job` read after the worker await | Safe: `cancel` rejects the pending promise before clearing `n.job`, and a resolved reply continues in the same microtask run. |
| Pick on a layout-0 tile in a bake scene, on a demoted chunk | Same `userData.draw` path as classic; the classic arm is ray-checked on every ray. Demoted chunks are not ray-tested (materials and fade only). |
| Pick on a JS-path tile | Class and src `null`, material name set (tested with a synthetic hit). |
| Pick on a refused tile | No object in `root`; `pickAt` filters to visible tile roots (mutant `pickvisible` killed). |
| Unload | `evict` disposes one geometry per Mesh. Materials are shared library objects and fade clones are per slot, so nothing else to release. LOCAL-MEASURED (simulated GL): 100 evict/reload rounds, buffers and vertex arrays created = deleted, totals back to 0. Real GL release is not verified (section 6). |
| Stale index | No policy, `v != 1`, or a bad `max_groups`: every tile asked at layout 0, `noVerdict` counts them (mutant `okv` killed). |
| Counters | `tiles2` / `tiles0` count loads, not tiles, and are incremented before the build (a tile refused for transparency is in `tiles2`); `refused` grows on every reload of a 208 tile. Fine for the 33-tile oracle; a fly run with evictions needs the R2-4d reducer to count unique ids. |
| Default off | DEDUCED: `test_default_replay` with `core=1` runs in the prof simulation, where the core does not come on; it proves the fallback path only. With the core on, `S.core` gains `bake`, `objects`, `warmup` and the profile gains `groups` (additive). Core-on behaviour without `bake` rests on test_reader2_chunks (coordinator's run) and on the `layout: 0` request check in the bake test. |

## 5. Mutants (LOCAL-MEASURED, scratch copy `/tmp/claude-1000/r2-4c-2-review/mut`, one substitution each)

Control: exit 0 (reduced bake test: one L2 tile, 8 rays, all of `extras`, `failures`, `mixedScene`).

| Mutant | Result |
|---|---|
| shift (theirs): `u.draws[k+1]` | killed, `pick interval` |
| dispatch (theirs): `baked = BAKE` | killed in the mixed scene |
| downgrade (theirs): acceptance check off | killed |
| transparent (theirs): preflight off | killed |
| okv: policy version not checked | killed |
| capindex: constant 24 instead of the index cap | killed |
| refusedcount: `refused` not recorded | killed |
| tileid: wrong tile identity | killed |
| pickvisible: raycast hidden tiles too | killed |
| matrestore: material not restored after `warmup` render | killed |
| a3shift1m, a3shift3 (section 2b) | killed |
| **fits**: `layoutFor` ignores `fits === true` | **survived** |
| **stale**: a retry record on a tile whose header equals the asked layout is accepted | **survived** |
| **fadealpha**: `fadeSet` treats an array as "no alphaTest" (wrong depth material on a uniformly alpha-tested group Mesh) | **survived** |
| **libtransp**: `lib[name].transparent === true` clause removed | **survived** |

4 of their 20 re-run, all die for the stated reason. 8 of my 12 killed. The 4 survivors are correct code without
a test; none is reachable on Fells (no alphaTest or transparent material, scan.py refuses `layout 2` with
`fits false`).

## 6. Not verified until the Windows run R2-4d (T-B1 to T-B3 skipped: no isolated loopback for Chromium here)

- r147 with a real GL context drawing a material-array Mesh: one render item per group, no GL error, no console error.
- Shadow pass of a material-array Mesh: per group, with the Mesh's `customDepthMaterial` during fade (plan risk 1).
- `uv2` added once per chunk: no new program key, no compile outside the boot compile (`fix=14` coverage is checked
  only against a simulated signature).
- `renderer.info.render.triangles` equal and `calls` not higher than `core=1` on the 33-tile oracle view (T-B1).
- Pixels: <= 0.06 % against `core=1` on three shots (T-B2). Positions differ by up to 5.9 mm across layouts on
  L0/L1, and 17-31 % of sampled rays there have a second surface within 3 steps, so depth order between near
  layers is the place to look.
- `warmup=1` on real GL: buffers really uploaded by the 3-index cheap draw, same final image, first-use cost moved
  to the show frame (T-B3 and the 10.7 gate).
- `S.pickAt` at fixed screen points, equal in both layouts (T-B3).
- Real GL release on eviction (`renderer.info.memory.geometries` back to its start value); frustum culling per chunk
  and steady draw calls (plan risk 2).
- Every timing claim: per L2 tile <= 3.0 ms, show-frame work, late frames at 82 m/s, unit line.
- Live HTTP serving of the new siblings (2 socket EPERM failures in test_instr3 are sandbox limits, not this slice).

## 7. Privacy and public text

- No home address, LAN host, address or token in the diff, the three new test files, the notes or the two handoffs
  (grep). Only loopback 127.0.0.1 in the browser test. Handoffs name scratch paths under /tmp only.
- `compiler/real/regions/fellspoint_place3_ground13r.json` is untracked and not part of this slice. Do not stage it.

## 8. Residuals

Fix before R2-4d (small):
- R1. Tests for the four survivors: `fits: false` with `layout: 2` in a served index; a 208 record on a tile whose
  header equals the asked layout; fade on a group Mesh whose materials are all alpha-tested (depth material must
  stay unset); a library entry with `transparent: true`. For the last one, or keep one source of the fact.
- R2. Coordinator: record in the plan or design section 10 that T-C2 uses E0 <= D2, E2 <= D2 (cross <= E0 + E2)
  and that A3's 5 % cap is replaced by pinned per-tile counts, with the missed figure (8 tiles, 1,920 of 33,000).
- R3. R2-4d site: build a new r2 child with the ABI 3 wasm and the stamped index, pin reader.js 214f3773...,
  glue, worker, wasm and index, and verify again on the Windows copy. The reducer must count unique tile ids for
  `tiles2` / `tiles0` / `refused` and tolerate the new `S.core` and `prof.groups` fields.

Can wait:
- R4. Remove or label the vacuous `cross <= e0 + e2` assert.
- R5. Report how many of the 2,251 draws receive a stable ray; consider a larger ray stand-off to remove the
  `origin` class.
- R6. Ray-test a demoted chunk (today only materials and fade are checked).
- R7. `tiles2` is counted before the build; move it to `blobDone` if R2-4d wants "tiles built at layout 2".
- R8. O1 stays open: a transparent material fails the whole tile under `bake=1` (decided in 10.9).

## 9. Limits of this review

- Same model family as the plan author (Fable). Agreement with the plan is not independent evidence.
- I re-measured geometry error, digests, build ids, site diffs and 14 mutants. I did not re-run the 33-tile ray
  corpus, the A7 benchmark, or the full suite; their figures (33,000 rays, 13 changes, 31,080 stable, max 0.979)
  are the implementer's, consistent with the pinned arrays (sums 1,905 and 1,920) and with my two-tile rerun.
