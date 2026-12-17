"""C-1b/c. Real stores, both stitch paths, and independent checks on the served bytes."""
import hashlib
import json
import os
import zlib

import numpy as np
import pytest
from PIL import Image

from compiler.instr import container, geom2, geom_l0
from compiler.web import build, facades, gltf, objects5, scan, store, stream
from compiler.web.zone import Zone

NAMES = ["sw", "se", "nw", "ne"]
TRIS = np.array([[0, 1, 2], [0, 2, 3]])
UV = np.array([[0., 0.], [1., 0.], [1., 1.], [0., 1.]])


def sections(name, rectangles):
    # Adjacent road pieces use the same adapter asset. A piece is owned by
    # centroid and can overhang its tile. L1 and L0 combine several owners.
    features, l2 = [], {}
    for x, y, width in rectangles:
        p = np.column_stack((UV * [width, 32] + [x, y], np.full(4, 1.5)))
        if name == "nw":
            # A quarter-turn into the site frame. The store holds converted
            # positions, as chunks.convert does, never a second transform.
            from compiler.web import chunks
            xy = np.array([[0., 32.], [0., 0.], [32., 0.], [32., 32.]])
            local = np.column_stack([xy[:, 0], np.full(4, 1.5), -xy[:, 1]])
            pose = np.array([[0, 0, 1, 128], [0, 1, 0, 0], [-1, 0, 0, -128], [0, 0, 0, 1]])
            gl = chunks._apply_frame(pose.T.ravel(), local)
            p = gl[:, [0, 2, 1]] * [1, -1, 1]
        features.append(("road", "asphalt", p, TRIS))
        key = ((x + width // 2) // 128, y // 128)
        l2.setdefault(key, []).append(("road_surface", p, np.tile([0., 0., 1.], (4, 1)), UV, TRIS.ravel()))
    if name == "se":
        roof = np.column_stack((UV * 8 + [168, 8], np.full(4, 9.)))
        features.append(("building", "building", roof, TRIS))
    doc = dict(mandatory_attribution=[], required_notices=[], modification_notice="Test", terms={},
               assets=[], fact_credits=[], courtesy_attribution=[], distribution_status="test")
    palette = {k: {"color": [.3] * 3} for k in ("asphalt", "building")}
    asset = {"Stages": [{"baseColorMap": "road.png"}]}
    return stream.sections_from_owned(dict(chunk=name, features=features, l2=l2, attribution=doc,
                                           materials=palette, amats={"road_surface": asset}))


def make_run(work):
    work.mkdir()
    (work / "texcache").mkdir()
    Image.new("RGB", (4, 4), (95, 101, 85)).save(work / "texcache/road.png")
    (work / "run.json").write_text(json.dumps({"grid": [2, 2], "chunks": [{"name": n} for n in NAMES]}))
    for n, rect in zip(NAMES, [[(-32, 0, 32), (96, 0, 32)], [(128, 0, 32), (512, 0, 32)],
                               [(96, 128, 32)], []]):
        store.write_store(work / (n + ".o3cs"), sections(n, rect))


@pytest.fixture
def city(tmp_path, monkeypatch):
    work = tmp_path / "work"
    make_run(work)
    if "O3E_READER_WASM" not in os.environ and not (facades.JS / "o3e_reader.wasm").is_file():
        # The synthetic shell needs a pinned file. It never executes the WASM reader.
        module = tmp_path / "empty.wasm"
        module.write_bytes(bytes.fromhex("0061736d01000000"))
        monkeypatch.setenv("O3E_READER_WASM", str(module))
    monkeypatch.setattr(Zone, "load", lambda *args: (Zone(None), None))
    for file in build.THREE_FILES.values():
        path = tmp_path / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"fixture")
    region = build.REPO / "compiler/real/regions/fellspoint_place3_cv9r.json"

    def stitch(dest="site", **kw):
        return stream.stitch_streamed(work, region, tmp_path / dest, None, tmp_path, tmp_path,
                                      area="test", log=lambda *_: None, **kw)
    return stitch


def read_site(site):
    root = site / "tiles/test"
    base = root / json.loads((root / "latest.json").read_bytes())["build"]
    return base, json.loads((base / "index.json").read_bytes())


def files(path):
    return {p.relative_to(path): p.read_bytes() for p in path.rglob("*") if p.is_file()}


def test_stitch(city, tmp_path):
    r = city(instr_format=2)
    base, index = read_site(tmp_path / "site")
    assert r["build"] == index["build"] == base.name
    assert r["packs"] == r["scan"]["pack_tiles"] == 0
    assert index["requires"] == [objects5.REQUIRES]
    assert not any((base / d).exists() for d in ("g", "f", "t", "packs"))
    assert index["roots"] == ["0_-1_0", "0_0_0"]
    assert r["tiles"] == {0: 2, 1: 3, 2: 5}
    assert r["scan"]["tile_objects"] == 10
    assert r["textures"] == 1
    assert not list(base.rglob("*.glbz")) and not list(base.rglob("*.o3p"))
    assert {p.name for p in (base / "o").iterdir()} == {n["id"] + objects5.SUFFIX for n in index["nodes"]}
    city("again", instr_format=2, chunk_names=NAMES[::-1])
    assert files(tmp_path / "site") == files(tmp_path / "again")


@pytest.mark.parametrize("bad", [[], NAMES[:-1], NAMES + ["se"]])
def test_incomplete_selection(city, bad):
    with pytest.raises(stream.StitchError):
        city(instr_format=2, chunk_names=bad)


def test_pavilion_has_its_own_generator():
    from compiler.web import chunks
    owned = {"walls": (0, 0), "hall": (1, 0)}
    report = {"walls_rung": {"walls": "generated", "hall": "pavilion"}}
    assert chunks.facade_owners(owned, report, {"walls": None}, [{}, {}], {}) == {"walls": (0, 0)}
    for bad in (set(), set(owned)):
        with pytest.raises(chunks.ChunkError):
            chunks.facade_owners(owned, report, dict.fromkeys(bad), [{}, {}], {})


def test_same_frame_is_exact():
    from compiler.web import chunks
    path = build.REPO / "compiler/real/regions/fellspoint_place3_cv9r.json"
    _, frame = chunks.region_frame(json.loads(path.read_bytes()))
    matrix, offset = chunks.frame_map(frame, frame)
    assert np.array_equal(matrix, np.eye(3)) and not offset.any()


def unpack(base, node, tmp_path):
    dst = tmp_path / "raw.o3i"
    obj = node["obj"]
    src = base / obj["file"]
    facades.brotli([(src, dst)], "decompress")
    assert (src.stat().st_size, dst.stat().st_size) == (obj["bytes"], obj["raw"])
    doc = container.read(dst.read_bytes(), frozenset(objects5.ALLOWED_TYPES))
    assert doc["root"].hex() == obj["root"]
    for c in doc["chunks"]:
        assert f"{c['level']}_{c['x']}_{c['y']}" == node["id"]
    return {c["type"]: c["payload"] for c in doc["chunks"]}


def test_geometry_against_packed_path(city, tmp_path):
    city("legacy")
    old, glb_index = read_site(tmp_path / "legacy")
    city(instr_format=2)
    base, index = read_site(tmp_path / "site")
    nodes = {n["id"]: n for n in index["nodes"]}
    assert len(nodes) == len(index["nodes"]) == len(glb_index["nodes"])
    expected = {nid: [] for nid in nodes}
    for child in sorted(nodes):
        level, cx, cy = map(int, child.split("_"))
        if level:
            expected[f"{level-1}_{cx//4}_{cy//4}"].append(child)
    for ref in glb_index["nodes"]:
        n = nodes[ref["id"]]
        lv, x, y = map(int, n["id"].split("_"))
        assert n["lvl"] == lv and n["err"] == build.ERR[lv]
        assert n["children"] == expected[n["id"]]
        assert n["bbox"] == ref["bbox"]
        assert not ({"file", "pack", "off", "len"} & set(n)) and n["bytes"] == n["raw"] == 0
        assert n["obj"]["file"] == "o/" + n["id"] + objects5.SUFFIX
        assert n["geo"]["origin"] == [x * 128 * 4 ** (2-lv), y * 128 * 4 ** (2-lv), 0]
        parts = unpack(base, n, tmp_path)
        if n["id"] == "0_0_0":
            assert set(parts) == {b"HGRD", b"GEO2", b"GMAT"}
        if n["id"] == "0_-1_0":
            assert set(parts) == {b"HGRD"}
        meshes = {}
        if b"GEO2" in parts:
            q, scale, decoded = geom2.decode_tile(parts[b"GEO2"])
            assert q == 1000 and scale == 10000
            for mat, (p, nr, uv, t) in zip(json.loads(parts[b"GMAT"]), decoded, strict=True):
                if lv == 2:
                    assert np.array_equal(uv, UV * scale)
                    assert np.array_equal(nr, np.tile([0, 0, 127], (4, 1)))
                else:
                    assert nr is uv is None
                meshes[mat] = p[t]
        if b"HGRD" in parts:
            assert lv == 0
            meshes.update({mat: p[t] for mat, p, t in geom_l0.expand(parts[b"HGRD"])})
        raw = zlib.decompress((old / ref["file"]).read_bytes())
        prims = gltf.read_tile(raw)
        assert sorted(meshes) == sorted(m for m, _, _ in prims)
        step = max(gltf.split(raw)[1]["nodes"][0]["scale"])
        for mat, p, t in prims:
            pos = meshes[mat] / 1000 + n["geo"]["origin"]
            gl = pos[:, :, [0, 2, 1]] * [1, 1, -1]
            assert gl.shape == p[t].shape
            np.testing.assert_allclose(gl, p[t], rtol=0, atol=.002 if lv == 2 else step / 2 + .0005)


def facade(tmp_path, x=0, defect=None):
    from shapely.geometry import Point
    from compiler.instr import facade_file
    a = 128 * x
    wall = dict(plane=dict(n=[0., -1.], d=-4.), u=[a, a+4], elements=[])
    layout = dict(kind="o3e-facade-layout@1", wall_material="brick_brown", floors=dict(z0=0.), walls=[wall])
    points = np.array([[a, 4, 0], [a+4, 4, 0], [a+4, 4, 5], [a, 4, 5]], float)
    b = dict(fid="test", layout=layout, segs=[points[TRIS]], rest_wall=[], rest_roof=[],
             mats={"brick_brown": "brick"})
    rows = facade_file.build_chunks([b], {"test": Point(a+2, 4)}, dict(stone_repeat=[1, 1], uv_scale={}),
                                    {"test": ["building", "test", "one"]}, codec=0)
    if defect == "key":
        rows[0]["x"] += 1
    if defect == "v1":
        rows.append(dict(type=b"GEOM", level=2, x=x, y=0, payload=b"legacy"))
    buf = container.write(rows)
    raw = tmp_path / "fac.o3i"
    br = tmp_path / "fac.o3i.br"
    raw.write_bytes(buf)
    facades.brotli([(raw, br)], "compress")
    data = br.read_bytes()
    rec = dict(file=f"2_{x}_0.o3i.br", data=data, bytes=len(data), raw=len(buf),
               sha256=hashlib.sha256(data).hexdigest(), origin=[a, 0, 0], bbox_gl=[a, 0, -4, a+4, 5, -4],
               gpu_bytes=128, root=container.read_table(buf, frozenset(c["type"] for c in rows))["root"].hex())
    if defect == "nonrigid":
        rec["frame"] = np.diag([1, 2, 1, 1]).ravel().tolist()
    return rec, next(c["payload"] for c in rows if c["type"] == b"IDS ")


def add_facade(tmp_path, name, x, record):
    path = tmp_path / "work" / (name + ".o3cs")
    st = store.Store(path)
    secs = {key: st.get(key) for key in st.names()}
    meta = secs["meta"]
    meta["fac_keys"].append([x, 0])
    meta["facade_mats"] = meta["facade_used"] = ["brick"]
    meta["amats"]["brick"] = {"Stages": [{}]}
    secs[f"fac/{x}_0"] = record
    store.write_store(path, secs)


def test_facade_only_and_mixed(city, tmp_path):
    for x in (0, 2):
        rec, ids = facade(tmp_path, x)
        add_facade(tmp_path, "sw" if not x else "se", x, rec)
    result = city(instr_format=2)
    assert result["scan"]["tile_facade_parts"] == 2
    base, index = read_site(tmp_path / "site")
    nodes = {n["id"]: n for n in index["nodes"]}
    for x in (0, 2):
        node = nodes[f"2_{x}_0"]
        assert node["fac"] == {"origin": [128*x, 0, 0], "gpu": 128}
        assert node["obj"]["bake"] == {"fits": False, "layout": 0}
        parts = unpack(base, node, tmp_path)
        assert parts[b"IDS "] == ids
        assert ("geo" in node) == (b"GEO2" in parts) == (x == 0)
    assert nodes["2_0_0"]["bbox"] == [0, 0, -32, 128, 5, 0]
    assert nodes["2_2_0"]["bbox"] == rec["bbox_gl"]
    assert "2_2_0" in nodes["1_0_0"]["children"]


# Chunk-local glTF (x, y, z) -> site (z + 174, y + 2, 116 - x).
TURN = [0, 0, -1, 0, 0, 1, 0, 0, 1, 0, 0, 0, 174, 2, 116, 1]


def test_rotated_chunk(city, tmp_path, monkeypatch):
    from compiler.instr import records, shell
    from compiler.web import diskbudget

    rec, ids = facade(tmp_path, 1)
    rec.update(frame=TURN, bbox_gl=[170, 2, -16, 170, 7, -12])
    add_facade(tmp_path, "se", 1, rec)
    other, _ = facade(tmp_path, 0)
    add_facade(tmp_path, "sw", 0, other)
    result = city(instr_format=2)
    base, index = read_site(tmp_path / "site")
    assert result["facades"]["frames"] is True and result["scan"]["tile_facade_parts"] == 2
    assert index["requires"] == ["o3e-tile-o3i@2", "o3e-facade-frame@1"]
    nodes = {n["id"]: n for n in index["nodes"]}
    node = nodes["2_1_0"]
    assert node["fac"] == {"origin": [128, 0, 0], "gpu": 128, "frame": TURN}
    assert "frame" not in node["geo"] and "frame" not in nodes["2_0_0"]["fac"]
    assert node["bbox"] == [128, 1.5, -32, 170, 7, 0]
    assert node["obj"]["bake"] == {"fits": False, "layout": 0}
    parts = unpack(base, node, tmp_path)
    assert parts[b"IDS "] == ids
    layouts = records.decode_records(parts[b"FACD"])["layouts"]
    wall = shell.decode(parts[b"BSHL"], layouts)[0]["segs"][0]
    gl = wall[..., [0, 2, 1]] * [1, 1, -1]
    m = np.array(node["fac"]["frame"]).reshape(4, 4).T
    corners = np.array([[170, 2, -12], [170, 2, -16], [170, 7, -16], [170, 7, -12]])
    np.testing.assert_array_equal(gl @ m[:3, :3].T + m[:3, 3], corners[TRIS])

    # Even a valid rotation at the wrong location must fail on a cache hit.
    def stop(*args, **kwargs):
        raise diskbudget.DiskFloor("before scan")

    original = build.object_node

    def misplaced(key, record):
        n = original(key, record)
        if key == (2, 1, 0):
            n["fac"]["frame"][12] += 1
        return n

    with monkeypatch.context() as patch:
        patch.setattr(scan, "scan_site", stop)
        with pytest.raises(diskbudget.DiskFloor):
            city("retry", instr_format=2)
    with monkeypatch.context() as patch:
        patch.setattr(build, "object_node", misplaced)
        with pytest.raises(stream.StitchError, match="source chunks"):
            city("retry", instr_format=2)
        assert not (tmp_path / "retry").exists()
    retry = city("retry", instr_format=2)
    assert retry["objects"]["reused"] == result["objects"]["objects"]
    assert files(tmp_path / "retry") == files(tmp_path / "site")
    # A real placement change in the store moves the build ID alone.
    rec.update(frame=TURN[:12] + [175, 2, 116, 1], bbox_gl=[171, 2, -16, 171, 7, -12])
    path = tmp_path / "work/se.o3cs"
    st = store.Store(path)
    store.write_store(path, {k: rec if k == "fac/1_0" else st.get(k) for k in st.names()})
    changed = city("moved", instr_format=2)
    moved, _ = read_site(tmp_path / "moved")
    assert changed["build"] != result["build"]
    assert files(base / "o") == files(moved / "o")


def test_frame_scan(city, tmp_path):
    rec, _ = facade(tmp_path, 2)
    rec.update(frame=TURN[:12] + [302, 2, 244, 1], bbox_gl=[298, 2, -16, 298, 7, -12])
    add_facade(tmp_path, "se", 2, rec)
    city(instr_format=2)
    site = tmp_path / "site"
    base, index = read_site(site)
    node = next(n for n in index["nodes"] if "fac" in n)
    assert "geo" not in node and node["bbox"] == rec["bbox_gl"]
    assert node["fac"]["frame"] == rec["frame"]

    def rescan():
        (base / "index.json").write_text(json.dumps(index))
        scan.scan_site(site, None, None)

    tile, token = index["requires"]
    for bad in ([tile], [token], [token, tile], [tile, token, token], [tile, token, "unknown"]):
        index["requires"] = bad
        with pytest.raises(scan.ScanError, match="requirement"):
            rescan()
    index["requires"] = [tile, token]
    del node["fac"]["frame"]
    with pytest.raises(scan.ScanError, match="requirement"):
        rescan()
    for bad in bad_frames():
        node["fac"]["frame"] = bad
        with pytest.raises(scan.ScanError, match="frame"):
            rescan()
    node["fac"]["frame"] = None
    with pytest.raises(scan.ScanError, match="frame"):
        rescan()
    node["fac"]["frame"] = rec["frame"]
    geo = next(n["geo"] for n in index["nodes"] if "geo" in n)
    geo["frame"] = TURN
    with pytest.raises(scan.ScanError, match="frame"):
        rescan()
    del geo["frame"]
    index["nodes"].insert(0, dict(node, fac=dict(node["fac"], frame=TURN)))
    with pytest.raises(scan.ScanError, match="duplicate"):
        rescan()
    index["nodes"][0]["id"] = "2_3_0"
    with pytest.raises(scan.ScanError, match="duplicate"):
        rescan()


def bad_frames():
    yield TURN[:-1]
    for i, value in [(12, True), (12, "174"), (12, float("nan")), (12, float("inf")),
                     (12, 10**400), (15, 0), (3, 1e-12), (2, 1), (5, 2), (0, 1.1e-9), (0, 1e308)]:
        yield TURN[:i] + [value] + TURN[i+1:]


def test_writer_frame_validation(tmp_path):
    from compiler.web import tilewriter
    rec, _ = facade(tmp_path, 1)
    writer = tilewriter.Writer(tmp_path / "out")
    for frame in bad_frames():
        with pytest.raises(objects5.ObjectError, match="frame"):
            writer.write_tile(tilewriter.Tile((2, 1, 0), facade=dict(rec, frame=frame)))
        assert not list(writer.out_dir.iterdir())
    # Shear at the orthogonality tolerance, no over-tightening.
    frame = [1e-9] + TURN[1:]
    result = writer.write_tile(tilewriter.Tile((2, 1, 0), facade=dict(rec, frame=frame)))
    assert result["fac"]["frame"] == frame and result["root"] == rec["root"]


@pytest.mark.parametrize("defect,reason", [("key", "another tile"), ("v1", "critical|GEOM"),
                                           ("nonrigid", "rigid"), ("duplicate", "two chunks")])
def test_bad_facade(city, tmp_path, defect, reason):
    rec, _ = facade(tmp_path, defect=defect)
    add_facade(tmp_path, "sw", 0, rec)
    if defect == "duplicate":
        add_facade(tmp_path, "se", 0, rec)
    with pytest.raises(stream.StitchError, match=reason):
        city(instr_format=2)
    assert not (tmp_path / "site").exists()


@pytest.mark.parametrize("fault,reason", [
    ("duplicate", "duplicate"), ("missing", "missing"), ("swapped", "belongs"),
    ("damaged", "damaged"), ("inventory", "inconsistent"), ("orphan", "parent"),
    ("missing from plan", "grid"), ("undone", "incomplete"), ("replaced", "damaged"),
])
def test_invalid_stores(city, tmp_path, fault, reason):
    work = tmp_path / "work"
    run = work / "run.json"
    plan = json.loads(run.read_bytes())
    path = work / "sw.o3cs"
    if fault == "duplicate":
        plan["chunks"][-1] = plan["chunks"][0]
    elif fault == "missing":
        (work / "ne.o3cs").unlink()  # empty is still required
    elif fault == "missing from plan":
        plan["chunks"].pop()
    elif fault == "swapped":
        (work / "se.o3cs").write_bytes(path.read_bytes())
    elif fault == "damaged":
        off = store.Store(path).sections["l1/0_0"][0]
        data = bytearray(path.read_bytes())
        data[off] ^= 1
        path.write_bytes(data)
    elif fault in ("inventory", "orphan"):
        st = store.Store(path)
        secs = {name: st.get(name) for name in st.names()}
        if fault == "inventory":
            del secs["l2/0_0"]
        else:
            secs["l2/12_0"] = secs.pop("l2/0_0")
            secs["meta"]["l2_keys"] = [[-1, 0], [12, 0]]
        store.write_store(path, secs)
    else:
        jobs = {n: dict(order=i, state="done", sha256=hashlib.sha256((work / (n+".o3cs")).read_bytes()).hexdigest())
                for i, n in enumerate(NAMES)}
        if fault == "undone":
            jobs["ne"]["state"] = "pending"
        else:
            jobs["sw"]["sha256"] = "0" * 64
        (work / "jobs.json").write_text(json.dumps({"jobs": jobs}))
    run.write_text(json.dumps(plan))
    with pytest.raises(stream.StitchError, match=reason):
        city(instr_format=2)
    assert not (tmp_path / "site").exists()


def test_disk_stop_and_reuse(city, tmp_path, monkeypatch):
    import errno
    from compiler.web import chunks, diskbudget

    city("reference", instr_format=2)
    site = tmp_path / "site"
    site.mkdir()
    (site / "old").write_bytes(b"previous")
    original = chunks.atomic_write
    writes = []

    def no_space(path, data, **kwargs):
        if path.name == "owner":
            return original(path, data, **kwargs)
        if len(writes) == 3:
            raise OSError(errno.ENOSPC, "full")
        writes.append(path)
        original(path, data, **kwargs)

    with monkeypatch.context() as m:
        m.setattr(chunks, "atomic_write", no_space)
        with pytest.raises(diskbudget.DiskFloor):
            city(instr_format=2)
    assert (site / "old").read_bytes() == b"previous"
    assert len(writes) == 3
    writes[0].with_suffix(".br").write_bytes(b"corrupt")
    writes[1].write_bytes(b"{")
    result = city(instr_format=2)
    assert result["objects"]["reused"] == 1
    assert files(site) == files(tmp_path / "reference")
    assert not list(tmp_path.glob(".site.stitch-*"))


def test_changed_store_after_failure(city, tmp_path, monkeypatch):
    from compiler.web import diskbudget
    with monkeypatch.context() as m:
        def stop(*args, **kwargs):
            raise diskbudget.DiskFloor("stop before scan")
        m.setattr(scan, "scan_site", stop)
        with pytest.raises(diskbudget.DiskFloor):
            city(instr_format=2)
    store.write_store(tmp_path / "work/ne.o3cs", sections("ne", [(128, 128, 32)]))
    result = city(instr_format=2)
    assert result["objects"]["reused"] == 0 and result["tiles"][2] == 6
    city("fresh", instr_format=2)
    assert files(tmp_path / "site") == files(tmp_path / "fresh")


def test_city_cli(city, tmp_path, capsys, monkeypatch):
    from types import SimpleNamespace
    # Exercise the real CLI minimum in a small tmpfs. test_diskbudget checks the low side.
    monkeypatch.setattr(os, "statvfs", lambda _: SimpleNamespace(f_bavail=120_000_000_000, f_frsize=1))
    from compiler.web import __main__ as cli, city as config
    args = ["city-stitch", "--work", str(tmp_path / "work"), "--out", str(tmp_path / "published"),
            "--region", str(build.REPO / "compiler/real/regions/fellspoint_place3_cv9r.json"),
            "--three", str(tmp_path), "--data-root", str(tmp_path)]
    assert cli.main(args) == 0
    root = tmp_path / "published/tiles" / config.load_config(config.DEFAULT)["area"]
    build_id = json.loads((root / "latest.json").read_bytes())["build"]
    index = json.loads((root / build_id / "index.json").read_bytes())
    assert index["requires"] == [objects5.REQUIRES]
    assert all("obj" in n and "pack" not in n for n in index["nodes"])
    capsys.readouterr()
    (tmp_path / "work/ne.o3cs").unlink()
    assert cli.main(args) == 1
    assert json.loads(capsys.readouterr().out)["status"] == "REFUSED"


def test_whole_region_keeps_visual_facade_tiles():
    from compiler.web import chunks
    from shapely.geometry import Point
    # The ownership and visual footprints straddle a tile edge. Frame equality
    # alone must never reassign a multi-chunk facade to a neighbor.
    plan = [{"core": [-np.inf, -np.inf, np.inf, np.inf], "box_mm": [0, 0, 10, 10]}]
    region = {"bbox_mm": [0, 0, 10, 10]}
    owned = {"hall": (0, 0)}
    fps = {"hall": Point(128.01, 0.)}
    assert chunks.facade_owners(owned, {}, fps, plan, region) == {"hall": (1, 0)}
    assert chunks.facade_owners(owned, {}, fps, plan * 2, region) == owned
    assert chunks.facade_owners(owned, {}, fps, plan, {"bbox_mm": [1, 1, 10, 10]}) == owned
    with pytest.raises(chunks.ChunkError):
        chunks.facade_owners(owned, {}, dict(fps, extra=Point(0, 0)), plan, region)


def test_ground_quad_outside_cell_is_refused(monkeypatch):
    # Both paths must retain the original streamed cell containment guard.
    wrong = (np.array([-16., 0.]), np.array([0., 16.]), np.ones((2, 2)), np.array([["road"]]), 16.)
    monkeypatch.setattr(stream, "_ground_grid", lambda *args: wrong)
    with pytest.raises(stream.StitchError, match="ground quad left"):
        stream.l0_ground([], [], [], [], (0, 0))
