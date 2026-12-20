# SPDX-License-Identifier: MIT
"""Parse YOLO-format JSON/text and COCO-format JSON into Detections."""
from __future__ import annotations

import json
from typing import Any, Iterable

from .models import BBox, Detection, normalize_class


def _bbox_from(value: Any, fmt: str = "xyxy") -> BBox:
    if isinstance(value, dict):
        if {"x_min", "y_min", "x_max", "y_max"} <= value.keys():
            return BBox(float(value["x_min"]), float(value["y_min"]),
                        float(value["x_max"]), float(value["y_max"]))
        if {"x", "y", "width", "height"} <= value.keys():
            return BBox.from_xywh(value["x"], value["y"], value["width"], value["height"])
        if {"x", "y", "w", "h"} <= value.keys():
            return BBox.from_xywh(value["x"], value["y"], value["w"], value["h"])
        raise ValueError(f"unsupported bbox dict keys: {sorted(value)}")
    seq = [float(v) for v in value]
    if len(seq) != 4:
        raise ValueError("bbox must have 4 numbers")
    if fmt in ("xywh", "coco"):
        return BBox.from_xywh(*seq)
    if fmt == "cxcywh":
        cx, cy, w, h = seq
        return BBox(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
    return BBox(*seq)


def parse_yolo_json(data: Any, *, camera_id: str = "cam-1",
                    timestamp: float = 0.0, frame_id: int = 0,
                    min_confidence: float = 0.0) -> list[Detection]:
    """Accept a JSON string, a list, or {'detections': [...]}.

    Each item: class/label/name, confidence/conf/score, and
    bbox/box/xyxy (xyxy), xywh, or cxcywh-style fields.
    """
    if isinstance(data, (str, bytes)):
        data = json.loads(data)
    items = data.get("detections", []) if isinstance(data, dict) else data
    if isinstance(data, dict):
        camera_id = str(data.get("camera_id", camera_id))
        timestamp = float(data.get("timestamp", timestamp))
        frame_id = int(data.get("frame_id", frame_id))
    out: list[Detection] = []
    for item in items:
        conf = float(item.get("confidence", item.get("conf", item.get("score", 1.0))))
        if conf < min_confidence:
            continue
        name = item.get("class_name", item.get("class", item.get("label", item.get("name"))))
        if name is None:
            raise ValueError("detection missing class/label")
        if "xyxy" in item:
            bbox = _bbox_from(item["xyxy"], "xyxy")
        elif "xywh" in item:
            bbox = _bbox_from(item["xywh"], "xywh")
        elif "cxcywh" in item:
            bbox = _bbox_from(item["cxcywh"], "cxcywh")
        else:
            bbox = _bbox_from(item.get("bbox", item.get("box")),
                              str(item.get("bbox_format", "xyxy")).lower())
        out.append(Detection(normalize_class(str(name)), conf, bbox,
                             str(item.get("camera_id", camera_id)),
                             float(item.get("timestamp", timestamp)),
                             int(item.get("frame_id", frame_id))))
    return out


def parse_yolo_txt(lines: Iterable[str], class_names: list[str], *,
                   image_width: float = 1.0, image_height: float = 1.0,
                   camera_id: str = "cam-1", timestamp: float = 0.0) -> list[Detection]:
    """Parse classic YOLO label lines: class_id cx cy w h [confidence] (normalized)."""
    out = []
    for line in lines:
        parts = line.strip().split()
        if not parts:
            continue
        if len(parts) not in (5, 6):
            raise ValueError(f"bad YOLO line: {line!r}")
        idx = int(parts[0])
        if not 0 <= idx < len(class_names):
            raise ValueError(f"class id {idx} out of range")
        cx, cy, w, h = (float(v) for v in parts[1:5])
        conf = float(parts[5]) if len(parts) == 6 else 1.0
        bbox = BBox((cx - w / 2) * image_width, (cy - h / 2) * image_height,
                    (cx + w / 2) * image_width, (cy + h / 2) * image_height)
        out.append(Detection(class_names[idx], conf, bbox, camera_id, timestamp))
    return out


def parse_coco_json(data: Any, *, camera_id: str = "cam-1",
                    timestamp: float = 0.0, min_confidence: float = 0.0) -> list[Detection]:
    """Parse COCO instances/results JSON (annotations + categories, bbox xywh)."""
    if isinstance(data, (str, bytes)):
        data = json.loads(data)
    if isinstance(data, list):  # COCO results format
        annotations, categories = data, {}
    else:
        annotations = data.get("annotations", [])
        categories = {c["id"]: c["name"] for c in data.get("categories", [])}
    out = []
    for ann in annotations:
        conf = float(ann.get("score", ann.get("confidence", 1.0)))
        if conf < min_confidence:
            continue
        name = ann.get("category_name") or categories.get(ann.get("category_id"))
        if name is None:
            raise ValueError(f"unknown category_id {ann.get('category_id')}")
        out.append(Detection(normalize_class(str(name)), conf,
                             _bbox_from(ann["bbox"], "xywh"), camera_id,
                             timestamp, int(ann.get("image_id", 0))))
    return out
