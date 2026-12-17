"""INSTR-4: tile classes out of the baked GLB and into instruction objects (research/places/instr4/DESIGN_NOTES.md).
Opt-in (build_site(..., instr_classes=...)); without it build.py is unchanged.

Per tile ONE brotli-11 O3I object g/<lvl>_<x>_<y>.o3i.br: GMAT (material names) + GEOM (compiler/instr/geom.py: the
generator's triangles, integer residuals against predictions the reader repeats) and, on L0, HGRD (the 16 m ground grid as
a parametric heightfield, compiler/instr/geom_l0.py). Every (tile, material) primitive of a switched class leaves the GLB
in full; a tile whose primitives all left has no GLB.

Checks (all fail closed, GeomError): the text rule on every chunk before writing; every written object, decoded by the
reader's own JS (geom_check.mjs), gives the generator's triangles in order: positions within 0.5 mm of the level's
positions, normals equal to the baked tile's int8 normals, uvs equal to the level's uvs (1e-4 units), and the GPU arrays
within the position budget (L2: 2.0 mm as INSTR-3; L0/L1: the baked tile's own quantum + 0.5 mm).
"""
from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
from pathlib import Path

import numpy as np

from ..instr import container as K
from ..instr import geom as G
from ..instr import geom2 as G2
from ..instr import geom_l0 as H
from ..instr.inventory4 import CLASSES, class_of
from .dae_read import level_to_gl
from .facades import brotli, node_run, FacadeError

REPO = Path(__file__).resolve().parents[2]
JS = REPO / "compiler" / "instr" / "js"
SITE_JS = ("geom_worker.mjs", "geom_decode.mjs", "geom_l0.mjs", "o3i_read.mjs")
SITE_DIR = "instr"
SUFFIX = ".o3i.br"
ALLOWED_TYPES = (b"GEOM", b"GEO2", b"GMAT", b"HGRD")
REQUIRES = "o3e-geom-o3i@1"
L2_CLASSES = tuple(c for c, _ in CLASSES) + ("other",)
TOKENS = L2_CLASSES + ("L1", "L0")
CELL = {0: 2048.0, 1: 512.0, 2: 128.0}
L2_BUDGET_MM = 2.0
QMAX = 65535


class GeomError(ValueError):
    pass


def parse_classes(spec) -> tuple:
    """'all' | comma list of TOKENS -> sorted tuple; unknown names refused"""
    if isinstance(spec, str):
        spec = [s.strip() for s in spec.split(",") if s.strip()]
    spec = list(spec or ())
    if spec == ["all"]:
        return tuple(sorted(TOKENS))
    bad = [s for s in spec if s not in TOKENS]
    if bad or not spec:
        raise GeomError(f"unknown instruction classes {bad}; known: {', '.join(TOKENS)}, all")
    return tuple(sorted(set(spec)))


def gl_n8(nrm_level):
    """the baked tile's int8 normals (gltf.write_tile on level_to_gl), returned in the level frame"""
    nr = level_to_gl(np.asarray(nrm_level, np.float64))
    ln = np.linalg.norm(nr, axis=1, keepdims=True)
    nr = np.where(ln > 1e-9, nr / np.maximum(ln, 1e-9), [0.0, 1.0, 0.0])
    g = np.clip(np.round(nr * 127), -127, 127).astype(np.int64)
    return np.stack([g[:, 0], -g[:, 2], g[:, 1]], axis=1)


def gl_to_level(p):
    p = np.asarray(p, np.float64)
    return np.stack([p[:, 0], -p[:, 2], p[:, 1]], axis=1)


