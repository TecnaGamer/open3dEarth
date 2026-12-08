# DEMO-29 final: facade shapes with real depth (designer+implementer, opus)

Nothing committed. Design note: handoffs/DEMO-29-1.md (written before code). Spec: adapter DESIGN.md 15.4.
Checkpoints: DEMO-29-2, DEMO-29-3.

## Implemented, in the order of value (all opt-in by fact; values range-checked on load, fail closed)
1. **Arched openings** (`arches {kind round|segmental, floors?, top?, openings? all|windows|doors, trim?}`).
   - Real depth: a curved reveal at full depth, glass or door panel under the arch, a frame ring that follows the arch
     with a transom at the spring, and an archivolt 3.5 cm proud in place of the lintel or door head.
   - F2 is kept. The hole is still the bounding rectangle, and the two spandrels go back in as wall through the
     released triangles. The area bookkeeping counts them as wall.
   - Rise: round = half the width; segmental = 0.22 x the width (ESTIMATE). Both are capped at 0.45 x the opening
     height.
2. **Oriels / bay windows** (`oriels {shape box|canted|round, floors, bays?, width_bays?, depth?, wall?}`).
   - A closed body (faces, soffit, cap) with recessed windows per face and storey: reveals, glass and frame ring.
     A round oriel gets a glass band per facet.
   - Placed only on the main facade (the street wall nearest a road, then the longest). The wall windows behind it
     are left out.
   - Goes through F3 (body and cap), F4, `Facades._headroom` over the full footprint and the LaneGuard. Drops are
     counted (`oriel_fit`, `oriel_low`). The builder rejects a supplied oriel that lies outside its wall.
3. **Balconies:**
   - `bays: door` (one balcony over the entrance) and `bays: middle`;
   - `run: true` (a continuous slab along a storey with punched windows);
   - `shape: round` (half-ellipse slab and curved railing; headroom judged over the bounding rectangle);
   - `slab: light`.
   - All of these go through the existing balcony paths, so `_headroom` and the lane guard apply.
4. **Frame colour by palette name** (`frame` and zone `frame`): `white cream dark_grey brown dark_green alu`.
   - No black entry: a new atlas cell would change the shared atlas, and so every build. `dark_grey` stands in for
     black.
5. **Glazed ground storey** (`ground_windows: band`): the DEMO-20 band on the ground storey, with a transom above
   3.2 m, F3/F4 and the ground check.
6. **Pediment: NOT done.** On 02619 it rises above the released wall top, and F3 forbids geometry outside the wall
   region.

## Evidence (LOCAL-MEASURED)
- **Fail-first:** `test_demo29.py` (19 tests) on HEAD gives 18 errors (`<data>/build/demo29_bytes/logs/failfirst_head.log`).
  The bad-value test passes on HEAD because HEAD refuses unknown facts.
- **Tests now:** demo10 25, demo12 13, demo19 9, demo20 15, demo23 21, demo28 6 and demo29 19, all OK (logs in the
  same dir).
  - test_demo20's bad value `bays: "middle"` became `"centre"`, because `middle` is now a defined value. This was not
    a weakening.
- **What the tests check:**
  - F3 with the independent edge check, and F2 area;
  - spandrels are wall and the crown is open;
  - a curved reveal exists;
  - JSON round trip of the layout record;
  - `_headroom` mocked low drops oriels and round balconies;
  - `LaneGuard.hits` mocked true drops oriels and balconies;
  - a real lane in front leaves no hits;
  - `check_layout` refuses bad arch/oriel fields;
  - a full `build.build` with the new facts passes the package check.
- **Byte identity:** HEAD (b94c3f3, git archive) against the final code, both with the demo27 inputs and the demo27
  flags plus `--daylight` and `--building-shapes`. Result: 185 files, `diff -rq` empty, sha256 lists equal
  (`<data>/build/demo29_bytes/{head,final}.sha256`, `diff_final.txt`). The same holds for an earlier code state. The
  outputs were then deleted.
- **Observation file:** `<data>/derived/demo29_facade_obs_2026-12-08/facade_observations.json` (sha256 9784291dc283...).
  - Written by `<data>/demo29/scripts/make_obs.py`. It is the demo27 file plus 15 new and 4 replaced OPEN facts on
    13 buildings, with the same labelling, ids, creators/dates, licence and confidence.
  - Open-only, it loads as 354 buildings and 482 OPEN facts, with 110 PRIVATE dropped. No city-model texture was used.
