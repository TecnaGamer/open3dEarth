# TREE-2: can Meta/WRI CHMv2 supply street-tree positions and heights for Fells Point?

STATUS (2026-12-10): PARTS A AND B DONE; PART C NOT RUN (coordinator paused all CPU jobs for a game test). No result
about precision, recall or height bias exists yet. Verdict so far: INSUFFICIENT EVIDENCE (not measured). Labels per AGENTS.md.

## 1. Question
Do CHMv2 canopy rasters give credible, legally usable tree positions/heights in the Fells Point box, better than our
lidar crowns (best rule precision 0.56 vs bar 0.90, DESIGN_TREE1 5.1)?

## 2. Terms (Part A; PUBLISHED, read 2026-12-10, nobody contacted)
- AWS registry v2 page https://registry.opendata.aws/dataforgood-fb-forestsv2/ : License "https://creativecommons.org/licenses/by/4.0/";
  description "Version 2 Global and regional Canopy Height Maps (CHMv2)", imagery from Vantor; resource
  arn:aws:s3:::dataforgood-fb-data/forests/v2/global/dinov3_global_chm_v2_ml3/ (us-east-1); suggested citation
  "Meta and World Resources Institude (WRI) - 2026. Version 2 High Resolution Canopy Height Maps (CHMv2)." plus the
  imagery credit Vantor (c) 2016 and an access date. The same CC BY 4.0 is in the registry YAML
  (awslabs/open-data-registry datasets/dataforgood-fb-forestsv2.yaml).
- v1 page https://registry.opendata.aws/dataforgood-fb-forests/ : same CC BY 4.0 link; v1 paths only (forests/v1/...);
  the v1 page does not mention CHMv2.
- Zenodo record doi 10.5281/zenodo.20628959 (published June 10, 2026): License field "Creative Commons Attribution 4.0
  International"; "derived from Maxar Vivid2 satellite imagery".
- Paper (PMC13774449, Scientific Data): "The CHMv2 maps ... released under the CC-BY 4.0 license"; training/inference
  imagery "Maxar Vivid2", "a commercially licensed global mosaic product"; "Each file is released in a Pseudo-Mercator
  projection (EPSG 3857)"; "1.2m pixel spacing at the equator"; recommends masking built-up areas; no urban tree-height
  accuracy figures.
- CONFLICT (PUBLISHED, unresolved): the arXiv HTML version (arxiv.org/html/2603.06382, Section 3 Data Record) says the
  dataset is available via AWS "under the DINOv3 license." The DINOv3 repo README says "DINOv3 code and model weights are
  released under the DINOv3 License" and gives no licence text for the CHMv2 maps. I did not read the DINOv3 LICENSE.md,
  so what that licence would permit is UNKNOWN to me. Three sources that are the dataset's own distribution pages (AWS,
  YAML, Zenodo) plus the peer-reviewed paper say CC BY 4.0; one preprint line says DINOv3 licence. Not independent
  evidence of each other (same authors).
