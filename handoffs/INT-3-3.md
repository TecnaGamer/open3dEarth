# INT-3 checkpoint 3 (Claude Opus 5.5, 2026-12-05 13:12 EST) - nothing committed

State:
- v2 chain (out/int3/chain_v2.log, frozen = git 99264ea + INT-3 files, RUST-2 pipeline hunk dropped): Bergen A/B/C done;
  Bergen validate waiting on the heavy lock (BRG-3 compile holds it); Rotterdam A/B/C + validate follow automatically.
- Bergen (LOCAL-MEASURED): A off 037563b9... 94.7 s CPU / 106 s wall; B (warm, only markings + bridge_records actions)
  56.1 s CPU; C on cold 6746479c... 147.6 s CPU / 150 s wall; B == C release (deterministic, every product equal);
  base products A vs B byte-identical (all 8). Release 77.3 -> 91.2 MB (markings.json 11.6 MB, bridges.json 121 KB).
  1750 markings on 252 of 491 NVDB road keys; 17 bridge records, 55 parts on 11 records.
- v1 Bergen (pre-optimisation code: markings 86 s -> 36 s after vectorising self-cut + reference stations) archived in
  out/int3/superseded_v1 (validate there: markings FAIL 3 findings, bridge_records PASS).
- Renders Bergen done: out/int3/render/ber_{base,ground,markings}/ (contact_sheet.png each), --markings overlay.
- Fixed a syntax error in my tools/visual/render_baseline.py edit (line 246).
Schedule (coordinator): heavy until 14:45 EST, SIGSTOP own heavy PIDs 14:55, light only 15:00-18:15, then SIGCONT.
Next: Rotterdam chain + validate; Rotterdam renders (pick_views.py -> out/int3/views/rotterdam_markings.json, render.sh
rotterdam); validator comparison vs INT-1; full suite (after 18:15 if long); INT-3-final.md.
