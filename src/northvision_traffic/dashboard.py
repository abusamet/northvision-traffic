# SPDX-License-Identifier: MIT
"""Dark navy/gold VMS dashboard: single self-contained HTML + JSON export.

v0.2.0 operator console: camera grid tiles with status, SVG map with
camera pins, live-style event feed, case-draft review queue, SVG
analytics charts, client-side search/filter, and a CSS design system
(tokens/cards/buttons/badges, see docs/brand.md). One generated HTML
file, no external assets. Same data exports as JSON via
build_dashboard_data()/export_dashboard_json(). All interpolated values
escaped; stream URLs only masked; case drafts are review-only — the
dashboard cannot approve, fine, or issue.
"""
from __future__ import annotations

import html
import json
import math
from collections import Counter
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from .analytics import HeatmapGrid
from .cameras import CameraConfig
from .events import Event

# Design tokens (docs/brand.md) — single source for Python-generated SVG.
NAVY, GOLD = "#0b1f3a", "#c9a227"
DEEP, PANEL, PANEL2 = "#071528", "#10264a", "#0d2040"
INK, MUTED, LINE = "#f4f1e6", "#9db2d0", "#274574"
STATUS_COLORS = {"online": "#3ecf8e", "recording": "#3ecf8e",
                 "offline": "#e5534b", "disabled": "#8b98a9",
                 "unknown": GOLD, "warning": "#e8a13a"}
SEVERITY_COLORS = {"info": "#5aa9e6", "warning": "#e8a13a",
                   "critical": "#e5534b"}
CASE_STATUS_COLORS = {"pending_review": "#e8a13a", "approved": "#3ecf8e",
                      "rejected": "#e5534b", "issued": GOLD}

# Inline compass-camera logo mark (assets/logo.svg), currentColor-free so
# it renders identically offline. Kept small; favicon is assets/favicon.svg.
LOGO_SVG = (
    "<svg class='logo' viewBox='0 0 64 64' role='img' "
    "aria-label='NorthVision Traffic logo'>"
    f"<circle cx='32' cy='32' r='29' fill='{NAVY}' stroke='{GOLD}' stroke-width='3'/>"
    f"<path d='M32 7 L38 26 L32 21 L26 26 Z' fill='{GOLD}'/>"
    f"<path d='M32 57 L26 38 L32 43 L38 38 Z' fill='#31598f'/>"
    f"<path d='M7 32 L26 26 L21 32 L26 38 Z' fill='#31598f'/>"
    f"<path d='M57 32 L38 38 L43 32 L38 26 Z' fill='#31598f'/>"
    f"<circle cx='32' cy='32' r='11' fill='none' stroke='{INK}' stroke-width='3'/>"
    f"<circle cx='32' cy='32' r='5' fill='{GOLD}'/>"
    f"<circle cx='36' cy='28' r='1.8' fill='{INK}'/></svg>")


def _esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def _case_dict(case: Any) -> dict[str, Any]:
    if isinstance(case, Mapping):
        return dict(case)
    if hasattr(case, "to_dict"):
        return dict(case.to_dict())
    raise TypeError(f"unsupported case object: {type(case).__name__}")


def _status_of(camera: CameraConfig,
               camera_status: Mapping[str, Any] | None) -> str:
    raw = (camera_status or {}).get(camera.camera_id)
    if isinstance(raw, Mapping):
        raw = raw.get("status")
    if raw:
        return str(raw).lower()
    return "online" if camera.enabled else "disabled"


def _normalise_latlon(locations: Mapping[str, Any] | None
                      ) -> dict[str, dict[str, float]]:
    pts: dict[str, tuple[float, float]] = {}
    for cid, raw in (locations or {}).items():
        if isinstance(raw, (list, tuple)) and len(raw) == 2:
            try:
                pts[str(cid)] = (float(raw[0]), float(raw[1]))
            except (TypeError, ValueError):
                continue
    if not pts:
        return {}
    lats = [p[0] for p in pts.values()]; lons = [p[1] for p in pts.values()]
    lat_span = (max(lats) - min(lats)) or 1.0
    lon_span = (max(lons) - min(lons)) or 1.0
    out = {}
    for cid, (lat, lon) in pts.items():
        x = 8 + 84 * (lon - min(lons)) / lon_span if len(pts) > 1 else 50.0
        y = 88 - 76 * (lat - min(lats)) / lat_span if len(pts) > 1 else 50.0
        out[cid] = {"x": round(x, 2), "y": round(y, 2), "lat": lat, "lon": lon}
    return out


