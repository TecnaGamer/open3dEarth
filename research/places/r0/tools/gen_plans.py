"""R0-hitch: write the suite plans (research/places/r0/HITCH_NOTES.md section 4) to <out> (default <data>/r0/plans).
  python3 -I -B research/places/r0/tools/gen_plans.py [out] [--budget MB]"""
import json
import sys
from pathlib import Path

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else Path.home() / "open3dearth-data/r0/plans"
BUDGET = int(sys.argv[sys.argv.index("--budget") + 1]) if "--budget" in sys.argv else 40
PATHS = [("street", 13.9), ("street", 30), ("street", 82), ("flight", 70), ("flight", 250)]
VIEWS = {  # INSTR-5b inputs (research/places/instr5/VERIFY.txt pass 2)
    "pendry": "v=107.0,-199.0,4.0,107.0,-226.0,10.0", "overview": None,
    "street1": "v=223.37,217.41,7.82,183.42,215.34,7.32", "terrain": "v=301.61,-100.0,150.0,100.0,-200.0,0.0",
    "road": "v=-20.03,147.87,6.03,-18.42,107.9,5.53"}


def fly(tag, path, speed, mode, fix="", extra="", pop=False):
    q = f"fly={path}&speed={speed}&flymode={mode}" + (f"&fix={fix}" if fix else "") + extra + ("&pop=1" if pop else "")
    return {"id": f"{tag}_{path}{speed:g}_{mode}_{fix.replace(',', '-') or 'base'}", "q": q, "kind": "fly", "timeout": 400}


def write(name, runs):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps(runs, indent=1))
    print(name, len(runs))


write("smoke", [fly("smoke", "street", 30, "oracle", extra="&dur=6"), fly("smoke", "street", 30, "stream", extra="&dur=6")])
write("failfirst", [fly("ff", "street", 30, "oracle", extra="&dur=8"),
                    fly("ffstall", "street", 30, "oracle", extra="&dur=8&inject=stall@3"),
                    fly("fflate", "street", 30, "oracle", extra="&dur=8&inject=late@3"),
                    fly("ffstream", "street", 30, "stream", extra="&dur=8&inject=stall@3,late@5")])
# headline: base and all fixes on every path, oracle and streaming alternating
write("head", [fly("head", p, s, m, fix, pop=True) for p, s in PATHS for fix in ("", "all") for m in ("oracle", "stream")])
# one fix at a time; render-path fixes (#4 shadows, #5 selection) get their own oracle
single = []
for p, s in [("street", 30), ("street", 82), ("flight", 250)]:
    single += [fly("one", p, s, "oracle"), fly("one", p, s, "stream")]
    for k in (6, 1, 4, 5, 7, 8, 9, 3, 2):
        if k in (4, 5):
            single.append(fly("one", p, s, "oracle", str(k)))
        single.append(fly("one", p, s, "stream", str(k)))
write("single", single)
# eviction under a small memory budget (#6)
write("budget", [fly("bud", p, s, m, fix, extra=f"&budget={BUDGET}") for p, s in [("street", 30), ("street", 82)]
                 for m, fix in (("oracle", ""), ("stream", ""), ("stream", "6"), ("stream", "all"))])
# static views (look unchanged): default and all fixes, the INSTR-5b window size
write("shots", [{"id": f"shot_{v}_{tag}", "q": q, "hash": h, "kind": "shot", "w": 2226, "h": 1125, "timeout": 120}
                for v, h in VIEWS.items() for tag, q in (("default", "x=1"), ("all", "fix=all"))])
