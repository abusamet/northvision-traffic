# Automation Workflow — NorthVision Traffic

1. Ingest: register cameras (RTSP host/path in config, credentials via env),
   run the detector adapter (mock offline, ultralytics with local weights).
2. Normalize detections (YOLO JSON/text or COCO) into `Detection` records.
3. Track with IoU + Kalman-lite; keep tentative/confirmed/lost lifecycle.
4. Apply privacy masks first: flag or drop detections inside mask polygons
   and produce a redaction plan for evidence frames.
5. Evaluate zones, tripwires, loitering, crowd density, abandoned objects.
6. Route alerts dry-run by default with cooldown/dedup; enable a sender
   only after operator review of payload formats and targets.
7. Bangladesh rules: evaluate wrong-way, lane discipline, no-parking,
   zebra priority, helmet/seatbelt flags, and horn-zone observations;
   wrong-way/no-parking may draft cases through the officer gate.
8. Traffic: feed signal phases from the controller/camera input, observe
   stop-line crossings and calibrated speeds, and create case drafts.
9. Human gate: an officer approves or rejects each draft with id + reason;
   only approved cases may be issued. Rejected drafts stay for audit.
10. Index recording segments and apply retention by age/size.
11. Publish the static dashboard and analytics summary for operators.
