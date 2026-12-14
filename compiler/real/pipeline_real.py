"""Region compile: declared inputs -> [scene action] -> observations -> identity -> per-feature records ->
ownership gate (scaled validator) -> independent products -> manifest -> atomic release (M0 build/store machinery).

Incremental rebuild: the scene action (all adapters + composition) is keyed by input digests, params, region bbox,
frame and every module version, so an unchanged rerun loads one cached blob and executes 0 actions. A changed input
re-runs the scene action; downstream per-feature actions re-execute only for features whose observation changed.
"""
from __future__ import annotations

import copy
import hashlib
import json
import shutil
import struct
import tempfile
from pathlib import Path

import numpy as np


from .. import COMPILER_VERSION, canon, products
from .. import product_formats as pf
from .. import terms as terms_mod
from .. import workspace
from ..build import Builder, RELEASE_FILES, admissible_product_sets, check_stale, commit_generation, stage_ledger_identity, verify_release
from ..identity import IdentityError
from ..observations import Kind, Observation, Provenance, Relation
from .. import native_bridge, ownership_exact
from ..ownership_exact import Claim, Crossing, OwnershipError
from ..pipeline import identity_section
from ..store import OutputLock, StoreError, atomic_write_bytes, purge_tmp
from . import REAL_VERSION, meshing, products_real, rd, scene, sources, terrain
from . import geodesy, scene_no, utm
from . import scene_osm                                  # PLACE-2: generic profile (DESIGN_PLACE2.md)
from . import crs_evidence
from . import scene_refline
from . import corridor_v1                                # TERR-3-V1: params.corridor_v1 (DESIGN_TERR3_V1.md)
from . import shore_surface                              # PIER-1: params.shore_surface (DESIGN_PIER1.md)
from .assets import instances as m3v_instances          # M3-V: region switch params.instances (DESIGN_M3V.md)
from .markings import release as mk_release              # INT-3: derived_products.markings (DESIGN_INT3.md)
from .markings import blas                              # DET-1/2: BLAS thread count is part of a release
from .bridges import release as br_release               # INT-3: derived_products.bridge_records
from ..rules import registry as rules_registry         # RULES-5: one snapshot per compile
from ..ops import merge as ops_merge                     # EDIT-3: input kind "ops" (default-off, DESIGN edit3)

SCENE_MAGIC = b"O3ESCN\x00\x01"
DEFAULT_DATA_ROOT = Path("/home/tecnagamer/open3dearth-data")


def code_digest() -> str:
    """Digest of the scene-producing source files: a code change invalidates the scene action even if a developer
    forgets to bump a version string (cache correctness must not depend on discipline)."""
    h = []
    for p in sorted(q for q in Path(__file__).resolve().parent.glob("*.py") if q.name != "viewer.py"):
        h.append([p.name, canon.digest_bytes(p.read_bytes())])
    for name in ("width.py", "kernel.py"):                # TERR-3-V1 imports corridor/width.resolve_width (+ kernel)
        p = Path(__file__).resolve().parent / "corridor" / name
        h.append(["corridor/" + name, canon.digest_bytes(p.read_bytes())])
    for name in ("coordinates.py", "observations.py", "adapters.py", "products.py", "ownership_exact.py", "terms.py"):
        p = Path(__file__).resolve().parent.parent / name
        h.append([name, canon.digest_bytes(p.read_bytes())])
    return canon.digest_obj(h)


def _m3v_digest() -> str:
    from . import assets
    return assets.code_digest()


def runtime_libraries() -> dict:
    """Identity of the native libraries that construct the scene (M1-R07): Shapely/GEOS build the partition and
    meshes, pyproj/PROJ convert coordinates, rasterio/GDAL decode rasters. A library change rebuilds the scene."""
    import shapely
    out = {"numpy": np.__version__, "shapely": shapely.__version__, "geos": shapely.geos_version_string}
    try:
        import pyproj
        out.update(pyproj=pyproj.__version__, proj=pyproj.proj_version_str)
    except ImportError:
        out["pyproj"] = "unavailable"
    try:
        import rasterio
        out.update(rasterio=rasterio.__version__, gdal=rasterio.__gdal_version__)
    except ImportError:
        out["rasterio"] = "unavailable"
    return out


def _versions():
    return {"real": REAL_VERSION, "code": code_digest(), "libraries": runtime_libraries(), "scene": scene.SCENE_VERSION, "terrain": terrain.TERRAIN_VERSION,
            "mesh": meshing.MESH_VERSION, "rd": rd.RD_VERSION, "adapters": dict(sorted(sources.ADAPTER_VERSIONS.items())),
            "builders": _builders(), "scene_no": scene_no.SCENE_VERSION, "utm": utm.UTM_VERSION}


# ---- region profiles: the ONLY place where the CRS converter, scene builder and step table are chosen ----------------
def profile(region: dict) -> str:
    p = region.get("profile", "nl")
    if p not in ("nl", "no", "generic"):
        raise ValueError(f"unknown region profile {p!r}")
    return p


def make_converter(region: dict):
    """The ONE coordinate transformation of a region (geodesy.py, GEO-1): pinned EPSG operation + verified grids;
    hard GeodesyError if a grid is missing (no ballpark fallback)."""
    profile(region)
    return geodesy.converter_for_region(region)


