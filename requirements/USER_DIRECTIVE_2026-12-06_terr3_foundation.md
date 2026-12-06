# USER DIRECTIVE 2026-12-06 (verbatim; authoritative). Saved first per feedback rule; condensed tracking in DECISIONS.md decision W and BACKLOG.md.

Continue active development. I agree that TERR-3 is the highest immediate priority.

## TERR-3: Foundational transportation and terrain reconstruction

The recurring interactions between bridge geometry, road heights, terrain, kerbs and adjacent features are concerning.

I do not want to repeat BeamNG.Earth's historical pattern of accumulating grading corrections and special cases.

Establish a shared, authoritative mechanism for reconstructing road surfaces and their relationship to surrounding terrain.

Account for:

- Longitudinal road profiles.
- Cross-sectional geometry.
- Banking and crossfall.
- Measured road and terrain elevations.
- Vertical curves and grade continuity.
- Connected road boundaries.
- Junctions and merging corridors.
- Bridge approaches.
- Tunnel portals.
- Clearance constraints.
- Cuttings, embankments and retaining walls.
- Local terrain reconciliation.

Do not simply drape transportation surfaces over the existing terrain.

Do not globally flatten or excessively smooth terrain to accommodate roads.

Preserve reliable observations and explicitly identify inferred geometry.

Use appropriate design constraints as priors, not as excuses to overwrite genuine real-world geometry.

Evaluate whether our reference-line model can become a shared transportation-corridor mechanism rather than a bridge-only exception.

Do not require a monolithic optimization solver if a simpler shared-constraint mechanism achieves the necessary results.

## Validate the slope problem

Investigate the reported Bergen drivable slope distribution.

Distinguish:

- Longitudinal road grade.
- Lateral crossfall.
- Maximum local surface slope.
- Non-drivable structural faces.
- Genuine steep roads.
- Reconstruction artifacts.
- Degenerate or poorly conditioned triangles.

Ensure percentages and angles are reported consistently.

Report affected road classes, area, lengths and geographic locations.

Do not simply clamp grades to make validation pass.

Fix the underlying reconstruction behavior.

## BRG-4 and KERB-2

Continue bridge-complex and kerb work after establishing the relevant TERR-3 contracts.

A bridge complex must not repair its own geometry at the expense of neighboring transportation surfaces.

Evaluate connected approaches, junctions, other structures and terrain together.

Do not treat exact ownership acceptance as proof of physical completeness, clearance or drivability.

Keep experimental implementations opt-in until their regressions are understood.

## Rust implementation

Continue RUST-3 in parallel where dependencies permit.

Proceed with the native box sweep, classification and other measured bottlenecks.

Establish a clear acceptance and switchover path toward making the native implementation authoritative.

Use Python as a reference during migration, rather than maintaining two permanent production implementations.

Measure CPU time, wall time, peak memory, data copying and correctness separately.

Investigate algorithmic improvements alongside native migration.

Avoid attributing increased CPU time entirely to machine contention without evidence.

Continue respecting the existing shared-machine rules.

## Detail-ready architecture

Begin a small independent DETAIL-1 experiment if resources permit.

I suggest a manhole and a synthetic pothole fixture.

Use these to test:

- Surface-attached feature identity.
- Sub-feature provenance.
- Reusable asset placement.
- Localized modifications to authoritative geometry.
- Collision correctness.
- Material boundaries.
- Deterministic reconstruction.
- Incremental rebuilding.

This is not a request to populate the entire world with microscopic detail immediately.

The purpose is to ensure our architecture can support the eventual AAA-level quality target.

## Licensing

Continue investigating the unresolved licensing questions using exact dataset versions and publisher terms.

Do not publish compiled geographic products or new affected renders until the applicable redistribution requirements are established.

Public source-code development may continue within our existing publication policy.

Prepare a concise licensing decision summary covering ODbL, Norwegian height data and AHN5 attribution.

## BeamNG.Earth reference

The official repository URL is:

https://github.com/TecnaGamer/BeamNG.Earth

It remains a read-only reference.

## Next integrated showcase

After the relevant fixes, compile both regions again.

Provide:

- Updated baseline and ground-level screenshots.
- Road grade distributions.
- Bridge acceptance and rejection reasons.
- Landing continuity.
- Clearance and coverage results.
- Kerb regression results.
- Compilation CPU and wall time.
- Peak memory.
- Compressed and uncompressed artifact sizes.
- Rust performance and correctness measurements.

Do not prioritize viewer-specific rendering improvements.

Continue autonomous development and do not stop for routine approvals.

If TERR-3 exposes a genuinely consequential research gap, prepare a focused Deep Research assignment for me while continuing other independent work.

Do not restart broad research.

The objective is to establish a robust transportation foundation that supports increasingly detailed reconstruction without accumulating the same systemic problems we experienced in BeamNG.Earth.
