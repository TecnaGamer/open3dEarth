"""CITY-3 offline. Only synthetic inputs and the excluded square proof."""
import hashlib
import json

import numpy as np
import pytest
import rasterio
import shapely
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
            # Partial coverage, with no vertices inside.
            points = [dict(zip(("lon", "lat"), conv.transform(360000+x, 4349996+y)))
                      for x, y in [(-1, -1), (3, -1), (3, 6), (-1, 6), (-1, -1)]]
            tags = {"natural": "water"}
        elements = [dict(type="way", id=1, geometry=points, tags=tags)]
    (tmp_path / "osm.json").write_bytes(m.encode(dict(elements=elements)))
    a, b = row("a", 0, 4), row("b", 4, 8)
    if kind == "halo":
        a["box_mm"][2] += 1000
    polygon = shapely.box(360000, 4349996, 360008, 4350000)
    plan = coverage.partition(region, tmp_path, [a, b], obs, polygon)
    assert plan["active"] == ([b] if kind == "empty" else [a, b])
    assert plan["void"] == ([a] if kind == "empty" else [])
    if kind == "empty":
        with pytest.raises(city.CityError, match="empty"):
            coverage.partition(region, tmp_path, [a], obs, polygon)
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
    from pyproj import Transformer
    conv = Transformer.from_crs(6347, 4326, always_xy=True)
    ring = [dict(zip(("lon", "lat"), conv.transform(360000+x, 4349996+y)))
            for x, y in [(0, 0), (8, 0), (8, 4), (0, 4), (0, 0)]]
    relation = dict(type="relation", id=133345, members=[dict(type="way", role="outer", geometry=ring)],
                    tags=dict(name="Baltimore", boundary="administrative", type="boundary", admin_level="6"))
    source.write_text(json.dumps(dict(elements=[relation]), separators=(",", ":")))
    monkeypatch.setattr(coverage, "OSM_SHA", m.sha(source))
    density = tmp_path / coverage.DENSITY
    density.parent.mkdir(parents=True)
    density.write_bytes(m.encode(dict(cell_m=128, counts=[[[0, 0], 3]])))
    monkeypatch.setattr(coverage, "DENSITY_SHA", m.sha(density))
    monkeypatch.setattr(reg, "SIGNOFF", tmp_path / "reviews/CITY-4-terms.json")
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
    identity = m.identity(region, pdal, cfg)
    monkeypatch.setattr(reg, "PRODUCER_CODE", manifest.digest(identity["code"]))
    plan = m.bind(folder, m.encode(identity), None)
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


def fixture_approval(inspected):
    reviewed = reg.digest(m.encode(inspected[-1]))
    assert reg.SIGNOFF == inspected[0] / "reviews/CITY-4-terms.json"
    reg.SIGNOFF.parent.mkdir(exist_ok=True)
    reg.SIGNOFF.write_bytes(m.encode(dict(review_sha256=reviewed, reader="synthetic",
                                         date="2026-12-17", decision="ACCEPT")))
    return reviewed


