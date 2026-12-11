# GROUND-7 pre-registered bars (written and hashed before any ground7 scoring; the hash is in handoffs/GROUND-7-final.md)

Scope: offline scoring only, no build. Labels as AGENTS.md. Data: the GROUND-6 context (`ctx2.pkl`, Fells place3 region, HEAD site inputs).
Owner decision 2026-12-10 (maps_sources directive item 12) REDEFINES ramp recall. This is a redefinition, labelled as such; the earlier
0.90 failures (GROUND-5, GROUND-6, max reachable 0.82) stay on record.

## Honest status of what was already seen (stated before scoring)
GROUND-6 post-hoc saw: E1 at reach 3 m gives 141/156 = 0.904 on barrier=kerb nodes (HEAD 0.801), and B2b 16/19 = 0.842 at reach 3 m. So
a 0.90 bar on the full kerb-position population is NOT blind for reach 3 m. Therefore the bar that decides adoption is the HELD-OUT bar below.

## Population (applied first)
Owner private exclusion zone (40 m around the priority building, same construction as GROUND-6 score.py): nodes inside it removed from every
numerator and denominator; only the count removed is reported, never the location. Population = the `kerb=lowered` OSM nodes (GROUND-5: 241).
Class CL (centreline crossing): tag highway=crossing AND within 0.3 m of a car-way centreline (GROUND-6 `centre()`). Class KP (kerb position): all other lowered nodes.
Order: KP nodes sorted by OSM node key (string-sorted), index 0,1,2,...; EVEN = even index, ODD = odd index.

## Configurations (4 site sets, each scored with the real ramp planning: default = greedy overlap-drop, merge = `_plan_ramps_merged`)
HEAD default; ramp_merge; E1 (`ramp_end_reach_mm`) without merge; E1 with merge. Recall uses the generated ramp rectangles that survive planning
(so greedy overlap drops count against default). Recall radius 1.5 m from a ramp rectangle R (as GROUND-5/6).

## Metrics
M-KP: fraction of KP nodes with a generated ramp R within 1.5 m.
M-CL: fraction of CL nodes for which a ramp R exists within 6.0 m of the node AND within 1.5 m of a footway=crossing way line that passes within 0.5 m of the node
      ("a ramp exists along that crossing way within 6 m"). CL nodes with no such crossing way: scored by R within 6 m of the node only, count reported. The loose reading
      (R within 6 m of the node only) is also reported, not a bar.
M-ALL: (KP hits + CL hits) / population, reported, not a bar.
Precision P-new, over NEW sites only (present with E1 ON, absent OFF), after planning-independent site comparison:
  P-B2a: within 3.0 m of an OSM node tagged kerb=*, barrier=kerb or highway=crossing, or a footway=crossing way (met by construction for a seeded rule; reported). The lidar
         kerb-dip alternative named in the task is not available for these nodes (no lidar dip table exists; not used, stated).
  P-B2b: geometric plausibility exactly as GROUND-6 score.py (base on carriageway boundary within 0.05 m; points 0.3 m and 1.0 m outward not in building/water; 1.0 m outward not in carriageway;
         walk-class face within 1.5 m of the 1.0 m point). P-B2b is the decisive precision measure (GROUND-6 got 16/19 = 0.842).

## Bars
G7-B1 (kerb position, HELD-OUT, decisive): the reach is chosen on the ODD half only from {2000, 2500, 3000} mm by: maximise ODD M-KP subject to ODD P-B2b >= 0.85
      (new sites assigned to the half of their nearest KP node); ties -> smaller reach; if none satisfies P-B2b >= 0.85 on ODD, no reach is chosen (E1 not adoptable). The chosen
      rule is then scored ONCE on the EVEN half: EVEN M-KP >= 0.90 AND EVEN P-B2b >= 0.85. Reported both without and with merge; the decision uses the pair as stated in G7-B4.
G7-B1b (kerb position, full population, NOT blind for reach 3 m): M-KP >= 0.90 over all KP nodes for the chosen reach. Reported as seen-data.
G7-B2 (centreline crossing): M-CL >= 0.90 (strict reading above), for HEAD default and for each configuration; reported per configuration.
G7-B3 (precision, all reaches, full new-site set): P-B2b >= 0.85 and P-B2a >= 0.85 for reaches 2000, 2500, 3000 reported; the bar applies to the chosen reach on the full new-site set.
G7-B4 (verdict rule): ADOPT-E1 (recommend a level build) only if G7-B1 met (ODD choice exists, EVEN recall and precision pass) AND G7-B2 met for the E1 configuration AND G7-B3 met at the chosen
      reach. Otherwise: if HEAD (or ramp_merge) alone meets G7-B1 and G7-B2 -> KEEP-OFF (no rule needed); else NEEDS-MORE. Sample sizes are small (about 19 new sites, about 78 nodes per half): a pass
      is weak evidence and said so.
G7-B5 (cost, as GROUND-6 B3): sites with E1 <= 1.6 x HEAD sites; reported.
Not scored here (need a build): determinism/identity/tris. No bar may be changed after scoring.