def _location_of(camera: CameraConfig, locations: Mapping[str, Any] | None,
                 index: int, total: int) -> tuple[float, float]:
    raw = (locations or {}).get(camera.camera_id)
    if isinstance(raw, Mapping) and "x" in raw and "y" in raw:
        return (min(96.0, max(4.0, float(raw["x"]))),
                min(92.0, max(8.0, float(raw["y"]))))
    if total <= 1:
        return (50.0, 50.0)
    angle = index * 2.399963
    radius = 14.0 + 26.0 * math.sqrt(index / max(total - 1, 1))
    return (min(94.0, max(6.0, 50 + radius * math.cos(angle))),
            min(90.0, max(10.0, 50 + radius * 0.72 * math.sin(angle))))


def build_dashboard_data(*, title: str = "NorthVision Traffic",
                         summary: Mapping[str, Any] | None = None,
                         events: Sequence[Event] | None = None,
                         cameras: Sequence[CameraConfig] | None = None,
                         heatmap: HeatmapGrid | None = None,
                         cases: Iterable[Any] | None = None,
                         pending_cases: int | None = None,
                         camera_status: Mapping[str, Any] | None = None,
                         camera_locations: Mapping[str, Any] | None = None,
                         generated_at: str | None = None) -> dict[str, Any]:
    """JSON-serialisable dashboard data model; source for HTML + JSON."""
    summary = dict(summary or {}); events = list(events or [])
    cameras = list(cameras or [])
    case_dicts = [_case_dict(c) for c in (cases or [])]
    if pending_cases is None:
        pending_cases = sum(1 for c in case_dicts
                            if c.get("status") == "pending_review")
    latlon = _normalise_latlon(camera_locations)
    merged: dict[str, Any] = dict(camera_locations or {}); merged.update(latlon)
    events_by_camera = Counter(e.camera_id for e in events)
    last_event: dict[str, Event] = {}
    for e in events:
        last_event[e.camera_id] = e
    by_camera = summary.get("by_camera", {}) or {}
    rows = []
    for i, cam in enumerate(cameras):
        status = _status_of(cam, camera_status)
        x, y = _location_of(cam, merged, i, len(cameras))
        extra = (camera_status or {}).get(cam.camera_id)
        extra = extra if isinstance(extra, Mapping) else {}
        last = last_event.get(cam.camera_id)
        rows.append({
            "camera_id": cam.camera_id, "name": cam.name, "status": status,
            "enabled": cam.enabled,
            "stream_url_masked": cam.safe_dict()["url"],
            "tags": list(cam.tags),
            "detections": int(by_camera.get(cam.camera_id, 0)),
            "events": int(events_by_camera.get(cam.camera_id, 0)),
            "last_event": ({"event_type": last.event_type,
                            "severity": last.severity,
                            "timestamp": last.timestamp,
                            "message": last.message} if last else None),
            "map": {"x": round(x, 2), "y": round(y, 2),
                    **({"lat": latlon[cam.camera_id]["lat"],
                        "lon": latlon[cam.camera_id]["lon"]}
                       if cam.camera_id in latlon else {})},
            "fps": extra.get("fps"), "resolution": extra.get("resolution")})
    sc = Counter(c["status"] for c in rows)
    sev = Counter(e.severity for e in events)
    return {
        "schema": "northvision-traffic/dashboard@2", "title": title,
        "generated_at": generated_at,
        "kpis": {"cameras_total": len(rows),
                 "cameras_online": int(sc.get("online", 0) + sc.get("recording", 0)),
                 "cameras_offline": int(sc.get("offline", 0)),
                 "detections": int(summary.get("detections", 0) or 0),
                 "events": len(events),
                 "critical_events": int(sev.get("critical", 0)),
                 "pending_cases": int(pending_cases),
                 "cases_total": len(case_dicts)},
        "cameras": rows, "events": [e.to_dict() for e in events],
        "cases": case_dicts,
        "analytics": {
            "by_class": dict(summary.get("by_class", {}) or {}),
            "by_group": dict(summary.get("by_group", {}) or {}),
            "by_camera": dict(by_camera),
            "by_zone": dict(summary.get("by_zone", {}) or {}),
            "events_by_type": dict(summary.get("events_by_type", {}) or {}),
            "events_by_severity": dict(sev),
            "cases_by_status": dict(Counter(str(c.get("status", "unknown"))
                                            for c in case_dicts)),
            "peak_hours_utc": [list(p) for p in
                               summary.get("peak_hours_utc", []) or []],
            "heatmap": ({"grid": heatmap.grid(),
                         "normalized": heatmap.normalized(),
                         "total": heatmap.total} if heatmap else None)},
        "notes": ["Prototype pipeline; demo detections may be synthetic.",
                  "Case drafts require human officer approval; this "
                  "dashboard cannot approve, fine, or issue.",
                  "Stream URLs masked; credentials stay in env vars."]}