def test_registration_end_to_end(bundle, tmp_path, monkeypatch, capsys):
    from compiler.web import __main__ as cli
    inspected = reg.inspect(bundle)
    reviewed = fixture_approval(inspected)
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
    assert view["params"]["city_m3v_absence"]["observation"] == "veg_obs"
    assert reg.read(dest / "signoff.json") == reg.read(reg.SIGNOFF)
    for side in (dest / "raw").glob("*.provenance.json"):
        doc = reg.read(side)
        assert doc["label"] == "DEDUCED" and doc["review_sha256"] == reviewed and doc["basis"]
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
    assert plan["no_terrain"] == [] and result["no_terrain"] == 0 and not plan["no_terrain_proof"]
    assert plan["water_only"] == [] and result["water_only"] == 0
    # Both the opt-in and the entire evidence document are behind the registration pin.
    original = region_path.read_bytes()
    changed = reg.read(region_path)
    del changed["params"]["city_m3v_absence"]
    region_path.write_bytes(m.encode(changed))
    with pytest.raises(city.CityError, match="unregistered"):
        coverage.registered(city.load_config(), region_path, tmp_path)
    region_path.write_bytes(original)
    saved = (dest / "coverage.json").read_bytes()
    for omission in ("water_only", "no_terrain"):
        changed = manifest.loads(saved)
        changed[omission].append(changed["active"].pop())
        (dest / "coverage.json").write_bytes(m.encode(changed))
        with pytest.raises(city.CityError, match="changed city coverage"):
            coverage.registered(city.load_config(), region_path, tmp_path)
    (dest / "coverage.json").write_bytes(saved)
    assert len(plan["table"]) == result["active"]
    assert plan["sources"]["density"] == dict(path=coverage.DENSITY, sha256=coverage.DENSITY_SHA)
    assert plan["sources"]["boundary"]["relation"] == 133345
    assert any(c["n_box"] > 0 for c in plan["table"])
    calls = []
    monkeypatch.setattr(chunks, "build_run", lambda *a, **kw: calls.append(kw["city"]))
    monkeypatch.setattr(chunks, "dirty_overlay", lambda: [])
    build = ["city-build", *args, "--work", str(tmp_path / "work")]
    with monkeypatch.context() as patch:
        patch.setattr(coverage.subprocess, "check_output", lambda *a: b"wrong")
        assert cli.main(build) == 1 and not calls
    monkeypatch.setattr(coverage.subprocess, "check_output", lambda *a: terms.REGISTRY_PATH.read_bytes())
    assert cli.main(build) == 0
    assert calls[0]["outside_city"] == plan["outside_city"]
    with monkeypatch.context() as patch:
        patch.setattr(chunks, "dirty_overlay", lambda: ["compiler/adapters/beamng/release.py"])
        assert cli.main(build) == 1 and len(calls) == 1  # REV-CITY-4 N2: a registered build never runs uncommitted code
    for name in [coverage.DENSITY, coverage.OSM]:
        path = tmp_path / name
        original = path.read_bytes()
        path.write_bytes(original+b" ")
        assert cli.main(build) == 1 and len(calls) == 1
        path.write_bytes(original)
    assert not calls[0]["snap"] and calls[0]["chunks"] == plan["table"]
    assert calls[0]["version_lock"] and set(calls[0]["disk_requests"]) == {c["name"] for c in plan["table"]}
    (dest / "coverage.json").write_bytes(m.encode(dict(active=[], void=plan["table"])))
    assert cli.main(build) == 1
    assert len(calls) == 1


def test_sparse_manifest(synthetic_site, tmp_path, monkeypatch):
    """The actual format-2 writer sees only active jobs and records the two distinct omissions."""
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
    plan = manifest.digest(dict(active=names, no_terrain=["ne"], water_only=["sea"]))
    table = chunks.JobTable(work / "jobs.json")
    table.init(names, plan)
    for name in names:
        assert table.claim("test") == name
        table.done(name, "test", work / (name+".o3cs"), {})
    synthetic_site(instr_format=2, chunk_names=names, water_only=["sea"], no_terrain=["ne"])
    base, index = read_site(tmp_path / "site")
    stores = [(n, m.sha(work / (n+".o3cs"))) for n in names]
    assert index["manifest"]["water_only"] == ["sea"]
    assert index["manifest"]["no_terrain"] == ["ne"]
    for invalid in (["sw"], ["sea"], ["ne", "ne"]):
        with pytest.raises(stream.StitchError, match="no_terrain"):
            synthetic_site(instr_format=2, chunk_names=names, water_only=["sea"], no_terrain=invalid)
    with pytest.raises(stream.StitchError, match="water"):
        synthetic_site(instr_format=2, chunk_names=names, water_only=["sw"])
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
        reg.prepare(inspected, fixture_approval(inspected))
    assert not (tmp_path / coverage.VIEW).exists()


def test_parent_to_real_crop_registry(bundle, tmp_path, monkeypatch):
    """Stand in only for git archive HEAD and rev-parse. Run the real crop and terms consumers."""
    import io
    import subprocess
    import tarfile
    from types import SimpleNamespace

    inspected = reg.inspect(bundle)
    reg.prepare(inspected, fixture_approval(inspected))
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


