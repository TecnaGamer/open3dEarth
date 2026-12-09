# BENCH-1 checkpoint 1 (2026-12-09)

Role: measurer/designer, CPU only. Model: Claude Opus. Nothing committed; no generator or shared doc edited.

## Done
- Building identified (LOCAL-MEASURED): OSM relation 11506239 (multipolygon, outer + one inner courtyard ring, tags
  building=yes, tourism=hotel, no levels/height). Release feature f-o3e-default-0000000043 (pier1 release, same
  ledger as KERB-1). It IS the large pier building of LIDAR-1/FELLS-6 (footprint 4,430.2 m2, refused by G6).
- Photos: `<data>/bench1/work/photos_near.json` (script `<data>/bench1/scripts/b1_photos.py`): 718 images within
  130 m; nearly all from the street side (north). No photo of the south (water) end; west/east long sides only at
  grazing angles from the street; one interior photo (not usable, excluded).
- Lidar (`b1_lidar.py`, `<data>/bench1/work/lidar_measure.json`): head house roof about z 22.0-22.5 (top 25.5),
  pier wing about 13.2 median (p90 14.6-15.1, 12 deg slopes), south end 9.3-9.7; release flat 14.889, base 1.547.
- Layout (`b1_layout.py`, `<data>/bench1/work/layout_beamng.json`): one grid (ground 3.77 + 3 x 3.06), 1,005
  identical windows at 1.8 m spacing, 4 doors, 267 round heads on row 2, no portal arch, columns or pediments.
- Addendum from coordinator: frame the benchmark as a ladder of tiers; rank capabilities across tiers.

## Remaining
Per-side eave heights vs lidar; hand-read more photos (N oblique perspectives); renders (render_package --extra);
BENCH1.md; final handoff.
