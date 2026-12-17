"""C-2a. No real filesystem is filled. The real job ledger and atomic writers use pytest temporary paths."""
import errno
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import pytest

from compiler.web import chunks as C, city, store

FLOOR = 100_000_000_000


class Space:
    def __init__(self, free):
        self.free = free

    def __call__(self, path):
        return SimpleNamespace(f_frsize=1, f_bavail=self.free, f_bfree=10**15)

    def budget(self, path, **kw):
        from compiler.web.diskbudget import DiskBudget
        return DiskBudget(path, statvfs=self, device=lambda p: 1, pool=lambda p: 1, **kw)


def jobs(root, space, names=("a",), amount=100):
    table = C.JobTable(root / "jobs.json", max_attempts=1, budget=space.budget(root),
                       requests={name: amount for name in names})
    table.init(names, "plan")
    return table


def run(table, worker, poll=0.01, **kw):
    return C.run_jobs(table, worker, poll_s=poll, mem_fn=lambda: 1e9, log=lambda *_: None, **kw)


def test_b1_boundary_and_invalid_amounts(tmp_path):
    from compiler.web.diskbudget import DiskFloor
    space = Space(FLOOR + 100)
    budget = space.budget(tmp_path)
    budget.check(100)
    assert budget.reserve("a", 100, {})["bytes"] == 100
    space.free -= 1
    with pytest.raises(DiskFloor):
        budget.reserve("a", 100, {})
    with pytest.raises(DiskFloor):
        budget.check(100)
    for invalid in (-1, 1.25, True):
        with pytest.raises(ValueError):
            budget.check(invalid)


def test_separate_devices_and_guard(tmp_path):
    from compiler.web.diskbudget import DiskBudget, DiskFloor
    home, other = Space(FLOOR + 10), Space(110)
    dev = lambda path: 1 if Path(path) == Path("/home") else 2
    budget = DiskBudget(tmp_path, device=dev, pool=dev, statvfs=lambda p: (home if dev(p) == 1 else other)(p), guard_bytes=10)
    budget.check(100)
    other.free -= 1
    with pytest.raises(DiskFloor):
        budget.check(100)
    other.free += 1
    home.free -= 1
    with pytest.raises(DiskFloor):
        budget.check(0)


@pytest.mark.parametrize("n", [2, 4])
def test_b2_concurrent_snapshot(tmp_path, n):
    from compiler.web.diskbudget import DiskFloor
    barrier = threading.Barrier(n)
    # Leave room for the real atomic jobs.json rewrite after n-1 claims.
    amount = 10_000
    space = Space(FLOOR + amount * n - 1)
    names = list("abcd"[:n])
    tables = [jobs(tmp_path, space, names, amount) for _ in names]

    def claim(i):
        barrier.wait(timeout=5)
        try:
            return tables[i].claim(str(i))
        except DiskFloor:
            return None

    with ThreadPoolExecutor(n) as pool:
        accepted = [a for a in pool.map(claim, range(n)) if a]
    assert len(set(accepted)) == len(accepted) == n - 1
    assert tables[0].summary()["building"] == n - 1


@pytest.mark.parametrize("reuse", [False, True])
def test_b3_next_claim_reclaims_dead_owner(tmp_path, reuse):
    space = Space(FLOOR + 19_999)  # one claim plus table, never two claims
    table = jobs(tmp_path, space, amount=10_000)
    assert table.claim("first") == "a"
    doc = table.read()
    owner = doc["jobs"]["a"]["owner"]
    if reuse:
        owner["start"] -= 1
    else:
        owner["pid"] = 2**24
    C.atomic_write(table.path, json.dumps(doc).encode())
    again = jobs(tmp_path, space, amount=10_000)
    assert again.claim("second") == "a"
    with pytest.raises(C.ChunkError):
        table.fail("a", "first", "stale")


