from __future__ import annotations

# Streamlit entrypoint: run with `streamlit run ui_app.py` (repo root)

import base64
import json
import platform
import time
from datetime import datetime

import streamlit as st

from detection_tool.camera.motion import MotionDetector
from detection_tool.camera.objects import CocoObjectDetector
from detection_tool.camera.object_intel import SimpleDet, event_from_objects
from detection_tool.enrich import wiki_summary
from detection_tool.enrich_google import google_custom_search_enrich
from detection_tool.models import IntelligenceEvent


def _bgr_to_rgb(frame_bgr):
    import cv2  # type: ignore

    return cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)


def _draw_boxes(frame_bgr, boxes_xyxy):
    import cv2  # type: ignore

    out = frame_bgr.copy()
    for (x1, y1, x2, y2) in boxes_xyxy:
        cv2.rectangle(out, (x1, y1), (x2, y2), (0, 255, 0), 2)
    return out


def _draw_labeled_boxes(frame_bgr, dets):
    import cv2  # type: ignore

    out = frame_bgr.copy()
    for d in dets:
        x1, y1, x2, y2 = d.box_xyxy
        cv2.rectangle(out, (x1, y1), (x2, y2), (0, 255, 0), 2)
        label = f"{d.label} {d.confidence:.2f}"
        y_text = max(0, y1 - 8)
        cv2.putText(out, label, (x1, y_text), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
    return out


def _frame_bgr_to_data_uri_jpeg(frame_bgr, *, quality: int = 80) -> str:
    import cv2  # type: ignore

    ok, buf = cv2.imencode(".jpg", frame_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), int(quality)])
    if not ok:
        raise RuntimeError("Failed to encode frame as JPEG")
    b64 = base64.b64encode(buf.tobytes()).decode("ascii")
    return f"data:image/jpeg;base64,{b64}"


def _event_from_motion(location: str, detection, *, min_ratio_high: float, min_ratio_critical: float) -> IntelligenceEvent:
    ratio = float(detection.motion_ratio)
    risk = "Low"
    confidence = 35
    if ratio >= min_ratio_high:
        risk = "High"
        confidence = 60
    if ratio >= min_ratio_critical:
        risk = "Critical"
        confidence = 75

    ts = detection.timestamp.isoformat(timespec="seconds")
    summary = f"Motion ratio={ratio:.3%}; boxes={len(detection.boxes_xyxy)}"
    recommended = "No action; continue monitoring."
    if risk in {"High", "Critical"}:
        recommended = "Investigate camera scene; confirm if activity is expected; escalate if suspicious."

    return IntelligenceEvent(
        event="Motion detected by camera" if detection.boxes_xyxy else "No significant motion",
        category="Security",
        location=location,
        timestamp=ts,
        confidence_score=f"{confidence}%",
        summary=summary,
        key_entities=["Camera", "Motion"],
        risk_level=risk,
        recommended_action=recommended,
    )