def export_dashboard_json(*, indent: int = 2, **kwargs: Any) -> str:
    return json.dumps(build_dashboard_data(**kwargs), indent=indent,
                      ensure_ascii=False, default=str)


def write_dashboard_json(path: str | Path, **kwargs: Any) -> Path:
    target = Path(path)
    target.write_text(export_dashboard_json(**kwargs) + "\n", encoding="utf-8")
    return target


# ------------------------------------------------------------------ SVG

def svg_bar_chart(mapping: Mapping[str, Any], *, width: int = 520,
                  bar_height: int = 22, color: str = GOLD) -> str:
    items = sorted(((str(k), float(v)) for k, v in mapping.items()),
                   key=lambda kv: -kv[1])[:10]
    if not items:
        return "<p class='muted'>No data yet</p>"
    peak = max(v for _, v in items) or 1.0
    label_w, plot_w = 150, max(width - 150 - 52, 60)
    height = len(items) * (bar_height + 8) + 6
    rows = []
    for i, (label, value) in enumerate(items):
        y = 4 + i * (bar_height + 8); w = max(2.0, plot_w * value / peak)
        shown = int(value) if value == int(value) else round(value, 2)
        rows.append(
            f"<text x='{label_w-8}' y='{y+bar_height*0.72:.0f}' class='svg-label' "
            f"text-anchor='end'>{_esc(label)}</text>"
            f"<rect x='{label_w}' y='{y}' width='{plot_w}' height='{bar_height}' "
            f"rx='5' fill='{PANEL2}'/>"
            f"<rect x='{label_w}' y='{y}' width='{w:.1f}' height='{bar_height}' "
            f"rx='5' fill='{color}'/>"
            f"<text x='{label_w+w+8:.0f}' y='{y+bar_height*0.72:.0f}' "
            f"class='svg-value'>{_esc(shown)}</text>")
    return (f"<svg viewBox='0 0 {width} {height}' class='chart' role='img' "
            f"aria-label='bar chart'>{''.join(rows)}</svg>")


def svg_peak_hours(peak_hours: Sequence[Sequence[Any]], *,
                   width: int = 520, height: int = 150) -> str:
    pairs = [(int(h), float(c)) for h, c in peak_hours if 0 <= int(h) < 24]
    if not pairs:
        return "<p class='muted'>No peak-hour data yet</p>"
    peak = max(c for _, c in pairs) or 1.0
    slot = width / 24.0; by_hour = dict(pairs); cols = []
    for hour in range(24):
        count = by_hour.get(hour, 0.0)
        h = max(2.0, (height - 34) * count / peak) if count else 2.0
        x = hour * slot + 2
        fill = GOLD if count == peak and count else "#31598f"
        cols.append(f"<rect x='{x:.1f}' y='{height-22-h:.1f}' width='{slot-4:.1f}' "
                    f"height='{h:.1f}' rx='3' fill='{fill}'>"
                    f"<title>{hour:02d}:00 UTC — {_esc(int(count))}</title></rect>")
        if hour % 3 == 0:
            cols.append(f"<text x='{x+slot/2-2:.0f}' y='{height-6}' "
                        f"class='svg-label' text-anchor='middle'>{hour:02d}</text>")
    return (f"<svg viewBox='0 0 {width} {height}' class='chart' role='img' "
            f"aria-label='peak hours chart'>{''.join(cols)}</svg>")


