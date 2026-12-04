# M3-R independent review

**Verdict: CHANGES-REQUIRED.** DEDUCED from the release-integrity and delivery-completeness failures below. The exact geometry gate is a separate control and the kerb experiment remains opt-in.

**Scope.** LOCAL-MEASURED — reviewed Git HEAD `8d5435cd6431345dbf189ed5f6a45145e5a432c4`, with local release and measurement artifacts under `/home/tecnagamer/open3dearth-data/out`. Compared product-file SHA-256 digests, reran selected measurements against shipped bytes, and used synthetic invalid fixtures and in-memory omission probes. HEAD's real scene code digest is `sha256:ffdc734e8c74d5c04851defff9a0f3c20133a11692be3394c2d1d02cd18bfa6a`. The saved releases are historical configurations and do not establish an integrated build at that digest.

## Findings

| ID | Severity | Evidence and verification |
| --- | --- | --- |
| M3-R-01 | High | **LOCAL-MEASURED** — The validator reports integrity success with declared products missing. In `compiler/validate/artifacts.py:21,50–72` the hard-coded set omits `instances.arrow`, `assets.glb`, `materials.json`, `ownership.json` and the bound ledger. `compiler/validate/run.py:60–76` trusts the resulting map for both integrity and cache identity. Against the Rotterdam M3-V2 release, hiding each of the first four omitted products from the file probe left the digest map unchanged. Hiding each of visual, collision and provenance triggered rejection. **DEDUCED** — corruption of an unlisted file is equally invisible. Make the admitted manifest product set and bound ledger authoritative for pre-cache validation, and test missing, corrupt and unbound products through the public entry point. |
| M3-R-02 | High | **LOCAL-MEASURED** — `compiler/delivery.py:74–90` checks entries supplied by the delivery index and never checks completeness. Passed an in-memory delivery index with zero entries and a matching manifest binding features, collision, and assets. `unpack` returned successfully and attempted to write just the manifest. **DEDUCED** — selective omission has the same failure mode. `compiler/delivery.py:30–35` also drops the ledger binding during packaging if the bound file is absent. Require exact coverage of manifest bindings before writing any recovered files. |
| M3-R-03 | Medium | **LOCAL-MEASURED** — kerbs@2 introduces a landing failure, more uncovered ground under decks, more failing centreline profiles, and more nonmanifold edges. Recomputed from the baseline and k3 releases using HEAD validators. See Q2. **DEDUCED** — the opt-in guard at `compiler/real/regions/rotterdam_slice1_tin.json:115` is warranted. Preserve it while resolving the regressions. |
| M3-R-04 | Medium | **LOCAL-MEASURED** — 241 delivered kerb height assertions are OBSERVED. **DEDUCED** — the label describes source support at the group level and overstates local geometric evidence. The exported height is a group median of two fitted TIN evaluations, can be raised by the gate floor, and is propagated to edges without local support (`compiler/real/kerbs.py:402–438,557–589`). Keep observed support separate from the assigned height. Roof surfaces and REF-2 constructed profiles retain INFERRED provenance (`compiler/real/buildings_detail.py:1885–1902`, `compiler/real/scene_refline.py:16–23`). The roof height assertion also deserves a mixed-coverage check because `buildings_detail.py:1891–1892` permits up to 5% uncovered before testing edits and bands. |
| M3-R-05 | Medium | **LOCAL-MEASURED** — MARK-2 emits prototype values tagged PUBLISHED/REPORTED-UNVERIFIED. Direct calls through `compiler/real/markings/generate.py:134–166` produced NL stroomweg lane dash/gap 3000/9000 mm and rural GOW edge dash/gap 3000/3000 mm, both 150 mm wide. Saved Rotterdam and Bergen marking sidecars contain 11 and 2 such evidence fields respectively. **DEDUCED** — this is a documented prototype boundary since production compile has no marking emitter. Retain source-status labels and require an explicit verified-values rule before integration. |
| M3-R-06 | Low | **LOCAL-MEASURED** — counting all feature records carrying `org.osm@1` in saved M3-V2 provenance gives Rotterdam 933 and Bergen 1,045. `docs/DATA_LICENSING.md:15` says 933/360 without a scope qualifier. The Bergen instance-class subtotal is 360 in the measurement artifact. **DEDUCED** — identify the population when giving a count. |

