"""Build a BeamNG level package from one released build (DESIGN.md). Writes only under the given output directory,
first into a temporary sibling, then renames (no partial package is ever left as the result).
"""
from __future__ import annotations

import json
import os
import shutil
import zipfile
from collections import defaultdict
from pathlib import Path

import numpy as np

from compiler import product_formats as pf

from . import check as CK
from . import dae as D
from . import facade as FA
from . import furniture as FU
from . import osm_furniture as OF
from . import height_facts as HF
from . import roof_colour as RC
from . import level as LV
from . import lidar_shapes as LS
from . import look as LK
from . import mesh as M
from . import ortho as OR
from . import replace as RP
from . import road as RL
from . import roof_elements as RE
from . import matlib as ML
from . import pavilion as PV
from . import paving as PA
from . import route as RT
from . import street as ST
from . import tree_evidence as TE
from . import tree_policy as TP
from . import trees as TR
from . import waterfront as WF
from . import us_markings as UM
from .release import Release, ReleaseError

ADAPTER_VERSION = "o3e-beamng-adapter@1"
TARGET_GAME = "BeamNG.drive 0.40.6 (0.40.6.0.312033)"
MARKING_LIFT_M = 0.02            # visual-only lift of painted markings above the delivered surface (no z-fighting)
SPAWN_S_M = 6.0                  # spawn this far along the lane path
SPAWN_LIFT_M = 0.5


def _tile_name(tx, ty):
    f = lambda v: f"m{-v}" if v < 0 else str(v)
    return f"t_{f(tx)}_{f(ty)}"


class Collector:
    """Visual triangles grouped by (tile, BeamNG material); collision triangles by (tile, groundType material)."""

    def __init__(self, tile_m):
        self.tile_m = tile_m
        self.visual = defaultdict(list)       # (tx, ty, mat) -> [(Pc, Nc, UVc)]
        self.collision = defaultdict(list)    # (tx, ty, mat) -> [Pc]
        self.mat_info = {}                    # mat -> dict(colour, roughness, metallic, set, repeat, kind)

    def add_visual(self, mat, P, T, N=None, UV=None, repeat=None):
        if not len(T):
            return
        Pc = P[T]
        Nc = M.corner_normals(P, T, N)
        UVc = UV[T] if UV is not None else None
        tiles = M.tile_of(P, T, self.tile_m)
        if UVc is None:
            UVc = M.corner_uvs(P, T, repeat if repeat is not None else self.mat_info[mat]["repeat"])
        for key in np.unique(tiles, axis=0):
            sel = np.all(tiles == key, axis=1)
            self.visual[(int(key[0]), int(key[1]), mat)].append((Pc[sel], Nc[sel], UVc[sel]))

    def add_collision(self, mat, Pc):
        if not len(Pc):
            return
        tiles = np.floor(Pc.mean(axis=1)[:, :2] / self.tile_m).astype(np.int64)
        for key in np.unique(tiles, axis=0):
            sel = np.all(tiles == key, axis=1)
            self.collision[(int(key[0]), int(key[1]), mat)].append(Pc[sel])


def _register(col: Collector, rel: Release, tex: LV.TextureSets, o3e_id: str, up: bool):
    key, set_name = LV.material_key(o3e_id, up)
    name = LV.visual_material_name(key)
    if name not in col.mat_info:
        d = rel.material_defs.get(o3e_id)
        if d is None:
            raise ValueError(f"material {o3e_id} not in materials.json")
        pbr = d["pbr"]
        s = tex.get(set_name)
        rep = s["repeat_m"] if s and s["repeat_m"] else (d["uv_tile_mm"] / 1000.0,) * 2
        col.mat_info[name] = {"colour": [c / 1e6 for c in pbr["base_color_factor_ppm"][:3]],
                              "roughness": pbr["roughness_permille"] / 1000.0,
                              "metallic": pbr["metallic_permille"] / 1000.0, "set": set_name if s else None,
                              "wanted_set": set_name, "repeat": tuple(rep), "o3e_id": o3e_id,
                              "emissive": o3e_id == "o3e.mat.lamp_emissive", "double_sided": False}
    return name


WEDGE_MATERIAL = "o3e.mat.paving_block"     # GROUND-15: the walk material of "paved"


def wedge_ranges(feats):
    """GROUND-15/16 (D1c): {feature_id: (first, count, sig)} of the flare-wedge triangle block of a kerb feature. Attributes wedge_tri_from, _count,
    _sig are all present or all absent; a partial set (or a bad value) raises, it never silently disables the swap."""
    out = {}
    for f in feats:
        try:
            r = pf.wedge_attrs(f.get("attributes", []) or [], None, sig_expected=True)
        except ValueError as e:
            raise ValueError(f"GROUND-16: {f['feature_id']}: {e}") from None
        if r is not None:
            out[f["feature_id"]] = r
    return out


def check_wedge(vm, feat, frame, rng):
    """GROUND-16: fail-closed proof that the triangles the build is about to paint in the walk material ARE the compiled wedge block.
    (1) the glb triangle indices equal the authoritative feature record's; (2) the glb vertices equal the record's quanta in the frame (float32
    export, <= 1 mm); (3) the CRC32 of the record's block [first, first+count) in ECEF quanta (pf.wedge_signature) equals the compiled
    wedge_tri_sig, so a shuffled/shifted/substituted block (same length, still vertical) is rejected."""
    fid = vm["feature_id"]
    w0, wn, sig = rng
    q, Tf = np.asarray(feat["positions_q"], np.int64).reshape(-1, 3), np.asarray(feat["triangles"], np.int64).reshape(-1, 3)
    if w0 < 0 or wn <= 0 or w0 + wn > len(Tf):
        raise ValueError(f"GROUND-15: {fid}: wedge range {rng[:2]} outside the {len(Tf)} triangles")
    if vm["T"].shape != Tf.shape or not np.array_equal(vm["T"], Tf):
        raise ValueError(f"GROUND-16: {fid}: the visual triangles differ from the feature record")
    if vm["P"].shape != q.shape or not np.allclose(vm["P"], frame.ecef_q_to_local(q), rtol=0, atol=2e-3):
        raise ValueError(f"GROUND-16: {fid}: the visual vertices differ from the feature record")
    if pf.wedge_signature(q, Tf[w0:w0 + wn]) != sig:
        raise ValueError(f"GROUND-16: {fid}: wedge block signature mismatch (the triangle order or content changed since compile)")


def split_wedge(P, T, rng, fid=""):
    """-> (ordinary triangles, wedge triangles). Fail-closed: the range (first, count[, sig]) must lie inside the feature and every triangle in it must
    be a wall (|nz| < 0.1); the signature itself is proven by check_wedge."""
    w0, wn = rng[0], rng[1]
    if wn <= 0 or w0 < 0 or w0 + wn > len(T):
        raise ValueError(f"GROUND-15: {fid}: wedge range {tuple(rng[:2])} outside the {len(T)} triangles")
    fn, _ = M.face_normals(P, T)
    if not bool(np.all(np.abs(fn[w0:w0 + wn, 2]) < 0.1)):
        raise ValueError(f"GROUND-15: {fid}: a wedge-range triangle is not vertical (triangle order changed between emit and build)")
    return np.concatenate([T[:w0], T[w0 + wn:]]), T[w0:w0 + wn]


