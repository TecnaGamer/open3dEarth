"""CITY-4. A measured sparse plan bound to the registered region and store plan."""
import hashlib
import json
import mmap
from pathlib import Path
import subprocess
from types import SimpleNamespace

import numpy as np

from . import CityError, DensityGrid, REPO, est_rss_gb, estimate, load_config, plan_cores, rss_budget_gb
from .. import chunks, manifest
from ... import terms


VIEW = Path("derived/city3")
SCHEMA = "o3e.city.coverage@3"
# LOCAL-MEASURED. Owner-approved snapped boxes in mm. Reused names alone never qualify.
TERRAIN_BOXES = {
    "c+56-56": (367158000, 4342058000, 368458000, 4343358000),
    "c+56-48": (367176000, 4343082000, 368476000, 4344382000),
}
# LOCAL-MEASURED. The exact DATA-3 merged document and its density grid.
OSM = "downloads/city-stage1/osm/city_osm.json"
OSM_SHA = "3193673e5b9f1388cfd2616502b23b82b265a5e5b44c2740eacbd89648eeeac8"
DENSITY = "derived/data2_2026-12-15/density_osm.json"
DENSITY_SHA = "2ce76b5a65a5b06319a51f29e30ed0b5cd9ae142d866e12e01f264a1eae254ac"


def _boundary(path):
    """Extract one complete relation from the pinned compact DATA-3 serialization."""
    import shapely
    from pyproj import Transformer

    # The source hash fixes order, punctuation and member layout. Do not materialize
    # the 420 MB document just to read one 14 KB relation on every plan/stitch.
    marker = b'{"type":"relation","id":133345,'
    with path.open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
        if hashlib.sha256(data).hexdigest() != OSM_SHA:
            raise CityError("changed city boundary source")
        start = data.find(marker)
        if start < 0 or data.find(marker, start + 1) >= 0:
            raise CityError("missing or duplicate Baltimore relation")
        text = data[start:start + 65536].decode("utf-8", errors="surrogateescape")
        relation, _ = json.JSONDecoder().raw_decode(text)
    tags = relation["tags"]
    if (tags["name"], tags["boundary"], tags["admin_level"], tags["type"]) != (
            "Baltimore", "administrative", "6", "boundary"):
        raise CityError("wrong Baltimore administrative relation")
    lines = []
    for member in relation["members"]:
        if (member["type"], member["role"]) == ("node", "label"):
            continue
        if (member["type"], member["role"]) != ("way", "outer"):
            raise CityError("unsupported boundary member")
        lines.append([(p["lon"], p["lat"]) for p in member["geometry"]])
    ring = shapely.line_merge(shapely.MultiLineString(lines))
    if ring.geom_type != "LineString" or not shapely.is_ring(ring):
        raise CityError("incomplete Baltimore boundary")
    project = Transformer.from_crs(4326, 6347, always_xy=True)
    polygon = shapely.transform(shapely.Polygon(ring), project.transform, interleaved=False)
    if not polygon.is_valid or polygon.area <= 0:
        raise CityError("invalid Baltimore boundary")
    return polygon


def check_budget(cfg, active):
    limit = min(4.5, rss_budget_gb(cfg))
    for c in active:
        if est_rss_gb(cfg, c["n_box"]) > limit:
            raise CityError(f"{c['name']} exceeds city RSS budget")


def planning_inputs(cfg, region, root):
    """The only registered grid, regenerated from both pinned DATA-3 inputs."""
    import shapely
    if region["inputs"]["osm"]["sha256"] != OSM_SHA or region["crs_epsg"] != 6347:
        raise CityError("boundary differs from city OSM or CRS")
    polygon = _boundary(Path(root) / OSM)
    path = Path(root) / DENSITY
    if chunks.sha256_file(path) != DENSITY_SHA:
        raise CityError("changed DATA-3 density")
    density = DensityGrid.from_file(path, cfg["density_reference_buildings_per_km2"])
    if chunks.sha256_file(path) != DENSITY_SHA:
        raise CityError("density changed while planning")
    info = dict(density=dict(path=DENSITY, sha256=DENSITY_SHA),
                boundary=dict(path=OSM, sha256=OSM_SHA, relation=133345, epsg=6347,
                              polygon_sha256=manifest.digest(shapely.get_coordinates(polygon).tolist())))
    return plan_cores(cfg, region, density), polygon, info


def _outside(c, polygon):
    import shapely
    return polygon.disjoint(shapely.box(*(v / 1000 for v in c["box_mm"])))


