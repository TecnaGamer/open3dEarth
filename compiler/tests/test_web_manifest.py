"""C-3a. Exercise the written site, with real objects and no source frame map."""
from copy import deepcopy
import hashlib
import json

import pytest

from compiler.tests.test_city_format2 import TURN, add_facade, city, facade, read_site
from compiler.web import scan


def framed(tmp_path):
    rec, _ = facade(tmp_path, 1)
    rec.update(frame=TURN, bbox_gl=[170, 2, -16, 170, 7, -12])
    add_facade(tmp_path, "se", 1, rec)


def test_placement_refusals(city, tmp_path):
    framed(tmp_path)
    city(instr_format=2)
    site = tmp_path / "site"
    base, original = read_site(site)
    accepted = []
    for field in ("bbox", "child", "origin", "fac_origin", "frame", "err", "root",
                  "remove", "skip", "bake", "views", "requires", "format", "axes"):
        index = deepcopy(original)
        nodes = index["nodes"]
        tile = next(n for n in nodes if "fac" in n)
        roots = [n for n in nodes if n["lvl"] == 0]
        if field == "bbox":
            tile["bbox"][0] -= .01
        elif field == "child":
            roots[0]["children"].append(roots[1]["children"].pop())
        elif field == "origin":
            tile["geo"]["origin"][0] += 512
        elif field == "fac_origin":
            tile["fac"]["origin"][0] += 512
        elif field == "frame":
            tile["fac"]["frame"][12] += 1
        elif field == "err":
            tile["err"] += 1
        elif field == "root":
            tile["obj"]["root"] = "0" * 64
        elif field == "remove":
            nodes.remove(tile)
        elif field == "skip":
            parent = next(n for n in nodes if tile["id"] in n["children"])
            parent["children"].remove(tile["id"])
            roots[1]["children"].append(tile["id"])
        elif field == "bake":
            tile["obj"]["bake"]["fits"] = not tile["obj"]["bake"]["fits"]
        elif field == "views":
            index["views"][0]["eye"][0] += 1
        elif field == "requires":
            index["requires"].pop()
        elif field == "format":
            index["objects"]["format"] = 1
        elif field == "axes":
            index["axes"] += " changed"
        assert index != original
        (base / "index.json").write_text(json.dumps(index))
        try:
            scan.scan_site(site, None, None)
        except scan.ScanError:
            continue
        accepted.append(field)
    assert accepted == []


def test_stale_pointer(city, tmp_path):
    city(instr_format=2)
    site = tmp_path / "site"
    base, index = read_site(site)
    latest = base.parent / "latest.json"
    latest.write_text(json.dumps(dict(build=base.name, manifest_sha256=base.name + "0"*48)))
    with pytest.raises(scan.ScanError):
        scan.scan_site(site, None, None)


def test_repeat(city, tmp_path):
    framed(tmp_path)
    for name in ("first", "second"):
        result = city(name, instr_format=2)
        base, index = read_site(tmp_path / name)
        pointer = json.loads((base.parent / "latest.json").read_bytes())
        assert pointer["manifest_sha256"][:16] == result["build"] == base.name == index["build"]
        from compiler.web.manifest import canonical
        data = canonical(index)
        assert hashlib.sha256(data).hexdigest() == pointer["manifest_sha256"]
        assert all(n["obj"]["sha256"] == hashlib.sha256((base / n["obj"]["file"]).read_bytes()).hexdigest()
                   for n in index["nodes"])
        if name == "first":
            first = data
        else:
            assert first == data


