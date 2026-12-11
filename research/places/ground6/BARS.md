# GROUND-6 pre-registered bars (written before any rule was scored; sha256 recorded in DESIGN.md)

Population: the `kerb=lowered` OSM nodes (the 241 of GROUND-5) of the Fells place3 region, after the owner's private exclusion zone is applied
(nodes inside it are removed from numerator and denominator; the count removed is reported, location is not). Recall radius 1.5 m from a ramp
rectangle R, as in GROUND-5 `recall.py`. Opt-in region parameter(s); default OFF.

B1 recall: lowered nodes with a generated ramp R within 1.5 m / population >= 0.90 (unchanged). Reported twice: with and without ramp_merge.
B2 precision (two parts, both required), over the NEW sites only (sites present with the rule ON and absent with it OFF):
  B2a >= 0.85 of new sites lie within 3.0 m of an OSM node tagged kerb=* / barrier=kerb / highway=crossing, or of a footway=crossing way.
      (Honest caveat fixed now: a rule seeded by such nodes satisfies B2a by construction; B2a only catches sites placed far from their seed.)
  B2b >= 0.85 of new sites are geometrically plausible: the ramp base point lies on the carriageway boundary, the point 0.3 m outward and 1.0 m
      outward is NOT inside a building, water, or carriageway, and a walk-class face (road_walk/road_sidewalk/footway crossing) lies within 1.5 m outward.
  Lidar-supported kerb dip: no lidar kerb-dip table exists for the lowered nodes; not used (stated, not hidden).
B3 no paint-everywhere: total sites with rule ON <= 1.6 x HEAD sites (236) = 378; new sites per newly recalled node <= 2.0.
B4 0 overlap drops with ramp_merge ON (A3.1), 0 clusters above cap; determinism: two compiles byte-identical (`diff -rq` empty).
B5 default OFF: Fells release and Rotterdam demo35 `diff -rq` empty vs HEAD.
B6 level build (only if B1-B5 pass offline): check --obstruction/--zip pass, determinism rebuild identical, tris within +-1.5 % of level 20, worst tile <= +2.5 %.
No bar may be changed after scoring.
