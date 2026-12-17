"""INSTR-3: facades from instruction files in the browser site (research/places/instr3/DESIGN_NOTES.md). Opt-in
(build_site(..., facade_truth=<dir>)); without it build.py is unchanged.

The level's facade emitter output is replaced by one brotli-encoded O3I object per L2 tile (FACD + BSHL + FMAT critical,
IDS stable ids ancillary, chunks raw inside, the whole file brotli-11) that the reader expands in the Rust reader. The L2 tiles keep every non-facade triangle.

Authority and checks (all fail closed, FacadeError):
  1. the truth dump (compiler/instr/facade_dump.py run with the level's own adapter flags) belongs to THIS level: its
     layout records equal the level's facade_layouts.json, building for building;
  2. the facade materials are written by the facade emitter only: per material, the triangles dropped from the level's
     DAE tiles equal the emitter's own output (count exactly; area to 1e-4 relative + 1e-3 m2: float32 DAE positions);
  3. every written object, decoded the way the reader decodes it, expands to the generator's output for every building
     of the level (facade_check.mjs file mode: 0 decision differences, detail geometry <= 1 mm (measured 0.07 mm),
     wall area within 5e-4) and every building is in exactly one object;
  4. the quantised meshes stay within the error budget (quant_check.mjs, facade_quant.BUDGET);
  5. the denylist TEXT rule runs on every chunk payload and decoded record before anything is written
     (facade_file.text_gate), and scan.scan_site repeats it on the published objects.
"""
from __future__ import annotations

import hashlib
import os
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from ..instr import container as K
from ..instr import facade_file as F
from ..instr.codec import RAW

REPO = Path(__file__).resolve().parents[2]
JS = REPO / "compiler" / "instr" / "js"
READER = ("classic.mjs", "core_glue.mjs", "facade_tables.json", "o3e_reader.wasm")
SITE_JS = ("facade_worker.mjs", *READER)
SITE_DIR = "instr"                      # site-level folder of the worker code and the expander tables
SUFFIX = ".o3i.br"                      # served with Content-Encoding: br (serve.py; R2 object metadata)
ALLOWED_TYPES = (b"FACD", b"BSHL", b"FMAT", b"IDS ")
CRITICAL_TYPES = (b"FACD", b"BSHL", b"FMAT")
STYLE = "o3e-facade@1"
REQUIRES = "o3e-facades-o3i@1"          # index.json "requires": a reader that does not know it must refuse the site
AREA_REL_TOL = 1e-4                     # DAE (float32 positions) against the dump (float64): measured <= 2e-5 on Fells


class FacadeError(ValueError):
    pass


def node_run(script: str, args: list, timeout=1800) -> subprocess.CompletedProcess:
    """this process's own child; output captured; never a shell"""
    return subprocess.run(["node", "--max-old-space-size=8000", str(JS / script)] + [str(a) for a in args],
                          capture_output=True, text=True, timeout=timeout)


def brotli(pairs: list, mode: str) -> None:
    """[(in path, out path)] -> node br.mjs compress|decompress (quality 11, window 2^24)"""
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
        json.dump([[str(a), str(b)] for a, b in pairs], fh)
    try:
        r = node_run("br.mjs", [mode, fh.name])
    finally:
        Path(fh.name).unlink(missing_ok=True)
    if r.returncode != 0:
        raise FacadeError(f"brotli {mode} failed: " + (r.stderr.strip().splitlines() or ["?"])[-1])


def stable_ids(release_dir, fids) -> dict:
    """{feature id: [class, source, key]} from the release's first external key (INSTR-1 section 3.6)"""
    from .. import product_formats as pf
    out = {}
    for f in pf.read_features(release_dir):
        if f["feature_id"] in fids:
            k = f["external_keys"][0] if f["external_keys"] else ["", ""]
            out[f["feature_id"]] = [f["class"], k[0], k[1]]
    return out


def _tri_area(P, T) -> float:
    t = P[T]
    return float(0.5 * np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1).sum())


