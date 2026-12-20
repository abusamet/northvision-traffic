import unittest

from northvision_traffic.cli import run_demo
from northvision_traffic.models import BBox
from northvision_traffic.tracking import Track, TrackState
from northvision_traffic.traffic import (
    PLATE_UNKNOWN, ApprovalGateError, CaseManager, CaseStatus,
    OverspeedDetector, RedLightDetector, SignalState, SignalTimeline,
    SpeedCalibration, SpeedLimit, estimate_speed_kmh)
from northvision_traffic.zones import Tripwire


def vehicle(tid=1, cls="car", history=None, cam="cam-1"):
    history = history or [(140.0, 320, 340), (145.0, 320, 380), (150.0, 320, 420)]
    return Track(tid, cls, BBox(290, 395, 350, 445), cam,
                 history[0][0], history[-1][0], hits=4,
                 state=TrackState.CONFIRMED, history=history)


def red_setup(state=SignalState.RED):
    cases = CaseManager()
    timeline = SignalTimeline("intersection-1", "cam-1")
    timeline.add_phase(state, 0, 1000)
    wire = Tripwire("stop-1", "Stop Line", (0, 400), (640, 400), "cam-1")
    return cases, RedLightDetector(stop_line=wire, timeline=timeline, cases=cases)


class TestRedLight(unittest.TestCase):
    def test_red_crossing_creates_pending_draft(self):
        cases, det = red_setup()
        case = det.observe(vehicle(), (320, 380), (320, 420), 150.0)
        self.assertIsNotNone(case)
        self.assertEqual(case.status, CaseStatus.PENDING_REVIEW)
        self.assertEqual(case.violation_type, "red_light")
        self.assertEqual(len(cases.list()), 1)

    def test_green_no_draft(self):
        _, det = red_setup(SignalState.GREEN)
        self.assertIsNone(det.observe(vehicle(), (320, 380), (320, 420), 150.0))

    def test_yellow_no_draft(self):
        _, det = red_setup(SignalState.YELLOW)
        self.assertIsNone(det.observe(vehicle(), (320, 380), (320, 420), 150.0))

    def test_person_no_draft(self):
        _, det = red_setup()
        self.assertIsNone(det.observe(vehicle(cls="person"),
                                      (320, 380), (320, 420), 150.0))

    def test_reverse_direction_no_draft(self):
        _, det = red_setup()
        self.assertIsNone(det.observe(vehicle(), (320, 420), (320, 380), 150.0))

    def test_already_crossed_no_second_draft(self):
        cases, det = red_setup()
        det.observe(vehicle(), (320, 380), (320, 420), 150.0)
        again = det.observe(vehicle(), (320, 380), (320, 420), 160.0)
        self.assertIsNone(again)
        self.assertEqual(len(cases.list()), 1)

    def test_case_fields_present(self):
        _, det = red_setup()
        case = det.observe(vehicle(), (320, 380), (320, 420), 150.0)
        data = case.to_dict()
        for key in ("case_id", "timestamp", "camera_id", "intersection_id",
                    "track_id", "evidence_frames", "plate", "fine_reference",
                    "status", "audit_log"):
            self.assertIn(key, data)
        self.assertEqual(data["plate"], PLATE_UNKNOWN)
        self.assertTrue(data["evidence_frames"])
        self.assertIn("Operator-configured", data["fine_reference"])

    def test_signal_timeline(self):
        tl = SignalTimeline("i1", "cam-1")
        tl.add_phase("green", 0, 30); tl.add_phase("yellow", 30, 35)
        tl.add_phase("red", 35, 60)
        self.assertEqual(tl.state_at(10), SignalState.GREEN)
        self.assertEqual(tl.state_at(32), SignalState.YELLOW)
        self.assertEqual(tl.state_at(40), SignalState.RED)
        self.assertIsNone(tl.state_at(999))


