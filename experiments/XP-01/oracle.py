"""Exact homogeneous determinant, evaluated by recursive cofactor expansion."""


def determinant(rows):
    if len(rows) == 1:
        return rows[0][0]
    total = 0
    for column, value in enumerate(rows[0]):
        if value:
            minor = [row[:column] + row[column + 1:] for row in rows[1:]]
            coefficient = -value if column % 2 else value
            total += coefficient * determinant(minor)
    return total


def evaluate(predicate, points):
    if predicate == "origin-side":
        return determinant(points)
    if predicate in ("incircle", "insphere"):
        rows = [(*point, sum(x * x for x in point), 1) for point in points]
    else:
        rows = [(*point, 1) for point in points]
    return determinant(rows)
