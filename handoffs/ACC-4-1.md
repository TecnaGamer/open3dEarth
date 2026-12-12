# ACC-4 checkpoint 1
Done: PREREG.md (sha e92ba111...), PREREG_AMENDMENTS.md (A1-A3, sha 51cb9c2f...) written before any aerial result. Scripts research/places/acc4/scripts/{gen_geom,tiles_usable,measure}.py. Data root build/tmp/acc4/.
Findings so far: 25-tile mosaic on disk; tile r{r}_c{c} south edge = 4349560-120r (ACC-1b used +120r: that was the roof bug). 22 of 25 tiles usable by the 135 m rectangle rule. gen_geom reproduces 52/32/42 records.
Running: measure.py run1 (slow shift search). Remaining: run twice and diff, evidence PNGs (out/acc4), B5 visual reading, REPORT.md, ACC-4-final.md, check_public_text.py.
