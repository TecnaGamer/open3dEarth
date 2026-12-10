# CV-2 pre-registration (E1 PAV-CHECK, E2 SURF-NL). Written and hashed BEFORE any score, reader label or registration number.

Bars are exactly those of research/places/cv1/REPORT.md section 8 and are not changed here. Everything below fixes only
what that section left open. All thresholds are ESTIMATE until measured. Scripts live in
`<data>/build/tmp/cv2/` (data root `/home/tecnagamer/open3dearth-data`). Python: `envs/py` (numpy, PIL, shapely,
pyproj, rasterio) for E1 and E2 arm A; `envs/torch/venv` for DINOv2 (CPU only, GPU hidden). Heavy steps under
`flock -w 3000 /tmp/o3e-heavy.lock nice -n 19`, OPENBLAS_NUM_THREADS=2.

## 0. Private exclusion (applies to E1; E2 is in Rotterdam)
- Mask = convex hulls of the drawn footprints of the private feature list (`derived/fact1_2026-12-09/private_exclude_pier1.json`),
  unioned and buffered 40 m. A walk, building, crop window or pixel that touches the mask is dropped BEFORE any pixel is read.
- Crop windows (walk bounding box + 8 m) that intersect the mask are dropped. The area is never viewed, cropped, labelled,
  counted by location or sent out. Only the number of dropped walks is reported.

## 1. E1 registration gate (run first; stop and report if it fails)
- Ortho: held MD iMAP 2025 three-inch, 25 tiles r{0..4}_c{0..4}, 120 m each, 1500 px (0.08 m), EPSG:26918, north-up;
  tile (r,c) covers x 362310+120c.., y 4349560+120r..; mosaic 7500 x 7500 px.
- Lidar: held USGS 3DEP crop (`derived/lidar1_2026-12-08/work/crop.npz`, EPSG:6347 UTM 18N, Dec 2024). The ortho
  CRS is taken as the same UTM grid (NAD83 realisation difference is part of what the gate measures).
- Building edges: rule L1 as in the lidar shapes source: class 1, last-or-only return (rn == nr), >= 2.0 m above the
  class-2 ground surface (1 m cell median of class 2, nearest-fill up to 5 cells). Rasterise to a 0.5 m grid, cell is
  building when it holds >= 2 such points; polygonise (rasterio.features.shapes); keep components >= 100 m2 that are
  >= 3 m inside both the lidar crop and the ortho mosaic and clear of the mask. Edge samples = exterior ring densified
  every 0.25 m.
- Ortho edge strength: luminance Y = 0.299R+0.587G+0.114B, Gaussian blur sigma 3 px, gradient magnitude (central
  differences). Per component, for shifts (dx,dy) in a +-2.0 m grid with step 0.08 m, score = mean gradient magnitude
  at (edge sample + shift), nearest pixel. Offset = shift of the maximum (first max in row-major order).
- Gate: N >= 10 components AND median over components of |offset| (Euclidean) <= 0.5 m. Also reported: median offset
  vector, p90 of |offset|. Fail -> stop, no readers, report.

## 2. E1 walk set, labels, rule, bars
- Walks: every released PIER-1 walk feature (road.walk_feature; 367 features), polygon = union of its drawn up-facing
  plan triangles, mapped to UTM with the affine fitted between the lidar frame and crop coordinates (max residual 2.3 mm).
  Scored set: not masked, window not touching the mask, polygon fully inside the ortho mosaic, area >= 10 m2, plus the
  18 PAV-1 inferred walks regardless of area (the 21 tag-learning picks minus the 3 that the waterfront file already
  decides: ways 277742996, 277742999, 819475930). Reported separately: those 3 waterfront walks and the owner-observed brick walks
  (labelled OBSERVED brick elsewhere in the repo) as a sanity cross-check, not as truth for the bar.
- Split (spatial blocks): block parity = (floor((x-362310)/120) + floor((y-4349560)/120)) mod 2 at the walk centroid.
  DEV = even blocks, not among the 18. TEST = odd blocks plus all 18. Thresholds are tuned on DEV only; TEST is scored once.
