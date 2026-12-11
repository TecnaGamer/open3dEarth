# CV-5 pre-registration: position-tolerant region statistics from the aerial orthophotos (no registration, no per-feature placement)

Written and hashed BEFORE any ortho pixel is turned into a statistic. Owner decision 2026-12-10: after five failed registration attempts
(CV-2, CV-3, CV-4) the aerial is used ONLY for region statistics robust to a 1-2 m shift. Scripts: `<data>/build/tmp/cv5/`. Heavy runs
`flock -w 900 /tmp/o3e-heavy.lock nice -n 19`, OPENBLAS_NUM_THREADS=2, CPU only, `envs/py` (numpy/PIL/shapely; no scipy/sklearn, so k-means is hand-written).
Nothing fetched. Labels per AGENTS.md. Amendments (if any) are appended as `PREREG_AMEND<n>.md`, labelled, hashed; failed bars stay on record.
Attribution if any derived fact ships: "Contains data from the State of Maryland (MD iMAP three-inch imagery)"; PDOK: "Luchtfoto 2025: Beeldmateriaal.nl, CC BY 4.0".

## 0. Privacy
Every statistic, mask and crop excludes the CV-2 private mask (`<data>/build/tmp/cv2/private_mask_utm.wkt`, 40 m buffer) PLUS a further 20 m (total 60 m
from the home): cells inside are set invalid before any aggregation. No image is viewed or cropped for the Fells area; statistics only. No addresses or
house numbers in repo files. Photos are measurement-only: no pixel enters a build.

