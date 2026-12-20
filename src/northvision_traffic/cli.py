# SPDX-License-Identifier: MIT
"""Command line entry point. `demo` runs the full pipeline offline on
synthetic detections, including red-light and overspeed case DRAFTS that
stay pending human review (nothing is issued)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import __version__
from .alerts import AlertRouter
from .analytics import HeatmapGrid, summarize
from .cameras import CameraConfig, CameraRegistry
from .dashboard import generate_dashboard_html, write_dashboard_json
from .events import EventEngine
from .bd_traffic import BDRuleEngine, HornObservation, Lane
from .models import BBox, Detection
from .tracking import Track, TrackState, Tracker
from .traffic import (CaseManager, OverspeedDetector, RedLightDetector,
                      SignalState, SignalTimeline, SpeedCalibration, SpeedLimit)
from .yolo_adapter import MockDetector
from .zones import Tripwire, Zone


def run_demo(frames: int = 16) -> dict:
    registry = CameraRegistry()
    registry.add(CameraConfig("cam-1", "Main Gate (fictional)",
                              "camera.example.local", path="/stream1",
                              username_env="NORTHVISION_CAM1_USER",
                              password_env="NORTHVISION_CAM1_PASSWORD"))
    for cid, name, host in [
            ("cam-2", "North Intersection (fictional)", "cam2.example.local"),
            ("cam-3", "Market Crossing (fictional)", "cam3.example.local"),
            ("cam-4", "Depot Yard (fictional)", "cam4.example.local")]:
        registry.add(CameraConfig(cid, name, host, path="/stream1"))
    zone = Zone("gate-zone", "Gate Zone",
                [(0, 150), (640, 150), (640, 720), (0, 720)], "cam-1")
    tripwire = Tripwire("gate-line", "Gate Line", (320, 720), (320, 0), "cam-1")
    detector, tracker = MockDetector(), Tracker(min_hits=2)
    engine = EventEngine(loiter_seconds=60, crowd_people_threshold=10,
                         abandoned_seconds=60)
    router = AlertRouter(channels=["webhook", "telegram", "whatsapp"],
                         cooldown_seconds=0, dry_run=True)
    heatmap = HeatmapGrid(640, 720)
    all_detections, all_events = [], []
    for step in range(frames):
        timestamp = float(step * 10)
        detections = detector.detect("synthetic", camera_id="cam-1",
                                     timestamp=timestamp)
        all_detections.extend(detections)
        heatmap.add_detections(detections)
        tracks = tracker.update(detections, timestamp)
        events = engine.evaluate(detections=detections, tracks=tracks,
                                 zones=[zone], tripwires=[tripwire],
                                 timestamp=timestamp)
        all_events.extend(events)
    alerts = router.route_many(all_events)
    summary = summarize(all_detections, all_events, [zone])

    # --- Traffic enforcement drafts (synthetic, pending review only) ---
    cases = CaseManager()
    timeline = SignalTimeline("intersection-1", "cam-1")
    timeline.add_phase(SignalState.GREEN, 0, 100)
    timeline.add_phase(SignalState.RED, 100, 200)
    stop_line = Tripwire("stop-line-1", "Stop Line", (0, 400), (640, 400), "cam-1")
    red = RedLightDetector(stop_line=stop_line, timeline=timeline, cases=cases)
    car = Track(101, "car", BBox(290, 395, 350, 445), "cam-1", 140.0, 150.0,
                hits=4, state=TrackState.CONFIRMED,
                history=[(140.0, 320, 340), (145.0, 320, 380), (150.0, 320, 420)])
    red_case = red.observe(car, (320, 380), (320, 420), 150.0)

    speed = OverspeedDetector(
        calibration=SpeedCalibration(pixels_per_meter=10.0, camera_id="cam-1",
                                     zone_id="gate-zone"),
        limit=SpeedLimit(limit_kmh=50, camera_id="cam-1", zone_id="gate-zone"),
        cases=cases, margin_kmh=5)
    fast = Track(102, "car", BBox(570, 480, 630, 530), "cam-1", 0.0, 3.0,
                 hits=4, state=TrackState.CONFIRMED,
                 history=[(0.0, 0, 500), (1.0, 200, 500),
                          (2.0, 400, 500), (3.0, 600, 500)])
    speed_case = speed.observe(fast, 3.0)

    # --- Bangladesh traffic rules (synthetic flags + one pending draft) ---
    bd = BDRuleEngine(
        lanes=[Lane("main-lane", Zone("main-lane-zone", "Main Lane",
                                      [(0, 0), (640, 0), (640, 720), (0, 720)],
                                      "cam-1"),
                    frozenset({"vehicle"}), (1.0, 0.0))],
        no_parking_zones=[Zone("no-park-1", "No Parking",
                               [(400, 0), (640, 0), (640, 200), (400, 200)],
                               "cam-1")],
        zebra_zones=[Zone("zebra-1", "Zebra Crossing",
                          [(0, 550), (300, 550), (300, 720), (0, 720)], "cam-1")],
        no_horn_zone_ids={"hospital-zone"}, cases=cases)
    wrong_way = Track(103, "motorcycle", BBox(180, 280, 230, 330), "cam-1",
                      0.0, 4.0, hits=5, state=TrackState.CONFIRMED,
                      history=[(0.0, 400, 300), (2.0, 300, 300), (4.0, 205, 300)])
    parked = Track(104, "rickshaw", BBox(490, 70, 540, 120), "cam-1",
                   0.0, 180.0, hits=9, state=TrackState.CONFIRMED,
                   history=[(0.0, 515, 95), (180.0, 516, 95)])
    bd_detections = [
        Detection("person", 0.9, BBox(90, 600, 130, 690), "cam-1", 200.0),
        Detection("bus", 0.87, BBox(150, 590, 280, 700), "cam-1", 200.0),
        Detection("motorcycle", 0.85, BBox(350, 250, 410, 330), "cam-1", 200.0,
                  metadata={"helmet": False}),
    ]
    bd_violations = bd.evaluate(
        detections=bd_detections, tracks=[wrong_way, parked], timestamp=200.0,
        horn_observations=[HornObservation("cam-1", "hospital-zone", 200.0, 0.9)])

    return {"summary": summary,
            "events": [e.to_dict() for e in all_events],
            "tripwire": {"in": tripwire.count_in, "out": tripwire.count_out},
            "alerts_dry_run": len(alerts),
            "cameras": [c.safe_dict() for c in registry.list()],
            "heatmap_total": heatmap.total,
            "case_drafts": [c.to_dict() for c in cases.list()],
            "red_light_case": red_case.case_id if red_case else None,
            "overspeed_case": speed_case.case_id if speed_case else None,
            "bd_violations": [v.to_dict() for v in bd_violations],
            "_dashboard_kwargs": dict(
                summary=summary, events=all_events, cameras=registry.list(),
                heatmap=heatmap, cases=cases.list(),
                camera_status={
                    "cam-1": {"status": "online", "fps": 25,
                              "resolution": "1920x1080"},
                    "cam-2": {"status": "online", "fps": 25,
                              "resolution": "1920x1080"},
                    "cam-3": {"status": "warning", "fps": 12,
                              "resolution": "1280x720"},
                    "cam-4": {"status": "offline"}},
                camera_locations={  # fictional Dhaka-area pins
                    "cam-1": (23.8103, 90.4125), "cam-2": (23.8223, 90.3654),
                    "cam-3": (23.7937, 90.4066), "cam-4": (23.7806, 90.2792)})}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="northvision-traffic")
    parser.add_argument("--version", action="version",
                        version=f"northvision-traffic {__version__}")
    sub = parser.add_subparsers(dest="command")
    demo = sub.add_parser("demo", help="run the offline synthetic demo")
    demo.add_argument("--frames", type=int, default=16)
    demo.add_argument("--json", action="store_true")
    dash = sub.add_parser("dashboard",
                          help="write v0.2.0 dashboard HTML (+ optional JSON)")
    dash.add_argument("--out", default="dashboard.html")
    dash.add_argument("--json-out", default=None,
                      help="also write dashboard data JSON to this path")
    dash.add_argument("--frames", type=int, default=16)
    dash.add_argument("--title", default="NorthVision Traffic")
    args = parser.parse_args(argv)

    if args.command == "dashboard":
        kwargs = run_demo(args.frames).pop("_dashboard_kwargs")
        Path(args.out).write_text(
            generate_dashboard_html(title=args.title, **kwargs),
            encoding="utf-8")
        print(f"Dashboard written to {args.out}")
        if args.json_out:
            write_dashboard_json(args.json_out, title=args.title, **kwargs)
            print(f"Dashboard data written to {args.json_out}")
        return 0
    # default + demo
    result = run_demo(getattr(args, "frames", 16))
    result.pop("_dashboard_kwargs")
    if getattr(args, "json", False):
        print(json.dumps(result, indent=2, default=str))
        return 0
    s = result["summary"]
    print("NorthVision Traffic demo (synthetic detections, offline)")
    print(f"Detections: {s['detections']}  by class: {s['by_class']}")
    print(f"Events: {s['events']}  by type: {s['events_by_type']}")
    print(f"Tripwire gate-line: in={result['tripwire']['in']} "
          f"out={result['tripwire']['out']}")
    for event in result["events"]:
        print(f"  [{event['severity']}] {event['event_type']}: {event['message']}")
    print(f"Alerts routed (dry-run, nothing sent): {result['alerts_dry_run']}")
    for v in result["bd_violations"]:
        print(f"BD rule [{v['rule']}] {v['message_en']} / {v['message_bn']}")
    for case in result["case_drafts"]:
        print(f"Case DRAFT {case['case_id']} {case['violation_type']} "
              f"status={case['status']} plate={case['plate']} "
              f"track={case['track_id']} evidence={len(case['evidence_frames'])} frame(s)")
    print("Case drafts are pending human officer review; nothing was fined or issued.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