def test_historical_producer(bundle, monkeypatch):
    """Registration can run in a newer consumer, without trusting a rewritten code map."""
    identity = m.identity

    def newer(*args):
        plan = identity(*args)
        plan["code"]["compiler.web.chunks"] = "f"*64
        return plan

    monkeypatch.setattr(m, "identity", newer)
    reg.inspect(bundle)
    path = bundle.parent / "plan.json"
    plan = reg.read(path)
    plan["code"]["compiler.web.chunks"] = "f"*64
    path.write_bytes(m.encode(plan))
    bundle.write_bytes(m.encode(dict(reg.read(bundle), plan=m.sha(path))))
    with pytest.raises(ValueError, match="producer"):
        reg.inspect(bundle)


def test_precut_pier_without_parent(bundle, tmp_path):
    from pyproj import Transformer
    conv = Transformer.from_crs(6347, 4326, always_xy=True)
    points = [dict(zip(("lon", "lat"), conv.transform(360000+x, 4349996+y)))
              for x, y in [(3, 1), (7, 1), (7, 3), (3, 3), (3, 1)]]
    cut = dict(elements=[dict(type="way", id=7, geometry=points, tags={"man_made": "pier", "building": "yes"})])
    osm = bundle.parent / "osm.json"
    osm.write_bytes(m.encode(cut))
    m.side(osm).write_bytes(m.encode(dict(reg.read(m.side(osm)), sha256=m.sha(osm))))
    region = reg.read(bundle.parent / "region.json")
    region["inputs"]["osm"]["sha256"] = m.sha(osm)
    obs = bundle.parent / "shore_obs.json"
    data = reg.read(obs)
    data["piers"] = [dict(key="way/7", cells=[[5, 1, 1, 1]], accepted=True)]
    obs.write_bytes(m.encode(data))
    chunk = row("b", 4, 8)
    chunks.chunk_region(region, chunk, tmp_path, "reference")
    osm.unlink()
    chunks.chunk_region(region, chunk, tmp_path, "cuts", cut)
    for name in ("shore_obs.json", "overpass.json"):
        actual = tmp_path / "cuts/b" / name
        assert actual.read_bytes() == (tmp_path / "reference/b" / name).read_bytes()
    assert reg.read(tmp_path / "cuts/b/shore_obs.json")["piers"][0]["accepted"]
    assert not reg.read(tmp_path / "cuts/b/overpass.json")["elements"]
    assert not (tmp_path / "cuts/b/.osm_src.json").exists()


def test_registration_requires_recorded_review(bundle, tmp_path, monkeypatch):
    inspected = reg.inspect(bundle)
    digest = reg.digest(m.encode(inspected[-1]))
    path = tmp_path / "reviews/CITY-4-terms.json"
    path.parent.mkdir()
    monkeypatch.setattr(reg, "SIGNOFF", path, raising=False)
    good = dict(review_sha256=digest, reader="synthetic", date="2026-12-17", decision="ACCEPT")
    for invalid in [None, dict(good, reader=" "), dict(good, date="2026-02-29"),
                    dict(good, review_sha256="1"*64), dict(good, decision="HOLD")]:
        if invalid is not None:
            path.write_bytes(m.encode(invalid))
        with pytest.raises(ValueError, match="sign-off"):
            reg.prepare(inspected, digest)
        assert not (tmp_path / coverage.VIEW).exists()


def test_outside_city_uses_final_box(tmp_path):
    dem = np.ones((4, 8), np.float32)
    raster(tmp_path / "dtm.tif", dem, 1)
    raster(tmp_path / "lidar_surface.tif", np.full((8, 16), np.nan, np.float32), 2)
    region = dict(crs_epsg=6347, bbox_mm=row("all", 0, 8)["box_mm"],
                  inputs={k: {"path": v} for k, v in m.FILES.items()})
    (tmp_path / "osm.json").write_bytes(m.encode(dict(elements=[])))
    outside, touch, cross = row("out", 0, 2), row("touch", 2, 4), row("cross", 4, 8)
    poly = shapely.box(360004, 4349997, 360006, 4349999)
    obs = dict(band=dict(cells=[]), piers=[])
    plan = coverage.partition(region, tmp_path, [outside, touch, cross], obs, poly)
    assert plan["outside_city"] == [outside] and plan["active"] == [touch, cross]
    outside["box_mm"][2] += 3000
    assert not coverage.partition(region, tmp_path, [outside, cross], obs, poly)["outside_city"]


