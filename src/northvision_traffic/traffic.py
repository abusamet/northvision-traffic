# SPDX-License-Identifier: MIT
"""Traffic enforcement DRAFTS: red-light and overspeed case files.

Safety contract: this module only creates drafts in ``pending_review``.
Nothing is fined or issued automatically. A case can reach ``issued``
only after an explicit human officer approval recorded in the audit log.
Plate text is never read here: the field carries the fictional value
``PLATE-UNKNOWN`` unless an operator-supplied OCR adapter provides text.
Fine references are operator-configured text; no legal amounts are invented.
"""
from __future__ import annotations

import math
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Protocol

from .models import class_group
from .tracking import Track, TrackState
from .zones import Point, Tripwire

PLATE_UNKNOWN = "PLATE-UNKNOWN"
DEFAULT_FINE_REFERENCE = "Operator-configured fine reference (set by local authority)"


class SignalState(str, Enum):
    RED = "red"
    YELLOW = "yellow"
    GREEN = "green"


@dataclass
class SignalPhase:
    state: SignalState
    start: float
    end: float | None = None  # None = open-ended


class SignalTimeline:
    """Signal phases for one intersection/camera, fed by a controller or
    camera input. This code never guesses signal state."""

    def __init__(self, intersection_id: str, camera_id: str) -> None:
        self.intersection_id, self.camera_id = intersection_id, camera_id
        self._phases: list[SignalPhase] = []

    def add_phase(self, state: SignalState | str, start: float,
                  end: float | None = None) -> SignalPhase:
        phase = SignalPhase(SignalState(state), float(start),
                            None if end is None else float(end))
        if phase.end is not None and phase.end < phase.start:
            raise ValueError("phase end before start")
        self._phases.append(phase)
        self._phases.sort(key=lambda p: p.start)
        return phase

    def state_at(self, timestamp: float) -> SignalState | None:
        current = None
        for phase in self._phases:
            if phase.start <= timestamp and (phase.end is None or timestamp < phase.end):
                current = phase.state
        return current


class PlateOCR(Protocol):
    def read_plate(self, evidence_ref: str) -> str: ...


class MockPlateOCR:
    """Returns the fictional unknown marker; performs no OCR."""
    def read_plate(self, evidence_ref: str) -> str:
        return PLATE_UNKNOWN


@dataclass
class EvidenceFrame:
    frame_id: int
    timestamp: float
    path_ref: str  # reference only; no media is read or written here
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"frame_id": self.frame_id, "timestamp": self.timestamp,
                "path_ref": self.path_ref, "note": self.note}


class CaseStatus(str, Enum):
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    ISSUED = "issued"


@dataclass
class CaseDraft:
    case_id: str
    violation_type: str  # red_light | overspeed
    timestamp: float
    camera_id: str
    track_id: int
    vehicle_class: str
    evidence_frames: list[EvidenceFrame]
    intersection_id: str | None = None
    zone_id: str | None = None
    plate: str = PLATE_UNKNOWN
    plate_source: str = "not_read"
    fine_reference: str = DEFAULT_FINE_REFERENCE
    status: CaseStatus = CaseStatus.PENDING_REVIEW
    details: dict[str, Any] = field(default_factory=dict)
    audit_log: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {"case_id": self.case_id, "violation_type": self.violation_type,
                "status": self.status.value, "timestamp": self.timestamp,
                "camera_id": self.camera_id, "intersection_id": self.intersection_id,
                "zone_id": self.zone_id, "track_id": self.track_id,
                "vehicle_class": self.vehicle_class,
                "evidence_frames": [f.to_dict() for f in self.evidence_frames],
                "plate": self.plate, "plate_source": self.plate_source,
                "fine_reference": self.fine_reference,
                "details": dict(self.details), "audit_log": list(self.audit_log)}


class ApprovalGateError(PermissionError):
    """Raised when issuing is attempted without human officer approval."""


