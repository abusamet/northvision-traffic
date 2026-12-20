import unittest

from northvision_traffic.alerts import AlertRouter, telegram_payload, webhook_payload, whatsapp_draft_payload
from northvision_traffic.analytics import HeatmapGrid, counts_by_class, peak_hours, summarize
from northvision_traffic.dashboard import generate_dashboard_html
from northvision_traffic.events import Event, EventEngine, crowd_density, find_abandoned, is_loitering
from northvision_traffic.models import BBox, Detection
from northvision_traffic.privacy import MaskZone, filter_masked, flag_masked, redaction_plan
from northvision_traffic.recording import RecordingIndex, RetentionPolicy, Segment
from northvision_traffic.tracking import Track, TrackState
from northvision_traffic.yolo_adapter import MockDetector, UltralyticsDetector
from northvision_traffic.zones import Zone

ZONE = Zone("z1", "Yard", [(0, 0), (200, 0), (200, 200), (0, 200)], "cam-1")


def track(tid=1, cls="person", history=None, state=TrackState.CONFIRMED):
    history = history or [(0.0, 50, 50), (100.0, 55, 52)]
    return Track(tid, cls, BBox(40, 40, 70, 90), "cam-1",
                 history[0][0], history[-1][0], hits=5, state=state, history=history)


class TestEvents(unittest.TestCase):
    def test_loitering(self):
        self.assertTrue(is_loitering(track(), min_seconds=60))

    def test_not_loitering_when_moving(self):
        t = track(history=[(0.0, 0, 0), (100.0, 500, 0)])
        self.assertFalse(is_loitering(t, min_seconds=60))

    def test_crowd_density(self):
        dets = [Detection("person", 0.9, BBox(10 + i, 10, 30 + i, 60), "cam-1")
                for i in range(4)]
        self.assertEqual(crowd_density(dets, ZONE)["people"], 4)

    def test_abandoned(self):
        bag = track(2, "backpack", [(0.0, 50, 50), (200.0, 51, 50)])
        self.assertEqual(find_abandoned([bag], min_seconds=120), [bag])

    def test_not_abandoned_with_person_nearby(self):
        bag = track(2, "backpack", [(0.0, 50, 50), (200.0, 51, 50)])
        person = track(1, "person", [(190.0, 60, 55), (200.0, 60, 55)])
        self.assertEqual(find_abandoned([bag, person], min_seconds=120), [])

    def test_engine_zone_entry_once(self):
        engine = EventEngine()
        dets = [Detection("person", 0.9, BBox(40, 40, 70, 90), "cam-1", 10)]
        first = engine.evaluate(detections=dets, tracks=[track()], zones=[ZONE], timestamp=10)
        second = engine.evaluate(detections=dets, tracks=[track()], zones=[ZONE], timestamp=11)
        self.assertIn("zone_entry", [e.event_type for e in first])
        self.assertNotIn("zone_entry", [e.event_type for e in second])

    def test_engine_crowd_event(self):
        engine = EventEngine(crowd_people_threshold=3)
        dets = [Detection("person", 0.9, BBox(10 + i * 5, 10, 30 + i * 5, 60), "cam-1")
                for i in range(3)]
        events = engine.evaluate(detections=dets, tracks=[], zones=[ZONE], timestamp=1)
        self.assertEqual(events[0].event_type, "crowd_density")


class TestAlerts(unittest.TestCase):
    def event(self, ts=0.0, sev="warning"):
        return Event("loitering", "cam-1", ts, "person loitering", sev, track_id=1)

    def test_dry_run_default(self):
        routed = AlertRouter().route(self.event())
        self.assertFalse(routed[0].sent)
        self.assertEqual(routed[0].suppressed_reason, "dry_run")

    def test_cooldown_dedup(self):
        router = AlertRouter(cooldown_seconds=300)
        router.route(self.event(0))
        self.assertEqual(router.route(self.event(10))[0].suppressed_reason, "cooldown")
        self.assertEqual(router.route(self.event(400))[0].suppressed_reason, "dry_run")

    def test_sender_called_when_not_dry(self):
        sent = []
        router = AlertRouter(dry_run=False, sender=lambda c, p: sent.append((c, p)))
        routed = router.route(self.event())
        self.assertTrue(routed[0].sent); self.assertEqual(len(sent), 1)

    def test_payloads(self):
        e = self.event()
        self.assertEqual(webhook_payload(e)["event"]["event_type"], "loitering")
        self.assertIn("loitering", telegram_payload(e, "123")["text"])
        draft = whatsapp_draft_payload(e, "10000000000")
        self.assertTrue(draft["draft"])

    def test_min_severity(self):
        router = AlertRouter(min_severity="critical")
        self.assertEqual(router.route(self.event(sev="info"))[0].suppressed_reason,
                         "below_min_severity")

    def test_bad_channel(self):
        with self.assertRaises(ValueError): AlertRouter(channels=["sms"])


