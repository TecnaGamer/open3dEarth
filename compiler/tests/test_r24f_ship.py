"""R2-4f. Exercise both the staged files and the actual streamed publisher."""
import hashlib
import re
from pathlib import Path

import pytest

from compiler.tests.test_city_format2 import city, read_site
from compiler.tests.test_stitch_publish import die, killed
from compiler.web import objects5

# Independent of the production inventory. Scan the entire release, including
# unindexed files, renamed bundles, inline scripts and nested directories.
EXPECTED = {"o3e_reader.wasm", "core_glue.mjs", "core_worker.mjs", "tile_worker.mjs", "facade_tables.json"}
FORBIDDEN = {"classic", "legacy_tile_worker", "o3i_read", "geo2_decode", "geom_decode", "geom_l0",
             "geom_worker", "facade_worker", "facade_expand", "facade_quant", "reader_hook",
             "o3i_facade", "oracle_tile", "facade_check", "expand_file"}
MARKER = re.compile(rb"\b(?:expandBuilding|expandTile|makeSegments|chainPhase|archOutline|wallRep|"
                    rb"decodeRecords|decodeShell|decodeTileObject|readO3I|decodeGeo2|decodeGeom|"
                    rb"hgrdMeshes|gpuMesh|quantise)\b")


def lint_site(site):
    for path in site.rglob("*"):
        if not path.is_file():
            continue
        assert path.name.lower().split(".")[0] not in FORBIDDEN, f"forbidden decoder {path}"
        if path.suffix.lower() in {".js", ".mjs", ".cjs", ".html", ".htm"}:
            found = MARKER.search(path.read_bytes())
            assert not found, f"decoder marker {found[0]!r} in {path}"


@pytest.mark.parametrize("name,reason", [("facade_expand.mjs", "forbidden decoder"),
                                         ("bundle.js", "decoder marker"), ("page.html", "decoder marker")])
def test_lint_rejects_leftovers(tmp_path, name, reason):
    leftover = tmp_path / "old" / name
    leftover.parent.mkdir()
    leftover.write_bytes((Path(__file__).parents[1] / "instr/js/facade_expand.mjs").read_bytes())
    with pytest.raises(AssertionError, match=reason):
        lint_site(tmp_path)


def check_files(site, pins):
    lint_site(site)
    assert {p.name for p in (site / "instr").iterdir()} == EXPECTED
    assert set(pins) == {"instr/" + name for name in EXPECTED}
    for name, digest in pins.items():
        path = site / name
        assert path.is_file() and not path.is_symlink()
        assert digest == hashlib.sha256(path.read_bytes()).hexdigest()
    wasm = (site / "instr/o3e_reader.wasm").read_bytes()
    assert len(wasm) == 436350
    assert pins["instr/o3e_reader.wasm"] == "f11a3b8295d34195e5e4be16277484ea5c7902cd8686c0de4e90abac1d32bef8"


def test_ship(tmp_path):
    files = objects5.site_files(tmp_path)
    lint_site(tmp_path)
    assert len(files) == len(EXPECTED)
    block = objects5.index_block([], files, True)
    check_files(tmp_path, block["files"])
    assert block["tables_sha256"] == block["files"][block["tables"]]


def test_short_core_write(tmp_path, monkeypatch):
    write = Path.write_bytes

    def short(path, data):
        return write(path, data[:32] if path.name == "o3e_reader.wasm" else data)

    monkeypatch.setattr(Path, "write_bytes", short)
    with pytest.raises(objects5.ObjectError, match="short reader asset write: o3e_reader.wasm"):
        objects5.site_files(tmp_path)


def test_interrupted_core_stage(tmp_path, city, monkeypatch):
    write = Path.write_bytes

    def interrupt(path, data):
        if path.name == "o3e_reader.wasm":
            write(path, data[:32])
            die()
        return write(path, data)

    site = tmp_path / "site"
    with monkeypatch.context() as patch:
        patch.setattr(Path, "write_bytes", interrupt)
        killed(lambda: city(instr_format=2))
    assert not (site / "tiles/test/latest.json").exists()
    city(instr_format=2)
    _, index = read_site(site)
    check_files(site, index["objects"]["files"])
