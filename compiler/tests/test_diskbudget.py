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
        return DiskBudget(path, statvfs=self, device=lambda p: 1, **kw)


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
    budget = DiskBudget(tmp_path, device=dev, statvfs=lambda p: (home if dev(p) == 1 else other)(p), guard_bytes=10)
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
    assert cli.main(["city-build", "--region", "dummy", "--work", str(tmp_path)]) == 3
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
    if budget.dev != budget.home:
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
    budget.statvfs = lambda p: Space(9999 + (FLOOR if budget.device(p) == budget.home else 0))(p)
    with pytest.raises(DiskFloor):
        table.check_disk()
    assert table.summary()["building"] == 1