def _window(ds, box, scale):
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
        data[(data == ds.nodata) | (data < -100) | (data > 1000)] = np.nan
        return data
    if np.isinf(data).any():
        raise CityError("invalid lidar return")
    return data


def _hydrography(path, region):
    """One parent parse. Keep conservative bounds even for line piers and tagged nodes."""
    import tempfile
    from ...real import shore_surface, sources_no

    subset, bounds = [], []
    for elem in json.loads(path.read_bytes())["elements"]:
        tags = elem.get("tags") or {}
        pier = tags.get("man_made") == "pier"
        if pier or "highway" in tags or "building" in tags:
            b = chunks._elem_bounds(elem)
            if b is None:
                raise CityError("unlocated highway, building or pier evidence")
            bounds.append(b)
        if pier or tags.get("natural") in ("water", "coastline"):
            subset.append(elem)
    bb = [v / 1000 for v in region["bbox_mm"]]
    epsg = region["crs_epsg"]
    with tempfile.TemporaryDirectory(prefix="city-water-") as tmp:
        cut = Path(tmp) / "water.json"
        cut.write_text(json.dumps(dict(elements=subset)))
        osm, _ = sources_no.load_osm(SimpleNamespace(name="osm", path=cut), bb, epsg)
        piers = shore_surface.osm_piers(cut, bb, epsg)
    return osm, {k: g for k, g, _, _ in piers if g is not None}, np.asarray(bounds).reshape(-1, 4)


def _usable(dem, box, water, piers, obs, origin, params):
    """The base terrain needs raw samples. The shore rebuild also needs corrected samples."""
    from ...real import sources, shore_surface as ss

    if water.is_empty and piers.is_empty:
        return True
    dtm = sources.DTM(dem, box[0], box[3], 1, 0)
    band = ss.param(params, "shore_band_mm") / 1000
    masked, _ = ss.corrected_dtm(dtm, water, piers, None, band)
    if np.isfinite(masked.z).any():
        return True
    # Only observations can now restore a usable cell. Reindex to this DEM window.
    x, y = origin
    dc, dr = int(box[0] - x), int(y - box[3])

    def local(cells):
        return [[i-dc, j-dr, z, kind] for i, j, z, kind in cells
                if dc <= i < dc + dem.shape[1] and dr <= j < dr + dem.shape[0]]

    sub = dict(grid=ss.grid_record(dtm), band=dict(cells=local(obs["band"]["cells"])),
               piers=[dict(p, cells=local(p["cells"])) for p in obs["piers"] if p.get("accepted")])
    restored, _ = ss.corrected_dtm(dtm, water, piers, sub, band)
    return bool(np.isfinite(restored.z).any())


def _terrain_evidence(region, root, snapped, polygon, margin):
    """Run the chunk readers on the two approved extents, before any job exists."""
    import tempfile
    import shapely
    from ..diskbudget import DiskBudget, MIN_JOB
    from ...real import sources, sources_no, shore_surface as ss

    candidates = [c for c in snapped if TERRAIN_BOXES.get(c["name"]) == tuple(c["box_mm"])
                  and polygon.intersection(shapely.box(*(v / 1000 for v in c["box_mm"]))).area > 0]
    if not candidates:
        return {}
    params, epsg = region["params"], region["crs_epsg"]
    if not ss.enabled(params):
        raise CityError("no_terrain requires shore correction")
    result = {}
    with tempfile.TemporaryDirectory(prefix="city-terrain-") as tmp:
        # Private, fresh cuts. Never reuse an unauthenticated precut cache.
        budget = DiskBudget(tmp)
        budget.check(MIN_JOB)
        cuts = chunks.osm_precrop(region, candidates, root, Path(tmp) / "osm", margin, budget=budget)
        for c in candidates:
            budget.check(MIN_JOB)
            name = c["name"]
            crop, _ = chunks.chunk_region(region, c, root, tmp, chunks.load_osm_doc(cuts[name]))
            chunks.verify_crops(region, c, crop, root)
            bbox = [v / 1000 for v in c["box_mm"]]
            box = shapely.box(*bbox)
            inputs = {k: SimpleNamespace(name=k, path=root / v["path"]) for k, v in crop["inputs"].items()}
            dtm = sources.load_dtm(inputs["dtm"], bbox, crop["inputs"]["dtm"]["declaration"].get("file_crs_epsg", epsg))
            osm, _ = sources_no.load_osm(inputs["osm"], bbox, epsg)
            sea, votes, coast = sources_no.sea_polygon_ways(osm["coastline"], bbox)
            obs = ss.load_obs(inputs["shore_obs"])
            if obs["region"] != crop["name"]:
                raise CityError(f"{name}: wrong shore observation region")
            piers = {k: g for k, g, _, _ in ss.osm_piers(inputs["osm"].path, bbox, epsg) if g is not None}
            accepted = sorted(p["key"] for p in obs["piers"] if p.get("accepted"))
            if set(accepted) - piers.keys():
                raise CityError(f"{name}: missing accepted pier")
            decks = shapely.union_all([piers[k] for k in accepted]) if accepted else shapely.Polygon()
            if not decks.is_empty:
                sea = sea.difference(decks)
            water = ss.water_geometry(sea, [w.geom for w in osm["water"]], decks)
            corrected, stats = ss.corrected_dtm(dtm, water, decks, obs, ss.param(params, "shore_band_mm") / 1000)
            features = {kind: [r.key for r in osm[kind]] for kind in ("building", "highway", "water")}
            features.update(coastline=coast, pier=sorted(piers))
            result[name] = dict(box_mm=c["box_mm"], city_area_m2=polygon.intersection(box).area,
                                dem_cells=int(np.isfinite(dtm.z).sum()), usable_cells=int(np.isfinite(corrected.z).sum()),
                                osm=features, water_m2=water.area, votes=votes, accepted_piers=accepted,
                                correction=stats, crops={k: v["sha256"] for k, v in crop["inputs"].items()})
    return result


