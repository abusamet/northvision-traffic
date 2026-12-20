<p align="center"><img src="assets/logo.svg" alt="NorthVision Traffic logo" width="120"></p>

# NorthVision Traffic

![NorthVision Traffic banner](assets/banner.svg)

[![CI](https://github.com/abusamet/northvision-traffic/actions/workflows/ci.yml/badge.svg)](https://github.com/abusamet/northvision-traffic/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-0b1f3a)
![License](https://img.shields.io/badge/license-MIT-c9a227)
![Dependencies](https://img.shields.io/badge/core%20deps-stdlib%20only-0b1f3a)
![Status](https://img.shields.io/badge/status-prototype-c9a227)
[![Release](https://img.shields.io/github/v/release/abusamet/northvision-traffic?color=c9a227)](https://github.com/abusamet/northvision-traffic/releases)

**One flagship prototype: AI camera VMS + Bangladesh traffic enforcement
drafts.** YOLO-format detection in; tracked objects, zone/tripwire rules,
events, dry-run alerts, analytics, and a navy/gold dashboard out — plus
Bangladesh traffic rule checks (wrong-way, lane discipline, no-parking,
zebra-crossing priority, helmet/seatbelt and horn-zone flags, EN/BN) and
red-light/overspeed case drafts behind a mandatory human officer gate. Original, stdlib-only Python; the detector itself is an adapter, so
the whole pipeline runs and tests offline on synthetic detections.

> **New here? Start with the [5-minute Quickstart](QUICKSTART.md)** — no
> camera, GPU, or API key needed. Stuck? See the
> [FAQ / troubleshooting](docs/faq.md).

![Dashboard preview](assets/dashboard-preview.svg)

## Table of contents

- [Why](#why) · [Features](#features) ·
  [Traffic enforcement drafts](#traffic-enforcement-drafts-human-approval-mandatory) ·
  [Architecture](#architecture) · [Install](#install) ·
  [Quick start](#quick-start) · [Examples](#examples) ·
  [Security & privacy](#security--privacy) ·
  [Prompts guide](#prompts-guide) ·
  [Honest limitations](#honest-limitations) · [Roadmap](#roadmap) ·
  [Contributing](#contributing) · [License](#license)

## Why

Licensed VMS platforms bundle camera management with AI analytics, but the
pipeline logic — tracking, zones, events, evidence handling, privacy
masks, retention — is hard to evaluate without buying the platform.
NorthVision Traffic implements that logic as small, auditable modules you can
run today with a mock detector, then point at real YOLO weights when you
are ready.

## Features

- **Detection input** — YOLO JSON (xyxy / xywh / cxcywh), YOLO label text,
  and COCO instances/results parsing and normalization.
- **Multi-camera registry** — add/remove/list cameras, validated RTSP URL
  builder, credentials referenced by environment-variable name only and
  masked in every display path.
- **Object tracking** — greedy IoU matching against Kalman-lite
  constant-velocity predictions, stable track IDs, and a
  tentative → confirmed → lost lifecycle.
- **Zones & tripwires** — polygon zones (point-in-polygon, class/group
  filters) and directed line-crossing counting (in/out, net).
- **Event engine** — person/vehicle/animal class groups, zone entry/exit,
  loitering, crowd density, and abandoned-object detection.
- **Alert routing** — webhook, Telegram, and WhatsApp *draft* payloads
  with cooldown + dedup and severity filtering. Dry-run by default:
  nothing is sent unless you supply a sender and turn dry-run off.
- **Recording index & retention** — segment metadata index with search and
  age/size retention policies (event segments can be protected).
- **Privacy masking** — mask polygons flag detections inside private areas
  and produce a redaction plan (pixelate / blur / blackout).
- **Analytics** — heat-map grid, peak hours, counts per class, group,
  camera, and zone.
- **Dashboard** — clean, minimal, professional dark navy/gold
  operator console in one generated HTML file: KPI cards, camera grid
  tiles with status, SVG camera map with pins, live event feed,
  case-draft review queue, SVG analytics charts, and search/filter.
  Same data exports as JSON (`dashboard --json-out`). Design system,
  logo, and favicon in `assets/` + `docs/brand.md`; no external assets.
- **YOLO adapter** — optional Ultralytics import with an actionable error
  when absent; deterministic mock detector for tests and the demo.
- **Bangladesh traffic rules** — vehicle classes for the local mix
  (rickshaw, CNG auto-rickshaw, tempo/leguna, microbus, pickup, bus,
  truck, motorcycle), wrong-way detection against lane direction, lane
  discipline (for example a slow lane for rickshaw/bicycle), no-parking
  zones, zebra-crossing pedestrian priority, helmet/seatbelt flag
  interface, and horn/no-horn zone flags — all configurable per rule,
  with English/Bangla messages. Wrong-way and no-parking violations can
  also create pending-review case drafts through the same officer gate.
  Helmet/seatbelt/horn are flag interfaces over operator model outputs;
  missing or unknown metadata never flags.

## Traffic enforcement drafts (human approval mandatory)

Two candidate-violation detectors produce **case-file drafts**, never fines:

- **Red-light** — signal phases (red/yellow/green with timestamps, per
  intersection/camera) come from your controller or camera input. A
  vehicle track crossing the stop line while red creates a draft; yellow
  and green never do, reverse crossings do not count, and a track that
  already crossed (queued traffic) cannot re-trigger.
- **Overspeed** — speed is estimated from smoothed track displacement with
  per-camera/zone calibration (pixels-per-metre, homography-lite), output
  in km/h. A draft is created only when speed exceeds the configured
  limit **plus a tolerance margin**; per-class limits are supported, and
  cooldown dedup keeps one vehicle pass to one draft.

Each draft carries evidence frame references (ids/timestamps/paths),
timestamp, camera and intersection/zone ids, vehicle track id, estimated
speed vs limit where relevant, a plate field, and an operator-configured
fine reference. The plate field reads `PLATE-UNKNOWN` — **no plate OCR is
included** (an adapter interface exists for an operator-supplied OCR), and
**no legal fine amounts are invented**; the fine reference is text your
local authority configures.

**Approval gate:** every draft starts as `pending_review`. An officer must
explicitly approve or reject it with an officer id and reason; only an
approved case can move to `issued`, and the code raises if issuing is
attempted without approval. Rejected drafts are retained, and every
decision lands in an audit log. There is no automatic fining or issuing
path anywhere in this codebase.

## Architecture

![NorthVision Traffic architecture](assets/architecture.svg)

```
cameras (RTSP registry) → detector adapter (mock / YOLO)
  → parsers (YOLO / COCO) → tracker (IoU + Kalman-lite)
  → privacy masks → zones / tripwires → event engine
  → alert router (dry-run) · analytics · dashboard
  → BD rule engine + traffic detectors → case drafts → human officer gate
  → recording index + retention
```

## Install

Requires **Python 3.11+**. The core pipeline has **zero dependencies**
(standard library only) and is not on PyPI — install from source:

```bash
# Option 1: clone, no install (fastest to try)
git clone https://github.com/abusamet/northvision-traffic.git
cd northvision-traffic

# Option 2: install from the clone (adds the northvision-traffic command)
python3 -m venv .venv && source .venv/bin/activate
pip install .

# Option 3: install straight from GitHub
pip install git+https://github.com/abusamet/northvision-traffic.git

# Optional: real YOLO detection (pulls in ultralytics)
pip install ".[yolo]"
```

Windows: use `python` instead of `python3`, activate the venv with
`.venv\Scripts\activate`, and in PowerShell set
`$env:PYTHONPATH = "src"` instead of the `PYTHONPATH=src` prefix below.

## Quick start

```bash
# Run the offline demo (synthetic detections, end to end)
PYTHONPATH=src python3 -m northvision_traffic demo

# Same demo as JSON
PYTHONPATH=src python3 -m northvision_traffic demo --json

# Generate the dashboard, then open dashboard.html in your browser
PYTHONPATH=src python3 -m northvision_traffic dashboard --out dashboard.html --json-out dashboard.json

# Or, if you installed it:
northvision-traffic demo
northvision-traffic dashboard --out dashboard.html

# Example scripts
python3 examples/demo.py
PYTHONPATH=src python3 examples/from_sample_data.py

# Test suite (stdlib unittest, no network)
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

### Using real YOLO detection (optional)

```bash
pip install ".[yolo]"   # or: pip install ultralytics
cp .env.example .env   # fill values locally; never commit .env
# set NORTHVISION_YOLO_WEIGHTS to your downloaded weights path
```

```python
from northvision_traffic.yolo_adapter import UltralyticsDetector

detector = UltralyticsDetector()          # weights from env
detections = detector.detect("frame.jpg", camera_id="cam-1", timestamp=0.0)
```

If Ultralytics or weights are missing, the adapter raises an error that
tells you exactly what to install and configure. Check the licence of the
weights you deploy.

### Minimal pipeline example

```python
from northvision_traffic import Tracker, Zone, EventEngine
from northvision_traffic.yolo_adapter import MockDetector

detector, tracker, engine = MockDetector(), Tracker(min_hits=2), EventEngine()
zone = Zone("gate", "Gate", [(0, 150), (640, 150), (640, 720), (0, 720)], "cam-1")
for step in range(6):
    detections = detector.detect(camera_id="cam-1", timestamp=step * 10.0)
    tracks = tracker.update(detections, step * 10.0)
    events = engine.evaluate(detections=detections, tracks=tracks,
                             zones=[zone], timestamp=step * 10.0)
    print(step, [e.event_type for e in events])
```

## Examples

- [`examples/demo.py`](examples/demo.py) — full offline demo.
- [`examples/from_sample_data.py`](examples/from_sample_data.py) +
  [`examples/sample_detections.json`](examples/sample_detections.json) —
  parse your own YOLO-format detections and run tracking, zones, and
  events over them. Copy the JSON shape for your detector output.

## Security & privacy

- **Secrets stay in environment variables** (names in `.env.example`);
  never commit a real `.env`, RTSP password, bot token, or webhook
  secret. Camera URLs are masked in every display/export path.
- **Alerts are dry-run by default** — payloads are built, nothing is
  sent, unless you supply a sender and explicitly disable dry-run.
- **Privacy masking + retention:** define mask polygons for private
  areas, limit recording retention, and control access to evidence
  frames/recordings as sensitive personal data.
- **Human gate:** case drafts can never fine or issue automatically;
  an officer must approve with id + reason, and every decision is
  audit-logged.
- Report vulnerabilities privately — see [SECURITY.md](SECURITY.md).

## Prompts guide

- [`prompts/system_agent.md`](prompts/system_agent.md) — system prompt for
  an operator assistant: no invented plates/counts, dry-run alerts, drafts
  are never fines, privacy first.
- [`prompts/automation_workflow.md`](prompts/automation_workflow.md) — the
  end-to-end automation sequence from ingest to the human gate.

## Honest limitations

- **Prototype pipeline, not a benchmarked product.** No accuracy, latency,
  or throughput claims are made; the tracker and rules are deliberately
  simple and auditable rather than state of the art.
- **Real detection needs YOLO weights and, for live video, a GPU.**
  The bundled mock detector is synthetic. RTSP stream decoding itself is
  out of scope — feed frames/detections from your capture stack.
- **Signal state must come from a controller or camera input.** This code
  never guesses whether a light was red.
- **Plate OCR is not included.** Plates read `PLATE-UNKNOWN` unless an
  operator-supplied OCR adapter provides text.
- **Monocular speed estimation accuracy depends on calibration and camera
  angle.** It is not certified for legal enforcement; that requires
  calibrated/approved equipment and the local authority process.
- **Human approval is mandatory** for any enforcement case, and legal use
  requires your local authority's process end to end.
- **Privacy and consent:** cameras observe people. Define privacy masks,
  limit retention, control access to recordings/evidence, and follow local
  law and consent requirements before deployment.
- **Credentials stay in environment variables.** Sample hosts in this repo
  are fictional; never commit real RTSP passwords or tokens.

## Roadmap

- Frame-source adapters (RTSP/file) behind the detector interface.
- Appearance-assisted re-identification as an opt-in tracker upgrade.
- Persistent storage backends for tracks, events, and case drafts.
- Operator review UI for the case-draft approval queue.
- Calibration tooling for speed estimation ground-plane setup.
- Plate OCR adapter reference implementation (operator-supplied model).
- Config-file driven camera/zone/rule setup for non-programmers.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Keep the core stdlib-only, add
tests, and preserve the human approval gate. Security notes live in
[SECURITY.md](SECURITY.md); research background in
[docs/research.md](docs/research.md).

## License

MIT — see [LICENSE](LICENSE). Copyright (c) 2026 Abu Samet Ibna Haque.
