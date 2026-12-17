"""CITY-3 offline. Only synthetic inputs and the excluded square proof."""
import hashlib
import json

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from compiler import attribution, terms
from compiler.tests.test_city_format2 import city as synthetic_site, read_site
from compiler.real import pipeline_real, sources
from compiler.web import chunks, city, manifest, store, stream
from compiler.web.city import coverage
from tools import city_mosaic as m, city_register as reg


def test_square_refused():
    path = city.REPO / ".scratch-city2/proof-square/derived/city2/receipt.json"
    if not path.exists():
        pytest.skip("local CITY-2 proof unavailable")
    with pytest.raises(ValueError, match="proof"):
        reg.inspect(path)


def raster(path, data, scale):
    with rasterio.open(path, "w", driver="GTiff", width=data.shape[1], height=data.shape[0],
                       count=1, dtype="float32", transform=from_origin(360000, 4350000, 1/scale, 1/scale),
                       crs="EPSG:26918" if scale == 1 else "EPSG:6347", nodata=m.ND if scale == 1 else None) as ds:
        ds.write(data, 1)


def row(name, start, end):
    return dict(name=name, core=[start, 0, end, 4],
                box_mm=[360000000 + start*1000, 4349996000, 360000000 + end*1000, 4350000000])


@pytest.mark.parametrize("kind", ["empty", "lidar", "shore", "pier", "osm", "water", "halo"])
def test_exact_box(tmp_path, kind):
    dem = np.full((4, 8), m.ND, np.float32)
    dem[0, 4] = 0
    lidar = np.full((8, 16), np.nan, np.float32)
    if kind == "lidar":
        lidar[-1, 7] = 0
    raster(tmp_path / "dtm.tif", dem, 1)
    raster(tmp_path / "lidar_surface.tif", lidar, 2)
    region = dict(crs_epsg=6347, bbox_mm=row("all", 0, 8)["box_mm"],
                  inputs={k: {"path": v} for k, v in m.FILES.items()})
    obs = {"piers": [], "band": {"cells": [[3, 3, 0, 1]] if kind == "shore" else []}}
    if kind == "pier":
        obs["piers"].append({"cells": [[0, 0, 1, 1]]})
    elements = []
    if kind in ("osm", "water"):
        from pyproj import Transformer
        conv = Transformer.from_crs(6347, 4326, always_xy=True)
        points = [dict(zip(("lon", "lat"), conv.transform(360000+x, 4349998))) for x in (-5, 10)]
        tags = {"highway": "primary"}
        if kind == "water":
            # The polygon encloses the box with no vertices inside.
            points = [dict(zip(("lon", "lat"), conv.transform(360000+x, 4349996+y)))
                      for x, y in [(-1, -1), (10, -1), (10, 6), (-1, 6), (-1, -1)]]
            tags = {"natural": "water"}
        elements = [dict(type="way", id=1, geometry=points, tags=tags)]
    (tmp_path / "osm.json").write_bytes(m.encode(dict(elements=elements)))
    a, b = row("a", 0, 4), row("b", 4, 8)
    if kind == "halo":
        a["box_mm"][2] += 1000
    plan = coverage.partition(region, tmp_path, [a, b], obs)
    assert plan["active"] == ([b] if kind == "empty" else [a, b])
    assert plan["void"] == ([a] if kind == "empty" else [])
    if kind == "empty":
        with pytest.raises(city.CityError, match="empty"):
            coverage.partition(region, tmp_path, [a], obs)
        with pytest.raises(stream.StitchError, match="missing"):
            stream.open_stores(tmp_path, [b["name"]])


def test_stale_and_missing_active(tmp_path):
    table = chunks.JobTable(tmp_path / "jobs.json")
    a, b = row("a", 0, 4), row("b", 4, 8)
    plan = manifest.digest(dict(active=[b], void=[a]))
    table.init(["b"], plan)
    with pytest.raises(chunks.ChunkError, match="another chunk plan"):
        table.init(["b"], manifest.digest(dict(active=[b], void=[])))
    path = tmp_path / "b.o3cs"
    store.write_store(path, {"meta": {"chunk": "b"}})
    assert table.claim("test") == "b"
    table.done("b", "test", path, {})
    stores = stream.open_stores(tmp_path, ["b"])
    _, digest = stream._store_hashes(tmp_path, ["b"], stores)
    assert digest == manifest.digest({"plan": plan, "stores": [("b", chunks.sha256_file(path))]})
    with pytest.raises(stream.StitchError, match="different chunks"):
        stream._store_hashes(tmp_path, [], [])
    path.unlink()
    with pytest.raises(stream.StitchError, match="missing"):
        stream.open_stores(tmp_path, ["b"])
    assert table.recover() == [("b", "done output missing or changed")]


