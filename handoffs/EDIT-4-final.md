# EDIT-4 final hand-back (design only)
- Deliverable: research/places/edit4/DESIGN.md (10 sections; no code, no commits).
- Core: correction = derived record join(op, layer-free baseline decision) per (release hash, generator version, params hash); evaluation always on the layer-free build; record schema o3e.correction/1 in <data>/corrections (not in repo); denylist in <data>/private (mandatory arg, verifier, no counts, small-cell rule).
- Stage 1: exposure-normalised groups, HL/sign/Wilcoxon exact, BH + Bonferroni, author caps, concentration flags, measured-lidar concordance; tests T1-T12 with planted bias, noise, vandal, hot-spot, denylist, reproducibility, mutation set.
- Stage 2: registry of real parameters with file:line (T/H/X classes), place-held-out leave-one-place-out, hard regression guards on unedited features, proposals only, params-hash rollback.
- Honest power (LOCAL-MEASURED exact binomial): n=5 same-sign p=0.031, ~24% power vs 75% asymmetry; after 20-group correction nothing at n<12. A handful of edits = descriptive only + regression fixtures.
- Not authorised list in section 6; owner decisions in section 9 (9 items, incl. tuning_use terms permission, denylist buffers, registry classes).
- Caveats: file:line values are reads of 2026-12-12; ODbL derivative-work status of aggregates is HYPOTHESIS/unanswered; generator-agent edits non-independent.
