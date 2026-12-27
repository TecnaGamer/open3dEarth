"""CITY-1 streaming stitch (research/places/city1/DESIGN_NOTES.md section 4): one browser site from the chunk stores
(compiler/web/store.py) with memory bounded by one tile / one L1 cell / one L0 cell, never by the number of chunks.

The legacy path writes the same site as chunks.stitch -> build.assemble for privacy_zone "off" (the city setting), with one documented
exception: the material of an L0 ground quad when two ground triangles of the same priority and different materials both
contain the quad centre (build.ground_grid then follows GEOS tree order; here the later triangle in chunk order wins).
The zone tooling (privacy_zone "on") keeps the WEB-3 stitch."""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import resource
import shutil
import tempfile
import time
import zlib
from contextlib import ExitStack
from pathlib import Path

import numpy as np

from . import build as WB
from . import frame_record, geoms, gltf, manifest, objects5, scan, tilewriter
from .diskbudget import DiskBudget, DiskFloor, disk_error, run_lock
from .dae_read import level_to_gl
from .store import Store, StoreError, key_name, parse_key
from .zone import BASE_PREFIX, Zone

L0_M, L1_M, L2_M, PACK_M = WB.L0_M, WB.L1_M, WB.L2_M, WB.PACK_M
GBLOCK_M = 512.0                 # ground-triangle blocks of the L0 sampling (bounded memory per block)
GMARGIN_M = 1.0
STEP_M = 16.0                    # = build.ground_grid step
FRAME_REQUIRES = scan.FRAME_REQUIRES


class StitchError(ValueError):
    pass


