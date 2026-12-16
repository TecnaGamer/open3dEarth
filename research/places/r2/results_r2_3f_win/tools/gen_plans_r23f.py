"""Scratch (not reviewed): R2-3f variant plans for the Windows PC run. Same JSON shape as gen_plans_r2.py.
V0 core=0; V1 core=0&fix=10,12; V2 core=1; V3 core=1&fix=10; V4 core=1&fix=10,13; V5 core=1&fix=10,13&sms=1.5&smsnow=3.
Plans run in this order inside ONE browser (shared GPU program cache):
  r3f_warm  : first-use runs (cold program cache): V2 prof street30, V0 prof street30, then every variant + oracles at 82
  r3f_t1    : timing (no prof, pop=1), per speed: oracle core0, V0, V1, oracle core1, V2..V5
  r3f_t2    : same, variant order reversed inside each speed
  r3f_p1    : attribution (prof=1; sms=1.5 added to V0-V4 because warm/build units are only recorded with sms > 0
              on core=0; V5 keeps its own sms=1.5&smsnow=3)
"""
import json, sys
from pathlib import Path
OUT = Path(sys.argv[1])
V = {"v0": (0, ""), "v1": (0, "&fix=10,12"), "v2": (1, ""), "v3": (1, "&fix=10"), "v4": (1, "&fix=10,13"),
     "v5": (1, "&fix=10,13&sms=1.5&smsnow=3")}
S = (13.9, 30, 82)
def fly(tag, speed, mode, variant, core, extra):
    return {"id": f"{tag}_street{speed}_{mode}_{variant}", "kind": "fly", "timeout": 400,
            "q": f"fly=street&speed={speed}&flymode={mode}&core={core}{extra}"}
def prof_extra(v):
    c, x = V[v]
    return x + ("" if "sms=" in x else "&sms=1.5") + "&prof=1"
def write(name, runs):
    ids = [r["id"] for r in runs]
    assert len(ids) == len(set(ids)), name
    (OUT / f"{name}.json").write_text(json.dumps(runs, indent=1) + "\n"); print(name, len(runs))
warm = [fly("r3fcold", 30, "stream", "v2prof", 1, prof_extra("v2")), fly("r3fcold", 30, "stream", "v0prof", 0, prof_extra("v0"))]
warm += [fly("r3fwarm", 82, "oracle", f"core{c}", c, "") for c in (0, 1)]
warm += [fly("r3fwarm", 82, "stream", v, V[v][0], V[v][1]) for v in V]
write("r3f_warm", warm)
def timing(tag, rev):
    runs = []
    for s in S:
        order = ["o0", "v0", "v1", "o1", "v2", "v3", "v4", "v5"]
        if rev: order = order[::-1]
        for k in order:
            if k[0] == "o":
                c = int(k[1]); runs.append(fly(tag, s, "oracle", f"core{c}", c, "&pop=1"))
            else:
                runs.append(fly(tag, s, "stream", k, V[k][0], V[k][1] + "&pop=1"))
    return runs
write("r3f_t1", timing("r3ft1", False))
write("r3f_t2", timing("r3ft2", True))
write("r3f_p1", [fly("r3fp1", s, "stream", v, V[v][0], prof_extra(v)) for s in S for v in V])