def test_b4_watchdog_and_digest_resume(tmp_path):
    poll = 0.25
    space = Space(FLOOR + 10000)
    table = jobs(tmp_path, space, ("kept", "a", "b"))
    dropped = []
    seen = []

    def write(root, name):
        out = root / (name + ".o3cs")
        store.write_store(out, {"meta": name})
        return out, {}

    def worker(name, token, stop):
        seen.append(name)
        if name == "kept":
            return write(tmp_path, name)
        if name == "b":
            dropped.append(time.monotonic())
            space.free = FLOOR - 1
        deadline = time.monotonic() + 2
        while not stop.is_set() and time.monotonic() < deadline:
            time.sleep(0.002)
        assert stop.is_set()
        raise C.JobStopped()

    result = run(table, worker, poll, workers=2)
    assert result["status"] == "disk_floor"
    assert time.monotonic() - dropped[0] < 2 * poll
    assert result["scheduler"]["disk_released"] == "b"
    assert (result["done"], result["failed"], result["pending"]) == (1, 0, 2)
    assert table.read()["jobs"]["b"]["attempts"] == 0
    space.free = FLOOR + 10000

    def resume(name, *_):
        seen.append(name)
        return write(tmp_path, name)

    assert run(table, resume)["done"] == 3
    assert seen.count("kept") == 1
    reference = tmp_path / "reference"
    reference.mkdir()
    for name, row in table.read()["jobs"].items():
        assert row["sha256"] == C.sha256_file(write(reference, name)[0])


@pytest.mark.parametrize("tile", [False, True])
def test_b5_enospc_resume(tmp_path, monkeypatch, tile):
    space = Space(FLOOR + 10000)
    table = jobs(tmp_path, space, amount=5000)
    out = tmp_path / ("tile.br" if tile else "a.o3cs")
    original = os.replace

    def full(src, dst):
        if dst == out:
            assert Path(src).stat().st_size > 0
            raise OSError(errno.ENOSPC, "injected")
        original(src, dst)

    def worker(name, token, stop):
        if tile:
            with table.budget.stitch_batch(out.parent, 4):
                C.atomic_write(out, b"tile")
        else:
            store.write_store(out, {"meta": "store"}, check=lambda n: table.check_disk(n, token))
        return out, {}

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", full)
        result = run(table, worker)
    assert result["status"] == "disk_floor"
    assert not out.exists() and not list(tmp_path.glob("*.tmp"))
    row = table.read()["jobs"]["a"]
    assert row["state"] == "pending" and row["attempts"] == 0 and "sha256" not in row
    assert run(table, worker)["done"] == 1
    assert table.read()["jobs"]["a"]["sha256"] == C.sha256_file(out)
    space.free = FLOOR + 5000 - out.stat().st_size
    from compiler.web.diskbudget import DiskFloor
    with pytest.raises(DiskFloor):
        table.check_disk(5000)
    table.check_disk(5000 - out.stat().st_size)


def test_b7_real_config_admission(tmp_path, monkeypatch):
    cfg = city.load_config()
    region = tmp_path / "region.json"
    region.write_text(json.dumps(city.frame_region(cfg)))
    chunk = dict(name="a", box_mm=cfg["frame_box_mm"], core_m=512, rho=0.8)
    monkeypatch.setattr(city, "plan_cores", lambda *a: [chunk])
    monkeypatch.setattr(C, "dirty_overlay", lambda: [])
    monkeypatch.setattr(C, "chunk_safe_flags", lambda *a, **kw: [])
    monkeypatch.setattr(os, "statvfs", Space(101_000_000_000))
    monkeypatch.setattr(C, "snap_edges", lambda *a: pytest.fail("entered city work at 101 GB"))
    with pytest.raises(C.ChunkError, match="disk floor.*resume"):
        city.city_build(city.DEFAULT, region, tmp_path / "work", tmp_path, "python")


