# EXT: Open geographic data discovery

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
Discover valuable global and regional open datasets that a typical catalog of well-known sources (global open street maps, global satellite elevation models, large building and place datasets, national orthophoto programs, commonly used land cover products) would miss. Include less obvious national mapping agencies, academic datasets and government infrastructure inventories.

## Research questions
1. Which datasets exist for: bare-earth and surface elevation, LiDAR point clouds, orthoimagery, street-level imagery, road networks with lane/elevation/structure attributes, bridge and tunnel inventories, rail networks, retaining walls and earthworks, underground structures, building heights and 3D buildings, land cover and surface material, vegetation and individual trees, water and bathymetry, utilities, and traffic signs and markings?
2. For each candidate record: publisher, URL, coverage (area, countries), resolution/accuracy (with source of the accuracy claim), format, access method (bulk download, API, rate limits, registration), update frequency and last update, license, attribution or share-alike obligations, and whether use in a redistributed derived product is permitted.
3. Which national or regional mapping agencies offer open high-resolution elevation, 3D buildings or infrastructure data, and under which licenses? Prioritize agencies outside the commonly cited ones; cover all continents.
4. Which government infrastructure inventories (bridge registers, tunnel registers, road asset databases, rail networks, highway design data) are open and machine-readable?
5. Which academic datasets provide ground truth or derived layers (e.g. road surface, lane markings, building height, tree canopy, material classes) with permissive licenses?
6. How do datasets overlap and conflict, and which have known systematic errors or known biases?
7. Which datasets look attractive but have restrictive or ambiguous licensing that should be avoided?
8. What practical value would each add to a driving/flight simulation world (e.g. fixing grade separation, tunnels, ground detail, tree placement)?

## Scope hints
Produce a **dataset catalog table** (one row per dataset with the fields in question 2 and a 1-5 practical-usefulness score with justification), grouped by theme, plus a list of regions with notably poor open data. Verify license text directly from the publisher where possible, and mark unverified licenses clearly. Do not download large datasets; sample metadata and small extracts only.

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