## Seven review questions

### 1. Validator inputs and mutation sensitivity

- **DEDUCED** — ordinary geometry checks use shipped collision, feature, visual, and provenance data through `compiler/validate/artifacts.py:286–373`. Landing additionally uses declared stations and discontinuities from delivered manifest metadata. Source fidelity and landing can use external sources or CRS grids, explicitly identified and hashed by `compiler/validate/run.py:15–35,69–76`. Asset validation is separate at `compiler/real/assets/check.py:57–172`. BRG-2 and MARK-2 validate sidecars. See M3-R-01 and M3-R-02 for the integrity boundary.
- **LOCAL-MEASURED** — ran 242 targeted tests under nice 19, Python isolated mode with bytecode disabled, with 2 skips and no failures. Existing deliberately invalid geometry fixtures exercised inverted, duplicate/nonfinite and self-overlapping surfaces (`compiler/tests/test_validate.py:69–114`), coverage exercised holes, missing road and missing ground under decks (117–151), continuity exercised landing step, free gap and centreline offset (157–224), and closure exercised missing elevated wall, missing cut wall and void (`compiler/tests/test_validate2.py:65–112`). Landing exercised internal maximum, missing geometry and an invalid discontinuity declaration (`test_validate2.py:279–327`). MARK-2 exercised phase jumps, contradictory boundary states and missing evidence (`compiler/tests/test_mark2.py:237–279`). BRG-2 exercised malformed records including support/clearance claims (`compiler/tests/test_brg2.py:264–290`). Product readers exercised unknown versions, truncation and frame mismatch (`compiler/tests/test_product_formats.py:79–108,151–174`). The kerb suite caught the old non-affine sliver, a 30 mm kerb and an invalid taper and passed the affine control (`compiler/tests/test_m3k.py:94–136`).
- **LOCAL-MEASURED** — completed the three-file omission controls in M3-R-01. The three-mutation criterion has not been established independently for every validator module, in particular standalone connectivity, full raw-source fidelity, and end-to-end refline and delivered normal checks. Clearance's negative fixtures cover both crossing clearance and headroom in one fixture and tunnel cover in another (`test_validate.py:226–255`). Unit-level scene fixtures are evidence about check logic. They do not demonstrate every equivalent malformed serialized release reaches the check.

### 2. Reproducibility from artifacts

**LOCAL-MEASURED** — recomputed the following with HEAD readers and checks. For roofs, reran `tools/eval/m3b3_roof_eval.py:110–172` with its output write suppressed. For terrain, reran `tools/terrain_eval/m3t_measure.py:158–207` against Bergen M3-T3 collision and the local DTM. For landing, continuity, coverage, geometry and closure, loaded both Rotterdam releases and ran check modules against them.

| Metric | Baseline | Compared release |
| --- | ---: | ---: |
| Rotterdam k3 vs T3, failing landings / declared ends | 0/15 | 1/14 |
| Maximum collision landing step | 47.112 mm | 67.366 mm |
| Nonmanifold edges | 5 | 7 |
| Elevated-only ring area | 29.565 m² | 53.705 m² |
| Failing centreline profiles | 54 | 65 |
| Bridge-end joints over step threshold | 16 | 15 |
| Walkable max step | 0.026924 m | 0.061820 m |
| Kerb-class joint max step | 0.000168 m | 0.191937 m |
| Unclosed elevated edge / step edge | 1408.273 / 17.213 m | 659.319 / 19.832 m |
| Roof MAE p50, B2 vs B3, 290 paired LoD2.2 roofs | 0.449364 m | 0.292004 m |
| Roof MAE p50, 331 evaluated buildings | 0.544892 m | 0.347895 m |
| Delivered LoD2.2 BGT keys, out of 345 reported candidates | 310 | 314 |