def test_refusal_at_claim_and_table_enospc(tmp_path, monkeypatch):
    space = Space(FLOOR + 9999)
    table = jobs(tmp_path, space, amount=10000)
    initial = table.path.read_bytes()
    calls = []
    result = run(table, lambda *a: calls.append(1))
    assert result["status"] == "disk_floor" and not calls
    assert initial == table.path.read_bytes()
    space.free += 10000

    def full(*a):
        raise OSError(errno.ENOSPC, "table full")

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", full)
        result = run(table, lambda *a: calls.append(1))
    assert result["status"] == "disk_floor" and not calls
    assert initial == table.path.read_bytes()
    assert not list(tmp_path.glob("*.tmp"))


def test_cli_status_and_config(tmp_path, capsys, monkeypatch):
    from compiler.web import __main__ as cli
    from compiler.web.diskbudget import guard_band
    cfg = city.load_config()
    assert guard_band(cfg["disk_rate_bytes_s"], cfg["workers"], 5) == 2_000_000_000
    assert cfg["disk_min_job_bytes"] == 4000 * 2**20
    chunk = dict(box_mm=[0, 0, 1_000_000, 1_000_000], rho=2, core_m=1000)
    city.estimate(cfg, [chunk])
    assert chunk["disk_bytes"] == (1500 + 240) * 3 * 2**20
    bad = tmp_path / "bad.json"
    for k in ("disk_min_job_bytes", "disk_rate_bytes_s"):
        bad.write_text(json.dumps(dict(cfg, **{k: -1})))
        with pytest.raises(city.CityError):
            city.load_config(bad)

    def refuse(*a):
        raise C.DiskStop()

    monkeypatch.setattr(city, "city_build", refuse)
    # Registered dispatch reads the region before delegating a legacy job.
    region = tmp_path / "region.json"
    region.write_text(json.dumps(city.frame_region(cfg) | {"name": "fixture"}))
    assert cli.main(["city-build", "--region", str(region), "--work", str(tmp_path)]) == 3
    assert json.loads(capsys.readouterr().out)["status"] == "disk_floor"


def test_guarded_batch_refusal_and_owner_growth(tmp_path):
    from compiler.web.diskbudget import DiskBudget, DiskFloor
    space = Space(FLOOR + 16384)
    budget = DiskBudget(tmp_path, statvfs=space)
    with pytest.raises(DiskFloor):
        with budget.stitch_batch("/home", 16385):
            pytest.fail("entered a batch that could not fit")
    space.free += 4096
    table = jobs(tmp_path, space, amount=16384)
    table.budget = budget
    table.claim("mine")
    space.free -= 4096
    # Growth under a private path draws down the live reservation.
    (tmp_path / "a").mkdir()
    path = tmp_path / "a" / "scratch"
    path.write_bytes(b"x" * 4096)
    used = path.stat().st_blocks * 512
    assert 0 < used < 16384
    space.free -= used
    if budget.work_pool != budget.home:
        # The shim needs separate snapshots when /tmp and /home differ.
        budget.statvfs = lambda p: Space(16384 - used)(p) if p == tmp_path else Space(FLOOR)(p)
    table.check_disk(16384 - used, "mine")
    with pytest.raises(DiskFloor):
        table.check_disk(16385 - used, "mine")
    with pytest.raises(DiskFloor):
        table.check_disk(1)
    with pytest.raises(DiskFloor):
        table.check_disk(0, "foreign")


def test_b7_one_worker_same_volume(tmp_path):
    from compiler.web.diskbudget import guard_band
    cfg = city.load_config()
    space = Space(101_000_000_000)
    t = jobs(tmp_path, space, amount=cfg["disk_min_job_bytes"])
    t.budget = space.budget(tmp_path, guard_bytes=guard_band(cfg["disk_rate_bytes_s"], 1, 5))
    seen = []
    result = run(t, lambda *a: seen.append(1))
    assert not seen and result["status"] == "disk_floor" and result["pending"] == 1


