# SPDX-License-Identifier: MIT
"""Polygon zones and tripwire line-crossing rules."""
from __future__ import annotations

from dataclasses import dataclass, field

from .models import Detection

Point = tuple[float, float]


def point_in_polygon(point: Point, polygon: list[Point]) -> bool:
    """Ray-casting test; points on an edge count as inside."""
    if len(polygon) < 3:
        raise ValueError("polygon needs at least 3 points")
    x, y = point
    inside = False
    n = len(polygon)
    for i in range(n):
        x1, y1 = polygon[i]
        x2, y2 = polygon[(i + 1) % n]
        # on-segment check
        cross = (x - x1) * (y2 - y1) - (y - y1) * (x2 - x1)
        if abs(cross) < 1e-9 and min(x1, x2) - 1e-9 <= x <= max(x1, x2) + 1e-9 \
                and min(y1, y2) - 1e-9 <= y <= max(y1, y2) + 1e-9:
            return True
        if (y1 > y) != (y2 > y):
            x_hit = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x_hit > x:
                inside = not inside
    return inside


def polygon_area(polygon: list[Point]) -> float:
    total = 0.0
    for i in range(len(polygon)):
        x1, y1 = polygon[i]
        x2, y2 = polygon[(i + 1) % len(polygon)]
        total += x1 * y2 - x2 * y1
    return abs(total) / 2.0


@dataclass
class Zone:
    zone_id: str
    name: str
    polygon: list[Point]
    camera_id: str = "cam-1"
    classes: frozenset[str] | None = None  # None = all classes

    def __post_init__(self) -> None:
        if len(self.polygon) < 3:
            raise ValueError("zone polygon needs at least 3 points")
        self.polygon = [(float(x), float(y)) for x, y in self.polygon]

    @property
    def area(self) -> float: return polygon_area(self.polygon)

    def contains(self, point: Point) -> bool:
        return point_in_polygon(point, self.polygon)

    def accepts(self, detection: Detection) -> bool:
        if detection.camera_id != self.camera_id:
            return False
        if self.classes and detection.class_name not in self.classes \
                and detection.group not in self.classes:
            return False
        return self.contains(detection.center)


def detections_in_zone(detections: list[Detection], zone: Zone) -> list[Detection]:
    return [d for d in detections if zone.accepts(d)]


def _side(a: Point, b: Point, p: Point) -> float:
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def _segments_intersect(p1: Point, p2: Point, p3: Point, p4: Point) -> bool:
    d1, d2 = _side(p3, p4, p1), _side(p3, p4, p2)
    d3, d4 = _side(p1, p2, p3), _side(p1, p2, p4)
    return ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and d1 != 0 and d2 != 0


@dataclass
class Tripwire:
    """Directed line A->B. Crossing from left side to right side = 'in'
    (negative side to positive side of the directed line), reverse = 'out'."""
    tripwire_id: str
    name: str
    a: Point
    b: Point
    camera_id: str = "cam-1"
    count_in: int = field(default=0, init=False)
    count_out: int = field(default=0, init=False)
    _last_side: dict[int, float] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        if self.a == self.b:
            raise ValueError("tripwire endpoints must differ")

    def crossing(self, previous: Point, current: Point) -> str | None:
        s_prev, s_cur = _side(self.a, self.b, previous), _side(self.a, self.b, current)
        if s_prev == 0 or s_cur == 0 or (s_prev > 0) == (s_cur > 0):
            return None
        if not _segments_intersect(previous, current, self.a, self.b):
            return None
        return "in" if s_prev < 0 < s_cur else "out"

    def observe_track(self, track_id: int, previous: Point | None,
                      current: Point) -> str | None:
        if previous is None:
            self._last_side[track_id] = _side(self.a, self.b, current)
            return None
        direction = self.crossing(previous, current)
        if direction == "in":
            self.count_in += 1
        elif direction == "out":
            self.count_out += 1
        return direction

    @property
    def net(self) -> int: return self.count_in - self.count_out
