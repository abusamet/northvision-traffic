# SPDX-License-Identifier: MIT
"""IoU multi-object tracking with Kalman-lite constant-velocity prediction."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from .models import BBox, Detection


class TrackState(str, Enum):
    TENTATIVE = "tentative"
    CONFIRMED = "confirmed"
    LOST = "lost"


class KalmanLite:
    """Constant-velocity filter over (x, y) with simple gain updates.

    Deliberately small: no matrix library, deterministic, easy to audit.
    State is center position + velocity; prediction advances by dt.
    """

    def __init__(self, x: float, y: float, *, process_noise: float = 0.05,
                 measurement_noise: float = 0.5) -> None:
        self.x, self.y, self.vx, self.vy = float(x), float(y), 0.0, 0.0
        self.p = 1.0  # scalar uncertainty proxy
        self.q = process_noise
        self.r = measurement_noise

    def predict(self, dt: float = 1.0) -> tuple[float, float]:
        dt = max(0.0, float(dt))
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.p += self.q * dt
        return (self.x, self.y)

    def update(self, mx: float, my: float, dt: float = 1.0) -> tuple[float, float]:
        gain = self.p / (self.p + self.r)
        rx, ry = mx - self.x, my - self.y
        self.x += gain * rx
        self.y += gain * ry
        if dt > 0:
            self.vx += (gain * rx) / dt
            self.vy += (gain * ry) / dt
        self.p *= (1.0 - gain)
        return (self.x, self.y)


@dataclass
class Track:
    track_id: int
    class_name: str
    bbox: BBox
    camera_id: str
    first_seen: float
    last_seen: float
    hits: int = 1
    missed: int = 0
    state: TrackState = TrackState.TENTATIVE
    history: list[tuple[float, float, float]] = field(default_factory=list)  # (t, cx, cy)
    _filter: KalmanLite | None = field(default=None, repr=False)

    @property
    def center(self) -> tuple[float, float]: return self.bbox.center
    @property
    def duration(self) -> float: return self.last_seen - self.first_seen
    @property
    def previous_center(self) -> tuple[float, float] | None:
        return (self.history[-2][1], self.history[-2][2]) if len(self.history) >= 2 else None


class Tracker:
    """Greedy IoU matching against Kalman-predicted boxes, per camera+class."""

    def __init__(self, *, iou_threshold: float = 0.3, min_hits: int = 2,
                 max_age: int = 5) -> None:
        if not 0.0 <= iou_threshold <= 1.0:
            raise ValueError("iou_threshold must be in [0, 1]")
        self.iou_threshold, self.min_hits, self.max_age = iou_threshold, min_hits, max_age
        self._tracks: dict[int, Track] = {}
        self._next_id = 1
        self._last_time: float | None = None

    @property
    def tracks(self) -> list[Track]:
        return [self._tracks[k] for k in sorted(self._tracks)]

    def active_tracks(self) -> list[Track]:
        return [t for t in self.tracks if t.state is not TrackState.LOST]

    def _predicted_bbox(self, track: Track, dt: float) -> BBox:
        assert track._filter is not None
        px, py = track._filter.x + track._filter.vx * dt, track._filter.y + track._filter.vy * dt
        w, h = track.bbox.width, track.bbox.height
        return BBox(px - w / 2, py - h / 2, px + w / 2, py + h / 2)

    def update(self, detections: list[Detection],
               timestamp: float | None = None) -> list[Track]:
        if timestamp is None:
            timestamp = detections[0].timestamp if detections else (self._last_time or 0.0)
        dt = 1.0 if self._last_time is None else max(0.0, timestamp - self._last_time)
        self._last_time = timestamp

        candidates: list[tuple[float, int, int]] = []  # (iou, track_id, det_idx)
        live = [t for t in self.tracks if t.state is not TrackState.LOST]
        for track in live:
            predicted = self._predicted_bbox(track, dt)
            for i, det in enumerate(detections):
                if det.camera_id != track.camera_id or det.class_name != track.class_name:
                    continue
                score = predicted.iou(det.bbox)
                if score >= self.iou_threshold:
                    candidates.append((score, track.track_id, i))
        candidates.sort(reverse=True)

        matched_tracks: set[int] = set()
        matched_dets: set[int] = set()
        for _score, tid, di in candidates:
            if tid in matched_tracks or di in matched_dets:
                continue
            matched_tracks.add(tid); matched_dets.add(di)
            track, det = self._tracks[tid], detections[di]
            assert track._filter is not None
            track._filter.predict(dt)
            track._filter.update(*det.center, dt=dt if dt > 0 else 1.0)
            track.bbox, track.last_seen = det.bbox, timestamp
            track.hits += 1; track.missed = 0
            track.history.append((timestamp, *det.center))
            if track.hits >= self.min_hits:
                track.state = TrackState.CONFIRMED

        for track in live:
            if track.track_id not in matched_tracks:
                track.missed += 1
                assert track._filter is not None
                track._filter.predict(dt)
                if track.missed > self.max_age:
                    track.state = TrackState.LOST

        for i, det in enumerate(detections):
            if i in matched_dets:
                continue
            track = Track(self._next_id, det.class_name, det.bbox, det.camera_id,
                          timestamp, timestamp)
            self._next_id += 1
            track._filter = KalmanLite(*det.center)
            track.history.append((timestamp, *det.center))
            if self.min_hits <= 1:
                track.state = TrackState.CONFIRMED
            self._tracks[track.track_id] = track
        return self.tracks

    def prune_lost(self) -> int:
        lost = [tid for tid, t in self._tracks.items() if t.state is TrackState.LOST]
        for tid in lost:
            del self._tracks[tid]
        return len(lost)
