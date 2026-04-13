# Detection & Intelligence Engine

This repo contains a **configurable ingestion + detection pipeline** that can poll live sources (RSS or JSON HTTP), fuse results, score risk, and emit structured intelligence events.

## Quick start

```powershell
python -m detection_tool.cli --config .\configs\sources.example.json run-once
```

Watch mode (polling loop):

```powershell
python -m detection_tool.cli --config .\configs\sources.example.json watch --interval-seconds 120
```

To emit all detections regardless of risk threshold:

```powershell
python -m detection_tool.cli --config .\configs\sources.example.json run-once --min-risk Low
```

## Output

Each detection is emitted as JSON in this schema:

```json
{
  "event": "<Detected event or anomaly>",
  "category": "<Type: Security / Tech / Finance / Social / etc>",
  "location": "<Where it is happening>",
  "timestamp": "<Real-time or detected time>",
  "confidence_score": "<%>",
  "summary": "<Concise explanation>",
  "key_entities": ["Entity1", "Entity2"],
  "risk_level": "<Low / Medium / High / Critical>",
  "recommended_action": "<Actionable insight or next step>"
}
```

## Configuration

See `configs/sources.example.json` for examples.

## UI + Camera detection

This project includes a **local UI** that captures your webcam and emits the same structured JSON event format (motion-based detection).

Install UI dependencies:

```powershell
pip install -e ".[ui]"
```

Install Google search enrichment (optional):

```powershell
pip install -e ".[search]"
```

Run the UI:

```powershell
streamlit run .\ui_app.py
```

Notes:

- Camera capture runs locally on your machine.
- Motion mode is motion-based (no model downloads).
- Object mode uses **YOLOv3-tiny (COCO)** via OpenCV DNN (detects common items like `person`, `mouse`, `cat`, `dog`, etc.) and will **download model files from the internet on first run** into `.detection_models` (override with `DETECTION_TOOL_MODEL_DIR`).
- Optional enrichment can fetch either:
  - a short Wikipedia summary, or
  - a Google result snippet via **Google Custom Search JSON API** (requires `GOOGLE_API_KEY` + `GOOGLE_CSE_ID`).

## Notes

- This code **does not fabricate** detections; it only reports on ingested items.
- Cross-source validation increases confidence when multiple sources corroborate similar claims.
