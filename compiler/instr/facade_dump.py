"""INSTR-2 (research/places/instr2/DESIGN_NOTES.md): ground truth for the reader-side facade expander.

Runs the BeamNG adapter build with the WEB-1 open-only flags (web1/build_open.sh) and records, per building, exactly
what Facades._building got and what it emitted, then stops the build right after Facades.generate (nothing else of
the level is written). Nothing in the adapter is changed: two methods are wrapped for the duration of this process only.

Recorded per building (generate order = sorted feature ids):
  inputs : the wall segments (outward normal n, offset d, texture phase, and the segment's own released triangles
           Segment.src, oriented as the builder keeps them), the rest-wall and steep-roof soups, the layout record,
           the material names the library chose ({palette: name or None}, roof name or None)
  outputs: per material, the vertices (P, N, UV before the library's uv_scale) and triangles the building appended
  timing : wall time of _build (the emission from the record) and of the whole _building (layout + build)
Files (out dir): truth.json (index), in.f64, outP.f64, outN.f64, outUV.f64, outT.u32 (little-endian).

Usage (heavy: about 4 min, under the shared heavy lock):
  flock -w 3000 /tmp/o3e-heavy.lock nice -n 19 <py> -I -B compiler/instr/facade_dump.py [--continue] <out_dir> <build args...>
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path[:0] = [str(REPO), str(REPO / "compiler" / "adapters"), str(REPO / "compiler" / "adapters" / "beamng")]


class _Done(Exception):
    pass


# CITY-1 (research/places/city1/DESIGN_NOTES.md section 5): with --continue as the first argument the build is NOT stopped
# after Facades.generate: one adapter run gives the whole build and the truth dump (the wrappers only record).
CONTINUE = False


def main(argv):
    global CONTINUE
    if argv and argv[0] == "--continue":
        CONTINUE, argv = True, argv[1:]
    out_dir = Path(argv[0])
    out_dir.mkdir(parents=True, exist_ok=True)
    from beamng import facade as FA
    from beamng import matlib as ML
    import run as RUN

    recs, fin, fP, fN, fUV, fT = [], [], [], [], [], []
    cnt = {"in": 0, "v": 0, "t": 0}
    orig_building, orig_build, orig_generate = FA.Facades._building, FA.Facades._build, FA.Facades.generate

    def build_wrap(self, segs, layout, supplied=False):
        t0 = time.perf_counter()
        r = orig_build(self, segs, layout, supplied)
        self._dump_tb = time.perf_counter() - t0
        return r

    def mats_of(self):
        return {k: (len(v["P"]), len(v["T"])) for k, v in dict.items(self.out.m)}

    def building_wrap(self, fid, C, layout=None):
        segs = FA.wall_segments(C)
        rw = np.concatenate(self.rest_wall[fid]) if self.rest_wall[fid] else np.zeros((0, 3, 3))
        rr = np.concatenate(self.rest_roof[fid]) if self.rest_roof[fid] else np.zeros((0, 3, 3))
        before = mats_of(self)
        t0 = time.perf_counter()
        info = orig_building(self, fid, C, layout)
        tall = time.perf_counter() - t0
        seg_rec = []
        for s in segs:
            seg_rec.append({"n": [float(s.n[0]), float(s.n[1])], "d": s.d, "phase": float(s.phase),
                            "ntri": int(len(s.src))})
            fin.append(np.asarray(s.src, np.float64).ravel())
        fin.append(rw.ravel())
        fin.append(rr.ravel())
        outs = []
        for k, v in sorted(dict.items(self.out.m)):
            p0, t0_ = before.get(k, (0, 0))
            nv, nt = len(v["P"]) - p0, len(v["T"]) - t0_
            if nv == 0 and nt == 0:
                continue
            fP.append(np.asarray(v["P"][p0:], np.float64).ravel())
            fN.append(np.asarray(v["N"][p0:], np.float64).ravel())
            fUV.append(np.asarray(v["UV"][p0:], np.float64).ravel())
            fT.append((np.asarray(v["T"][t0_:], np.int64) - p0).astype(np.uint32).ravel())
            outs.append({"mat": k, "nv": nv, "nt": nt})
        lib = self.matlib
        pal = {}
        if lib is not None:
            for (f, p), (name, _r) in lib.choice.items():
                if f == fid:
                    pal[p] = name
        recs.append({"fid": fid, "segs": seg_rec, "nrw": int(len(rw)), "nrr": int(len(rr)),
                     "mats": pal, "roof": (lib.roofs.get(fid) if lib is not None else None),
                     "roof_seen": (fid in lib.roofs) if lib is not None else False,
                     "out": outs, "t_build_ms": round(1000 * getattr(self, "_dump_tb", 0.0), 3),
                     "t_building_ms": round(1000 * tall, 3), "tris": int(info.get("tris", 0)) if "tris" in info else None,
                     "layout": self.layouts.get(fid)})
        return info

    def generate_wrap(self, layouts=None):
        t0 = time.perf_counter()
        rep = orig_generate(self, layouts)
        tg = time.perf_counter() - t0
        lib = self.matlib

        def cat(parts, dt):
            return np.concatenate(parts).astype(dt) if parts else np.zeros(0, dt)
        cat(fin, "<f8").tofile(out_dir / "in.f64")
        cat(fP, "<f8").tofile(out_dir / "outP.f64")
        cat(fN, "<f8").tofile(out_dir / "outN.f64")
        cat(fUV, "<f8").tofile(out_dir / "outUV.f64")
        cat(fT, "<u4").tofile(out_dir / "outT.u32")
        doc = {"kind": "o3e-instr2-facade-truth@1", "generate_s": round(tg, 3),
               "style": self.style_name, "roof_nz": self.roof_nz,
               "uv_scale": ({k: list(v["uv_scale"]) for k, v in lib.specs.items()} if lib is not None else {}),
               "stone_repeat": (list(lib.tex.get("stone_ashlar")["repeat_m"]) if lib is not None else None),
               "buildings": recs}
        (out_dir / "truth.json").write_text(json.dumps(doc, separators=(",", ":")))
        print(f"facade truth: {len(recs)} buildings, generate {tg:.1f} s", flush=True)
        if CONTINUE:                    # CITY-1: let the build finish (build + truth from one adapter run)
            return rep
        raise _Done()

    FA.Facades._building, FA.Facades._build, FA.Facades.generate = building_wrap, build_wrap, generate_wrap
    try:
        rc = RUN.main(argv[1:])
    except _Done:
        return 0
    if CONTINUE:
        if not (out_dir / "truth.json").is_file():
            print("the build ended without reaching Facades.generate", file=sys.stderr)
            return 1
        return int(rc or 0)
    print("the build ended without reaching Facades.generate", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