class TestApprovalGate(unittest.TestCase):
    def draft(self):
        _, det = red_setup()
        cases = det.cases
        return cases, det.observe(vehicle(), (320, 380), (320, 420), 150.0)

    def test_issue_blocked_without_approval(self):
        cases, case = self.draft()
        with self.assertRaises(ApprovalGateError):
            cases.issue(case.case_id, "officer-1", 200.0)
        self.assertEqual(case.status, CaseStatus.PENDING_REVIEW)

    def test_approve_then_issue(self):
        cases, case = self.draft()
        cases.approve(case.case_id, "officer-7", "evidence clear", 200.0)
        self.assertEqual(case.status, CaseStatus.APPROVED)
        cases.issue(case.case_id, "officer-7", 210.0)
        self.assertEqual(case.status, CaseStatus.ISSUED)
        actions = [a["action"] for a in case.audit_log]
        self.assertEqual(actions, ["draft_created", "approved", "issued"])
        self.assertEqual(case.audit_log[1]["actor"], "officer-7")

    def test_reject_retained_for_audit(self):
        cases, case = self.draft()
        cases.reject(case.case_id, "officer-3", "signal occluded", 200.0)
        self.assertEqual(case.status, CaseStatus.REJECTED)
        self.assertEqual(len(cases.list()), 1)
        with self.assertRaises(ApprovalGateError):
            cases.issue(case.case_id, "officer-3", 210.0)

    def test_decision_requires_officer_and_reason(self):
        cases, case = self.draft()
        with self.assertRaises(ValueError):
            cases.approve(case.case_id, "", "ok", 200.0)
        with self.assertRaises(ValueError):
            cases.reject(case.case_id, "officer-1", "", 200.0)


def speed_track(px_per_second, tid=9):
    history = [(float(t), px_per_second * t, 500.0) for t in range(4)]
    return vehicle(tid=tid, history=history)


def speed_setup(margin=5.0):
    cases = CaseManager()
    det = OverspeedDetector(
        calibration=SpeedCalibration(10.0, "cam-1", "zone-1"),
        limit=SpeedLimit(50, "cam-1", "zone-1",
                         class_limits={"truck": 40}),
        cases=cases, margin_kmh=margin, cooldown_seconds=60)
    return cases, det


class TestSpeed(unittest.TestCase):
    def test_speed_math(self):
        # 200 px/s at 10 px/m = 20 m/s = 72 km/h
        speed = estimate_speed_kmh(speed_track(200), SpeedCalibration(10.0))
        self.assertEqual(speed, 72.0)

    def test_speed_too_short_track(self):
        short = vehicle(history=[(0.0, 0, 0), (1.0, 200, 0)])
        self.assertIsNone(estimate_speed_kmh(short, SpeedCalibration(10.0)))

    def test_over_limit_plus_margin_drafts(self):
        cases, det = speed_setup()
        case = det.observe(speed_track(200), 3.0)  # 72 > 50+5
        self.assertIsNotNone(case)
        self.assertEqual(case.status, CaseStatus.PENDING_REVIEW)
        self.assertEqual(case.details["estimated_speed_kmh"], 72.0)
        self.assertEqual(case.details["limit_kmh"], 50)
        self.assertEqual(case.plate, PLATE_UNKNOWN)

    def test_under_limit_no_draft(self):
        _, det = speed_setup()
        self.assertIsNone(det.observe(speed_track(100), 3.0))  # 36 km/h

    def test_within_margin_no_draft(self):
        _, det = speed_setup(margin=5.0)
        self.assertIsNone(det.observe(speed_track(150), 3.0))  # 54 <= 55

    def test_class_specific_limit(self):
        _, det = speed_setup()
        truck = speed_track(140)  # 50.4 km/h > truck limit 40+5
        truck.class_name = "truck"
        self.assertIsNotNone(det.observe(truck, 3.0))

    def test_dedup_cooldown(self):
        cases, det = speed_setup()
        det.observe(speed_track(200), 3.0)
        self.assertIsNone(det.observe(speed_track(200), 10.0))
        self.assertEqual(len(cases.list()), 1)

    def test_overspeed_issue_blocked(self):
        cases, det = speed_setup()
        case = det.observe(speed_track(200), 3.0)
        with self.assertRaises(ApprovalGateError):
            cases.issue(case.case_id, "officer-1", 20.0)

    def test_demo_has_pending_drafts_not_issued(self):
        result = run_demo()
        drafts = result["case_drafts"]
        self.assertEqual({d["violation_type"] for d in drafts},
                         {"red_light", "overspeed", "wrong_way", "no_parking"})
        self.assertTrue(all(d["status"] == "pending_review" for d in drafts))
        self.assertGreater(result["summary"]["detections"], 0)


if __name__ == "__main__":
    unittest.main()