def partition(region, root, snapped, obs, polygon, *, margin=500):
    """Classify entire snapped boxes before scheduling. No worker failures are exclusions."""
    import rasterio
    import shapely
    from ...real import sources_no, shore_surface

    chunks.check_unique(snapped)
    measured = _terrain_evidence(region, Path(root), snapped, polygon, margin)
    no_terrain, terrain_proof = [], {}
    paths = {k: Path(root) / v["path"] for k, v in region["inputs"].items()}
    osm, piers, bounds = _hydrography(paths["osm"], region)
    accepted = {p["key"] for p in obs["piers"] if p.get("accepted")}
    water_tree = shapely.STRtree([r.geom for r in osm["water"]])
    coast_tree = shapely.STRtree([r.geom for r in osm["coastline"]])
    x0, _, _, y1 = region["bbox_mm"]
    cells = [obs["band"]["cells"]] + [p.get("cells", []) for p in obs["piers"]]
    xy = np.array([(x0 + c[0]*1000 + 500, y1 - c[1]*1000 - 500)
                   for group in cells for c in group], np.int64).reshape(-1, 2)
    active, outside, absent, water_only, conflicts, proof = [], [], [], [], [], {}
    with rasterio.open(paths["dtm"]) as dem, rasterio.open(paths["lidar_surface"]) as lidar:
        for c in snapped:
            if _outside(c, polygon):
                outside.append(c)
                continue
            mm, name = c["box_mm"], c["name"]
            b = [v / 1000 for v in mm]
            box = shapely.box(*b)
            raw = _window(dem, mm, 1)
            valid = int(np.isfinite(raw).sum())
            coast = [osm["coastline"][i] for i in sorted(coast_tree.query(box, predicate="intersects"))]
            sea, _ = sources_no.sea_polygon(coast, b)
            lakes = [osm["water"][i] for i in sorted(water_tree.query(box, predicate="intersects"))]
            decks = {k: g.intersection(box) for k, g in piers.items() if g.intersects(box)}
            pu = shapely.union_all([g for k, g in decks.items() if k in accepted and g.area > 0])
            water = shore_surface.water_geometry(sea, [r.geom.intersection(box) for r in lakes], pu)
            full = polygon.covers(box) and water.covers(box)
            if (full or not valid) and not coast and not decks and not chunks.in_core(mm, xy).any():
                # Includes unsupported tagged elements. An ambiguous intersection vetoes exclusion.
                l, d, r, u = chunks._lonlat_box(region, mm, 0)
                west, south, east, north = bounds.T
                if not ((east >= l) & (west <= r) & (north >= d) & (south <= u)).any():
                    samples = int(np.isfinite(_window(lidar, mm, 2)).sum())
                    if full:
                        water_only.append(c)
                        proof[name] = dict(inside_city=True, area_m2=box.area, uncovered_m2=box.difference(water).area,
                                           osm_water=[w.key for w in lakes], highway=0, building=0, pier=0, shore=0,
                                           dem_cells=valid, lidar_samples=samples)
                        continue
                    if not lakes and not samples:
                        absent.append(c)
                        continue
            if name in measured:
                evidence = measured[name]
                if evidence["dem_cells"] != valid:
                    raise CityError(f"{name}: inconsistent terrain crop")
                if evidence["usable_cells"] == 0:
                    no_terrain.append(c)
                    terrain_proof[name] = evidence
                    continue
            active.append(c)
            if not valid or (name not in measured and not _usable(
                    raw, b, water, pu, obs, (x0/1000, y1/1000), region.get("params", {}))):
                conflicts.append(name)
    if not active:
        raise CityError("entire city would be empty")
    return dict(schema=SCHEMA, active=active, void=absent, outside_city=outside, water_only=water_only,
                water_proof=proof, no_terrain=no_terrain, no_terrain_proof=terrain_proof,
                active_without_dem=conflicts)


