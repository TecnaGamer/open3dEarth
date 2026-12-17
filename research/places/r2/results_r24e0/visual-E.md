# R2-4e0 step B: visual read of the E crops (Fable)

TASK R2-4e0-E-read, 2026-12-16, about 9:40 PM EST. Reader: Fable 5.2 (reviewer/analyst role).
Written separately from the immutable report, as tools/R2-4e0_RUN.md "Fable visual read" step 4 requires.

## Inputs (LOCAL-MEASURED)

- Report: `results_r24e0_win/E/report-E.json` (data root, not in the repo), sha256
  `23306585ceaf72d45ff615fe8775ed05b385b57c678f5f7f6138298d30fe5138`, plan hash `5dc2f9bb...522cb`.
- Crop index: `E/crops-E.json`, sha256 `eff61d225fcc8e710827fad48b74030cb5709a0ac91f91d4ee87a09cd8651593`,
  87 entries, all rep 1 (F1-r1 21, F2-r1 22, F3-r1 22, F4-r1 22). Rep 2 is not in the index; the report says
  rep 2 is identical to rep 1 (`stable: true`, same counts), so there was no drift to read.
- GPU: ANGLE, RTX 3060, Direct3D11. Classic is the LEFT half, bake the RIGHT half.

## Scale check (LOCAL-MEASURED)

All 87 PNGs are exactly twice the indexed width and the indexed height (0 mismatches). The viewer showed the
1024 x 512, 1024 x 400 and 384 x 192 files at those pixel sizes, so each half was read at one source pixel per
screen pixel. Column "scale" below is that check.

## How the read was done, and its limit

1. By eye, side by side, at 100 %. This is a static left/right comparison, not an A/B flip. A whole panel that
   moves by under one pixel cannot be seen this way; it would show as a small jump when the two images are
   flipped in place.
2. Because of that limit I also measured each crop (light CPU, numpy on the crop PNGs only): per-block
   sub-pixel registration of the bake half against the classic half, and the position of straight geometry
   edges in both halves. Where the table says "measured", the number comes from that, not from my eye.
   The measurement is LOCAL-MEASURED on the crops; the interpretation is DEDUCED.
3. I viewed all 27 hotspot and feature crops and 15 of the 60 grid crops (listed at the end). The other 45 grid
   crops were measured but not viewed; they are marked so.

Rule from the runbook: any named difference, incomplete read or missing detail holds the flip.

## Result in one line

**HOLD.** By eye, side by side, I see one named difference (a hairline at a stone-base panel joint in F1) and
otherwise no visible difference. Measured, every view has a named difference: whole wall panels, texture and
edges together, sit 0.1 to 0.9 px apart between classic and bake in F1, F3, F4 and up to 2.7 px in the F2
foreground. No colour, brightness, blur or mip change was found anywhere (mean signed RGB difference within
0.5 level in every crop; after undoing the shift the residual falls from about 9 to about 1 luminance level on
brick).

## Rows: hotspots and the three feature candidates

Centre is the indexed target (x, y) in one arm, full-frame pixels. dx, dy are bake relative to classic in
pixels (negative dx = bake content sits to the left).

