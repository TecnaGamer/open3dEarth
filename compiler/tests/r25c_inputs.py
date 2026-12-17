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

proj = sys.argv[1:] in (["--proj"], ["--integrated"], ["--features"])
arch = proj or sys.argv[1:] == ["--arch"]
rect = sys.argv[1:] == ["--rect"]
work = Path("/tmp/claude-1000") / ("r26c" if proj else "r26b" if arch else "r26a" if rect else "r25c")
if "--integrated" in sys.argv:
    work = Path("/tmp/claude-1000/r26d")
features = "--features" in sys.argv
if features:
    work = Path("/tmp/claude-1000/r26e")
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

if rect or arch:
    # Include the low-count class/part combinations missing from the original
    # targets. Also exercise both materials for clipped spandrels and gaps.
    for i in range(3):
        for label, source, kind in (("shopPlain", "shopDoor", "shop"),
                                    ("balconyPaint", "painted", "balcony_door"),
                                    ("balconyTrim", "defaults", "balcony_door"),
                                    ("balconyJack", "mullions", "balcony_door"),
                                    ("shopDoorFrame", "shop", "shop_door")):
            b = clone(cases[f"{source}-{i}"])
            b["layout"]["walls"][0]["elements"][0]["type"] = kind
            cases[f"{label}-{i}"] = b
        for label, source in (("gapZone", "gable"), ("gapSpan", "gable"), ("fillZone", "paintedArch"),
                              ("fillSpan", "paintedArch")):
            b = clone(cases[f"{source}-{i}"])
            b["layout"]["walls"][0]["spans"] = clone(cases[f"zones-{i}"]["layout"]["walls"][0]["spans"])
            if label.endswith("Zone"):
                b["layout"]["wall_zones"] = clone(cases[f"painted-{i}"]["layout"]["wall_zones"])
            cases[f"{label}-{i}"] = b
        # Fells does not distinguish core hypot from a direct sqrt on jack arches.
        b = clone(cases[f"mullions-{i}"])
        height = (101, 102, 106)[i]
        b["layout"]["walls"][0]["elements"][0]["lintel"].update(h=height/1000, splay=0.06)
        cases[f"jack-{height}"] = b

if arch:
    for i in range(3):
        def variant(label, source):
            b = clone(cases[f"{source}-{i}"])
            cases[f"{label}-{i}"] = b
            return b["layout"]["walls"][0]["elements"][0]

        crown = cases[f"archHigh-{i}"]["layout"]["walls"][0]["elements"][0]["arch"]
        variant("archTop", "archHigh").update(u=[0, .86], v=[.2, 3])
        variant("archedPaint", "paintedArch")["type"] = "balcony_door"
        e = variant("archedBalcony", "archBar")
        e.update(type="balcony_door", arch=clone(crown))
        e["frame"].update(sides=False)
        variant("archedTrim", "archDoor")["arch"]["trim"] = clone(crown["trim"])
        e = variant("archedSurround", "pediment")
        e["arch"] = clone(crown)
        e["arch"]["key"]["h"] = .3
        e = variant("portalEmpty", "portal")
        e["frame"].update(mullions=[], transoms=[])
        e["arch"]["key"] = clone(crown["key"])
        e = variant("portalEdge", "portal")
        e["frame"].update(mullions=[1.05, 2.95], transoms=[1.5, 1.9999])
        e["ring"]["n"] = 7 + 2*i
        e = variant("roundPlain", "roundHood")
        e["hood"]["oculus"] = None

