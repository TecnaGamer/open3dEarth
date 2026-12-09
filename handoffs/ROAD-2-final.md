# ROAD-2 final: arrows, cam06 cost, setts (follow-up to ROAD-1), 2026-12-08

Files changed (only these): `compiler/adapters/beamng/road.py`, `compiler/tests/test_road1.py` (16 tests, all pass;
the new ones fail on the ROAD-1 code: ATLAS_V, sett_maps, surfaces, datum, walk roads), `docs/ROAD_LOOK.md` section 8.
No commit.

## 1. Lane arrows (LOCAL-MEASURED)
- All 39 are in the demo35 package: every arrow triangle matches an `o3e_v_marking_white` triangle within 0.1 mm.
  They are up-facing and lifted 2 cm.
- None is near the route. The nearest is 84.2 m from the lane; the others are 86-621 m away (list in ROAD_LOOK 8.1).
  So they are off route, not buried, culled or wrong-facing. The release emits arrows only where OSM has
  `turn:lanes`, and the route's roads have none.
- Hardening: the arrow interior is now kept a full 2 cm above the released carriageway. Before, the minimum was
  3.4 mm, because the outline is draped only at its vertices. 10 of 39 arrows were raised.

## 2. cam06 frame rate
- Within 250 m ahead of cam06, ROAD-1 added 16 of 201 draw nodes and 17k of 592k triangles (about 9 % and 3 %).
  That plausibly costs a few percent, not 21 %. cam03 rose 11 % in the same session, with different load and
  building content.
- Reduction done: kerb + gutter are now one atlas material. That gives 8 road nodes there, and 1031 nodes in the
  level against 1050. The corridor test now runs once instead of once per mesh (faster build).
- Hook wanted (owner of level.py/build.py): `castShadows: false` on `o3e_v_road_*` and marking materials. HYPOTHESIS:
  the field is honoured; to be tested in game.

## 3. Setts / Belgian block
- The Fells Point release carries `osm_surface` and `osm_highway` on every road feature (OBSERVED). road.py now uses
  them:
  - sett / cobblestone / unhewn_cobblestone gives a procedural granite-sett overlay; brick(s) gives CC0 brick pavers.
    The overlay is the carriageway's own triangles, 5 mm up, with UVs along the street.
  - Footway-type `road` features count as footways, so they get kerbs.
  - When the release has no lane tables, the country comes from the frame datum: NAD83(2011) gives US.
- Fells Point, RoadLook run directly: 22 sett features, 10.8k overlay triangles, 10.7 km of kerb. `auto` picks
  `concrete_curb_gutter`; pass `--road-look granite_curb` for the granite curbs.
- No gutter band on sett or brick carriageways.
- Optional hook for FELLS-1 (build.py `_add_feature_visual`): if `rl.surface_look(fid)` names a look, register
  `o3e_v_road_surface_<look>` instead of the released material. Then the overlay is not needed (no duplicate
  triangles; road.py would skip those features).
- What a release should carry instead: palette entries (sett, brick pavers, concrete pavers) assigned from
  `osm_surface` / BGT `fysiek_voorkomen`.
  - Rotterdam: 71 carriageway pieces, 221 parking bays and 7 tram-bed pieces are BGT "open verharding" but rendered
    asphalt.
  - Not changed: brick or concrete block is unknown from BGT.

## Build
`out/road2`: the ROAD-1 command with `--out $D/out/road2 --level o3e_rotterdam_road2` (handoffs/ROAD-1-final.md).
Exit 0, references OK, route identical, obstruction pass. Facade code: the working tree at the time.