| View/rep | Feature (index name) | PNG | Centre | Scale | What the crop actually shows | Read |
|---|---|---|---|---|---|---|
| F1 r1 | peak | F1-r1-peak.png | 1829, 501 | ok | brick wall meeting the green window frame, glass | By eye: no visible difference. Measured: NAMED, the brick/frame edge and the brick courses moved left together; the edge column flips (delta 139), brick texture dx -0.74 to -0.83, dy +0.1. |
| F1 r1 | off-edge | F1-r1-off-edge.png | 1183, 37 | ok | plain brick above a stone lintel | By eye: no visible difference. Measured: NAMED, brick courses shifted dx -0.1 to -0.5, dy -0.3 to -0.7 (texture moves with the wall; 95 % of pixels change, max 49). |
| F1 r1 | above-four patch | F1-r1-above-four-patch.png | 1231, 1054 | ok | bottom of the wooden door, marble step, brick paving | By eye: no visible difference. Measured: NAMED, small, door and step shifted about dx +0.15, dy +0.15 to -0.6 by band (max 68 at the step edge). |
| F1 r1 | arch-or-cornice | F1-r1-arch-or-cornice.png | 1829, 157 | ok | NOT an arch or cornice: brick wall, window frame head and stone lintel end. The real lintel is in grid-0-2 (below) | By eye: no visible difference. Measured: NAMED, wall panel left of the window shifted dx -0.5 to -0.9 (grows toward the window), dy +0.1; frame/glass edge moved -0.25. |
| F1 r1 | window-reveal | F1-r1-window-reveal.png | 1829, 501 | ok | brick wall, window frame, stone sill. No reveal depth is visible in this square-on view | By eye: no visible difference. Measured: NAMED, same wall panel, dx -0.5 to -0.6 (registration), dy +0.1. Reveal itself: HOLD, the feature is not visible at F1. |
| F1 r1 | wall-ground | F1-r1-wall-ground.png | 29, 732 | ok | brick wall over a dark stone base, sills. The base/pavement joint is in grid-2-1 and grid-2-4 | By eye: NAMED, a thin vertical hairline in the stone base at crop x about 190, y 340 to 505 in classic that is not seen in bake. Measured: adjoining panels sit at different offsets (dx -0.1, +0.4, -0.6 by panel), so the joint between two panels lands on different pixels. |
| F2 r1 | peak | F2-r1-peak.png | 1729, 988 | ok | marble sill, green frame, brick jamb, close up | By eye: no visible difference. Measured: NAMED, brick jamb edge and courses moved left, dx up to -2.2 (delta 194 at the frame/brick edge). |
| F2 r1 | off-edge | F2-r1-off-edge.png | 774, 465 | ok | distant trees, lamp posts and bollards against sky | By eye: no visible difference. Measured: 5 % of pixels change, max 54, on thin posts and tree outlines (one-pixel features landing on other pixels). NAMED as edge flicker of sub-pixel posts. |
| F2 r1 | mixed patch | F2-r1-mixed-patch.png | 0, 1054 | ok | asphalt, kerb, brick paving at the bottom-left corner | By eye: no visible difference. Measured: NAMED, paving and asphalt grain shifted about dx +0.35, dy -0.5 (89 % of pixels change, max 45). |
| F2 r1 | above-four patch | F2-r1-above-four-patch.png | 47, 1054 | ok | same pixels as the mixed patch (files are byte-identical) | Same as the row above. |
| F2 r1 | arch-or-cornice | F2-r1-arch-or-cornice.png | 1732, 51 | ok | NOT an arch or cornice: glass, a glazing bar, brick jamb seen at a grazing angle | By eye: no visible difference. Measured: NAMED, brick shifted dx -1.1 to -1.7, dy +0.4 to +0.7; glass/brick edge moved -0.9. Arch or cornice: HOLD, none is in the F2 frame that I could find. |
| F2 r1 | window-reveal | F2-r1-window-reveal.png | 2360, 364 | ok | NOT a reveal: foreground brick, magnified, with a texture-panel seam (present in both arms) | By eye: no visible difference. Measured: NAMED, largest shift of the run, dx -1.8 to -2.7 growing to the right edge, dy +0.5 to -1.4 (96 % of pixels change, max 134). |
| F2 r1 | wall-ground | F2-r1-wall-ground.png | 1729, 988 | ok | window frame with its reveal return, marble sill, brick below. This is the best view of a reveal in the set | By eye: no visible difference on frame, reveal return or sill. Measured: NAMED, brick right of the frame dx -1.0 to -1.3, dy +0.2 to +0.4; frame and glass unchanged to within 0.25 px. Wall/ground joint: see grid-2-2. |
| F3 r1 | peak | F3-r1-peak.png | 1855, 758 | ok | blue pilaster edge against painted brick | By eye: no visible difference. Measured: NAMED, the pilaster's right edge moved left by 0.5 px (the edge column flips, delta 121). |
| F3 r1 | off-edge | F3-r1-off-edge.png | 68, 501 | ok | distant shop front, glass and cream brick | By eye: no visible difference. Measured: 21 % change, max 46, on window bars. NAMED as edge flicker of thin bars. |
| F3 r1 | mixed patch | F3-r1-mixed-patch.png | 655, 809 | ok | blue door frame, dark opening, painted brick plinth, pavement | By eye: no visible difference. Measured: NAMED, frame edges moved by a fraction of a pixel (26 % change, max 60, concentrated on the blue edges). |
| F3 r1 | above-four patch | F3-r1-above-four-patch.png | 1038, 1023 | ok | concrete pavement with joint lines | By eye: no visible difference. Measured: 27 % change, 0.8 % at 5 or more. NAMED, pavement joint lines shifted by a fraction of a pixel. |
| F3 r1 | arch-or-cornice | F3-r1-arch-or-cornice.png | 1855, 324 | ok | NOT the cornice: sign band, blue pilaster, painted brick, rough brick strip. The real cornice (blue, with dentils) is in grid-0-1 | By eye: no visible difference. Measured: NAMED, pilaster edge -0.5 px, painted brick dx 0 to -0.6. |
| F3 r1 | window-reveal | F3-r1-window-reveal.png | 1855, 652 | ok | shop window, blue frame, green stall riser, pilaster, painted brick. No reveal depth visible | By eye: no visible difference. Measured: NAMED, pilaster right edge -0.5 px, window frame edge -0.25 px, brick within 0.2 px. Reveal: HOLD, not visible. |
| F3 r1 | wall-ground | F3-r1-wall-ground.png | 1855, 758 | ok | pilaster base, painted brick plinth meeting concrete pavement. A real wall/ground joint | By eye: no visible difference at the joint. Measured: NAMED, small, plinth and pavement lines within 0.3 px; pilaster edge as above. |
| F4 r1 | peak | F4-r1-peak.png | 1092, 235 | ok | distant row of house fronts | By eye: no visible difference. Measured: 11 % change, max 71, on window bars and roof lines. NAMED as edge flicker of sub-pixel detail. |
| F4 r1 | off-edge | F4-r1-off-edge.png | 1562, 144 | ok | distant house fronts, right side of the street | By eye: no visible difference. Measured: 34 % change, max 69, same kind. |
| F4 r1 | mixed patch | F4-r1-mixed-patch.png | 1532, 410 | ok | kerb ramp, pavement, asphalt | By eye: no visible difference. Measured: 41 % change, 0.9 % at 5 or more. NAMED, kerb lines shifted by a fraction of a pixel. |
| F4 r1 | above-four patch | F4-r1-above-four-patch.png | 648, 1054 | ok | asphalt with the yellow centre line, close | By eye: no visible difference. Measured: NAMED, asphalt grain shifted dx -0.3 to +0.1, dy -0.2 to -0.6; yellow line edge moves with it (max 60). |
| F4 r1 | arch-or-cornice | F4-r1-arch-or-cornice.png | 1092, 235 | ok | NOT a cornice close-up: the whole street, house fronts far away | By eye: no visible difference. Arch or cornice at readable scale: HOLD, F4 has none. |
| F4 r1 | window-reveal | F4-r1-window-reveal.png | 2046, 601 | ok | NOT a reveal: white road paint, kerb, pavement, asphalt (this is the F4 paint check) | By eye: no visible difference in the paint: edges, width and colour match. Measured: NAMED, small, dx +0.2 to +0.6. Reveal: HOLD, F4 has none. |
| F4 r1 | wall-ground | F4-r1-wall-ground.png | 694, 1000 | ok | NOT a wall: asphalt with white and double yellow paint (paint check) | By eye: no visible difference in the paint. Measured: NAMED, small, asphalt grain dy -0.2 to -0.4. Wall/ground joint: HOLD, none at readable scale in F4. |

