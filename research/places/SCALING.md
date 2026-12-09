# Scaling audit: what works anywhere, what was made by hand for one place (AUTO-1, 2026-12-09)

Question: the project must work for every place on Earth. Which parts of ground, street and building generation
already work from open data alone, and which per-place hand work remains? Labels as in AGENTS.md. Source: a read of
the code and handoffs on 2026-12-09 (a read-only sub-agent of the same model family made the file:line inventory; I
checked the facade and observation parts myself). Everything here is DEDUCED from code unless marked. Nothing was
run for this audit. The automatic facts experiment is in [AUTO_FACTS.md](AUTO_FACTS.md).

Classes:
- **GENERAL**: works for any place from open data, with no per-place hand work.
- **PARAMETERISED**: general code that still needs a value chosen by hand for each place (a style set, a flag,
  region numbers).
- **PLACE-SPECIFIC**: hand-made for one place or country: data files, constants, palettes, or a reader for one
  register.

## 1. Bottom line
- The building, road and ground generators are mostly general code. Each new place is held back by four things:
  1. **Geodesy and country tables.** Only the Dutch, Norwegian and US (UTM 10-19) height and coordinate profiles
     exist. A region in Spain or Japan is refused before it compiles. Kerb styles, lane-marking rules and the aerial
     photo path also cover only a few countries.
  2. **Hand-written files per place.** Region JSON, route, terms records, waterfront data and facade observation
     files.
  3. **Register readers.** Each city's register needs its own reader: the BAG reader covers the Netherlands, and
     Baltimore Real Property plus Maryland parcels cover Fells Point.
  4. **Building appearance.** It comes from a style set chosen by hand, from palettes that grew with each place,
     and from photo facts read by eye.
- For building appearance, which is the subject of this task:
  - The generator and the observation mechanism (`o3e-facade-observations@1`, DESIGN.md 15.1) are place-neutral.
  - What feeds them is not:
    - which style set to use, chosen by hand (`--facades midatlantic_rowhouse` exists for one region);
    - palette entries added for each place (`facade_tex.STYLE_WALL_TYPES`, `OBSERVED_PAINT`);
    - 133 photo facts typed in by an agent reading photos by eye (FELLS-3/4).

## 2. Inventory
| Area | Where | Class | Per-place hand work today |
|---|---|---|---|
| Height and coordinate profile | `compiler/real/geodesy.py` `PROFILE_BY_CRS` | PLACE-SPECIFIC (NL, NO, US UTM 10-19 only) | A new pinned profile and geoid grids for each new country. |
| Elevation input checks | `compiler/real/crs_evidence.py` | GENERAL rule, hand input | A `source_declarations` entry for each file (survey, geoid, basis). |
| Terrain | `compiler/real/scene_osm.py` (DEM drape), `compiler/real/places/derive.py` | GENERAL code, PARAMETERISED region | Download by hand. Region JSON: bbox, drape cell, `sea_level_mm` measured from lidar water. There is no global-DEM rung yet. |
| Ground surface classes | `scene_osm.py`; `road.py` `COUNTRY_GROUND` | Geometry GENERAL; look PLACE-SPECIFIC | The generic profile has no landuse classes. Only the US gets a sidewalk ground look. |
| Road geometry and widths | `scene_osm.py` width ladder (OSM width, lanes x lane width, class default) | PARAMETERISED | Per-region lane, parking and class widths (ESTIMATE). NL uses BGT/NWB and NO uses NVDB instead. |
| Lane markings | `compiler/real/markings/conventions.py` | PLACE-SPECIFIC (NL, NO) | No rules elsewhere, so a US, ES or JP release has no lane lines. |
| Kerb geometry | `compiler/real/kerb_osm.py`, `places/kerb_measure.py` | GENERAL code, PARAMETERISED | Kerb default height, a pinned measurement file, a terms record. |
| Road surface look | `compiler/adapters/beamng/road.py` `STYLES`, `COUNTRY_STYLE` | PARAMETERISED (tables for NL, BE, DE, US) | Other countries fall back to an NL-type kerb. Fells Point used `--road-look granite_curb`, chosen by hand. |
| Measured paving colours, waterfront items | `waterfront.py` plus an `o3e-waterfront@1` file | General code, PLACE-SPECIFIC data | Colour patches picked by eye. Paving and lamp rows read from photos (FELLS-5). |
| Crossings, street furniture | `furniture.py` OSM rules | GENERAL (the BGT rung is NL only) | A spec file listing the source files (mechanical). |
| Trees | `canopy.py`, `tree_evidence.py`, `trees.py` | GENERAL, PARAMETERISED | `--drop-trees` is chosen by hand. |
| Footprints and heights | NL `scene.py` (BGT, 3DBAG), NO `scene_no.py`, generic `scene_osm.py` ladder (lidar p70, OSM height, levels, default) | NL and NO adapters PLACE-SPECIFIC; generic PARAMETERISED | Per-region default heights and storey height (ESTIMATE). |
| Roofs | NL LoD2.2 from 3DBAG; `lidar_shapes.py` elsewhere | NL PLACE-SPECIFIC; `lidar_shapes` GENERAL | Flags for clouds without a building class. Crop and run per place. |
| Facade geometry | `facade.py` `Facades` (F1-F6, layout record) | GENERAL | none |
| Facade style sets | `facade.py` `STYLE_SETS`: `temperate_brick` (calibrated by eye on street photos), `rendered`, `midatlantic_rowhouse` | PARAMETERISED in code; PLACE-SPECIFIC in origin | Chosen by hand. There is no set for render with enclosed balconies, timber machiya or shophouses: a new region needs a new set. |
| Facade palettes | `facade_tex.py` `WALL_TYPES`, `STYLE_WALL_TYPES`, `OBSERVED_PAINT`, `FRAMES` | PLACE-SPECIFIC in origin | Every place so far added entries (sRGB values by eye, ESTIMATE). |
| Era and use inference | `facade.py` `_plan` (year cut-offs; era from `roof == "slanted"`; use words include Dutch) | GENERAL with an NL bias | Outside NL the release carries no roof type, so the old-low class is never chosen (DEDUCED). |
| Register facts | `tools/acquire/bag_use.py` (NL); `tools/beamng/place_evidence.py` (OSM: general; Baltimore Real Property and Maryland parcels: place-specific) | Readers PLACE-SPECIFIC; fact format GENERAL | A new reader for each register: the Spanish Catastro, Japan's PLATEAU, and others. |
| Photo facts | FELLS-3/4: read by eye, typed into the facts file; DEMO-16 `photo_poses.py` (general pose code; did not reach its bar) | PLACE-SPECIFIC hand work | About 4-5 facts per building, by eye, for every building. **This is what AUTO-1 tries to automate.** |
| Textured city mesh | `appearance_rdam.py` | PLACE-SPECIFIC (Rotterdam, PRIVATE) | n/a |
| Aerial photo on ground and roofs | `ortho.py` (`EPSG:28992`) | PLACE-SPECIFIC (NL) | It refuses any other frame. |
| Daylight | `look.py` (sun from the frame origin) | GENERAL | none |
| Water | `scene_osm.py` coastline, OSM water at `sea_level_mm` | GENERAL, PARAMETERISED | Sea level measured by hand. |
| Routes | `compiler/adapters/beamng/routes/*.json` | PLACE-SPECIFIC | Ways and place texts chosen by hand. The lane offset is to the right; left-hand traffic is unverified. |
| Terms registry | `compiler/terms/registry.json` | Prefix records GENERAL (OSM, BGT, NVDB); product records PLACE-SPECIFIC | A hand-written record for each new DEM, lidar or derived product. |
| Acquisition | `tools/acquire/acquire_rotterdam.py`, `acquire_bergen.py`; Fells acquisition was done by scratch scripts outside the repo | PLACE-SPECIFIC | A script or manual download for each place. Street photos need a user token. |

