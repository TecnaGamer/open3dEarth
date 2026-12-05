# User directive 2026-12-04 (VERBATIM, resent by the user; authoritative over the condensed summary in USER_DIRECTIVE_2026-12-04_aaa_quality_and_integration.md)

Continue development. I want the next major milestone to emphasize integration, physical correctness and actual compiled world quality.

## Bridge reconstruction
The reference-line deck acceptance rate of 1 out of 11 Bergen bridges, together with the rejected Rotterdam deck, is a major concern.
Investigate every rejected bridge and categorize the root causes.
Distinguish failures caused by: source data limitations; alignment fitting; cross-section reconstruction; terrain interaction; approach continuity; clearance; ownership conflicts; geometry representation; integration with the existing scene builder; implementation defects.
Determine whether the primary weakness is the reference-line algorithm itself or its integration with the current physical reconstruction pipeline.
Do not repeatedly add special-case corrections merely to make the validator pass.
If the existing integration mechanism is fundamentally unsuitable, develop a better mechanism while preserving the successful parts of the reference-line model.
Use representative regression bridges rather than tuning only for Nonnekloppen.

## Integrate existing functionality
Prioritize bringing currently separate prototypes into the actual compiler. This includes: reference-line transportation geometry; road markings; bridge structure records; kerbs; Rust ownership predicates.
Avoid accumulating increasingly sophisticated standalone prototypes that do not improve the compiled world.
Integration should preserve the foundational physical and provenance invariants.

## Rust and scalability
Continue the approved native compiler direction.
Integrate the initial Rust ownership implementation and compare it with the Python reference.
Measure correctness, CPU time, peak memory and cross-platform behavior.
Establish native-friendly geometry data structures early.
Profile the current integrated compiler and identify the next appropriate native components.
Investigate opportunities for batch processing, reduced copying and parallel compilation.
Do not build a second complete compiler in parallel with the Python implementation.
Gradually replace production components as native implementations become suitable.
The long-term objective remains a native compiler core, with Python retained for research, experimentation and appropriate specialized tooling.

## Validation
Maintain the distinction between complete validation, incomplete validation, unavailable optional checks and failure.
For each failed validation category, record: severity; number of affected features; geographic extent; measured error; likely root cause; whether physical simulation is affected.
Do not optimize solely for reducing the number of failing checks.
Preserve failed artifacts for inspection where useful.

## Integrated showcase milestone
Produce an improved integrated Rotterdam and Bergen build containing as many successfully validated reconstruction capabilities as practical.
Prioritize: detailed terrain; continuous roads; correct bridge decks and approaches; structural bridge details; accurate road markings; kerbs and sidewalks; clean building roofs; vegetation and roadside assets.
Provide updated screenshots using existing baseline camera positions.
Include actual artifact sizes, compilation costs, validation results and known limitations.
Do not prioritize viewer-specific lighting or rendering effects.
Do not start another broad research phase.
Continue independently within the approved permissions and request targeted Deep Research only when a consequential technical question cannot be resolved efficiently using our existing evidence.
Continue ordinary public source-code development, but do not publish compiled geographic products until their licensing and release requirements are satisfied.

## Long-term reconstruction quality target: AAA-level geographic detail
I want to clarify the ultimate quality and detail target for Open3DEarth.
The objective is not merely to generate recognizable geographic environments, basic building models, smooth terrain and functional roads.
The long-term ambition is to create the best practical representation of Earth possible: geographically accurate, physically coherent, environmentally realistic and comparable in detail to carefully hand-authored AAA open-world game environments.
This is an aspirational long-term quality target, not a claim that we can perfectly reconstruct every location from currently available public data.

### 1. Detail at every physical scale
The system should eventually support continuous geographic representation from planetary scale down to centimetre- and millimetre-scale environmental details where appropriate.
Do not limit the authoritative world model to the kinds of objects normally found in conventional GIS or map datasets.

### 2. Transportation detail
Where observations and practical reconstruction methods permit, support: potholes with actual physical depth and shape; road surface deformation; cracks and surface wear; asphalt repairs and patches; storm drains and drainage grates; manhole covers; gutters and drainage channels; kerbs and curb ramps; tactile paving; sidewalk joints; expansion joints; road markings and marking wear; reflectors; rumble strips; speed bumps; gravel and debris; barriers, railings and roadside infrastructure.
Distinguish physically relevant geometry from visual geometry and material-level detail.
A sufficiently large pothole should affect vehicle physics, not merely appear as a dark texture.