**LOCAL-MEASURED** — Bergen T3 terrain RMSE 0.0316 m, p99 absolute 0.089 m, max 0.100 m across 616,865 single-hit terrain cells. The road max is 9.6967 m and is a separate population. BRG-2's saved record summary contains 17 Bergen and 5 Rotterdam records, levels L0/L1, with five Rotterdam types unknown. BRG-2's adapter uses the generic refline record path, with no scene integration (`compiler/real/DESIGN_BRG2.md:157–172`, `compiler/tests/test_brg2.py:341–379`). An exhaustive verification of every claim in the docs/designs/handoffs was not performed. Historical performance and screenshot assessments were outside the reruns.

### 3. Determinism and cache identity

**LOCAL-MEASURED** — SHA-256 comparison of all files in saved repeated-build pairs:

| Pair | Release digests and result |
| --- | --- |
| M3-T3 Rotterdam | `fd4a2159b4aefe77040a7bca88dfcbdd6b9e0dd6d7c885fb9d26c34c6bc5ba28` twice, all files match |
| M3-T3 Bergen | `c689edb5865c928d985c96f8ed40959af411221812bee31507051aba6113b417` / `af72e1f59c23ef5dc563f5142144e174e96e37b607c22ba3449641e5f9a8e5d1`, manifest alone differs |
| M3-B3 Rotterdam b0 / n2 | `b928b8884176a36671f499ab2c51417ab9b4a149a3edd8e64c81705b2958059f` / `214655639f5c1e387712637c04b61a7802e9b7aeecb4daf070572e9d39ad1824`. n2 and n2b match in all files. |
| M3-V2 Bergen | `115a83c2998bbd8f484d5a2371a5b6135f4743196ef2eafea217755e1b6d4789` twice, all files match |
| Additional audited inputs | Kerbs k3 `94dc9e4353cc723d82b2723941c177b4cb63da0c3d1fa909f98beab052f6955c`, Rotterdam M3-V2 `13d317f6e5198d5a05065c11a51f3ebce5f83db525407f2b61a44186f87654a6` |

**DEDUCED** — scene identities cover input bytes and provenance, params, frame/conversion, runtime libraries, terms, and code, with explicit refline/assets package digests (`compiler/real/pipeline_real.py:36–74,219–246`). REV-1 includes product code, product-format/coordinate/canonical code and real normal-generation code in product action keys (`compiler/products.py:13–20`, `compiler/real/products_real.py:14–19`, `compiler/real/pipeline_real.py:286–359`). Validator keys include policy, validator/shared code, runtime and external inputs where applicable (`compiler/validate/run.py:55–76`). Product key completeness fails for the files in M3-R-01. No fresh heavy double compile of integrated HEAD or k3 was performed.

**LOCAL-MEASURED** — reused the locally built Rust cdylib. The three committed Python harnesses reproduced zero mismatches on seeds 20261204, 7, 11 and 13. Default seed comparisons were 2,930,563 coordinate, 38,707 canonical/identity, and 1,301,054 predicate. Repeated default runs matched full native digests with prefixes 963963d9, 6c8091a6, d9274163. All three mutation invocations passed their detection criteria. The documented trailing-newline Python discrepancy was addressed by REV-1's fullmatch in `compiler/identity.py`. **DEDUCED** — the harnesses establish sampled local equivalence for the tested API subset. The native build itself, cross-platform reproducibility, performance and full-gate equivalence were not revalidated. Documented ingress differences remain in `tools/native/diff_canon.py`.

### 4. Fabrication and evidence labels

**DEDUCED** — see M3-R-04 and M3-R-05. Asset geometry includes inferred proxies and procedural templates with property evidence at `compiler/real/assets/instances.py:345–351,601–656`. BRG-2 defaults structure to unknown when evidence is insufficient and treats support solutions with untested free stations as conditional (`compiler/real/DESIGN_BRG2.md:165–172`). No scene promotion of the MARK-2 or BRG-2 prototypes was observed.

### 5. Licensing and attribution

