"""`ops check --region`: bind an ops layer against the region's SOURCE records without compiling (same Ctx code path as
the compile: merge.Ctx.apply_buildings / patch_veg)."""
from __future__ import annotations

import json
from pathlib import Path

from . import schema as S
from .merge import Ctx


class _Inp:
    def __init__(self, raw, source_id):
        self.raw = raw
        self.digest = "sha256:check"
        self.source_id = source_id


class _Stub:
    pass


def run(doc, raw: bytes, region: dict, data_root: Path, keep=None) -> dict:
    from ..real import sources
    from ..real.sources_no import load_osm
    if region.get("profile") != "generic":
        raise S.OpsError("OPS_PROFILE_UNSUPPORTED", "ops layers need the generic profile (Milestone A)")
    ctx = Ctx(region, _Inp(raw, doc.source_id), "ops")
    spec = region["inputs"]
    osm_name = next((n for n, s in sorted(spec.items()) if s.get("kind") == "osm"), None)
    stub = _Stub()
    inp = sources.open_input(osm_name, spec[osm_name], data_root)
    stub.inputs = {osm_name: inp}                 # TERRAIN-3: the structure survey reads the OSM document itself (merge.apply_terrain)
    stub.osm, _ = load_osm(inp, tuple(v / 1000.0 for v in region["bbox_mm"]), int(region["crs_epsg"]))
    if keep is not None:                  # EDIT-19 5: source records the sealed window does not allow never take part in binding
        stub.osm = {k: [r for r in v if keep(r.key)] if isinstance(v, list) else v for k, v in stub.osm.items()}
    probs = []
    try:
        ctx.apply_buildings(stub)
        ctx.apply_rules(stub, data_root)                    # RULES-1: zone / rule refusals (denied area) are plan-time, same code as the compile
        ctx.apply_terrain(stub, data_root)                  # TERRAIN-1: flag / mode / corridor / structure / budget refusals are plan-time, same code as the compile
    except S.OpsError as e:
        probs += e.problems
    if any(o["op"].startswith("tree.") for o in ctx.doc.ops):
        veg_name = next((n for n, s in sorted(spec.items()) if s.get("kind") == "veg_obs"), None)
        if veg_name is None:
            probs.append({"code": "OPS_NOT_ENABLED", "op": None, "message": "tree ops need a veg_obs input"})
        else:
            vinp = sources.open_input(veg_name, spec[veg_name], data_root)
            try:
                vdoc = json.loads(vinp.path.read_bytes())
                if keep is not None:
                    vdoc = dict(vdoc, trees=[t for t in vdoc.get("trees", []) if keep(t["key"], t.get("x_mm"), t.get("y_mm"))])
                ctx.patch_veg(vdoc)
            except S.OpsError as e:
                probs += [p for p in e.problems if p not in probs]
    fatal = [p for p in probs if not p.get("skip")]
    if fatal:
        raise S.OpsError(fatal[0]["code"], fatal[0]["message"], fatal[0].get("op"), probs)
    out = {"entries": [ctx.entries[k] for k in sorted(ctx.entries)],
           "skipped": [ctx.skipped[k] for k in sorted(ctx.skipped)]}
    if ctx.rules is not None:
        out["rules"] = {"zones": len(ctx.rules.zones), "rules": len(ctx.rules.rules)}
        out["rules"]["blocked_in_zones"] = _blocked_in_zones(ctx.rules, stub.osm.get("building", []))
    return out


def _blocked_in_zones(rules, buildings) -> int:
    """RULES-5 ADVISORY: how many source building footprints whose locator lies inside a zone are part of a connected block (share a wall vertex with another footprint). A zone rule
    that CHANGES such a building is refused when the scene is built (merge.Ctx._isolation_problems, the authority: it uses the level-0 footprints the mesher uses and knows which buildings a
    rule actually changes); `ops check --region` does not build geometry, so it can only count on the raw source footprints (same predicate, `rules.isolation.block_sizes`)."""
    from ..rules import isolation, resolve
    if not rules.rules:
        return 0
    zoned = {z for z in (r["scope"]["zone"] for r in rules.rules)}
    recs = list(buildings)
    sizes = isolation.block_sizes([b.geom for b in recs])
    n = 0
    for b, size in zip(recs, sizes):
        pt = resolve.locator(b.geom.bounds)
        if size > 1 and any(resolve.contains(rules.zones[z]["ring"], pt) for z in zoned):
            n += 1
    return n
