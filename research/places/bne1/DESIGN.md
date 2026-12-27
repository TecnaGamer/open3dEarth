# BNE-1 design note: BeamNG.Earth reads the instruction files (slice 1: Fells Point buildings)

Owner directive: `requirements/USER_DIRECTIVE_2026-12-27_instruction_files_earth.md`. Labels per AGENTS.md.
o3e = this repository, BNE = the BeamNG.Earth repository. User page: BNE `docs/INSTRUCTION_FILES.md`. Storage and cost: `STORAGE.md` here.

**Status: off by default. Not yet checked in the game, and not yet run on real Fells Point files.** Everything measured so far used a
small synthetic site with invented buildings (`compiler/tests/synthetic_site.py`).

## 1. Decision
- The instruction files are the only source. BNE reads a site folder directly, with this repository's Rust reader. No second format, no
  export, no baked models, no side file with colours or owners. The building pack (BNEPACK-1) is dropped for this reason.
- What the reader hands to BNE are arrays in memory, never files. BNE may keep its own finished tiles and one small colour cache. Both name
  the digests they were made from, and both can be deleted at any time.
- There is one decoder. BNE carries exact copies of `native/o3e-reader` and `native/o3e-reader-host`, checked by digest, never edited there.
  A change goes into this repository first and is copied again.
- `native/o3e-reader` itself is unchanged: its WebAssembly build is pinned in every published site.

Rejected: a shape pack, baked game models of a site, a JSON or array export of the buildings (each is a second format), a second parser in
Python (it would drift), matching by geometry alone (it adds wrong matches).

## 2. Ownership rule
BNE's map decides WHICH buildings exist. The instruction file decides HOW a building looks, when the building has the same OpenStreetMap id
in both and passes every check. Else BNE draws the whole building as it does today. Every footprint has one drawer at every distance.

Precedence in BNE: landmark, then instruction file, then the other measured sources, then plain rules.
Checks, in order: not a landmark; same id, unique on both sides; same outline; no road through it; its roof is whole; it stands on the same
ground; sane size. The first failed check is counted as the reason. The limits are proposals until real files were audited.

Near the car the building's full geometry (L2) is drawn. The coarser forms and the collision shape are BNE's own code, fed with the file's
height, storeys, roof form and colours. If a near tile has too many vertices, the buildings that save the most are drawn with flat pictures
of their windows, doors and bands instead; none is left out. L1 and L0 are not used: they are merged and have no owner per building (DEDUCED from the format).

## 3. Invariants
| # | Invariant |
|---|---|
| I1 | One source: only files of the site folder are read, and every byte used is checked against the pin that was frozen at the start |
| I2 | Setting not used: the same meshes, keys and opened files as before |
| I3 | One drawer per footprint at every distance; a failed check returns the whole building to BNE |
| I4 | No building is left out to save vertices |
| I5 | Decoded coordinates are never altered; placement is one pure function of the frame record and the target frame |
| I6 | The choice file or BNE does not depend on tile, budget or load order. Exceptions: near tiles are compared on graded ground and far tiles on raw ground, so a building within some centimetres of a ground limit can be the file's near and BNE's far; and a tile that would need too much memory is BNE's as a whole (real files should not come near that, section 5) |
| I7 | The same files and the same map rows in the same order give the same bytes in every process. Another order of the map rows gives the same buildings in another order in the tile file |
| I8 | A changed cell changes the keys only of tiles within about 430 m of it (175 m around the tile, plus two cells of 128 m). That is more than can show it, never less; folder paths never enter a key |
| I9 | No place name, area name or coordinate in the code |
| I10 | A missing or failing file is never kept in a cache as a finished result |

## 4. Frame record (new, one small file per build)
A site says where it is only by a digest: `manifest.frame` is the SHA-256 of the frame record, and `crs_epsg` must not be used to place
geometry (reading level x, y as UTM offsets is up to 8.1 m wrong inside Fells Point, LOCAL-MEASURED). The record itself was only in the release manifest.

- `tiles/<area>/<build>/frame.json` holds the canonical bytes of that record (596 bytes for Fells Point, LOCAL-MEASURED). It is valid only if
  its SHA-256 equals `manifest.frame`, which the pin already certifies. So it needs no new trust and no new build id.
- New builds write it. For an older site: `python -m compiler.web.frame_record <site> <area> --release <release manifest.json>`.
  A site without it stays valid here; BNE refuses it, because it cannot place it.
- It sits beside the build because the next publish keeps `tiles/` and drops unknown folders (`compiler/web/object_store.py`, `_retain`).
- The level frame is east-north-up at the area's origin, with z = 0 at NAVD88 height 0. BNE treats it as one of its own world frames.
  For Fells Point the error is about 2 mm across and 6 mm up (LOCAL-MEASURED). The flat frame drifts from sea level with distance
  (0.08 m at 1 km, 2 m at 5 km), so BNE refuses an area that reaches more than 2 km from its origin.
- Adding it changes `compiler/web`, and with it the city plan digest: land it before a city run, never during one.

