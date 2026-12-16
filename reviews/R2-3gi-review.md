# R2-3g + R2-3i review: boot shader precompile (?fix=14), core=1 default fix=10, shared warm budget (WARM_N 96)

- Task: R2-3gi-review. Role: reviewer, read-only. Date: 2026-12-16, about 6:30 AM EST. My model family differs from the implementer's (Codex).
- Scope: the uncommitted tree against HEAD 282980f: compiler/web/static/reader.js, compiler/tests/test_reader2_chunks.{mjs,py},
  compiler/tests/test_reader2_prof.py, research/places/r2/R2-3g_NOTES.md and R2-3i_NOTES.md, handoffs/R2-3g-1.md and R2-3i-1.md.
  I also read handoffs/R2-3h-1.md, R2-3f-win-1.md and R2-3e-1.md, reviews/R2-3f-review.md, view.js, and the vendored three r147
  `WebGLPrograms.getParameters` (instr5 site copy of three.min.js).
- Conditions: `nice -n 19 taskset -c 15`, one test process at a time, all in the background. RSS stayed below 0.7 GB per node
  process, so nothing was aborted. No GPU, browser or network. Scratch work went only under the session scratchpad (`.../scratchpad/mut/`:
  drive.py, mk.py, mutants.json, prof.log, b1-b3.log). I made my own offline wasm build in `.../scratchpad/target` and my own test
  site in `.../scratchpad/site`, where reader.js is a copy that the mutants overwrite. The repo is unchanged apart from this file.

## Verdict: ACCEPT-WITH-RESIDUALS

There are no P1 findings:
- With core=0 and the flags off, behaviour is byte-for-byte unchanged.
- The fix=14 variant set is complete for everything the reader creates from the library, measured against the r147 program-key
  parameters.
- The warm budget is correctly bounded and drains the 82 m/s episode in the replay.

Two small items should land before the commit: **F1**, the `WARM_N===24` magic coupling, and **F5**, a test gap. **F2** (SMS unit
time) and **F4** (ANGLE input layouts) belong in the next Windows GPU window. Everything about timing, pop and late frames is
still unmeasured on hardware.

## 1. Reproduced evidence (LOCAL-MEASURED unless labelled)
| Check | Result |
|---|---|
| Five-file pytest (chunks, prof, reader0_fly, reader1_stream, web5), the command given in the dispatch | **109 passed, 1 skipped in 142.35 s**, matching the handoff (109 / 1 skip). No nested R1 stdout preload was needed |
| Byte-identical core=0 replays | `test_r23f_replay`: 6 option sets × 3 revisions (b9a2bfa, 7e471bc, 282980f), raw stdout equal. Passed |
| Legacy equivalence | In the mjs `replay(reader,'&warmn=24')`, `deepEqual` holds against the 282980f default for sms=0 and for sms=1.5/3, including per-unit draw counts. Passed |
| 82 m/s isolated backlog replay (fake clock; asserted in the passing run) | sms=0: peak meshes / max age (frames) / tiles due go from 681/43/7 to 128/2/0. With SMS: 756/58/9 to 638/41/7 (ESTIMATE model, numbers from Codex; the reduction and `due==0` assertions passed here) |
| Unmutated controls in my harness (M0 corpus mjs, P0 prof sim) | both pass |
| Hygiene | The diff and the new files contain no usernames, home paths, IPs or network calls (the only URL is the pre-existing `https://fixture/` stub). `git diff --check` is clean. compiler/real/regions/fellspoint_place3_ground13r.json is untouched (mtime 2026-12-11, before this task). Only the allowed paths changed |

## 2. Review by item

1. **Flags off and the parser (PASS).** Every new behaviour is gated:
   - FX[10] is set only when `!Q.has('fix') && core=1`.
   - FX[14] is set only when 14 is requested explicitly.
   - WARM_N and the oversize gate are read only under `CORE`.
   - `shaderInit` now returns its geometry, which the #3 path ignores.

   Parse results:
   - `core=1` → [1,2,10].
   - `core=1&fix=` → [1,2].
   - `core=1&fix=off` → [] with core off, as before.
   - `fix=all` → 1..9, with no implicit 10.
   - `fix=14` → [1,2,14]. `fix=10,14` and `fix=3,8,14` behave as listed.
   - core=1 that falls back to JS still gets 10. This is intended and documented.

   The tests pin all of these, and my mutants M1-M3, M14 and M23 are killed.
