"""Scratch (not repo): R2-3 RUN_PLAN steps 1, 3, 4, 5 with core=1 / both arms, same JSON shape as gen_plans_r2.py."""
import json, sys
from pathlib import Path
OUT = Path(sys.argv[1])
def fly(tag, speed=30, mode="stream", variant="base", core=1, extra=""):
    return {"id": f"{tag}_street{speed}_{mode}_{variant}", "kind": "fly", "timeout": 400,
            "q": f"fly=street&speed={speed}&flymode={mode}&core={core}{extra}"}
def write(name, runs):
    (OUT / f"{name}.json").write_text(json.dumps(runs, indent=1) + "\n"); print(name, len(runs))
S = (13.9, 30, 82)
write("r2w_smoke", [fly("r2wsmoke", mode=m, extra="&dur=6") for m in ("oracle", "stream")] +
      [fly("r2wsmoke", variant="prof", extra="&dur=6&sms=1&prof=1")])
write("r2w_failfirst", [fly("r2wff", mode="oracle", extra="&dur=8"),
      fly("r2wff", variant="coreinject", extra="&dur=8&coreinject=2"),
      fly("r2wff", variant="inject", extra="&dur=8&inject=stall@3,late@5")])
write("r2w_m1_core", [fly("r2m1", s, variant="core", extra="&sms=1.5&prof=1") for s in S])
write("r2w_head", [fly("r2whead", s, m, f"core{c}", c, "&pop=1") for s in S for c in (0, 1) for m in ("oracle", "stream")])
write("r2w_units", [fly("r2wunits", s, "stream", f"core{c}", c, "&sms=1&smsnow=3") for s in S for c in (0, 1)])