def _add_feature_visual(col, rel, tex, o3e_id, P, T, N, rl=None, fid=None, cls=None, wedge=None, rc=None):
    if wedge is not None:
        T, Tw = split_wedge(P, T, wedge, fid)
        _add_feature_visual(col, rel, tex, WEDGE_MATERIAL, P, Tw, N, rl, fid, cls)     # walk material, no kerb look (visual only)
        if not len(T):
            return
    fn, _ = M.face_normals(P, T)
    up = fn[:, 2] >= LV.ROOF_NZ
    for flag in (False, True):
        sel = up == flag
        if not sel.any():
            continue
        # FELLS-2 (--road-look): the drawn surface of walk/cycle ways and unclassified ground (a swap, no copy)
        if rl is not None and flag:
            parts = rl.surface_parts(fid, cls, o3e_id, P, T[sel], N)
        elif rl is not None and cls == "kerb" and o3e_id != "o3e.mat.paving_block":   # GROUND-11: flared-ramp returned walls (material paved) keep the walk material
            # FELLS-7: released curb walls get the stepped-kerb look (swap)
            parts = rl.wall_parts(fid, cls, P, T[sel], N)
        else:
            parts = [(None, P, T[sel], N, None)]
        for d, Pp, Tp, Np, UV in parts:
            rep_uv = None
            if d is None:
                name = _register(col, rel, tex, o3e_id, flag)
                orig = col.mat_info[name]                 # the UVs below are always those of the ORIGINAL material
                if rc is not None and flag and cls == "building" and rc.has(fid):     # CV-9: the roof colour fact (flat colour swap)
                    name, rep_uv = rc.name(fid), orig["repeat"]
                    col.mat_info.setdefault(name, {**rc.info(name), "set": None, "wanted_set": None, "repeat": orig["repeat"],
                                                   "o3e_id": RC.O3E_ID, "emissive": False, "double_sided": False})
                    rc.mark(fid, "flat", len(Tp))
                # ROAD-1 (--road-look): paving laid along its kerb; None = the world-axis UVs as before
                UV = rl.paving_uv(fid, orig, Pp, Tp) if rl is not None and flag else None
            elif d[0] == "palette":
                name = _register(col, rel, tex, d[1], flag)
            else:
                name = rl.look_material(d[1])
                col.mat_info[name] = rl.material_info(name)
            col.add_visual(name, Pp, Tp, Np, UV, rep_uv)


def _ribbon(run, width):
    d = np.diff(run[:, :2], axis=0)
    d = d / np.maximum(np.linalg.norm(d, axis=1)[:, None], 1e-12)
    t = np.vstack([d[:1], d[:-1] + d[1:], d[-1:]])
    t = t / np.maximum(np.linalg.norm(t, axis=1)[:, None], 1e-12)
    left = np.stack([-t[:, 1], t[:, 0], np.zeros(len(t))], axis=1) * (width / 2.0)
    base = run + np.array([0.0, 0.0, MARKING_LIFT_M])
    P = np.concatenate([base + left, base - left])                   # L_i then R_i
    n = len(run)
    i = np.arange(n - 1)
    T = np.concatenate([np.stack([i, n + i, i + 1], axis=1), np.stack([n + i, n + i + 1, i + 1], axis=1)])
    return P, T


def paint_visual(col, rel, tex, vm, T, wedges, fmap, rl=None, rc=None):
    """The ONE visual dispatch of a released mesh (GROUND-16): a feature with a wedge range is verified (check_wedge) and painted with its wedge
    block in the walk material; T must be the released triangle array unchanged (a rewrite before the swap is an error, also same-length ones)."""
    wr = wedges.get(vm["feature_id"])
    if wr is not None:
        if T is not vm["T"] and not (T.shape == vm["T"].shape and np.array_equal(T, vm["T"])):
            raise ValueError(f"GROUND-15: {vm['feature_id']}: triangles were rewritten before the wedge swap")
        check_wedge(vm, fmap[vm["feature_id"]], rel.frame, wr)
    if rl is None:
        _add_feature_visual(col, rel, tex, vm["material"], vm["P"], T, vm["N"], wedge=wr,
                            **({"fid": vm["feature_id"], "cls": vm["class"], "rc": rc} if rc is not None else {}))
    else:
        _add_feature_visual(col, rel, tex, vm["material"], vm["P"], T, vm["N"], rl, vm["feature_id"], vm["class"], wedge=wr, rc=rc)


