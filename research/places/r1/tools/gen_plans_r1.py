"""R1-stream: suite plans for the GPU window (research/places/r1/RUN_PLAN.md). Same runner as R0
(research/places/r0/tools/suite.html, r0_suite_drive.mjs); plans go where the R0 test site looks for them.
  python3 -I -B research/places/r1/tools/gen_plans_r1.py [out dir, default <data>/r0/plans]
Run ids: <tag>_<path><speed>_<oracle|stream>_<variant>; analyse_r1.mjs pairs a streaming run with the oracle of the same
tag, path, speed and variant, else with that tag's oracle "base". Variants: base = the defaults (#1, #2, ring 2 s; R0
upload budgets, no texture gate, no fade); sms = base + streaming budget 1.5 ms, boost 4 ms and texture gate; fade = base +
fade=250; fix12 = #1 and #2 only; r0all is CLOSE to the R0 reader with fix=all but not it (the warm step no longer
overshoots by one mesh and orders by urgency): the true R0 control is plan r1_r0ctl on the 0031753 site (RUN_PLAN 0).
Do not mix these tables with HITCH_NOTES: "base" meant no fix there, and the shot tag "all" meant fix=all."""
import json
import sys
from pathlib import Path

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / "open3dearth-data/r0/plans"
VIEWS = {  # INSTR-5b inputs (research/places/instr5/VERIFY.txt pass 2), as R0
    "pendry": "v=107.0,-199.0,4.0,107.0,-226.0,10.0", "overview": None,
    "street1": "v=223.37,217.41,7.82,183.42,215.34,7.32", "terrain": "v=301.61,-100.0,150.0,100.0,-200.0,0.0",
    "road": "v=-20.03,147.87,6.03,-18.42,107.9,5.53"}
VAR = {"base": "", "fade": "&fade=250", "off": "&fix=off", "fix12": "&ring=0&sms=0", "sms": "&sms=1.5&smsnow=4", "strict": "&sms=1.5",
       "ring3": "&ring=3", "sms1": "&sms=1&smsnow=3", "r0all": "&fix=all&ring=0&sms=0", "fadesms": "&fade=250&sms=1.5&smsnow=4",
       "all": "&fix=all"}


def fly(tag, path, speed, mode, var="base", extra="", pop=False):
    q = f"fly={path}&speed={speed}&flymode={mode}{VAR[var]}{extra}" + ("&pop=1" if pop else "")
    return {"id": f"{tag}_{path}{speed:g}_{mode}_{var}", "q": q, "kind": "fly", "timeout": 400}


def write(name, runs):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps(runs, indent=1))
    print(name, len(runs))


# A: does it run at all (defaults; fade shader compiles: r1.fadeShaderMiss must be 0)
write("r1_smoke", [fly("rsmoke", "street", 30, "oracle", extra="&dur=6"), fly("rsmoke", "street", 30, "stream", extra="&dur=6"),
                   fly("rsmoke", "street", 30, "stream", "fade", extra="&dur=6", pop=True)])
# B: fail-first in the real browser
write("r1_failfirst", [fly("rff", "street", 30, "oracle", extra="&dur=8"),
                       fly("rff", "street", 30, "stream", extra="&dur=8&inject=stall@3,late@5")])
# C: headline, new defaults, every path (pop=1: hard-swap pop for reference)
PATHS = [("street", 13.9), ("street", 30), ("street", 82), ("flight", 70), ("flight", 250)]
write("r1_head", [fly("rhead", p, s, m, pop=True) for p, s in PATHS for m in ("oracle", "stream")] +
      [fly("rhead", "street", s, "stream", "sms") for s in (13.9, 30, 82)])          # budget + gate + boost (default off)
# D: fade 250 ms (own oracle: the fade changes what is drawn), per-frame pop replay
write("r1_fade", [fly("rfade", p, s, m, "fade", pop=True) for p, s in [("street", 13.9), ("street", 30), ("street", 82), ("flight", 250)]
                  for m in ("oracle", "stream")])
# E: one mechanism off (paired with the base oracle of this plan)
abl = [fly("rabl", "street", 30, "oracle")] + [fly("rabl", "street", 30, "stream", v) for v in ("base", "fix12", "off", "sms", "strict", "ring3", "sms1", "r0all")]
abl += [fly("rabl", "street", 82, "oracle")] + [fly("rabl", "street", 82, "stream", v) for v in ("base", "fix12", "strict")]
write("r1_ablate", abl)
# F: static views. shots_diff.py (R0) compares "default" and "all" with the INSTR-5b raw shots and with each other:
# default = the new defaults, all = the new defaults + fade=250 (dither test compiled into every material)
write("r1_shots", [{"id": f"shot_{v}_{tag}", "q": q, "hash": h, "kind": "shot", "w": 2226, "h": 1125, "timeout": 120}
                   for v, h in VIEWS.items() for tag, q in (("default", "x=1"), ("all", "fade=250"))])
# G: memory budget 40 MB (the street path needs about 77 MB)
write("r1_budget", [fly("rbud", "street", 30, "oracle", extra="&budget=40")] +
      [fly("rbud", "street", 30, "stream", v, extra="&budget=40") for v in ("base", "fix12", "sms")])
# H: TRUE R0 control, to be run on the site that serves reader.js and fly.js of commit 0031753 (RUN_PLAN 0): R0's own flags
write("r1_r0ctl", [fly("rctl", "street", s, m, v, pop=True) for s in (30, 82) for v in ("base", "all") for m in ("oracle", "stream")])
