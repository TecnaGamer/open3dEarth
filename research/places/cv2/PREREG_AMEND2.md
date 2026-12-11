# CV-2 PREREG AMENDMENT 2 (E2 registration gate; written before any E2 pixel is read)

Context: PREREG_AMEND1 (E1 ground-edge gate) was run first and did not pass (see REPORT_ADDENDUM.md). The coordinator ordered E2
to run with its OWN registration gate, hashed first. PREREG.md s3 (E2 data, split, features, head, bars) is unchanged.
Rotterdam has no lidar in the E2 set, so the lidar building-edge check of cv1 s8 is replaced by the label layer the model
learns from, on ground features only (lean-free):
- Samples: exterior rings of BGT `wegdeel` polygons (eind_registratie null, status bestaand, relatieve_hoogteligging 0),
  densified every 0.25 m; drop samples within 4 m of any BGT `pand` polygon and samples within 3 m of the mosaic edge.
- Units: 100 m blocks anchored at the mosaic origin (92300, 435400); used when >= 300 samples.
- Per block: shifts +-2.0 m step 0.08 m; score = mean ortho gradient magnitude (luminance, Gaussian sigma 3 px, central
  differences, nearest pixel) at sample + shift; offset = argmax (first in row-major order).
- Gate: >= 10 used blocks AND median |offset| <= 0.5 m AND both validity fixtures pass (injected shifts (+1.5,-1.0) and
  (-0.8,+1.2) m recovered within 0.25 m of the injected vector relative to the real median vector). Else "gate inconclusive
  or failed": stop E2, no model is run. Bar not weakened.