2. **fix=14 variant completeness (PASS, DEDUCED from the r147 source).**
   - Every mesh material comes from `material(name)` → `V.material(lib[name])`, on the JS, core, facade and GLB paths alike. GLB
     materials are replaced by name. The boot enumeration runs over the whole `lib`, so every material that can appear has a
     representative.
   - The r147 `getParameters` fields that can differ between V.material outputs are: shaderID (always Standard), map, normalMap,
     roughnessMap, aoMap, `vertexUvs`, `vertexUv2s` (both derived from the maps), alphaTest>0, doubleSided/flipSided,
     flatShading, and customProgramCacheKey (fade). All of them are in the key.
   - The color, emissive, normalScale and polygonOffset settings are uniform or state settings only. Texture encoding is not a
     program parameter in r147; only `decodeVideoTexture` is, and it does not apply here.
   - Scene-dependent fields match because WS shares the same `fog` (FogExp2 → useFog/fogExp2) and `environment` (same
     CubeTexture → same PMREM envMapCubeUVHeight).
   - The lights match: 1 hemi plus 1 directional castShadow, giving numDirLightShadows=1 and shadowMapEnabled. Renderer-wide
     settings are shared: outputEncoding (null target), toneMapping, shadowMapType PCFSoft, precision and clipping (none).
   - Geometry-dependent fields (vertexTangents, vertexAlphas, morph, skinning, instancing) never occur. No emitter in compiler/
     writes TANGENT, COLOR_0 or JOINTS, and the corpus test asserts this. Third-party GLBs remain outside the proof, as the
     notes state.
   - Depth: r147 copies `map`, `alphaTest` and `shadowSide` onto the depth material (`map` is a program key), so the real shadow
     pass yields depth±map, depth+map+alphaTest, and fade-depth±map. The boot pass renders every representative and a
     fade-depth twin for each non-cutout one, so it exercises exactly those variants.
   - The sky is the live ShaderMaterial.
   - Boot runs exactly once (`shaderQ=null` afterwards, and #3 is replaced).
   - Dummies stay referenced for the page lifetime, so the programs are never released. This is a bounded set (≤ about 2× the
     variants plus 1 triangle), not a leak. The 16² shadow map is disposed.
   - `bootCompileMs` and `bootPrograms` are recorded under prof.
   - A throw from compile restores the shadow and scissor state and then fails startup (P3 F7).

   One caveat outside three is F4.
3. **core=1 default fix=10 (PASS).** The precedence is as designed. fix=13 and warmOnly call `updateWorldMatrix` under FX[10]
   exactly as in the reviewed 3f code. fix=12 stays `!CORE`. fix=10 on JS fallback was already reviewed in 3f. An explicit
   `fix=` drops the implicit 10 (P3 F6).
4. **Warm budget (PASS for bounds, with residuals).**
   - Byte check `bytes+wb>lim && (sel.length||!force)`: an exact fit is admitted. Only the first mesh of a call may exceed lim,
     and when it does, nothing else (not even a 0-byte continuation) joins it, because bytes>lim.
   - The chunk cap counts every selected mesh, 0-byte continuations included. This bounds the VAO work that bytes cannot see.
   - Per-frame bounds:
     - sms=0: ≤ WARM_MB (4 MiB) plus ≤96 chunk draws, or one forced oversize mesh alone. core=0 has the same 4 MiB and no draw cap.
     - sms>0: ≤ min(1 MiB, left·rate) plus ≤96 draws.
   - No starvation:
     - FIFO per urgency is unchanged.
     - An oversize head waits at most one frame (it is forced when first).
     - Under SMS, warm leads every 3rd frame with `force`, which is the pre-existing rotation.
   - Eviction while queued, the texture gate, waitT and warmFinish are unchanged.
   - Legacy `?warmn=24` reproduces 282980f exactly (tested).
   - Open issues: the semantics of `warmn` (F1), the SMS unit time (F2), and the fact that the default (96 + sharing) is not the
     configuration measured on hardware (F3).
5. **Tests.** The Codex kill tables reproduce (both suites pass, including their in-file mutation loops). My own 24 mutants are
   below. 22 are killed and 2 survive, both on real invariants (F1, F5).
6. **Hygiene: PASS** (see the table above).

## 3. Own mutants (LOCAL-MEASURED; harness `.../scratchpad/mut/drive.py`; each anchor matched exactly once)
| # | Mutation | Harness | Result |
|---|---|---|---|
| M1 | an explicit fix no longer suppresses the implicit 10 (`!OLD&&CORE_REQUESTED`) | prof sim | killed (precedence `fix=`, `fix=8`, `fix=all`) |
| M2 | core default 10 removed | prof | killed (precedence "", test_disabled) |
| M3 | 14 missing from KNOWN_FIXES | prof | killed |
| M4 | bootCompile executed twice | corpus mjs | killed (S.errors at open); **survives in the prof sim alone (M4p)** |
| M5 | #14 **and** #3 incremental both run when 3 and 14 are requested | prof | **SURVIVED** (F5) |
| M6 | roughnessMap dropped from the variant key | mjs | killed (feature split 7≠8) |
| M7 | fade depth also attached to alpha-test casters | mjs | killed (fade depth) |
| M8 | shadow `needsUpdate` not restored | mjs | killed (restore shadow) |
| M9 | WS.environment = null | mjs | killed (scene) |
| M10 | hemisphere fill missing from WS | mjs | killed (fill) |
| M11 | boot shadow pass skipped | mjs | killed (program count 9≠10) |
| M12 | effectiveFix(14) dropped | prof | killed |
| M13 | bootCompileMs reported as 0 | prof | killed |
| M14 | implicit 10 also for core=0 | prof | killed (byte replay) |
| M15 | default cap 95 | mjs | killed (mesh cap) |
| M16 | legacy oversize stamp never clears | mjs | killed (stall) |
| M17 | legacy isolation for any `warmn<=24` | mjs | **SURVIVED semantically**: it was caught only by the Codex loop's anchor self-check (`reader.split(from).length===2`), and every behavioural assertion passed (F1) |
| M18 | 0-byte continuations exempt from the cap | mjs | killed (legacy corpus `u[5]<=24`) |
| M19 | no cap under SMS | mjs | killed (legacy corpus) |
| M20 | two meshes allowed over budget when forced | mjs | killed (legacy replay) |
| M21 | dummy materials not fade-patched | mjs | killed (fade hook) |
| M22 | placeholder textures null (map variants lost) | mjs | killed (feature split) |
| M23 | `core` present with any value counts as requested | prof | killed (test_disabled) |
| M24 | dummy sun not shadow-casting | mjs | killed (sun) |

## 4. Findings

P1: none.

- **F1 (P2, fix before commit) `?warmn` silently switches the oversize isolation through a magic value.** `const big=WARM_N===24&&...`:
  - `?warmn=96` at 816d166/282980f, which is the **only hardware-validated mitigation** (R2-3h: 0 late, pop = oracle, largest warm
    frame 6.7 ms), meant "cap 96 + isolation". Now no URL expresses it.
  - R2-3_RUN_PLAN.md's remedy "many meshes → lower warmn" (e.g. 12) now also removes isolation.
  - M17 survives.

  Exact fix:
  - Add one explicit knob: `const WARM_ISO=Q.has('warmiso')?Q.get('warmiso')==='1':WARM_N===24;` and use
    `const big=WARM_ISO&&x.userData.chunk&&x.userData.wb>CHUNK_LIMIT;`.
  - Add the boundaries cases `batch('&warmiso=1',1,big,big,1)` → `[1,1,1,1]`, `batch('&warmn=24&warmiso=0',1,big,big,1)` → `[4]`,
    and `batch('&warmn=12',1,big,big,1)` → `[4]` (the cap only; no isolation unless `warmiso=1`).
  - Record `warmIso` in S.r1 or fly flags so that runs are self-describing.
- **F2 (P2) Under `sms>0` the 96-draw cap is not bounded by the ms budget.**
  - Continuation draws are charged 0 bytes, so `lim=min(WARM_UNIT,left·rate)` does not limit them.
  - R2-3e measured about 60-80 µs per mesh outside GL, so 96 draws ≈ 6-8 ms in one unit against SMS 1.5/3 ms (ESTIMATE). The
    R1 model's longest unit already went 4.26 → 6.22 ms.
  - The SMS backlog gain is small (756 → 638 peak, 7 tiles still due).

  Fix, either of:
  - Learn a per-draw cost `S.r1.drawMs` (an EWMA of `d/warmSel.length` over warm units) and in SMS mode cap at
    `Math.min(WARM_N,Math.max(1,Math.floor(left/S.r1.drawMs)))`, with a fake-clock test that a unit stays ≤ max(SMS_NOW, one draw).
  - Or, until a GPU run, default `qn('warmn', SMS>0?24:96)` with a test.
- **F3 (P2 residual, hardware) The new sms=0 default (96 with sharing) is not the configuration measured on the 3060.**
  - Its per-frame bound is now core=0's (4 MiB; V0 warm frames reached 14.3 ms), not the 6.7 ms measured with isolation.
  - Before relying on it, run on Windows street82: default vs `warmn=24` vs `warmiso=1` (after F1), each with and without SMS,
    plus a street30 control. Record largest warm frame, streamWork p99, late frames and pop.
- **F4 (P2, HYPOTHESIS; verify in the GPU window) The boot dummies use Float32 attributes only.** Core chunks use non-normalized
  Uint16×4 positions, Int8×4 normalized normals and half-float UVs.
  - ANGLE D3D11 builds the vertex executable per input layout, and non-normalized integer → float needs a GPU-conversion
    variant. Under that hypothesis, first-draw compiles could survive fix=14 on Windows. R2-3f-win already reports
    "first-use shader units remain".
  - Fix: when CORE, also build a dummy geometry with chunkBuild's exact formats (an `attr()`-style Uint16×4 position, Int8×4
    normal, Uint16 half-float UV, Uint16 and Uint32 index variants) and include one mesh per representative with it in the
    scissor and shadow pass. Do the same for any distinct JS-path formats.
  - Then check on Windows that prof shows no warm unit with a new program or a > 5 ms first draw.
