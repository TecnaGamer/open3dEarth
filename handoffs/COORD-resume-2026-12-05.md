# Coordinator resume note (2026-12-05, session closed by user to continue later)

## Committed and pushed (origin/main)
INT-1 3809f38, PERF-2 00a0049, directives 7ab66d9 + verbatim 9db2956 (requirements/USER_DIRECTIVE_2026-12-04_verbatim.md is authoritative), VAL-2 906b6ed (+TERR-3 backlog), RUST-2 99264ea.

## In flight when the session closed (NOT committed; files are in the working tree)
- BRG-3 (bridge root cause + integration redesign): compiler/real/DESIGN_BRG3.md, handoffs/BRG3-1.md, BRG3-2.md, modified compiler/real/refline/{integrate.py,scene_sites.py}, scratch out/brg3/. No final report yet.
- INT-3 (markings + bridge records into the compile): compiler/real/DESIGN_INT3.md, compiler/real/{markings,bridges}/release.py, compiler/validate/{markings.py,bridge_records.py}, modified compiler/{build.py,real/pipeline_real.py,validate/*,real/markings/*,real/bridges/real.py}, tools/visual/*, handoffs/INT-3-1.md, scratch out/int3/. The pipeline_real.py diff also contains the RUST-2 two-line native_bridge.validate wiring; commit it together with INT-3. No final report yet.
- Agents were paused (SIGSTOP of their own heavy PIDs) for a BeamNG.Earth peer game test (bridge cold/warm drive test, 30-60 min, started 2026-12-05; peer will say "closed"). If stopped PIDs survive, check with bracketed pgrep before relaunching; do not signal processes not started by us.

## Next steps on resume
1. Check git status and out/brg3, out/int3 and handoffs/BRG3-*.md / INT-3-*.md; resume or re-dispatch BRG-3 and INT-3 from their checkpoints (SendMessage to the agent ids no longer works after a session ends; dispatch new agents with the handoff files as continuation).
2. Review BRG-3 findings + redesign; review INT-3; commit by explicit paths; independent Codex review of both.
3. Then: KERB-2, TERR-3 (drivable slope, VAL-2 rank 1), RUST-3 (native box sweep+classify+lo/hi; CAS fsync fix in Python first), integrated showcase build (Rotterdam + Bergen, baseline cameras + ground views, sizes, costs, validation, limitations), update README gallery, TASKS.md/PROJECT_STATE.md.
4. Honour BeamNG.Earth peer pause requests only with a stated reason and duration.
5. Open items: ODbL blocks publishing compiled products; BNE GitHub URL for README; LAN details stay private (memory only).