def test_receipt_identity():
    root = city.REPO / ".scratch-city2/proof-square/derived/city2"
    if not root.exists():
        pytest.skip("local CITY-2 proof unavailable")
    record = json.loads((root / "receipt.json").read_bytes())
    for key in record["products"]:
        products = dict.fromkeys(m.FILES, "b"*64)
        products[key] = record["products"][key]
        with pytest.raises(ValueError, match="proof"):
            reg.reject_proof(products)


def test_products_and_pinned_registry(tmp_path):
    region = m.frame(city.load_config(), "city")
    for name, spec in region["inputs"].items():
        spec["sha256"] = hashlib.sha256(name.encode()).hexdigest()
    before = terms.TermsRegistry.load()
    reg.write_registry(tmp_path, region, "a"*64, "b"*64, None)
    path = tmp_path / "registry.json"
    after = terms.TermsRegistry.load(path)
    assert (tmp_path / "snapshots" / (chunks.sha256_file(path)+".json")).read_bytes() == path.read_bytes()
    for name, spec in region["inputs"].items():
        sid, sha = spec["source_id"], spec["sha256"]
        tid, = after.terms_for_source(sid)
        assert before.terms_for_source(sid) == (tid,)
        after.check_product(sid, sha, name)
        if name == "osm":
            assert after.records[tid] == before.records[tid]
            continue
        with pytest.raises(ValueError, match="UNKNOWN_TERMS"):
            before.check_product(sid, sha, name)
        with pytest.raises(ValueError, match="UNKNOWN_TERMS"):
            after.check_product(sid, "0"*64, name)
        assert after.records[tid]["products"][:len(before.records[tid]["products"])] == before.records[tid]["products"]
    assert sum(len(r.get("products", [])) for r in after.records.values()) == 3 + sum(
        len(r.get("products", [])) for r in before.records.values())


@pytest.fixture
def bundle(tmp_path, monkeypatch):
    """The real CITY-2 writers, with a tiny synthetic frame and two synthetic source files."""
    cfg = city.load_config()
    cfg["frame_box_mm"] = row("all", 0, 8)["box_mm"]
    monkeypatch.setattr(city, "load_config", lambda *a: cfg)
    monkeypatch.setattr(coverage, "load_config", city.load_config)
    monkeypatch.setattr(reg, "FRAME", cfg["frame_box_mm"])
    monkeypatch.setattr(reg, "COUNTS", {"dem1m": 1, "lidar": 1})
    source = tmp_path / m.OSM
    source.parent.mkdir(parents=True)
    source.write_bytes(m.encode({"elements": []}))
    meta = dict(tiles=1, sha256=m.sha(source), bytes=source.stat().st_size, attribution="synthetic",
                osm_base_min_max=["start", "end"])
    m.side(source).write_bytes(m.encode(meta))
    monkeypatch.setattr(m, "OSM_SIDE", m.sha(m.side(source)))
    tiles = source.parent.parent / "osm_tiles"
    tiles.mkdir()
    (tiles / "MANIFEST.json").write_bytes(m.encode({"status": "ALL TILES OK", "tiles": {
        "one": {"status": "ok", "url": "https://example.invalid/osm"}}}))
    pdal = tmp_path / "envs/pdal/.pixi/envs/default/bin/pdal"
    pdal.parent.mkdir(parents=True)
    pdal.write_bytes(b"fixture")
    groups, catalogue = {}, {}
    for kind, filename in [("dem1m", "a.tif"), ("lidar", "b.laz")]:
        path = tmp_path / "downloads/city-stage2" / kind / filename
        path.parent.mkdir(parents=True)
        path.write_bytes(filename.encode())
        xml = path.with_suffix(".xml")
        xml.write_bytes(b"<doc><accconst>fixture</accconst><useconst>fixture</useconst></doc>")
        groups[kind] = [m.Tile(path, (), (), m.sha(path), m.sha(xml))]
        catalogue["lpc" if kind == "lidar" else kind] = {
            filename: dict(project=m.SURVEY, url="https://example.invalid/"+filename, bytes=len(filename))}
    monkeypatch.setattr(m, "inventory", lambda root, k, box: groups[k])
    cat = tmp_path / "derived/data4_2026-12-16/coverage_buf0.json"
    cat.parent.mkdir(parents=True)
    cat.write_bytes(m.encode(catalogue))
    folder = tmp_path / "derived/city2"
    folder.mkdir()
    region = m.frame(cfg, "city")
    plan = m.bind(folder, m.encode(m.identity(region, pdal, cfg)), None)
    dem = np.full((4, 8), m.ND, np.float32)
    dem[0, 4] = 1
    raster(folder / "dtm.tif", dem, 1)
    raster(folder / "lidar_surface.tif", np.full((8, 16), np.nan, np.float32), 2)
    (folder / "osm.json").write_bytes(source.read_bytes())
    m.side(folder / "osm.json").write_bytes(m.encode(dict(meta, file="osm.json", licence_id="ODbL-1.0",
                                                         source_version="start..end")))
    obs = dict(schema="o3e.shore_obs", schema_version=1, region=region["name"], piers=[], band={"cells": []},
               grid=dict(cols=8, rows=4, x0_mm=360000000, y1_mm=4350000000, res_mm=1000),
               inputs=dict(osm_sha256=m.sha(source), laz_manifest_sha256=m.PINS["lidar"]))
    (folder / "shore_obs.json").write_bytes(m.encode(obs))
    m.declare(region, folder, tmp_path, tmp_path, groups, plan, None)
    (folder / "region.json").write_bytes(m.encode(region))
    rec = dict(plan=plan, region=m.sha(folder / "region.json"), dem=dict(missing=31, empty_blocks=[]),
               sources=reg.COUNTS, products={k: m.sha(folder / fn) for k, fn in m.FILES.items()},
               sidecars={fn: m.sha(m.side(folder / fn)) for fn in m.FILES.values()}, accepted=0, band=0)
    receipt = folder / "receipt.json"
    receipt.write_bytes(m.encode(rec))
    return receipt