def svg_map(camera_rows: Sequence[Mapping[str, Any]], *,
            width: int = 720, height: int = 460) -> str:
    """Stylised dark offline map (no tiles) with a pin per camera."""
    parts = []
    for i in range(26):
        bx = (i * 173) % (width - 70) + 12; by = (i * 97) % (height - 56) + 10
        parts.append(f"<rect x='{bx}' y='{by}' width='{34+(i%3)*16}' "
                     f"height='{20+(i%4)*7}' rx='3' class='block'/>")
    for i in range(1, 8):
        x = width * i / 8
        parts.append(f"<line x1='{x:.0f}' y1='0' x2='{x+(30 if i%2 else -24)}' "
                     f"y2='{height}' class='road'/>")
    for i in range(1, 6):
        y = height * i / 6
        parts.append(f"<line x1='0' y1='{y:.0f}' x2='{width}' "
                     f"y2='{y+(18 if i%2 else -14)}' class='road'/>")
    parts.append(f"<path d='M0 {height*0.78:.0f} C {width*0.3:.0f} {height*0.6:.0f}, "
                 f"{width*0.55:.0f} {height*0.95:.0f}, {width} {height*0.7:.0f}' "
                 f"class='river'/>")
    for cam in camera_rows:
        pos = cam.get("map", {}) or {}
        x = width * float(pos.get("x", 50)) / 100.0
        y = height * float(pos.get("y", 50)) / 100.0
        color = STATUS_COLORS.get(str(cam.get("status")), GOLD)
        cid, name = _esc(cam.get("camera_id", "")), _esc(cam.get("name", ""))
        parts.append(
            f"<g class='pin' data-camera='{cid}'>"
            f"<circle cx='{x:.0f}' cy='{y:.0f}' r='15' fill='{color}' opacity='0.22'/>"
            f"<circle cx='{x:.0f}' cy='{y:.0f}' r='7' fill='{color}' "
            f"stroke='{DEEP}' stroke-width='2'/>"
            f"<text x='{x:.0f}' y='{y-20:.0f}' class='pin-label' "
            f"text-anchor='middle'>{cid}</text>"
            f"<title>{cid} — {name} ({_esc(cam.get('status',''))})</title></g>")
    if not camera_rows:
        parts.append("<text x='50%' y='50%' class='pin-label' "
                     "text-anchor='middle'>No cameras registered</text>")
    return (f"<svg viewBox='0 0 {width} {height}' class='map' role='img' "
            f"aria-label='camera map'>{''.join(parts)}</svg>")


# ------------------------------------------------------------ HTML pieces

def _kpi_cards(data: Mapping[str, Any]) -> str:
    k = data["kpis"]
    cards = [("Cameras online", f"{k['cameras_online']}/{k['cameras_total']}",
              f"{k['cameras_offline']} offline"),
             ("Detections", k["detections"], "in current window"),
             ("Events", k["events"], f"{k['critical_events']} critical"),
             ("Case drafts pending", k["pending_cases"], "human review required")]
    return "".join(
        f"<div class='kpi card'><div class='kpi-label'>{_esc(a)}</div>"
        f"<div class='kpi-value'>{_esc(b)}</div>"
        f"<div class='kpi-sub'>{_esc(c)}</div></div>" for a, b, c in cards)


def _camera_tiles(rows: Sequence[Mapping[str, Any]]) -> str:
    if not rows:
        return "<p class='muted'>No cameras registered yet.</p>"
    tiles = []
    for cam in rows:
        status = str(cam.get("status", "unknown"))
        color = STATUS_COLORS.get(status, GOLD)
        last = cam.get("last_event") or {}
        meta = " · ".join(str(v) for v in (
            cam.get("resolution"),
            f"{cam['fps']} fps" if cam.get("fps") else None) if v)
        search = _esc(f"{cam['camera_id']} {cam['name']} {status} "
                      f"{' '.join(cam.get('tags', []))}".lower())
        live = "LIVE" if status in ("online", "recording") else status.upper()
        tiles.append(f"""
<article class="tile filterable" data-kind="camera" data-status="{_esc(status)}"
 data-camera="{_esc(cam['camera_id'])}" data-search="{search}">
 <div class="viewport"><span class="rec" style="background:{color}"></span>
  <span class="viewport-id">{_esc(cam['camera_id'])}</span>
  <span class="viewport-note">{_esc(live)}</span></div>
 <div class="tile-body">
  <div class="tile-title">{_esc(cam['name'])}
   <span class="badge badge-outline" style="--badge:{color}">{_esc(status)}</span></div>
  <div class="muted mono">{_esc(cam['stream_url_masked'])}</div>
  <div class="tile-stats"><span>{_esc(cam['detections'])} detections</span>
   <span>{_esc(cam['events'])} events</span>{f"<span>{_esc(meta)}</span>" if meta else ""}</div>
  <div class="muted">{_esc(last.get('message', 'No events yet'))}</div>
 </div></article>""")
    return "".join(tiles)


