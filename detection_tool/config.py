from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from detection_tool.models import SourceConfig


@dataclass(frozen=True)
class DetectionConfig:
    max_items_per_source: int = 30
    min_risk_for_alert: str = "High"  # Low/Medium/High/Critical
    dedup_window_minutes: int = 12 * 60
    watch_state_path: str = ".detection_state.json"


@dataclass(frozen=True)
class AppConfig:
    sources: list[SourceConfig]
    detection: DetectionConfig


def load_config(path: str | Path) -> AppConfig:
    config_path = Path(path)
    raw = json.loads(config_path.read_text(encoding="utf-8"))

    sources_raw = raw.get("sources") or []
    sources: list[SourceConfig] = []
    for s in sources_raw:
        if not isinstance(s, dict):
            continue
        sources.append(
            SourceConfig(
                id=str(s.get("id") or ""),
                type=str(s.get("type") or "rss"),
                url=str(s.get("url") or ""),
                category=str(s.get("category") or "Unknown"),
                location=str(s.get("location") or "Unknown"),
                headers={str(k): str(v) for k, v in (s.get("headers") or {}).items()},
            )
        )
    detection_raw = raw.get("detection") or {}
    detection = DetectionConfig(
        max_items_per_source=int(detection_raw.get("max_items_per_source") or 30),
        min_risk_for_alert=str(detection_raw.get("min_risk_for_alert") or "High"),
        dedup_window_minutes=int(detection_raw.get("dedup_window_minutes") or 720),
        watch_state_path=str(detection_raw.get("watch_state_path") or ".detection_state.json"),
    )

    sources = [s for s in sources if s.id and s.url]
    return AppConfig(sources=sources, detection=detection)

