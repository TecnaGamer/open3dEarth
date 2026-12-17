"""Build synthetic payloads only. Run from the repository root with python -I -B."""
import json
import sys
from pathlib import Path

sys.path[:0] = [str(Path.cwd()), str(Path.cwd() / "compiler/adapters")]
from beamng import facade
from compiler.instr import records, shell

out = Path("/tmp/claude-1000/r25b")
out.mkdir(exist_ok=True)
encode = records.encode_records


def write(name, buildings):
    layouts = [b["layout"] for b in buildings]
    for layout in layouts:
        facade.check_layout(layout)
    f = encode({"layouts": layouts})
    s = shell.encode(buildings, (0, 0))
    decoded = shell.decode(s, records.decode_records(f)["layouts"])
    (out / (name + ".fac")).write_bytes(f)
    (out / (name + ".sh")).write_bytes(s)
    lib = {"stone_repeat": [1, 2], "uv_scale": {"sample": [1, 1]}}
    fm = {"lib": lib, "b": [{} for _ in layouts]}
    (out / (name + ".fm")).write_bytes(encode(fm))
    (out / (name + ".ids")).write_bytes(encode([["building", "", ""] for _ in layouts]))
    return decoded


cases = json.load(sys.stdin)
valid = [dict(layout=x["layout"], segs=[s["src"] for s in x["segs"]],
              rest_wall=x.get("restWall", []), rest_roof=x.get("restRoof", [])) for x in cases]
assert len(write("valid", valid)) == 153
tie = next(b for b in valid if b["rest_wall"] and b["rest_roof"])
tie["layout"]["floors"]["z0"] = 0.0025
assert round(0.0025 / 0.001) == 2
assert write("tie", [tie])[0]["segs"][0].reshape(-1)[2] == -1
write("empty", [])
write("blank", [dict(layout={**tie["layout"], "walls": []}, segs=[], rest_wall=[], rest_roof=[])])

for i, (key, val) in enumerate([("uv_scale", None), ("stone_repeat", [0, 1]), ("uv_scale", {"sample": []}),
                 ("roof", 5), ("mats", {"p": "toString"}), ("b", []),
                 ("mats", {"constructor": None}), ("roof", "__lookupGetter__")]):
    doc = records.decode_records((out / "tie.fm").read_bytes())
    target = doc if key == "b" else doc["lib"] if key in doc["lib"] else doc["b"][0]
    target[key] = val
    (out / f"{i}.bad").write_bytes(encode(doc))
