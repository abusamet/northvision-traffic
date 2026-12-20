# Changelog

## 0.1.0

- Initial release: YOLO/COCO detection parsing, multi-camera registry with
  RTSP builder, IoU + Kalman-lite tracking, polygon zones and tripwires.
- Event engine (zone entry/exit, loitering, crowd density, abandoned
  object), dry-run alert routing with cooldown/dedup.
- Recording index with retention, privacy masking zones, analytics
  (heat map, peak hours, counts), navy/gold static dashboard.
- Bangladesh traffic rules: local vehicle classes, wrong-way, lane
  discipline, no-parking, zebra priority, helmet/seatbelt and horn-zone
  flags with EN/BN messages.
- Red-light and overspeed case-file drafts behind a mandatory human
  officer approval gate; nothing is fined or issued automatically.
- Offline CLI demo on synthetic detections; stdlib-only test suite.
