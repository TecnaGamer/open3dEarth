# CV-8 PREREG amendment A1 (labelled; written after run 1 of the sampler, before ANY score statistic or fact value was inspected)
Run 1 printed only counts: Fells MD 370/988 buildings with a fact, NAIP 0 of everything. Two implementation defects, not threshold changes:
1. NAIP no-data: I assumed the 4th band was alpha and zeroed cells with band4 < 255; the band is NIR (mean 146), so every cell was dropped. Fix: no-data = R=G=B=0.
2. Eligibility did not require the feature to lie inside the raster extent (the OSM area is larger than the ortho / NAIP images), so coverage denominators included features outside the image.
   PREREG section 2 ("inside the raster") already said buildings must be inside; the same rule is now applied in code to carriageways and sidewalks (bounding box inside the extent).
No bar, threshold or filter is changed. Run 1 outputs are discarded (not scored); the scored run is run 2 (and determinism is checked against run 3).
