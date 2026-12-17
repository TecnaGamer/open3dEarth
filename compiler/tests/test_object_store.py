"""C-4a. Real format-2 stitches, independent path and byte checks."""
import errno
import hashlib
import json
import os

import pytest

from compiler.tests.test_city_format2 import city, files, read_site, sections
from compiler.tests.test_stitch_publish import die, killed
from compiler.web import build, diskbudget, scan, stitch_cache, store, stream


def address(site, digest):
    return site / "objects" / digest[:2] / (digest + ".o3i.br")


def inventory(site):
    return {p.name: (p.stat().st_ino, p.stat().st_mtime_ns)
            for p in (site / "objects").glob("*/*.o3i.br")}


def check_release(site, base, index):
    assert json.loads((base / "index.json").read_bytes()) == index
    for n in index["nodes"]:
        obj = n["obj"]
        p = address(site, obj["sha256"])
        assert p.is_file() and p.samefile(base / obj["file"])
        assert hashlib.sha256(p.read_bytes()).hexdigest() == obj["sha256"]


def test_views_only(city, tmp_path, monkeypatch):
    site = tmp_path / "site"
    first = city(instr_format=2)
    old, original = read_site(site)
    before = inventory(site)
    views = build.start_views
    monkeypatch.setattr(build, "start_views", lambda *args: views(*args)[:1])
    second = city(instr_format=2)
    new, changed = read_site(site)
    assert old != new and first["build"] != second["build"]
    assert len(before) == 10 and inventory(site) == before
    assert second["objects"]["reused"] == 10
    check_release(site, old, original)
    check_release(site, new, changed)
    assert scan.scan_site(site, None, None)["tile_objects"] == 20


def edit_building(tmp_path):
    # One building, with a matching L2 roof, L1 feature and L0 prism.
    data = sections("se", [(128, 0, 32), (512, 0, 32)])
    roof = next(row[2] for row in data["l1/0_0"] if row[0] == "building")
    roof[:, 2] += 3
    _, _, normals, uv, tris = data["l2/1_0"][0]
    data["l2/1_0"].append(("road_surface", roof, normals, uv, tris))
    data["p0/0_0"][0][3][:, 2] += 3
    store.write_store(tmp_path / "work/se.o3cs", data)


def test_building_and_pinned_site(city, tmp_path):
    site = tmp_path / "site"
    city(instr_format=2)
    old, original = read_site(site)
    before = inventory(site)
    edit_building(tmp_path)
    result = city(instr_format=2)
    new, changed = read_site(site)
    check_release(site, old, original)
    check_release(site, new, changed)
    after = inventory(site)
    assert before.items() <= after.items()
    added = {n["id"] for n in changed["nodes"] if n["obj"]["sha256"] + ".o3i.br" not in before}
    assert added == {"2_1_0", "1_0_0", "0_0_0"}
    assert len(after) == 13 and result["objects"]["reused"] == 7
    scan.scan_site(site, None, None)


@pytest.mark.parametrize("fault", ["partial", "wrong", "symlink"])
def test_bad_existing_digest(city, tmp_path, fault):
    site = tmp_path / "site"
    city(instr_format=2)
    base, index = read_site(site)
    pin = (base.parent / "latest.json").read_bytes()
    obj = index["nodes"][0]["obj"]
    path = address(site, obj["sha256"])
    path.unlink()
    if fault == "symlink":
        path.symlink_to(base / obj["file"])
    else:
        path.write_bytes(b"?" if fault == "partial" else b"?" * obj["bytes"])
    with pytest.raises(scan.ScanError):
        scan.scan_site(site, None, None)
    with pytest.raises(stream.StitchError):
        city(instr_format=2)
    assert (base.parent / "latest.json").read_bytes() == pin
    assert path.is_symlink() if fault == "symlink" else path.read_bytes().startswith(b"?")


def orphan(site, data=b"unreferenced"):
    dst = address(site, hashlib.sha256(data).hexdigest())
    dst.parent.mkdir(exist_ok=True, parents=True)
    dst.write_bytes(data)
    return dst


def test_gc(city, tmp_path, capsys):
    from compiler.web import gc
    site = tmp_path / "site"
    city(instr_format=2)
    old, first = read_site(site)
    pin = json.loads((old.parent / "latest.json").read_bytes())["manifest_sha256"]
    dead = orphan(site)
    edit_building(tmp_path)
    city(instr_format=2)
    before = files(site)
    args = ["--site", str(site), "--pin", pin]
    capsys.readouterr()
    assert gc.main(args) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["dry_run"] and report["candidates"] == [dead.relative_to(site).as_posix()]
    assert files(site) == before
    with stitch_cache.publisher(site):
        assert gc.main(args + ["--apply"]) != 0
    assert gc.main(args + ["--apply", "--pin", "0"*64]) != 0
    assert files(site) == before
    assert gc.main(args + ["--apply"]) == 0
    del before[dead.relative_to(site)]
    assert files(site) == before
    check_release(site, old, first)
    scan.scan_site(site, None, None)


