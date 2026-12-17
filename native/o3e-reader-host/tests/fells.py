"""Check the complete ABI 4 outputs against the frozen R2-6e wasm/Node map."""
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[3]
oracle = root / "research/places/r2/R2-6e_digest_map.csv"
maps = ("7734ccad210cd309bfff183d1ca9f3cd7a0a68113fe78e4281801098de0b6938",
        "5eeb2edd8fc41a23a6348b7e3983e9e4dd4984cd1e7abf00c219c73571347789")


def digest(b):
    return hashlib.sha256(b).hexdigest()


def check(binary, site, out):
    area = site / "tiles/fellspoint"
    pin = json.loads((area / "latest.json").read_bytes())
    index = json.loads((area / pin["build"] / "index.json").read_bytes())
    nodes = index["nodes"]
    assert len(nodes) == 33
    results = {0: {}, 2: {}}
    with oracle.open() as f:
        for row in csv.DictReader(f):
            i, layout = int(row["ordinal"]), int(row["layout"])
            node = nodes[i-1]
            run = subprocess.run([binary, site, "fellspoint", node["id"], str(layout), out,
                                  "--manifest", pin["manifest_sha256"], "--frame", index["manifest"]["frame"]],
                                 capture_output=True, check=True)
            blob = out.read_bytes()
            out.unlink()
            actual = digest(blob)
            assert run.stdout == (actual + "\n").encode() and not run.stderr
            assert actual == row["r26e"], (i, layout, actual)
            assert blob[:8] == b"O3TO\x04\x00" + bytes([layout, node["lvl"]])
            feat = int.from_bytes(blob[60:64], "little")
            assert (len(blob) - feat if feat else 0) == int(row["feat_bytes"])
            results[layout][node["id"]] = actual
    for layout, expected in zip([0, 2], maps):
        assert len(results[layout]) == 33
        actual = digest(json.dumps(results[layout], separators=(",", ":")).encode())
        assert actual == expected
        print(pin["build"], "PASS 33 layout", layout, actual, flush=True)


if __name__ == "__main__":
    assert len(sys.argv) >= 3
    with tempfile.TemporaryDirectory() as tmp:
        for path in sys.argv[2:]:
            check(sys.argv[1], Path(path), Path(tmp) / "blob")
