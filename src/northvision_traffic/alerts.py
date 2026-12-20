# SPDX-License-Identifier: MIT
"""Alert routing with cooldown + dedup. Dry-run by default: nothing is sent
unless a sender callable is supplied AND dry_run is explicitly False.
WhatsApp output is a draft payload for a human to review and send."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Callable

from .events import Event

Sender = Callable[[str, dict[str, Any]], Any]
CHANNELS = ("webhook", "telegram", "whatsapp")


def webhook_payload(event: Event) -> dict[str, Any]:
    return {"source": "northvision-traffic", "event": event.to_dict()}


def telegram_payload(event: Event, chat_id: str = "") -> dict[str, Any]:
    return {"chat_id": chat_id,
            "text": f"[{event.severity.upper()}] {event.message} "
                    f"(camera {event.camera_id}, t={event.timestamp:.0f})"}


def whatsapp_draft_payload(event: Event, to: str = "") -> dict[str, Any]:
    return {"to": to, "type": "text", "draft": True,
            "text": {"body": f"NorthVision alert: {event.message} "
                             f"[camera {event.camera_id}]"}}


_BUILDERS = {"webhook": lambda e, target: webhook_payload(e),
             "telegram": telegram_payload,
             "whatsapp": whatsapp_draft_payload}


@dataclass
class RoutedAlert:
    channel: str
    payload: dict[str, Any]
    sent: bool
    suppressed_reason: str | None = None


@dataclass
class AlertRouter:
    channels: list[str] = field(default_factory=lambda: ["webhook"])
    cooldown_seconds: float = 300.0
    dry_run: bool = True
    sender: Sender | None = None
    targets: dict[str, str] = field(default_factory=dict)  # channel -> chat id / number
    min_severity: str = "info"
    _last_sent: dict[str, float] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        bad = [c for c in self.channels if c not in CHANNELS]
        if bad:
            raise ValueError(f"unknown channels: {bad}")

    _RANK = {"info": 0, "warning": 1, "critical": 2}

    def route(self, event: Event) -> list[RoutedAlert]:
        if self._RANK.get(event.severity, 0) < self._RANK.get(self.min_severity, 0):
            return [RoutedAlert(c, {}, False, "below_min_severity") for c in self.channels]
        key = event.dedup_key()
        last = self._last_sent.get(key)
        if last is not None and event.timestamp - last < self.cooldown_seconds:
            return [RoutedAlert(c, {}, False, "cooldown") for c in self.channels]
        self._last_sent[key] = event.timestamp
        out = []
        for channel in self.channels:
            payload = _BUILDERS[channel](event, self.targets.get(channel, ""))
            sent = False
            if not self.dry_run and self.sender is not None:
                self.sender(channel, payload)
                sent = True
            out.append(RoutedAlert(channel, payload, sent,
                                   None if sent else "dry_run"))
        return out

    def route_many(self, events: list[Event]) -> list[RoutedAlert]:
        return [a for e in events for a in self.route(e)]


def payload_json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, indent=2, sort_keys=True)
