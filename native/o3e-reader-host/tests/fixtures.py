"""Reconstruct just the two R2-8 host input sets from the R2-4c2 archive."""
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys

repo = Path(__file__).resolve().parents[3]
pointer = runpy.run_path(str(repo / "compiler/web/manifest.py"))["pointer"]

# Archived stream reader pins are manifest data only. No site code runs.
STREAM_FILES = {
    "instr/tile_worker.mjs": "a372c86a5784989dfbf190c46cf95df9b2e3e48fbc9bd350919b24e8ad46db38",
    "instr/o3i_read.mjs": "5bf845fb2b710fc2f042984d27d30f3fe7ed6a540cf6e3b36231b03b0470c1dc",
    "instr/core_worker.mjs": "3c345487223a5be9dbff8d7972286a883c24bef2a502ca2033f2c6c032a19d19",
    "instr/classic.mjs": "3a4fb488643865f68ffb0d545034432aa27e0c9ce7c0ad7e9c7851d8bc5673db",
    "instr/core_glue.mjs": "a0e95f9823160c0d6298ef01d49197374107dfeecd2924cd9786b94f1693afe9",
    "instr/facade_tables.json": "fd447dde4ff3cd84765fe82fc9b38e0a5679f8c62180662e89c05b7c7a42b9fe",
    "instr/o3e_reader.wasm": "6612708cebbcd83f35ad290f8c34b9dccf5616d3f369cbcfa65594d317084741",
    "instr/geo2_decode.mjs": "bbbfd9e78cb2de052f9ebaf04e6510287bb357f4c0d1ed657bf79c669e3553b0",
    "instr/geom_decode.mjs": "4f2aaf7752bf95f98b904100457a52c7159eecabc82d2e01ce1aef2ea56bdac6",
    "instr/geom_l0.mjs": "cb611a6a19359ff3f071c44295b34c8990ae8f02dd874517e906cf133b778c6d",
}


def put(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_bytes(data)


def project(archive, site, streamed):
    base = archive / "tiles/fellspoint/11d01dc0870ed760"
    index = json.loads((base / "index.json").read_bytes())
    materials = (base / "materials.json").read_bytes()
    tables = (archive / "instr/facade_tables.json").read_bytes()
    assert sha256(tables).hexdigest() == index["objects"]["tables_sha256"]
    put(site / "instr/facade_tables.json", tables)
    for node in index["nodes"]:
        obj = node["obj"]
        name = node["id"] + ".o3i.br"
        assert Path(name).name == name and obj["file"] == "o/" + name
        data = (base / "o" / name).read_bytes()
        digest = obj["sha256"] = sha256(data).hexdigest()
        put(site / "objects" / digest[:2] / (digest + ".o3i.br"), data)
        if streamed and "fac" in node:
            obj["bake"] = {"fits": False, "layout": 0}

    plan = None
    expected = "92c00e71d66ceb734454ad6ed1e9e12eca68d1ebb8b99091a73bf740a9e94ad0"
    if streamed:
        index["views"] = index["views"][:1]
        index["objects"]["files"] = STREAM_FILES
        plan = "e4888a9d356e068a9a9ba373bc3e719734d14644d12246f7ed9d69256dd55849"
        expected = "4745831bc1b15455b1acd9e34a6c81128692087ae6866d6786c7a5391d34cf55"
    index["manifest"] = {
        "version": 1, "crs_epsg": 6347, "cell_m": [2048, 512, 128],
        "frame": "sha256:35a8f2cec6f9b93689d98bcfb48c9421cb519597087adf02ad6cb09ecacb799e",
        "materials_sha256": sha256(materials).hexdigest(),
        "daylight_sha256": "d4bbc3cb44d6fe301c69a5ad40ac78f5d0a282412fc49a7404581d5dc17bb176",
        "store_plan_sha256": plan,
    }
    pin = pointer(index)
    assert pin["manifest_sha256"] == expected, pin
    index["build"] = pin["build"]
    area = site / "tiles/fellspoint"
    release = area / pin["build"]
    put(release / "index.json", json.dumps(index).encode())
    put(release / "materials.json", materials)
    put(release / "pin.json", json.dumps(pin).encode())
    put(area / "latest.json", json.dumps(pin).encode())
    print("PASS", site.name, expected)


if __name__ == "__main__":
    source, dest = map(Path, sys.argv[1:])
    project(source, dest / "district", False)
    project(source, dest / "streamed", True)