- **F5 (P2, test gap) M5 survives.** Nothing asserts that #3's incremental queue stays off when 3 and 14 are both requested.
  The M4 double precompile is caught only by the corpus mjs, not by the prof precedence test. Fix: in `test_core_fix_precedence`
  for `fix=3,8,14`, assert that `shaderQ` never re-arms, e.g. via `r0.shaderWarmMs == prof.bootCompileMs`. Or count
  `renderer.compile` calls in shaderProbe (`== 1`) and add a probe run with `fix=3,14`.
- **F6 (P3)** Any explicit `fix=` drops the implicit 10, so `?core=1&fix=13` runs 13 without 10. This is documented in the notes
  but is a trap for A/B URLs. State it in R2-3_RUN_PLAN, and consider recording `fixImplicit:[10]` in prof.
- **F7 (P3)** If `renderer.compile` throws in #14, the whole reader fails startup for an opt-in optimisation. Consider catching
  it, recording `S.r0.bootCompileError`, and continuing without precompile (or with #3).
- **F8 (P3)** The R2-3_DESIGN.md knobs table still says `qn('warmn',24)`. That is a coordinator doc update. The R1 prof sim
  runs core=1 as JS fallback, so the precedence tests never exercise chunkBuild; the corpus mjs covers that path. Hard-coded
  baseline hashes (282980f, 7e471bc, b9a2bfa) are fine once committed.

## 5. Claims checked against the notes
- "Six standard material signatures; all 2,251 meshes in 33 tiles covered on both paths": asserted in the passing corpus run
  (`keys.size===6`, `uncompiled` check per mesh). Confirmed.
- "Byte-identical core=0 replays": confirmed for 18 cases.
- "Old default fails backlog reduction; 96 drains with due=0 at sms=0": the assertions pass. The numbers are ESTIMATE (fake clock,
  isolated 13 tiles).
- "No safe small #15": agreed. Nothing was found to contradict it.
- Nothing about GPU timing, boot cost on hardware, late frames or pop is established. All of it is open.