## Rows: the real features, found in the grid

| View/rep | Feature | PNG and offset in one half | Scale | Read |
|---|---|---|---|---|
| F1 r1 | lintel (the nearest thing to an arch or cornice in F1) | F1-r1-grid-0-2.png, stone lintel at x 40 to 470, y 178 to 218 | ok | By eye: no visible difference in the lintel, its shadow line or the door head. Measured: brick above shifted up to 0.8 px. |
| F1 r1 | window reveal | not visible in any F1 grid crop viewed (square-on view) | n/a | HOLD. |
| F1 r1 | wall/ground joint | F1-r1-grid-2-1.png, stone base to brick paving at y about 328 | ok | By eye: no visible difference at the joint. |
| F1 r1 | wall/ground joint | F1-r1-grid-2-4.png, x about 322, y 150 to 300 | ok | By eye: NAMED, a thin vertical hairline in the stone base in classic, absent in bake. Pixel values: the classic line is one pixel wide and 8 to 15 levels off its neighbours at about half of the rows; bake has a fainter step one pixel to the left. DEDUCED: a joint between two base panels that sit at different sub-pixel offsets in the two layouts. |
| F1 r1 | door, step | F1-r1-grid-1-2.png, F1-r1-grid-2-2.png | ok | By eye: no visible difference. |
| F2 r1 | wall/ground joint | F2-r1-grid-2-2.png, stone base, marble step and sill against paving | ok | By eye: no visible difference. Measured: mixed offsets, dx -0.5 to +0.4. |
| F2 r1 | window reveal | F2-r1-wall-ground.png (row above) | ok | By eye: no visible difference. |
| F2 r1 | arch or cornice | none found | n/a | HOLD. |
| F2 r1 | foreground brick | F2-r1-grid-0-3.png, F2-r1-grid-2-4.png | ok | By eye: no visible difference. Measured: NAMED, dx -1.0 to -2.7. |
| F2 r1 | far scene | F2-r1-grid-1-1.png | ok | By eye: no visible difference. Measured: 24 % change on posts and outlines. |
| F3 r1 | cornice with dentils | F3-r1-grid-0-1.png, blue cornice at y 0 to 70 | ok | By eye: no visible difference in the dentils, brackets or sign band. Measured: 19 % change, max 113 on dentil edges (edge moved by a fraction of a pixel). NAMED as that. |
| F3 r1 | brick over an opening | F3-r1-grid-0-4.png | ok | By eye: no visible difference. Measured: brick within 0.2 px in x, dy -0.1 to -0.5. |
| F3 r1 | wall/ground joint | F3-r1-wall-ground.png (row above), F3-r1-grid-2-0.png (pavement) | ok | By eye: no visible difference. |
| F3 r1 | window reveal | none visible | n/a | HOLD. |
| F4 r1 | road paint | F4-r1-grid-1-1.png, plus the two paint crops above | ok | By eye: no visible difference. |
| F4 r1 | reveal, arch or cornice, wall/ground joint | none at readable scale | n/a | HOLD. |

