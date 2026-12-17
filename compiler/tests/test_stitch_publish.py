"""C-2b. Exercise the actual disk gate, cache, writer, scan and Linux directory swap."""
import errno
import json
import os
import signal
from pathlib import Path

import pytest

from compiler.tests.test_city_format2 import city, files, read_site, sections
from compiler.tests.test_diskbudget import FLOOR, Space
from compiler.web import build, chunks, diskbudget, scan, stitch_cache, store, stream


def test_no_stage_if_not_admitted(city, tmp_path):
    space = Space(FLOOR + 1024 * 1024)
    budget = space.budget(tmp_path / "work")
    with pytest.raises(diskbudget.DiskFloor):
        city(instr_format=2, budget=budget)
    assert not list(tmp_path.glob(".site.stitch-*"))
    assert not (tmp_path / "site").exists()


def test_inflight_and_release(city, tmp_path, monkeypatch):
    space = Space(FLOOR + 900_000_000)
    budget = space.budget(tmp_path / "work")
    original = build._write

    def pressure(*args):
        # A second owner cannot spend all the space during a stitch.
        with pytest.raises(diskbudget.DiskFloor):
            budget.check(900_000_000)
        original(*args)
        space.free = FLOOR + 1_000_000

    with monkeypatch.context() as m:
        m.setattr(build, "_write", pressure)
        with pytest.raises(diskbudget.DiskFloor):
            city(instr_format=2, budget=budget)
    assert not (tmp_path / "site").exists()
    space.free = FLOOR + 900_000_000
    budget.check(900_000_000)
    city(instr_format=2, budget=budget)
    budget.check(900_000_000)


def test_partial_pointer(city, tmp_path, monkeypatch):
    old = tmp_path / "site"
    old.mkdir()
    (old / "keep").write_bytes(b"old")
    original = build._write

    def partial(path, data):
        original(path, b"{" if path.name == "latest.json" else data)

    with monkeypatch.context() as m:
        m.setattr(build, "_write", partial)
        with pytest.raises(stream.StitchError):
            city(instr_format=2)
    assert files(old) == {Path("keep"): b"old"}
    assert city(instr_format=2)["objects"]["reused"] == 10
    city("fresh", instr_format=2)
    assert files(old) == files(tmp_path / "fresh")


def test_cache_marker_interruption(city, tmp_path, monkeypatch):
    original = chunks.atomic_write

    def stop(path, *args, **kwargs):
        if path.name == "owner":
            raise OSError(errno.ENOSPC, "marker")
        original(path, *args, **kwargs)

    with monkeypatch.context() as m:
        m.setattr(chunks, "atomic_write", stop)
        with pytest.raises(diskbudget.DiskFloor):
            city(instr_format=2)
    assert city(instr_format=2)["objects"]["reused"] == 0


def killed(fn):
    pid = os.fork()
    if not pid:
        try:
            fn()
        finally:
            os._exit(99)
    assert os.waitpid(pid, 0) == (pid, signal.SIGKILL)


def die():
    os.kill(os.getpid(), signal.SIGKILL)


def test_kill_during_stitch(city, tmp_path, monkeypatch):
    city("fresh", instr_format=2)
    original = stitch_cache.StitchCache._save
    count = 0

    def kill(self, src, rec):
        nonlocal count
        original(self, src, rec)
        count += 1
        if count == 4:
            die()

    with monkeypatch.context() as m:
        m.setattr(stitch_cache.StitchCache, "_save", kill)
        killed(lambda: city(instr_format=2))
    assert city(instr_format=2)["objects"]["reused"] == 4
    assert files(tmp_path / "site") == files(tmp_path / "fresh")


def test_replacement_crashes(city, tmp_path, monkeypatch):
    city(instr_format=2)
    site = tmp_path / "site"
    old = files(site)
    store.write_store(tmp_path / "work/ne.o3cs", sections("ne", [(128, 128, 32)]))
    city("fresh", instr_format=2)
    new = files(tmp_path / "fresh")
    assert new != old
    # C-4a (D3): publication is additive, so an installed release holds the union of old and
    # new objects, not a byte copy of a clean second site; unchanged names keep one object.
    union = old | new
    original = stitch_cache._exchange
    for i in range(20):
        def interrupt(a, b):
            if a == site:  # recovery roll-back of the previous interruption
                return original(a, b)
            assert files(site) == old
            if i % 2:
                original(a, b)
                assert files(site) == union
                assert files(a if b == site else b) == old
            die()

        with monkeypatch.context() as m:
            m.setattr(stitch_cache, "_exchange", interrupt)
            killed(lambda: city(instr_format=2))
        assert files(site) == (union if i % 2 else old)
        if i % 2:
            # Simulate a torn new generation before restart verifies it.
            (site / "tiles/test/latest.json").write_bytes(b"{")
    city(instr_format=2)
    assert files(site) == union
    assert not list(tmp_path.glob(".site.stitch-*"))


