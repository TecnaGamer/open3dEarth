"""python -I stamp_bake.py SITE_CHILD after make_site_r2.sh. Discard interrupted children."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from compiler.web import facades, objects5

PIN = "5b04c17b6c86582b"
AREA = "fellspoint"


def stamp(child):
    tiles = child / "tiles"
    if child.is_symlink() or child.parent.name != "r2" or not tiles.is_symlink():
        raise ValueError("expected a fresh r2 child with a tiles symlink")
    source = tiles.resolve(strict=True) / AREA / PIN
    index = json.loads((source / "index.json").read_bytes())
    objects = index["objects"]
    nodes = [n for n in index["nodes"] if "obj" in n]
    if index["build"] != PIN or index["area"] != AREA or objects["format"] != 2 or not nodes:
        raise ValueError("expected pinned format-2 Fells index")
    if "bake" in objects or any("bake" in n["obj"] for n in nodes):
        raise ValueError("index already has bake")
    files = {}
    for n in nodes:
        name = n["id"] + objects5.SUFFIX
        if name in files or n["obj"]["file"] != f"o/{name}" or Path(name).name != name:
            raise ValueError("unexpected or duplicate tile path")
        files[name] = n
    args = [source / "o" / name for name in files]
    if any("fac" in n for n in nodes):
        table = child / objects["tables"]
        if hashlib.sha256(table.read_bytes()).hexdigest() != objects["tables_sha256"]:
            raise ValueError("wrong facade tables")
        args += ["--tables", table]

    with tempfile.TemporaryDirectory(dir=child, prefix=".stamp-") as tmp:
        report = Path(tmp) / "report.json"
        # quant_check decodes .br itself. Use its file output to avoid stdout truncation.
        result = facades.node_run("quant_check.mjs", [*args, "--json", report])
        result.check_returncode()
        for row in json.loads(report.read_bytes())["objects"]:
            n = files.pop(row["file"])
            if row["root"] != n["obj"]["root"] or n["id"] != f"{n['lvl']}_{row['x']}_{row['y']}":
                raise ValueError("gate report does not match index")
            n["obj"]["bake"] = objects5.bake_entry(n["lvl"], [row.get("frameFits")])
        if files:
            raise ValueError("missing gate report")
        index["objects"]["bake"] = objects5.BAKE
        staged = Path(tmp) / "tiles"
        build = staged / AREA / PIN
        build.mkdir(parents=True)
        # The shared tree also contains a newer build. Pin the child independently.
        (build.parent / "latest.json").write_bytes(json.dumps({"build": PIN}).encode())
        data = json.dumps(index, separators=(",", ":")).encode()
        (build / "index.json").write_bytes(data)
        for entry in source.iterdir():
            if entry.name != "index.json":
                (build / entry.name).symlink_to(entry, target_is_directory=entry.is_dir())

        # Only one invocation can unlink the original symlink. A directory is never removed.
        if not tiles.is_symlink() or tiles.resolve() / AREA / PIN != source:
            raise ValueError("child changed during stamp")
        tiles.unlink()
        staged.rename(tiles)
        with open(child.parent / "run.log", "a", opener=lambda p, flags: os.open(p, flags | os.O_NOFOLLOW)) as log:
            print(hashlib.sha256(data).hexdigest(), " ", tiles / AREA / PIN / "index.json", sep="", file=log)


if __name__ == "__main__":
    if len(sys.argv) != 2 or not sys.flags.isolated:
        sys.exit("usage: python -I stamp_bake.py SITE_CHILD")
    stamp(Path(sys.argv[1]).absolute())
