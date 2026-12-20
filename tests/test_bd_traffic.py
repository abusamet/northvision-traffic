import unittest

from northvision_traffic.bd_traffic import (
    BD_VEHICLE_CLASSES, BDRuleEngine, HornObservation, Lane,
    check_safety_flags, is_wrong_way)
from northvision_traffic.models import BBox, Detection, class_group
from northvision_traffic.tracking import Track, TrackState
from northvision_traffic.traffic import CaseManager, CaseStatus
from northvision_traffic.zones import Zone

FULL = Zone("lane-zone", "Lane", [(0, 0), (640, 0), (640, 720), (0, 720)], "cam-1")


def track(tid=1, cls="car", history=None):
    history = history or [(0.0, 100, 300), (4.0, 300, 300)]
    x, y = history[-1][1], history[-1][2]
    return Track(tid, cls, BBox(x - 25, y - 25, x + 25, y + 25), "cam-1",
                 history[0][0], history[-1][0], hits=5,
                 state=TrackState.CONFIRMED, history=history)


class TestBangladeshClasses(unittest.TestCase):
    def test_bd_vehicle_classes_are_vehicles(self):
        for cls in BD_VEHICLE_CLASSES:
            self.assertEqual(class_group(cls), "vehicle", cls)

    def test_aliases(self):
        self.assertEqual(Detection("CNG auto-rickshaw", 0.9,
                                   BBox(0, 0, 5, 5)).class_name, "cng")
        self.assertEqual(Detection("cycle rickshaw", 0.9,
                                   BBox(0, 0, 5, 5)).class_name, "rickshaw")