def step_effects(region: dict) -> dict:
    """Evidence-effect table of every processing step a region's observations may carry: the scene module's steps plus
    the geodesy transform step that encode_scene appends to every feature."""
    eff = dict(scene_module(region).STEP_EVIDENCE, **geodesy.STEP_EVIDENCE)
    if scene_refline.enabled(region):                     # REF-2: region switch params.refline_decks
        eff.update(scene_refline.STEP_EVIDENCE)
    if m3v_instances.enabled(region):
        eff.update(m3v_instances.STEP_EVIDENCE)
    if corridor_v1.enabled(region):                       # TERR-3-V1: region switch params.corridor_v1
        eff.update(corridor_v1.step_evidence(region))   # + TERR-3-V2 inferred-width step when opted in
    if shore_surface.enabled(region.get("params", {})):   # PIER-1: region switch params.shore_surface
        eff.update(shore_surface.STEP_EVIDENCE)
    if ops_merge.enabled(region):                         # EDIT-3: an input of kind "ops"
        eff.update(ops_merge.STEP_EVIDENCE)
    return eff


def region_bbox_mm(region: dict) -> list:
    return region["bbox_rd_mm"] if profile(region) == "nl" else region["bbox_mm"]


def scene_module(region: dict):
    return {"nl": scene, "no": scene_no, "generic": scene_osm}[profile(region)]


def _bbox_config(region: dict) -> dict:
    if profile(region) == "no":
        return {"bbox_mm": region["bbox_mm"], "crs_epsg": region["crs_epsg"], "profile": "no"}
    if profile(region) == "generic":
        return {"bbox_mm": region["bbox_mm"], "crs_epsg": region["crs_epsg"],
                "vertical_epsg": region["vertical_epsg"], "profile": "generic",
                # what the elevation inputs are declared to be is part of the action key (crs_evidence)
                "survey": region.get("survey"), "source_declarations": region.get("source_declarations"),
                "declarations": {n: s.get("declaration") for n, s in sorted(region.get("inputs", {}).items())}}
    return {"bbox_rd_mm": region["bbox_rd_mm"]}


def _builders():
    return {"feature": products.FEATURE_BUILDER_VERSION, "features": products.FEATURES_BUILDER_VERSION,
            "ownership": ownership_exact.VALIDATOR_VERSION, "visual": products_real.VISUAL_BUILDER_VERSION,
            "collision": products_real.COLLISION_BUILDER_VERSION, "provenance": products.PROVENANCE_BUILDER_VERSION}


def load_region(path) -> dict:
    return json.loads(Path(path).read_bytes())


def declared_inputs(region: dict, data_root: Path) -> list:
    out = []
    if profile(region) == "generic" and ("dtm_crs_epsg" in region or "dtm_crs_note" in region):
        raise sources.AdapterError("dtm_crs_epsg / dtm_crs_note are not accepted: a CRS relabel needs a checksum-bound "
                                   "declaration on the input (crs_evidence)")
    for n, s in sorted(region["inputs"].items()):
        inp = sources.open_input(n, s, data_root)
        if profile(region) == "generic" and n in crs_evidence.ELEVATION_INPUTS:
            crs_evidence.verify_input(region, n, inp)
        # every byte that determines the release is keyed (review-2 J): payload digest, acquisition sidecar bytes and
        # the normalized provenance record the adapter emits (terms, licence, adapter step version)
        out.append({"name": n, "source_id": inp.source_id, "digest": inp.digest, "size": inp.size,
                    "licence_id": inp.sidecar["licence_id"], "sidecar": inp.sidecar_digest,
                    "provenance": canon.digest_obj(inp.provenance().to_record())})
    return out


def region_frame(region: dict, conv):
    b = region_bbox_mm(region)
    return conv.frame((b[0] + b[2]) / 2000.0, (b[1] + b[3]) / 2000.0, 0.0)


# ---- scene blob (deterministic binary container) ----------------------------------------------------------------------
def exactly_degenerate(fq: np.ndarray, tris: np.ndarray) -> np.ndarray:
    """True where a triangle has an exactly zero normal in the shipped int64 ECEF quanta (no area floor)."""
    d1 = fq[tris[:, 1]] - fq[tris[:, 0]]
    d2 = fq[tris[:, 2]] - fq[tris[:, 0]]
    small = np.all(np.abs(d1) < 2 ** 30, axis=1) & np.all(np.abs(d2) < 2 ** 30, axis=1)   # products < 2^61: exact
    out = np.zeros(len(tris), bool)
    a, b = d1[small], d2[small]
    out[small] = np.all(np.stack([a[:, 1] * b[:, 2] - a[:, 2] * b[:, 1], a[:, 2] * b[:, 0] - a[:, 0] * b[:, 2],
                                  a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]], axis=1) == 0, axis=1)
    for k in np.flatnonzero(~small):                                                     # Python ints (exact)
        x, y = [int(v) for v in d1[k]], [int(v) for v in d2[k]]
        out[k] = (x[1] * y[2] - x[2] * y[1], x[2] * y[0] - x[0] * y[2], x[0] * y[1] - x[1] * y[0]) == (0, 0, 0)
    return out