class CaseManager:
    """Owns case drafts and enforces the human approval gate."""

    def __init__(self, *, fine_reference: str = DEFAULT_FINE_REFERENCE,
                 plate_ocr: PlateOCR | None = None) -> None:
        self.fine_reference = fine_reference
        self.plate_ocr = plate_ocr or MockPlateOCR()
        self._cases: dict[str, CaseDraft] = {}

    def create_draft(self, *, violation_type: str, timestamp: float,
                     camera_id: str, track: Track,
                     evidence_frames: list[EvidenceFrame],
                     intersection_id: str | None = None,
                     zone_id: str | None = None,
                     details: dict[str, Any] | None = None) -> CaseDraft:
        plate = PLATE_UNKNOWN
        source = "not_read"
        if evidence_frames and not isinstance(self.plate_ocr, MockPlateOCR):
            plate = self.plate_ocr.read_plate(evidence_frames[0].path_ref) or PLATE_UNKNOWN
            source = "operator_ocr_adapter"
        case = CaseDraft(
            case_id=f"CASE-{uuid.uuid4().hex[:10].upper()}",
            violation_type=violation_type, timestamp=float(timestamp),
            camera_id=camera_id, track_id=track.track_id,
            vehicle_class=track.class_name, evidence_frames=list(evidence_frames),
            intersection_id=intersection_id, zone_id=zone_id, plate=plate,
            plate_source=source, fine_reference=self.fine_reference,
            details=dict(details or {}))
        case.audit_log.append({"action": "draft_created", "actor": "system",
                               "timestamp": float(timestamp),
                               "reason": "candidate violation; pending human review"})
        self._cases[case.case_id] = case
        return case

    def get(self, case_id: str) -> CaseDraft:
        try:
            return self._cases[case_id]
        except KeyError:
            raise KeyError(f"unknown case {case_id!r}") from None

    def list(self, *, status: CaseStatus | None = None) -> list[CaseDraft]:
        cases = list(self._cases.values())
        return [c for c in cases if status is None or c.status is status]

    def _decide(self, case_id: str, officer_id: str, reason: str,
                timestamp: float, approve: bool) -> CaseDraft:
        if not officer_id.strip():
            raise ValueError("officer_id required for a human decision")
        if not reason.strip():
            raise ValueError("reason required for a human decision")
        case = self.get(case_id)
        if case.status is not CaseStatus.PENDING_REVIEW:
            raise ValueError(f"case is {case.status.value}, not pending_review")
        case.status = CaseStatus.APPROVED if approve else CaseStatus.REJECTED
        case.audit_log.append({"action": "approved" if approve else "rejected",
                               "actor": officer_id, "timestamp": float(timestamp),
                               "reason": reason})
        return case

    def approve(self, case_id: str, officer_id: str, reason: str,
                timestamp: float = 0.0) -> CaseDraft:
        return self._decide(case_id, officer_id, reason, timestamp, True)

    def reject(self, case_id: str, officer_id: str, reason: str,
               timestamp: float = 0.0) -> CaseDraft:
        """Rejected drafts are retained for audit, never deleted here."""
        return self._decide(case_id, officer_id, reason, timestamp, False)

    def issue(self, case_id: str, officer_id: str, timestamp: float = 0.0) -> CaseDraft:
        case = self.get(case_id)
        if case.status is not CaseStatus.APPROVED:
            raise ApprovalGateError(
                f"cannot issue case in status {case.status.value}: "
                "explicit human officer approval is required first")
        if not officer_id.strip():
            raise ValueError("officer_id required to issue")
        case.status = CaseStatus.ISSUED
        case.audit_log.append({"action": "issued", "actor": officer_id,
                               "timestamp": float(timestamp),
                               "reason": "issued after officer approval"})
        return case


def _evidence(track: Track, timestamp: float, note: str) -> list[EvidenceFrame]:
    frames = []
    for i, (t, _x, _y) in enumerate(track.history[-3:]):
        frames.append(EvidenceFrame(
            frame_id=i, timestamp=t,
            path_ref=f"evidence/{track.camera_id}/track-{track.track_id}/frame-{i}.jpg",
            note=note if i == len(track.history[-3:]) - 1 else "approach"))
    if not frames:
        frames.append(EvidenceFrame(0, timestamp,
                                    f"evidence/{track.camera_id}/track-{track.track_id}/frame-0.jpg",
                                    note))
    return frames


