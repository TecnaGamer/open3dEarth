"""CITY-1: the city build plan (research/places/city1/DESIGN_NOTES.md section 8). ONE configuration file per city
(baltimore.json beside this module); `plan` prints the chunk table, time/disk estimates from the Fells measurements and the
source files needed (no network); `city_build` / `city_stitch` run the chunk engine with the configured flags."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
DEFAULT = HERE / "baltimore.json"


class CityError(ValueError):
    pass


def load_config(path=DEFAULT) -> dict:
    cfg = json.loads(Path(path).read_text())
    if cfg.get("schema") != "o3e.web.city@1":
        raise CityError("not a city configuration (schema o3e.web.city@1)")
    from ..diskbudget import MIN_JOB, RATE_PER_WORKER
    for key, minimum in (("disk_min_job_bytes", MIN_JOB), ("disk_rate_bytes_s", RATE_PER_WORKER)):
        value = cfg.setdefault(key, minimum)
        if type(value) is not int or value < minimum:
            raise CityError(f"{key} must be an integer >= {minimum}")
    sizes = [c for _, c in cfg["core_m_by_density"]]
    if any(cfg["superblock_m"] % c or c % 128 for c in sizes) or cfg["superblock_m"] % 128:
        raise CityError("core sizes must divide the superblock and lie on the 128 m grid")
    if [t for t, _ in cfg["core_m_by_density"]] != sorted((t for t, _ in cfg["core_m_by_density"]), reverse=True) or \
            cfg["core_m_by_density"][-1][0] != 0.0:
        raise CityError("density thresholds must fall to 0.0")
    if cfg["flags"].get("privacy_zone") != "off":
        raise CityError("the city build runs with the privacy zone off (WEB-4 owner decision)")
    if not 1 <= int(cfg["workers"]) <= 4:
        raise CityError("workers must be 1..4 on this shared PC")
    ms = cfg.get("memory_safe") or {}
    if any(cfg["superblock_m"] % int(c) or int(c) % 128 or int(c) <= 0 for c in ms.get("extra_core_m", [])):
        raise CityError("memory_safe.extra_core_m sizes must divide the superblock and lie on the 128 m grid")
    return cfg


class DensityGrid:
    """DATA-2: a `plan` density file ({cell_m, counts: [[[cx, cy], buildings], ...]}, region-local cells, a building in the
    cell of its centroid) as a summed-area table. Calling it gives the mean rho of a box (the CITY-1 density callable: the
    same cells, the same reference); box_count gives the buildings whose cell's lower-left corner lies in [x0, x1) x [y0, y1)."""

    def __init__(self, cell_m: float, counts: dict, ref: float):
        self.cell, self.ref = float(cell_m), float(ref)
        if counts:
            ks = np.array(list(counts.keys()), np.int64)
            self.i0, self.j0 = int(ks[:, 0].min()), int(ks[:, 1].min())
            w, h = int(ks[:, 0].max()) - self.i0 + 1, int(ks[:, 1].max()) - self.j0 + 1
        else:
            self.i0 = self.j0 = 0
            w = h = 1
        g = np.zeros((h, w), np.float64)
        for (cx, cy), n in counts.items():
            g[int(cy) - self.j0, int(cx) - self.i0] += float(n)
        self.sat = np.zeros((h + 1, w + 1), np.float64)
        self.sat[1:, 1:] = g.cumsum(0).cumsum(1)
        self.total = float(g.sum())

    @classmethod
    def from_file(cls, path, ref: float):
        d = json.loads(Path(path).read_text())
        counts = {}
        for (cx, cy), v in d["counts"]:
            counts[(int(cx), int(cy))] = counts.get((int(cx), int(cy)), 0.0) + float(v)
        return cls(float(d["cell_m"]), counts, ref)

    def box_count(self, x0, y0, x1, y1) -> float:
        h, w = self.sat.shape[0] - 1, self.sat.shape[1] - 1
        i_lo = min(max(math.ceil(x0 / self.cell) - self.i0, 0), w)
        i_hi = min(max(math.ceil(x1 / self.cell) - self.i0, 0), w)
        j_lo = min(max(math.ceil(y0 / self.cell) - self.j0, 0), h)
        j_hi = min(max(math.ceil(y1 / self.cell) - self.j0, 0), h)
        if i_hi <= i_lo or j_hi <= j_lo:
            return 0.0
        s = self.sat
        return float(s[j_hi, i_hi] - s[j_lo, i_hi] - s[j_hi, i_lo] + s[j_lo, i_lo])

    def __call__(self, x0, y0, x1, y1) -> float:
        return self.box_count(x0, y0, x1, y1) / ((x1 - x0) * (y1 - y0) / 1e6) / self.ref