@pytest.mark.parametrize("key", ["plan", "region", "dem", "products", "sources", "sidecars", "band", "accepted"])
def test_wrong_receipt(bundle, key):
    record = reg.read(bundle)
    if isinstance(record[key], dict):
        record[key].pop(next(iter(record[key])))
    else:
        record[key] = "a"*64
    bundle.write_bytes(m.encode(record))
    with pytest.raises(ValueError):
        reg.inspect(bundle)


def test_registration_end_to_end(bundle, tmp_path, monkeypatch, capsys):
    from compiler.web import __main__ as cli
    inspected = reg.inspect(bundle)
    reviewed = reg.digest(m.encode(inspected[-1]))
    dest = tmp_path / coverage.VIEW
    with pytest.raises(ValueError, match="review"):
        reg.prepare(inspected, "bad")
    assert not dest.exists()
    with monkeypatch.context() as patch:
        def interrupt(*args):
            raise OSError("interruption")
        patch.setattr(reg, "write_registry", interrupt)
        with pytest.raises(OSError, match="interruption"):
            reg.prepare(inspected, reviewed)
        assert not dest.exists()
    result = reg.prepare(inspected, reviewed)
    region_path = dest / "region.json"
    view = reg.read(region_path)
    assert result["active"] and m.sha(dest / "review.json") == reviewed
    assert reg.read(bundle)["region"] == m.sha(bundle.parent / "region.json")
    registry = terms.TermsRegistry.load(dest / "registry.json")
    monkeypatch.setitem(sources._TERMS, "r", registry)
    assert len(pipeline_real.declared_inputs(view, tmp_path)) == 4
    for name, spec in view["inputs"].items():
        _, side = attribution._sidecar(tmp_path / spec["path"], name)
        t, = registry.terms_for_source(spec["source_id"])
        pinned = attribution._Pinned(registry, registry)
        up = attribution._upstream(side, tmp_path, registry.records[t], pinned, name, set(), [])
        assert (len(up) == 1 and up[0]["urls"]) if name != "osm" else attribution._urls(side)
    monkeypatch.setattr(terms, "REGISTRY_PATH", dest / "registry.json")
    args = ["--region", str(region_path), "--data-root", str(tmp_path)]
    assert cli.main(["plan", "--table", *args]) == 0
    plan = json.loads(capsys.readouterr().out)
    assert len(plan["table"]) == result["active"]
    calls = []
    monkeypatch.setattr(chunks, "build_run", lambda *a, **kw: calls.append(kw["city"]))
    monkeypatch.setattr(chunks, "dirty_overlay", lambda: [])
    build = ["city-build", *args, "--work", str(tmp_path / "work")]
    with monkeypatch.context() as patch:
        patch.setattr(coverage.subprocess, "check_output", lambda *a: b"wrong")
        assert cli.main(build) == 1 and not calls
    monkeypatch.setattr(coverage.subprocess, "check_output", lambda *a: terms.REGISTRY_PATH.read_bytes())
    assert cli.main(build) == 0
    assert not calls[0]["snap"] and calls[0]["chunks"] == plan["table"]
    assert calls[0]["version_lock"] and set(calls[0]["disk_requests"]) == {c["name"] for c in plan["table"]}
    (dest / "coverage.json").write_bytes(m.encode(dict(active=[], void=plan["table"])))
    assert cli.main(build) == 1
    assert len(calls) == 1