if proj:
    from beamng import facade_tex
    from types import SimpleNamespace

    def generated(i, material=None):
        # Real placement and emission with a synthetic empty surroundings model.
        b = clone(cases[f"box1-{i}"])
        s = b["segs"][0]
        s["src"] = [16+i if j % 3 == 2 and x > 0 else x for j, x in enumerate(s["src"])]
        seg = facade.Segment(s["n"], s["d"], s["src"])
        gen = facade.Facades.__new__(facade.Facades)
        gen.ground = None
        gen.guard = SimpleNamespace(hits=lambda x: False)
        gen._mass_top = lambda x: np.zeros(len(x))
        gen.report = {"skipped": {}}
        config = dict(F=facade.FAMILIES["modern"], z0=0, rail="glass", bal_shape="round",
                      frame="white", glass=["sky2"], wall="brick_brown", s=3)
        if material is None:
            e = gen._layout_balcony(seg, 2, 3+i*.1, 4, config)
        else:
            config["oriel"] = dict(floors=[1, 2, 3], bays="first", width_bays=1, depth=.6+i*.1,
                                   shape="canted", material=material)
            e, = gen._layout_oriels(seg, 1, 4, [(k, k*3, k*3+3) for k in (1, 2, 3)], config)
            assert len(e["windows"]) == 3
        assert e
        b["layout"]["walls"][0]["elements"] = [e]
        return b

    for i in range(3):
        cases[f"genGlass-{i}"] = generated(i)
        cases[f"genOriel-{i}"] = generated(i, "brick_brown")
        e = variant("slabDefault", "slab")
        del e["kind"], e["shape"]
        variant("roundFrench", "french").update(shape="round", rail_h=.93)
        # The inset rail collapses. The slab and rail edge lists differ in length.
        variant("flatRail", "round").update(u=[0, .06], depth=.03, v=[0, 1+i])
        for shape in ("canted", "round"):
            variant(shape+"3", "box3").update(shape=shape)
        variant("equalSill", "box2").update(windows=[[.1, 1.8], [.1, .8]])
        variant("edgeBox", "box1").update(depth=.7, u=[0, 2+i*.1])
        variant("shortBox", "box1").update(u=[1, 1.6])
        variant("tinyRound", "round1").update(u=[1, 1.2], depth=.1+.01*i)
        variant("shortCanted", "canted1").update(u=[1, 2.45])
        variant("thin", "dentils").update(u=[0, .2], brackets=dict(width=.3, spacing=1))
        variant("equal", "dentils").update(u=[0, .3], brackets=dict(width=.3, spacing=1))
        variant("noGap", "dentils").update(v=[2, 2.2], brackets=dict(width=.3, spacing=.25))
        variant("brTie", "dentils").update(u=[0, 1.5], brackets=dict(width=.25, spacing=.5))
    for j, material in enumerate(sorted(facade_tex.WALL_TYPES)):
        b = clone(cases["box1-0"])
        b["layout"]["walls"][0]["elements"][0]["material"] = material
        cases[f"repeat-{j}"] = b
    assert len(facade_tex.WALL_TYPES) == 20

write("valid", list(cases.values()))
(work / "families.json").write_text(json.dumps(list(cases)))
write("probe", [cases["soups-0"], dict(cases["soups-0"], mats={})])
# Independent owners with one shared material, one triangle each.
owners = []
for offset, end in ((80, 100.123), (0, 1), (40, 60.123)):
    layout = dict(cases["soups-0"]["layout"], walls=[])
    owners.append(dict(layout=layout, segs=[], restWall=[offset, 0, 0, end, 0, 0, end, 0, 1]))
write("owners", owners)
if features:
    write("removed", owners[1:])
    for label, keys in (("valid", range(len(cases))), ("owners", range(3)), ("removed", [1, 2])):
        ids = [["building", "synthetic", f"key-{i}"] for i in keys]
        (work / f"{label}.ids").write_bytes(records.encode_records(ids))
    retained = records.decode_records((work / "removed.ids").read_bytes())
    (work / "blank.ids").write_bytes(records.encode_records([["building", "", ""]] + retained))
    (work / "wrong.ids").write_bytes(records.encode_records([["road", "test", "x"]] + retained))
if "--integrated" in sys.argv:
    write("zones", [cases["zones-0"]])
    write("zero", [], validate=False)
    write("silent", [dict(layout=owners[0]["layout"], segs=[])], validate=False)
    bad = records.decode_records((work / "valid.fm").read_bytes())
    bad["lib"]["uv_scale"] = None
    (work / "scale.badfm").write_bytes(records.encode_records(bad))
# Coincident candidates and a rejected opening on the shorter first segment.
overlap = clone(cases["foreign-0"])
overlap["layout"]["walls"][1]["plane"]["d"] = 0
overlap["segs"][1]["src"] = cases["soups-0"]["segs"][0]["src"]
empty = clone(cases["soups-0"])
empty["segs"][0]["src"] = []
gap = clone(cases["soups-0"])
tri = gap["segs"][0]["src"]
gap["segs"][0]["src"] = [*tri, *[x+4.0005 if j % 3 == 0 else x for j, x in enumerate(tri)]]
hostile = [overlap, empty, gap, dict(cases["soups-0"], mats={"brick_brown": ""}, roof="")]
if rect or arch:
    for base, path, value in (("defaults", ["sill"], {}), ("defaults", ["frame", "transom"], 0),
                              ("defaults", ["frame", "sides"], None), ("band", ["faces"], "rf")):
        b = clone(cases[base+"-0"])
        e = b["layout"]["walls"][0]["elements"][0]
        for key in path[:-1]:
            e = e[key]
        e[path[-1]] = value
        hostile.append(b)
if arch:
    for field in ("transom", "sides"):
        b = clone(cases["archLow-0"])
        b["layout"]["walls"][0]["elements"][0]["frame"][field] = 0 if field == "transom" else None
        hostile.append(b)
