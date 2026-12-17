"""Native ABI regression. Pass the built cdylib and a C-4a Fells site."""
import ctypes as c
import json
from pathlib import Path
import runpy
import struct
import sys

brotli = runpy.run_path(str(Path(__file__).with_name("codec.py")))["brotli"]

lib = c.CDLL(sys.argv[1])
site = Path(sys.argv[2])
area = site / "tiles/fellspoint"
build = json.loads((area / "latest.json").read_bytes())["build"]
index = json.loads((area / build / "index.json").read_bytes())
nodes = {n["id"]: n for n in index["nodes"]}
obj = nodes["1_-1_0"]["obj"]
sha = obj["sha256"]
data = brotli((site / "objects" / sha[:2] / (sha + ".o3i.br")).read_bytes(), "decompress")
opts = struct.pack("<HBBHHI28x", 4, 0, 1, 0, 0, 524288)
assert lib.o3e_abi_version() == 4


def decode(x, y, root):
    info = c.create_string_buffer(40)
    args = data, len(data), bytes.fromhex(root), opts, info
    if hasattr(lib, "o3e_tile_begin_at"):
        handle = lib.o3e_tile_begin_at(*args, x, y)
    else:  # Also exercise the pre-R2-8 transaction in the red run.
        handle = lib.o3e_tile_begin(*args)
    if not handle:
        assert not any(info.raw)
        return lib.o3e_last_error(None)
    try:
        return lib.o3e_tile_finish(handle)
    finally:
        lib.o3e_tile_free(handle)


assert decode(-1, 0, obj["root"]) == 0
assert decode(0, 0, nodes["1_0_0"]["obj"]["root"]) == 119
code = decode(0, 0, obj["root"])
assert code == 120, f"512 m swap expected 120, got {code}"
assert decode(-1, 1, obj["root"]) == 120
assert decode(-1, 0, obj["root"]) == 0
print("PASS ABI intact, wrong root, swapped root+file, Y, retry")