class Plan:
    """the facade step of one site build (see the module docstring)"""

    def __init__(self, truth_dir, build_dir, release_dir, log=print):
        self.truth_dir = Path(truth_dir)
        doc = json.loads((self.truth_dir / "truth.json").read_text())
        self.buildings, self.lib = F.load_truth(self.truth_dir)
        lay = json.loads((Path(build_dir) / "facade_layouts.json").read_text())
        want = {L["feature_id"]: json.dumps(L, sort_keys=True) for L in lay.get("layouts") or []}
        have = {b["fid"]: json.dumps(b["layout"], sort_keys=True) for b in self.buildings}
        if want != have:
            raise FacadeError("the facade truth dump does not belong to this level (layout records differ)")
        fids = set(have)
        self.fps = F.release_footprints(release_dir, fids)
        if set(self.fps) != fids:
            raise FacadeError("a facade building has no released footprint")
        self.ids = stable_ids(release_dir, fids)
        # the emitter's own output per material (count, area)
        P = np.fromfile(self.truth_dir / "outP.f64", "<f8").reshape(-1, 3)
        T = np.fromfile(self.truth_dir / "outT.u32", "<u4").astype(np.int64)
        self.truth = {}
        v0 = t0 = 0
        for b in doc["buildings"]:
            for o in b["out"]:
                tt = T[3 * t0:3 * (t0 + o["nt"])].reshape(-1, 3) + v0
                a = self.truth.setdefault(o["mat"], [0, 0.0])
                a[0] += o["nt"]
                a[1] += _tri_area(P, tt)
                v0 += o["nv"]
                t0 += o["nt"]
        if v0 != len(P) or 3 * t0 != len(T):
            raise FacadeError("facade truth output stream not consumed")
        self.mats = frozenset(self.truth)
        self.dropped = {}
        log(f"facades: {len(self.buildings)} buildings with records, {len(self.mats)} facade materials")

    # ---- L2 tiles: the facade materials leave the tiles --------------------------------------------------------------
    def drop(self, mat: str, pos, tris) -> bool:
        if mat not in self.mats:
            return False
        a = self.dropped.setdefault(mat, [0, 0.0])
        a[0] += len(tris)
        a[1] += _tri_area(np.asarray(pos, np.float64), tris)
        return True

    def check_dropped(self):
        bad = []
        for m in sorted(self.mats | set(self.dropped)):
            n_t, a_t = self.truth.get(m, (0, 0.0))
            n_d, a_d = self.dropped.get(m, (0, 0.0))
            if n_t != n_d or abs(a_t - a_d) > AREA_REL_TOL * max(a_t, 1e-9) + 1e-3:
                bad.append(m)
        if bad:
            raise FacadeError(f"{len(bad)} facade materials are not drawn by the facade emitter alone in this level "
                              f"(first: {bad[0]}); refusing to drop them from the tiles")
        return {"materials": len(self.mats), "triangles": sum(v[0] for v in self.dropped.values())}

    # ---- objects ---------------------------------------------------------------------------------------------------
    def chunks_by_tile(self, deny) -> dict:
        ch = F.build_chunks(self.buildings, self.fps, self.lib, self.ids, codec=RAW)
        F.text_gate(ch, deny)                              # before any byte is written
        per = {}
        for c in ch:
            per.setdefault((c["x"], c["y"]), []).append(c)
        return per

    def write_objects(self, out_dir: Path, deny, have_l2: set, log=print, check=True) -> dict:
        """-> {(tx, ty): {"file", "root", "bytes", "raw", "origin", "bbox_gl", "sha256", "gpu_bytes", "gpu_bytes_f32"}}
        Writes <out_dir>/2_<x>_<y>.o3i.br; runs the identity and the budget checks on exactly those bytes."""
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        per = self.chunks_by_tile(deny)
        missing = sorted(k for k in per if k not in have_l2)
        if missing:
            raise FacadeError(f"{len(missing)} facade tiles have no L2 tile to belong to")
        tmp = Path(tempfile.mkdtemp(prefix=".fac_", dir=out_dir.parent))
        info, pairs = {}, []
        try:
            for (tx, ty), ch in sorted(per.items()):
                for c in ch:
                    if c["type"] not in ALLOWED_TYPES:
                        raise FacadeError("unexpected chunk type")
                buf = K.write(ch)
                t = K.read_table(buf, frozenset(ALLOWED_TYPES))
                raw = tmp / f"2_{tx}_{ty}.o3i"
                raw.write_bytes(buf)
                dst = out_dir / f"2_{tx}_{ty}{SUFFIX}"
                pairs.append((raw, dst))
                info[(tx, ty)] = {"file": dst.name, "root": t["root"].hex(), "raw": len(buf),
                                  "origin": [tx * F.TILE, ty * F.TILE, 0.0]}
            brotli(pairs, "compress")
            for k, v in info.items():
                data = (out_dir / v["file"]).read_bytes()
                v["bytes"], v["sha256"] = len(data), hashlib.sha256(data).hexdigest()
            if check:
                rep = self.check_objects([d for _, d in pairs])
                for o in rep["objects"]:
                    tx, ty = o["x"], o["y"]
                    info[(tx, ty)].update(bbox_gl=o["bbox_gl"], gpu_bytes=o["bytes"], gpu_bytes_f32=o["bytes_f32"],
                                          frame_fits=o.get("frameFits"))
                self.check_report = rep
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        log(f"facades: {len(info)} objects, {sum(v['bytes'] for v in info.values())} bytes (brotli-11)")
        return info

    def check_objects(self, paths: list) -> dict:
        """identity (facade_check.mjs file mode against the dump) + quantisation budget (quant_check.mjs) on the
        published bytes. -> {"identity": ..., "totals": ..., "objects": [...]}"""
        paths = [str(p) for p in paths]
        r = node_run("facade_check.mjs", [self.truth_dir, "--file", ",".join(paths), "--rounds", "1"])
        try:
            ident = json.loads(r.stdout)
        except ValueError:
            raise FacadeError("facade identity check failed to run: " + (r.stderr.strip().splitlines() or ["?"])[-1]) from None
        eq = ident.get("equivalence") or {}
        if r.returncode != 0 or not eq.get("pass") or ident.get("buildings") != len(self.buildings):
            raise FacadeError(f"facade objects do not expand to the generator's facades ({eq.get('buildings_not_equivalent')} "
                              f"buildings not equivalent, {ident.get('buildings')} of {len(self.buildings)} compared)")
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            pass
        try:
            q = node_run("quant_check.mjs", paths + ["--json", fh.name])
            rep = json.loads(Path(fh.name).read_text()) if Path(fh.name).stat().st_size else None
        finally:
            Path(fh.name).unlink(missing_ok=True)
        if rep is None:
            raise FacadeError("quantisation check failed to run: " + (q.stderr.strip().splitlines() or ["?"])[-1])
        if q.returncode != 0 or rep["over_budget"]:
            raise FacadeError("quantised facades over the error budget: " + "; ".join(rep["over_budget"]))
        if rep["totals"]["buildings"] != len(self.buildings):
            raise FacadeError("the objects do not hold every facade building exactly once")
        return {"identity": {k: ident[k] for k in ("buildings", "equivalence", "time_ms")}, "totals": rep["totals"],
                "budget": rep["budget"], "objects": rep["objects"]}


def reader_bytes(name: str) -> bytes:
    if name == "o3e_reader.wasm":
        path = Path(os.environ.get("O3E_READER_WASM", JS / name))
        if not path.is_file():
            raise FacadeError("set O3E_READER_WASM to the ABI 4 release module")
        return path.read_bytes()
    return (JS / name).read_bytes()


def site_files(stage: Path) -> list:
    """copy the reader's facade code + tables into <site>/instr/ -> [(site name, sha256)]"""
    out = []
    for name in SITE_JS:
        data = reader_bytes(name)
        p = Path(stage) / SITE_DIR / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        out.append((f"{SITE_DIR}/{name}", hashlib.sha256(data).hexdigest()))
    return out


def index_block(files: list) -> dict:
    sha = dict(files)
    return {"style": STYLE, "worker": f"{SITE_DIR}/facade_worker.mjs", "tables": f"{SITE_DIR}/facade_tables.json",
            "tables_sha256": sha[f"{SITE_DIR}/facade_tables.json"], "encoding": "br", "quant": "u16-pos/i8-nrm/f16-uv@1"}
