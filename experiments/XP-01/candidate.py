"""Translated signed modular Leibniz expansion."""

from itertools import permutations


def terms(size):
    for order in permutations(range(size)):
        inversions = sum(a > b for i, a in enumerate(order) for b in order[i + 1:])
        yield order, inversions % 2


TERMS = {size: tuple(terms(size)) for size in (2, 3, 4)}


def evaluate(predicate, points, width):
    midpoint = 1 << (width - 1)
    mask = 2 * midpoint - 1
    overflowed = False

    def wrap(value):
        nonlocal overflowed
        overflowed |= not -midpoint <= value < midpoint
        return ((value + midpoint) & mask) - midpoint

    rows = [tuple(map(wrap, point)) for point in points]
    if predicate != "origin-side":
        query = rows.pop()
        rows = [tuple(wrap(x - q) for x, q in zip(row, query)) for row in rows]
    if predicate in ("incircle", "insphere"):
        lifted = []
        for row in rows:
            lift = 0
            for x in row:
                lift = wrap(lift + wrap(x * x))
            lifted.append((*row, lift))
        rows = lifted

    result = 0
    for order, negative in TERMS[len(rows)]:
        product = rows[0][order[0]]
        for row, column in zip(rows[1:], order[1:]):
            product = wrap(product * row[column])
        result = wrap(result - product if negative else result + product)
    return result, overflowed
