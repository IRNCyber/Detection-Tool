from __future__ import annotations

import os
import urllib.request
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ObjectDetection:
    label: str
    confidence: float
    box_xyxy: tuple[int, int, int, int]


_URLS = {
    "cfg": "https://raw.githubusercontent.com/pjreddie/darknet/master/cfg/yolov3-tiny.cfg",
    "weights": "https://pjreddie.com/media/files/yolov3-tiny.weights",
    "names": "https://raw.githubusercontent.com/pjreddie/darknet/master/data/coco.names",
}


def _model_dir() -> Path:
    env = os.environ.get("DETECTION_TOOL_MODEL_DIR")
    if env:
        return Path(env)
    return Path.cwd() / ".detection_models"


def _download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".tmp")
    req = urllib.request.Request(
        url,
        headers={
            # Some hosts (notably pjreddie.com) return 403 to urllib default UA.
            "User-Agent": "Mozilla/5.0 (DetectionTool/0.1)",
            "Accept": "*/*",
        },
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=60) as resp, tmp.open("wb") as f:
        while True:
            chunk = resp.read(1024 * 256)
            if not chunk:
                break
            f.write(chunk)
    tmp.replace(dest)


def ensure_yolov3_tiny_coco() -> dict[str, Path]:
    d = _model_dir()
    paths = {
        "cfg": d / "yolov3-tiny.cfg",
        "weights": d / "yolov3-tiny.weights",
        "names": d / "coco.names",
    }
    for k, p in paths.items():
        if p.exists() and p.stat().st_size > 0:
            continue
        _download(_URLS[k], p)
    return paths


class CocoObjectDetector:
    def __init__(
        self,
        *,
        conf_threshold: float = 0.4,
        nms_threshold: float = 0.35,
        input_size: int = 416,
    ) -> None:
        self._conf_threshold = float(conf_threshold)
        self._nms_threshold = float(nms_threshold)
        self._input_size = int(input_size)
        self._net = None
        self._names: list[str] | None = None

    def _lazy_load(self) -> None:
        if self._net is not None and self._names is not None:
            return

        import cv2  # type: ignore

        paths = ensure_yolov3_tiny_coco()
        names = [ln.strip() for ln in paths["names"].read_text(encoding="utf-8").splitlines() if ln.strip()]
        net = cv2.dnn.readNetFromDarknet(str(paths["cfg"]), str(paths["weights"]))
        # Prefer CPU by default for portability.
        net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
        net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)

        self._names = names
        self._net = net

    def detect_bgr(self, frame_bgr) -> list[ObjectDetection]:
        import cv2  # type: ignore

        self._lazy_load()
        assert self._net is not None
        assert self._names is not None

        (h, w) = frame_bgr.shape[:2]
        blob = cv2.dnn.blobFromImage(frame_bgr, 1 / 255.0, (self._input_size, self._input_size), swapRB=True, crop=False)
        self._net.setInput(blob)

        layer_names = self._net.getUnconnectedOutLayersNames()
        outputs = self._net.forward(layer_names)

        boxes_xywh: list[list[int]] = []
        confidences: list[float] = []
        class_ids: list[int] = []

        for out in outputs:
            for det in out:
                scores = det[5:]
                class_id = int(scores.argmax())
                confidence = float(scores[class_id])
                if confidence < self._conf_threshold:
                    continue

                cx, cy, bw, bh = det[0:4]
                x = int((cx * w) - (bw * w) / 2)
                y = int((cy * h) - (bh * h) / 2)
                ww = int(bw * w)
                hh = int(bh * h)

                boxes_xywh.append([x, y, ww, hh])
                confidences.append(confidence)
                class_ids.append(class_id)

        idxs = cv2.dnn.NMSBoxes(boxes_xywh, confidences, self._conf_threshold, self._nms_threshold)
        detections: list[ObjectDetection] = []
        if len(idxs) == 0:
            return detections

        for i in idxs.flatten().tolist():
            x, y, ww, hh = boxes_xywh[i]
            x1 = max(0, x)
            y1 = max(0, y)
            x2 = min(w - 1, x + ww)
            y2 = min(h - 1, y + hh)
            label = self._names[class_ids[i]] if 0 <= class_ids[i] < len(self._names) else f"class_{class_ids[i]}"
            detections.append(ObjectDetection(label=label, confidence=float(confidences[i]), box_xyxy=(x1, y1, x2, y2)))

        detections.sort(key=lambda d: d.confidence, reverse=True)
        return detections
