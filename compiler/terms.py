"""Source terms records and the evidence-classification gate (M0-R07).

Authoritative ingestion requires, for every observation and relation:
  * provenance.terms: non-empty references "terms_id@version" that resolve in the versioned terms registry
    (compiler/terms/registry.json, a declared input whose digest is in the manifest);
  * licence_id == SPDX "AND" combination of the referenced records' licences (no free-text legal labels);
  * if a terms record covers provenance.source_id, that record is referenced (primary source terms present);
    a source covered by NO record is derived/generated data and can never be labelled OBSERVED;
  * every processing step is registered with an evidence effect; a step that INFERS caps the kind at
    INFERRED/PROCEDURAL/UNKNOWN, a PROCEDURAL step at PROCEDURAL/UNKNOWN. Unknown steps fail closed;
  * per attribute: a step that supplies a default or constructed value for an attribute (ATTRIBUTE_DEFAULT_STEPS)
    forbids an OBSERVED assertion of that attribute;
  * a record with a `products` list covers only those (source_id, sha256) products, as primary source and as
    contribution alike.
The step table is a floor: adapters may still downgrade (e.g. void-filled DTM heights); they can never upgrade.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from . import canon
from .observations import Kind, ProvenanceError

REGISTRY_PATH = Path(__file__).resolve().parent / "terms" / "registry.json"
EFFECTS = ("PRESERVES", "INFERS", "PROCEDURAL")
ALLOWED_KINDS = {"PRESERVES": {Kind.OBSERVED, Kind.INFERRED, Kind.PROCEDURAL, Kind.UNKNOWN},
                 "INFERS": {Kind.INFERRED, Kind.PROCEDURAL, Kind.UNKNOWN},
                 "PROCEDURAL": {Kind.PROCEDURAL, Kind.UNKNOWN}}

# step name -> the assertion whose value it supplies from a default or a rule instead of an observation
ATTRIBUTE_DEFAULT_STEPS = {"default-material": "surface", "default-height": "height", "osm-levels-height": "height",
                           "osm-class-width": "width", "osm-lanes-width": "width"}

# Steps used by the M0 synthetic path. Name = part of "name@version" before the last '@'; '*' suffix = prefix match.
M0_STEP_EFFECTS = {"synthetic.generate": "PRESERVES", "synthetic": "PRESERVES", "synthetic.infer-height": "INFERS",
                   "gen": "PRESERVES"}


# SRC-1: every record states its status. IN_USE = governs existing compile inputs (pre-SRC-1 shape);
# REGISTERED = licence read and usable on the record's conditions, not yet used by an adapter; UNPROVEN = recorded but
# not usable; EXCLUDED = explicit restriction. REGISTERED/UNPROVEN records carry the full catalogue fields below.
STATUSES = ("IN_USE", "REGISTERED", "UNPROVEN", "EXCLUDED")
CATALOGUE_STATUSES = ("REGISTERED", "UNPROVEN")
CLASSES = ("A", "B", "C", "D")       # research/places/maps1/codex-r2.md: A any use; B conditions; C restricted; D unresolved
PERMISSIONS = ("offline_compile", "derived_assets", "redistribute_compiled")
GRANTS = ("YES", "YES_WITH_CONDITIONS")
PERMISSION_VALUES = GRANTS + ("UNPROVEN", "NO")
LABELS = ("PUBLISHED", "LOCAL-MEASURED", "DEDUCED", "ESTIMATE", "HYPOTHESIS", "SPECULATION")
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}$")


def _text(v) -> bool:
    return isinstance(v, str) and bool(v.strip())


def _url(v) -> bool:
    return _text(v) and v.startswith(("https://", "http://"))


def check_record(r: dict) -> None:
    """Status and catalogue invariants of one terms record (SRC-1). Raises ProvenanceError."""
    tid = r.get("terms_id")
    if r.get("status") not in STATUSES:
        raise ProvenanceError(f"terms record {tid!r}: status must be one of {STATUSES}")
    if any(e.get("label") not in LABELS for e in r["evidence"]):
        raise ProvenanceError(f"terms record {tid!r}: evidence label not in {LABELS}")
    if r["status"] not in CATALOGUE_STATUSES:
        return
    q = r.get("licence_quote")
    if not (_text(r.get("licence_name")) and _url(r.get("licence_url")) and isinstance(q, dict) and _text(q.get("text"))
            and len(q["text"]) <= 600 and _url(q.get("url")) and _DATE.match(str(q.get("accessed", "")))
            and _text(q.get("read_by")) and _DATE.match(str(r.get("accessed", "")))):
        raise ProvenanceError(f"terms record {tid!r}: needs licence_name, licence_url, accessed and a licence_quote "
                              "(text up to 600 characters, page url, accessed date, read_by)")
    cls, perms, unproven = r.get("licence_class"), r.get("permissions"), r.get("unproven")
    if cls not in CLASSES:
        raise ProvenanceError(f"terms record {tid!r}: licence_class must be one of {CLASSES}")
    if not isinstance(perms, dict) or set(perms) != set(PERMISSIONS) or \
            any(v not in PERMISSION_VALUES for v in perms.values()):
        raise ProvenanceError(f"terms record {tid!r}: permissions must give {PERMISSIONS} each one of "
                              f"{PERMISSION_VALUES}")
    if not isinstance(unproven, list) or any(not isinstance(u, dict) or not _text(u.get("item"))
                                             or not set(u.get("blocks", [None])) <= set(PERMISSIONS)
                                             for u in unproven):
        raise ProvenanceError(f"terms record {tid!r}: unproven must list {{item, blocks}} with blocks in {PERMISSIONS}")
    granted = {k for k, v in perms.items() if v in GRANTS}
    blocked = {b for u in unproven for b in u["blocks"]}
    if granted & blocked:
        raise ProvenanceError(f"terms record {tid!r}: {sorted(granted & blocked)} marked usable but listed as UNPROVEN")
    if (r["status"] == "UNPROVEN" or cls in ("C", "D")) and granted:
        raise ProvenanceError(f"terms record {tid!r}: an UNPROVEN or class C/D record cannot grant {sorted(granted)}")
    if r["status"] == "UNPROVEN" and (r["sources"] or r["source_prefixes"]):
        raise ProvenanceError(f"terms record {tid!r}: an UNPROVEN record cannot govern sources")
    if r["status"] == "REGISTERED" and cls not in ("A", "B"):
        raise ProvenanceError(f"terms record {tid!r}: only class A or B can be REGISTERED")
    if not isinstance(r.get("required_notices"), list):
        raise ProvenanceError(f"terms record {tid!r}: required_notices must be a list")
    if cls == "B" and not (r.get("attribution_required") is True and _text(r.get("attribution"))
                           and perms["redistribute_compiled"] != "YES"):
        raise ProvenanceError(f"terms record {tid!r}: class B needs attribution_required, attribution wording and "
                              "conditional redistribution")
    if cls == "A" and r.get("attribution_required") is not False:
        raise ProvenanceError(f"terms record {tid!r}: class A means no mandatory attribution")


@dataclass(frozen=True)
class TermsRegistry:
    records: dict          # "terms_id@version" -> record
    digest: str

    @classmethod
    def load(cls, path: Path = REGISTRY_PATH) -> "TermsRegistry":
        raw = Path(path).read_bytes()
        rec = canon.migrate(json.loads(raw))
        out = {}
        for r in rec["records"]:
            for k in ("terms_id", "version", "licence_id", "synthetic", "sources", "source_prefixes", "evidence"):
                if k not in r:
                    raise ProvenanceError(f"terms record {r.get('terms_id')!r} lacks {k}")
            if not r["evidence"] or not all(e.get("ref") and e.get("label") for e in r["evidence"]):
                raise ProvenanceError(f"terms record {r['terms_id']} has no evidence references")
            check_record(r)
            if "products" in r:
                if r["source_prefixes"] or not r["products"] or \
                        any(x.get("source_id") not in r["sources"] or len(x.get("sha256", "")) != 64
                            or not x.get("label") or not x.get("basis") for x in r["products"]):
                    raise ProvenanceError(f"terms record {r['terms_id']}: products need listed source ids, sha256, "
                                          "label and basis, and no source prefixes")
            key = f"{r['terms_id']}@{r['version']}"
            if key in out:
                raise ProvenanceError(f"duplicate terms record {key}")
            out[key] = r
        return cls(out, canon.digest_bytes(raw))

    def covering(self, source_id: str) -> list:
        return sorted(k for k, r in self.records.items()
                      if source_id in r["sources"] or any(source_id.startswith(p) for p in r["source_prefixes"]))

    def check_product(self, source_id: str, digest: str, what: str):
        """A product-scoped record covers only its listed files. `digest` may be a prefix ("sha256:" + >= 12 hex)."""
        d = digest.removeprefix("sha256:")
        for t in self.covering(source_id):
            prods = self.records[t].get("products")
            if prods is not None and not (len(d) >= 12 and any(
                    x["source_id"] == source_id and x["sha256"].startswith(d) for x in prods)):
                raise ProvenanceError(f"UNKNOWN_TERMS: {what}: {t} has no evidence for {source_id} {digest}")

    def licence_for_source(self, source_id: str) -> str:
        return " AND ".join(sorted({self.records[t]["licence_id"] for t in self.terms_for_source(source_id)}))

    def terms_for_source(self, source_id: str) -> tuple:
        c = self.covering(source_id)
        if len(c) != 1:
            raise ProvenanceError(f"UNKNOWN_TERMS: source {source_id!r} is covered by {len(c)} terms records {c}")
        return (c[0],)


def _effect(step: str, table: dict) -> str:
    name = step.rsplit("@", 1)[0]
    if name in table:
        return table[name]
    for k, v in table.items():
        if k.endswith("*") and name.startswith(k[:-1]):
            return v
    raise ProvenanceError(f"UNKNOWN_PROCESSING_STEP: {step!r} has no registered evidence effect")


def check_provenance(p, kind: Kind, terms: TermsRegistry, steps: dict, what: str):
    if not p.terms:
        raise ProvenanceError(f"UNKNOWN_TERMS: {what} ({p.source_id}) references no terms record")
    recs = []
    for t in p.terms:
        if t not in terms.records:
            raise ProvenanceError(f"UNKNOWN_TERMS: {what} references unresolvable terms {t!r}")
        recs.append(terms.records[t])
    lic = " AND ".join(sorted({r["licence_id"] for r in recs}))
    if p.licence_id != lic:
        raise ProvenanceError(f"TERMS_LICENCE_MISMATCH: {what} licence_id {p.licence_id!r} != terms {lic!r}")
    cover = terms.covering(p.source_id)
    if cover and not set(cover) & set(p.terms):
        raise ProvenanceError(f"TERMS_SOURCE_MISMATCH: {what} source {p.source_id} is governed by {cover}")
    if not cover and kind == Kind.OBSERVED:
        raise ProvenanceError(f"MISLABELED_EVIDENCE: {what} from uncovered (derived) source {p.source_id} "
                              "labelled OBSERVED")
    used = [(p.source_id, p.source_version.split("; ")[-1])]
    for s in p.processing:
        if s.startswith("contrib:"):
            used += [tuple(c.split("@", 1)) for c in s[len("contrib:"):].rsplit("@", 1)[0].split(",")]
    for sid, digest in used:
        terms.check_product(sid, digest, what)
    for t, r in zip(p.terms, recs):                     # a product-scoped record is referenced only for its products
        if r.get("products") is not None and not any(t in terms.covering(sid) for sid, _ in used):
            raise ProvenanceError(f"UNKNOWN_TERMS: {what} references {t} without using any of its products")
    for s in p.processing:
        eff = _effect(s, steps)
        if kind not in ALLOWED_KINDS[eff]:
            raise ProvenanceError(f"MISLABELED_EVIDENCE: {what} labelled {kind.value} but step {s!r} {eff}")


def check_assertions(p, assertions, what: str):
    defaulted = {ATTRIBUTE_DEFAULT_STEPS.get(s.rsplit("@", 1)[0]): s for s in p.processing}
    for name, kind in assertions:
        if kind == Kind.OBSERVED and name in defaulted:
            raise ProvenanceError(f"MISLABELED_EVIDENCE: {what} asserts {name} OBSERVED but step "
                                  f"{defaulted[name]!r} supplies it")


def gate(observations, relations, terms: TermsRegistry, steps: dict) -> dict:
    """Fail closed unless every observation/relation carries resolvable terms and a consistent evidence label.
    Returns a canonical summary for the manifest."""
    used = set()
    for o in observations:
        check_provenance(o.provenance, o.kind, terms, steps, f"observation {o.source_key}")
        check_assertions(o.provenance, o.assertions, f"observation {o.source_key}")
        used |= set(o.provenance.terms)
    for r in relations:
        check_provenance(r.provenance, r.evidence, terms, steps, f"relation {r.over}->{r.under}")
        used |= set(r.provenance.terms)
    return {"registry_digest": terms.digest, "terms_used": sorted(used),
            "step_effects": canon.digest_obj(sorted(steps.items()))}
