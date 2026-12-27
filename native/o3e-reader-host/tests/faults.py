"""Reseal independent bad fixtures using C-3a and never edit the input site."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import runpy
import struct
import subprocess
import sys
import tempfile
import zlib

brotli = runpy.run_path(str(Path(__file__).with_name("codec.py")))["brotli"]

repo = Path(__file__).resolve().parents[3]
pointer = runpy.run_path(str(repo / "compiler/web/manifest.py"))["pointer"]
binary, source = Path(sys.argv[1]), Path(sys.argv[2])
folder = source / "tiles/fellspoint"
if not folder.exists():                                    # the made-up site of synthetic_site.py
    folder = source / "tiles/synthetic"
original_pin = json.loads((folder / "latest.json").read_bytes())
base = folder / original_pin["build"]
original = json.loads((base / "index.json").read_bytes())
materials = (base / "materials.json").read_bytes()
tables = (source / "instr/facade_tables.json").read_bytes()
fac, tile = "2_-1_-1", "1_0_0"


def obj(doc, name=tile):
    return next(n["obj"] for n in doc["nodes"] if n["id"] == name)


def path(root, sha):
    return root / "objects" / sha[:2] / (sha + ".o3i.br")


def stored(name):
    return path(source, obj(original, name)["sha256"]).read_bytes()


def put(file, content):
    file.parent.mkdir(exist_ok=True, parents=True)
    file.write_bytes(content)


def fixture(doc, name, data, seal=True):
    pin = pointer(doc) if seal else original_pin
    doc["build"] = pin["build"]
    assert doc["area"] in (folder.name, "a.b")
    area = site / "tiles" / doc["area"]
    current = area / pin["build"]
    put(area / "latest.json", json.dumps(pin).encode())
    put(current / "pin.json", json.dumps(pin).encode())
    put(current / "index.json", json.dumps(doc, sort_keys=True).encode())
    put(current / "materials.json", materials)
    put(site / "instr/facade_tables.json", tables)
    put(path(site, obj(doc, name)["sha256"]), data)
    return current


def invoke(case, expected, name=tile, *extra, map_area=folder.name):
    run = subprocess.run([binary, site, map_area, name, "0", output, *extra], capture_output=True)
    detail = run.stderr.decode().strip()
    if not expected:
        assert run.returncode == 0 and not detail, (case, detail)
        result = sha256(output.read_bytes()).hexdigest()
        assert run.stdout == (result + "\n").encode()
        output.unlink()
        return result
    if expected == "USAGE":
        expected = "USAGE o3e-reader-host SITE AREA L_X_Y 0|2 OUT [--manifest HEX] [--frame sha256:HEX]"
    code = {"USAGE": 2, "TRANSIENT": 3, "INTEGRITY": 4, "UNSUPPORTED": 5}[expected.split()[0]]
    assert (run.returncode, detail) == (code, expected), f"{case} expected {expected}, got {run.returncode} {detail}"
    assert not run.stdout and not output.exists()
    print("PASS", case, detail)


def changed_entry(data, change):
    # Preserve a valid sorted directory, header CRC and object root, so the
    # expected key is the only remaining witness for the swapped last entry.
    buf = bytearray(brotli(data, "decompress"))
    count = int.from_bytes(buf[16:20], "little")
    end = 64 + count*64
    change(buf, end-64)
    root = sha256()
    for pos in range(64, end, 64):
        entry = buf[pos:pos+64]
        entry[6:8] = bytes(2)
        entry[20:40] = bytes(20)
        root.update(entry)
    buf[32:64] = root.digest()
    struct.pack_into("<I", buf, 20, zlib.crc32(buf[:20] + buf[24:end]))
    return brotli(bytes(buf), "compress"), root.hexdigest()


def profile():
    # Match the Node harness. Request another tile so the boundary controls
    # test the manifest independently of any actual object length.
    vectors = json.loads((repo / "compiler/tests/manifest_vectors.json").read_bytes())
    for path, value, _, expected in vectors["profile"]:
        d = deepcopy(original)
        *keys, last = path.split(".")
        target = d
        for key in keys:
            target = next(n for n in d["nodes"] if "fac" in n) if key == "node" else target[key]
        target[int(last) if isinstance(target, list) else last] = value
        fixture(d, tile, stored(tile))
        invoke("profile-" + path, expected, map_area=d["area"])
    print("PASS shared profile", len(vectors["profile"]))


def cases():
    for name, edit in [
        ("bbox", lambda d: d["nodes"][0]["bbox"].__setitem__(0, -247.37)),
        ("move", lambda d: d["nodes"][1]["children"].append(d["nodes"][0]["children"].pop())),
        ("origin", lambda d: d["nodes"][7]["geo"]["origin"].__setitem__(0, 512)),
        ("frame", lambda d: d["manifest"].update(frame="sha256:" + "a"*64)),
        ("error", lambda d: d["nodes"][2].update(err=15)),
        ("root", lambda d: obj(d).update(root="a"*64)),
        ("remove", lambda d: d["nodes"].pop()),
        ("skip", lambda d: d["nodes"][0]["children"].append(d["nodes"][8]["id"])),
    ]:
        d = deepcopy(original)
        edit(d)
        fixture(d, tile, stored(tile), seal=False)
        invoke(name, "INTEGRITY manifest")

    for name, edit, reason in [
        ("level", lambda d: d["nodes"][7].update(lvl=2), "INTEGRITY node"),
        ("duplicate", lambda d: d["nodes"].append(d["nodes"][0]), "INTEGRITY node"),
        ("reorder", lambda d: d["roots"].reverse(), "INTEGRITY hierarchy"),
        ("hierarchy", lambda d: d["nodes"][0]["children"].append(d["nodes"][8]["id"]), "INTEGRITY hierarchy"),
        ("noncanonical", lambda d: d["nodes"][6].update(id="1_-0_-1"), "INTEGRITY tile-id"),
        ("forged-origin", lambda d: d["nodes"][7]["geo"]["origin"].__setitem__(0, 512), "INTEGRITY origin"),
        ("forged-root", lambda d: obj(d).update(root="0"*64), "INTEGRITY Index 119"),
        ("limit", lambda d: obj(d).update(raw=(64 << 20)+1), "INTEGRITY size"),
        ("short", lambda d: obj(d).update(raw=obj(d)["raw"]-1), "INTEGRITY brotli"),
        ("long", lambda d: obj(d).update(raw=obj(d)["raw"]+1), "INTEGRITY brotli"),
        ("logical-path", lambda d: obj(d).update(file="../outside"), "INTEGRITY logical-name"),
        ("store-path", lambda d: obj(d).update(sha256="a"*63+"Z"), "INTEGRITY digest"),
        ("version", lambda d: d["manifest"].update(version=0), "UNSUPPORTED format"),
        ("requires", lambda d: d["requires"].append("future"), "UNSUPPORTED requires"),
    ]:
        d = deepcopy(original)
        edit(d)
        fixture(d, tile, stored(tile))
        invoke(name, reason)

    d = deepcopy(original)
    obj(d).update(dict(obj(d,"1_-1_0"), file=obj(d)["file"]))
    fixture(d, tile, stored("1_-1_0"))
    invoke("swap", "INTEGRITY ChunkKey 120")
    for case, name, change, reason in [
        ("last-y", tile, lambda b,i: struct.pack_into("<i",b,i+16,1), "ChunkKey 120"),
        ("last-level", tile, lambda b,i: b.__setitem__(i+8,2), "ChunkKey 120"),
        ("ids-only", fac, lambda b,i: struct.pack_into("<i",b,i+12,0), "ChunkKey 120"),
        ("critical", tile, lambda b,i: b.__setitem__(i+4,0), "ChunkFlags 108"),
    ]:
        data, root = changed_entry(stored(name), change)
        d = deepcopy(original)
        obj(d,name).update(root=root, bytes=len(data), sha256=sha256(data).hexdigest())
        fixture(d, name, data)
        invoke(case, "INTEGRITY "+reason, name)

    # Replace only the final IDS entry. Real geometry and facades must
    # remain decodable with an unknown ancillary chunk in the directory.
    for flag, expected in [(0, None), (1, "UNSUPPORTED Critical 113")]:
        def unknown(buf, pos):
            assert buf[pos:pos+4] == b"IDS "
            buf[pos:pos+4] = b"XTRA"
            buf[pos+4] = flag

        data, root = changed_entry(stored(fac), unknown)
        d = deepcopy(original)
        obj(d, fac).update(root=root, bytes=len(data), sha256=sha256(data).hexdigest())
        fixture(d, fac, data)
        invoke("unknown-critical" if flag else "unknown-ancillary", expected, fac)
    print("PASS unknown ancillary alongside geometry and facades")

    for case, data in [("trailing", stored(tile)+b"x"), ("truncated", stored(tile)[:-1]), ("junk", b"oops")]:
        d = deepcopy(original)
        obj(d).update(bytes=len(data), sha256=sha256(data).hexdigest())
        fixture(d, tile, data)
        invoke(case, "INTEGRITY brotli")

    # Valid equivalent stream and expected decoded root. Only the stored
    # digest distinguishes this representation from the publisher's.
    d = deepcopy(original)
    repacked = brotli(brotli(stored(tile), "decompress"), "compress")
    assert sha256(repacked).hexdigest() != obj(d)["sha256"]
    obj(d).update(bytes=len(repacked))
    fixture(d, tile, repacked)
    invoke("stored", "INTEGRITY stored")

    # The frame belongs to the index. It never changes the blob.
    fixture(deepcopy(original), fac, stored(fac))
    control = invoke("control", None, fac)
    if folder.name == "fellspoint":
        assert control == "5b2b2ea3291b70e5bfb84275bb2744457f9f949e8cc6480005429eeb5b4fd107"
    d = deepcopy(original)
    d["requires"].append("o3e-facade-frame@1")
    frame = [0,1,0,0,-1,0,0,0,0,0,1,0,100,50,0,1]
    d["nodes"][8]["fac"]["frame"] = frame
    fixture(d, fac, stored(fac))
    assert invoke("rigid", None, fac) == control
    frame[1] = -1
    fixture(d, fac, stored(fac))
    invoke("reflection", "INTEGRITY frame", fac)
    d = deepcopy(original)
    d["objects"]["style"] = "o3e-facade@0"
    fixture(d, fac, stored(fac))
    invoke("rules", "UNSUPPORTED rules", fac)
    fixture(deepcopy(original), fac, stored(fac))
    put(site / "instr/facade_tables.json", tables+b" ")
    invoke("tables", "INTEGRITY TablesSha 404", fac)

    current = fixture(deepcopy(original), tile, stored(tile))
    invoke("stale", "INTEGRITY stale", tile, "--manifest", "a"*64)
    invoke("frame-pin", "INTEGRITY frame", tile, "--frame", "sha256:" + "b"*64)
    invoke("absent", "INTEGRITY missing-tile", "1_99_99")
    p = path(site, obj(original)["sha256"])
    put(current / obj(original)["file"], p.read_bytes())
    p.unlink()
    invoke("no-alias-fallback", "TRANSIENT NotFound")
    p.symlink_to(current / obj(original)["file"])
    invoke("link", "INTEGRITY symlink")
    p.unlink()
    put(p, stored(tile))
    invoke("retry", None)
    put(p, bytes(p.stat().st_size))
    invoke("corrupt", "INTEGRITY stored")
    put(p, stored(tile))
    put(current / "materials.json", materials+b" ")
    invoke("materials", "INTEGRITY materials")
    put(current / "materials.json", materials)
    put(current / "index.json", b'{"build":0,'+(current / "index.json").read_bytes()[1:])
    invoke("duplicate-json", "INTEGRITY index-json")
    current = fixture(deepcopy(original), tile, stored(tile))
    stale = dict(original_pin, manifest_sha256=original_pin["build"]+"0"*48)
    put(area / "latest.json", json.dumps(stale).encode())
    invoke("stale-pin", "INTEGRITY release")
    put(current / "pin.json", json.dumps(stale).encode())
    invoke("suffix", "INTEGRITY manifest")
    put(area / "latest.json", b'{"build":')
    invoke("torn", "INTEGRITY pointer-json")

    # Mixed Unicode, nested build, exact rounding ties and varying exponents.
    d = deepcopy(original)
    d["extra"] = {"𐀀": True, "\ue000": None, "build": 1424953923781206.25,
                  "floats": [2.0**i for i in range(-1074, 53)]}
    fixture(d, tile, stored(tile))
    invoke("canonical", None)
    cmd = [binary, site, folder.name, tile, "0", output]
    jobs = [subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE) for _ in range(2)]
    results = sorted(job.communicate() for job in jobs)
    assert results == [(b"", b"TRANSIENT AlreadyExists\n"),
                       ((sha256(output.read_bytes()).hexdigest()+"\n").encode(), b"")]
    assert sorted(job.returncode for job in jobs) == [0,3]
    assert not list(output.parent.glob(".o3e-*.tmp"))
    print("PASS valid rigid frame, retry, canonical, no-clobber")


with tempfile.TemporaryDirectory() as tmp:
    site = Path(tmp) / "fixture"
    area = site / "tiles" / folder.name
    output = Path(tmp) / "result"
    profile()
    cases()