class Plan:
    """collects the switched primitives per (level, tile, material) while build.assemble runs, then writes the objects"""

    def __init__(self, classes, log=print, fmt=1):
        self.classes = parse_classes(classes)
        if fmt not in (1, 2):
            raise GeomError(f"unknown instruction object format {fmt}")
        self.fmt = fmt                  # 1: GEOM (INSTR-4); 2: GEO2 (INSTR-5 codec v2, merged tile objects)
        self.l2 = frozenset(c for c in self.classes if c in L2_CLASSES)
        self.l1, self.l0 = "L1" in self.classes, "L0" in self.classes
        self.tiles = {}                 # (lvl, x, y) -> {mat: [(P level abs, N8 level | None, UV | None, T)]}
        self.hgrd = {}                  # (0, x, y) -> (payload, truth meshes)
        self.taken = {}                 # class -> triangles
        self.baked_step = {}            # (lvl, x, y) -> step of the GLB the tile would have had (L0/L1 budget)
        log(f"instruction classes: {', '.join(self.classes)}")

    # ---- taking ----------------------------------------------------------------------------------------------------
    def take_l2(self, key, mat, pos, nrm, uv, tris) -> bool:
        cls = class_of(mat)
        if cls not in self.l2:
            return False
        self.tiles.setdefault((2, key[0], key[1]), {}).setdefault(mat, []).append(
            (np.asarray(pos, np.float64), gl_n8(nrm) if nrm is not None else None,
             np.asarray(uv, np.float64) if uv is not None else None, np.asarray(tris, np.int64).reshape(-1, 3)))
        self.taken[cls] = self.taken.get(cls, 0) + len(tris)
        return True

    def take_prims(self, lvl, key, prims):
        """merged base prims of an L0/L1 node (glTF frame, no normals/uv) -> taken; the caller drops them"""
        allp = np.concatenate([p["pos"] for p in prims]) if prims else None
        if allp is not None:
            self.baked_step[(lvl, key[0], key[1])] = float(max((allp.max(axis=0) - allp.min(axis=0)).max(), 1e-3)) / QMAX
        for p in prims:
            idx = np.asarray(p["idx"]).reshape(-1, 3)
            if p.get("nrm") is not None or p.get("uv") is not None:
                raise GeomError("an L0/L1 primitive with normals or uv (not a release base primitive)")
            self.tiles.setdefault((lvl, key[0], key[1]), {}).setdefault(p["mat"], []).append(
                (gl_to_level(p["pos"]), None, None, idx.astype(np.int64)))
            name = f"L{lvl}"
            self.taken[name] = self.taken.get(name, 0) + len(idx)

    def take_hgrd(self, key, xs, ys, z, cmat_names, grid_prims, step, all_prims_pos=None):
        """L0 ground grid of tile `key` (cells whose centre lies in it) as HGRD; grid_prims = the merged prims it replaces
        (the check's truth)"""
        size = CELL[0]
        ox, oy = key[0] * size, key[1] * size
        cx = xs[:-1] + step / 2
        cy = ys[:-1] + step / 2
        ii = np.flatnonzero(np.floor(cx / size) == key[0])
        jj = np.flatnonzero(np.floor(cy / size) == key[1])
        if not len(ii) or not len(jj):
            return
        i0, i1, j0, j1 = ii[0], ii[-1] + 1, jj[0], jj[-1] + 1
        sub = cmat_names[j0:j1, i0:i1]
        names = sorted({n for n in sub.ravel().tolist() if n})
        cell = np.full(sub.shape, -1, np.int64)
        for k, n in enumerate(names):
            cell[sub == n] = k
        zz = z[j0:j1 + 1, i0:i1 + 1]
        valid = ~np.isnan(zz)
        z_mm = np.where(valid, np.round(np.nan_to_num(zz) * 1000), 0).astype(np.int64)
        x0 = int(round((xs[i0] - ox) * 1000))
        y0 = int(round((ys[j0] - oy) * 1000))
        step_mm = int(round(step * 1000))
        payload = H.encode(x0, y0, step_mm, z_mm, valid, cell, [BASE(n) for n in names])
        truth = {p["mat"]: [(gl_to_level(p["pos"]), None, None, np.asarray(p["idx"]).reshape(-1, 3).astype(np.int64))]
                 for p in grid_prims}
        self.hgrd[(0, key[0], key[1])] = (payload, truth)
        self.taken["L0"] = self.taken.get("L0", 0) + sum(len(p["idx"]) // 3 for p in grid_prims)
        if all_prims_pos is not None:
            self.baked_step[(0, key[0], key[1])] = float(max((all_prims_pos.max(axis=0) - all_prims_pos.min(axis=0)).max(),
                                                              1e-3)) / QMAX

    def keys(self, lvl):
        return sorted({(k[1], k[2]) for k in list(self.tiles) + list(self.hgrd) if k[0] == lvl})

    def mats(self):
        return {m for d in self.tiles.values() for m in d} | {m for _, t in self.hgrd.values() for m in t}

    # ---- objects ---------------------------------------------------------------------------------------------------
    def format2_tiles(self, fac_dir, fac_info):
        """Adapt the Fells collectors to the same per-tile inputs as the chunk stores."""
        from .tilewriter import Tile
        fac_info = fac_info or {}
        keys = set(self.tiles) | set(self.hgrd) | {(2, *xy) for xy in fac_info}
        for key in sorted(keys):
            lv, x, y = key
            fac = fac_info.get((x, y)) if lv == 2 else None
            if fac is not None:
                fac = dict(fac, data=(fac_dir / fac["file"]).read_bytes())
            yield Tile(key, self.tiles.get(key), self.hgrd.get(key), fac, self.baked_step.get(key, 0.0))

    def write_objects(self, out_dir: Path, deny, log=print, check=True) -> dict:
        """-> {(lvl, x, y): {"file", "root", "bytes", "raw", "origin", "bbox_gl", "sha256", "gpu_bytes"}}"""
        from ..ops.export_package import FoldedDenylist
        fd = FoldedDenylist.of(deny) if deny is not None else None
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(prefix=".geo_", dir=out_dir.parent))
        info, pairs, manifest = {}, [], []
        try:
            for tk in sorted(set(self.tiles) | set(self.hgrd)):
                raw = tmp / f"{tk[0]}_{tk[1]}_{tk[2]}.o3i"
                v, row = prepare_geometry(raw, tk, self.tiles.get(tk), self.hgrd.get(tk),
                                          self.baked_step.get(tk, 0.0), fd, self.fmt)
                dst = out_dir / v["file"]
                pairs.append((raw, dst))
                info[tk] = v
                manifest.append(dict(row, file=str(dst)))
            try:
                brotli(pairs, "compress")
            except FacadeError as e:
                raise GeomError(str(e)) from None
            for k, v in info.items():
                data = (out_dir / v["file"]).read_bytes()
                v["bytes"], v["sha256"] = len(data), hashlib.sha256(data).hexdigest()
            if check:
                self.check_report = check_geometry(manifest, tmp, info)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        log(f"geometry objects: {len(info)}, {sum(v['bytes'] for v in info.values())} bytes (brotli-11)")
        return info