def main() -> None:
    st.set_page_config(page_title="Detection Tool - Camera", layout="wide")
    st.title("Detection & Intelligence Engine — Camera UI")

    with st.sidebar:
        st.subheader("Mode")
        mode = st.selectbox("Detection mode", options=["Motion", "Objects (YOLOv3-tiny COCO)"], index=0)

        st.subheader("Camera")
        cam_index = st.number_input("Camera index", min_value=0, max_value=10, value=0, step=1)
        location = st.text_input("Location label", value="Local Camera")
        backend = st.selectbox(
            "Video backend",
            options=["Auto", "DirectShow", "MSMF"],
            index=1 if platform.system().lower().startswith("win") else 0,
            help="On Windows, DirectShow often avoids MSMF warnings/crashes.",
        )
        width = st.selectbox("Width", options=[0, 640, 1280, 1920], index=1, help="0 = driver default")
        height = st.selectbox("Height", options=[0, 480, 720, 1080], index=1, help="0 = driver default")

        if mode == "Motion":
            st.subheader("Motion settings")
            min_area = st.slider("Min contour area", min_value=100, max_value=5000, value=900, step=50)
            diff_threshold = st.slider("Diff threshold", min_value=5, max_value=60, value=25, step=1)
            dilate_iterations = st.slider("Dilate iterations", min_value=0, max_value=6, value=2, step=1)

            st.subheader("Alert thresholds")
            min_ratio_high = st.slider("High at ratio", min_value=0.001, max_value=0.25, value=0.02, step=0.001)
            min_ratio_critical = st.slider("Critical at ratio", min_value=0.001, max_value=0.50, value=0.07, step=0.001)
        else:
            st.subheader("Object settings")
            conf_threshold = st.slider("Confidence threshold", min_value=0.05, max_value=0.95, value=0.40, step=0.05)
            nms_threshold = st.slider("NMS threshold", min_value=0.05, max_value=0.95, value=0.35, step=0.05)
            infer_every_n = st.slider("Run inference every N frames", min_value=1, max_value=10, value=2, step=1)
            enrich_source = st.selectbox("Enrichment source (internet)", options=["None", "Wikipedia", "Google (Custom Search)"], index=1)
            if enrich_source == "Google (Custom Search)":
                st.caption("Requires env vars `GOOGLE_API_KEY` and `GOOGLE_CSE_ID` and extra deps `.[search]`.")

        st.subheader("Runtime")
        fps_cap = st.slider("FPS cap", min_value=1, max_value=30, value=10, step=1)
        render_mode = st.selectbox(
            "Video render mode",
            options=["Data URI (recommended)", "Streamlit image"],
            index=0,
            help="Data URI avoids Streamlit media storage 'Missing file ...jpg' errors during rapid updates.",
        )
        show_json = st.checkbox("Show JSON event", value=True)
        show_stats = st.checkbox("Show motion stats", value=True)

    col_left, col_right = st.columns([2, 1], gap="large")
    frame_slot = col_left.empty()

    if "running" not in st.session_state:
        st.session_state.running = False
    if "last_event" not in st.session_state:
        st.session_state.last_event = None

    btn_col1, btn_col2, btn_col3 = col_left.columns([1, 1, 4])
    if btn_col1.button("Start", type="primary", disabled=st.session_state.running):
        st.session_state.running = True
    if btn_col2.button("Stop", disabled=not st.session_state.running):
        st.session_state.running = False

    if not st.session_state.running:
        col_left.info("Press Start to begin camera capture (runs locally).")
    else:
        import cv2  # type: ignore

        backend_map = {
            "Auto": cv2.CAP_ANY,
            "DirectShow": getattr(cv2, "CAP_DSHOW", cv2.CAP_ANY),
            "MSMF": getattr(cv2, "CAP_MSMF", cv2.CAP_ANY),
        }
        cap = cv2.VideoCapture(int(cam_index), backend_map.get(str(backend), cv2.CAP_ANY))
        if int(width) > 0:
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, int(width))
        if int(height) > 0:
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, int(height))
        if not cap.isOpened():
            st.session_state.running = False
            col_left.error("Failed to open camera. Try a different camera index or close other apps using the webcam.")
            return

        motion_detector = None
        obj_detector = None
        last_dets = []
        if mode == "Motion":
            motion_detector = MotionDetector(min_area=min_area, diff_threshold=diff_threshold, dilate_iterations=dilate_iterations)
        else:
            with st.spinner("Downloading/loading object detection model (first run uses internet)..."):
                obj_detector = CocoObjectDetector(conf_threshold=conf_threshold, nms_threshold=nms_threshold)
                ok, warm_frame = cap.read()
                if ok and warm_frame is not None:
                    try:
                        last_dets = obj_detector.detect_bgr(warm_frame)
                    except Exception as e:
                        st.session_state.running = False
                        col_left.error(f"Failed to load object detector: {e}")
                        cap.release()
                        return
        last_frame_t = 0.0
        frame_i = 0
        last_dets = last_dets if isinstance(last_dets, list) else []

        try:
            while st.session_state.running:
                ok, frame = cap.read()
                if not ok or frame is None:
                    # Some Windows drivers intermittently fail (often MSMF). Try a quick reopen once.
                    col_left.warning("Camera read failed; attempting to reopen...")
                    cap.release()
                    time.sleep(0.25)
                    cap = cv2.VideoCapture(int(cam_index), backend_map.get(str(backend), cv2.CAP_ANY))
                    if int(width) > 0:
                        cap.set(cv2.CAP_PROP_FRAME_WIDTH, int(width))
                    if int(height) > 0:
                        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, int(height))
                    if not cap.isOpened():
                        col_left.error("Camera reopen failed; stopping.")
                        st.session_state.running = False
                        break
                    ok, frame = cap.read()
                    if not ok or frame is None:
                        col_left.error("Camera read failed after reopen; stopping.")
                        st.session_state.running = False
                        break

                if mode == "Motion":
                    assert motion_detector is not None
                    detection = motion_detector.process_bgr(frame)
                    event = _event_from_motion(
                        location=location,
                        detection=detection,
                        min_ratio_high=min_ratio_high,
                        min_ratio_critical=min_ratio_critical,
                    )
                    frame_annotated = _draw_boxes(frame, detection.boxes_xyxy)
                else:
                    assert obj_detector is not None
                    frame_i += 1
                    if frame_i % int(infer_every_n) == 0:
                        try:
                            last_dets = obj_detector.detect_bgr(frame)
                        except Exception as e:
                            col_left.error(f"Object detection failed: {e}")
                            st.session_state.running = False
                            break
                    simple = [SimpleDet(label=d.label, confidence=d.confidence) for d in last_dets]
                    if enrich_source == "Wikipedia":
                        enrich_lookup = wiki_summary
                        enrich = True
                    elif enrich_source == "Google (Custom Search)":
                        enrich_lookup = google_custom_search_enrich
                        enrich = True
                    else:
                        enrich_lookup = None
                        enrich = False
                    event = event_from_objects(location=location, dets=simple, enrich=enrich, enrich_lookup=enrich_lookup)
                    frame_annotated = _draw_labeled_boxes(frame, last_dets[:10])
                st.session_state.last_event = event

                if render_mode.startswith("Data URI"):
                    uri = _frame_bgr_to_data_uri_jpeg(frame_annotated, quality=80)
                    frame_slot.markdown(
                        f"<img src='{uri}' style='max-width: 100%; height: auto;'/>",
                        unsafe_allow_html=True,
                    )
                else:
                    frame_slot.image(_bgr_to_rgb(frame_annotated), channels="RGB")

                if show_stats:
                    if mode == "Motion":
                        col_right.metric("Motion ratio", f"{detection.motion_ratio:.3%}")
                        col_right.metric("Boxes", str(len(detection.boxes_xyxy)))
                    else:
                        col_right.metric("Detections", str(len(last_dets)))
                        if last_dets:
                            col_right.metric("Top", f"{last_dets[0].label} ({last_dets[0].confidence:.2f})")
                    col_right.metric("Risk", event.risk_level)
                    col_right.caption(f"Updated: {datetime.now().astimezone().isoformat(timespec='seconds')}")

                if show_json:
                    col_right.code(json.dumps(event.to_dict(), ensure_ascii=False, indent=2), language="json")

                # FPS cap
                now = time.time()
                target_dt = 1.0 / max(1, int(fps_cap))
                elapsed = now - last_frame_t
                if elapsed < target_dt:
                    time.sleep(target_dt - elapsed)
                last_frame_t = time.time()
        finally:
            cap.release()


if __name__ == "__main__":
    main()
