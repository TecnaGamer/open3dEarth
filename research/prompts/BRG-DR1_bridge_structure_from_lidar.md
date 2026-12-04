# Deep Research prompt BRG-DR1: bridge structure recognition and member extraction from airborne LiDAR
(Prepared by BRG-1, 2026-12-04, for the user to send. It is self-contained and contains no private data. The
marking-from-imagery question is MARK scope and is not included.)

---
I am building an offline, deterministic compiler. It turns open geodata (national airborne LiDAR, road databases,
OpenStreetMap) into a physically consistent 3D world model for simulation. Bridges are modelled as a structure record
plus geometry. The record holds a structure type (slab, girder, box girder, truss, arch, cable-stayed, suspension,
cantilever, culvert, movable bascule/lift/swing), span lengths, support (pier/abutment) positions, deck thickness,
clearance, parapets and expansion joints. Every property is labelled measured, inferred, procedural or unknown.

Typical inputs are national airborne laser scanning at 8-20+ pts/m2. Examples are the Dutch AHN4, where bridge decks
fall in a "civil structure" class, and Norway's national height model. They come with a vector road centreline and,
in some countries, an inventory record per bridge (type, length, width, longest span).

Please research and report, with primary sources (papers with DOI, standards, open-source repositories with their
licences, national programme documentation):
1. Methods that classify a bridge's structure type from airborne LiDAR alone, or from LiDAR plus a road centreline.
   Cover rule-based, model-fitting and learned methods. Give the reported accuracy, the data density required and
   the failure modes (occlusion under decks, water returns, thin cables).
2. Methods that extract support positions (piers, abutments), deck underside / thickness, girder lines, pylons,
   stay cables, arch ribs and truss members from airborne (not mobile or terrestrial) point clouds. Give the
   achievable accuracy versus point density, and which elements are practically unobservable from the air.
3. Fusion of LiDAR with sparse inventory facts (span count, longest span, length, width) to infer support positions.
   How is the result validated, and how is uncertainty reported?
4. Open-source implementations usable offline: language, licence (flag GPL/AGPL), maturity and determinism.
   Examples to check: PDAL filters, CloudCompare plugins, research code.
5. Benchmarks or datasets with ground truth for bridge components from ALS. Give the licence and whether it allows
   commercial use.
6. A recommended pipeline for planetary scale on CPU only (cost per km of bridge), and the minimum point density
   below which only type-agnostic L1 geometry (deck surface + clearance) should be claimed.

Mark every claim as published (with a citation), measured by the authors, or your inference. Do not cite
unverifiable sources. Say "insufficient evidence" where it applies.
---
