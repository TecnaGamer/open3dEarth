# TERR-3b final (design agent, Opus 5.5, 2026-12-06). Design note only; nothing committed; no production code/config/gate edits.
Deliverable: compiler/real/DESIGN_TERR3.md (invariants INV-C1..C8, RL-model evaluation, 5 alternatives, ONE mechanism,
data contracts, ownership rule, validator additions, failure cases, acceptance, staged plan S0-S5, risks, Appendix A
Deep Research assignment). Checkpoint: handoffs/TERR3b-1.md.
Evidence produced: probe P1 /home/tecnagamer/open3dearth-data/out/terr3b/xsec_probe.py (+ xsec_probe.json); run
`nice -n 19`, 1 thread, `python -I -B`, ~seconds; reads raw NVDB vegnett + Hoydedata DTM 1 m only (read-only).
P1 result [M]: on Forskjonnelsen/Fjellveien/Ovre Kalfarlien/Byfjellene/Beiteveien the DTM flat platform (|dz/dt|<=0.08)
is median 1.5-2.0 m (91-98 % of stations < 6.5 m), DTM crossfall at +-2 m p50 0.14-0.21, lateral slope ~1.0 at +-3.25 m;
centreline NVDB-Z - DTM p50 -0.02..-0.07 m. Flat controls (Lungegardskaien) 17.5 m platforms. => DTM is a valid
longitudinal observation but not a cross-section observation for hillside carriageways [D].
Mechanism [D]: corridors (generalised refline Road) for every car route; node heights estimated once and pinned (DAG, no
global solver); cross-section from an observed-if-resolvable else prior law; ONE level-0 height law H = carriageway
surface inside, clamp(DTM, fill envelope, cut envelope) within reach, DTM beyond (commutative max/min, order-independent),
walls where daylight not reached; junction warp rule shared by junctions, structure ends and portals. Replaces drape,
boundary-only conform (BRG-4 cluster B), landing blend clamp, portal z rules, NL box grading (later stage).
Assumptions/open: width truth unknown (INFERRED 6.5 m); NVDB node z equality [H]; priors (crossfall, e_max, slopes) [H]
pending Appendix A; numeric defaults (tol_src 0.5 m, d_max 8 m, L_w 10 m, crossfall_max 0.10) are ESTIMATES fixed before
measurement. No web lookups were made (N100 values recalled only, labelled H).
Failed attempts: first probe run used system python3 (no shapely); rerun with envs/py OK.
Next: S0 (graph/node report + report-only checks), then S1 thin slice C1 (bergen_slice1_terr3.json), then S2 K_B heads.
