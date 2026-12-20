"""Feed your own YOLO-format detections through tracking + zones + events.

Run from the repo root:
    PYTHONPATH=src python3 examples/from_sample_data.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from northvision_traffic import EventEngine, Tracker, Zone, parse_yolo_json


def main() -> int:
    sample = Path(__file__).with_name("sample_detections.json")
    detections = parse_yolo_json(sample.read_text(encoding="utf-8"))
    print(f"Parsed {len(detections)} detections:")
    for d in detections:
        print(f"  {d.class_name:12s} conf={d.confidence:.2f} "
              f"bbox=({d.bbox.x_min:.0f},{d.bbox.y_min:.0f})-"
              f"({d.bbox.x_max:.0f},{d.bbox.y_max:.0f})")

    tracker, engine = Tracker(min_hits=1), EventEngine()
    zone = Zone("gate", "Gate Zone",
                [(0, 150), (640, 150), (640, 720), (0, 720)], "cam-1")
    tracks = tracker.update(detections, 0.0)
    events = engine.evaluate(detections=detections, tracks=tracks,
                             zones=[zone], timestamp=0.0)
    print(f"Tracks: {[(t.track_id, t.class_name) for t in tracks]}")
    print("Events:", json.dumps([e.to_dict() for e in events], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
