# SPDX-License-Identifier: MIT
"""Analytics: heat-map grid, peak hours, counts per class/camera/zone."""
from __future__ import annotations

import time
from collections import Counter
from typing import Any, Iterable

from .events import Event
from .models import Detection
from .zones import Zone, detections_in_zone


class HeatmapGrid:
    def __init__(self, width: float, height: float, cols: int = 16, rows: int = 9) -> None:
        if width <= 0 or height <= 0 or cols < 1 or rows < 1:
            raise ValueError("invalid heatmap dimensions")
        self.width, self.height, self.cols, self.rows = width, height, cols, rows
        self._cells = [[0] * cols for _ in range(rows)]
        self.total = 0

    def add_point(self, x: float, y: float) -> bool:
        if not (0 <= x < self.width and 0 <= y < self.height):
            return False
        col = min(self.cols - 1, int(x / self.width * self.cols))
        row = min(self.rows - 1, int(y / self.height * self.rows))
        self._cells[row][col] += 1
        self.total += 1
        return True

    def add_detections(self, detections: Iterable[Detection]) -> int:
        return sum(1 for d in detections if self.add_point(*d.center))

    def grid(self) -> list[list[int]]:
        return [row[:] for row in self._cells]

    def normalized(self) -> list[list[float]]:
        peak = max((max(row) for row in self._cells), default=0) or 1
        return [[round(v / peak, 4) for v in row] for row in self._cells]

    def hottest_cell(self) -> tuple[int, int, int]:
        best = (0, 0, 0)
        for r, row in enumerate(self._cells):
            for c, v in enumerate(row):
                if v > best[2]:
                    best = (r, c, v)
        return best


def counts_by_class(detections: Iterable[Detection]) -> dict[str, int]:
    return dict(Counter(d.class_name for d in detections))


def counts_by_group(detections: Iterable[Detection]) -> dict[str, int]:
    return dict(Counter(d.group for d in detections))


def counts_by_camera(detections: Iterable[Detection]) -> dict[str, int]:
    return dict(Counter(d.camera_id for d in detections))


def counts_by_zone(detections: list[Detection], zones: list[Zone]) -> dict[str, int]:
    return {z.zone_id: len(detections_in_zone(detections, z)) for z in zones}


def hour_histogram(timestamps: Iterable[float], *, utc: bool = True) -> dict[int, int]:
    hist = {h: 0 for h in range(24)}
    for ts in timestamps:
        hour = (time.gmtime(ts) if utc else time.localtime(ts)).tm_hour
        hist[hour] += 1
    return hist


def peak_hours(timestamps: Iterable[float], *, top: int = 3,
               utc: bool = True) -> list[tuple[int, int]]:
    hist = hour_histogram(timestamps, utc=utc)
    ranked = sorted(hist.items(), key=lambda kv: (-kv[1], kv[0]))
    return [(h, c) for h, c in ranked[:top] if c > 0]


def summarize(detections: list[Detection], events: list[Event],
              zones: list[Zone] | None = None) -> dict[str, Any]:
    return {
        "detections": len(detections),
        "by_class": counts_by_class(detections),
        "by_group": counts_by_group(detections),
        "by_camera": counts_by_camera(detections),
        "by_zone": counts_by_zone(detections, zones or []),
        "events": len(events),
        "events_by_type": dict(Counter(e.event_type for e in events)),
        "peak_hours_utc": peak_hours([d.timestamp for d in detections]),
    }
