from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Point2D:
    x: float
    y: float

    def distance_to(self, other: Point2D) -> float:
        return math.hypot(self.x - other.x, self.y - other.y)

    def cross_product(self, other: Point2D) -> float:
        return self.x * other.y - self.y * other.x


def cross_orientation(origin: Point2D, point_a: Point2D, point_b: Point2D) -> float:
    return (point_a.x - origin.x) * (point_b.y - origin.y) - (point_a.y - origin.y) * (
        point_b.x - origin.x
    )


def compute_convex_hull(points: Sequence[Point2D]) -> list[Point2D]:
    pts = sorted(set(points), key=lambda p: (p.x, p.y))
    if len(pts) <= 2:
        return pts

    lower: list[Point2D] = []
    for p in pts:
        while len(lower) >= 2 and cross_orientation(lower[-2], lower[-1], p) <= 1e-9:
            lower.pop()
        lower.append(p)

    upper: list[Point2D] = []
    for p in reversed(pts):
        while len(upper) >= 2 and cross_orientation(upper[-2], upper[-1], p) <= 1e-9:
            upper.pop()
        upper.append(p)

    return lower[:-1] + upper[:-1]


def compute_polygon_area(vertices: Sequence[Point2D]) -> float:
    num_pts = len(vertices)
    if num_pts < 3:
        return 0.0
    area_sum = 0.0
    for i in range(num_pts):
        j = (i + 1) % num_pts
        area_sum += vertices[i].x * vertices[j].y - vertices[j].x * vertices[i].y
    return abs(area_sum) * 0.5


def _on_segment(p: Point2D, q: Point2D, r: Point2D) -> bool:
    return min(p.x, r.x) <= q.x <= max(p.x, r.x) and min(p.y, r.y) <= q.y <= max(
        p.y, r.y
    )


def _straddles(d1: float, d2: float) -> bool:
    return (d1 > 0.0 and d2 < 0.0) or (d1 < 0.0 and d2 > 0.0)


def do_segments_intersect(p1: Point2D, p2: Point2D, q1: Point2D, q2: Point2D) -> bool:
    d1 = cross_orientation(p1, p2, q1)
    d2 = cross_orientation(p1, p2, q2)
    d3 = cross_orientation(q1, q2, p1)
    d4 = cross_orientation(q1, q2, p2)

    if _straddles(d1, d2) and _straddles(d3, d4):
        return True

    collinear_cases = [
        (d1, p1, q1, p2),
        (d2, p1, q2, p2),
        (d3, q1, p1, q2),
        (d4, q1, p2, q2),
    ]
    return any(abs(d) < 1e-9 and _on_segment(a, b, c) for d, a, b, c in collinear_cases)
