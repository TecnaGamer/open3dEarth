"""Scratch (not reviewed): R2-3i-win-run plans for the Windows PC. Same JSON shape as gen_plans_r2.py / gen_plans_r23f.py.
Reader at 055769c: core=1 without a fix parameter implies fix 10; an explicit ?fix= drops that default (reader.js line 21),
so V8 (fix=14) runs WITHOUT fix 10. V11 (fix=10,14) is an extra arm that restores it.
WARM_N default: 96 without sms, 24 with sms>0; warmIso default true only when WARM_N is 24.
  V0  core=0                     V6  core=1 (new defaults)        V7  core=1&warmn=24 (legacy)
  V8  core=1&fix=14              V9  core=1&sms=1.5&smsnow=3      V10 core=1&warmn=96&warmiso=1 (3h isolation config)
  V11 core=1&fix=10,14 (extra)
Main session plans run in ONE browser (shared GPU program cache), like R2-3f:
  r3i_warm : first-use runs (cold program cache): V6 prof street30, V0 prof street30 (+sms=1.5), oracles + every variant at 82
  r3i_t1/t2: timing, no prof, pop=1, speeds 13.9/30/82: oracle core0, V0, oracle core1, V6..V11 (t2 reversed)
  r3i_t3   : third rep at 82 only, rotated order
  r3i_p1   : prof=1 street30. V0 gets sms=1.5 (core=0 records units only with sms>0). core=1 arms keep their own sms
             (core=1 without sms now records warm units; build runs inline and is not a unit). v6s = V6 + sms=1.5
             (WARM_N becomes 24) gives build units comparable to R2-3f.
Cold plans (one run each, every one in a FRESH browser profile): r3i_c<k>_<v>, street30 prof=1, k=1..3, v in v6, v8.
"""
import json, sys
from pathlib import Path
OUT = Path(sys.argv[1])
V = {"v0": (0, ""), "v6": (1, ""), "v7": (1, "&warmn=24"), "v8": (1, "&fix=14"), "v9": (1, "&sms=1.5&smsnow=3"),
     "v10": (1, "&warmn=96&warmiso=1"), "v11": (1, "&fix=10,14")}
def fly(tag, speed, mode, variant, core, extra):
    return {"id": f"{tag}_street{speed}_{mode}_{variant}", "kind": "fly", "timeout": 400,
            "q": f"fly=street&speed={speed}&flymode={mode}&core={core}{extra}"}
def write(name, runs):
    ids = [r["id"] for r in runs]
    assert len(ids) == len(set(ids)), name
    (OUT / f"{name}.json").write_text(json.dumps(runs, indent=1) + "\n"); print(name, len(runs))
warm = [fly("r3icold", 30, "stream", "v6prof", 1, "&prof=1"), fly("r3icold", 30, "stream", "v0prof", 0, "&sms=1.5&prof=1")]
warm += [fly("r3iwarm", 82, "oracle", f"core{c}", c, "") for c in (0, 1)]
warm += [fly("r3iwarm", 82, "stream", v, V[v][0], V[v][1]) for v in V]
write("r3i_warm", warm)
ORDER = ["o0", "v0", "o1", "v6", "v7", "v8", "v9", "v10", "v11"]
def timing(tag, speeds, order):
    runs = []
    for s in speeds:
        for k in order:
            if k[0] == "o":
                c = int(k[1]); runs.append(fly(tag, s, "oracle", f"core{c}", c, "&pop=1"))
            else:
                runs.append(fly(tag, s, "stream", k, V[k][0], V[k][1] + "&pop=1"))
    return runs
write("r3i_t1", timing("r3it1", (13.9, 30, 82), ORDER))
write("r3i_t2", timing("r3it2", (13.9, 30, 82), ORDER[::-1]))
write("r3i_t3", timing("r3it3", (82,), ORDER[4:] + ORDER[:4]))
P = dict(V); P["v0"] = (0, "&sms=1.5"); P["v6s"] = (1, "&sms=1.5")
write("r3i_p1", [fly("r3ip1", 30, "stream", v, P[v][0], P[v][1] + "&prof=1") for v in ("v0", "v6", "v6s", "v7", "v8", "v9", "v10", "v11")])
for k in (1, 2, 3):
    for v in ("v6", "v8"):
        write(f"r3i_c{k}_{v}", [fly(f"r3ic{k}", 30, "stream", v, 1, V[v][1] + "&prof=1")])