## Grid crops measured but not viewed (45)

F1: grid-0-1, 0-3, 1-0, 1-1, 1-3, 1-4, 2-0, 2-3. F2: grid-0-0, 0-1, 0-2, 0-4, 1-0, 1-2, 1-3, 1-4, 2-0, 2-1, 2-3.
F3: grid-0-0, 0-2, 0-3, 1-0 to 1-4, 2-1 to 2-4. F4: all except grid-1-1.
Their numbers follow the same pattern as their neighbours (share changed 0 to 98 %, max 16 to 194, the largest
in F2 grid-0-4, 1-4 and 2-4 at dx -1.8 to -2.7). No crop of any view shows a mean signed colour change above
0.5 level. These rows are an incomplete read and count as HOLD under the runbook.

## Holds

- F2 stays on HOLD from Step A, as the runbook says.
- Reveal: readable only in F2. Arch or cornice: readable only in F3 (and a lintel in F1). Wall/ground joint:
  readable in F1, F2, F3. F4 has none of the three at readable scale; it serves as the paint check.
- The three indexed "feature" crops are centred on the strongest change in each third of the frame, so most
  miss the feature in their name. I used the grid instead of asking for focused crops; a focused crop of the
  F1 hairline (full-frame about x 2351, y 880) would be the one worth making.
- Not read: an A/B flip in place. The measured shifts say a flip would show panels jumping by up to 0.9 px in
  F1, F3, F4 and up to 2.7 px in the F2 foreground.
