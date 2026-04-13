import unittest


class TestMotion(unittest.TestCase):
    def test_motion_detector_finds_change(self):
        try:
            import numpy as np  # type: ignore
            import cv2  # type: ignore
        except Exception:
            self.skipTest("UI/camera optional deps not installed (numpy/opencv-python)")

        from detection_tool.camera.motion import MotionDetector

        detector = MotionDetector(min_area=50, diff_threshold=10, dilate_iterations=1)

        f1 = np.zeros((120, 160, 3), dtype=np.uint8)
        f2 = f1.copy()
        cv2.rectangle(f2, (20, 20), (60, 60), (255, 255, 255), -1)

        d1 = detector.process_bgr(f1)
        self.assertEqual(d1.boxes_xyxy, [])

        d2 = detector.process_bgr(f2)
        self.assertGreaterEqual(len(d2.boxes_xyxy), 1)
        self.assertGreater(d2.motion_ratio, 0.0)


if __name__ == "__main__":
    unittest.main()
