import unittest

from northvision_traffic.models import BBox, Detection
from northvision_traffic.tracking import KalmanLite, Tracker, TrackState
from northvision_traffic.zones import (Tripwire, Zone, detections_in_zone,
                                   point_in_polygon, polygon_area)

SQUARE = [(0, 0), (100, 0), (100, 100), (0, 100)]


def det(x, cls="person", cam="cam-1", t=0.0):
    return Detection(cls, 0.9, BBox(x, 100, x + 50, 300), cam, t)


class TestTracking(unittest.TestCase):
    def test_stable_id_across_frames(self):
        tr = Tracker(min_hits=2)
        tr.update([det(0, t=0)], 0)
        tracks = tr.update([det(10, t=1)], 1)
        self.assertEqual(len(tracks), 1)
        self.assertEqual(tracks[0].track_id, 1)
        self.assertEqual(tracks[0].state, TrackState.CONFIRMED)

    def test_tentative_then_confirmed(self):
        tr = Tracker(min_hits=3)
        self.assertEqual(tr.update([det(0, t=0)], 0)[0].state, TrackState.TENTATIVE)
        tr.update([det(5, t=1)], 1)
        self.assertEqual(tr.update([det(10, t=2)], 2)[0].state, TrackState.CONFIRMED)

    def test_new_object_new_id(self):
        tr = Tracker()
        tr.update([det(0, t=0)], 0)
        tracks = tr.update([det(500, t=1)], 1)
        self.assertEqual(len(tracks), 2)

    def test_lost_after_max_age(self):
        tr = Tracker(max_age=2)
        tr.update([det(0, t=0)], 0)
        for t in (1, 2, 3):
            tracks = tr.update([], t)
        self.assertEqual(tracks[0].state, TrackState.LOST)
        self.assertEqual(tr.prune_lost(), 1)

    def test_class_separation(self):
        tr = Tracker()
        tr.update([det(0, "person", t=0)], 0)
        tracks = tr.update([det(0, "car", t=1)], 1)
        self.assertEqual(len(tracks), 2)

    def test_camera_separation(self):
        tr = Tracker()
        tr.update([det(0, cam="cam-1", t=0)], 0)
        tracks = tr.update([det(0, cam="cam-2", t=1)], 1)
        self.assertEqual(len(tracks), 2)

    def test_kalman_predicts_motion(self):
        kf = KalmanLite(0, 0)
        kf.predict(1); kf.update(10, 0, dt=1)
        x, _ = kf.predict(1)
        self.assertGreater(x, 10)

    def test_history_recorded(self):
        tr = Tracker()
        tr.update([det(0, t=0)], 0); tr.update([det(10, t=1)], 1)
        self.assertEqual(len(tr.tracks[0].history), 2)
        self.assertIsNotNone(tr.tracks[0].previous_center)


class TestZones(unittest.TestCase):
    def test_point_inside(self):
        self.assertTrue(point_in_polygon((50, 50), SQUARE))

    def test_point_outside(self):
        self.assertFalse(point_in_polygon((150, 50), SQUARE))

    def test_point_on_edge(self):
        self.assertTrue(point_in_polygon((0, 50), SQUARE))

    def test_polygon_too_small(self):
        with self.assertRaises(ValueError): point_in_polygon((0, 0), [(0, 0), (1, 1)])

    def test_area(self):
        self.assertEqual(polygon_area(SQUARE), 10000)

    def test_zone_accepts(self):
        zone = Zone("z1", "Zone", SQUARE, "cam-1")
        inside = Detection("person", 0.9, BBox(40, 40, 60, 60), "cam-1")
        outside = Detection("person", 0.9, BBox(400, 40, 420, 60), "cam-1")
        self.assertEqual(detections_in_zone([inside, outside], zone), [inside])

    def test_zone_class_filter(self):
        zone = Zone("z1", "Zone", SQUARE, "cam-1", classes=frozenset({"vehicle"}))
        car = Detection("car", 0.9, BBox(40, 40, 60, 60), "cam-1")
        person = Detection("person", 0.9, BBox(40, 40, 60, 60), "cam-1")
        self.assertEqual(detections_in_zone([car, person], zone), [car])

    def test_tripwire_in(self):
        wire = Tripwire("w1", "Gate", (320, 720), (320, 0))
        self.assertEqual(wire.crossing((300, 360), (340, 360)), "in")

    def test_tripwire_out(self):
        wire = Tripwire("w1", "Gate", (320, 720), (320, 0))
        self.assertEqual(wire.crossing((340, 360), (300, 360)), "out")

    def test_tripwire_no_cross(self):
        wire = Tripwire("w1", "Gate", (320, 720), (320, 0))
        self.assertIsNone(wire.crossing((100, 360), (200, 360)))

    def test_tripwire_counts(self):
        wire = Tripwire("w1", "Gate", (320, 720), (320, 0))
        wire.observe_track(1, (300, 360), (340, 360))
        wire.observe_track(2, (340, 360), (300, 360))
        self.assertEqual((wire.count_in, wire.count_out, wire.net), (1, 1, 0))

    def test_tripwire_beyond_segment_no_cross(self):
        wire = Tripwire("w1", "Gate", (320, 100), (320, 200))
        self.assertIsNone(wire.crossing((300, 500), (340, 500)))


if __name__ == "__main__":
    unittest.main()
