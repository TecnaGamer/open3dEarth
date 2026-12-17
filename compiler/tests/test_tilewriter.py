"""C-1a. Exercise the streaming interface, including both offline JS identity gates."""
import hashlib
import json
import shutil

import numpy as np
import pytest

from compiler.instr import container as K, geom_l0 as H
from compiler.ops.export_package import FoldedDenylist
from compiler.web import facades as FC, geoms as GM, objects5 as O5

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


@pytest.fixture
def tw():
    from compiler.web import tilewriter
    return tilewriter


def mats(x=0):
    p = np.array([[0., 0., 0.], [1., 0., 0.], [0., 1., 0.]]) + [128*x, 0, 0]
    return {"road": [(p, None, None, np.array([[0, 1, 2]]))]}


def grid():
    z = np.zeros((2, 2), int)
    raw = H.encode(0, 0, 16000, z, np.ones_like(z, bool), np.array([[0]]), ["grass"])
    return raw, {m: [(p/1000, None, None, t)] for m, p, t in H.expand(raw)}


def test_single_and_streamed_are_identical(tw, tmp_path):
    writer = tw.Writer(tmp_path / "batch")
    tile = tw.Tile((2, -1, 0), mats(-1))
    tiles = [tw.Tile((0, 0, 0), hgrd=grid()), tile, tw.Tile((2, 0, 0))]
    result = dict(writer.write_tiles(tiles))
    assert set(result) == {(0, 0, 0), tile.key}
    assert writer.geo_totals["triangles"] == 3
    assert writer.obj_totals["objects"] == 2
    assert result[(0, 0, 0)]["geo"]["bbox_gl"] == [0., 0., -16., 16., 0., 0.]
    single = tw.Writer(tmp_path / "single").write_tile(tile)
    assert result[tile.key] == single
    assert single["geo"]["origin"] == [-128., 0., 0.]
    assert single["geo"]["gpu_bytes"] > 0 and single["frame_fits"] == [True]
    data = (tmp_path / "single" / single["file"]).read_bytes()
    assert data == (tmp_path / "batch" / single["file"]).read_bytes()
    assert single["sha256"] == hashlib.sha256(data).hexdigest()
    assert single["bytes"] == len(data)


@pytest.mark.parametrize("limits", [{"max_tiles": 1}, {"max_raw_bytes": 1}])
def test_limits_flush_before_reading_another_tile(tw, tmp_path, limits):
    def tiles():
        yield tw.Tile((2, 0, 0), mats())
        assert (tmp_path / "2_0_0.o3i.br").exists()
        yield tw.Tile((2, 1, 0), mats(1))
    writer = tw.Writer(tmp_path, **limits)
    assert len(dict(writer.write_tiles(tiles()))) == 2
    assert writer.geo_totals["triangles"] == writer.obj_totals["objects"] == 2


def test_denied_material(tw, tmp_path):
    with pytest.raises(GM.GeomError, match="denied"):
        tw.Writer(tmp_path, FoldedDenylist(["road"], [], [], 6347)).write_tile(tw.Tile((2, 0, 0), mats()))
    assert not list(tmp_path.iterdir())


def test_wrong_grid_truth_aborts_whole_batch(tw, tmp_path):
    payload, truth = grid()
    truth["grass"][0][0][0, 0] += 0.01
    tiles = [tw.Tile((2, 0, 0), mats()), tw.Tile((0, 0, 0), hgrd=(payload, truth))]
    with pytest.raises(GM.GeomError, match="position error"):
        next(tw.Writer(tmp_path).write_tiles(tiles))
    assert not list(tmp_path.iterdir())


def test_failed_object_oracle_exposes_nothing(tw, tmp_path, monkeypatch):
    run = FC.node_run
    def corrupt(script, args):
        if script == "obj_check.mjs":
            from pathlib import Path
            manifest = json.loads(Path(args[0]).read_bytes())
            Path(manifest["objects"][-1]["file"]).write_bytes(b"broken")
        return run(script, args)
    monkeypatch.setattr(FC, "node_run", corrupt)
    with pytest.raises(O5.ObjectError, match="do not decode"):
        next(tw.Writer(tmp_path).write_tiles([tw.Tile((2, x, 0), mats(x)) for x in (0, 1)]))
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("defect, error", [
    ("key", "another tile"), ("v1", "GEOM"), ("root", "checked one"),
    ("sha", "digest"), ("flags", "critical"), ("frame", "frame"),
])
def test_bad_facade_source(tw, tmp_path, defect, error):
    chunks = [dict(type=t, level=2, x=int(defect == "key"), y=0, payload=b"fixture",
                   critical=t != b"IDS ") for t in FC.ALLOWED_TYPES]
    if defect == "v1":
        chunks[0]["type"] = b"GEOM"
    if defect == "flags":
        chunks[0]["critical"] = False
    buf = K.write(chunks)
    raw, br = tmp_path / "fac", tmp_path / "fac.br"
    raw.write_bytes(buf)
    FC.brotli([(raw, br)], "compress")
    data = br.read_bytes()
    fac = dict(data=data, raw=len(buf), bytes=len(data), origin=[0., 0., 0.],
               sha256=hashlib.sha256(data).hexdigest(), root=K.read_table(buf, frozenset(FC.ALLOWED_TYPES + (b"GEOM",)))["root"].hex())
    if defect in ("root", "sha"):
        fac["root" if defect == "root" else "sha256"] = "0"*64
    if defect == "frame":
        fac["frame"] = [0]*12
    with pytest.raises(O5.ObjectError, match=error):
        tw.Writer(tmp_path / "out").write_tile(tw.Tile((2, 0, 0), facade=fac))
    assert not list((tmp_path / "out").glob("*"))


