"""VERIFY-2 V2: the comparison engine verify(baseline_release, layered_release, delta) -> Verdict (DESIGN.md 3.5).

Statuses: ACCEPT (every record of every product is bit-equal outside the Delta and every covered change satisfies its law),
REJECT (a decoded comparison found violations), REFUSE (a release or the Delta could not be decoded/validated: never a pass). There is no skip path:
every decoder exception, unsupported structure, owner-set difference, unknown file or exceeded time cap ends in REFUSE/REJECT. The engine reads ONLY
the released bytes (through release.py) and the Delta; it never reads compiler internals and never derives expected values."""
from __future__ import annotations

import hashlib
import time
from pathlib import Path
from dataclasses import dataclass, field

import numpy as np

from .. import canon
from . import release as R
from .delta import Delta, DeltaError
from .laws import LAWS, Ctx, Violation, registry_problems, unrun_derivations

TIME_CAP_S = 600.0
import re
_DIGEST_RE = re.compile(r"^sha256:[0-9a-f]{64}$")


def mechanism_digest() -> str:
    """V4: the structural import-closure digest of the ONE ENTRYPOINTS list (admission.py) + runtime identity; no hand list, no package-source hash"""
    from . import admission
    return admission.mechanism_digest()


# ---- manifest: what is compared, what is free, and why --------------------------------------------------------------------------------------
# config keys that differ BY CONSTRUCTION between a baseline and an experimental build: `ops` and `step_effects` (code digests of the ops layer's own
# steps, bound by the product comparison), the `ops` entry of `declarations`, and the region switches that enable an experimental family.
CONFIG_BY_CONSTRUCTION = frozenset({"ops", "step_effects"})
SWITCH_PARAMS = frozenset({"terrain_sculpt"})
MANIFEST_FREE_DOC = {
    "scene.digest": "CAS key of the encoded scene: a function of the ops; the scene's content is the product set, which is compared",
    "scene.report(rest)": "build-internal report (the in-memory twin of the products; only feature_counts is derivable and is checked per release)",
    "identity.ledger": "workspace history (obs -> feature id serials); ledger.json is re-hashed; ids are normalised away (identity = source key)",
    "adapter.version.code": "code digest of the adapters/steps of this build (the mechanism that produced it is pinned elsewhere: the verdict's mechanism digest)",
    "terms.step_effects": "evidence effect table of the ops steps; equals config.step_effects (checked per release)",
    "config.ops": "code digest of ops/merge.py + its closure at build time",
    "products.action_key": "build-action cache key of each product (a function of the action's inputs and code, not a property of the bytes); the bytes are compared",
    "inputs.ops": "the ops input entry (the layer itself; its digest is reported and bound to Delta.layer when that is a digest)",
}


def _same(a, b) -> bool:
    """equality by canonical digest (type-exact: True != 1 != 1.0)"""
    return canon.digest_obj(a) == canon.digest_obj(b)


