# EXT: Existing end-to-end world reconstruction systems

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
Survey existing systems, academic, open-source, governmental and commercial, that reconstruct real-world 3D environments from combinations of geographic data (elevation, imagery, point clouds, vector maps, building footprints, street-level imagery). The goal is to find reusable systems, algorithms and datasets. Do NOT propose a new architecture.

## Research questions
1. Which end-to-end or near end-to-end pipelines exist (e.g. national 3D city model programs, open-source map-to-3D generators, simulator content pipelines, digital-twin platforms, mapping-company reconstruction, autonomous-driving map-to-simulation tools, academic city-scale generation)? For each: inputs, outputs, scale achieved, automation level, and openness.
2. How does each handle source conflicts (vector map vs elevation vs imagery), multi-level crossings, tunnels, and ground-surface cleaning (removing buildings/trees from terrain)?
3. What output formats and level-of-detail schemes do they use, and are those formats open and engine-independent?
4. Which components are separable and reusable (e.g. building reconstruction, road-surface generation, terrain meshing, ground classification, texturing)? Which are research prototypes only?
5. What published quality evaluations exist (geometric accuracy, completeness, drivability, visual quality), and what failure cases do the authors admit?
6. What licenses and data terms apply, and which systems could legally be used for derived world content at planet scale?
7. What do these systems cost in compute and time per square kilometre (published or measured numbers only)?

## Scope hints
Include national mapping agency 3D programs, open 3D city standards and their reference tools, flight and driving simulator content tools, open-source map renderers and procedural city tools, and recent academic work on large-scale scene generation from maps and imagery. Aim for breadth first (30+ candidates screened), then depth on the 8 to 10 most relevant.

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
