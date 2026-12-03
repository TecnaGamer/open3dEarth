"""XP-02 synthetic observation census. Requires NumPy, uses CPU only."""
import csv
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import platform
import time

import numpy as np

CLASSES = ("bridge", "culverted_fill", "lower_tunnel", "at_grade", "removed_span")
# Discrete independent fair coins: registration, background grade, flank state.
STATES = tuple(itertools.product((-1, 1), repeat=3))
PAIRS = tuple(itertools.combinations(range(len(CLASSES)), 2))
SWEEP = ((0.1, 0.5, 2., 5.), (1., 2., 5., 30.), (10., 20., 30., 60.), (1., 3., 5., 8.))
SEEDS = {"train": 812023, "test": 812024, "validation": 812025}
N_TRAIN, N_TEST = 256, 1024  # per class per operating point
ARMS = {"dsm": ("dsm",), "dsm_dtm": ("dsm", "dtm")}
for base, groups in tuple(ARMS.items()):
    for extra in ("repeat", "tag", "flank", "void", "navigation"):
        ARMS[f"{base}+{extra}"] = (*groups, extra)
OCCLUSION_CLASSES = (0, 1, 2)


def geometry(cls, state, x, y, span, clearance, shift=True):
    registration, grade, flank = state
    x = x - registration * 0.75 if shift else x
    ground = grade * 0.015 * y + 0.0004 * x**2
    in_span = np.abs(x) < span / 2
    deck = (np.abs(y) <= 4) & (cls != 3) & ((cls != 4) | ~in_span)
    side_width = (6 if cls == 1 else 10) if cls in (1, 2) and flank > 0 else 0
    shoulder = np.clip(1 - (np.abs(y) - 4) / side_width, 0, 1) if side_width else 0.
    height = clearance + 1.  # elevated road top relative to local background
    surface = ground + height * np.maximum(deck, shoulder)
    # Openings extend along y. The culvert has less overhead space than the deck.
    opening = (in_span, in_span & (np.abs(x) <= 2),
               in_span & (np.abs(x) <= 4), False, False)[cls]
    ceiling = clearance * (0.65 if cls == 1 else 1.)
    # Flat local ray approximation above the ground profile within the crossing.
    look_distance = np.maximum(4 + side_width - np.abs(y), 0)
    raised = surface > ground
    visible_ground = ~raised | (opening & (0.35 * look_distance < ceiling))
    terrain_product = np.where(visible_ground, ground, surface)
    return surface, terrain_product


def model(pitch, span, clearance, pool):
    centers = np.array(list(itertools.product((-pitch, 0, pitch), repeat=2)))
    flank = np.array(list(itertools.product((-8., 0., 8.), (-11., -7., 7., 11.))))
    offsets = (np.arange(24) + 0.5) / 24 - 0.5
    offset = np.array(list(itertools.product(offsets, repeat=2)))

    def sample(centers, pitch, cls, state):
        xy = centers[:, None, :] + pitch * offset
        surfaces = geometry(cls, state, xy[..., 0], xy[..., 1], span, clearance)
        return [getattr(surface, pool)(axis=1) for surface in surfaces]

    groups = {group: [] for group in ("dsm", "dtm", "flank", "tag", "void", "navigation")}
    for cls, state in itertools.product(range(len(CLASSES)), STATES):
        dsm, dtm = sample(centers, pitch, cls, state)
        flank_profile, _ = sample(flank, 1., cls, state)
        # Independent error model for a documented class tag. Category 5 is missing.
        tag = np.full(6, 0.20 / 4)
        tag[cls], tag[-1] = 0.55, 0.25
        # A clear ray runs along the lower corridor at x=3 m and z=1.5 m.
        # Greater than the culvert half-width, within the tunnel half-width.
        clear = cls in (0, 2) and clearance > 1.5 and span / 2 > 3
        void = 0.85 if clear else 0.10
        # A 2.5 m required envelope is plausible only with an active passage
        # having room for it. Even there, a requirement is optional.
        room = clearance * (0.65 if cls == 1 else 1.)
        survey = 0.7 if cls in OCCLUSION_CLASSES and room >= 2.5 else 0.05
        for group, value in zip(groups, (dsm, dtm, flank_profile, tag,
                                          (1 - void, void), (1 - survey, survey)), strict=True):
            groups[group].append(value)
    groups = {group: np.asarray(values) for group, values in groups.items()}
    groups["repeat"] = groups["dsm"]
    return groups