class RedLightDetector:
    """Vehicle crossing a stop line (tripwire) while red = candidate draft.

    Yellow/green never draft. Each track drafts at most once per stop line,
    so queued or already-crossed vehicles do not re-trigger.
    """

    def __init__(self, *, stop_line: Tripwire, timeline: SignalTimeline,
                 cases: CaseManager, counted_direction: str = "in") -> None:
        self.stop_line, self.timeline, self.cases = stop_line, timeline, cases
        self.counted_direction = counted_direction
        self._drafted: set[int] = set()
        self._crossed: set[int] = set()

    def observe(self, track: Track, previous: Point | None,
                current: Point, timestamp: float) -> CaseDraft | None:
        if class_group(track.class_name) != "vehicle":
            return None
        if track.camera_id != self.stop_line.camera_id:
            return None
        direction = self.stop_line.crossing(previous, current) if previous else None
        if direction is None:
            return None
        if track.track_id in self._crossed:
            return None
        self._crossed.add(track.track_id)
        if direction != self.counted_direction:
            return None
        state = self.timeline.state_at(timestamp)
        if state is not SignalState.RED:
            return None
        if track.track_id in self._drafted:
            return None
        self._drafted.add(track.track_id)
        return self.cases.create_draft(
            violation_type="red_light", timestamp=timestamp,
            camera_id=track.camera_id, track=track,
            evidence_frames=_evidence(track, timestamp, "stop-line crossing on red"),
            intersection_id=self.timeline.intersection_id,
            details={"signal_state": state.value, "direction": direction,
                     "stop_line_id": self.stop_line.tripwire_id})


@dataclass
class SpeedCalibration:
    """Homography-lite scale: how many image pixels equal one metre at the
    calibrated ground plane for a camera/zone."""
    pixels_per_meter: float
    camera_id: str = "cam-1"
    zone_id: str | None = None

    def __post_init__(self) -> None:
        if self.pixels_per_meter <= 0:
            raise ValueError("pixels_per_meter must be positive")


def estimate_speed_kmh(track: Track, calibration: SpeedCalibration, *,
                       min_points: int = 3, min_duration_s: float = 0.5,
                       smoothing_window: int = 5) -> float | None:
    """Smoothed mean segment speed over recent track history, in km/h.
    Returns None when the track is too short to estimate responsibly."""
    history = track.history[-max(min_points, smoothing_window):]
    if len(history) < min_points:
        return None
    duration = history[-1][0] - history[0][0]
    if duration < min_duration_s:
        return None
    speeds = []
    for (t0, x0, y0), (t1, x1, y1) in zip(history, history[1:]):
        dt = t1 - t0
        if dt <= 0:
            continue
        metres = math.hypot(x1 - x0, y1 - y0) / calibration.pixels_per_meter
        speeds.append(metres / dt * 3.6)
    if not speeds:
        return None
    return round(sum(speeds) / len(speeds), 2)


@dataclass
class SpeedLimit:
    limit_kmh: float
    camera_id: str = "cam-1"
    zone_id: str | None = None
    class_limits: dict[str, float] = field(default_factory=dict)

    def limit_for(self, class_name: str) -> float:
        return float(self.class_limits.get(class_name, self.limit_kmh))


class OverspeedDetector:
    """Drafts once per vehicle pass when smoothed speed exceeds
    limit + tolerance margin. Cooldown dedups repeat observations."""

    def __init__(self, *, calibration: SpeedCalibration, limit: SpeedLimit,
                 cases: CaseManager, margin_kmh: float = 5.0,
                 cooldown_seconds: float = 60.0) -> None:
        self.calibration, self.limit, self.cases = calibration, limit, cases
        self.margin_kmh, self.cooldown_seconds = margin_kmh, cooldown_seconds
        self._last_draft: dict[int, float] = {}

    def observe(self, track: Track, timestamp: float) -> CaseDraft | None:
        if class_group(track.class_name) != "vehicle":
            return None
        if track.state is TrackState.LOST:
            return None
        if track.camera_id != self.limit.camera_id:
            return None
        last = self._last_draft.get(track.track_id)
        if last is not None and timestamp - last < self.cooldown_seconds:
            return None
        speed = estimate_speed_kmh(track, self.calibration)
        if speed is None:
            return None
        limit = self.limit.limit_for(track.class_name)
        if speed <= limit + self.margin_kmh:
            return None
        self._last_draft[track.track_id] = timestamp
        return self.cases.create_draft(
            violation_type="overspeed", timestamp=timestamp,
            camera_id=track.camera_id, track=track,
            evidence_frames=_evidence(track, timestamp, "overspeed measurement"),
            zone_id=self.limit.zone_id,
            details={"estimated_speed_kmh": speed, "limit_kmh": limit,
                     "margin_kmh": self.margin_kmh,
                     "pixels_per_meter": self.calibration.pixels_per_meter})