class TestBangladeshRules(unittest.TestCase):
    def engine(self, **kw):
        return BDRuleEngine(
            lanes=[Lane("main", FULL, frozenset({"vehicle"}), (1.0, 0.0))], **kw)

    def test_wrong_way_flagged_with_bn(self):
        t = track(cls="motorcycle", history=[(0.0, 400, 300), (4.0, 200, 300)])
        self.assertTrue(is_wrong_way(t, (1.0, 0.0)))
        violations = self.engine().evaluate(detections=[], tracks=[t], timestamp=4)
        self.assertEqual(violations[0].rule, "wrong_way")
        self.assertTrue(violations[0].message_bn)

    def test_correct_way_not_flagged(self):
        violations = self.engine().evaluate(detections=[], tracks=[track()],
                                            timestamp=4)
        self.assertEqual(violations, [])

    def test_wrong_way_creates_pending_draft(self):
        cases = CaseManager()
        t = track(cls="cng", history=[(0.0, 400, 300), (4.0, 200, 300)])
        violations = self.engine(cases=cases).evaluate(
            detections=[], tracks=[t], timestamp=4)
        self.assertIsNotNone(violations[0].case_id)
        case = cases.list()[0]
        self.assertEqual(case.status, CaseStatus.PENDING_REVIEW)
        self.assertEqual(case.plate, "PLATE-UNKNOWN")

    def test_lane_discipline_slow_lane(self):
        slow = Lane("slow", FULL, frozenset({"rickshaw", "bicycle"}), (1.0, 0.0))
        engine = BDRuleEngine(lanes=[slow])
        violations = engine.evaluate(detections=[], tracks=[track(cls="bus")],
                                     timestamp=4)
        self.assertEqual([v.rule for v in violations], ["lane_discipline"])
        ok = BDRuleEngine(lanes=[slow]).evaluate(
            detections=[], tracks=[track(cls="rickshaw")], timestamp=4)
        self.assertEqual(ok, [])

    def test_no_parking(self):
        zone = Zone("np", "No Parking", [(400, 0), (640, 0), (640, 200), (400, 200)],
                    "cam-1")
        parked = track(cls="rickshaw", history=[(0.0, 515, 95), (180.0, 516, 95)])
        engine = BDRuleEngine(no_parking_zones=[zone], no_parking_seconds=120)
        violations = engine.evaluate(detections=[], tracks=[parked], timestamp=180)
        self.assertEqual([v.rule for v in violations], ["no_parking"])

    def test_no_parking_short_stop_ok(self):
        zone = Zone("np", "No Parking", [(400, 0), (640, 0), (640, 200), (400, 200)],
                    "cam-1")
        brief = track(cls="car", history=[(0.0, 515, 95), (30.0, 515, 95)])
        engine = BDRuleEngine(no_parking_zones=[zone], no_parking_seconds=120)
        self.assertEqual(engine.evaluate(detections=[], tracks=[brief],
                                         timestamp=30), [])

    def test_zebra_priority(self):
        zone = Zone("zebra", "Zebra", [(0, 550), (300, 550), (300, 720), (0, 720)],
                    "cam-1")
        dets = [Detection("person", 0.9, BBox(90, 600, 130, 690), "cam-1"),
                Detection("bus", 0.9, BBox(150, 590, 280, 700), "cam-1")]
        engine = BDRuleEngine(zebra_zones=[zone])
        violations = engine.evaluate(detections=dets, tracks=[], timestamp=1)
        self.assertEqual([v.rule for v in violations], ["zebra_priority"])

    def test_zebra_no_pedestrian_no_flag(self):
        zone = Zone("zebra", "Zebra", [(0, 550), (300, 550), (300, 720), (0, 720)],
                    "cam-1")
        dets = [Detection("bus", 0.9, BBox(150, 590, 280, 700), "cam-1")]
        self.assertEqual(BDRuleEngine(zebra_zones=[zone]).evaluate(
            detections=dets, tracks=[], timestamp=1), [])

    def test_helmet_flag_only_on_explicit_false(self):
        flagged = Detection("motorcycle", 0.9, BBox(0, 0, 50, 80), "cam-1",
                            metadata={"helmet": False})
        unknown = Detection("motorcycle", 0.9, BBox(0, 0, 50, 80), "cam-1")
        wearing = Detection("motorcycle", 0.9, BBox(0, 0, 50, 80), "cam-1",
                            metadata={"helmet": True})
        self.assertEqual(len(check_safety_flags([flagged], 0)), 1)
        self.assertEqual(check_safety_flags([unknown, wearing], 0), [])

    def test_seatbelt_flag(self):
        det = Detection("car", 0.9, BBox(0, 0, 80, 60), "cam-1",
                        metadata={"seatbelt": False})
        self.assertEqual(check_safety_flags([det], 0)[0].rule, "no_seatbelt")

    def test_horn_zone(self):
        engine = BDRuleEngine(no_horn_zone_ids={"hospital-zone"})
        violations = engine.evaluate(
            detections=[], tracks=[], timestamp=5,
            horn_observations=[HornObservation("cam-1", "hospital-zone", 5, 0.9),
                               HornObservation("cam-1", "market-zone", 5, 0.9)])
        self.assertEqual([v.rule for v in violations], ["horn_zone"])

    def test_rule_can_be_disabled(self):
        engine = BDRuleEngine(enabled_rules={"no_parking"},
                              lanes=[Lane("main", FULL, frozenset({"vehicle"}),
                                          (1.0, 0.0))])
        t = track(history=[(0.0, 400, 300), (4.0, 200, 300)])
        self.assertEqual(engine.evaluate(detections=[], tracks=[t], timestamp=4), [])

    def test_unknown_rule_rejected(self):
        with self.assertRaises(ValueError):
            BDRuleEngine(enabled_rules={"flying_car"})

    def test_dedup_repeat_evaluation(self):
        engine = self.engine()
        t = track(history=[(0.0, 400, 300), (4.0, 200, 300)])
        engine.evaluate(detections=[], tracks=[t], timestamp=4)
        self.assertEqual(engine.evaluate(detections=[], tracks=[t], timestamp=5), [])


if __name__ == "__main__":
    unittest.main()
