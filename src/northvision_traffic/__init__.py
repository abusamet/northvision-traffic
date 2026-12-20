# SPDX-License-Identifier: MIT
"""NorthVision Traffic: AI camera VMS + Bangladesh traffic enforcement drafts."""
from .models import BBox, Detection, class_group, normalize_class
from .parsers import parse_coco_json, parse_yolo_json, parse_yolo_txt
from .tracking import KalmanLite, Track, Tracker, TrackState
from .zones import Tripwire, Zone, point_in_polygon
from .events import Event, EventEngine
from .bd_traffic import BDRuleEngine, Lane, RuleViolation
from .traffic import (CaseDraft, CaseManager, CaseStatus, OverspeedDetector,
                      RedLightDetector, SignalState, SignalTimeline,
                      SpeedCalibration, SpeedLimit, estimate_speed_kmh)

__version__ = "0.1.0"
__all__ = ["__version__", "BBox", "Detection", "class_group", "normalize_class",
           "parse_coco_json", "parse_yolo_json", "parse_yolo_txt",
           "KalmanLite", "Track", "Tracker", "TrackState",
           "Tripwire", "Zone", "point_in_polygon", "Event", "EventEngine",
           "CaseDraft", "CaseManager", "CaseStatus", "OverspeedDetector",
           "RedLightDetector", "SignalState", "SignalTimeline",
           "SpeedCalibration", "SpeedLimit", "estimate_speed_kmh",
           "BDRuleEngine", "Lane", "RuleViolation"]