def manifest_violations(m0: dict, m1: dict) -> list:
    """config / inputs / identity.namespace+selections of the two builds: every key equal except the declared by-construction set."""
    out = []

    def add(field, detail):
        out.append(Violation("MANIFEST_CONFIG", "manifest.json", ("G", "manifest"), field, detail))
    c0, c1 = dict(m0["config"]), dict(m1["config"])
    for k in CONFIG_BY_CONSTRUCTION:
        c0.pop(k, None)
        c1.pop(k, None)
    for part, drop in (("params", SWITCH_PARAMS), ("declarations", {"ops"})):
        d0, d1 = dict(c0.pop(part, {}) or {}), dict(c1.pop(part, {}) or {})
        for k in drop:
            d0.pop(k, None)
            d1.pop(k, None)
        for k in sorted(set(d0) | set(d1)):
            if (k in d0) != (k in d1) or not _same(d0.get(k), d1.get(k)):
                add(f"config.{part}.{k}", "differs between the builds (only the experimental switches and the ops entry may differ)")
    for k in sorted(set(c0) | set(c1)):
        if not _same(c0.get(k), c1.get(k)):
            add(f"config.{k}", "differs between the builds")
    # names are unique per manifest (release.load_manifest refuses duplicates); entries are compared by canonical digest (True != 1), order by the name sequence
    i0 = {i["name"]: i for i in m0["inputs"] if i["name"] != "ops"}
    i1 = {i["name"]: i for i in m1["inputs"] if i["name"] != "ops"}
    for k in sorted(set(i0) | set(i1)):
        if (k in i0) != (k in i1) or not _same(i0.get(k), i1.get(k)):
            add(f"inputs.{k}", "input differs between the builds (different source data, or an input added/dropped)")
    if list(i0) != list(i1):
        add("inputs", "the input list is in another order in the two builds")
    for k in ("namespace", "selections"):
        if not _same(m0["identity"].get(k), m1["identity"].get(k)):
            add(f"identity.{k}", "differs between the builds")
    return out


def binding_violations(delta, r0, r1, layer_bytes=None) -> list:
    """H3: the Delta, the baseline and the layered build are bound to ONE recipe and ONE layer, in every form of the Delta (also the empty one).
      * Delta.layer is "none" iff the layered build has no ops input, else exactly its digest (any other string, including a label, is a violation);
      * the baseline has no experimental switch, and its ops input equals Delta.baseline_ops ("none" = no ops input and no ops declaration);
      * a non-empty Delta carries the live recipe digest and (for every producer with a module) the live producer closure digest;
      * with the layer ops in hand, Delta.baseline_ops is the digest of the recipe's baseline layer."""
    from . import admission, ceilings, recipe
    out = []

    def add(code, field, detail):
        out.append(Violation(code, "manifest.json", ("G", "manifest"), field, detail))
    ops1 = [i for i in r1.manifest["inputs"] if i["name"] == "ops"]
    ops0 = [i for i in r0.manifest["inputs"] if i["name"] == "ops"]
    if delta.layer == "none":
        if ops1:
            add("DELTA_LAYER", "inputs.ops", "Delta.layer is none but the layered build has an ops input")
    elif not _DIGEST_RE.match(delta.layer) or len(ops1) != 1 or ops1[0].get("digest") != delta.layer:
        add("DELTA_LAYER", "inputs.ops", "Delta.layer is not the digest of the layered build's ops input")
    p0 = (r0.manifest["config"].get("params") or {}) if isinstance(r0.manifest["config"], dict) else {}
    decl0 = (r0.manifest["config"].get("declarations") or {}) if isinstance(r0.manifest["config"], dict) else {}
    for k in sorted(SWITCH_PARAMS & set(p0)):
        add("BASELINE", f"config.params.{k}", "the baseline carries the experimental switch: it is not a flags-off build")
    if delta.baseline_ops == "none":
        if ops0 or decl0.get("ops") is not None:
            add("BASELINE", "inputs.ops", "Delta.baseline_ops is none but the baseline has an ops input or declaration (an experiment may already be inside it)")
    elif not _DIGEST_RE.match(delta.baseline_ops) or len(ops0) != 1 or ops0[0].get("digest") != delta.baseline_ops:
        add("BASELINE", "inputs.ops", "the baseline's ops input is not the one Delta.baseline_ops names")
    if delta.entries or delta.baseline_recipe != "none":
        if delta.baseline_recipe != recipe.digest():
            add("DELTA_BINDING", "baseline_recipe", f"Delta.baseline_recipe {delta.baseline_recipe} is not the live recipe digest {recipe.digest()}")
    name = delta.producer["name"]
    if name not in ("none", "test"):
        live = admission.producer_closure_digest(name)
        if delta.producer["closure_digest"] != live:
            add("DELTA_BINDING", "producer.closure_digest", f"Delta.producer.closure_digest {delta.producer['closure_digest']} is not the live closure of {name} ({live})")
    if layer_bytes is not None:
        try:
            want = recipe.baseline_ops_digest(layer_bytes.decode("utf-8"))
        except Exception as e:                                                  # noqa: BLE001
            want = f"unreadable layer ({type(e).__name__})"
        if delta.baseline_ops != want:
            add("DELTA_BINDING", "baseline_ops", f"Delta.baseline_ops {delta.baseline_ops} is not the recipe's baseline layer of the given layer ops ({want})")
    return out


