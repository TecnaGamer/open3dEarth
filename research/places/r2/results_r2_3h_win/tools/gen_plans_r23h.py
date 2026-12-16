"""Scratch (R2-3h-diagnose, not reviewed): plans for the instrumented site (site_diag, reader copy from make_diag_reader.py).
All plans run in ONE browser (shared GPU program cache), like R2-3f.
  r3h_warm : first-use runs (cold program cache): V2 street30, V0 street30, oracles at 82 (diag=1, results kept but not analysed)
  r3h_d    : 3 reps at street 82 of oracle core0, V0 (core=0), oracle core1, V2 (core=1); pop=1&diag=1 (the R2-3f timing
             configuration plus diag); rep 2 reversed order.
  r3h_m    : mitigation candidates at 82 (given as extra query; written by name), 3 reps each, V2 base, with oracle core1 per rep.
usage: python3 gen_plans_r23h.py <out dir> [name=extra ...]   e.g. warmn64='&warmn=64'
"""
import json, sys
from pathlib import Path
OUT = Path(sys.argv[1])
def fly(tag, speed, mode, variant, core, extra):
    return {"id": f"{tag}_street{speed}_{mode}_{variant}", "kind": "fly", "timeout": 400,
            "q": f"fly=street&speed={speed}&flymode={mode}&core={core}{extra}"}
def write(name, runs):
    ids = [r["id"] for r in runs]
    assert len(ids) == len(set(ids)), name
    (OUT / f"{name}.json").write_text(json.dumps(runs, indent=1) + "\n"); print(name, len(runs))
write("r3h_warm", [fly("r3hcold", 30, "stream", "v2", 1, "&diag=1"), fly("r3hcold", 30, "stream", "v0", 0, "&diag=1"),
                   fly("r3hcold", 82, "oracle", "core0", 0, "&diag=1"), fly("r3hcold", 82, "oracle", "core1", 1, "&diag=1")])
d = []
for rep in (1, 2, 3):
    order = [("oracle", "core0", 0), ("stream", "v0", 0), ("oracle", "core1", 1), ("stream", "v2", 1)]
    if rep == 2: order = order[::-1]
    d += [fly(f"r3hd{rep}", 82, m, v, c, "&pop=1&diag=1") for m, v, c in order]
write("r3h_d", d)
mit = [a.split("=", 1) for a in sys.argv[2:]]
if mit:
    m = []
    for rep in (1, 2, 3):
        m.append(fly(f"r3hm{rep}", 82, "oracle", "core1", 1, "&pop=1&diag=1"))
        for name, extra in (mit if rep != 2 else mit[::-1]):
            m.append(fly(f"r3hm{rep}", 82, "stream", name, 1, extra + "&pop=1&diag=1"))
    write("r3h_m", m)