def build(rel_dir, out_dir, route_file, materials_root=None, replacements_index=None,
          level="o3e_rotterdam_demo2", tile_m=M.TILE_M, write_zip=True, log=print, ortho_root=None, ortho_ground=True,
          trees=False, street=None, facades=None, furniture=None, facade_observations=None,
          facade_obs_open_only=False, building_shapes=None, building_shapes_sha256=None, daylight=False,
          road_look=None, facade_scale=False, drop_trees=None, tree_evidence=None, waterfront=None,
          roof_elements=None, material_library=None, facade_order=False, pavilion_order=None,
          pavilion_facts=None, plaza_paving=None, height_facts=None,
          height_facts_sha256=None, roof_colour_facts=None, roof_colour_facts_sha256=None,
          roof_colour_denylist=None, roof_colour_denylist_sha256=None, us_markings=None, osm_furniture=None, tree_policy=None,
          brick_tint_bounds=False, require_bound_shapes=False, us_markings_surface_gate=False,
          facade_stable_seed=False) -> dict:
    if not CK.LEVEL_ID_RE.match(level or ""):          # FELLS-8: the ONE level id names zip, folder and every path
        raise ValueError(f"level id {level!r} is not of the form [a-z0-9][a-z0-9_]*")
    if us_markings_surface_gate and us_markings is None:
        raise ValueError("--us-markings-surface-gate needs --us-markings")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rel = Release(rel_dir)
    rc = None
    if roof_colour_facts is not None:               # CV-9 (DESIGN.md research/places/cv9): opt-in pinned roof colour facts
        if not facades:
            raise ValueError("--roof-colour-facts needs --facades (steep roofs are drawn by the facade path)")
        # read against the compiled release itself (before any shell or height rewrite): the facts' footprint digest is of that
        rc = RC.load(roof_colour_facts, roof_colour_facts_sha256, rel, roof_colour_denylist, roof_colour_denylist_sha256)
    elif roof_colour_facts_sha256 is not None or roof_colour_denylist is not None or roof_colour_denylist_sha256 is not None:
        raise ValueError("--roof-colour-facts-sha256 / --roof-colour-denylist(-sha256) need --roof-colour-facts")
    # DESIGN.md 17: lidar-corrected building shells replace listed buildings, visual AND collision, for every reader
    # below; without the flag `rel` is the Release itself
    rel = LS.apply(rel, building_shapes, building_shapes_sha256, require_bound_shapes)
    if height_facts is not None and not facades:   # HGT-1: the facade report is the fact credit path (ATTR-4)
        raise ValueError("--height-facts needs --facades")
    # DESIGN_HGT1.md: height facts re-extrude released boxes (visual AND collision) for every reader below
    rel = HF.apply(rel, height_facts, height_facts_sha256, facade_obs_open_only, log)
    log(f"release {rel.dir.name[:12]} frame {rel.frame_digest[:20]}")
    feats = rel.features()
    spec = RT.load_spec(route_file)
    rt = RT.resolve(spec, RT.centerlines(feats["features"], rel.frame))
    log(f"route {spec['level_route_id']}: {rt['s'][-1]:.1f} m, {len(rt['segments'])} segments")
    # FELLS-1 (DESIGN_FELLS1.md): released trees left out, visual AND collision; empty set without the option
    if tree_policy and drop_trees:                 # TREE-1 (DESIGN_TREE1.md): one admission authority per build
        raise ValueError("--tree-policy and --drop-trees are exclusive")
    if tree_evidence and not (drop_trees or tree_policy):
        raise ValueError("--tree-evidence needs --drop-trees unconfirmed")
    dropped = TE.dropped_trees(rel, drop_trees, tree_evidence) if drop_trees else None
    if tree_policy:
        dropped = TP.dropped_trees(rel, tree_policy, tree_evidence, rt["lane"], CK.CLEAR_HALF_W_M)
    tex = LV.TextureSets(materials_root)
    tex0 = tex                                     # base repeats (ROAD-1 gutter grain matches the road's base tile)
    if daylight:                                   # DESIGN.md 18: macro ground sets report their enlarged repeat
        tex = LK.Textures(tex)
    groups = RP.load_index(replacements_index, rel.frame_digest) if replacements_index else []
    repl = {f for fids, _ in groups for f in fids}
    unknown = repl - {f["feature_id"] for f in feats["features"]}
    if unknown:
        raise ReleaseError(f"replacement index names features the release lacks: {sorted(unknown)[:5]}")
    if building_shapes is not None and repl & set(rel.shapes):
        raise ReleaseError(f"buildings both replaced and lidar-corrected: {sorted(repl & set(rel.shapes))[:5]}")
    col = Collector(tile_m)
    report = {"adapter": ADAPTER_VERSION, "target": TARGET_GAME, "release": rel.dir.name, "frame": rel.frame_digest,
              "level": level, "tile_m": tile_m, "texture_problems": tex.problems, "replaced_features": sorted(repl)}
    if building_shapes is not None:
        report["building_shapes"] = {"file": Path(building_shapes).name, "sha256": building_shapes_sha256,
                                     "corrected": sorted(rel.shapes),
                                     "label": "OBSERVED lidar heights, INFERRED terrace shape (DESIGN.md 17)"}
        if rel.binding.get("version") == LS.VERSION_BOUND:       # ACC-8: older files keep their report bytes
            report["building_shapes"]["binding"] = rel.binding
    if height_facts is not None:
        report["height_facts"] = {k: v for k, v in rel.height_report.items() if k != "facts"}
    drape = OR.Drape(rel, ortho_root, tile_m, rt["lane"], LV.ROOF_NZ, log, ortho_ground) if ortho_root else None   # DESIGN.md 12
    sd = ST.Street(rel, street, rt["lane"], rt["s"], log) if street else None                        # DESIGN.md 14
    if facade_observations and not facades:
        raise ValueError("--facade-observations needs --facades")
    if facade_scale and not facades:
        raise ValueError("--facade-scale needs --facades")
    if material_library and not facades:
        raise ValueError("--material-library needs --facades")
    if facade_order and not facade_scale:
        raise ValueError("--facade-order needs --facade-scale")
    if brick_tint_bounds and not material_library:                                    # COLOR-2
        raise ValueError("--brick-tint-bounds needs --material-library")
    if facade_stable_seed and not facades:                                            # WEB-3
        raise ValueError("--facade-stable-seed needs --facades")
    lib = ML.MaterialLibrary(material_library, log, ML.TINT_BOUNDS if brick_tint_bounds else None) \
        if material_library else None                                                 # DESIGN_TEX1.md
    fac = FA.Facades(rel, feats["features"], tex, rt["lane"], rt["s"], facades, LV.ROOF_NZ, log,
                     observations=facade_observations, open_only=facade_obs_open_only,
                     scale=facade_scale, **({"matlib": lib} if lib is not None else {}),
                     **({"order": True} if facade_order else {}), **({"roof_colour": rc} if rc is not None else {}),
                     **({"stable_seed": True} if facade_stable_seed else {})) \
        if facades else None                                                                          # DESIGN.md 15
    fu = FU.Furniture(rel, furniture, rt["lane"], rt["s"], log) if furniture else None            # DESIGN.md 16
    ofu = OF.OsmFurniture(rel, osm_furniture, rt["lane"], rt["s"], log) if osm_furniture else None  # DESIGN_FURN1.md
    wf = WF.Waterfront(rel, waterfront, rt["lane"], rt["s"], log) if waterfront else None     # DESIGN_FELLS5.md
    if wf is not None and wf.has_surfaces and not road_look:
        raise ValueError("--waterfront surfaces need --road-look (road.py owns the drawn surface)")
    rl_kw = {"overrides": wf.surface_overrides()} if wf is not None else {}
    if plaza_paving is not None:                   # PAV-1 (DESIGN_PAV1.md 3.3): paving evidence -> road.py overrides
        if not road_look:
            raise ValueError("--plaza-paving needs --road-look (road.py owns the drawn surface)")
        pav_ev = PA.Paving(rel, plaza_paving, log)
        rl_kw = {"overrides": pav_ev.overrides(rl_kw.get("overrides"))}
    rl = RL.RoadLook(rel, tex0, rt["lane"], rel.instance_feature_ids() | set(repl), road_look, daylight, log,
                     **rl_kw) if road_look else None                                                 # DESIGN.md 21

    pav = None
    if pavilion_facts is not None and pavilion_order is None:
        raise ValueError("--pavilion-facts needs --pavilion-order")
    if pavilion_order is not None:                 # PAV-1 (DESIGN_PAV1.md 3.2): the one owner of pavilion buildings
        if not facade_order:
            raise ValueError("--pavilion-order needs --facade-order")
        if roof_elements is None or roof_elements == "prior":
            raise ValueError("--pavilion-order needs --roof-elements with an observation file")
        if replacements_index:
            raise ValueError("--pavilion-order cannot be combined with photo-mesh replacements")
        pav = PV.Pavilions(rel, pavilion_order, feats["features"], pavilion_facts, building_shapes_sha256, log)

    # ---- visual ------------------------------------------------------------------------------------------------------
    skip = rel.instance_feature_ids() | set(repl)
    n_vis = 0
    wedges = wedge_ranges(feats["features"])
    fmap = {f["feature_id"]: f for f in feats["features"]} if wedges else {}
    for vm in rel.visual_meshes(skip):
        if pav is not None and vm["feature_id"] in pav.fids:
            continue                                # PAV-1: drawn whole by the pavilion owner (collision as released)
        T = drape.take(vm) if drape else vm["T"]
        if fac is not None and vm["class"] == "building":
            T = fac.take(vm, T)                     # walls -> generated facade; roofs stay on this path
        if wf is not None and wf.takes_water(vm["class"]):
            wf.add_water(col, vm["P"], T, vm["N"])  # FELLS-5: harbour water look (visual only, a swap)
            n_vis += 1
            continue
        paint_visual(col, rel, tex, vm, T, wedges, fmap, rl, rc)
        n_vis += 1
    if rl is not None:
        rl.surfaces_report()
        rl.walls_report()
    if fac is not None:                            # DESIGN.md 15: INVENTED facades, released walls and roofs
        report["facades"] = fac.generate()
        HF.credit(report["facades"], rel)          # HGT-1: applied height facts, credited as observed facts
        if lib is not None:                        # TEX-1: what the library chose, and on what evidence
            report["facades"]["material_library"] = lib.report()
        for name, (P, T, N, UV) in fac.out.arrays():
            mi = fac.material_info(name)
            col.mat_info[name] = {"colour": list(mi["colour"]), "roughness": mi["roughness"],
                                  "metallic": mi["metallic"], "set": mi.get("set"), "wanted_set": mi.get("set"),
                                  "repeat": tuple(mi.get("repeat", (1.0, 1.0))), "o3e_id": "procedural.facade",
                                  "emissive": False, "double_sided": False, "facade": not mi.get("set")}
            col.add_visual(name, P, T, N, UV)
        gen = set(report["facades"]["buildings"])
        report["walls_rung"] = {f["feature_id"]: ("photo_mesh" if f["feature_id"] in repl else
                                                  "generated" if f["feature_id"] in gen else "released_flat")
                                for f in feats["features"] if f["class"] == "building"}
        if pav is not None:
            report["walls_rung"].update({f: "pavilion" for f in sorted(pav.fids)})
        cnt = {}
        for v in report["walls_rung"].values():
            cnt[v] = cnt.get(v, 0) + 1
        report["facades"]["rungs"] = dict(sorted(cnt.items()))
        log(f"facades: {report['facades']['summary']} rungs {report['facades']['rungs']}")
    if rc is not None:                             # CV-9: what the roof colour facts changed (steep roofs were counted by facade.py)
        report["roof_colour"] = rc.finish(len(set(rc.colours) & pav.fids) if pav is not None else 0)
        log(f"roof colour facts: {report['roof_colour']['applied']}")
    made_trees = set()
    added_visual = []                              # corner triangles of option-added geometry that has no collision
    if roof_elements is not None:                  # DESIGN_ROOF1.md: the one roof-element owner (visual only, R5)
        roof = RE.RoofElements(rel, None if roof_elements == "prior" else roof_elements, feats["features"],
                               fac.layouts if fac is not None else None, building_shapes_sha256, log,
                               **({"skip": pav.fids} if pav is not None else {}))
        report["roof_elements"] = roof.build()
        for name, P, T in roof.arrays():
            col.mat_info[name] = roof.material_info(name)
            col.add_visual(name, P, T)
            added_visual.append(P[T])
    if pav is not None:                            # PAV-1: pavilion geometry (visual only, obstruction-checked)
        report["pavilions"] = pav.build()
        for name, P, T, N in pav.arrays():
            col.mat_info[name] = pav.material_info(name)
            col.add_visual(name, P, T, N)
            added_visual.append(P[T])
    if plaza_paving is not None:
        report["plaza_paving"] = pav_ev.report
    if sd:                                         # DESIGN.md 14: photo-observed pollards, INVENTED framework
        wood, leaves = [], []
        for fid, m in sd.pollard_meshes(leaves=trees):
            made_trees.add(fid)
            wood.append(m["wood"])
            if m["leaves"] is not None:
                leaves.append(m["leaves"])
        sd.report.setdefault("pollards", {})["drawn"] = len(made_trees)
        if wood:
            m = ST._merge(wood)
            col.add_visual(_register(col, rel, tex, "o3e.mat.bark", False), *m)
            added_visual.append(m[0][m[1]])
    if trees:                                      # DESIGN.md 13: invented appearance, released placement/size/class
        maker = TR.TreeMaker()
        col.mat_info[TR.LEAF_MATERIAL] = {"colour": [0.12, 0.2, 0.06], "roughness": 0.8, "metallic": 0.0,
                                          "set": None, "wanted_set": None, "repeat": (1.0, 1.0),
                                          "o3e_id": "procedural.tree_leaves", "emissive": False,
                                          "double_sided": False, "trees": True}
        acc = {"wood": [], "leaves": []}
        for fid, parts in TR.tree_meshes(rel, maker, skip=made_trees | (dropped["ids"] if dropped else set())):
            made_trees.add(fid)
            for k in acc:
                acc[k].append(parts[k])
        for k in ("wood", "leaves"):
            if acc[k]:
                name = _register(col, rel, tex, "o3e.mat.bark", False) if k == "wood" else TR.LEAF_MATERIAL
                o = np.cumsum([0] + [len(a[0]) for a in acc[k]])[:-1]
                P, T = np.concatenate([a[0] for a in acc[k]]), np.concatenate([a[1] + oo for a, oo in zip(acc[k], o)])
                col.add_visual(name, P, T, np.concatenate([a[2] for a in acc[k]]),
                               np.concatenate([a[3] for a in acc[k]]))
                added_visual.append(P[T])
        if sd and leaves:
            m = ST._merge(leaves)
            col.add_visual(TR.LEAF_MATERIAL, *m)
            added_visual.append(m[0][m[1]])
        report["trees"] = dict(maker.stats, style=TR.STYLE_VERSION, appearance="INVENTED (procedural); position, "
                               "yaw, height, crown radii and crown class from the release")
        log(f"trees: {maker.stats}")
    if tree_policy:                                # TREE-1: admitted trees get PROCEDURAL leaf-on crowns
        report["tree_policy_look"] = TP.draw(col, rel, dropped["admitted"], made_trees, added_visual,
                                             _register(col, rel, tex, "o3e.mat.bark", False))
        report["tree_policy_admitted"] = dict(sorted(dropped["admitted"].items()))
    n_inst = 0
    for im in rel.instance_meshes():
        if im["feature_id"] in made_trees or (dropped and im["feature_id"] in dropped["ids"]):
            continue
        _add_feature_visual(col, rel, tex, im["material"], im["P"], im["T"], im["N"])
        n_inst += 1
    n_mark = 0
    for mid, colour, width, run in rel.marking_runs():
        name = f"o3e_v_marking_{colour if colour in LV.MARKING_COLOURS else 'white'}"
        if name not in col.mat_info:
            col.mat_info[name] = {"colour": list(LV.MARKING_COLOURS.get(colour, LV.MARKING_COLOURS["white"])),
                                  "roughness": 0.6, "metallic": 0.0, "set": None, "wanted_set": None,
                                  "repeat": (1.0, 1.0), "o3e_id": "o3e.mat.road_marking", "emissive": False,
                                  "double_sided": False}
        P, T = _ribbon(run, width)
        col.add_visual(name, P, T, np.tile([0.0, 0.0, 1.0], (len(P), 1)))
        n_mark += 1
    if rl is not None:                             # DESIGN.md 21: released lane-arrow symbols (dropped before)
        for colour, P, T in rl.symbols(MARKING_LIFT_M):
            name = f"o3e_v_marking_{colour if colour in LV.MARKING_COLOURS else 'white'}"
            if name not in col.mat_info:
                col.mat_info[name] = {"colour": list(LV.MARKING_COLOURS.get(colour, LV.MARKING_COLOURS["white"])),
                                      "roughness": 0.6, "metallic": 0.0, "set": None, "wanted_set": None,
                                      "repeat": (1.0, 1.0), "o3e_id": "o3e.mat.road_marking", "emissive": False,
                                      "double_sided": False}
            col.add_visual(name, P, T, np.tile([0.0, 0.0, 1.0], (len(P), 1)))
            added_visual.append(P[T])
    if us_markings is not None:                    # DESIGN_MARK2.md: US markings from OSM tags (visual only)
        report["us_markings"] = UM.USMarkings(rel, feats["features"], us_markings, log, surface_gate=us_markings_surface_gate,
                                           rl=rl).build(col, added_visual)
    log(f"visual: {n_vis} feature primitives, {n_inst} instance parts, {n_mark} marking runs")
    if drape:
        drape.verify(rt["s"])                       # measured alignment; raises before anything is written
        for tx, ty, Pc, Nc, UVc in drape.parts():
            name = f"o3e_v_photo_{_tile_name(tx, ty)}"
            col.mat_info[name] = {"colour": [0.5, 0.5, 0.5], "roughness": 0.85, "metallic": 0.0, "set": None,
                                  "wanted_set": None, "repeat": (1.0, 1.0), "o3e_id": "ortho", "emissive": False,
                                  "double_sided": False, "photo": (tx, ty)}
            col.visual[(tx, ty, name)].append((Pc, Nc, UVc))
        log(f"ortho: {drape.counts}")

    # ---- collision (authority: collision.o3col, invariant I1) ----------------------------------------------------------
    V, T, phys, fid = rel.collision_soup()
    keep = ~np.isin(phys, list(LV.NO_COLLISION_PHYSICS)) & ~np.isin(fid, list(repl))
    report["collision_excluded"] = {"water_surface_tris": int(np.isin(phys, list(LV.NO_COLLISION_PHYSICS)).sum()),
                                    "replaced_tris": int(np.isin(fid, list(repl)).sum())}
    if dropped:                                    # FELLS-1: the left-out trees' trunk proxies go too
        gone = np.isin(fid, list(dropped["ids"]))
        keep &= ~gone
        report["collision_excluded"]["dropped_tree_tris"] = int(gone.sum())
        report["released_trees"] = dict(dropped["report"], collision_tris_removed=int(gone.sum()))
        log(f"released trees: {dropped['report']['left_out']} of {dropped['report']['released']} left out "
            f"({dropped['report']['mode']})")
    gts = np.array([LV.GROUND_TYPE.get(p, "ASPHALT") for p in phys])
    col_mats = {}
    for gt in sorted(set(gts[keep])):
        name = LV.collision_material_name(gt)
        col_mats[name] = gt
        sel = keep & (gts == gt)
        col.add_collision(name, V[T[sel]])
    # replaced buildings: their GLB is both visual and collision (declared exception, replace.py)
    repl_gt = {}
    for fids, g in groups:
        sel = np.isin(fid, list(fids))
        gt = LV.GROUND_TYPE.get(str(phys[sel][0]) if sel.any() else "concrete", "ASPHALT")
        for k, rm in enumerate(RP.meshes(g)):
            name = "o3e_r_" + rm["material"].replace("-", "_")
            col.mat_info[name] = {"colour": list(rm["colour"]), "roughness": rm["roughness"],
                                  "metallic": rm["metallic"], "set": None, "wanted_set": None, "repeat": (4.0, 4.0),
                                  "o3e_id": "replacement", "emissive": False, "double_sided": False,
                                  "image": rm["image"]}
            col.add_visual(name, rm["P"], rm["T"], rm["N"], rm["UV"])
            cname = LV.collision_material_name(gt)
            col_mats[cname] = gt
            col.add_collision(cname, rm["P"][rm["T"]])

    if fac is not None:                            # DESIGN.md 15 F5: generated visual geometry keeps the lane clear
        allf = [np.concatenate([p[0] for p in parts]) for (a, b, m), parts in col.visual.items()
                if m.startswith("o3e_v_gen_")]
        allc1 = np.concatenate([np.concatenate(v) for v in col.collision.values()])
        g1 = CK.Ground(allc1[CK.corridor_filter(allc1, rt["lane"], 12.0)])
        ob = CK.route_obstruction(np.concatenate(allf) if allf else np.zeros((0, 3, 3)), None, g1,
                                  {"lane": rt["lane"], "s": rt["s"]})
        report["facades"]["lane_clearance"] = {k: v for k, v in ob.items() if k != "hits"}
        report["facades"]["lane_clearance"]["hits"] = ob["hits"][:20]
        if not ob["pass"]:
            raise ValueError(f"generated facade geometry inside the lane envelope: {ob['hits'][:3]}")
    if sd:                                         # DESIGN.md 14: rails, wires, arms (visual only, after collision)
        allc0 = np.concatenate([np.concatenate(v) for v in col.collision.values()])
        g0 = CK.Ground(allc0[CK.corridor_filter(allc0, rt["lane"], ST.CORRIDOR_M + 10.0)])
        for name, part in sorted(sd.tracks(g0).items()):
            if part is None:
                continue
            colour, rough, metal = ST.COLOURS[name]
            col.mat_info[name] = {"colour": list(colour), "roughness": rough, "metallic": metal, "set": None,
                                  "wanted_set": None, "repeat": (1.0, 1.0), "o3e_id": "procedural.street",
                                  "emissive": False, "double_sided": False}
            col.add_visual(name, *part[:3])
            added_visual.append(part[0][part[1]])
        report["street"] = sd.report
        log(f"street: {sd.report.get('tracks')} pollards {sd.report.get('pollards')}")
    if fu is not None:                             # DESIGN.md 16: furniture + paint from open data (lane gate inside)
        report["furniture"] = fu.build(col, col_mats)
    if wf is not None:                             # DESIGN_FELLS5.md: waterfront objects, rails, coping (gate inside)
        done = {o["key"] for o in report.get("furniture", {}).get("objects", [])}
        report["waterfront"] = wf.build(col, col_mats, skip_keys=done)
    if ofu is not None:                            # DESIGN_FURN1.md: OSM furniture, lowest rung after the owners above
        report["osm_furniture"] = ofu.build(col, col_mats, OF.other_claims(
            rel, fu, report.get("furniture"), wf, report.get("waterfront")))
    if rl is not None:                             # DESIGN.md 21: kerb, kerb face, gutter (visual only)
        allc2 = np.concatenate([np.concatenate(v) for v in col.collision.values()])
        g2 = CK.Ground(allc2[CK.corridor_filter(allc2, rt["lane"], RL.CORRIDOR_M + 2.0)])
        for name, part in rl.strips(g2).items():
            col.mat_info[name] = rl.material_info(name)
            col.add_visual(name, *part)
            added_visual.append(part[0][part[1]])
        report["road_look"] = rl.report
        log(f"road look: {rl.report['style_name']} {rl.report['strips']}")

    tmp = out_dir / f".tmp-build-{os.getpid()}"
    if tmp.exists():
        shutil.rmtree(tmp)
    lvl_rel = f"levels/{level}"
    lvl = tmp / "package" / lvl_rel
    (lvl / "art/o3e/tiles").mkdir(parents=True)

    # ---- materials + textures ----------------------------------------------------------------------------------------
    used_vis = sorted({k[2] for k in col.visual})
    mats_json, tex_used, photo_tex, look_sets = {}, {}, {}, {}
    for name in used_vis:
        mi = col.mat_info[name]
        maps = None
        if mi.get("set"):
            if mi["set"] not in tex_used and daylight:   # DESIGN.md 18: GROUND sets remapped, others unchanged
                tex_used[mi["set"]], li = LK.write_textures(tex, mi["set"], lvl / "art/o3e/textures" / mi["set"],
                                                            f"/{lvl_rel}/art/o3e/textures/{mi['set']}")
                if li is not None:
                    look_sets[mi["set"]] = li
                if wf is not None:                 # FELLS-5: measured colour of a released set (asphalt)
                    wf.tint_set(mi["set"], tex_used[mi["set"]], tmp / "package")
            elif mi["set"] not in tex_used:
                tex_used[mi["set"]] = LV.write_textures(tex, mi["set"], lvl / "art/o3e/textures" / mi["set"],
                                                        f"/{lvl_rel}/art/o3e/textures/{mi['set']}")
                if wf is not None:
                    wf.tint_set(mi["set"], tex_used[mi["set"]], tmp / "package")
            maps = tex_used[mi["set"]]
        elif mi.get("image"):
            data, mime = mi["image"]
            ext = ".png" if "png" in mime else ".jpg"
            p = lvl / "art/o3e/textures/replaced" / f"{name}_b.color{ext}"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
            maps = {"baseColorMap": f"/{lvl_rel}/art/o3e/textures/replaced/{p.name}"}
        elif mi.get("trees"):
            maps, report["trees"]["atlas"] = _write_tree_atlas(tex, lvl / "art/o3e/textures/trees",
                                                               f"/{lvl_rel}/art/o3e/textures/trees")
        elif mi.get("waterfront"):
            maps = wf.write_maps(name, lvl / "art/o3e/textures/waterfront", f"/{lvl_rel}/art/o3e/textures/waterfront")
        elif mi.get("road"):
            maps = rl.write_maps(name, lvl / "art/o3e/textures/road", f"/{lvl_rel}/art/o3e/textures/road")
        elif mi.get("facade"):
            maps = fac.write_maps(name, lvl / "art/o3e/textures/facade", f"/{lvl_rel}/art/o3e/textures/facade")
        elif mi.get("photo"):
            data, px, cov = drape.texture(*mi["photo"])
            p = lvl / "art/o3e/textures/photo" / f"{name}_b.color.png"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
            maps = {"baseColorMap": f"/{lvl_rel}/art/o3e/textures/photo/{p.name}"}
            photo_tex[name] = {"px": px, "covered": round(cov, 4), "bytes": len(data),
                               "window_m": list(OR.window_of(*mi["photo"], tile_m))}
        rough = 1.0 if daylight and mi.get("set") in look_sets else mi["roughness"]    # the map carries it
        mats_json[name] = LV.material_json(name, mi["colour"], rough, mi["metallic"], maps,
                                           emissive=mi["emissive"], alpha_ref=TR.ALPHA_REF if mi.get("trees") else None)
    for name, gt in sorted(col_mats.items()):
        mats_json[name] = LV.material_json(name, (0.5, 0.5, 0.5), 0.9, 0.0, None, ground_type=gt)
    (lvl / "art/o3e/main.materials.json").write_text(json.dumps(mats_json, indent=2, sort_keys=True) + "\n")
    report["materials"] = {n: {"o3e_id": col.mat_info[n]["o3e_id"], "texture_set": col.mat_info[n]["set"],
                               "wanted_set": col.mat_info[n]["wanted_set"],
                               "repeat_m": list(col.mat_info[n]["repeat"])} for n in used_vis}
    if drape:
        report["ortho"] = drape.report(photo_tex)
    report["texture_sets_used"] = {k: {"licence": tex.get(k)["licence"], "source": tex.get(k)["source_page"],
                                       "asset_id": tex.get(k)["asset_id"]} for k in sorted(tex_used)}

    # ---- tiles -------------------------------------------------------------------------------------------------------
    colours = {n: tuple(col.mat_info[n]["colour"]) for n in used_vis}
    colours.update({n: (0.5, 0.5, 0.5) for n in col_mats})
    tile_keys = sorted({k[:2] for k in col.visual} | {k[:2] for k in col.collision})
    tiles, tstats = [], {"visual_tris": 0, "collision_tris": 0, "geometries": 0, "max_tuples": 0, "max_bytes": 0}
    for tx, ty in tile_keys:
        o = np.array([tx * tile_m, ty * tile_m, 0.0])
        vis = []
        for (a, b, mname), parts in sorted(col.visual.items()):
            if (a, b) != (tx, ty):
                continue
            Pc = np.concatenate([p[0] for p in parts]) - o
            vis.append((mname, Pc, np.concatenate([p[1] for p in parts]), np.concatenate([p[2] for p in parts])))
        coll = [(mname, np.concatenate(parts) - o) for (a, b, mname), parts in sorted(col.collision.items())
                if (a, b) == (tx, ty)]
        xml, st = D.tile_dae(vis, coll, colours)
        name = _tile_name(tx, ty)
        (lvl / "art/o3e/tiles" / f"{name}.dae").write_text(xml, newline="\n")
        tiles.append({"name": f"o3e_{name}", "shape": f"/{lvl_rel}/art/o3e/tiles/{name}.dae",
                      "position": [int(o[0]), int(o[1]), 0]})
        for k in ("visual_tris", "collision_tris", "geometries"):
            tstats[k] += st[k]
        tstats["max_tuples"] = max(tstats["max_tuples"], st["max_tuples"])
        tstats["max_bytes"] = max(tstats["max_bytes"], len(xml))
    report["tiles"] = dict(tstats, count=len(tiles))
    log(f"tiles: {len(tiles)}; visual {tstats['visual_tris']} tris, collision {tstats['collision_tris']} tris")

    # ---- route data: spawn + 10 cameras on the delivered collision -----------------------------------------------------
    allc = np.concatenate([np.concatenate(v) for v in col.collision.values()])
    keepc = CK.corridor_filter(allc, rt["lane"], 8.0)
    ground = CK.Ground(allc[keepc])
    lane, s = rt["lane"], rt["s"]

    def on_ground(si, lift):
        xy = np.array([np.interp(si, s, lane[:, 0]), np.interp(si, s, lane[:, 1])])
        zr = float(np.interp(si, s, lane[:, 2]))
        z, _, _ = ground.floor(xy[None, :], zr)
        zz = float(z[0]) if np.isfinite(z[0]) else zr
        return [round(float(xy[0]), 3), round(float(xy[1]), 3), round(zz + lift, 3)], bool(np.isfinite(z[0]))

    pos, ok = on_ground(SPAWN_S_M, SPAWN_LIFT_M)
    h = RT.heading_at(lane, s, SPAWN_S_M)
    spawn = {"name": "spawn_route_start", "position": pos,
             # a BeamNG vehicle faces the spawn object's -Y (measured in game 2026-12-07), so +Y points backwards
             "rotationMatrix": LV.rot_rows([-h[0], -h[1], 0.0]),
             "heading_xy": [round(float(h[0]), 5), round(float(h[1]), 5)], "on_collision": ok}
    cams = []
    for i, f in enumerate(spec["cameras"]):
        si = float(f) * float(s[-1])
        p, ok = on_ground(si, RT.EYE_HEIGHT_M)
        hd = RT.heading_at(lane, s, si)
        cams.append({"name": f"o3e_cam{i + 1:02d}", "s_m": round(si, 2), "fraction": f, "position": p,
                     "direction": [round(float(hd[0]), 5), round(float(hd[1]), 5), 0.0],
                     "rotationMatrix": LV.rot_rows([hd[0], hd[1], 0.0]), "eye_height_m": RT.EYE_HEIGHT_M,
                     "on_collision": ok})
    sky = None
    if daylight:                                   # DESIGN.md 18: sun, sky, haze
        lat, lon = LK.place(rel)
        sky = LK.sky_objects(lat, lon)
        report["daylight"] = LK.report(lat, lon, look_sets)
        log(f"daylight: {report['daylight']['sun_models']['celestial_noon0']} sets {sorted(look_sets)}")
    for rel_path, text in LV.scene_tree(level, tiles, spawn, cams, sky).items():
        p = lvl / rel_path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, newline="\n")
    preview = f"{level}_preview.jpg"
    _preview(allc, rt["lane"], lvl / preview)
    info = LV.info_json(level, spawn["name"], int(tile_m * max(1, len({k[0] for k in tile_keys}))), preview)
    place = spec.get("place")
    if place:                                      # FELLS-1: the route file names its place (else Rotterdam texts)
        d = json.loads(info)
        d["title"] = f"{place['title']} [{level}]"   # FELLS-8: two builds of a place differ in the level menu
        d["description"] = (f"Generated by the open3dearth BeamNG adapter from a compiled release of "
                            f"{place.get('area', place['title'])}. Local test build; not for distribution (see "
                            "README next to the package).")
        info = json.dumps(d, indent=2) + "\n"
    (lvl / "info.json").write_text(info, newline="\n")

    route_doc = {"level_route_id": spec["level_route_id"], "segments": rt["segments"],
                 "length_m": round(float(s[-1]), 2), "lane_offset_m": spec["lane_offset_m"],
                 "lane": np.round(lane, 3).tolist(), "s": np.round(s, 3).tolist(), "spawn": spawn,
                 "frame": rel.frame_digest, "coordinates": "level = release-frame ENU metres (x east, y north, z up)"}
    (tmp / "route.json").write_text(json.dumps(route_doc) + "\n")
    (tmp / "cameras.json").write_text(json.dumps({"target": TARGET_GAME, "eye_height_m": RT.EYE_HEIGHT_M,
                                                  "cameras": cams}, indent=1) + "\n")

    # ---- check, zip, README, atomic swap -----------------------------------------------------------------------------
    # ONE obstruction rule: every option that adds or changes geometry turns the lane check on, and run.py exit_code
    # turns a failure into a nonzero exit. The package check reads collision; option geometry without collision
    # (trees, pollards, rails, wires) is added here (facades and furniture refuse their own visual hits above).
    # Ortho, materials and daylight only change appearance.
    changes_geometry = bool(replacements_index or building_shapes is not None or trees or street or facades
                            or furniture or road_look or drop_trees or tree_policy or waterfront
                            or roof_elements is not None or us_markings is not None
                            or osm_furniture is not None)
    rep = CK.check_package(tmp / "package", tmp / "route.json", obstruction=changes_geometry)
    if added_visual and "route" in rep:
        vis = CK.route_obstruction(np.concatenate(added_visual), None, ground, {"lane": lane, "s": s})
        if not vis["pass"]:                        # a passing report keeps its earlier bytes
            rep["route"]["obstruction"].update(**{"pass": False}, visual_hits=vis["hits"][:20])
            rep["route"]["pass"] = rep["pass"] = False
    report["check"] = rep
    (tmp / "check_report.json").write_text(json.dumps(rep, indent=1, default=str) + "\n")
    (tmp / "build_report.json").write_text(json.dumps(report, indent=1, default=str) + "\n")
    if fac is not None:                            # DESIGN.md 15: the layout records the builder drew (not packaged)
        (tmp / "facade_layouts.json").write_text(json.dumps(
            {"kind": FA.LAYOUT_KIND + "-set", "frame": rel.frame_digest,
             "layouts": [fac.layouts[k] for k in sorted(fac.layouts)]}, separators=(",", ":")) + "\n")
    if write_zip:
        _zip(tmp / "package", tmp / f"{level}.zip")
    # FELLS-8: fail closed before anything is swapped in: the package (and its zip) name only this level id
    bad = CK.level_identity(tmp / "package", level) + (CK.level_identity(tmp / f"{level}.zip", level) if write_zip
                                                         else [])
    if bad:
        shutil.rmtree(tmp)
        raise ValueError(f"package names another level than {level}: {bad[:5]}")
    (tmp / "README.md").write_text(_readme(level, spawn, cams, rt, rep, report, spec.get("place")), newline="\n")
    for child in ("package", f"{level}.zip", "route.json", "cameras.json", "check_report.json", "build_report.json",
                  "README.md") + (("facade_layouts.json",) if fac is not None else ()):
        dst = out_dir / child
        if dst.is_dir():
            shutil.rmtree(dst)
        elif dst.exists():
            dst.unlink()
        if (tmp / child).exists():
            os.replace(tmp / child, dst)
    for old in sorted(out_dir.glob("*.zip")):      # FELLS-8: a package zip of another level id is stale here
        if old.name != f"{level}.zip" and _is_level_zip(old):
            old.unlink()
            log(f"removed stale package {old.name} (this build is {level})")
    shutil.rmtree(tmp)
    log(f"check: references_ok={rep['references_ok']} route pass={rep.get('route', {}).get('pass')}")
    return report