def _event_feed(events: Sequence[Mapping[str, Any]]) -> str:
    if not events:
        return "<p class='muted'>No events yet.</p>"
    items = []
    for e in reversed(events[-60:]):
        sev = str(e.get("severity", "info"))
        color = SEVERITY_COLORS.get(sev, GOLD)
        search = _esc(f"{e.get('event_type','')} {e.get('camera_id','')} {sev} "
                      f"{e.get('message','')}".lower())
        items.append(f"""
<li class="feed-item filterable" data-kind="event" data-severity="{_esc(sev)}"
 data-camera="{_esc(e.get('camera_id',''))}" data-search="{search}">
 <span class="dot" style="background:{color}"></span>
 <div><div class="feed-head"><strong>{_esc(e.get('event_type',''))}</strong>
  <span class="badge badge-outline" style="--badge:{color}">{_esc(sev)}</span>
  <span class="muted">{_esc(e.get('camera_id',''))} · t={_esc(e.get('timestamp',''))}</span></div>
 <div class="muted">{_esc(e.get('message',''))}</div></div></li>""")
    return f"<ul class='feed'>{''.join(items)}</ul>"


def _case_queue(cases: Sequence[Mapping[str, Any]]) -> str:
    if not cases:
        return ("<p class='muted'>No case drafts. Red-light / overspeed / "
                "BD-rule drafts appear here for officer review.</p>")
    ordered = sorted(cases, key=lambda c: (
        0 if c.get("status") == "pending_review" else 1,
        -float(c.get("timestamp", 0) or 0)))
    cards = []
    for case in ordered:
        status = str(case.get("status", "unknown"))
        color = CASE_STATUS_COLORS.get(status, GOLD)
        d = case.get("details", {}) or {}
        bits = []
        if d.get("estimated_speed_kmh") is not None:
            bits.append(f"{d['estimated_speed_kmh']} km/h vs limit "
                        f"{d.get('limit_kmh', '?')} km/h")
        if d.get("signal_state"):
            bits.append(f"signal: {d['signal_state']}")
        evidence = case.get("evidence_frames", []) or []
        search = _esc(f"{case.get('case_id','')} {case.get('violation_type','')} "
                      f"{case.get('camera_id','')} {status} "
                      f"{case.get('vehicle_class','')}".lower())
        cards.append(f"""
<article class="case filterable" data-kind="case" data-status="{_esc(status)}"
 data-camera="{_esc(case.get('camera_id',''))}" data-search="{search}">
 <div class="case-head"><strong>{_esc(case.get('violation_type',''))}</strong>
  <span class="badge badge-outline" style="--badge:{color}">{_esc(status)}</span></div>
 <div class="muted mono">{_esc(case.get('case_id',''))}</div>
 <div class="tile-stats"><span>{_esc(case.get('vehicle_class',''))}</span>
  <span>plate {_esc(case.get('plate','PLATE-UNKNOWN'))}</span>
  <span>{len(evidence)} evidence frame(s)</span>
  <span>{_esc(case.get('camera_id',''))}</span></div>
 {f"<div class='muted'>{_esc(' · '.join(bits))}</div>" if bits else ""}
 <div class="case-actions">
  <button class="btn" type="button" disabled title="Officer approval happens in the case system, not this dashboard">Approve</button>
  <button class="btn btn-ghost" type="button" disabled title="Officer approval happens in the case system, not this dashboard">Reject</button>
  <span class="muted">human officer gate</span></div>
</article>""")
    return "".join(cards)