def encode_scene(feats, rels, report, conv) -> bytes:
    allv = np.concatenate([f.verts for f in feats]) if feats else np.zeros((0, 3))
    q = conv.to_ecef_q(allv)
    meta, tri_parts, vo, dropped = [], [], 0, 0
    for f in feats:
        tris = np.asarray(f.tris, np.int64).reshape(-1, 3)
        attrs = dict(f.attrs)
        wr = pf.wedge_attrs(attrs, len(tris), sig_expected=False)       # GROUND-16: validate against the INPUT count before any remap (raises)
        prov = f.prov.with_step(conv.step)       # every vertex went through the region transform (record in manifest)
        if len(tris):
            # ONLY triangles that are exactly degenerate in the shipped quanta are removed (they carry no surface, so
            # nothing is lost and the step PRESERVES); validation runs after this, on the shipped geometry
            keep = ~exactly_degenerate(q[vo:vo + len(f.verts)], tris)
            if not keep.all():
                dropped += int((~keep).sum())
                if wr is not None:   # GROUND-15: the flare wedge block is a triangle RANGE; dropping keeps the order, the range follows
                    w0, wn, _ = wr
                    wr = (int(keep[:w0].sum()), int(keep[w0:w0 + wn].sum()), None)
                tris = tris[keep]
                prov = prov.with_step("drop-degenerate-tris@1")
        if wr is not None:
            for k in pf.WEDGE_KEYS:
                attrs.pop(k, None)
            if wr[1] > 0:                        # a wedge block that vanished entirely leaves NO wedge attribute (all three or none)
                attrs["wedge_tri_from"], attrs["wedge_tri_count"] = wr[0], wr[1]
                attrs["wedge_tri_sig"] = pf.wedge_signature(q[vo:vo + len(f.verts)], tris[wr[0]:wr[0] + wr[1]])   # on the FINAL emitted block
        vo += len(f.verts)
        meta.append({"source": f.source_id, "key": f.key, "cls": f.cls, "kind": f.kind.value,
                     "assert": [[n, k.value] for n, k in sorted(f.assertions)],
                     "attrs": [[k, v] for k, v in sorted(attrs.items())], "prov": prov.to_record(),
                     "nv": int(len(f.verts)), "nt": int(len(tris))})
        tri_parts.append(tris)
    report = dict(report, degenerate_triangles_dropped=dropped)
    tris = np.concatenate(tri_parts) if tri_parts else np.zeros((0, 3), np.int64)
    header = canon.canonical_bytes({"schema": "o3e.scene_blob", "features": meta,
                                    "relations": [r.to_record() for r in rels], "report": report})
    return (SCENE_MAGIC + struct.pack("<Q", len(header)) + header + q.astype("<i8").tobytes()
            + tris.astype("<i8").tobytes())


def _prov(r: dict) -> Provenance:
    return Provenance.from_record(r)


def decode_scene(data: bytes, frame):
    if data[:8] != SCENE_MAGIC:
        raise ValueError("not a scene blob")
    (hl,) = struct.unpack_from("<Q", data, 8)
    h = json.loads(data[16:16 + hl])
    off = 16 + hl
    nv = sum(m["nv"] for m in h["features"])
    nt = sum(m["nt"] for m in h["features"])
    q = np.frombuffer(data, "<i8", nv * 3, off).reshape(nv, 3)
    t = np.frombuffer(data, "<i8", nt * 3, off + nv * 24).reshape(nt, 3)
    obs, vo, to = [], 0, 0
    for m in h["features"]:
        obs.append(Observation(external_key=m["key"], feature_class=m["cls"], kind=Kind(m["kind"]),
                               frame_digest=frame.digest, positions_q=q[vo:vo + m["nv"]],
                               triangles=t[to:to + m["nt"]], provenance=_prov(m["prov"]),
                               attributes=tuple((k, v) for k, v in m["attrs"]),
                               assertions=tuple((n, Kind(k)) for n, k in m["assert"])))
        if m["source"] != obs[-1].provenance.source_id:
            raise ValueError("scene blob source/provenance mismatch")
        vo += m["nv"]
        to += m["nt"]
    rels = [Relation(r["kind"], tuple(r["over"]), tuple(r["under"]), r["min_clearance_mm"], Kind(r["evidence"]),
                     _prov(r["provenance"]), tuple((n, Kind(k)) for n, k in r["assertions"])) for r in h["relations"]]
    return obs, rels, h["report"]


def _derived_section(region, root) -> dict:
    out = {}
    for name, mod in (("markings", mk_release), ("bridge_records", br_release)):
        opt = mod.options(region)
        if opt is None:
            continue
        recs = []
        for n, s in sorted(mod.input_specs(region).items()):
            inp = sources.open_input(n, s, root)
            recs.append({"name": n, "source_id": inp.source_id, "digest": inp.digest, "size": inp.size,
                         "licence_id": inp.sidecar["licence_id"], "sidecar": inp.sidecar_digest,
                         "provenance": canon.digest_obj(inp.provenance().to_record())})
        out[name] = {"options": opt, "code": mod.code_digest(), "builder": mod.RELEASE_VERSION, "inputs": recs}
    return out


def derived_identity(region, data_root) -> dict:
    """INT-3: identity of the derived (post-gate) products a region enables: options, code digest (import closure,
    INT-3b F6) and the record of every input file they read (opened like scene inputs: sidecar, sha256, licence label).
    Outside the scene key: toggling a derived product never re-runs the scene or changes a base product. Used to
    VERIFY a release (verify-region); a COMPILE uses derived_snapshot() so key, reads and manifest share one state."""
    return _derived_section(region, data_root)