def _mesh(origin, parts):
    P = np.concatenate([p for p, _, _, _ in parts])
    base = np.cumsum([0] + [len(p) for p, _, _, _ in parts])
    T = np.concatenate([t + b for (_, _, _, t), b in zip(parts, base)])
    N = np.concatenate([n for _, n, _, _ in parts]) if parts[0][1] is not None else None
    UV = np.concatenate([u for _, _, u, _ in parts]) if parts[0][2] is not None else None
    if any((n is None) != (N is None) or (u is None) != (UV is None) for _, n, u, _ in parts):
        raise GeomError("parts of one material differ in their attributes")
    Pq = np.round((P - origin) * 1000).astype(np.int64)
    UVq = None
    if UV is not None:
        UVq = np.round(UV * G.UV_UNITS).astype(np.int64)
    return (Pq, N, UVq, T), (P - origin, N, UV, T)


def prepare_geometry(raw, key, mats, hgrd, baked_step, fd, fmt, *, budget=None):
    """Write one raw geometry reference and independent corner truth for geom_check."""
    lvl, x, y = key
    origin = np.array([x * CELL[lvl], y * CELL[lvl], 0.0])
    chunks, tm, lo, hi = [], [], np.full(3, np.inf), np.full(3, -np.inf)
    common = {"level": lvl, "x": x, "y": y, "codec": 0}
    if mats:
        names = sorted(mats)
        enc = []
        for m in names:
            e, t = _mesh(origin, mats[m])
            enc.append(e)
            tm.append((m, t))
        chunks.append(dict(common, type=b"GMAT",
                           payload=json.dumps(names, separators=(",", ":"), ensure_ascii=False).encode()))
        chunks.append(dict(common, type=b"GEO2", payload=G2.encode_tile(enc)) if fmt == 2 else
                      dict(common, type=b"GEOM", payload=G.encode_tile(enc)))
    if hgrd is not None:
        payload, truth = hgrd
        chunks.append(dict(common, type=b"HGRD", payload=payload))
        for m in sorted(truth):
            P, N, UV, T = truth[m][0]
            tm.append((m, (P - origin, N, UV, T)))
    for c in chunks:
        if fd is not None and fd.text_denied(bytes(c["payload"])):
            raise GeomError("a geometry chunk contains a denied identifier")
    for _, (P, _, _, _) in tm:
        g = level_to_gl(P)
        lo, hi = np.minimum(lo, g.min(axis=0)), np.maximum(hi, g.max(axis=0))
    buf = K.write(chunks)
    t = K.read_table(buf, frozenset(ALLOWED_TYPES))
    if budget:
        truth_bytes = sum(t.size * 8 * (3 + 3 * (n is not None) + 2 * (uv is not None))
                          for _, (_, n, uv, t) in tm)
        budget.check(len(buf) + truth_bytes, path=raw.parent)
    raw.write_bytes(buf)
    og = level_to_gl(origin[None, :])[0]
    info = {"file": f"{lvl}_{x}_{y}{SUFFIX}", "root": t["root"].hex(), "raw": len(buf), "origin": origin.tolist(),
            "bbox_gl": [round(float(v), 2) for v in list(og + lo) + list(og + hi)]}
    # L0/L1: half a baked step + half the stream quantum + float32 rounding within the cell.
    tol = L2_BUDGET_MM if lvl == 2 else max(L2_BUDGET_MM, baked_step / 2 * 1000 + 0.5
                                            + 2 * CELL[lvl] * 2.0 ** -24 * 1000)
    truth_path = raw.with_suffix(".truth")
    return info, {"file": str(raw), "truth": str(truth_path), "lvl": lvl, "x": x, "y": y,
                  "gpu_budget_mm": tol, "meshes": _truth(truth_path, tm)}