def _heatmap_table(heatmap: HeatmapGrid | None) -> str:
    if heatmap is None:
        return "<p class='muted'>No heat-map data yet</p>"
    cells = "".join("<tr>" + "".join(
        f"<td style='background:rgba(201,162,39,{v:.2f})'>"
        f"{'' if v == 0 else v}</td>" for v in row) + "</tr>"
        for row in heatmap.normalized())
    return f"<table class='heat'>{cells}</table>"


# ------------------------------------------------------- design system CSS
# Tokens mirror docs/brand.md. Components: .card .kpi .tile .btn .badge
# .feed-item .case .toolbar inputs. Spacing scale 4/8/12/16/22px.

_CSS = """
:root{
 --nv-navy:#0b1f3a; --nv-deep:#071528; --nv-panel:#10264a; --nv-panel-2:#0d2040;
 --nv-gold:#c9a227; --nv-gold-soft:rgba(201,162,39,.16);
 --nv-ink:#f4f1e6; --nv-muted:#9db2d0; --nv-line:#274574;
 --nv-ok:#3ecf8e; --nv-warn:#e8a13a; --nv-danger:#e5534b; --nv-info:#5aa9e6;
 --nv-radius:16px; --nv-radius-sm:10px;
 --nv-space-1:4px; --nv-space-2:8px; --nv-space-3:12px; --nv-space-4:16px;
 --nv-space-5:22px; --nv-shadow:0 10px 28px rgba(0,0,0,.35);
 --nv-font:system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;
 --nv-font-mono:ui-monospace,SFMono-Regular,Consolas,monospace;
}
*{box-sizing:border-box}
body{font-family:var(--nv-font);color:var(--nv-ink);margin:0;
 padding:var(--nv-space-5);min-height:100vh;
 background:radial-gradient(1100px 520px at 85% -10%,#173763 0,var(--nv-deep) 55%)}
header.top{display:flex;flex-wrap:wrap;gap:14px;align-items:center;
 justify-content:space-between}
.brand{display:flex;gap:14px;align-items:center}
.logo{width:56px;height:56px;flex:none}
h1{color:var(--nv-gold);margin:0;font-size:30px;letter-spacing:.4px}
h2{color:var(--nv-gold);margin:0 0 var(--nv-space-3);font-size:17px;
 letter-spacing:.6px;text-transform:uppercase}
h3{color:var(--nv-ink);margin:18px 0 8px;font-size:14px}
.sub{color:var(--nv-muted);margin:4px 0 0}
.muted{color:var(--nv-muted);font-size:13px}
.mono{font-family:var(--nv-font-mono);font-size:12px;word-break:break-all}
/* badges */
.badge{display:inline-block;background:var(--nv-gold);color:var(--nv-navy);
 border-radius:999px;padding:4px 12px;font-weight:700;font-size:13px}
.badge-outline{background:transparent;border:1px solid var(--badge,var(--nv-gold));
 color:var(--badge,var(--nv-gold));padding:1px 9px;font-size:11px;
 text-transform:uppercase;letter-spacing:.6px}
/* buttons */
.btn{background:var(--nv-gold);color:var(--nv-navy);border:1px solid var(--nv-gold);
 border-radius:8px;padding:6px 14px;font-weight:700;font-family:var(--nv-font)}
.btn-ghost{background:transparent;color:var(--nv-muted);border-color:var(--nv-line)}
.btn:disabled{opacity:.55;cursor:not-allowed}
.btn:focus-visible,input:focus-visible,select:focus-visible{
 outline:2px solid var(--nv-gold);outline-offset:2px}
/* cards + KPIs */
.card{background:linear-gradient(160deg,var(--nv-panel),var(--nv-panel-2));
 border:1px solid var(--nv-line);border-radius:var(--nv-radius);
 padding:var(--nv-space-4);box-shadow:var(--nv-shadow)}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));
 gap:14px;margin:18px 0}
.kpi-label{color:var(--nv-muted);font-size:12px;text-transform:uppercase;
 letter-spacing:1px}
.kpi-value{font-size:34px;font-weight:800;color:var(--nv-gold);line-height:1.15}
.kpi-sub{color:var(--nv-muted);font-size:13px}
/* toolbar / inputs */
.toolbar{display:flex;flex-wrap:wrap;gap:10px;margin:0 0 var(--nv-space-4);
 align-items:center}
.toolbar input,.toolbar select{background:var(--nv-panel-2);color:var(--nv-ink);
 border:1px solid var(--nv-line);border-radius:var(--nv-radius-sm);
 padding:10px 12px;font-size:14px;font-family:var(--nv-font)}
.toolbar input{flex:1 1 260px}
/* layout */
.layout{display:grid;grid-template-columns:1.55fr 1fr;gap:var(--nv-space-4);
 align-items:start}
@media(max-width:980px){.layout{grid-template-columns:1fr}}
.stack{display:grid;gap:var(--nv-space-4)}
/* camera tiles */
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:14px}
.tile{background:var(--nv-panel-2);border:1px solid var(--nv-line);
 border-radius:14px;overflow:hidden}
.viewport{position:relative;height:118px;border-bottom:1px solid var(--nv-line);
 background:repeating-linear-gradient(0deg,rgba(255,255,255,.045) 0 2px,transparent 2px 5px),
 linear-gradient(140deg,#12315e,#081a33 70%)}
.viewport::after{content:'';position:absolute;inset:14px;
 border:1px dashed rgba(201,162,39,.5);border-radius:8px}
.rec{position:absolute;top:12px;left:12px;width:10px;height:10px;border-radius:50%}
.viewport-id{position:absolute;left:30px;top:8px;font-weight:700;color:var(--nv-gold)}
.viewport-note{position:absolute;right:12px;top:8px;font-size:11px;
 letter-spacing:1.5px}
.tile-body{padding:12px 14px;display:grid;gap:6px}
.tile-title{font-weight:700;display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.tile-stats{display:flex;flex-wrap:wrap;gap:12px;font-size:13px}
/* map + charts */
.map,.chart{width:100%;height:auto;display:block}
.map{background:linear-gradient(150deg,#0c2142,var(--nv-deep));
 border-radius:12px;border:1px solid var(--nv-line)}
.road{stroke:#2b4d82;stroke-width:7;stroke-linecap:round;opacity:.75}
.river{fill:none;stroke:#1d5f7a;stroke-width:16;opacity:.5;stroke-linecap:round}
.block{fill:#122c52;opacity:.8}
.pin-label{fill:var(--nv-ink);font-size:13px;font-weight:700}
.svg-label{fill:var(--nv-muted);font-size:12px}
.svg-value{fill:var(--nv-ink);font-size:12px;font-weight:700}
/* feed + cases */
.feed{list-style:none;margin:0;padding:0;display:grid;gap:10px;
 max-height:560px;overflow:auto}
.feed-item{display:flex;gap:10px;background:var(--nv-panel-2);
 border:1px solid var(--nv-line);border-radius:12px;padding:10px 12px}
.dot{width:10px;height:10px;border-radius:50%;margin-top:5px;flex:none}
.feed-head{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.case{background:var(--nv-panel-2);border:1px solid var(--nv-line);
 border-left:4px solid var(--nv-gold);border-radius:12px;
 padding:12px 14px;display:grid;gap:6px;margin-bottom:12px}
.case-head{display:flex;gap:10px;align-items:center;justify-content:space-between}
.case-actions{display:flex;gap:8px;align-items:center}
.heat{border-collapse:collapse}
.heat td{width:26px;height:20px;text-align:center;font-size:10px}
.hidden-by-filter{display:none!important}
footer{color:var(--nv-muted);font-size:13px;margin-top:20px}
"""

