"""VERIFY-3 V4: the typed REFUSAL VOCABULARY and the human-readable verdict report.

Every code a Violation can carry (and every ReleaseRefusal code) is listed here with its kind, a one-line meaning and the action it asks for. A test
(test_verify_v4) AST-scans the package and fails when a code is emitted that is not in VOCAB, so the vocabulary cannot drift.
Kinds:  REFUSE = a release or the Delta could not be decoded/validated (nothing was compared; never a pass)
        REJECT = both releases decoded and the comparison found a change the Delta does not allow."""
from __future__ import annotations

VOCAB = {
    # ---- REFUSE: release / structure ----
    "RELEASE_INVALID": ("REFUSE", "a release product is malformed or inconsistent", "regenerate the release; if it is fresh this is a compiler bug"),
    "ROUNDTRIP": ("REFUSE", "re-encoding the decoded product does not reproduce its bytes (a byte is unread, padded or non-canonical)", "the product was edited or written by another writer"),
    "FRAME": ("REFUSE", "a product's frame differs from the manifest frame", "products of two different frames were mixed"),
    "PRODUCT_SET": ("REFUSE", "the product set is not an admissible set (missing, extra, unknown or asymmetric product)", "rebuild the release with one profile"),
    "UNKNOWN_FILE": ("REFUSE", "a file in the release directory is not named by the manifest (or a named file is missing)", "remove the stray file / restore the product"),
    "MANIFEST_DIGEST": ("REFUSE", "a product's digest or size differs from the manifest (stale or half-written product)", "rebuild the release"),
    "MANIFEST_KEYS": ("REFUSE", "the manifest has an unknown or missing top-level key, or a malformed verification block", "use a manifest of schema o3e.manifest/1"),
    "MANIFEST_DERIVED": ("REFUSE", "a manifest field that is derived from the products contradicts them (observations, identity, relations, counts)", "the manifest and the products are not one build"),
    "ORPHAN_RECORD": ("REFUSE", "a record (node, surface, row, entry) names a feature that does not exist", "regenerate the release"),
    "DUPLICATE_RECORD": ("REFUSE", "two records share one owner (identity is the source key)", "regenerate the release"),
    "UNMAPPED_RECORD": ("REFUSE", "a record cannot be mapped to an owner", "regenerate the release"),
    "NO_IDENTITY": ("REFUSE", "a feature has no source key, so it has no identity", "regenerate the release"),
    "OWNER_SET": ("REJECT", "an owner exists in only one build, or a product's owners are not exactly the features it must cover", "a change created or removed an owner outside any Delta"),
    "GLB_MINMAX": ("REFUSE", "a stored accessor min/max disagrees with its data", "the GLB was edited"),
    "COLLISION_WELD": ("REFUSE", "the collision vertex table is not welded", "the collision file was edited"),
    "DECODER_ERROR": ("REFUSE", "a decoder failed with an unexpected error (fail closed)", "report with the release; never treat as a pass"),
    "DELTA_INVALID": ("REFUSE", "the Delta is malformed, unknown, overlapping or beyond its producer's ceiling", "fix the producer"),
    "RECORD_ORDER": ("REFUSE", "a sidecar list is not in the order its writer produces (order carries no information and is not free)", "the sidecar was edited or written by another writer"),
    "BASELINE": ("REJECT", "the baseline is not a flags-off build for this layer (experimental switch, or an ops input other than Delta.baseline_ops)", "rebuild the baseline with the baseline recipe"),
    "DELTA_BINDING": ("REJECT", "the Delta is not bound to the live recipe, the live producer closure or the layer's baseline ops", "re-declare the Delta with the current producer"),
    "CROSS_PRODUCT": ("REJECT", "the artefacts of one owner disagree (features, GLB, collision, provenance)", "a change was made in one artefact and not in the others"),
    "TIME_CAP": ("REFUSE", "the wall-clock cap was exceeded before a verdict", "re-run with a larger --time-cap or a cache"),
    # ---- REJECT: comparison ----
    "MANIFEST": ("REJECT", "a static manifest field (compiler, tools, builders, adapter, terms, region, frame) differs between the builds", "the two builds are not comparable"),
    "MANIFEST_CONFIG": ("REJECT", "config / inputs / identity namespace differ beyond the experimental switches", "the builds used different parameters or source data"),
    "DELTA_LAYER": ("REJECT", "the Delta names another layer than the one the layered build was compiled from", "the Delta belongs to another layer"),
    "UNCOVERED_CHANGE": ("REJECT", "a record changed that no Delta entry covers", "a change escaped its declared reach"),
    "LAW_FIELD": ("REJECT", "a field changed that the covering law does not free", "the layer changed something it may not"),
    "LAW_CLASS": ("REJECT", "an owner of another class is covered by the law", "the Delta selects the wrong owners"),
    "LAW_TOPOLOGY": ("REJECT", "vertex count or connectivity changed where only positions may move", "the change altered mesh topology"),
    "LAW_XY": ("REJECT", "a moved vertex changed horizontally beyond what its vertical move can cause (laws.horizontal_allowed_m)", "the change moved geometry sideways"),
    "LAW_REGION": ("REJECT", "a moved vertex lies outside the declared region", "the change reached beyond its region"),
    "LAW_BASE": ("REJECT", "a frozen base-level vertex moved", "the change moved a building's footing"),
    "LAW_SEAM": ("REJECT", "vertices coincident in the baseline are no longer coincident (a seam opened)", "a tile/feature seam broke"),
    "LAW_NOMOVE": ("REJECT", "a derived field changed on an owner with no moved vertex", "a derived value was changed without cause"),
    "LAW_DERIVED": ("REJECT", "a derived value changed beyond the bound its cause allows", "a derived value is not explained by the move"),
    "FREED_NOT_DERIVED": ("REJECT", "a field a law frees changed and the derivation that fixes its value was not performed", "report with the release (verifier defect)"),
    "FREED_REGISTRY": ("REFUSE", "the freed-field registry names a field with no derivation", "report this (verifier defect)"),
    "LAW_ERROR": ("REJECT", "a law could not decide (fail closed)", "report with the release"),
}


