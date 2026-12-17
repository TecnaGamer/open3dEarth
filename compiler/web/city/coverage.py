"""CITY-3. A measured sparse plan bound to the registered region and store plan."""
import hashlib
from pathlib import Path
import subprocess
from types import SimpleNamespace

import numpy as np

from . import CityError, REPO, estimate, load_config, plan_cores
from .. import chunks, manifest
from ... import terms


VIEW = Path("derived/city3")
SCHEMA = "o3e.city.coverage@1"


def _empty_window(ds, box, scale):
    from rasterio.windows import from_bounds
    win = from_bounds(*(v / 1000 for v in box), ds.transform)
    if (any(v != int(v) or v < 0 for v in win.flatten()) or min(win.width, win.height) <= 0
            or win.col_off + win.width > ds.width or win.row_off + win.height > ds.height
            or ds.res != (1 / scale, 1 / scale) or ds.count != 1):
        raise CityError("invalid coverage window")
    data = ds.read(1, window=win)
    if scale == 1:
        if ds.nodata is None or not np.isfinite(data).all():
            raise CityError("unexpected DEM nodata")
        return bool((data == ds.nodata).all())
    if np.isinf(data).any():
        raise CityError("invalid lidar return")
    return bool(np.isnan(data).all())


def partition(region, root, snapped, obs):
    """Only skip complete, observed-empty work windows. Never catch build failures."""
    import rasterio
    import shapely
    from ...real import sources_no, shore_surface

    chunks.check_unique(snapped)
    paths = {k: Path(root) / v["path"] for k, v in region["inputs"].items()}
    x0, _, _, y1 = region["bbox_mm"]
    cells = [obs["band"]["cells"]] + [p.get("cells", []) for p in obs["piers"]]
    xy = np.array([(x0 + c[0]*1000 + 500, y1 - c[1]*1000 - 500)
                   for group in cells for c in group], np.int64).reshape(-1, 2)
    candidates = []
    with rasterio.open(paths["dtm"]) as dem, rasterio.open(paths["lidar_surface"]) as lidar:
        for c in snapped:
            box = c["box_mm"]
            if (_empty_window(dem, box, 1) and _empty_window(lidar, box, 2)
                    and not chunks.in_core(box, xy).any()):
                candidates.append(c)

    absent = []
    if candidates:
        bb = [v / 1000 for v in region["bbox_mm"]]
        epsg = region["crs_epsg"]
        inp = SimpleNamespace(name="osm", path=paths["osm"])
        piers = shore_surface.osm_piers(inp.path, bb, epsg)
        osm, _ = sources_no.load_osm(inp, bb, epsg)
        tree = shapely.STRtree([r.geom for group in osm.values() for r in group]
                               + [g for _, g, _, _ in piers if g is not None])
        for c in candidates:
            box = shapely.box(*(v / 1000 for v in c["box_mm"]))
            if not len(tree.query(box, predicate="intersects")):
                absent.append(c)
    skip = {c["name"] for c in absent}
    active = [c for c in snapped if c["name"] not in skip]
    if not active:
        raise CityError("entire city would be empty")
    return {"schema": SCHEMA, "active": active, "void": absent}


