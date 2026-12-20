"""v0.2.0 dashboard console, JSON export, CLI, and design assets."""
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from northvision_traffic.analytics import HeatmapGrid
from northvision_traffic.cameras import CameraConfig
from northvision_traffic.cli import main, run_demo
from northvision_traffic.dashboard import (
    LOGO_SVG, build_dashboard_data, export_dashboard_json,
    generate_dashboard_html, svg_bar_chart, svg_map, svg_peak_hours,
    write_dashboard_json)
from northvision_traffic.events import Event

ROOT = Path(__file__).resolve().parents[1]
CAMS = [CameraConfig("cam-1", "Gate <b>", "cam1.example.local",
                     username_env="U", password_env="P"),
        CameraConfig("cam-2", "North", "cam2.example.local", enabled=False)]
EVENTS = [Event("zone_entry", "cam-1", 10.0, "car entered", "info"),
          Event("crowd_density", "cam-1", 20.0, "many people", "critical")]
CASES = [{"case_id": "CASE-1", "violation_type": "red_light",
          "status": "pending_review", "timestamp": 5.0, "camera_id": "cam-1",
          "vehicle_class": "car", "plate": "PLATE-UNKNOWN",
          "evidence_frames": [{"frame_id": "f1"}], "details": {}},
         {"case_id": "CASE-2", "violation_type": "overspeed",
          "status": "approved", "timestamp": 9.0, "camera_id": "cam-2",
          "vehicle_class": "bus", "plate": "PLATE-UNKNOWN",
          "evidence_frames": [], "details": {"estimated_speed_kmh": 72,
                                              "limit_kmh": 50}}]
SUMMARY = {"detections": 7, "by_class": {"car": 5, "person": 2},
           "by_camera": {"cam-1": 7}, "events_by_type": {"zone_entry": 1},
           "peak_hours_utc": [(8, 4), (17, 7)]}
STATUS = {"cam-1": {"status": "online", "fps": 25, "resolution": "1920x1080"}}
LOCS = {"cam-1": (23.81, 90.41), "cam-2": (23.82, 90.36)}


def make_html():
    heat = HeatmapGrid(640, 720); heat.add_point(10, 10)
    return generate_dashboard_html(
        summary=SUMMARY, events=EVENTS, cameras=CAMS, heatmap=heat,
        cases=CASES, camera_status=STATUS, camera_locations=LOCS)


class DashboardDataTest(unittest.TestCase):
    def test_data_model_kpis_and_masking(self):
        data = build_dashboard_data(summary=SUMMARY, events=EVENTS,
                                    cameras=CAMS, cases=CASES,
                                    camera_status=STATUS,
                                    camera_locations=LOCS)
        self.assertEqual(data["schema"], "northvision-traffic/dashboard@2")
        self.assertEqual(data["kpis"]["cameras_online"], 1)
        self.assertEqual(data["kpis"]["cameras_offline"], 0)
        self.assertEqual(data["kpis"]["pending_cases"], 1)
        self.assertEqual(data["kpis"]["critical_events"], 1)
        cam = data["cameras"][0]
        self.assertEqual(cam["status"], "online")
        self.assertEqual(cam["fps"], 25)
        self.assertIn("lat", cam["map"])
        self.assertNotIn("P@", json.dumps(data))  # no credential values
        self.assertEqual(data["cameras"][1]["status"], "disabled")

    def test_json_export_roundtrip_and_file(self):
        payload = json.loads(export_dashboard_json(
            summary=SUMMARY, events=EVENTS, cameras=CAMS, cases=CASES))
        self.assertEqual(payload["analytics"]["by_class"]["car"], 5)
        with tempfile.TemporaryDirectory() as tmp:
            path = write_dashboard_json(Path(tmp) / "d.json", cameras=CAMS)
            self.assertEqual(json.loads(path.read_text())["kpis"]
                             ["cameras_total"], 2)

    def test_pending_cases_backward_compat(self):
        data = build_dashboard_data(pending_cases=3)
        self.assertEqual(data["kpis"]["pending_cases"], 3)


class DashboardHtmlTest(unittest.TestCase):
    def test_console_sections_and_design_tokens(self):
        page = make_html()
        for needle in ("Camera grid", "Camera map", "Live event feed",
                       "Case draft review queue", "Analytics",
                       "--nv-navy:#0b1f3a", "--nv-gold:#c9a227",
                       "class=\"btn\"", "badge-outline", "nv-search",
                       "nv-severity", "nv-status", "nv-camera",
                       "pending human review", "human officer gate",
                       "PLATE-UNKNOWN", "72 km/h vs limit 50 km/h"):
            self.assertIn(needle, page)
        self.assertIn(LOGO_SVG[:40], page)
        self.assertIn("disabled", page)  # approve/reject gated
        self.assertNotIn("http://", page.replace("http://www.w3.org", ""))
        self.assertNotIn("https://", page)

    def test_escaping(self):
        page = make_html()
        self.assertIn("Gate &lt;b&gt;", page)
        self.assertNotIn("Gate <b>", page)

    def test_pending_case_first_in_queue(self):
        page = make_html()
        self.assertLess(page.index("CASE-1"), page.index("CASE-2"))

    def test_svg_helpers(self):
        self.assertIn("<svg", svg_bar_chart({"car": 3}))
        self.assertIn("No data", svg_bar_chart({}))
        self.assertIn("<svg", svg_peak_hours([(8, 2)]))
        data = build_dashboard_data(cameras=CAMS, camera_locations=LOCS)
        self.assertIn("cam-1", svg_map(data["cameras"]))
        self.assertIn("No cameras", svg_map([]))


class CliDashboardTest(unittest.TestCase):
    def test_dashboard_cli_writes_html_and_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            html_path, json_path = Path(tmp) / "d.html", Path(tmp) / "d.json"
            rc = main(["dashboard", "--out", str(html_path),
                       "--json-out", str(json_path), "--frames", "4"])
            self.assertEqual(rc, 0)
            self.assertIn("Camera grid", html_path.read_text())
            data = json.loads(json_path.read_text())
            self.assertEqual(data["kpis"]["cameras_total"], 4)
            self.assertGreaterEqual(data["kpis"]["pending_cases"], 1)

    def test_demo_still_runs(self):
        result = run_demo(4)
        self.assertIn("case_drafts", result)
        self.assertEqual(len(result["cameras"]), 4)


class DesignAssetsTest(unittest.TestCase):
    def test_assets_exist_and_valid_svg(self):
        for name in ("logo.svg", "favicon.svg", "banner.svg",
                     "architecture.svg"):
            path = ROOT / "assets" / name
            self.assertTrue(path.is_file(), name)
            ET.parse(path)  # valid XML
            text = path.read_text()
            self.assertIn("#0b1f3a", text, name)
            self.assertIn("#c9a227", text, name)

    def test_brand_doc_and_readme_logo(self):
        brand = (ROOT / "docs" / "brand.md").read_text()
        for needle in ("--nv-gold", "#c9a227", "Typography", "Spacing",
                       "logo.svg", "favicon.svg"):
            self.assertIn(needle, brand)
        readme = (ROOT / "README.md").read_text()
        self.assertIn("assets/logo.svg", readme.split("## Why")[0])
        self.assertIn("assets/banner.svg", readme)

    def test_version_bumped(self):
        import northvision_traffic
        self.assertEqual(northvision_traffic.__version__, "0.2.0")
        self.assertIn('version = "0.2.0"',
                      (ROOT / "pyproject.toml").read_text())
        self.assertIn("## 0.2.0", (ROOT / "CHANGELOG.md").read_text())


if __name__ == "__main__":
    unittest.main()
