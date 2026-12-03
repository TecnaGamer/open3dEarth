# XP-02 · Crossing observability census · EXPLORATORY

Task XP-02 · WS05/WS02 · GPT-6 (Codex)

## 1. Executive summary

DEDUCED — At 1 and 2 m pitch the DSM window misses the modeled shoulders and surviving approaches in the 30 m span case. Bridge, culverted fill and tunnel share identical DSM likelihoods. At-grade and removed-span also share identical DSM likelihoods. The resulting exact five-class Bayes error is at least 0.60 regardless of noise. Each matched equal-prior pair has error 0.50. Repeating the same acquisition cannot resolve these equalities.

ESTIMATE — With 2 m pitch, σ = 2 m, 30 m span and 5 m nominal clearance, adding the modeled terrain product reduced five-class Bayes error from 0.600 to 0.404 and bridge/culvert error from 0.500 to 0.011. A 5 m DSM window already detects some flanks. This validates the matched-surface ambiguity and challenges a blanket DSM-only ambiguity claim where coverage includes distinguishable side slopes.

## 2. Requirements and problem IDs

DEDUCED — Q4 and T-010-01/02 motivate observation provenance and attainable ceilings for Track 2. INV-J2, A3, A5, A6 and D2 motivate fixtures for bridge, culverted fill, lower road in tunnel under fill, at-grade crossing with no permitted transfer, and removed upper span with surviving approaches. An equal-height intersection supplies no turn permission in this model.

## 3. Existing research and implementations

