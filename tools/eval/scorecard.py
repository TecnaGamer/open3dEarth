#!/usr/bin/env python3
"""ACC-1 accuracy scorecard: how close a built BeamNG package is to real life, per dimension, with evidence.

Design note: tools/eval/DESIGN_SCORECARD.md. User doc: docs/ACCURACY.md. The scorecard REPORTS; it never gates,
changes a threshold, or writes into a build. Every metric record carries an evidence label, n, an uncertainty (or
`n_too_small`), the reference's licence class and independence, and one line on what would raise confidence.

Commands (repository root; heavy runs under the project lock, `python -I -B`):
  scorecard.py score   --build <out dir> --release <release dir> --config <config.json> --data-root <data>
                       --out <card.json> [--md <card.md>] [--detail <detail.json>] [--shapes <building_shapes.json>]
  scorecard.py compare <a.json> <b.json> --out <cmp.json> [--md <cmp.md>]
  scorecard.py table   <card.json> ... --md <table.md>          (several builds side by side)

Config (`o3e-scorecard-config@1`, paths relative to --data-root):
  {"kind": "o3e-scorecard-config@1",
   "references": {
     "lidar":    {"path": "derived/.../frame.npz", "licence_class": "OPEN", "name": "..."},
     "kerb_obs": {"path": ..., "licence_class": "OPEN"},
     "shore_obs":{"path": ..., "licence_class": "OPEN"},
     "eop":      {"path": ..., "licence_class": "EVALUATION-ONLY", "subtypes": ["RDPVD", "RDINT"]},
     "facts":    {"path": "<o3e-facade-observations@1>", "licence_class": "PRIVATE"},
     "labels":   {"path": "<o3e-facade-labels@1>", "licence_class": "PRIVATE"},
     "game":     [{"path": "<o3e-game-report@1>", "licence_class": "OPEN"}]}}
Any reference may be absent: its metrics are then reported with status `no_reference`, never dropped.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
TOOL = "o3e-scorecard@1"
CARD_KIND = "o3e-scorecard@1"
CMP_KIND = "o3e-scorecard-compare@1"
CONFIG_KIND = "o3e-scorecard-config@1"
LABELS_KIND = "o3e-facade-labels@1"
GAME_KIND = "o3e-game-report@1"

EVIDENCE = ("PUBLISHED", "LOCAL-MEASURED", "DEDUCED", "ESTIMATE")
SOURCE_CLASSES = ("OPEN", "PRIVATE", "EVALUATION-ONLY", "BUILD")
INDEPENDENCE = ("independent", "held-out", "same-data", "build-input", "consistency")
BETTER = ("lower_abs", "lower", "higher", "target_1")
STATUS = ("ok", "no_reference", "refused", "not_applicable")
DIMENSIONS = ("footprint", "ownership", "building", "roof", "ground", "kerb", "street", "quay", "facade", "colour",
              "coverage", "drive")
N_MIN = 5                     # below this an uncertainty is not stated ("n too small")
BOOT = 1000                   # bootstrap resamples
BLOCK_M = 16.0                # block size of the spatial block bootstrap (cells are correlated)
RES = 0.25                    # package top-surface raster (m)
SUB = 4                       # RES sub-cells per 1 m cell side
OWN_TOL = 0.02                # ownership: package top within 2 cm of the expected top
ROUND = 4


class MetricError(ValueError):
    pass


class ScoreError(RuntimeError):
    pass


# ======================================================================================================================
# metric records
# ======================================================================================================================
def _seed(mid):
    return int(hashlib.sha256(mid.encode()).hexdigest()[:8], 16)


def _r(v, nd=ROUND):
    if v is None:
        return None
    v = float(v)
    if not math.isfinite(v):
        raise MetricError(f"non-finite value {v!r}")
    r = round(v, nd)
    return 0.0 if r == 0 else r


def wilson(k, n, z=1.96):
    """95 % Wilson interval of a proportion k/n."""
    if n <= 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def bootstrap(values, stat, mid, blocks=None):
    """Deterministic 95 % percentile bootstrap of stat(values); with `blocks` (one block id per value) whole blocks
    are resampled (spatial block bootstrap). Seed = sha256 of the metric id, so the order of metrics never matters."""
    v = np.asarray(values, np.float64)
    rng = np.random.default_rng(_seed(mid))
    out = np.empty(BOOT)
    if blocks is None:
        for i in range(BOOT):
            out[i] = stat(v[rng.integers(0, len(v), len(v))])
    else:
        b = np.asarray(blocks)
        ub, inv = np.unique(b, return_inverse=True)
        order = np.argsort(inv, kind="stable")
        starts = np.searchsorted(inv[order], np.arange(len(ub)))
        ends = np.r_[starts[1:], len(v)]
        groups = [order[s:e] for s, e in zip(starts, ends)]
        for i in range(BOOT):
            pick = rng.integers(0, len(groups), len(groups))
            out[i] = stat(v[np.concatenate([groups[j] for j in pick])])
    lo, hi = np.percentile(out, [2.5, 97.5])
    return float(lo), float(hi)


def make_metric(mid, dimension, title, *, value, unit, better, n, n_unit, evidence, source_class, independence,
                reference, raise_confidence, stat="", population=None, values=None, blocks=None, statfn=None,
                share_k=None, exact=False, status="ok", note=""):
    """Build one metric record. The uncertainty comes from the samples given: `values` + `statfn` (bootstrap, block
    bootstrap with `blocks`), `share_k` (Wilson interval of share_k / n) or `exact` (a deterministic count)."""
    if status != "ok":
        value, n = None, 0
    unc = None
    if status == "ok" and value is not None:
        if n < N_MIN:
            unc = {"kind": "n_too_small", "n_min": N_MIN}
        elif exact:
            unc = {"kind": "exact", "lo": _r(value), "hi": _r(value)}
        elif share_k is not None:
            lo, hi = wilson(share_k, n)
            unc = {"kind": "wilson95", "lo": _r(lo), "hi": _r(hi)}
        elif values is not None and statfn is not None:
            lo, hi = bootstrap(values, statfn, mid, blocks)
            unc = {"kind": "block_bootstrap95" if blocks is not None else "bootstrap95", "lo": _r(lo), "hi": _r(hi),
                   "resamples": BOOT}
            if blocks is not None:
                unc["block_m"] = BLOCK_M
    m = {"id": mid, "dimension": dimension, "title": title, "status": status, "value": _r(value), "unit": unit,
         "stat": stat, "better": better, "n": int(n) if isinstance(n, np.integer) else n, "n_unit": n_unit,
         "population": population, "uncertainty": unc, "evidence": evidence, "source_class": source_class,
         "evaluation_only": source_class == "EVALUATION-ONLY", "independence": independence,
         "reference": reference, "raise_confidence": raise_confidence, "note": note}
    validate_metric(m)
    return m


def validate_metric(m):
    """Fail closed on a malformed record (the invariant I-ACC of the design note)."""
    def bad(why):
        raise MetricError(f"{m.get('id')!r}: {why}")
    if not isinstance(m.get("id"), str) or not m["id"]:
        bad("missing id")
    if m.get("dimension") not in DIMENSIONS:
        bad(f"dimension {m.get('dimension')!r}")
    if m.get("status") not in STATUS:
        bad(f"status {m.get('status')!r}")
    if m.get("evidence") not in EVIDENCE:
        bad(f"evidence label {m.get('evidence')!r} not in {EVIDENCE}")
    if m.get("source_class") not in SOURCE_CLASSES:
        bad(f"source_class {m.get('source_class')!r}")
    if m.get("evaluation_only") is not (m["source_class"] == "EVALUATION-ONLY"):
        bad("evaluation_only flag disagrees with source_class")
    if m.get("independence") not in INDEPENDENCE:
        bad(f"independence {m.get('independence')!r}")
    if m.get("better") not in BETTER:
        bad(f"better {m.get('better')!r}")
    for k in ("raise_confidence", "reference", "title", "n_unit"):
        if not isinstance(m.get(k), str) or not m[k].strip():
            bad(f"empty {k}")
    n = m.get("n")
    if not isinstance(n, int) or isinstance(n, bool):
        bad(f"n {n!r} is not an integer")
    if n < 0:
        bad(f"n {n} out of range (negative)")
    pop = m.get("population")
    if pop is not None:
        if not isinstance(pop, int) or isinstance(pop, bool) or pop < 0:
            bad(f"population {pop!r}")
        if n > pop:
            bad(f"n {n} out of range (population {pop})")
    v = m.get("value")
    if m["status"] == "ok":
        if n == 0 and v is not None:
            bad("a value with n = 0")
        if v is not None and (not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v)):
            bad(f"value {v!r}")
        u = m.get("uncertainty")
        if v is not None:
            if u is None:
                bad("value without an uncertainty")
            if n < N_MIN and u.get("kind") != "n_too_small":
                bad(f"n {n} < {N_MIN} needs uncertainty n_too_small")
            if n >= N_MIN:
                if u.get("kind") == "n_too_small":
                    bad("n_too_small stated for n >= N_MIN")
                if not (u["lo"] <= u["hi"]):
                    bad("uncertainty lo > hi")
    else:
        if v is not None or n != 0:
            bad("a non-ok status carries a value")
        if not m.get("note"):
            bad("a non-ok status needs a reason in note")
    return m


def missing(mid, dimension, title, unit, better, n_unit, evidence, source_class, independence, reference, raise_conf,
            status, reason):
    return make_metric(mid, dimension, title, value=None, unit=unit, better=better, n=0, n_unit=n_unit,
                       evidence=evidence, source_class=source_class, independence=independence, reference=reference,
                       raise_confidence=raise_conf, status=status, note=reason)


# ======================================================================================================================
# geometry: top-surface raster (what a raycast from above hits)
# ======================================================================================================================
class Grid:
    """Cell-centred raster: cell (i, j) has centre (x0 + (i + 0.5) res, y0 + (j + 0.5) res)."""

    def __init__(self, x0, y0, nx, ny, res):
        self.x0, self.y0, self.nx, self.ny, self.res = float(x0), float(y0), int(nx), int(ny), float(res)

    @classmethod
    def around(cls, lo, hi, res, pad=2.0):
        x0, y0 = math.floor(lo[0] - pad), math.floor(lo[1] - pad)
        nx1, ny1 = math.ceil(hi[0] + pad) - x0, math.ceil(hi[1] + pad) - y0
        k = round(1.0 / res)
        return cls(x0, y0, nx1 * k, ny1 * k, res)

    def coarse(self, k=SUB):
        return Grid(self.x0, self.y0, self.nx // k, self.ny // k, self.res * k)

    def centres(self):
        xs = self.x0 + (np.arange(self.nx) + 0.5) * self.res
        ys = self.y0 + (np.arange(self.ny) + 0.5) * self.res
        return xs, ys

    def index(self, x, y):
        i = np.floor((np.asarray(x) - self.x0) / self.res).astype(np.int64)
        j = np.floor((np.asarray(y) - self.y0) / self.res).astype(np.int64)
        ok = (i >= 0) & (i < self.nx) & (j >= 0) & (j < self.ny)
        return i, j, ok

    def sample(self, A, x, y):
        i, j, ok = self.index(x, y)
        out = np.full(len(i), np.nan) if A.dtype.kind == "f" else np.full(len(i), -1, A.dtype)
        out[ok] = A[i[ok], j[ok]]
        return out


def zbuffer(grid, tris, labels=None, chunk=3_000_000):
    """Max z of `tris` (m, 3, 3) at every cell centre (nan where none) and the label of that top triangle (-1).
    Vertical triangles have no plan area and are skipped (a ray from above meets their top edge on a neighbour).
    Ties keep the earlier triangle (deterministic for a fixed triangle order)."""
    Z = np.full((grid.nx, grid.ny), -np.inf)
    L = np.full((grid.nx, grid.ny), -1, np.int32)
    T = np.asarray(tris, np.float64)
    lab = np.zeros(len(T), np.int32) if labels is None else np.asarray(labels, np.int32)
    a, b, c = T[:, 0], T[:, 1], T[:, 2]
    den = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
    keep = np.abs(den) > 1e-10
    T, lab, den = T[keep], lab[keep], den[keep]
    lo, hi = T[:, :, :2].min(axis=1), T[:, :, :2].max(axis=1)
    i0 = np.ceil((lo[:, 0] - grid.x0) / grid.res - 0.5).astype(np.int64)
    i1 = np.floor((hi[:, 0] - grid.x0) / grid.res - 0.5).astype(np.int64)
    j0 = np.ceil((lo[:, 1] - grid.y0) / grid.res - 0.5).astype(np.int64)
    j1 = np.floor((hi[:, 1] - grid.y0) / grid.res - 0.5).astype(np.int64)
    i0, j0 = np.maximum(i0, 0), np.maximum(j0, 0)
    i1, j1 = np.minimum(i1, grid.nx - 1), np.minimum(j1, grid.ny - 1)
    ni, nj = np.maximum(i1 - i0 + 1, 0), np.maximum(j1 - j0 + 1, 0)
    cnt = ni * nj
    cum = np.cumsum(cnt)
    start = 0
    while start < len(T):
        base = cum[start - 1] if start else 0
        stop = int(np.searchsorted(cum, base + chunk, side="right"))
        stop = max(stop, start + 1)
        sl = slice(start, stop)
        c_ = cnt[sl]
        tot = int(c_.sum())
        if tot:
            rep = np.repeat(np.arange(start, stop), c_)
            k = np.arange(tot) - np.repeat(np.cumsum(c_) - c_, c_)
            ii = i0[rep] + k // nj[rep]
            jj = j0[rep] + k % nj[rep]
            px = grid.x0 + (ii + 0.5) * grid.res
            py = grid.y0 + (jj + 0.5) * grid.res
            A, B, C = T[rep, 0], T[rep, 1], T[rep, 2]
            d = den[rep]
            u = ((px - A[:, 0]) * (C[:, 1] - A[:, 1]) - (C[:, 0] - A[:, 0]) * (py - A[:, 1])) / d
            v = ((B[:, 0] - A[:, 0]) * (py - A[:, 1]) - (px - A[:, 0]) * (B[:, 1] - A[:, 1])) / d
            ok = (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9)
            z = A[ok, 2] + u[ok] * (B[ok, 2] - A[ok, 2]) + v[ok] * (C[ok, 2] - A[ok, 2])
            flat = ii[ok] * grid.ny + jj[ok]
            lb = lab[rep[ok]]
            order = np.lexsort((-np.arange(len(z)), z, flat))     # per cell: highest z last, earliest triangle wins
            flat, z, lb = flat[order], z[order], lb[order]
            last = np.r_[np.nonzero(np.diff(flat))[0], len(flat) - 1] if len(flat) else np.zeros(0, np.int64)
            f, zz, ll = flat[last], z[last], lb[last]
            Zf, Lf = Z.reshape(-1), L.reshape(-1)
            upd = zz > Zf[f]
            Zf[f[upd]] = zz[upd]
            Lf[f[upd]] = ll[upd]
        start = stop
    Z[~np.isfinite(Z)] = np.nan
    return Z, L


def coarse_median(A, k=SUB, min_frac=0.5):
    """1 m cell value = median of its k x k sub-cells (nan if fewer than min_frac of them have a surface)."""
    nx, ny = A.shape[0] // k, A.shape[1] // k
    B = A[:nx * k, :ny * k].reshape(nx, k, ny, k).transpose(0, 2, 1, 3).reshape(nx, ny, k * k)
    have = np.isfinite(B).sum(axis=2)
    with np.errstate(all="ignore"):
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            med = np.nanmedian(B, axis=2)
    med[have < min_frac * k * k] = np.nan
    return med


def coarse_label(L, k=SUB):
    """Label of the sub-cell just north-east of the 1 m cell centre."""
    return L[k // 2::k, k // 2::k][:L.shape[0] // k, :L.shape[1] // k]


def cell_median(grid, x, y, z):
    """(median z, count) per cell of `grid` (lower median; deterministic)."""
    i, j, ok = grid.index(x, y)
    key = i[ok] * grid.ny + j[ok]
    zz = np.asarray(z)[ok]
    o = np.lexsort((zz, key))
    key, zz = key[o], zz[o]
    u, st, cnt = np.unique(key, return_index=True, return_counts=True)
    M = np.full(grid.nx * grid.ny, np.nan)
    N = np.zeros(grid.nx * grid.ny, np.int64)
    M[u] = zz[st + (cnt - 1) // 2]
    N[u] = cnt
    return M.reshape(grid.nx, grid.ny), N.reshape(grid.nx, grid.ny)


def fill_nearest(A, max_rounds=400):
    """Fill nan cells ring by ring with the mean of their filled 8-neighbours (as lidar_shapes' ground grid)."""
    A = A.copy()
    have = np.isfinite(A)
    for _ in range(max_rounds):
        if have.all():
            break
        s, n = np.zeros_like(A), np.zeros_like(A)
        g = np.where(have, A, 0.0)
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                if di == 0 and dj == 0:
                    continue
                s += np.roll(np.roll(g, di, 0), dj, 1)
                n += np.roll(np.roll(have.astype(float), di, 0), dj, 1)
        new = ~have & (n > 0)
        if not new.any():
            break
        A[new] = s[new] / n[new]
        have |= new
    return A


def slope_share(G, own, idx, thr_deg=15.0):
    """Share of cells of building `idx` (own == idx) whose central-difference slope on grid G (1 m) exceeds thr_deg;
    only cells whose four neighbours belong to the same building and have values. -> (share, cells)."""
    ii, jj = np.nonzero(own == idx)
    ok = (ii > 0) & (jj > 0) & (ii < G.shape[0] - 1) & (jj < G.shape[1] - 1)
    ii, jj = ii[ok], jj[ok]
    nb = [(ii + 1, jj), (ii - 1, jj), (ii, jj + 1), (ii, jj - 1)]
    sel = np.isfinite(G[ii, jj])
    for a, b in nb:
        sel &= (own[a, b] == idx) & np.isfinite(G[a, b])
    if sel.sum() == 0:
        return None, 0
    gx = (G[ii + 1, jj] - G[ii - 1, jj])[sel] / 2.0
    gy = (G[ii, jj + 1] - G[ii, jj - 1])[sel] / 2.0
    s = np.degrees(np.arctan(np.hypot(gx, gy)))
    return float(np.mean(s > thr_deg)), int(sel.sum())


# ======================================================================================================================
# reading the build and the release
# ======================================================================================================================
def _imports():
    for p in (str(ROOT), str(ROOT / "compiler" / "adapters"), str(ROOT / "tools" / "eval")):
        if p not in sys.path:
            sys.path.insert(0, p)


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def package_collision(out_dir):
    """(tris (m,3,3) level frame, material name per triangle) of every Colmesh node of every tile TSStatic."""
    _imports()
    from beamng import dae as DA
    lvl = next((Path(out_dir) / "package" / "levels").iterdir())
    items = [json.loads(s) for s in (lvl / "main/MissionGroup/O3E_Tiles/items.level.json").read_text().splitlines()
             if s.strip()]
    tris, mats = [], []
    for it in sorted(items, key=lambda d: d.get("name", "")):
        if "shapeName" not in it:
            continue
        o = np.array(it["position"], np.float64)
        d = DA.read_dae(lvl.parent.parent / it["shapeName"].lstrip("/"))
        for nd in d["nodes"]:
            if nd["name"].startswith("Colmesh") and len(nd["tris"]):
                tris.append(nd["tris"] + o)
                mats.extend([nd["material"] or ""] * len(nd["tris"]))
    if not tris:
        raise ScoreError("package has no collision mesh")
    return lvl.name, np.concatenate(tris), np.array(mats)


class ReleaseView:
    """The release a build names, decoded once: features, collision soup, building footprints, converter."""

    def __init__(self, rel_dir):
        _imports()
        from beamng.release import Release
        self.rel = Release(rel_dir)
        self.dir = Path(rel_dir)
        self.hash = self.dir.name
        self.manifest = json.loads((self.dir / "manifest.json").read_text())
        F = self.rel.features()["features"]
        self.cls = {f["feature_id"]: f["class"] for f in F}
        self.features = {f["feature_id"]: f for f in F}
        self.V, self.T, self.phys, self.fid = self.rel.collision_soup()
        self._cv = None

    @property
    def frame(self):
        return self.rel.frame_digest

    def converter(self):
        if self._cv is None:
            from compiler.real import geodesy as G
            self._cv = G.Converter(self.manifest["config"]["coordinate_conversion"]["profile"])
        return self._cv

    def to_level(self, xyz):
        xyz = np.asarray(xyz, np.float64).reshape(-1, 3)
        if not len(xyz):
            return np.zeros((0, 3))
        return self.rel.frame.ecef_q_to_local(self.converter().to_ecef_q(xyz))

    def epsg(self):
        return int(self.manifest["config"]["crs_epsg"])

    def footprints(self):
        """{building fid: plan polygon of its released up-facing collision triangles}."""
        _imports()
        from beamng.lidar_shapes import _poly_of_tris
        out = {}
        tri = self.V[self.T]
        n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        up = n[:, 2] > 1e-9
        bmask = np.array([self.cls.get(f) == "building" for f in self.fid])
        sel = np.nonzero(up & bmask)[0]
        order = np.argsort(self.fid[sel], kind="stable")
        sel = sel[order]
        fids = self.fid[sel]
        u, st = np.unique(fids, return_index=True)
        ends = np.r_[st[1:], len(sel)]
        for f, s, e in zip(u, st, ends):
            g = _poly_of_tris(tri[sel[s:e]][:, :, :2])
            if not g.is_empty:
                out[str(f)] = g
        return out


def expected_collision(rv, report, shapes_path):
    """The collision the build should ship: release collision with the build's declared replacements (shells of
    the shapes file, dropped trees, water surfaces left out). -> (tris, class name per tri, corrected fid set, notes)."""
    notes = []
    tri = rv.V[rv.T]
    cls = np.array([rv.cls.get(f, "?") for f in rv.fid])
    keep = np.ones(len(tri), bool)
    trees = report.get("released_trees") or {}
    if trees.get("mode") == "all":
        keep &= cls != "tree"
    elif trees.get("left_out"):
        raise ScoreError("tree selection other than mode 'all' is not decoded by the scorecard")
    water = cls == "water"
    exp_water = (report.get("collision_excluded") or {}).get("water_surface_tris")
    if exp_water is not None:
        keep &= ~water
        if int(water.sum()) != int(exp_water):
            notes.append(f"release water tris {int(water.sum())} != build report water_surface_tris {exp_water}")
    rep_feats = set(report.get("replaced_features") or [])
    if rep_feats:
        keep &= ~np.isin(rv.fid, sorted(rep_feats))
        notes.append(f"{len(rep_feats)} replaced features left out of the expectation")
    corrected = set()
    shells = []
    bs = report.get("building_shapes")
    if bs:
        if shapes_path is None:
            raise ScoreError("the build used a shapes file; pass --shapes")
        _imports()
        from beamng import lidar_shapes as LS
        sh = LS.load_shapes(shapes_path, rv.rel, sha256=bs["sha256"])
        corrected = set(sh)
        if sorted(corrected) != sorted(bs.get("corrected", sorted(corrected))):
            raise ScoreError("shapes file corrected set differs from the build report")
        keep &= ~np.isin(rv.fid, sorted(corrected))
        for k in sorted(sh):
            V, T, _ = sh[k]
            shells.append((V[T], k))
    out_t = [tri[keep]]
    out_c = [cls[keep]]
    out_f = [rv.fid[keep]]
    for t, k in shells:
        out_t.append(t)
        out_c.append(np.full(len(t), "building", object))
        out_f.append(np.full(len(t), k, object))
    return np.concatenate(out_t), np.concatenate(out_c).astype(str), np.concatenate(out_f).astype(str), corrected, notes


# ======================================================================================================================
# the scoring
# ======================================================================================================================
class Ctx:
    def __init__(self, out_dir, rel_dir, config, data_root, shapes):
        self.out = Path(out_dir)
        self.data = Path(data_root)
        self.cfg = config
        self.report = json.loads((self.out / "build_report.json").read_text())
        self.check = json.loads((self.out / "check_report.json").read_text())
        self.rv = ReleaseView(rel_dir)
        if self.report["release"] != self.rv.hash:
            raise ScoreError(f"build names release {self.report['release'][:12]}, not {self.rv.hash[:12]}")
        if self.report["frame"] != self.rv.frame:
            raise ScoreError("build frame differs from release frame")
        self.shapes = Path(shapes) if shapes else None
        self.metrics = []
        self.assertions = []
        self.detail = {}
        self.inputs = {}

    def ref(self, name):
        r = (self.cfg.get("references") or {}).get(name)
        if not r:
            return None
        p = self.data / r["path"]
        if not p.is_file():
            raise ScoreError(f"reference {name}: {r['path']} missing")
        self.inputs[name] = {"path": r["path"], "sha256": sha256_file(p), "licence_class": r["licence_class"],
                             "evaluation_only": r["licence_class"] == "EVALUATION-ONLY"}
        return p, r

    def add(self, m):
        self.metrics.append(m)


def score_build(ctx):
    rep, rv = ctx.report, ctx.rv
    level, ptri, pmat = package_collision(ctx.out)
    lo = np.minimum(ptri.reshape(-1, 3).min(axis=0)[:2], rv.V[:, :2].min(axis=0))
    hi = np.maximum(ptri.reshape(-1, 3).max(axis=0)[:2], rv.V[:, :2].max(axis=0))
    g = Grid.around(lo, hi, RES)
    g1 = g.coarse()
    mat_names = sorted(set(pmat.tolist()))
    mat_id = {m: i for i, m in enumerate(mat_names)}
    PZ, PL = zbuffer(g, ptri, np.array([mat_id[m] for m in pmat]))
    etri, ecls, efid, corrected, own_notes = expected_collision(rv, rep, ctx.shapes)
    cls_names = sorted(set(ecls.tolist()))
    cls_id = {c: i for i, c in enumerate(cls_names)}
    EZ, EL = zbuffer(g, etri, np.array([cls_id[c] for c in ecls]))
    fps = rv.footprints()
    bfids = sorted(fps)
    P1 = coarse_median(PZ)
    E1L = coarse_label(EL)
    ctx.build_info = {"level": level, "release": rv.hash, "frame": rv.frame, "buildings": len(bfids),
                      "package_collision_tris": int(len(ptri)), "lidar_shells": len(corrected)}
    _ownership(ctx, g, PZ, EZ, EL, cls_names, own_notes)
    own1, interior1, edge1 = _footprint_rasters(g1, fps, bfids)
    GZ, _ = zbuffer(g, etri[ecls != "building"])            # the release surface without buildings
    _footprint_pkg(ctx, g1, PZ, GZ, own1)
    lid = ctx.ref("lidar")
    if lid is None:
        _no_lidar(ctx)
    else:
        L = _lidar_grids(ctx, lid, g1)
        _footprint_lidar(ctx, g1, L, own1, bfids)
        _buildings(ctx, g1, P1, L, own1, interior1, edge1, bfids, corrected)
        _ground(ctx, g1, P1, L, E1L, cls_names, own1, fps)
    _kerb_and_width(ctx, g, PZ, EZ, etri, ecls)
    _quay(ctx, g, PZ, fps)
    _facades(ctx)
    _coverage(ctx, bfids, corrected)
    _drive(ctx)
    _leak_check(ctx)


# ---------------------------------------------------------------- ownership
def _ownership(ctx, g, PZ, EZ, EL, cls_names, notes):
    both = np.isfinite(PZ) & np.isfinite(EZ)
    d = np.abs(PZ - EZ)
    match = both & (d <= OWN_TOL)
    n = int(both.sum())
    k = int(match.sum())
    pkg_only = int((np.isfinite(PZ) & ~np.isfinite(EZ)).sum())
    exp_only = int((~np.isfinite(PZ) & np.isfinite(EZ)).sum())
    by = {}
    mism = both & ~match
    for ci, cn in enumerate(cls_names):
        c = int((mism & (EL == ci)).sum())
        if c:
            by[cn] = round(c * RES * RES, 2)
    ctx.detail["ownership"] = {"mismatch_m2_by_expected_class": by, "package_only_m2": pkg_only * RES * RES,
                               "expected_only_m2": exp_only * RES * RES, "notes": notes}
    ctx.add(make_metric(
        "ownership.top_surface_match", "ownership", "package top surface equals the release (+ declared replacements)",
        value=k / n if n else None, unit="share of cells", better="higher", n=n, n_unit="0.25 m cells",
        stat=f"share within {OWN_TOL} m", share_k=k, evidence="LOCAL-MEASURED", source_class="BUILD",
        independence="consistency", reference="release collision.o3col + shapes file shells, trees/water left out "
        "as the build report declares", raise_confidence="decode adapter-added collision (furniture, stoops) as its own "
        "declared class so every mismatch is attributable",
        note=f"package-only {pkg_only * RES * RES:.1f} m2, expected-only {exp_only * RES * RES:.1f} m2; "
             f"mismatch area by class in detail" + ("; " + "; ".join(notes) if notes else "")))
    ctx.add(make_metric(
        "ownership.undeclared_mismatch_m2", "ownership", "area where the package top surface differs from the expected "
        "surface by more than 2 cm", value=float(mism.sum()) * RES * RES, unit="m2", better="lower", n=n,
        n_unit="0.25 m cells", stat="sum", exact=True, evidence="LOCAL-MEASURED", source_class="BUILD",
        independence="consistency", reference="as ownership.top_surface_match",
        raise_confidence="as ownership.top_surface_match"))


# ---------------------------------------------------------------- footprints
def _footprint_rasters(g1, fps, bfids):
    import shapely
    xs, ys = g1.centres()
    own = np.full((g1.nx, g1.ny), -1, np.int32)
    interior = np.zeros((g1.nx, g1.ny), bool)
    edge = np.zeros((g1.nx, g1.ny), bool)
    polys = [fps[f] for f in bfids]
    tree = shapely.STRtree(polys)
    for bi, f in enumerate(bfids):
        p = polys[bi]
        x0, y0, x1, y1 = p.bounds
        i0, j0, _ = g1.index(np.array([x0]), np.array([y0]))
        i1, j1, _ = g1.index(np.array([x1]), np.array([y1]))
        ii, jj = np.meshgrid(np.arange(max(i0[0], 0), min(i1[0], g1.nx - 1) + 1),
                             np.arange(max(j0[0], 0), min(j1[0], g1.ny - 1) + 1), indexing="ij")
        ii, jj = ii.ravel(), jj.ravel()
        px, py = xs[ii], ys[jj]
        inside = shapely.contains_xy(p, px, py)
        own[ii[inside], jj[inside]] = bi
        inn = shapely.contains_xy(p.buffer(-0.75), px, py)
        interior[ii[inn], jj[inn]] = True
        band = shapely.contains_xy(p.buffer(-0.5), px, py) & ~shapely.contains_xy(p.buffer(-1.5), px, py)
        nb = [polys[q] for q in tree.query(p.buffer(2.0)) if q != bi]
        if nb and band.any():
            others = shapely.union_all(nb).buffer(1.5)
            band &= ~shapely.contains_xy(others, px, py)
        edge[ii[band], jj[band]] = True
    return own, interior, edge


def _footprint_pkg(ctx, g1, PZ, GZ, own1):
    """Package building cell (1 m) = package top >= 2 m above the release surface without buildings, that surface
    filled under buildings from its surroundings (the release terrain has holes there). Physics materials do not
    separate buildings: roads and buildings can share one."""
    P1 = coarse_median(PZ)
    G1 = fill_nearest(coarse_median(GZ, min_frac=1.0 / (SUB * SUB)))
    with np.errstate(invalid="ignore"):
        B = np.nan_to_num(P1 - G1, nan=0.0) >= 2.0
    R = own1 >= 0
    zone = _zone(R, 3)
    inter = (B & R & zone)
    uni = ((B | R) & zone)
    blocks = _blocks(g1)[zone]
    a = inter[zone].astype(float)
    u = uni[zone].astype(float)
    ctx.add(make_metric(
        "footprint.package_vs_release_iou", "footprint", "package building plan (collision with building physics) vs "
        "released footprints", value=a.sum() / u.sum(), unit="IoU", better="higher", n=int(u.sum()),
        n_unit="1 m cells (union)", stat="IoU over a 3 m zone around released buildings", values=np.stack([a, u], 1),
        statfn=_ratio_stat, blocks=blocks, evidence="LOCAL-MEASURED", source_class="BUILD",
        independence="consistency", reference="release building footprints (OSM outlines in the release)",
        raise_confidence="per-building package ids (the package has none) would allow per-building IoU; tall "
                         "furniture or walls >= 2 m count as building cells",
        note="block bootstrap over 16 m blocks"))


def _ratio_stat(v):
    s = v[:, 1].sum()
    return v[:, 0].sum() / s if s else 0.0


def _zone(mask, r):
    """mask dilated by r cells (square)."""
    z = mask.copy()
    for _ in range(r):
        z = z | np.roll(z, 1, 0) | np.roll(z, -1, 0) | np.roll(z, 1, 1) | np.roll(z, -1, 1)
    return z


def _blocks(g1):
    k = int(BLOCK_M / g1.res)
    ii, jj = np.meshgrid(np.arange(g1.nx) // k, np.arange(g1.ny) // k, indexing="ij")
    return ii * 100000 + jj


def _lidar_grids(ctx, lid, g1):
    path, r = lid
    d = np.load(path)
    if str(d["frame"]) != ctx.rv.frame:
        raise ScoreError("lidar frame differs from the release frame")
    xyz, cls = d["xyz"], d["cls"]
    rn = d["rn"] if "rn" in d.files else None
    nr = d["nr"] if "nr" in d.files else None
    odd = (np.arange(len(xyz)) % 2) == 1
    gnd = cls == 2
    Gall, _ = cell_median(g1, xyz[gnd, 0], xyz[gnd, 1], xyz[gnd, 2])
    Godd, Nodd = cell_median(g1, xyz[gnd & odd, 0], xyz[gnd & odd, 1], xyz[gnd & odd, 2])
    dtm = fill_nearest(Gall)
    bcls = list(r.get("building_classes", [1]))
    last = np.ones(len(xyz), bool) if (rn is None or not r.get("last_return_only", True)) else (rn == nr)
    cand = np.isin(cls, bcls) & last
    hz = xyz[cand, 2] - g1.sample(dtm, xyz[cand, 0], xyz[cand, 1])
    b = np.nonzero(cand)[0][np.nan_to_num(hz, nan=-1) >= 2.0]
    Bodd, NBodd = cell_median(g1, xyz[b[odd[b]], 0], xyz[b[odd[b]], 1], xyz[b[odd[b]], 2])
    _, NBall = cell_median(g1, xyz[b, 0], xyz[b, 1], xyz[b, 2])
    _, Nany = cell_median(g1, xyz[:, 0], xyz[:, 1], xyz[:, 2])
    covered = ~_zone(~_zone(Nany > 0, 2), 4)            # closed coverage, then 4 cells in from the crop edge
    ctx.detail["lidar"] = {"points": int(len(xyz)), "ground_points": int(gnd.sum()), "building_rule_points": int(len(b)),
                           "label": str(d["label"]) if "label" in d.files else "", "building_classes": bcls,
                           "last_return_rule": rn is not None and r.get("last_return_only", True),
                           "covered_cells_1m": int(covered.sum())}
    return {"covered": covered, "ground_odd": Godd, "ground_odd_n": Nodd, "dtm": dtm, "bld_odd": Bodd, "bld_odd_n": NBodd,
            "bld_all_n": NBall, "name": r.get("name", "lidar"), "licence": r["licence_class"]}


LIDAR_REF = "USGS 3DEP lidar of the place (public domain), odd-index returns; LIDAR-1 rule L1 for building points"


def _no_lidar(ctx):
    for mid, dim, title, unit, better in (
            ("footprint.release_vs_lidar_iou", "footprint", "released footprints vs lidar building cells", "IoU",
             "higher"),
            ("building.height_bias_m", "building", "building height bias (gen - lidar), median over buildings", "m",
             "lower_abs"),
            ("building.height_abs_m", "building", "building |height error|, median over buildings", "m", "lower"),
            ("building.eave_abs_m", "building", "eave / wall-top |error|, median over buildings", "m", "lower"),
            ("roof.mae_m", "roof", "roof surface MAE, median over buildings", "m", "lower"),
            ("roof.shape_mae_m", "roof", "roof shape MAE after removing the height bias, median over buildings", "m",
             "lower"),
            ("roof.form_agreement", "roof", "roof form (flat / pitched) agreement", "share", "higher"),
            ("ground.all_mae_m", "ground", "ground surface |error| vs lidar ground, all ground cells", "m", "lower")):
        ctx.add(missing(mid, dim, title, unit, better, "-", "LOCAL-MEASURED", "OPEN", "independent",
                        "no lidar reference configured for this place", "configure a lidar frame file for this place",
                        "no_reference", "no lidar reference configured"))


def _footprint_lidar(ctx, g1, L, own1, bfids):
    R = own1 >= 0
    Lb = L["bld_all_n"] >= 2
    zone = _zone(R, 3) & L["covered"]
    inter = (R & Lb)[zone].astype(float)
    uni = (R | Lb)[zone].astype(float)
    blocks = _blocks(g1)[zone]
    ctx.add(make_metric(
        "footprint.release_vs_lidar_iou", "footprint", "released building footprints vs lidar building cells "
        "(3 m zone around released buildings)", value=inter.sum() / uni.sum(), unit="IoU", better="higher",
        n=int(uni.sum()), n_unit="1 m cells (union)", stat="IoU", values=np.stack([inter, uni], 1),
        statfn=_ratio_stat, blocks=blocks, evidence="LOCAL-MEASURED", source_class="OPEN", independence="independent",
        reference=LIDAR_REF + " (all returns: footprints are not fitted to lidar)",
        raise_confidence="a second footprint reference (city or state footprints, evaluation only) and a tree mask; "
                         "overhanging trees and eaves count as lidar building cells",
        note="lidar building cell = >= 2 returns of the configured building classes (last-or-only where the "
             "file has return numbers) >= 2 m above the class-2 surface; only inside the lidar crop"))
    prec = []
    for bi in range(len(bfids)):
        m = own1 == bi
        c = int(m.sum())
        if c >= 10 and L["covered"][m].all():
            prec.append(float(Lb[m].mean()))
    prec = np.array(prec)
    ctx.add(make_metric(
        "footprint.lidar_support_median", "footprint", "share of a released footprint the lidar sees as building, "
        "median over buildings", value=float(np.median(prec)) if len(prec) else None, unit="share", better="higher",
        n=len(prec), n_unit="buildings (>= 10 cells)", population=len(bfids), stat="median", values=prec,
        statfn=np.median, evidence="LOCAL-MEASURED", source_class="OPEN", independence="independent",
        reference=LIDAR_REF, raise_confidence="as footprint.release_vs_lidar_iou"))


def _buildings(ctx, g1, P1, L, own1, interior1, edge1, bfids, corrected):
    rows = []
    Bz, Bn = L["bld_odd"], L["bld_odd_n"]
    for bi, f in enumerate(bfids):
        m = (own1 == bi) & interior1 & (Bn >= 2) & np.isfinite(P1) & np.isfinite(Bz)
        n = int(m.sum())
        if n < 10:
            continue
        e = P1[m] - Bz[m]
        bias = float(np.median(e))
        me = (own1 == bi) & edge1 & (Bn >= 2) & np.isfinite(P1) & np.isfinite(Bz)
        eave = float(np.median(P1[me] - Bz[me])) if me.sum() >= 5 else None
        sl, ns = slope_share(Bz, own1, bi)
        sp, nsp = slope_share(P1, own1, bi)
        form_l = None if sl is None or ns < 10 else ("pitched" if sl > 0.3 else "flat")
        form_p = None if sp is None or nsp < 10 else ("pitched" if sp > 0.3 else "flat")
        rows.append({"fid": f, "cells": n, "bias": bias, "mae": float(np.mean(np.abs(e))),
                     "shape": float(np.mean(np.abs(e - bias))), "eave": eave, "form_lidar": form_l,
                     "form_gen": form_p, "shell": f in corrected})
    ctx.detail["buildings"] = rows
    pop = len(bfids)
    for sub, sel in (("", lambda r: True), (".shells", lambda r: r["shell"]), (".boxes", lambda r: not r["shell"])):
        R = [r for r in rows if sel(r)]
        tag = {"": "all buildings", ".shells": "lidar shells (held-out half)", ".boxes": "released LoD1 boxes"}[sub]
        indep = "held-out" if sub == ".shells" else "independent"
        if sub == "":
            indep = "held-out"
        bias = np.array([r["bias"] for r in R])
        mae = np.array([r["mae"] for r in R])
        shp = np.array([r["shape"] for r in R])
        eave = np.array([r["eave"] for r in R if r["eave"] is not None])
        conf = "a second lidar epoch or a held-out survey (not the same flight); tree mask over roofs"
        common = dict(evidence="LOCAL-MEASURED", source_class="OPEN", independence=indep, population=pop,
                      reference=LIDAR_REF, raise_confidence=conf)
        ctx.add(make_metric(f"building.height_bias_m{sub}", "building", f"height bias gen - lidar ({tag}), median "
                            "of per-building medians", value=float(np.median(bias)) if len(bias) else None, unit="m",
                            better="lower_abs", n=len(bias), n_unit="buildings", stat="median", values=bias,
                            statfn=np.median, **common))
        ctx.add(make_metric(f"building.height_abs_m{sub}", "building", f"|height error| ({tag}), median of "
                            "|per-building median|", value=float(np.median(np.abs(bias))) if len(bias) else None,
                            unit="m", better="lower", n=len(bias), n_unit="buildings", stat="median |bias|",
                            values=np.abs(bias), statfn=np.median, **common))
        ctx.add(make_metric(f"building.eave_abs_m{sub}", "building", f"eave / wall-top |error| on exterior edges "
                            f"({tag})", value=float(np.median(np.abs(eave))) if len(eave) else None, unit="m",
                            better="lower", n=len(eave), n_unit="buildings (>= 5 edge cells)", stat="median |edge "
                            "median|", values=np.abs(eave), statfn=np.median,
                            note="edge = cells 0.5-1.5 m inside the outline, party walls excluded", **common))
        ctx.add(make_metric(f"roof.mae_m{sub}", "roof", f"roof surface MAE ({tag}), median over buildings",
                            value=float(np.median(mae)) if len(mae) else None, unit="m", better="lower", n=len(mae),
                            n_unit="buildings", stat="median of per-building MAE", values=mae, statfn=np.median,
                            **common))
        ctx.add(make_metric(f"roof.shape_mae_m{sub}", "roof", f"roof shape MAE after removing each building's bias "
                            f"({tag})", value=float(np.median(shp)) if len(shp) else None, unit="m", better="lower",
                            n=len(shp), n_unit="buildings", stat="median", values=shp, statfn=np.median, **common))
        F = [r for r in R if r["form_lidar"] and r["form_gen"]]
        k = sum(r["form_lidar"] == r["form_gen"] for r in F)
        ctx.add(make_metric(f"roof.form_agreement{sub}", "roof", f"roof form flat/pitched agreement ({tag})",
                            value=k / len(F) if F else None, unit="share", better="higher", n=len(F),
                            n_unit="buildings", stat="share equal", share_k=k,
                            note="pitched = > 30 % of interior 1 m cells slope > 15 deg (ESTIMATE thresholds, same "
                                 "rule both sides); lidar pitched "
                                 f"{sum(r['form_lidar'] == 'pitched' for r in F)}, gen pitched "
                                 f"{sum(r['form_gen'] == 'pitched' for r in F)}", **common))


GROUND_GROUPS = (("carriageway", ("road",)), ("walk", ("footway", "kerb", "cycleway", "path", "pedestrian")))
NOT_GROUND = ("building", "water", "tree", "bridge", "bank_wall", "road_centerline")


def _ground(ctx, g1, P1, L, E1L, cls_names, own1, fps):
    near_b = _zone(own1 >= 0, 1)
    base = (L["ground_odd_n"] >= 2) & np.isfinite(P1) & np.isfinite(L["ground_odd"]) & ~near_b
    cname = np.array(cls_names + ["<none>"])[np.where(E1L >= 0, E1L, len(cls_names))]
    err = P1 - L["ground_odd"]
    blocks = _blocks(g1)
    groups = list(GROUND_GROUPS) + [("other", None), ("all", "all")]
    for gname, classes in groups:
        if classes == "all":
            sel = base & ~np.isin(cname, NOT_GROUND + ("<none>",))
        elif classes is None:
            known = sum((c for _, c in GROUND_GROUPS), ())
            sel = base & ~np.isin(cname, NOT_GROUND + ("<none>",) + known)
        else:
            sel = base & np.isin(cname, classes)
        e = err[sel]
        b = blocks[sel]
        common = dict(evidence="LOCAL-MEASURED", source_class="OPEN", independence="independent",
                      reference="USGS 3DEP lidar class-2 returns, odd index, 1 m cell medians (the release DEM came "
                                "from the same flight's bare-earth product: not a second survey)",
                      raise_confidence="survey-grade ground points (GNSS) on a few streets; the DEM and this reference "
                                       "share a flight")
        if not len(e):
            ctx.add(missing(f"ground.{gname}_median_m", "ground", f"ground {gname}: gen - lidar ground", "m",
                            "lower_abs", "1 m cells", "LOCAL-MEASURED", "OPEN", "independent", common["reference"],
                            common["raise_confidence"], "not_applicable", "no cells of this class"))
            continue
        ctx.add(make_metric(f"ground.{gname}_median_m", "ground", f"ground {gname}: median gen - lidar ground",
                            value=float(np.median(e)), unit="m", better="lower_abs", n=len(e), n_unit="1 m cells",
                            stat="median", values=e, statfn=np.median, blocks=b, **common))
        ctx.add(make_metric(f"ground.{gname}_mae_m", "ground", f"ground {gname}: mean |gen - lidar ground|",
                            value=float(np.mean(np.abs(e))), unit="m", better="lower", n=len(e), n_unit="1 m cells",
                            stat="mean |e|", values=np.abs(e), statfn=np.mean, blocks=b, **common))
        ctx.add(make_metric(f"ground.{gname}_share_gt_0.3m", "ground", f"ground {gname}: share of cells off by more "
                            "than 0.3 m", value=float(np.mean(np.abs(e) > 0.3)), unit="share", better="lower",
                            n=len(e), n_unit="1 m cells", stat="share", values=(np.abs(e) > 0.3).astype(float),
                            statfn=np.mean, blocks=b, **common))


# ---------------------------------------------------------------- kerb and street width
def _kerb_and_width(ctx, g, PZ, EZ, etri, ecls):
    ko = ctx.ref("kerb_obs")
    kerb_ref = "lidar kerb measurement kerb_obs (KERB-1, class-2 returns, all; the KERB-1 builds used it)"
    if ko is None:
        for mid, dim, unit, better in (("kerb.step_error_m", "kerb", "m", "lower_abs"),
                                       ("kerb.step_abs_error_m", "kerb", "m", "lower"),
                                       ("kerb.edge_offset_abs_m", "kerb", "m", "lower"),
                                       ("coverage.kerb_lidar_length_share", "coverage", "share of length", "higher")):
            ctx.add(missing(mid, dim, mid, unit, better, "-", "LOCAL-MEASURED", "OPEN", "same-data", kerb_ref,
                            "a kerb measurement for this place", "no_reference", "no kerb_obs configured"))
        _width_missing(ctx, "no kerb_obs stations to cut at")
        return
    path, r = ko
    doc = json.loads(path.read_text())
    rv = ctx.rv
    st = []
    for w in doc["ways"]:
        for row in w["rows"]:
            st.append((w["key"], row))
    # stations to level frame: centre, and +1 m along the left normal (to get the normal in the level frame)
    C = np.array([[r_["xy"][0], r_["xy"][1], r_["z_centre"]] for _, r_ in st])
    Tn = np.array([r_["t"] for _, r_ in st])
    Nl = np.stack([-Tn[:, 1], Tn[:, 0]], 1)
    Cl = rv.to_level(C)
    Ol = rv.to_level(np.c_[C[:, :2] + Nl, C[:, 2]])
    nrm = Ol[:, :2] - Cl[:, :2]
    nrm /= np.linalg.norm(nrm, axis=1)[:, None]
    steps, offs, ways_h = [], [], {}
    for k, (key, row) in enumerate(st):
        for side, sg in (("left", 1.0), ("right", -1.0)):
            s = row.get(side)
            if not s:
                continue
            ss = np.arange(s["e"] - 1.5, s["e"] + 1.5 + 1e-9, RES)
            px = Cl[k, 0] + sg * nrm[k, 0] * ss
            py = Cl[k, 1] + sg * nrm[k, 1] * ss
            z = g.sample(PZ, px, py)
            dz = np.diff(z)
            if not np.isfinite(dz).any():
                continue
            j = int(np.nanargmax(dz))
            steps.append(float(dz[j]) - s["h"])
            offs.append(0.5 * (ss[j] + ss[j + 1]) - s["e"])
            ways_h.setdefault(key, []).append(float(dz[j]))
    steps, offs = np.array(steps), np.array(offs)
    common = dict(evidence="LOCAL-MEASURED", source_class=r["licence_class"], independence="same-data",
                  reference=kerb_ref,
                  raise_confidence="a held-out kerb survey (tape or GNSS at 20+ stations) or game raycasts at stations")
    ctx.add(make_metric("kerb.step_error_m", "kerb", "kerb step: package rise at the kerb - lidar step, median over "
                        "accepted station sides", value=float(np.median(steps)) if len(steps) else None, unit="m",
                        better="lower_abs", n=len(steps), n_unit="station sides", stat="median", values=steps,
                        statfn=np.median, note="package rise = largest rise between 0.25 m samples within +-1.5 m of "
                        "the lidar edge; ways are serially correlated (iid bootstrap is optimistic)", **common))
    ctx.add(make_metric("kerb.step_abs_error_m", "kerb", "kerb step |error|, median", value=float(np.median(
                        np.abs(steps))) if len(steps) else None, unit="m", better="lower", n=len(steps),
                        n_unit="station sides", stat="median |e|", values=np.abs(steps), statfn=np.median, **common))
    ctx.add(make_metric("kerb.edge_offset_abs_m", "kerb", "kerb edge position |package rise - lidar edge|, median",
                        value=float(np.median(np.abs(offs))) if len(offs) else None, unit="m", better="lower",
                        n=len(offs), n_unit="station sides", stat="median |d|", values=np.abs(offs), statfn=np.median,
                        note="resolution 0.25 m (offsets come in 0.125 m steps)", **common))
    meas = [w for w in doc["ways"] if w.get("measured")]
    L_all = sum(w["length_m"] for w in doc["ways"])
    L_m = sum(w["length_m"] for w in meas)
    has_kerb = "kerb" in set(rv.cls.values())
    ctx.add(make_metric("coverage.kerb_lidar_length_share", "coverage", "car-way length with a lidar-measured kerb "
                        "(place measurement; used only when the release has class kerb)",
                        value=(L_m / L_all) if (has_kerb and L_all) else 0.0, unit="share of length", better="higher",
                        n=len(doc["ways"]), n_unit="car ways", stat="length share", exact=True, evidence="DEDUCED",
                        source_class=r["licence_class"], independence="consistency", reference=kerb_ref,
                        raise_confidence="add class-1 ground-level returns (KERB-1 residual) to measure more ways",
                        note="0 when the release has no kerb class" if not has_kerb else ""))
    _width(ctx, st, Cl, nrm, etri, ecls)


def _width(ctx, st, Cl, nrm, etri, ecls):
    import shapely
    eo = ctx.ref("eop")
    ref = "city Edge of Pavement polygons (no licence, source date 2000): EVALUATION-ONLY, never a build input"
    if eo is None:
        _width_missing(ctx, "no EoP layer configured")
        return
    path, r = eo
    if r["licence_class"] != "EVALUATION-ONLY":
        raise ScoreError("the EoP reference must be declared EVALUATION-ONLY")
    _imports()
    from compiler.real import geodesy as G
    doc = json.loads(path.read_text())
    subs = set(r.get("subtypes") or [])
    tr = G.Wgs84ToRegion(ctx.rv.epsg())
    polys = []
    for f in doc["features"]:
        if subs and f["attributes"].get("SUBTYPE") not in subs:
            continue
        rings = []
        for ring in f["geometry"]["rings"]:
            a = np.array(ring, np.float64)
            x, y = tr(a[:, 0], a[:, 1])
            lv = ctx.rv.to_level(np.c_[x, y, np.full(len(x), 2.0)])
            rings.append(lv[:, :2])
        for ring in rings:                          # esri rings: outer clockwise, holes anticlockwise
            p = shapely.Polygon(ring)
            ccw = p.exterior.is_ccw
            if not p.is_valid:
                p = shapely.make_valid(p)
            if p.area > 0:
                polys.append((ccw, p))
    outer = [p for ccw, p in polys if not ccw]
    holes = [p for ccw, p in polys if ccw]
    eop = shapely.union_all(outer)
    if holes:
        eop = eop.difference(shapely.union_all(holes))
    up = np.cross(etri[:, 1] - etri[:, 0], etri[:, 2] - etri[:, 0])[:, 2] > 1e-9
    from beamng.lidar_shapes import _poly_of_tris
    road = _poly_of_tris(etri[(ecls == "road") & up][:, :, :2])
    gen_w, ref_w = [], []
    per_way = {}
    for k, (key, row) in enumerate(st):
        c = Cl[k, :2]
        a, b = c - 15 * nrm[k], c + 15 * nrm[k]
        line = shapely.LineString([a, b])
        pt = shapely.Point(c)
        wg = _piece_len(shapely.intersection(line, road), pt)
        wr = _piece_len(shapely.intersection(line, eop), pt)
        if wg is None or wr is None:
            continue
        per_way.setdefault(key, []).append(wg - wr)
        gen_w.append(wg)
        ref_w.append(wr)
    ways = {k: float(np.median(v)) for k, v in sorted(per_way.items()) if len(v) >= 3}
    dw = np.array(list(ways.values()))
    ds = np.array(gen_w) - np.array(ref_w)
    ctx.detail["street_width"] = {"stations": len(ds), "ways": len(ways)}
    common = dict(evidence="LOCAL-MEASURED", source_class="EVALUATION-ONLY", independence="independent",
                  reference=ref, raise_confidence="a current, licensed curb-line survey; the EoP layer is from 2000 and "
                  "is itself not ground truth")
    ctx.add(make_metric("street.width_error_median_m", "street", "carriageway width released - EoP, median of "
                        "per-way medians", value=float(np.median(dw)) if len(dw) else None, unit="m",
                        better="lower_abs", n=len(dw), n_unit="car ways (>= 3 stations)", stat="median", values=dw,
                        statfn=np.median, note="cross-section at every kerb_obs station, +-15 m, piece containing the "
                        "centreline point; EoP subtypes " + ",".join(sorted(subs)), **common))
    ctx.add(make_metric("street.width_abs_error_m", "street", "carriageway |width error|, median of per-way medians",
                        value=float(np.median(np.abs(dw))) if len(dw) else None, unit="m", better="lower", n=len(dw),
                        n_unit="car ways (>= 3 stations)", stat="median |d|", values=np.abs(dw), statfn=np.median,
                        **common))
    ctx.add(make_metric("street.width_within_0.5m", "street", "stations with |width error| <= 0.5 m",
                        value=float(np.mean(np.abs(ds) <= 0.5)) if len(ds) else None, unit="share", better="higher",
                        n=len(ds), n_unit="stations", stat="share", share_k=int((np.abs(ds) <= 0.5).sum()),
                        note="stations along one way are correlated: Wilson interval is optimistic", **common))


def _width_missing(ctx, why):
    for mid, unit, better in (("street.width_error_median_m", "m", "lower_abs"), ("street.width_abs_error_m", "m",
                              "lower"), ("street.width_within_0.5m", "share", "higher")):
        ctx.add(missing(mid, "street", mid, unit, better, "-", "LOCAL-MEASURED", "EVALUATION-ONLY", "independent",
                        "city edge-of-pavement layer (evaluation only)", "an EoP layer for this place",
                        "no_reference", why))


def _piece_len(geom, pt):
    import shapely
    if geom is None or geom.is_empty:
        return None
    for p in shapely.get_parts(geom):
        if p.distance(pt) < 1e-6:
            return float(p.length)
    return None


# ---------------------------------------------------------------- quay and pier decks
def _quay(ctx, g, PZ, fps):
    import shapely
    so = ctx.ref("shore_obs")
    ref = "lidar shore measurement shore_obs (PIER-1, class 1/2 returns, all; PIER-1-based builds used it)"
    if so is None:
        for mid, unit, better in (("quay.band_median_m", "m", "lower_abs"), ("quay.band_within_0.3m", "share",
                                  "higher"), ("quay.deck_median_m", "m", "lower_abs"),
                                  ("quay.deck_within_0.3m", "share", "higher")):
            ctx.add(missing(mid, "quay", mid, unit, better, "-", "LOCAL-MEASURED", "OPEN", "same-data", ref,
                            "a shore measurement for this place", "no_reference", "no shore_obs configured"))
        return
    path, r = so
    doc = json.loads(path.read_text())
    gr = doc["grid"]
    x0, y1, res = gr["x0_mm"] / 1000, gr["y1_mm"] / 1000, gr["res_mm"] / 1000

    def cells(cs):
        c = np.array(cs, np.float64).reshape(-1, 4)
        lv = ctx.rv.to_level(np.c_[x0 + (c[:, 0] + 0.5) * res, y1 - (c[:, 1] + 0.5) * res, c[:, 2] / 1000.0])
        return lv, c
    allb = shapely.union_all(list(fps.values()))
    band, _ = cells(doc["band"]["cells"])
    deck_parts = [cells([q for q in p["cells"] if q[3] == 0])[0] for p in doc["piers"] if p.get("accepted")]
    deck = np.concatenate(deck_parts) if deck_parts else np.zeros((0, 3))
    common = dict(evidence="LOCAL-MEASURED", source_class=r["licence_class"], independence="same-data",
                  reference=ref, raise_confidence="a held-out half (PIER-1 held-out test: odd returns) or a deck "
                  "survey; floating decks change with tide")
    for nm, A in (("band", band), ("deck", deck)):
        out = ~shapely.contains_xy(allb, A[:, 0], A[:, 1]) if len(A) else np.zeros(0, bool)
        A = A[out]
        z = g.sample(PZ, A[:, 0], A[:, 1])
        e = z - A[:, 2]
        hit = np.isfinite(e)
        title = {"band": "quay band (land cells within 4 m of water)", "deck": "pier deck cells (measured)"}[nm]
        ctx.add(make_metric(f"quay.{nm}_median_m", "quay", f"{title}: median package top - lidar",
                            value=float(np.median(e[hit])) if hit.any() else None, unit="m", better="lower_abs",
                            n=int(hit.sum()), population=len(e), n_unit="1 m cells with a package surface",
                            stat="median", values=e[hit], statfn=np.median, note=f"{int((~hit).sum())} of {len(e)} "
                            "cells without a package surface (water)", **common))
        k = int((hit & (np.abs(np.nan_to_num(e, nan=99)) <= 0.3)).sum())
        ctx.add(make_metric(f"quay.{nm}_within_0.3m", "quay", f"{title}: share within 0.3 m (no surface = miss)",
                            value=k / len(e) if len(e) else None, unit="share", better="higher", n=len(e),
                            n_unit="1 m cells", stat="share", share_k=k,
                            note="cells are spatially correlated: Wilson interval is optimistic", **common))


# ---------------------------------------------------------------- facades
OPENINGS = ("window", "balcony_door", "door", "shop", "shop_door")


def _side(n):
    a = (math.degrees(math.atan2(n[0], n[1])) + 360) % 360
    return "NESW"[int(((a + 45) % 360) // 90)]


def side_metrics(rec, box=None):
    """GEN-1 eval_layouts rule per side: openings, window rows (5 cm bins of window bottoms), median spacing of the
    top window row on the longest wall. `box` = [xmin, ymin, xmax, ymax]: only walls whose centre lies inside."""
    from collections import defaultdict
    S = defaultdict(lambda: {"open": 0, "rows": set(), "walls": []})
    for w in rec["walls"]:
        n = np.array(w["plane"]["n"], np.float64)
        if box is not None:
            t = np.array([-n[1], n[0]])
            c = n * w["plane"]["d"] + t * 0.5 * (w["u"][0] + w["u"][1])
            if not (box[0] <= c[0] <= box[2] and box[1] <= c[1] <= box[3]):
                continue
        s = S[_side(n)]
        els = w["elements"]
        s["open"] += sum(e["type"] in OPENINGS for e in els)
        win = [e for e in els if e["type"] == "window"]
        s["rows"] |= {round(e["v"][0] / 0.05) for e in win}
        if win:
            top = max(e["v"][0] for e in win)
            cs = sorted(0.5 * (e["u"][0] + e["u"][1]) for e in win if abs(e["v"][0] - top) < 0.05)
            s["walls"].append((w["u"][1] - w["u"][0], cs))
        else:
            s["walls"].append((w["u"][1] - w["u"][0], []))
    res = {}
    for k, s in sorted(S.items()):
        lw = max(s["walls"], key=lambda t: t[0]) if s["walls"] else None
        sp = float(np.median(np.diff(lw[1]))) if lw and len(lw[1]) > 1 else None
        res[k] = {"openings": s["open"], "rows": len(s["rows"]), "pitch": sp, "longest_wall_m": lw[0] if lw else 0.0}
    return res


def _facades(ctx):
    lay_p = ctx.out / "facade_layouts.json"
    layouts = {}
    if lay_p.is_file():
        layouts = {l["feature_id"]: l for l in json.loads(lay_p.read_text())["layouts"]}
    _facade_labels(ctx, layouts)
    _facade_facts(ctx)


def _facade_labels(ctx, layouts):
    lb = ctx.ref("labels")
    ref = "hand-read facade labels (one reader, by eye; BENCH-1 / GEN-1 reads)"
    ids = (("facade.openings_ratio_median", "ratio", "target_1"), ("facade.openings_within_0.8_1.25", "share",
           "higher"), ("facade.rows_exact", "share", "higher"), ("facade.bay_pitch_error_median_m", "m", "lower_abs"))
    if lb is None or not layouts:
        for mid, unit, better in ids:
            ctx.add(missing(mid, "facade", mid, unit, better, "-", "ESTIMATE", "PRIVATE", "independent", ref,
                            "a second reader of another model family; more labelled sides", "no_reference",
                            "no labels configured" if lb is None else "build has no facade layouts"))
        return
    path, r = lb
    doc = json.loads(path.read_text())
    if doc.get("kind") != LABELS_KIND:
        raise ScoreError(f"labels: kind {doc.get('kind')!r}")
    if doc.get("frame") != ctx.rv.frame:
        raise ScoreError("labels frame differs from the release frame")
    rows = []
    for lab in doc["labels"]:
        if lab.get("deduced"):
            continue
        rec = layouts.get(lab["feature_id"])
        if rec is None:
            continue
        sm = side_metrics(rec, lab.get("part_box"))
        side = lab["side"]
        if side == "longest":
            side = max(sm, key=lambda k: (sm[k]["longest_wall_m"], k)) if sm else None
        s = sm.get(side)
        if s is None:
            continue
        rows.append({"ref": lab, "gen": s})
    ctx.detail["facade_labels"] = [{"source": x["ref"]["source"], "side": x["ref"]["side"],
                                    "part": x["ref"].get("part", ""), "gen": x["gen"],
                                    "ref": {k: x["ref"].get(k) for k in ("openings", "rows", "bay_m")}} for x in rows]
    n_ded = sum(1 for l in doc["labels"] if l.get("deduced"))
    common = dict(evidence="ESTIMATE", source_class=r["licence_class"], independence="independent", reference=ref,
                  raise_confidence="a second reader of another model family and 20+ labelled sides across building "
                  "classes (FINAL 8.2); labels are not build inputs",
                  note=f"read sides only; {n_ded} DEDUCED (symmetry) sides excluded")
    ratio = np.array([x["gen"]["openings"] / x["ref"]["openings"] for x in rows if x["ref"].get("openings")])
    ctx.add(make_metric("facade.openings_ratio_median", "facade", "openings per side, generated / read, median",
                        value=float(np.median(ratio)) if len(ratio) else None, unit="ratio", better="target_1",
                        n=len(ratio), n_unit="labelled sides", stat="median ratio", values=ratio, statfn=np.median,
                        **common))
    k = int(((ratio >= 0.8) & (ratio <= 1.25)).sum())
    ctx.add(make_metric("facade.openings_within_0.8_1.25", "facade", "sides whose opening count is within 0.8-1.25 "
                        "of the read count", value=k / len(ratio) if len(ratio) else None, unit="share",
                        better="higher", n=len(ratio), n_unit="labelled sides", stat="share", share_k=k, **common))
    rr = [(x["gen"]["rows"], x["ref"]["rows"]) for x in rows if x["ref"].get("rows")]
    k = sum(a == b for a, b in rr)
    ctx.add(make_metric("facade.rows_exact", "facade", "window rows per side equal to the read count",
                        value=k / len(rr) if rr else None, unit="share", better="higher", n=len(rr),
                        n_unit="labelled sides", stat="share", share_k=k, **common))
    pe = np.array([x["gen"]["pitch"] - x["ref"]["bay_m"] for x in rows
                   if x["ref"].get("bay_m") and x["gen"]["pitch"] is not None])
    ctx.add(make_metric("facade.bay_pitch_error_median_m", "facade", "bay pitch generated - read (top row, longest "
                        "wall), median", value=float(np.median(pe)) if len(pe) else None, unit="m",
                        better="lower_abs", n=len(pe), n_unit="labelled sides", stat="median", values=pe,
                        statfn=np.median, **common))


def _palette():
    _imports()
    from beamng import facade_tex as FT
    pal = {}
    for tab in (FT.WALL_TYPES, getattr(FT, "STYLE_WALL_TYPES", {})):
        for k, v in tab.items():
            pal[k] = (v[0], v[1])
    return pal


def _gen_material(name, kind):
    if name.startswith("brick_painted"):
        return "painted"
    if kind == "brick":
        return "brick"
    if kind == "render":
        return "painted"
    return None


def _facade_facts(ctx):
    fa = ctx.ref("facts")
    ref = ("hand-read photo facts (FELLS-3/4, one reader; o3e-facade-observations@1, `mapillary:` ids only) - the "
           "SAME facts are build inputs, so these scores measure how faithfully facts reach the build")
    ids = (("facade.floors_exact", "share", "higher"), ("facade.shop_agreement", "share", "higher"),
           ("colour.wall_de2000_median", "CIEDE2000", "lower"), ("colour.material_agreement", "share", "higher"))
    bld = (ctx.report.get("facades") or {}).get("buildings") or {}
    if fa is None or not bld:
        for mid, unit, better in ids:
            ctx.add(missing(mid, "colour" if mid.startswith("colour") else "facade", mid, unit, better, "-",
                            "ESTIMATE", "PRIVATE", "build-input", ref, "facts read by a second reader and held out "
                            "of the build", "no_reference", "no facts configured" if fa is None else
                            "build has no facades"))
        return
    path, r = fa
    _imports()
    import auto1_facts as AF
    truth = AF.load_truth(str(path))
    pal = _palette()
    fl, sh, de, mt = [], [], [], []
    for fid in sorted(truth):
        t, b = truth[fid], bld.get(fid)
        if b is None:
            continue
        if "floors" in t and isinstance(b.get("floors"), dict) and b["floors"].get("value") is not None:
            fl.append(int(b["floors"]["value"]) == t["floors"])
        if "shop" in t and isinstance(b.get("use"), dict):
            gen_shop = str(b["use"].get("value", "")).startswith("shop")
            sh.append(gen_shop == t["shop"])
        w = b.get("wall")
        if w in pal:
            kind, rgb = pal[w]
            if "wall_rgb" in t:
                de.append(AF.delta_e2000(t["wall_rgb"], list(rgb)))
            if "material" in t:
                gm = _gen_material(w, kind)
                if gm is not None:
                    mt.append(gm == t["material"])
    common = dict(evidence="ESTIMATE", source_class=r["licence_class"], independence="build-input", reference=ref,
                  raise_confidence="score on facts held out of the build (or a build without facts) and a second "
                  "reader; colour from calibrated photos (AUTO-1 found photo chroma is not albedo)")
    for mid, title, xs in (("facade.floors_exact", "storeys equal to the photo-read count", fl),
                           ("facade.shop_agreement", "shop ground floor equal to the photo read", sh)):
        k = int(sum(xs))
        ctx.add(make_metric(mid, "facade", title, value=k / len(xs) if xs else None, unit="share", better="higher",
                            n=len(xs), n_unit="buildings with the fact", stat="share", share_k=k, **common))
    de = np.array(de)
    ctx.add(make_metric("colour.wall_de2000_median", "colour", "wall colour: CIEDE2000 between the photo-read colour "
                        "and the drawn palette colour, median", value=float(np.median(de)) if len(de) else None,
                        unit="CIEDE2000", better="lower", n=len(de), n_unit="buildings with a read colour",
                        stat="median", values=de, statfn=np.median,
                        note="generated colour = palette sRGB of the building's wall entry (texture mean not used)",
                        **common))
    k = int(sum(mt))
    ctx.add(make_metric("colour.material_agreement", "colour", "wall material class (brick / painted) equal to the "
                        "photo read", value=k / len(mt) if mt else None, unit="share", better="higher", n=len(mt),
                        n_unit="buildings with a read material", stat="share", share_k=k,
                        note="render counted as painted (DEDUCED mapping)", **common))


# ---------------------------------------------------------------- coverage
def _source_kind(src):
    s = str(src or "")
    if s.startswith(("INFERRED", "INVENTED", "DEFAULT")):
        return "inferred"
    if s.startswith(("fitted", "DEDUCED", "derived")):
        return "deduced"
    return "observed" if s else "inferred"


def _coverage(ctx, bfids, corrected):
    rv = ctx.rv
    common = dict(evidence="DEDUCED", source_class="BUILD", independence="consistency",
                  reference="labels the release and the build report carry (OBSERVED vs INFERRED)",
                  raise_confidence="more observed sources per field (photos, parcel records, lidar) - coverage says "
                  "what is evidenced, not whether it is right")
    asr = {f: dict(rv.features[f].get("assertions") or []) for f in bfids}
    for field in ("footprint", "height"):
        k = sum(asr[f].get(field) == "OBSERVED" for f in bfids)
        ctx.add(make_metric(f"coverage.building_{field}_observed", "coverage", f"buildings whose released {field} is "
                            "OBSERVED", value=k / len(bfids), unit="share", better="higher", n=len(bfids),
                            n_unit="buildings", stat="share", share_k=k, **common))
    k = len(corrected)
    ctx.add(make_metric("coverage.building_lidar_shell", "coverage", "buildings drawn from a lidar shell (measured "
                        "massing) instead of the released box", value=k / len(bfids), unit="share", better="higher",
                        n=len(bfids), n_unit="buildings", stat="share", share_k=k, **common))
    allf = sorted(rv.features)
    k = sum(dict(rv.features[f].get("assertions") or []).get("height") == "OBSERVED" for f in allf)
    ctx.add(make_metric("coverage.feature_height_observed", "coverage", "released features (all classes) whose height "
                        "is OBSERVED", value=k / len(allf), unit="share", better="higher", n=len(allf),
                        n_unit="features", stat="share", share_k=k, **common))
    bld = (ctx.report.get("facades") or {}).get("buildings") or {}
    if not bld:
        ctx.add(missing("coverage.facade_any_photo_fact", "coverage", "facade buildings with a photo fact", "share",
                        "higher", "buildings", "DEDUCED", "BUILD", "consistency", common["reference"],
                        common["raise_confidence"], "not_applicable", "build has no facades"))
        return
    fids = sorted(bld)
    for field in ("family", "use", "floors", "scale"):
        present = [f for f in fids if isinstance(bld[f].get(field), dict)]
        if not present:
            continue
        k = sum(_source_kind(bld[f][field].get("source")) == "observed" for f in present)
        ctx.add(make_metric(f"coverage.facade_{field}_observed", "coverage", f"facade field '{field}' from an observed "
                            "source (not INFERRED/INVENTED/fitted)", value=k / len(present), unit="share",
                            better="higher", n=len(present), n_unit="buildings", population=len(fids), stat="share",
                            share_k=k, **common))
    k = sum(any(any(str(i).startswith("mapillary:") for i in (v.get("ids") or []))
                for v in (bld[f].get("observed") or {}).values() if isinstance(v, dict)) for f in fids)
    ctx.add(make_metric("coverage.facade_any_photo_fact", "coverage", "facade buildings with at least one photo-read "
                        "fact", value=k / len(fids), unit="share", better="higher", n=len(fids), n_unit="buildings",
                        stat="share", share_k=k, **common))


# ---------------------------------------------------------------- drive
def _drive(ctx):
    ch = ctx.check
    route = ch.get("route") or {}
    lines = route.get("lines") or []
    common = dict(evidence="LOCAL-MEASURED", source_class="BUILD", independence="consistency",
                  reference="run.py check report (collision of the package along the route)",
                  raise_confidence="game drives (raycasts, per-wheel ground type) on more routes")
    if not lines:
        ctx.add(missing("drive.route_gaps", "drive", "route wheel-line gaps", "count", "lower", "samples",
                        "LOCAL-MEASURED", "BUILD", "consistency", common["reference"], common["raise_confidence"],
                        "not_applicable", "no route check in the check report"))
    else:
        ns = sum(l["samples"] for l in lines)
        ctx.add(make_metric("drive.route_gaps", "drive", "route wheel-line samples without ground (gaps)",
                            value=float(sum(l["gaps"] for l in lines)), unit="count", better="lower", n=ns,
                            n_unit="wheel-line samples", stat="sum", exact=True,
                            note=f"route {route.get('length_m')} m, {len(lines)} wheel lines", **common))
        ctx.add(make_metric("drive.route_steps", "drive", "route wheel-line steps over the step limit",
                            value=float(sum(l["steps"] for l in lines)), unit="count", better="lower", n=ns,
                            n_unit="wheel-line samples", stat="sum", exact=True, **common))
        ctx.add(make_metric("drive.route_max_abs_dz_m", "drive", "largest z change between route samples",
                            value=max(l["max_abs_dz_m"] for l in lines), unit="m", better="lower", n=ns,
                            n_unit="wheel-line samples", stat="max", exact=True, **common))
        ob = route.get("obstruction") or {}
        if ob:
            ctx.add(make_metric("drive.obstruction_hits", "drive", "lane obstruction hits", value=float(len(ob.get(
                "hits") or [])), unit="count", better="lower", n=int(ob.get("candidates", 0)),
                n_unit="candidate triangles", stat="count", exact=True, **common))
    games = (ctx.cfg.get("references") or {}).get("game") or []
    zips = sorted(ctx.out.glob("*.zip"))
    zsha = sha256_file(zips[0]) if len(zips) == 1 else None
    used = 0
    for gi, gref in enumerate(games):
        p = ctx.data / gref["path"]
        doc = json.loads(p.read_text())
        if doc.get("kind") != GAME_KIND:
            raise ScoreError(f"game report kind {doc.get('kind')!r}")
        if doc.get("zip_sha256") != zsha:
            continue
        used += 1
        ctx.inputs[f"game{gi}"] = {"path": gref["path"], "sha256": sha256_file(p),
                                   "licence_class": gref["licence_class"], "evaluation_only": False}
        for gm in doc["metrics"]:
            ctx.add(make_metric("drive.game." + gm["id"], "drive", gm["title"], value=gm["value"], unit=gm["unit"],
                                better=gm["better"], n=int(gm["n"]), n_unit=gm["n_unit"], stat=gm.get("stat", ""),
                                exact=True, evidence="LOCAL-MEASURED", source_class=gref["licence_class"],
                                independence="independent", reference=doc["source"],
                                raise_confidence=gm.get("raise_confidence", "repeat the game test on this zip with "
                                                        "scripted raycasts at fixed stations"),
                                note=gm.get("note", "")))
    ctx.detail["game_reports_matched"] = used


# ---------------------------------------------------------------- evaluation-only leak check
def _leak_check(ctx):
    texts = []
    for p in (ctx.rv.dir / "manifest.json", ctx.rv.dir / "provenance.json", ctx.out / "build_report.json",
              ctx.out / "README.md"):
        if p.is_file():
            texts.append((p.name, p.read_text(errors="replace")))
    for name, inp in sorted(ctx.inputs.items()):
        if not inp["evaluation_only"]:
            continue
        base = Path(inp["path"]).name
        hits = [n for n, t in texts if inp["sha256"] in t or base in t]
        ctx.assertions.append({"id": f"evaluation_only_not_in_build.{name}", "ok": not hits,
                               "detail": "sha256 and file name absent from release manifest, provenance, build report "
                                         "and README" if not hits else f"found in {sorted(hits)}"})


# ======================================================================================================================
# output
# ======================================================================================================================
def canonical(obj):
    return json.dumps(obj, sort_keys=True, indent=1, ensure_ascii=True) + "\n"


def card_doc(ctx):
    metrics = sorted(ctx.metrics, key=lambda m: m["id"])
    ids = [m["id"] for m in metrics]
    if len(set(ids)) != len(ids):
        raise MetricError("duplicate metric ids")
    for m in metrics:
        validate_metric(m)
    data = {"metrics": metrics, "assertions": sorted(ctx.assertions, key=lambda a: a["id"])}
    doc = {"kind": CARD_KIND, "tool": TOOL, "build": dict(sorted(ctx.build_info.items())),
           "inputs": {k: ctx.inputs[k] for k in sorted(ctx.inputs)}, **data,
           "data_sha256": hashlib.sha256(canonical(data).encode()).hexdigest()}
    return doc


def _fmt(v, unit=""):
    if v is None:
        return "-"
    if isinstance(v, float):
        a = abs(v)
        s = f"{v:.3f}" if a < 10 else f"{v:.1f}" if a < 1000 else f"{v:.0f}"
        return s
    return str(v)


def _unc(m):
    u = m.get("uncertainty")
    if not u:
        return "-"
    if u["kind"] == "n_too_small":
        return "n too small"
    if u["kind"] == "exact":
        return "exact"
    return f"{_fmt(u['lo'])} .. {_fmt(u['hi'])}"


def card_md(doc, title=None):
    b = doc["build"]
    out = [f"# Accuracy scorecard: {title or b.get('level')}", "",
           f"Level `{b.get('level')}`, release `{b.get('release', '')[:12]}`, data sha256 `{doc['data_sha256'][:16]}`. "
           "Generated by tools/eval/scorecard.py; the scorecard reports, it does not gate.", "",
           "| dimension | metric | value | unit | n | 95 % interval | evidence | source | independence | what would "
           "raise confidence |", "|---|---|---|---|---|---|---|---|---|---|"]
    for m in doc["metrics"]:
        val = _fmt(m["value"]) if m["status"] == "ok" else m["status"].replace("_", " ")
        src = m["source_class"] + (" (eval-only)" if m["evaluation_only"] else "")
        out.append(f"| {m['dimension']} | {m['id']} | {val} | {m['unit']} | {m['n']} | {_unc(m)} | {m['evidence']} | "
                   f"{src} | {m['independence']} | {m['raise_confidence']} |")
    if doc["assertions"]:
        out += ["", "| assertion | ok | detail |", "|---|---|---|"]
        out += [f"| {a['id']} | {a['ok']} | {a['detail']} |" for a in doc["assertions"]]
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- compare
def is_worse(better, a, b, eps=1e-9):
    if a is None or b is None:
        return False
    if better == "lower":
        return b > a + eps
    if better == "higher":
        return b < a - eps
    if better == "lower_abs":
        return abs(b) > abs(a) + eps
    if better == "target_1":
        if a <= 0 or b <= 0:
            return abs(b - 1) > abs(a - 1) + eps
        return abs(math.log(b)) > abs(math.log(a)) + eps
    raise MetricError(f"better {better!r}")


def _beyond(ma, mb):
    ua, ub = ma.get("uncertainty") or {}, mb.get("uncertainty") or {}
    if "lo" not in ua or "lo" not in ub or ua.get("kind") == "exact" or ub.get("kind") == "exact":
        return None
    return ua["hi"] < ub["lo"] or ub["hi"] < ua["lo"]


def compare(a, b):
    for d in (a, b):
        if d.get("kind") != CARD_KIND:
            raise ScoreError(f"not a scorecard: {d.get('kind')!r}")
        for m in d["metrics"]:
            validate_metric(m)
    A = {m["id"]: m for m in a["metrics"]}
    B = {m["id"]: m for m in b["metrics"]}
    rows = []
    for k in sorted(set(A) & set(B)):
        ma, mb = A[k], B[k]
        if ma["better"] != mb["better"] or ma["unit"] != mb["unit"]:
            raise ScoreError(f"{k}: metric definition differs between the two cards")
        va, vb = ma["value"], mb["value"]
        worse = is_worse(ma["better"], va, vb)
        better = is_worse(ma["better"], vb, va)
        rows.append({"id": k, "dimension": ma["dimension"], "a": va, "b": vb, "unit": ma["unit"],
                     "delta": _r(vb - va) if va is not None and vb is not None else None, "better": ma["better"],
                     "n_a": ma["n"], "n_b": mb["n"], "status_a": ma["status"], "status_b": mb["status"],
                     "worse": worse, "improved": better,
                     "beyond_uncertainty": _beyond(ma, mb) if (worse or better) else None,
                     "evidence": mb["evidence"], "evaluation_only": mb["evaluation_only"]})
    return {"kind": CMP_KIND, "a": a["build"], "b": b["build"], "a_data_sha256": a["data_sha256"],
            "b_data_sha256": b["data_sha256"], "rows": rows, "worse": [r["id"] for r in rows if r["worse"]],
            "improved": [r["id"] for r in rows if r["improved"]], "only_a": sorted(set(A) - set(B)),
            "only_b": sorted(set(B) - set(A))}


def compare_md(c):
    out = [f"# Scorecard comparison: {c['a'].get('level')} -> {c['b'].get('level')}", "",
           f"Metrics worse: {len(c['worse'])}; improved: {len(c['improved'])}; unchanged or not comparable: "
           f"{len(c['rows']) - len(c['worse']) - len(c['improved'])}.", "",
           "| metric | A | B | delta | better is | flag | beyond 95 % interval |", "|---|---|---|---|---|---|---|"]
    for r in c["rows"]:
        flag = "WORSE" if r["worse"] else "better" if r["improved"] else ""
        bey = "-" if r["beyond_uncertainty"] is None else ("yes" if r["beyond_uncertainty"] else "no")
        out.append(f"| {r['id']} | {_fmt(r['a'])} | {_fmt(r['b'])} | {_fmt(r['delta'])} | {r['better']} | {flag} | "
                   f"{bey} |")
    if c["only_a"] or c["only_b"]:
        out += ["", f"Only in A: {', '.join(c['only_a']) or '-'}. Only in B: {', '.join(c['only_b']) or '-'}."]
    return "\n".join(out) + "\n"


def table_md(cards, names):
    ids = sorted({m["id"] for c in cards for m in c["metrics"]})
    M = [{m["id"]: m for m in c["metrics"]} for c in cards]
    out = ["| metric | unit | " + " | ".join(names) + " | evidence | source |",
           "|---|---|" + "---|" * len(names) + "---|---|"]
    for k in ids:
        ref = next(m[k] for m in M if k in m)
        cells = []
        for m in M:
            x = m.get(k)
            if x is None:
                cells.append("absent")
            elif x["status"] != "ok":
                cells.append(x["status"].replace("_", " "))
            elif x["value"] is None:
                cells.append(f"- (n {x['n']})")
            else:
                u = x["uncertainty"]
                tail = " (n too small)" if u and u["kind"] == "n_too_small" else ""
                cells.append(f"{_fmt(x['value'])} (n {x['n']}){tail}")
        src = ref["source_class"] + (" eval-only" if ref["evaluation_only"] else "")
        out.append(f"| {k} | {ref['unit']} | " + " | ".join(cells) + f" | {ref['evidence']} | {src} |")
    return "\n".join(out) + "\n"


# ======================================================================================================================
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("score")
    s.add_argument("--build", required=True)
    s.add_argument("--release", required=True)
    s.add_argument("--config", required=True)
    s.add_argument("--data-root", required=True)
    s.add_argument("--shapes")
    s.add_argument("--out", required=True)
    s.add_argument("--md")
    s.add_argument("--detail")
    s.add_argument("--title")
    c = sp.add_parser("compare")
    c.add_argument("a")
    c.add_argument("b")
    c.add_argument("--out", required=True)
    c.add_argument("--md")
    t = sp.add_parser("table")
    t.add_argument("cards", nargs="+")
    t.add_argument("--names")
    t.add_argument("--md", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "score":
        cfg = json.loads(Path(a.config).read_text())
        if cfg.get("kind") != CONFIG_KIND:
            raise ScoreError(f"config kind {cfg.get('kind')!r}")
        ctx = Ctx(a.build, a.release, cfg, a.data_root, a.shapes)
        score_build(ctx)
        doc = card_doc(ctx)
        Path(a.out).write_text(canonical(doc))
        if a.md:
            Path(a.md).write_text(card_md(doc, a.title))
        if a.detail:
            Path(a.detail).write_text(canonical(_jsonable(ctx.detail)))
        print(f"{len(doc['metrics'])} metrics, data sha256 {doc['data_sha256'][:16]}")
    elif a.cmd == "compare":
        A, B = (json.loads(Path(p).read_text()) for p in (a.a, a.b))
        cmp = compare(A, B)
        Path(a.out).write_text(canonical(cmp))
        if a.md:
            Path(a.md).write_text(compare_md(cmp))
        print(f"worse: {len(cmp['worse'])}, improved: {len(cmp['improved'])}")
    else:
        cards = [json.loads(Path(p).read_text()) for p in a.cards]
        names = a.names.split(",") if a.names else [c["build"].get("level", str(i)) for i, c in enumerate(cards)]
        Path(a.md).write_text(table_md(cards, names))
    return 0


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if not math.isfinite(float(o)) else round(float(o), ROUND)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


if __name__ == "__main__":
    sys.exit(main())
