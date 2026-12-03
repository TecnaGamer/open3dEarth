"""Source terms records and the evidence-classification gate (M0-R07).

Authoritative ingestion requires, for every observation and relation:
  * provenance.terms: non-empty references "terms_id@version" that resolve in the versioned terms registry
    (compiler/terms/registry.json, a declared input whose digest is in the manifest);
  * licence_id == SPDX "AND" combination of the referenced records' licences (no free-text legal labels);
  * if a terms record covers provenance.source_id, that record is referenced (primary source terms present);
    a source covered by NO record is derived/generated data and can never be labelled OBSERVED;
  * every processing step is registered with an evidence effect; a step that INFERS caps the kind at
    INFERRED/PROCEDURAL/UNKNOWN, a PROCEDURAL step at PROCEDURAL/UNKNOWN. Unknown steps fail closed.
The step table is a floor: adapters may still downgrade (e.g. void-filled DTM heights); they can never upgrade.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from . import canon
from .observations import Kind, ProvenanceError

REGISTRY_PATH = Path(__file__).resolve().parent / "terms" / "registry.json"
EFFECTS = ("PRESERVES", "INFERS", "PROCEDURAL")
ALLOWED_KINDS = {"PRESERVES": {Kind.OBSERVED, Kind.INFERRED, Kind.PROCEDURAL, Kind.UNKNOWN},
                 "INFERS": {Kind.INFERRED, Kind.PROCEDURAL, Kind.UNKNOWN},
                 "PROCEDURAL": {Kind.PROCEDURAL, Kind.UNKNOWN}}

# Steps used by the M0 synthetic path. Name = part of "name@version" before the last '@'; '*' suffix = prefix match.
M0_STEP_EFFECTS = {"synthetic.generate": "PRESERVES", "synthetic": "PRESERVES", "synthetic.infer-height": "INFERS",
                   "gen": "PRESERVES"}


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
            key = f"{r['terms_id']}@{r['version']}"
            if key in out:
                raise ProvenanceError(f"duplicate terms record {key}")
            out[key] = r
        return cls(out, canon.digest_bytes(raw))

    def covering(self, source_id: str) -> list:
        return sorted(k for k, r in self.records.items()
                      if source_id in r["sources"] or any(source_id.startswith(p) for p in r["source_prefixes"]))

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
    for s in p.processing:
        eff = _effect(s, steps)
        if kind not in ALLOWED_KINDS[eff]:
            raise ProvenanceError(f"MISLABELED_EVIDENCE: {what} labelled {kind.value} but step {s!r} {eff}")


def gate(observations, relations, terms: TermsRegistry, steps: dict) -> dict:
    """Fail closed unless every observation/relation carries resolvable terms and a consistent evidence label.
    Returns a canonical summary for the manifest."""
    used = set()
    for o in observations:
        check_provenance(o.provenance, o.kind, terms, steps, f"observation {o.source_key}")
        used |= set(o.provenance.terms)
    for r in relations:
        check_provenance(r.provenance, r.evidence, terms, steps, f"relation {r.over}->{r.under}")
        used |= set(r.provenance.terms)
    return {"registry_digest": terms.digest, "terms_used": sorted(used),
            "step_effects": canon.digest_obj(sorted(steps.items()))}
