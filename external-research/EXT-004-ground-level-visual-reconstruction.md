# EXT: Ground-level visual reconstruction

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
Find existing methods for combining aerial imagery, satellite imagery, LiDAR, street-level imagery and geographic vector data to reconstruct visually convincing ground-level environments (driver and pedestrian eye height). Prioritize clean geometry, semantic reconstruction, physically based materials, reusable assets and sharp ground-level detail, rather than conventional blurry photogrammetry meshes.

## Research questions
1. What methods turn imagery plus vectors into semantic ground-surface classes (asphalt, markings, curbs, sidewalks, grass, gravel, water) at high resolution? Which open models, training datasets and licenses exist?
2. How are road markings, curbs, manholes, crosswalks and similar details extracted or synthesized from aerial or street-level data? Which are production-grade?
3. How are physically based material parameters (albedo, roughness, normal, height) estimated from photos or assigned from semantic classes? Review material-estimation, texture-synthesis and tileable-material research and open material libraries, with licenses.
4. How are buildings, façades, vegetation, street furniture and signs reconstructed or matched to reusable assets (asset retrieval, procedural façades, inverse procedural modelling, parametric trees)? Which open asset libraries are legally usable at scale?
5. How can street-level imagery (including crowd-sourced and open-licensed sources) be used for appearance and semantics without producing blurry textured meshes? What are the license limits of various street-level image sources?
6. What does recent learned scene reconstruction (neural radiance fields, Gaussian splatting, learned texture super-resolution, generative methods) offer for ground-level quality, and what are its limits regarding geometry cleanliness, editability, determinism, licensing and scale? Report evidence, not hype.
7. What objective and subjective quality metrics are used, and how do published systems compare at driving eye height?
8. How is registration between imagery, LiDAR and vector layers done and verified, and how do misalignments propagate into visible artifacts?

## Scope hints
Include photorealistic digital-twin work, simulator and autonomous-driving scenario generation research, inverse procedural modelling, and open orthophoto/LiDAR programs.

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