## 1. Data (all local, nothing fetched)
- Fells ortho: MD iMAP 2025 mosaic, 25 tiles, 0.08 m, origin (362310, 4349560), 600 m square (as `cv2/common.py`). The `ortho_fellspoint_sites` A/B/C windows
  lie inside the same mosaic (C's western 24 m excepted), so they are NOT an independent replicate; they are not used.
- Fells truth: lidar `derived/lidar1_2026-12-08/work/crop.npz` (classes 1 unclassified, 2 ground, 9 water, 7/18/20 noise; NO class 5/6, so canopy is DEDUCED
  from height). Overlap with the ortho: x 362320-362840, y 4349560-4349860. OSM `raw/osm_fellspoint_2026-12-08/overpass.json` (+ `_north`) for buildings, highways,
  footways, water, converted with `compiler.real.sources_no.LonLatToRegion(6347)` (region coords = UTM 18N to < 0.2 m, DEDUCED). OSM footprints stand in for our
  compiled building footprints (the compiler builds the same footprints from OSM, DEDUCED); roads/sidewalks are OSM lines buffered by half widths (CV-4 table,
  sidewalk/footway 1.2 m wide), NOT compiled geometry (compiled artefacts are not stored locally).
- Rotterdam replicate: PDOK 2025 ortho 8 cm, `raw/ortho_rotterdam` (1 km, RD 92300-93300 x 435400-436400, 25 tiles) and BGT `raw/bgt/rotterdam_slice1`
  (wegdeel, ondersteunendwegdeel, begroeidterreindeel, onbegroeidterreindeel, waterdeel, pand) as truth for cover and pavement material (PUBLISHED registry, ~0.2 m).
  AHN4 LAZ was skipped at download (>1 GB), so there is no lidar height for Rotterdam (DEDUCED); trees are not separable from grass by height there.
- The one-crop `raw/pdok-luchtfoto-mark1` is a subset of the same layer family and is not used.

## 2. Common raster
0.4 m cells (5x5 source pixels, mean RGB in 8-bit sRGB, no gamma handling; Rotterdam the same since 0.08 m). Per cell: R,G,B; Y = 0.299R+0.587G+0.114B;
gi = G - max(R,B); T = std of Y over the 3x3 cell neighbourhood (1.2 m). Block = 40 m, grid anchored at the ortho origin; a block is valid when >= 60 % of its
cells have ortho data, are outside the private zone, and (for truth classes) inside the truth overlap. DEV/TEST by checkerboard parity of the block index
(DEV even, TEST odd). Thresholds are chosen on DEV only, TEST is scored ONCE. Rotterdam uses the thresholds chosen on FELLS DEV (transfer test, no refit);
then, informationally, a Rotterdam DEV refit is reported but NOT used for the bars.

## 3. Cover shares (deterministic, non-learned)
Rule order per cell: water, vegetation (tree/grass), bare, else impervious.
- vegetation: gi >= gv and Y >= 25.  tree if (T >= tt or Y <= yt) else grass.   grid gv {0,2,4,6,8}, tt {3,5,7,9,12}, yt {60,80,100,120}.
- water: not vegetation, T <= 2.5 and Y <= yw, grid yw {50,70,90}.  (flat dark surface; asphalt shares this and is expected to confuse, see score.)
- bare: not vegetation/water, R - B >= db and gi < 0 and 90 <= Y <= 200 and T <= 4, grid db {12,18,24}. Fells has no bare truth: no claim there.
- impervious: the rest.
Selection on DEV per class: maximise (1 - median abs block share error). Tree/grass/bare/water pixel-level F1 vs truth is reported as information only.
Truth: Fells tree = 1 m cell where max height above local ground (class-2 median grid, 1 m, nearest fill) of class 1 returns >= 2.5 m, outside OSM
buildings buffered 1.5 m; Fells water = cell with a class-9 return, or OSM water polygon; Fells impervious = union(OSM buildings, carriageways, footways,
parking) (known to MISS driveways/yards, so it is a lower bound; truth bias is reported, not hidden). Rotterdam truth = BGT classes (trees overhanging roads
are not in BGT, so a vegetation-vs-BGT-begroeid comparison has a known negative bias; reported with the bias). Lidar vs ortho date mismatch is a limitation (DEDUCED).
Bars on TEST blocks (valid blocks with truth coverage; N >= 12 else "not testable"), per class with truth:
- B-C1 tree share (Fells): median |share error| <= 0.08, p90 <= 0.20, Pearson r >= 0.85, region-level |error| <= 0.03.
- B-C2 water (Fells, both places where it exists with >= 3 test blocks with truth water share > 0.05): median <= 0.10, region |error| <= 0.05.
- B-C3 impervious (Fells and Rotterdam): median <= 0.10, r >= 0.80.
- B-C4 vegetation total (Rotterdam, transfer): median <= 0.10, region |error| <= 0.05 (relative to BGT begroeid, bias reported).
- B-C5 grass vs tree (Rotterdam, BGT begroeid fysiek_voorkomen grass vs wood classes only, polygons eroded 1 m): pixel accuracy >= 0.80 AND tree recall >= 0.6.
- B-C6 bare (Rotterdam, BGT onbegroeid 'onverhard'-type polygons eroded 1 m, >= 12 000 cells or "not testable"): precision >= 0.6 AND recall >= 0.5.
- B-C7 negative control: truth shares permuted across TEST blocks (fixed seed 5): median error >= 2 x real median for each passing class (the bar discriminates).
- B-C8 fixtures: synthetic cell raster all neutral grey (gi 0, T 0) gives tree 0, vegetation 0; synthetic green + noise T 8 gives tree >= 0.95 (sanity of rules).
- B-C9 determinism: two runs byte-equal canonical JSON (values rounded to 0.001).
A class passes only if every bar listed for it holds.

## 4. Roof colour table
Roofs = OSM (Fells) / BAG pand (Rotterdam) polygons shrunk 2.0 m (inward buffer; empty ones dropped), cells not in the private zone, Y >= 40 (no deep shadow), gi < 8
(no overhanging foliage). Quantised palette: k-means (k = 5, init at the Y quantiles 10/30/50/70/90 of the pooled cells, 30 iterations, Lab-free, in RGB), centres
rounded to integer RGB, shares in integer permille summing to 1000, sorted by Y. Class table: dark (Y < 80), mid (80-139), light (>= 140) x (neutral | red-brown: R-B >= 30 and R > G).
Truth available: none for colour; the tests are about contamination and stability:
- B-R1 purity (Fells): fraction of sampled cells that are lidar-confirmed roof (height above ground >= 2.5 m at the cell) >= 0.85.
- B-R2 contamination: the dominant-class share and the Y-weighted mean RGB of purified cells vs all sampled cells differ by <= 6 CIE76 dE (Lab) and class-share L1 <= 0.08.
- B-R3 shift tolerance: footprints translated by 2 m in 8 compass directions (after shrink): region class-share L1 vs unshifted, median over the 8 <= 0.10 and max <= 0.15; mean-colour dE median <= 6.
- B-R4 split-half: buildings split by parity of their sorted index: class-share L1 between halves <= 0.10 and palette dE (k-means centres matched by Y order, mean) <= 8.
- B-R5 replicate (Rotterdam same rules): R1 not applicable (no lidar), R2 not applicable, R3 and R4 same bars. A cross-city palette difference is expected and not a bar.
Roof colour is region-level fact only; per-building colour is NOT claimed.

## 5. Pavement colours
Fells masks (certain by our own geometry, built from OSM): carriageway interior = OSM vehicular highway buffer by (half width - 2.0 m) (>= 0.5 m radius), minus
buildings buffered 3 m, minus 6 m of any other class; sidewalk interior = footway/sidewalk lines buffered 0.6 m, minus carriageway buffer(half width) and buildings 2 m.
Rotterdam masks: BGT wegdeel carriageway functions (rijbaan...) and voetpad/fietspad polygons eroded 1.0 m. Cells with gi >= 0, T > 8 (cars, marks, leaves), or Y < 40 are removed;
the statistic is the trimmed (25-75 percentile on Y) mean RGB and a 3-centre palette per class, same quantisation as roofs.
- B-P1 (Rotterdam, TEST blocks with >= 400 cells of both a closed-surface (BGT 'gesloten verharding') and an open-surface ('open verharding' / klinker-like) pavement polygon): classifying
  each polygon-in-block by its trimmed colour (rule fixed on DEV: threshold on R - B and on max-min chroma) reaches accuracy >= 0.85 on TEST.
- B-P2 (Fells, OBSERVED fact: sidewalks around the public square are red brick; owner description): the region sidewalk trimmed mean has R - B >= 20 and R > G, and the
  carriageway trimmed mean has chroma (max-min) <= 30. A miss is reported, since only a subset of sidewalks is brick.
- B-P3 shift tolerance: masks translated by 2 m in 8 directions: region trimmed-mean dE vs unshifted, median <= 6, max <= 10 (both classes, both cities, Fells masks only
  for Fells; Rotterdam BGT masks eroded 1 m are shifted likewise).
- B-P4 split-half by block parity: region trimmed-mean dE between halves <= 6.
- B-P5 mask contamination (Fells, lidar HAG): fraction of sampled carriageway/sidewalk cells with lidar height-above-ground >= 1.0 m (cars, trees, walls) <= 0.10.
A statistic passes only if every listed bar holds for it.

## 6. Outputs and decisions
Report per statistic: held-out error, pass/fail per bar, bias, N. Decide per statistic: becomes a pinned region fact (integer-only, sha256, deterministic canonical JSON; layout in report),
or does not. Wire a compiler hook ONLY IF at least one statistic passes every bar and is simple (a colour table); otherwise spec only. No bar is weakened; one repair round at most on a
failed finding, a second one stops the task.