@dataclass
class Verdict:
    status: str
    violations: list = field(default_factory=list)
    stats: dict = field(default_factory=dict)
    delta_digest: str = ""
    timing_s: float = 0.0
    load_s: float = 0.0
    meta: dict = field(default_factory=dict)        # run facts that are NOT part of the verdict digest (cache hit/miss, timings)
    bound: dict = field(default_factory=dict)       # L10: the manifest core digests the verdict was made for (part of the verdict digest)

    @property
    def ok(self):
        return self.status == "ACCEPT"

    def to_record(self, with_timing=True):
        r = {"status": self.status, "violations": [v.to_record() for v in self.violations], "stats": self.stats, "delta": self.delta_digest,
             "mechanism": mechanism_digest(), "bound": self.bound}
        r["digest"] = canon.digest_obj(r)
        if with_timing:
            r["timing_s"] = round(self.timing_s, 3)
            r["load_s"] = round(self.load_s, 3)
            r["meta"] = self.meta
        return r

    def digest(self):
        return self.to_record(False)["digest"]


def _load(x, cache_dir=None, stats=None, deadline=None):
    if isinstance(x, R.Release):
        return x
    if cache_dir is not None:
        from . import cache
        return cache.load(x, cache_dir, stats=stats, deadline=deadline)
    return R.load_release(x, deadline)


def _array_loc(rec0, rec1, f):
    v0, v1 = rec0.values.get(f), rec1.values.get(f)
    if isinstance(v0, np.ndarray) and isinstance(v1, np.ndarray):
        if v0.shape != v1.shape:
            return f"shape {v0.shape} -> {v1.shape}"
        a, b = np.ascontiguousarray(v0), np.ascontiguousarray(v1)
        d = (a.view(np.uint8).reshape(len(a), -1) != b.view(np.uint8).reshape(len(b), -1)).any(axis=1) if a.ndim >= 1 and len(a) else np.zeros(0, bool)
        if d.any():
            i = int(np.flatnonzero(d)[0])
            return f"first differing index {i} ({int(d.sum())} of {len(d)} rows): {a[i].tolist()} -> {b[i].tolist()}"
    return ""


class TimeCap(Exception):
    pass


def _resolve(delta, r0, ctx, deadline=None):
    """-> {(product, owner): entry index}; refuses (DeltaError) when two entries cover one (owner, product)"""
    cover = {}
    for i, e in enumerate(delta.entries):
        law = LAWS[e.law]
        prods = e.products or tuple(sorted(law.free_products))
        s = e.selector
        if "report" in s:
            owners = {o for (p_, o) in r0.records if p_ == s["report"] and o[:2] in (("R", "stacked"), ("R", "stats"))}
        elif "keys" in s:
            owners = {("F", c, f"{src}\x1f{k}") for c, src, k in s["keys"]}
            owners = {o for o in owners if ("features.arrow", o) in r0.records}
        else:
            import shapely
            from .delta import geom_m
            poly = geom_m(s["polygon_mm"])
            shapely.prepare(poly)
            owners = set()
            for n_o, o in enumerate(r0.owners("features.arrow")):
                if deadline is not None and n_o % 500 == 499 and time.time() > deadline:
                    raise TimeCap()
                if o[1] not in s["classes"]:
                    continue
                q = r0.records[("features.arrow", o)].values["positions_q"].reshape(-1, 3)
                if len(q):
                    e3 = ctx.enu("features.arrow", q)
                    if shapely.intersects_xy(poly, e3[:, 0], e3[:, 1]).any():
                        owners.add(o)
        for o in owners:
            for p in prods:
                if (p, o) in cover:
                    raise DeltaError(f"owner {R.owner_str(o)} product {p} is covered by entries {cover[(p, o)]} and {i} (overlap)")
                cover[(p, o)] = i
    return cover