def test_registered_ops_refusal(tmp_path):
    path = tmp_path / coverage.VIEW / "region.json"
    path.parent.mkdir(parents=True)
    path.write_bytes(m.encode(dict(city3={}, inputs={"edit": {"kind": "ops"}})))
    with pytest.raises(city.CityError, match="refuses ops"):
        coverage.registered(city.load_config(), path, tmp_path, building=True)


def test_budget_is_enforced():
    cfg = city.load_config()
    with pytest.raises(city.CityError, match="budget"):
        coverage.check_budget(cfg, [dict(name="over", n_box=2000)])
    with pytest.raises(city.CityError, match="budget"):
        coverage.check_budget(dict(cfg, mem_job_mb=9000), [dict(name="over", n_box=2000)])


def test_only_explicit_outside_owners(monkeypatch):
    from compiler import product_formats as pf
    from types import SimpleNamespace
    active = [row("active", 0, 4)]
    outside = [row("county", 4, 8)]
    with pytest.raises(chunks.ChunkError, match="no core"):
        chunks.owner_of(active, [[5, 1]])
    assert chunks.owner_of(active, [[1, 0], [4, 1]], outside_city=outside).tolist() == [0, -1]
    for xy in ([[8, 1]], [[4, 1], [2, 5]]):
        with pytest.raises(chunks.ChunkError, match="no core"):
            chunks.owner_of(active, xy, outside_city=outside)
    features = [dict(feature_id=x, **{"class": "building"}, triangles=[0, 1, 2],
                     positions_q=[x, 1, 0, x+1, 1, 0, x, 2, 0]) for x in [1, 5]]
    monkeypatch.setattr(pf, "read_features", lambda _: features)
    monkeypatch.setattr(chunks, "region_frame", lambda _: (None, SimpleNamespace()))
    monkeypatch.setattr(chunks, "site_local", lambda _, q: q.astype(float))
    assert chunks.owned_buildings(active, 0, {}, None, outside_city=outside) == {1: (0, 0)}
    with pytest.raises(chunks.ChunkError, match="no core"):
        chunks.owned_buildings(active, 0, {}, None)


def test_outside_halo_conversion(tmp_path, monkeypatch):
    """The outside building and nearby adapter faces must emit nothing."""
    from compiler import product_formats as pf
    wb = chunks.WB
    active, outside = [row("active", 0, 4)], [row("county", 4, 8)]
    region = dict(bbox_mm=[0, 0, 8000, 4000])
    chunk = dict(bbox_mm=[0, 0, 7000, 4000])
    monkeypatch.setattr(chunks, "region_frame", lambda _: (None, None))
    monkeypatch.setattr(chunks, "frame_map", lambda *args: (np.eye(3), np.zeros(3)))
    monkeypatch.setattr(chunks, "utm_affine", lambda *args, **kw: (np.eye(2), np.zeros(2)))
    monkeypatch.setattr(chunks, "site_local", lambda _, q: q.astype(float))
    tri = np.array([[0, 1, 2]])
    pos = np.array([[5., 1., 1.], [6., 1., 1.], [5., 2., 1.]])
    feature = {"class": "building", "external_keys": [], "triangles": tri, "positions_q": pos}
    monkeypatch.setattr(pf, "read_features", lambda _: [feature])
    monkeypatch.setattr(wb, "read_release", lambda _: dict(features=[("building", "brick", pos, tri)], materials={}))
    (tmp_path / "package/levels/one").mkdir(parents=True)
    monkeypatch.setattr(wb, "_json", lambda _: {})
    monkeypatch.setattr(wb, "_ndjson", lambda _: [dict(name="t", position=[0, 0, 0], shapeName="face.dae")])
    # These adapter centroids are in the active core but close to the outside footprint.
    monkeypatch.setattr(chunks, "read_visual", lambda _: {"brick": [
        (pos - [1.5, 0, 0], pos, pos[:, :2], tri)]})
    with pytest.raises(chunks.ChunkError, match="no core"):
        chunks.convert(active, 0, region, chunk, None, tmp_path, tmp_path)
    out = chunks.convert(active, 0, region, chunk, None, tmp_path, tmp_path, outside_city=outside)
    assert out["features"] == [] and out["recs"]["building"] == {}
    assert out["kept_tris"] == 0 and out["dropped_tris"] == 1 and not out["l2"]