def test_claim_refusal_drains_already_reserved_work(tmp_path):
    table = jobs(tmp_path, Space(FLOOR + 19999), ("a", "b"), 10000)
    seen = []

    def work(name, *_):
        seen.append(name)
        time.sleep(0.05)
        out = tmp_path / "done"
        out.write_bytes(b"ok")
        return out, {}

    result = run(table, work, workers=2)
    assert seen == ["a"]
    assert result["status"] == "disk_floor"
    assert result["pending"] == result["done"] == 1


def test_city_stitch_stops_before_output(tmp_path, monkeypatch, capsys):
    from compiler.web import __main__ as cli, stream
    monkeypatch.setattr(os, "statvfs", Space(FLOOR - 1))
    monkeypatch.setattr(stream, "stitch_streamed", lambda *a, **kw: pytest.fail("entered stitch at floor"))
    assert cli.main(["city-stitch", "--region", "dummy", "--work", str(tmp_path),
                     "--out", str(tmp_path / "site")]) == 3
    assert json.loads(capsys.readouterr().out)["status"] == "disk_floor"
    assert not (tmp_path / "site").exists()


def test_guarded_store_stops_between_sections(tmp_path):
    space = Space(FLOOR + 10000)
    table = jobs(tmp_path, space, amount=5000)
    calls = []
    out = tmp_path / "a.o3cs"

    def write(name, token, stop):
        def before(n):
            calls.append(n)
            if len(calls) == 3:
                space.free = FLOOR - 1
            table.check_disk(n, token)
        store.write_store(out, {"a": "one", "b": "two"}, check=before)
        return out, {}

    assert run(table, write)["status"] == "disk_floor"
    assert len(calls) == 3 and not out.exists() and not list(tmp_path.glob("*.tmp"))
    space.free = FLOOR + 10000
    assert run(table, write)["done"] == 1
    assert store.Store(out).get("b") == "two"


def test_reservation_pressure_releases_newest_first(tmp_path):
    """The physical floor holds. Dropping only the second claim restores headroom."""
    space = Space(FLOOR + 24096)
    table = jobs(tmp_path, space, ("a", "b"), 10000)
    released = threading.Event()

    def worker(name, token, stop):
        if name == "b":
            space.free = FLOOR + 19999
            deadline = time.monotonic() + 1
            while not stop.is_set() and time.monotonic() < deadline:
                time.sleep(0.001)
            released.set()
            raise C.JobStopped()
        assert released.wait(2)
        deadline = time.monotonic() + 1
        while table.summary()["building"] == 2 and time.monotonic() < deadline:
            time.sleep(0.001)
        if stop.is_set():
            raise C.JobStopped()
        out = tmp_path / "finished"
        out.write_bytes(b"ok")
        return out, {}

    status = run(table, worker, workers=2)
    assert status["scheduler"]["disk_released"] == "b"
    assert status["done"] == status["pending"] == 1


def test_existing_scratch_and_duplicate_token(tmp_path):
    from compiler.web.diskbudget import DiskBudget, DiskFloor
    private = tmp_path / "a"
    private.mkdir()
    (private / "prior").write_bytes(b"x" * 4096)
    budget = DiskBudget(tmp_path, statvfs=Space(FLOOR + 30000))
    table = C.JobTable(tmp_path / "jobs.json", budget=budget, requests={"a": 10000, "b": 10000})
    table.init(["a", "b"], "fixed")
    assert table.claim("live") == "a"
    with pytest.raises(C.ChunkError, match="duplicate"):
        table.claim("live")
    budget.statvfs = lambda p: Space(9999 + (FLOOR if budget.pool(p) == budget.home else 0))(p)
    with pytest.raises(DiskFloor):
        table.check_disk()
    assert table.summary()["building"] == 1