def snapshot_inputs(specs: dict, data_root, dest) -> Path:
    """INT-3b F3: copy every input file (payload + acquisition sidecar) of `specs` into the private directory `dest`
    (same relative paths), then verify the COPIES like scene inputs (sidecar sha256, region pin, licence). Returns the
    snapshot root. A racing writer can change the source tree afterwards; nothing downstream reads it again."""
    dest = Path(dest)
    for n, s in sorted(specs.items()):
        src = Path(data_root) / s["path"]
        for f in (src, src.with_name(src.name + ".provenance.json")):
            t = dest / f.relative_to(Path(data_root))
            t.parent.mkdir(parents=True, exist_ok=True)
            try:
                t.write_bytes(f.read_bytes())
            except OSError as e:
                raise sources.AdapterError(f"input {n}: cannot snapshot {f}: {e}") from None
        sources.open_input(n, s, dest)                       # raises on any digest / pin / licence inconsistency
    return dest


def derived_snapshot(region, data_root, dest):
    """-> (derived section, {product: {input name: snapshot path}}): the ONE verified state a compile uses for the
    derived action key, the generator reads AND the manifest's config.derived_products."""
    specs = {}
    for mod in (mk_release, br_release):
        if mod.options(region) is not None:
            specs.update(mod.input_specs(region))
    root = snapshot_inputs(specs, data_root, dest)
    dsec = _derived_section(region, root)
    paths = {name: {n: root / s["path"] for n, s in mod.input_specs(region).items()}
             for name, mod in (("markings", mk_release), ("bridge_records", br_release)) if name in dsec}
    return dsec, paths


def dependency_identity(region, inputs, builder, namespace, frame, conv, data_root=DEFAULT_DATA_ROOT,
                        derived=None) -> dict:
    cfg = {"registry_namespace": namespace, "region": region["name"],
           "terms_registry": sources.terms_registry().digest,
           "step_effects": canon.digest_obj(sorted(step_effects(region).items())),
           "params": region["params"], "frame": frame.digest, "coordinate_conversion": conv.record}
    cfg.update(_bbox_config(region))
    if scene_refline.enabled(region):
        cfg["refline"] = scene_refline.refline_code_digest()
    if m3v_instances.enabled(region):
        cfg["instances"] = _m3v_digest()
    if ops_merge.enabled(region):
        cfg["ops"] = ops_merge.code_digest()
    dsec = derived_identity(region, data_root) if derived is None else derived      # compile passes its snapshot
    if dsec:
        cfg["derived_products"] = dsec
    return {"compiler": COMPILER_VERSION, "tools": builder.tools,
            "adapter": {"id": "real-region", "version": _versions()}, "inputs": inputs,
            "builders": _builders(), "config": cfg}


def scene_key_inputs(region, inputs, frame, conv) -> dict:
    """Action key of the scene: every byte that determines it (review-2 J): payload digests, acquisition sidecar
    digests, normalized provenance record digests, params, frame, conversion, terms registry, step effects, code."""
    k = {"inputs": [[i["name"], i["digest"], i["sidecar"], i["provenance"]] for i in inputs],
         "params": region["params"], "bbox": region_bbox_mm(region), "versions": _versions(), "frame": frame.digest,
         "conversion": conv.record, "terms_registry": sources.terms_registry().digest,
         "step_effects": canon.digest_obj(sorted(step_effects(region).items()))}
    if profile(region) != "nl":
        k["profile"] = profile(region)
    if scene_refline.enabled(region):
        k["refline"] = scene_refline.refline_code_digest()
    if m3v_instances.enabled(region):
        k["instances"] = _m3v_digest()
    if ops_merge.enabled(region):
        k["ops"] = ops_merge.code_digest()
    return k


def _sculpt_private_gate(region, data_root, sculpt_ops):
    """TERRAIN-5 (review TERRAIN-4 item 1): the denied-zone verdict of a sculpt layer, taken from the DECODED stroke list in `compile_region` itself,
    after the scene (built or served from the scene cache) and before anything else is done. It does not depend on the scene cache, the scene key or
    the scene builder: the denylist is read from the data root on every compile. Generic refusal text (the zone is never named)."""
    from ..ops import sculpt as SC
    from ..ops.schema import OpsError
    from . import terrain as T
    deny = ops_merge.private_hook(region, data_root)
    if deny is None:
        return
    P = region["params"]
    cell, reach = int(P["drape_cell_mm"]), T.sculpt_reach_mm(P)
    for op in sorted(sculpt_ops, key=lambda o: str(o["id"])):
        if deny(*SC.private_box_mm(op, cell, reach)):
            raise OpsError("OPS_TERRAIN_REFUSED", SC.GENERIC_REFUSAL, op["id"])


def _zone_private_gate(region, data_root, zone_ops):
    """RULES-3 (review RULES-2 finding 1): the denied-area verdict of zone.set ops, taken from the zone list of the ops report in `compile_region` itself, after
    the scene (built or served from the scene cache), on EVERY compile. Same hook style and generic refusal text as `_sculpt_private_gate`; the verdict function is
    the one `Ctx.apply_rules` uses (ops/merge.zone_private_refusal)."""
    ops_merge.zone_private_refusal(ops_merge.private_hook(region, data_root), zone_ops)


SCULPT_CODE = "OPS_TERRAIN_NEIGHBOUR_CHANGED"          # the typed refusal of a layer whose released products leave its declared allowance (kept from TERRAIN-3)


from ..verify.recipe import GC_KEEP_BASELINES      # VERIFY-9 M3: newest baseline generations kept in `<out>.verify/baseline` (a storage policy, defined with the verifier)