def test_sparse_manifest(synthetic_site, tmp_path, monkeypatch):
    """The actual format-2 writer sees only the expected jobs. No placeholder for the void."""
    from compiler.web import build
    # The shell's source tree and output must be separate even when TMPDIR is inside the checkout.
    repo = tmp_path / "source"
    repo.mkdir()
    (repo / "LICENSE").write_bytes((build.REPO / "LICENSE").read_bytes())
    monkeypatch.setattr(build, "REPO", repo)
    work = tmp_path / "work"
    names = ["sw", "se", "nw"]
    (work / "ne.o3cs").unlink()
    (work / "run.json").write_bytes(m.encode(dict(city={}, grid=[0, 0], chunks=[dict(name=n) for n in names])))
    plan = manifest.digest(dict(active=names, void=["ne"]))
    table = chunks.JobTable(work / "jobs.json")
    table.init(names, plan)
    for name in names:
        assert table.claim("test") == name
        table.done(name, "test", work / (name+".o3cs"), {})
    synthetic_site(instr_format=2, chunk_names=names)
    base, index = read_site(tmp_path / "site")
    stores = [(n, m.sha(work / (n+".o3cs"))) for n in names]
    assert index["manifest"]["store_plan_sha256"] == manifest.digest(dict(plan=plan, stores=stores))
    nodes = {n["id"] for n in index["nodes"]}
    assert "2_1_1" not in nodes
    assert all(set(n["children"]) <= nodes for n in index["nodes"])
    assert not any(path.name.startswith("2_1_1.") for path in (base / "o").iterdir())
    with pytest.raises(stream.StitchError, match="missing chunks"):
        synthetic_site(instr_format=2, chunk_names=names+["ne"])
    (work / "sw.o3cs").unlink()
    with pytest.raises(stream.StitchError, match="missing"):
        synthetic_site(instr_format=2, chunk_names=names)


def test_stitch_needs_same_registration(tmp_path):
    active = [dict(row("b", 4, 8), city3_region="a"*64)]
    plan = dict(active=active, void=[row("a", 0, 4)])
    run = tmp_path / "run.json"
    run.write_bytes(m.encode(dict(chunks=active)))
    assert coverage.stitch_names(tmp_path, plan) == ["b"]
    with pytest.raises(city.CityError):
        coverage.stitch_names(tmp_path, None)
    for bad in ([], [dict(active[0], city3_region="b"*64)], [dict(active[0], core=[3, 0, 8, 4])]):
        run.write_bytes(m.encode(dict(chunks=bad)))
        with pytest.raises(city.CityError):
            coverage.stitch_names(tmp_path, plan)


def test_changed_sidecar_after_inspection(bundle, tmp_path):
    inspected = reg.inspect(bundle)
    path = m.side(bundle.parent / "lidar_surface.tif")
    path.write_bytes(m.encode(dict(reg.read(path), attribution="changed")))
    with pytest.raises(ValueError, match="sidecar"):
        reg.prepare(inspected, reg.digest(m.encode(inspected[-1])))
    assert not (tmp_path / coverage.VIEW).exists()


def test_parent_to_real_crop_registry(bundle, tmp_path, monkeypatch):
    """Stand in only for git archive HEAD and rev-parse. Run the real crop and terms consumers."""
    import io
    import subprocess
    import tarfile
    from types import SimpleNamespace

    inspected = reg.inspect(bundle)
    reg.prepare(inspected, reg.digest(m.encode(inspected[-1])))
    dest = tmp_path / coverage.VIEW
    region = reg.read(dest / "region.json")
    chunk = row("b", 4, 8)
    sub, products = chunks.chunk_region(region, chunk, tmp_path, "cuts", {"elements": []})
    chunks.verify_crops(region, chunk, sub, tmp_path)
    assert len(products) == 3
    archive = io.BytesIO()
    with tarfile.open(fileobj=archive, mode="w") as tar:
        tar.add(dest / "registry.json", arcname="compiler/terms/registry.json")
    run = subprocess.run

    def git(cmd, **kw):
        if cmd[0] != "git":
            return run(cmd, **kw)
        assert cmd[3] in ("archive", "rev-parse")
        return SimpleNamespace(stdout=archive.getvalue() if cmd[3] == "archive" else "fixture")

    monkeypatch.setattr(subprocess, "run", git)
    repo = chunks.scratch_repo(tmp_path / "work", products)
    reg_path = repo / "compiler/terms/registry.json"
    monkeypatch.setitem(sources._TERMS, "r", terms.TermsRegistry.load(reg_path))
    assert len(pipeline_real.declared_inputs(sub, tmp_path)) == 4
    sid, sha, _ = products[0]
    with pytest.raises(chunks.ChunkError, match="parent"):
        chunks.scratch_repo(tmp_path / "bad", [(sid, sha, "0"*64)])