def draw(groups, sigma, rho, count, rng):
    labels = rng.permutation(np.repeat(np.arange(len(CLASSES)), count))
    component = labels * len(STATES) + rng.integers(len(STATES), size=len(labels))
    observations = {}
    for group, table in groups.items():
        means = table[component]
        if group in ("tag", "void", "navigation"):
            category = (rng.random(len(labels))[:, None] > means.cumsum(axis=1)).sum(axis=1)
            observations[group] = np.eye(table.shape[1])[category]
        else:
            common = rng.standard_normal((len(labels), 1))
            independent = rng.standard_normal(means.shape)
            observations[group] = means + sigma * (
                math.sqrt(rho) * common + math.sqrt(1 - rho) * independent
            )
    return observations, labels


def likelihoods(groups, observations, sigma, rho):
    likelihood = {}
    for group, table in groups.items():
        data = observations[group]
        if group in ("tag", "void", "navigation"):
            likelihood[group] = data @ np.log(table).T
        else:
            width = table.shape[1]
            covariance = sigma**2 * ((1 - rho) * np.eye(width) + rho)
            precision = np.linalg.inv(covariance)
            # Common Gaussian terms cancel across mixture components.
            weighted = table @ precision
            likelihood[group] = data @ weighted.T - 0.5 * (table * weighted).sum(axis=1)
    return likelihood


def log_class_density(log_likelihood):
    components = log_likelihood.reshape(-1, len(CLASSES), len(STATES))
    return np.logaddexp.reduce(components, axis=2) - math.log(len(STATES))


def diagnostic(train_features, train_labels, test_features):
    """Nearest centroid with per-feature training standardization."""
    scale = train_features.std(axis=0)
    scale[scale == 0] = 1.
    centroids = np.stack([train_features[train_labels == i].mean(axis=0)
                          for i in range(len(CLASSES))]) / scale
    predictions = (test_features / scale) @ centroids.T - 0.5 * (centroids**2).sum(axis=1)
    return predictions.argmax(axis=1)


def features(observations, selected):
    matrix = np.column_stack([observations[group] for group in selected])
    expected_keys = {"dsm", "dtm", "repeat", "flank", "tag", "void", "navigation"}
    if set(observations) != expected_keys or not np.isfinite(matrix).all():
        raise ValueError("Invalid observation bundle")
    return matrix


def risk_summary(loss, labels, strata):
    parts = [loss[labels == cls] for cls in strata]
    mean = np.mean([part.mean() for part in parts])
    se = math.sqrt(sum(part.var(ddof=1) / len(part) for part in parts)) / len(parts)
    return {"error": float(mean), "se": se}


def confusion(labels, predicted):
    return np.bincount(len(CLASSES) * labels + predicted,
                       minlength=len(CLASSES)**2).reshape(len(CLASSES), -1).tolist()


