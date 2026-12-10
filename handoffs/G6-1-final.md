# G6-1 final, revision 2 (designer, Claude Opus, 2026-12-10)

Deliverable: `compiler/adapters/beamng/DESIGN_G6_REGEN.md`, revision 2. It answers `reviews/G6-1-REVIEW-codex.md`
(CHANGES-REQUIRED, 10 findings) and owner decisions item 5. Design only. Nothing committed; no tracked file changed.

Main change (finding 1 and owner item 5(3)): recommendation A2, an integer shell builder.
- The producer keeps the machine-dependent steps (lidar fit, GEOS stages up to the welded final partition). It
  writes the partition as `o3e-int-shell@1` facts: integer mm XY, integer 0.1 mm heights, and a frame.
- The loader and the producer both call `shell_from_facts`. It validates the facts with exact integer predicates
  (V0-V7: rings, exact tiling by edge cancellation and integer areas, heights, non-crossing walls, canonical order,
  release binding, v3 only).
- It triangulates with project-owned integer ear clipping, and applies a fixed sequence of CPython float operations
  for the world transform.
- It emits canonical int64 bytes; the digest is compared strictly.
- GEOS, NumPy and libm no longer affect shell bytes (DEDUCED). This is tested on a second machine (AC2-3) and, for
  the producer, AC2-4.

Other changes:
- v2 is retired everywhere, with a message.
- Release binding uses the manifest digest via `check_release`, plus a per-building footprint digest and an exact
  integer base.
- The facts pin is mandatory; the sidecar is untrusted; the producer commits with lock, fsync and rename.
- Consumer inventory, including the `render_all` bypass.
- A gate-to-geometry table.
- Operational stop rules D1-D7.

Acceptance block:
- The original block (SHA-256 `5bf41f7f...7868`) is kept verbatim and is still verifiable.
- The revised block AC2-1 to AC2-18 has SHA-256 `314c6d4a...215c`.
- Why it changed: v2 retirement; false passes found by the review; A2 retriangulates roofs, so "equal v2 meshes"
  became geometric equivalence (AC2-9).
- The numeric bars of R4, R6, R7 and R13 are unchanged.

Rebutted: the review's 17,005 m2 total. The six areas sum to 17,953.7 m2 (LOCAL-MEASURED).

New measurement (ESTIMATE, `<scratch>/facts2.py`): the v3 file is about 4.25 MB, against 5.24 MB for v2.

Owner question: installing the pinned environment on the Windows LAN PC (CPU only) is a precondition for
AC2-3/AC2-4 (D7).
