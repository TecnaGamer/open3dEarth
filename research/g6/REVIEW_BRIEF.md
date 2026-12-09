# G6 review brief (for an independent reviewer of a different model family, e.g. Codex)

TASK: G6-REVIEW. Role: reviewer, read-only.
- Do not edit, commit, push or post.
- Write your verdict to `reviews/G6-REVIEW-codex.md`: ACCEPT | ACCEPT-WITH-RESIDUALS | CHANGES-REQUIRED | BLOCKED |
  REJECT-DESIGN, with numbered findings, each with a severity and a label from AGENTS.md.
- The design was written by Claude Opus (G6-DESIGN). Do not take its measurements on trust: re-derive what you can.

## What is proposed
`compiler/adapters/beamng/DESIGN_G6.md` replaces the absolute lidar-shell footprint gate G6 (`sd < 0.05 m2`, in
`lidar_shapes.assess`) with two tests, (a) AND (b):
- (a) a local test, the same for every size: shell plan ⊆ footprint ⊕ 4 mm, and footprint ⊆ shell plan ⊕ 4 mm;
- (b) a size-relative total: `sd < max(0.05, 0.0005 m × outline length)`.

The user approved writing this design and having it reviewed. The gate stays unchanged until it is accepted
(requirements/USER_DIRECTIVE_2026-12-09_decisions.md item 3; DECISIONS.md AA item 2 procedure). Your verdict
decides whether implementation may start.

## Read
- AGENTS.md;
- DESIGN_G6.md (the whole note);
- `compiler/adapters/beamng/lidar_shapes.py`:
  - `P`, `_unpinch`, `clean_footprint`, `_poly_of_tris`;
  - `assess` (the G6 lines, about 1574-1579), `produce`, `load_shapes`;
- DESIGN.md section 17;
- handoffs/DEMO-14-1.md (original gate rationale), handoffs/LIDAR-1-final.md, handoffs/FELLS-6-final.md section 9.
- Measurements (outside the repo; ask the coordinator for the data root): `<data>/build/tmp/g6/`
  - scripts g6meas.py, g6thick.py, g6contain.py, run2.sh;
  - JSON outputs.

## Questions to answer
1. Is the root invariant G6-I right? Is G6 really the only place where the shell's plan is compared with the
   released footprint (check `load_shapes`, `ShapedRelease`, `check.py`)?
2. Is the outline-length scaling justified, both by the dimensional argument and by the data (correlation 0.964
   against 0.848; per-length spread)? Or is it a loosening dressed up as a correction?
3. Are the values DEDUCED from the constants and not fitted?
   - `w = UNPINCH_M + GRID_M` = 4 mm (bound by construction 3.71 mm);
   - `δ = GRID_M / 2` = 0.5 mm.
   The pier building passes (a) at the 4 mm ladder step (measured piece thickness 3.46 mm). Is a margin of 0.29 mm
   from a construction bound acceptable?
4. Is the claim "not weaker for small buildings" true as stated (AC1)? Small is defined by outline length L <= 100 m;
   17 Fells buildings under 500 m2 have L > 100 m. Should (b) drop the 0.05 floor (pure `δ L`, stricter for small)?
5. Is the containment test sound and conservative?
   - snap-rounded overlay at 0.1 mm;
   - inscribed buffer polygons;
   - an emptiness test with no area floor.
   Can GEOS snap-rounding make a failing shell pass?
6. Failure cases: is anything missing from section 5? For example:
   - a shell that is correct in plan but wrong at the base;
   - a released footprint with sliver parts that `clean_footprint` drops, far from the main part;
   - holes;
   - multipolygons.
7. Are the fail-first tests (section 8, T1-T8) enough, and do they test the whole invariant rather than the
   triggering case?
8. Evidence: do the before/after tables (section 6) follow from the measurements?
   - 7 Fells and 1 Rotterdam building go from kept to corrected (subject to G7);
   - Rotterdam 02534 stays refused by (a) (a 66 mm uncovered piece).
9. Is the loader re-check (section 4.5) a safe addition: can it break existing, valid files?

## Suggested attacks
- Construct a footprint and shell pair that passes both (a) and (b) yet visibly breaks a party wall or a kerb line.
- Construct a small building that the new rule admits and the old one refuses.
- Recompute `sd / L` and the containment ladder for 2-3 buildings with your own code.
- Check whether `clean_footprint` (min_m2 0.01) can drop a released part that (a) then fails to catch.

## Limits
- No downloads.
- No changes to `ownership_exact.py`, `validate/policy.py` or any gate value.
- Heavy runs go under `flock -w 1800 /tmp/o3e-heavy.lock nice -n 19`, and Python that reads data runs with `-I`.
- Public repository: no addresses or identities in your review file. Run `python3 tools/check_public_text.py` on it.