_JS = """
(function(){
 var q=document.getElementById('nv-search'),sev=document.getElementById('nv-severity'),
 st=document.getElementById('nv-status'),cam=document.getElementById('nv-camera'),
 count=document.getElementById('nv-count');
 function apply(){
  var needle=(q.value||'').toLowerCase().trim(),shown=0,total=0;
  document.querySelectorAll('.filterable').forEach(function(el){
   total++;var ok=true;
   if(needle&&(el.dataset.search||'').indexOf(needle)===-1)ok=false;
   if(sev.value&&el.dataset.kind==='event'&&el.dataset.severity!==sev.value)ok=false;
   if(st.value&&el.dataset.status&&el.dataset.status!==st.value)ok=false;
   if(cam.value&&el.dataset.camera!==cam.value)ok=false;
   el.classList.toggle('hidden-by-filter',!ok);if(ok)shown++;
  });
  count.textContent=shown+' / '+total+' shown';
 }
 [q,sev,st,cam].forEach(function(el){el.addEventListener('input',apply);
  el.addEventListener('change',apply);});
 apply();
})();
"""


def generate_dashboard_html(*, title: str = "NorthVision Traffic",
                            summary: dict[str, Any] | None = None,
                            events: list[Event] | None = None,
                            cameras: list[CameraConfig] | None = None,
                            heatmap: HeatmapGrid | None = None,
                            pending_cases: int | None = None,
                            cases: Iterable[Any] | None = None,
                            camera_status: Mapping[str, Any] | None = None,
                            camera_locations: Mapping[str, Any] | None = None,
                            generated_at: str | None = None) -> str:
    """v0.2.0 dark VMS console as one HTML string (v0.1.0-compatible)."""
    data = build_dashboard_data(
        title=title, summary=summary, events=events, cameras=cameras,
        heatmap=heatmap, cases=cases, pending_cases=pending_cases,
        camera_status=camera_status, camera_locations=camera_locations,
        generated_at=generated_at)
    a = data["analytics"]
    options = "".join(
        f"<option value='{_esc(c['camera_id'])}'>{_esc(c['camera_id'])} — "
        f"{_esc(c['name'])}</option>" for c in data["cameras"])
    embedded = (json.dumps(data, ensure_ascii=False, default=str)
                .replace("<", "\\u003c").replace(">", "\\u003e")
                .replace("&", "\\u0026"))
    generated = f" · generated {_esc(generated_at)}" if generated_at else ""
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_esc(title)}</title><style>{_CSS}</style></head><body>
<header class="top"><div class="brand">{LOGO_SVG}<div><h1>{_esc(title)}</h1>
<p class="sub">AI camera video management &mdash; Bangladesh traffic console{generated}</p></div></div>
<span class="badge">{data['kpis']['pending_cases']} case draft(s) pending human review</span></header>
<section class="kpis">{_kpi_cards(data)}</section>
<div class="toolbar" role="search">
 <input id="nv-search" type="search" placeholder="Search cameras, events, cases…" aria-label="Search dashboard">
 <select id="nv-severity" aria-label="Filter events by severity">
  <option value="">All severities</option><option>info</option>
  <option>warning</option><option>critical</option></select>
 <select id="nv-status" aria-label="Filter by status">
  <option value="">All statuses</option><option>online</option>
  <option>offline</option><option>disabled</option>
  <option>pending_review</option><option>approved</option>
  <option>rejected</option><option>issued</option></select>
 <select id="nv-camera" aria-label="Filter by camera">
  <option value="">All cameras</option>{options}</select>
 <span id="nv-count" class="muted"></span></div>