def test_grow_claim_and_resume_same_estimate(tmp_path):
    from compiler.web.diskbudget import DiskBudget
    space = Space(FLOOR + 100_000)
    seen = []

    def attempt():
        table = jobs(tmp_path, space, ("kept", "a", "b"), 10_000)
        table.budget = DiskBudget(tmp_path, statvfs=space, pool=lambda _: "shared")

        def work(name, token, stop):
            seen.append(name)
            if name == "a":
                private = tmp_path / name
                private.mkdir(exist_ok=True)
                scratch = private / "scratch"
                scratch.write_bytes(b"x" * 16384)
                growth = scratch.stat().st_blocks * 512
                assert growth > 10_000
                try:
                    table.check_disk(30_000, token)
                    assert table.read()["jobs"][name]["disk"]["bytes"] == growth + 30_000
                finally:
                    scratch.unlink()
            out = tmp_path / (name + ".o3cs")
            store.write_store(out, {"meta": name}, check=lambda n: table.check_disk(n, token))
            return out, {}

        return run(table, work), table.read()["jobs"]

    space.free = FLOOR + 29_999
    status, rows = attempt()
    assert status["status"] == "disk_floor" and seen == ["kept", "a"]
    assert rows["a"]["attempts"] == 0 and "disk" not in rows["a"]
    assert "grow" in rows["a"]["error"]
    space.free = FLOOR + 100_000
    status, final = attempt()
    assert status["done"] == 3 and "status" not in status
    assert seen == ["kept", "a", "a", "b"]
    assert rows["kept"] == final["kept"]
    assert all(r["sha256"] == C.sha256_file(Path(r["output"])) for r in final.values())


def test_grow_claim_competes_and_is_atomic(tmp_path, monkeypatch):
    from compiler.web.diskbudget import DiskFloor
    space = Space(FLOOR + 100_000)
    first, other = [jobs(tmp_path, space, ("a", "b", "c"), 10_000) for _ in range(2)]
    assert first.claim("one") == "a" and other.claim("two") == "b"
    original = first.path.read_bytes()
    space.free = FLOOR + 39_999
    with pytest.raises(DiskFloor):
        first.check_disk(30_000, "one")
    assert first.path.read_bytes() == original
    space.free = FLOOR + 49_999

    def full(*args):
        raise OSError(errno.ENOSPC, "ledger full")

    with monkeypatch.context() as m:
        m.setattr(os, "replace", full)
        with pytest.raises(OSError, match="ledger full"):
            first.check_disk(30_000, "one")
    assert first.path.read_bytes() == original and not list(tmp_path.glob("*.tmp"))
    first.check_disk(30_000, "one")
    with pytest.raises(DiskFloor):
        other.claim("three")
    other.check_disk(10_000, "two")
    assert other.read()["jobs"]["a"]["disk"]["bytes"] == 30_000


def test_shared_pool_layout(tmp_path, monkeypatch):
    from compiler.web import diskbudget as D
    work, out = tmp_path / "work", tmp_path / "out"
    work.mkdir()
    out.mkdir()
    ids = {D.HOME: 1, work: 2, out: 3}
    pools = {p: "shared" for p in ids}
    space = Space(FLOOR + 30_000)
    monkeypatch.setattr(D, "_pool_id", pools.get, raising=False)
    budget = D.DiskBudget(work, device=ids.get, statvfs=space)
    budget.check(30_000)
    with pytest.raises(D.DiskFloor):
        budget.check(30_001)
    with pytest.raises(D.DiskFloor):
        with budget.stitch_reservation(out, 30_001, 0):
            pytest.fail("output in another subvolume escaped the home floor")
    rows = {"a": dict(state="building", owner=C.job_owner("live"), disk=budget.reserve("a", 20_000, {}))}
    budget.check(10_000, rows, path=out)
    with pytest.raises(D.DiskFloor):
        budget.check(10_001, rows, path=out)
    with budget.stitch_reservation(out, 20_000, 0):
        with pytest.raises(D.DiskFloor):
            budget.check(10_001)
        pools[out] = "replaced"
        with pytest.raises(D.DiskFloor):
            budget.check(0)
    pools[work] = "replaced"
    with pytest.raises(D.DiskFloor):
        budget.check(0)


