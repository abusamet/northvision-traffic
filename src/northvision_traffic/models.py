# SPDX-License-Identifier: MIT
"""Core data models for NorthVision Traffic."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

CLASS_GROUPS: dict[str, frozenset[str]] = {
    "person": frozenset({"person", "pedestrian", "human"}),
    "vehicle": frozenset({"car", "truck", "bus", "motorcycle", "bicycle", "van",
                          "vehicle", "rickshaw", "cng", "auto_rickshaw",
                          "pickup", "microbus", "tempo", "covered_van"}),
    "animal": frozenset({"dog", "cat", "bird", "horse", "cow", "sheep", "animal"}),
}
_ALIASES = {"people": "person", "pedestrian": "person", "human": "person",
            "motorbike": "motorcycle", "bike": "bicycle",
            "cng_auto_rickshaw": "cng", "auto-rickshaw": "auto_rickshaw",
            "cycle_rickshaw": "rickshaw", "leguna": "tempo"}


def normalize_class(name: str) -> str:
    n = str(name).strip().lower().replace(" ", "_").replace("-", "_")
    return _ALIASES.get(n, n)


def class_group(name: str) -> str:
    n = normalize_class(name)
    for group, members in CLASS_GROUPS.items():
        if n in members:
            return group
    return "object"


@dataclass(frozen=True)
class BBox:
    x_min: float
    y_min: float
    x_max: float
    y_max: float

    def __post_init__(self) -> None:
        if self.x_max < self.x_min or self.y_max < self.y_min:
            raise ValueError("bbox max must be >= min")

    @property
    def width(self) -> float: return self.x_max - self.x_min
    @property
    def height(self) -> float: return self.y_max - self.y_min
    @property
    def area(self) -> float: return self.width * self.height
    @property
    def center(self) -> tuple[float, float]:
        return ((self.x_min + self.x_max) / 2, (self.y_min + self.y_max) / 2)

    @classmethod
    def from_xywh(cls, x: float, y: float, w: float, h: float) -> "BBox":
        if w < 0 or h < 0:
            raise ValueError("width/height must be non-negative")
        return cls(float(x), float(y), float(x) + float(w), float(y) + float(h))

    def iou(self, other: "BBox") -> float:
        ix = max(0.0, min(self.x_max, other.x_max) - max(self.x_min, other.x_min))
        iy = max(0.0, min(self.y_max, other.y_max) - max(self.y_min, other.y_min))
        inter = ix * iy
        union = self.area + other.area - inter
        return inter / union if union > 0 else 0.0

    def to_dict(self) -> dict[str, float]:
        return {"x_min": self.x_min, "y_min": self.y_min,
                "x_max": self.x_max, "y_max": self.y_max}


@dataclass
class Detection:
    class_name: str
    confidence: float
    bbox: BBox
    camera_id: str = "cam-1"
    timestamp: float = 0.0
    frame_id: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.class_name = normalize_class(self.class_name)
        if not self.class_name:
            raise ValueError("class_name required")
        if not 0.0 <= float(self.confidence) <= 1.0:
            raise ValueError("confidence must be in [0, 1]")
        self.confidence = float(self.confidence)

    @property
    def group(self) -> str: return class_group(self.class_name)
    @property
    def center(self) -> tuple[float, float]: return self.bbox.center

    def to_dict(self) -> dict[str, Any]:
        return {"class_name": self.class_name, "group": self.group,
                "confidence": self.confidence, "bbox": self.bbox.to_dict(),
                "camera_id": self.camera_id, "timestamp": self.timestamp,
                "frame_id": self.frame_id}
