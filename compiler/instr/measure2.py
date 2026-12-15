"""INSTR-2 measurement driver: facades-from-records file for Fells Point, sizes per chunk type.
WEB-4: no zone by default (every building carries its facade records); the denylist TEXT gate runs on every chunk.
`main(privacy_zone=True)` restores the INSTR-2 zone-gated run (opt-in tooling).

Reads (read only): the facade truth dump (<data>/instr2/tmp/truth, facade_dump.py), the cv9 release, the owner's
denylist (pinned, through compiler/web/zone.Zone.load; nothing from it is printed or written: only counts).
Writes: <data>/instr2/fells_facades_v1.o3i (LOCAL ARTEFACT, not for publication without the owner's go) and
<data>/instr2/results/measure2.json.
  nice -n 19 <py> -I -B -c "import sys; sys.path.insert(0,'<repo>'); from compiler.instr import measure2; measure2.main()"
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

from . import container as K
from . import facade_file as F
from . import records as R
from . import codec as C

DATA = Path("/home/tecnagamer/open3dearth-data")
REPO = Path(__file__).resolve().parents[2]
REL = DATA / "out/cv9/compile/releases/88c56ad732c99d16fadd500e36601c9681cfa1363e0708349d91499450df3525"
TRUTH = DATA / "instr2/tmp/truth"
REGION = REPO / "compiler/real/regions/fellspoint_place3_cv9r.json"
FRAME = "sha256:35a8f2cec6f9b93689d98bcfb48c9421cb519597087adf02ad6cb09ecacb799e"
OUT = DATA / "instr2"


def stable_ids(fids) -> dict:
    from compiler import product_formats as pf
    out = {}
    for f in pf.read_features(REL):
        if f["feature_id"] in fids:
            k = f["external_keys"][0] if f["external_keys"] else ["", ""]
            out[f["feature_id"]] = [f["class"], k[0], k[1]]
    return out


def main(privacy_zone=False):
    sys.path[:0] = [str(REPO)]
    from compiler.web.zone import Zone
    rep = {}
    t0 = time.perf_counter()
    bs, lib = F.load_truth(TRUTH)
    fps = F.release_footprints(REL, {b["fid"] for b in bs})
    rep["load_s"] = round(time.perf_counter() - t0, 1)
    zone, deny = Zone.load(DATA / "private" / "denylist.json", json.loads(REGION.read_text()), FRAME)
    if not privacy_zone:
        zone = None                                   # WEB-4 default: no zone gate
    keep, held = F.select_public(bs, fps, zone)
    rep["buildings"] = {"records": len(bs), "public_with_facades": len(keep), "held_back_massing": held,
                        "no_footprint": sum(b["fid"] not in fps for b in bs)}
    ids = stable_ids({b["fid"] for b in keep})
    sizes = {}
    for q_um in (1000, 100):
        ch = F.build_chunks(keep, fps, lib, ids, q_um=q_um, codec=C.RAW)
        acc = {}
        for c in ch:
            t = c["type"].decode()
            a = acc.setdefault(t, {"raw": 0, "zstd19": 0, "chunks": 0})
            a["raw"] += len(c["payload"])
            a["zstd19"] += len(C.compress(c["payload"], C.ZSTD, 19))
            a["chunks"] += 1
        sizes[f"q_{q_um}um"] = acc
        if q_um == 1000:                     # the file: zstd-19 per chunk, through the write gate + read check
            dump = OUT / "results" / "chunks_v1_raw"
            dump.mkdir(parents=True, exist_ok=True)
            idx = []
            with open(dump / "payloads.bin", "wb") as fh:
                off = 0
                for c in ch:
                    fh.write(c["payload"])
                    idx.append({"type": c["type"].decode(), "x": c["x"], "y": c["y"], "off": off, "len": len(c["payload"])})
                    off += len(c["payload"])
            (dump / "index.json").write_text(json.dumps(idx))
            zch = [dict(c, codec=C.ZSTD) for c in ch]
            t1 = time.perf_counter()
            rep["write"] = F.write_file(OUT / "fells_facades_v1.o3i", zch, zone, fps, keep, deny=deny)
            rep["write"]["write_and_scan_s"] = round(time.perf_counter() - t1, 1)
            rep["write"]["sha256"] = hashlib.sha256((OUT / "fells_facades_v1.o3i").read_bytes()).hexdigest()
    rep["sizes"] = sizes
    # the same, without the zone gate: what INSTR-1's FACD measured (all 1,177 records), for comparison
    ch_all = F.build_chunks(bs, fps, lib, None, q_um=1000, codec=C.RAW)
    rep["all_records_facd_zstd19"] = sum(len(C.compress(c["payload"], C.ZSTD, 19)) for c in ch_all if c["type"] == b"FACD")
    (OUT / "results").mkdir(parents=True, exist_ok=True)
    (OUT / "results" / "measure2.json").write_text(json.dumps(rep, indent=1) + "\n")
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
