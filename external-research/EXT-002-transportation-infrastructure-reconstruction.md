# EXT: Transportation infrastructure reconstruction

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
Find existing methods that automatically reconstruct roads, bridges, tunnels, rail crossings, interchanges, retaining walls and related terrain (cuttings, embankments, abutments, portals) from incomplete and contradictory observations. Prioritize civil engineering, autonomous driving, surveying, remote sensing and computer vision literature. Do not propose a new architecture.

## Research questions
1. Which methods derive 3D road and bridge geometry (centerline, cross-section, superelevation/banking, vertical profile, deck height, clearance) from combinations of coarse maps, point clouds, imagery and elevation data? What accuracy do they report?
2. How are multi-level structures (stacked interchanges, flyovers, rail over road) detected and assigned consistent heights when map tags are missing or wrong? Are there published graph or constraint formulations?
3. How are tunnels reconstructed: portal detection, approach cuttings, cover depth, bore geometry, sub-water tunnels, and consistency between a map saying "tunnel" and a surface model showing an open trench?
4. How do road design standards (geometric design guides, clothoid/spiral transitions, maximum grades, vertical clearances, ramp design) get used as priors to repair noisy geometry? Which open implementations exist (alignment fitting, road generation from design rules)?
5. How are retaining walls, cut slopes, embankments and abutments detected or synthesized, and how is the surrounding terrain made consistent with the road (grading, cut/fill) without smearing neighbouring roads?
6. How is lane-level topology (lane counts, connectivity, junction structure, turn lanes) inferred and validated? Review HD-map construction and map-validation work, and open standards for road networks used in simulation.
7. What validation metrics and automatic checks exist for physical coherence (no collision with terrain, drivable continuity, clearance, grade limits)? Are there open validators?
8. Which public datasets with ground truth (bridge inventories, tunnel inventories, lane-level maps, road-surface scans) could be used as test sets?

## Scope hints
Consider bridge and tunnel inventory programs, mobile mapping and airborne LiDAR extraction of road features, BIM/infrastructure standards, autonomous-driving map datasets, and simulation road-network formats.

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
