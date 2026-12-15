"""Shared geometry and voices for the laptop and SpatialMAS renderers."""

import math


NAMES = {2: "Half circle", 3: "Triangle", 4: "Square", 5: "Pentagon", 6: "Hexagon"}
COLORS = {2: "#f07866", 3: "#edae42", 4: "#43c692", 5: "#58abed", 6: "#b093f5"}
NOTES = {2: 48, 3: 55, 4: 62, 5: 69, 6: 76}
RADII = {2: 0.20, 3: 0.43, 4: 0.62, 5: 0.81, 6: 1.0}


def shape_points(n):
    """Unit perimeter in local right/up coordinates, starting at twelve o'clock."""
    angles = ([math.pi * i / 12 for i in range(13)] if n == 2
              else [math.tau * i / n for i in range(n)])
    return [(math.sin(a), math.cos(a)) for a in angles]


def cursor_point(n, phase):
    """Walk one edge per beat, retracing the arc in the second half of a cycle."""
    if n == 2:
        angle = math.tau * min(phase, 1 - phase)
        return math.sin(angle), math.cos(angle)
    step = phase * n
    i = int(step)
    t = step - i
    points = shape_points(n)
    ax, ay = points[i % n]
    bx, by = points[(i + 1) % n]
    return ax + t * (bx - ax), ay + t * (by - ay)
