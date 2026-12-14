# VERIFY-1 phase A final (designer)
Deliverable: research/places/verify1/DESIGN.md (design only; compiler/ untouched; no prototypes written).
Recommendation: declared-delta product comparison (DDPC): B0 = ops minus experimental families (explicit edits held fixed), B1 = full ops; every record of every released
product has one owner; strict decoders with writer round-trip exactness; bit-equal outside a producer-declared Delta (closed law registry: L-ZONLY, L-OWNGEOM-Z);
producers declare from causal inputs only; isolation/reach/clearance demoted to preconditions; keys via code_closure of ENTRYPOINTS (structural admission hashing).
Plan V1..V8 about 30 agent-days (ESTIMATE, 24-38); V1-V4 standalone `release verify`.
Alternatives rejected: bisimulation patching, per-feature partition rebuild, tile-partitioned layers, further policy patching; tracing/dependency registry kept as widening.
Unconfirmed (HYPOTHESIS): instances row->host key, sidecar record layouts; verify time for all 10 products (only 4 measured: 1.3 s).
Owner questions: 3 (cost policy, mixed layers, widening), defaults first, in DESIGN section 14.
Continuation: owner answers Q1-Q3, then dispatch V1.