def check_release(region):
    from ... import city_release
    inputs = region["inputs"]
    if ({k: v.get("kind") for k, v in inputs.items()} != city_release.INPUTS
            or not city_release.declared(region["name"], region["profile"], region["params"], inputs)):
        raise CityError("invalid city vegetation declaration")


def _registered(cfg, region_path, root, *, building):
    """Reopen the reviewed plan. The digest in each parent record binds the entire view."""
    path = Path(region_path)
    raw = path.read_bytes()
    region = manifest.loads(raw)
    if "city3" not in region:
        if region.get("name") == "baltimore_city":
            raise CityError("prepare the CITY-2 receipt with tools/city_register.py first")
        return None
    if any(spec.get("kind") == "ops" for spec in region["inputs"].values()):
        raise CityError("city-build refuses ops inputs until edit projection across chunks is supported")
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
    check_release(region)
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
    rows = plan["active"] + plan["void"] + plan["outside_city"] + plan["water_only"] + plan["no_terrain"]
    chunks.check_unique(rows)
    grid, polygon, info = planning_inputs(cfg, region, root)
    outside = {c["name"] for c in plan["outside_city"]}
    import shapely
    terrain = plan["no_terrain_proof"]
    if set(terrain) != {c["name"] for c in plan["no_terrain"]}:
        raise CityError("missing or extra no_terrain proof")
    for c in plan["no_terrain"]:
        name = c["name"]
        proof = terrain[name]
        box = shapely.box(*(v / 1000 for v in c["box_mm"]))
        if (TERRAIN_BOXES.get(name) != tuple(c["box_mm"]) or proof["box_mm"] != c["box_mm"]
                or polygon.intersection(box).area <= 0 or proof["usable_cells"] != 0
                or set(proof["osm"]) != {"building", "highway", "water", "coastline", "pier"}):
            raise CityError(f"{name}: invalid no_terrain proof")
    check_budget(cfg, plan["active"])
    if (plan["schema"] != SCHEMA or not plan["active"] or cfg["frame_box_mm"] != region["bbox_mm"]
            or any(cfg[k] != region[k] for k in ("name", "crs_epsg", "vertical_epsg"))
            or cfg["osm_margin_m"] != binding["margin"]
            or binding["grid"] != manifest.digest(grid)
            or plan["sources"] != info
            or set(plan["water_proof"]) != {c["name"] for c in plan["water_only"]}
            or any(_outside(c, polygon) != (c["name"] in outside) for c in rows)
            or {c["name"]: (c["core"], c["n_box"]) for c in grid} !=
               {c["name"]: (c["core"], c["n_box"]) for c in rows}):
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
    if plan["active_without_dem"]:
        # Both terrain passes require at least one sample.
        raise CityError("active city boxes have no valid DEM cells: " + ", ".join(plan["active_without_dem"]))
    active = plan["active"]
    estimates = [dict(c) for c in active]
    estimate(cfg, estimates)
    policy = {k: cfg[k] for k in ("mem_job_mb", "mem_reserve_mb", "mem_floor_mb", "threads_per_job",
                                   "load_aware", "disk_rate_bytes_s", "osm_margin_m")}
    policy.update(chunks=active, outside_city=plan["outside_city"], snap=False, store=True, lazy=True,
                  signals=True, renice=True, version_lock=True,
                  facade_truth=bool(cfg["flags"]["facade_truth"]),
                  disk_requests={c["name"]: c["disk_bytes"] for c in estimates})
    flags = chunks.chunk_safe_flags(root, stable_seed=bool(cfg["flags"]["stable_seed"]))
    overlay = chunks.dirty_overlay()
    if overlay:
        raise CityError("registered city build needs a clean pinned checkout: uncommitted " + ", ".join(overlay[:5]))
    return chunks.build_run(region_path, 0, 0, cfg["halo_m"], work, root, py, flags,
                            overlay=overlay, workers=int(cfg["workers"]),
                            hold_paths=[str(Path(p).expanduser()) for p in cfg["hold_files"]],
                            max_attempts=int(cfg["max_attempts"]), city=policy)