def _gc_verify_workspace(ws: Path, keep_universes, base_dir: Path) -> None:
    """M3: bound the private workspace. Removes (the `stage-*` leftovers of a killed compile are purged at the gate's start) (2) cached universes other than
    the CURRENT pair, (3) baseline generations beyond the newest GC_KEEP_BASELINES (the current one is always kept). Best effort: a failure to delete never affects the
    verdict (a stale file is never trusted: the baseline is keyed by the digest of region + recipe + namespace, the cache by manifest + mechanism)."""
    import shutil
    try:
        cdir = ws / "cache"
        if cdir.is_dir():
            for f in cdir.iterdir():
                if f.name.endswith(".universe") and f.name[:-len(".universe")] in keep_universes:
                    continue
                f.unlink(missing_ok=True)
        bl = ws / "baseline"
        if bl.is_dir():
            cur = bl / Path(base_dir).resolve().relative_to(bl.resolve()).parts[0]
            gens = sorted((d for d in bl.iterdir() if d.is_dir() and d != cur), key=lambda d: d.stat().st_mtime, reverse=True)
            for d in gens[max(GC_KEEP_BASELINES - 1, 0):]:
                shutil.rmtree(d, ignore_errors=True)
    except Exception:                                                      # noqa: BLE001 housekeeping only
        pass


def _sculpt_gate(region, region_path, out, data_root, namespace, builder, prod, manifest, ledger, sculpt_ops, conv, frame, snap_root=None) -> dict:
    """VERIFY-7 (V5): THE gate of a terrain.sculpt layer. CURRENT may advance only if the verifier (compiler/verify) accepts the pair
    (baseline B0, staged layered release B1) under the Delta the producer declares from its causal inputs (ops/sculpt.SculptProducer).
      * B0 = verify.recipe.build_baseline: the SAME region minus the experimental ops and switches (layer-free when the layer holds only strokes), compiled by
        this very function into a private sibling workspace `<out>.verify/baseline` (keyed by the digest of region + recipe + namespace: never a stale one);
      * B1 = the products of THIS compile (bytes of the content-addressed store named by `prod`) written to a private directory with the manifest and ledger
        snapshot exactly as commit_generation will publish them;
      * verdict ACCEPT -> the verification block (record.make_block) goes into the manifest under "verification" and is published by the SAME commit;
        anything else (REJECT, REFUSE, a baseline that cannot be built, a layer that is not the manifest's ops input) raises OpsError and nothing is
        published (fail closed, no override).
    Returns the block. The verifier never sees the producer; the producer never sees a release."""
    from ..ops import sculpt as SC
    from ..ops.schema import OpsError
    from ..verify import cache as vcache, compare as vcompare, record as vrecord, recipe as vrecipe
    name = ops_merge.input_name(region)
    spec = region["inputs"][name]
    layer = sources.open_input(name, spec, snap_root if snap_root is not None else data_root)   # the compile's ONE read of the layer: the SNAPSHOT root (VERIFY-9 L5)
    raw = layer.raw
    if raw is None:
        raise OpsError(SCULPT_CODE, "the layer bytes of this compile are not available to the verification gate (fail closed)")
    mins = [i for i in manifest["inputs"] if i.get("name") == name]
    if len(mins) != 1 or mins[0].get("digest") != "sha256:" + hashlib.sha256(raw).hexdigest():
        raise OpsError(SCULPT_CODE, "the layer bytes the gate verifies are not the manifest's ops input (fail closed)")
    ws = Path(str(Path(out)) + ".verify")
    lbytes = stage_ledger_identity(manifest, ledger)
    ws.mkdir(parents=True, exist_ok=True)
    for d in ws.glob("stage-*"):                                           # M3: leftovers of a killed compile (the output lock is held: none is live)
        __import__("shutil").rmtree(d, ignore_errors=True)
    with tempfile.TemporaryDirectory(prefix="stage-", dir=ws) as td:
        staged = Path(td) / canon.hex_of(canon.digest_bytes(canon.canonical_bytes(manifest)))
        staged.mkdir()
        for fname, (digest, _key) in prod.items():
            (staged / fname).write_bytes(builder.cas.get(digest))
        (staged / "ledger.json").write_bytes(lbytes)
        (staged / "manifest.json").write_bytes(canon.canonical_bytes(manifest))
        try:
            base_dir, _removed = vrecipe.build_baseline(region_path, Path(data_root) / spec["path"], ws / "baseline", Path(data_root), name, namespace,
                                                        raw.decode("utf-8"))
        except OpsError:
            raise
        except Exception as e:                                             # noqa: BLE001 fail closed: no baseline, no verdict, no commit
            raise OpsError(SCULPT_CODE, f"the layer-free baseline could not be built ({type(e).__name__}: {e}); nothing is published") from None
        # VERIFY-9 M1: EVERY failure of the producer, the verifier or the cache on this path is a typed refusal (nothing is published); only the verdict is judged below
        try:
            delta = SC.SculptProducer().declare(raw, {"conv": conv, "frame": frame}, region["params"])
        except Exception as e:                                             # noqa: BLE001 fail closed: a declaration beyond the producer's ceiling (DeltaError) is refused by design
            raise OpsError(SCULPT_CODE, f"the sculpt allowance cannot be declared within the producer's ceilings ({type(e).__name__}: {e}); the layer is refused by design "
                                        "(limits: compiler.verify.delta.CEILINGS terrain.sculpt); nothing is published") from None
        cdir = ws / "cache"
        try:
            verdict = vcompare.verify(base_dir, staged, delta, cache_dir=cdir, layer_ops=raw)
        except Exception as e:                                             # noqa: BLE001
            raise OpsError(SCULPT_CODE, f"the verification gate failed ({type(e).__name__}: {e}); fail closed, nothing is published") from None
        if verdict.status != "ACCEPT":
            vs = verdict.violations
            raise OpsError(SCULPT_CODE, f"{vs[0].detail if vs else verdict.status} ({len(vs)} violation(s), verdict {verdict.status}; fail closed, no override)", None,
                           [{"code": x.code, "op": None, "message": f"{x.product} {x.owner[1:]} {x.field}: {x.detail}"[:400]} for x in vs[:50]])
        try:
            r0, r1 = vcache.load(base_dir, cdir), vcache.load(staged, cdir)
            block = vrecord.make_block(verdict, delta, r0, r1)
            from ..verify import admission
            mech = admission.mechanism_digest()
            keep = {vcache.key_for(base_dir, mech), vcache.key_for(staged, mech)}
            _gc_verify_workspace(ws, keep, base_dir)
            return block
        except Exception as e:                                             # noqa: BLE001
            raise OpsError(SCULPT_CODE, f"the verification record could not be made ({type(e).__name__}: {e}); fail closed, nothing is published") from None