def test_separate_volume_boundary_and_no_aggregate_cap(tmp_path):
    home, output = Space(FLOOR), Space(300_000_000_000)
    device = lambda path: 1 if Path(path) == Path("/home") else 2
    budget = diskbudget.DiskBudget(tmp_path, device=device, pool=device, statvfs=lambda p: (home if device(p) == 1 else output)(p))
    with budget.stitch_reservation(tmp_path, output.free - 100, 100) as owner:
        with pytest.raises(diskbudget.DiskFloor):
            budget.check(1)
        with pytest.raises(diskbudget.DiskFloor):
            with budget.stitch_reservation(tmp_path, 1, 0):
                pytest.fail("a second owner spent the same free bytes")
        owner.check(100, path=tmp_path)
        with pytest.raises(diskbudget.DiskFloor):
            owner.check(101, path=tmp_path)
        owner.complete(20)
        budget.check(20)
        output.free -= 20
        owner.check(100, path=tmp_path)
        home.free -= 1
        with pytest.raises(diskbudget.DiskFloor):
            owner.check(0, path=tmp_path)
    home.free += 1
    with pytest.raises(diskbudget.DiskFloor):
        owner.check(0, path=tmp_path)
    with pytest.raises(diskbudget.DiskFloor):
        with budget.stitch_reservation(tmp_path, output.free - 99, 100):
            pytest.fail("one byte short")
    budget.check(output.free)


def test_resume_counts_only_missing_objects(city, tmp_path, monkeypatch):
    space = Space(FLOOR + 900_000_000)
    budget = space.budget(tmp_path / "work")
    plans = []
    reserve = budget.stitch_reservation

    def record(path, output, scratch):
        plans.append((output, scratch))
        return reserve(path, output, scratch)

    def full(*args, **kwargs):
        raise OSError(errno.ENOSPC, "disk full during scan")

    monkeypatch.setattr(budget, "stitch_reservation", record)
    with monkeypatch.context() as m:
        m.setattr(scan, "scan_site", full)
        with pytest.raises(diskbudget.DiskFloor):
            city(instr_format=2, budget=budget)
    assert plans[0][1] >= 64 << 20
    space.free = FLOOR + sum(plans[0]) - 1
    with pytest.raises(diskbudget.DiskFloor):
        city("fresh", instr_format=2, budget=budget)
    assert not list(tmp_path.glob(".fresh.stitch-*"))
    result = city(instr_format=2, budget=budget)
    assert result["objects"]["reused"] == 10
    assert plans[0] == plans[1] and plans[2][0] < plans[0][0] and plans[2][1] < plans[0][1]
    assert plans[2][1] >= sum(n["obj"]["raw"] for n in read_site(tmp_path / "site")[1]["nodes"])


@pytest.mark.parametrize("fault", ["staged", "swap", "installed"])
def test_disk_status_and_rollback(city, tmp_path, monkeypatch, fault, capsys):
    from compiler.web import __main__ as cli
    site = tmp_path / "site"
    site.mkdir()
    (site / "original").write_bytes(b"before")
    args = ["city-stitch", "--work", str(tmp_path / "work"), "--out", str(site),
            "--region", str(build.REPO / "compiler/real/regions/fellspoint_place3_cv9r.json"),
            "--three", str(tmp_path), "--data-root", str(tmp_path)]
    monkeypatch.setattr(os, "statvfs", Space(FLOOR + 50_000_000_000))
    original, exchange, tree = build._write, stitch_cache._exchange, stitch_cache._tree

    def partial(path, data):
        if path.name == "index.json":
            original(path, data[:37])
            raise OSError(errno.ENOSPC, "disk full")
        original(path, data)

    def refuse(a, b):
        if b == site:
            raise OSError(errno.EDQUOT, "quota")
        exchange(a, b)

    def installed(path, **kwargs):
        if path == site:
            assert (next(tmp_path.glob(".site.stitch-*")) / "site/original").read_bytes() == b"before"
            raise OSError(errno.ENOSPC, "disk full during verification")
        return tree(path, **kwargs)

    with monkeypatch.context() as m:
        if fault == "staged":
            m.setattr(build, "_write", partial)
        elif fault == "swap":
            m.setattr(stitch_cache, "_exchange", refuse)
        else:
            m.setattr(stitch_cache, "_tree", installed)
        assert cli.main(args) == 3
        assert json.loads(capsys.readouterr().out.splitlines()[-1])["status"] == "disk_floor"
    assert files(site) == {Path("original"): b"before"}
    assert cli.main(args) == 0
    assert not list(tmp_path.glob(".site.stitch-*"))
    first = files(site)
    assert cli.main(args) == 0
    assert files(site) == first
    assert (site / "tiles").is_dir()