def _truth(path: Path, tm) -> list:
    """corner arrays per mesh, float64 little endian: positions (3 per corner, level metres from the origin), normals
    (int8 values), uvs -> manifest entries"""
    out = []
    with open(path, "wb") as fh:
        for m, (P, N, UV, T) in tm:
            c = T.ravel()
            fh.write(np.ascontiguousarray(P[c], "<f8").tobytes())
            if N is not None:
                fh.write(np.ascontiguousarray(N[c], "<f8").tobytes())
            if UV is not None:
                fh.write(np.ascontiguousarray(UV[c], "<f8").tobytes())
            out.append({"mat": m, "nt": len(T), "nrm": N is not None, "uv": UV is not None})
    return out


def check_geometry(manifest, tmp: Path, info) -> dict:
    mp = tmp / "manifest.json"
    mp.write_text(json.dumps(manifest))
    r = node_run("geom_check.mjs", [mp])
    try:
        rep = json.loads(r.stdout)
    except ValueError:
        raise GeomError("geometry identity check failed to run: " + (r.stderr.strip().splitlines() or ["?"])[-1]) from None
    if r.returncode != 0 or not rep.get("pass"):
        raise GeomError("geometry objects do not decode to the generator's triangles: " + "; ".join(rep.get("problems", [])[:5]))
    checked = {(o["lvl"], o["x"], o["y"]): o for o in rep["objects"]}
    if len(rep["objects"]) != len(manifest) or checked.keys() != info.keys():
        raise GeomError("incomplete geometry check")
    for key, o in checked.items():
        info[key].update(gpu_bytes=o["gpu_bytes"], frame_fits=o.get("frameFits"))
    return rep


def BASE(name: str) -> str:
    from .build import BASE_PREFIX
    return BASE_PREFIX + name


def site_files(stage: Path) -> list:
    out = []
    for name in SITE_JS:
        data = (JS / name).read_bytes()
        p = Path(stage) / SITE_DIR / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        out.append((f"{SITE_DIR}/{name}", hashlib.sha256(data).hexdigest()))
    return out


def index_block(classes, files: list) -> dict:
    return {"worker": f"{SITE_DIR}/geom_worker.mjs", "encoding": "br", "classes": list(classes),
            "codec": "o3e-geom@1 (positions 1 mm, int8 normals, uv 1e-4)", "files": dict(files)}