@blas.pinned()                                          # DET-2: scene solves (refline, pointcloud) too
@rules_registry.pinned_call                              # RULES-5: ONE read of the rule-defining files for this whole compile (scene key + pin validation)
def compile_region(region_path, out, data_root=DEFAULT_DATA_ROOT, namespace="o3e-default", on_commit=None) -> dict:
    out = Path(out)
    region = load_region(region_path)
    raw_root = data_root
    data_root = sources.SnapshotRoot(data_root)              # EDIT-3: this compile's input snapshot (ops file + sidecar read once)
    with OutputLock(out):
        purge_tmp(out)
        b = Builder(out)
        pcode, rcode = products.code_digest(), products_real.code_digest()   # REV-1: once per compile
        conv = make_converter(region)
        sm = scene_module(region)
        frame = region_frame(region, conv)
        inputs = declared_inputs(region, data_root)
        scene_inputs = scene_key_inputs(region, inputs, frame, conv)

        def make_builder(ops_wrap=None):
            builder = {"nl": scene.SceneBuilder, "no": scene_no.NorwaySceneBuilder,
                       "generic": scene_osm.OsmSceneBuilder}[profile(region)]
            if ops_wrap is not None:                          # EDIT-3: innermost wrapper (patches records after load)
                builder = ops_wrap(builder)
            if scene_refline.enabled(region):
                builder = scene_refline.wrap(builder, data_root)
            if m3v_instances.enabled(region):
                builder = m3v_instances.wrap(builder, data_root)
            return builder(region, data_root)

        def run_scene():
            if ops_merge.enabled(region):                     # EDIT-3: plan/apply + neighbour invariant (ops/merge.py)
                feats, rels, report = ops_merge.run_with_ops(region, make_builder, profile(region))
            else:
                feats, rels, report = make_builder().run()
            return encode_scene(feats, rels, report, conv)
        scene_d, _ = b.run("scene", sm.SCENE_VERSION, scene_inputs, run_scene)
        obs, rels, report = decode_scene(b.cas.get(scene_d), frame)
        ops_full = report.pop("ops_full", None)               # EDIT-3: full ops report stays out of the manifest
        if ops_full is not None and ops_full.get("sculpt_ops"):
            _sculpt_private_gate(region, raw_root, ops_full["sculpt_ops"])      # TERRAIN-5: EVERY compile, whether or not the scene came from the cache
        if ops_full is not None and ops_full.get("zone_ops"):
            _zone_private_gate(region, raw_root, ops_full["zone_ops"])           # RULES-3: same, for zone.set

        terms_summary = terms_mod.gate(obs, rels, sources.terms_registry(), step_effects(region))
        ledger, _ = workspace.load_ledger(out, namespace)        # fail closed on a lost ledger
        rec = ledger.reconcile(obs)
        by_fid = rec.geometry

        def fid_of(k):
            fid = ledger.fid_of(k)
            if fid is None or fid not in by_fid:
                raise IdentityError(f"relation references unknown feature {k}")
            return fid
        resolved = sorted(((r, fid_of(r.over), fid_of(r.under)) for r in rels), key=lambda x: x[0].relation_id)

        feat_d = {}
        for fid in sorted(by_fid):
            o = by_fid[fid]
            sup = rec.supporting.get(fid, [])
            fin = {"feature_id": fid, "observation": o.observation_id, "frame": frame.digest,
                   "code": pcode}
            if sup:
                fin["supporting"] = [x.observation_id for x in sup]
            feat_d[fid], _ = b.run(f"feature:{fid}", products.FEATURE_BUILDER_VERSION, fin,
                                   lambda o=o, fid=fid, sup=sup: products.feature_record(fid, o, frame.digest, sup))
        cache = {}

        def load_features():
            if "v" not in cache:
                cache["v"] = [products.parse_feature(b.cas.get(feat_d[f])) for f in sorted(feat_d)]
            return cache["v"]

        def attr(o, k):
            return dict(o.attributes).get(k, "")
        geo = {f: {"g": by_fid[f].geometry_digest, "c": by_fid[f].feature_class, "k": by_fid[f].kind.value,
                   "m": attr(by_fid[f], "material"), "z": attr(by_fid[f], "z_rule"),
                   "s": list(by_fid[f].source_key)} for f in by_fid}
        crossings = [Crossing(of, uf, r.min_clearance_mm, r.relation_id) for r, of, uf in resolved]

        # RUST-3b: ONE engine snapshot both runs the gate and keys its cache entry (a warm cache never serves a verdict
        # of another engine; default Python gate: variant None = unchanged cache entry and action key)
        gate_engine = native_bridge.engine()

        def run_ownership():          # the ONE exact gate, on the shipped quanta (after every geometry step)
            claims = [Claim(f["feature_id"], f["class"], f["positions_q"], f["triangles"])
                      for f in load_features() if f["class"] not in sm.LINE_CLASSES]
            # Python gate = authority by default; O3E_NATIVE_GATE=accel|shadow / O3E_NATIVE_GATE_CHECK (native_bridge)
            return canon.canonical_bytes(gate_engine.validate(claims, crossings, frame))
        own_in = [[f, geo[f]["g"], geo[f]["c"]] for f in sorted(geo)]
        x_in = [[c.relation_id, c.over, c.under, c.min_clearance_mm] for c in crossings]
        own_d, own_k = b.run("ownership", ownership_exact.VALIDATOR_VERSION,
                             {"features": own_in, "crossings": x_in, "frame": frame.digest,
                              "policy": ownership_exact.DEFAULT_POLICY.to_record(),
                              "implementation": ownership_exact.implementation_identity(),
                              "claim_rule": {"excluded_classes": sorted(sm.LINE_CLASSES)}}, run_ownership,
                             variant=gate_engine.variant())
        own = json.loads(b.cas.get(own_d))
        if own["status"] != "OK":
            if ops_full is not None:                          # EDIT-3: attribute the verdicts to the edit ops
                att = ops_merge.attribute_gate(own, by_fid, ops_full)
                if att:
                    raise ops_merge.OpsGateError(own, att)
            raise OwnershipError(own)

        prod = {"ownership.json": (own_d, own_k)}
        prod["features.arrow"] = b.run("features", products.FEATURES_BUILDER_VERSION,
                                       {"features": [[f, feat_d[f]] for f in sorted(feat_d)], "frame": frame.digest,
                                        "code": pcode},
                                       lambda: products.features_product([b.cas.get(feat_d[f]) for f in sorted(feat_d)],
                                                                         frame))
        vis_in = [[f, geo[f]["g"], geo[f]["c"], geo[f]["k"], geo[f]["m"], geo[f]["z"], geo[f]["s"]] for f in sorted(geo)]
        paint = bool((region.get("visual") or {}).get("paint_materials"))     # EDIT-10: opt-in (region switch visual.paint_materials)
        if paint:                                                  # the painted attributes are part of the action key (default key unchanged)
            vis_in = [v + [[a for a in sorted(dict(by_fid[v[0]].attributes).items()) if a[0] in products_real.PAINT_KEY_ATTRS]]
                      for v in vis_in]
        prod["visual.glb"] = b.run("visual", products_real.VISUAL_BUILDER_VERSION + ("+paint" if paint else ""),
                                   {"features": vis_in, "frame": frame.digest, "palette": products_real.PALETTE,
                                    "code": rcode, **({"paint": products_real.paint_digest()} if paint else {})},
                                   lambda: products_real.visual_glb(load_features(), frame, paint))
        col_in = [[f, geo[f]["g"], geo[f]["c"], geo[f]["k"], geo[f]["m"]] for f in sorted(geo)]
        prod["collision.o3col"] = b.run("collision", products_real.COLLISION_BUILDER_VERSION,
                                        {"features": col_in, "frame": frame.digest, "physics": products_real.PHYSICS,
                                         "code": rcode},
                                        lambda: products_real.collision_o3col(load_features(), frame))
        if m3v_instances.enabled(region):                     # M3-V derived products (all-or-none group)
            from .assets import library as m3v_library
            from . import materials as m3v_materials
            from .. import product_formats as pf
            m3v_in = {"features": [[f, feat_d[f]] for f in sorted(feat_d)], "frame": frame.digest,
                      "code": _m3v_digest(), "products_code": pcode}
            prod["instances.arrow"] = b.run("instances", m3v_instances.INSTANCES_VERSION, m3v_in,
                                            lambda: pf.instances_arrow(m3v_instances.instance_rows(load_features()),
                                                                       frame.to_record(), m3v_library.asset_index()))
            prod["assets.glb"] = b.run("assets", m3v_library.LIBRARY_VERSION, {"code": _m3v_digest()},
                                       m3v_library.assets_glb)
            prod["materials.json"] = b.run("materials", m3v_materials.MATERIALS_VERSION, m3v_in,
                                           lambda: m3v_materials.materials_doc(load_features()))
        snap_dir = tempfile.mkdtemp(prefix="o3e-derived-")
        try:
            # INT-3b F3: ONE verified snapshot of the derived inputs feeds the action key, the generators and the
            # manifest below (a replaced payload/sidecar after this point changes nothing)
            dsec, dpaths = derived_snapshot(region, data_root, snap_dir)
            if dsec:                                            # INT-3 derived products (after the gate)
                frec = frame.to_record()
                feat_digest = prod["features.arrow"][0]
                base_in = {"features": [[f, feat_d[f]] for f in sorted(feat_d)], "frame": frame.digest,
                           "features_product": feat_digest, "scene": scene_d}
                for name, mod, fname in (("markings", mk_release, "markings.json"),
                                         ("bridge_records", br_release, "bridges.json")):
                    if name not in dsec:
                        continue
                    d = dsec[name]
                    paths = dpaths[name]
                    srcs = [{k: r[k] for k in ("name", "source_id", "digest", "licence_id")} for r in d["inputs"]]
                    if name == "markings":
                        fn = (lambda paths=paths, srcs=srcs: mk_release.build(region, paths, load_features(), frec,
                                                                              report, feat_digest, srcs))
                    else:
                        fn = (lambda paths=paths, srcs=srcs: br_release.build(region, paths, load_features(), report,
                                                                              feat_digest, scene_d, frec, srcs))
                    prod[fname] = b.run(name, d["builder"], dict(base_in, derived=d), fn)
        finally:
            shutil.rmtree(snap_dir, ignore_errors=True)
        prov_in = {"features": [[f, by_fid[f].observation_id, [x.observation_id for x in rec.supporting.get(f, [])],
                                 rec.selection.get(f)] for f in sorted(by_fid)],
                   "relations": [[r.relation_id, of, uf] for r, of, uf in resolved],
                   "code": pcode}
        prod["provenance.json"] = b.run("provenance", products.PROVENANCE_BUILDER_VERSION, prov_in,
                                        lambda: products.provenance_doc(list(by_fid.items()), resolved,
                                                                        rec.supporting, rec.selection))

        manifest = dependency_identity(region, inputs, b, namespace, frame, conv, data_root, derived=dsec)
        manifest.update({
            "schema": "o3e.manifest", "schema_version": 1, "region": region["name"],
            "frame": {"digest": frame.digest, "record": frame.to_record()},
            "scene": {"digest": scene_d, "report": report},
            "identity": identity_section(namespace, rec, obs),
            "terms": terms_summary,
            "observations": sorted(o.observation_id for o in obs),
            "relations": [r.relation_id for r, _, _ in resolved],
            "products": {n: {"digest": d, "size": b.cas.path(d).stat().st_size, "action_key": k}
                         for n, (d, k) in sorted(prod.items())},
        })
        assert frozenset(manifest["products"]) in admissible_product_sets()
        if ops_full is not None and ops_full.get("sculpt_ops"):    # TERRAIN-3: the released-artefact locality gate, BEFORE anything is published
            manifest["verification"] = _sculpt_gate(region, region_path, out, raw_root, namespace, b, prod, manifest, ledger, ops_full["sculpt_ops"], conv, frame, snap_root=data_root)
        if ops_full is not None:                              # EDIT-3: side output next to the release, BEFORE CURRENT advances
            ops_merge.S.write_atomic_under(Path(out), ("ops_reports",), scene_d.split(":")[-1] + ".json",
                                           canon.canonical_bytes(ops_full) + b"\n")
        mhex = commit_generation(b, manifest, ledger)            # ONE commit: release + ledger snapshot
        purge_tmp(out)
        cur = workspace.read_current(out)
        result = {"release": mhex, "release_dir": str(workspace.release_dir(out, cur)), "executed": len(b.executed),
                "skipped": len(b.skipped), "executed_names": sorted(set(n.split(":")[0] for n in b.executed)),
                "features": len(by_fid), "relations": len(resolved), "stacked": len(own["stacked"]),
                "feature_counts": report["feature_counts"], "kind_counts": report["kind_counts"],
                "ledger": cur.ledger, "created_ids": len(rec.created),
                "degenerate_triangles_dropped": report.get("degenerate_triangles_dropped", 0)}
        if ops_full is not None:
            result["ops_report"] = str(Path(out) / "ops_reports" / (scene_d.split(":")[-1] + ".json"))
        if on_commit:
            on_commit(result)
        return result


