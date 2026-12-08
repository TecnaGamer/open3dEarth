# DEMO-19 checkpoint 2: identification by eye (in progress)

## Done
- Tools (data root, not repo): `<data>/demo19/scripts/sheets.py` (photo view toward a building next to a flat
  render of the shipped shells from the Mapillary position, id-buffer labels on visible pixels; modes: per building,
  `img:<id>:<bearing>:<fov>`, `perp:<s0>:<s1>:<bearing>:<fov>`), `planmap.py` (footprints, route s ticks, photo
  dots), `frontage.py` (route-side frontage and s range per building). Output `<data>/demo19/work/{sheets,views,views2}`.
- Camera positions confirmed metres off (photo features 3-12 m along the row from the render), as DEMO-16 said;
  identification is by order along the street, neighbours, roof outline, frontage widths.

## Identified (by eye; DEDUCED from order + neighbours)
- 02364 (corner Willemskade/Willemsplein, s 409-443): hotel; 2025 slate-blue spandrel bands, white ribbon
  windows, glazed ground floor cafe with striped awnings; corner loggias. 2020 photo shows the bands paler (repaint?).
  Images 1866239744198542, 632544996512621, 1807815259781258, 2241622102922872, 688607060756569 (+217046786610890 2020).
- 02363 (s 391-406, next to the hotel): ochre/buff brick, punched windows white frames, top floors white panels;
  glazed ground floor with mural. Images 632544996512621, 1107111904566585, 688607060756569, 1371922077442384.
- Willemskade row south of 02363, by facade count = footprint count: 02480 cream-yellow with stacked balconies,
  02477 orange-brown brick with balcony bands and awnings, 02481 cream with balconies + yellow awnings, 02479 corner
  cream/white with dark ground floor + awnings. Images 623217953433261, 1371922077442384, 1107111904566585,
  621606617625752, 474309283858836 (2020), 173189154705868 (2019).
- 02679: dark anthracite/black stone podium with yellow V-columns, tower above with beige-orange balcony bands.
- 02551: light grey stone office, dark ribbon windows, glazed top floors, glazed ground floor (restaurant, white brick piers).
- 02614: red-brown brick corner block, rounded corner turret, striped window awnings, shop ground floor.
- 02469: dark grey/charcoal brick podium with ribbon windows, glazed ground floor; two towers above.
- 02349: NOT identified reliably (panos hug the facade; left out so far).

## Next
02516, 02352, 02585, 02673 checks; then facts, format extension (balconies, window bands, palette), file, build.
