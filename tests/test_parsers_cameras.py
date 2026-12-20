import unittest

from northvision_traffic.cameras import (CameraConfig, CameraRegistry,
                                     build_rtsp_url, mask_rtsp_url)
from northvision_traffic.models import BBox, Detection, class_group
from northvision_traffic.parsers import parse_coco_json, parse_yolo_json, parse_yolo_txt


class TestModelsParsers(unittest.TestCase):
    def test_iou_identical(self):
        self.assertEqual(BBox(0, 0, 10, 10).iou(BBox(0, 0, 10, 10)), 1.0)

    def test_iou_disjoint(self):
        self.assertEqual(BBox(0, 0, 10, 10).iou(BBox(20, 20, 30, 30)), 0.0)

    def test_bbox_center_area(self):
        b = BBox(0, 0, 10, 20)
        self.assertEqual(b.center, (5, 10)); self.assertEqual(b.area, 200)

    def test_bad_bbox(self):
        with self.assertRaises(ValueError): BBox(10, 0, 5, 10)

    def test_bad_confidence(self):
        with self.assertRaises(ValueError):
            Detection("person", 1.5, BBox(0, 0, 1, 1))

    def test_groups(self):
        self.assertEqual(class_group("car"), "vehicle")
        self.assertEqual(class_group("dog"), "animal")
        self.assertEqual(class_group("person"), "person")
        self.assertEqual(class_group("backpack"), "object")

    def test_yolo_json_list_xyxy(self):
        d = parse_yolo_json([{"class": "Person", "confidence": 0.9,
                              "bbox": [0, 0, 10, 20]}])
        self.assertEqual(d[0].class_name, "person")
        self.assertEqual(d[0].bbox.y_max, 20)

    def test_yolo_json_dict_xywh(self):
        d = parse_yolo_json({"camera_id": "cam-9", "detections": [
            {"label": "car", "conf": 0.8, "xywh": [10, 10, 30, 40]}]})
        self.assertEqual(d[0].camera_id, "cam-9")
        self.assertEqual(d[0].bbox.x_max, 40)

    def test_yolo_json_string_and_min_conf(self):
        d = parse_yolo_json('[{"class":"dog","confidence":0.2,"bbox":[0,0,5,5]},'
                            '{"class":"cat","confidence":0.9,"bbox":[0,0,5,5]}]',
                            min_confidence=0.5)
        self.assertEqual([x.class_name for x in d], ["cat"])

    def test_yolo_cxcywh(self):
        d = parse_yolo_json([{"class": "bus", "cxcywh": [100, 100, 40, 20]}])
        self.assertEqual(d[0].bbox.x_min, 80)

    def test_yolo_txt(self):
        d = parse_yolo_txt(["0 0.5 0.5 0.2 0.4 0.77"], ["person"],
                           image_width=1000, image_height=500)
        self.assertEqual(d[0].bbox.x_min, 400)
        self.assertAlmostEqual(d[0].confidence, 0.77)

    def test_yolo_txt_bad_class(self):
        with self.assertRaises(ValueError):
            parse_yolo_txt(["9 0.5 0.5 0.2 0.4"], ["person"])

    def test_coco(self):
        d = parse_coco_json({"categories": [{"id": 1, "name": "person"}],
                             "annotations": [{"category_id": 1, "image_id": 7,
                                              "bbox": [10, 20, 30, 40],
                                              "score": 0.66}]})
        self.assertEqual(d[0].bbox.y_max, 60)
        self.assertEqual(d[0].frame_id, 7)

    def test_coco_results_list(self):
        d = parse_coco_json([{"category_id": 2, "category_name": "truck",
                              "bbox": [0, 0, 10, 10], "score": 0.5}])
        self.assertEqual(d[0].group, "vehicle")


class TestCameras(unittest.TestCase):
    def test_rtsp_basic(self):
        self.assertEqual(build_rtsp_url("cam.example.local"),
                         "rtsp://cam.example.local:554/stream1")

    def test_rtsp_auth_encoded_and_masked(self):
        url = build_rtsp_url("10.0.0.5", port=8554, path="live",
                             username="operator", password="example-value")
        self.assertIn("operator:example-value@", url)
        self.assertNotIn("example-value", mask_rtsp_url(url))
        self.assertIn("***", mask_rtsp_url(url))

    def test_rtsp_bad_host(self):
        with self.assertRaises(ValueError): build_rtsp_url("bad host!")

    def test_rtsp_bad_port(self):
        with self.assertRaises(ValueError): build_rtsp_url("cam.local", port=70000)

    def test_registry_add_list_remove(self):
        reg = CameraRegistry()
        reg.add(CameraConfig("cam-2", "Yard", "yard.example.local"))
        reg.add(CameraConfig("cam-1", "Gate", "gate.example.local", enabled=False))
        self.assertEqual([c.camera_id for c in reg.list()], ["cam-1", "cam-2"])
        self.assertEqual([c.camera_id for c in reg.list(enabled_only=True)], ["cam-2"])
        reg.remove("cam-1")
        self.assertNotIn("cam-1", reg)
        self.assertEqual(len(reg), 1)

    def test_registry_duplicate(self):
        reg = CameraRegistry()
        reg.add(CameraConfig("cam-1", "Gate", "gate.example.local"))
        with self.assertRaises(ValueError):
            reg.add(CameraConfig("cam-1", "Again", "gate.example.local"))

    def test_registry_unknown(self):
        with self.assertRaises(KeyError): CameraRegistry().get("nope")

    def test_safe_dict_no_credentials(self):
        cam = CameraConfig("cam-1", "Gate", "gate.example.local",
                           username_env="CAM_USER", password_env="CAM_PASS")
        self.assertNotIn("CAM_PASS", str(cam.safe_dict()))


if __name__ == "__main__":
    unittest.main()
