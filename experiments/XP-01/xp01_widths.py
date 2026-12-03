"""Run the frozen XP-01 fixture search and modular checks."""

import json
import platform
import random
import sys
import tempfile
from itertools import combinations, product
from pathlib import Path
from time import process_time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import candidate
import oracle

SEED = 1
WIDTHS = (64, 128, 192, 256)
SHAPES = {
    "orient2d": (2, 3),
    "orient3d": (3, 4),
    "origin-side": (3, 3),
    "incircle": (2, 4),
    "insphere": (3, 5),
}
BOUNDS = {
    (17, "strict"): (84, 127, 124, 169, 213),
    (17, "inclusive"): (85, 127, 124, 169, 213),
    (18, "strict"): (130,),
    (18, "inclusive"): (130,),
}
NAMED = {
    "orient2d": {"half-square": ((-1, -1), (1, -1), (1, 1))},
    "orient3d": {"alternating": ((-1, -1, -1), (-1, 1, 1), (1, -1, 1), (1, 1, -1))},
    "origin-side": {},
    "incircle": {
        "review": ((0, 0), (1, 0), (0, 1), (-1, 0)),
        "R-016d": ((-1, 1), (1, 1), (0, 0), (1, -1)),
    },
    "insphere": {
        "review": ((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1), (-1, 0, 0)),
        "R-016d": ((-1, 1, -1), (-1, -1, 1), (1, -1, -1), (1, 1, 1), (0, 0, 0)),
    },
}
DEGENERATE = {
    "orient2d": ((-1, 0), (0, 0), (1, 0)),
    "orient3d": ((-1, -1, 0), (-1, 1, 0), (1, -1, 0), (1, 1, 0)),
    "origin-side": ((-1, -1, 0), (-1, 1, 0), (1, -1, 0)),
    "incircle": ((-1, -1), (-1, 1), (1, -1), (1, 1)),
    "insphere": ((-1, -1, -1), (-1, 1, 1), (1, -1, 1), (1, 1, -1), (1, 1, 1)),
}
INTERMEDIATE = ((-1, 1, 1), (-1, -1, 1), (-1, 1, 1), (1, -1, -1))


def scale(points, k):
    return tuple(tuple(x * k for x in point) for point in points)


def in_domain(points, k):
    return all(-k <= x <= k for point in points for x in point)


def sign(value):
    return (value > 0) - (value < 0)


def signed_residue(value, width):
    residue = value % (1 << width)
    return residue - (1 << width) if residue >= (1 << (width - 1)) else residue


def compare(exact, actual, width):
    return actual == exact, sign(actual) == sign(exact), actual == signed_residue(exact, width)


def grid_search(predicate):
    dimension, count = SHAPES[predicate]
    maximum = -1
    tested = 0
    for points in combinations(product((-1, 0, 1), repeat=dimension), count):
        tested += 1
        magnitude = abs(oracle.evaluate(predicate, points))
        if magnitude > maximum:
            maximum, witness = magnitude, points
    return {"normalized_magnitude": maximum, "points": witness, "combinations": tested}


def fixtures(predicate, grid, k):
    for name, points in {"grid": grid["points"], **NAMED[predicate]}.items():
        yield name, scale(points, k), False
    dimension, count = SHAPES[predicate]
    yield "degenerate", scale(DEGENERATE[predicate], k), True
    repeated = grid["points"][:-1] + grid["points"][:1]
    yield "repeated", scale(repeated, k), True
    if predicate == "orient3d":
        yield "intermediate", scale(INTERMEDIATE, k), True
    rng = random.Random(SEED)
    for sample in range(256):
        yield f"uniform-{sample}", tuple(
            tuple(rng.randrange(-k, k + 1) for _ in range(dimension))
            for _ in range(count)
        ), False
        anchors = tuple(tuple(rng.choice((-k, 0, k)) for _ in range(dimension))
                        for _ in range(count))
        yield f"endpoint-{sample}", tuple(
            tuple(x - sign(x) * rng.randrange(4) for x in point)
            for point in anchors
        ), False


def variants(points):
    yield None, points
    for i, j in combinations(range(len(points)), 2):
        swapped = list(points)
        swapped[i], swapped[j] = swapped[j], swapped[i]
        yield (i, j), tuple(swapped)