def test_canonical_profile():
    from compiler.web.manifest import canonical, loads
    values = [True, False, None, 2.0, -0.0, 5e-324, 1e-7, 1e-6, -.0000123,
              1.0000000000000002, 9007199254740991]
    mixed = {"\ue000": "e\u0301", "😀": "é", "b": {"build": 2},
             "a": values, "build": "derived"}
    expected = ('{"a":[true,false,null,2,0,5e-324,1e-7,0.000001,-0.0000123,'
                '1.0000000000000002,9007199254740991],"b":{"build":2},"😀":"é","\ue000":"e\u0301"}')
    assert canonical(mixed) == expected.encode()
    assert canonical(dict(reversed(list(mixed.items())))) == expected.encode()
    assert canonical(loads(json.dumps(mixed, ensure_ascii=True).encode())) == expected.encode()
    assert canonical(dict(mixed, build="xxx")) == expected.encode()
    assert canonical(dict(mixed, b={"build": 3})) != expected.encode()
    assert canonical({"x": "é"}) != canonical({"x": "e\u0301"})
    assert canonical({"x": -0.0}) == canonical({"x": 0}) != canonical({"x": False})
    assert canonical(loads(b'{"x":1.000e+00}')) == b'{"x":1}'
    assert canonical({"x": '\n\x00"\\'}) == br'{"x":"\n\u0000\"\\"}'
    for bad in (float("nan"), float("inf"), -float("inf"), 2**53, -2**53, "\ud800", {1: "x"}):
        with pytest.raises(ValueError):
            canonical({"invalid": bad})
    with pytest.raises(ValueError):
        loads(br'{"x":{"a":1,"\u0061":2}}')


def test_binds_every_leaf(city, tmp_path):
    from compiler.web.manifest import canonical
    framed(tmp_path)
    city(instr_format=2)
    _, index = read_site(tmp_path / "site")
    expected = canonical(index)

    def walk(tree):
        for k in list(tree) if isinstance(tree, dict) else range(len(tree)):
            v = tree[k]
            if tree is index and k == "build":
                continue
            if v and isinstance(v, (dict, list)):
                walk(v)
            else:
                tree[k] = "mutation" if v is None else None
                assert canonical(index) != expected, k
                tree[k] = v

    walk(index)
    assert canonical(index) == expected


def test_bad_pins_and_dependencies(city, tmp_path):
    from compiler.web.manifest import pointer
    city(instr_format=2)
    site = tmp_path / "site"
    base, index = read_site(site)
    latest = base.parent / "latest.json"
    ip = base / "index.json"
    lib = base / "materials.json"
    pin = latest.read_bytes()
    latest.unlink()
    with pytest.raises(scan.ScanError):
        scan.scan_site(site, None, None)
    for data in [b"{", b"{}", b"null", b'{"build":"other",' + pin[1:],
                 json.dumps({"build": base.name}).encode(),
                 json.dumps(dict(pointer(index), build="0"*16)).encode()]:
        latest.write_bytes(data)
        with pytest.raises(scan.ScanError):
            scan.scan_site(site, None, None)
    latest.write_bytes(pin)
    original = ip.read_bytes()
    for data in [b"{", b'{"version":2,' + original[1:], json.dumps(dict(index, build="x")).encode(),
                 json.dumps(dict(index, area="other")).encode(), json.dumps(dict(index, version=2)).encode()]:
        ip.write_bytes(data)
        with pytest.raises(scan.ScanError):
            scan.scan_site(site, None, None)
    ip.write_text(json.dumps(index, sort_keys=True, indent=2))
    scan.scan_site(site, None, None)
    moved = base.rename(base.parent / ("0"*16))
    with pytest.raises(scan.ScanError):
        scan.scan_site(site, None, None)
    moved.rename(base)
    lib.write_bytes(lib.read_bytes() + b" ")
    with pytest.raises(scan.ScanError):
        scan.scan_site(site, None, None)


def test_resigned_invalid(city, tmp_path):
    from compiler.web.manifest import pointer
    city(instr_format=2)
    site = tmp_path / "site"
    base, original = read_site(site)
    for kind in ("hierarchy", "obj", "missing", "swap"):
        index = deepcopy(original)
        a, b = index["nodes"][:2]
        if kind == "hierarchy":
            a["children"], b["children"] = b["children"], a["children"]
        elif kind == "obj":
            a["obj"]["sha256"] = "0" * 64
        elif kind == "missing":
            del a["obj"]["sha256"]
        else:
            a["obj"], b["obj"] = b["obj"], a["obj"]
        pin = pointer(index)
        index["build"] = pin["build"]
        base = base.rename(base.parent / pin["build"])
        (base / "index.json").write_text(json.dumps(index))
        (base.parent / "latest.json").write_text(json.dumps(pin))
        with pytest.raises(scan.ScanError, match="hierarchy|stored object digest|keyed"):
            scan.scan_site(site, None, None)