def rss_mb() -> dict:
    """this process: current and peak resident set (MB) from /proc (Linux) and getrusage"""
    cur = hwm = 0.0
    try:
        for line in Path("/proc/self/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                cur = int(line.split()[1]) / 1024.0
            elif line.startswith("VmHWM:"):
                hwm = int(line.split()[1]) / 1024.0
    except OSError:
        pass
    return {"rss_mb": round(cur, 1), "peak_mb": round(max(hwm, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0), 1)}


# ---- chunk output -> store sections ----------------------------------------------------------------------------------------
def sections_from_owned(conv: dict, facade_mats=(), facade_used=(), objects=None) -> dict:
    """the WEB-2/3 owned output of one chunk (chunks.convert) -> store sections (DESIGN_NOTES section 3). Nothing is
    recomputed differently: L1 pieces, prisms and ground triangles are cut exactly as build.assemble cuts them."""
    feats = conv["features"]
    lo = hi = None
    l1 = {}
    p0 = []
    gT, gpri, gmat, gseq = [], [], [], []
    seq = 0
    for cls, mat, pos, tris in feats:
        if len(pos):
            a, b = pos.min(axis=0), pos.max(axis=0)
            lo = a if lo is None else np.minimum(lo, a)
            hi = b if hi is None else np.maximum(hi, b)
        cen = pos[tris].mean(axis=1) if len(tris) else np.zeros((0, 3))
        keys = np.floor(cen[:, :2] / L1_M).astype(np.int64)
        for key in sorted({tuple(k) for k in keys.tolist()}):
            sel = (keys[:, 0] == key[0]) & (keys[:, 1] == key[1])
            used, tt = WB._keep_tris(pos, tris, sel)
            l1.setdefault(key, []).append((cls, mat, pos[used], tt))
        if cls == "building":
            pr = WB.prism_l0(pos, tris)
            if pr is not None:
                c = pr[0].mean(axis=0)
                p0.append((WB._cell(c[0], c[1], L0_M), cls, mat, pr[0], pr[1]))
        if cls in WB.GROUND_CLASSES and len(tris):
            gT.append(pos[tris])
            gpri.append(np.full(len(tris), WB.GROUND_ORDER[cls], np.int64))
            gmat += [mat] * len(tris)
            gseq.append(np.arange(seq, seq + len(tris), dtype=np.int64))
            seq += len(tris)
    secs = {}
    if gT:
        T = np.concatenate(gT)
        pri, sq = np.concatenate(gpri), np.concatenate(gseq)
        names = sorted(set(gmat))
        code = {m: i for i, m in enumerate(names)}
        mc = np.asarray([code[m] for m in gmat], np.int64)
        bx0 = np.floor((T[:, :, 0].min(axis=1) - GMARGIN_M) / GBLOCK_M).astype(np.int64)
        bx1 = np.floor((T[:, :, 0].max(axis=1) + GMARGIN_M) / GBLOCK_M).astype(np.int64)
        by0 = np.floor((T[:, :, 1].min(axis=1) - GMARGIN_M) / GBLOCK_M).astype(np.int64)
        by1 = np.floor((T[:, :, 1].max(axis=1) + GMARGIN_M) / GBLOCK_M).astype(np.int64)
        for bx in range(int(bx0.min()), int(bx1.max()) + 1):
            for by in range(int(by0.min()), int(by1.max()) + 1):
                sel = (bx0 <= bx) & (bx1 >= bx) & (by0 <= by) & (by1 >= by)
                if sel.any():
                    secs[key_name("g", (bx, by))] = {"T": T[sel], "pri": pri[sel], "mat": mc[sel], "seq": sq[sel],
                                                     "names": names}
    for key, prims in conv["l2"].items():
        secs[key_name("l2", key)] = list(prims)
    for key, pieces in l1.items():
        secs[key_name("l1", key)] = pieces
    p0c = {}
    for key, cls, mat, P, T in p0:                     # one section per L0 cell: the stitch reads one cell at a time
        p0c.setdefault(tuple(key), []).append((key, cls, mat, P, T))
    for key, rows in p0c.items():
        secs[key_name("p0", key)] = rows
    secs["recs"] = conv.get("recs") or {}
    for key, obj in (objects or {}).items():
        secs[key_name("fac", key)] = obj
    secs["meta"] = {
        "chunk": conv["chunk"], "materials": conv["materials"], "amats": conv["amats"], "daylight": conv.get("daylight"),
        "attribution": conv["attribution"], "kept_tris": conv.get("kept_tris"), "dropped_tris": conv.get("dropped_tris"),
        "owned_buildings_clipped": conv.get("owned_buildings_clipped"), "open_only": list(conv.get("open_only") or []),
        "bounds": None if lo is None else [[float(v) for v in lo], [float(v) for v in hi]],
        "ground_tris": int(seq), "facade_mats": sorted(facade_mats), "facade_used": sorted(facade_used),
        "l2_keys": sorted([int(k[0]), int(k[1])] for k in conv["l2"]), "l1_keys": sorted([int(k[0]), int(k[1])] for k in l1),
        "fac_keys": sorted([int(k[0]), int(k[1])] for k in (objects or {})),
        "p0_keys": sorted([int(k[0]), int(k[1])] for k in p0c), "extra": conv.get("extra") or {}}
    return secs


# ---- L0 ground (build.ground_grid, streamed per 512 m block) ---------------------------------------------------------------
def _lattice(lo, hi, step=STEP_M):
    """the 16 m lattice of build.ground_grid over the site bounds (same expressions, same floats)"""
    xs = np.arange(math.floor(lo[0] / step) * step, hi[0] + step, step)
    ys = np.arange(math.floor(lo[1] / step) * step, hi[1] + step, step)
    return xs, ys


def _sample(p, cand):
    """-> (z, material name or "") per point: z = max over every containing triangle (as ground_grid); material = highest
    priority, then the LAST triangle in global sequence (chunk rank, then the chunk's own order). DESIGN_NOTES 4.4."""
    import shapely
    z = np.full(len(p), np.nan)
    mat = np.full(len(p), "", object)
    if cand is None or not len(p):
        return z, mat
    T, pri, gseq, names = cand
    if not len(T):
        return z, mat
    tree = shapely.STRtree(shapely.polygons(np.concatenate([T[:, :, :2], T[:, :1, :2]], axis=1)))
    pi, ti = tree.query(shapely.points(p), predicate="intersects")
    a, b, c = T[ti, 0], T[ti, 1], T[ti, 2]
    v0, v1, v2 = b[:, :2] - a[:, :2], c[:, :2] - a[:, :2], p[pi] - a[:, :2]
    den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]
    ok = np.abs(den) > 1e-9
    den = np.where(ok, den, 1)
    u = (v2[:, 0] * v1[:, 1] - v1[:, 0] * v2[:, 1]) / den
    v = (v0[:, 0] * v2[:, 1] - v2[:, 0] * v0[:, 1]) / den
    zz = a[:, 2] + u * (b[:, 2] - a[:, 2]) + v * (c[:, 2] - a[:, 2])
    pi, ti, zz = pi[ok], ti[ok], zz[ok]
    if not len(pi):
        return z, mat
    zmax = np.full(len(p), -np.inf)
    np.maximum.at(zmax, pi, zz)
    hit = np.isfinite(zmax)
    z[hit] = zmax[hit]
    o = np.lexsort((gseq[ti, 1], gseq[ti, 0], pri[ti], pi))
    last = np.ones(len(o), bool)
    last[:-1] = pi[o][1:] != pi[o][:-1]
    w = o[last]
    mat[pi[w]] = names[ti[w]]
    return z, mat


def _ground_candidates(stores, gsets, block):
    parts = []
    nm = key_name("g", block)
    for rank, s in enumerate(stores):
        if nm in gsets[rank]:
            g = s.get(nm)
            names = np.asarray(g["names"], object)
            parts.append((g["T"], g["pri"], np.column_stack([np.full(len(g["seq"]), rank, np.int64), g["seq"]]),
                          names[g["mat"]]))
    if not parts:
        return None
    return (np.concatenate([x[0] for x in parts]), np.concatenate([x[1] for x in parts]),
            np.concatenate([x[2] for x in parts]), np.concatenate([x[3] for x in parts]))


