# DEMO-12 checkpoint 3: ground truth written (before any extractor code)

- Selection (`o3_select.py`, rule of checkpoint 2): only 50 buildings have a route-facing wall meeting the rule; 36 drawn
  (seed 1212). Sheets: `<data>/demo12/work/gtsheets/` (city rectification with 1 m grid, Mapillary photos/panos).
- GT `<data>/demo12/work/gt/gt_v1.json`, sha256 283b73b1e1c8b440df37f41a835e9f0520e2ba068534bfd4f64d43d5ed298ed8.
  36 walls annotated; 20 readable from the city texture, 16 not (roof imagery painted on the wall: 7; untextured
  upper part: 5; occluded by a lower roof/tree/ground: 4). Colour family annotated on 24 walls (photo-checked on 13),
  floors on 23, bays on 15 punched walls.
- Definition change made during annotation, before any extractor: floors = window rows on this wall plane, including
  the ground floor and in-plane attic/mansard rows (what the generator draws on that plane).
- Visual finding (LOCAL-MEASURED by eye): the city texture washes some red-brown brick to pink-grey (g05, g11); shadow
  darkens others (g35). Colour must be corrected and gated.
- Annotator = extractor builder (not independent); photo colour judgement on overcast/sunny photos; reading error of
  floors on towers +-1 (g35).

## Next
Extractor `o4_extract.py`: gates and per-fact confidence thresholds set on NON-GT walls only (written in checkpoint 4
before scoring), then `o5_score.py` against gt_v1, then the observation file and compiler flag.
