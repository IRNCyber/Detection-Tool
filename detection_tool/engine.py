from __future__ import annotations

from dataclasses import dataclass

from detection_tool.config import AppConfig
from detection_tool.detect import Detection, detect_from_group, group_corroborations
from detection_tool.models import RawItem, SourceConfig
from detection_tool.risk import risk_at_least
from detection_tool.sources.http_json import HttpJsonSource
from detection_tool.sources.rss import RssSource
from detection_tool.state import EngineState, prune_state
from detection_tool.timeutil import isoformat_now_local


@dataclass(frozen=True)
class RunResult:
    fetched_items: int
    detections: list[Detection]
    errors: list[str]


def _source_from_config(cfg: SourceConfig):
    t = cfg.type.lower().strip()
    if t == "rss":
        return RssSource(cfg)
    if t == "http_json":
        return HttpJsonSource(cfg)
    raise ValueError(f"Unsupported source type: {cfg.type}")


def run_once(app: AppConfig, *, state: EngineState | None = None) -> RunResult:
    state = state or EngineState.empty()
    prune_state(state, window_minutes=app.detection.dedup_window_minutes)

    items: list[RawItem] = []
    errors: list[str] = []

    for source_cfg in app.sources:
        try:
            source = _source_from_config(source_cfg)
            fetched = source.fetch(max_items=app.detection.max_items_per_source)
            items.extend(fetched)
        except Exception as e:
            errors.append(f"[{source_cfg.id}] {e}")

    # Dedup previously-seen items.
    new_items: list[RawItem] = []
    from detection_tool.detect import _item_id as item_id  # local import to keep API small

    for it in items:
        iid = item_id(it)
        if iid in state.seen:
            continue
        state.seen[iid] = isoformat_now_local()
        new_items.append(it)

    groups = group_corroborations(new_items)
    detections: list[Detection] = []
    for g in groups:
        det = detect_from_group(g)
        if not det:
            continue
        if risk_at_least(det.risk_level, app.detection.min_risk_for_alert):
            detections.append(det)

    # Sort highest risk first, then confidence.
    risk_rank = {"Low": 0, "Medium": 1, "High": 2, "Critical": 3}
    detections.sort(key=lambda d: (risk_rank.get(d.risk_level, 0), d.confidence_percent), reverse=True)
    return RunResult(fetched_items=len(items), detections=detections, errors=errors)

