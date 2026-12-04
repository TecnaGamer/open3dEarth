"""Compile orchestration: adapter -> observations -> terms/evidence gate -> identity ledger reconciliation ->
feature records -> ownership gate -> independent products -> manifest -> ONE atomic commit (release dir with ledger
snapshot, then an immutable commit object, then CURRENT naming that commit). See compiler/ADR-identity.md and
compiler/ADR-reassessment.md section 2 (M0-S1)."""
from __future__ import annotations

import json
from pathlib import Path

from . import COMPILER_VERSION, canon, products
from .adapters import SyntheticAdapter
from . import terms as terms_mod
from . import workspace
from .build import Builder, RELEASE_FILES, check_stale, commit_generation, verify_release
from .coordinates import FrameError
from .identity import IdentityError
from .ownership_exact import (DEFAULT_POLICY, Claim, Crossing, OwnershipError, VALIDATOR_VERSION,
                              implementation_identity, validate)
from .store import OutputLock, StoreError, purge_tmp, atomic_write_bytes

def _builders() -> dict:
    # read at call time so a version bump (or a test monkeypatch) is picked up
    return {"feature": products.FEATURE_BUILDER_VERSION, "features": products.FEATURES_BUILDER_VERSION,
            "ownership": VALIDATOR_VERSION, "visual": products.VISUAL_BUILDER_VERSION,
            "collision": products.COLLISION_BUILDER_VERSION, "provenance": products.PROVENANCE_BUILDER_VERSION}


def dependency_identity(adapter, builder: Builder, namespace: str, terms=None) -> dict:
    terms = terms or terms_mod.TermsRegistry.load()
    return {"compiler": COMPILER_VERSION, "tools": builder.tools,
            "adapter": {"id": adapter.adapter_id, "version": adapter.adapter_version},
            "inputs": sorted(adapter.declared_inputs(), key=lambda d: d["name"]),
            "builders": _builders(),
            "config": {"registry_namespace": namespace, "terms_registry": terms.digest,
                       "step_effects": canon.digest_obj(sorted(terms_mod.M0_STEP_EFFECTS.items())),
                       "visual_default_color": products.DEFAULT_COLOR}}


def identity_section(namespace, rec, obs) -> dict:
    return {"namespace": namespace,
            "assignment": [[o.observation_id, rec.assignment[o.observation_id]]
                           for o in sorted(obs, key=lambda o: o.observation_id)],
            "selections": [[f, rec.selection[f]] for f in sorted(rec.selection)]}


