# Changelog

## 0.2.1

- Professional polish for public use: QUICKSTART.md (5-minute run,
  Windows notes), install options (clone / pip / GitHub / `[yolo]`
  extra), FAQ & troubleshooting, sample-data example, dashboard
  preview asset, README table of contents + CI/release badges,
  security & privacy section, richer issue/PR templates.
- Every README/QUICKSTART command verified by actually running it;
  fixed placeholder clone URL.

## 0.2.0

- Dashboard rebuilt as a clean, minimal, professional dark navy/gold
  operator console (single generated HTML, no external assets): KPI
  cards, camera grid tiles with status, SVG map with camera pins,
  live event feed, case-draft review queue (human officer gate kept —
  Approve/Reject disabled in UI), SVG analytics charts (by class,
  events by type, peak hours, heat map), and client-side
  search/filter (text, severity, status, camera).
- Dashboard data export: `build_dashboard_data()` /
  `export_dashboard_json()` / `write_dashboard_json()`, embedded JSON
  in the HTML, and CLI `dashboard --json-out PATH [--frames N]
  [--title T]`. Demo now registers four fictional cameras with
  status/locations for the grid and map.
- Full design A–Z: `assets/logo.svg` compass-camera mark,
  `assets/favicon.svg`, refreshed `assets/banner.svg` with logo,
  `docs/brand.md` brand guidelines (colours, typography, spacing),
  CSS design-system tokens/components in the dashboard, logo at the
  top of the README.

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
