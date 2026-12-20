# SPDX-License-Identifier: MIT
"""Detector adapters. Ultralytics is optional and imported lazily; the mock
detector keeps tests and the demo fully offline and deterministic."""
from __future__ import annotations

import os
from typing import Any, Protocol

from .models import BBox, Detection


class Detector(Protocol):
    def detect(self, frame_ref: str, *, camera_id: str = "cam-1",
               timestamp: float = 0.0) -> list[Detection]: ...


class MockDetector:
    """Deterministic synthetic detector: a person walking right and a
    stationary bag, advancing with each call."""

    def __init__(self) -> None:
        self._step = 0

    def detect(self, frame_ref: str = "synthetic", *, camera_id: str = "cam-1",
               timestamp: float = 0.0) -> list[Detection]:
        x = 40 + self._step * 20
        self._step += 1
        return [
            Detection("person", 0.92, BBox(x, 200, x + 50, 380), camera_id, timestamp),
            Detection("car", 0.88, BBox(500 - self._step * 10, 420,
                                        640 - self._step * 10, 520), camera_id, timestamp),
            Detection("backpack", 0.81, BBox(300, 430, 350, 490), camera_id, timestamp),
        ]


class UltralyticsDetector:
    """Optional real detector. Requires the operator to install ultralytics
    and supply YOLO weights; a GPU is strongly recommended for live video.
    Weights path comes from NORTHVISION_YOLO_WEIGHTS or the constructor."""

    def __init__(self, weights: str | None = None, *, confidence: float = 0.35) -> None:
        self.weights = weights or os.environ.get("NORTHVISION_YOLO_WEIGHTS", "")
        self.confidence = confidence
        self._model: Any = None

    def _load(self) -> Any:
        if self._model is not None:
            return self._model
        try:
            from ultralytics import YOLO  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError(
                "ultralytics is not installed. Install it with "
                "'pip install ultralytics', download YOLO weights, set "
                "NORTHVISION_YOLO_WEIGHTS to the weights path, or use "
                "MockDetector for the offline demo.") from exc
        if not self.weights:
            raise RuntimeError(
                "No YOLO weights configured. Set NORTHVISION_YOLO_WEIGHTS "
                "to a local weights file (for example yolov8n.pt) that you "
                "have downloaded under its own licence.")
        self._model = YOLO(self.weights)
        return self._model

    def detect(self, frame_ref: str, *, camera_id: str = "cam-1",
               timestamp: float = 0.0) -> list[Detection]:
        model = self._load()
        results = model.predict(frame_ref, conf=self.confidence, verbose=False)
        out: list[Detection] = []
        for result in results:
            names = result.names
            for box in result.boxes:
                cls_id = int(box.cls[0])
                x1, y1, x2, y2 = (float(v) for v in box.xyxy[0].tolist())
                out.append(Detection(str(names[cls_id]), float(box.conf[0]),
                                     BBox(x1, y1, x2, y2), camera_id, timestamp))
        return out