**DEDUCED** — `docs/DATA_LICENSING.md:7–15` distinguishes AHN5 CC BY from active AHN4 CC0, records PDOK aerial as CC BY, preserves the Høydedata terms conflict and leaves ODbL publication unresolved. `research/notes/VERIFY-1.md:41,50` supports AHN5 and the need for export-level Høydedata verification. The registry's conservative attribution and inferred DOM1 mapping are explicit at `compiler/terms/registry.json:29–38`. PDOK aerial is used as local measurement evidence in MARK-2 (`compiler/real/markings/conventions.py:197–205`). The reviewed VERIFY-1 text and compiler registry do not independently establish that exact aerial product's licence. No new licence lookup was performed under the offline restriction.

**LOCAL-MEASURED** — Rotterdam/Bergen M3-V2 delivered provenance contains ODbL/OpenStreetMap credits, alongside applicable AHN, GeoTiles, 3D BAG, Kartverket and NVDB attribution. Per-observation terms appear in the feature provenance and the manifest lists used terms. See `compiler/products.py:175–184`, `compiler/terms.py:103–113`, and M3-R-06.

### 6. Thresholds and gate bypass

**LOCAL-MEASURED** — Git diff from `670c5b9` through HEAD shows no changes to `compiler/ownership_exact.py` or `compiler/validate/policy.py`. k3's delivered ownership report is OK. **DEDUCED** — `compiler/real/pipeline_real.py:310–325` invokes the existing exact gate on shipped quanta with its default policy, excluding polyline classes, and raises before release commit on a non-OK verdict. The 50 mm drivable and interim landing limits and 250 mm walkable step threshold appear in `compiler/validate/policy.py:37–47,74–82`. REV-1 distinguishes incompleteness from complete pass and only permits exit 0 for incomplete/optional states via explicit opt-in (`compiler/validate/report.py:152–199`). Integrity and package coverage exceptions are in M3-R-01/02. A successful ownership report is evidence of declared 2.5D ownership, with separate continuity and completeness criteria.

### 7. Local and independent accuracy

- **LOCAL-MEASURED** — the terrain aggregate in Q2 reproduces the DTM-node result. **DEDUCED** — the raw DTM is also terrain construction data (`compiler/real/terrain_tin.py`, `compiler/real/DESIGN_M3T2.md`). The raster measurement is restricted to singly covered points (`tools/terrain_eval/m3t_measure.py:176–190`), so it bounds neither unsampled locations nor omitted surfaces. Localized hotspot geography and independent holdout accuracy remain open.
- **LOCAL-MEASURED** — B3 delivered coverage rose from 89.9% to 91.0%, with gains on both paired LoD2.2 and all evaluated buildings. Eleven buildings worsened by over 0.05 m RMSE. **DEDUCED** — the evaluator's LAS and CRS path is separate, but the 3D BAG input was derived from AHN (`tools/eval/m3b3_roof_eval.py:1–12,116–142`, `compiler/real/sources.py:242`). The result measures agreement with shared-source AHN. A held-out survey or independent acquisition is needed for external accuracy. Paired building summaries can still have different point populations because the inset depends on each delivered roof.
- **LOCAL-MEASURED** — reran `tools/m3v2/measure.py` against local registry/CHM inputs and shipped instance products with writes suppressed. Rotterdam tree matches 567/799 registry trees and 567/1,403 detections, giving 0.710 recall and 0.404 registry-match fraction. Rotterdam poles 162/716 and 162/313 give 0.226 and 0.518. Bergen trees 99/293 and 99/4,398 give 0.338 and 0.023. Delivered tree-height MAE is 0.224 m Rotterdam and 0.130 m Bergen. **DEDUCED** — registry matching measures the upstream detector before placement or merging (`tools/m3v2/measure.py:116–164`), with incomplete registries and proximity matches that can be wrong. The independently read canopy-height model shares elevation inputs with construction and provides a consistency measure (`tools/m3v2/measure.py:35–77,201–228`).

## Residuals

**DEDUCED** — release closure requires corrected integrity and package coverage with negative end-to-end fixtures, plus a repeatable integrated HEAD release pair once authorized. Scope limits remain for independent terrain/roof/vegetation truth, prototype marking verification, Høydedata export terms and ODbL publication, and cross-platform native adoption. The kerb regressions should remain visible in experimental reports. **LOCAL-MEASURED** — the full test suite, native rebuild and heavy real compiles were not run during this review.
