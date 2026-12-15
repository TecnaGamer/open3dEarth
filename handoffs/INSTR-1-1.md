# INSTR-1 checkpoint 1 (2026-12-14)

Done: read ROADMAP_PHASES, demo30 PLAN, web1/web2 DESIGN_NOTES, delivery.py, product_formats outline, adapter
Facades/build flow. Wrote compiler/instr/{__init__,codec,container,mesh,grid,records}.py (prototype, untested except records).
Evidence so far (LOCAL-MEASURED): L2 web tiles raw 67.8 MB (zlib 22.2 MB); materials gen_detail 33.6 % + lib_stone_* ~26 % of L2
attribute bytes = facade detail. facade_layouts.json 14.55 MB -> records codec 2.00 MB raw -> 580 KB zstd-19, decoded JSON
bytes identical (round trip exact); JSON zstd-19 = 784 KB. Release terrain is an adaptive TIN, NOT a regular grid in ENU.
Release buildings = LoD1 prisms, roof z spread ~10 mm (earth curvature in ENU).
Assumptions: area 0.375 km2 (region bbox 500 x 750 m). Python zstd = stdlib compression.zstd 1.5.7; no brotli in Python (node has it).
Remaining: measure.py driver (L2 groups via mesh codec, terrain grid vs TIN, building params, trees instances, v0 file), decode.mjs,
tests compiler/tests/test_instr1*.py, research/places/instr1/DESIGN.md, handoffs/INSTR-1-final.md.
Continuation: write compiler/instr/measure.py; run with nice -n 19 envs/py/bin/python -I -m compiler.instr.measure; outputs <data>/instr1/.