def _ground_grid(stores, gsets, xs, ys, cell):
    """One L0 slice of the global lattice, shared by the GLB and HGRD paths."""
    cx0, cy0 = cell[0] * L0_M, cell[1] * L0_M
    nx, ny = len(xs), len(ys)
    ia = int(np.searchsorted(xs, cx0, "left"))
    ib = min(int(np.searchsorted(xs, cx0 + L0_M, "left")), nx - 1)            # quads with lower-left xs[i] in the cell
    ja = int(np.searchsorted(ys, cy0, "left"))
    jb = min(int(np.searchsorted(ys, cy0 + L0_M, "left")), ny - 1)
    if ia >= ib or ja >= jb:
        return None
    Z = np.full((jb + 1 - ja, ib + 1 - ia), np.nan)
    CM = np.full((jb - ja, ib - ia), "", object)
    for bx in range(int(math.floor(xs[ia] / GBLOCK_M)), int(math.floor(xs[ib] / GBLOCK_M)) + 1):
        for by in range(int(math.floor(ys[ja] / GBLOCK_M)), int(math.floor(ys[jb] / GBLOCK_M)) + 1):
            # lattice corners in the closed block, quad centres of quads whose lower-left corner is in the half-open block
            ci = np.nonzero((xs[ia:ib + 1] >= bx * GBLOCK_M) & (xs[ia:ib + 1] <= (bx + 1) * GBLOCK_M))[0]
            cj = np.nonzero((ys[ja:jb + 1] >= by * GBLOCK_M) & (ys[ja:jb + 1] <= (by + 1) * GBLOCK_M))[0]
            qi = np.nonzero((xs[ia:ib] >= bx * GBLOCK_M) & (xs[ia:ib] < (bx + 1) * GBLOCK_M))[0]
            qj = np.nonzero((ys[ja:jb] >= by * GBLOCK_M) & (ys[ja:jb] < (by + 1) * GBLOCK_M))[0]
            if not len(ci) or not len(cj):
                continue
            cand = _ground_candidates(stores, gsets, (bx, by))
            if cand is None:
                continue
            gx, gy = np.meshgrid(xs[ia:ib + 1][ci], ys[ja:jb + 1][cj])
            z, _ = _sample(np.column_stack([gx.ravel(), gy.ravel()]), cand)
            Z[np.ix_(cj, ci)] = z.reshape(gx.shape)
            if len(qi) and len(qj):
                hx, hy = np.meshgrid(xs[ia:ib][qi] + STEP_M / 2, ys[ja:jb][qj] + STEP_M / 2)
                _, m = _sample(np.column_stack([hx.ravel(), hy.ravel()]), cand)
                CM[np.ix_(qj, qi)] = m.reshape(hx.shape)
            del cand
    return xs[ia:ib + 1], ys[ja:jb + 1], Z, CM, STEP_M


def _ground_prims(raw, cell):
    ground = WB.ground_grid(None, None, raw=raw) if raw is not None else []
    for _, pos, tris in ground:
        centres = pos[tris].mean(axis=1)[:, :2]
        if not (np.floor(centres / L0_M) == cell).all():
            raise StitchError("an L0 ground quad left its cell")
    return ground


def l0_ground(stores, gsets, xs, ys, cell):
    return _ground_prims(_ground_grid(stores, gsets, xs, ys, cell), cell)


# ---- the stitch ------------------------------------------------------------------------------------------------------------
def open_stores(work: Path, names: list) -> list:
    out = []
    for n in names:
        p = Path(work) / f"{n}.o3cs"
        if not p.is_file():
            raise StitchError(f"chunk store {p.name} missing (run the chunk build to completion first)")
        out.append(Store(p))
    return out


def _store_hashes(work, names, stores):
    from .chunks import sha256_file
    table = work / "jobs.json"
    doc = jobs = None
    if table.exists():
        try:
            doc = manifest.loads(table.read_bytes())
            jobs = doc["jobs"]
        except (KeyError, ValueError, TypeError) as e:
            raise StitchError("invalid job table") from e
        if not isinstance(jobs, dict):
            raise StitchError("invalid job table")
    if jobs is not None and set(jobs) != set(names):
        raise StitchError("run and job table name different chunks")
    hashes = []
    for rank, (name, s) in enumerate(zip(names, stores)):
        digest = sha256_file(s.path)
        if jobs is not None:
            row = jobs[name]
            if row["state"] != "done" or row["order"] != rank or row["sha256"] != digest:
                raise StitchError(f"{name}: incomplete, reordered or damaged chunk store")
        hashes.append((name, digest))
    plan = doc.get("plan") if doc is not None else None
    if jobs is not None and (not isinstance(plan, str) or not re.fullmatch("[0-9a-f]{64}", plan)):
        raise StitchError("missing or invalid store plan digest")
    return hashes, manifest.digest({"plan": plan, "stores": hashes})


def _object_tiles(cells, stores, fac_src, expected_frames):
    """One collector per cell. Never accumulate city-wide geometry or facade bytes."""
    for key, prims, grid in cells:
        lv, x, y = key
        xy = (x, y)
        plan = geoms.Plan("all", log=lambda *_: None, fmt=2)
        fac = None
        if lv == 2:
            for mat, pos, nrm, uv, idx in prims:
                if not plan.take_l2(xy, mat, pos, nrm, uv, idx.reshape(-1, 3)):
                    raise StitchError("unhandled L2 material")
            if xy in fac_src:
                fac = stores[fac_src[xy]].get(key_name("fac", xy))
                # Pin the source placement independently of writer/cache output.
                if fac.get("frame") is not None:
                    frame = fac["frame"]
                    expected_frames[f"2_{x}_{y}"] = frame.copy() if isinstance(frame, list) else frame
        elif lv == 0 and grid is not None:
            xs, ys, z, cm, step = grid
            ground = {BASE_PREFIX + m for m in cm.ravel() if m}
            plan.take_prims(0, xy, [p for p in prims if p["mat"] not in ground])
            plan.take_hgrd(xy, xs, ys, z, cm, [p for p in prims if p["mat"] in ground], step,
                           all_prims_pos=np.concatenate([p["pos"] for p in prims]))
        else:
            plan.take_prims(lv, xy, prims)
        yield tilewriter.Tile(key, plan.tiles.get(key), plan.hgrd.get(key), fac, plan.baked_step.get(key, 0.))


