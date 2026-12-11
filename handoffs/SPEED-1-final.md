# SPEED-1 final
Full report: research/places/speed1/REPORT.md. Cold chain on the ramp-only Fells region (0.375 km2): 411.8 s wall single core = 3.28 km2 per core-hour (18.3 min per km2); build 296.6 s (72 %, RSS 3.8 GB, 4.55 km2/h, matches the ROADMAP 13 min figure), compile 69.1 s (19.5 km2/h), roof 24.3, pav 11.2, checks 10.2.
Top costs: build facades 26 % of chain, road maps 9 %, DAE writing 6 %, lidar load_shapes repeated in pav, roof and build (about 28 s), compile kerb walls and store fsync. ROADMAP hypothesis (measured-input processing and mesh writing dominate) not supported.
Raw data: out/speed1 (clean), out/speed1p (py-spy), out/speed1c (cProfile) under the data root; harness build/tmp/speed1/chain.py.
Residuals: single runs; py-spy distorts compile; derive/acquire and det build not measured. Caveats in REPORT section 7.