## 5. Roof ownership
Wall shells, windows and doors are stored per building. Ordinary roofs are not: they are in the tile's shared geometry without an id. They
get an owner by geometry, with no format change:
1. A building's foot is the closed ring of its wall edges at the shell's lowest level (within 5 mm; the ends must meet within 1 cm).
2. A roof triangle of the cell or of its eight neighbours belongs to the building whose foot contains the triangle's middle in plan, after
   moving that point 5 cm against the triangle's normal. If several do, the smallest foot wins (a tower inside the foot of its podium keeps
   its own roof), then the lowest stable id. If none does, it is not drawn, and counted.
3. The roof area must cover 0.97 to 1.10 of the foot, else BNE draws the building. Chimneys, parapets and other extras are drawn, not counted.

Limits on work count within one cell, so they give the same answer in every tile: 1024 edges per foot, and sums for closing the feet, for
finding the owners and for cutting walls along openings. A made-up site of 3,302 row houses used less than a hundredth of each sum
(LOCAL-MEASURED). What is over a limit goes back to BNE. Only the 1 GiB that one call may keep is counted per call.

On the synthetic site (25 buildings: stepped, L-shaped, round, across a cell edge, with parapet, chimney and dormer) all are accepted, each
roof covers 0.999 to 1.001 of its foot, and no roof area is without an owner or claimed twice (LOCAL-MEASURED with `o3e-audit`). On real
files this is a HYPOTHESIS. If it fails there, the format needs owner runs (section 7) before going on.

## 6. What this slice leaves out
Ground, roads, kerbs, water and trees; the file's own textures and normal maps (BNE's materials are tinted instead); collision with steps
and columns; the far skyline; buildings the map does not have, and pavilions; areas over 2 km from their origin; more than one area at once;
downloading or hosting sites (that needs a signed pin first); a switch on the settings page; BNE writing instruction files.
This slice does not make the files smaller.

## 7. Format items to settle before a second area is given out
They change every object, so they are cheap now and dear later. None is decided; none blocks this slice.
1. A global tile key inside each object (grid, level, x, y). Today two areas can both have a tile `2_0_0`, and an object alone does not say
   where on Earth it is.
2. The tile's frame derived from that key, in place of one flat frame per area.
3. One stated datum, epoch and geoid model.
4. Rule and table digests per object, not per site, so that tiles made in different years can lie side by side.
5. An owner for every shared triangle (owner runs in GEO2), so that roofs need no geometry test.
6. "Empty" and "not compiled yet" said explicitly. They are different states.

Two questions for the owner, before wide distribution only:
- the grid: Web Mercator quadtree plus polar grids is recommended, because BNE's tiles already use it;
- may a reader re-create facades nobody observed from a seed and a rule version? This decides between about 1.3 and about 4 TB (below).

## 8. Storage and cost in brief
All ESTIMATES (low / **mid** / high), from `STORAGE.md`. No trees as instances, textures or photos.

| Whole Earth | Size | Storage only, per month |
|---|---|---|
| Today's format everywhere | 158 / **430** / 550 TB | about $6,400 |
| Rules already planned here | 19 / **32** / 72 TB | about $470 |
| Recipes plus observed corrections | 0.4 / **1.3** / 17 TB | about $20 |
| The same, with a full facade record for every building | about **4** TB | about $60 |

- The price is $0.015 per GB-month, as quoted in BNE `docs/HOSTING.md`; not checked again. It covers storage, not compiling or source downloads.
- The two small rows are a target. Nobody has built them. Today's Fells Point site is 4,706,571 B, about 12.5 MB per km2 (LOCAL-MEASURED,
  instr5); 76 % of that is stored triangles.
- Ground is 96 % of the first row. The biggest saving is one height pyramid whose step matches the accuracy of the source: 1 cm to 10 cm
  steps alone save 53 to 63 % (LOCAL-MEASURED on 27 windows). Then: nothing stored for empty land and sea, roads as centre line and profile,
  one shell per building.
- Storage is not the hardest limit. Open bare-earth heights exist for at most about 12 % of land, there is no open worldwide source for
  facades, and at today's speed compiling needs about 75 to 104 core-years for built-up land and about 870 for the rest.
- Detail that no source observed is invented, and must be marked so.

## 9. Gates before it can be more than an experiment
- **Gate A**, on the owner's PC, no game: write `frame.json`, then
  `cargo run --release --locked --manifest-path native/Cargo.toml -p o3e-reader-host --bin o3e-audit -- <site>` (it prints counts only). Proposed pass: at least 90 % of buildings with an
  OpenStreetMap id, 95 % with a closed foot, 95 % of those with a whole roof, under 1 % of roof area without an owner.
- **Gate B**, in the game: at least 85 % of footprints in the area from the file, none twice or missing, ground difference small, frame time
  within the limits, lit windows at night. The default vertex budget is lowered to the largest one that passes.

## 10. Not verified
Any real Fells Point object (ids, rings, roofs, material names, vertices per tile); that BNE's ground there is NAVD88; that both
OpenStreetMap extracts agree; the native library on Windows; shapes over 65,535 vertices with a coarse form in the game; frame time, look and
night; colours from real textures.
