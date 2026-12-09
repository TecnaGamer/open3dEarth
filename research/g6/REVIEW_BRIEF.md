# G6 review brief, round 4 (user-approved extra round; reviewer of a different model family, e.g. Codex)

TASK: G6-REVIEW-4. Role: reviewer, read-only.
- Do not edit, commit, push or post.
- Write the verdict to `reviews/G6-REVIEW-codex-r4.md`: ACCEPT | ACCEPT-WITH-RESIDUALS | CHANGES-REQUIRED | BLOCKED |
  REJECT-DESIGN, with numbered findings, each with a severity and an AGENTS.md label.
- Earlier rounds: `reviews/G6-REVIEW-codex.md`, `-r2.md` and `-r3.md`, all CHANGES-REQUIRED.

## Round 4 changes only the two round-3 blockers (`compiler/adapters/beamng/DESIGN_G6.md` section 10, round-3 table)
1. Per-component base support now connects triangles through shared undirected EDGES (rounded vertex positions), not
   shared vertices.
   - Your tetrahedron touching the grounded cube at one vertex is refused, and new test L5b requires that.
   - The floating prism is refused; two grounded parts are admitted.
   - All 543 Fells + 7 Rotterdam real shells still pass (6 multi-component).
   - Evidence: `<data>/build/tmp/g6/comp4.py` and `comp4.log` (LOCAL-MEASURED).
2. AC8 now allows:
   - `lane_clearance` on every record newly evaluated by G7, including candidates G7 returns to kept;
   - `mesh` only on records whose final status is corrected, as `write_shapes` (`lidar_shapes.py` about 1710-1717)
     already does.

## Questions
1. Does edge connectivity close the borrowed-base class? Section 9 names a residual: an edge-connected surface with a
   raised underside, which needs an overhang the terrace mesher does not build. Is that acceptable as a residual?
2. Is AC8 now consistent with AC7 and with the producer and writer order?
3. Is anything else blocking, or is ACCEPT-WITH-RESIDUALS appropriate with the residuals in section 9 and in your
   round-3 list?

## Limits
- No downloads.
- No changes to `ownership_exact.py`, `validate/policy.py` or any gate value.
- Heavy runs go under `flock -w 1800 /tmp/o3e-heavy.lock nice -n 19`; Python that reads data runs with `-I`.
- Public repository: run `python3 tools/check_public_text.py` on your review file.