@pytest.mark.parametrize("unknown", ["work", "output"])
def test_unknown_pool_refused(tmp_path, monkeypatch, unknown):
    from compiler.web import diskbudget as D
    work, out = tmp_path / "work", tmp_path / "out"
    work.mkdir()
    out.mkdir()
    bad = work if unknown == "work" else out
    monkeypatch.setattr(D, "_pool_id", lambda p: None if p == bad else "known", raising=False)
    with pytest.raises(D.DiskFloor, match="pool"):
        D.DiskBudget(work, statvfs=Space(FLOOR * 2)).check(1, path=out)


def test_reboot_reclaims_job_with_reused_pid_and_start(tmp_path):
    table = jobs(tmp_path, Space(FLOOR + 19_999), amount=10_000)
    assert table.claim("first") == "a"
    doc = table.read()
    owner = doc["jobs"]["a"]["owner"]
    owner["boot_id"] = "previous-boot"
    assert not C.owner_alive(owner)
    assert C.owner_alive(dict(owner, host="foreign"))
    C.atomic_write(table.path, json.dumps(doc).encode())
    assert table.claim("again") == "a"
    assert table.read()["jobs"]["a"]["owner"]["boot_id"] == Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    assert table.recover() == []


def test_grow_claim_with_ample_space_keeps_admission_open(tmp_path):
    table = jobs(tmp_path, Space(FLOOR + 10**12), ("a", "b"), 1)

    def work(name, token, stop):
        out = tmp_path / (name + ".o3cs")
        store.write_store(out, {"meta": name}, check=lambda n: table.check_disk(n, token))
        return out, {}

    result = run(table, work)
    assert result["done"] == 2 and "status" not in result


def test_work_layout_rejects_nested_mount(tmp_path, monkeypatch):
    from compiler.web import diskbudget as D
    work = tmp_path / "test work"
    work.mkdir()
    monkeypatch.setattr(D, "_mount_points", lambda: [work, work / "tmp" / "a"], raising=False)
    with pytest.raises(D.DiskFloor, match="nested mount"):
        with D.run_lock(work):
            pytest.fail("unaccounted child filesystem")
    monkeypatch.setattr(D, "_mount_points", lambda: [work, work.parent, tmp_path / "test worker"])
    with D.run_lock(work):
        pass


def test_linux_pool_probe(tmp_path, monkeypatch):
    import ctypes
    import fcntl
    from compiler.web import diskbudget as D

    def btrfs(fd, info):
        info[0] = 0x9123683e
        return 0

    identity = bytes(range(16))

    def info(fd, request, buf):
        assert request == 0x8400941f and len(buf) == 1024
        return bytes(16) + identity + bytes(992)

    monkeypatch.setattr(ctypes, "CDLL", lambda _: SimpleNamespace(fstatfs=btrfs))
    monkeypatch.setattr(fcntl, "ioctl", info)
    assert D._pool_id(tmp_path) == "btrfs:" + identity.hex()
    identity = bytes(16)
    assert D._pool_id(tmp_path) is None

    def unavailable(*args):
        raise OSError(errno.EPERM, "FS_INFO unavailable")

    monkeypatch.setattr(fcntl, "ioctl", unavailable)
    with pytest.raises(D.DiskFloor, match="pool"):
        D.DiskBudget(tmp_path)


def test_output_layout_and_mount_escapes(tmp_path, monkeypatch):
    from io import BytesIO
    from compiler.web import diskbudget as D
    out = tmp_path / "a site"
    work = tmp_path / "work"
    work.mkdir()
    point = os.fsencode(out).replace(b" ", rb"\040")
    with monkeypatch.context() as m:
        m.setattr(D, "open", lambda *_: BytesIO(b"1 0 0:1 / " + point + b" rw - tmpfs none rw\n"), raising=False)
        points = list(D._mount_points())
    assert points == [out]
    monkeypatch.setattr(D, "_mount_points", lambda: points)
    with pytest.raises(D.DiskFloor, match="mount"):
        with D.run_lock(work, output=out):
            pytest.fail("attempted to exchange a mount point")
