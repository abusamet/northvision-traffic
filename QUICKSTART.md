# Quickstart — run NorthVision Traffic in 5 minutes

No camera, no GPU, no API key needed for the demo. It runs offline on
synthetic detections with the Python standard library only.

## 1. Check Python (30 seconds)

You need **Python 3.11 or newer**:

```bash
python3 --version
```

On Windows, use `python --version` (or install Python from python.org and
tick "Add python.exe to PATH").

## 2. Get the code (1 minute)

```bash
git clone https://github.com/abusamet/northvision-traffic.git
cd northvision-traffic
```

No git? Use the green **Code → Download ZIP** button on GitHub, unzip,
and open a terminal in that folder.

## 3. Run the demo (1 minute) — pick ONE option

**Option A — no install at all (fastest):**

```bash
PYTHONPATH=src python3 -m northvision_traffic demo
```

Windows PowerShell:

```powershell
$env:PYTHONPATH = "src"
python -m northvision_traffic demo
```

**Option B — install it (gives you the `northvision-traffic` command):**

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install .
northvision-traffic demo
```

**Option C — install straight from GitHub:**

```bash
pip install git+https://github.com/abusamet/northvision-traffic.git
northvision-traffic demo
```

Expected output (case IDs differ every run):

```text
NorthVision Traffic demo (synthetic detections, offline)
Detections: 48  by class: {'person': 16, 'car': 16, 'backpack': 16}
Events: 5  by type: {'zone_entry': 3, 'abandoned_object': 1, 'line_crossing': 1}
Tripwire gate-line: in=1 out=0
...
Case DRAFT ... red_light status=pending_review plate=PLATE-UNKNOWN ...
Case drafts are pending human officer review; nothing was fined or issued.
```

## 4. Generate the dashboard (1 minute)

```bash
PYTHONPATH=src python3 -m northvision_traffic dashboard --out dashboard.html --json-out dashboard.json
```

Then open `dashboard.html` in any browser (double-click it). You get KPI
cards, a camera grid, an SVG camera map, a live event feed, the
case-draft review queue, and analytics charts — one file, works offline.
`dashboard.json` is the same data for your own tooling.

## 5. Run the tests (30 seconds)

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

113 tests, no network, should end with `OK`.

## Next steps

- Feed your own detections: see
  [`examples/from_sample_data.py`](examples/from_sample_data.py) and
  [`examples/sample_detections.json`](examples/sample_detections.json).
- Use real YOLO: `pip install ".[yolo]"`, download weights under their
  own licence, set `NORTHVISION_YOLO_WEIGHTS` (see `.env.example`).
- Stuck? See the [FAQ / troubleshooting](docs/faq.md).
- Full feature tour: [README](README.md).