- **Package:** `<data>/out/demo29` (level `o3e_rotterdam_demo29`, zip sha256 899b6cb0619e162a...).
  - Build exit 0, references OK, route passes, facade lane clearance 70 candidates / 0 hits.
  - `check --obstruction` passes (`out/demo29_check.log`).
  - Exactly the 13 observed buildings differ from the demo27-input build.
  - Counts: 2 oriels, 100 arched openings; 14.7k more facade triangles (1.830M total).

## Facts added (DEDUCED by eye; crops in `<data>/demo29/work`)
| Building | Fact |
|---|---|
| 02695 | round arches on floor 0; single balcony over the door on floor 1 (replaces none) |
| 02384 | round arches on floor 0; light continuous balcony run on floor 1 (replaces the per-bay balconies) |
| 02585 | round-arched door |
| Terrace (02390, 02373, 02514, 02515, 02592) | round-arched doors |
| 02476 | round arches on floor 0 and the top storey |
| 02618 | white canted oriel on floor 1, first bay; round arches on floors 1-3 |
| 02619 | round arches on floor 0; frame dark_grey (replaces dark) |
| 02620 | glazed ground storey; frame dark_grey (replaces dark) |
| 02480 | glass canted oriel on floors 1-2, last bay; grey stone lower zone |

## Renders beside the photos
- **Files:** `<data>/out/demo29/renders/cmp_*.jpg` (photo | demo27 | demo29), plus zooms in `<data>/demo29/work/z_*.jpg`.
- **Method:** in-process generator, flat colours. The camera is at the Mapillary pose, so it is metres off. Not seen
  in game.

**Closer:**
- 02695: arched ground windows with light archivolts, and the balcony over the door.
- 02384: arched ground windows and one continuous floor-1 balcony.
- 02585: arched door.
- 02618: the white canted oriel over the restaurant, with arched windows above. This view is close to the photo.
- 02619: arched white ground storey with dark frames.
- 02620: a full-height glazed front with mullions and a transom, instead of a blank glass wall with a door.
- 02480: a glazed oriel at the corner end over a grey ground storey.

**Still not matching:**
- 02619: the pediment is missing.
- 02620: the photo has an opaque projecting floor slab between two glazed storeys; the render has one transom bar.
- 02618: the oriel has no balcony on top. The awnings read as flat dark bands. The ground floor shows generated
  shopfronts, not the restaurant front.
- 02695: the real door and balcony are central. The balcony follows the generator's door bay, and the building gets
  2 balconies (one per street-facing wall segment) where the photo has 1.
- 02390: no arch. No door was drawn on its street wall, and the arches fact only reshapes existing openings.
- Terrace: the single balconies over doors are not added, because I could not attribute them to specific buildings.
- 02476: the rounded corner and its bays are still released facets. The top-storey arches are not visible from this
  camera.
- 02480: the balcony fronts are brick in reality, slabs with railings here. The oriel probably goes higher than the 2
  storeys I could see.
- 02481: round balconies are not confirmed in the photos, so none were added.
- 02614: dark green frames are not confirmed, so the frame was left unchanged.
- 02384's balustrade is stone; it is drawn as a light slab with a bars railing.
- Archivolts use the family trim colour (light stone); orange brick voussoirs (02618) are not expressible.

## Caveats
- One annotator, the same agent that wrote the code. These are readings by eye; oriel depth (0.7 m) and segmental
  rise are ESTIMATES.
- Share-alike for facts read from CC BY-SA photos is still unresolved, as in DEMO-19/20/27/28.
- Photo pixels are only in `<data>/demo29/work` and `<data>/out/demo29/renders`. Nothing private is in the repo
  files.
- No independent review yet. Reviewer family should differ.

## Files
- **Repo (uncommitted):**
  - `compiler/adapters/beamng/facade.py`, `DESIGN.md` (15.4);
  - `compiler/tests/test_demo29.py` (new), `test_demo20.py` (one bad value);
  - `handoffs/DEMO-29-{1,2,3,final}.md`.
- **Data:**
  - `demo29/{scripts,work}`;
  - `derived/demo29_facade_obs_2026-12-08`;
  - `out/demo29*`;
  - `build/demo29_bytes` (45 MB: logs, hash lists, head tree).
- **Shared PC:** nice 19, 2 threads, prlimit 8 GB; heavy steps ran under the flock with a timeout. Only my own
  processes were touched.