<div class="layout"><div class="stack">
 <section class="card"><h2>Camera grid</h2>
  <div class="grid">{_camera_tiles(data['cameras'])}</div></section>
 <section class="card"><h2>Camera map</h2>{svg_map(data['cameras'])}
  <p class="muted">Stylised offline map (no external tiles). Pins use supplied
  lat/lon when available; colour = camera status.</p></section>
 <section class="card"><h2>Analytics</h2>
  <h3>Detections by class</h3>{svg_bar_chart(a['by_class'])}
  <h3>Events by type</h3>{svg_bar_chart(a['events_by_type'], color='#5aa9e6')}
  <h3>Peak hours (UTC)</h3>{svg_peak_hours(a['peak_hours_utc'])}
  <h3>Activity heat map</h3>{_heatmap_table(heatmap)}</section>
</div><div class="stack">
 <section class="card"><h2>Live event feed</h2>{_event_feed(data['events'])}</section>
 <section class="card"><h2>Case draft review queue</h2>{_case_queue(data['cases'])}
  <p class="muted">Drafts only — an officer must approve or reject in the case
  system. This dashboard cannot fine or issue.</p></section>
</div></div>
<footer>Generated locally by NorthVision Traffic v0.2.0. Single file, no
external assets. Stream URLs masked; credentials stay in environment
variables. Enforcement case drafts require human officer approval.</footer>
<script type="application/json" id="nv-dashboard-data">{embedded}</script>
<script>{_JS}</script>
</body></html>
"""
