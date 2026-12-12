# ACC-4 amendments to PREREG.md (written before any aerial result was computed or viewed; PREREG.md sha256 e92ba111...)
A1 background B: median over a 21 px window is computed as area-mean downsample by 4, PIL MedianFilter(5), bilinear upsample (same ~1.6 m support, ~100x faster). All other detector thresholds unchanged.
A2 null control M2: displacements are 8 fixed vectors (directions 0,45,...,315 deg; lengths 6,8,10,12,14,6,8,10 m in that order), rigid, kept only if >= 70 % of the displaced strip pixels lie on the road mask and
   outside the roof mask (way tangents are not carried by the records). Same +-1.2 m registration search and the same c >= 0.35 test.
A3 crosswalk-like cluster (M3, B2, B5): the transverse style is two long lines spanning the carriageway, not short bars. A cluster is (T) >= 2 parallel (<= 10 deg) white components with length 3-14 m, width <= 0.7 m,
   lateral separation 1.8-4.5 m and along-axis overlap >= 60 % of the shorter one, or (L) >= 3 parallel white components with length 1.5-5 m and lateral spacing 0.5-1.6 m. Components are formed after a 0.3 m closing so worn
   lines are joined. Stop-line-like = single white component length 2.5-8 m, not part of a cluster, lying within 10 m of a cluster or of a junction (way node shared by >= 3 ways).

# A4 (post hoc: written AFTER the first full run of the pre-registered version v1 had been read; not pre-registered)
Honest history: run v1 (PREREG + A1-A3 exactly) failed the georeference gate (S1 median contrast +4 against bar +20; S3 roofs 47 % vs share 35 %) and found 0 yellow pixels. I then looked at two crops (a crosswalk with
clear white transverse lines, and a centreline whose yellow paint is pale) and defined version v2 with ONLY these changes: (i) yellow candidate = yellowness (R+G)/2-B >= 8 and at least 12 above its local median (same A1
downsample-median), R >= 120; (ii) gate S1/S2 are computed over white-paint records (crosswalks and stop lines) only, because the yellow detector and unpainted records dilute the contrast; (iii) S3 is reported but not a gate.
The recall bars B1-B5, thresholds 0.35 / 0.80 / 0.70 and the null-rate limit are NOT changed. v1 results are reported beside v2; v1's formal verdict (GEOREF-FAIL) stands as the pre-registered outcome; v2 is exploratory
(yellow thresholds were set after viewing one exemplar of the data they are applied to: a circularity risk for the centreline numbers).