def verify_region(region_path, out, data_root=DEFAULT_DATA_ROOT, namespace="o3e-default") -> dict:
    """Verify ONE captured generation (CURRENT read once; release + ledger snapshot from that directory)."""
    out = Path(out)
    try:
        cur = workspace.read_current(out)
    except StoreError as e:
        return {"status": "CORRUPT", "problems": [str(e)]}
    if cur is None:
        return {"status": "MISSING", "problems": ["no CURRENT release"]}
    integ = verify_release(workspace.release_dir(out, cur))
    if integ["status"] != "OK":
        return {"status": "CORRUPT", "problems": integ["problems"], "release": cur.release}
    if integ["manifest"]["identity"]["ledger"]["digest"] != cur.ledger:
        return {"status": "CORRUPT", "problems": ["ledger digest in manifest != CURRENT"], "release": cur.release}
    region = load_region(region_path)
    conv = make_converter(region)
    dep = dependency_identity(region, declared_inputs(region, data_root), Builder(out), namespace,
                              region_frame(region, conv), conv, data_root)
    diffs = check_stale(integ["manifest"], dep)
    return {"status": "STALE" if diffs else "OK", "problems": diffs, "release": cur.release.split("~")[0]}


def write_run_log(out: Path, info: dict):
    atomic_write_bytes(Path(out) / "runs" / "last_run.json", json.dumps(info, sort_keys=True, indent=1).encode())


def viewer_views(region_path) -> dict | None:
    """Region-declared camera presets (region CRS coordinates + height) -> glTF viewer coordinates via the same
    converter and frame as the compile (x = east, y = up, z = -north). None if the region declares no views."""
    region = load_region(region_path)
    views = region.get("viewer", {}).get("views")
    if not views:
        return None
    conv = make_converter(region)
    frame = region_frame(region, conv)
    out = {}
    for name in sorted(views):
        v = views[name]
        enu = frame.ecef_q_to_local(conv.to_ecef_q(np.array([v["cam"], v["target"]], np.float64)))
        gl = [[round(float(e[0]), 2), round(float(e[2]), 2), round(float(-e[1]), 2)] for e in enu]
        out[name] = {"cam": gl[0], "target": gl[1], "xray": bool(v.get("xray", False))}
    return out