def cell(predicate, grid, exponent, endpoint, bound, findings):
    e = 1 << (23 + exponent)
    k = e - (endpoint == "strict")
    final_bound = {("strict", 18): 128, ("inclusive", 18): 129}.get(
        (endpoint, exponent), bound
    )
    counts = {w: dict.fromkeys((
        "trials", "value_matches", "sign_matches", "wrapped_operations",
        "zero_trials", "swaps", "swap_value_nonnegations", "swap_sign_nonreversals",
    ), 0) for w in WIDTHS}
    examples = {}
    maximum = {"magnitude_bits": -1}

    def check(condition, name, fixture, swap=None, width=None):
        if not condition:
            findings.append(dict(predicate=predicate, exponent=exponent, endpoint=endpoint,
                                 failure=name, fixture=fixture, swap=swap, width=width))

    endpoint_fixture = scale(grid["points"], e)
    check(in_domain(endpoint_fixture, k) == (endpoint == "inclusive"), "endpoint policy", "grid")
    for name, points, zero in fixtures(predicate, grid, k):
        check(in_domain(points, k), "fixture out of domain", name)
        base = oracle.evaluate(predicate, points)
        for swap, ordered in variants(points):
            exact = base if swap is None else oracle.evaluate(predicate, ordered)
            magnitude_bits = abs(exact).bit_length()
            signed_bits = (exact if exact >= 0 else ~exact).bit_length() + 1
            if (magnitude_bits, abs(exact), exact) > (
                maximum["magnitude_bits"], abs(maximum.get("exact", 0)), maximum.get("exact", 0)
            ):
                maximum = dict(magnitude_bits=magnitude_bits, signed_bits=signed_bits,
                               exact=exact, points=ordered, fixture=name, swap=swap)
            check(signed_bits <= bound, "claimed bound exceeded", name, swap)
            check(swap is None or exact == -base, "oracle swap", name, swap)
            check(not zero or exact == 0, "oracle degeneracy", name, swap)
            if swap is None:
                residues = {}
            for width, stats in counts.items():
                actual, wrapped = candidate.evaluate(predicate, ordered, width)
                value_ok, sign_ok, residue_ok = compare(exact, actual, width)
                stats["trials"] += 1
                stats["value_matches"] += value_ok
                stats["sign_matches"] += sign_ok
                stats["wrapped_operations"] += wrapped
                stats["zero_trials"] += zero
                check(residue_ok, "wrong residue", name, swap, width)
                check(width < final_bound or value_ok, "final bound recovery", name, swap, width)
                check(value_ok == (signed_bits <= width), "signed range recovery", name, swap, width)
                check(not zero or actual == 0, "candidate degeneracy", name, swap, width)
                if swap is None:
                    residues[width] = actual
                else:
                    negative = -residues[width]
                    stats["swaps"] += 1
                    stats["swap_value_nonnegations"] += actual != negative
                    stats["swap_sign_nonreversals"] += sign(actual) != sign(negative)
                    check(actual == signed_residue(negative, width), "modular swap", name, swap, width)
                if width == 128 and (
                    (name == "alternating" and exponent == 18)
                    or (name == "intermediate" and exponent == 18 and swap is None)
                    or (name == "R-016d" and swap in (None, (0, 1)))
                ):
                    examples.setdefault(name, []).append(dict(
                        swap=swap, points=ordered, exact=exact, actual=actual, value_match=value_ok,
                        sign_match=sign_ok, intermediate_wrapped=wrapped,
                    ))

    if exponent == 18:
        orientations = {entry["exact"]: entry for entry in examples["alternating"]}
        if endpoint == "inclusive":
            edge = 1 << 127
            for exact, expected in ((edge, False), (-edge, True)):
                entry = orientations.get(exact)
                check(entry is not None and entry["value_match"] == entry["sign_match"] == expected,
                      "signed endpoint witness", "alternating", width=128)
            entry = examples["intermediate"][0]
            check(entry["intermediate_wrapped"] and entry["actual"] == 0,
                  "overflowing intermediate fixture", "intermediate", width=128)
        else:
            check(len(orientations) == 2 and all(e["value_match"] for e in orientations.values()),
                  "strict endpoint recovery", "alternating", width=128)
    if predicate in ("incircle", "insphere"):
        check(not any(entry["value_match"] for entry in examples["R-016d"]),
              "missing predicted overflow", "R-016d", width=128)
    return dict(exponent=exponent, endpoint=endpoint, k=k, predicate=predicate,
                expansion_width=bound, tested_final_bound=final_bound,
                maximum=maximum, widths=counts, examples_128=examples)


def main():
    start = process_time()
    if (compare(17, 1, 8) != (False, True, False)
            or compare(129, -127, 8) != (False, False, True)
            or in_domain(((4, 0),), 3)):
        raise RuntimeError("negative controls failed")

    grids = {predicate: grid_search(predicate) for predicate in SHAPES}
    findings = []
    cells = []
    for (exponent, endpoint), bounds in BOUNDS.items():
        predicates = SHAPES if exponent == 17 else ("orient3d",)
        for predicate, bound in zip(predicates, bounds, strict=True):
            cells.append(cell(predicate, grids[predicate], exponent, endpoint, bound, findings))
    results = {
        "task": "XP-01", "status": "EXPLORATORY", "evidence": "LOCAL-MEASURED",
        "seed": SEED, "python": platform.python_version(), "machine": platform.machine(),
        "negative_controls": "passed", "grid_search": grids, "cells": cells, "findings": findings,
        "process_cpu_seconds": process_time() - start,
    }
    directory = Path(__file__).resolve().parent
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=directory, delete=False) as out:
        temporary = Path(out.name)
        try:
            json.dump(results, out, indent=2)
            out.write("\n")
            out.close()
            temporary.replace(directory / "results.json")
        finally:
            temporary.unlink(missing_ok=True)
    return bool(findings)


if __name__ == "__main__":
    sys.exit(main())