def test_failed_compression_and_duplicate_destination(tw, tmp_path, monkeypatch):
    tile = tw.Tile((2, 0, 0), mats())
    writer = tw.Writer(tmp_path)
    def fail(pairs, mode):
        assert mode == "compress"
        pairs[0][1].write_bytes(b"partial")
        raise FC.FacadeError("compression failed")
    with monkeypatch.context() as patch:
        patch.setattr(FC, "brotli", fail)
        with pytest.raises(O5.ObjectError, match="compression failed"):
            writer.write_tile(tile)
    assert not list(tmp_path.iterdir())
    record = writer.write_tile(tile)
    dst = tmp_path / record["file"]
    with pytest.raises(O5.ObjectError, match="duplicate"):
        writer.write_tile(tile)
    assert hashlib.sha256(dst.read_bytes()).hexdigest() == record["sha256"]


def test_facade_only_preserves_ids_and_checked_bytes(tw, tmp_path):
    from compiler.tests.test_instr5 import HAVE_SITE, SITE, _site_base
    if not HAVE_SITE:
        pytest.skip("needs the pinned Fells site")
    base = _site_base(SITE)
    nodes = json.loads((base / "index.json").read_bytes())["nodes"]
    node = min((n for n in nodes if "fac" in n), key=lambda n: n["obj"]["bytes"])
    key = tuple(map(int, node["id"].split("_")))
    raw = tmp_path / "source"
    FC.brotli([(base / node["obj"]["file"], raw)], "decompress")
    src = K.read(raw.read_bytes(), frozenset(O5.ALLOWED_TYPES))
    chunks = [dict(c, critical=bool(c["flags"] & K.CRITICAL)) for c in src["chunks"] if c["type"] in FC.ALLOWED_TYPES]
    assert {c["type"] for c in chunks} == set(FC.ALLOWED_TYPES)
    buf = K.write(chunks)
    raw.write_bytes(buf)
    br = tmp_path / "fac.br"
    FC.brotli([(raw, br)], "compress")
    data = br.read_bytes()
    fac = dict(data=data, raw=len(buf), bytes=len(data), origin=node["fac"]["origin"],
               gpu_bytes=node["fac"]["gpu"], sha256=hashlib.sha256(data).hexdigest(),
               root=K.read_table(buf, frozenset(FC.ALLOWED_TYPES))["root"].hex())
    out = tmp_path / "out"
    v = tw.Writer(out).write_tile(tw.Tile(key, facade=fac))
    assert v["geo"] is None and v["fac"]["gpu_bytes"] == fac["gpu_bytes"]
    assert v["root"] == fac["root"] and (out / v["file"]).read_bytes() == data
    assert v["frame_fits"] == [None]  # Store has no positive bake verdict.
    assert "data" not in v["fac"] and fac["data"] == data


def test_prechecked_geometry_must_be_critical(tmp_path):
    """Keep the prechecked-file entry point behind the same source validation."""
    from compiler.instr import geom2

    p, n, uv, t = mats()["road"][0]
    payload = geom2.encode_tile([((p * 1000).astype(int), n, uv, t)])
    buf = K.write([dict(type=b"GMAT", level=2, payload=b'["road"]'),
                   dict(type=b"GEO2", level=2, payload=payload, critical=False)])
    raw = tmp_path / "source"
    raw.write_bytes(buf)
    br = tmp_path / "source.br"
    FC.brotli([(raw, br)], "compress")
    record = {"file": br.name, "root": K.read_table(buf, frozenset(O5.ALLOWED_TYPES))["root"].hex()}
    with pytest.raises(O5.ObjectError, match="critical"):
        O5.merge(tmp_path / "o", None, None, tmp_path, {(2, 0, 0): record}, None)


def test_standalone_format1_still_writes_geom(tmp_path):
    from compiler.instr import geom

    plan = GM.Plan("all", fmt=1)
    key = (2, -1, 0)
    plan.tiles[key] = mats(-1)
    record = plan.write_objects(tmp_path / "g", None)[key]
    raw = tmp_path / "raw"
    FC.brotli([(tmp_path / "g" / record["file"], raw)], "decompress")
    p, n, uv, t = mats()["road"][0]
    payload = geom.encode_tile([((p * 1000).astype(int), n, uv, t)])
    expected = K.write([dict(type=b"GMAT", level=2, x=-1, payload=b'["road"]'),
                        dict(type=b"GEOM", level=2, x=-1, payload=payload)])
    assert raw.read_bytes() == expected
    assert plan.check_report["totals"]["triangles"] == 1
