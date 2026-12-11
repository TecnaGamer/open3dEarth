# CV-3 PREREG AMENDMENT 1 (written before any run of the CV-3 method; clarifies a garbled sentence in PREREG.md section 3)
PREREG.md sha256 52ee04cf7e0162dd02b5c46f5f4268a7a5521452673f30a1bb249a0626a314b8. No bar changes.
Model choice M0 vs M1 uses DEV only, by 2-fold inside DEV: DEV components sorted by (centroid x, y); folds = even and odd rank; fit on one fold,
median held-out residual on the other, both directions averaged. M1 is chosen if its averaged DEV median residual is lower than M0's by >= 0.10 m,
else M0. TEST is touched once, after the choice. Everything else as in PREREG.md.