@pytest.mark.parametrize("fault", ["pointer", "object", "index", "lost", "archived", "link", "damaged", "pending"])
def test_gc_closed(city, tmp_path, fault):
    from compiler.web import gc
    site = tmp_path / "site"
    city(instr_format=2)
    old, _ = read_site(site)
    edit_building(tmp_path)
    city(instr_format=2)
    base, index = read_site(site)
    orphan(site)
    if fault == "pointer":
        (base.parent / "latest.json").write_text("{}")
    elif fault == "object":
        address(site, index["nodes"][0]["obj"]["sha256"]).write_bytes(b"broken")
    elif fault == "index":
        (base / "index.json").write_text("{}")
    elif fault == "lost":
        (old / "index.json").unlink()
    elif fault == "archived":
        (old / "pin.json").write_text("{}")
    elif fault == "link":
        link = orphan(site, b"another")
        link.unlink()
        link.symlink_to(base / "index.json")
    elif fault == "pending":
        journal = tmp_path / (".site.stitch-" + "a"*16) / "publish.json"
        journal.parent.mkdir()
        journal.write_text("{}")
    else:
        orphan(site, b"another").write_bytes(b"damaged")
    before = files(site)
    assert gc.main(["--site", str(site), "--apply"]) != 0
    assert files(site) == before


@pytest.mark.parametrize("after", [False, True])
def test_kill_additive(city, tmp_path, monkeypatch, after):
    site = tmp_path / "site"
    city(instr_format=2)
    base, first = read_site(site)
    before = inventory(site)
    edit_building(tmp_path)
    swap = stitch_cache._exchange

    def interrupt(a, b):
        if after:
            swap(a, b)
        die()

    with monkeypatch.context() as patch:
        patch.setattr(stitch_cache, "_exchange", interrupt)
        killed(lambda: city(instr_format=2))
    assert (read_site(site)[0] != base) == after
    check_release(site, base, first)
    scan.scan_site(site, None, None)
    result = city(instr_format=2)
    assert result["objects"]["resumed"] == 10
    assert before.items() <= inventory(site).items()
    assert read_site(site)[0] != base
    check_release(site, base, first)
    scan.scan_site(site, None, None)


def test_no_space_linking(city, tmp_path, monkeypatch):
    site = tmp_path / "site"
    city(instr_format=2)
    before = files(site)
    edit_building(tmp_path)
    link = os.link

    def full(src, dst):
        if "objects" in dst.parts:
            raise OSError(errno.ENOSPC, "full")
        link(src, dst)

    with monkeypatch.context() as patch:
        patch.setattr(os, "link", full)
        with pytest.raises(diskbudget.DiskFloor):
            city(instr_format=2)
    assert files(site) == before
    assert city(instr_format=2)["objects"]["resumed"] == 10


def test_completed_stitch_reads_digest_store(city, tmp_path, monkeypatch):
    from compiler.web import tilewriter
    site = tmp_path / "site"
    city(instr_format=2)
    before = inventory(site)

    def no_work(*args):
        pytest.fail("an unchanged tile reached the writer")

    monkeypatch.setattr(tilewriter.Writer, "_stage", no_work)
    result = city(instr_format=2)
    assert result["objects"]["reused"] == 10
    assert inventory(site) == before


def test_private_digest_is_required(city, tmp_path, monkeypatch):
    def stop(*args, **kwargs):
        raise diskbudget.DiskFloor("after cache save")

    with monkeypatch.context() as patch:
        patch.setattr(scan, "scan_site", stop)
        with pytest.raises(diskbudget.DiskFloor):
            city(instr_format=2)
    root = next(tmp_path.glob(".site.stitch-*"))
    meta = next(root.glob("*.o3i.json"))
    digest = json.loads(meta.read_bytes())["record"]["sha256"]
    (root / (digest + ".o3i.br")).unlink()
    result = city(instr_format=2)
    assert result["objects"]["resumed"] == 9
    assert result["objects"]["reused"] == 9