### 3. Buildings and architectural detail
Go beyond building footprints, extrusions and roof reconstruction.
Eventually support: accurate building parts; individual façades; window locations, dimensions and shapes; window recesses and frames; doors and entrances; balconies; storefronts; chimneys; gutters and drainpipes; roof equipment; architectural ornamentation; exterior lighting fixtures; material boundaries; regional construction styles; appropriate weathering and material variation.
Where reliable observations exist, reconstruct actual architectural details.
Where observations are incomplete, use geographically and architecturally appropriate inferred or procedural detail.
Preserve building semantics necessary for nighttime illumination and other living-world behaviors.

### 4. Natural environments
Eventually support: individual trees and appropriate species; bushes, grasses and undergrowth; individual rocks and boulders; rock formations and geological characteristics; exposed roots; fallen branches and dead vegetation; moss and ground cover; soil variation; sand ripples; gravel; mud; erosion channels; cliffs and rock strata; seasonal ecological changes.
Use available elevation, imagery, geology, soil, climate, land-cover and vegetation observations.
Natural environments should be regionally appropriate rather than generic procedural landscapes.

### 5. Surface materials
Support detailed reusable physically based materials, including appropriate: albedo; normal maps; roughness; displacement and height information; physical friction; permeability and drainage; weathering; material variation; wetness, snow and ice response.
Materials should enable consuming engines to render convincing microscopic detail without requiring unique high-resolution textures for every geographic surface.
The compiler should not implement engine-specific shaders or rendering effects.

### 6. Small geographic objects
Eventually support detailed reconstruction or appropriate placement of: traffic lights; signs; streetlights; fire hydrants; bollards; utility poles; utility cabinets; benches; bins; parking meters; fences; bus shelters; drainage infrastructure; railway infrastructure; other geographically relevant street objects.
Prefer measured positions and attributes when legally usable observations exist.

### 7. Observation-based reconstruction
Investigate increasingly detailed offline computer vision and point-cloud processing as relevant subsystems are developed.
Potential inputs include: airborne LiDAR; mobile and terrestrial LiDAR; high-resolution aerial imagery; legally usable street-level imagery; infrastructure inventories; cadastral data; architectural data; geological and ecological datasets; reusable open material and asset libraries.
Extract structured geometry, semantics and physical properties rather than relying exclusively on imagery draped over coarse meshes.
Do not claim detail is observed when the source resolution cannot support that claim.

### 8. Evidence and procedural detail
Maintain a clear distinction between: directly observed detail; detail derived from measurements; inferred detail; procedurally generated detail; unknown or unavailable information.
The absence of observations should not necessarily result in visually empty environments.
Use realistic, geographically appropriate procedural detail where necessary.
However, never represent synthesized details as verified facts about the real location.
Geographic accuracy and environmental completeness are separate quality objectives.

### 9. Efficient representation
AAA-level detail must not require prohibitive planetary storage or runtime processing.
Investigate: shared geometry; instanced assets; parameterized asset families; reusable material libraries; deterministic variation; material layering; localized high-resolution geometry; adaptive detail; independent visual and physical representations; hierarchical levels of detail; compact semantic descriptions; offline generation of expensive reconstruction products.
Do not create a unique mesh and texture for every window, rock, drain or tree when reusable representations can achieve equivalent quality.
Lightweight runtime material evaluation and instancing are acceptable. Expensive geographic reconstruction should remain offline.

### 10. Architectural compatibility
Ensure the developing compiler can eventually represent: nested semantic features; sub-feature identity and provenance; features attached to specific physical surfaces; localized geometric detail; reusable parameterized assets; material layers; stable procedural variation; independent physical and visual detail; dynamic environmental properties.
Do not design an exhaustive universal detail ontology now.
Introduce these capabilities incrementally as real implementations require them.
Avoid data contracts that permanently restrict the world to coarse geographic features.

### 11. Development strategy
This clarification does not mean that every microscopic feature must be implemented immediately.
Continue the current integrated development milestone, bridge reconstruction, road markings, physical correctness improvements and Rust migration.
Develop the quality of each subsystem incrementally.
When implementing major features, consider both the immediate functional requirements and the eventual AAA-level reconstruction quality target.
Use BeamNG.Earth, existing implementations, academic research and better geographic observations as references, not as limits on our ambition.
Request targeted external Deep Research when consequential reconstruction challenges arise.
Do not restart broad research or stop unrelated development.
The ultimate objective is not just a usable geographic model. It is a continuous, living, physically coherent Earth with extraordinarily detailed environments that hold up at driving and pedestrian eye height, while remaining economical to compile, store and distribute.
We should aim to capture as much of Earth's real detail as technically and legally possible, and intelligently reconstruct the remaining detail without misrepresenting it as observed reality.