def vocabulary_rows():
    return [(c, k, m, a) for c, (k, m, a) in sorted(VOCAB.items())]


def explain(code: str) -> tuple:
    return VOCAB.get(code, ("REJECT", f"UNTYPED code {code} (not in the vocabulary)", "report this"))


def format_report(rec: dict, max_examples: int = 3) -> str:
    """rec = Verdict.to_record(): a fixed-layout plain-text report"""
    L = []
    st = rec["stats"]
    head = {"ACCEPT": "ACCEPT: every change is inside the declared Delta and obeys its law",
            "REJECT": "REJECT: the layered release changes something the Delta does not allow",
            "REFUSE": "REFUSE: the comparison could not be made (a release or the Delta is not acceptable input)"}[rec["status"]]
    L.append(head)
    L.append(f"  verdict {rec['digest']}")
    L.append(f"  mechanism {rec['mechanism']}")
    L.append(f"  delta {rec['delta']}")
    if "records" in st:
        L.append(f"  records {st['records']}  changed {st['changed']}  covered by the Delta {st['covered_changed']}  "
                 f"uncovered {st['changed'] - st['covered_changed']}")
        L.append("  per product (records / changed / covered):")
        for p, s in sorted(st["per_product"].items()):
            L.append(f"    {p:18s} {s['records']:>8d} {s['changed']:>8d} {s['covered']:>8d}")
    if st.get("manifest_free_changed"):
        L.append("  manifest fields free by definition that differ (reported, not compared): " + ", ".join(st["manifest_free_changed"]))
    vs = rec["violations"]
    if vs:
        by = {}
        for v in vs:
            by.setdefault(v["code"], []).append(v)
        L.append(f"  {len(vs)} violation(s) in {len(by)} class(es):")
        for code, lst in sorted(by.items(), key=lambda kv: (-len(kv[1]), kv[0])):
            kind, meaning, action = explain(code)
            L.append(f"  [{kind}] {code} x{len(lst)}: {meaning}. Action: {action}.")
            for v in lst[:max_examples]:
                L.append(f"      {v['product']} {'/'.join(str(x) for x in v['owner'])} {v['field']}: {v['detail'][:160]}")
            if len(lst) > max_examples:
                L.append(f"      ... {len(lst) - max_examples} more")
    if "timing_s" in rec:
        L.append(f"  time {rec['timing_s']} s (load {rec.get('load_s')} s)  cache {rec.get('meta', {}).get('cache', '-')}")
    return "\n".join(L)


def format_recheck(r) -> str:
    return f"RECHECK {r.status}: {r.detail}"