class TestRecordingPrivacyAnalytics(unittest.TestCase):
    def test_retention_age(self):
        idx = RecordingIndex(RetentionPolicy(max_age_seconds=100,
                                             keep_event_segments=True))
        idx.add(Segment("s1", "cam-1", 0, 10, 100, "a.mp4"))
        idx.add(Segment("s2", "cam-1", 0, 10, 100, "b.mp4", ("loitering",)))
        idx.add(Segment("s3", "cam-1", 950, 990, 100, "c.mp4"))
        removed = idx.apply_retention(now=1000)
        self.assertEqual([s.segment_id for s in removed], ["s1"])
        self.assertEqual(len(idx), 2)

    def test_retention_size(self):
        idx = RecordingIndex(RetentionPolicy(max_age_seconds=None,
                                             max_total_bytes=150,
                                             keep_event_segments=False))
        for i in range(3):
            idx.add(Segment(f"s{i}", "cam-1", i * 10, i * 10 + 5, 100, f"{i}.mp4"))
        idx.apply_retention(now=100)
        self.assertLessEqual(idx.total_bytes, 150)

    def test_search(self):
        idx = RecordingIndex()
        idx.add(Segment("s1", "cam-1", 0, 10, 1, "a.mp4", ("crowd_density",)))
        idx.add(Segment("s2", "cam-2", 20, 30, 1, "b.mp4"))
        self.assertEqual(len(idx.search(event_type="crowd_density")), 1)
        self.assertEqual(len(idx.search(camera_id="cam-2")), 1)

    def test_privacy_flag_and_filter(self):
        mask = MaskZone("m1", "Neighbour window",
                        [(0, 0), (100, 0), (100, 100), (0, 100)], "cam-1")
        inside = Detection("person", 0.9, BBox(40, 40, 60, 60), "cam-1")
        outside = Detection("person", 0.9, BBox(400, 40, 420, 60), "cam-1")
        self.assertEqual(len(flag_masked([inside, outside], [mask])), 1)
        self.assertEqual(filter_masked([inside, outside], [mask]), [outside])
        plan = redaction_plan([inside], [mask])
        self.assertEqual(plan[0]["method"], "pixelate")

    def test_heatmap(self):
        grid = HeatmapGrid(100, 100, cols=2, rows=2)
        grid.add_point(10, 10); grid.add_point(15, 15); grid.add_point(90, 90)
        self.assertEqual(grid.total, 3)
        self.assertEqual(grid.hottest_cell(), (0, 0, 2))
        self.assertFalse(grid.add_point(500, 10))

    def test_counts_and_peak(self):
        dets = [Detection("person", 0.9, BBox(0, 0, 5, 5), "cam-1", 3600),
                Detection("car", 0.9, BBox(0, 0, 5, 5), "cam-1", 3700)]
        self.assertEqual(counts_by_class(dets), {"person": 1, "car": 1})
        self.assertEqual(peak_hours([3600, 3700, 7200])[0], (1, 2))
        self.assertEqual(summarize(dets, [])["detections"], 2)

    def test_dashboard_navy_gold_escaped(self):
        html = generate_dashboard_html(
            summary={"by_class": {"<script>": 1}}, events=[], cameras=[],
            pending_cases=2)
        self.assertIn("#0b1f3a", html); self.assertIn("#c9a227", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script>alert", html)
        self.assertIn("pending human review", html)

    def test_mock_detector(self):
        dets = MockDetector().detect()
        self.assertEqual({d.class_name for d in dets},
                         {"person", "car", "backpack"})

    def test_ultralytics_absent_actionable(self):
        try:
            import ultralytics  # noqa: F401
            self.skipTest("ultralytics installed in this environment")
        except ImportError:
            with self.assertRaises(RuntimeError) as ctx:
                UltralyticsDetector().detect("frame.jpg")
            self.assertIn("pip install ultralytics", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
