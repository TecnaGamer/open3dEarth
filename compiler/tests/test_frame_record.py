"""frame.json: the frame record beside a format-2 index, and the synthetic site other packages test against."""
import hashlib
import json

import numpy as np
import pytest

from compiler.tests import synthetic_site
from compiler.tests.test_city_format2 import TRIS, UV, city as _city, files, read_site, sections, unpack
from compiler.tests.test_object_store import edit_building
from compiler.web import build, frame_record, scan, stitch_cache, stream

FELLS = "sha256:35a8f2cec6f9b93689d98bcfb48c9421cb519597087adf02ad6cb09ecacb799e"    # native/o3e-reader-host/tests/fixtures.py


@pytest.fixture
def city(_city):
    with synthetic_site.flat_geoid():
        yield _city


def frame(shift=0):
    from compiler.web import chunks
    region = json.loads(synthetic_site.REGION.read_text())
    region["bbox_mm"] = [v + shift for v in region["bbox_mm"]]
    with synthetic_site.flat_geoid():
        return chunks.region_frame(region)[1]


@pytest.fixture
def old_site(city, tmp_path):
    """A site published before frame.json existed."""
    city(instr_format=2)
    base, _ = read_site(tmp_path / "site")
    (base / "frame.json").unlink()
    return tmp_path / "site", base


def test_new_build_has_the_record(city, tmp_path):
    from compiler.coordinates import LocalFrame
    city(instr_format=2)
    base, index = read_site(tmp_path / "site")
    data = (base / "frame.json").read_bytes()
    assert "sha256:" + hashlib.sha256(data).hexdigest() == index["manifest"]["frame"] == FELLS
    assert LocalFrame.from_record(json.loads(data)).digest == FELLS
    scan.scan_site(tmp_path / "site", None, None)


def test_old_site_still_passes(old_site):
    scan.scan_site(old_site[0], None, None)


@pytest.mark.parametrize("bad", ["byte", "space", "other", "empty"])
def test_scan_refuses_a_changed_record(city, tmp_path, bad):
    city(instr_format=2)
    base, _ = read_site(tmp_path / "site")
    path = base / "frame.json"
    data = path.read_bytes()
    path.write_bytes({"byte": data.replace(b"6317", b"6318"), "space": data + b"\n", "empty": b"",
                      "other": frame_record.record_bytes(frame(1000).to_record())}[bad])
    with pytest.raises(scan.ScanError, match="frame record"):
        scan.scan_site(tmp_path / "site", None, None)


@pytest.mark.parametrize("target", ["outside.json", "gone"])
def test_scan_refuses_a_link(city, tmp_path, target):
    """Not even to the right bytes: no reader follows links, so the site would pass here and open nowhere."""
    city(instr_format=2)
    base, _ = read_site(tmp_path / "site")
    path = base / "frame.json"
    path.rename(tmp_path / "outside.json")
    path.symlink_to(tmp_path / target)
    with pytest.raises(scan.ScanError, match="symlink in site"):
        scan.scan_site(tmp_path / "site", None, None)


def test_write_adds_only_the_record(old_site):
    site, base = old_site
    before = files(site)
    for record in (frame(1000).to_record(), dict(frame().to_record(), max_extent_mm=1), {}):
        with pytest.raises(ValueError, match="frame"):
            frame_record.write(site, "test", record)
        assert files(site) == before
    path = frame_record.write(site, "test", frame().to_record())
    assert path == base / "frame.json"
    after = files(site)
    assert after.pop(path.relative_to(site)) == frame_record.record_bytes(frame().to_record())
    assert after == before
    scan.scan_site(site, None, None)
    inode = path.stat().st_ino
    frame_record.write(site, "test", frame().to_record())
    assert path.stat().st_ino == inode
    path.write_bytes(b"torn")
    frame_record.write(site, "test", frame().to_record())
    scan.scan_site(site, None, None)


def test_write_trusts_only_the_pin(old_site):
    site, base = old_site
    index = json.loads((base / "index.json").read_bytes())
    index["manifest"]["frame"] = frame(1000).digest
    (base / "index.json").write_text(json.dumps(index))
    with pytest.raises(ValueError, match="pin"):
        frame_record.write(site, "test", frame(1000).to_record())
    assert not (base / "frame.json").exists()


def test_write_refuses_bad_paths_and_a_busy_site(old_site):
    site, base = old_site
    record = frame().to_record()
    for area, name in (("", None), ("..", None), ("a/b", None), ("test", "../test"), ("test", "0" * 16)):
        with pytest.raises((ValueError, OSError)):
            frame_record.write(site, area, record, build=name)
    with stitch_cache.publisher(site), pytest.raises(ValueError, match="owns"):
        frame_record.write(site, "test", record)
    (base / "frame.json").symlink_to(site.parent / "elsewhere")
    with pytest.raises(ValueError, match="symlink"):
        frame_record.write(site, "test", record)
    assert not (site.parent / "elsewhere").exists()