@pytest.mark.parametrize("bad", ["open", "duplicate", "level", "inner"])
def test_invalid_boundary(bundle, tmp_path, monkeypatch, bad):
    path = tmp_path / coverage.OSM
    doc = reg.read(path)
    relation, = doc["elements"]
    if bad == "open":
        relation["members"][0]["geometry"].pop()
    elif bad == "duplicate":
        doc["elements"].append(relation)
    elif bad == "level":
        relation["tags"]["admin_level"] = "4"
    else:
        relation["members"][0]["role"] = "inner"
    path.write_text(json.dumps(doc, separators=(",", ":")))
    monkeypatch.setattr(coverage, "OSM_SHA", m.sha(path))
    with pytest.raises(city.CityError):
        coverage._boundary(path)


def test_no_dem_active_is_a_hard_error(tmp_path, monkeypatch):
    active = dict(row("required", 4, 8), core_m=256, rho=0.0)
    plan = dict(active=[active], outside_city=[], active_without_dem=["required"])
    monkeypatch.setattr(coverage, "registered", lambda *a, **kw: plan)
    monkeypatch.setattr(chunks, "dirty_overlay", lambda: [])
    monkeypatch.setattr(chunks, "build_run", lambda *a, **kw: pytest.fail("scheduled known terrain failure"))
    with pytest.raises(city.CityError, match="required"):
        coverage.build(city.DEFAULT, None, tmp_path, tmp_path, None)
    assert plan["active"] == [active]


@pytest.mark.parametrize("case", ["missing", "declared", "veg_obs", "partial", "other", "enabled", "corrupt", "reason", "stale"])
def test_city_release(tmp_path, case):
    from compiler import build, canon
    from compiler.tests.test_demo2 import make_release
    from beamng.release import Release, ReleaseError

    rel = make_release(tmp_path / "release")
    (rel / "markings.json").unlink()
    for name in build.OPTIONAL_RELEASE_FILES:
        if case != "partial" or name != "materials.json":
            (rel / name).unlink()
    for name in ("ownership.json", "provenance.json", "ledger.json"):
        (rel / name).write_bytes(b"{}")

    def entry(name):
        raw = (rel / name).read_bytes()
        return dict(digest=canon.digest_bytes(raw), size=len(raw))

    params = dict(instances=case == "enabled")
    if case != "missing":
        params["city_m3v_absence"] = dict(observation="veg_obs", reason="No vegetation observations for Baltimore City",
                                           products=list(build.OPTIONAL_RELEASE_FILES))
    if case == "reason":
        params["city_m3v_absence"]["reason"] = "unrelated"
    names = ["dtm", "lidar_surface", "shore_obs", "osm"] + (["veg_obs"] if case == "veg_obs" else [])
    region = "fellspoint" if case == "other" else "baltimore_city"
    config = dict(region=region, params=params, profile="generic", declarations={n: {} for n in names})
    doc = dict(schema="o3e.manifest", config=config, region=region, inputs=[dict(name=n) for n in names],
               products={k: entry(k) for k in build.RELEASE_FILES}, identity=dict(ledger=entry("ledger.json")))
    raw = m.encode(doc)
    (rel / "manifest.json").write_bytes(raw)
    rel = rel.rename(tmp_path / hashlib.sha256(raw).hexdigest())
    if case == "stale":
        (rel / "manifest.json").write_bytes(raw + b" ")
    if case == "corrupt":
        (rel / "ownership.json").unlink()
    if case != "declared":
        with pytest.raises(ReleaseError):
            Release(rel)
        return
    decoded = Release(rel)
    assert decoded.material_of["f-road-1"] and not list(decoded.instance_meshes())
    assert not any((rel / name).exists() for name in build.OPTIONAL_RELEASE_FILES)
    recorded = build.verify_release(rel)["manifest"]["config"]["params"]
    assert recorded["city_m3v_absence"] == params["city_m3v_absence"]