def test_twenty_exchange_crashes(city, tmp_path, monkeypatch):
    """C-2b's B6, with the installed bytes now required to include BOTH pins."""
    city(instr_format=2)
    site = tmp_path / "site"
    old = files(site)
    edit_building(tmp_path)
    city("fresh", instr_format=2)
    fresh = files(tmp_path / "fresh")
    union = old | fresh
    assert union != old and union != fresh
    swap = stitch_cache._exchange
    for i in range(20):
        def interrupt(a, b):
            if a == site:  # Recovery must first restore the previous release.
                return swap(a, b)
            assert files(site) == old
            if i % 2:
                swap(a, b)
                assert files(site) == union
                assert files(a) == old
            die()

        with monkeypatch.context() as patch:
            patch.setattr(stitch_cache, "_exchange", interrupt)
            killed(lambda: city(instr_format=2))
        assert files(site) == (union if i % 2 else old)
        if i % 2:
            (site / "tiles/test/latest.json").write_bytes(b"{")
    city(instr_format=2)
    assert files(site) == union
    assert not list(tmp_path.glob(".site.stitch-*"))


def test_upgrade_single_release(city, tmp_path):
    import shutil
    site = tmp_path / "site"
    city(instr_format=2)
    old, index = read_site(site)
    # C-3a had only the full current pointer and build-relative objects.
    shutil.rmtree(site / "objects")
    (old / "pin.json").unlink()
    edit_building(tmp_path)
    city(instr_format=2)
    check_release(site, old, index)
    scan.scan_site(site, None, None)


def test_invalid_current_name(city, tmp_path):
    site = tmp_path / "site"
    city(instr_format=2)
    base, _ = read_site(site)
    f = base.parent / "latest.json"
    pin = json.loads(f.read_bytes())
    pin["build"] += "/"
    f.write_text(json.dumps(pin))
    with pytest.raises(scan.ScanError):
        scan.scan_site(site, None, None)


def test_legacy_cannot_erase_store(city, tmp_path):
    city(instr_format=2)
    before = files(tmp_path / "site")
    with pytest.raises(stream.StitchError):
        city(instr_format=1)
    assert before == files(tmp_path / "site")


def test_gc_duplicate_alias(city, tmp_path):
    from compiler.web import gc
    site = tmp_path / "site"
    city(instr_format=2)
    base, index = read_site(site)
    alias = base / index["nodes"][0]["obj"]["file"]
    data = alias.read_bytes()
    alias.unlink()
    alias.write_bytes(data)
    dead = orphan(site)
    assert gc.main(["--site", str(site), "--apply"]) != 0
    assert dead.exists()


def test_gc_resume(city, tmp_path, monkeypatch):
    from pathlib import Path
    from compiler.web import gc
    site = tmp_path / "site"
    city(instr_format=2)
    before = files(site)
    dead = [orphan(site, bytes([i])) for i in range(3)]
    unlink = Path.unlink

    def interrupt(p, *args, **kwargs):
        unlink(p, *args, **kwargs)
        if p in dead:
            die()

    with monkeypatch.context() as patch:
        patch.setattr(Path, "unlink", interrupt)
        killed(lambda: gc.collect(site, apply=True))
    assert sum(p.exists() for p in dead) == 2
    assert len(gc.collect(site, apply=True)["candidates"]) == 2
    assert files(site) == before


def test_two_areas_have_independent_placements(city, tmp_path):
    from compiler.tests.test_web_manifest import framed
    from compiler.web import gc
    site = tmp_path / "site"
    framed(tmp_path)
    city(instr_format=2)
    old, index = read_site(site)
    edit_building(tmp_path)
    region = build.REPO / "compiler/real/regions/fellspoint_place3_cv9r.json"
    stream.stitch_streamed(tmp_path / "work", region, site, None, tmp_path, tmp_path,
                           area="another", instr_format=2)
    check_release(site, old, index)
    report = gc.collect(site)
    assert report["releases"] == 2 and not report["candidates"]


def test_district_post_exchange_recovery(city, tmp_path, monkeypatch):
    import numpy as np
    from compiler.tests.test_city_format2 import TRIS, UV
    from compiler.web import geoms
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

    district("a")
    first = files(site)
    tree = stitch_cache._tree

    def full(path, **kwargs):
        if path == site:
            raise OSError(errno.ENOSPC, "post-install verification")
        return tree(path, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(stitch_cache, "_tree", full)
        with pytest.raises((diskbudget.DiskFloor, OSError)):
            district("b")
    assert files(site) == first
    exchange = stitch_cache._exchange

    def stop(a, b):
        exchange(a, b)
        die()

    with monkeypatch.context() as patch:
        patch.setattr(stitch_cache, "_exchange", stop)
        killed(lambda: district("b"))
    (site / "tiles/test/latest.json").write_bytes(b"{")
    assert district("b")["objects"]["reused"] == 1
    assert not list(tmp_path.glob(".district.stitch-*"))
    assert len(list(site.glob("tiles/test/*/index.json"))) == 2
    scan.scan_site(site, None, None)
