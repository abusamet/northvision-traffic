# SPDX-License-Identifier: MIT
"""Event engine: zone entry, loitering, crowd density, abandoned objects."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from .models import Detection
from .tracking import Track, TrackState
from .zones import Tripwire, Zone, detections_in_zone


@dataclass
class Event:
    event_type: str
    camera_id: str
    timestamp: float
    message: str
    severity: str = "info"  # info | warning | critical
    track_id: int | None = None
    zone_id: str | None = None
    class_name: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def dedup_key(self) -> str:
        return f"{self.event_type}:{self.camera_id}:{self.zone_id or ''}:{self.track_id or ''}"

    def to_dict(self) -> dict[str, Any]:
        return {"event_type": self.event_type, "camera_id": self.camera_id,
                "timestamp": self.timestamp, "message": self.message,
                "severity": self.severity, "track_id": self.track_id,
                "zone_id": self.zone_id, "class_name": self.class_name,
                "metadata": dict(self.metadata)}


def track_displacement(track: Track) -> float:
    if len(track.history) < 2:
        return 0.0
    _, x0, y0 = track.history[0]
    _, x1, y1 = track.history[-1]
    return math.hypot(x1 - x0, y1 - y0)


def is_loitering(track: Track, *, min_seconds: float = 60.0,
                 max_displacement: float = 40.0) -> bool:
    return (track.state is TrackState.CONFIRMED
            and track.duration >= min_seconds
            and track_displacement(track) <= max_displacement)


def crowd_density(detections: list[Detection], zone: Zone) -> dict[str, Any]:
    inside = detections_in_zone(detections, zone)
    people = [d for d in inside if d.group == "person"]
    area = zone.area or 1.0
    return {"zone_id": zone.zone_id, "people": len(people),
            "total": len(inside), "area": area,
            "people_per_10k_px": round(len(people) / area * 10000, 4)}


def find_abandoned(tracks: list[Track], *, min_seconds: float = 120.0,
                   max_displacement: float = 15.0,
                   person_radius: float = 80.0) -> list[Track]:
    """Stationary non-person/non-vehicle objects with no person nearby."""
    people = [t for t in tracks if t.class_name == "person"
              and t.state is not TrackState.LOST]
    out = []
    for track in tracks:
        if track.class_name in ("person",) or track.state is TrackState.LOST:
            continue
        if track.duration < min_seconds or track_displacement(track) > max_displacement:
            continue
        cx, cy = track.center
        if any(t.camera_id == track.camera_id
               and math.hypot(t.center[0] - cx, t.center[1] - cy) <= person_radius
               for t in people):
            continue
        out.append(track)
    return out


class EventEngine:
    def __init__(self, *, loiter_seconds: float = 60.0,
                 crowd_people_threshold: int = 10,
                 abandoned_seconds: float = 120.0) -> None:
        self.loiter_seconds = loiter_seconds
        self.crowd_people_threshold = crowd_people_threshold
        self.abandoned_seconds = abandoned_seconds
        self._in_zone: set[tuple[int, str]] = set()
        self._reported: set[tuple[str, int]] = set()

    def evaluate(self, *, detections: list[Detection], tracks: list[Track],
                 zones: list[Zone] | None = None,
                 tripwires: list[Tripwire] | None = None,
                 timestamp: float = 0.0) -> list[Event]:
        zones, tripwires = zones or [], tripwires or []
        events: list[Event] = []
        confirmed = [t for t in tracks if t.state is TrackState.CONFIRMED]

        for zone in zones:
            density = crowd_density(detections, zone)
            if density["people"] >= self.crowd_people_threshold:
                events.append(Event(
                    "crowd_density", zone.camera_id, timestamp,
                    f"{density['people']} people in zone {zone.name}",
                    "warning", zone_id=zone.zone_id, metadata=density))
            for track in confirmed:
                if track.camera_id != zone.camera_id:
                    continue
                key = (track.track_id, zone.zone_id)
                inside = zone.contains(track.center)
                if inside and key not in self._in_zone:
                    self._in_zone.add(key)
                    events.append(Event(
                        "zone_entry", track.camera_id, timestamp,
                        f"{track.class_name} #{track.track_id} entered {zone.name}",
                        "info", track.track_id, zone.zone_id, track.class_name))
                elif not inside and key in self._in_zone:
                    self._in_zone.discard(key)
                    events.append(Event(
                        "zone_exit", track.camera_id, timestamp,
                        f"{track.class_name} #{track.track_id} left {zone.name}",
                        "info", track.track_id, zone.zone_id, track.class_name))

        for wire in tripwires:
            for track in confirmed:
                if track.camera_id != wire.camera_id:
                    continue
                direction = wire.observe_track(track.track_id,
                                               track.previous_center, track.center)
                if direction:
                    events.append(Event(
                        "line_crossing", track.camera_id, timestamp,
                        f"{track.class_name} #{track.track_id} crossed {wire.name} ({direction})",
                        "info", track.track_id, wire.tripwire_id,
                        track.class_name, {"direction": direction,
                                           "count_in": wire.count_in,
                                           "count_out": wire.count_out}))

        for track in confirmed:
            if track.class_name == "person" and ("loitering", track.track_id) not in self._reported and is_loitering(
                    track, min_seconds=self.loiter_seconds):
                self._reported.add(("loitering", track.track_id))
                events.append(Event(
                    "loitering", track.camera_id, timestamp,
                    f"person #{track.track_id} loitering {track.duration:.0f}s",
                    "warning", track.track_id, class_name=track.class_name,
                    metadata={"duration_s": track.duration}))
        for track in find_abandoned(tracks, min_seconds=self.abandoned_seconds):
            if ("abandoned_object", track.track_id) in self._reported:
                continue
            self._reported.add(("abandoned_object", track.track_id))
            events.append(Event(
                "abandoned_object", track.camera_id, timestamp,
                f"{track.class_name} #{track.track_id} stationary {track.duration:.0f}s, no person nearby",
                "critical", track.track_id, class_name=track.class_name,
                metadata={"duration_s": track.duration}))
        return events
