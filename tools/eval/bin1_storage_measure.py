"""BIN-1 storage measurement: per-product sizes of candidate representations on a real release (read-only).

Usage: nice -n 19 $PY -I -B tools/eval/bin1_storage_measure.py <repo> <release_dir> <out.json> [--gltfpack DIR]
Reads a release with the legacy features.json + o3col v1 (or the new features.arrow/o3col v2), encodes candidates in
memory, checks exactness/determinism, prints and writes JSON. Delivery codecs: stdlib compression.zstd, gzip.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def main():
    repo, rel, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    gltfpack = Path(sys.argv[sys.argv.index("--gltfpack") + 1]) if "--gltfpack" in sys.argv else None
    sys.path.insert(0, str(repo))
    import numpy as np
    import pyarrow as pa
    import pyarrow.parquet as pq
    from compression import zstd
    from compiler import canon, product_formats as pf
    from compiler.coordinates import LocalFrame
    from compiler.real import products_real

    res = {"release": str(rel), "zstd": list(zstd.zstd_version_info), "pyarrow": pa.__version__}

    def h(b):
        return hashlib.sha256(b).hexdigest()

    def sizes(b, name):
        r = {"raw": len(b)}
        for lvl in (3, 19):
            t = time.perf_counter()
            c = zstd.compress(b, level=lvl)
            r[f"zstd{lvl}"] = len(c)
            r[f"zstd{lvl}_enc_s"] = round(time.perf_counter() - t, 3)
            if lvl == 19:
                t = time.perf_counter()
                assert zstd.decompress(c) == b
                r["zstd19_dec_s"] = round(time.perf_counter() - t, 3)
                r["zstd19_deterministic"] = zstd.compress(b, level=19) == c
        r["gzip9"] = len(gzip.compress(b, 9, mtime=0))
        res.setdefault("sizes", {})[name] = r
        print(name, r, flush=True)
        return r

    man = json.loads((rel / "manifest.json").read_bytes())
    frame_rec = man["frame"]["record"]
    frame = LocalFrame.from_record(frame_rec)
    name, dec = pf.find_features(rel)
    feats = dec["features"]
    blobs = [pf.feature_record_bytes(f) for f in feats]
    if name == "features.json":
        jb = (rel / "features.json").read_bytes()
    else:
        jb = canon.canonical_bytes({"schema": "o3e.feature", "schema_version": 1, "collection": True,
                                    "features": [json.loads(b) for b in blobs]})
    sizes(jb, "features.json")
    t = time.perf_counter()
    json.loads(jb)
    res["features_json_parse_s"] = round(time.perf_counter() - t, 3)
    t = time.perf_counter()
    ab = pf.features_arrow(blobs, frame_rec)
    res["features_arrow_enc_s"] = round(time.perf_counter() - t, 3)
    res["features_arrow_deterministic_inproc"] = pf.features_arrow(blobs, frame_rec) == ab
    res["features_arrow_sha256"] = h(ab)
    t = time.perf_counter()
    back = pf.read_features_arrow(ab)["features"]
    res["features_arrow_dec_s"] = round(time.perf_counter() - t, 3)
    res["features_arrow_roundtrip_exact"] = [pf.feature_record_bytes(f) for f in back] == blobs
    sizes(ab, "features.arrow")
    table = pa.ipc.open_file(pa.py_buffer(ab)).read_all()
    for codec in ("zstd", "lz4"):
        sink = pa.BufferOutputStream()
        with pa.ipc.new_file(sink, table.schema, options=pa.ipc.IpcWriteOptions(compression=codec)) as w:
            w.write_table(table)
        res.setdefault("sizes", {})[f"features.arrow[ipc-{codec}]"] = {"raw": len(sink.getvalue())}
    for codec in ("none", "zstd"):
        sink = pa.BufferOutputStream()
        t = time.perf_counter()
        pq.write_table(table, sink, compression=codec)
        b1 = sink.getvalue().to_pybytes()
        sink2 = pa.BufferOutputStream()
        pq.write_table(table, sink2, compression=codec)
        res.setdefault("sizes", {})[f"features.parquet[{codec}]"] = {
            "raw": len(b1), "enc_s": round(time.perf_counter() - t, 3) / 2,
            "deterministic_inproc": sink2.getvalue().to_pybytes() == b1}
    # geometry vs metadata split of the authoritative table
    geo = pa.table({"positions": table.column("positions"), "triangles": table.column("triangles")})
    meta = table.drop_columns(["positions", "triangles"])
    for nm, tb in (("features.arrow[geometry-cols]", geo), ("features.arrow[metadata-cols]", meta)):
        sink = pa.BufferOutputStream()
        with pa.ipc.new_file(sink, tb.schema) as w:
            w.write_table(tb)
        sizes(sink.getvalue().to_pybytes(), nm)
    # per-class geometry bytes (int32 positions 12 B/vertex + u32 triangles 12 B/triangle)
    pc = {}
    for f in feats:
        c = pc.setdefault(f["class"], {"features": 0, "vertices": 0, "triangles": 0})
        c["features"] += 1
        c["vertices"] += len(f["positions_q"])
        c["triangles"] += len(f["triangles"])
    for c in pc.values():
        c["geometry_bytes"] = 12 * c["vertices"] + 12 * c["triangles"]
    res["per_class"] = pc

    # collision
    cb = (rel / "collision.o3col").read_bytes()
    col = pf.read_o3col(cb)
    if col["version"] == 1:
        sizes(cb, "collision.o3col[v1]")
    t = time.perf_counter()
    surf = {f["feature_id"]: f for f in feats}

    def fields(f):
        mat = products_real._attr(f, "material", f["class"])
        return {"class": f["class"], "physics_material": products_real.PHYSICS.get(mat, "unknown"), "kind": f["kind"]}
    c2 = pf.collision_o3col_v2(feats, frame_rec, fields)
    res["collision_v2_enc_s"] = round(time.perf_counter() - t, 3)
    res["collision_v2_deterministic_inproc"] = pf.collision_o3col_v2(feats, frame_rec, fields) == c2
    sizes(c2, "collision.o3col[v2]")
    d2 = pf.read_o3col(c2)
    V2 = pf.collision_enu(d2, frame)
    V1 = pf.collision_enu(col, frame)
    same_t = len(d2["T"]) == len(col["T"])
    res["collision_v2_vs_v1_exact"] = bool(same_t and np.array_equal(V2[d2["T"]], V1[col["T"]]))
    res["collision_vertices"] = {"v1": int(len(V1)), "v2_welded": int(len(V2))}
    del surf

    # visual
    gb = (rel / "visual.glb").read_bytes()
    sizes(gb, "visual.glb")
    if gltfpack:
        with tempfile.TemporaryDirectory(dir="/home/tecnagamer/open3dearth-data/build/tmp") as td:
            src = Path(td) / "in.glb"
            src.write_bytes(gb)
            variants = {"meshopt_noq": ["-noq", "-c"], "meshopt_q14": ["-c"], "meshopt_q16": ["-vp", "16", "-c"],
                        "meshopt_cc_q16": ["-vp", "16", "-cc"], "quant_q16_only": ["-vp", "16"]}
            for vn, args in variants.items():
                dst = Path(td) / f"{vn}.glb"
                t = time.perf_counter()
                cmd = ["nice", "-n", "19", "node", str(gltfpack / "cli.js"), "-i", str(src), "-o", str(dst),
                       "-kn", "-km", "-ke"] + args
                p = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
                el = round(time.perf_counter() - t, 2)
                if p.returncode != 0:
                    res.setdefault("gltfpack_errors", {})[vn] = p.stderr[-500:]
                    continue
                b = dst.read_bytes()
                r = sizes(b, f"visual.glb[{vn}]")
                r["enc_s"] = el
                r["args"] = args
    # small JSON products
    for fn in ("provenance.json", "manifest.json", "ledger.json", "ownership.json"):
        if (rel / fn).is_file():
            sizes((rel / fn).read_bytes(), fn)
    out.write_text(json.dumps(res, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