def test_pointer_last_and_race(city, tmp_path, monkeypatch):
    from compiler.web import build
    writes = []
    original_write = build._write

    def record(path, data):
        writes.append(path.name)
        return original_write(path, data)

    monkeypatch.setattr(build, "_write", record)
    city(instr_format=2)
    assert writes[-1] == "latest.json"
    site = tmp_path / "site"
    base, _ = read_site(site)
    latest = base.parent / "latest.json"
    original = scan.scan_objects

    def change(*args, **kwargs):
        result = original(*args, **kwargs)
        latest.write_text("{}")
        return result

    monkeypatch.setattr(scan, "scan_objects", change)
    with pytest.raises(scan.ScanError, match="changed during scan"):
        scan.scan_site(site, None, None)


def test_plan_identity_and_stale_index(city, tmp_path):
    from compiler.tests.test_city_format2 import NAMES, files
    from compiler.web import stream
    work = tmp_path / "work"
    jobs = {name: dict(order=i, state="done", sha256=hashlib.sha256((work / (name+".o3cs")).read_bytes()).hexdigest())
            for i, name in enumerate(NAMES)}
    table = work / "jobs.json"
    for label in ("a", "b"):
        table.write_text(json.dumps(dict(plan=label*64, jobs=jobs)))
        city(label, instr_format=2)
    a, first = read_site(tmp_path / "a")
    b, second = read_site(tmp_path / "b")
    assert first["manifest"]["store_plan_sha256"] != second["manifest"]["store_plan_sha256"]
    assert a.name != b.name and files(a / "o") == files(b / "o")
    first["build"] = b.name
    (b / "index.json").write_text(json.dumps(first))
    with pytest.raises(scan.ScanError):
        scan.scan_site(tmp_path / "b", None, None)
    table.write_text(json.dumps(dict(jobs=jobs)))
    with pytest.raises(stream.StitchError, match="plan"):
        city("incomplete", instr_format=2)


def test_working_pointer_cannot_be_downgraded(city, tmp_path):
    import shutil
    city(instr_format=2)
    site = tmp_path / "site"
    base, index = read_site(site)
    # Even losing every format-2 marker in the index cannot bypass the pointer.
    shutil.rmtree(base / "o")
    (base / "index.json").write_text(json.dumps(dict(nodes=[], views=[])))
    with pytest.raises(scan.ScanError):
        scan.scan_site(site, None, None)


def test_single_region_mixed_pack_and_replacement(city, tmp_path):
    """Only L1 is switched to objects. L0 still has a GLB and a pack."""
    import numpy as np
    from compiler.tests.test_city_format2 import TRIS, UV, files, sections
    from compiler.web import build, geoms, stitch_cache, objects5
    from compiler.web.zone import Zone

    site = tmp_path / "district"
    points = np.column_stack([96 * UV, np.ones(4)])
    rel = dict(materials={"asphalt": {"color": [.3] * 3}}, features=[("road", "asphalt", points, TRIS)])
    doc = sections("sw", [])["meta"]["attribution"]

    def district(frame):
        return build.assemble(rel, [], {}, tmp_path, Zone(None), None, doc, None,
                              lambda *_: [dict(eye=[0, 0, 1], target=[0, 0, 0])],
                              site, tmp_path, "test", "Test", log=lambda *_: None,
                              geoms=geoms.Plan("L1", fmt=2), frame="sha256:" + frame*64, crs_epsg=6347)

    old = district("a")
    intact = files(site)
    with stitch_cache.publisher(site):
        with pytest.raises(objects5.ObjectError, match="owns"):
            district("b")
    assert files(site) == intact
    new = district("b")
    assert new["build"] != old["build"]
    base, index = read_site(site)
    n = next(n for n in index["nodes"] if "file" in n)
    tile = base / n["file"]
    stored = tile.read_bytes()
    assert n["sha256"] == hashlib.sha256(stored).hexdigest()
    assert stored == (base / n["pack"]).read_bytes()[n["off"]:n["off"]+n["len"]]
    tile.write_bytes(stored + b"x")  # zlib ignores trailing bytes
    with pytest.raises(scan.ScanError, match="GLB digest"):
        scan.scan_site(site, None, None)