def evaluate(groups, sigma, rho):
    train, train_labels = draw(groups, sigma, rho, N_TRAIN, np.random.default_rng(SEEDS["train"]))
    test, labels = draw(groups, sigma, rho, N_TEST, np.random.default_rng(SEEDS["test"]))
    likelihood = likelihoods(groups, test, sigma, rho)
    metrics = {}
    for arm, selected in ARMS.items():
        densities = log_class_density(sum(likelihood[group] for group in selected))
        posterior = np.exp(densities - np.logaddexp.reduce(densities, axis=1)[:, None])
        losses = 1 - posterior.max(axis=1)
        risk = risk_summary(losses, labels, range(len(CLASSES)))
        assert np.allclose(posterior.sum(axis=1), 1.)
        pair_risks = {}
        for a, b in PAIRS:
            gap = np.abs(densities[:, a] - densities[:, b])
            exp_gap = np.exp(-gap)
            pair = risk_summary(exp_gap / (1 + exp_gap), labels, (a, b))
            pair["at_or_above_0_4"] = pair["error"] >= 0.4
            pair_risks[f"{CLASSES[a]}__{CLASSES[b]}"] = pair
        predicted = diagnostic(features(train, selected), train_labels, features(test, selected))
        bayes_matrix = confusion(labels, posterior.argmax(axis=1))
        classifier_matrix = confusion(labels, predicted)
        accuracy = float(np.mean(predicted == labels))
        assert all(sum(row) == N_TEST for row in bayes_matrix + classifier_matrix)
        entry = {"bayes": risk, "bayes_map_mc_confusion": bayes_matrix, "pairs": pair_risks,
                 "classifier_accuracy": accuracy, "classifier_error": 1 - accuracy,
                 "classifier_confusion": classifier_matrix}
        if "+" in arm:
            base = metrics[arm.split("+")[0]]
            base_loss = base["losses"]
            entry["bayes_error_reduction"] = risk_summary(base_loss - losses, labels, range(len(CLASSES)))
            entry["bayes_error_reduction"]["gain"] = entry["bayes_error_reduction"].pop("error")
            entry["pair_error_reduction"] = {
                pair: base["pairs"][pair]["error"] - value["error"] for pair, value in pair_risks.items()
            }
        entry["losses"] = losses
        metrics[arm] = entry
    for entry in metrics.values():
        del entry["losses"]
    return metrics


def validate():
    # Counterfactual witnesses with flanks retained vertically (no shoulder).
    groups = model(2., 30., 5., "mean")
    for index, state in enumerate(STATES):
        if state[-1] < 0:
            matched = groups["dsm"][index::len(STATES)][:3]
            np.testing.assert_array_equal(matched, np.broadcast_to(matched[0], matched.shape))
    assert not np.array_equal(groups["dtm"][0], groups["dtm"][8])
    assert not np.array_equal(groups["dsm"][0], groups["dsm"][-8])
    assert all(np.allclose(groups[key].sum(axis=1), 1) for key in ("tag", "void", "navigation"))

    # A deliberately spoiled nadir observation must fail the equality check.
    corrupt = matched.copy()
    corrupt[1, 4] += 0.001
    must_reject(lambda: np.testing.assert_array_equal(corrupt, matched), AssertionError)
    observed, labels = draw(groups, 0.5, 0, 8, np.random.default_rng(SEEDS["validation"]))
    baseline = features(observed, ARMS["dsm"])
    np.testing.assert_array_equal(baseline, features(observed, ARMS["dsm"]))
    must_reject(lambda: features({**observed, "oracle": labels}, ARMS["dsm"]), ValueError)
    assert set(SEEDS.values()) == {812023, 812024, 812025}
    cloud = observed["dsm"].copy()
    cloud[0, 0] = np.nan
    must_reject(lambda: features({**observed, "dsm": cloud}, ARMS["dsm"]), ValueError)

    # Equal-variance binary Gaussians at means 0 and 2 with unit sigma.
    rng = np.random.default_rng(SEEDS["validation"])
    strata = np.repeat([0, 1], 30_000)
    data = (2 * strata + rng.normal(size=len(strata)))[:, None]
    table = {"dsm": np.array([[0.], [2.]])}
    result = likelihoods(table, {"dsm": data}, 1., 0.)["dsm"]
    exp_gap = np.exp(-np.abs(result[:, 0] - result[:, 1]))
    estimate = risk_summary(exp_gap / (1 + exp_gap), strata, (0, 1))
    expected = 0.5 * math.erfc(1 / math.sqrt(2))
    assert abs(estimate["error"] - expected) < 4 * estimate["se"]
    identical = likelihoods({"dsm": np.zeros((2, 1))}, {"dsm": data}, 1., 0.)["dsm"]
    assert np.array_equal(identical[:, 0], identical[:, 1])
    assert 0.5 * math.erfc(1 / (0.1 * math.sqrt(2))) < 1e-20
    return {"binary_check": estimate, "binary_exact": expected,
            "invalid_fixtures_rejected": ["altered_nadir_sample", "oracle_field", "nonfinite_feature"]}


