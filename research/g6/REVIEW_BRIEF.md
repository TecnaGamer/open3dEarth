# G6 review brief, round 3 (final round; independent reviewer of a different model family, e.g. Codex)

TASK: G6-REVIEW-3. Role: reviewer, read-only.
- Do not edit, commit, push or post.
- Write the verdict to `reviews/G6-REVIEW-codex-r3.md`: ACCEPT | ACCEPT-WITH-RESIDUALS | CHANGES-REQUIRED | BLOCKED |
  REJECT-DESIGN, with numbered findings, each with a severity and an AGENTS.md label.
- Earlier rounds: `reviews/G6-REVIEW-codex.md` and `reviews/G6-REVIEW-codex-r2.md`, both CHANGES-REQUIRED.
- This is the last round under the dual-agent method. Name any residual explicitly rather than leaving it implied.
- Re-derive what you can.

## What changed in round 3 (`compiler/adapters/beamng/DESIGN_G6.md`, section 10, round-2 table)
1. Base support is now per connected component: own min z at the base, own non-empty cap, roof plan and cap plan
   within `w`, no area floor. Your floating-prism fixture is refused; grounded multipart shells are admitted.
2. AC1 across representations: the producer also runs the OLD area test on unrounded V (b_raw).
   `footprint_change_m2` keeps its unrounded meaning, and the serialized value is a new field. Your 1 x 37 m case is
   test P11.
3. The general snap-rounding bound and the GEOS-version claim are WITHDRAWN.
   - The float evaluation is now explicit `grid_size=0`.
   - New sweep 2 runs through the real `_poly_of_tris` path: 6 families (concave, holes/rings, reverse direction,
     near-parallel wedge). Each evaluation is scored separately.
4. AC6 compares the common shipped-geometry verdict with the code's parameters. The loader never reads G6 values from
   the file (L7). AC8 lists every normalised field and the sha256-pin updates. There is a per-fixture fail-first
   table.

## Read
- AGENTS.md;
- DESIGN_G6.md (all of it; sections 4.1, 4.5, 7, 8 and 10 changed);
- both earlier reviews;
- `lidar_shapes.py`: `_poly_of_tris`, `released_buildings`, `assess` G6 lines (about 1574-1579), the writer (about
  1711-1717), `load_shapes`.
- Measurements (ask the coordinator for the data root): `<data>/build/tmp/g6/`
  - `sweep2.py` / `sweep2.log`;
  - `comp.py` / `comp.log`;
  - `g6r3.py` / `fells_r3.*` / `rot_r3.*`;
  - plus the round-2 files.

## Questions
1. Does per-component support close the floating-component class? Section 9 names one residual: a part touching the
   main shell at a single vertex and lying wholly over the cap. Is that real, and does it need test L5b?
2. Does b_raw make AC1 true as stated, for every building with `L <= 100 m` OR `A < 625 m2`?
3. Is the narrowed claim for (a) (no general bound; sweeps plus real data; both evaluations required) now within the
   evidence? Are the sweep-2 families and labels sound (rotation 0 labelled by grid-rounded h; rotated cases with a
   0.15 mm margin)?
4. Do AC6, AC8 and the fail-first table now match the producer and loader contract and the test sequence?
5. Is the residual list in section 9 complete enough for ACCEPT-WITH-RESIDUALS, or does something still block?

## Limits
- No downloads.
- No changes to `ownership_exact.py`, `validate/policy.py` or any gate value.
- Heavy runs go under `flock -w 1800 /tmp/o3e-heavy.lock nice -n 19`; Python that reads data runs with `-I`.
- Public repository: no addresses or identities. Run `python3 tools/check_public_text.py` on your review file.
