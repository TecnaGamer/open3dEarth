# Deep Research prompt MARK-1-DR2: extracting road markings from aerial and street-level imagery

Context: an offline compiler wants OBSERVED road markings (type, position, dash pattern, colour) to replace
convention-based inferred markings. Candidate imagery: national open orthophotos at 5-8 cm ground sampling distance
(GSD) with CC BY 4.0-type licences; restricted national orthophotos; street-level imagery (CC BY-SA). Markings are
0.10-0.15 m wide lines, 1-9 m dashes, stop lines ~0.3-0.5 m, zebras, arrows. Report only published evidence with
citations; distinguish peer-reviewed results, benchmarks, and vendor claims; give licences of code, models and
training data.

Questions:
1. State of the art for lane-marking / road-marking extraction from aerial orthophotos at 5-15 cm GSD (semantic
   segmentation, instance/vectorisation, e.g. SkyScapes-based work, aerial lane graph extraction): reported precision/
   recall per marking class, localisation error (cm), dependence on GSD (is 8 cm enough for 0.10 m lines? width
   measurement error?), robustness to occlusion (cars, trees, shadows), wear, and true-ortho vs standard ortho
   geometry (building lean, bridge decks).
2. Open implementations and models with licences that permit commercial and redistribution use (no NC/ND);
   training datasets with such licences; whether pretrained weights exist.
3. Street-level (Mapillary/KartaView-style) marking detection and 3D localisation accuracy; legal status of derived
   vector data from CC BY-SA images.
4. National programmes producing marking inventories from mobile mapping or imagery (e.g. Statens vegvesen NVDB
   Vegoppmerking collection method; Dutch road authorities' inventories; others in Europe) and their update cycles.
5. Recommended validation: metrics for vector markings vs reference (buffer-based completeness/correctness,
   dash-phase error, type confusion), and a minimal manual reference-annotation protocol.
Output: a ranked table method -> input GSD, classes, accuracy, licence (code/model/data), maturity; a recommendation
for a small reproducible test on a 200 x 200 m tile at 8 cm GSD.
