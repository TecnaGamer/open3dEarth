"""Versioned BRG-2 parameters. Every value is an ESTIMATE / policy choice unless its comment says otherwise; changing a
value changes PARAMS_VERSION (recorded in every sidecar record)."""

PARAMS_VERSION = "brg2-params@2"

PARAMS = {
    # density gate (DR1 recommendation, INFERENCE there; adopted here as policy)
    "density_l1_only_below": 4.0,          # pts/m2: below -> L1 geometry only, no LiDAR type
    "density_type_claim_min": 8.0,         # pts/m2: at/above -> coarse exposed-system type may be inferred
    "density_cell_m": 2.0,                 # cell size for the effective (median-cell) density
    # above-deck signature gates (DR1 quoting Goebbels/Dalitz: 100 inliers, >= 2 m above deck, 30 cm threshold)
    "sig_min_points": 100,
    "sig_max_residual_m": 0.30,
    "sig_min_height_above_deck_m": 2.0,
    "tower_min_height_m": 10.0,
    "rib_min_rise_m": 5.0,
    "rib_min_length_m": 20.0,
    "stay_min_lines": 3,
    "stay_min_families": 2,
    "truss_min_panels": 4,
    "powerline_max_continuation_m": 5.0,   # a line continuing further beyond the deck is rejected
    # movable flag from part polygons
    "movable_min_coverage": 0.95,
    # support solver
    "grid_m": 0.25,
    "span_min_m": 5.0,                      # plausibility floor for any span
    "c_support": 10.0,                      # parsimony cost per interior support
    "lambda_span2": 1e-3,                   # per m^2: balanced-span preference (not a forcing term)
    "w_length": 5.0,                        # per m outside the total-length band
    "w_vertical_return": 20.0,              # reward at a stable vertical return (within tol, linear)
    "w_mapped_footprint": 15.0,             # reward inside a mapped pier footprint extent
    "w_bank": 3.0,                          # reward near a bank
    "w_contradiction": 8.0,                 # penalty inside observed-open intervals
    "delta_j": 2.0,                         # near-optimal window
    "inferred_max_width_m": 3.0,            # interval wider than this -> unknown
    "material_shift_m": 2.0,                # 'materially different' layout for the margin
    "count_search_extra": 3,                # without an inventory count: K in [K_min, K_min + extra]
    "abutment_tol_m": 1.0,                  # abutment band half-width around the measured deck ends
    "w_abutment": 2.0,                      # per m of abutment offset from the measured deck end
    "length_band_rel": 0.01,                # inventory length band: +- max(abs, rel * L)
    "length_band_abs_m": 1.0,
    "longest_span_band_lo_m": 0.5,          # inventory longest-span band: [S - lo, S + hi]; the upper side only covers
    "longest_span_band_hi_m": 0.05,         # rounding of the published value (a longer span contradicts the inventory)
    "footprint_max_extent_m": 6.0,          # a mapped footprint longer than this along s is not ONE point support
}