if proj:
    b = clone(cases["tie-0"])
    b["layout"]["walls"][0]["elements"][0].update(u=[1, 1], spacing=0)
    hostile.append(b)
    for base, spacing in (("thin", -1e-5), ("thin", -0.), ("thin", 0.), ("equal", 0.)):
        b = clone(cases[base+"-0"])
        b["layout"]["walls"][0]["elements"][0]["brackets"]["spacing"] = spacing
        hostile.append(b)
    for j, b in enumerate(hostile[-4:]):
        write(f"guard{j}", [b], validate=False, quantum=100)
    b = clone(cases["box1-0"])
    del b["layout"]["walls"][0]["elements"][0]["windows"]
    hostile.append(b)
write("hostile", hostile, validate=False, quantum=100)
# Always precede a fault with a building that has already emitted successfully.
parents = [cases[k+"-0"] for k in ("soups", "paintedArch", "noCandidate", "zones")]
if rect or arch:
    parents.extend(cases[k+"-0"] for k in ("band", "steps", "defaults", "louvred"))
if arch:
    parents.extend(cases[k+"-0"] for k in ("portal", "pediment", "archBar", "column"))
if proj:
    parents.extend(cases[k+"-0"] for k in ("tie", "round", "box2", "dentils"))
write("parents", parents)
faults = {}


def fault(label, code, i, path, replacement=...):
    rows = clone(parents)
    target = rows[i]["layout"]
    for k in path[:-1]:
        target = target[k]
    if replacement is ...:
        del target[path[-1]]
    else:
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
if rect or arch:
    fault("missing-depth", 411, 4, el+["depth"])
    fault("fractional-steps", 411, 5, el+["steps"], 2.5)
    fault("too-many-steps", 412, 5, el+["steps"], 4097)
    fault("bad-faces", 411, 4, el+["faces"], None)
    fault("bad-cell", 410, 6, el+["glass"], "missing")
    fault("reserved-cell", 411, 6, el+["glass"], "constructor")
    fault("null-width", 411, 6, el+["frame", "width"], None)
    fault("louvre-limit", 412, 7, el+["v"], [0, 1200])
if arch:
    fault("portal-arch", 411, 8, el+["arch"])
    fault("surround-ped", 411, 9, el+["surround", "ped"])
    fault("portal-rise", 409, 8, el+["arch", "rise"], 0)
    fault("portal-bars", 411, 8, el+["frame", "transoms"], None)
    fault("portal-width", 411, 8, el+["frame", "width"])
    fault("fractional-ring", 411, 8, el+["ring", "n"], 5.5)
    fault("ring-limit", 412, 8, el+["ring", "n"], 4097)
    fault("ring-cell", 410, 8, el+["ring", "material"], "missing")
    fault("frame-depth", 411, 10, el+["frame", "depth"], None)
    fault("column-cap", 411, 11, el+["cap"])
if proj:
    fault("baluster-zero", 412, 12, el+["spacing"], 0)
    fault("baluster-spacing", 411, 12, el+["spacing"])
    fault("rail-height", 411, 13, el+["rail_h"], None)
    fault("rail-cell", 410, 13, el+["rail"], "missing")
    fault("window-pair", 411, 14, el+["windows", 1], [0])
    fault("window-list", 411, 14, el+["windows"], None)
    fault("oriel-glass", 410, 14, el+["glass"], "missing")
    fault("oriel-reserved", 411, 14, el+["material"], "constructor")
    fault("bracket-zero", 412, 15, el+["brackets", "spacing"], 0)
    fault("bracket-width", 411, 15, el+["brackets", "width"])
    fault("frieze-cell", 410, 15, el+["frieze"], "missing")
    missing = sorted(set(facade_tex.ALL_WALLS) - set(facade_tex.WALL_TYPES))
    assert len(missing) == 15
    for j, material in enumerate(missing):
        label = f"oriel-table-{j}"
        fault(label, 407, 14, el+["material"], material)
        layout = records.decode_records((work / (label+".bad")).read_bytes())["layouts"][14]
        facade.check_layout(layout)
        assert layout["walls"][0]["elements"][0]["material"] == material
        try:
            generated(0, material)
        except KeyError as exc:
            assert exc.args == (material,)
        else:
            raise AssertionError("unexpected oriel emission")
    print("LOCAL-MEASURED oriel table difference: admission and wire pass, placement emission KeyError", len(missing))
(work / "faults.json").write_text(json.dumps(faults))

# Independently check every added input with the full Python emitter and the
# unfiltered facade_check command. Original 153 have R2-5a truth evidence.

truth, arrays = [], {k: [] for k in ("in", "outP", "outN", "outUV", "outT")}
for item in list(cases.values())[153:]:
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
assert len(truth) == (140 if proj else 72 if arch else 48 if rect else 18)
for k, nums in arrays.items():
    ext, dtype = (".u32", "<u4") if k == "outT" else (".f64", "<f8")
    np.asarray(nums, dtype).tofile(work / (k + ext))
(work / "truth.json").write_text(json.dumps(dict(buildings=truth, stone_repeat=[1, 1])))
