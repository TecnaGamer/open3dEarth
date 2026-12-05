# Open3DEarth

**Status: experimental, under active development, not production-ready. No official world releases exist yet.**

Open3DEarth is a research and engineering project to build an **offline world compiler**: software that turns legally usable public geographic data (elevation and lidar, cadastral and topographic maps, road networks, aerial imagery, open building and bridge inventories) into a geographically accurate, physically coherent, engine-independent 3D model of the Earth, with provenance recorded for every property.

## Long-term objectives
- A compiler, not a renderer. Output is a set of versioned data products; the included viewer is only an inspection tool.
- One authoritative physical model: roads, bridges, tunnels, terrain, buildings and other solids share one geometry with a single owner per surface (no conflicting overlapping surfaces). Collision is derived only from physical features.
- Provenance and uncertainty on every property: observed, inferred and procedural values stay distinguishable. Gaps are never silently presented as measurements.
- Planetary design: true 3D, float64/integer geodetic coordinates, features whose identity and collision do not change with level of detail.
- Living-world layers (weather, seasons, lighting) kept separate from persistent geometry.
- Open, documented formats. Many consumers (game engines, simulators, GIS, browsers) can sit on top.

## Relationship to BeamNG.Earth
BeamNG.Earth streams and builds the world at run time inside BeamNG.drive. Open3DEarth is a separate, independent project by the same author. BeamNG.Earth is used as a reference implementation and a source of regression cases (we preserve its proven *capabilities*, not its implementation). Open3DEarth contains no BeamNG.Earth data, and BeamNG.Earth is not modified by this project. Open3DEarth is not affiliated with BeamNG GmbH.

## Offline compiler architecture (summary)
Source adapters (public data with recorded licence, version and checksum) -> observation records -> reconstruction (terrain, roads, bridges, buildings, vegetation instances) -> a single-ownership validator that checks the *delivered* artifacts with exact integer geometry -> content-addressed release (visual glTF, separate collision, feature table, provenance, manifest) -> optional compressed delivery package. Validators judge the shipped files, never a stand-in. Releases are deterministic: the same inputs and code give byte-identical output on the same machine. See `DECISIONS.md`, `REQUIREMENTS.md`, `architecture/` and the `compiler/**/DESIGN_*.md` notes.

## Current implementation status (honest summary)
- Python offline compiler in `compiler/` with automated tests. Compiles two local ~1 km² regions (Rotterdam, NL, around the Erasmusbrug; Bergen, NO, around Nonnekloppen/Fløyfjell) from public data. The compiled regions are **not** distributed here.
- Working: coordinates and identity ledger, exact ownership validator, terrain (error-bounded triangulation), roads and bridge landings, an experimental reference-line bridge-deck model (one bridge so far), building roofs (partial coverage), vegetation and street-furniture instances, material classes, compact binary products, independent validators, a local static viewer.
- Prototype only: road markings (not wired into the compiler), bridge structure records.
- Not working or not started: complete bridges and tunnels, kerbs (fail the exact gate), marking topology from lane connectivity, water, planetary-scale tiling, other regions, any consumer integration.
- Known limitations are tracked in `TASKS.md`, `BACKLOG.md`, `RISKS.md` and `docs/VALIDATION_BASELINE.md`. Measured numbers are single runs on one machine and are labelled as such (PUBLISHED / LOCAL-MEASURED / DEDUCED / ESTIMATE / HYPOTHESIS).

### Rendered examples
Renders of locally compiled output from the integrated build of commit `7c4350d` (Rotterdam release `500fce03…`, Bergen release `13a7374d…`), made with the inspection viewer, not a game or product. Trees appear only as trunk proxies here and bridge decks are incomplete: these frames show what exists today, flaws included. Data sources and attribution: `docs/DATA_LICENSING.md` (contains OpenStreetMap data (c) OpenStreetMap contributors, ODbL, and Dutch and Norwegian open government data).

| | |
|---|---|
| ![Rotterdam oblique](docs/screens/int1/rot_02_oblique_SW.jpg) | ![Bergen oblique](docs/screens/int1/ber_02_oblique_SE.jpg) |
| Rotterdam around the Erasmusbrug (oblique) | Bergen, Nygård/Fløyfjell (oblique) |
| ![Street level](docs/screens/int1/rot_g01_street_trees.jpg) | ![Roofs and facades](docs/screens/int1/rot_g06_roof_facade_closeup.jpg) |
| Street level: road, lamp posts, tree trunks | Building roofs and facades (partial roof detail, some demoted to flat) |
| ![Bergen terrain](docs/screens/int1/ber_g02_terrain_slope_trees.jpg) | ![Bridge deck](docs/screens/int1/ber_07_bridge_deck_walk.jpg) |
| Bergen terrain slope with tree trunks | Bergen bridge deck (reference-line model, one bridge) |
| ![Kerbs](docs/screens/int1/rotkerbs_g03_kerb_footway_closeup.jpg) | ![Markings prototype](docs/screens/mark1/rotterdam_vasteland_top.png) |
| Experimental kerb build (opt-in, has known regressions) | Prototype road markings (not yet in the compiler) |

## Development instructions
Requirements: Linux, Python 3.14, packages pinned in `compiler/requirements.lock` (all permissively licensed, see `THIRD_PARTY.md`).
```
python -m venv ~/open3dearth-data/envs/py && ~/open3dearth-data/envs/py/bin/pip install -r compiler/requirements.lock
PY=~/open3dearth-data/envs/py/bin/python
$PY -I -B -m unittest discover -s compiler/tests -t .      # some tests need locally acquired data
```
Geographic data is **not** in this repository. Acquisition scripts in `tools/acquire/` download public data into a separate data directory (default `~/open3dearth-data/`, never inside the repo). Each source's licence is recorded in `compiler/terms/registry.json`. Compile a region with `PYTHONPATH=. $PY -B -m compiler compile-region --region compiler/real/regions/<region>.json --out <dir>`; validate with `PYTHONPATH=. $PY -B -m compiler validate --release <dir>`. Read `AGENTS.md` for the project's working rules (evidence labels, no fabricated citations, invariants-first method).

## Licensing and data attribution
- **Software:** MIT (see `LICENSE`); it covers original source code and documentation in this repository only.
- **Geographic data is licensed separately** and is never relicensed by this repository. See `docs/DATA_LICENSING.md` for per-source licences and attribution duties (e.g. AHN4 CC0, BGT/NWB CC0, 3D BAG and PDOK aerial imagery CC BY 4.0, AHN5 CC BY 4.0, NVDB NLOD 2.0, OpenStreetMap ODbL). Some licensing questions, notably how ODbL applies to compiled 3D packages, are unresolved, so compiled geographic products are not published.
- Screenshots under `docs/screens/` are renderings of derived data and carry the attribution listed in `docs/DATA_LICENSING.md`.
- Third-party software notices: `THIRD_PARTY.md`.

## Contributing
Early-stage and opinionated; issues and discussion are welcome. Please do not attach restricted data or credentials. See `CONTRIBUTING.md` and `SECURITY.md`.
