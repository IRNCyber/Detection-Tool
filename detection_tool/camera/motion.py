from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class MotionDetection:
    boxes_xyxy: list[tuple[int, int, int, int]]
    motion_pixels: int
    total_pixels: int
    motion_ratio: float
    timestamp: datetime


class MotionDetector:
    def __init__(
        self,
        *,
        min_area: int = 900,
        diff_threshold: int = 25,
        dilate_iterations: int = 2,
    ) -> None:
        self._min_area = int(min_area)
        self._diff_threshold = int(diff_threshold)
        self._dilate_iterations = int(dilate_iterations)
        self._prev_gray = None

    def reset(self) -> None:
        self._prev_gray = None

    def process_bgr(self, frame_bgr) -> MotionDetection:
        # Lazy import so non-UI users don't need OpenCV installed.
        import cv2  # type: ignore

        if frame_bgr is None:
            raise ValueError("frame_bgr is None")

        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (21, 21), 0)

        if self._prev_gray is None:
            self._prev_gray = gray
            h, w = gray.shape[:2]
            return MotionDetection(
                boxes_xyxy=[],
                motion_pixels=0,
                total_pixels=int(h * w),
                motion_ratio=0.0,
                timestamp=datetime.now().astimezone(),
            )

        frame_delta = cv2.absdiff(self._prev_gray, gray)
        thresh = cv2.threshold(frame_delta, self._diff_threshold, 255, cv2.THRESH_BINARY)[1]
        thresh = cv2.dilate(thresh, None, iterations=self._dilate_iterations)

        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        boxes: list[tuple[int, int, int, int]] = []
        for c in contours:
            area = cv2.contourArea(c)
            if area < self._min_area:
                continue
            (x, y, w, h) = cv2.boundingRect(c)
            boxes.append((int(x), int(y), int(x + w), int(y + h)))

        motion_pixels = int(cv2.countNonZero(thresh))
        h, w = gray.shape[:2]
        total = int(h * w)
        ratio = (motion_pixels / total) if total else 0.0

        self._prev_gray = gray
        return MotionDetection(
            boxes_xyxy=boxes,
            motion_pixels=motion_pixels,
            total_pixels=total,
            motion_ratio=ratio,
            timestamp=datetime.now().astimezone(),
        )