def test_republish_keeps_the_record(city, old_site, tmp_path):
    site, old = old_site
    frame_record.write(site, "test", frame().to_record())
    edit_building(tmp_path)
    city(instr_format=2)
    new, _ = read_site(site)
    assert new != old
    assert (old / "frame.json").read_bytes() == (new / "frame.json").read_bytes()
    scan.scan_site(site, None, None)
    (old / "frame.json").write_bytes(b"{}")                # history is checked too, and never published again
    with pytest.raises(scan.ScanError, match="frame record"):
        scan.scan_site(site, None, None)
    with pytest.raises(stream.StitchError, match="frame record"):
        city(instr_format=2)


def test_command(city, old_site, tmp_path, capsys):
    site, old = old_site
    edit_building(tmp_path)
    city(instr_format=2)
    release = tmp_path / "manifest.json"
    args = [str(site), "test", "--release", str(release)]
    for doc in ({}, {"frame": {"record": frame(1000).to_record()}}):
        release.write_text(json.dumps(doc))
        assert frame_record.main(args + ["--build", old.name]) == 1
    release.write_text(json.dumps({"frame": {"digest": FELLS, "record": frame().to_record()}}))
    assert frame_record.main(args + ["--build", old.name]) == 0
    assert capsys.readouterr().out.strip() == str(old / "frame.json")
    assert frame_record.main(args) == 0
    scan.scan_site(site, None, None)


def test_district_build(city, tmp_path):
    from compiler.web import geoms
    from compiler.web.zone import Zone
    rel = dict(materials={"asphalt": {"color": [.3] * 3}},
               features=[("road", "asphalt", np.column_stack([96 * UV, np.ones(4)]), TRIS)])
    doc = sections("sw", [])["meta"]["attribution"]

    def district(record):
        return build.assemble(rel, [], {}, tmp_path, Zone(None), None, doc, None,
                              lambda *_: [dict(eye=[0, 0, 1], target=[0, 0, 0])], tmp_path / "district", tmp_path,
                              "test", "Test", log=lambda *_: None, geoms=geoms.Plan("L1", fmt=2), frame=FELLS,
                              crs_epsg=6347, frame_rec=record)

    with pytest.raises(ValueError, match="frame record"):
        district(frame(1000).to_record())
    assert not (tmp_path / "district").exists()
    district(frame().to_record())
    base, _ = read_site(tmp_path / "district")
    assert (base / "frame.json").read_bytes() == frame_record.record_bytes(frame().to_record())


def test_synthetic_site(tmp_path):
    """The served objects hold what the returned truth says: ids, tiles, roofs and roof elements."""
    from compiler.instr import geom2, records
    site = tmp_path / "site"
    truth = synthetic_site.make(site)
    base = site / "tiles" / truth["area"] / truth["build"]
    index = json.loads((base / "index.json").read_bytes())
    assert truth["frame"]["digest"] == index["manifest"]["frame"] == FELLS
    assert (base / "frame.json").read_bytes() == frame_record.record_bytes(truth["frame"]["record"])
    ids, drawn = {}, {}
    for node in index["nodes"]:
        if node["lvl"] != 2:
            continue
        parts = unpack(base, node, tmp_path)
        if b"IDS " in parts:
            for key in records.decode_records(parts[b"IDS "]):
                assert key[2] not in ids
                ids[key[2]] = key, node["id"]
        q, _, meshes = geom2.decode_tile(parts[b"GEO2"])
        for mat, (p, _, _, t) in zip(json.loads(parts[b"GMAT"]), meshes, strict=True):
            drawn.setdefault(mat, []).append((p * q / 1e6 + node["geo"]["origin"])[t])
    want = {}
    for key, b in truth["buildings"].items():
        assert ids[key] == (b["key"], "2_{}_{}".format(*b["cell"]))
        for mat, rows in [[b["roof_material"], b["roof"]], *b["roof_elements"]]:
            want.setdefault(mat, []).extend(rows)
    assert len(ids) == len(truth["buildings"]) == 25
    assert {k.split("/")[0] for k in ids} == {"way", "relation"}
    roofs = {m for m in drawn if "roof" in m or m.startswith("o3e_v_rc_")}
    assert roofs == set(want) == {"o3e_v_facade_generic_roof", "o3e_v_rc_806860", "o3e_v_roof_brick", "o3e_v_roof_slate",
                                  "o3e_v_roof_stone"}
    for mat, rows in want.items():
        a, b = np.concatenate(drawn[mat]), np.reshape(rows, (-1, 3, 3))
        assert len(a) == len(b)
        far = np.abs(a.mean(axis=1)[:, None] - b.mean(axis=1)).max(axis=2)
        assert far.min(axis=0).max() < .002 and far.min(axis=1).max() < .002