def allowed_core_sizes(cfg: dict) -> list:
    """the density-rule sizes plus the memory-safe step-down sizes, largest first"""
    s = {int(c) for _, c in cfg["core_m_by_density"]} | {int(c) for c in (cfg.get("memory_safe") or {}).get("extra_core_m", [])}
    return sorted(s, reverse=True)


def est_rss_gb(cfg: dict, n_box: float) -> float:
    """the WEB-3/CITY-1 per-chunk peak RSS model (ESTIMATE): fixed + rate x box km2 x rho = fixed + rate x buildings / ref"""
    m = cfg["measurements"]["build_peak_rss_gb"]
    return m["fixed"] + m["per_km2_box_at_rho1"] * n_box / cfg["density_reference_buildings_per_km2"]


def rss_budget_gb(cfg: dict) -> float:
    """mem_job_mb is MiB (the scheduler reads /proc in kB / 1024); the model's GB are taken as GiB (the stricter reading)"""
    return float(cfg["mem_job_mb"]) / 1024.0


def frame_region(cfg: dict) -> dict:
    """the minimal region that fixes the city frame (centre of frame_box_mm) for planning before the data exist; the real
    city region JSON must carry the same bbox_mm and CRS (city_build checks it)"""
    tmpl = json.loads((REPO / "compiler/real/regions/fellspoint_place3_cv9r.json").read_text())
    return {"name": cfg["name"], "profile": tmpl["profile"], "crs_epsg": cfg["crs_epsg"],
            "vertical_epsg": cfg["vertical_epsg"], "bbox_mm": list(cfg["frame_box_mm"]), "inputs": {}, "params": {}}


def core_size(cfg: dict, rho: float) -> int:
    for thr, c in cfg["core_m_by_density"]:
        if rho >= thr:
            return int(c)
    return int(cfg["core_m_by_density"][-1][1])


