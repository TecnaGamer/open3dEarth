# USER DIRECTIVE 2026-12-06 (verbatim; authoritative). Licensing decisions after LIC-1. Condensed in DECISIONS.md decision X.

Continue TERR-3a, RUST-3 and DETAIL-1 without interruption.

Regarding LIC-1, make the following decisions.

## OpenStreetMap

Do not remove OpenStreetMap from the project.

OSM is an important long-term source for global geographic coverage and detailed reconstruction.

I am willing to distribute qualifying OSM-derived geographic databases under ODbL where necessary, provided all contributing source licenses are compatible.

The compiler's original software remains MIT-licensed.

Do not automatically place all geographic data, software, assets or independently derived products under ODbL.

## Further licensing investigation

The official ODbL section 4.6 permits offering either the derivative database or the alterations/method of making the alterations, including necessary additional contents.

Investigate whether our reproducible open-source compiler, pinned source snapshots, configuration, manifests and supplementary data could form a compliant method of distributing the required alterations.

Do not assume that publishing compiler source code alone satisfies this provision.

Also revisit the OSMF Collective Database Guideline.

It permits certain combinations involving references between OSM and non-OSM datasets. Physical separation and complete absence of cross-references are not universal requirements.

Relevant primary sources:

https://opendatacommons.org/licenses/odbl/1-0/

https://osmfoundation.org/wiki/Licence/Community_Guidelines/Collective_Database_Guideline_Guideline

https://osmfoundation.org/wiki/Licence/Community_Guidelines/Produced_Work_-_Guideline

Do not assume that our current products qualify as independent databases without further analysis.

I will conduct a focused external Deep Research investigation into this issue.

## Existing public gallery

Temporarily withdraw affected renders from the current public gallery until their redistribution obligations are established.

Preserve local copies.

Where practical, replace them with synthetic fixtures or independently verified compliant renders.

Do not rewrite Git history, force-push, delete important local artifacts or claim that removal from the current repository erases previous public distribution.

Continue publishing original compiler source code within the established publication policy.

## Attribution

Make appropriate Kartverket attribution mandatory whenever its data contributes to an output.

Kartverket's general terms are available at:

https://www.kartverket.no/en/api-and-data/terms-of-use

Continue verifying the exact Høydedata products and any additional terms.

Make AHN5 attribution mandatory whenever AHN5 is used.

Preserve all other applicable attribution requirements.

Eventually, generate attribution and licensing manifests automatically from the compiler's provenance records.

## Legal counsel

Do not incur legal expenses or contact organizations yet.

First narrow the remaining questions through public documentation and focused external research.

We can reconsider professional legal review before distributing the first substantial geographic products.

## Architectural direction

Preserve the ability to track independent source contributions, derived information, cross-source dependencies and applicable licenses.

Investigate separable distribution products where practical, but do not compromise physical coherence or redesign the reconstruction pipeline based on unverified legal assumptions.

An OSM-free demonstration region is worth testing as an alternative publication path, not as a replacement for OSM throughout the project.

## Development priority

Licensing research must not block unrelated compiler development.

Continue TERR-3, BRG-4, KERB-2, native migration and detail-ready geometry work.

Do not start another broad research phase.

Keep compiled geographic distribution blocked until its applicable obligations have been established.