## 3. Hand work for a new neighbourhood today (for example a street in Cadiz or Kyoto)
1. Add a geodesy profile with its grids. Without one the compile refuses.
2. Download the DEM and lidar by hand, write the source declarations, and run `places/derive.py`.
3. Write the region JSON: bbox, sea level, lane and class widths, default heights, storey height, kerb defaults.
4. Write terms records for each derived product.
5. Write a route file. For Kyoto, check left-hand traffic.
6. Optional: measure kerbs.
7. Choose the tree flag.
8. Facades: none of the three style sets fits. Write a new style set and new palette entries, or accept a wrong look.
9. Facts: write a register reader (if open register data exists). Photo facts take a person reading photos.
10. Choose the road look. ES and JP are not in the country tables.
11. Optional: a waterfront or paving data file read from photos.
12. Missing in a new country: lane markings, the aerial photo, and LoD2 roofs (unless `lidar_shapes` is run).

## 4. What would remove the appearance hand work (proposal; details in AUTO_FACTS.md)
- **Replace style sets with data-derived regional priors.** Cluster the facts measured per building (colour,
  material, floors, bay spacing, shopfront, trim, cornice) by region cell, era band (register year where present)
  and OSM tags (`building`, `building:material`, `building:colour`, `roof:shape`).
  - The prior for an unobserved building is the empirical distribution of its cluster, not a hand-written family
    table.
  - Where no facts exist at all, fall back to the nearest cell with data, then to a global prior.
  - Each prior entry is labelled with its support (n buildings, cells) and is INFERRED.
- **Replace palette growth with measured colours.**
  - The renderer takes observed sRGB as a parameter on a neutral material.
  - Snapping to a fixed palette, and adding entries each time a place needs them, then stops being needed.
  - This touches `facade_tex.py` (adapter code), so it is a proposal for its owner.
- **Replace reading photos by eye with automatic extraction.** The extractor must abstain when it cannot read a
  facade, and it is measured against held-out hand readings. AUTO_FACTS.md measures where this stands today: not
  yet usable (section 5 there), because associating a photo with a building fails before extraction starts.
- **Register readers stay per register.** They are small, but a person must find the register and write each one.
  The fact format (`USE_CATEGORIES`, `construction_year`, `group`) is already place-neutral.