def stitch_streamed(work, region_path, out_dir, denylist_path, three_dir, data_root, area="fellspoint_chunked",
                    area_title="Fells Point, Baltimore (chunked build test)", tile_files=True, log=print,
                    chunk_names=None, *, instr_format=1, budget=None, water_only=None, no_terrain=None) -> dict:
    """City uses format 2. The legacy chunk comparison still defaults to packed GLBs."""
    if instr_format not in (1, 2):
        raise StitchError("unknown stitch format")
    args = (work, region_path, out_dir, denylist_path, three_dir, data_root, area, area_title,
            tile_files, log, chunk_names)
    out = Path(out_dir)
    if not area or area.startswith(".") or "/" in area:
        raise StitchError("invalid site area")
    if out.resolve().is_relative_to(WB.REPO):
        raise StitchError("the site must be written outside the repository")
    try:
        if instr_format == 1:
            return _stitch(*args, None)
        from .stitch_cache import publisher
        from .object_store import DigestCache
        work = Path(work)
        if out.resolve().is_relative_to(work.resolve()) or work.resolve().is_relative_to(out.resolve()):
            raise StitchError("city work and site must be separate")
        budget = budget or DiskBudget(work)
        with budget.stitch_batch(out.parent, 0), run_lock(work):
            out.parent.mkdir(parents=True, exist_ok=True)
            with publisher(out):
                # Recover the last publication even if this run's stores no
                # longer pass validation or its new reservation cannot fit.
                return _stitch(*args, budget, DigestCache(out, work), water_only, no_terrain)
    except (StoreError, WB.BuildError, geoms.GeomError, objects5.ObjectError, scan.ScanError,
            OSError, json.JSONDecodeError) as e:
        if instr_format == 2:
            # scan and the JS adapters can wrap lower-level disk errors.
            cause = e
            while cause is not None:
                if disk_error(cause) or any(code in str(cause) for code in ("ENOSPC", "EDQUOT")):
                    raise DiskFloor("out of space during stitch") from e
                cause = cause.__cause__ or cause.__context__
        elif isinstance(e, (OSError, scan.ScanError, json.JSONDecodeError)):
            raise
        raise StitchError(str(e)) from e


