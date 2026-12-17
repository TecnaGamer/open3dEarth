"""Synthetic records only. Run from the root with Python -I -B."""
import copy
import json
from pathlib import Path
import subprocess
import sys

sys.path[:0] = [str(Path.cwd()), str(Path.cwd() / "compiler/adapters")]
import numpy as np
from beamng import facade
from compiler.instr import records, shell

work = Path("/tmp/claude-1000/r25c")
work.mkdir(exist_ok=True)
source = """
import {fixtures} from './compiler/tests/r25a_fixtures.mjs';
const entries = [0,1,2].flatMap(i => Object.entries(fixtures(i)).map(([k,v])=>[k+'-'+i,v]));
console.log(JSON.stringify(Object.fromEntries(entries), (_,v)=>Object.is(v,-0)?'__negzero__':v)
  .replaceAll('"__negzero__"','-0.0'));
"""
cases = json.loads(subprocess.check_output(["node", "--input-type=module", "-e", source]))
assert len(cases) == 153
clone = copy.deepcopy


def write(label, rows, *, validate=True, quantum=1000):
    layouts = [x["layout"] for x in rows]
    fac = records.encode_records(dict(layouts=layouts))
    decoded = records.decode_records(fac)["layouts"]
    if validate:
        for layout in decoded:
            facade.check_layout(layout)
    buildings = [dict(layout=x["layout"], segs=[s["src"] for s in x["segs"]],
                      rest_wall=x.get("restWall", []), rest_roof=x.get("restRoof", [])) for x in rows]
    sh = shell.encode(buildings, (0, 0), q_um=quantum)
    assert len(shell.decode(sh, decoded)) == len(rows)
    fm = dict(lib=dict(stone_repeat=[1.25, 2.75], uv_scale={}),
              b=[{k: x[k] for k in ("mats", "roof") if k in x} for x in rows])
    for ext, data in [("fac", fac), ("sh", sh), ("fm", records.encode_records(fm))]:
        (work / f"{label}.{ext}").write_bytes(data)


for i in range(3):
    b = clone(cases[f"paintedArch-{i}"])
    # Mean of either spandrel in core math. Test the exact tie after encoding.
    edge = 1.9530728506731951
    b["layout"]["wall_zones"] = [dict(v=[-1, edge], material="brick_dark"),
                                 dict(v=[edge, 4+i], material="brick_grey")]
    cases[f"fill-{i}"] = b

for j in (115, 134, 147, 185, 200, 242, 273, 309, 501, 774, 915, 997):
    b = clone(cases["paintedArch-0"])
    b["layout"]["walls"][0]["elements"][0]["arch"]["rise"] = j/1000
    cases[f"sine-{j}"] = b

for j in (316, 320, 324):
    b = clone(cases["paintedArch-0"])
    element = b["layout"]["walls"][0]["elements"][0]
    element["u"] = [1, (1000+2*j)/1000]
    element["arch"]["rise"] = j/1000
    cases[f"archSteps-{j}"] = b

write("valid", list(cases.values()))
(work / "families.json").write_text(json.dumps(list(cases)))
write("probe", [cases["soups-0"], dict(cases["soups-0"], mats={})])
# Independent owners with one shared material, one triangle each.
owners = []
for offset, end in ((80, 100.123), (0, 1), (40, 60.123)):
    layout = dict(cases["soups-0"]["layout"], walls=[])
    owners.append(dict(layout=layout, segs=[], restWall=[offset, 0, 0, end, 0, 0, end, 0, 1]))
write("owners", owners)
# Coincident candidates and a rejected opening on the shorter first segment.
overlap = clone(cases["foreign-0"])
overlap["layout"]["walls"][1]["plane"]["d"] = 0
overlap["segs"][1]["src"] = cases["soups-0"]["segs"][0]["src"]
empty = clone(cases["soups-0"])
empty["segs"][0]["src"] = []
gap = clone(cases["soups-0"])
tri = gap["segs"][0]["src"]
gap["segs"][0]["src"] = [*tri, *[x+4.0005 if j % 3 == 0 else x for j, x in enumerate(tri)]]
write("hostile", [overlap, empty, gap, dict(cases["soups-0"], mats={"brick_brown": ""}, roof="")],
      validate=False, quantum=100)
# Always precede a fault with a building that has already emitted successfully.
parents = [cases[k+"-0"] for k in ("soups", "paintedArch", "noCandidate", "zones")]
write("parents", parents)
faults = {}


def fault(label, code, i, path, replacement):
    rows = clone(parents)
    target = rows[i]["layout"]
    for k in path[:-1]:
        target = target[k]
    target[path[-1]] = replacement
    faults[label] = code
    (work / (label+".bad")).write_bytes(records.encode_records(dict(layouts=[x["layout"] for x in rows])))


el = ["walls", 0, "elements", 0]
fault("unknown", 406, 1, el+["type"], "bad")
fault("unmatched", 406, 2, el+["type"], "bad")
fault("zone", 407, 3, ["wall_zones", 0, "material"], "missing")
fault("blank", 407, 3, ["wall_zones", 0, "material"], "")
fault("span", 407, 3, ["walls", 0, "spans", 0, "material"], "missing")
fault("wall", 407, 3, ["wall_material"], "missing")
for k in ("constructor", "__lookupGetter__"):
    fault(k, 411, 1, ["wall_material"], k)
fault("triple", 411, 1, el+["u"], [1, 3, 4])
fault("rise", 409, 1, el+["arch", "rise"], 0)
fault("bad-v", 411, 2, el+["v"], None)
fault("bad-arch", 411, 1, el+["arch"], True)
(work / "faults.json").write_text(json.dumps(faults))

# Independently check new arch inputs with the full Python emitter and the
# unfiltered facade_check command. Original 153 have R2-5a truth evidence.

truth, arrays = [], {k: [] for k in ("in", "outP", "outN", "outUV", "outT")}
for key, item in cases.items():
    if not key.startswith(("fill-", "sine-", "archSteps-")):
        continue
    layout = item["layout"]
    segments = [facade.Segment(s["n"], s["d"], s["src"]) for s in item["segs"]]
    facade._chain_phase(segments)
    builder = facade.Facades.__new__(facade.Facades)
    builder.out = facade.Out()
    builder.elements = []
    builder._fid = None
    builder.areas = {None: [0., 0.]}
    assert builder._build(segments, layout)["rejected"] == 0
    entry = dict(layout=layout, segs=[], nrw=0, nrr=0, out=[])
    for seg in item["segs"]:
        arrays["in"].extend(seg["src"])
        entry["segs"].append(dict(n=seg["n"], d=seg["d"], ntri=len(seg["src"])//9))
    for mat, fields in builder.out.m.items():
        if not fields["P"]:
            continue
        entry["out"].append(dict(mat=mat, nv=len(fields["P"]), nt=len(fields["T"])))
        for k, nums in fields.items():
            arrays["out"+k].extend(np.asarray(nums).ravel())
    truth.append(entry)
assert len(truth) == 18
for k, nums in arrays.items():
    ext, dtype = (".u32", "<u4") if k == "outT" else (".f64", "<f8")
    np.asarray(nums, dtype).tofile(work / (k + ext))
(work / "truth.json").write_text(json.dumps(dict(buildings=truth, stone_repeat=[1, 1])))
