# SPDX-License-Identifier: MIT
"""Static navy/gold dashboard HTML generation (no external assets)."""
from __future__ import annotations

import html
from typing import Any

from .analytics import HeatmapGrid
from .cameras import CameraConfig
from .events import Event

NAVY, GOLD = "#0b1f3a", "#c9a227"


def _rows(mapping: dict[str, Any]) -> str:
    if not mapping:
        return "<tr><td colspan='2'>No data yet</td></tr>"
    return "".join(
        f"<tr><td>{html.escape(str(k))}</td><td>{html.escape(str(v))}</td></tr>"
        for k, v in sorted(mapping.items(), key=lambda kv: str(kv[0])))


def generate_dashboard_html(*, title: str = "NorthVision Traffic",
                            summary: dict[str, Any] | None = None,
                            events: list[Event] | None = None,
                            cameras: list[CameraConfig] | None = None,
                            heatmap: HeatmapGrid | None = None,
                            pending_cases: int = 0) -> str:
    summary, events, cameras = summary or {}, events or [], cameras or []
    cam_rows = "".join(
        f"<tr><td>{html.escape(c.camera_id)}</td><td>{html.escape(c.name)}</td>"
        f"<td>{html.escape(c.safe_dict()['url'])}</td>"
        f"<td>{'enabled' if c.enabled else 'disabled'}</td></tr>" for c in cameras)
    event_rows = "".join(
        f"<tr><td>{html.escape(e.event_type)}</td><td>{html.escape(e.severity)}</td>"
        f"<td>{html.escape(e.camera_id)}</td><td>{html.escape(e.message)}</td></tr>"
        for e in events[-50:])
    heat = ""
    if heatmap is not None:
        cells = "".join(
            "<tr>" + "".join(
                f"<td style='background:rgba(201,162,39,{v:.2f})'>{'' if v == 0 else v}</td>"
                for v in row) + "</tr>" for row in heatmap.normalized())
        heat = f"<h2>Activity heat map</h2><table class='heat'>{cells}</table>"
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>
body{{font-family:system-ui,sans-serif;background:{NAVY};color:#f4f1e6;margin:0;padding:24px}}
h1{{color:{GOLD};margin:0 0 4px}} h2{{color:{GOLD};margin-top:28px}}
.card{{background:#12294d;border:1px solid {GOLD};border-radius:12px;padding:16px;margin:12px 0}}
table{{border-collapse:collapse;width:100%}} td,th{{padding:6px 10px;border-bottom:1px solid #2a4470;text-align:left}}
.heat td{{width:28px;height:22px;text-align:center;font-size:11px}}
.badge{{background:{GOLD};color:{NAVY};border-radius:999px;padding:2px 10px;font-weight:700}}
</style></head><body>
<h1>{html.escape(title)}</h1>
<p>AI camera video management &mdash; prototype pipeline.
<span class="badge">{pending_cases} case draft(s) pending human review</span></p>
<div class="card"><h2>Detections by class</h2>
<table>{_rows(summary.get('by_class', {}))}</table></div>
<div class="card"><h2>Detections by camera</h2>
<table>{_rows(summary.get('by_camera', {}))}</table></div>
<div class="card"><h2>Events by type</h2>
<table>{_rows(summary.get('events_by_type', {}))}</table></div>
<div class="card"><h2>Cameras</h2><table>
<tr><th>ID</th><th>Name</th><th>Stream (masked)</th><th>State</th></tr>{cam_rows}</table></div>
<div class="card"><h2>Recent events</h2><table>
<tr><th>Type</th><th>Severity</th><th>Camera</th><th>Message</th></tr>{event_rows}</table></div>
<div class="card">{heat}</div>
<p>Generated locally by NorthVision Traffic. No external assets. Enforcement
case drafts require human officer approval before any issuing.</p>
</body></html>
"""