def _write_tree_atlas(tex, out_dir: Path, pkg_dir: str):
    """Leaf atlas (RGBA .color.png, power of two) + the same alpha as an opacity .data.png. Leaf sprites come from the
    CC0 foliage set only if its colour AND opacity files match the manifest sha256; otherwise procedural leaves."""
    import hashlib
    from PIL import Image
    s = tex.get("foliage")
    op = tex.extra_files.get(("foliage", "opacity"))
    ok = bool(s and op and op[0].is_file() and hashlib.sha256(op[0].read_bytes()).hexdigest() == op[1])
    rgba, src = TR.leaf_atlas(s["files"]["color"] if ok else None, op[0] if ok else None)
    out_dir.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgba, "RGBA").save(out_dir / "tree_leaves_b.color.png", format="PNG", compress_level=6)
    Image.fromarray(rgba[:, :, 3], "L").save(out_dir / "tree_leaves_o.data.png", format="PNG", compress_level=6)
    info = {"px": int(rgba.shape[0]), "source": src, "alpha_ref": TR.ALPHA_REF,
            "coverage": round(float((rgba[:, :, 3] > 0).mean()), 4),
            "licence": (s["licence"] + " " + s["source_page"]) if ok else "procedural (open3dearth)"}
    return {"baseColorMap": f"{pkg_dir}/tree_leaves_b.color.png",
            "opacityMap": f"{pkg_dir}/tree_leaves_o.data.png"}, info