def must_reject(callback, exception):
    try:
        callback()
    except exception:
        return
    raise AssertionError("Deliberately invalid fixture passed")


def write_outputs(report, directory):
    destination = directory / "results.json"
    csv_destination = directory / "curves.csv"
    json_stage = destination.with_suffix(".json.tmp")
    csv_stage = csv_destination.with_suffix(".csv.tmp")
    axes = ["sigma_m", "pitch_m", "span_m", "nominal_clearance_m", "rho", "pool"]
    pairs = [f"{CLASSES[a]}__{CLASSES[b]}" for a, b in PAIRS]
    fields = ["run_id", *axes, "arm", "bayes_error", "bayes_mc_se", "bayes_accuracy",
              "classifier_accuracy", "classifier_error", "gain", "gain_mc_se"]
    for pair in pairs:
        fields.extend((pair, f"{pair}_se", f"{pair}_at_or_above_0_4", f"{pair}_gain"))
    with csv_stage.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fields)
        writer.writeheader()
        for case in report["cases"]:
            for arm, entry in case["arms"].items():
                gain = entry.get("bayes_error_reduction", {})
                row = {"run_id": report["run_id"], **{axis: case[axis] for axis in axes},
                       "arm": arm, "bayes_error": entry["bayes"]["error"],
                       "bayes_mc_se": entry["bayes"]["se"],
                       "bayes_accuracy": 1 - entry["bayes"]["error"],
                       "classifier_accuracy": entry["classifier_accuracy"],
                       "classifier_error": entry["classifier_error"],
                       "gain": gain.get("gain"), "gain_mc_se": gain.get("se")}
                for pair, estimate in entry["pairs"].items():
                    row.update({pair: estimate["error"], f"{pair}_se": estimate["se"],
                                f"{pair}_at_or_above_0_4": estimate["at_or_above_0_4"],
                                f"{pair}_gain": entry.get("pair_error_reduction", {}).get(pair)})
                writer.writerow(row)
    with json_stage.open("w") as stream:
        json.dump(report, stream, allow_nan=False, separators=(",", ":"))
        stream.write("\n")
    csv_stage.replace(csv_destination)
    json_stage.replace(destination)


def main(directory):
    start = time.process_time()
    validation = validate()
    configurations = [(*point, 0., "mean") for point in itertools.product(*SWEEP)]
    configurations.extend((sigma, pitch, 30., 5., rho, pool)
                          for sigma, pitch in itertools.product(SWEEP[0], SWEEP[1])
                          for rho, pool in ((0.5, "mean"), (0., "max"), (0.5, "max")))
    cases = []
    for sigma, pitch, span, clearance, rho, pool in configurations:
        groups = model(pitch, span, clearance, pool)
        cases.append({"sigma_m": sigma, "pitch_m": pitch, "span_m": span,
                      "nominal_clearance_m": clearance, "rho": rho, "pool": pool,
                      "arms": evaluate(groups, sigma, rho)})
    report = {"schema_version": 1, "label": "EXPLORATORY",
              "evidence": "LOCAL-MEASURED and ESTIMATE (conditional model risk via MC)",
              "class_order": CLASSES, "class_priors": [0.2] * len(CLASSES), "states": STATES,
              "seeds": SEEDS, "train_per_class": N_TRAIN, "test_per_class": N_TEST,
              "python": platform.python_version(), "numpy": np.__version__,
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "validation": validation, "cases": cases}
    digest = hashlib.sha256(json.dumps(report, allow_nan=False).encode()).hexdigest()
    report["run_id"] = digest
    report["compute_cpu_seconds"] = time.process_time() - start
    write_outputs(report, directory)
    print(f"{len(cases)} cases x {len(ARMS)} arms, process CPU {time.process_time() - start:.3f} s")


if __name__ == "__main__":
    directory = Path(__file__).resolve().parent
    lock = directory / ".run.lock"
    with lock.open("x") as stream:
        stream.write(f"{os.getpid()}\n")
    try:
        main(directory)
    finally:
        lock.unlink()