def test_no_foreign_cleanup(city, tmp_path):
    site = tmp_path / "site"
    root = stitch_cache.StitchCache(site, tmp_path / "work").root
    root.mkdir()
    (root / "unrelated").write_bytes(b"keep")
    with pytest.raises(stream.StitchError, match="unrecognized"):
        city(instr_format=2)
    assert files(root) == {Path("unrelated"): b"keep"}
    with stitch_cache.publisher(site):
        with pytest.raises(stream.StitchError, match="another stitch"):
            city(instr_format=2)


@pytest.mark.parametrize("state", ["missing", "torn", "intact"])
def test_recover_before_reopening_stores(city, tmp_path, monkeypatch, state):
    import shutil
    site = tmp_path / "site"
    city(instr_format=2)
    old = files(site)
    store.write_store(tmp_path / "work/ne.o3cs", sections("ne", [(128, 128, 32)]))
    exchange = stitch_cache._exchange

    def stop(a, b):
        exchange(a, b)
        die()

    with monkeypatch.context() as m:
        m.setattr(stitch_cache, "_exchange", stop)
        killed(lambda: city(instr_format=2))
    new = files(site)
    assert new != old
    if state == "missing":
        shutil.rmtree(site)
    elif state == "torn":
        (site / "tiles/test/latest.json").write_bytes(b"{")
    store_path = tmp_path / "work/ne.o3cs"
    store_path.rename(tmp_path / "held")
    with pytest.raises(stream.StitchError, match="missing"):
        city(instr_format=2)
    assert files(site) == (new if state == "intact" else old)
    assert not list(tmp_path.glob(".site.stitch-*/site"))
    (tmp_path / "held").rename(store_path)
    city(instr_format=2)
    assert files(site) == new


def test_cli_recovers_before_minimum(city, tmp_path, monkeypatch, capsys):
    from compiler.web import __main__ as cli
    site, work = tmp_path / "site", tmp_path / "work"
    site.mkdir()
    (site / "old").write_bytes(b"safe")
    exchange = stitch_cache._exchange

    def stop(a, b):
        exchange(a, b)
        die()

    with monkeypatch.context() as m:
        m.setattr(stitch_cache, "_exchange", stop)
        killed(lambda: city(instr_format=2))
    root = next(tmp_path.glob(".site.stitch-*"))
    assert (root / "publish.json").is_file()
    (site / "tiles/test/latest.json").write_bytes(b"{")
    args = ["city-stitch", "--work", str(work), "--out", str(site),
            "--region", str(build.REPO / "compiler/real/regions/fellspoint_place3_cv9r.json"),
            "--three", str(tmp_path), "--data-root", str(tmp_path)]
    with monkeypatch.context() as m:
        budget = Space(FLOOR + diskbudget.MIN_JOB - 1).budget(work)
        m.setattr(diskbudget, "DiskBudget", lambda _: budget)
        m.setattr(stream, "stitch_streamed", lambda *a, **kw: pytest.fail("started new stitch"))
        for lock in (diskbudget.run_lock(work), stitch_cache.publisher(site)):
            with lock:
                assert cli.main(args) == 1
                assert json.loads(capsys.readouterr().out.splitlines()[-1])["status"] == "REFUSED"
                assert (root / "publish.json").is_file()
                assert (site / "tiles/test/latest.json").read_bytes() == b"{"
        assert cli.main(args) == 3
        assert json.loads(capsys.readouterr().out.splitlines()[-1])["status"] == "disk_floor"
        assert files(site) == {Path("old"): b"safe"}
        assert not (root / "publish.json").exists() and not (root / "site").exists()
    monkeypatch.setattr(os, "statvfs", Space(FLOOR + 50_000_000_000))
    assert cli.main(args) == 0 and not root.exists()
