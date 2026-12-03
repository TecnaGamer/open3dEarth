# EXT: Information-efficient world storage

You are a deep-research assistant working in a standalone session. You have no access to any prior conversation or code repository; everything you need is in this prompt. Use web search and source reading as available.

## Project context
We are investigating how to build an engine-independent, geographically accurate, simulation-ready model of the Earth from legally usable (open or permissively licensed) data. The target use is driving and flight simulation, so roads, bridges, tunnels, interchanges and terrain must be physically coherent (drivable, collidable, correctly connected), not just visually plausible. An earlier attempt by our team, which assembled the world from several open sources at runtime, suffered recurring failure modes:

- bridges collapsing into terrain, or overpasses lying on the road below, with stacked levels merged into one;
- tunnels blocked or filled at portals, and tunnel bores drawn on the surface;
- roads clipping into, floating above, or sinking below terrain;
- layers from different sources (elevation, vector maps, imagery, building data) misaligned or contradicting each other;
- wrong or missing grade separation (rail over road, untagged flyovers);
- cut and fill artifacts: cuttings, retaining walls and cliffs smoothed away by coarse elevation grids;
- blurry ground-level textures that look poor at driving eye height;
- lane connectivity and junction errors;
- elevation models containing surfaces (buildings, trees, deck remnants) instead of bare ground.

## Constraints (treat as requirements for what you recommend)
- Data and code must be open or legally usable; state the license of everything you recommend, and flag share-alike, non-commercial or attribution obligations.
- Compilation of the world happens offline; runtime must only stream and render. Heavy per-user downloads or per-session recomputation are undesirable.
- Large-scale storage economics matter: planet-scale output cannot afford unique textures and geometry for every feature.
- Results must be deterministic and reproducible across machines.
- No lock-in to any single game or rendering engine; formats and algorithms should be engine-independent.
- We are comparing alternatives and have made no architecture decisions. Do not assume any particular approach is preferred; judge every option on evidence.

## General instructions
- Prioritize primary sources: papers, specifications, official documentation, source code repositories, dataset documentation. Treat blogs and marketing pages as secondary and label them.
- Give direct references (URLs or DOIs) for every claim that matters. If you could not access full text (paywall, dead link), say so explicitly rather than inferring.
- Label each claim as one of: PUBLISHED (a cited source says so), MEASURED (you ran it), DEDUCED, ESTIMATE, HYPOTHESIS, SPECULATION. Never invent citations, benchmarks, licenses or availability. "Insufficient evidence" is a valid finding.
- Identify existing implementations and datasets, with their maturity (last release or commit, maintainers, activity), and honest limitations and failure modes.
- State the license of every system, dataset or algorithm you recommend, and whether patents or terms of service could restrict use.
- Propose small, practical experiments (hours to a few days of work, using public sample data) that would let us validate your top recommendations ourselves.

## Research task
Survey compact representations of large-scale real-world environments, including procedural descriptions, reusable geometry, instancing, semantic compression, adaptive detail and efficient streaming, that keep high visual and physical fidelity without storing unique textures and geometry for every geographic feature. Compare alternatives; do not choose one.

## Research questions
1. What published approaches reduce storage by describing features by rules or parameters rather than raw geometry (procedural roads, buildings, vegetation, terrain detail synthesis), and what fidelity loss do they report?
2. How well do instancing, shared-mesh/material libraries, texture atlases, virtual texturing, and material-by-class approaches scale, and what are measured storage and bandwidth numbers per square kilometre?
3. What geometry and texture compression methods exist for streaming (mesh quantization and compression, point-cloud compression, supercompressed texture formats, learned compression, sparse voxel and implicit representations)? Include licenses, decoder availability and decode cost.
4. How do production planet-scale systems (streaming 3D tile standards, tiled terrain formats, vector tile formats, flight-simulator scenery systems, game open-world streaming) structure levels of detail and predictive loading, especially for fast movement along a path?
5. Which approaches separate "what is there" (semantic description) from "how it looks" (appearance generated or bound at load time), and what determinism and reproducibility guarantees do they offer?
6. What are known visual or physical artifacts of aggressive compression or procedural detail (popping, seams between tiles or LODs, collision mismatch, loss of sharp edges such as curbs and walls)?
7. How is physical fidelity (collision geometry, road surface smoothness, clearance) preserved separately from visual LOD?
8. What tradeoffs between precomputation size and runtime computation are documented, and how is data integrity and versioning of tiles handled?

## Scope hints
Produce a comparison table of approaches vs: compression ratio (published numbers), visual fidelity, collision fidelity, decode cost, streaming friendliness, determinism, open tooling, license. Any size numbers you give must be cited or clearly marked ESTIMATE.

## Expected deliverables
Return one Markdown report containing:
1. Executive summary (under 200 words) with your top findings and confidence.
2. A **source table**: columns = ID, title, authors/organization, year, type (paper/spec/code/dataset/doc), URL or DOI, license, full text accessed (yes/no/partial), claim label.
3. A **ranked reuse candidates table**: rank, candidate, what it provides, license, maturity, evidence quality, integration risk, which failure modes it addresses.
4. A **"What we should NOT build ourselves" list**: items where a mature existing solution makes custom work wasteful, each with justification.
5. A list of **open problems nobody has solved well** (where custom work may be unavoidable), with evidence.
6. Failure modes and limitations of the main candidates.
7. 3 to 6 **small practical experiments**, each with inputs, procedure, success criterion and expected effort.
8. Explicit list of what you could not verify.