def compile_fixture(spec_path: Path, out: Path, namespace: str = "o3e-default", observation_order=None,
                    on_commit=None) -> dict:
    """observation_order: optional callable(list) -> list used by tests to permute adapter output.
    on_commit: optional callable(result) run INSIDE the output lock after the commit (e.g. the run log)."""
    out = Path(out)
    with OutputLock(out):
        purge_tmp(out)
        b = Builder(out)
        pcode = products.code_digest()          # REV-1: once per compile (product implementation identity)
        adapter = SyntheticAdapter(spec_path)
        frame = adapter.frame()
        obs = adapter.observations()
        rels = adapter.relations()
        if observation_order:
            obs = observation_order(list(obs))
            rels = observation_order(list(rels))
        for o in obs:
            if o.frame_digest != frame.digest:
                raise FrameError(f"observation {o.observation_id} in a different frame (no transformation in M0)")
        terms = terms_mod.TermsRegistry.load()
        terms_summary = terms_mod.gate(obs, rels, terms, terms_mod.M0_STEP_EFFECTS)

        ledger, _ = workspace.load_ledger(out, namespace)        # fail closed on a lost ledger
        rec = ledger.reconcile(obs)                                # validated before any decision is recorded
        by_fid = rec.geometry

        def fid_of(source_key):
            fid = ledger.fid_of(source_key)
            if fid is None or fid not in by_fid:
                raise IdentityError(f"relation references unknown feature {source_key}")
            return fid
        resolved_rels = sorted(((r, fid_of(r.over), fid_of(r.under)) for r in rels), key=lambda x: x[0].relation_id)

        # per-feature authoritative records (fine-grained incremental unit)
        feat_digests = {}
        for fid in sorted(by_fid):
            o = by_fid[fid]
            sup = rec.supporting.get(fid, [])
            inputs = {"feature_id": fid, "observation": o.observation_id, "frame": frame.digest,
                      "code": pcode}
            if sup:
                inputs["supporting"] = [s.observation_id for s in sup]
            d, _ = b.run(f"feature:{fid}", products.FEATURE_BUILDER_VERSION, inputs,
                         lambda o=o, fid=fid, sup=sup: products.feature_record(fid, o, frame.digest, sup))
            feat_digests[fid] = d
        feat_inputs = [[fid, feat_digests[fid]] for fid in sorted(feat_digests)]
        # Declared-input projections: a builder may read ONLY the fields its action key covers.
        geo = {fid: {"geometry": by_fid[fid].geometry_digest, "class": by_fid[fid].feature_class,
                     "kind": by_fid[fid].kind.value} for fid in by_fid}
        features_cache = {}

        def load_features(fields):
            if not features_cache:
                features_cache["v"] = [products.parse_feature(b.cas.get(feat_digests[f])) for f in sorted(feat_digests)]
            keep = ("feature_id", "positions_q", "triangles") + tuple(fields)
            return [{k: f[k] for k in keep} for f in features_cache["v"]]

        # ownership gate (reads geometry + class only)
        crossings = [Crossing(of, uf, r.min_clearance_mm, r.relation_id) for r, of, uf in resolved_rels]

        def run_ownership():
            claims = [Claim(f["feature_id"], f["class"], f["positions_q"], f["triangles"])
                      for f in load_features(["class"])]
            return canon.canonical_bytes(validate(claims, crossings, frame))          # exact gate, shipped quanta
        x_inputs = [[c.relation_id, c.over, c.under, c.min_clearance_mm] for c in crossings]
        own_in = [[f, geo[f]["geometry"], geo[f]["class"]] for f in sorted(geo)]
        own_d, own_k = b.run("ownership", VALIDATOR_VERSION, {"features": own_in, "crossings": x_inputs,
                                                              "frame": frame.digest,
                                                              "policy": DEFAULT_POLICY.to_record(),
                                                              "implementation": implementation_identity(),
                                                              "claim_rule": "every feature"}, run_ownership)
        report = json.loads(b.cas.get(own_d))
        if report["status"] != "OK":
            raise OwnershipError(report)

        prod = {}
        prod["features.arrow"] = b.run("features", products.FEATURES_BUILDER_VERSION,
                                       {"features": feat_inputs, "frame": frame.digest, "code": pcode},
                                       lambda: products.features_product([b.cas.get(feat_digests[f])
                                                                          for f in sorted(feat_digests)], frame))
        prod["ownership.json"] = (own_d, own_k)
        vis_in = [[f, geo[f]["geometry"], geo[f]["class"], geo[f]["kind"]] for f in sorted(geo)]
        prod["visual.glb"] = b.run("visual", products.VISUAL_BUILDER_VERSION,
                                   {"features": vis_in, "frame": frame.digest, "code": pcode,
                                    "palette": {"classes": products.PALETTE, "default": products.DEFAULT_COLOR}},
                                   lambda: products.visual_glb(load_features(["class", "kind"]), frame))
        col_in = [[f, geo[f]["geometry"], geo[f]["class"]] for f in sorted(geo)]
        prod["collision.o3col"] = b.run("collision", products.COLLISION_BUILDER_VERSION,
                                        {"features": col_in, "frame": frame.digest, "physics": products.PHYSICS,
                                         "code": pcode},
                                        lambda: products.collision_o3col(load_features(["class"]), frame))
        prov_inputs = {"features": [[fid, by_fid[fid].observation_id,
                                     [s.observation_id for s in rec.supporting.get(fid, [])], rec.selection.get(fid)]
                                    for fid in sorted(by_fid)],
                       "relations": [[r.relation_id, of, uf] for r, of, uf in resolved_rels],
                       "code": pcode}
        prod["provenance.json"] = b.run("provenance", products.PROVENANCE_BUILDER_VERSION, prov_inputs,
                                        lambda: products.provenance_doc(list(by_fid.items()), resolved_rels,
                                                                        rec.supporting, rec.selection))

        dep = dependency_identity(adapter, b, namespace, terms)
        manifest = dict(dep)
        manifest.update({
            "schema": "o3e.manifest", "schema_version": 1, "fixture": adapter.spec["name"],
            "frame": {"digest": frame.digest, "record": frame.to_record()},
            "identity": identity_section(namespace, rec, obs),
            "terms": terms_summary,
            "observations": sorted(o.observation_id for o in obs),
            "relations": [r.relation_id for r, _, _ in resolved_rels],
            "products": {name: {"digest": d, "size": b.cas.path(d).stat().st_size, "action_key": k}
                         for name, (d, k) in sorted(prod.items())},
        })
        assert set(manifest["products"]) == set(RELEASE_FILES)
        mhex = commit_generation(b, manifest, ledger)            # THE commit: release + ledger, one CURRENT write
        purge_tmp(out)
        cur = workspace.read_current(out)
        result = {"release": mhex, "release_dir": str(workspace.release_dir(out, cur)), "executed": b.executed,
                  "skipped": b.skipped, "features": len(by_fid), "stacked": len(report["stacked"]),
                  "ledger": cur.ledger, "created_ids": len(rec.created)}
        if on_commit:
            on_commit(result)
        return result


def verify(spec_path: Path, out: Path, namespace: str = "o3e-default") -> dict:
    """Verify ONE captured generation: CURRENT is read once; everything else comes from that immutable release."""
    try:
        cur = workspace.read_current(out)
    except StoreError as e:
        return {"status": "CORRUPT", "problems": [str(e)]}
    if cur is None:
        return {"status": "MISSING", "problems": ["no CURRENT release"]}
    rel = workspace.release_dir(out, cur)
    integ = verify_release(rel)
    if integ["status"] != "OK":
        return {"status": "CORRUPT", "problems": integ["problems"], "release": cur.release}
    manifest = integ["manifest"]
    if manifest["identity"]["ledger"]["digest"] != cur.ledger:
        return {"status": "CORRUPT", "problems": ["ledger digest in manifest != CURRENT"], "release": cur.release}
    adapter = SyntheticAdapter(spec_path)
    diffs = check_stale(manifest, dependency_identity(adapter, Builder(out), namespace))
    return {"status": "STALE" if diffs else "OK", "problems": diffs, "release": cur.release.split("~")[0]}


def write_run_log(out: Path, info: dict):
    """Non-authoritative timing record (never content-addressed)."""
    atomic_write_bytes(Path(out) / "runs" / "last_run.json", json.dumps(info, sort_keys=True, indent=1).encode())
