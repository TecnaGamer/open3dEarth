# BENCH-1 checkpoint 2 (2026-12-09)

Done since checkpoint 1 (all LOCAL-MEASURED unless marked; files under `<data>/bench1/`):
- Per-edge wall-top vs lidar (`work/sides.json`): head house about 20.2 m above base, generated 13.3 m (error
  -6.8 m, length-weighted); wing outer walls 8.1 m (+5.3 m); south end 7.8 m (+5.5 m); courtyard walls 12.1 m (+1.2 m).
- Courtyard: lidar returns at 9-16 m over most of it; the ortho shows a glazed atrium roof with trees below (the
  release and the level leave it open to the deck).
- Ortho read: head house flat roof with a raised roof monitor; wing has two long pitched roofs (about 12 deg) with a
  hip at the south end, flat terraces between them and the atrium, dormers at about 5.5-6 m spacing (ESTIMATE).
- Photos read by eye: north front (pano 508689473877178), NW and NE obliques (794890448066239, 840611263207194), west
  wing (302520528139314), north obliques (2931105843844575, 461312468293623). No south or courtyard photos.
- Renders (`img/render_pier1`, `img/render_fells8`; pairs `img/pair_north.png`, mosaic); package numbers
  (`work/pkg_{pier1,fells8}.json`): deck next to the building pier1 -0.02..-0.23 m vs lidar, fells8 -0.57..-1.95 m.
- Layouts identical between pier1 and fells8 except z0 (1.6338 vs 1.6258).

Remaining: write research/places/bench1/BENCH1.md (spec, metrics, tier ladder, ranking), handoffs/BENCH-1-final.md,
public-text check.
