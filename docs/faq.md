# FAQ & troubleshooting

## Do I need a camera, GPU, or API key to try it?

No. The demo, dashboard, and tests run fully offline on synthetic
detections with the Python standard library only. A GPU and YOLO weights
are only needed when you plug in real detection.

## `ModuleNotFoundError: No module named 'northvision_traffic'`

You ran Python without telling it where the package lives. Either prefix
the command with `PYTHONPATH=src`, or install the project first
(`pip install .`) and use the `northvision-traffic` command. On Windows
PowerShell: `$env:PYTHONPATH = "src"` before running.

## `python3` is not recognized (Windows)

Use `python` instead of `python3`, or reinstall Python from python.org
with "Add python.exe to PATH" ticked. Check with `python --version`;
you need 3.11 or newer.

## The dashboard file opens but looks empty / unstyled

Open the generated `dashboard.html` itself (not a preview of the repo).
It is a single self-contained file — no internet needed. If you
regenerated it, hard-refresh the browser tab (Ctrl/Cmd+Shift+R).

## Why are all case drafts `pending_review` and plates `PLATE-UNKNOWN`?

By design. This project produces **case-file drafts, never fines**. A
human officer must approve or reject each draft with an officer id and
reason before anything can be issued, and plate OCR is not included —
an operator-supplied OCR adapter can fill the plate field. There is no
automatic fining path in the code.

## Can it read my RTSP camera directly?

Not yet. The camera registry builds and validates RTSP URLs and keeps
credentials in environment variables, but stream decoding is out of
scope: feed frames or detections from your own capture stack (for
example OpenCV or ffmpeg) into the detector/parser interfaces. See the
roadmap in the README.

## How do I use real YOLO detection?

```bash
pip install ".[yolo]"          # installs ultralytics
cp .env.example .env           # set NORTHVISION_YOLO_WEIGHTS locally
```

Download weights yourself under their own licence, point
`NORTHVISION_YOLO_WEIGHTS` at the file, then use
`northvision_traffic.yolo_adapter.UltralyticsDetector`. If anything is
missing, the adapter error tells you exactly what to install/configure.

## How do I feed my own detections?

Any YOLO-format JSON, YOLO label text, or COCO file works. Start from
[`examples/sample_detections.json`](../examples/sample_detections.json)
and [`examples/from_sample_data.py`](../examples/from_sample_data.py):

```bash
PYTHONPATH=src python3 examples/from_sample_data.py
```

## Are alerts actually sent to Telegram/WhatsApp/webhooks?

No — alert routing is **dry-run by default** and only builds payloads.
Nothing leaves your machine unless you supply your own sender function
and explicitly turn dry-run off.

## Is the speed estimate legally valid for fines?

No. Monocular speed estimation depends on calibration and camera angle
and is not certified for legal enforcement. Legal use requires
calibrated/approved equipment and your local authority's process.

## Where do secrets go?

Environment variables only (names listed in `.env.example`). Never
commit a real `.env`, RTSP password, bot token, or webhook secret.
Sample hosts in this repo are fictional.

## Tests fail on my machine — what do I check?

1. Python 3.11+ (`python3 --version`).
2. Run from the repo root with `PYTHONPATH=src`.
3. Still failing? Open a bug report with your Python version, OS, and
   the full test output.