- CC BY 4.0 legal text (https://creativecommons.org/licenses/by/4.0/legalcode.en): grant to "reproduce and Share the
  Licensed Material, in whole or in part" and "produce, reproduce, and Share Adapted Material"; 3(a)(1)(A) requires
  "identification of the creator(s) ... a copyright notice; a notice that refers to this Public License", and
  "indicate if You modified the Licensed Material".
- DEDUCED (not legal advice): if the CC BY 4.0 statement governs the rasters, tree positions/heights derived from them
  and shipped in a published compiler's output are Adapted Material allowed with the attribution above and a note that
  they were modified. Caveats: (1) the DINOv3 conflict should be cleared (the dataset contact is the contact address on the registry page,
  not contacted: outward contact is not authorised); (2) underlying Maxar/Vantor imagery is commercial, and CC BY 4.0
  from Meta does not itself grant rights in that imagery (the registry only credits it); (3) v1 (Apache-2.0 code, CC BY
  4.0 data on GEE/AWS) and v2 differ in model (DINOv3 vs v1 SSL ViT), resolution source and tiling; v1 has no Baltimore
  tile of this form, I did not check v1 coverage.

## 3. Coverage and size (Part B; LOCAL-MEASURED via anonymous HTTPS listing of the bucket)
- Tiling: 10-digit zoom-10 quadkeys, tile 0320100330 covers the whole project box (bbox_mm in
  compiler/real/regions/fellspoint_place3_pier1.json, EPSG:6347, x 362330-362830, y 4349100-4349850; quadkey computed
  for the box corners and centre, all the same tile). Object chm/0320100330.tif: 129,524,658 bytes = 129.5 MB, OVER the
  100 MB pre-approval, so the whole tile was NOT downloaded. Metadata metadata/0320100330.geojson is small.
- The file is a tiled COG (32768 x 32768, uint8, 512 px blocks, overviews 2..64, EPSG:3857, pixel 1.1943 m, no nodata).
  I read only a 686 x 956 pixel window over the box +60 m by HTTP range requests (low-MB transfer, saved as 55 KB
  deflate GeoTIFF) at <data>/raw/chmv2_fells/window_0320100330/chm_window.tif. This reads a
  sub-window of a larger tile than pre-approved; the coordinator should confirm that this is acceptable (it moved far
  less than 100 MB; exact byte count not logged).
- Heights are INTEGER metres (uint8), window values 0 to 17 m. So height resolution is 1 m before 3x3 smoothing.
- Acquisition dates in the box (tile metadata): 2019-03-12 (78 % of the box), 2019-10-05 (22 %). HYPOTHESIS: the March
  2019 majority is leaf-off in Baltimore, so a satellite RGB model sees bare crowns, the same weakness as our December
  2024 lidar. 2019 is also 5+ years older than the register and the lidar.

## 4. Measurement (Part C): NOT RUN
Pre-registered before any detection number: research/places/tree2/PREREG.md, sha256
98ace66eabca4eb17db9c9067a78b4d31f63c23a611a58191e18ff30b3e72463 (also in handoffs/TREE-2-1.md; the only edit after
the first hash was one wording fix to the grid-size sentence, before any result). Script written, never completed:
<data>/build/tmp/tree2/measure_chm.py (modes base, dev, heldout <rulefile>). The one
attempt (mode base) was queued behind the heavy lock and was stopped on the coordinator's pause before it ran.
Continuation: `cd <data>/build/tmp/tree2 && flock -w 1800 /tmp/o3e-heavy.lock nice -n 19 env OPENBLAS_NUM_THREADS=2
PYTHONPATH=<repo>/compiler/adapters <data>/envs/py/bin/python -B measure_chm.py dev`
then freeze rule file, record its sha256, run `heldout`. Not run until the coordinator lifts the pause.

## 5. Preliminary judgement (DEDUCED, not measured)
Reasons for doubt before measuring: leaf-off March 2019 imagery for most of the box; 1 m integer heights; ~1.2 m pixels
cannot separate adjacent street trees whose crowns touch; the model zeroes building footprints so tree-near-building
sites may be suppressed; maps are about 5 years older than the register. Reasons for hope: a trained model of RGB
appearance, independent of the lidar bump heuristic. Admit-policy design is only proposed if held-out precision >= 0.90
with recall >= 0.25; not reached or tested.

## Addendum 2026-12-10 (coordinator): DINOv3 licence read
Read in full today (PUBLISHED): <https://ai.meta.com/resources/models-and-libraries/dinov3-license/> (dated 2025-08-14).
- It licenses the "DINO Materials": documentation, models, software, algorithms, model code, trained weights and
  training/inference code "distributed by Meta". A canopy-height raster is not in that list; it is model output.
- It grants use, copy, distribution, derivative works, royalty-free, with no commercial-use bar. Conditions on DINO
  Materials and their derivatives: pass on the licence text, show "Built with DINOv3", acknowledge in published
  research, no reverse engineering, comply with trade controls (no ITAR/military/weapons/nuclear/espionage end use).
- The only mention of "outputs" is in the warranty disclaimer ("as is") and the patent-litigation termination clause.
  It claims no ownership of, and puts no use limit on, outputs.
- DEDUCED: the raster is most likely CC BY 4.0 alone (the registry, Zenodo and paper all say so), and the arXiv sentence
  most likely points at the model's licence. If a lawyer or Meta read it the other way, the added duties would be the
  licence copy, the "Built with DINOv3" line and the trade-controls end-use ban passed on with derived data. That ban is
  a restriction on use that does not fit an unrestricted MIT/ODbL release, so it needs a decision before distribution.
- Unresolved without contacting the dataset owner (dataforgood@meta.com per the AWS registry): which licence the
  raster carries and the Maxar imagery rights. Not sent; outward contact is not authorised.
- Safe order of work (owner approved 2026-12-10): run the measurement; nothing from the map enters a build or release
  until the licence is settled in writing.