def plan_cores(cfg: dict, region: dict, density=None) -> list:
    """superblocks of cfg.superblock_m on the region frame's 128 m grid, each split uniformly into cores of one size chosen
    by its density rho (buildings per km2 / reference; density: callable (x0, y0, x1, y1) local metres -> rho, None = the
    configured default, an upper bound). Cores whose rectangle meets the region polygon (grown 1 m) are kept; every point
    of the region lies in exactly one kept core (half-open rectangles of one tiling). -> chunk dicts as plan_grid."""
    import shapely
    from .. import chunks as C
    A, b = C.utm_affine(region, tol=0.5)      # 0.31 m over the city frame (LOCAL-MEASURED); boxes carry a 128 m halo
    bb = np.asarray(region["bbox_mm"], np.float64) / 1000.0
    rp = shapely.Polygon(np.array([[bb[0], bb[1]], [bb[2], bb[1]], [bb[2], bb[3]], [bb[0], bb[3]]]) @ A.T + b)
    rpb = rp.buffer(1.0)
    x0, y0, x1, y1 = rp.bounds
    S = float(cfg["superblock_m"])
    Ainv = np.linalg.inv(A)
    halo = float(cfg["halo_m"])
    ms = cfg.get("memory_safe") or {}
    budget = rss_budget_gb(cfg)
    grid = density if hasattr(density, "box_count") else None

    def tiling(sb, c, side=S):
        """the cores of size c tiling the square sb (side `side`) that meet the region; -> [(core, clipped polygon)]"""
        res = []
        n = int(side // c)
        for j in range(n):
            for i in range(n):
                core = [sb[0] + i * c, sb[1] + j * c, sb[0] + (i + 1) * c, sb[1] + (j + 1) * c]
                cp = rp.intersection(shapely.box(*core))
                if cp.is_empty and not shapely.box(*core).intersects(rpb):
                    continue
                res.append((core, cp))
        return res

    sizes = allowed_core_sizes(cfg)

    def refine(core, cp, c, rho):
        """DATA-3: ONE core of size c -> its replacement cores [(core, polygon, size)], fits. A core whose estimated peak RSS is
        over the budget is split into sub-cores of an allowed size s that DIVIDES c (so they stay on the 128 m grid, inside
        this core: the tiling of the superblock is refined only where needed); sub-cores still over are split again. The
        largest s whose every sub-core fits (recursively) is taken; if none fits, the smallest s (reported, never hidden)."""
        if est_rss_gb(cfg, n_box(core, rho)) <= budget:
            return [(core, cp, c)], True
        last = None
        for s in [s for s in sizes if s < c and c % s == 0]:
            parts, ok = [], True
            for sub, scp in tiling(core, s, c):
                p, o = refine(sub, scp, s, rho)
                parts += p
                ok = ok and o
            if ok:
                return parts, True
            last = parts
        return (last if last is not None else [(core, cp, c)]), False

    def n_box(core, rho):
        """buildings in the chunk's work box (core grown by the halo; unclipped, so >= the clipped box: conservative)"""
        x0_, y0_, x1_, y1_ = core[0] - halo, core[1] - halo, core[2] + halo, core[3] + halo
        if grid is not None:
            return grid.box_count(x0_, y0_, x1_, y1_)
        return rho * (x1_ - x0_) * (y1_ - y0_) / 1e6 * cfg["density_reference_buildings_per_km2"]

    out = []
    for sy in range(math.floor(y0 / S), math.floor(y1 / S) + 1):
        for sx in range(math.floor(x0 / S), math.floor(x1 / S) + 1):
            sb = (sx * S, sy * S, (sx + 1) * S, (sy + 1) * S)
            if not shapely.box(*sb).intersects(rpb):
                continue
            rho = cfg["density_default_rho"] if density is None else float(density(*sb))
            c0 = core_size(cfg, rho)
            cores = [(core, cp, c0) for core, cp in tiling(sb, c0)]
            step = None
            if ms.get("enabled"):
                # DATA-2/DATA-3: the mean picks the size; a core whose own box (core + halo, counted from the cells) is over
                # the budget is split locally (refine); the other cores of the superblock keep the mean-rule size
                worst0 = max((est_rss_gb(cfg, n_box(core, rho)) for core, _, _ in cores), default=0.0)
                refined = []
                for core, cp, _ in cores:
                    refined += refine(core, cp, c0, rho)[0]
                n_split = sum(1 for _, _, s in refined if s != c0)
                if n_split:
                    step = {"from_core_m": c0, "worst_rss_gb_at_from": round(worst0, 2),
                            "split_cores": sum(1 for core, _, _ in cores if est_rss_gb(cfg, n_box(core, rho)) > budget)}
                cores = refined
            for core, cp, c in cores:
                if cp.is_empty:
                    cp = rpb.intersection(shapely.box(*core))
                u = (np.asarray(shapely.get_coordinates(cp)) - b) @ Ainv.T     # a touching core gives a line
                lo, hi = u.min(axis=0) - halo, u.max(axis=0) + halo
                box = [max(int(region["bbox_mm"][0]), int(math.floor(lo[0])) * 1000),
                       max(int(region["bbox_mm"][1]), int(math.floor(lo[1])) * 1000),
                       min(int(region["bbox_mm"][2]), int(math.ceil(hi[0])) * 1000),
                       min(int(region["bbox_mm"][3]), int(math.ceil(hi[1])) * 1000)]
                gx, gy = int(round(core[0] / 128)), int(round(core[1] / 128))
                ch = {"name": f"c{gx:+d}{gy:+d}", "i": gx, "j": gy, "core": core, "box_mm": box,
                      "rho": round(rho, 3), "core_m": c, "superblock": [sx, sy]}
                if grid is not None:
                    ch["n_box"] = round(n_box(core, rho), 1)
                    ch["n_core"] = round(grid.box_count(*core), 1)
                if step is not None and c != c0:
                    ch["memory_step"] = step
                out.append(ch)
    C.check_unique(out)
    # partition check on a 64 m lattice of region points: exactly one core each
    xs = np.arange(x0 + 32, x1, 64.0)
    ys = np.arange(y0 + 32, y1, 64.0)
    g = np.array([[x, y] for y in ys for x in xs])
    if len(g):
        g = g[shapely.contains_xy(rp, g[:, 0], g[:, 1])]
        cnt = np.zeros(len(g), int)
        for ch in out:
            cnt += C.in_core(ch["core"], g)
        if (cnt != 1).any():
            raise CityError("the cores do not partition the city")
    return out


def estimate(cfg: dict, chunks: list) -> dict:
    """time and disk from the Fells measurements (ESTIMATE): per chunk time = fixed + rate x box km2 x rho; disk peak =
    stores of every done chunk + intermediates of the running ones + the site; stitch memory measured flat"""
    m = cfg["measurements"]
    t_core = 0.0
    store_mb = site_mb = 0.0
    inter = []
    ref = float(cfg["density_reference_buildings_per_km2"])
    budget = rss_budget_gb(cfg)
    over = 0
    for c in chunks:
        bx = c["box_mm"]
        box_km2 = (bx[2] - bx[0]) * (bx[3] - bx[1]) / 1e12
        core_km2 = (c["core_m"] / 1000.0) ** 2
        rho = c["rho"]
        # box km2 x rho = buildings in the box / reference; DATA-2: with a density grid the chunk's own counts are used
        # (the superblock mean hid local peaks), otherwise the superblock mean as in CITY-1
        bx_rho = c["n_box"] / ref if "n_box" in c else box_km2 * rho
        co_rho = c["n_core"] / ref if "n_core" in c else core_km2 * rho
        t_core += m["time_s_fixed_per_chunk"] + m["time_s_per_km2_box_at_rho1"] * bx_rho * \
            m.get("facade_truth_time_factor", 1.0)
        store = m["store_mb_per_km2_core_at_rho1"] * co_rho
        store_mb += store
        site_mb += m["site_mb_per_km2_core_at_rho1"] * co_rho
        inter.append(m["intermediates_mb_per_km2_box_at_rho1"] * bx_rho)
        c["disk_bytes"] = max(cfg["disk_min_job_bytes"], math.ceil(1.5 * (inter[-1] + store) * 2**20))
        c["est_s"] = round(m["time_s_fixed_per_chunk"] + m["time_s_per_km2_box_at_rho1"] * bx_rho, 0)
        rss = m["build_peak_rss_gb"]["fixed"] + m["build_peak_rss_gb"]["per_km2_box_at_rho1"] * bx_rho
        c["est_rss_gb"] = round(rss, 2)
        over += rss > budget
    w = int(cfg["workers"])
    inter_peak = sum(sorted(inter, reverse=True)[:w])
    return {"label": "ESTIMATE (Fells-measured rates x box area x density)", "chunks": len(chunks),
            "core_hours": round(t_core / 3600, 1), "wall_hours_at_workers": round(t_core / 3600 / (w * 0.85), 1),
            "workers": w, "stores_gb": round(store_mb / 1024, 1), "site_gb": round(site_mb / 1024, 2),
            "intermediates_peak_gb": round(inter_peak / 1024, 1),
            "disk_peak_gb": round((store_mb + site_mb + inter_peak) / 1024, 1),
            "max_chunk_rss_gb": max((c["est_rss_gb"] for c in chunks), default=0.0),
            "rss_budget_gb": round(budget, 3), "chunks_over_budget": int(over)}


def plan(cfg_path=DEFAULT, density_file=None, data_root=None) -> dict:
    """the `plan` command: chunk table, estimates, source list. No network, no data needed."""
    cfg = load_config(cfg_path)
    region = frame_region(cfg)
    dens = None
    if density_file:                                              # [[[cx, cy], buildings], ...] in region-local cells
        dens = DensityGrid.from_file(density_file, cfg["density_reference_buildings_per_km2"])
    chunks = plan_cores(cfg, region, dens)
    est = estimate(cfg, chunks)
    mix = []
    for share, rho in cfg["web3_area_mix"]:
        mix.append({"area_share": share, "rho": rho, "core_m": core_size(cfg, rho)})
    # second estimate (ESTIMATE): the WEB-3 area mix over the city LAND area (about 210 km2 of the frame box), each
    # class with its own core size; frame-box area outside the city counted as empty (rho 0)
    land_km2 = float(cfg.get("land_km2", 210.0))
    box_km2 = (cfg["frame_box_mm"][2] - cfg["frame_box_mm"][0]) * (cfg["frame_box_mm"][3] - cfg["frame_box_mm"][1]) / 1e12
    mix_est = {"label": "ESTIMATE (WEB-3 area mix over the land area)", "core_hours": 0.0, "chunks": 0, "stores_gb": 0.0,
               "site_gb": 0.0}
    m = cfg["measurements"]
    for share, rho in cfg["web3_area_mix"]:
        c = core_size(cfg, rho)
        area = land_km2 * share
        n = area / (c / 1000.0) ** 2
        box = ((c + 2 * cfg["halo_m"]) / 1000.0) ** 2
        mix_est["chunks"] += n
        mix_est["core_hours"] += n * (m["time_s_fixed_per_chunk"] + m["time_s_per_km2_box_at_rho1"] * box * rho *
                                      m.get("facade_truth_time_factor", 1.0)) / 3600
        mix_est["stores_gb"] += area * rho * m["store_mb_per_km2_core_at_rho1"] / 1024
        mix_est["site_gb"] += area * rho * m["site_mb_per_km2_core_at_rho1"] / 1024
    mix_est = {k: (round(v, 1) if isinstance(v, float) else v) for k, v in mix_est.items()}
    mix_est["chunks"] = int(round(mix_est["chunks"]))
    mix_est["wall_hours_at_workers"] = round(mix_est["core_hours"] / (int(cfg["workers"]) * 0.85), 1)
    mix_est["frame_box_km2"] = round(box_km2, 1)
    by_size = {}
    for c in chunks:
        by_size[c["core_m"]] = by_size.get(c["core_m"], 0) + 1
    src_lo = sum(s["size_gb"][0] for s in cfg["sources"] if s["needed"].startswith("yes"))
    src_hi = sum(s["size_gb"][1] for s in cfg["sources"] if s["needed"].startswith("yes"))
    from .. import chunks as C
    return {"city": cfg["name"], "frame_box_mm": cfg["frame_box_mm"], "density": "file" if density_file else
            f"default rho {cfg['density_default_rho']} everywhere (upper bound; no footprint layer yet)",
            "chunks_by_core_m": by_size, "estimate": est, "estimate_web3_mix": mix_est, "web3_area_mix": mix,
            "flags": cfg["flags"],
            "terms": C.crop_terms_status(),
            "sources": cfg["sources"], "sources_needed_gb": [round(src_lo, 1), round(src_hi, 1)],
            "memory_safe": cfg.get("memory_safe"),
            "memory_steps": [{"superblock": sb, **st} for sb, st in sorted({tuple(c["superblock"]): c["memory_step"]
                                                                             for c in chunks if "memory_step" in c}.items())],
            "table": [{k: c[k] for k in ("name", "core", "box_mm", "rho", "core_m", "est_s", "est_rss_gb", "n_box")
                       if k in c} for c in chunks]}


def city_build(cfg_path, region_path, work, data_root, py, log=print, density=None) -> dict:
    """the chunked city build with the configured flags (resumable: rerun the same command)"""
    from .. import chunks as C
    cfg = load_config(cfg_path)
    region = json.loads(Path(region_path).read_text())
    if any(spec.get("kind") == "ops" for spec in region.get("inputs", {}).values()):
        raise CityError("city-build refuses ops inputs until edit projection across chunks is supported")
    if list(region["bbox_mm"]) != list(cfg["frame_box_mm"]) or int(region["crs_epsg"]) != int(cfg["crs_epsg"]):
        raise CityError("the region JSON is not the configured city frame (bbox_mm and CRS must equal the config)")
    chunks = plan_cores(cfg, region, density)
    # Resource policy is runtime state. Keep it out of geometry and the plan digest.
    estimates = [dict(c) for c in chunks]
    estimate(cfg, estimates)
    fl = cfg["flags"]
    flags = C.chunk_safe_flags(data_root, stable_seed=bool(fl["stable_seed"]))
    city = {"chunks": chunks, "snap": True, "store": True, "lazy": True, "osm_margin_m": cfg["osm_margin_m"],
            "facade_truth": bool(fl["facade_truth"]), "signals": True, "renice": True, "version_lock": True,
            "mem_job_mb": cfg["mem_job_mb"], "mem_reserve_mb": cfg["mem_reserve_mb"], "mem_floor_mb": cfg["mem_floor_mb"],
            "threads_per_job": cfg["threads_per_job"], "load_aware": bool(cfg["load_aware"]),
            "disk_rate_bytes_s": cfg["disk_rate_bytes_s"],
            "disk_requests": {c["name"]: c["disk_bytes"] for c in estimates}}
    return C.build_run(region_path, 0, 0, cfg["halo_m"], work, data_root, py, flags, log=log,
                       overlay=C.dirty_overlay(), workers=int(cfg["workers"]),
                       hold_paths=[str(Path(p).expanduser()) for p in cfg["hold_files"]],
                       max_attempts=int(cfg["max_attempts"]), city=city)