- Truth: two blind readers of different families. Reader 1 = a Claude sub-agent; reader 2 = Codex CLI (OpenAI family).
  Each sees only an opaque-id card (raw crop and the same crop with the polygon outline, public MD iMAP orthophoto only,
  no repo text, no classifier output, no other reader's labels) and a fixed prompt (brick / not_brick / unreadable).
  Card order is shuffled with seed 20261210. Reader 2 runs in an empty temporary directory, read-only sandbox, no
  credentials, crops only (the labelling prompt is the only text).
- Consensus: both readers give the same label in {brick, not_brick} -> that label; both "unreadable" -> unreadable;
  anything else -> disputed (excluded from agreement, counted). Inter-reader agreement reported on all cards: raw
  agreement and Cohen kappa (3 labels), and raw agreement on cards both call readable. If inter-reader raw agreement on
  mutually readable cards is < 0.70 the truth is declared too weak and the E1 verdict is "stop" (cv1 falsifier).
- Rule (classical, CIELAB D65 from sRGB): pixels inside the polygon eroded 0.3 m; drop pixels with lidar height above
  ground >= 0.5 m (0.5 m cells, any return, ground = class-2 cell median) where lidar covers; valid = remaining pixels.
  shadow pixel = L* < 35; shadow share = shadow / valid. Abstain if valid < 400 px or shadow share > 0.5.
  Else on sunlit pixels (L* >= 35): red-brown pixel = hue angle atan2(b*,a*) in [10,60] degrees and C* >= 12.
  f = red-brown pixels / sunlit pixels. Verdict brick if f >= F, else not_brick.
- F chosen on DEV from {0.2,0.3,0.4,0.5,0.6,0.7,0.8} maximising agreement with DEV consensus on non-abstained readable
  walks (tie -> closest to 0.5). A fixed-F=0.5 variant is also reported (no tuning). The primary result is the tuned F.
- Bar (TEST, cv1 section 8): per-walk agreement with the reader consensus >= 0.85 on readable walks (consensus readable;
  rule abstentions count as abstentions, not errors) AND rule abstention <= 30 % of consensus-readable walks.
  Wilson 95 % interval and counts are reported. If the bar is met, output = the corridor polygon set (brick walks, as OSM
  keys + polygon id); else verdict "rule stays off".
- Facts: canonical JSON (sorted keys, integers: f x 1000, shares x 1000, areas x 100), run twice, sha256 equal.

## 3. E2 SURF-NL
- Data: held PDOK Luchtfoto 2025 orthoHR (25 tiles of 200 m at 0.08 m, EPSG:28992, `raw/ortho_rotterdam`) and BGT
  (`raw/bgt/rotterdam_slice1`, CC0). The NGR record licence is re-read on its primary page before any model run.
- Polygons: BGT `wegdeel` (paved) and `begroeidterreindeel` (vegetation), kept when `eind_registratie` is null,
  status bestaand, relatieve_hoogteligging 0, `plus_functie` null, polygon valid, area >= 6 m2, fully inside the mosaic.
  (BGT was fetched unfiltered by end date; ended polygons are dropped, counted.)
- Targets: surface = open verharding (positive "open") vs gesloten verharding (wegdeel only; other values dropped);
  function binary = voetpad vs rijbaan lokale weg (own head, trained on these two classes only); function 4-class
  (voetpad, rijbaan lokale weg, parkeervlak, fietspad) reported without a bar; vegetation = begroeidterreindeel vs
  wegdeel (own head).
- Split: west-east. TRAIN = polygons with bounding box wholly west of x = 92780 (RD m); TEST = wholly east of 92820.
  Polygons touching 92780..92820 are dropped. No tuning on TEST; GBM hyper-parameters fixed below, never changed.
- Features (integers). Geometry G (8): area x10, perimeter x10, area/perimeter x100, minimum-rotated-rectangle long side x10,
  short side x10, long/short x100, vertex count, compactness 4 pi A/P^2 x1000.
  Arm A image features (polygon eroded 0.15 m; empty -> uncut; pixels capped at 20,000 by stride): for R,G,B,L*,a*,b*
  (L*,a*,b* x10) the p10, p50, p90; chroma p50 x10; ExG=2G-R-B p50; fraction ExG>20 x1000; fraction L*<25 x1000;
  texture: p50 of |dY/dx|+|dY/dy| x100, std of Y x100, p50 of local 9x9 std of Y x100.
  Arm A = G + A. Arm B = G + DINOv2-S masked-mean patch token (384 dims; weights facebook/dinov2-small, Apache-2.0; window
  224 px at 0.08 m centred on shapely representative_point, ImageNet mean/std, patch 14, tokens whose centre is inside the
  polygon buffered 0.3 m, nearest patch when none; each dim x256 rounded to int). Image-only ablations (no G) are
  reported for both arms.
- Head: own deterministic integer GBM (`gbm.py`, from NAT-1), targets 0/1000, rounds 100, depth 3, lr 0.1, min leaf 10,
  32 bins; minority class replicated (whole-polygon duplication, deterministic order) to the majority count; positive
  when output > 500.
- Metrics on TEST: surface balanced accuracy; footway-vs-carriageway balanced accuracy; vegetation IoU area-weighted
  (TP/(TP+FP+FN) in m2). Majority-class accuracies reported.
- Bars (cv1 section 8): surface BA >= 0.85; footway vs carriageway BA >= 0.85; vegetation IoU >= 0.85; arm B adopted
  only if it beats arm A by >= 0.05 balanced accuracy on BOTH the surface and the footway-vs-carriageway heads (the
  stricter reading); the verdict uses arm A unless B is adopted; the integer head model JSON is byte-equal over two
  runs (and the arm B quantised features too).
- A bar missed is reported as missed.