def verify(baseline, layered, delta=None, time_cap_s: float = TIME_CAP_S, cache_dir=None, layer_ops=None) -> Verdict:
    t0 = time.time()
    delta = delta if delta is not None else Delta.empty()
    v = Verdict("REFUSE", delta_digest=delta.digest())
    viol = []

    def done(status):
        v.status = status
        v.violations = sorted(viol, key=Violation.key)
        v.timing_s = time.time() - t0
        return v

    def timeout():
        if time.time() - t0 > time_cap_s:
            viol.append(Violation("TIME_CAP", "-", ("G", "verify"), "-", f"wall-clock cap {time_cap_s}s exceeded"))
            return True
        return False

    try:
        cstat = {}
        r0 = _load(baseline, cache_dir, cstat, t0 + time_cap_s)
        c0 = cstat.pop("cache", "-")
        r1 = _load(layered, cache_dir, cstat, t0 + time_cap_s)
        v.meta["cache"] = {"baseline": c0, "layered": cstat.get("cache", "-")} if cache_dir is not None else "off"
    except R.ReleaseRefusal as e:
        viol.append(Violation(e.code, e.product, ("G", "release"), "-", e.detail))
        return done("REFUSE")
    except Exception as e:                                                   # noqa: BLE001 fail closed: an undecodable release is never a pass
        viol.append(Violation("DECODER_ERROR", "-", ("G", "release"), "-", f"{type(e).__name__}: {e}"))
        return done("REFUSE")
    v.load_s = time.time() - t0
    probs = registry_problems()
    if probs:                                                                # S1: a freed field without a derivation is a refusal, never a pass
        viol += [Violation("FREED_REGISTRY", "-", ("G", "laws"), "-", p) for p in probs]
        return done("REFUSE")
    v.bound = {"baseline": r0.manifest_core_digest, "layered": r1.manifest_core_digest}
    # structure: products, frame, manifest static part
    if r0.products != r1.products:
        viol.append(Violation("PRODUCT_SET", "-", ("G", "manifest"), "products", f"{sorted(r0.products)} != {sorted(r1.products)}"))
        return done("REJECT")
    if r0.frame_digest != r1.frame_digest or r0.frame_record != r1.frame_record:
        viol.append(Violation("FRAME", "manifest.json", ("G", "manifest"), "frame", f"frame digest {r0.frame_digest} != {r1.frame_digest}"))
        return done("REJECT")
    for k in R.MANIFEST_STATIC:
        if not _same(r0.manifest_static[k], r1.manifest_static[k]):          # digest, not ==: True == 1 == 1.0 in Python
            viol.append(Violation("MANIFEST", "manifest.json", ("G", "manifest"), k, "differs between the two builds"))
    viol += manifest_violations(r0.manifest, r1.manifest)
    v.stats["manifest_free_changed"] = sorted(k for k in r0.manifest_free if r0.manifest_free[k] != r1.manifest_free[k])
    layer_bytes = None
    if layer_ops is not None:
        try:
            layer_bytes = layer_ops if isinstance(layer_ops, (bytes, bytearray)) else Path(layer_ops).read_bytes()
        except OSError as e:
            viol.append(Violation("DELTA_INVALID", "-", ("G", "delta"), "-", f"the layer ops cannot be read ({e})"))
            return done("REFUSE")
    viol += binding_violations(delta, r0, r1, layer_bytes)
    from . import ceilings
    probs = ceilings.check(delta, r1, layer_bytes)
    if probs:
        viol += [Violation("DELTA_INVALID", "-", ("G", "delta"), "-", p) for p in probs]
        return done("REFUSE")
    try:
        ctx = Ctx(r0, r1)
        cover = _resolve(delta, r0, ctx, t0 + time_cap_s)
    except TimeCap:
        viol.append(Violation("TIME_CAP", "-", ("G", "verify"), "-", f"wall-clock cap {time_cap_s}s exceeded while resolving the Delta"))
        return done("REFUSE")
    except DeltaError as e:
        viol.append(Violation("DELTA_INVALID", "-", ("G", "delta"), "-", str(e)))
        return done("REFUSE")
    keys = set(r0.records) | set(r1.records)
    changed, covered_n = 0, 0
    per_product = {}
    covered_owners = {}
    for n_seen, (product, owner) in enumerate(sorted(keys, key=lambda k: (k[0], k[1]))):
        if n_seen % 10000 == 9999 and timeout():                              # L6: the cap also bounds the uncovered comparison
            return done("REFUSE")
        a, b = r0.records.get((product, owner)), r1.records.get((product, owner))
        pp = per_product.setdefault(product, {"records": 0, "changed": 0, "covered": 0})
        if a is None or b is None:
            viol.append(Violation("OWNER_SET", product, owner, "-", "owner exists only in the " + ("layered" if a is None else "baseline") + " build"))
            continue
        pp["records"] += 1
        if a.digest() == b.digest():
            continue
        changed += 1
        pp["changed"] += 1
        ei = cover.get((product, owner))
        if ei is None:
            diff = sorted(k for k in set(a.fields) | set(b.fields) if a.fields.get(k) != b.fields.get(k))
            loc = "; ".join(f"{f}: {_array_loc(a, b, f)}" if _array_loc(a, b, f) else f for f in diff[:4])
            viol.append(Violation("UNCOVERED_CHANGE", product, owner, ",".join(diff[:6]), f"changed outside the Delta ({loc})"))
            continue
        covered_n += 1
        pp["covered"] += 1
        e = delta.entries[ei]
        covered_owners.setdefault(ei, []).append(owner)
        try:
            viol += LAWS[e.law].check(ctx, owner, product, a, b, e.params)
        except Exception as ex:                                              # noqa: BLE001 a law that cannot decide refuses
            viol.append(Violation("LAW_ERROR", product, owner, "-", f"{type(ex).__name__}: {ex}"))
        if timeout():
            return done("REFUSE")
    for ei, owners in sorted(covered_owners.items()):
        e = delta.entries[ei]
        try:
            viol += LAWS[e.law].post(ctx, [(o, ei) for o in sorted(set(owners))], None)
        except Exception as ex:                                              # noqa: BLE001
            viol.append(Violation("LAW_ERROR", "-", ("G", "post"), "-", f"{type(ex).__name__}: {ex}"))
        for o in sorted(set(owners)):                                        # M2: the artefacts of every covered owner show the same geometry
            if o[0] == "F":
                if timeout():
                    return done("REFUSE")
                try:
                    viol += LAWS[e.law].cross(ctx, o, e.params)
                except Exception as ex:                                      # noqa: BLE001
                    viol.append(Violation("LAW_ERROR", "-", o, "-", f"cross-product: {type(ex).__name__}: {ex}"))
    viol += unrun_derivations(ctx)                                           # S1: a freed field that changed must have had its derivation performed
    if timeout():
        return done("REFUSE")
    v.stats.update({"records": len(keys), "changed": changed, "covered_changed": covered_n, "per_product": per_product,
                    "roundtrip": sorted(set(r0.roundtrip) & set(r1.roundtrip)), "ledger": "exempt (workspace history, not a product; digest re-hashed)",
                    "cross_product_skipped": sorted(R.owner_str(o) for o in ctx.skipped),
                    "derivations": sorted({n for _, n in ctx.ran})})
    return done("REJECT" if viol else "ACCEPT")
