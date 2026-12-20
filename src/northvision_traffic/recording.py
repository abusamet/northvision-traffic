# SPDX-License-Identifier: MIT
"""Recording segment index and retention policy (metadata only, no media)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Segment:
    segment_id: str
    camera_id: str
    start: float
    end: float
    size_bytes: int
    path: str
    event_types: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.end < self.start:
            raise ValueError("segment end before start")
        if self.size_bytes < 0:
            raise ValueError("size_bytes must be non-negative")

    @property
    def duration(self) -> float: return self.end - self.start


@dataclass
class RetentionPolicy:
    max_age_seconds: float | None = 7 * 24 * 3600
    max_total_bytes: int | None = None
    keep_event_segments: bool = True


class RecordingIndex:
    def __init__(self, policy: RetentionPolicy | None = None) -> None:
        self.policy = policy or RetentionPolicy()
        self._segments: dict[str, Segment] = {}

    def add(self, segment: Segment) -> Segment:
        if segment.segment_id in self._segments:
            raise ValueError(f"duplicate segment {segment.segment_id!r}")
        self._segments[segment.segment_id] = segment
        return segment

    def list(self, *, camera_id: str | None = None) -> list[Segment]:
        segs = sorted(self._segments.values(), key=lambda s: (s.start, s.segment_id))
        return [s for s in segs if camera_id is None or s.camera_id == camera_id]

    def search(self, *, start: float | None = None, end: float | None = None,
               event_type: str | None = None,
               camera_id: str | None = None) -> list[Segment]:
        out = []
        for seg in self.list(camera_id=camera_id):
            if start is not None and seg.end < start:
                continue
            if end is not None and seg.start > end:
                continue
            if event_type and event_type not in seg.event_types:
                continue
            out.append(seg)
        return out

    @property
    def total_bytes(self) -> int:
        return sum(s.size_bytes for s in self._segments.values())

    def __len__(self) -> int: return len(self._segments)

    def apply_retention(self, now: float) -> list[Segment]:
        """Expire by age, then oldest-first until under the size cap.
        Returns removed segments; caller deletes the actual files."""
        removed: list[Segment] = []
        protected = (lambda s: bool(s.event_types)) if self.policy.keep_event_segments \
            else (lambda s: False)
        if self.policy.max_age_seconds is not None:
            cutoff = now - self.policy.max_age_seconds
            for seg in self.list():
                if seg.end < cutoff and not protected(seg):
                    removed.append(self._segments.pop(seg.segment_id))
        if self.policy.max_total_bytes is not None:
            for seg in self.list():  # oldest first
                if self.total_bytes <= self.policy.max_total_bytes:
                    break
                if protected(seg):
                    continue
                removed.append(self._segments.pop(seg.segment_id))
        return removed
