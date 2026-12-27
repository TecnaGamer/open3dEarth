# BNEPACK-1 design note: measured building shapes as a pack for BeamNG.Earth

Owner's go: 2026-12-27 ("Baltimore building pack", both repositories, off by default). Labels as in AGENTS.md.
Code: `bne_pack.py`. Tests: `compiler/tests/test_bnepack1.py`. Reader: BeamNG.Earth `server/o3eshapes.py`.

## 1. What it is
BeamNG.Earth has no measured US roofs outside New York. `lidar_shapes.py` has them for a compiled area. This exporter
writes the CORRECTED shells as BeamNG.Earth building parts; BeamNG.Earth keeps its streets, facades and every building
the pack does not hold. It is not a level build and changes no other output of this repository.

## 2. Invariants
- One owner per value: outline and heights come from the shell as it is; nothing is measured or guessed again here.
- No absolute height leaves the exporter. Heights are above the building's own base, because BeamNG.Earth puts sea-level
  elevations where this project puts ellipsoidal heights (about 33 m apart in Baltimore, ESTIMATE).
- Position is the inverse of the mapping the release used for its OSM outlines (`furniture.georef`), so a record returns
  to the map outline it was measured on. BeamNG.Earth joins by point in outline and area ratio 0.8 to 1.25.
- A building is exported only if its parts, evaluated as the reader draws them, reproduce the shell's roof: 97 % of it
  covered, mean error at most 0.15 m, 95th percentile at most 0.50 m (fixed before any real result; ESTIMATES). Others
  are counted in the report and stay as BeamNG.Earth draws them.
- Only geometry is written. No ids, keys, attributes, years, addresses or gate reasons.
- Only outlines of allowed sources (default: OpenStreetMap). The pack inherits their terms (ODbL-1.0) and the lidar's.
- OUT is refused inside the repository. Nothing is uploaded; publishing a pack is a separate owner decision.

## 3. Format `o3e-bne-shapes@1`
`manifest.json` (written last; sha256 of every shard, credit, parameters, report) and `14/<x>/<y>.npz` per web-mercator
cell. Per building: point (lat, lon in 1e-7 degree), area, part count. Per part: bottom, top, roof rise (cm), compass
direction the roof falls (0.01 degree), corner count, corners as offsets from the building's point. Rise 0 is flat.
Holes over higher roofs are filled and the higher roof stands on them; light wells are cut open.

## 4. Run (on the machine that has the compiled release)
    python compiler/adapters/beamng/bne_pack.py --release <release dir> --shapes <building_shapes.json> \
        --out <new folder outside the repository> --credit "Lidar: USGS 3DEP. Outlines: (c) OpenStreetMap contributors, ODbL"
Then start BeamNG.Earth's server with `BNE_O3E_SHAPES_DIR=<that folder>`. The printed report has the exported and skipped
counts and the error of the parts against the shells.

## 5. Status and limits
- LOCAL-MEASURED on synthetic buildings only (2026-12-27). Not run on Fells Point data; not seen in the game.
- Not carried: chimneys, parapets, dormers, facades, kerbs, building years.
- BeamNG.Earth logs the pack's credit line but does not show it on screen yet (its credit list is in its Rust module).
  That is needed before any pack is published.