def _stitch(work, region_path, out_dir, denylist_path, three_dir, data_root, area, area_title,
            tile_files, log, chunk_names, budget, cache=None, water_only=None, no_terrain=None):
    from .chunks import region_frame
    format2 = budget is not None
    t0 = time.time()
    work, out = Path(work), Path(out_dir)
    meta_run = json.loads((work / "run.json").read_text())
    names = [c["name"] for c in meta_run["chunks"]]
    if not names or any(not n or n.startswith(".") or "/" in n for n in names):
        raise StitchError("invalid chunk names in the run")
    if water_only is not None and (set(water_only).intersection(names) or len(set(water_only)) != len(water_only)):
        raise StitchError("overlapping or duplicate water-only chunks")
    if no_terrain is not None and (set(no_terrain).intersection(names) or set(no_terrain).intersection(water_only or ())
                                   or len(set(no_terrain)) != len(no_terrain)):
        raise StitchError("overlapping or duplicate no_terrain chunks")
    if chunk_names is not None and sorted(chunk_names) != sorted(names):
        raise StitchError("duplicate or missing chunks in stitch selection")
    if format2:
        nx, ny = meta_run.get("grid", (0, 0))
        if nx * ny and nx * ny != len(names):
            raise StitchError("incomplete chunk grid")
        if "city" in meta_run and not (work / "jobs.json").is_file():
            raise StitchError("city job table missing")
        if "timing" in meta_run and set(meta_run["timing"]) != set(names):
            raise StitchError("run and completed chunks differ")
    if len(set(names)) != len(names):
        raise StitchError("duplicate chunk names in the run")
    region = json.loads(Path(region_path).read_text())
    _, fr = region_frame(region)
    zone, deny = Zone.load(denylist_path, region, fr.digest)
    zone = Zone(None)                                      # WEB-4 default: no zone geometry; `deny` keeps the text rule
    stores = open_stores(work, names)
    if format2:
        hashes, store_plan = _store_hashes(work, names, stores)
    amats, relmats, metas, att, dl, doc, daylight = {}, {}, [], set(), set(), None, None
    for name, s in zip(names, stores):
        m = s.get("meta")
        if not m or m["chunk"] != name:
            raise StitchError(f"{name}: store belongs to another chunk")
        if format2:
            if m["facade_used"] and not s.names("fac/"):
                raise StitchError(f"{name}: missing facade objects")
            for kind in ("l2", "l1", "fac", "p0"):
                keys = m.get(kind + "_keys")
                if keys is None or sorted(key_name(kind, k) for k in keys) != s.names(kind + "/"):
                    raise StitchError(f"{name}: inconsistent {kind} sections")
        if m["open_only"]:
            raise StitchError("a chunk build is not open-only")
        for n, v in m["amats"].items():
            if n in amats and amats[n] != v:
                raise StitchError("one material name, two definitions across chunks")
            amats[n] = v
        for n, v in m["materials"].items():
            if n in relmats and relmats[n] != v:
                raise StitchError("one release material, two definitions across chunks")
            relmats[n] = v
        att.add(json.dumps(m["attribution"]["mandatory_attribution"]))
        dl.add(json.dumps(m["daylight"], sort_keys=True))
        if doc is None:
            doc, daylight = m["attribution"], m["daylight"]
        metas.append({k: m.get(k) for k in ("facade_mats", "facade_used", "l2_keys", "l1_keys", "bounds", "p0_keys")})
        del m
    phases = {"open": rss_mb()}
    if len(att) != 1:
        raise StitchError("chunks disagree on the required attribution")
    if len(dl) != 1:
        daylight = None
    fac_union = set()
    for m in metas:
        fac_union |= set(m["facade_mats"])
    fac_of = [set(m["facade_mats"]) for m in metas]
    l2sets = [{key_name("l2", k) for k in m["l2_keys"]} for m in metas]
    l1sets = [{key_name("l1", k) for k in m["l1_keys"]} for m in metas]
    gsets = [set(s.names("g/")) for s in stores]
    l2keys = sorted({tuple(k) for m in metas for k in m["l2_keys"]})
    l1keys = sorted({tuple(k) for m in metas for k in m["l1_keys"]})
    bnd = [m["bounds"] for m in metas if m["bounds"] is not None]
    if not bnd:
        raise StitchError("no release geometry in any chunk")
    lo = np.min(np.asarray([b[0] for b in bnd], np.float64), axis=0)
    hi = np.max(np.asarray([b[1] for b in bnd], np.float64), axis=0)
    pkg = work / "texcache"
    logos = WB.load_logos(doc, data_root)

    def l2_parts(key):
        nm = key_name("l2", key)
        by = {}
        for rank, s in enumerate(stores):
            if nm in l2sets[rank]:
                for mat, pos, nrm, uv, idx in s.get(nm):
                    by.setdefault(mat, []).append((pos, nrm, uv, idx, rank))
        return sorted(by.items(), key=lambda kv: kv[0])

    # ---- pass A: LookMean (same call order as assemble), used materials, facade drops
    look = WB.LookMean(pkg, amats)
    used_mats, l2_tris, fac_drop = set(), 0, {"materials": len(fac_union), "triangles": 0}
    for key in l2keys:
        for mat, parts in l2_parts(key):
            if mat not in amats:
                raise StitchError("tile material not in the level's material list")
            for pos, nrm, uv, idx, rank in parts:
                tris = idx.reshape(-1, 3)
                if mat in fac_of[rank]:
                    look.add(mat, pos, tris)
                    fac_drop["triangles"] += len(tris)
                    continue
                if mat in fac_union:
                    raise StitchError("a material is a facade material in one chunk and baked tile geometry in another")
                look.add(mat, pos, tris)
                used_mats.add(mat)
                l2_tris += len(tris)
    phases["pass_a"] = rss_mb()
    log(f"stream pass A: {len(l2keys)} L2 keys, {l2_tris} adapter triangles kept, {rss_mb()}")
    fac_used = set()
    for m in metas:
        fac_used |= set(m["facade_used"])
    used_mats |= fac_used
    library = {}
    for name, m in relmats.items():
        library[BASE_PREFIX + name] = WB.base_material(name, m)
    for name in sorted(used_mats):
        library[name] = dict(WB.adapter_material(amats[WB.variant_base(name)[0]]), maps={})
    library.update(look.materials())

    def shell(build_id):
        for f in WB.STATIC:
            yield f, (WB.HERE / "static" / f).read_bytes()
        for name, src in WB.THREE_FILES.items():
            yield "vendor/" + name, (Path(three_dir) / src).read_bytes()
        yield "LICENSE.txt", (WB.REPO / "LICENSE").read_bytes()
        cdoc = {k: v for k, v in doc.items() if k not in ("sources",)}
        yield "credits.json", json.dumps(cdoc, indent=1, sort_keys=True).encode()
        yield "credits/index.html", WB.credits_html(doc, {"area": area_title, "build": build_id}).encode()
        if sorted(logos or {}) != sorted(x["name"] for x in doc.get("logos") or []):
            raise StitchError("the credits page names logos that were not loaded (load_logos)")
        for name, data in sorted((logos or {}).items()):
            yield "credits/" + name, data

    expected = {}

    def write(path, data):
        if format2:
            data = data.encode() if isinstance(data, str) else data
            expected[path.relative_to(stage).as_posix()] = hashlib.sha256(data).hexdigest()
            with budget.stitch_batch(stage, len(data)):
                WB._write(path, data)
        else:
            WB._write(path, data)

    with ExitStack() as stack:
        for name, m in library.items():
            m.setdefault("maps", {})
        tex_cache, textures, tex_bytes = {}, {}, 0
        for name in sorted(used_mats):
            bname, k = WB.variant_base(name)
            st = amats[bname]["Stages"][0]
            for mk, (slot, px) in WB.MAP_KEYS.items():
                if mk not in st:
                    continue
                src = (pkg / st[mk].lstrip("/")).resolve()
                if not src.is_relative_to(pkg.resolve()) or not src.is_file():
                    raise StitchError("texture reference outside the package")
                ck = (str(src), px, bool(library[name]["alpha_test"]) and slot == "map")
                if ck not in tex_cache:
                    recipe = src, px, ck[2], slot in ("roughnessMap", "aoMap")
                    data, ext = WB._encode(*recipe)
                    fn = "materials/" + hashlib.sha256(data).hexdigest()[:32] + ext
                    if fn not in textures:
                        # Keep a bounded set of encoded bytes. Re-encode overflow
                        # from the same inputs after admission.
                        textures[fn] = data if tex_bytes + len(data) <= 16 << 20 else recipe
                        tex_bytes += len(data)
                    tex_cache[ck] = fn
                library[name]["maps"][slot] = tex_cache[ck]
        xs, ys = _lattice(lo, hi)
        c_lo = (int(math.floor(xs[0] / L0_M)), int(math.floor(ys[0] / L0_M)))
        c_hi = (int(math.floor(xs[-1] / L0_M)), int(math.floor(ys[-1] / L0_M)))
        ground_cells = {(cx, cy) for cx in range(c_lo[0], c_hi[0] + 1) for cy in range(c_lo[1], c_hi[1] + 1)}
        if format2:
            from .facades import reader_bytes
            readers, reader_size = [], 0
            for name in objects5.SITE_JS:
                data = reader_bytes(name)
                readers.append((f"{objects5.SITE_DIR}/{name}", hashlib.sha256(data).hexdigest()))
                reader_size += len(data)
            output, scratch = cache.plan(stores, ground_cells, hashes, library, readers)
            output += tex_bytes + reader_size + len(json.dumps(library).encode())
            output += sum(len(data) for _, data in shell("0" * 16))
            budget = stack.enter_context(budget.stitch_reservation(out.parent, output, scratch))
            cache.start(budget)
            stack.callback(cache.discard_stage)
            stage = cache.stage
        else:
            out.parent.mkdir(parents=True, exist_ok=True)
            stage = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix=".city1_", dir=out.parent)))
        for fn, source in textures.items():
            if isinstance(source, tuple):
                data, ext = WB._encode(*source)
                if fn != "materials/" + hashlib.sha256(data).hexdigest()[:32] + ext:
                    raise StitchError("texture changed during stitch")
            else:
                data = source
            if format2:
                budget.complete(len(data))
            write(stage / fn, data)
        textures.clear()
        scan.scan_library(library, stage)
        # Only one chunk may own the facade part of a region tile.
        fac_info, fac_files, frames = None, None, False
        expected_frames = {} if format2 else None
        fac_src = {}
        for rank, s in enumerate(stores):
            for nm in s.names("fac/"):
                k = parse_key(nm)
                if k in fac_src:
                    raise StitchError("two chunks give a facade object for one tile")
                fac_src[k] = rank
        if fac_src and not fac_union:
            raise StitchError("facade objects without facade materials")
        if format2 and not fac_src and (fac_used or fac_drop["triangles"]):
            raise StitchError("facade geometry without facade objects")

        def cells():
            for xy in sorted(set(l2keys) | set(fac_src)):
                parts = [(mat, p, n, u, t) for mat, rows in l2_parts(xy)
                         for p, n, u, t, rank in rows if mat not in fac_of[rank]]
                if parts or xy in fac_src:
                    yield (2, *xy), parts, None
            phases["pass_b_l2"] = rss_mb()
            log(f"stream L2: {len(l2keys)} cells, {rss_mb()}")
            # ---- L1: release pieces per 512 m cell (chunk order = the old feature order)
            for key in l1keys:
                nm = key_name("l1", key)
                prims = []
                for rank, s in enumerate(stores):
                    if nm in l1sets[rank]:
                        for cls, mat, pos, tt in s.get(nm):
                            prims.extend(WB.massing_prims(pos, tt) if cls == "building" else [WB.base_prim(mat, pos, tt)])
                yield (1, *key), WB.merge_prims(prims), None
            phases["l1"] = rss_mb()
            # ---- L0: 16 m ground lattice of the whole site, per 2048 m cell + prisms
            prisms, p0sets = {}, []
            for rank, s in enumerate(stores):
                if metas[rank].get("p0_keys") is None:          # a store written before p0 was split per L0 cell
                    for key, cls, mat, P, T in s.get("p0"):
                        prisms.setdefault(tuple(key), []).append((rank, P, T))
                    p0sets.append(set())
                else:
                    p0sets.append({tuple(k) for k in metas[rank]["p0_keys"]})
            p0cells = set(prisms) | {k for ps in p0sets for k in ps}
            l0cells = sorted(ground_cells | p0cells)
            for cell in l0cells:
                grid = _ground_grid(stores, gsets, xs, ys, cell)
                ground = _ground_prims(grid, cell)
                prims = [WB.base_prim(m, P, T) for m, P, T in ground]
                rows = prisms.pop(cell, [])
                for rank, s in enumerate(stores):
                    if cell in p0sets[rank]:
                        rows += [(rank, P, T) for _, _, _, P, T in s.get(key_name("p0", cell))]
                rows.sort(key=lambda r: r[0])                   # chunk order, then feature order (stable)
                for _, P, T in rows:
                    prims.extend(WB.massing_prims(P, T))
                if prims:
                    yield (0, *cell), WB.merge_prims(prims), grid
            phases["l0"] = rss_mb()

        if format2:
            budget.complete(reader_size)
            obj_files = objects5.site_files(stage, budget=budget)
            if obj_files != readers:
                raise StitchError("reader changed during stitch")
            expected.update(readers)
            tiles = _object_tiles(cells(), stores, fac_src, expected_frames)
            obj_info = cache.write(tiles, deny)
            index_nodes = [WB.object_node(key, rec) for key, rec in obj_info.items()]
            index_nodes.sort(key=lambda n: (n["lvl"], n["id"]))
            WB.link_nodes(index_nodes)
            if fac_src:
                fac_info = {k[1:]: v["fac"] for k, v in obj_info.items() if v["fac"]}
            frames = any(v.get("frame") is not None for v in (fac_info or {}).values())
        else:
            tdir = stage / ".tiles"
            tdir.mkdir()
            index_nodes, digests, marks = [], {}, {}

            def emit(nid, lvl, prims):
                glb = gltf.write_tile(prims, library)
                scan.scan_tile(glb, zone, deny, library, nid, None, marks)
                z = zlib.compress(glb, 9)
                (tdir / f"{nid}.glbz").write_bytes(z)
                digests[nid] = hashlib.sha256(z).digest()
                allp = np.concatenate([p["pos"] for p in prims])
                index_nodes.append({"id": nid, "lvl": lvl, "err": WB.ERR[lvl],
                                    "bbox": [round(float(v), 2) for v in list(allp.min(axis=0)) + list(allp.max(axis=0))],
                                    "bytes": len(z), "raw": len(glb), "children": []})

            for (lv, x, y), prims, _ in cells():
                if lv == 2:
                    prims = WB.merge_prims([dict(mat=m, pos=level_to_gl(p), nrm=level_to_gl(n), uv=u, idx=t.ravel())
                                            for m, p, n, u, t in prims])
                if prims:
                    emit(f"{lv}_{x}_{y}", lv, prims)
            scan.check_markers(marks.get("zone", set()), marks.get("far", set()))
            index_nodes.sort(key=lambda n: (n["lvl"], n["id"]))
            byid = WB.link_nodes(index_nodes)
            if fac_src:
                from . import facades as FC
                fdir = stage / ".fac_objects"
                fdir.mkdir()
                fac_info = {}
                for k in sorted(fac_src):
                    nid = f"2_{k[0]}_{k[1]}"
                    if nid not in byid:
                        raise StitchError("a facade object has no L2 tile to belong to")
                    obj = stores[fac_src[k]].get(key_name("fac", k))
                    data = obj["data"]
                    if hashlib.sha256(data).hexdigest() != obj["sha256"] or len(data) != obj["bytes"]:
                        raise StitchError("a facade object differs from its record")
                    (fdir / obj["file"]).write_bytes(data)
                    fac_info[k] = {x: obj[x] for x in obj if x != "data"}
                fac_files = FC.site_files(stage)
                for (tx, ty), v in sorted(fac_info.items()):
                    n = byid[f"2_{tx}_{ty}"]
                    n["fac"] = {"file": "f/" + v["file"], "root": v["root"], "bytes": v["bytes"], "raw": v["raw"],
                                "origin": v["origin"], "gpu": v["gpu_bytes"]}
                    if v.get("frame") is not None:
                        n["fac"]["frame"] = v["frame"]
                        frames = True
                    b, fb = n["bbox"], v["bbox_gl"]
                    n["bbox"] = [round(min(b[i], fb[i]), 2) for i in range(3)] + [round(max(b[i], fb[i]), 2) for i in range(3, 6)]
            h = hashlib.sha256()
            for nid in sorted(digests):
                h.update(nid.encode() + digests[nid])
            if fac_info is not None:
                for k in sorted(fac_info):
                    h.update(("f/" + fac_info[k]["file"]).encode() + bytes.fromhex(fac_info[k]["sha256"]))
                h.update(json.dumps(fac_files).encode())
        views = WB.start_views(work / "no-build", lo, hi, zone)
        if not views:
            raise StitchError("no start view")
        materials = json.dumps(library, separators=(",", ":"), sort_keys=True).encode()
        index = {"schema": "o3e.web.index", "version": 1, "build": None, "area": area,
                 "axes": "glTF (x, y, z) = (east, up, -north) metres, level frame",
                 "roots": [n["id"] for n in index_nodes if n["lvl"] == 0], "nodes": index_nodes, "views": views,
                 "sun": {k: daylight["sun"][k] for k in ("elevation_deg", "azimuth_deg")}
                 if daylight else {"elevation_deg": 48.0, "azimuth_deg": 215.0},
                 "attribution": WB.short_attribution(doc), "disclaimer": WB.DISCLAIMER, "materials": "materials.json"}
        if format2:
            index["requires"] = [objects5.REQUIRES] + ([FRAME_REQUIRES] if frames else [])
            index["objects"] = objects5.index_block(geoms.parse_classes("all"), obj_files, bool(fac_src))
        elif fac_info is not None:
            index["requires"] = [FC.REQUIRES] + ([FRAME_REQUIRES] if frames else [])
            index["facades"] = FC.index_block(fac_files)
        if format2:
            latest = WB.seal_objects(index, materials, fr.digest, region["crs_epsg"], daylight, store_plan, water_only, no_terrain)
            build_id = latest["build"]
        else:
            if frames:
                h.update(json.dumps([[list(k), fac_info[k].get("frame")] for k in sorted(fac_info)]).encode())
            h.update(json.dumps(library, sort_keys=True).encode())
            h.update(json.dumps([views, daylight, WB.short_attribution(doc), WB.DISCLAIMER], sort_keys=True).encode())
            build_id = h.hexdigest()[:16]
            latest = {"build": build_id}
            index["build"] = build_id
        base = f"tiles/{area}/{build_id}"
        if format2:
            packs = {}
            (stage / base).mkdir(parents=True, exist_ok=True)
            (stage / objects5.DIR).rename(stage / base / objects5.DIR)
        else:
            packs = {}
            for n in index_nodes:
                b = n["bbox"]
                k = (math.floor((b[0] + b[3]) / 2 / PACK_M), math.floor(-(b[2] + b[5]) / 2 / PACK_M))
                packs.setdefault(k, []).append(n)
                if tile_files:
                    n["file"] = f"t/{n['id']}.glbz"
            for k, members in sorted(packs.items()):
                head = {"tiles": {}}
                off = 0
                hdr_guess = len(json.dumps({"tiles": {m["id"]: [10 ** 9, 10 ** 9] for m in members}}).encode()) + 8
                for m in members:
                    head["tiles"][m["id"]] = [hdr_guess + off, m["bytes"]]
                    m["pack"], m["off"], m["len"] = f"packs/{k[0]}_{k[1]}.o3p", hdr_guess + off, m["bytes"]
                    off += m["bytes"]
                hj = json.dumps(head, separators=(",", ":")).encode()
                hj = hj + b" " * (hdr_guess - 8 - len(hj))
                pp = stage / base / f"packs/{k[0]}_{k[1]}.o3p"
                pp.parent.mkdir(parents=True, exist_ok=True)
                with open(pp, "wb") as f:
                    f.write(b"O3P1" + len(hj).to_bytes(4, "little") + hj)
                    for m in members:
                        f.write((tdir / f"{m['id']}.glbz").read_bytes())
            if tile_files:
                (stage / base / "t").mkdir(parents=True, exist_ok=True)
                for n in index_nodes:
                    os.replace(tdir / f"{n['id']}.glbz", stage / base / n["file"])
            shutil.rmtree(tdir)
            if fac_info is not None:
                (stage / base / "f").mkdir(parents=True, exist_ok=True)
                for v in fac_info.values():
                    (stage / ".fac_objects" / v["file"]).rename(stage / base / "f" / v["file"])
                (stage / ".fac_objects").rmdir()
        if format2:
            budget.complete(cache.index)
        write(stage / base / "index.json", json.dumps(index, separators=(",", ":")))
        if format2:
            write(stage / base / frame_record.NAME, frame_record.record_bytes(fr.to_record()))
            budget.complete(len(json.dumps(library).encode()))
        write(stage / base / "materials.json", materials)
        for rel, data in shell(build_id):
            if format2:
                budget.complete(len(data))
            write(stage / rel, data)
        if format2:
            from .object_store import prepare
            reused = prepare(out, stage, index, latest, expected, budget)
            reused.update(rec["sha256"] for rec in cache.hits.values())
        write(stage / f"tiles/{area}/latest.json", json.dumps(latest))
        phases["written"] = rss_mb()
        stats = scan.scan_site(stage, zone, deny, budget=budget, expected_frames=expected_frames,
                               expected_base=stage / base if format2 else None)
        phases["scanned"] = rss_mb()
        if format2:
            budget.scratch = 0
            cache.remember(obj_info)
            cache.publish(expected)
        else:
            from .object_store import install_legacy
            install_legacy(stage, out)
    sizes = {lv: sum(n.get("obj", n)["bytes"] for n in index_nodes if n["lvl"] == lv) for lv in (0, 1, 2)}
    return {"status": "OK", "build": build_id, "site": str(out), "tiles": {lv: sum(1 for n in index_nodes if n["lvl"] == lv)
            for lv in (0, 1, 2)}, "tile_bytes": sizes, "texture_bytes": tex_bytes, "textures": len(set(tex_cache.values())),
            "materials": len(library), "adapter_triangles_cut": 0, "packs": len(packs), "scan": stats,
            "zone_buildings_as_base": 0, "zone_edge": "blend", "edge_massing_buildings": 0, "edge_faded_triangles": 0,
            **({"facades": {"objects": len(fac_info), "object_bytes": sum(v["bytes"] for v in fac_info.values()),
                            "object_raw_bytes": sum(v["raw"] for v in fac_info.values()), "dropped": fac_drop,
                            "frames": frames}} if fac_info is not None else {}),
            **({"objects": {"format": 2, "objects": len(obj_info), "object_bytes": sum(sizes.values()),
                            "reused": len(reused), "resumed": cache.reused}} if format2 else {}),
            "tile_files": bool(tile_files) and not format2, "chunks": len(stores), "rss": phases, "seconds": round(time.time() - t0, 1)}


def store_from_pickle(pkl, out) -> str:
    """CITY-1: a WEB-2/3 `<chunk>.owned.pkl` (trusted: written by chunks.build_run) -> chunk store; -> sha256 of the store"""
    import pickle
    from .store import write_store
    with open(pkl, "rb") as f:
        conv = pickle.load(f)
    return write_store(out, sections_from_owned(conv))
