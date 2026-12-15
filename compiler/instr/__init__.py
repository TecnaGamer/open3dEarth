"""INSTR-1 prototype: byte-tight instruction files (part 2 of the three-part plan), encoder and decoder.

Exploratory prototype, not wired into any build. Design and measured numbers: research/places/instr1/DESIGN.md.
Modules: codec (varint, zigzag, entropy stage), container (O3I file: header, chunk table, integrity), mesh (stored
mesh layer), grid (terrain height grid), records (lossless columnar JSON records, e.g. facade layouts),
measure (measurement driver; writes only under <data>/instr1/), decode.mjs (node prototype decoder).
"""
