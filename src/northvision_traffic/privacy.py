# SPDX-License-Identifier: MIT
"""Privacy masking zones: flag detections inside masks and plan redaction.
This module produces a plan only; applying blur/pixelation to frames is the
integrator's job with their imaging stack."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .models import Detection
from .zones import Point, point_in_polygon


@dataclass
class MaskZone:
    mask_id: str
    name: str
    polygon: list[Point]
    camera_id: str = "cam-1"
    method: str = "pixelate"  # pixelate | blur | blackout

    def __post_init__(self) -> None:
        if len(self.polygon) < 3:
            raise ValueError("mask polygon needs at least 3 points")
        if self.method not in ("pixelate", "blur", "blackout"):
            raise ValueError(f"unknown mask method {self.method!r}")
        self.polygon = [(float(x), float(y)) for x, y in self.polygon]

    def contains(self, point: Point) -> bool:
        return point_in_polygon(point, self.polygon)


def flag_masked(detections: list[Detection],
                masks: list[MaskZone]) -> list[tuple[Detection, MaskZone]]:
    return [(d, m) for d in detections for m in masks
            if d.camera_id == m.camera_id and m.contains(d.center)]


def filter_masked(detections: list[Detection],
                  masks: list[MaskZone]) -> list[Detection]:
    flagged = {id(d) for d, _ in flag_masked(detections, masks)}
    return [d for d in detections if id(d) not in flagged]


def redaction_plan(detections: list[Detection],
                   masks: list[MaskZone]) -> list[dict[str, Any]]:
    """One entry per masked detection: region to redact and how."""
    plan = []
    for det, mask in flag_masked(detections, masks):
        plan.append({"mask_id": mask.mask_id, "method": mask.method,
                     "camera_id": det.camera_id, "class_name": det.class_name,
                     "bbox": det.bbox.to_dict(),
                     "polygon": [list(p) for p in mask.polygon]})
    return plan