@pytest.mark.parametrize("case", ["empty", "returns", "shore", "pier", "building", "highway", "straddle", "gap", "hole", "restored"])
def test_water_only(tmp_path, case, monkeypatch):
    from pyproj import Transformer
    dem = np.full((4, 8), m.ND, np.float32)
    dem[0, 7] = 1
    lidar = np.full((8, 16), np.nan, np.float32)
    if case in ("returns", "straddle", "restored"):
        dem[1, 1] = lidar[2, 2] = 1
    raster(tmp_path / "dtm.tif", dem, 1)
    raster(tmp_path / "lidar_surface.tif", lidar, 2)
    region = dict(crs_epsg=6347, bbox_mm=row("all", 0, 8)["box_mm"],
                  inputs={k: {"path": v} for k, v in m.FILES.items()})
    obs = dict(piers=[], band=dict(cells=[[2, 2, 0, 1]] if case == "shore" else []))
    conv = Transformer.from_crs(6347, 4326, always_xy=True)

    def points(xy):
        return [dict(zip(("lon", "lat"), conv.transform(360000+x, 4349996+y))) for x, y in xy]

    end = 3.99 if case == "gap" else (2.99 if case == "restored" else 4.01)
    if case == "restored":
        obs["band"]["cells"] = [[3, 2, 10, 1]]
    elements = [dict(type="way", id=1, tags=dict(natural="water"),
                     geometry=points([(-1, -1), (end, -1), (end, 5), (-1, 5), (-1, -1)]))]
    if case == "hole":
        inner = points([(1, 1), (2, 1), (2, 2), (1, 2), (1, 1)])
        elements = [dict(type="relation", id=3, tags=dict(type="multipolygon", natural="water"), members=[
            dict(type="way", role="outer", geometry=elements[0]["geometry"]),
            dict(type="way", role="inner", geometry=inner)])]
    if case in ("pier", "building", "highway"):
        tags = dict(man_made="pier") if case == "pier" else {case: "yes"}
        xy = [(1, 1), (2, 2)] if case != "building" else [(1, 1), (1, 2), (2, 2), (1, 1)]
        elements.append(dict(type="way", id=2, tags=tags, geometry=points(xy)))
    (tmp_path / "osm.json").write_bytes(m.encode(dict(elements=elements)))
    a, b = row("a", 0, 4), row("b", 4, 8)
    poly = shapely.box(360001 if case == "straddle" else 360000, 4349996, 360008, 4350000)
    plan = coverage.partition(region, tmp_path, [a, b], obs, poly)
    if case in ("empty", "returns"):
        assert plan["active"] == [b] and plan["water_only"] == [a]
        proof = plan["water_proof"]["a"]
        assert proof["uncovered_m2"] == 0 and proof["dem_cells"] == proof["lidar_samples"] == int(case == "returns")
        assert not plan["active_without_dem"]
    elif case == "restored":
        assert plan["active"] == [a, b] and not plan["active_without_dem"]
    else:
        assert plan["active"] == [a, b] and not plan["water_only"]
        assert plan["active_without_dem"] == ["a"]
        monkeypatch.setattr(coverage, "registered", lambda *a, **kw: plan)
        with pytest.raises(city.CityError, match="cells: a"):
            coverage.build(city.DEFAULT, None, None, None, None)


def test_smoke_selection_keeps_full_owner_set():
    from tools import city_smoke
    plan = dict(active=[dict(name=n) for n in ("missing", "ready")], active_without_dem=["missing"],
                outside_city=[dict(name="outside")], water_only=[dict(name="water")])
    assert city_smoke.select(plan, "ready") == 1
    for name in ("outside", "missing", "water", "unknown"):
        with pytest.raises(city.CityError, match=name):
            city_smoke.select(plan, name)