def _is_level_zip(path: Path) -> bool:
    """A mod zip this adapter writes: every member under levels/."""
    try:
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
    except (zipfile.BadZipFile, OSError):
        return False
    return bool(names) and all(n.startswith("levels/") for n in names)


def _zip(root: Path, dst: Path):
    files = sorted(p for p in root.rglob("*") if p.is_file())
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in files:
            zi = zipfile.ZipInfo(p.relative_to(root).as_posix(), date_time=(1980, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            z.writestr(zi, p.read_bytes())


def _preview(col_tris, lane, path, px=512):
    from PIL import Image, ImageDraw
    colours = {}
    lo = col_tris[:, :, :2].reshape(-1, 2).min(axis=0)
    hi = col_tris[:, :, :2].reshape(-1, 2).max(axis=0)
    sc = (px - 1) / max(float((hi - lo).max()), 1.0)
    im = Image.new("RGB", (px, px), (30, 60, 100))
    dr = ImageDraw.Draw(im)
    n = np.cross(col_tris[:, 1] - col_tris[:, 0], col_tris[:, 2] - col_tris[:, 0])[:, 2]
    order = np.argsort(col_tris[:, :, 2].mean(axis=1))
    for i in order:
        if n[i] <= 0:
            continue
        z = float(col_tris[i, :, 2].mean())
        g = int(np.clip(90 + z * 6, 60, 240))
        pts = [((x - lo[0]) * sc, (hi[1] - y) * sc) for x, y in col_tris[i, :, :2]]
        dr.polygon(pts, fill=colours.get(g, (g, g, g)))
    dr.line([((x - lo[0]) * sc, (hi[1] - y) * sc) for x, y in lane[:, :2]], fill=(230, 40, 40), width=3)
    im.save(path, format="JPEG", quality=85)


def _readme(level, spawn, cams, rt, rep, report, place=None) -> str:
    r = rep.get("route", {})
    pl = {"title": "Open3DEarth Rotterdam street demo (DEMO-2)", "area": "Rotterdam reg4 slice",
          "look_at": "Junctions (Westplein, Westerstraat/Maasstraat, Willemsplein), buildings both sides, street trees "
                     "with crowns, the Maas and the Erasmusbrug from Willemskade, road markings, kerbs.",
          "water": "Water is visual only (not collidable): driving into the Maas falls through by design.",
          "extent": "Outside the 1 km slice there is nothing (no terrain); that is expected."}
    pl.update(place or {})                         # FELLS-1: route-file texts; without them the Rotterdam texts
    if place:                                      # FELLS-8: as info.json (the level id in the menu title)
        pl["title"] = f"{place['title']} [{level}]"
    lines = [f"# {level}: open3dearth " + ("DEMO-2 BeamNG test package" if not place else f"BeamNG test package "
                                           f"({pl['area']})"), "",
             f"Target game: {TARGET_GAME}. Generated by `compiler/adapters/beamng` ({ADAPTER_VERSION}) from release "
             f"`{report['release'][:16]}...` ({pl['area']}). Local test build: compiled geography, NOT for "
             "publication or distribution.", "",
             "## Install for a test", f"- `{level}.zip` holds `levels/{level}/...` (mod-zip layout). Place it where "
             f"the tester normally puts mod zips; the level appears as \"{pl['title']}\"." +
             (" Do not rename the zip: its name, its folder and every path inside are the one level id (check a zip "
              "with `run.py check --zip <zip>`)." if place else ""),
             "- Nothing else is needed: no terrain, no external assets (" +
             ("the level sets its own sun and sky, with the game's stock sky gradient files; see Daylight look below"
              if "daylight" in report else "sky uses engine defaults") + ").", "",
             "## Spawn and route",
             f"- Spawn point `{spawn['name']}` at {spawn['position']} (level metres, x east, y north, z up), facing "
             f"{spawn['heading_xy']} (route direction). Please report if the car does not face along the route.",
             f"- Route: {rt['s'][-1]:.0f} m, " + " - ".join(dict.fromkeys(sg['name'] for sg in rt['segments'])) + ". "
             "Drive in the right lane (two-way streets) or the centre (one-way). The red line in the level preview "
             "is the route.", "",
             "## What to look at",
             "- Wheel contact: no falling through, no invisible bumps > 3 cm on the route (offline check below).",
             "- " + pl["look_at"],
             "- Materials: CC0 textures where present (asphalt, paving, grass, facades, roofs); flat colours elsewhere. "
             "Report anything black, pink, mirror-like or stretched (normal-map convention and colour space are "
             "HYPOTHESES).",
             "- " + pl["water"],
             "- " + pl["extent"], "",
             "## Camera views wanted (10, driver eye height "
             f"{RT.EYE_HEIGHT_M} m above the delivered collision)",
             "Also present in the level as CameraBookmarks `o3e_cam01`..`o3e_cam10` (rotationMatrix rows = camera "
             "X, Y, Z axes; Y = view direction). Horizontal view along the route, about 60-70 deg horizontal FOV.", "",
             "| cam | s (m) | position x, y, z | direction x, y, z |", "|---|---|---|---|"]
    for c in cams:
        lines.append(f"| {c['name']} | {c['s_m']} | {c['position']} | {c['direction']} |")
    if "ortho" in report:
        o = report["ortho"]
        g = o["registration"]
        lines += ["", "## Aerial photo (DEMO-6, opt-in `--ortho`)",
                  f"- **{o['attribution']}** (licence: {o['licence']}). This attribution must stay with the package.",
                  f"- On: up-facing faces of {', '.join(o['surfaces']['ground']) or 'no ground surfaces (roofs only)'}; roofs of non-replaced buildings "
                  f"whose roof outline could be located in the photo ({o['counts']['roof_buildings_photo']} buildings; "
                  f"{o['counts']['roof_buildings_kept']} keep the CC0 roof). NOT on the carriageway (asphalt and "
                  "markings stay), water, bridges, walls, kerb faces, trees or street furniture.",
                  f"- Measured alignment (kerb lines vs photo, {g['n_windows']} windows along the route): offset "
                  f"{g['offset_m']} m (east, north), tolerance {g['tolerance_m']} m. Roofs are shifted by their own "
                  "measured lean (the photo is not a true ortho); tall buildings lean onto the pavement in the photo "
                  "(facades and shadows painted on the ground near them are expected). Parked bikes, cars and "
                  "shadows are part of the photo.",
                  f"- {len(o['textures'])} photo textures (PNG, {o['window']['px_near']} px near the route, "
                  f"{o['window']['px_far']} px elsewhere); GPU upper bound "
                  f"{o['texture_gpu_bytes_estimate'] / 2**20:.0f} MiB if loaded uncompressed (ESTIMATE)."]
    if "tree_policy_look" in report:               # TREE-1
        lines += TP.readme_lines(report["released_trees"], report["tree_policy_look"])
    elif "released_trees" in report:
        lines += TE.readme_lines(report["released_trees"])
    if "trees" in report:
        t = report["trees"]
        at = t.get("atlas", {})
        lines += ["", "## Trees (DEMO-7, opt-in `--trees`): INVENTED APPEARANCE",
                  f"- {t['trees']} released street trees are drawn as procedural trees ({t['style']}): tapered trunk, "
                  "a few branches and alpha-tested leaf cards. Only position, yaw, height, crown radii and crown "
                  "class (round / columnar / spreading / conifer) come from the release; trunk taper, branches, leaf "
                  "cards, leaf colour and species look are made up (seeded by the tree id) and say nothing about the "
                  "real tree. Collision is unchanged (the released trunk proxy).",
                  f"- Leaf texture: {at.get('source')}, {at.get('px')} px RGBA PNG; leaf licence: {at.get('licence')}.",
                  f"- Triangles: {t['leaf_tris']} leaf + {t['wood_tris']} wood = {t['leaf_tris'] + t['wood_tris']} "
                  f"({(t['leaf_tris'] + t['wood_tris']) / max(t['trees'], 1):.0f} per tree, max {t['max_tris']}); "
                  "every leaf card is emitted with both windings (no doubleSided flag needed).",
                  "- UNVERIFIED in game (HYPOTHESES): the material's `alphaTest`/`alphaRef` fields and the "
                  "`opacityMap` stage field. If crowns show as solid square green cards, alpha testing is not "
                  "honoured; if trees thin out or vanish with distance, the game's mipmaps erode the leaf alpha. "
                  "Please report either with a screenshot."]
    if "street" in report:
        st = report["street"]
        tk, pl = st.get("tracks", {}), st.get("pollards", {})
        ob = r.get("obstruction", {})
        lines += ["", "## Street details (DEMO-9, opt-in `--street`)",
                  f"- Tram rails: {tk.get('runs', 0)} track runs, {tk.get('track_m', 0)} m of track within "
                  f"{ST.CORRIDOR_M:.0f} m of the route. Positions: BGT `spoor` track centrelines (Kadaster / PDOK, CC0); "
                  "gauge 1435 mm and overhead contact line from OSM tram-way tags (c) OpenStreetMap contributors, "
                  "ODbL. Rail head, groove and lip widths are ESTIMATES. Rails are paint-like strips "
                  f"{ST.RAIL_LIFT_M * 100:.1f} cm above the road surface and have NO collision: they cannot be felt.",
                  f"- Overhead contact wires: {tk.get('wire_m', 0)} m, one per track at an ESTIMATED "
                  f"{ST.WIRE_H_M} m above the rails (straight, no stagger or sag). Cantilever arms ({tk.get('arms', 0)}) "
                  "only on released streetlights standing "
                  f"{ST.ARM_MIN_M}-{ST.ARM_MAX_M} m from a wired track and tall enough: that these lamp posts carry the "
                  "wire is a HYPOTHESIS, and the arm shape is INVENTED. No open data places the dedicated catenary "
                  "poles seen in street photos, so they are absent and some wire spans hang without visible support.",
                  f"- Pollarded trees: {pl.get('drawn', 0)} of {pl.get('observed', 0)} trees the street photos show "
                  "as pruned (pollarded) are drawn as a knobbed framework (INVENTED shape; position, height and crown "
                  "size from the release). Which trees are pollarded is a PHOTO OBSERVATION (Mapillary images "
                  f"{', '.join(pl.get('images', []))}, CC BY-SA 4.0); no photo pixels are in this package.",
                  f"- Lane clearance check: no collision within +-{ob.get('half_width_m')} m of the lane path between "
                  f"{ob.get('z_from_m')} and {ob.get('z_to_m')} m above the road: "
                  f"{'pass' if ob.get('pass') else 'FAILED: ' + str(ob.get('hits', [])[:3])}.",
                  "- Not done: bollards (no open data near the route), litter bins and bike racks (sparse OSM points "
                  "only), dedicated catenary poles and span wires (no open data)."]
    if "furniture" in report:
        lines += FU.readme_lines(report["furniture"])
    if "waterfront" in report:
        lines += WF.readme_lines(report["waterfront"])
    if "osm_furniture" in report:
        lines += OF.readme_lines(report["osm_furniture"])
    if "daylight" in report:
        lines += LK.readme_lines(report["daylight"], cams)
    if "road_look" in report:
        lines += RL.readme_lines(report["road_look"])
    if "facades" in report:
        f = report["facades"]
        sm, rg = f["summary"], f.get("rungs", {})
        lc = f.get("lane_clearance", {})
        lines += ["", "## Generated facades (DEMO-10, opt-in `--facades`): INVENTED APPEARANCE",
                  f"- Walls rung per building: {rg.get('photo_mesh', 0)} photo mesh, {rg.get('generated', 0)} "
                  f"generated facade, {rg.get('released_flat', 0)} released flat (per building in "
                  "`build_report.json` `walls_rung`).",
                  f"- Generated: {sm['windows']} windows, {sm['doors']} doors, {sm['shopfronts']} shopfront bays, "
                  f"{sm['balconies']} balconies, {sm['awnings']} awnings, {sm['cornice_runs']} cornice runs; "
                  f"{sm['tris']} triangles. Style set `{f['style_set']}` ({f['style_version']}).",
                  "- Only the wall planes, roof and eave geometry, height, floors (when the release has them) and "
                  "which walls face a road come from the data. Wall material and colour, window layout, frames, "
                  "doors, shopfronts, balconies, awnings and cornices are made up (seeded by the building id) and say "
                  "nothing about the real building; building use and era are INFERRED where the release has no "
                  "attribute (per building in `build_report.json` `facades.buildings`).",
                  "- Collision is unchanged (released walls). Balconies and awnings are visual only and at least "
                  f"{FA.CLEAR_ABOVE_GROUND_M} m above the ground; lane clearance of the generated geometry: "
                  f"{'pass' if lc.get('pass') else 'FAILED'}."]
        lines += FA.credit_readme_lines(f.get("observations", {}).get("credits"))
    lines += HF.readme_lines(report.get("height_facts"))
    lines += RC.readme_lines(report.get("roof_colour"))
    if "us_markings" in report:
        lines += UM.readme_lines(report["us_markings"])
    lines += ["", "## Offline package check (this machine, before any game run)",
              f"- References: {'OK' if rep.get('references_ok') else 'FAILED: ' + '; '.join(rep.get('errors', [])[:5])}",
              f"- Route collision: {r.get('length_m')} m, wheel lines {r.get('wheel_offsets_m')} m, every "
              f"{r.get('sample_step_m')} m: gaps {len(r.get('gaps', []))} samples in {len(r.get('gap_runs', []))} runs, "
              f"steps > {r.get('step_limit_m')} m: {len(r.get('steps', []))}, down-facing-only {r.get('down_only')}. "
              "Details: `check_report.json`.",
              "- Wheels on a non-asphalt ground type (NOT gated; verge/paving under the lane path, i.e. the route line "
              "leaves the delivered carriageway): " + ("; ".join(
                  f"{q['offset_m']:+.1f} m line s {q['s_from']}-{q['s_to']} m {q['ground_type']} at ({q['x']}, {q['y']})"
                  for q in r.get("non_asphalt_runs", []) if q["s_to"] - q["s_from"] >= 1.0) or "none") + ".",
              f"- Tiles {report['tiles']['count']}, visual {report['tiles']['visual_tris']} tris, collision "
              f"{report['tiles']['collision_tris']} tris; largest DAE {report['tiles']['max_bytes'] / 1e6:.1f} MB "
              "(the game converts each DAE to .cdae on first load; first load may take a while).",
              "", "## Please report back",
              "Level loads (yes/no, load time), spawn orientation, any fall-through or hard bump (camera nearest + "
              "what you hit), frame rate at cam03 and cam06, screenshots from the 10 cameras, and the game log lines "
              "mentioning `o3e`.", ""]
    return "\n".join(lines)
