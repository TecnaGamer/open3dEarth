# EXT: Semantic planetary world representation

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
Compare existing engine-independent representations of physical environments that can express terrain, stacked (multi-level) surfaces, structures, underground volumes, materials, topology, provenance and uncertainty at planetary scale. Compare implementations and standards; do not design a new one.

## Research questions
1. Which standards and data models exist (geospatial 3D standards, city models, indoor/outdoor map models, infrastructure and BIM models, simulation road-network formats, scene-description formats, point-cloud and voxel standards, discrete global grid systems)? What does each natively represent and what can it not represent?
2. Which of them can express several surfaces over the same horizontal position (bridges over roads, tunnels under hills, multi-storey structures, caves, underground rail)? How is vertical topology and connectivity encoded?
3. How do they carry material and physical properties (friction, surface type, collision semantics) separately from visual appearance?
4. How do they represent provenance (which source produced which feature, with what license and date) and uncertainty (positional accuracy, confidence, conflicting sources)? Are there established vocabularies?
5. How do they handle a spherical Earth: coordinate reference systems, precision at large extents, tiling and indexing, floating-point issues, datum changes, time-varying data?
6. Which have open reference implementations, validators and conformance tests? Which are widely adopted versus experimental?
7. How well do they convert to and from common engine and simulator formats, and what information is lost?
8. What have previous large-scale efforts (national digital twins, planetary-scale map platforms, simulator world databases, military and aviation synthetic-environment standards) learned about data model pitfalls?

## Scope hints
Evaluate by capability matrix: rows = capabilities above, columns = standards/implementations, cells = supported / partial / unsupported with citation. Note which candidates are specifications only versus implemented software.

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