@pytest.mark.parametrize("case", ["masked", "usable", "restored", "other", "outside", "reader_error"])
def test_no_terrain_requires_named_measured_loss(tmp_path, case, monkeypatch):
    from pyproj import Transformer
    from compiler.real import shore_surface
    a, b = row("c+56-56", 0, 4), row("required", 4, 8)
    monkeypatch.setattr(coverage, "TERRAIN_BOXES", {a["name"]: tuple(a["box_mm"])})
    if case == "other":
        a["name"] = "unapproved"
    region = dict(name="test", crs_epsg=6347, bbox_mm=row("all", 0, 8)["box_mm"],
                  params=dict(shore_surface=True),
                  inputs={k: dict(path=v, source_id=k, declaration={"file_crs_epsg": 26918})
                          for k, v in m.FILES.items()})
    dem = np.ones((4, 8), np.float32)
    raster(tmp_path / "dtm.tif", dem, 1)
    raster(tmp_path / "lidar_surface.tif", np.full((8, 16), np.nan, np.float32), 2)
    obs = dict(schema="o3e.shore_obs", schema_version=1, region="test", piers=[],
               grid=dict(x0_mm=360000000, y1_mm=4350000000, res_mm=1000, rows=4, cols=8),
               band=dict(cells=[[3, 2, 10, 1]] if case == "restored" else []))
    (tmp_path / "shore_obs.json").write_bytes(m.encode(obs))
    conv = Transformer.from_crs(6347, 4326, always_xy=True)

    def points(xy):
        return [dict(zip(("lon", "lat"), conv.transform(360000+x, 4349996+y))) for x, y in xy]

    end = 2.95 if case == "restored" else 4.01
    elements = [dict(type="way", id=1, tags=dict(highway="primary"), geometry=points([(1, 1), (2, 2)]))]
    if case != "usable":
        elements.append(dict(type="way", id=2, tags=dict(natural="water"),
                             geometry=points([(-1, -1), (end, -1), (end, 5), (-1, 5), (-1, -1)])))
    (tmp_path / "osm.json").write_bytes(m.encode(dict(elements=elements)))
    for spec in region["inputs"].values():
        spec["sha256"] = m.sha(tmp_path / spec["path"])
    for f in m.FILES.values():
        (tmp_path / (f+".provenance.json")).write_bytes(m.encode(dict(sha256=m.sha(tmp_path / f))))
    poly = shapely.box(360005 if case == "outside" else 360001, 4349996, 360008, 4350000)
    if case == "reader_error":
        def bad_obs(inp):
            raise ValueError("bad obs")
        monkeypatch.setattr(shore_surface, "load_obs", bad_obs)
        with pytest.raises(ValueError, match="bad obs"):
            coverage.partition(region, tmp_path, [a, b], obs, poly)
        return
    plan = coverage.partition(region, tmp_path, [a, b], obs, poly)
    assert plan["no_terrain"] == ([a] if case == "masked" else [])
    assert not plan["water_only"]
    assert plan["active_without_dem"] == (["unapproved"] if case == "other" else [])
    if case == "masked":
        proof = plan["no_terrain_proof"][a["name"]]
        assert proof["dem_cells"] == 16 and proof["usable_cells"] == 0
        assert proof["osm"]["highway"] == ["way/1"]
        assert plan["active"] == [b]
    elif case == "outside":
        assert plan["outside_city"] == [a]
    else:
        assert plan["active"] == [a, b] and not plan["no_terrain_proof"]


def test_worker_error_never_changes_coverage(monkeypatch, tmp_path):
    active = dict(row("required", 4, 8), core_m=256, rho=0.0)
    plan = dict(active=[active], outside_city=[], active_without_dem=[], no_terrain=[])
    monkeypatch.setattr(coverage, "registered", lambda *a, **kw: plan)
    monkeypatch.setattr(chunks, "dirty_overlay", lambda: [])

    def fail(*args, **kwargs):
        raise chunks.ChunkError("adapter failed")

    monkeypatch.setattr(chunks, "build_run", fail)
    with pytest.raises(chunks.ChunkError, match="adapter failed"):
        coverage.build(city.DEFAULT, None, tmp_path, tmp_path, None)
    assert plan["active"] == [active] and plan["no_terrain"] == []