DEDUCED — The project references identify matching deck surfaces, clearance and depth confounding, and the importance of DTM provenance. Review finding 2 distinguishes passage, structure class, crossing order and actual clearance. [XP-1](../../research/reports/XP-1-exploratory-prototypes.md#xp-02--grade-separation-identifiability-census-forward-model-only-from-r-026-x-w3-r-003b-52-q4) · [R-003b §5.2](../../research/reports/R-003b-joint-reconstruction.md#52-identifiability-deduced-from-the-observation-operators-in-s4-a-central-result) · [Review F2](../../reviews/R-003b-review.md#2-high--inv-j2-is-conditional-on-established-passage-and-separation) · [R-026](../../research/reports/R-026-tunnels-terrain-walls-water.md)

## 4. Observation model and alternatives

HYPOTHESIS — Each operating point fixes pitch, span, nominal clearance, pooling and noise. Classes have uniform prior 0.20 each. The class-independent nuisance distribution comprises eight equally likely states from three independent fair coins. Registration shifts the crossing along x by ±0.75 m. Background slope along y is ±0.015, with deterministic curvature 0.0004 x² relative to the scene origin. One flank state has vertical sides. The other adds 6 m shoulders to culverted fill and 10 m shoulders to tunnel surfaces on both sides. The opening lengths, road dimensions and deck depth are otherwise deterministic at each point. Span controls the opening or missing segment along the upper road. Nominal clearance sets upper approach rise with a fixed 1 m offset. The modeled culvert roof is at 65% of nominal clearance and the bridge and tunnel roofs are at 100%. At grade, nominal clearance has no geometry effect.

HYPOTHESIS — The upper road occupies an 8 m strip along x. Bridge, culvert and tunnel retain continuous upper surfaces that occlude lower surfaces in nadir views. The bridge opening spans the specified x interval. Culvert and tunnel openings are restricted to half-widths 2 and 4 m within that interval. The removed class exposes ground in the missing span and keeps the approaches. The at-grade fixture follows the background surface. The DSM grid contains nine square cells centered at Cartesian products of −pitch, 0 and +pitch. Each cell pools a 24 × 24 midpoint lattice using mean or max. DTM denotes a synthetic side-looking terrain product. The simplified ray from the lower corridor to the edge of the raised footprint rises 0.35 m per horizontal meter. Where a clear path stays below the opening ceiling, it recovers ground. Where ground is occluded, the product retains the first surface. The ray approximation uses opening and raised-surface geometry without a class-based bridge removal mask.

HYPOTHESIS — Continuous observations have centered Gaussian noise with marginal SD σ and within-group covariance σ²[(1−ρ)I+ρ11ᵀ]. Groups are conditionally independent given the full scene. A repeat pass gets fresh noise at the same pose. The flank survey samples twelve 1 m cells at x = −8, 0, 8 m and y = −11, −7, 7, 11 m. The fallible map tag has 25% missingness, 55% agreement with the hidden class and 5% probability for each wrong class. The oblique void report detects clearance of a sightline along the lower corridor at x = 3 m and height 1.5 m with probability 0.85 and has a false detection probability of 0.10. The navigation observation is a separate noisy report of a 2.5 m required envelope. It flags 70% of active lower passages with adequate modeled roof clearance and 5% of other cases. Tag and navigation probabilities are authored measurement assumptions. The latter would require independent survey evidence in use.

DEDUCED — Prior-only accuracy is 20% for five classes and 50% for every pair. The 0.4 Bayes error marker is an exploratory reporting threshold for pairs. It has no acceptance role or universal interpretation.

## 5. Comparative evaluation

ESTIMATE — Compute the exact likelihood of each class by marginalizing its eight nuisance components, then integrate theoretical Bayes error by stratified Monte Carlo averaging of one minus the largest posterior probability. For each pair, use the two-class posterior and draws from the two corresponding classes. JSON and CSV contain pointwise sampling standard errors using within-class variance and equal class weights. Paired multiclass gain SEs use the difference in each draw's posterior losses. Small SEs near zero provide limited evidence about rare tails. Common random numbers across operating points correlate their estimates. Bayes MAP confusion matrices tally held-out decisions under the model with first-index tie breaking. These tallies are separate from the posterior-loss integral.

LOCAL-MEASURED — The measurement classifier uses training-standardized nearest centroids. Each arm and operating point uses 256 independent training scenes and 1,024 held-out scenes per class, seeds 812023 and 812024. Seed 812025 is reserved for validation. Features are the raw DSM, terrain product, repeat and flank cell values plus one-hot encodings of the observed tag, void and navigation reports as applicable. The evaluator exposes only training labels for fitting. No truth parameters, class index, ground mask, graph edges, row IDs or seeds appear in features. Confusion matrices in JSON use rows for actual classes and columns for predictions, in the recorded class order.

ESTIMATE and LOCAL-MEASURED — Example slice at 30 m span and 5 m nominal clearance using mean pooling and independent cell noise. The first two metric columns estimate theoretical five-class error. The final two give measured centroid accuracy.

| Pitch m | σ m | DSM Bayes error | +DTM Bayes error | DSM centroid accuracy | +DTM centroid accuracy |
|---:|---:|---:|---:|---:|---:|
| 2 | 0.1 | .600 | .400 | .400 | .595 |
| 2 | 0.5 | .600 | .400 | .395 | .589 |
| 2 | 2 | .600 | .404 | .396 | .579 |
| 2 | 5 | .614 | .493 | .384 | .494 |
| 5 | 2 | .483 | .285 | .484 | .657 |
| 30 | 0.1 | .197 | .020 | .606 | .576 |
| 30 | 2 | .609 | .533 | .378 | .446 |
| 30 | 5 | .724 | .693 | .258 | .292 |

ESTIMATE — Additional evidence at the 2 m pitch, σ = 2 m example, expressed as absolute reductions in five-class Bayes error. The CSV gives reductions for all operating points and pairs. The modeled map tag delivers class-specific information by construction. The flank survey leaves the vertically sided states matched. The void probe distinguishes the culvert from the bridge in this example, but it has the same detection likelihood for bridge and tunnel. Navigation reports concern a passage requirement shared by all three opening classes at this clearance, so they primarily duplicate a separation already visible here.

| Added observation | Gain over DSM | Gain over DSM + DTM |
|---|---:|---:|
| Same-pose repeat | <.001 | <.001 |
| Fallible mapped tag | .300 ± .003 | .198 ± .003 |
| Flank profile | .178 ± .002 | .101 ± .001 |
| Oblique void | .149 ± .001 | .0013 ± .0005 |
| Navigation requirement | <.001 | <.001 |

ESTIMATE — In the same example, changing nominal clearance from 1 to 8 m reduces the DSM + DTM error from .489 to .400. Span changes from 10 to 60 m produce the same rounded DSM + DTM error (.404) there because the narrow window falls inside both spans. At 30 m pitch the approach sampling changes with span. Adding within-group correlation ρ = .5 at the reference setting changes DSM + DTM error to .412, and max pooling with ρ = 0 changes it to .400. The CSV provides 3,648 rows spanning 304 operating points and 12 observation arms, with full-factorial response curves sampled over 4 noise levels, 4 pitches, 4 spans and 4 clearances plus correlation and pooling sensitivity runs.

## 6. Failure modes and limitations

DEDUCED — Pitch changes both raster aggregation and total footprint. That is enough for low-noise wide cells to outperform the fine but narrow footprint in this run. The observation windows have known crossing centers, co-registered products and contemporaneous acquisitions. Noise, flank geometry, metadata quality and ground visibility are uncalibrated. Range-dependent fields, vegetation, unknown portal/road widths, realistic lidar density and scan angles, and world-scale cost are outside this run. At-grade surfaces and removed-span approaches are favorable simplifications. A standard terrain product can incorporate upstream class decisions or lack the modeled ground view.

DEDUCED — The measured classifier errors supply no identifiability bound. A real-world limit would need a justified joint scene and sensor distribution or an explicit minimax family, calibrated ancillary evidence and independent field validation, with matched counterfactuals showing observation equality or a bound on distributional overlap. Geometry and graph implications also need independent evidence for active passage, relative order and clearance. This study supplies no real detection rate, reconstruction accuracy or Track-2 gate.

## 7. Cross-system dependencies

DEDUCED — The results affect whether Track-2 observation records and downstream physics can represent prior-determined or unknown class and carry terrain-product provenance before committing to separated passage geometry. The measured gains depend on the observation source, including whether a DTM contributes independent ground evidence.

## 8. Reproduction and validation

LOCAL-MEASURED — Run from the repository root. Individual outputs are installed by atomic rename. Compare their run IDs to detect an interrupted publication of the pair. The run ID excludes CPU timing.

```bash
nice -n 19 python3 -I -c 'import numpy; print(numpy.__version__)'
time OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 nice -n 19 python3 -I experiments/XP-02/census.py
```

LOCAL-MEASURED — Built-in checks cover identical nadir means for matched geometries, distinct visible controls, probability normalization, confusion totals and a binary Gaussian benchmark (estimate .15824, SE .00059, analytic .15866). A changed matched sample, injected oracle field and nonfinite measurement are each rejected. JSON and CSV share the same run ID. The first complete run used 36.13 CPU seconds including interpreter and output overhead. Data files total about 8.9 MiB. The repeat used 36.48 CPU seconds and produced the same results run ID and byte-identical CSV.

## 9. Recommendation supported by evidence

HYPOTHESIS — The cheapest next step is to replay the same nuisance grid and fixed physical footprint across pitches, then vary the flank stations. This separates cell averaging from window coverage before deciding where independent side-looking measurements would add value.

## 10. Unresolved questions

HYPOTHESIS — How often do real terrain products supply independent undercrossing ground returns? How do temporal change, vegetation and uncertain prevalence change the ranking of the extra observations? How often can known approach geometry or separate navigation records constrain passage independently?

## 11. Primary-source references

LOCAL-MEASURED — [Generator and evaluator](census.py) · [Design note](DESIGN.md) · [Machine-readable results and confusion matrices](results.json) · [Response curves](curves.csv). All numerical evidence was generated locally. Section 3 links the internal project history used to design the experiment.
