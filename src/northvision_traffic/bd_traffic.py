# SPDX-License-Identifier: MIT
"""Bangladesh traffic rule checks on tracked detections.

Configurable rule flags with English/Bangla messages for the vehicle mix
seen on Bangladeshi roads (rickshaw, CNG auto-rickshaw, bus, truck,
motorcycle, car, tempo/leguna, microbus, pickup). Fine references are
operator-configured text only; this module states no legal fine amounts
and creates no penalties. Where a case draft is created it goes through
the same human officer approval gate as red-light/overspeed drafts.
Helmet/seatbelt and horn checks are flag interfaces: they consume
explicit metadata/audio observations from an operator's models, they do
not themselves classify helmets, seatbelts, or horn sounds.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from .events import track_displacement
from .models import Detection, class_group, normalize_class
from .tracking import Track, TrackState
from .traffic import CaseManager, _evidence
from .zones import Zone

BD_VEHICLE_CLASSES = ("rickshaw", "cng", "auto_rickshaw", "bus", "truck",
                      "motorcycle", "car", "bicycle", "tempo", "microbus",
                      "pickup", "van", "covered_van")

RULE_MESSAGES: dict[str, tuple[str, str]] = {
    "wrong_way": ("Wrong-way driving detected",
                  "উল্টো দিকে যান চলাচল শনাক্ত হয়েছে"),
    "lane_discipline": ("Vehicle outside its designated lane",
                        "যানটি নির্ধারিত লেনের বাইরে রয়েছে"),
    "no_parking": ("Vehicle stationary in a no-parking zone",
                   "নো-পার্কিং এলাকায় যান থামিয়ে রাখা হয়েছে"),
    "zebra_priority": ("Vehicle entered zebra crossing while a pedestrian was present",
                       "পথচারী থাকা অবস্থায় যান জেব্রা ক্রসিংয়ে প্রবেশ করেছে"),
    "no_helmet": ("Motorcycle rider without helmet flagged",
                  "হেলমেট ছাড়া মোটরসাইকেল আরোহী শনাক্ত হয়েছে"),
    "no_seatbelt": ("Driver without seatbelt flagged",
                    "সিটবেল্ট ছাড়া চালক শনাক্ত হয়েছে"),
    "horn_zone": ("Horn detected in a no-horn zone",
                  "হর্ন-নিষিদ্ধ এলাকায় হর্ন শনাক্ত হয়েছে"),
}
ALL_RULES = frozenset(RULE_MESSAGES)


@dataclass
class RuleViolation:
    rule: str
    camera_id: str
    timestamp: float
    message_en: str
    message_bn: str
    severity: str = "warning"
    track_id: int | None = None
    vehicle_class: str | None = None
    zone_id: str | None = None
    case_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {"rule": self.rule, "camera_id": self.camera_id,
                "timestamp": self.timestamp, "message_en": self.message_en,
                "message_bn": self.message_bn, "severity": self.severity,
                "track_id": self.track_id, "vehicle_class": self.vehicle_class,
                "zone_id": self.zone_id, "case_id": self.case_id,
                "metadata": dict(self.metadata)}


def _violation(rule: str, camera_id: str, timestamp: float, **kw: Any) -> RuleViolation:
    en, bn = RULE_MESSAGES[rule]
    return RuleViolation(rule, camera_id, timestamp, en, bn, **kw)


@dataclass
class Lane:
    lane_id: str
    zone: Zone
    allowed_classes: frozenset[str]  # classes/groups allowed in this lane
    direction: tuple[float, float]   # allowed travel direction vector

    def allows(self, class_name: str) -> bool:
        return class_name in self.allowed_classes or \
            class_group(class_name) in self.allowed_classes


@dataclass
class HornObservation:
    """Audio-model flag input: a horn heard near a camera/zone."""
    camera_id: str
    zone_id: str
    timestamp: float
    confidence: float = 1.0


def is_wrong_way(track: Track, direction: tuple[float, float], *,
                 min_displacement: float = 30.0) -> bool:
    if len(track.history) < 2 or track_displacement(track) < min_displacement:
        return False
    _, x0, y0 = track.history[0]
    _, x1, y1 = track.history[-1]
    move = (x1 - x0, y1 - y0)
    norm = math.hypot(*direction)
    if norm == 0:
        raise ValueError("lane direction must be non-zero")
    dot = (move[0] * direction[0] + move[1] * direction[1]) / norm
    return dot < -min_displacement * 0.5


def check_safety_flags(detections: list[Detection],
                       timestamp: float) -> list[RuleViolation]:
    """Flag interface: only explicit False metadata flags. Missing or
    'unknown' metadata never flags (no guessing)."""
    out = []
    for det in detections:
        if normalize_class(det.class_name) == "motorcycle" \
                and det.metadata.get("helmet") is False:
            out.append(_violation("no_helmet", det.camera_id, timestamp,
                                  vehicle_class=det.class_name))
        if det.group == "vehicle" and det.metadata.get("seatbelt") is False:
            out.append(_violation("no_seatbelt", det.camera_id, timestamp,
                                  vehicle_class=det.class_name))
    return out


class BDRuleEngine:
    """Evaluates configurable BD traffic rules over detections + tracks.

    ``cases`` is optional: when supplied, wrong-way and no-parking
    violations also create pending-review case drafts behind the human
    officer approval gate. Other rules are flags for operator review.
    """

    def __init__(self, *, enabled_rules: set[str] | None = None,
                 lanes: list[Lane] | None = None,
                 no_parking_zones: list[Zone] | None = None,
                 zebra_zones: list[Zone] | None = None,
                 no_horn_zone_ids: set[str] | None = None,
                 no_parking_seconds: float = 120.0,
                 cases: CaseManager | None = None) -> None:
        self.enabled = set(enabled_rules) if enabled_rules is not None else set(ALL_RULES)
        unknown = self.enabled - ALL_RULES
        if unknown:
            raise ValueError(f"unknown rules: {sorted(unknown)}")
        self.lanes = lanes or []
        self.no_parking_zones = no_parking_zones or []
        self.zebra_zones = zebra_zones or []
        self.no_horn_zone_ids = no_horn_zone_ids or set()
        self.no_parking_seconds = no_parking_seconds
        self.cases = cases
        self._reported: set[tuple[str, int | None, str | None]] = set()

    def _once(self, rule: str, track_id: int | None, zone_id: str | None) -> bool:
        key = (rule, track_id, zone_id)
        if key in self._reported:
            return False
        self._reported.add(key)
        return True

    def _maybe_draft(self, violation: RuleViolation, track: Track,
                     timestamp: float) -> None:
        if self.cases is None or violation.rule not in ("wrong_way", "no_parking"):
            return
        case = self.cases.create_draft(
            violation_type=violation.rule, timestamp=timestamp,
            camera_id=track.camera_id, track=track,
            evidence_frames=_evidence(track, timestamp, violation.message_en),
            zone_id=violation.zone_id,
            details={"message_en": violation.message_en,
                     "message_bn": violation.message_bn})
        violation.case_id = case.case_id

    def evaluate(self, *, detections: list[Detection], tracks: list[Track],
                 timestamp: float,
                 horn_observations: list[HornObservation] | None = None
                 ) -> list[RuleViolation]:
        out: list[RuleViolation] = []
        confirmed = [t for t in tracks if t.state is TrackState.CONFIRMED]
        vehicles = [t for t in confirmed if class_group(t.class_name) == "vehicle"]

        for track in vehicles:
            for lane in self.lanes:
                if track.camera_id != lane.zone.camera_id:
                    continue
                if not lane.zone.contains(track.center):
                    continue
                if "wrong_way" in self.enabled and is_wrong_way(track, lane.direction) \
                        and self._once("wrong_way", track.track_id, lane.lane_id):
                    v = _violation("wrong_way", track.camera_id, timestamp,
                                   severity="critical", track_id=track.track_id,
                                   vehicle_class=track.class_name,
                                   zone_id=lane.lane_id)
                    self._maybe_draft(v, track, timestamp)
                    out.append(v)
                if "lane_discipline" in self.enabled and not lane.allows(track.class_name) \
                        and self._once("lane_discipline", track.track_id, lane.lane_id):
                    out.append(_violation(
                        "lane_discipline", track.camera_id, timestamp,
                        track_id=track.track_id, vehicle_class=track.class_name,
                        zone_id=lane.lane_id,
                        metadata={"allowed": sorted(lane.allowed_classes)}))
            if "no_parking" in self.enabled:
                for zone in self.no_parking_zones:
                    if track.camera_id != zone.camera_id:
                        continue
                    if zone.contains(track.center) \
                            and track.duration >= self.no_parking_seconds \
                            and track_displacement(track) <= 15.0 \
                            and self._once("no_parking", track.track_id, zone.zone_id):
                        v = _violation("no_parking", track.camera_id, timestamp,
                                       track_id=track.track_id,
                                       vehicle_class=track.class_name,
                                       zone_id=zone.zone_id,
                                       metadata={"stationary_s": track.duration})
                        self._maybe_draft(v, track, timestamp)
                        out.append(v)

        if "zebra_priority" in self.enabled:
            for zone in self.zebra_zones:
                inside = [d for d in detections
                          if d.camera_id == zone.camera_id and zone.contains(d.center)]
                pedestrians = [d for d in inside if d.group == "person"]
                if not pedestrians:
                    continue
                for det in inside:
                    if det.group == "vehicle" and self._once(
                            "zebra_priority", None, f"{zone.zone_id}:{det.class_name}"):
                        out.append(_violation(
                            "zebra_priority", det.camera_id, timestamp,
                            severity="critical", vehicle_class=det.class_name,
                            zone_id=zone.zone_id,
                            metadata={"pedestrians": len(pedestrians)}))

        if "no_helmet" in self.enabled or "no_seatbelt" in self.enabled:
            for v in check_safety_flags(detections, timestamp):
                if v.rule in self.enabled:
                    out.append(v)

        if "horn_zone" in self.enabled:
            for obs in horn_observations or []:
                if obs.zone_id in self.no_horn_zone_ids:
                    out.append(_violation(
                        "horn_zone", obs.camera_id, obs.timestamp,
                        zone_id=obs.zone_id,
                        metadata={"confidence": obs.confidence}))
        return out
