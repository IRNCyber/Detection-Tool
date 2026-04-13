from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Protocol

from detection_tool.models import IntelligenceEvent


@dataclass(frozen=True)
class SimpleDet:
    label: str
    confidence: float


class EnrichLookup(Protocol):
    def __call__(self, term: str) -> object | None: ...


_HIGH_RISK_OBJECTS = {"person", "knife"}
_MED_RISK_OBJECTS = {"cat", "dog", "mouse"}


def risk_for_object(label: str) -> str:
    label = (label or "").strip().lower()
    if label in _HIGH_RISK_OBJECTS:
        return "High"
    if label in _MED_RISK_OBJECTS:
        return "Medium"
    return "Low"


def event_from_objects(
    *,
    location: str,
    dets: list[SimpleDet],
    enrich: bool,
    enrich_lookup: Callable[[str], object | None] | None = None,
) -> IntelligenceEvent:
    top = dets[0] if dets else None
    labels = [d.label for d in dets[:8]]

    risk = "Low"
    confidence = 35
    if top is not None:
        confidence = int(max(35, min(95, 40 + float(top.confidence) * 50)))
        risk = risk_for_object(top.label)

    summary = "No objects detected." if not dets else "Detected: " + ", ".join(f"{d.label}({d.confidence:.2f})" for d in dets[:5])
    if enrich and top is not None and enrich_lookup is not None:
        try:
            info = enrich_lookup(top.label)
        except Exception:
            info = None
        # Accept either our WikiSummary or a dict-like object with expected fields.
        if info is not None:
            title = getattr(info, "title", None)
            extract = getattr(info, "extract", None)
            url = getattr(info, "url", None)
            if isinstance(info, dict):
                title = info.get("title")
                extract = info.get("extract")
                url = info.get("url")
            if extract:
                extra = str(extract)[:240].rstrip()
                if url:
                    extra = f"{extra} ({url})"
                summary = summary + " | " + extra

    recommended = "Continue monitoring."
    if risk in {"High", "Critical"}:
        recommended = "Investigate the scene; verify if presence is expected; escalate if suspicious."
    elif risk == "Medium":
        recommended = "Verify context; consider alerting if unexpected."

    return IntelligenceEvent(
        event="Object detected" if dets else "No objects detected",
        category="Security",
        location=location,
        timestamp=datetime.now().astimezone().isoformat(timespec="seconds"),
        confidence_score=f"{confidence}%",
        summary=summary,
        key_entities=labels,
        risk_level=risk,
        recommended_action=recommended,
    )