def _registered(cfg, region_path, root, *, building):
    """Reopen the reviewed plan. The digest in each parent record binds the entire view."""
    path = Path(region_path)
    raw = path.read_bytes()
    region = manifest.loads(raw)
    if "city3" not in region:
        if region.get("name") == "baltimore_city":
            raise CityError("prepare the CITY-2 receipt with tools/city_register.py first")
        return None
    if path.resolve() != (Path(root) / VIEW / "region.json").resolve():
        raise CityError("unexpected city region path")
    pin = hashlib.sha256(raw).hexdigest()
    registry = terms.TermsRegistry.load(terms.REGISTRY_PATH)
    if building:
        head = subprocess.check_output(["git", "-C", str(REPO), "show", "HEAD:compiler/terms/registry.json"])
        if head != terms.REGISTRY_PATH.read_bytes():
            raise CityError("city registry must be in the pinned run commit")
    for key in ("dtm", "lidar_surface", "shore_obs"):
        spec = region["inputs"][key]
        sid = spec["source_id"]
        tid, = registry.terms_for_source(sid)
        if not any(p["source_id"] == sid and p["sha256"] == spec["sha256"] and p.get("city3_region") == pin
                   for p in registry.records[tid].get("products", [])):
            raise CityError(f"unregistered or stale city region for {key}")
    binding = region["city3"]
    raw_plan = (path.parent / "coverage.json").read_bytes()
    if hashlib.sha256(raw_plan).hexdigest() != binding["files"]["coverage.json"]:
        raise CityError("changed city coverage")
    for rel, digest in binding["files"].items():
        if rel != "coverage.json" and chunks.sha256_file(path.parent / rel) != digest:
            raise CityError(f"changed city evidence {rel}")
    if building:
        for key, spec in region["inputs"].items():
            if chunks.sha256_file(Path(root) / spec["path"]) != spec["sha256"]:
                raise CityError(f"changed city input {key}")
    plan = manifest.loads(raw_plan)
    rows = plan["active"] + plan["void"]
    chunks.check_unique(rows)
    grid = plan_cores(cfg, region)
    if (plan["schema"] != SCHEMA or not plan["active"] or cfg["frame_box_mm"] != region["bbox_mm"]
            or any(cfg[k] != region[k] for k in ("name", "crs_epsg", "vertical_epsg"))
            or cfg["osm_margin_m"] != binding["margin"]
            or binding["grid"] != manifest.digest(grid)
            or {c["name"]: c["core"] for c in grid} != {c["name"]: c["core"] for c in rows}):
        raise CityError("city configuration or chunk grid changed")
    # The engine persists these rows in both the hashed job plan and run.json.
    for c in plan["active"]:
        c["city3_region"] = pin
    return plan


def registered(cfg, region_path, root, *, building=False):
    try:
        return _registered(cfg, region_path, root, building=building)
    except (OSError, KeyError, TypeError, ValueError, subprocess.CalledProcessError) as e:
        raise CityError(f"city registration check failed: {e}") from e


def stitch_names(work, plan):
    """Reject even a matching set of names from another registered input revision."""
    try:
        rows = manifest.loads((Path(work) / "run.json").read_bytes())["chunks"]
        if plan is None:
            if any("city3_region" in c for c in rows):
                raise CityError("registered city run requires its own region")
            return None
        if rows != plan["active"]:
            raise CityError("missing or stale city chunks")
        return [c["name"] for c in rows]
    except (OSError, KeyError, TypeError, ValueError) as exc:
        raise CityError(f"cannot match completed city run: {exc}") from exc


def build(cfg_path, region_path, work, root, py):
    """CLI bridge for a pre-snapped plan. CITY-2 pins the original city module."""
    from . import city_build
    cfg = load_config(cfg_path)
    plan = registered(cfg, region_path, root, building=True)
    if plan is None:
        return city_build(cfg_path, region_path, work, root, py)
    active = plan["active"]
    estimates = [dict(c) for c in active]
    estimate(cfg, estimates)
    policy = {k: cfg[k] for k in ("mem_job_mb", "mem_reserve_mb", "mem_floor_mb", "threads_per_job",
                                   "load_aware", "disk_rate_bytes_s", "osm_margin_m")}
    policy.update(chunks=active, snap=False, store=True, lazy=True, signals=True, renice=True, version_lock=True,
                  facade_truth=bool(cfg["flags"]["facade_truth"]),
                  disk_requests={c["name"]: c["disk_bytes"] for c in estimates})
    flags = chunks.chunk_safe_flags(root, stable_seed=bool(cfg["flags"]["stable_seed"]))
    return chunks.build_run(region_path, 0, 0, cfg["halo_m"], work, root, py, flags,
                            overlay=chunks.dirty_overlay(), workers=int(cfg["workers"]),
                            hold_paths=[str(Path(p).expanduser()) for p in cfg["hold_files"]],
                            max_attempts=int(cfg["max_attempts"]), city=policy)
