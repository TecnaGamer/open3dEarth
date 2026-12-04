"""BRG-2: machine-checked pieces of the BRG-1 bridge contract (compiler/real/DESIGN_BRG2.md).

Modules (one authority each):
  params          versioned thresholds (ESTIMATE values, not facts)
  facts           per-fact provenance + licence metadata, licence register
  density         point density on the deck and the claim gate
  structure_type  the only place a structure type / movable flag is decided
  supports        deterministic support-station solver (exact DP, near-optimal intervals)
  clearance       clearance records with reference level, datum and kind
  record          BRG-1-compatible record assembly + BRG-2 validator
  real            read-only adapters for the Bergen / Rotterdam facts and the sidecar writer (CLI)
Nothing here is imported by scene or product code (sidecar only, by the BRG-2 brief).
"""
